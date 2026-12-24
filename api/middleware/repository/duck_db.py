import os
import re
import threading
from typing import Callable, List, Optional, Sequence, Tuple
import duckdb

from marshmallow import Schema, fields

from api.middleware.logging_manager import logger
from api.middleware.repository.schemas.page_meta_schema import PageMetaSchema

_REGISTRY_LOCK = threading.RLock()
_MASTER_CONNECTIONS: dict[str, duckdb.DuckDBPyConnection] = {}
_WRITE_LOCKS: dict[str, threading.RLock] = {}
_INITIALIZED_SCHEMAS: set[tuple[str, str]] = set()
_READ_ONLY_PREFIXES = ("SELECT", "WITH", "PRAGMA", "EXPLAIN", "DESCRIBE", "SHOW")


def validate_identifier(name: str) -> str:
    """
    Validates that a SQL identifier (table, sequence, or column name)
    contains only valid alphanumeric and underscore characters.
    """
    if not isinstance(name, str) or not re.fullmatch(r"^[a-zA-Z_][a-zA-Z0-9_]*$", name):
        raise ValueError(f"Invalid or unsafe SQL identifier: '{name}'")
    return name


def quote_identifier(name: str) -> str:
    """
    Validates and safely quotes a SQL identifier with double quotes.
    """
    valid_name = validate_identifier(name)
    escaped = valid_name.replace('"', '""')
    return f'"{escaped}"'


class DuckDAO:
    """
    Data Access Object for DuckDB.

    Provides a standard interface for CRUD operations on a DuckDB table
    with support for Marshmallow schemas and pagination.
    """

    def __init__(
        self,
        db_path: str,
        table_name: str,
        schema: type[Schema] | None = None,
        conn: duckdb.DuckDBPyConnection | None = None,
        auto_commit: bool = True,
        db_name: str = "app.duckdb",
    ):
        """
        Initializes the DuckDAO with connection details and optional schema.

        Args:
            db_path (str): Path to the directory containing the DuckDB database.
            table_name (str): Name of the table to operate on.
            schema (type[Schema], optional): Marshmallow schema for serialization. Defaults to None.
            conn (duckdb.DuckDBPyConnection, optional): Existing connection. Defaults to None.
            auto_commit (bool, optional): Whether to commit changes automatically. Defaults to True.
            db_name (str, optional): Database filename. Defaults to "app.duckdb".
        """
        self.table_name = quote_identifier(table_name)
        self.schema = schema() if schema else None
        self.pageSchema = None
        self.db_path = db_path
        self.db_name = db_name
        self.conn = conn
        self._owns_conn = conn is None
        self.auto_commit = auto_commit

        if schema:
            page_class = type(
                "pagination",
                (Schema,),
                {
                    "metadata": fields.Nested(PageMetaSchema, many=False),
                    "data": fields.Nested(schema, many=True),
                },
            )
            self.pageSchema = page_class()
        if not self.is_connected():
            self.connect()

    def _get_db_file(self) -> str:
        """Returns the canonical absolute path to the DuckDB database file."""
        return os.path.abspath(os.path.join(self.db_path, self.db_name))

    @classmethod
    def _get_master_connection(cls, db_file: str) -> duckdb.DuckDBPyConnection:
        """Returns the process-wide singleton master connection for a DuckDB file."""
        with _REGISTRY_LOCK:
            master = _MASTER_CONNECTIONS.get(db_file)
            if master is None:
                os.makedirs(os.path.dirname(db_file), exist_ok=True)
                master = duckdb.connect(db_file)
                _MASTER_CONNECTIONS[db_file] = master
                _WRITE_LOCKS.setdefault(db_file, threading.RLock())
            return master

    @classmethod
    def get_write_lock(cls, db_file: str) -> threading.RLock:
        """Returns the per-file reentrant write lock for DuckDB writes."""
        abs_path = os.path.abspath(db_file)
        with _REGISTRY_LOCK:
            return _WRITE_LOCKS.setdefault(abs_path, threading.RLock())

    def _write_lock(self) -> threading.RLock:
        """Returns the write lock associated with this DAO's database file."""
        return self.get_write_lock(self._get_db_file())

    @classmethod
    def close_database(cls, db_file: str) -> None:
        """Closes and removes the cached master connection and schema flags for db_file."""
        abs_path = os.path.abspath(db_file)
        with _REGISTRY_LOCK:
            master = _MASTER_CONNECTIONS.pop(abs_path, None)
            if master is not None:
                try:
                    master.close()
                except Exception:
                    pass
            stale_keys = {entry for entry in _INITIALIZED_SCHEMAS if entry[0] == abs_path}
            _INITIALIZED_SCHEMAS.difference_update(stale_keys)

    def ensure_schema(self, schema_fn) -> None:
        """Runs schema initialization once per process per database file and table."""
        schema_key = (self._get_db_file(), self.table_name)
        if schema_key in _INITIALIZED_SCHEMAS:
            return
        with self._write_lock():
            with _REGISTRY_LOCK:
                if schema_key in _INITIALIZED_SCHEMAS:
                    return
            schema_fn()
            with _REGISTRY_LOCK:
                _INITIALIZED_SCHEMAS.add(schema_key)

    def get_migrations(self) -> List[Tuple[int, Callable[[], None]]]:
        """Returns ordered (version, migration_fn) pairs for this DAO."""
        return []

    def ensure_migrations(
        self, migrations: Optional[Sequence[Tuple[int, Callable[[], None]]]] = None
    ) -> None:
        """Runs pending versioned schema migrations once per process per db/table."""
        target_migrations = (
            list(migrations) if migrations is not None else self.get_migrations()
        )
        if not target_migrations:
            return
        self.ensure_schema(lambda: self.apply_migrations(target_migrations))

    def _ensure_migrations_table(self) -> None:
        sql = """
            CREATE TABLE IF NOT EXISTS _schema_migrations (
                table_name TEXT PRIMARY KEY,
                version INTEGER NOT NULL,
                updated_at TIMESTAMP
            );
        """
        cursor = self.conn.cursor()
        try:
            cursor.execute(sql)
        finally:
            cursor.close()

    def _get_schema_version(self) -> int:
        raw_table = self.table_name.strip('"')
        cursor = self.conn.cursor()
        try:
            cursor.execute(
                "SELECT version FROM _schema_migrations WHERE table_name = ? LIMIT 1",
                (raw_table,),
            )
            row = cursor.fetchone()
            return int(row[0]) if row and row[0] is not None else 0
        finally:
            cursor.close()

    def _set_schema_version(self, version: int) -> None:
        raw_table = self.table_name.strip('"')
        cursor = self.conn.cursor()
        try:
            cursor.execute(
                """
                INSERT INTO _schema_migrations (table_name, version, updated_at)
                VALUES (?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT (table_name) DO UPDATE SET
                    version = excluded.version,
                    updated_at = excluded.updated_at
                """,
                (raw_table, int(version)),
            )
        finally:
            cursor.close()

    def apply_migrations(
        self, migrations: Sequence[Tuple[int, Callable[[], None]]]
    ) -> None:
        """Applies any migrations with version > recorded _schema_migrations version."""
        with self._write_lock():
            self._ensure_migrations_table()
            current_version = self._get_schema_version()
            for version, migration_fn in sorted(migrations, key=lambda item: item[0]):
                if version <= current_version:
                    continue
                migration_fn()
                self._set_schema_version(version)
                current_version = version
            if self.auto_commit:
                self.commit()

    def create_index(
        self, index_name: str, columns: Sequence[str], unique: bool = False
    ) -> None:
        """Creates an index on this DAO's table if it does not already exist."""
        quoted_index = quote_identifier(index_name)
        quoted_cols = ", ".join(quote_identifier(col) for col in columns)
        unique_kw = "UNIQUE " if unique else ""
        self.ddl(
            f"CREATE {unique_kw}INDEX IF NOT EXISTS {quoted_index} "
            f"ON {self.table_name} ({quoted_cols});"
        )

    def connect(self) -> None:
        """Establishes a lightweight cursor from the shared DuckDB master connection."""
        if not self.is_connected():
            db_file = self._get_db_file()
            logger.debug(f"DuckDAO: {db_file}")
            master = self._get_master_connection(db_file)
            self.conn = master.cursor()
            self._owns_conn = True

    def is_connected(self) -> bool:
        """Checks if the connection to DuckDB is established."""
        return self.conn is not None

    def __enter__(self):
        """Context manager entry point."""
        self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit point with automatic rollback on error."""
        try:
            if exc_type is not None:
                try:
                    if self.conn is not None:
                        self.conn.rollback()
                except Exception:
                    pass
            elif self.auto_commit:
                self.commit()
        finally:
            if self._owns_conn and self.conn is not None:
                try:
                    self.conn.close()
                except Exception:
                    pass
                self.conn = None

    def commit(self):
        """Commits the current transaction."""
        logger.debug(f"[{self.auto_commit}] commit")
        try:
            self.conn.commit()
        except Exception as e:
            logger.debug(
                f"DuckDAO commit exception (possibly no active transaction): {e}"
            )

    def to_dict(self, row):
        """
        Post-processing hook for rows fetched from the database.

        Args:
            row (dict): The raw row from the database.

        Returns:
            dict: The processed dictionary.
        """
        return dict(row) if row else row

    def from_dict(self, vo):
        """
        Pre-processing hook for dictionaries before database operations.

        Args:
            vo (dict): The dictionary to process.

        Returns:
            dict: The processed dictionary.
        """
        return vo

    def json_load(self, json_data, many=False, partial=False):
        """
        Loads and validates JSON data using the assigned schema.

        Args:
            json_data (dict|list): The JSON data to load.
            many (bool): Whether to load multiple objects. Defaults to False.
            partial (bool): Whether to allow partial validation. Defaults to False.

        Returns:
            object: The loaded and validated data.
        """
        return (
            self.schema.load(json_data, many=many, partial=partial)
            if self.schema
            else json_data
        )

    def json_dump(self, row, many=False):
        """
        Serializes an object using the assigned schema.

        Args:
            row (object): The object to serialize.
            many (bool): Whether to serialize multiple objects. Defaults to False.

        Returns:
            dict|list: The serialized data.
        """
        return self.schema.dump(row, many=many) if self.schema else row

    def _interpolate_sql(self, sql, params):
        """
        Interpolates SQL with parameters for debugging purposes.

        Args:
            sql (str): SQL query with placeholders.
            params (tuple|list): Parameters for the query.

        Returns:
            str: The interpolated SQL string.
        """
        if not params:
            return sql
        try:
            escaped = tuple(repr(p) for p in params)
            return sql % escaped
        except Exception as e:
            return f"{sql} | PARAMS: {params} | {e}"

    def _execute_cursor(self, sql, params=(), fetch=False):
        """Executes a SQL statement using an ephemeral cursor."""
        cursor = self.conn.cursor()
        logger.debug(self._interpolate_sql(sql, params))
        try:
            # nosemgrep: python.sqlalchemy.security.sqlalchemy-execute-raw-query.sqlalchemy-execute-raw-query
            cursor.execute(sql, params)
            if fetch:
                columns = [col[0] for col in cursor.description]
                rows = cursor.fetchall()
                return [dict(zip(columns, row)) for row in rows]
        finally:
            cursor.close()

    def _query(self, sql, params=(), fetch=False):
        """
        Executes a SQL query.

        Read-only statements run lock-free for MVCC parallelism, while write
        statements are serialized per database file.

        Args:
            sql (str): SQL query to execute.
            params (tuple, optional): Parameters for the query. Defaults to ().
            fetch (bool): Whether to fetch results. Defaults to False.

        Returns:
            list[dict]|None: List of rows if fetch is True, otherwise None.
        """
        stripped = sql.lstrip()
        first_word = stripped.split(None, 1)[0].upper() if stripped else ""
        if first_word in _READ_ONLY_PREFIXES:
            return self._execute_cursor(sql, params, fetch=fetch)
        with self._write_lock():
            return self._execute_cursor(sql, params, fetch=fetch)

    def get_all(self, pagination=None, order_by=None):
        """
        Retrieves all records with optional pagination and ordering.

        Args:
            pagination (dict, optional): Pagination parameters ('page', 'per_page').
            order_by (str, optional): SQL ORDER BY clause. Defaults to None.

        Returns:
            dict: Dictionary with 'metadata' and 'data'.
        """
        sql = f"SELECT * FROM {self.table_name}"
        if order_by:
            sql += f" ORDER BY {order_by}"
        count_sql = f"SELECT COUNT(*) AS total FROM {self.table_name}"
        rows = []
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
        if rs:
            rows = [self.to_dict(row) for row in rs]
        return {
            "metadata": pagination,
            "data": rows,
        }

    def get_desc_by_id(self, _id):
        """
        Retrieves id and name for a specific record.

        Args:
            _id (any): The record identifier.

        Returns:
            dict|None: Row containing _id and name if found, else None.
        """
        sql = f"SELECT _id,name FROM {self.table_name} WHERE _id = ?"
        rs = self._query(sql, (_id,), fetch=True)
        row = rs[0] if rs else None
        return self.to_dict(row) if row else None

    def get_by_id(self, _id):
        """
        Retrieves a complete record by its ID.

        Args:
            _id (any): The record identifier.

        Returns:
            dict|None: The complete row if found, else None.
        """
        sql = f"SELECT * FROM {self.table_name} WHERE _id = ?"
        rs = self._query(sql, (_id,), fetch=True)
        row = rs[0] if rs else None
        return self.to_dict(row) if row else None

    def get_by_name(self, name):
        """
        Retrieves a complete record by its name.

        Args:
            name (str): The name to search for.

        Returns:
            dict|None: The complete row if found, else None.
        """
        sql = f"SELECT * FROM {self.table_name} WHERE name = ? LIMIT 1"
        rs = self._query(sql, (name,), fetch=True)
        row = rs[0] if rs else None
        return self.to_dict(row) if row else None

    def update_by_id(self, _id, vo):
        """
        Updates a record by its ID.

        Args:
            _id (any): The record identifier.
            vo (dict): Dictionary with updated data.

        Returns:
            bool: True if operation completed successfully.
        """
        vo = dict(vo)
        vo.pop("_id", None)
        vo = self.from_dict(vo)
        if not vo:
            return True
        keys = ", ".join([f"{quote_identifier(k)} = ?" for k in vo.keys()])
        sql = f"UPDATE {self.table_name} SET {keys} WHERE _id = ?"
        values = list(vo.values()) + [_id]
        with self._write_lock():
            self._query(sql, values)
            if self.auto_commit:
                self.commit()
        return True

    def persist(self, vo):
        """
        Inserts a new record.

        Args:
            vo (dict): Dictionary with record data.

        Returns:
            any: The last inserted ID.
        """
        vo = self.from_dict(vo)
        keys = ", ".join([quote_identifier(k) for k in vo.keys()])
        values_placeholder = ", ".join(["?"] * len(vo))
        sql = f"INSERT INTO {self.table_name} ({keys}) VALUES ({values_placeholder}) RETURNING _id"
        values = list(vo.values())
        logger.debug(self._interpolate_sql(sql, values))
        with self._write_lock():
            cursor = self.conn.cursor()
            try:
                # nosemgrep: python.sqlalchemy.security.sqlalchemy-execute-raw-query.sqlalchemy-execute-raw-query
                cursor.execute(sql, values)
                row = cursor.fetchone()
                lastrowid = row[0] if row else None
                if self.auto_commit:
                    self.commit()
                return lastrowid
            finally:
                cursor.close()

    def persist_many(self, arr):
        """
        Inserts multiple records inside a single transaction.

        Args:
            arr (list[dict]): List of dictionaries with record data.

        Returns:
            int|bool: The number of inserted rows if successful, else False.
        """
        if not arr:
            return False

        converted = [self.from_dict(vo) for vo in arr]
        col_names = list(dict.fromkeys(k for row in converted for k in row.keys()))
        if not col_names:
            return False

        keys = ", ".join([quote_identifier(k) for k in col_names])
        values_placeholder = ", ".join(["?"] * len(col_names))
        sql = f"INSERT INTO {self.table_name} ({keys}) VALUES ({values_placeholder})"
        values_list = [tuple(row.get(k) for k in col_names) for row in converted]
        logger.debug(self._interpolate_sql(sql, values_list[:1]))
        with self._write_lock():
            cursor = self.conn.cursor() if self.auto_commit else self.conn
            try:
                if self.auto_commit:
                    cursor.execute("BEGIN TRANSACTION")
                # nosemgrep: python.sqlalchemy.security.sqlalchemy-execute-raw-query.sqlalchemy-execute-raw-query
                cursor.executemany(sql, values_list)
                if self.auto_commit:
                    cursor.execute("COMMIT")
                return len(arr)
            except Exception as e:
                logger.error(f"Error in persist_many: {e}")
                try:
                    if self.auto_commit:
                        cursor.execute("ROLLBACK")
                    else:
                        self.conn.rollback()
                except Exception:
                    pass
                return False
            finally:
                if self.auto_commit:
                    cursor.close()

    def delete_by_id(self, _id):
        """
        Deletes a record by its ID.

        Args:
            _id (any): The record identifier.

        Returns:
            bool: True if operation completed successfully.
        """
        sql = f"DELETE FROM {self.table_name} WHERE _id = ?"
        with self._write_lock():
            self._query(sql, (_id,))
            if self.auto_commit:
                self.commit()
        return True

    def delete_all(self):
        """
        Deletes all records from the table.

        Returns:
            bool: True if operation completed successfully.
        """
        sql = f"DELETE FROM {self.table_name}"
        with self._write_lock():
            self._query(sql)
            if self.auto_commit:
                self.commit()
        return True

    def ddl(self, sql):
        """
        Executes a DDL (Data Definition Language) statement.

        Args:
            sql (str): DDL statement to execute.
        """
        sql_upper = sql.upper()
        with self._write_lock():
            if "AUTOINCREMENT" in sql_upper:
                # Extract table name from: CREATE TABLE IF NOT EXISTS table_name ( ...
                match = re.search(
                    r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?([a-zA-Z_][a-zA-Z0-9_]*)",
                    sql,
                    re.IGNORECASE,
                )
                if match:
                    table_name = validate_identifier(match.group(1))
                    seq_name = f"seq_{table_name}"
                    quoted_seq = quote_identifier(seq_name)
                    seq_sql = f"CREATE SEQUENCE IF NOT EXISTS {quoted_seq} START 1;"
                    logger.debug(seq_sql)
                    cursor = self.conn.cursor()
                    try:
                        # nosemgrep: python.sqlalchemy.security.sqlalchemy-execute-raw-query.sqlalchemy-execute-raw-query, python.lang.security.audit.formatted-sql-query.formatted-sql-query
                        cursor.execute(seq_sql)
                    finally:
                        cursor.close()
                    # Now replace AUTOINCREMENT and standard SQLite definition
                    sql = re.sub(
                        r"INTEGER\s+PRIMARY\s+KEY\s+AUTOINCREMENT",
                        f"INTEGER PRIMARY KEY DEFAULT nextval('{seq_name}')",
                        sql,
                        flags=re.IGNORECASE,
                    )
            logger.debug(sql)
            cursor = self.conn.cursor()
            try:
                # nosemgrep: python.sqlalchemy.security.sqlalchemy-execute-raw-query.sqlalchemy-execute-raw-query, python.lang.security.audit.formatted-sql-query.formatted-sql-query
                cursor.execute(sql)
            finally:
                cursor.close()

    def count_all(self, where_clause=None, params=None):
        """
        Count all records in the table with optional where clause

        Args:
            where_clause (str, optional): SQL WHERE clause. Defaults to None.
            params (tuple, optional): Parameters for the WHERE clause. Defaults to None.

        Returns:
            int: Total count of records
        """
        sql = f"SELECT COUNT(*) AS total FROM {self.table_name}"
        if where_clause:
            sql += f" WHERE {where_clause}"
        logger.debug(sql)
        result = self._query(sql, params, fetch=True)
        return result[0]["total"] if result else 0
