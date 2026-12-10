"""User and audit log domain models."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class User:
    """Represents an authenticated system user."""

    username: str
    password_hash: str
    role: str
    active: bool = True
    created_at: str = ""


@dataclass(slots=True)
class AuditLogEntry:
    """Represents a single entry in the system audit trail."""

    id: int
    username: str
    action: str
    details: str
    created_at: str
