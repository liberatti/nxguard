import datetime
import json
from typing import Dict, Any, List, Optional

import config
from api.middleware.logging_manager import logger
from api.middleware.repository.duck_db import DuckDAO
from api.model.upstream_model import (
    UpstreamSchema,
    NodeStatusSchema,
    UpstreamStatesSchema,
)


class UpstreamDao(DuckDAO):

    def __init__(self, conn=None):
        super().__init__(
            db_path=config.DB_PATH,
            table_name="upstream",
            schema=UpstreamSchema,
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
                description TEXT,
                retry INTEGER,
                retry_timeout INTEGER,
                conn_timeout INTEGER,
                protocol TEXT,
                script_path TEXT,
                type TEXT,
                targets JSON,
                persist JSON,
                "index" TEXT,
                content TEXT
            );
        """
        )
        self.create_index("idx_upstream_name", ["name"])
        self.create_index("idx_upstream_type", ["type"])

    def get_all_by_type(self, t: str) -> List[Dict[str, Any]]:
        try:
            query = f"SELECT * from {self.table_name} WHERE type = ?"
            rows = list(self._query(query, (t,), fetch=True))
            for r in rows:
                r.update(self.to_dict(r))
            return rows
        except Exception as e:
            logger.error(f"Error retrieving upstreams by type: {str(e)}")
            raise

    def search(
        self,
        query: str = None,
        pagination: dict = None,
        order_by: str = None,
        healthy: str = None,
        protocol: str = None,
        in_use: str = None,
    ) -> dict:
        has_filters = any(
            v and str(v).strip()
            for v in (query, healthy, protocol, in_use)
        )
        if not has_filters:
            return self.get_all(pagination=pagination, order_by=order_by)

        clauses = []
        params = []
        join_sql = ""

        if query and query.strip():
            term = f"%{query.strip().lower()}%"
            clauses.append(
                "(LOWER(u.name) LIKE ? OR LOWER(COALESCE(u.description, '')) LIKE ? OR LOWER(CAST(COALESCE(u.targets, '') AS TEXT)) LIKE ?)"
            )
            params.extend([term, term, term])

        if protocol and protocol.strip():
            clauses.append("UPPER(COALESCE(u.protocol, '')) = ?")
            params.append(protocol.strip().upper())

        if healthy and healthy.strip():
            h_val = healthy.strip().lower()
            join_sql = """
                LEFT JOIN (
                    SELECT upstream_id, healthy
                    FROM upstream_states
                    WHERE (upstream_id, last_check) IN (
                        SELECT upstream_id, MAX(last_check)
                        FROM upstream_states
                        GROUP BY upstream_id
                    )
                ) st ON st.upstream_id = u._id
            """
            if h_val == "invalid":
                clauses.append("(st.healthy IS NULL OR LOWER(st.healthy) = 'invalid')")
            else:
                clauses.append("LOWER(COALESCE(st.healthy, '')) = ?")
                params.append(h_val)

        if in_use and in_use.strip():
            u_val = in_use.strip().lower()
            if u_val in ("used", "true", "1"):
                clauses.append(
                    "u._id IN (SELECT DISTINCT upstream_id FROM routes WHERE upstream_id IS NOT NULL)"
                )
            elif u_val in ("unused", "false", "0"):
                clauses.append(
                    "u._id NOT IN (SELECT DISTINCT upstream_id FROM routes WHERE upstream_id IS NOT NULL)"
                )

        where_clause = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        params_tuple = tuple(params)

        count_sql = f"SELECT COUNT(*) AS total FROM {self.table_name} u {join_sql} {where_clause}"
        total = self._query(count_sql, params_tuple, fetch=True)[0]["total"]

        sql = f"SELECT u.* FROM {self.table_name} u {join_sql} {where_clause}"
        if order_by:
            sql += f" ORDER BY u.{order_by}"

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

    def from_dict(self, vo: Dict[str, Any]) -> Dict[str, Any]:
        vo = dict(vo)
        vo.pop("render_name", None)
        vo.pop("healthy", None)
        vo.pop("in_use", None)
        if "type" not in vo:
            vo.update({"type": "backend"})
        if "targets" in vo and isinstance(vo["targets"], list):
            vo["targets"] = json.dumps(vo["targets"])
        if "persist" in vo and isinstance(vo["persist"], dict):
            vo["persist"] = json.dumps(vo["persist"])
        return super().from_dict(vo)

    def to_dict(self, row):
        if row:
            row = dict(row)
            if isinstance(row.get("targets"), str):
                row["targets"] = json.loads(row.get("targets") or "[]")
            if isinstance(row.get("persist"), str):
                row["persist"] = json.loads(row.get("persist") or "{}")

            upstream_id = row.get("_id")
            if upstream_id:
                try:
                    limit_time = (
                        datetime.datetime.now(config.TZ)
                        - datetime.timedelta(seconds=60)
                    ).isoformat()
                    sql = "SELECT healthy, targets FROM upstream_states WHERE upstream_id = ? AND last_check >= ?"
                    states = self._query(
                        sql, (int(upstream_id), limit_time), fetch=True
                    )
                    if states:
                        targets_node_checks = {}
                        for s in states:
                            st_targets = s.get("targets")
                            if isinstance(st_targets, str):
                                st_targets = json.loads(st_targets or "[]")
                            for t in st_targets or []:
                                endpoint = (
                                    t.get("endpoint")
                                    or f"{t.get('host')}:{t.get('port')}"
                                )
                                is_t_healthy = bool(t.get("healthy", False))
                                if endpoint not in targets_node_checks:
                                    targets_node_checks[endpoint] = []
                                targets_node_checks[endpoint].append(is_t_healthy)

                        targets_list = row.get("targets") or []
                        for t in targets_list:
                            endpoint = f"{t.get('host')}:{t.get('port')}"
                            checks = targets_node_checks.get(endpoint, [])
                            t["healthy"] = all(checks) if checks else False

                        all_checks = [
                            c for checks in targets_node_checks.values() for c in checks
                        ]
                        total = len(all_checks)
                        healthy_count = sum(1 for c in all_checks if c)
                        if total == 0:
                            row["healthy"] = "invalid"
                        elif healthy_count == total:
                            row["healthy"] = "healthy"
                        elif healthy_count == 0:
                            row["healthy"] = "unhealthy"
                        else:
                            row["healthy"] = "partially_healthy"
                    else:
                        is_static = row.get("type") == "static"
                        row["healthy"] = "healthy" if is_static else "invalid"
                        for t in row.get("targets") or []:
                            t["healthy"] = False
                except Exception as e:
                    logger.debug(
                        f"Could not load upstream state for {upstream_id}: {e}"
                    )
                    row["healthy"] = (
                        "healthy" if (row.get("type") == "static") else "invalid"
                    )
            else:
                row["healthy"] = (
                    "healthy" if (row.get("type") == "static") else "invalid"
                )

        return super().to_dict(row)


class NodeStatusDao(DuckDAO):
    def __init__(self):
        super().__init__(
            db_path=config.DB_PATH, table_name="node_status", schema=NodeStatusSchema
        )
        self.ensure_migrations()

    def get_migrations(self):
        return [(1, self._migrate_v1), (2, self._migrate_v2)]

    def create_schema(self):
        self.ensure_migrations()

    def _migrate_v1(self):
        self.ddl(
            f"""
            CREATE TABLE IF NOT EXISTS {self.table_name} (
                _id TEXT PRIMARY KEY,
                status TEXT,
                scn TEXT,
                last_check TEXT,
                version TEXT,
                net_recv DOUBLE,
                net_send DOUBLE
            );
        """
        )
        self.create_index("idx_node_status_last_check", ["last_check"])

    def _migrate_v2(self):
        try:
            self.ddl(
                f"ALTER TABLE {self.table_name} ADD COLUMN IF NOT EXISTS role TEXT;"
            )
        except Exception:
            pass

    def register_node(self, k: str, node: dict):
        self.connect()
        if self.get_by_id(k):
            self.update_by_id(k, node)
        else:
            node_copy = node.copy()
            node_copy["_id"] = k
            self.persist(node_copy)

    def get_active_nodes(self) -> list:
        limit_time = (
            datetime.datetime.now(config.TZ) - datetime.timedelta(seconds=60)
        ).isoformat()
        self.connect()
        # Clean up nodes older than 60 seconds
        delete_sql = f"DELETE FROM {self.table_name} WHERE last_check < ?"
        self._query(delete_sql, (limit_time,))
        if self.auto_commit:
            self.commit()
        # Get remaining nodes
        sql = f"SELECT * FROM {self.table_name}"
        rs = self._query(sql, fetch=True)
        return [self.to_dict(row) for row in rs] if rs else []

    def purge_before_date(self, limit_date):
        try:
            limit_str = (
                limit_date.isoformat()
                if hasattr(limit_date, "isoformat")
                else str(limit_date)
            )
            self.connect()
            count_query = (
                f"SELECT COUNT(*) AS total FROM {self.table_name} WHERE last_check < ?"
            )
            count_res = self._query(count_query, (limit_str,), fetch=True)
            to_delete = count_res[0]["total"] if count_res else 0

            if to_delete > 0:
                delete_query = f"DELETE FROM {self.table_name} WHERE last_check < ?"
                self._query(delete_query, (limit_str,))
                if self.auto_commit:
                    self.commit()
            return to_delete
        except Exception as e:
            logger.error(f"Error purging node status: {e}")
            raise


class UpstreamStatesDao(DuckDAO):
    def __init__(self, conn=None):
        super().__init__(
            db_path=config.DB_PATH,
            table_name="upstream_states",
            schema=UpstreamStatesSchema,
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
                node_id TEXT,
                upstream_id INTEGER,
                healthy TEXT,
                last_check TEXT,
                targets JSON
            );
        """
        )
        self.create_index(
            "idx_upstream_states_node_upstream", ["node_id", "upstream_id"]
        )
        self.create_index(
            "idx_upstream_states_upstream_last_check", ["upstream_id", "last_check"]
        )
        self.create_index("idx_upstream_states_last_check", ["last_check"])

    def register_state(self, node_id: str, upstream_id: int, state: dict):
        self.connect()
        sql = f"SELECT * FROM {self.table_name} WHERE node_id = ? AND upstream_id = ?"
        rs = self._query(sql, (node_id, upstream_id), fetch=True)
        if rs:
            row_id = rs[0]["_id"]
            state_copy = state.copy()
            state_copy["_id"] = row_id
            state_copy["node_id"] = node_id
            state_copy["upstream_id"] = upstream_id
            self.update_by_id(row_id, state_copy)
        else:
            state_copy = state.copy()
            state_copy["node_id"] = node_id
            state_copy["upstream_id"] = upstream_id
            state_copy.pop("_id", None)
            self.persist(state_copy)

    def get_by_node_and_upstream(self, node_id: str, upstream_id: int):
        self.connect()
        sql = f"SELECT * FROM {self.table_name} WHERE node_id = ? AND upstream_id = ?"
        rs = self._query(sql, (node_id, upstream_id), fetch=True)
        return self.to_dict(rs[0]) if rs else None

    def get_active_states(self, node_id: Optional[str] = None) -> list:
        limit_time = (
            datetime.datetime.now(config.TZ) - datetime.timedelta(seconds=60)
        ).isoformat()
        self.connect()
        # Clean up stale states older than 60 seconds
        delete_sql = f"DELETE FROM {self.table_name} WHERE last_check < ?"
        self._query(delete_sql, (limit_time,))
        if self.auto_commit:
            self.commit()
        if node_id:
            sql = f"SELECT * FROM {self.table_name} WHERE node_id = ?"
            rs = self._query(sql, (node_id,), fetch=True)
        else:
            sql = f"SELECT * FROM {self.table_name}"
            rs = self._query(sql, fetch=True)
        return [self.to_dict(row) for row in rs] if rs else []

    def get_states_by_upstream_id(self, upstream_id: int) -> list:
        self.connect()
        sql = f"SELECT * FROM {self.table_name} WHERE upstream_id = ?"
        rs = self._query(sql, (upstream_id,), fetch=True)
        return [self.to_dict(row) for row in rs] if rs else []

    def delete_by_upstream_id(self, upstream_id: int):
        self.connect()
        sql = f"DELETE FROM {self.table_name} WHERE upstream_id = ?"
        self._query(sql, (int(upstream_id),))
        if self.auto_commit:
            self.commit()

    def from_dict(self, vo: Dict[str, Any]) -> Dict[str, Any]:
        vo = dict(vo)
        if "targets" in vo and isinstance(vo["targets"], list):
            vo["targets"] = json.dumps(vo["targets"])
        return super().from_dict(vo)

    def to_dict(self, row):
        if row:
            row = dict(row)
            if isinstance(row.get("targets"), str):
                row["targets"] = json.loads(row.get("targets") or "[]")
        return super().to_dict(row)
