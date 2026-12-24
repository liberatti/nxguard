import ipaddress
import json
import requests
import urllib3
from datetime import datetime
from typing import Dict, Any, Iterator, List, Optional
from marshmallow import Schema, fields

from api.middleware.logging_manager import logger
from api.middleware.repository.schemas.page_meta_schema import PageMetaSchema
from api.middleware.common_utils import replace_tz
from api.repository.config_repository import ConfigDao
from api.model.transaction_model import TransactionSchema
from engine.elasticsearch.elasticsearch_setup import ElasticsearchSetupService
import config

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


class ElasticsearchService:
    """Service for persisting and querying transactions in Elasticsearch."""

    def __init__(self, logging_conf: Optional[Dict[str, Any]] = None):
        self.logging_conf = logging_conf
        if self.logging_conf is None:
            try:
                with ConfigDao() as config_dao:
                    active = config_dao.get_active()
                    if active and isinstance(active, dict):
                        self.logging_conf = active.get("logging") or {}
            except Exception as e:
                logger.error(f"Error fetching config for Elasticsearch: {e}")
                self.logging_conf = {}

        self.setup_service = ElasticsearchSetupService(self.logging_conf)
        self.schema = TransactionSchema()
        page_class = type(
            "pagination",
            (Schema,),
            {
                "metadata": fields.Nested(PageMetaSchema, many=False),
                "data": fields.Nested(TransactionSchema, many=True),
            },
        )
        self.pageSchema = page_class()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        pass

    def _get_index_url(self) -> Optional[str]:
        return self.setup_service._get_index_url()

    def is_configured(self) -> bool:
        return self.setup_service.is_configured()

    def _get_auth(self) -> Optional[tuple]:
        return self.setup_service._get_auth()

    def _get_base_index_prefix(self) -> str:
        return self.setup_service._get_base_index_prefix()

    def get_search_index_pattern(self) -> str:
        """Returns the search index pattern matching all rotated daily indices (e.g. nxguard_trn*)."""
        base_prefix = self._get_base_index_prefix()
        return f"{base_prefix}*"

    def get_target_index(
        self,
        record: Optional[Dict[str, Any]] = None,
        dt: Optional[datetime] = None,
    ) -> str:
        """Computes the target daily rotated index name (e.g. nxguard_trn-2026.09.30)."""
        return self.setup_service.get_target_index(record=record, dt=dt)

    def ensure_structures(self, force: bool = False) -> bool:
        """Provisions index template, daily index, and Kibana dashboard objects via ElasticsearchSetupService."""
        return self.setup_service.ensure_structures(force=force)

    @classmethod
    def _normalize_http_headers(cls, doc: Dict[str, Any]):
        """Normalizes http.request.headers and http.response.headers into [{name, value}] array."""
        if "http" not in doc or not isinstance(doc["http"], dict):
            return
        http_copy = dict(doc["http"])
        for part in ("request", "response"):
            if part in http_copy and isinstance(http_copy[part], dict):
                part_copy = dict(http_copy[part])
                headers = part_copy.get("headers")
                if headers is not None:
                    formatted = []
                    if isinstance(headers, dict):
                        formatted = [
                            {"name": str(k), "value": str(v)}
                            for k, v in headers.items()
                        ]
                    elif isinstance(headers, list):
                        for item in headers:
                            if isinstance(item, dict):
                                val = item.get("value") if "value" in item else item.get("content", "")
                                name = item.get("name")
                                if name is not None:
                                    formatted.append({"name": str(name), "value": str(val)})
                                else:
                                    for k, v in item.items():
                                        formatted.append({"name": str(k), "value": str(v)})
                    elif isinstance(headers, str):
                        try:
                            parsed = json.loads(headers)
                            if isinstance(parsed, dict):
                                formatted = [{"name": str(k), "value": str(v)} for k, v in parsed.items()]
                        except Exception:
                            pass
                    part_copy["headers"] = formatted
                http_copy[part] = part_copy
        doc["http"] = http_copy

    @classmethod
    def _normalize_service_info(cls, doc: Dict[str, Any]):
        if "service" not in doc:
            return
        if isinstance(doc["service"], dict):
            svc = dict(doc["service"])
            svc_id = str(svc.get("_id") or svc.get("id") or svc.get("name") or "")
            if svc_id:
                svc.setdefault("_id", svc_id)
                svc.setdefault("name", svc_id)
            doc["service"] = svc
        elif doc["service"]:
            s = str(doc["service"])
            doc["service"] = {"_id": s, "name": s}

    @classmethod
    def _normalize_route(cls, doc: Dict[str, Any]):
        route_name = (
            doc.get("route_name")
            or (doc.get("route", {}).get("name") if isinstance(doc.get("route"), dict) else None)
            or ""
        )
        if route_name:
            doc["route_name"] = route_name
            if "route" not in doc or not isinstance(doc["route"], dict):
                doc["route"] = {"name": route_name}
            else:
                doc["route"].setdefault("name", route_name)

    @classmethod
    def _normalize_geo(cls, doc: Dict[str, Any]):
        if "geoip" in doc:
            if isinstance(doc["geoip"], str):
                doc["geoip"] = {"action": "", "country_code": doc["geoip"]}
            elif isinstance(doc["geoip"], dict):
                doc["geoip"] = dict(doc["geoip"])
        country_code = (
            doc.get("geoip", {}).get("country_code")
            if isinstance(doc.get("geoip"), dict)
            else None
        )
        if country_code and isinstance(doc.get("source"), dict):
            src_copy = dict(doc["source"])
            geo_copy = dict(src_copy.get("geo") or {}) if isinstance(src_copy.get("geo"), dict) else {}
            if not geo_copy.get("country"):
                geo_copy["country"] = str(country_code)
            src_copy["geo"] = geo_copy
            doc["source"] = src_copy

    @classmethod
    def _normalize_reputation(cls, doc: Dict[str, Any]):
        if "reputation" in doc:
            if isinstance(doc["reputation"], dict):
                rep_obj = dict(doc["reputation"])
                if "score" in rep_obj and rep_obj["score"] is not None:
                    try:
                        rep_obj["score"] = int(rep_obj["score"])
                    except (ValueError, TypeError):
                        pass
                doc["reputation"] = rep_obj
            elif isinstance(doc["reputation"], (int, float)):
                doc["reputation"] = {"action": "", "score": int(doc["reputation"])}

    @classmethod
    def _normalize_hit_blocked_by(cls, doc: Dict[str, Any]):
        if not doc.get("blocked_by") or doc.get("blocked_by") == "none":
            action = doc.get("action")
            http_resp = (
                doc.get("http", {}).get("response", {})
                if isinstance(doc.get("http"), dict)
                else {}
            )
            status_code = http_resp.get("status_code")
            if action == "blocked" or status_code in [403, 429]:
                if status_code == 429:
                    doc["blocked_by"] = "rate_limit"
                elif (
                    isinstance(doc.get("sensor"), dict)
                    and doc.get("sensor", {}).get("action") == "blocked"
                ):
                    doc["blocked_by"] = "sensor"
                elif (
                    isinstance(doc.get("upstream"), dict)
                    and doc.get("upstream", {}).get("status") == 403
                ):
                    doc["blocked_by"] = "upstream"
                elif doc.get("audit") and doc.get("audit", {}).get("messages"):
                    doc["blocked_by"] = "waf"
                elif action == "blocked":
                    doc["blocked_by"] = "waf"

    @classmethod
    def _normalize_ip_fields(cls, doc: Dict[str, Any]):
        """Ensures IP fields are valid IP addresses or None to avoid Elasticsearch mapper_parsing_exception."""
        for path in (("source", "ip"), ("destination", "ip")):
            target = doc
            for p in path[:-1]:
                if isinstance(target, dict):
                    target = target.get(p)
                else:
                    target = None
                    break
            if isinstance(target, dict):
                leaf = path[-1]
                val = target.get(leaf)
                if val and val not in ("-", "--", "None", "null", ""):
                    try:
                        ipaddress.ip_address(str(val).strip())
                        target[leaf] = str(val).strip()
                    except (ValueError, TypeError):
                        target[leaf] = None
                else:
                    target[leaf] = None

    @classmethod
    def _format_doc(cls, record: Dict[str, Any]) -> Dict[str, Any]:
        doc = dict(record)
        doc.pop("_id", None)
        if isinstance(doc.get("logtime"), datetime):
            doc["logtime"] = doc["logtime"].strftime(config.DATETIME_FMT)

        cls._normalize_http_headers(doc)
        cls._normalize_service_info(doc)
        cls._normalize_route(doc)
        cls._normalize_geo(doc)
        cls._normalize_reputation(doc)
        cls._normalize_ip_fields(doc)
        cls._normalize_hit_blocked_by(doc)
        return doc

    def persist(self, record: Dict[str, Any]) -> bool:
        return self.persist_many([record])

    def persist_many(self, records: List[Dict[str, Any]]) -> bool:
        if not records:
            return True

        if not self.is_configured():
            logger.warning("Elasticsearch logging is not configured or missing URL")
            return False

        self.ensure_structures()

        url = self._get_index_url()
        if not url:
            return False
        auth = self._get_auth()

        endpoint = f"{url}/_bulk"
        headers = {"Content-Type": "application/x-ndjson"}

        bulk_lines = []
        for record in records:
            doc = self._format_doc(record)
            target_index = self.get_target_index(record=record)
            action_meta = {"index": {"_index": target_index}}
            uid = doc.get("unique_id")
            if uid and str(uid).strip() not in ("-", "null", "undefined", ""):
                action_meta["index"]["_id"] = str(uid).strip()
            bulk_lines.append(json.dumps(action_meta))
            bulk_lines.append(json.dumps(doc, default=str))

        payload = "\n".join(bulk_lines) + "\n"

        try:
            res = requests.post(
                endpoint,
                data=payload,
                headers=headers,
                auth=auth,
                timeout=5,
                verify=config.ELASTICSEARCH_SSL_VERIFY,
            )
            if res.status_code in (200, 201):
                try:
                    res_data = res.json()
                except Exception:
                    res_data = {}
                if res_data.get("errors"):
                    err_samples = []
                    for item in res_data.get("items", []):
                        for action_res in item.values():
                            if isinstance(action_res, dict) and "error" in action_res:
                                err_samples.append(
                                    f"ID {action_res.get('_id')}: {action_res.get('status')} - {action_res.get('error', {}).get('reason')}"
                                )
                                if len(err_samples) >= 3:
                                    break
                        if len(err_samples) >= 3:
                            break
                    logger.error(
                        f"Elasticsearch bulk flush had errors! Samples: {'; '.join(err_samples)}"
                    )
                    return False
                logger.debug(f"Successfully sent {len(records)} records to Elasticsearch ({endpoint})")
                return True
            logger.error(f"Elasticsearch bulk flush returned status {res.status_code}: {res.text}")
            return False
        except Exception as e:
            logger.error(f"Failed to send logs to remote Elasticsearch ({endpoint}): {e}")
            return False

    @staticmethod
    def _normalize_filters(filters) -> Dict[str, Any]:
        if not filters:
            return {}
        if isinstance(filters, dict):
            return filters
        if isinstance(filters, list):
            merged = {}
            for item in filters:
                if isinstance(item, str):
                    try:
                        parsed = json.loads(item)
                        if isinstance(parsed, dict):
                            merged.update(parsed)
                    except Exception:
                        pass
                elif isinstance(item, dict):
                    merged.update(item)
            return merged
        return {}

    _FIELD_MAP = {
        "server_id": "server_id",
        "action": "action",
        "action.keyword": "action.keyword",
        "blocked_by": "blocked_by",
        "service": "service.name",
        "service_id": "service._id",
        "service._id": "service._id",
        "service.id": "service._id",
        "service.name": "service.name",
        "sensor": "sensor.name",
        "sensor_id": "sensor._id",
        "sensor._id": "sensor._id",
        "sensor.id": "sensor._id",
        "sensor.name": "sensor.name",
        "upstream": "upstream.name",
        "upstream_id": "upstream._id",
        "upstream._id": "upstream._id",
        "upstream.id": "upstream._id",
        "upstream.name": "upstream.name",
        "rbl_status": "reputation.action",
        "reputation.action": "reputation.action",
        "reputation.trusted": "reputation.trusted",
        "reputation.score": "reputation.score",
        "geoip_status": "geoip.action",
        "geoip.action": "geoip.action",
        "audit.mode": "audit.mode",
        "audit.messages.tags": "audit.messages.tags",
        "ipxa": "ipxa",
        "route_name": "route_name",
        "route": "route_name",
        "route.name": "route_name",
        "unique_id": "unique_id",
        "score": "score",
        "limit_req_status": "rate_limit.action",
        "source_ip": "source.ip",
        "source.ip": "source.ip",
        "source_port": "source.port",
        "source.port": "source.port",
        "country": "geoip.country_code",
        "source.geo.country": "geoip.country_code",
        "geoip.country_code": "geoip.country_code",
        "destination_host": "destination.host",
        "destination.host": "destination.host",
        "destination_ip": "destination.ip",
        "destination.ip": "destination.ip",
        "destination_port": "destination.port",
        "destination.port": "destination.port",
        "method": "http.request.method",
        "http_method": "http.request.method",
        "http.request.method": "http.request.method",
        "uri": "http.request.uri",
        "http_uri": "http.request.uri",
        "http.request.uri": "http.request.uri",
        "status": "http.response.status_code",
        "status_code": "http.response.status_code",
        "http.response.status_code": "http.response.status_code",
        "duration": "http.duration",
        "http.duration": "http.duration",
        "rate_limit": "rate_limit.action",
        "rate_limit.action": "rate_limit.action",
        "user_agent": "user_agent.family",
        "user_agent.family": "user_agent.family",
        "mtls_verified": "mtls.verified",
        "mtls.verified": "mtls.verified",
        "mtls.enabled": "mtls.enabled",
        "upstream.status": "upstream.status",
        "http.version": "http.version",
        "reputation.reasons": "reputation.reasons",
    }

    @classmethod
    def _build_query_dsl(cls, dt_start=None, dt_end=None, filters=None) -> Dict[str, Any]:
        must_clauses: List[Dict[str, Any]] = []

        time_range: Dict[str, str] = {}
        if dt_start:
            time_range["gte"] = dt_start.strftime(config.DATETIME_FMT) if hasattr(dt_start, "strftime") else str(dt_start)
        if dt_end:
            time_range["lte"] = dt_end.strftime(config.DATETIME_FMT) if hasattr(dt_end, "strftime") else str(dt_end)
        if time_range:
            must_clauses.append({"range": {"logtime": time_range}})

        filter_dict = cls._normalize_filters(filters)
        for key, val in filter_dict.items():
            if key in ["rule_code", "audit.rule_code", "audit.messages.rule_code"]:
                if isinstance(val, list):
                    rule_vals = [str(v) for v in val]
                    must_clauses.append(
                        {
                            "bool": {
                                "should": [
                                    {"terms": {"audit.messages.rule_code": rule_vals}},
                                    {"terms": {"audit.messages.ruleId": rule_vals}},
                                ]
                            }
                        }
                    )
                else:
                    rule_val = str(val)
                    must_clauses.append(
                        {
                            "bool": {
                                "should": [
                                    {"term": {"audit.messages.rule_code": rule_val}},
                                    {"term": {"audit.messages.ruleId": rule_val}},
                                ]
                            }
                        }
                    )
                continue

            if key.startswith("header.") or key.startswith("http.request.headers."):
                h_name = key.split(".")[-1]
                must_clauses.append(
                    {
                        "nested": {
                            "path": "http.request.headers",
                            "query": {
                                "bool": {
                                    "must": [
                                        {"term": {"http.request.headers.name": h_name}},
                                        {"term": {"http.request.headers.value": str(val)}},
                                    ]
                                }
                            },
                        }
                    }
                )
                continue

            field = cls._FIELD_MAP.get(key, key)
            if isinstance(val, list):
                must_clauses.append({"terms": {field: val}})
            elif isinstance(val, dict):
                for op, op_val in val.items():
                    if op in ["$gte", "$lte", "$gt", "$lt"]:
                        must_clauses.append({"range": {field: {op[1:]: op_val}}})
                    elif op == "$ne":
                        must_clauses.append({"bool": {"must_not": [{"term": {field: op_val}}]}})
                    elif op in ["$like", "$contains"]:
                        pattern = f"*{op_val}*" if not str(op_val).startswith("*") else str(op_val)
                        must_clauses.append({"wildcard": {field: pattern}})
                    elif op == "$in" and isinstance(op_val, list):
                        must_clauses.append({"terms": {field: op_val}})
            elif key in ["uri", "http_uri", "http.request.uri"]:
                pattern = f"*{val}*" if not str(val).startswith("*") else str(val)
                must_clauses.append({"wildcard": {field: pattern}})
            else:
                if field in ("mtls.verified", "mtls.enabled", "reputation.trusted", "audit.is_interrupted") and isinstance(val, str):
                    low = val.strip().lower()
                    if low in ("true", "false"):
                        val = low == "true"
                must_clauses.append({"term": {field: val}})

        return {"bool": {"must": must_clauses}} if must_clauses else {"match_all": {}}

    def get_by_id(self, trn_id: str) -> Optional[Dict[str, Any]]:
        """Retrieves a transaction record by unique_id or internal document ID."""
        if not self.is_configured() or not trn_id:
            return None

        url = self._get_index_url()
        if not url:
            return None
        search_index = self.get_search_index_pattern()

        search_query = {
            "size": 1,
            "query": {
                "bool": {
                    "should": [
                        {"term": {"unique_id": trn_id}},
                        {"term": {"_id": trn_id}},
                    ]
                }
            },
        }

        try:
            res = requests.post(
                f"{url}/{search_index}/_search",
                json=search_query,
                headers={"Content-Type": "application/json"},
                auth=self._get_auth(),
                timeout=5,
                verify=config.ELASTICSEARCH_SSL_VERIFY,
            )
            if res.status_code == 200:
                hits = res.json().get("hits", {}).get("hits", [])
                if hits:
                    source = hits[0].get("_source", {})
                    source["_id"] = hits[0].get("_id")
                    self._normalize_hit_blocked_by(source)
                    return source
        except Exception as e:
            logger.error(f"Error querying Elasticsearch for transaction {trn_id}: {e}")

        return None

    def get_all(
        self,
        pagination: Optional[Dict[str, Any]] = None,
        dt_start=None,
        dt_end=None,
        filters=None,
    ) -> Dict[str, Any]:
        """Queries transactions with filters, pagination, and logtime sorting."""
        if not self.is_configured():
            return {"metadata": pagination or {"total_elements": 0, "page": 1, "per_page": 10}, "data": []}

        url = self._get_index_url()
        if not url:
            return {"metadata": pagination or {"total_elements": 0, "page": 1, "per_page": 10}, "data": []}

        search_index = self.get_search_index_pattern()
        page = pagination.get("page", 1) if pagination else 1
        per_page = pagination.get("per_page", 10) if pagination else 10
        from_idx = (page - 1) * per_page

        search_payload = {
            "from": from_idx,
            "size": per_page,
            "sort": [{"logtime": {"order": "desc"}}],
            "query": self._build_query_dsl(dt_start=dt_start, dt_end=dt_end, filters=filters),
        }

        try:
            res = requests.post(
                f"{url}/{search_index}/_search",
                json=search_payload,
                headers={"Content-Type": "application/json"},
                auth=self._get_auth(),
                timeout=10,
                verify=config.ELASTICSEARCH_SSL_VERIFY,
            )
            if res.status_code == 200:
                data_json = res.json()
                total_val = data_json.get("hits", {}).get("total", {})
                total = total_val.get("value", 0) if isinstance(total_val, dict) else (total_val or 0)
                raw_hits = data_json.get("hits", {}).get("hits", [])
                rows = []
                for hit in raw_hits:
                    src = hit.get("_source", {})
                    src["_id"] = hit.get("_id")
                    self._normalize_hit_blocked_by(src)
                    rows.append(src)

                meta = dict(pagination) if pagination else {"total_elements": total, "page": 1, "per_page": total}
                meta["total_elements"] = total
                return {"metadata": meta, "data": rows}
            logger.error(f"Elasticsearch search returned status {res.status_code}: {res.text}")
        except Exception as e:
            logger.error(f"Error executing Elasticsearch get_all query: {e}")

        meta = pagination or {"total_elements": 0, "page": 1, "per_page": 10}
        meta["total_elements"] = 0
        return {"metadata": meta, "data": []}

    def iter_all(
        self,
        dt_start=None,
        dt_end=None,
        filters=None,
        batch_size: int = 500,
    ) -> Iterator[Dict[str, Any]]:
        """Streams all matching transactions from Elasticsearch using the scroll API."""
        if not self.is_configured():
            return
        url = self._get_index_url()
        if not url:
            return

        search_index = self.get_search_index_pattern()
        search_payload = {
            "size": batch_size,
            "sort": [{"logtime": {"order": "desc"}}],
            "query": self._build_query_dsl(dt_start=dt_start, dt_end=dt_end, filters=filters),
        }

        scroll_id = None
        try:
            res = requests.post(
                f"{url}/{search_index}/_search?scroll=2m",
                json=search_payload,
                headers={"Content-Type": "application/json"},
                auth=self._get_auth(),
                timeout=30,
                verify=config.ELASTICSEARCH_SSL_VERIFY,
            )
            if res.status_code == 404:
                return
            if res.status_code != 200:
                logger.error(f"Elasticsearch export query returned status {res.status_code}: {res.text}")
                raise RuntimeError(f"Elasticsearch export query failed with status {res.status_code}")

            data_json = res.json()
            scroll_id = data_json.get("_scroll_id")
            raw_hits = data_json.get("hits", {}).get("hits", [])

            while raw_hits:
                for hit in raw_hits:
                    src = hit.get("_source", {})
                    src["_id"] = hit.get("_id")
                    self._normalize_hit_blocked_by(src)
                    yield src

                if not scroll_id:
                    break

                scroll_res = requests.post(
                    f"{url}/_search/scroll",
                    json={"scroll": "2m", "scroll_id": scroll_id},
                    headers={"Content-Type": "application/json"},
                    auth=self._get_auth(),
                    timeout=30,
                    verify=config.ELASTICSEARCH_SSL_VERIFY,
                )
                if scroll_res.status_code != 200:
                    logger.error(
                        f"Elasticsearch scroll returned status {scroll_res.status_code}: {scroll_res.text}"
                    )
                    raise RuntimeError(f"Elasticsearch scroll failed with status {scroll_res.status_code}")

                data_json = scroll_res.json()
                scroll_id = data_json.get("_scroll_id") or scroll_id
                raw_hits = data_json.get("hits", {}).get("hits", [])
        finally:
            if scroll_id:
                try:
                    requests.delete(
                        f"{url}/_search/scroll",
                        json={"scroll_id": [scroll_id]},
                        headers={"Content-Type": "application/json"},
                        auth=self._get_auth(),
                        timeout=5,
                        verify=config.ELASTICSEARCH_SSL_VERIFY,
                    )
                except Exception as ex:
                    logger.debug(f"Failed to clear Elasticsearch scroll context: {ex}")

    def get_tpm(self, st_date, ed_date, filters=None) -> List[Dict[str, Any]]:
        """Calculates Transactions Per Minute (TPM) using Elasticsearch date histogram aggregations."""
        if not self.is_configured():
            return []

        url = self._get_index_url()
        if not url:
            return []
        search_index = self.get_search_index_pattern()

        search_payload = {
            "size": 0,
            "query": self._build_query_dsl(dt_start=st_date, dt_end=ed_date, filters=filters),
            "aggs": {
                "by_minute": {
                    "date_histogram": {
                        "field": "logtime",
                        "fixed_interval": "1m",
                        "min_doc_count": 1,
                    },
                    "aggs": {
                        "by_action": {
                            "terms": {
                                "field": "action.keyword",
                                "missing": "ALLOWED",
                            }
                        },
                        "bytes_in": {"sum": {"field": "http.request.bytes"}},
                        "bytes_out": {"sum": {"field": "http.response.bytes"}},
                    },
                }
            },
        }

        try:
            res = requests.post(
                f"{url}/{search_index}/_search",
                json=search_payload,
                headers={"Content-Type": "application/json"},
                auth=self._get_auth(),
                timeout=10,
                verify=config.ELASTICSEARCH_SSL_VERIFY,
            )
            if res.status_code == 200:
                buckets = res.json().get("aggregations", {}).get("by_minute", {}).get("buckets", [])
                tpm_list = []

                for b in buckets:
                    key_str = b.get("key_as_string")
                    key_millis = b.get("key")
                    dt = None
                    if key_str:
                        try:
                            dt = datetime.fromisoformat(key_str.replace("Z", "+00:00"))
                        except Exception:
                            pass
                    if not dt and key_millis:
                        try:
                            dt = datetime.fromtimestamp(key_millis / 1000.0, tz=config.TZ)
                        except Exception:
                            pass

                    if not dt:
                        continue

                    dt = replace_tz(dt)
                    actions = {
                        str(ab.get("key") or "ALLOWED").upper(): ab.get("doc_count", 0)
                        for ab in b.get("by_action", {}).get("buckets", [])
                    }

                    tpm_list.append(
                        {
                            "_id": {
                                "year": dt.year,
                                "month": dt.month,
                                "day": dt.day,
                                "hour": dt.hour,
                                "minute": dt.minute,
                            },
                            "count": b.get("doc_count", 0),
                            "bytes_in": int(b.get("bytes_in", {}).get("value", 0)),
                            "bytes_out": int(b.get("bytes_out", {}).get("value", 0)),
                            "actions": actions,
                        }
                    )
                return tpm_list
            logger.error(f"Elasticsearch TPM aggregation returned status {res.status_code}: {res.text}")
        except Exception as e:
            logger.error(f"Error querying Elasticsearch TPM stats: {e}")

        return []

    @staticmethod
    def _clean_dim_value(val: Any) -> str:
        if val is None:
            return "unknown"
        s = str(val).strip()
        if not s or s.lower() in ("none", "null", "--", "-"):
            return "unknown"
        return s

    @staticmethod
    def _es_bucket_interval(dt_start, dt_end) -> tuple[str, str]:
        if dt_start and dt_end:
            span_seconds = max(0, (dt_end - dt_start).total_seconds())
        else:
            span_seconds = 86400
        if span_seconds <= 7200:
            return "1m", "minute"
        if span_seconds <= 172800:
            return "1h", "hour"
        return "1d", "day"

    def get_security_insights(
        self, dt_start=None, dt_end=None, filters=None, rule_cat_map: Optional[Dict[str, Dict[str, Any]]] = None
    ) -> Dict[str, Any]:
        """Aggregates security insights metrics from Elasticsearch."""
        interval, granularity = self._es_bucket_interval(dt_start, dt_end)
        empty_response = {
            "total_events": 0,
            "known_decisions": 0,
            "granularity": granularity,
            "ipxa_cache": {"cached": 0, "present": 0, "hit_rate": None},
            "layer_signals": {
                "reputation_blocks": 0,
                "reputation_present": 0,
                "geoip_blocks": 0,
                "geoip_present": 0,
                "rate_limit_blocks": 0,
                "rate_limit_present": 0,
                "mtls_failures": 0,
                "mtls_present": 0,
                "modsec_messages_by_mode": [],
            },
            "decisions": [],
            "timeline": [],
            "top_services": [],
            "top_routes": [],
            "top_sensors": [],
            "audit_modes": [],
            "blocked_by": [],
            "top_rules": [],
            "inspection_categories": [],
            "top_sources": [],
            "service_route_latency": [],
            "silent_signals": [],
            "detection_only_routes": [],
            "http_methods": [],
            "status_codes": [],
            "geo_countries": [],
            "reputation_actions": [],
            "ipxa_statuses": [],
            "rate_limit_actions": [],
            "mtls_statuses": [],
            "metrics": {
                "avg_score": None,
                "max_score": None,
                "avg_duration_ms": None,
                "bytes_in": None,
                "bytes_out": None,
            },
            "filter_options": {
                "services": [],
                "routes": [],
                "sensors": [],
                "audit_modes": [],
            },
        }

        if not self.is_configured():
            return empty_response
        url = self._get_index_url()
        if not url:
            return empty_response

        search_index = self.get_search_index_pattern()
        time_query = self._build_query_dsl(dt_start=dt_start, dt_end=dt_end, filters=None)
        filtered_query = self._build_query_dsl(dt_start=dt_start, dt_end=dt_end, filters=filters)

        def terms_agg(field: str, size: int = 10, with_blocked: bool = False, missing: Optional[str] = "unknown") -> Dict[str, Any]:
            terms_cfg: Dict[str, Any] = {"field": field, "size": size}
            if missing is not None:
                terms_cfg["missing"] = missing
            agg: Dict[str, Any] = {"terms": terms_cfg}
            if with_blocked:
                agg["aggs"] = {
                    "blocked": {"filter": {"term": {"action": "blocked"}}}
                }
            return agg

        payload = {
            "size": 0,
            "query": filtered_query,
            "aggs": {
                "decisions": terms_agg("action", size=10),
                "timeline": {
                    "date_histogram": {
                        "field": "logtime",
                        "fixed_interval": interval,
                        "min_doc_count": 1,
                    },
                    "aggs": {
                        "by_action": terms_agg("action", size=10),
                        "bytes_in": {"sum": {"field": "http.request.bytes"}},
                        "bytes_out": {"sum": {"field": "http.response.bytes"}},
                    },
                },
                "top_services": terms_agg("service.name", size=10, with_blocked=True),
                "top_routes": terms_agg("route_name", size=10, with_blocked=True),
                "top_sensors": terms_agg("sensor.name", size=10, with_blocked=True),
                "audit_modes": terms_agg("audit.mode", size=10),
                "blocked_by": terms_agg("blocked_by", size=10),
                "top_rules": {
                    "terms": {"field": "audit.messages.rule_code", "size": 100},
                    "aggs": {
                        "sample": {
                            "top_hits": {
                                "size": 1,
                                "_source": ["audit.messages.rule_code", "audit.messages.ruleId", "audit.messages.message", "audit.messages.severity"],
                            }
                        }
                    },
                },
                "http_methods": terms_agg("http.request.method", size=10),
                "status_codes": terms_agg("http.response.status_code", size=10, missing=None),
                "geo_countries": terms_agg("geoip.country_code", size=10),
                "reputation_actions": terms_agg("reputation.action", size=10),
                "ipxa_statuses": terms_agg("ipxa", size=10),
                "rate_limit_actions": terms_agg("rate_limit.action", size=10),
                "mtls_statuses": terms_agg("mtls.verified", size=5, missing=None),
                "avg_score": {"avg": {"field": "score"}},
                "max_score": {"max": {"field": "score"}},
                "avg_duration": {"avg": {"field": "http.duration"}},
                "est_non_upstream": {
                    "avg": {
                        "script": {
                            "lang": "painless",
                            "source": "if (!doc['http.duration'].empty && !doc['http.urt'].empty) { double d = doc['http.duration'].value; double u = doc['http.urt'].value; if (d >= 0 && u >= 0 && d >= u) { return (d - u) * 1000.0; } } return null;"
                        }
                    }
                },
                "bytes_in": {"sum": {"field": "http.request.bytes"}},
                "bytes_out": {"sum": {"field": "http.response.bytes"}},
                "ipxa_present": {"filter": {"exists": {"field": "ipxa"}}},
                "ipxa_cached": {"filter": {"term": {"ipxa": "cached"}}},
                "reputation_present": {"filter": {"exists": {"field": "reputation.action"}}},
                "reputation_blocks": {"filter": {"term": {"reputation.action": "blocked"}}},
                "geoip_present": {"filter": {"exists": {"field": "geoip.action"}}},
                "geoip_blocks": {"filter": {"term": {"geoip.action": "blocked"}}},
                "rate_limit_present": {"filter": {"exists": {"field": "rate_limit.action"}}},
                "rate_limit_blocks": {"filter": {"term": {"rate_limit.action": "blocked"}}},
                "mtls_present": {"filter": {"exists": {"field": "mtls.verified"}}},
                "mtls_failures": {"filter": {"term": {"mtls.verified": False}}},
                "modsec_by_mode": {
                    "filter": {"exists": {"field": "audit.messages.rule_code"}},
                    "aggs": {
                        "modes": {
                            "terms": {"field": "audit.mode", "size": 20, "missing": "unknown"},
                            "aggs": {
                                "msg_count": {
                                    "sum": {
                                        "script": {
                                            "lang": "painless",
                                            "source": "return doc['audit.messages.rule_code'].size();"
                                        }
                                    }
                                }
                            },
                        }
                    },
                },
                "tag_categories": {
                    "terms": {
                        "field": "audit.messages.tags",
                        "include": "(OWASP_CRS|capec|custom)/.*|attack-.*",
                        "size": 15,
                    },
                    "aggs": {
                        "top_rules": {
                            "terms": {"field": "audit.messages.rule_code", "size": 10},
                            "aggs": {
                                "sample": {
                                    "top_hits": {
                                        "size": 1,
                                        "_source": ["audit.messages.rule_code", "audit.messages.ruleId", "audit.messages.message", "audit.messages.severity"],
                                    }
                                }
                            },
                        }
                    },
                },
                "top_sources": {
                    "multi_terms": {
                        "terms": [
                            {"field": "source.ip"},
                            {"field": "geoip.country_code", "missing": "unknown"},
                        ],
                        "size": 15,
                    },
                    "aggs": {
                        "blocked": {"filter": {"term": {"action": "blocked"}}},
                        "max_score": {"max": {"field": "score"}},
                        "max_rep_score": {"max": {"field": "reputation.score"}},
                        "rep_exists": {
                            "filter": {
                                "bool": {
                                    "should": [
                                        {"exists": {"field": "reputation.score"}},
                                        {"exists": {"field": "reputation.action"}},
                                        {"exists": {"field": "reputation.reasons"}},
                                    ]
                                }
                            }
                        },
                        "rep_reasons": {"terms": {"field": "reputation.reasons.keyword", "size": 10}},
                    },
                },
                "service_route_latency": {
                    "multi_terms": {
                        "terms": [
                            {"field": "service.name", "missing": "unknown"},
                            {"field": "route_name", "missing": "unknown"},
                        ],
                        "size": 15,
                    },
                    "aggs": {
                        "avg_response_bytes": {"avg": {"field": "http.response.bytes"}},
                        "p95_non_upstream": {
                            "percentiles": {
                                "percents": [95],
                                "script": {
                                    "lang": "painless",
                                    "source": "if (!doc['http.duration'].empty && !doc['http.urt'].empty) { double d = doc['http.duration'].value; double u = doc['http.urt'].value; if (d >= 0 && u >= 0 && d >= u) { return (d - u) * 1000.0; } } return null;"
                                },
                            }
                        },
                    },
                },
                "silent_signals": {
                    "filter": {
                        "bool": {
                            "must": [
                                {"term": {"action": "allowed"}},
                                {"range": {"score": {"gt": 0}}},
                            ]
                        }
                    },
                    "aggs": {
                        "groups": {
                            "multi_terms": {
                                "terms": [
                                    {"field": "service.name", "missing": "unknown"},
                                    {"field": "route_name", "missing": "unknown"},
                                    {"field": "http.request.uri", "missing": "unknown"},
                                    {"field": "audit.mode", "missing": "unknown"},
                                ],
                                "size": 15,
                            },
                            "aggs": {
                                "max_score": {"max": {"field": "score"}},
                                "rules": {"terms": {"field": "audit.messages.rule_code", "size": 10}},
                            },
                        }
                    },
                },
                "all_time": {
                    "global": {},
                    "aggs": {
                        "in_range": {
                            "filter": time_query,
                            "aggs": {
                                "services": {"terms": {"field": "service.name", "size": 100}},
                                "routes": {"terms": {"field": "route_name", "size": 100}},
                                "sensors": {"terms": {"field": "sensor.name", "size": 100}},
                                "audit_modes": {"terms": {"field": "audit.mode", "size": 20}},
                            },
                        }
                    },
                },
            },
        }

        try:
            res = requests.post(
                f"{url}/{search_index}/_search",
                json=payload,
                headers={"Content-Type": "application/json"},
                auth=self._get_auth(),
                timeout=10,
                verify=config.ELASTICSEARCH_SSL_VERIFY,
            )
            if res.status_code != 200:
                logger.error(f"Elasticsearch insights returned status {res.status_code}: {res.text}")
                return empty_response

            body = res.json()
            total_obj = body.get("hits", {}).get("total", {})
            total_events = int(total_obj.get("value", 0) if isinstance(total_obj, dict) else (total_obj or 0))
            aggs = body.get("aggregations", {})

            def parse_buckets(name: str, with_blocked: bool = False, transform=None) -> List[Dict[str, Any]]:
                merged: Dict[str, Dict[str, Any]] = {}
                for b in aggs.get(name, {}).get("buckets", []):
                    raw_key = b.get("key_as_string", b.get("key"))
                    key = transform(raw_key) if transform else self._clean_dim_value(raw_key)
                    if key not in merged:
                        merged[key] = {"key": key, "count": 0}
                        if with_blocked:
                            merged[key]["blocked"] = 0
                    merged[key]["count"] += int(b.get("doc_count") or 0)
                    if with_blocked:
                        merged[key]["blocked"] += int(b.get("blocked", {}).get("doc_count") or 0)
                return sorted(merged.values(), key=lambda x: x["count"], reverse=True)

            def mtls_transform(val: Any) -> str:
                if val in (True, "true", 1):
                    return "verified"
                if val in (False, "false", 0):
                    return "unverified"
                return "unknown"

            timeline: List[Dict[str, Any]] = []
            for b in aggs.get("timeline", {}).get("buckets", []):
                bucket_str = str(b.get("key_as_string") or "").replace("T", " ").split(".")[0].rstrip("Z")
                if not bucket_str:
                    continue
                entry = {
                    "bucket": bucket_str,
                    "allowed": 0,
                    "blocked": 0,
                    "warn": 0,
                    "unknown": 0,
                    "total": int(b.get("doc_count") or 0),
                    "bytes_in": int(b.get("bytes_in", {}).get("value") or 0),
                    "bytes_out": int(b.get("bytes_out", {}).get("value") or 0),
                }
                for ab in b.get("by_action", {}).get("buckets", []):
                    dec = self._clean_dim_value(ab.get("key")).lower()
                    if dec not in ("allowed", "blocked", "warn"):
                        dec = "unknown"
                    entry[dec] += int(ab.get("doc_count") or 0)
                timeline.append(entry)

            top_rules: List[Dict[str, Any]] = []
            for rb in aggs.get("top_rules", {}).get("buckets", []):
                code = str(rb.get("key") or "unknown")
                msg_text = ""
                sev = "unknown"
                hits = rb.get("sample", {}).get("hits", {}).get("hits", [])
                if hits:
                    msgs = hits[0].get("_source", {}).get("audit", {}).get("messages", []) or []
                    for m in msgs:
                        if str(m.get("rule_code") or m.get("ruleId") or "") == code:
                            msg_text = str(m.get("message") or "")
                            sev = self._clean_dim_value(m.get("severity"))
                            break
                top_rules.append({
                    "rule_code": code,
                    "message": msg_text,
                    "severity": sev,
                    "count": int(rb.get("doc_count") or 0),
                })

            avg_score_val = aggs.get("avg_score", {}).get("value")
            max_score_val = aggs.get("max_score", {}).get("value")
            avg_dur_val = aggs.get("avg_duration", {}).get("value")
            est_non_up_val = aggs.get("est_non_upstream", {}).get("value")
            bytes_in_val = aggs.get("bytes_in", {}).get("value")
            bytes_out_val = aggs.get("bytes_out", {}).get("value")

            decisions_list = parse_buckets("decisions", transform=lambda k: self._clean_dim_value(k).lower())
            known_decisions = sum(d["count"] for d in decisions_list if d["key"] != "unknown")
            ipxa_present = int(aggs.get("ipxa_present", {}).get("doc_count") or 0)
            ipxa_cached = int(aggs.get("ipxa_cached", {}).get("doc_count") or 0)

            modsec_messages_by_mode = [
                {
                    "mode": self._clean_dim_value(mb.get("key")),
                    "event_count": int(mb.get("doc_count") or 0),
                    "message_count": int(mb.get("msg_count", {}).get("value") or mb.get("doc_count") or 0),
                }
                for mb in aggs.get("modsec_by_mode", {}).get("modes", {}).get("buckets", [])
            ]

            cat_lookup = rule_cat_map or {}
            cat_stats: Dict[str, Dict[str, Any]] = {}
            for r_item in top_rules:
                rc = r_item["rule_code"]
                cnt = r_item["count"]
                cat_meta = cat_lookup.get(rc)
                cat_id = cat_meta["category_id"] if cat_meta else "unknown"
                cat_name = cat_meta["category_name"] if cat_meta else "unknown"
                cat_phase = cat_meta.get("phase") if cat_meta else None
                cat_provider = cat_meta.get("provider", "unknown") if cat_meta else "unknown"
                if cat_id not in cat_stats:
                    cat_stats[cat_id] = {
                        "category_id": cat_id,
                        "category_name": cat_name,
                        "phase": cat_phase,
                        "provider": cat_provider,
                        "occurrences": 0,
                        "unique_transactions": 0,
                        "top_rules": [],
                    }
                cat_stats[cat_id]["occurrences"] += cnt
                cat_stats[cat_id]["unique_transactions"] = max(cat_stats[cat_id]["unique_transactions"], cnt)
                cat_stats[cat_id]["top_rules"].append(r_item)

            inspection_categories = []
            for cs in sorted(
                cat_stats.values(),
                key=lambda x: (x["unique_transactions"], x["occurrences"]),
                reverse=True,
            )[:20]:
                cs["top_rules"] = sorted(cs["top_rules"], key=lambda x: x["count"], reverse=True)[:10]
                inspection_categories.append(cs)
            top_rules = top_rules[:10]

            top_sources = []
            for sb in aggs.get("top_sources", {}).get("buckets", []):
                keys = sb.get("key") or []
                ip_val = self._clean_dim_value(keys[0] if len(keys) > 0 else None)
                country_val = self._clean_dim_value(keys[1] if len(keys) > 1 else None)
                ms = sb.get("max_score", {}).get("value")
                mrs = sb.get("max_rep_score", {}).get("value")
                rep_reasons = [
                    str(rb.get("key")).strip()
                    for rb in sb.get("rep_reasons", {}).get("buckets", [])
                    if rb.get("key")
                ]
                rep_known = int(sb.get("rep_exists", {}).get("doc_count") or 0) > 0 or mrs is not None or len(rep_reasons) > 0
                top_sources.append({
                    "source_ip": ip_val,
                    "country": country_val,
                    "total_count": int(sb.get("doc_count") or 0),
                    "blocked_count": int(sb.get("blocked", {}).get("doc_count") or 0),
                    "max_score": int(ms) if ms is not None else None,
                    "reputation_score": int(mrs) if mrs is not None else None,
                    "reputation_reasons": rep_reasons,
                    "reputation_known": rep_known,
                })
            top_sources.sort(
                key=lambda x: (x["blocked_count"], x["max_score"] if x["max_score"] is not None else -1, x["total_count"]),
                reverse=True,
            )

            service_route_latency = []
            for lrb in aggs.get("service_route_latency", {}).get("buckets", []):
                keys = lrb.get("key") or []
                svc_v = self._clean_dim_value(keys[0] if len(keys) > 0 else None)
                rt_v = self._clean_dim_value(keys[1] if len(keys) > 1 else None)
                avg_rb = lrb.get("avg_response_bytes", {}).get("value")
                p95_val = lrb.get("p95_non_upstream", {}).get("values", {}).get("95.0")
                service_route_latency.append({
                    "service": svc_v,
                    "route": rt_v,
                    "event_count": int(lrb.get("doc_count") or 0),
                    "avg_response_bytes": round(float(avg_rb), 1) if avg_rb is not None else None,
                    "p95_non_upstream_ms": round(float(p95_val), 2) if p95_val is not None else None,
                })
            service_route_latency.sort(
                key=lambda x: (x["p95_non_upstream_ms"] is not None, x["p95_non_upstream_ms"] or 0.0, x["event_count"]),
                reverse=True,
            )

            silent_by_service: Dict[str, Dict[str, Any]] = {}
            for ssb in aggs.get("silent_signals", {}).get("groups", {}).get("buckets", []):
                keys = ssb.get("key") or []
                svc_v = self._clean_dim_value(keys[0] if len(keys) > 0 else None)
                rt_v = self._clean_dim_value(keys[1] if len(keys) > 1 else None)
                uri_v = self._clean_dim_value(keys[2] if len(keys) > 2 else None)
                am_v = self._clean_dim_value(keys[3] if len(keys) > 3 else None)
                ms = ssb.get("max_score", {}).get("value")
                ms_int = int(ms) if ms is not None else 0
                cnt_int = int(ssb.get("doc_count") or 0)
                rules = [str(rb.get("key")) for rb in ssb.get("rules", {}).get("buckets", []) if rb.get("key")]

                if svc_v not in silent_by_service:
                    silent_by_service[svc_v] = {
                        "service": svc_v,
                        "max_score": 0,
                        "total_count": 0,
                        "routes": [],
                    }
                sg = silent_by_service[svc_v]
                sg["total_count"] += cnt_int
                if ms_int > sg["max_score"]:
                    sg["max_score"] = ms_int
                sg["routes"].append({
                    "service": svc_v,
                    "route": rt_v,
                    "uri": uri_v,
                    "audit_mode": am_v,
                    "max_score": ms_int,
                    "rules": rules,
                    "count": cnt_int,
                })

            silent_signals = []
            for sg in sorted(
                silent_by_service.values(),
                key=lambda x: (x["max_score"], x["total_count"]),
                reverse=True,
            )[:15]:
                sg["routes"].sort(key=lambda x: (x["max_score"], x["count"]), reverse=True)
                sg["routes"] = sg["routes"][:15]
                sg["route_count"] = len(sg["routes"])
                silent_signals.append(sg)

            in_range = aggs.get("all_time", {}).get("in_range", {})
            def extract_opts(opt_name: str) -> List[str]:
                vals = set()
                for b in in_range.get(opt_name, {}).get("buckets", []):
                    c = self._clean_dim_value(b.get("key"))
                    if c != "unknown":
                        vals.add(c)
                return sorted(vals)

            return {
                "total_events": total_events,
                "known_decisions": known_decisions,
                "granularity": granularity,
                "ipxa_cache": {
                    "cached": ipxa_cached,
                    "present": ipxa_present,
                    "hit_rate": round((ipxa_cached / ipxa_present) * 100.0, 1) if ipxa_present > 0 else None,
                },
                "layer_signals": {
                    "reputation_blocks": int(aggs.get("reputation_blocks", {}).get("doc_count") or 0),
                    "reputation_present": int(aggs.get("reputation_present", {}).get("doc_count") or 0),
                    "geoip_blocks": int(aggs.get("geoip_blocks", {}).get("doc_count") or 0),
                    "geoip_present": int(aggs.get("geoip_present", {}).get("doc_count") or 0),
                    "rate_limit_blocks": int(aggs.get("rate_limit_blocks", {}).get("doc_count") or 0),
                    "rate_limit_present": int(aggs.get("rate_limit_present", {}).get("doc_count") or 0),
                    "mtls_failures": int(aggs.get("mtls_failures", {}).get("doc_count") or 0),
                    "mtls_present": int(aggs.get("mtls_present", {}).get("doc_count") or 0),
                    "modsec_messages_by_mode": modsec_messages_by_mode,
                },
                "decisions": decisions_list,
                "timeline": timeline,
                "top_services": parse_buckets("top_services", with_blocked=True),
                "top_routes": parse_buckets("top_routes", with_blocked=True),
                "top_sensors": parse_buckets("top_sensors", with_blocked=True),
                "audit_modes": parse_buckets("audit_modes"),
                "blocked_by": parse_buckets("blocked_by"),
                "top_rules": top_rules,
                "inspection_categories": inspection_categories,
                "top_sources": top_sources,
                "service_route_latency": service_route_latency,
                "silent_signals": silent_signals,
                "http_methods": parse_buckets("http_methods", transform=lambda k: self._clean_dim_value(k).upper()),
                "status_codes": parse_buckets("status_codes"),
                "geo_countries": parse_buckets("geo_countries"),
                "reputation_actions": parse_buckets("reputation_actions"),
                "ipxa_statuses": parse_buckets("ipxa_statuses"),
                "rate_limit_actions": parse_buckets("rate_limit_actions"),
                "mtls_statuses": parse_buckets("mtls_statuses", transform=mtls_transform),
                "metrics": {
                    "avg_score": round(float(avg_score_val), 2) if avg_score_val is not None else None,
                    "max_score": int(max_score_val) if max_score_val is not None else None,
                    "avg_duration_ms": round(float(avg_dur_val) * 1000.0, 2) if avg_dur_val is not None else None,
                    "estimated_non_upstream_latency_ms": round(float(est_non_up_val), 2) if est_non_up_val is not None else None,
                    "bytes_in": int(bytes_in_val) if bytes_in_val is not None and total_events > 0 else None,
                    "bytes_out": int(bytes_out_val) if bytes_out_val is not None and total_events > 0 else None,
                },
                "filter_options": {
                    "services": extract_opts("services"),
                    "routes": extract_opts("routes"),
                    "sensors": extract_opts("sensors"),
                    "audit_modes": extract_opts("audit_modes"),
                },
            }
        except Exception as e:
            logger.error(f"Error querying Elasticsearch security insights: {e}")
            return empty_response
