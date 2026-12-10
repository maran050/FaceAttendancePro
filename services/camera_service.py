"""Thread-safe OpenCV camera capture service."""

from __future__ import annotations

import threading
from typing import Any, Callable, Optional

from core.exceptions import CameraError, DependencyError
from core.logger import get_logger

try:
    import cv2
except ImportError:  # pragma: no cover - optional in headless test environments
    cv2 = None  # type: ignore[assignment]

logger = get_logger("services.camera")


class CameraService:
    """Wraps OpenCV VideoCapture lifecycle with thread-safe open/read/release."""

    def __init__(self, capture_factory: Optional[Callable[[int], Any]] = None) -> None:
        self._capture_factory = capture_factory
        self._cap: Any = None
        self._lock = threading.Lock()

    @staticmethod
    def is_backend_available() -> bool:
        """Return True if OpenCV is importable."""
        return cv2 is not None

    @property
    def is_opened(self) -> bool:
        """Return True if the camera handle is currently open."""
        with self._lock:
            return bool(self._cap is not None and self._cap.isOpened())

    def open(
        self,
        camera_index: int = 0,
        width: Optional[int] = None,
        height: Optional[int] = None,
    ) -> None:
        """Open camera stream and optionally apply capture resolution."""
        with self._lock:
            if self._cap is not None:
                self._release_unlocked()

            if self._capture_factory is not None:
                cap = self._capture_factory(camera_index)
            else:
                if cv2 is None:
                    raise DependencyError("opencv-python (cv2) is required for camera access.")
                cap = cv2.VideoCapture(camera_index)

            if cap is None or not cap.isOpened():
                if cap is not None:
                    try:
                        cap.release()
                    except Exception:
                        pass
                raise CameraError("Cannot open camera.")

            if width is not None and cv2 is not None:
                cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
            if height is not None and cv2 is not None:
                cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)

            self._cap = cap
            logger.info("Camera %s opened.", camera_index)

    def read_frame(self) -> Optional[Any]:
        """Read a single frame from the open camera; returns None if read fails."""
        with self._lock:
            if self._cap is None:
                return None
            ok, frame = self._cap.read()
            if not ok:
                return None
            return frame

    def _release_unlocked(self) -> None:
        if self._cap is not None:
            try:
                self._cap.release()
            except Exception as exc:
                logger.warning("Error releasing camera: %s", exc)
            finally:
                self._cap = None

    def release(self) -> None:
        """Safely release the underlying camera handle."""
        with self._lock:
            if self._cap is not None:
                logger.info("Releasing camera.")
            self._release_unlocked()

    def __enter__(self) -> "CameraService":
        return self

    def __exit__(self, exc_type: object, exc: object, tb: object) -> None:
        self.release()
