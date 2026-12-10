"""Safe, versioned, and backwards-compatible SQLite schema migrations."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from typing import Callable, List, Optional

from core.logger import get_logger
from core.utils import now_iso
from database.connection import DatabaseManager

logger = get_logger("database.migrations")


@dataclass(frozen=True, slots=True)
class Migration:
    """Defines a versioned database schema migration."""

    version: str
    description: str
    upgrade: Callable[[sqlite3.Connection], None]
    downgrade: Optional[Callable[[sqlite3.Connection], None]] = None


def _migration_001_initial_schema(conn: sqlite3.Connection) -> None:
    """Create core tables and upgrade legacy employees tables non-destructively."""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS employees (
            employee_id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            encoding BLOB,
            active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL,
            age TEXT,
            residence TEXT,
            phone TEXT,
            birth_place TEXT,
            birth_date TEXT
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS employee_faces (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            employee_id TEXT NOT NULL,
            image_path TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY(employee_id) REFERENCES employees(employee_id) ON DELETE CASCADE
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS attendance (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            employee_id TEXT NOT NULL,
            attendance_date TEXT NOT NULL,
            check_in TEXT,
            check_out TEXT,
            status TEXT NOT NULL DEFAULT 'Present',
            UNIQUE(employee_id, attendance_date),
            FOREIGN KEY(employee_id) REFERENCES employees(employee_id)
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            username TEXT PRIMARY KEY,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('admin', 'viewer')),
            active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS audit_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            action TEXT NOT NULL,
            details TEXT,
            created_at TEXT NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        )
        """
    )

    # Non-destructive upgrade for databases created by older versions.
    existing_cols = {
        row[1] for row in conn.execute("PRAGMA table_info(employees)").fetchall()
    }
    for col in ("age", "residence", "phone", "birth_place", "birth_date"):
        if col not in existing_cols:
            logger.info("Adding missing legacy column employees.%s", col)
            conn.execute(f"ALTER TABLE employees ADD COLUMN {col} TEXT")


def _migration_002_indexes(conn: sqlite3.Connection) -> None:
    """Create non-breaking indexes to improve attendance and face lookup queries."""
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_attendance_date ON attendance(attendance_date)"
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_employee_faces_emp_id ON employee_faces(employee_id)"
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_audit_logs_created_at ON audit_logs(created_at)"
    )


def _downgrade_002_indexes(conn: sqlite3.Connection) -> None:
    """Revert indexes introduced in migration 002."""
    conn.execute("DROP INDEX IF EXISTS idx_attendance_date")
    conn.execute("DROP INDEX IF EXISTS idx_employee_faces_emp_id")
    conn.execute("DROP INDEX IF EXISTS idx_audit_logs_created_at")


MIGRATIONS: List[Migration] = [
    Migration(
        version="001_initial_schema",
        description="Ensure core tables and legacy employee columns exist",
        upgrade=_migration_001_initial_schema,
    ),
    Migration(
        version="002_indexes",
        description="Add non-breaking lookup indexes",
        upgrade=_migration_002_indexes,
        downgrade=_downgrade_002_indexes,
    ),
]


def run_migrations(db: DatabaseManager) -> List[str]:
    """Apply pending schema migrations inside transactions and return applied versions."""
    applied_now: List[str] = []
    with db.transaction() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version TEXT PRIMARY KEY,
                description TEXT NOT NULL,
                applied_at TEXT NOT NULL
            )
            """
        )
        applied_versions = {
            row["version"]
            for row in conn.execute("SELECT version FROM schema_migrations").fetchall()
        }
        for migration in MIGRATIONS:
            if migration.version in applied_versions:
                continue
            logger.info("Applying migration %s: %s", migration.version, migration.description)
            migration.upgrade(conn)
            conn.execute(
                "INSERT INTO schema_migrations(version, description, applied_at) VALUES (?, ?, ?)",
                (migration.version, migration.description, now_iso()),
            )
            applied_now.append(migration.version)
    return applied_now


def rollback_migration(db: DatabaseManager, version: str) -> bool:
    """Rollback a specific applied migration if a downgrade handler is defined."""
    migration_map = {m.version: m for m in MIGRATIONS}
    migration = migration_map.get(version)
    if migration is None or migration.downgrade is None:
        return False

    with db.transaction() as conn:
        row = conn.execute(
            "SELECT 1 FROM schema_migrations WHERE version = ?",
            (version,),
        ).fetchone()
        if not row:
            return False
        migration.downgrade(conn)
        conn.execute("DELETE FROM schema_migrations WHERE version = ?", (version,))
    logger.info("Rolled back migration %s", version)
    return True
