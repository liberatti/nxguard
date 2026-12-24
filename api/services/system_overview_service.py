from datetime import datetime, timezone
from typing import Any, Dict, List

import requests

import config
import engine.admin as c_admin
from api.middleware.logging_manager import logger
from api.repository.certificate_repository import CertificateDao
from api.repository.config_repository import ChangeDao, ConfigDao
from api.repository.seclang_repository import RuleCategoryDao
from api.repository.sensor_repository import SensorDao
from api.repository.service_repository import ServiceDao
from api.repository.upstream_repository import NodeStatusDao, UpstreamDao, UpstreamStatesDao
from api.services.feed_service import (
    FeedService,
    IpxaAuthError,
    IpxaConfigError,
    IpxaUpstreamError,
)
from engine.elasticsearch.elasticsearch_setup import ElasticsearchSetupService


class SystemOverviewService:
    """Aggregates cluster node health/SCN sync, integration statuses, and gateway counts."""

    def _check_elasticsearch(self, logging_conf: Dict[str, Any]) -> Dict[str, Any]:
        if logging_conf.get("mode") != "elasticsearch":
            return {"status": "disabled"}

        setup = ElasticsearchSetupService(logging_conf=logging_conf)
        url = setup._get_index_url()
        if not url:
            return {"status": "not_configured"}

        try:
            res = requests.get(
                f"{url}/_cluster/health",
                auth=setup._get_auth(),
                timeout=2,
                verify=config.ELASTICSEARCH_SSL_VERIFY,
            )
            if res.status_code in (401, 403):
                return {"status": "auth_error", "url": url}
            if res.status_code == 200:
                body = res.json() or {}
                return {
                    "status": str(body.get("status") or "green").lower(),
                    "url": url,
                    "cluster_name": body.get("cluster_name"),
                    "number_of_nodes": body.get("number_of_nodes"),
                }
            return {"status": "offline", "url": url}
        except Exception as e:
            logger.debug(f"Elasticsearch overview check failed: {e}")
            return {"status": "offline", "url": url}

    def _check_dashboards(self, logging_conf: Dict[str, Any]) -> Dict[str, Any]:
        if logging_conf.get("mode") != "elasticsearch":
            return {"status": "disabled"}

        setup = ElasticsearchSetupService(logging_conf=logging_conf)
        dash_url = setup._get_dashboard_url()
        if not dash_url:
            return {"status": "not_configured"}

        try:
            res = requests.get(
                f"{dash_url}/api/status",
                headers={"kbn-xsrf": "true"},
                auth=setup._get_dashboard_auth(),
                timeout=2,
                verify=config.ELASTICSEARCH_SSL_VERIFY,
            )
            if res.status_code in (401, 403):
                return {"status": "auth_error", "url": dash_url}
            if res.status_code < 500:
                return {"status": "online", "url": dash_url}
            return {"status": "offline", "url": dash_url}
        except Exception as e:
            logger.debug(f"Dashboards overview check failed: {e}")
            return {"status": "offline", "url": dash_url}

    def _check_ipxa(self, ipxa_conf: Dict[str, Any]) -> Dict[str, Any]:
        url = (ipxa_conf.get("url") or "").strip()
        if not url:
            return {"status": "not_configured"}
        if ipxa_conf.get("enabled") is False:
            return {"status": "disabled", "url": url}
        key = (ipxa_conf.get("key") or "").strip()
        try:
            FeedService.test_connection(url, key)
            return {"status": "online", "url": url}
        except IpxaAuthError:
            return {"status": "auth_error", "url": url}
        except (IpxaConfigError, IpxaUpstreamError, Exception):
            return {"status": "offline", "url": url}

    def _check_ai(self, ai_conf: Dict[str, Any]) -> Dict[str, Any]:
        api_key = (ai_conf.get("api_key") or "").strip()
        if not api_key:
            return {"status": "not_configured"}
        return {
            "status": "configured",
            "provider": ai_conf.get("provider") or "gemini",
            "model": ai_conf.get("model") or "",
        }

    @staticmethod
    def _count_rows(dao_cls) -> int:
        try:
            with dao_cls() as dao:
                res = dao._query(
                    f"SELECT COUNT(*) AS total FROM {dao.table_name}", fetch=True
                )
                return int(res[0]["total"]) if res else 0
        except Exception:
            return 0

    @staticmethod
    def _get_services_summary() -> Dict[str, int]:
        try:
            with ServiceDao() as dao:
                res = dao._query(
                    f"SELECT COUNT(*) AS total, COALESCE(SUM(CASE WHEN active THEN 1 ELSE 0 END), 0) AS active_count FROM {dao.table_name}",
                    fetch=True,
                )
                if res:
                    return {
                        "total": int(res[0].get("total") or 0),
                        "active": int(res[0].get("active_count") or 0),
                    }
        except Exception:
            pass
        return {"total": 0, "active": 0}

    @staticmethod
    def _get_upstreams_summary() -> Dict[str, int]:
        total = SystemOverviewService._count_rows(UpstreamDao)
        healthy = 0
        unhealthy = 0
        try:
            with UpstreamStatesDao() as dao:
                rows = dao._query(
                    f"""
                    SELECT upstream_id, healthy
                    FROM {dao.table_name}
                    WHERE (upstream_id, last_check) IN (
                        SELECT upstream_id, MAX(last_check)
                        FROM {dao.table_name}
                        GROUP BY upstream_id
                    )
                    """,
                    fetch=True,
                ) or []
                for row in rows:
                    st = str(row.get("healthy") or "").lower()
                    if st == "healthy":
                        healthy += 1
                    elif st in ("unhealthy", "invalid", "partially_healthy"):
                        unhealthy += 1
        except Exception:
            pass
        return {"total": total, "healthy": healthy, "unhealthy": unhealthy}

    @staticmethod
    def _get_certificates_summary() -> Dict[str, int]:
        valid = 0
        expired = 0
        total = 0
        now_utc = datetime.now(timezone.utc)
        try:
            with CertificateDao() as dao:
                rows = dao._query(f"SELECT not_after FROM {dao.table_name}", fetch=True) or []
                total = len(rows)
                for row in rows:
                    raw_dt = row.get("not_after")
                    if not raw_dt:
                        continue
                    try:
                        dt = datetime.fromisoformat(str(raw_dt).replace("Z", "+00:00"))
                        if dt.tzinfo is None:
                            dt = dt.replace(tzinfo=timezone.utc)
                        if dt > now_utc:
                            valid += 1
                        else:
                            expired += 1
                    except Exception:
                        pass
        except Exception:
            pass
        return {"total": total, "valid": valid, "expired": expired}

    def get_overview(self) -> Dict[str, Any]:
        with ConfigDao() as config_dao:
            active_cfg = config_dao.get_active() or {}
            active_scn = active_cfg.get("active_scn")

        with NodeStatusDao() as node_dao:
            raw_nodes = node_dao.get_active_nodes() or []

        nodes: List[Dict[str, Any]] = []
        for n in raw_nodes:
            raw_id = str(n.get("_id") or "")
            node_id = raw_id[5:] if raw_id.startswith("node:") else raw_id
            node_scn = n.get("scn")
            nodes.append(
                {
                    "node_id": node_id,
                    "role": n.get("role") or ("main" if node_id == config.SERVER_ID else "replica"),
                    "status": n.get("status") or "UNKNOWN",
                    "scn": node_scn,
                    "scn_in_sync": bool(active_scn and node_scn == active_scn),
                    "version": n.get("version") or config.APP_VERSION,
                    "last_check": n.get("last_check"),
                }
            )
        if not any(n["node_id"] == config.SERVER_ID for n in nodes):
            nodes.append(
                {
                    "node_id": config.SERVER_ID,
                    "role": "main",
                    "status": "ACTIVE" if c_admin.is_running() else "STOPPED",
                    "scn": active_scn,
                    "scn_in_sync": bool(active_scn),
                    "version": config.APP_VERSION,
                    "last_check": datetime.now(config.TZ).isoformat(),
                }
            )
        nodes.sort(key=lambda x: (0 if x["role"] == "main" else 1, x["node_id"]))

        with ChangeDao() as change_dao:
            changes = change_dao.get_all()
            pending_list = (
                [c.get("name") for c in changes.get("data", [])]
                if isinstance(changes, dict)
                else []
            )

        logging_conf = active_cfg.get("logging") or {}
        ipxa_conf = active_cfg.get("ipxa") or {}
        ai_conf = active_cfg.get("ai") or {}

        return {
            "active_scn": active_scn,
            "pending_changes": {
                "count": len(pending_list),
                "items": pending_list,
            },
            "nodes": nodes,
            "integrations": {
                "logging_mode": logging_conf.get("mode") or "local",
                "elasticsearch": self._check_elasticsearch(logging_conf),
                "dashboards": self._check_dashboards(logging_conf),
                "ipxa": self._check_ipxa(ipxa_conf),
                "ai": self._check_ai(ai_conf),
            },
            "summary": {
                "services": self._get_services_summary(),
                "upstreams": self._get_upstreams_summary(),
                "sensors": self._count_rows(SensorDao),
                "certificates": self._get_certificates_summary(),
                "rule_categories": self._count_rows(RuleCategoryDao),
            },
        }
