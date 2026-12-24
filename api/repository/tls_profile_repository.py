import copy
import json
from typing import Any, Dict, List, Optional

import config
from api.middleware.logging_manager import logger
from api.middleware.repository.duck_db import DuckDAO
from api.model.tls_profile_model import (
    DEFAULT_TLS_PROFILES,
    DEFAULT_TLS_PROFILE_NAME,
    TlsProfileSchema,
    has_weak_algorithms,
)


class TlsProfileDao(DuckDAO):

    TLS_PROFILE_COLUMNS = {
        "_id",
        "name",
        "description",
        "security_level",
        "protocols",
        "ciphers",
        "tls13_ciphersuites",
        "ecdh_curves",
        "prefer_server_ciphers",
        "session_tickets",
        "session_timeout",
        "ocsp_stapling",
        "builtin",
        "is_default",
    }

    _JSON_LIST_FIELDS = (
        "protocols",
        "ciphers",
        "tls13_ciphersuites",
        "ecdh_curves",
    )

    def __init__(self, conn=None):
        super().__init__(
            db_path=config.DB_PATH,
            table_name="tls_profile",
            schema=TlsProfileSchema,
            conn=conn,
        )
        self.ensure_migrations()

    def get_migrations(self):
        return [(1, self._migrate_v1)]

    def create_schema(self):
        self.ensure_migrations()

    def _migrate_v1(self):
        self.ddl('CREATE SEQUENCE IF NOT EXISTS "seq_tls_profile" START 1;')
        self.ddl(
            f"""
            CREATE TABLE IF NOT EXISTS {self.table_name} (
                _id INTEGER PRIMARY KEY DEFAULT nextval('seq_tls_profile'),
                name TEXT NOT NULL,
                description TEXT,
                security_level TEXT DEFAULT 'recommended',
                protocols JSON NOT NULL,
                ciphers JSON,
                tls13_ciphersuites JSON,
                ecdh_curves JSON,
                prefer_server_ciphers BOOLEAN DEFAULT FALSE,
                session_tickets BOOLEAN DEFAULT FALSE,
                session_timeout TEXT DEFAULT '10m',
                ocsp_stapling BOOLEAN DEFAULT FALSE,
                builtin BOOLEAN DEFAULT FALSE,
                is_default BOOLEAN DEFAULT FALSE
            );
        """
        )
        self.create_index("idx_tls_profile_name", ["name"], unique=True)
        self.ensure_default_profiles()

    def ensure_default_profiles(self) -> None:
        """Idempotently seeds built-in TLS profiles if they do not exist."""
        for profile in DEFAULT_TLS_PROFILES:
            rows = self._query(
                f"SELECT _id FROM {self.table_name} WHERE name = ? LIMIT 1",
                (profile["name"],),
                fetch=True,
            )
            if not rows:
                self.persist(copy.deepcopy(profile))
                logger.info(f"Seeded built-in TLS profile: {profile['name']}")

    def get_default(self) -> Optional[Dict[str, Any]]:
        """Returns the default TLS profile, falling back to DEFAULT_TLS_PROFILE_NAME."""
        rows = self._query(
            f"SELECT * FROM {self.table_name} WHERE is_default = TRUE LIMIT 1",
            fetch=True,
        )
        if rows:
            return self.to_dict(rows[0])
        return self.get_by_name(DEFAULT_TLS_PROFILE_NAME)

    def from_dict(self, vo: Dict[str, Any]) -> Dict[str, Any]:
        data = {k: v for k, v in vo.items() if k in self.TLS_PROFILE_COLUMNS}
        for field in self._JSON_LIST_FIELDS:
            if field in data and data[field] is not None and not isinstance(data[field], str):
                data[field] = json.dumps(data[field])
        return super().from_dict(data)

    def to_dict(self, row: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        if not row:
            return row
        row = dict(row)
        for field in self._JSON_LIST_FIELDS:
            if field in row:
                raw_val = row.get(field)
                if isinstance(raw_val, str):
                    try:
                        parsed = json.loads(raw_val)
                        row[field] = parsed if isinstance(parsed, list) else []
                    except (json.JSONDecodeError, TypeError):
                        row[field] = []
                elif raw_val is None:
                    row[field] = []
        if "protocols" in row:
            row["has_weak_ciphers"] = has_weak_algorithms(
                row.get("protocols") or [],
                row.get("ciphers") or [],
            )
        return super().to_dict(row)

    def search(
        self,
        query: Optional[str] = None,
        pagination: Optional[dict] = None,
        order_by: Optional[str] = None,
        security_level: Optional[str] = None,
        builtin: Optional[str] = None,
        in_use: Optional[str] = None,
    ) -> Dict[str, Any]:
        effective_order = order_by or "builtin DESC, _id ASC"
        has_filters = any(
            v is not None and str(v).strip()
            for v in (query, security_level, builtin, in_use)
        )
        if not has_filters:
            return self.get_all(pagination=pagination, order_by=effective_order)

        clauses: List[str] = []
        params: List[Any] = []

        if query and query.strip():
            term = f"%{query.strip().lower()}%"
            clauses.append(
                "(LOWER(name) LIKE ? OR LOWER(COALESCE(description, '')) LIKE ?)"
            )
            params.extend([term, term])

        if security_level and security_level.strip():
            clauses.append("LOWER(security_level) = ?")
            params.append(security_level.strip().lower())

        if builtin is not None and str(builtin).strip():
            b_val = str(builtin).strip().lower()
            if b_val in ("true", "1", "builtin"):
                clauses.append("builtin = TRUE")
            elif b_val in ("false", "0", "custom"):
                clauses.append("(builtin = FALSE OR builtin IS NULL)")

        if in_use and in_use.strip():
            u_val = in_use.strip().lower()
            if u_val in ("used", "true", "1"):
                clauses.append(
                    "_id IN (SELECT DISTINCT tls_profile_id FROM service WHERE tls_profile_id IS NOT NULL)"
                )
            elif u_val in ("unused", "false", "0"):
                clauses.append(
                    "_id NOT IN (SELECT DISTINCT tls_profile_id FROM service WHERE tls_profile_id IS NOT NULL)"
                )

        where_clause = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        params_tuple = tuple(params)

        count_sql = f"SELECT COUNT(*) AS total FROM {self.table_name} {where_clause}"
        total = self._query(count_sql, params_tuple, fetch=True)[0]["total"]

        sql = f"SELECT * FROM {self.table_name} {where_clause} ORDER BY {effective_order}"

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
