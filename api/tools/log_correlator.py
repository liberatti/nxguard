from datetime import datetime
from functools import lru_cache
import threading
import time
import traceback
from typing import Any, Dict, List, Optional, Tuple

from api.middleware.logging_manager import logger
from api.repository.config_repository import ConfigDao
from api.repository.transaction_repository import TransactionDao
from api.services.elasticsearch_service import ElasticsearchService
from api.tools.http_parser import (
    parse_headers as _parse_headers,
    resolve_status_code as _resolve_status_code,
)
from api.tools.network_tool import is_ip as _is_ip
from api.tools.type_parser import to_int as _to_int
from config import SERVER_ID

_PENDING_TTL = 4.0
_DRAIN_LIMIT = 2500
_CONFIG_POLL_INTERVAL = 5.0


@lru_cache(maxsize=128)
def _get_service_info(service_name: str) -> Dict[str, str]:
    clean_name = (
        service_name.rsplit("_", 1)[0]
        if ("_" in service_name and service_name.rsplit("_", 1)[1].isdigit())
        else service_name
    )
    return {"_id": service_name, "name": clean_name}


def _get_logging_config() -> Tuple[str, Optional[Dict[str, Any]]]:
    try:
        with ConfigDao() as config_dao:
            active = config_dao.get_active()
            if active and isinstance(active, dict):
                logging_conf = active.get("logging") or {}
                return logging_conf.get("mode", "local"), logging_conf
    except Exception as e:
        logger.debug(f"Error reading logging config: {e}")
    return "local", None


def _format_standalone_audit(
    audit: Dict[str, Any],
    default_service: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    remote_ip = audit.get("source", {}).get("ip", "")
    dest_ip = audit.get("destination", {}).get("ip", "")
    status_code = _to_int(
        audit.get("http", {}).get("response", {}).get("status_code"), 200
    )
    return {
        "logtime": audit.get("logtime") or datetime.now(),
        "unique_id": audit.get("unique_id", ""),
        "server_id": audit.get("server_id") or SERVER_ID,
        "service": default_service,
        "route_name": "-",
        "upstream": None,
        "sensor": None,
        "action": _resolve_status_code(status_code),
        "rate_limit": {},
        "geoip": {},
        "reputation": {},
        "mtls": {},
        "score": _to_int(audit.get("score", 0)),
        "user_agent": {"family": "Unknown", "major": 0, "minor": 0},
        "source": {
            "ip": remote_ip if _is_ip(remote_ip) else None,
            "port": _to_int(audit.get("source", {}).get("port", 0)),
        },
        "destination": {
            "ip": dest_ip if _is_ip(dest_ip) else None,
            "port": _to_int(audit.get("destination", {}).get("port", 443), 443),
            "host": "",
        },
        "http": audit.get("http", {}),
        "audit": audit.get("audit", {}),
    }


def _merge_audit_http(merged: Dict[str, Any], aud_http: Optional[Dict[str, Any]]) -> None:
    if not aud_http:
        return
    acc_http = merged.setdefault("http", {})
    if aud_http.get("version") and not acc_http.get("version"):
        acc_http["version"] = aud_http["version"]

    aud_req = aud_http.get("request") or {}
    if aud_req:
        acc_req = acc_http.setdefault("request", {})
        if aud_req.get("headers"):
            acc_req["headers"] = _parse_headers(aud_req["headers"])
        for key in ("method", "uri", "body", "files"):
            if aud_req.get(key) and not acc_req.get(key):
                acc_req[key] = aud_req[key]

    aud_resp = aud_http.get("response") or {}
    if aud_resp:
        acc_resp = acc_http.setdefault("response", {})
        if aud_resp.get("headers"):
            acc_resp["headers"] = _parse_headers(aud_resp["headers"])
        if aud_resp.get("status_code") and not acc_resp.get("status_code"):
            acc_resp["status_code"] = _to_int(aud_resp["status_code"], 200)
        if aud_resp.get("body") and not acc_resp.get("body"):
            acc_resp["body"] = aud_resp["body"]


def combine(
    access: Optional[Dict[str, Any]],
    audit: Optional[Dict[str, Any]],
    default_service: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """Combines correlated access and audit records into one consolidated transaction."""
    audit_copy = dict(audit) if isinstance(audit, dict) else None
    aud_hint = audit_copy.pop("_service_hint", None) if audit_copy is not None else None
    effective_default = _get_service_info(aud_hint) if aud_hint else default_service

    if not access:
        return _format_standalone_audit(audit_copy, effective_default) if audit_copy else {}

    merged = dict(access)
    merged.pop("_expect_audit", None)
    if not merged.get("service") or not merged["service"].get("name"):
        merged["service"] = effective_default

    if not audit_copy:
        return merged

    aud_dest = audit_copy.get("destination") or {}
    if not merged.get("destination", {}).get("ip") and _is_ip(aud_dest.get("ip")):
        merged.setdefault("destination", {})["ip"] = aud_dest["ip"]

    if audit_copy.get("audit"):
        merged["audit"] = audit_copy["audit"]

    rbl_score = _to_int(
        (merged.get("reputation") or {}).get("score", merged.get("score", 0)), 0
    )
    modsec_score = _to_int(audit_copy.get("score", 0), 0)
    merged["score"] = rbl_score + modsec_score

    _merge_audit_http(merged, audit_copy.get("http"))

    status_code = _to_int(
        merged.get("http", {}).get("response", {}).get("status_code"), 200
    )
    merged["action"] = _resolve_status_code(status_code)
    return merged


def correlate(
    access_records: List[Dict[str, Any]],
    audit_records: List[Dict[str, Any]],
    pending_access: Dict[str, Tuple[Dict[str, Any], float]],
    pending_audit: Dict[str, Tuple[Dict[str, Any], float]],
    merged_records: List[Dict[str, Any]],
    default_service: Optional[Dict[str, str]] = None,
    pending_ttl: float = _PENDING_TTL,
    now_mono: Optional[float] = None,
) -> None:
    """Correlates access and audit records in memory and emits consolidated or TTL-expired rows."""
    now = time.monotonic() if now_mono is None else now_mono

    for acc in access_records:
        expect_audit = acc.pop("_expect_audit", True)
        uid = acc.get("unique_id")
        if not uid:
            merged_records.append(combine(acc, None, default_service))
        elif uid in pending_audit:
            aud, _ = pending_audit.pop(uid)
            merged_records.append(combine(acc, aud, default_service))
        elif not expect_audit:
            merged_records.append(combine(acc, None, default_service))
        else:
            pending_access[uid] = (acc, now)

    for aud in audit_records:
        uid = aud.get("unique_id")
        if not uid:
            merged_records.append(combine(None, aud, default_service))
        elif uid in pending_access:
            acc, _ = pending_access.pop(uid)
            merged_records.append(combine(acc, aud, default_service))
        else:
            pending_audit[uid] = (aud, now)

    for pending_dict, is_access in ((pending_access, True), (pending_audit, False)):
        for uid, (rec, arrived_at) in list(pending_dict.items()):
            if now - arrived_at >= pending_ttl:
                pending_dict.pop(uid)
                merged_records.append(
                    combine(rec, None, default_service)
                    if is_access
                    else combine(None, rec, default_service)
                )


def _flush_merged(
    records: List[Dict[str, Any]],
    service_name: str,
    mode: str,
    conf: Optional[Dict[str, Any]],
) -> None:
    if not records:
        return
    logger.info(f"[{service_name}] Flushing {len(records)} merged transactions to {mode}")
    if mode in ("elasticsearch",):
        with ElasticsearchService(conf or {}) as es_service:
            es_service.persist_many(records)
    else:
        with TransactionDao() as model:
            try:
                model.insert_many(records)
            except Exception as e:
                logger.error(f"Error persisting merged transaction batch: {e}")


def merge_transactions(service_name: str, cache) -> None:
    """Worker thread correlating access and audit records by unique_id before insert-only flush."""
    cur_thread = threading.current_thread()
    setattr(cur_thread, "active", True)
    logger.info(f"Start merge transaction for {service_name}")

    default_service = None if service_name == "global" else _get_service_info(service_name)
    pending_access: Dict[str, Tuple[Dict[str, Any], float]] = {}
    pending_audit: Dict[str, Tuple[Dict[str, Any], float]] = {}
    logging_mode, logging_conf = "local", None
    last_config_check = 0.0

    while getattr(cur_thread, "active", True):
        now = time.time()
        if now - last_config_check >= _CONFIG_POLL_INTERVAL:
            logging_mode, logging_conf = _get_logging_config()
            last_config_check = now

        access_records = cache.drain("ACCESS", max_items=_DRAIN_LIMIT)
        audit_records = cache.drain("AUDIT", max_items=_DRAIN_LIMIT)

        try:
            merged_records: List[Dict[str, Any]] = []
            correlate(
                access_records,
                audit_records,
                pending_access,
                pending_audit,
                merged_records,
                default_service=default_service,
                pending_ttl=_PENDING_TTL,
            )
            if merged_records:
                _flush_merged(merged_records, service_name, logging_mode, logging_conf)
        except Exception as e:
            logger.error(
                f"Error merging transactions for {service_name}: {e} {traceback.format_exc()}"
            )

        if not cache.has_data():
            wait_timeout = 0.25 if (pending_access or pending_audit) else 1.5
            cache.wait_for_data(timeout=wait_timeout)

    try:
        final_records: List[Dict[str, Any]] = []
        correlate(
            cache.drain_all("ACCESS"),
            cache.drain_all("AUDIT"),
            pending_access,
            pending_audit,
            final_records,
            default_service=default_service,
            pending_ttl=0.0,
        )
        if final_records:
            _flush_merged(final_records, service_name, logging_mode, logging_conf)
    except Exception as e:
        logger.error(f"Error during final transaction flush for {service_name}: {e}")

    logger.info(f"Merge transaction stopped for {service_name}")
