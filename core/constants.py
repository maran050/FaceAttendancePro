"""Domain constants and enumerations for FaceAttendancePro."""

from __future__ import annotations

from enum import StrEnum

APP_TITLE: str = "Maran Ponche"
BRAND_TITLE: str = "SIGMA PONCHE"

FACE_ENCODING_DIM: int = 128
PBKDF2_ITERATIONS: int = 310_000

# BGR color tuples for OpenCV overlays.
BGR_GREEN: tuple[int, int, int] = (0, 220, 100)
BGR_RED: tuple[int, int, int] = (0, 0, 255)
BGR_YELLOW: tuple[int, int, int] = (0, 255, 255)


class UserRole(StrEnum):
    """Supported application user roles."""

    ADMIN = "admin"
    VIEWER = "viewer"


class AttendanceMode(StrEnum):
    """Supported attendance scanning modes."""

    CHECK_IN = "IN"
    CHECK_OUT = "OUT"


class AttendanceStatus(StrEnum):
    """Attendance record status labels."""

    PRESENT = "Present"
    LATE = "Late"


class AuditAction(StrEnum):
    """Standardized audit log action identifiers."""

    LOGIN = "LOGIN"
    CREATE_VIEWER = "CREATE_VIEWER"
    CHANGE_PASSWORD = "CHANGE_PASSWORD"
    ADD_EMPLOYEE = "ADD_EMPLOYEE"
    DEACTIVATE_EMPLOYEE = "DEACTIVATE_EMPLOYEE"
    ACTIVATE_EMPLOYEE = "ACTIVATE_EMPLOYEE"
    REGISTER_FACE = "REGISTER_FACE"
    CHECK_IN = "CHECK_IN"
    CHECK_OUT = "CHECK_OUT"
    EXPORT_REPORT = "EXPORT_REPORT"
    FACE_LOOKUP = "FACE_LOOKUP"
    UPDATE_SETTINGS = "UPDATE_SETTINGS"
