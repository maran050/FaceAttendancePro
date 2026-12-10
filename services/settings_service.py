"""Runtime settings management service."""

from __future__ import annotations

from datetime import datetime
from typing import Dict

from config.settings import AppSettings
from core.constants import AuditAction, UserRole
from core.exceptions import PermissionDeniedError, ValidationError
from repositories.audit_repository import AuditRepository
from repositories.settings_repository import SettingsRepository


class SettingsService:
    """Manages persistent application configuration overrides."""

    def __init__(
        self,
        settings_repo: SettingsRepository,
        audit_repo: AuditRepository,
        defaults: AppSettings | None = None,
    ) -> None:
        self.settings_repo = settings_repo
        self.audit_repo = audit_repo
        self.defaults = defaults or AppSettings()

    def get_effective_settings(self) -> AppSettings:
        """Return AppSettings merged with persisted database overrides."""
        raw: Dict[str, str] = self.settings_repo.get_all()
        return AppSettings(
            db_file=self.defaults.db_file,
            faces_dir=self.defaults.faces_dir,
            logs_dir=self.defaults.logs_dir,
            log_file=self.defaults.log_file,
            tolerance=float(raw.get("tolerance", self.defaults.tolerance)),
            samples_required=int(raw.get("samples_required", self.defaults.samples_required)),
            late_after=raw.get("late_after", self.defaults.late_after),
            grace_minutes=int(raw.get("grace_minutes", self.defaults.grace_minutes)),
            attendance_cooldown_seconds=int(
                raw.get("attendance_cooldown_seconds", self.defaults.attendance_cooldown_seconds)
            ),
            camera_index=int(raw.get("camera_index", self.defaults.camera_index)),
            camera_width=self.defaults.camera_width,
            camera_height=self.defaults.camera_height,
            frame_scale=float(raw.get("frame_scale", self.defaults.frame_scale)),
            face_detection_model=self.defaults.face_detection_model,
            required_stable_frames=int(
                raw.get("required_stable_frames", self.defaults.required_stable_frames)
            ),
        )

    def update_settings(
        self,
        actor_username: str,
        actor_role: str,
        *,
        tolerance: float,
        late_after: str,
        grace_minutes: int,
        camera_index: int,
    ) -> AppSettings:
        """Validate and persist editable application settings."""
        if actor_role != UserRole.ADMIN.value:
            raise PermissionDeniedError("Updating settings requires administrator access.")

        if not (0.15 <= tolerance <= 0.90):
            raise ValidationError("Face tolerance must be between 0.15 and 0.90.")

        cleaned_time = late_after.strip()
        try:
            datetime.strptime(cleaned_time, "%H:%M")
        except ValueError as exc:
            raise ValidationError("Late threshold must use HH:MM 24-hour format.") from exc

        if grace_minutes < 0 or grace_minutes > 240:
            raise ValidationError("Grace minutes must be between 0 and 240.")

        if camera_index < 0:
            raise ValidationError("Camera index cannot be negative.")

        self.settings_repo.set("tolerance", f"{tolerance:.2f}")
        self.settings_repo.set("late_after", cleaned_time)
        self.settings_repo.set("grace_minutes", str(grace_minutes))
        self.settings_repo.set("camera_index", str(camera_index))

        self.audit_repo.log(
            actor_username,
            AuditAction.UPDATE_SETTINGS.value,
            f"tolerance={tolerance:.2f}, late_after={cleaned_time}, grace={grace_minutes}, cam={camera_index}",
        )
        return self.get_effective_settings()
