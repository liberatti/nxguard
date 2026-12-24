from datetime import datetime
from typing import Optional, Dict, Any

import config
from api.middleware.logging_manager import logger
from api.middleware.repository.duck_db import DuckDAO
from api.model.acme_model import ChallengeSchema


class ChallengeDao(DuckDAO):

    def __init__(self):
        super().__init__(
            db_path=config.DB_PATH,
            table_name="challenge",
            schema=ChallengeSchema,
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
                key TEXT,
                content TEXT,
                issued TIMESTAMP
            );
        """
        )
        try:
            self.ddl(
                f"ALTER TABLE {self.table_name} ADD COLUMN IF NOT EXISTS issued TIMESTAMP;"
            )
        except Exception as e:
            logger.warning(f"Could not ensure issued column on {self.table_name}: {e}")
        self.create_index("idx_challenge_key", ["key"])
        self.create_index("idx_challenge_issued", ["issued"])

    def get_by_key(self, key: str) -> Optional[Dict[str, Any]]:
        try:
            query = f"select * from {self.table_name} where key = ?"
            rs = self._query(query, (key,), fetch=True)
            return self.to_dict(rs[0]) if rs else None
        except Exception as e:
            logger.error(f"Error retrieving challenge by key: {str(e)}")
            raise

    def delete_issued_before(self, dt: datetime) -> None:
        try:
            query = f"DELETE FROM {self.table_name} WHERE issued < ?"
            self._query(query, (dt,))
        except Exception as e:
            logger.error(f"Error deleting expired challenges: {str(e)}")
            raise
