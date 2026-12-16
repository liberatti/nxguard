import json
from datetime import datetime
from typing import Dict, Any, Iterator, List, Optional, Tuple

import config
from api.middleware.logging_manager import logger
from api.middleware.repository.duck_db import DuckDAO, quote_identifier
from api.model.transaction_model import TransactionSchema
from api.tools.type_parse_tool import to_int as _to_int


class TransactionDao(DuckDAO):
    """
    DAO for managing transaction log records using DuckDB.
    """

    ALLOWED_COLUMNS = {
        "_id",
        "logtime",
        "unique_id",
        "server_id",
        "service_id",
        "action",
        "blocked_by",
        "ipxa",
        "route_name",
        "score",
        "archived",
        "user_agent_json",
        "source_json",
        "destination_json",
        "http_json",
        "upstream_json",
        "service_json",
        "sensor_json",
        "rate_limit_json",
        "geoip_json",
        "reputation_json",
        "mtls_json",
        "audit_json",
    }

    def __init__(self):
        super().__init__(
            db_path=config.DB_PATH,
            table_name="transaction_logs",
            schema=TransactionSchema,
            db_name="log.duckdb",
        )
        self.ensure_schema(self.create_schema)

    def create_schema(self):
        self.ddl(
            f"""
            CREATE TABLE IF NOT EXISTS {self.table_name} (
                _id INTEGER PRIMARY KEY AUTOINCREMENT,
                logtime TEXT,
                unique_id TEXT,
                server_id TEXT,
                service_id TEXT,
                action TEXT,
                blocked_by TEXT,
                ipxa TEXT,
                route_name TEXT,
                score INTEGER,
                archived BOOLEAN DEFAULT 0,
                user_agent_json JSON,
                source_json JSON,
                destination_json JSON,
                http_json JSON,
                upstream_json JSON,
                service_json JSON,
                sensor_json JSON,
                rate_limit_json JSON,
                geoip_json JSON,
                reputation_json JSON,
                mtls_json JSON,
                audit_json JSON
            );
        """
        )
        # Migrate existing table if missing new columns
        new_columns = [
            ("blocked_by", "TEXT"),
            ("ipxa", "TEXT"),
            ("service_json", "JSON"),
            ("sensor_json", "JSON"),
            ("rate_limit_json", "JSON"),
            ("geoip_json", "JSON"),
            ("reputation_json", "JSON"),
            ("mtls_json", "JSON"),
        ]
        for col_name, col_type in new_columns:
            try:
                self.ddl(
                    f"ALTER TABLE {self.table_name} ADD COLUMN IF NOT EXISTS {col_name} {col_type};"
                )
            except Exception:
                pass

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

    _FILTER_FIELD_MAP = {
        "server_id": "server_id",
        "action": "action",
        "blocked_by": "blocked_by",
        "service": "COALESCE(json_extract_string(CAST(service_json AS JSON), '$.name'), json_extract_string(CAST(service_json AS JSON), '$._id'), service_id)",
        "service_id": "COALESCE(json_extract_string(CAST(service_json AS JSON), '$._id'), service_id, json_extract_string(CAST(service_json AS JSON), '$.name'))",
        "service._id": "COALESCE(json_extract_string(CAST(service_json AS JSON), '$._id'), service_id, json_extract_string(CAST(service_json AS JSON), '$.name'))",
        "service.id": "COALESCE(json_extract_string(CAST(service_json AS JSON), '$._id'), service_id, json_extract_string(CAST(service_json AS JSON), '$.name'))",
        "service.name": "COALESCE(json_extract_string(CAST(service_json AS JSON), '$.name'), json_extract_string(CAST(service_json AS JSON), '$._id'), service_id)",
        "sensor": "COALESCE(json_extract_string(CAST(sensor_json AS JSON), '$.name'), json_extract_string(CAST(sensor_json AS JSON), '$._id'))",
        "sensor_id": "COALESCE(json_extract_string(CAST(sensor_json AS JSON), '$._id'), json_extract_string(CAST(sensor_json AS JSON), '$.name'))",
        "sensor._id": "COALESCE(json_extract_string(CAST(sensor_json AS JSON), '$._id'), json_extract_string(CAST(sensor_json AS JSON), '$.name'))",
        "sensor.id": "COALESCE(json_extract_string(CAST(sensor_json AS JSON), '$._id'), json_extract_string(CAST(sensor_json AS JSON), '$.name'))",
        "sensor.name": "COALESCE(json_extract_string(CAST(sensor_json AS JSON), '$.name'), json_extract_string(CAST(sensor_json AS JSON), '$._id'))",
        "upstream": "COALESCE(json_extract_string(CAST(upstream_json AS JSON), '$.name'), json_extract_string(CAST(upstream_json AS JSON), '$._id'))",
        "upstream_id": "COALESCE(json_extract_string(CAST(upstream_json AS JSON), '$._id'), json_extract_string(CAST(upstream_json AS JSON), '$.name'))",
        "upstream._id": "COALESCE(json_extract_string(CAST(upstream_json AS JSON), '$._id'), json_extract_string(CAST(upstream_json AS JSON), '$.name'))",
        "upstream.id": "COALESCE(json_extract_string(CAST(upstream_json AS JSON), '$._id'), json_extract_string(CAST(upstream_json AS JSON), '$.name'))",
        "upstream.name": "COALESCE(json_extract_string(CAST(upstream_json AS JSON), '$.name'), json_extract_string(CAST(upstream_json AS JSON), '$._id'))",
        "rbl_status": "json_extract_string(CAST(reputation_json AS JSON), '$.action')",
        "reputation.action": "json_extract_string(CAST(reputation_json AS JSON), '$.action')",
        "reputation.trusted": "TRY_CAST(json_extract_string(CAST(reputation_json AS JSON), '$.trusted') AS BOOLEAN)",
        "reputation.score": "TRY_CAST(json_extract_string(CAST(reputation_json AS JSON), '$.score') AS INTEGER)",
        "geoip_status": "json_extract_string(CAST(geoip_json AS JSON), '$.action')",
        "geoip.action": "json_extract_string(CAST(geoip_json AS JSON), '$.action')",
        "ipxa": "ipxa",
        "archived": "archived",
        "route_name": "route_name",
        "unique_id": "unique_id",
        "score": "score",
        "limit_req_status": "json_extract_string(CAST(rate_limit_json AS JSON), '$.action')",
        "rate_limit": "json_extract_string(CAST(rate_limit_json AS JSON), '$.action')",
        "rate_limit.action": "json_extract_string(CAST(rate_limit_json AS JSON), '$.action')",
        "source_ip": "json_extract_string(CAST(source_json AS JSON), '$.ip')",
        "source.ip": "json_extract_string(CAST(source_json AS JSON), '$.ip')",
        "source_port": "TRY_CAST(json_extract_string(CAST(source_json AS JSON), '$.port') AS INTEGER)",
        "source.port": "TRY_CAST(json_extract_string(CAST(source_json AS JSON), '$.port') AS INTEGER)",
        "country": "json_extract_string(CAST(geoip_json AS JSON), '$.country_code')",
        "source.geo.country": "json_extract_string(CAST(geoip_json AS JSON), '$.country_code')",
        "geoip.country_code": "json_extract_string(CAST(geoip_json AS JSON), '$.country_code')",
        "destination_host": "json_extract_string(CAST(destination_json AS JSON), '$.host')",
        "destination.host": "json_extract_string(CAST(destination_json AS JSON), '$.host')",
        "destination_ip": "json_extract_string(CAST(destination_json AS JSON), '$.ip')",
        "destination.ip": "json_extract_string(CAST(destination_json AS JSON), '$.ip')",
        "destination_port": "TRY_CAST(json_extract_string(CAST(destination_json AS JSON), '$.port') AS INTEGER)",
        "destination.port": "TRY_CAST(json_extract_string(CAST(destination_json AS JSON), '$.port') AS INTEGER)",
        "method": "json_extract_string(CAST(http_json AS JSON), '$.request.method')",
        "http_method": "json_extract_string(CAST(http_json AS JSON), '$.request.method')",
        "http.request.method": "json_extract_string(CAST(http_json AS JSON), '$.request.method')",
        "uri": "json_extract_string(CAST(http_json AS JSON), '$.request.uri')",
        "http_uri": "json_extract_string(CAST(http_json AS JSON), '$.request.uri')",
        "http.request.uri": "json_extract_string(CAST(http_json AS JSON), '$.request.uri')",
        "status": "TRY_CAST(json_extract_string(CAST(http_json AS JSON), '$.response.status_code') AS INTEGER)",
        "status_code": "TRY_CAST(json_extract_string(CAST(http_json AS JSON), '$.response.status_code') AS INTEGER)",
        "http.response.status_code": "TRY_CAST(json_extract_string(CAST(http_json AS JSON), '$.response.status_code') AS INTEGER)",
        "duration": "TRY_CAST(json_extract_string(CAST(http_json AS JSON), '$.duration') AS DOUBLE)",
        "http.duration": "TRY_CAST(json_extract_string(CAST(http_json AS JSON), '$.duration') AS DOUBLE)",
        "user_agent": "json_extract_string(CAST(user_agent_json AS JSON), '$.family')",
        "user_agent.family": "json_extract_string(CAST(user_agent_json AS JSON), '$.family')",
        "mtls_verified": "TRY_CAST(json_extract_string(CAST(mtls_json AS JSON), '$.verified') AS BOOLEAN)",
        "mtls.verified": "TRY_CAST(json_extract_string(CAST(mtls_json AS JSON), '$.verified') AS BOOLEAN)",
        "audit.mode": "json_extract_string(CAST(audit_json AS JSON), '$.mode')",
    }

    _LIKE_FIELD_MAP = {
        "rule_code": "json_extract_string(CAST(audit_json AS JSON), '$.messages')",
        "audit.rule_code": "json_extract_string(CAST(audit_json AS JSON), '$.messages')",
        "audit.messages.rule_code": "json_extract_string(CAST(audit_json AS JSON), '$.messages')",
        "audit.messages.tags": "json_extract_string(CAST(audit_json AS JSON), '$.messages')",
    }

    @classmethod
    def _append_dict_condition(
        cls, expr: str, val: dict, where_clauses: List[str], params: List[Any]
    ):
        op_map = {"$ne": "!=", "$gte": ">=", "$lte": "<=", "$gt": ">", "$lt": "<"}
        for op, op_val in val.items():
            if op in op_map:
                where_clauses.append(f"{expr} {op_map[op]} ?")
                params.append(op_val)
            elif op in ["$like", "$contains"]:
                where_clauses.append(f"{expr} LIKE ?")
                params.append(
                    f"%{op_val}%" if not str(op_val).startswith("%") else op_val
                )
            elif op == "$in" and isinstance(op_val, list):
                placeholders = ", ".join(["?"] * len(op_val))
                where_clauses.append(f"{expr} IN ({placeholders})")
                params.extend(op_val)

    @classmethod
    def _build_filter_clauses(cls, filters) -> Tuple[List[str], List[Any]]:
        where_clauses = []
        params = []
        filter_dict = cls._normalize_filters(filters)
        if not filter_dict:
            return where_clauses, params

        for key, val in filter_dict.items():
            expr = cls._FILTER_FIELD_MAP.get(key)
            is_like = False
            if not expr and key in cls._LIKE_FIELD_MAP:
                expr = cls._LIKE_FIELD_MAP[key]
                is_like = True

            if not expr:
                continue

            if isinstance(val, list):
                if is_like:
                    like_parts = [f"{expr} LIKE ?" for _ in val]
                    where_clauses.append(f"({' OR '.join(like_parts)})")
                    params.extend(f"%{v}%" for v in val)
                else:
                    placeholders = ", ".join(["?"] * len(val))
                    where_clauses.append(f"{expr} IN ({placeholders})")
                    params.extend(val)
            elif isinstance(val, dict):
                cls._append_dict_condition(expr, val, where_clauses, params)
            elif is_like:
                where_clauses.append(f"{expr} LIKE ?")
                params.append(f"%{val}%")
            else:
                where_clauses.append(f"{expr} = ?")
                params.append(val)

        return where_clauses, params

    def from_dict(self, vo: Dict[str, Any]) -> Dict[str, Any]:
        data = dict(vo)
        if "logtime" in data:
            if isinstance(data["logtime"], datetime):
                data["logtime"] = data["logtime"].strftime(config.DATETIME_FMT)
            elif isinstance(data["logtime"], str):
                data["logtime"] = data["logtime"]

        if "service" in data and isinstance(data["service"], dict):
            data["service_id"] = str(data["service"].get("_id") or "")

        def datetime_handler(obj):
            if isinstance(obj, datetime):
                return obj.strftime(config.DATETIME_FMT)
            raise TypeError(f"Type {type(obj)} not serializable")

        json_keys = [
            "user_agent",
            "source",
            "destination",
            "http",
            "upstream",
            "service",
            "sensor",
            "rate_limit",
            "geoip",
            "reputation",
            "mtls",
            "audit",
        ]
        for key in json_keys:
            if key in data:
                data[f"{key}_json"] = json.dumps(
                    data.pop(key), default=datetime_handler
                )

        cleaned = {k: v for k, v in data.items() if k in self.ALLOWED_COLUMNS}
        return super().from_dict(cleaned)

    def to_dict(self, row: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        if row:
            if "logtime" in row and isinstance(row["logtime"], datetime):
                row["logtime"] = row["logtime"].strftime(config.DATETIME_FMT)
            elif "logtime" in row and row["logtime"] is not None:
                row["logtime"] = str(row["logtime"])

            json_keys = [
                "user_agent",
                "source",
                "destination",
                "http",
                "upstream",
                "service",
                "sensor",
                "rate_limit",
                "geoip",
                "reputation",
                "mtls",
                "audit",
            ]
            for key in json_keys:
                json_key = f"{key}_json"
                if json_key in row:
                    val = row.pop(json_key)
                    row[key] = json.loads(val) if val else {}

            if "service_id" in row:
                svc_id = row.pop("service_id", None)
                if not row.get("service"):
                    row["service"] = {"_id": svc_id, "name": svc_id} if svc_id else None
                elif (
                    isinstance(row["service"], dict)
                    and svc_id
                    and "_id" not in row["service"]
                ):
                    row["service"]["_id"] = svc_id

            if not row.get("blocked_by") or row.get("blocked_by") == "none":
                action = row.get("action")
                http_resp = (
                    row.get("http", {}).get("response", {})
                    if isinstance(row.get("http"), dict)
                    else {}
                )
                status_code = http_resp.get("status_code")
                if action == "blocked" or status_code in [403, 429]:
                    if status_code == 429:
                        row["blocked_by"] = "rate_limit"
                    elif (
                        isinstance(row.get("sensor"), dict)
                        and row.get("sensor", {}).get("action") == "blocked"
                    ):
                        row["blocked_by"] = "sensor"
                    elif (
                        isinstance(row.get("upstream"), dict)
                        and row.get("upstream", {}).get("status") == 403
                    ):
                        row["blocked_by"] = "upstream"
                    elif row.get("audit") and row.get("audit", {}).get("messages"):
                        row["blocked_by"] = "waf"
                    elif action == "blocked":
                        row["blocked_by"] = "waf"

        return super().to_dict(row)

    def get_by_id(self, _id) -> Optional[Dict[str, Any]]:
        if not _id:
            return None
        if isinstance(_id, int) or (isinstance(_id, str) and _id.isdigit()):
            res = super().get_by_id(int(_id))
            if res:
                return res
        return self.get_by_unique_id(str(_id))

    def get_by_unique_id(self, unique_id: str) -> Optional[Dict[str, Any]]:
        if not unique_id:
            return None
        sql = f"SELECT * FROM {self.table_name} WHERE unique_id = ? LIMIT 1"
        res = self._query(sql, (unique_id,), fetch=True)
        if res and len(res) > 0:
            return self.to_dict(res[0])
        return None

    @staticmethod
    def _merge_with_existing(existing: Dict[str, Any], vo: Dict[str, Any]) -> Dict[str, Any]:
        """Merges audit, reputation, and score fields from an existing record into vo."""
        merged = dict(vo)
        if existing.get("audit") and not merged.get("audit"):
            merged["audit"] = existing["audit"]
            existing_rbl = _to_int(
                (existing.get("reputation") or {}).get("score", 0), 0
            )
            existing_score = _to_int(existing.get("score", 0), 0)
            existing_modsec = max(0, existing_score - existing_rbl)
            vo_rbl = _to_int(
                (merged.get("reputation") or {}).get("score", merged.get("score", 0)), 0
            )
            merged["score"] = vo_rbl + existing_modsec
        elif existing.get("reputation") and not merged.get("reputation"):
            merged["reputation"] = existing["reputation"]
            existing_rbl = _to_int(
                (existing.get("reputation") or {}).get("score", 0), 0
            )
            vo_modsec = _to_int(merged.get("score", 0), 0)
            merged["score"] = existing_rbl + vo_modsec
        return merged

    def upsert_by_unique_id(self, vo: Dict[str, Any]):
        unique_id = vo.get("unique_id")
        if unique_id:
            existing = self.get_by_unique_id(unique_id)
            if existing and "_id" in existing:
                merged = self._merge_with_existing(existing, vo)
                self.update_by_id(existing["_id"], merged)
                return existing["_id"]
        return self.persist(vo)

    def upsert_many_by_unique_id(self, records: List[Dict[str, Any]]) -> int:
        """Upserts a batch of transaction records inside a single DuckDB transaction."""
        if not records:
            return 0

        records_without_uid: List[Dict[str, Any]] = []
        merged_by_uid: Dict[str, Dict[str, Any]] = {}
        for rec in records:
            uid = rec.get("unique_id")
            if not uid:
                records_without_uid.append(dict(rec))
            elif uid not in merged_by_uid:
                merged_by_uid[uid] = dict(rec)
            else:
                merged_by_uid[uid] = self._merge_with_existing(merged_by_uid[uid], rec)

        existing_by_uid: Dict[str, Dict[str, Any]] = {}
        uids = list(merged_by_uid.keys())
        chunk_size = 500
        for idx in range(0, len(uids), chunk_size):
            chunk = uids[idx: idx + chunk_size]
            placeholders = ", ".join(["?"] * len(chunk))
            sql = f"SELECT * FROM {self.table_name} WHERE unique_id IN ({placeholders})"
            rs = self._query(sql, tuple(chunk), fetch=True) or []
            for row in rs:
                row_dict = self.to_dict(row)
                row_uid = row_dict.get("unique_id")
                if row_uid and row_uid not in existing_by_uid:
                    existing_by_uid[row_uid] = row_dict

        to_insert: List[Dict[str, Any]] = list(records_without_uid)
        to_update: List[Tuple[Any, Dict[str, Any]]] = []
        for uid, vo in merged_by_uid.items():
            existing = existing_by_uid.get(uid)
            if existing and "_id" in existing:
                to_update.append((existing["_id"], self._merge_with_existing(existing, vo)))
            else:
                to_insert.append(vo)

        with self._write_lock():
            cursor = self.conn.cursor()
            try:
                cursor.execute("BEGIN TRANSACTION")
                if to_insert:
                    converted_inserts = [self.from_dict(item) for item in to_insert]
                    col_names = list(
                        dict.fromkeys(k for row in converted_inserts for k in row.keys())
                    )
                    if col_names:
                        keys_sql = ", ".join([quote_identifier(k) for k in col_names])
                        placeholders = ", ".join(["?"] * len(col_names))
                        insert_sql = (
                            f"INSERT INTO {self.table_name} ({keys_sql}) VALUES ({placeholders})"
                        )
                        values_list = [
                            tuple(row.get(k) for k in col_names) for row in converted_inserts
                        ]
                        # nosemgrep: python.sqlalchemy.security.sqlalchemy-execute-raw-query.sqlalchemy-execute-raw-query
                        cursor.executemany(insert_sql, values_list)

                for row_id, vo in to_update:
                    clean_vo = dict(vo)
                    clean_vo.pop("_id", None)
                    clean_vo = self.from_dict(clean_vo)
                    if not clean_vo:
                        continue
                    set_sql = ", ".join(
                        [f"{quote_identifier(k)} = ?" for k in clean_vo.keys()]
                    )
                    update_sql = f"UPDATE {self.table_name} SET {set_sql} WHERE _id = ?"
                    # nosemgrep: python.sqlalchemy.security.sqlalchemy-execute-raw-query.sqlalchemy-execute-raw-query
                    cursor.execute(update_sql, list(clean_vo.values()) + [row_id])

                cursor.execute("COMMIT")
            except Exception:
                try:
                    cursor.execute("ROLLBACK")
                except Exception:
                    pass
                raise
            finally:
                cursor.close()

        return len(records)

    def update(self, _id, vo):
        return self.update_by_id(_id, vo)

    def _build_where_clause(self, dt_start=None, dt_end=None, filters=None) -> Tuple[str, List[Any]]:
        start_str = dt_start.strftime(config.DATETIME_FMT) if dt_start else None
        end_str = dt_end.strftime(config.DATETIME_FMT) if dt_end else None

        where_clauses = []
        params = []

        if start_str:
            where_clauses.append("logtime >= ?")
            params.append(start_str)
        if end_str:
            where_clauses.append("logtime <= ?")
            params.append(end_str)

        f_clauses, f_params = self._build_filter_clauses(filters)
        where_clauses.extend(f_clauses)
        params.extend(f_params)

        where_sql = ""
        if where_clauses:
            where_sql = " WHERE " + " AND ".join(where_clauses)
        return where_sql, params

    def get_all(self, pagination=None, dt_start=None, dt_end=None, filters=None):
        where_sql, params = self._build_where_clause(
            dt_start=dt_start, dt_end=dt_end, filters=filters
        )

        count_sql = f"SELECT COUNT(*) AS total FROM {self.table_name}{where_sql}"
        total = self._query(count_sql, params, fetch=True)[0]["total"]

        sql = f"SELECT * FROM {self.table_name}{where_sql} ORDER BY logtime DESC"

        if pagination:
            page = pagination.get("page", 1)
            per_page = pagination.get("per_page", 10)
            offset = (page - 1) * per_page
            sql += f" LIMIT {per_page} OFFSET {offset}"
            pagination["total_elements"] = total
        else:
            pagination = {"total_elements": total, "page": 1, "per_page": total}

        rs = self._query(sql, params, fetch=True)
        rows = [self.to_dict(row) for row in rs] if rs else []

        return {"metadata": pagination, "data": rows}

    def iter_all(
        self, dt_start=None, dt_end=None, filters=None, batch_size: int = 500
    ) -> Iterator[Dict[str, Any]]:
        where_sql, params = self._build_where_clause(
            dt_start=dt_start, dt_end=dt_end, filters=filters
        )
        sql = f"SELECT * FROM {self.table_name}{where_sql} ORDER BY logtime DESC"

        cursor = self.conn.cursor()
        try:
            # nosemgrep: python.sqlalchemy.security.sqlalchemy-execute-raw-query.sqlalchemy-execute-raw-query
            cursor.execute(sql, params)
            columns = [col[0] for col in cursor.description]
            while True:
                batch = cursor.fetchmany(batch_size)
                if not batch:
                    break
                for raw in batch:
                    yield self.to_dict(dict(zip(columns, raw)))
        finally:
            cursor.close()

    def get_tpm(self, st_date, ed_date, filters=None) -> List[Dict[str, Any]]:
        start_str = st_date.strftime(config.DATETIME_FMT) if st_date else None
        end_str = ed_date.strftime(config.DATETIME_FMT) if ed_date else None

        where_clauses = []
        params = []

        if start_str:
            where_clauses.append("logtime >= ?")
            params.append(start_str)
        if end_str:
            where_clauses.append("logtime <= ?")
            params.append(end_str)

        f_clauses, f_params = self._build_filter_clauses(filters)
        where_clauses.extend(f_clauses)
        params.extend(f_params)

        where_sql = ""
        if where_clauses:
            where_sql = " WHERE " + " AND ".join(where_clauses)

        query = f"""
            SELECT
                EXTRACT(year FROM CAST(logtime AS TIMESTAMP)) AS year,
                EXTRACT(month FROM CAST(logtime AS TIMESTAMP)) AS month,
                EXTRACT(day FROM CAST(logtime AS TIMESTAMP)) AS day,
                EXTRACT(hour FROM CAST(logtime AS TIMESTAMP)) AS hour,
                EXTRACT(minute FROM CAST(logtime AS TIMESTAMP)) AS minute,
                COALESCE(UPPER(action), 'ALLOWED') AS action,
                COUNT(*) AS count,
                COALESCE(SUM(TRY_CAST(json_extract_string(CAST(http_json AS JSON), '$.request.bytes') AS UBIGINT)), 0) AS bytes_in,
                COALESCE(SUM(TRY_CAST(json_extract_string(CAST(http_json AS JSON), '$.response.bytes') AS UBIGINT)), 0) AS bytes_out
            FROM {self.table_name}
            {where_sql}
            GROUP BY year, month, day, hour, minute, COALESCE(UPPER(action), 'ALLOWED')
            ORDER BY year, month, day, hour, minute
        """
        rs = self._query(query, params, fetch=True)
        tpm_map = {}
        if rs:
            for r in rs:
                key = (
                    int(r["year"]) if r["year"] is not None else 0,
                    int(r["month"]) if r["month"] is not None else 0,
                    int(r["day"]) if r["day"] is not None else 0,
                    int(r["hour"]) if r["hour"] is not None else 0,
                    int(r["minute"]) if r["minute"] is not None else 0,
                )
                action = str(r["action"]).upper() if r.get("action") else "ALLOWED"
                count = int(r["count"]) if r["count"] is not None else 0
                bytes_in = int(r["bytes_in"]) if r.get("bytes_in") is not None else 0
                bytes_out = int(r["bytes_out"]) if r.get("bytes_out") is not None else 0

                if key not in tpm_map:
                    tpm_map[key] = {
                        "_id": {
                            "year": key[0],
                            "month": key[1],
                            "day": key[2],
                            "hour": key[3],
                            "minute": key[4],
                        },
                        "count": 0,
                        "bytes_in": 0,
                        "bytes_out": 0,
                        "actions": {},
                    }
                tpm_map[key]["count"] += count
                tpm_map[key]["bytes_in"] += bytes_in
                tpm_map[key]["bytes_out"] += bytes_out
                tpm_map[key]["actions"][action] = (
                    tpm_map[key]["actions"].get(action, 0) + count
                )

        return list(tpm_map.values())

    def get_node_bandwidth(self, node_name: str) -> List[Dict[str, Any]]:
        try:
            query = f"""
                SELECT
                    COALESCE(SUM(CAST(json_extract_string(CAST(http_json AS JSON), '$.request.bytes') AS UBIGINT)), 0) AS net_recv_bytes,
                    COALESCE(SUM(CAST(json_extract_string(CAST(http_json AS JSON), '$.response.bytes') AS UBIGINT)), 0) AS net_send_bytes
                FROM {self.table_name}
                WHERE server_id = ?
            """
            rs = self._query(query, (node_name,), fetch=True)
            if rs:
                row = rs[0]
                net_recv = (row["net_recv_bytes"] or 0) / 1048576.0
                net_send = (row["net_send_bytes"] or 0) / 1048576.0
                return [{"net_recv": net_recv, "net_send": net_send}]
            return [{"net_recv": 0.0, "net_send": 0.0}]
        except Exception as e:
            logger.error(f"Error calculating node bandwidth: {e}")
            raise

    def purge_before_date(self, limit_date) -> int:
        try:
            limit_str = (
                limit_date.strftime(config.DATETIME_FMT)
                if hasattr(limit_date, "strftime")
                else str(limit_date)
            )
            count_query = (
                f"SELECT COUNT(*) AS total FROM {self.table_name} WHERE logtime < ?"
            )
            count_res = self._query(count_query, (limit_str,), fetch=True)
            to_delete = count_res[0]["total"] if count_res else 0

            if to_delete > 0:
                delete_query = f"DELETE FROM {self.table_name} WHERE logtime < ?"
                self._query(delete_query, (limit_str,))
                if self.auto_commit:
                    self.commit()
            return to_delete
        except Exception as e:
            logger.error(f"Error purging transactions: {e}")
            raise

    @staticmethod
    def _clean_dim_value(val: Any) -> str:
        if val is None:
            return "unknown"
        s = str(val).strip()
        if not s or s.lower() in ("none", "null", "--", "-"):
            return "unknown"
        return s

    @staticmethod
    def _bucket_expression(dt_start, dt_end) -> Tuple[str, str]:
        if dt_start and dt_end:
            span_seconds = max(0, (dt_end - dt_start).total_seconds())
        else:
            span_seconds = 86400
        if span_seconds <= 7200:
            return "strftime(TRY_CAST(logtime AS TIMESTAMP), '%Y-%m-%d %H:%M:00')", "minute"
        if span_seconds <= 172800:
            return "strftime(TRY_CAST(logtime AS TIMESTAMP), '%Y-%m-%d %H:00:00')", "hour"
        return "strftime(TRY_CAST(logtime AS TIMESTAMP), '%Y-%m-%d 00:00:00')", "day"

    def get_security_insights(
        self, dt_start=None, dt_end=None, filters=None, rule_cat_map: Optional[Dict[str, Dict[str, Any]]] = None
    ) -> Dict[str, Any]:
        """Aggregates security insights metrics from consolidated transaction events."""
        start_str = dt_start.strftime(config.DATETIME_FMT) if dt_start else None
        end_str = dt_end.strftime(config.DATETIME_FMT) if dt_end else None

        time_clauses: List[str] = []
        time_params: List[Any] = []
        if start_str:
            time_clauses.append("logtime >= ?")
            time_params.append(start_str)
        if end_str:
            time_clauses.append("logtime <= ?")
            time_params.append(end_str)

        f_clauses, f_params = self._build_filter_clauses(filters)
        all_clauses = time_clauses + f_clauses
        all_params = time_params + f_params

        where_sql = f" WHERE {' AND '.join(all_clauses)}" if all_clauses else ""
        time_where_sql = f" WHERE {' AND '.join(time_clauses)}" if time_clauses else ""

        bucket_expr, granularity = self._bucket_expression(dt_start, dt_end)

        def run_group(expr: str, limit: Optional[int] = None, with_blocked: bool = False) -> List[Dict[str, Any]]:
            blocked_col = (
                ", SUM(CASE WHEN LOWER(COALESCE(action, '')) = 'blocked' THEN 1 ELSE 0 END) AS blocked"
                if with_blocked
                else ""
            )
            limit_sql = f" LIMIT {int(limit)}" if limit else ""
            sql = (
                f"SELECT {expr} AS key, COUNT(*) AS count{blocked_col} "
                f"FROM {self.table_name}{where_sql} "
                f"GROUP BY key ORDER BY count DESC{limit_sql}"
            )
            rows = self._query(sql, all_params, fetch=True) or []
            merged: Dict[str, Dict[str, Any]] = {}
            for r in rows:
                k = self._clean_dim_value(r.get("key"))
                if k not in merged:
                    merged[k] = {"key": k, "count": 0}
                    if with_blocked:
                        merged[k]["blocked"] = 0
                merged[k]["count"] += int(r.get("count") or 0)
                if with_blocked:
                    merged[k]["blocked"] += int(r.get("blocked") or 0)
            return sorted(merged.values(), key=lambda x: x["count"], reverse=True)

        dur_expr = "TRY_CAST(json_extract_string(CAST(http_json AS JSON), '$.duration') AS DOUBLE)"
        urt_expr = "TRY_CAST(json_extract_string(CAST(http_json AS JSON), '$.urt') AS DOUBLE)"
        summary_sql = f"""
            SELECT
                COUNT(*) AS total_events,
                SUM(CASE WHEN LOWER(COALESCE(NULLIF(TRIM(action), ''), 'unknown')) NOT IN ('unknown', 'none', 'null', '-', '--') THEN 1 ELSE 0 END) AS known_decisions,
                AVG(CAST(score AS DOUBLE)) AS avg_score,
                MAX(score) AS max_score,
                AVG({dur_expr}) AS avg_duration_s,
                AVG(CASE WHEN {dur_expr} IS NOT NULL AND {urt_expr} IS NOT NULL AND {dur_expr} >= 0 AND {urt_expr} >= 0 AND {dur_expr} >= {urt_expr} THEN ({dur_expr} - {urt_expr}) * 1000.0 ELSE NULL END) AS est_non_upstream_ms,
                SUM(TRY_CAST(json_extract_string(CAST(http_json AS JSON), '$.request.bytes') AS UBIGINT)) AS bytes_in,
                SUM(TRY_CAST(json_extract_string(CAST(http_json AS JSON), '$.response.bytes') AS UBIGINT)) AS bytes_out,
                SUM(CASE WHEN NULLIF(TRIM(COALESCE(ipxa, '')), '') IS NOT NULL AND LOWER(TRIM(ipxa)) NOT IN ('none', 'null', '-', '--') THEN 1 ELSE 0 END) AS ipxa_present,
                SUM(CASE WHEN LOWER(TRIM(COALESCE(ipxa, ''))) = 'cached' THEN 1 ELSE 0 END) AS ipxa_cached,
                SUM(CASE WHEN NULLIF(TRIM(COALESCE(json_extract_string(CAST(reputation_json AS JSON), '$.action'), '')), '') IS NOT NULL THEN 1 ELSE 0 END) AS reputation_present,
                SUM(CASE WHEN LOWER(TRIM(COALESCE(json_extract_string(CAST(reputation_json AS JSON), '$.action'), ''))) = 'blocked' THEN 1 ELSE 0 END) AS reputation_blocks,
                SUM(CASE WHEN NULLIF(TRIM(COALESCE(json_extract_string(CAST(geoip_json AS JSON), '$.action'), '')), '') IS NOT NULL THEN 1 ELSE 0 END) AS geoip_present,
                SUM(CASE WHEN LOWER(TRIM(COALESCE(json_extract_string(CAST(geoip_json AS JSON), '$.action'), ''))) = 'blocked' THEN 1 ELSE 0 END) AS geoip_blocks,
                SUM(CASE WHEN NULLIF(TRIM(COALESCE(json_extract_string(CAST(rate_limit_json AS JSON), '$.action'), '')), '') IS NOT NULL THEN 1 ELSE 0 END) AS rate_limit_present,
                SUM(CASE WHEN LOWER(TRIM(COALESCE(json_extract_string(CAST(rate_limit_json AS JSON), '$.action'), ''))) = 'blocked' THEN 1 ELSE 0 END) AS rate_limit_blocks,
                SUM(CASE WHEN LOWER(COALESCE(json_extract_string(CAST(mtls_json AS JSON), '$.verified'), '')) IN ('true', 'false') THEN 1 ELSE 0 END) AS mtls_present,
                SUM(CASE WHEN LOWER(COALESCE(json_extract_string(CAST(mtls_json AS JSON), '$.verified'), '')) = 'false' THEN 1 ELSE 0 END) AS mtls_failures
            FROM {self.table_name}{where_sql}
        """
        summary_rows = self._query(summary_sql, all_params, fetch=True) or [{}]
        summary = summary_rows[0] if summary_rows else {}
        total_events = int(summary.get("total_events") or 0)
        known_decisions = int(summary.get("known_decisions") or 0)
        ipxa_present = int(summary.get("ipxa_present") or 0)
        ipxa_cached = int(summary.get("ipxa_cached") or 0)

        avg_dur_s = summary.get("avg_duration_s")
        est_non_up = summary.get("est_non_upstream_ms")
        metrics = {
            "avg_score": round(float(summary["avg_score"]), 2) if summary.get("avg_score") is not None else None,
            "max_score": int(summary["max_score"]) if summary.get("max_score") is not None else None,
            "avg_duration_ms": round(float(avg_dur_s) * 1000.0, 2) if avg_dur_s is not None else None,
            "estimated_non_upstream_latency_ms": round(float(est_non_up), 2) if est_non_up is not None else None,
            "bytes_in": int(summary["bytes_in"]) if summary.get("bytes_in") is not None else None,
            "bytes_out": int(summary["bytes_out"]) if summary.get("bytes_out") is not None else None,
        }
        ipxa_cache = {
            "cached": ipxa_cached,
            "present": ipxa_present,
            "hit_rate": round((ipxa_cached / ipxa_present) * 100.0, 1) if ipxa_present > 0 else None,
        }

        timeline_sql = f"""
            SELECT
                {bucket_expr} AS bucket,
                LOWER(COALESCE(NULLIF(TRIM(action), ''), 'unknown')) AS decision,
                COUNT(*) AS count,
                SUM(TRY_CAST(json_extract_string(CAST(http_json AS JSON), '$.request.bytes') AS UBIGINT)) AS bytes_in,
                SUM(TRY_CAST(json_extract_string(CAST(http_json AS JSON), '$.response.bytes') AS UBIGINT)) AS bytes_out
            FROM {self.table_name}{where_sql}
            GROUP BY bucket, decision
            ORDER BY bucket ASC
        """
        t_rows = self._query(timeline_sql, all_params, fetch=True) or []
        t_map: Dict[str, Dict[str, Any]] = {}
        for r in t_rows:
            b = r.get("bucket")
            if not b:
                continue
            if b not in t_map:
                t_map[b] = {
                    "bucket": b,
                    "allowed": 0,
                    "blocked": 0,
                    "warn": 0,
                    "unknown": 0,
                    "total": 0,
                    "bytes_in": 0,
                    "bytes_out": 0,
                }
            dec = str(r.get("decision") or "unknown").lower()
            if dec not in ("allowed", "blocked", "warn"):
                dec = "unknown"
            cnt = int(r.get("count") or 0)
            t_map[b][dec] += cnt
            t_map[b]["total"] += cnt
            t_map[b]["bytes_in"] += int(r.get("bytes_in") or 0)
            t_map[b]["bytes_out"] += int(r.get("bytes_out") or 0)

        # Top triggered WAF rules, NXGuard Rule Categories, and observed ModSecurity messages by audit.mode
        rules_sql = f"SELECT audit_json FROM {self.table_name}{where_sql}"
        rule_counts: Dict[str, Dict[str, Any]] = {}
        mode_msg_counts: Dict[str, Dict[str, Any]] = {}
        cat_stats: Dict[str, Dict[str, Any]] = {}
        cat_lookup = rule_cat_map or {}
        for r in self._query(rules_sql, all_params, fetch=True) or []:
            raw_audit = r.get("audit_json")
            if not raw_audit:
                continue
            try:
                audit_obj = json.loads(raw_audit) if isinstance(raw_audit, str) else raw_audit
            except Exception:
                continue
            if not isinstance(audit_obj, dict):
                continue
            mode_key = self._clean_dim_value(audit_obj.get("mode"))
            msgs = audit_obj.get("messages") or []
            if msgs:
                if mode_key not in mode_msg_counts:
                    mode_msg_counts[mode_key] = {"mode": mode_key, "event_count": 0, "message_count": 0}
                mode_msg_counts[mode_key]["event_count"] += 1
                mode_msg_counts[mode_key]["message_count"] += len(msgs)
            seen_cats_in_tx = set()
            for m in msgs:
                if not isinstance(m, dict):
                    continue
                code = str(m.get("rule_code") or m.get("ruleId") or "").strip() or "unknown"
                if code not in rule_counts:
                    rule_counts[code] = {
                        "rule_code": code,
                        "message": str(m.get("message") or m.get("text") or ""),
                        "severity": self._clean_dim_value(m.get("severity")),
                        "count": 0,
                    }
                rule_counts[code]["count"] += 1

                cat_meta = cat_lookup.get(code)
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
                        "rules": {},
                    }
                cat_stats[cat_id]["occurrences"] += 1
                if cat_id not in seen_cats_in_tx:
                    seen_cats_in_tx.add(cat_id)
                    cat_stats[cat_id]["unique_transactions"] += 1

                cat_rules = cat_stats[cat_id]["rules"]
                if code not in cat_rules:
                    cat_rules[code] = {
                        "rule_code": code,
                        "message": str(m.get("message") or m.get("text") or ""),
                        "severity": self._clean_dim_value(m.get("severity")),
                        "count": 0,
                    }
                cat_rules[code]["count"] += 1

        top_rules = sorted(rule_counts.values(), key=lambda x: x["count"], reverse=True)[:10]
        modsec_messages_by_mode = sorted(mode_msg_counts.values(), key=lambda x: x["message_count"], reverse=True)
        inspection_categories = []
        for cs in sorted(
            cat_stats.values(),
            key=lambda x: (x["unique_transactions"], x["occurrences"]),
            reverse=True,
        )[:20]:
            inspection_categories.append({
                "category_id": cs["category_id"],
                "category_name": cs["category_name"],
                "phase": cs["phase"],
                "provider": cs["provider"],
                "occurrences": cs["occurrences"],
                "unique_transactions": cs["unique_transactions"],
                "top_rules": sorted(cs["rules"].values(), key=lambda x: x["count"], reverse=True)[:10],
            })

        # Sources grouped by source.ip and geoip.country_code with reputation, blocked count, and highest score
        sources_sql = f"""
            SELECT
                source_json,
                geoip_json,
                reputation_json,
                action,
                score
            FROM {self.table_name}{where_sql}
        """
        source_map: Dict[Tuple[str, str], Dict[str, Any]] = {}
        for row in self._query(sources_sql, all_params, fetch=True) or []:
            try:
                src_obj = json.loads(row["source_json"]) if isinstance(row.get("source_json"), str) else (row.get("source_json") or {})
            except Exception:
                src_obj = {}
            try:
                geo_obj = json.loads(row["geoip_json"]) if isinstance(row.get("geoip_json"), str) else (row.get("geoip_json") or {})
            except Exception:
                geo_obj = {}
            try:
                rep_obj = json.loads(row["reputation_json"]) if isinstance(row.get("reputation_json"), str) else (row.get("reputation_json") or {})
            except Exception:
                rep_obj = {}

            ip = self._clean_dim_value(src_obj.get("ip") if isinstance(src_obj, dict) else None)
            country = self._clean_dim_value(geo_obj.get("country_code") if isinstance(geo_obj, dict) else None)
            key = (ip, country)
            if key not in source_map:
                source_map[key] = {
                    "source_ip": ip,
                    "country": country,
                    "total_count": 0,
                    "blocked_count": 0,
                    "max_score": None,
                    "reputation_score": None,
                    "reputation_reasons": set(),
                    "reputation_known": False,
                }
            entry = source_map[key]
            entry["total_count"] += 1
            if str(row.get("action") or "").strip().lower() == "blocked":
                entry["blocked_count"] += 1
            sc = row.get("score")
            if sc is not None:
                try:
                    sc_int = int(sc)
                    if entry["max_score"] is None or sc_int > entry["max_score"]:
                        entry["max_score"] = sc_int
                except (ValueError, TypeError):
                    pass
            if isinstance(rep_obj, dict):
                rep_action = self._clean_dim_value(rep_obj.get("action"))
                rep_score = rep_obj.get("score")
                rep_reasons = rep_obj.get("reasons") or []
                if rep_action != "unknown" or rep_score is not None or rep_reasons:
                    entry["reputation_known"] = True
                if rep_score is not None:
                    try:
                        rs_int = int(rep_score)
                        if entry["reputation_score"] is None or rs_int > entry["reputation_score"]:
                            entry["reputation_score"] = rs_int
                    except (ValueError, TypeError):
                        pass
                if isinstance(rep_reasons, list):
                    for reason in rep_reasons:
                        r_str = str(reason or "").strip()
                        if r_str:
                            entry["reputation_reasons"].add(r_str)

        top_sources = []
        for entry in sorted(
            source_map.values(),
            key=lambda x: (x["blocked_count"], x["max_score"] if x["max_score"] is not None else -1, x["total_count"]),
            reverse=True,
        )[:15]:
            top_sources.append({
                "source_ip": entry["source_ip"],
                "country": entry["country"],
                "total_count": entry["total_count"],
                "blocked_count": entry["blocked_count"],
                "max_score": entry["max_score"],
                "reputation_score": entry["reputation_score"],
                "reputation_reasons": sorted(entry["reputation_reasons"]),
                "reputation_known": entry["reputation_known"],
            })

        # Distinct filter options within the selected time range
        def distinct_opts(expr: str) -> List[str]:
            sql = f"SELECT DISTINCT {expr} AS val FROM {self.table_name}{time_where_sql}"
            vals = set()
            for row in self._query(sql, time_params, fetch=True) or []:
                cleaned = self._clean_dim_value(row.get("val"))
                if cleaned != "unknown":
                    vals.add(cleaned)
            return sorted(vals)

        service_expr = "COALESCE(json_extract_string(CAST(service_json AS JSON), '$.name'), json_extract_string(CAST(service_json AS JSON), '$._id'), service_id)"
        sensor_expr = "COALESCE(json_extract_string(CAST(sensor_json AS JSON), '$.name'), json_extract_string(CAST(sensor_json AS JSON), '$._id'))"
        audit_mode_expr = "json_extract_string(CAST(audit_json AS JSON), '$.mode')"
        mtls_expr = "CASE WHEN json_extract_string(CAST(mtls_json AS JSON), '$.verified') = 'true' THEN 'verified' WHEN json_extract_string(CAST(mtls_json AS JSON), '$.verified') = 'false' THEN 'unverified' ELSE 'unknown' END"

        # P95 estimated non-upstream latency (http.duration - http.urt) & mean response bytes per (service, route)
        lat_sql = f"""
            SELECT
                {service_expr} AS svc,
                route_name AS rt,
                COUNT(*) AS event_count,
                AVG(TRY_CAST(json_extract_string(CAST(http_json AS JSON), '$.response.bytes') AS DOUBLE)) AS avg_resp_bytes,
                QUANTILE_CONT(
                    CASE
                        WHEN {dur_expr} IS NOT NULL AND {urt_expr} IS NOT NULL
                             AND {dur_expr} >= 0 AND {urt_expr} >= 0 AND {dur_expr} >= {urt_expr}
                        THEN ({dur_expr} - {urt_expr}) * 1000.0
                        ELSE NULL
                    END,
                    0.95
                ) AS p95_non_upstream_ms
            FROM {self.table_name}{where_sql}
            GROUP BY svc, rt
            ORDER BY event_count DESC
            LIMIT 15
        """
        service_route_latency = []
        for lrow in self._query(lat_sql, all_params, fetch=True) or []:
            p95_val = lrow.get("p95_non_upstream_ms")
            avg_rb = lrow.get("avg_resp_bytes")
            service_route_latency.append({
                "service": self._clean_dim_value(lrow.get("svc")),
                "route": self._clean_dim_value(lrow.get("rt")),
                "event_count": int(lrow.get("event_count") or 0),
                "avg_response_bytes": round(float(avg_rb), 1) if avg_rb is not None else None,
                "p95_non_upstream_ms": round(float(p95_val), 2) if p95_val is not None else None,
            })
        service_route_latency.sort(
            key=lambda x: (x["p95_non_upstream_ms"] is not None, x["p95_non_upstream_ms"] or 0.0, x["event_count"]),
            reverse=True,
        )

        # Silent signals: action == 'allowed' AND score > 0
        silent_where = " AND ".join(all_clauses + ["LOWER(COALESCE(action, '')) = 'allowed'", "score > 0"])
        silent_sql = f"""
            SELECT
                {service_expr} AS svc,
                route_name AS rt,
                json_extract_string(CAST(http_json AS JSON), '$.request.uri') AS uri,
                {audit_mode_expr} AS audit_mode,
                score,
                audit_json
            FROM {self.table_name}
            WHERE {silent_where}
        """
        silent_map: Dict[Tuple[str, str, str, str], Dict[str, Any]] = {}
        for srow in self._query(silent_sql, all_params, fetch=True) or []:
            svc_val = self._clean_dim_value(srow.get("svc"))
            rt_val = self._clean_dim_value(srow.get("rt"))
            uri_val = self._clean_dim_value(srow.get("uri"))
            am_val = self._clean_dim_value(srow.get("audit_mode"))
            skey = (svc_val, rt_val, uri_val, am_val)
            if skey not in silent_map:
                silent_map[skey] = {
                    "service": svc_val,
                    "route": rt_val,
                    "uri": uri_val,
                    "audit_mode": am_val,
                    "max_score": 0,
                    "rules": set(),
                    "count": 0,
                }
            sentry = silent_map[skey]
            sentry["count"] += 1
            sc_val = int(srow.get("score") or 0)
            if sc_val > sentry["max_score"]:
                sentry["max_score"] = sc_val
            raw_a = srow.get("audit_json")
            if raw_a:
                try:
                    a_obj = json.loads(raw_a) if isinstance(raw_a, str) else raw_a
                    for m in (a_obj.get("messages") or []) if isinstance(a_obj, dict) else []:
                        if isinstance(m, dict):
                            rc = str(m.get("rule_code") or m.get("ruleId") or "").strip()
                            if rc:
                                sentry["rules"].add(rc)
                except Exception:
                    pass

        silent_by_service: Dict[str, Dict[str, Any]] = {}
        for v in silent_map.values():
            svc = v["service"]
            if svc not in silent_by_service:
                silent_by_service[svc] = {
                    "service": svc,
                    "max_score": 0,
                    "total_count": 0,
                    "routes": [],
                }
            sg = silent_by_service[svc]
            sg["total_count"] += v["count"]
            if v["max_score"] > sg["max_score"]:
                sg["max_score"] = v["max_score"]
            sg["routes"].append({
                "service": svc,
                "route": v["route"],
                "uri": v["uri"],
                "audit_mode": v["audit_mode"],
                "max_score": v["max_score"],
                "rules": sorted(v["rules"])[:10],
                "count": v["count"],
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

        return {
            "total_events": total_events,
            "known_decisions": known_decisions,
            "granularity": granularity,
            "ipxa_cache": ipxa_cache,
            "layer_signals": {
                "reputation_blocks": int(summary.get("reputation_blocks") or 0),
                "reputation_present": int(summary.get("reputation_present") or 0),
                "geoip_blocks": int(summary.get("geoip_blocks") or 0),
                "geoip_present": int(summary.get("geoip_present") or 0),
                "rate_limit_blocks": int(summary.get("rate_limit_blocks") or 0),
                "rate_limit_present": int(summary.get("rate_limit_present") or 0),
                "mtls_failures": int(summary.get("mtls_failures") or 0),
                "mtls_present": int(summary.get("mtls_present") or 0),
                "modsec_messages_by_mode": modsec_messages_by_mode,
            },
            "decisions": run_group("LOWER(action)"),
            "timeline": list(t_map.values()),
            "top_services": run_group(service_expr, limit=10, with_blocked=True),
            "top_routes": run_group("route_name", limit=10, with_blocked=True),
            "top_sensors": run_group(sensor_expr, limit=10, with_blocked=True),
            "audit_modes": run_group(audit_mode_expr),
            "blocked_by": run_group("blocked_by", limit=10),
            "top_rules": top_rules,
            "inspection_categories": inspection_categories,
            "top_sources": top_sources,
            "service_route_latency": service_route_latency,
            "silent_signals": silent_signals,
            "http_methods": run_group("UPPER(json_extract_string(CAST(http_json AS JSON), '$.request.method'))", limit=10),
            "status_codes": run_group("json_extract_string(CAST(http_json AS JSON), '$.response.status_code')", limit=10),
            "geo_countries": run_group("json_extract_string(CAST(geoip_json AS JSON), '$.country_code')", limit=10),
            "reputation_actions": run_group("json_extract_string(CAST(reputation_json AS JSON), '$.action')"),
            "ipxa_statuses": run_group("ipxa"),
            "rate_limit_actions": run_group("json_extract_string(CAST(rate_limit_json AS JSON), '$.action')"),
            "mtls_statuses": run_group(mtls_expr),
            "metrics": metrics,
            "filter_options": {
                "services": distinct_opts(service_expr),
                "routes": distinct_opts("route_name"),
                "sensors": distinct_opts(sensor_expr),
                "audit_modes": distinct_opts(audit_mode_expr),
            },
        }
