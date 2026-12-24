import datetime
import json
from typing import Dict, Any, Optional, List

import config
from api.middleware.logging_manager import logger
from api.middleware.repository.duck_db import DuckDAO
from api.model.config_model import ConfigSchema, ConfigBackupSchema, ChangeSchema


class ConfigBackupDao(DuckDAO):
    def __init__(self):
        super().__init__(
            db_path=config.DB_PATH,
            table_name="config_backup",
            schema=ConfigBackupSchema,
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
                scn TEXT,
                created_at TIMESTAMP,
                data JSON
            );
        """
        )
        self.create_index("idx_config_backup_scn", ["scn"])

    def to_dict(self, row):
        if row and "data" in row:
            if isinstance(row["data"], str):
                try:
                    row["data"] = json.loads(row["data"])
                except Exception:
                    pass
            if isinstance(row["data"], dict) and "services" in row["data"]:
                try:
                    for s in row["data"]["services"]:
                        c = s.pop("certificate", None)
                        if c:
                            s.update(
                                {
                                    "certificate": {
                                        "name": c["name"] if isinstance(c, dict) else c
                                    }
                                }
                            )
                except Exception:
                    pass
        return super().to_dict(row)

    def get_latest(self) -> Optional[Dict[str, Any]]:
        try:
            query = f"SELECT * FROM {self.table_name} ORDER BY _id DESC LIMIT 1"
            rs = self._query(query, fetch=True)
            return self.to_dict(rs[0]) if rs else None
        except Exception as e:
            logger.error(f"Error retrieving latest backup configuration: {str(e)}")
            return None

    def get_by_scn(self, scn: str) -> Optional[Dict[str, Any]]:
        try:
            query = f"SELECT * FROM {self.table_name} WHERE scn = ?"
            rs = self._query(query, (scn,), fetch=True)
            return self.to_dict(rs[0]) if rs else None
        except Exception as e:
            logger.error(
                f"Error retrieving backup configuration by SCN {scn}: {str(e)}"
            )
            return None

    def get_history(self, limit: int = 50, offset: int = 0) -> list:
        try:
            query = f"SELECT * FROM {self.table_name} ORDER BY _id DESC LIMIT ? OFFSET ?"
            rs = self._query(query, (limit, offset), fetch=True)
            return [self.to_dict(r) for r in rs] if rs else []
        except Exception as e:
            logger.error(f"Error retrieving configuration history: {str(e)}")
            return []

    def get_history_summary(self, limit: int = 50, offset: int = 0) -> list:
        """Returns lightweight history metadata and entity counts directly from DuckDB."""
        try:
            query = f"""
                SELECT
                    _id,
                    scn,
                    created_at,
                    COALESCE(json_array_length(json_extract(data, '$.services')), 0) AS services_count,
                    COALESCE(json_array_length(json_extract(data, '$.upstreams')), 0) AS upstreams_count,
                    COALESCE(json_array_length(json_extract(data, '$.sensors')), 0) AS sensors_count,
                    COALESCE(json_array_length(json_extract(data, '$.certificates')), 0) AS certificates_count,
                    sha256(CAST(data AS VARCHAR)) AS jcs_hash
                FROM {self.table_name}
                ORDER BY _id DESC
                LIMIT ? OFFSET ?
            """
            rs = self._query(query, (limit, offset), fetch=True)
            return [dict(r) for r in rs] if rs else []
        except Exception as e:
            logger.error(f"Error retrieving configuration history summary: {str(e)}")
            return []

    def count_all(self) -> int:
        try:
            query = f"SELECT COUNT(*) AS total FROM {self.table_name}"
            rs = self._query(query, fetch=True)
            return rs[0]["total"] if rs else 0
        except Exception as e:
            logger.error(f"Error counting configuration history: {str(e)}")
            return 0

    def get_predecessor(self, id_val: int) -> Optional[Dict[str, Any]]:
        try:
            query = f"SELECT * FROM {self.table_name} WHERE _id < ? ORDER BY _id DESC LIMIT 1"
            rs = self._query(query, (id_val,), fetch=True)
            return self.to_dict(rs[0]) if rs else None
        except Exception as e:
            logger.error(f"Error retrieving predecessor backup for ID {id_val}: {str(e)}")
            return None

    def delete_versions_by_ids(self, ids: List[int]) -> int:
        """Deletes backup configuration records matching the specified list of _id values."""
        if not ids:
            return 0
        try:
            placeholders = ",".join(["?"] * len(ids))
            query = f"DELETE FROM {self.table_name} WHERE _id IN ({placeholders})"
            self._query(query, ids)
            return len(ids)
        except Exception as e:
            logger.error(f"Error deleting backup configuration versions: {str(e)}")
            return 0

    def from_dict(self, vo):
        if "created_at" not in vo:
            vo.update({"created_at": datetime.datetime.now()})
        if "data" in vo and isinstance(vo["data"], dict):
            vo["data"] = json.dumps(vo["data"], default=str)
        return super().from_dict(vo)


class ConfigDao(DuckDAO):
    def __init__(self):
        super().__init__(
            db_path=config.DB_PATH, table_name="config", schema=ConfigSchema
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
                cluster_id TEXT,
                ca_certificate TEXT,
                ca_private TEXT,
                acme_directory_url TEXT,
                archive_json TEXT,
                logging_json TEXT,
                cache_json TEXT,
                purge_json TEXT,
                dns_resolver TEXT,
                ipxa_json TEXT,
                audit_json TEXT,
                ai_json TEXT,
                active_scn TEXT
            );
        """
        )
        for col_name in ("logging_json", "audit_json", "ai_json"):
            try:
                self.ddl(
                    f"ALTER TABLE {self.table_name} ADD COLUMN IF NOT EXISTS {col_name} TEXT;"
                )
            except Exception as e:
                logger.warning(f"Could not ensure {col_name} column on {self.table_name}: {e}")

    def from_dict(self, vo):
        if "archive" in vo:
            vo.update({"archive_json": json.dumps(vo.pop("archive"), default=str)})
        if "logging" in vo:
            vo.update({"logging_json": json.dumps(vo.pop("logging"), default=str)})
        if "purge" in vo:
            vo.update({"purge_json": json.dumps(vo.pop("purge"), default=str)})
        if "cache" in vo:
            vo.update({"cache_json": json.dumps(vo.pop("cache"), default=str)})
        if "ipxa" in vo:
            vo.update({"ipxa_json": json.dumps(vo.pop("ipxa"), default=str)})
        if "audit" in vo:
            vo.update({"audit_json": json.dumps(vo.pop("audit"), default=str)})
        if "ai" in vo:
            vo.update({"ai_json": json.dumps(vo.pop("ai"), default=str)})
        return super().from_dict(vo)

    def to_dict(self, row):
        if row:
            if "archive_json" in row:
                val = row.pop("archive_json")
                row.update({"archive": json.loads(val) if val else None})
            if "logging_json" in row:
                val = row.pop("logging_json")
                row.update({"logging": json.loads(val) if val else None})
            if "purge_json" in row:
                val = row.pop("purge_json")
                row.update({"purge": json.loads(val) if val else None})
            if "cache_json" in row:
                val = row.pop("cache_json")
                row.update({"cache": json.loads(val) if val else None})
            if "ipxa_json" in row:
                val = row.pop("ipxa_json")
                row.update({"ipxa": json.loads(val) if val else None})
            if "audit_json" in row:
                val = row.pop("audit_json")
                row.update({"audit": json.loads(val) if val else {"retain_versions": 50}})
            elif "audit" not in row:
                row.update({"audit": {"retain_versions": 50}})
            if "ai_json" in row:
                val = row.pop("ai_json")
                row.update({"ai": json.loads(val) if val else None})
        return super().to_dict(row)

    def get_active(self) -> Optional[Dict[str, Any]]:
        try:
            query = f"select * from {self.table_name}"
            rs = self._query(query, fetch=True)
            return self.to_dict(rs[0]) if rs else None
        except Exception as e:
            logger.error(f"Error retrieving active configuration: {str(e)}")
            raise

    def get_active_scn(self) -> Optional[str]:
        active = self.get_active()
        return active.get("active_scn") if active else None


class ChangeDao(DuckDAO):
    def __init__(self):
        super().__init__(
            db_path=config.DB_PATH, table_name="changes", schema=ChangeSchema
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
                name TEXT
            );
        """
        )
        self.create_index("idx_changes_name", ["name"])

    def has_certificate_change(self) -> bool:
        try:
            query = f"SELECT COUNT(*) as count FROM {self.table_name} WHERE name = 'certificate'"
            rs = self._query(query, fetch=True)
            return rs[0]["count"] > 0
        except Exception as e:
            logger.error(f"Error checking for certificate change: {str(e)}")
            return False
