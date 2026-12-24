from typing import Dict, Any, Optional

import config
from api.middleware.logging_manager import logger
from api.middleware.repository.duck_db import DuckDAO
from api.model.oauth_model import UserSchema


class UserDao(DuckDAO):
    def __init__(self):
        super().__init__(db_path=config.DB_PATH, table_name="users", schema=UserSchema)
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
                        email TEXT NOT NULL UNIQUE,
                        password TEXT NOT NULL,
                        role TEXT
                    );
                """
        )

    def get_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        try:
            query = f"SELECT * from {self.table_name} WHERE email = ?"
            v = self._query(query, (email,), fetch=True)
            if v and v[0]:
                return super().to_dict(v[0])
            return None
        except Exception as e:
            logger.error(f"Error retrieving user by email: {str(e)}")
            raise

    def search(
        self,
        query: str = None,
        pagination: dict = None,
        order_by: str = None,
        role: str = None,
    ) -> dict:
        has_filters = any(v and str(v).strip() for v in (query, role))
        if not has_filters:
            return self.get_all(pagination=pagination, order_by=order_by)

        clauses = []
        params = []

        if query and query.strip():
            term = f"%{query.strip().lower()}%"
            clauses.append("(LOWER(name) LIKE ? OR LOWER(email) LIKE ?)")
            params.extend([term, term])

        if role and role.strip():
            clauses.append("LOWER(COALESCE(role, '')) = ?")
            params.append(role.strip().lower())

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
        rows = [super().to_dict(row) for row in rs] if rs else []
        return {
            "metadata": pagination,
            "data": rows,
        }
