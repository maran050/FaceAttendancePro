"""SQLite connection management, transaction lifecycle, and lock handling."""

from __future__ import annotations

import sqlite3
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator, Optional, Set

from config.settings import DB_FILE
from core.exceptions import DatabaseError, DatabaseLockedError
from core.logger import get_logger

logger = get_logger("database.connection")


class DatabaseManager:
    """Manages SQLite connections with thread safety, WAL mode, and transactions."""

    def __init__(
        self,
        db_path: str = DB_FILE,
        timeout: float = 30.0,
        max_retries: int = 5,
        retry_delay: float = 0.08,
    ) -> None:
        self.db_path = db_path
        self.timeout = timeout
        self.max_retries = max_retries
        self.retry_delay = retry_delay

        self._is_memory = db_path == ":memory:" or db_path.startswith("file::memory:")
        self._local = threading.local()
        self._lock = threading.RLock()
        self._connections: Set[sqlite3.Connection] = set()
        self._memory_conn: Optional[sqlite3.Connection] = None
        self._wal_configured = False

        if not self._is_memory:
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)

    def _create_connection(self) -> sqlite3.Connection:
        """Open and configure a new SQLite connection."""
        uri = self.db_path.startswith("file:")
        conn = sqlite3.connect(
            self.db_path,
            timeout=self.timeout,
            check_same_thread=False,
            isolation_level=None,  # Explicit transaction boundaries via BEGIN/COMMIT.
            uri=uri,
        )
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute(f"PRAGMA busy_timeout = {int(self.timeout * 1000)}")
        if not self._is_memory and not self._wal_configured:
            try:
                conn.execute("PRAGMA journal_mode = WAL")
                self._wal_configured = True
            except sqlite3.OperationalError as exc:
                logger.warning("Could not enable WAL mode: %s", exc)
        return conn

    def get_connection(self) -> sqlite3.Connection:
        """Return a configured SQLite connection for the current thread."""
        if self._is_memory:
            with self._lock:
                if self._memory_conn is None:
                    self._memory_conn = self._create_connection()
                    self._connections.add(self._memory_conn)
                return self._memory_conn

        conn: Optional[sqlite3.Connection] = getattr(self._local, "conn", None)
        if conn is None:
            with self._lock:
                conn = self._create_connection()
                self._local.conn = conn
                self._connections.add(conn)
        return conn

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        """Yield a connection for read operations, serializing in-memory access."""
        if self._is_memory:
            with self._lock:
                yield self.get_connection()
        else:
            yield self.get_connection()

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        """Execute a block inside an explicit SQLite transaction with retry on lock."""
        with self._lock:
            conn = self.get_connection()
            last_error: Optional[sqlite3.OperationalError] = None

            for attempt in range(self.max_retries):
                try:
                    conn.execute("BEGIN IMMEDIATE")
                    break
                except sqlite3.OperationalError as exc:
                    if "locked" in str(exc).lower() or "busy" in str(exc).lower():
                        last_error = exc
                        sleep_for = self.retry_delay * (attempt + 1)
                        logger.warning(
                            "Database locked during BEGIN (attempt %d/%d); retrying in %.2fs",
                            attempt + 1,
                            self.max_retries,
                            sleep_for,
                        )
                        time.sleep(sleep_for)
                    else:
                        raise DatabaseError(f"Failed to start transaction: {exc}") from exc
            else:
                raise DatabaseLockedError(
                    f"Database remained locked after {self.max_retries} attempts: {last_error}"
                ) from last_error

            try:
                yield conn
                conn.execute("COMMIT")
            except Exception:
                try:
                    if conn.in_transaction:
                        conn.execute("ROLLBACK")
                except sqlite3.Error as rb_exc:
                    logger.error("Rollback failed: %s", rb_exc)
                raise

    def close(self) -> None:
        """Close all managed SQLite connections safely."""
        with self._lock:
            for conn in list(self._connections):
                try:
                    if conn.in_transaction:
                        conn.execute("ROLLBACK")
                    conn.close()
                except sqlite3.Error as exc:
                    logger.warning("Error closing SQLite connection: %s", exc)
            self._connections.clear()
            self._memory_conn = None
            if hasattr(self._local, "conn"):
                delattr(self._local, "conn")
