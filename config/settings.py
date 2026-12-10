"""Centralized configuration and paths for FaceAttendancePro."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict

BASE_DIR: Path = Path(__file__).resolve().parent.parent
DB_FILE: str = str(BASE_DIR / "attendance.db")
FACES_DIR: str = str(BASE_DIR / "employee_faces")
LOGS_DIR: str = str(BASE_DIR / "logs")
LOG_FILE: str = str(BASE_DIR / "logs" / "app.log")
ASSETS_DIR: str = str(BASE_DIR / "assets")

TOLERANCE: float = 0.40
SAMPLES_REQUIRED: int = 5
LATE_AFTER: str = "09:00"
GRACE_MINUTES: int = 10
ATTENDANCE_COOLDOWN_SECONDS: int = 15

CAMERA_INDEX: int = 0
CAMERA_WIDTH: int = 1280
CAMERA_HEIGHT: int = 720
FRAME_SCALE: float = 0.25
FACE_DETECTION_MODEL: str = "hog"
REQUIRED_STABLE_FRAMES: int = 2

DEFAULT_ADMIN_USERNAME: str = "admin"
DEFAULT_ADMIN_PASSWORD: str = "ChangeMe123!"
MIN_VIEWER_PASSWORD_LENGTH: int = 10
MIN_ADMIN_PASSWORD_LENGTH: int = 12

# Preserved color palette used across the dark theme UI.
C: Dict[str, str] = {
    "bg": "#0B1520",
    "panel": "#111F2B",
    "sidebar": "#142632",
    "header": "#172D38",
    "card": "#101D29",
    "border": "#263B49",
    "text": "#F1F6F8",
    "muted": "#91A4B0",
    "cyan": "#16D9E5",
    "cyan2": "#00AFC2",
    "green": "#22E875",
    "yellow": "#F5DF19",
    "red": "#FF3B55",
    "blue": "#159BEE",
    "purple": "#9A7BFF",
}


def ensure_directories() -> None:
    """Create required runtime directories if they do not exist."""
    Path(FACES_DIR).mkdir(parents=True, exist_ok=True)
    Path(LOGS_DIR).mkdir(parents=True, exist_ok=True)
    Path(ASSETS_DIR, "images").mkdir(parents=True, exist_ok=True)
    Path(ASSETS_DIR, "icons").mkdir(parents=True, exist_ok=True)


@dataclass(slots=True)
class AppSettings:
    """Runtime settings container supporting dependency injection and overrides."""

    db_file: str = DB_FILE
    faces_dir: str = FACES_DIR
    logs_dir: str = LOGS_DIR
    log_file: str = LOG_FILE
    tolerance: float = TOLERANCE
    samples_required: int = SAMPLES_REQUIRED
    late_after: str = LATE_AFTER
    grace_minutes: int = GRACE_MINUTES
    attendance_cooldown_seconds: int = ATTENDANCE_COOLDOWN_SECONDS
    camera_index: int = CAMERA_INDEX
    camera_width: int = CAMERA_WIDTH
    camera_height: int = CAMERA_HEIGHT
    frame_scale: float = FRAME_SCALE
    face_detection_model: str = FACE_DETECTION_MODEL
    required_stable_frames: int = REQUIRED_STABLE_FRAMES


ensure_directories()
