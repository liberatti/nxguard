import json
from datetime import datetime, timedelta
from typing import Dict, Any

import config
from api.middleware.common_utils import replace_tz
from api.middleware.logging_manager import logger
from api.middleware.repository.duck_db import DuckDAO
from api.model.certificate_model import CertificateSchema


class CertificateDao(DuckDAO):

    CERTIFICATE_COLUMNS = {
        "_id",
        "name",
        "subjects",
        "chain",
        "certificate",
        "private_key",
        "ssl_client_ca",
        "not_before",
        "not_after",
        "status",
        "provider",
        "force_renew",
        "metadata",
    }

    def __init__(self, conn=None):
        super().__init__(
            db_path=config.DB_PATH,
            table_name="certificate",
            schema=CertificateSchema,
            conn=conn,
        )
        self.ensure_migrations()

    def get_migrations(self):
        return [(1, self._migrate_v1)]

    def create_schema(self):
        self.ensure_migrations()

    def _migrate_v1(self):
        self.ddl(
            f"""
            CREATE TABLE IF NOT EXISTS {self.table_name} (
                _id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                subjects JSON NOT NULL,
                chain TEXT,
                certificate TEXT NOT NULL,
                private_key TEXT NOT NULL,
                ssl_client_ca TEXT,
                not_before TEXT,
                not_after TEXT,
                status TEXT,
                provider TEXT,
                force_renew BOOLEAN DEFAULT 0,
                metadata JSON
            );
        """
        )
        try:
            self.ddl(
                f"ALTER TABLE {self.table_name} ADD COLUMN IF NOT EXISTS metadata JSON"
            )
        except Exception as e:
            logger.warning(f"Could not ensure metadata column on {self.table_name}: {e}")
        self.create_index("idx_certificate_name", ["name"])

    def from_dict(self, vo: Dict[str, Any]) -> Dict[str, Any]:
        data = {k: v for k, v in vo.items() if k in self.CERTIFICATE_COLUMNS}
        if "subjects" in data and isinstance(data["subjects"], (list, dict)):
            data["subjects"] = json.dumps(data["subjects"])
        if "metadata" in data and isinstance(data["metadata"], dict):
            data["metadata"] = json.dumps(data["metadata"])
        return super().from_dict(data)

    def to_dict(self, row):
        if not row:
            return row
        row["subjects"] = json.loads(row.get("subjects", "[]"))
        raw_metadata = row.get("metadata")
        if isinstance(raw_metadata, str):
            try:
                row["metadata"] = json.loads(raw_metadata)
            except (json.JSONDecodeError, TypeError):
                row["metadata"] = None

        for key in ("not_before", "not_after"):
            date_str = row.get(key)
            if isinstance(date_str, str):
                try:
                    row[key] = datetime.fromisoformat(date_str)
                except Exception:
                    pass
        return super().to_dict(row)

    def persist(self, o: Dict[str, Any]) -> str:
        try:
            default_date = replace_tz((datetime.now() - timedelta(days=1))).replace(
                microsecond=0
            )
            if "not_after" not in o:
                o.update({"not_after": default_date})

            if "not_before" not in o:
                o.update({"not_before": default_date})
            return super().persist(o)
        except Exception as e:
            logger.error(f"Error persisting certificate: {str(e)}")
            raise

    def search(
        self,
        query: str = None,
        pagination: dict = None,
        order_by: str = None,
        status: str = None,
        in_use: str = None,
    ) -> dict:
        has_filters = any(v and str(v).strip() for v in (query, status, in_use))
        if not has_filters:
            return self.get_all(pagination=pagination, order_by=order_by)

        clauses = []
        params = []

        if query and query.strip():
            term = f"%{query.strip().lower()}%"
            clauses.append(
                "(LOWER(name) LIKE ? OR LOWER(CAST(subjects AS TEXT)) LIKE ? OR LOWER(COALESCE(provider, '')) LIKE ?)"
            )
            params.extend([term, term, term])

        if status and status.strip():
            st = status.strip().lower()
            now_iso = replace_tz(datetime.now()).replace(microsecond=0).isoformat()
            if st == "valid":
                clauses.append("not_after IS NOT NULL AND not_after > ?")
                params.append(now_iso)
            elif st == "expired":
                clauses.append("(not_after IS NULL OR not_after <= ?)")
                params.append(now_iso)

        if in_use and in_use.strip():
            u_val = in_use.strip().lower()
            if u_val in ("used", "true", "1"):
                clauses.append(
                    "_id IN (SELECT DISTINCT certificate_id FROM service WHERE certificate_id IS NOT NULL)"
                )
            elif u_val in ("unused", "false", "0"):
                clauses.append(
                    "_id NOT IN (SELECT DISTINCT certificate_id FROM service WHERE certificate_id IS NOT NULL)"
                )

        where_clause = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        params_tuple = tuple(params)

        count_sql = f"SELECT COUNT(*) AS total FROM {self.table_name} {where_clause}"
        total = self._query(count_sql, params_tuple, fetch=True)[0]["total"]

        sql = f"SELECT * FROM {self.table_name} {where_clause}"
        if order_by:
            sql += f" ORDER BY {order_by}"

        if pagination:
            page = pagination.get("page", 1)
            per_page = pagination.get("per_page", 10)
            offset = (page - 1) * per_page
            sql += f" LIMIT {per_page} OFFSET {offset}"
            pagination["total_elements"] = total
        else:
            pagination = {"total_elements": total, "page": 1, "per_page": total}

        rs = self._query(sql, params_tuple, fetch=True)
        rows = [self.to_dict(row) for row in rs] if rs else []
        return {
            "metadata": pagination,
            "data": rows,
        }
