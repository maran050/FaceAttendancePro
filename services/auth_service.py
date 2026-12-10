"""Authentication, authorization, and audit query service."""

from __future__ import annotations

from typing import List

from config.settings import MIN_ADMIN_PASSWORD_LENGTH, MIN_VIEWER_PASSWORD_LENGTH
from core.constants import AuditAction, UserRole
from core.exceptions import (
    AuthenticationError,
    PermissionDeniedError,
    ValidationError,
)
from core.logger import get_logger
from core.security import hash_password, verify_password
from core.utils import now_iso
from models.user import AuditLogEntry, User
from repositories.audit_repository import AuditRepository
from repositories.user_repository import UserRepository

logger = get_logger("services.auth")


class AuthService:
    """Handles login, role verification, user management, and audit logs."""

    def __init__(
        self,
        user_repo: UserRepository,
        audit_repo: AuditRepository,
    ) -> None:
        self.user_repo = user_repo
        self.audit_repo = audit_repo

    def authenticate(self, username: str, password: str) -> User:
        """Authenticate an active user and record a LOGIN audit event."""
        cleaned_username = username.strip()
        if not cleaned_username or not password:
            raise AuthenticationError("Username and password are required.")

        user = self.user_repo.get_active_user(cleaned_username)
        if user is None or not verify_password(password, user.password_hash):
            logger.warning("Failed login attempt for username '%s'.", cleaned_username)
            raise AuthenticationError("Invalid username or password.")

        self.audit_repo.log(user.username, AuditAction.LOGIN.value, "Successful login")
        logger.info("User '%s' logged in (%s).", user.username, user.role)
        return user

    @staticmethod
    def ensure_admin(actor_role: str) -> None:
        """Raise PermissionDeniedError if actor does not hold the admin role."""
        if actor_role != UserRole.ADMIN.value:
            raise PermissionDeniedError("This operation requires administrator access.")

    def create_viewer(
        self,
        actor_username: str,
        actor_role: str,
        new_username: str,
        password: str,
    ) -> None:
        """Create a viewer account (admin only)."""
        self.ensure_admin(actor_role)

        cleaned = new_username.strip()
        if not cleaned:
            raise ValidationError("Username is required.")
        if not password or len(password) < MIN_VIEWER_PASSWORD_LENGTH:
            raise ValidationError(
                f"Password must contain at least {MIN_VIEWER_PASSWORD_LENGTH} characters."
            )

        self.user_repo.create_user(
            username=cleaned,
            password_hash=hash_password(password),
            role=UserRole.VIEWER.value,
            created_at=now_iso(),
        )
        self.audit_repo.log(actor_username, AuditAction.CREATE_VIEWER.value, cleaned)
        logger.info("Admin '%s' created viewer '%s'.", actor_username, cleaned)

    def change_password(
        self,
        username: str,
        current_password: str,
        new_password: str,
    ) -> None:
        """Verify current password and update to a new password."""
        user = self.user_repo.get_by_username(username)
        if user is None or not verify_password(current_password, user.password_hash):
            raise AuthenticationError("Current password is incorrect.")

        if not new_password or len(new_password) < MIN_ADMIN_PASSWORD_LENGTH:
            raise ValidationError(
                f"New password must contain at least {MIN_ADMIN_PASSWORD_LENGTH} characters."
            )

        self.user_repo.update_password(username, hash_password(new_password))
        self.audit_repo.log(username, AuditAction.CHANGE_PASSWORD.value, "Password changed")
        logger.info("User '%s' changed password.", username)

    def get_audit_logs(self, actor_role: str, limit: int = 500) -> List[AuditLogEntry]:
        """Return recent audit logs (admin only)."""
        self.ensure_admin(actor_role)
        return self.audit_repo.get_recent(limit=limit)
