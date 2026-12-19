import json
import os
import threading
import time
import traceback
from datetime import datetime, timedelta
from functools import lru_cache
from typing import Any, Dict, List, Optional

import msgpack

from api.middleware.logging_manager import logger

from api.repository.config_repository import ConfigDao
from api.repository.transaction_repository import TransactionDao
from api.repository.upstream_repository import NodeStatusDao
from api.services.elasticsearch_service import ElasticsearchService
from api.tools.http_parse_tool import (
    parse_agent as _parse_agent,
    parse_headers as _parse_headers,
    resolve_status_code as _resolve_status_code,
)
from api.tools.network_tool import _is_ip
from api.tools.type_parse_tool import (
    parse_logtime as _parse_logtime,
    to_float as _to_float,
    to_int as _to_int,
)
from config import (
    SCORE_REGEX,
    SEVERITY_WEIGHTS,
    SERVER_ID,
    TZ,
)


class LogParserTool:
    """High-performance log parsing, normalization, file watching, and correlation tool."""

    # =========================================================================
    # 1. Parsing and Normalization
    # =========================================================================

    @classmethod
    def error_log(cls, line: str):
        """Processes raw error log lines."""
        return line

    @classmethod
    def access_log(cls, line: str) -> Optional[Dict[str, Any]]:
        """Parses a line containing Nginx access log JSON."""
        line = line.strip()
        if not line:
            return None
        try:
            dto = json.loads(line)
        except Exception:
            return None
        if not isinstance(dto, dict):
            return None

        try:
            remote_ip = dto.get("remote_addr", "")
            server_addr = dto.get("server_addr", "")
            geoip_raw = dto.get("geoip")
            if isinstance(geoip_raw, dict):
                geoip_dto = dict(geoip_raw)
            elif isinstance(geoip_raw, str):
                geoip_dto = {"country_code": geoip_raw}
            else:
                geoip_dto = {}

            country_code = (
                geoip_dto.get("country_code") or dto.get("country_code") or "--"
            )
            if country_code in ("None", "null", ""):
                country_code = "--"

            geoip_action = geoip_dto.get("action") or "allowed"
            geoip_obj = {
                "action": geoip_action,
                "country_code": country_code,
            }

            clean_remote_ip = remote_ip if _is_ip(remote_ip) else None

            status_code = _to_int(dto.get("status", 200), 200)

            service_val = dto.get("service")
            service_obj = (
                {"_id": str(service_val), "name": str(service_val)}
                if service_val and service_val != "-"
                else None
            )

            route_name = dto.get("route") or "-"

            upstream_val = dto.get("upstream")
            upstream_obj = (
                upstream_val
                if isinstance(upstream_val, dict)
                and upstream_val.get("name") not in (None, "-")
                else None
            )

            sensor_val = dto.get("sensor")
            sensor_obj = (
                sensor_val
                if isinstance(sensor_val, dict)
                and sensor_val.get("name") not in (None, "-")
                else None
            )

            rate_limit_raw = dto.get("rate_limit")
            if isinstance(rate_limit_raw, dict):
                rate_limit_dto = dict(rate_limit_raw)
            elif isinstance(rate_limit_raw, str):
                rate_limit_dto = {"action": rate_limit_raw}
            else:
                rate_limit_dto = {}

            rate_limit_action = rate_limit_dto.get("action") or "allowed"
            rate_limit_obj = {
                "action": rate_limit_action,
            }

            reputation_raw = dto.get("reputation")
            if isinstance(reputation_raw, dict):
                reputation_dto = dict(reputation_raw)
            else:
                reputation_dto = {}

            rbl_action = reputation_dto.get("action") or "allowed"
            trusted_val = reputation_dto.get("trusted", dto.get("trusted"))
            if isinstance(trusted_val, str):
                trusted_bool = trusted_val.lower() == "true"
            else:
                trusted_bool = bool(trusted_val) if trusted_val is not None else False

            reasons_val = reputation_dto.get("reasons", dto.get("reasons"))
            if reasons_val in ("null", "None", None, ""):
                reasons_val = []
            elif isinstance(reasons_val, str):
                try:
                    reasons_val = json.loads(reasons_val)
                except Exception:
                    reasons_val = [reasons_val]

            rep_score = _to_int(reputation_dto.get("score", dto.get("score", 0)), 0)

            reputation_obj = {
                "action": rbl_action,
                "trusted": trusted_bool,
                "reasons": reasons_val,
                "score": rep_score,
            }
            score = rep_score

            host_header = dto.get("host", "")
            host_name = host_header.split(":")[0] if host_header else ""
            dest_ip = None
            if _is_ip(server_addr):
                dest_ip = server_addr
            elif host_header:
                possible_ip = host_name
                if _is_ip(possible_ip):
                    dest_ip = possible_ip

            req_method = dto.get("method") or "GET"
            req_uri = ""
            if dto.get("request_line"):
                req_parts = dto["request_line"].strip().split()
                if len(req_parts) > 1:
                    req_uri = req_parts[1]
                if not dto.get("method") and req_parts:
                    req_method = req_parts[0]

            blocked_by = dto.get("blocked_by")
            action = _resolve_status_code(status_code)

            return {
                "logtime": _parse_logtime(dto.get("time")),
                "unique_id": dto.get("uniqueid") or dto.get("unique_id"),
                "server_id": dto.get("server_id") or SERVER_ID,
                "service": service_obj,
                "route_name": route_name,
                "upstream": upstream_obj,
                "sensor": sensor_obj,
                "action": action,
                "blocked_by": blocked_by or "none",
                "rate_limit": rate_limit_obj,
                "geoip": geoip_obj,
                "reputation": reputation_obj,
                "ipxa": dto.get("ipxa", ""),
                "mtls": (
                    dto.get("mtls", {}) if isinstance(dto.get("mtls"), dict) else {}
                ),
                "score": score,
                "user_agent": _parse_agent(dto.get("user_agent", "")),
                "source": {
                    "ip": clean_remote_ip,
                    "port": _to_int(dto.get("remote_port", 0)),
                },
                "destination": {
                    "ip": dest_ip,
                    "port": _to_int(dto.get("server_port", 443), 443),
                    "host": host_name,
                },
                "http": {
                    "duration": _to_float(dto.get("duration", 0.0)),
                    "uht": _to_float(dto.get("uht", 0.0)),
                    "urt": _to_float(dto.get("urt", 0.0)),
                    "referer": dto.get("referer", ""),
                    "request_line": dto.get("request_line", ""),
                    "request": {
                        "method": req_method,
                        "uri": req_uri,
                        "bytes": _to_int(dto.get("bytes_in", 0)),
                    },
                    "response": {
                        "status_code": status_code,
                        "bytes": _to_int(dto.get("bytes_out", 0)),
                    },
                },
                "_expect_audit": bool(
                    status_code >= 500 or (400 <= status_code < 500 and status_code != 404)
                ),
            }
        except Exception as e:
            logger.error(f"Error parsing access log item: {e}")
            return None

    @classmethod
    def access_row(cls, row: Any) -> Optional[Dict[str, Any]]:
        """Parses a versioned positional MessagePack access log array."""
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
            clean_remote_ip = remote_ip if _is_ip(remote_ip) else None

            server_addr = row[10] or ""
            host_header = row[8] or ""
            host_name = host_header.split(":")[0] if host_header else ""
            dest_ip = None
            if _is_ip(server_addr):
                dest_ip = server_addr
            elif host_name and _is_ip(host_name):
                dest_ip = host_name

            request_line = row[13] or ""
            req_method = row[14] or "GET"
            req_uri = ""
            if request_line:
                req_parts = request_line.strip().split()
                if len(req_parts) > 1:
                    req_uri = req_parts[1]
                if not row[14] and req_parts:
                    req_method = req_parts[0]

            status_code = _to_int(row[15], 200)
            trusted_val = row[32]
            if isinstance(trusted_val, str):
                trusted_bool = trusted_val.lower() == "true"
            else:
                trusted_bool = bool(trusted_val) if trusted_val is not None else False

            reasons_val = row[33]
            if isinstance(reasons_val, list):
                reasons_list = reasons_val
            elif isinstance(reasons_val, dict):
                reasons_list = [] if not reasons_val else [reasons_val]
            elif reasons_val in ("null", "None", None, ""):
                reasons_list = []
            elif isinstance(reasons_val, str):
                try:
                    decoded_reasons = json.loads(reasons_val)
                    reasons_list = (
                        decoded_reasons
                        if isinstance(decoded_reasons, list)
                        else [decoded_reasons]
                    )
                except Exception:
                    reasons_list = [reasons_val]
            else:
                reasons_list = [reasons_val]

            rep_score = _to_int(row[30], 0)
            service_val = row[3]
            service_obj = (
                {"_id": str(service_val), "name": str(service_val)}
                if service_val and service_val != "-"
                else None
            )
            monitor_only = bool(row[37]) if len(row) >= 38 else False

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
                    "reasons": reasons_list,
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
                    "ip": clean_remote_ip,
                    "port": _to_int(row[11], 0),
                },
                "destination": {
                    "ip": dest_ip,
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
                "_expect_audit": bool(
                    monitor_only
                    or status_code >= 500
                    or (400 <= status_code < 500 and status_code != 404)
                ),
            }
        except Exception as e:
            logger.error(f"Error parsing access log row: {e}")
            return None

    @classmethod
    def audit_log(cls, line: str) -> Optional[Dict[str, Any]]:
        """Parses a line containing ModSecurity audit log JSON."""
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
            trn_server_id = trn.get("server_id") or SERVER_ID
            unique_id = trn.get("unique_id") or trn.get("uniqueid")

            record = {
                "logtime": _parse_logtime(trn.get("time_stamp")),
                "server_id": trn_server_id,
                "unique_id": unique_id,
                "destination": {
                    "ip": trn.get("host_ip", ""),
                    "port": _to_int(trn.get("host_port", 443), 443),
                },
                "source": {
                    "ip": trn.get("client_ip", ""),
                    "port": _to_int(trn.get("client_port", 0), 0),
                },
            }

            http = {}
            if "request" in trn:
                request_raw = trn.pop("request")
                http["version"] = str(request_raw.get("http_version", "1.1"))
                req_obj: Dict[str, Any] = {
                    "method": str(request_raw.get("method", "GET")),
                    "uri": str(request_raw.get("uri", "")),
                    "headers": _parse_headers(request_raw.get("headers", {})),
                }
                if "body" in request_raw and request_raw["body"] is not None:
                    req_obj["body"] = request_raw["body"]
                if "files" in request_raw and request_raw["files"] is not None:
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
                if "body" in response_raw and response_raw["body"] is not None:
                    resp_obj["body"] = response_raw["body"]
                http["response"] = resp_obj
                action = _resolve_status_code(status_code)
            record.update({"http": http, "action": action})

            audit = {}
            if "producer" in trn:
                producer_raw = trn.pop("producer")
                audit.update(
                    {
                        "engine": producer_raw.get("modsecurity", ""),
                        "connector": producer_raw.get("connector", ""),
                        "mode": producer_raw.get("secrules_engine", ""),
                        "components": producer_raw.get("components", []),
                        "rulesets": producer_raw.get("rulesets", []),
                    }
                )

            if "messages" in trn:
                messages_raw = trn.pop("messages") or []
                messages = []
                for m in messages_raw:
                    d = m.get("details", {}) if isinstance(m, dict) else {}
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

                    if rule_id in ("949110", "959100", "980130", "99"):
                        data_str = str(d.get("data") or m.get("message") or "")
                        score_match = SCORE_REGEX.search(data_str)
                        if score_match:
                            try:
                                record["score"] = max(
                                    record.get("score", 0),
                                    int(score_match.group(1)),
                                )
                            except (ValueError, TypeError):
                                pass
                        elif data_str.isdigit():
                            record["score"] = max(record.get("score", 0), int(data_str))

                    messages.append(msg)

                audit["messages"] = messages

                if "score" not in record and messages:
                    record["score"] = sum(
                        SEVERITY_WEIGHTS.get(str(m.get("severity") or ""), 0)
                        for m in messages
                    )

            # Part H/J/K additional fields from ModSecurity JSON audit log
            if "stopwatch" in trn and isinstance(trn["stopwatch"], dict):
                audit["stopwatch"] = trn.pop("stopwatch")

            if "is_interrupted" in trn:
                audit["is_interrupted"] = bool(trn.pop("is_interrupted"))

            for extra_audit_key in ("matched_rules", "error_messages", "handler", "server"):
                if extra_audit_key in trn and trn[extra_audit_key] is not None:
                    audit[extra_audit_key] = trn.pop(extra_audit_key)

            if "files" in trn and trn["files"] is not None:
                top_files = trn.pop("files")
                if "request" in http and not http["request"].get("files"):
                    http["request"]["files"] = top_files
                else:
                    audit["files"] = top_files

            record.update({"audit": audit})
            return record
        except Exception as e:
            logger.error(f"Error parsing audit log item: {e}")
            return None

    # =========================================================================
    # 2. File Ingestion and Tailing
    # =========================================================================

    @classmethod
    def follow_file(cls, file_path: str, log_type: str, cache):
        """Continuously tails a log file with rotation draining and line batching."""
        cur_thread = threading.current_thread()
        setattr(cur_thread, "active", True)
        logger.info(f"Starting continuous watcher on {file_path} for {log_type}")
        initial_file_existed = os.path.exists(file_path)
        initial_open = True

        while getattr(cur_thread, "active", True):
            if not os.path.exists(file_path):
                time.sleep(1)
                continue

            try:
                with open(file_path, "r", encoding="utf-8", errors="replace") as file:
                    if initial_open:
                        if initial_file_existed:
                            file.seek(0, os.SEEK_END)
                        initial_open = False
                    buffer = ""
                    last_ino = os.fstat(file.fileno()).st_ino
                    last_check = time.time()

                    while getattr(cur_thread, "active", True):
                        raw_lines = file.readlines(65536)
                        if raw_lines:
                            if buffer:
                                raw_lines[0] = buffer + raw_lines[0]
                                buffer = ""
                            if not raw_lines[-1].endswith("\n"):
                                buffer = raw_lines.pop()
                            batch = [line.strip() for line in raw_lines if line.strip()]
                            if batch:
                                cls._parse_and_cache_lines(log_type, batch, cache)
                            continue

                        now = time.time()
                        if now - last_check >= 0.5:
                            last_check = now
                            try:
                                st = os.stat(file_path)
                                if st.st_ino != last_ino:
                                    logger.info(
                                        f"File {file_path} rotated, draining remaining content"
                                    )
                                    remaining = file.read().splitlines()
                                    if remaining:
                                        cls._parse_and_cache_lines(
                                            log_type,
                                            [
                                                line.strip()
                                                for line in remaining
                                                if line.strip()
                                            ],
                                            cache,
                                        )
                                    break
                                elif file.tell() > st.st_size:
                                    logger.info(
                                        f"File {file_path} truncated, resetting read position"
                                    )
                                    file.seek(0, 0)
                                    buffer = ""
                            except Exception:
                                pass

                        time.sleep(0.4)

            except Exception as e:
                logger.error(f"Continuous tailing exception on {file_path}: {e}")
                time.sleep(1)

        logger.info(f"Continuous watcher on {file_path} stopped")

    @classmethod
    def follow_access_spool(cls, dir_path: str, cache):
        """Continuously ingests atomic MessagePack (.mpk) access spool files from dir_path."""
        cur_thread = threading.current_thread()
        setattr(cur_thread, "active", True)
        logger.info(f"Starting access spool watcher on {dir_path}")
        failed_since: Dict[str, float] = {}

        while getattr(cur_thread, "active", True):
            if not os.path.isdir(dir_path):
                time.sleep(0.5)
                continue

            found_files = False
            try:
                now = time.time()
                with os.scandir(dir_path) as it:
                    mpk_files = sorted(
                        entry.path
                        for entry in it
                        if entry.is_file(follow_symlinks=False)
                        and not entry.name.startswith(".")
                        and entry.name.endswith(".mpk")
                    )

                for full_path in mpk_files:
                    if not getattr(cur_thread, "active", True):
                        break
                    found_files = True
                    batch: List[Dict[str, Any]] = []
                    try:
                        with open(full_path, "rb") as f:
                            unpacker = msgpack.Unpacker(
                                f,
                                raw=False,
                                strict_map_key=False,
                                unicode_errors="replace",
                            )
                            for row in unpacker:
                                parsed = cls.access_row(row)
                                if parsed:
                                    batch.append(parsed)
                                    if len(batch) >= 500:
                                        cls._push_access_batch(cache, batch)
                                        batch = []
                        if batch:
                            cls._push_access_batch(cache, batch)
                        failed_since.pop(full_path, None)
                        try:
                            os.remove(full_path)
                        except OSError:
                            pass
                    except Exception as e:
                        logger.error(f"Error reading access spool file {full_path}: {e}")
                        first_fail = failed_since.setdefault(full_path, now)
                        if now - first_fail > 5.0:
                            failed_since.pop(full_path, None)
                            try:
                                os.remove(full_path)
                            except OSError:
                                pass
            except Exception as e:
                logger.error(f"Access spool watcher exception on {dir_path}: {e}")

            time.sleep(0.02 if found_files else 0.4)

        logger.info(f"Access spool watcher on {dir_path} stopped")

    @classmethod
    def _push_access_batch(cls, cache, batch: List[Dict[str, Any]]) -> None:
        if not batch:
            return
        dropped = cache.push_many("ACCESS", batch)
        if dropped > 0:
            logger.warning(f"LogCache overflow (ACCESS): dropped {dropped} oldest records")

    @classmethod
    def _push_audit_batch(cls, cache, batch: List[Dict[str, Any]]) -> None:
        if not batch:
            return
        dropped = cache.push_many("AUDIT", batch)
        if dropped > 0:
            logger.warning(f"LogCache overflow (AUDIT): dropped {dropped} oldest records")

    @classmethod
    def follow_audit_dir(cls, dir_path: str, cache):
        """Continuously ingests ModSecurity Concurrent JSON audit files from dir_path."""
        cur_thread = threading.current_thread()
        setattr(cur_thread, "active", True)
        logger.info(f"Starting concurrent audit watcher on {dir_path}")
        failed_since: Dict[str, float] = {}

        while getattr(cur_thread, "active", True):
            if not os.path.isdir(dir_path):
                time.sleep(0.5)
                continue

            found_files = False
            batch: List[Dict[str, Any]] = []
            try:
                now = time.time()
                for dirpath, _dirnames, filenames in os.walk(dir_path, topdown=False):
                    if not getattr(cur_thread, "active", True):
                        break
                    for fname in filenames:
                        found_files = True
                        full_path = os.path.join(dirpath, fname)
                        try:
                            with open(full_path, "r", encoding="utf-8", errors="replace") as f:
                                content = f.read()
                        except OSError:
                            continue

                        parsed = cls.audit_log(content)
                        if parsed:
                            if isinstance(parsed, list):
                                batch.extend(parsed)
                            else:
                                batch.append(parsed)
                            failed_since.pop(full_path, None)
                            try:
                                os.remove(full_path)
                            except OSError:
                                pass
                            if len(batch) >= 250:
                                cls._push_audit_batch(cache, batch)
                                batch = []
                        else:
                            first_fail = failed_since.setdefault(full_path, now)
                            if now - first_fail > 5.0:
                                failed_since.pop(full_path, None)
                                try:
                                    os.remove(full_path)
                                except OSError:
                                    pass

                    if dirpath != dir_path:
                        try:
                            if not os.listdir(dirpath) and now - os.path.getmtime(dirpath) > 120:
                                os.rmdir(dirpath)
                        except OSError:
                            pass

                if batch:
                    cls._push_audit_batch(cache, batch)
            except Exception as e:
                logger.error(f"Concurrent audit watcher exception on {dir_path}: {e}")

            time.sleep(0.02 if found_files else 0.15)

        logger.info(f"Concurrent audit watcher on {dir_path} stopped")

    @classmethod
    def follow_audit_root(cls, root_dir: str, cache):
        """Continuously ingests ModSecurity Concurrent JSON audit files across all service subdirectories."""
        cur_thread = threading.current_thread()
        setattr(cur_thread, "active", True)
        logger.info(f"Starting concurrent audit root watcher on {root_dir}")
        failed_since: Dict[str, float] = {}

        while getattr(cur_thread, "active", True):
            if not os.path.isdir(root_dir):
                time.sleep(0.5)
                continue

            found_files = False
            batch: List[Dict[str, Any]] = []
            try:
                now = time.time()
                with os.scandir(root_dir) as root_entries:
                    svc_entries = [
                        entry for entry in root_entries
                        if entry.is_dir(follow_symlinks=False)
                    ]

                for svc_entry in svc_entries:
                    if not getattr(cur_thread, "active", True):
                        break
                    svc_dir = svc_entry.path
                    svc_name = svc_entry.name
                    try:
                        with os.scandir(svc_dir) as it:
                            if next(it, None) is None:
                                continue
                    except OSError:
                        continue

                    for dirpath, _dirnames, filenames in os.walk(svc_dir, topdown=False):
                        if not getattr(cur_thread, "active", True):
                            break
                        for fname in filenames:
                            found_files = True
                            full_path = os.path.join(dirpath, fname)
                            try:
                                with open(full_path, "r", encoding="utf-8", errors="replace") as f:
                                    content = f.read()
                            except OSError:
                                continue

                            parsed = cls.audit_log(content)
                            if parsed:
                                items = parsed if isinstance(parsed, list) else [parsed]
                                for rec in items:
                                    if isinstance(rec, dict):
                                        rec["_service_hint"] = svc_name
                                batch.extend(items)
                                failed_since.pop(full_path, None)
                                try:
                                    os.remove(full_path)
                                except OSError:
                                    pass
                                if len(batch) >= 250:
                                    cls._push_audit_batch(cache, batch)
                                    batch = []
                            else:
                                first_fail = failed_since.setdefault(full_path, now)
                                if now - first_fail > 5.0:
                                    failed_since.pop(full_path, None)
                                    try:
                                        os.remove(full_path)
                                    except OSError:
                                        pass

                        if dirpath != svc_dir:
                            try:
                                if not os.listdir(dirpath) and now - os.path.getmtime(dirpath) > 120:
                                    os.rmdir(dirpath)
                            except OSError:
                                pass

                if batch:
                    cls._push_audit_batch(cache, batch)
            except Exception as e:
                logger.error(f"Concurrent audit root watcher exception on {root_dir}: {e}")

            time.sleep(0.02 if found_files else 0.5)

        logger.info(f"Concurrent audit root watcher on {root_dir} stopped")

    @classmethod
    def _parse_and_cache_lines(cls, log_type: str, lines: List[str], cache):
        """Parses a batch of lines and updates the shared memory cache atomically."""
        parser = {
            "ACCESS": cls.access_log,
            "AUDIT": cls.audit_log,
            "ERROR": cls.error_log,
        }.get(log_type)

        if not parser:
            return

        all_records = []
        for line in lines:
            try:
                r = parser(line)
                if r:
                    if isinstance(r, list):
                        all_records.extend(r)
                    else:
                        all_records.append(r)
            except Exception as e:
                logger.error(f"Error parsing {log_type} line: {e}")

        if all_records:
            dropped = cache.push_many(log_type, all_records)
            if dropped > 0:
                logger.warning(
                    f"LogCache overflow ({log_type}): dropped {dropped} oldest records"
                )

    # =========================================================================
    # 3. Correlation and Merging
    # =========================================================================

    @classmethod
    def merge_transactions(cls, service_name: str, cache):
        """Worker thread correlating access and audit logs by unique_id into transactions."""
        cur_thread = threading.current_thread()
        setattr(cur_thread, "active", True)
        logger.info(f"Start merge transaction for {service_name}")

        default_service = None if service_name == "global" else cls._get_service_info(service_name)
        pending_access: Dict[str, tuple[Dict[str, Any], int]] = {}
        pending_audit: Dict[str, tuple[Dict[str, Any], int]] = {}
        logging_mode, logging_conf = "local", None
        last_config_check = 0.0

        while getattr(cur_thread, "active", True):
            now = time.time()
            if now - last_config_check >= 5.0:
                logging_mode, logging_conf = cls._get_logging_config()
                last_config_check = now

            access_records = cache.drain("ACCESS", max_items=2500)
            audit_records = cache.drain("AUDIT", max_items=2500)

            try:
                merged_records = []
                if access_records or audit_records:
                    logger.debug(
                        f"[{service_name}] Ingesting Access: {len(access_records)}, Audit: {len(audit_records)}"
                    )

                cls._correlate(
                    access_records,
                    audit_records,
                    pending_access,
                    pending_audit,
                    merged_records,
                    default_service=default_service,
                    max_retries=6,
                )

                if merged_records:
                    cls._flush_merged(
                        merged_records, service_name, logging_mode, logging_conf
                    )

            except Exception as e:
                logger.error(
                    f"Error merging transactions for {service_name}: {e} {traceback.format_exc()}"
                )

            if not cache.has_data():
                wait_timeout = 0.25 if (pending_access or pending_audit) else 1.5
                cache.wait_for_data(timeout=wait_timeout)

        # Graceful final flush upon thread exit
        try:
            final_records = (
                [
                    cls._combine(acc, None, default_service)
                    for acc in cache.drain_all("ACCESS")
                ]
                + [
                    cls._combine(None, aud, default_service)
                    for aud in cache.drain_all("AUDIT")
                ]
                + [
                    cls._combine(acc, None, default_service)
                    for acc, _ in pending_access.values()
                ]
                + [
                    cls._combine(None, aud, default_service)
                    for aud, _ in pending_audit.values()
                ]
            )
            pending_access.clear()
            pending_audit.clear()

            if final_records:
                cls._flush_merged(
                    final_records, service_name, logging_mode, logging_conf
                )
        except Exception as e:
            logger.error(
                f"Error during final transaction flush for {service_name}: {e}"
            )

        logger.info(f"Merge transaction stopped for {service_name}")

    @classmethod
    def _correlate(
        cls,
        access_records: List[Dict[str, Any]],
        audit_records: List[Dict[str, Any]],
        pending_access: Dict[str, tuple[Dict[str, Any], int]],
        pending_audit: Dict[str, tuple[Dict[str, Any], int]],
        merged_records: List[Dict[str, Any]],
        default_service: Optional[Dict[str, str]] = None,
        max_retries: int = 6,
    ):
        """Correlates access and audit logs, increments retry counter, and flushes items exceeding max_retries."""
        for acc in access_records:
            expect_audit = acc.pop("_expect_audit", True)
            uid = acc.get("unique_id")
            if not uid:
                merged_records.append(cls._combine(acc, None, default_service))
            elif uid in pending_audit:
                aud, _ = pending_audit.pop(uid)
                merged_records.append(cls._combine(acc, aud, default_service))
            elif not expect_audit:
                merged_records.append(cls._combine(acc, None, default_service))
            else:
                pending_access[uid] = (acc, 0)

        for aud in audit_records:
            uid = aud.get("unique_id")
            if not uid:
                merged_records.append(cls._combine(None, aud, default_service))
            elif uid in pending_access:
                acc, _ = pending_access.pop(uid)
                merged_records.append(cls._combine(acc, aud, default_service))
            else:
                pending_audit[uid] = (aud, 0)

        for pending_dict, is_access in ((pending_access, True), (pending_audit, False)):
            for uid, (rec, count) in list(pending_dict.items()):
                new_count = count + 1
                if new_count > max_retries:
                    pending_dict.pop(uid)
                    merged_records.append(
                        cls._combine(rec, None, default_service)
                        if is_access
                        else cls._combine(None, rec, default_service)
                    )
                else:
                    pending_dict[uid] = (rec, new_count)

    @classmethod
    def _format_standalone_audit(
        cls,
        audit: Dict[str, Any],
        default_service: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        """Formats a standalone audit record into a transaction dictionary."""
        remote_ip = audit.get("source", {}).get("ip", "")
        clean_remote_ip = remote_ip if _is_ip(remote_ip) else None
        dest_ip = audit.get("destination", {}).get("ip", "")
        clean_dest_ip = dest_ip if _is_ip(dest_ip) else None
        status_code = _to_int(
            audit.get("http", {}).get("response", {}).get("status_code"), 200
        )
        action = _resolve_status_code(status_code)

        return {
            "logtime": audit.get("logtime") or datetime.now(),
            "unique_id": audit.get("unique_id", ""),
            "server_id": audit.get("server_id") or SERVER_ID,
            "service": default_service,
            "route_name": "-",
            "upstream": None,
            "sensor": None,
            "action": action,
            "rate_limit": {},
            "geoip": {},
            "reputation": {},
            "mtls": {},
            "score": _to_int(audit.get("score", 0)),
            "user_agent": {"family": "Unknown", "major": 0, "minor": 0},
            "source": {
                "ip": clean_remote_ip,
                "port": _to_int(audit.get("source", {}).get("port", 0)),
            },
            "destination": {
                "ip": clean_dest_ip,
                "port": _to_int(audit.get("destination", {}).get("port", 443), 443),
                "host": "",
            },
            "http": audit.get("http", {}),
            "audit": audit.get("audit", {}),
        }

    @classmethod
    def _merge_audit_http(
        cls, merged: Dict[str, Any], aud_http: Optional[Dict[str, Any]]
    ):
        """Merges HTTP details from audit log into the accumulated transaction record."""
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
            if aud_req.get("method") and not acc_req.get("method"):
                acc_req["method"] = aud_req["method"]
            if aud_req.get("uri") and not acc_req.get("uri"):
                acc_req["uri"] = aud_req["uri"]
            if aud_req.get("body") and not acc_req.get("body"):
                acc_req["body"] = aud_req["body"]
            if aud_req.get("files") and not acc_req.get("files"):
                acc_req["files"] = aud_req["files"]

        aud_resp = aud_http.get("response") or {}
        if aud_resp:
            acc_resp = acc_http.setdefault("response", {})
            if aud_resp.get("headers"):
                acc_resp["headers"] = _parse_headers(aud_resp["headers"])
            if aud_resp.get("status_code") and not acc_resp.get("status_code"):
                acc_resp["status_code"] = _to_int(aud_resp["status_code"], 200)
            if aud_resp.get("body") and not acc_resp.get("body"):
                acc_resp["body"] = aud_resp["body"]

    @classmethod
    def _combine(
        cls,
        access: Optional[Dict[str, Any]],
        audit: Optional[Dict[str, Any]],
        default_service: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        """Combines correlated access and audit records, or formats standalone logs into transactions."""
        audit_copy = dict(audit) if isinstance(audit, dict) else None
        aud_hint = audit_copy.pop("_service_hint", None) if audit_copy is not None else None
        effective_default = cls._get_service_info(aud_hint) if aud_hint else default_service

        if not access:
            return cls._format_standalone_audit(audit_copy, effective_default) if audit_copy else {}

        merged = dict(access)
        merged.pop("_expect_audit", None)
        if not merged.get("service") or not merged["service"].get("name"):
            merged["service"] = effective_default

        if not audit_copy:
            return merged

        if audit_copy.get("destination"):
            aud_dest = audit_copy["destination"]
            if not merged.get("destination", {}).get("ip") and _is_ip(
                aud_dest.get("ip")
            ):
                merged.setdefault("destination", {})["ip"] = aud_dest["ip"]

        if audit_copy.get("audit"):
            merged["audit"] = audit_copy["audit"]

        rbl_score = _to_int(
            (merged.get("reputation") or {}).get("score", merged.get("score", 0)), 0
        )
        modsec_score = _to_int(audit_copy.get("score", 0), 0)
        merged["score"] = rbl_score + modsec_score

        cls._merge_audit_http(merged, audit_copy.get("http"))

        status_code = _to_int(
            merged.get("http", {}).get("response", {}).get("status_code"), 200
        )
        merged["action"] = _resolve_status_code(status_code)

        return merged

    @classmethod
    def _flush_merged(
        cls,
        records: List[Dict[str, Any]],
        service_name: str,
        mode: str,
        conf: Optional[Dict[str, Any]],
    ):
        """Flushes correlated transaction records to DuckDB or Elasticsearch."""
        if not records:
            return
        logger.info(
            f"[{service_name}] Flushing {len(records)} merged transactions to {mode}"
        )
        if mode in ["elasticsearch"]:
            with ElasticsearchService(conf or {}) as es_service:
                es_service.persist_many(records)
        else:
            with TransactionDao() as model:
                try:
                    model.upsert_many_by_unique_id(records)
                except Exception as e:
                    logger.error(f"Error persisting merged transaction batch: {e}")
        logger.debug(
            f"Processed {len(records)} merged transactions for {service_name} (mode: {mode})"
        )

    @staticmethod
    @lru_cache(maxsize=128)
    def _get_service_info(service_name: str) -> Dict[str, str]:
        """Resolves raw service identifier to sanitized service metadata."""
        clean_name = (
            service_name.rsplit("_", 1)[0]
            if ("_" in service_name and service_name.rsplit("_", 1)[1].isdigit())
            else service_name
        )
        return {"_id": service_name, "name": clean_name}

    @classmethod
    def _get_logging_config(cls) -> tuple[str, Optional[Dict[str, Any]]]:
        """Fetches active logging mode and configuration."""
        try:
            with ConfigDao() as config_dao:
                active = config_dao.get_active()
                if active and isinstance(active, dict):
                    logging_conf = active.get("logging") or {}
                    return logging_conf.get("mode", "local"), logging_conf
        except Exception as e:
            logger.debug(f"Error reading logging config: {e}")
        return "local", None

    # =========================================================================
    # 4. Maintenance
    # =========================================================================

    @classmethod
    def clean(cls):
        """Purges expired node statuses and transaction records according to config."""
        now = datetime.now(TZ)
        try:
            with NodeStatusDao() as node_dao, TransactionDao() as trn_dao, ConfigDao() as config_dao:
                node_dao.purge_before_date(now - timedelta(hours=1))
                active = config_dao.get_active()
                purge_config = (active.get("purge") or {}) if active else {}
                if purge_config.get("enabled"):
                    purge_after = _to_int(purge_config.get("purge_after", 30), 30)
                    t_purged = trn_dao.purge_before_date(
                        now - timedelta(days=purge_after)
                    )
                    if t_purged > 0:
                        logger.info(f"Purged {t_purged} transactions")
        except Exception as e:
            logger.error(f"Error during log cleaning / purge: {e}")
