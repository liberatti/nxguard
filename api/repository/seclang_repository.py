import json
from typing import List, Dict, Any, Optional

import config
from api.middleware.logging_manager import logger
from api.middleware.repository.duck_db import DuckDAO
from engine.seclang.seclang_schema import RuleCategorySchema, SecRule


class RuleDao(DuckDAO):
    """
    Data Access Object for ModSecurity rules.
    """

    def __init__(self):
        super().__init__(db_path=config.DB_PATH, table_name="rules", schema=SecRule)
        self.ensure_migrations()

    def get_migrations(self):
        return [(1, self._migrate_v1)]

    def _query(self, sql, params=(), fetch=False):
        if not self.is_connected():
            self.connect()
        return super()._query(sql, params, fetch)

    def __del__(self):
        try:
            if self.conn:
                self.conn.close()
        except Exception:
            pass

    def create_schema(self):
        self.ensure_migrations()

    def _migrate_v1(self):
        self.ddl(
            f"""
            CREATE TABLE IF NOT EXISTS {self.table_name} (
                _id TEXT,
                code INTEGER,
                category_id TEXT,
                action TEXT,
                scope_json JSON,
                msg TEXT,
                logdata TEXT,
                raw TEXT,
                attachment TEXT,
                phase INTEGER,
                seq INTEGER,
                tags_json JSON,
                severity TEXT,
                comment TEXT,
                schema_type TEXT DEFAULT 'SecRule'
            );
        """
        )
        try:
            self.ddl(
                f"ALTER TABLE {self.table_name} ADD COLUMN IF NOT EXISTS schema_type TEXT DEFAULT 'SecRule'"
            )
        except Exception as e:
            logger.warning(f"Could not ensure schema_type column on {self.table_name}: {e}")
        self.create_index("idx_rules_code", ["code"])
        self.create_index("idx_rules_category_id", ["category_id"])

    def from_dict(self, vo):
        vo = vo.copy()
        if "scope" in vo:
            vo.update({"scope_json": json.dumps(vo.pop("scope"))})
        if "tags" in vo:
            vo.update({"tags_json": json.dumps(vo.pop("tags"))})
        if "schema_type" not in vo or not vo["schema_type"]:
            vo["schema_type"] = "SecRule"
        return super().from_dict(vo)

    def to_dict(self, row):
        if row:
            row = row.copy()
            if "scope_json" in row:
                val = row.pop("scope_json")
                row.update({"scope": json.loads(val) if val else []})
            if "tags_json" in row:
                val = row.pop("tags_json")
                row.update({"tags": json.loads(val) if val else []})
            if not row.get("schema_type"):
                row["schema_type"] = "SecRule"
        return super().to_dict(row)

    def get_by_code(self, rule_code: int) -> Optional[Dict[str, Any]]:
        sql = f"SELECT * FROM {self.table_name} WHERE code = ? LIMIT 1"
        rs = self._query(sql, (rule_code,), fetch=True)
        return self.to_dict(rs[0]) if rs else None

    def get_next_custom_code(self, min_code: int = 11000, max_code: int = 11999) -> int:
        """Returns the next available custom rule ID (max + 1) in [min_code, max_code]."""
        sql = f"SELECT code FROM {self.table_name} WHERE code BETWEEN ? AND ?"
        rs = self._query(sql, (min_code, max_code), fetch=True) or []
        used = {int(row["code"]) for row in rs if row.get("code") is not None}
        if not used:
            return min_code

        candidate = max(used) + 1
        if candidate <= max_code:
            return candidate

        for num in range(min_code, max_code + 1):
            if num not in used:
                return num

        raise ValueError(f"No available custom rule ID in range {min_code}-{max_code}")

    def get_by_category(self, category_id: str) -> List[Dict[str, Any]]:
        sql = f"SELECT * FROM {self.table_name} WHERE category_id = ? ORDER BY seq ASC"
        rs = self._query(sql, (category_id,), fetch=True)
        return [self.to_dict(row) for row in rs]

    def delete_by_category(self, category_id: str) -> None:
        sql = f"DELETE FROM {self.table_name} WHERE category_id = ?"
        self._query(sql, (category_id,))


class RuleCategoryDao(DuckDAO):
    """
    Data Access Object for rule categories.
    """

    def __init__(self):
        super().__init__(
            db_path=config.DB_PATH, table_name="categories", schema=RuleCategorySchema
        )
        self.ensure_migrations()

    def get_migrations(self):
        return [(1, self._migrate_v1)]

    def _query(self, sql, params=(), fetch=False):
        if not self.is_connected():
            self.connect()
        return super()._query(sql, params, fetch)

    def __del__(self):
        try:
            if self.conn:
                self.conn.close()
        except Exception:
            pass

    def create_schema(self):
        self.ensure_migrations()

    def _migrate_v1(self):
        self.ddl(
            f"""
            CREATE TABLE IF NOT EXISTS {self.table_name} (
                _id TEXT PRIMARY KEY,
                name TEXT,
                phase INTEGER,
                file TEXT,
                exclusions_json JSON DEFAULT '[]',
                scope TEXT,
                seq INTEGER,
                system BOOLEAN DEFAULT FALSE,
                provider TEXT,
                srctype TEXT DEFAULT 'feed'
            );
        """
        )
        try:
            self.ddl(
                f"ALTER TABLE {self.table_name} ADD COLUMN IF NOT EXISTS provider TEXT"
            )
        except Exception as e:
            logger.warning(f"Could not ensure provider column on {self.table_name}: {e}")
        try:
            self.ddl(
                f"ALTER TABLE {self.table_name} ADD COLUMN IF NOT EXISTS srctype TEXT DEFAULT 'feed'"
            )
        except Exception as e:
            logger.warning(f"Could not ensure srctype column on {self.table_name}: {e}")
        try:
            self.ddl(
                f"UPDATE {self.table_name} SET srctype = 'feed' WHERE srctype IS NULL"
            )
        except Exception as e:
            logger.warning(f"Could not backfill srctype on {self.table_name}: {e}")
        self.create_index("idx_categories_name", ["name"])
        self.create_index("idx_categories_seq", ["seq"])

    def from_dict(self, vo):
        vo = vo.copy()
        if "exclusions" in vo:
            vo.update({"exclusions_json": json.dumps(vo.pop("exclusions"))})
        if "srctype" not in vo or not vo["srctype"]:
            vo["srctype"] = "feed"
        # Exclude nested rules from direct serialization to rule_category table
        vo.pop("rules", None)
        return super().from_dict(vo)

    def to_dict(self, row, dependents=False):
        if row:
            row = row.copy()
            if "exclusions_json" in row:
                val = row.pop("exclusions_json")
                row.update({"exclusions": json.loads(val) if val else []})
            if "srctype" not in row or not row["srctype"]:
                row["srctype"] = "feed"
            # Retrieve associated rules from the rule table
            if dependents:
                with RuleDao() as rule_dao:
                    row["rules"] = rule_dao.get_by_category(row["_id"])
        return super().to_dict(row)

    def delete_by_id(self, cat_id: str) -> bool:
        with RuleDao() as rule_dao:
            rule_dao.delete_by_category(cat_id)
        return super().delete_by_id(cat_id)

    def get_by_id(self, cat_id: str, dependents: bool = True) -> Optional[Dict[str, Any]]:
        sql = f"SELECT * FROM {self.table_name} WHERE _id = ? LIMIT 1"
        rs = self._query(sql, (cat_id,), fetch=True)
        return self.to_dict(rs[0], dependents=dependents) if rs else None

    def get_by_name(self, name: str, dependents: bool = True) -> Optional[Dict[str, Any]]:
        sql = f"SELECT * FROM {self.table_name} WHERE name = ? ORDER BY seq ASC LIMIT 1"
        rs = self._query(sql, (name,), fetch=True)
        return self.to_dict(rs[0], dependents=dependents) if rs else None

    def get_by_name_ci(
        self, name: str, dependents: bool = False
    ) -> Optional[Dict[str, Any]]:
        """Case-insensitive lookup by category name, preferring user-owned categories."""
        clean_name = str(name or "").strip()
        if not clean_name:
            return None
        sql = (
            f"SELECT * FROM {self.table_name} "
            f"WHERE LOWER(TRIM(name)) = LOWER(TRIM(?)) "
            f"ORDER BY CASE WHEN srctype = 'user' THEN 0 ELSE 1 END, seq ASC NULLS LAST LIMIT 1"
        )
        rs = self._query(sql, (clean_name,), fetch=True)
        return self.to_dict(rs[0], dependents=dependents) if rs else None

    def get_next_user_id(self) -> str:
        """
        Generates the next available numeric category ID in the user range (1..899),
        starting at 100 when no IDs are present in that range.
        """
        sql = f"SELECT _id FROM {self.table_name}"
        rs = self._query(sql, fetch=True) or []
        used_ids = set()
        for row in rs:
            raw_id = str(row.get("_id") or "").strip()
            if raw_id.isdigit():
                val = int(raw_id)
                if 1 <= val <= 899:
                    used_ids.add(val)

        if not used_ids:
            return "100"

        candidate = max(used_ids) + 1
        if candidate <= 899 and candidate not in used_ids:
            return str(candidate)

        for num in range(1, 900):
            if num not in used_ids:
                return str(num)

        raise ValueError("No available category ID in range 1-899")

    def get_next_seq(self) -> int:
        """Returns the next execution sequence number for a new category."""
        sql = f"SELECT MAX(seq) AS max_seq FROM {self.table_name}"
        rs = self._query(sql, fetch=True) or []
        max_seq = rs[0].get("max_seq") if rs else None
        return int(max_seq) + 10 if max_seq is not None else 10

    def get_by_name_and_phases(
        self,
        name: str,
        phases: List[int],
        dependents: bool = False,
        include_system: bool = False,
    ) -> List[Dict[str, Any]]:
        where_clauses: List[str] = []
        params: List[Any] = []
        if not include_system:
            where_clauses.append("(system IS NULL OR system = FALSE)")
        where_clauses.append("name LIKE ?")
        params.append(f"%{name}%")
        if phases:
            placeholders = ", ".join(["?"] * len(phases))
            where_clauses.append(f"phase IN ({placeholders})")
            params.extend(phases)
        where_sql = f"WHERE {' AND '.join(where_clauses)}"
        sql = f"SELECT * FROM {self.table_name} {where_sql} ORDER BY seq ASC NULLS LAST, _id ASC"
        rs = self._query(sql, params, fetch=True)
        return [self.to_dict(row, dependents=dependents) for row in rs]

    def get_by_phases(
        self,
        phases: Optional[List[int]],
        dependents: bool = False,
        include_system: bool = False,
    ) -> List[Dict[str, Any]]:
        where_clauses: List[str] = []
        params: List[Any] = []
        if not include_system:
            where_clauses.append("(system IS NULL OR system = FALSE)")
        if phases:
            placeholders = ", ".join(["?"] * len(phases))
            where_clauses.append(f"phase IN ({placeholders})")
            params.extend(phases)
        where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""
        sql = f"SELECT * FROM {self.table_name} {where_sql} ORDER BY seq ASC NULLS LAST, _id ASC"
        rs = self._query(sql, params, fetch=True)
        return [self.to_dict(row, dependents=dependents) for row in rs]
