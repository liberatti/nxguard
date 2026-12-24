import json
from typing import Dict, Any, List, Optional, Union

import config
from api.middleware.logging_manager import logger
from api.middleware.repository.duck_db import DuckDAO
from api.repository.upstream_repository import UpstreamDao
from api.repository.sensor_repository import SensorDao
from api.model.route_model import RouteSchema


class RouteDao(DuckDAO):
    def __init__(self, conn=None):
        super().__init__(
            db_path=config.DB_PATH, table_name="routes", schema=RouteSchema, conn=conn
        )
        self.upstreamDao = UpstreamDao(conn=self.conn)
        self.sensorDao = SensorDao(conn=self.conn)
        self.ensure_migrations()

    def get_migrations(self):
        return [(1, self._migrate_v1), (2, self._migrate_v2)]

    def create_schema(self):
        self.ensure_migrations()

    def _migrate_v1(self):
        self.ddl(
            f"""
            CREATE TABLE IF NOT EXISTS {self.table_name} (
                _id INTEGER PRIMARY KEY AUTOINCREMENT,
                service_id INTEGER,
                upstream_id INTEGER,
                sensor_id INTEGER,
                monitor_only BOOLEAN,
                preserve_host BOOLEAN DEFAULT TRUE,
                upstream_host TEXT,
                name TEXT,
                type TEXT,
                paths JSON,
                cache_methods JSON,
                allowed_methods JSON,
                allowed_content_type JSON,
                redirect JSON
            );
        """
        )
        self.create_index("idx_routes_service_id", ["service_id"])
        self.create_index("idx_routes_upstream_id", ["upstream_id"])
        self.create_index("idx_routes_sensor_id", ["sensor_id"])

    def _migrate_v2(self):
        self.ddl(
            f"ALTER TABLE {self.table_name} ADD COLUMN IF NOT EXISTS preserve_host BOOLEAN DEFAULT TRUE"
        )
        self.ddl(
            f"ALTER TABLE {self.table_name} ADD COLUMN IF NOT EXISTS upstream_host TEXT"
        )

    ROUTE_COLS = {
        "_id",
        "service_id",
        "upstream_id",
        "sensor_id",
        "monitor_only",
        "preserve_host",
        "upstream_host",
        "name",
        "type",
        "paths",
        "cache_methods",
        "allowed_methods",
        "allowed_content_type",
        "redirect",
    }

    def from_dict(self, vo: Dict[str, Any]) -> Dict[str, Any]:
        vo = vo.copy()
        for field in [
            "paths",
            "allowed_methods",
            "allowed_content_type",
            "redirect",
            "cache_methods",
        ]:
            if field in vo and vo[field] is not None and not isinstance(vo[field], str):
                vo[field] = json.dumps(vo[field])

        if "upstream" in vo:
            ups = vo.pop("upstream")
            if ups:
                if "_id" in ups:
                    vo["upstream_id"] = ups["_id"]
                elif "name" in ups:
                    upstream_record = self.upstreamDao.get_by_name(ups["name"])
                    if upstream_record:
                        vo["upstream_id"] = upstream_record["_id"]

        if "sensor" in vo:
            sns = vo.pop("sensor")
            if sns:
                if "_id" in sns:
                    vo["sensor_id"] = sns["_id"]
                elif "name" in sns:
                    sensor_record = self.sensorDao.get_by_name(sns["name"])
                    if sensor_record:
                        vo["sensor_id"] = sensor_record["_id"]

        vo = {k: v for k, v in vo.items() if k in self.ROUTE_COLS}
        return super().from_dict(vo)

    def to_dict(self, vo: Optional[Dict[str, Any]], dependents: bool = True) -> Optional[Dict[str, Any]]:
        if not vo:
            return vo
        super().to_dict(vo)
        if vo.get("preserve_host") is None:
            vo["preserve_host"] = True
        for field in [
            "paths",
            "allowed_methods",
            "allowed_content_type",
            "redirect",
            "cache_methods",
        ]:
            if field in vo and isinstance(vo[field], str):
                try:
                    vo[field] = json.loads(vo[field])
                except (json.JSONDecodeError, TypeError):
                    pass
        upstream_id = vo.pop("upstream_id", None)
        if upstream_id:
            if dependents:
                vo["upstream"] = self.upstreamDao.get_by_id(upstream_id)
            else:
                vo["upstream"] = self.upstreamDao.get_desc_by_id(upstream_id) or {"_id": upstream_id}
        sensor_id = vo.pop("sensor_id", None)
        if sensor_id:
            if dependents:
                vo["sensor"] = self.sensorDao.get_by_id(sensor_id)
            else:
                vo["sensor"] = self.sensorDao.get_desc_by_id(sensor_id) or {"_id": sensor_id}
        vo.pop("service_id", None)
        return vo

    def get_all_by_service_id(self, service_id: Any, dependents: bool = True) -> List[Dict[str, Any]]:
        try:
            query = f"SELECT * FROM {self.table_name} WHERE service_id = ?"
            logger.debug(query)
            rows = self._query(query, (int(service_id),), fetch=True)
            return [self.to_dict(r, dependents=dependents) for r in rows] if rows else []
        except Exception as e:
            logger.error(f"Error retrieving routes by service_id: {str(e)}")
            raise

    def get_by_upstream_id(self, upstream_id: Union[int, str]) -> List[Dict[str, Any]]:
        try:
            uid = int(upstream_id)
        except (ValueError, TypeError):
            return []
        try:
            query = f"SELECT _id, name, service_id FROM {self.table_name} WHERE upstream_id = ?"
            logger.debug(query)
            rows = self._query(query, (uid,), fetch=True)
            return [
                {
                    "route_id": r["_id"],
                    "route_name": r.get("name"),
                    "service_id": r.get("service_id"),
                }
                for r in (rows or [])
            ]
        except Exception as e:
            logger.error(f"Error retrieving routes by upstream_id: {str(e)}")
            raise

    def count_by_upstream_ids(self) -> Dict[Union[int, str], int]:
        try:
            query = (
                f"SELECT upstream_id, COUNT(*) AS count FROM {self.table_name} "
                f"WHERE upstream_id IS NOT NULL GROUP BY upstream_id"
            )
            rows = self._query(query, fetch=True)
            counts: Dict[Union[int, str], int] = {}
            if rows:
                for r in rows:
                    uid = r.get("upstream_id")
                    if uid is not None:
                        cnt = int(r.get("count", 0))
                        try:
                            counts[int(uid)] = cnt
                        except (ValueError, TypeError):
                            pass
                        counts[str(uid)] = cnt
            return counts
        except Exception as e:
            logger.error(f"Error counting routes by upstream: {str(e)}")
            return {}

    def count_by_upstream_id(self, upstream_id: Union[int, str]) -> int:
        try:
            uid = int(upstream_id)
        except (ValueError, TypeError):
            return 0
        try:
            query = f"SELECT COUNT(*) AS count FROM {self.table_name} WHERE upstream_id = ?"
            rows = self._query(query, (uid,), fetch=True)
            return int(rows[0]["count"]) if rows else 0
        except Exception as e:
            logger.error(f"Error counting routes for upstream {upstream_id}: {str(e)}")
            return 0

    def delete_by_service_id(self, service_id: Any) -> bool:
        try:
            query = f"DELETE FROM {self.table_name} WHERE service_id = ?"
            logger.debug(query)
            self._query(query, (int(service_id),))
            if self.auto_commit:
                self.commit()
            return True
        except Exception as e:
            logger.error(f"Error deleting routes by service_id: {str(e)}")
            raise
