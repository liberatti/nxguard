from datetime import datetime, timedelta
import json
import os
import socket
import time
import traceback

import requests
from api.middleware.common_utils import replace_tz
from api.middleware.logging_manager import logger
from api.middleware.repository.duck_db import DuckDAO

import config
import engine.admin as c_admin
import engine.build as c_builder
import engine.seclang.seclang_indexer as seclang_indexer
from api.repository.config_repository import ConfigBackupDao, ConfigDao
from api.repository.upstream_repository import NodeStatusDao, UpstreamDao, UpstreamStatesDao
from api.repository.certificate_repository import CertificateDao
from api.services.config_audit_service import compute_deepdiff, ConfigAuditService
from api.tools.acme_tool import AcmeTool


def update_node_config() -> None:
    """Fetches configuration from the main NXGuard endpoint and updates local node if SCN changes."""
    with ConfigDao() as config_dao:
        local_scn = config_dao.get_active_scn()

    attempt = 0
    while attempt < config.REPLICATE_MAX_RETRIES:
        try:
            scn_resp = requests.get(
                f"{config.NXGUARD_ENDPOINT}/api/config/scn",
                headers=config.API_HEADERS,
                timeout=5,
            )
            if scn_resp.status_code in [200, 201]:
                remote_scn = (scn_resp.json() or {}).get("scn")
                if local_scn and remote_scn == local_scn and c_admin.is_running():
                    break
            elif scn_resp.status_code not in (404,):
                logger.error(
                    f"[{scn_resp.status_code}] SCN check failed for {config.NXGUARD_ENDPOINT}"
                )
                attempt += 1
                time.sleep(30)
                continue

            resp = requests.get(
                f"{config.NXGUARD_ENDPOINT}/api/config/cluster",
                headers=config.API_HEADERS,
                timeout=10,
            )
            if resp.status_code in [200, 201]:
                remote_cnf = resp.json()
                if remote_cnf and "scn" in remote_cnf:
                    if local_scn != remote_cnf["scn"] or not c_admin.is_running():
                        logger.info(
                            f"New config SCN detected ({remote_cnf['scn']}). Applying to node..."
                        )
                        val = c_admin.validate(remote_cnf)
                        if val and val.get("status") == "ok":
                            with ConfigBackupDao() as backup_dao:
                                if not backup_dao.get_by_scn(remote_cnf["scn"]):
                                    backup_dao.persist(
                                        {
                                            "scn": remote_cnf["scn"],
                                            "created_at": datetime.now(),
                                            "data": remote_cnf,
                                        }
                                    )
                            cst = c_admin.apply(val["scn"])
                            if cst and cst.get("status") == "ok":
                                remote_cfg_obj = remote_cnf.get("config")
                                if isinstance(remote_cfg_obj, dict):
                                    cfg_payload = dict(remote_cfg_obj)
                                    cfg_payload["active_scn"] = remote_cnf["scn"]
                                    cfg_payload.pop("_id", None)
                                    with ConfigDao() as config_dao:
                                        active = config_dao.get_active()
                                        if active and active.get("_id"):
                                            config_dao.update_by_id(active["_id"], cfg_payload)
                                        else:
                                            config_dao.persist(cfg_payload)
                break
            else:
                logger.error(
                    f"[{resp.status_code}] Config check failed for {config.NXGUARD_ENDPOINT}"
                )
                attempt += 1
                time.sleep(30)
        except requests.RequestException as e:
            logger.error("Request failed: %s", e)
            stack_trace = traceback.format_exc()
            logger.error(stack_trace)
            attempt += 1
            time.sleep(30)


def update_node_status() -> None:
    """Registers the node's current status, active SCN, and timestamp in the database."""
    node_id = config.SERVER_ID
    k = f"node:{node_id}"
    st = "ACTIVE" if c_admin.is_running() else "STOPPED"
    is_main = os.environ.get("NXGUARD_ROLE") == "main"
    role = "main" if is_main else "replica"
    with ConfigDao() as config_dao:
        scn = config_dao.get_active_scn()

    node = {
        "status": st,
        "role": role,
        "scn": scn,
        "last_check": datetime.now(config.TZ).isoformat(),
        "version": config.APP_VERSION,
        "net_recv": 0,
        "net_send": 0,
    }

    with NodeStatusDao() as node_dao:
        node_dao.register_node(k, node)

    if not is_main:
        try:
            requests.post(
                f"{config.NXGUARD_ENDPOINT}/api/config/nodes/heartbeat",
                json={"node_id": node_id, **node},
                headers=config.API_HEADERS,
                timeout=5,
            )
        except Exception as e:
            logger.debug(f"Failed to push heartbeat to {config.NXGUARD_ENDPOINT}: {e}")


def update_upstream_states() -> None:
    """Performs health checks on backend upstream targets and records state for the local node."""
    node_id = config.SERVER_ID
    now_iso = datetime.now(config.TZ).isoformat()

    with UpstreamDao() as upstream_dao, UpstreamStatesDao() as states_dao:
        upstreams_resp = upstream_dao.get_all()
        upstreams = (
            upstreams_resp.get("data", [])
            if isinstance(upstreams_resp, dict)
            else (upstreams_resp or [])
        )

        for u in upstreams:
            if not isinstance(u, dict):
                continue
            u_type = (u.get("type") or "backend").lower()
            if u_type != "backend":
                continue

            u_id = u.get("_id")
            if not u_id:
                continue

            targets = u.get("targets") or []
            targets_status = []
            conn_timeout = u.get("conn_timeout") or 2

            for t in targets:
                if not isinstance(t, dict):
                    continue
                host = t.get("host")
                port = t.get("port")
                if not host or not port:
                    continue

                endpoint = f"{host}:{port}"
                start_time = time.time()
                is_healthy = False
                error_msg = None

                try:
                    with socket.create_connection(
                        (host, int(port)), timeout=float(conn_timeout)
                    ):
                        is_healthy = True
                except Exception as e:
                    is_healthy = False
                    error_msg = str(e)

                latency_ms = round((time.time() - start_time) * 1000, 2)
                targets_status.append(
                    {
                        "host": host,
                        "port": port,
                        "endpoint": endpoint,
                        "healthy": is_healthy,
                        "latency_ms": latency_ms,
                        "error": error_msg,
                    }
                )

            total_targets = len(targets_status)
            healthy_targets = sum(1 for t in targets_status if t.get("healthy"))
            if total_targets == 0:
                node_healthy = "invalid"
            elif healthy_targets == total_targets:
                node_healthy = "healthy"
            elif healthy_targets == 0:
                node_healthy = "unhealthy"
            else:
                node_healthy = "partially_healthy"

            state_record = {
                "node_id": node_id,
                "upstream_id": int(u_id),
                "healthy": node_healthy,
                "last_check": now_iso,
                "targets": targets_status,
            }
            states_dao.register_state(node_id, int(u_id), state_record)


def update_main_config(force: bool = False):
    """Applies configuration in background thread when ConfigDao SCN differs from latest ConfigBackupDao SCN, or when forced."""
    with ConfigDao() as config_dao, ConfigBackupDao() as backup_dao:
        active_scn = config_dao.get_active_scn()
        latest_backup = backup_dao.get_latest()
        backup_scn = latest_backup.get("scn") if latest_backup else None

    if force or not latest_backup or active_scn != backup_scn:
        logger.info(
            f"Configuration change detected (active_scn={active_scn}, backup_scn={backup_scn}, force={force}). Rebuilding config..."
        )
        conf = c_builder.get_config()

        if latest_backup and "data" in latest_backup:
            try:
                old_data = latest_backup["data"]
                if isinstance(old_data, str):
                    old_data = json.loads(old_data)
                elif not isinstance(old_data, dict):
                    old_data = {}

                deepdiff_res = compute_deepdiff(old_data, conf)
                if deepdiff_res.get("changes"):
                    change_lines = []
                    for ch in deepdiff_res["changes"][:20]:
                        line = f"  • [{ch['type'].upper()}] {ch['human_path']}"
                        if ch["type"] == "changed":
                            line += f": {ch.get('old_value')} ➔ {ch.get('new_value')}"
                        change_lines.append(line)
            except Exception as ex:
                logger.warning(f"Could not calculate configuration diff: {ex}")
        else:
            logger.info("Configuration baseline created (no previous backup found).")

        val = c_admin.validate(conf)
        if val and val.get("status") == "ok":
            cst = c_admin.apply(val["scn"])
            if cst and cst.get("status") == "ok":
                logger.info(f"Main config applied successfully: {cst.get('scn')}")
                return cst.get("scn")
    return None


def install():
    """Initializes NXGuard database schema and indexes SecLanguage rules."""
    logger.info("Installing NXGuard")
    os.makedirs(config.DB_PATH, exist_ok=True)
    db_file = os.path.join(config.DB_PATH, "app.duckdb")
    DuckDAO.close_database(db_file)
    if os.path.exists(db_file):
        try:
            os.remove(db_file)
        except Exception as e:
            logger.warning(f"Failed to remove existing database file {db_file}: {e}")
    c_builder.create_db()
    seclang_indexer.index()


def renew_certificates():
    with CertificateDao() as dao_c:
        crt_c1 = 0
        crt_c2 = 0
        certificates = dao_c.get_all()["data"]
        for cert in certificates:
            if cert["provider"] in ["SELF", "MANAGED"]:
                renew_date = datetime.now() + timedelta(days=config.CERTIFICATE_RENEW)
                renew_date = replace_tz(renew_date)
                if cert["force_renew"] or replace_tz(cert["not_after"]) < renew_date:
                    try:
                        if "MANAGED" in cert["provider"]:
                            AcmeTool.renew_lets(cert)
                            crt_c2 += 1
                        if "SELF" in cert["provider"]:
                            AcmeTool.renew_self(cert)
                            crt_c1 += 1
                    except Exception as e:
                        stack_trace = traceback.format_exc()
                        logger.error(f"{e}, {stack_trace}")

    AcmeTool.clean_expired_challenges()
    if crt_c1 > 0 or crt_c2 > 0:
        logger.info(
            f"{crt_c1} SELF certificates renewed, {crt_c2} MANAGED certificates renewed"
        )
        return update_main_config(force=True)
    return None


def prune_config_history() -> None:
    """Daily task to prune configuration history exceeding retain_versions, consolidating a baseline."""
    try:
        with ConfigAuditService() as audit_service:
            res = audit_service.consolidate_and_prune_history()
            logger.info(f"Daily config history prune completed: {res.get('message')}")
    except Exception as ex:
        logger.error(f"Error in daily config history prune: {ex}")
