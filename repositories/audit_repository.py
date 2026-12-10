"""Repository for audit trail persistence."""

from __future__ import annotations

import sqlite3
from typing import List, Optional

from core.exceptions import DatabaseError
from core.utils import now_iso
from models.user import AuditLogEntry
from repositories.base_repository import BaseRepository


class AuditRepository(BaseRepository):
    """Handles SQL persistence and retrieval of system audit logs."""

    def log(
        self,
        username: str,
        action: str,
        details: str = "",
        created_at: Optional[str] = None,
    ) -> None:
        """Record an audit log entry inside a transaction."""
        timestamp = created_at or now_iso()
        try:
            with self.db.transaction() as conn:
                conn.execute(
                    """
                    INSERT INTO audit_logs (username, action, details, created_at)
                    VALUES (?, ?, ?, ?)
                    """,
                    (username, action, details, timestamp),
                )
        except sqlite3.Error as exc:
            raise DatabaseError(f"Failed to write audit log: {exc}") from exc

    def get_recent(self, limit: int = 500) -> List[AuditLogEntry]:
        """Return recent audit logs in reverse chronological order."""
        try:
            with self.db.connection() as conn:
                rows = conn.execute(
                    """
                    SELECT id, username, action, COALESCE(details, '') AS details, created_at
                    FROM audit_logs
                    ORDER BY id DESC
                    LIMIT ?
                    """,
                    (limit,),
                ).fetchall()
            return [
                AuditLogEntry(
                    id=int(r["id"]),
                    username=r["username"],
                    action=r["action"],
                    details=r["details"],
                    created_at=r["created_at"],
                )
                for r in rows
            ]
        except sqlite3.Error as exc:
            raise DatabaseError(f"Failed to fetch audit logs: {exc}") from exc
