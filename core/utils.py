"""Common pure utility helpers."""

from __future__ import annotations

from datetime import date, datetime
from typing import Optional

import numpy as np

from .constants import FACE_ENCODING_DIM
from .exceptions import ValidationError


def now_iso() -> str:
    """Return current local timestamp formatted to seconds in ISO-8601."""
    return datetime.now().isoformat(timespec="seconds")


def today_iso() -> str:
    """Return current local date formatted as YYYY-MM-DD."""
    return date.today().isoformat()


def encode_face_vector(vector: np.ndarray) -> bytes:
    """Serialize a 128-d float64 face encoding vector into raw bytes."""
    arr = np.asarray(vector, dtype=np.float64)
    if arr.shape != (FACE_ENCODING_DIM,):
        raise ValidationError(
            f"Expected face encoding shape ({FACE_ENCODING_DIM},), got {arr.shape}."
        )
    return arr.tobytes()


def decode_face_vector(blob: Optional[bytes]) -> Optional[np.ndarray]:
    """Deserialize raw bytes from SQLite into a validated 128-d float64 vector."""
    if not blob:
        return None
    try:
        arr = np.frombuffer(blob, dtype=np.float64).copy()
    except (TypeError, ValueError):
        return None
    if arr.shape != (FACE_ENCODING_DIM,):
        return None
    return arr


def validate_date_format(value: str) -> str:
    """Validate YYYY-MM-DD date string and return stripped value."""
    cleaned = value.strip()
    if len(cleaned) != 10:
        raise ValidationError("Use YYYY-MM-DD date format.")
    try:
        datetime.strptime(cleaned, "%Y-%m-%d")
    except ValueError as exc:
        raise ValidationError("Invalid date. Use YYYY-MM-DD.") from exc
    return cleaned


def validate_month_format(value: str) -> str:
    """Validate YYYY-MM month string and return stripped value."""
    cleaned = value.strip()
    if len(cleaned) != 7:
        raise ValidationError("Use YYYY-MM month format.")
    try:
        datetime.strptime(cleaned, "%Y-%m")
    except ValueError as exc:
        raise ValidationError("Invalid month. Use YYYY-MM.") from exc
    return cleaned
