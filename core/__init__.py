"""Shared core utilities, constants, security helpers, and exceptions."""

from .constants import (
    APP_TITLE,
    BRAND_TITLE,
    FACE_ENCODING_DIM,
    PBKDF2_ITERATIONS,
    AttendanceMode,
    AttendanceStatus,
    AuditAction,
    UserRole,
)
from .exceptions import (
    AuthenticationError,
    CameraError,
    DatabaseError,
    DatabaseLockedError,
    DependencyError,
    DuplicateRecordError,
    FaceAttendanceError,
    FaceRegistrationError,
    NotFoundError,
    PermissionDeniedError,
    ValidationError,
)
from .logger import get_logger, setup_logging
from .security import hash_password, verify_password
from .utils import (
    decode_face_vector,
    encode_face_vector,
    now_iso,
    today_iso,
    validate_date_format,
    validate_month_format,
)

__all__ = [
    "APP_TITLE",
    "AttendanceMode",
    "AttendanceStatus",
    "AuditAction",
    "AuthenticationError",
    "BRAND_TITLE",
    "CameraError",
    "DatabaseError",
    "DatabaseLockedError",
    "DependencyError",
    "DuplicateRecordError",
    "FACE_ENCODING_DIM",
    "FaceAttendanceError",
    "FaceRegistrationError",
    "NotFoundError",
    "PBKDF2_ITERATIONS",
    "PermissionDeniedError",
    "UserRole",
    "ValidationError",
    "decode_face_vector",
    "encode_face_vector",
    "get_logger",
    "hash_password",
    "now_iso",
    "setup_logging",
    "today_iso",
    "validate_date_format",
    "validate_month_format",
    "verify_password",
]
