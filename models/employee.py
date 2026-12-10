"""Employee and face recognition domain models."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Optional, Tuple

import numpy as np


@dataclass(slots=True)
class Employee:
    """Represents an employee profile and optional face template encoding."""

    employee_id: str
    name: str
    encoding: Optional[np.ndarray] = None
    active: bool = True
    created_at: str = ""
    age: Optional[str] = None
    residence: Optional[str] = None
    phone: Optional[str] = None
    birth_place: Optional[str] = None
    birth_date: Optional[str] = None
    face_count: int = 0


@dataclass(slots=True)
class EmployeeFace:
    """Represents a stored face sample image linked to an employee."""

    id: int
    employee_id: str
    image_path: str
    created_at: str


@dataclass(slots=True)
class FaceMatch:
    """Represents a single face detection/match outcome in a video frame."""

    employee_id: Optional[str]
    name: str
    distance: Optional[float]
    box: Tuple[int, int, int, int]  # (left, top, right, bottom)
    matched: bool


@dataclass(slots=True)
class FrameRecognitionResult:
    """Aggregated recognition output for a single processed camera frame."""

    frame: Any
    matches: Dict[str, FaceMatch] = field(default_factory=dict)
    detected_count: int = 0
    unknown_count: int = 0
    error: Optional[str] = None
