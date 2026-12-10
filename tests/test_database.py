"""Database layer, migration, transaction, and concurrency tests."""

from __future__ import annotations

import sqlite3
import threading
from pathlib import Path

import pytest

from config.settings import DEFAULT_ADMIN_PASSWORD, DEFAULT_ADMIN_USERNAME
from core.exceptions import DatabaseLockedError
from core.security import verify_password
from database.connection import DatabaseManager
from database.initialization import initialize_database
from database.migrations.manager import rollback_migration
from repositories.audit_repository import AuditRepository
from repositories.user_repository import UserRepository


def test_initialize_creates_schema_and_default_admin(db_manager: DatabaseManager) -> None:
    with db_manager.connection() as conn:
        tables = {
            row["name"]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
    expected = {
        "employees",
        "employee_faces",
        "attendance",
        "users",
        "audit_logs",
        "settings",
        "schema_migrations",
    }
    assert expected.issubset(tables)

    user_repo = UserRepository(db_manager)
    admin = user_repo.get_active_user(DEFAULT_ADMIN_USERNAME)
    assert admin is not None
    assert admin.role == "admin"
    assert verify_password(DEFAULT_ADMIN_PASSWORD, admin.password_hash)


def test_legacy_database_migration_preserves_existing_data(tmp_path: Path) -> None:
    legacy_db_path = tmp_path / "legacy.db"
    raw = sqlite3.connect(legacy_db_path)
    raw.executescript(
        """
        CREATE TABLE employees (
            employee_id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            encoding BLOB,
            active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL
        );
        INSERT INTO employees(employee_id, name, encoding, active, created_at)
        VALUES ('E001', 'Legacy User', NULL, 1, '2026-01-01T00:00:00');
        """
    )
    raw.commit()
    raw.close()

    db = DatabaseManager(db_path=str(legacy_db_path))
    try:
        initialize_database(db)
        with db.connection() as conn:
            cols = {
                row["name"]
                for row in conn.execute("PRAGMA table_info(employees)").fetchall()
            }
            for expected_col in ("age", "residence", "phone", "birth_place", "birth_date"):
                assert expected_col in cols

            row = conn.execute(
                "SELECT employee_id, name FROM employees WHERE employee_id='E001'"
            ).fetchone()
            assert row is not None
            assert row["name"] == "Legacy User"
    finally:
        db.close()


def test_transaction_rolls_back_on_exception(db_manager: DatabaseManager) -> None:
    with pytest.raises(RuntimeError):
        with db_manager.transaction() as conn:
            conn.execute(
                "INSERT INTO settings(key, value) VALUES (?, ?)",
                ("rollback_key", "123"),
            )
            raise RuntimeError("boom")

    with db_manager.connection() as conn:
        row = conn.execute(
            "SELECT value FROM settings WHERE key='rollback_key'"
        ).fetchone()
    assert row is None


def test_rollback_migration_002(db_manager: DatabaseManager) -> None:
    assert rollback_migration(db_manager, "002_indexes") is True
    with db_manager.connection() as conn:
        idx = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='index' AND name='idx_attendance_date'"
        ).fetchone()
    assert idx is None


def test_concurrent_thread_writes_succeed(db_manager: DatabaseManager) -> None:
    audit_repo = AuditRepository(db_manager)
    errors = []

    def worker(worker_id: int) -> None:
        try:
            for i in range(10):
                audit_repo.log(f"user_{worker_id}", "TEST", f"item_{i}")
        except Exception as exc:  # pragma: no cover
            errors.append(exc)

    threads = [threading.Thread(target=worker, args=(idx,)) for idx in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=5.0)

    assert not errors
    logs = audit_repo.get_recent(limit=100)
    assert len(logs) == 40


def test_locked_database_raises_database_locked_error(tmp_path: Path) -> None:
    db_file = str(tmp_path / "locked.db")
    db = DatabaseManager(db_path=db_file, timeout=0.05, max_retries=2, retry_delay=0.01)
    initialize_database(db)

    blocker = sqlite3.connect(db_file, isolation_level=None)
    blocker.execute("BEGIN EXCLUSIVE")
    try:
        with pytest.raises(DatabaseLockedError):
            with db.transaction() as conn:
                conn.execute("INSERT INTO settings(key, value) VALUES ('k', 'v')")
    finally:
        blocker.execute("ROLLBACK")
        blocker.close()
        db.close()
