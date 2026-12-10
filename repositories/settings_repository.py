"""Repository for persisted application settings key-value pairs."""

from __future__ import annotations

import sqlite3
from typing import Dict, Optional

from core.exceptions import DatabaseError
from repositories.base_repository import BaseRepository


class SettingsRepository(BaseRepository):
    """Handles SQL persistence for the settings table."""

    def get(self, key: str, default: Optional[str] = None) -> Optional[str]:
        """Return a setting value by key, or default if absent."""
        try:
            with self.db.connection() as conn:
                row = conn.execute(
                    "SELECT value FROM settings WHERE key = ?",
                    (key,),
                ).fetchone()
            return row["value"] if row is not None else default
        except sqlite3.Error as exc:
            raise DatabaseError(f"Failed to read setting '{key}': {exc}") from exc

    def get_all(self) -> Dict[str, str]:
        """Return all persisted settings as a dictionary."""
        try:
            with self.db.connection() as conn:
                rows = conn.execute("SELECT key, value FROM settings").fetchall()
            return {row["key"]: row["value"] for row in rows}
        except sqlite3.Error as exc:
            raise DatabaseError(f"Failed to read settings: {exc}") from exc

    def set(self, key: str, value: str) -> None:
        """Insert or update a setting value inside a transaction."""
        try:
            with self.db.transaction() as conn:
                conn.execute(
                    """
                    INSERT INTO settings (key, value) VALUES (?, ?)
                    ON CONFLICT(key) DO UPDATE SET value = excluded.value
                    """,
                    (key, value),
                )
        except sqlite3.Error as exc:
            raise DatabaseError(f"Failed to persist setting '{key}': {exc}") from exc
