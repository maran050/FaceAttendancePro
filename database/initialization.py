"""Database initialization and default admin bootstrap."""

from __future__ import annotations

from config.settings import DEFAULT_ADMIN_PASSWORD, DEFAULT_ADMIN_USERNAME
from core.constants import UserRole
from core.logger import get_logger
from core.security import hash_password
from core.utils import now_iso
from database.connection import DatabaseManager
from database.migrations.manager import run_migrations

logger = get_logger("database.initialization")


def initialize_database(db: DatabaseManager) -> None:
    """Run schema migrations and ensure a default admin user exists."""
    applied = run_migrations(db)
    if applied:
        logger.info("Applied database migrations: %s", ", ".join(applied))

    with db.transaction() as conn:
        existing_user = conn.execute("SELECT 1 FROM users LIMIT 1").fetchone()
        if existing_user is None:
            conn.execute(
                """
                INSERT INTO users (username, password_hash, role, active, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    DEFAULT_ADMIN_USERNAME,
                    hash_password(DEFAULT_ADMIN_PASSWORD),
                    UserRole.ADMIN.value,
                    1,
                    now_iso(),
                ),
            )
            logger.info("Created default administrator account '%s'.", DEFAULT_ADMIN_USERNAME)
