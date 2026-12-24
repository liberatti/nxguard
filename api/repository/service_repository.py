import json
from typing import Dict, Any, List, Optional, Union

import config
from api.middleware.logging_manager import logger
from api.middleware.repository.duck_db import DuckDAO
from api.repository.certificate_repository import CertificateDao
from api.repository.route_repository import RouteDao
from api.repository.tls_profile_repository import TlsProfileDao
from api.model.service_model import ServiceSchema
from api.model.tls_profile_model import DEFAULT_TLS_PROFILE_NAME


class ServiceDao(DuckDAO):
    def __init__(self):
        super().__init__(
            db_path=config.DB_PATH, table_name="service", schema=ServiceSchema
        )
        self.certificateDao = CertificateDao(conn=self.conn)
        self.routeDao = RouteDao(conn=self.conn)
        self.tlsProfileDao = TlsProfileDao(conn=self.conn)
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
                certificate_id INTEGER,
                name TEXT,
                body_limit INTEGER,
                timeout INTEGER,
                active BOOLEAN,
                buffer INTEGER,
                rate_limit_per_sec INTEGER,
                bindings JSON,
                headers JSON,
                compression_types JSON,
                sans JSON,
                ssl_protocols JSON,
                ssl_client_ca TEXT,
                ssl_client_auth BOOLEAN DEFAULT 0
            );
        """
        )
        self.create_index("idx_service_name", ["name"])
        self.create_index("idx_service_certificate_id", ["certificate_id"])

    def _migrate_v2(self):
        self.ddl(
            f"ALTER TABLE {self.table_name} ADD COLUMN IF NOT EXISTS tls_profile_id INTEGER"
        )
        self.create_index("idx_service_tls_profile_id", ["tls_profile_id"])
        self.tlsProfileDao.ensure_default_profiles()

        rows = self._query(
            f"SELECT _id, ssl_protocols FROM {self.table_name} WHERE tls_profile_id IS NULL",
            fetch=True,
        )
        if not rows:
            return

        profile_ids: Dict[str, Any] = {}
        for profile_name in (
            "default-legacy-compatible-v1",
            "default-modern-13-v1",
            DEFAULT_TLS_PROFILE_NAME,
        ):
            rec = self.tlsProfileDao.get_by_name(profile_name)
            if rec and rec.get("_id") is not None:
                profile_ids[profile_name] = rec["_id"]

        for row in rows:
            raw_protos = row.get("ssl_protocols")
            if isinstance(raw_protos, str):
                try:
                    protos = json.loads(raw_protos)
                except (json.JSONDecodeError, TypeError):
                    protos = []
            elif isinstance(raw_protos, list):
                protos = raw_protos
            else:
                protos = []

            proto_set = {str(p).strip() for p in protos if str(p).strip()}
            if "TLSv1" in proto_set or "TLSv1.1" in proto_set:
                target_name = "default-legacy-compatible-v1"
            elif proto_set and proto_set == {"TLSv1.3"}:
                target_name = "default-modern-13-v1"
            else:
                target_name = DEFAULT_TLS_PROFILE_NAME

            target_id = profile_ids.get(target_name)
            if target_id is not None:
                self._query(
                    f"UPDATE {self.table_name} SET tls_profile_id = ? WHERE _id = ?",
                    (target_id, row["_id"]),
                )

    def from_dict(self, vo: Dict[str, Any]) -> Dict[str, Any]:
        vo = dict(vo)
        vo.pop("render_name", None)
        for field in [
            "bindings",
            "headers",
            "compression_types",
            "sans",
            "ssl_protocols",
        ]:
            if field in vo and vo[field] is not None and not isinstance(vo[field], str):
                vo[field] = json.dumps(vo[field])

        if "certificate" in vo:
            cert = vo.pop("certificate")
            if cert:
                if "_id" in cert:
                    vo["certificate_id"] = cert["_id"]
                elif "name" in cert:
                    crt = self.certificateDao.get_by_name(cert["name"])
                    if crt:
                        vo["certificate_id"] = crt["_id"]
            else:
                vo["certificate_id"] = None

        if "tls_profile" in vo:
            tp = vo.pop("tls_profile")
            if tp:
                if isinstance(tp, dict):
                    if "_id" in tp and tp["_id"] is not None:
                        vo["tls_profile_id"] = tp["_id"]
                    elif "name" in tp and tp["name"]:
                        found = self.tlsProfileDao.get_by_name(tp["name"])
                        if found:
                            vo["tls_profile_id"] = found["_id"]
            else:
                vo["tls_profile_id"] = None
        return super().from_dict(vo)

    def to_dict(
        self, vo: Optional[Dict[str, Any]], dependents: bool = True
    ) -> Optional[Dict[str, Any]]:
        if not vo:
            return vo
        super().to_dict(vo)

        if "certificate_id" in vo:
            crt_id = vo.pop("certificate_id")
            if crt_id:
                if dependents:
                    vo["certificate"] = self.certificateDao.get_by_id(crt_id)
                else:
                    vo["certificate"] = self.certificateDao.get_desc_by_id(crt_id) or {
                        "_id": crt_id
                    }

        if "tls_profile_id" in vo:
            tp_id = vo.pop("tls_profile_id")
            if tp_id:
                if dependents:
                    vo["tls_profile"] = self.tlsProfileDao.get_by_id(tp_id)
                else:
                    vo["tls_profile"] = self.tlsProfileDao.get_desc_by_id(tp_id) or {
                        "_id": tp_id
                    }

        vo["bindings"] = (
            json.loads(vo.get("bindings", "[]"))
            if isinstance(vo.get("bindings"), str)
            else vo.get("bindings", [])
        )
        vo["compression_types"] = (
            json.loads(vo.get("compression_types", "[]"))
            if isinstance(vo.get("compression_types"), str)
            else vo.get("compression_types", [])
        )
        vo["sans"] = (
            json.loads(vo.get("sans", "[]"))
            if isinstance(vo.get("sans"), str)
            else vo.get("sans", [])
        )
        vo["headers"] = (
            json.loads(vo.get("headers", "[]"))
            if isinstance(vo.get("headers"), str)
            else vo.get("headers", [])
        )
        vo["ssl_protocols"] = (
            json.loads(vo.get("ssl_protocols", "[]"))
            if isinstance(vo.get("ssl_protocols"), str)
            else vo.get("ssl_protocols", [])
        )
        if (
            not vo["ssl_protocols"]
            and isinstance(vo.get("tls_profile"), dict)
            and vo["tls_profile"].get("protocols")
        ):
            vo["ssl_protocols"] = list(vo["tls_profile"]["protocols"])
        vo["routes"] = self.routeDao.get_all_by_service_id(
            vo["_id"], dependents=dependents
        )
        return vo

    def get_all(
        self, pagination=None, order_by=None, dependents: bool = True
    ) -> Dict[str, Any]:
        sql = f"SELECT * FROM {self.table_name}"
        if order_by:
            sql += f" ORDER BY {order_by}"

        count_sql = f"SELECT COUNT(*) as total FROM {self.table_name}"
        total = self._query(count_sql, fetch=True)[0]["total"]

        if pagination:
            page = pagination.get("page", 1)
            per_page = pagination.get("per_page", 10)
            offset = (page - 1) * per_page
            sql += f" LIMIT {per_page} OFFSET {offset}"
            pagination["total_elements"] = total
        else:
            pagination = {"total_elements": total, "page": 1, "per_page": total}

        rs = self._query(sql, fetch=True)
        rows = [self.to_dict(row, dependents=dependents) for row in rs] if rs else []

        return {"metadata": pagination, "data": rows}

    def persist(self, vo: Dict[str, Any]) -> Optional[Any]:
        routes = vo.pop("routes", None)
        pk_val = super().persist(vo)
        if pk_val and routes is not None:
            self.routeDao.delete_by_service_id(pk_val)
            for route in routes:
                route.pop("_id", None)
                route.update({"service_id": pk_val})
                self.routeDao.persist(route)
        return pk_val

    def persist_many(self, arr: List[Dict[str, Any]]):
        if not arr:
            return False
        pks = []
        for s in arr:
            pk_val = self.persist(s)
            if pk_val:
                pks.append(pk_val)
        return pks

    def update_by_id(self, id: str, vo: Dict[str, Any]) -> bool:
        routes = vo.pop("routes", None)
        result = super().update_by_id(id, vo)
        if result and routes is not None:
            self.routeDao.delete_by_service_id(id)
            for route in routes:
                route.pop("_id", None)
                route.update({"service_id": int(id)})
                self.routeDao.persist(route)
        return result

    def delete_by_id(self, id: str) -> Optional[Dict[str, Any]]:
        self.routeDao.delete_by_service_id(id)
        return super().delete_by_id(id)

    def delete_all(self):
        self.routeDao.delete_all()
        super().delete_all()

    def get_by_sans(
        self, sans: List[str], active: Optional[bool] = None
    ) -> Optional[Dict[str, Any]]:
        try:
            if not sans:
                return None
            query = f"SELECT * FROM {self.table_name} WHERE list_has_any(CAST(sans AS VARCHAR[]), ?)"            
            logger.debug(query)
            rows = self._query(query, params=(sans,), fetch=True)
            if not rows:
                return None
            vo = rows[0]
            return self.to_dict(vo) if vo else None
        except Exception as e:
            logger.error(f"Error retrieving service by SANs: {str(e)}")
            raise

    def get_all_by_certificate_id(self, certificate_id: str) -> List[Dict[str, Any]]:
        try:
            query = f"SELECT * from {self.table_name} where certificate_id = '{certificate_id}' and active = 1"
            logger.debug(query)
            rows = list(self._query(query, fetch=True))
            for r in rows:
                self.to_dict(r)
            return rows
        except Exception as e:
            logger.error(f"Error retrieving services by certificate: {str(e)}")
            raise

    def count_by_certificate_ids(self) -> Dict[Union[int, str], int]:
        """
        Count the number of services using each certificate.

        Returns:
            Dict[Union[int, str], int]: Mapping of certificate_id to count of services.
        """
        try:
            query = f"SELECT certificate_id, COUNT(*) as count FROM {self.table_name} WHERE certificate_id IS NOT NULL GROUP BY certificate_id"
            rows = self._query(query, fetch=True)
            counts: Dict[Union[int, str], int] = {}
            if rows:
                for r in rows:
                    cid = r.get("certificate_id")
                    if cid is not None:
                        cnt = int(r.get("count", 0))
                        try:
                            counts[int(cid)] = cnt
                        except (ValueError, TypeError):
                            pass
                        counts[str(cid)] = cnt
            return counts
        except Exception as e:
            logger.error(f"Error counting services by certificate: {str(e)}")
            return {}

    def count_by_certificate_id(self, certificate_id: Union[int, str]) -> int:
        """
        Count the number of services using a specific certificate.

        Args:
            certificate_id: The ID of the certificate.

        Returns:
            int: Number of services using the certificate.
        """
        try:
            query = f"SELECT COUNT(*) as count FROM {self.table_name} WHERE certificate_id = ?"
            rows = self._query(query, (certificate_id,), fetch=True)
            return int(rows[0]["count"]) if rows else 0
        except Exception as e:
            logger.error(f"Error counting services for certificate {certificate_id}: {str(e)}")
            return 0

    def count_by_tls_profile_ids(self) -> Dict[Union[int, str], int]:
        """Count the number of services using each TLS profile."""
        try:
            query = f"SELECT tls_profile_id, COUNT(*) as count FROM {self.table_name} WHERE tls_profile_id IS NOT NULL GROUP BY tls_profile_id"
            rows = self._query(query, fetch=True)
            counts: Dict[Union[int, str], int] = {}
            if rows:
                for r in rows:
                    tid = r.get("tls_profile_id")
                    if tid is not None:
                        cnt = int(r.get("count", 0))
                        try:
                            counts[int(tid)] = cnt
                        except (ValueError, TypeError):
                            pass
                        counts[str(tid)] = cnt
            return counts
        except Exception as e:
            logger.error(f"Error counting services by TLS profile: {str(e)}")
            return {}

    def count_by_tls_profile_id(self, tls_profile_id: Union[int, str]) -> int:
        """Count the number of services using a specific TLS profile."""
        try:
            query = f"SELECT COUNT(*) as count FROM {self.table_name} WHERE tls_profile_id = ?"
            rows = self._query(query, (tls_profile_id,), fetch=True)
            return int(rows[0]["count"]) if rows else 0
        except Exception as e:
            logger.error(f"Error counting services for TLS profile {tls_profile_id}: {str(e)}")
            return 0

    def search(
        self,
        query: str = None,
        pagination: dict = None,
        order_by: str = None,
        active: str = None,
        ssl: str = None,
    ) -> dict:
        has_filters = any(v and str(v).strip() for v in (query, active, ssl))
        if not has_filters:
            return self.get_all(pagination=pagination, order_by=order_by)

        clauses = []
        params = []

        if query and query.strip():
            term = f"%{query.strip().lower()}%"
            clauses.append("(LOWER(name) LIKE ? OR LOWER(CAST(sans AS TEXT)) LIKE ?)")
            params.extend([term, term])

        if active and active.strip():
            a_val = active.strip().lower()
            if a_val in ("true", "1", "active"):
                clauses.append("active = true")
            elif a_val in ("false", "0", "inactive"):
                clauses.append("active = false")

        if ssl and ssl.strip():
            s_val = ssl.strip().lower()
            if s_val in ("true", "1", "ssl", "https"):
                clauses.append("certificate_id IS NOT NULL")
            elif s_val in ("false", "0", "http"):
                clauses.append("certificate_id IS NULL")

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

    def get_detection_only_routes_grouped_by_service(
        self,
        service_name: Optional[str] = None,
        route_name: Optional[str] = None,
        sensor_name: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Return routes configured with monitor_only=True and an attached sensor,
        grouped by service.
        """
        try:
            sql = (
                f"SELECT "
                f"s._id AS service_id, "
                f"s.name AS service_name, "
                f"s.active AS service_active, "
                f"r._id AS route_id, "
                f"r.name AS route_name, "
                f"r.type AS route_type, "
                f"r.paths AS route_paths, "
                f"sn._id AS sensor_id, "
                f"sn.name AS sensor_name "
                f"FROM {self.table_name} s "
                f"INNER JOIN {self.routeDao.table_name} r ON r.service_id = s._id "
                f"INNER JOIN {self.routeDao.sensorDao.table_name} sn ON sn._id = r.sensor_id "
                f"WHERE r.monitor_only = TRUE AND r.sensor_id IS NOT NULL"
            )
            params: List[Any] = []
            if service_name and str(service_name).strip():
                sql += " AND LOWER(s.name) = LOWER(?)"
                params.append(str(service_name).strip())
            if route_name and str(route_name).strip():
                sql += " AND LOWER(r.name) = LOWER(?)"
                params.append(str(route_name).strip())
            if sensor_name and str(sensor_name).strip():
                sql += " AND LOWER(sn.name) = LOWER(?)"
                params.append(str(sensor_name).strip())
            sql += " ORDER BY LOWER(s.name) ASC, LOWER(r.name) ASC"

            rows = self._query(sql, tuple(params), fetch=True) or []
            grouped: Dict[int, Dict[str, Any]] = {}
            sensor_sets: Dict[int, set] = {}

            for row in rows:
                service_id = int(row["service_id"])
                route_id = int(row["route_id"])
                sensor_id = int(row["sensor_id"])
                svc_name = str(row.get("service_name") or "unknown")
                rt_name = str(row.get("route_name") or "unknown")
                rt_type = str(row.get("route_type") or "")
                sn_name = str(row.get("sensor_name") or "unknown")

                raw_paths = row.get("route_paths")
                if isinstance(raw_paths, str):
                    try:
                        parsed = json.loads(raw_paths)
                        parsed_paths = parsed if isinstance(parsed, list) else []
                    except (json.JSONDecodeError, TypeError):
                        parsed_paths = []
                elif isinstance(raw_paths, list):
                    parsed_paths = list(raw_paths)
                else:
                    parsed_paths = []

                if service_id not in grouped:
                    grouped[service_id] = {
                        "service_id": service_id,
                        "service": svc_name,
                        "active": bool(row.get("service_active")),
                        "sensors": [],
                        "route_count": 0,
                        "routes": [],
                    }
                    sensor_sets[service_id] = set()

                sensor_sets[service_id].add(sn_name)
                grouped[service_id]["routes"].append(
                    {
                        "route_id": route_id,
                        "route": rt_name,
                        "type": rt_type,
                        "paths": parsed_paths,
                        "sensor_id": sensor_id,
                        "sensor": sn_name,
                    }
                )

            result: List[Dict[str, Any]] = []
            for service_id, group in grouped.items():
                group["sensors"] = sorted(sensor_sets[service_id])
                group["route_count"] = len(group["routes"])
                result.append(group)

            result.sort(key=lambda g: (-g["route_count"], g["service"].lower()))
            return result
        except Exception as e:
            logger.error(f"Error retrieving DetectionOnly routes grouped by service: {str(e)}")
            raise
