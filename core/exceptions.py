"""Custom domain and infrastructure exceptions."""

from __future__ import annotations


class FaceAttendanceError(Exception):
    """Base exception for all FaceAttendancePro errors."""


class DatabaseError(FaceAttendanceError):
    """Raised when a database operation fails."""


class DatabaseLockedError(DatabaseError):
    """Raised when SQLite remains locked after retries."""


class DuplicateRecordError(DatabaseError):
    """Raised when attempting to insert a duplicate primary or unique key."""


class NotFoundError(FaceAttendanceError):
    """Raised when a requested entity does not exist or is inactive."""


class ValidationError(FaceAttendanceError):
    """Raised when user input or domain data fails validation."""


class AuthenticationError(FaceAttendanceError):
    """Raised when user authentication fails."""


class PermissionDeniedError(FaceAttendanceError):
    """Raised when a user lacks permission for an operation."""


class CameraError(FaceAttendanceError):
    """Raised when camera initialization or frame reading fails."""


class DependencyError(FaceAttendanceError):
    """Raised when an optional runtime dependency (e.g., cv2, dlib) is missing."""


class FaceRegistrationError(FaceAttendanceError):
    """Raised when face registration fails or is incomplete."""
