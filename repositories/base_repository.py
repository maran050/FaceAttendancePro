"""Base repository class sharing DatabaseManager dependency."""

from __future__ import annotations

from database.connection import DatabaseManager


class BaseRepository:
    """Base class for all SQLite repositories."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db
