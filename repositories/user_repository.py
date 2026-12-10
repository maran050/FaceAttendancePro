"""Repository for application user accounts."""

from __future__ import annotations

import sqlite3
from typing import Optional

from core.exceptions import DatabaseError, DuplicateRecordError
from models.user import User
from repositories.base_repository import BaseRepository


class UserRepository(BaseRepository):
    """Handles SQL persistence for system authentication accounts."""

    @staticmethod
    def _row_to_user(row: sqlite3.Row) -> User:
        return User(
            username=row["username"],
            password_hash=row["password_hash"],
            role=row["role"],
            active=bool(row["active"]),
            created_at=row["created_at"],
        )

    def get_active_user(self, username: str) -> Optional[User]:
        """Fetch an active user by username."""
        try:
            with self.db.connection() as conn:
                row = conn.execute(
                    "SELECT * FROM users WHERE username = ? AND active = 1",
                    (username,),
                ).fetchone()
            return self._row_to_user(row) if row is not None else None
        except sqlite3.Error as exc:
            raise DatabaseError(f"Failed to load user '{username}': {exc}") from exc

    def get_by_username(self, username: str) -> Optional[User]:
        """Fetch any user by username."""
        try:
            with self.db.connection() as conn:
                row = conn.execute(
                    "SELECT * FROM users WHERE username = ?",
                    (username,),
                ).fetchone()
            return self._row_to_user(row) if row is not None else None
        except sqlite3.Error as exc:
            raise DatabaseError(f"Failed to load user '{username}': {exc}") from exc

    def create_user(
        self,
        username: str,
        password_hash: str,
        role: str,
        created_at: str,
    ) -> None:
        """Create a new user account."""
        try:
            with self.db.transaction() as conn:
                conn.execute(
                    """
                    INSERT INTO users (username, password_hash, role, active, created_at)
                    VALUES (?, ?, ?, 1, ?)
                    """,
                    (username, password_hash, role, created_at),
                )
        except sqlite3.IntegrityError as exc:
            raise DuplicateRecordError(f"Username '{username}' already exists.") from exc
        except sqlite3.Error as exc:
            raise DatabaseError(f"Failed to create user: {exc}") from exc

    def update_password(self, username: str, password_hash: str) -> bool:
        """Update stored password hash for a user."""
        try:
            with self.db.transaction() as conn:
                cur = conn.execute(
                    "UPDATE users SET password_hash = ? WHERE username = ?",
                    (password_hash, username),
                )
                return cur.rowcount > 0
        except sqlite3.Error as exc:
            raise DatabaseError(f"Failed to update password: {exc}") from exc
