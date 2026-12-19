import json
from typing import Any, Dict, List, Optional, Tuple

from api.middleware.logging_manager import logger
from api.tools.http_parser import (
    parse_agent as _parse_agent,
    parse_headers as _parse_headers,
    resolve_status_code as _resolve_status_code,
)
from api.tools.network_tool import is_ip as _is_ip
from api.tools.type_parser import (
    parse_logtime as _parse_logtime,
    to_float as _to_float,
    to_int as _to_int,
)
from config import SCORE_REGEX, SERVER_ID, SEVERITY_WEIGHTS

_SCORE_RULE_IDS = ("949110", "959100", "980130", "99")
_EXTRA_AUDIT_KEYS = ("matched_rules", "error_messages", "handler", "server")


def _normalize_reasons(reasons_val: Any) -> List[Any]:
    if isinstance(reasons_val, list):
        return reasons_val
    if isinstance(reasons_val, dict):
        return [] if not reasons_val else [reasons_val]
    if reasons_val in ("null", "None", None, ""):
        return []
    if isinstance(reasons_val, str):
        try:
            decoded = json.loads(reasons_val)
            return decoded if isinstance(decoded, list) else [decoded]
        except Exception:
            return [reasons_val]
    return [reasons_val]


def _parse_request_line(request_line: str, method: str) -> Tuple[str, str]:
    req_method = method or "GET"
    req_uri = ""
    if request_line:
        parts = request_line.strip().split()
        if len(parts) > 1:
            req_uri = parts[1]
        if not method and parts:
            req_method = parts[0]
    return req_method, req_uri


def _resolve_dest_ip(server_addr: str, host_name: str) -> Optional[str]:
    if _is_ip(server_addr):
        return server_addr
    if host_name and _is_ip(host_name):
        return host_name
    return None


def parse_access_row(row: Any) -> Optional[Dict[str, Any]]:
    """Parses a versioned positional MessagePack access log array (schema v1)."""
    if not isinstance(row, (list, tuple)) or len(row) < 37 or row[0] != 1:
        return None

    try:
        upstream_name = row[5]
        upstream_obj = (
            {
                "name": upstream_name,
                "target": row[6] or "-",
                "status": row[7] if row[7] is not None else "-",
            }
            if upstream_name not in (None, "-", "")
            else None
        )

        sensor_name = row[25]
        sensor_obj = (
            {
                "_id": row[24] or "-",
                "name": sensor_name,
                "action": row[26] or "allowed",
            }
            if sensor_name not in (None, "-", "")
            else None
        )

        country_code = row[28] or "--"
        if country_code in ("None", "null", ""):
            country_code = "--"

        remote_ip = row[9] or ""
        host_header = row[8] or ""
        host_name = host_header.split(":")[0] if host_header else ""
        request_line = row[13] or ""
        req_method, req_uri = _parse_request_line(request_line, row[14])
        status_code = _to_int(row[15], 200)

        trusted_val = row[32]
        if isinstance(trusted_val, str):
            trusted_bool = trusted_val.lower() == "true"
        else:
            trusted_bool = bool(trusted_val) if trusted_val is not None else False

        rep_score = _to_int(row[30], 0)
        service_val = row[3]
        service_obj = (
            {"_id": str(service_val), "name": str(service_val)}
            if service_val and service_val != "-"
            else None
        )

        return {
            "logtime": _parse_logtime(row[1]),
            "unique_id": row[2],
            "server_id": SERVER_ID,
            "service": service_obj,
            "route_name": row[4] or "-",
            "upstream": upstream_obj,
            "sensor": sensor_obj,
            "action": _resolve_status_code(status_code),
            "blocked_by": row[16] or "none",
            "rate_limit": {"action": row[27] or "allowed"},
            "geoip": {
                "action": row[29] or "allowed",
                "country_code": country_code,
            },
            "reputation": {
                "action": row[31] or "allowed",
                "trusted": trusted_bool,
                "reasons": _normalize_reasons(row[33]),
                "score": rep_score,
            },
            "ipxa": row[36] or "",
            "mtls": {
                "enabled": bool(row[34]),
                "verified": bool(row[35]),
            },
            "score": rep_score,
            "user_agent": _parse_agent(row[23] or ""),
            "source": {
                "ip": remote_ip if _is_ip(remote_ip) else None,
                "port": _to_int(row[11], 0),
            },
            "destination": {
                "ip": _resolve_dest_ip(row[10] or "", host_name),
                "port": _to_int(row[12], 443),
                "host": host_name,
            },
            "http": {
                "duration": _to_float(row[19], 0.0),
                "uht": _to_float(row[20], 0.0),
                "urt": _to_float(row[21], 0.0),
                "referer": row[22] or "",
                "request_line": request_line,
                "request": {
                    "method": req_method,
                    "uri": req_uri,
                    "bytes": _to_int(row[17], 0),
                },
                "response": {
                    "status_code": status_code,
                    "bytes": _to_int(row[18], 0),
                },
            },
            "_expect_audit": bool(sensor_obj is not None),
        }
    except Exception as e:
        logger.error(f"Error parsing access log row: {e}")
        return None


def _parse_audit_http(trn: Dict[str, Any]) -> Tuple[Dict[str, Any], str]:
    http: Dict[str, Any] = {}
    if "request" in trn:
        request_raw = trn.pop("request")
        http["version"] = str(request_raw.get("http_version", "1.1"))
        req_obj: Dict[str, Any] = {
            "method": str(request_raw.get("method", "GET")),
            "uri": str(request_raw.get("uri", "")),
            "headers": _parse_headers(request_raw.get("headers", {})),
        }
        if request_raw.get("body") is not None:
            req_obj["body"] = request_raw["body"]
        if request_raw.get("files") is not None:
            req_obj["files"] = request_raw["files"]
        http["request"] = req_obj

    action = "allowed"
    if "response" in trn:
        response_raw = trn.pop("response")
        status_code = _to_int(response_raw.get("http_code", 200), 200)
        resp_obj: Dict[str, Any] = {
            "status_code": status_code,
            "headers": _parse_headers(response_raw.get("headers", {})),
        }
        if response_raw.get("body") is not None:
            resp_obj["body"] = response_raw["body"]
        http["response"] = resp_obj
        action = _resolve_status_code(status_code)

    return http, action


def _parse_audit_messages(
    messages_raw: List[Any], record: Dict[str, Any]
) -> List[Dict[str, Any]]:
    messages: List[Dict[str, Any]] = []
    for m in messages_raw:
        if not isinstance(m, dict):
            continue
        d = m.get("details") or {}
        rule_id = str(d.get("ruleId") or "")
        msg = {
            "text": m.get("message", ""),
            "message": m.get("message", ""),
            "rule_code": rule_id,
            "ruleId": rule_id,
            "match": d.get("match", ""),
            "reference": d.get("reference", ""),
            "data": d.get("data", ""),
            "severity": str(d.get("severity") or ""),
            "file": d.get("file", ""),
            "lineNumber": str(d.get("lineNumber") or ""),
            "tags": d.get("tags", []),
            "ver": d.get("ver", ""),
            "rev": d.get("rev", ""),
            "maturity": str(d.get("maturity") or ""),
            "accuracy": str(d.get("accuracy") or ""),
        }
        if rule_id in _SCORE_RULE_IDS:
            data_str = str(d.get("data") or m.get("message") or "")
            score_match = SCORE_REGEX.search(data_str)
            if score_match:
                try:
                    record["score"] = max(
                        record.get("score", 0), int(score_match.group(1))
                    )
                except (ValueError, TypeError):
                    pass
            elif data_str.isdigit():
                record["score"] = max(record.get("score", 0), int(data_str))
        messages.append(msg)

    if "score" not in record and messages:
        record["score"] = sum(
            SEVERITY_WEIGHTS.get(str(m.get("severity") or ""), 0) for m in messages
        )
    return messages


def parse_audit_log(line: str) -> Optional[Dict[str, Any]]:
    """Parses a ModSecurity Concurrent JSON audit log entry."""
    line = line.strip()
    if not line:
        return None
    try:
        dto = json.loads(line)
    except Exception:
        return None
    if not isinstance(dto, dict) or "transaction" not in dto:
        return None

    try:
        trn = dto.pop("transaction")
        record: Dict[str, Any] = {
            "logtime": _parse_logtime(trn.get("time_stamp")),
            "server_id": trn.get("server_id") or SERVER_ID,
            "unique_id": trn.get("unique_id") or trn.get("uniqueid"),
            "destination": {
                "ip": trn.get("host_ip", ""),
                "port": _to_int(trn.get("host_port", 443), 443),
            },
            "source": {
                "ip": trn.get("client_ip", ""),
                "port": _to_int(trn.get("client_port", 0), 0),
            },
        }

        http, action = _parse_audit_http(trn)
        record.update({"http": http, "action": action})

        audit: Dict[str, Any] = {}
        if "producer" in trn:
            producer = trn.pop("producer")
            audit.update(
                {
                    "engine": producer.get("modsecurity", ""),
                    "connector": producer.get("connector", ""),
                    "mode": producer.get("secrules_engine", ""),
                    "components": producer.get("components", []),
                    "rulesets": producer.get("rulesets", []),
                }
            )

        if "messages" in trn:
            audit["messages"] = _parse_audit_messages(trn.pop("messages") or [], record)

        if "stopwatch" in trn and isinstance(trn["stopwatch"], dict):
            audit["stopwatch"] = trn.pop("stopwatch")
        if "is_interrupted" in trn:
            audit["is_interrupted"] = bool(trn.pop("is_interrupted"))

        for extra_key in _EXTRA_AUDIT_KEYS:
            if extra_key in trn and trn[extra_key] is not None:
                audit[extra_key] = trn.pop(extra_key)

        if "files" in trn and trn["files"] is not None:
            top_files = trn.pop("files")
            if "request" in http and not http["request"].get("files"):
                http["request"]["files"] = top_files
            else:
                audit["files"] = top_files

        record["audit"] = audit
        return record
    except Exception as e:
        logger.error(f"Error parsing audit log item: {e}")
        return None
