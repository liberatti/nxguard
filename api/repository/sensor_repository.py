import json
from typing import Dict, Any, Optional

import config
from api.middleware.repository.duck_db import DuckDAO
from api.model.sensor_model import SensorSchema


class SensorDao(DuckDAO):
    def __init__(self, conn=None):
        super().__init__(
            db_path=config.DB_PATH,
            table_name="sensor",
            schema=SensorSchema,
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
                name TEXT,
                description TEXT,
                categories JSON,
                exclusions JSON,
                security JSON,
                inspection JSON
            );
        """
        )
        self.create_index("idx_sensor_name", ["name"])

    def to_dict(self, row: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        if row:
            row["categories"] = json.loads(row.get("categories", "[]"))
            row["exclusions"] = json.loads(row.get("exclusions", "[]"))
            row["security"] = json.loads(row.get("security", "{}"))
            row["inspection"] = json.loads(row.get("inspection", "{}"))
        return super().to_dict(row)

    def search(
        self,
        query: str = None,
        pagination: dict = None,
        order_by: str = None,
        in_use: str = None,
    ) -> dict:
        has_filters = any(v and str(v).strip() for v in (query, in_use))
        if not has_filters:
            return self.get_all(pagination=pagination, order_by=order_by)

        clauses = []
        params = []

        if query and query.strip():
            term = f"%{query.strip().lower()}%"
            clauses.append("(LOWER(name) LIKE ? OR LOWER(COALESCE(description, '')) LIKE ?)")
            params.extend([term, term])

        if in_use and in_use.strip():
            u_val = in_use.strip().lower()
            if u_val in ("used", "true", "1"):
                clauses.append(
                    "_id IN (SELECT DISTINCT sensor_id FROM routes WHERE sensor_id IS NOT NULL)"
                )
            elif u_val in ("unused", "false", "0"):
                clauses.append(
                    "_id NOT IN (SELECT DISTINCT sensor_id FROM routes WHERE sensor_id IS NOT NULL)"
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
