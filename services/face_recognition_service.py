"""Face registration, multi-face recognition, and background stream processing."""

from __future__ import annotations

import os
import queue
import threading
import time
from typing import Any, Callable, Dict, List, Optional, Sequence, Set, Tuple

import numpy as np

from config.settings import AppSettings
from core.constants import AuditAction, BGR_GREEN, BGR_RED, UserRole
from core.exceptions import (
    DependencyError,
    FaceRegistrationError,
    NotFoundError,
    PermissionDeniedError,
)
from core.logger import get_logger
from core.utils import encode_face_vector, now_iso
from models.employee import Employee, FaceMatch, FrameRecognitionResult
from repositories.audit_repository import AuditRepository
from repositories.employee_repository import EmployeeRepository
from services.camera_service import CameraService
from services.settings_service import SettingsService

try:
    import cv2
except ImportError:  # pragma: no cover - optional in headless test environments
    cv2 = None  # type: ignore[assignment]

try:
    import face_recognition as _default_face_recognition
except ImportError:  # pragma: no cover - optional in headless test environments
    _default_face_recognition = None  # type: ignore[assignment]

logger = get_logger("services.face_recognition")

KnownFaceEntry = Tuple[str, str, np.ndarray]


class FaceStabilityTracker:
    """Stabilizes face recognition matches across consecutive frames."""

    def __init__(self, required_stable_frames: int = 2) -> None:
        self.required_stable_frames = max(1, int(required_stable_frames))
        self._counts: Dict[str, int] = {}

    def update(self, frame_matches: Dict[str, FaceMatch]) -> Dict[str, FaceMatch]:
        """Update consecutive frame counters and return stabilized matches."""
        current_ids = set(frame_matches.keys())
        for emp_id in list(self._counts):
            if emp_id not in current_ids:
                self._counts[emp_id] = 0

        stable: Dict[str, FaceMatch] = {}
        for emp_id, match in frame_matches.items():
            self._counts[emp_id] = self._counts.get(emp_id, 0) + 1
            if self._counts[emp_id] >= self.required_stable_frames:
                stable[emp_id] = match
        return stable

    def reset(self) -> None:
        """Reset all stability counters."""
        self._counts.clear()


class FaceRecognitionService:
    """Handles face encoding extraction, registration, and multi-face recognition."""

    def __init__(
        self,
        employee_repo: EmployeeRepository,
        audit_repo: AuditRepository,
        settings_service: SettingsService,
        face_backend: Any = None,
        camera_factory: Optional[Callable[[], CameraService]] = None,
    ) -> None:
        self.employee_repo = employee_repo
        self.audit_repo = audit_repo
        self.settings_service = settings_service
        self._face_backend = face_backend
        self._camera_factory = camera_factory or CameraService

    @property
    def backend(self) -> Any:
        """Return configured face recognition backend (or imported face_recognition)."""
        return self._face_backend if self._face_backend is not None else _default_face_recognition

    def is_available(self) -> bool:
        """Return True if the face recognition backend is available."""
        return self.backend is not None

    def ensure_available(self) -> None:
        """Raise DependencyError if face_recognition backend is missing."""
        if not self.is_available():
            raise DependencyError("face_recognition and dlib are required.")

    def create_camera(self) -> CameraService:
        """Create a CameraService instance using the configured factory."""
        return self._camera_factory()

    def get_effective_settings(self) -> AppSettings:
        """Return effective runtime settings."""
        return self.settings_service.get_effective_settings()

    def load_known_faces(self) -> Tuple[List[KnownFaceEntry], Dict[str, Employee]]:
        """Load active employees with valid 128-d face templates."""
        employees = self.employee_repo.get_active_with_encodings()
        known: List[KnownFaceEntry] = []
        employee_map: Dict[str, Employee] = {}
        for emp in employees:
            if emp.encoding is None:
                continue
            known.append((emp.employee_id, emp.name, emp.encoding))
            employee_map[emp.employee_id] = emp
        return known, employee_map

    def verify_employee_for_registration(self, actor_role: str, employee_id: str) -> Employee:
        """Verify admin access and confirm active employee exists before registration."""
        if actor_role != UserRole.ADMIN.value:
            raise PermissionDeniedError("This operation requires administrator access.")
        self.ensure_available()
        cleaned = employee_id.strip()
        employee = self.employee_repo.get_active_by_id(cleaned)
        if employee is None:
            raise NotFoundError("Active employee not found. Add employee first.")
        return employee

    @staticmethod
    def _to_rgb(frame: np.ndarray) -> np.ndarray:
        """Convert a BGR frame to RGB using OpenCV or numpy fallback."""
        if cv2 is not None:
            return cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        return frame[:, :, ::-1].copy()

    @staticmethod
    def _resize_frame(frame: np.ndarray, scale: float) -> np.ndarray:
        """Downscale a frame for faster face detection."""
        if scale <= 0 or scale >= 1.0:
            return frame
        if cv2 is not None:
            return cv2.resize(frame, (0, 0), fx=scale, fy=scale)
        step = max(1, int(round(1.0 / scale)))
        return frame[::step, ::step]

    def detect_single_face_encoding(self, frame: np.ndarray) -> np.ndarray:
        """Detect exactly one face in a frame and return its 128-d encoding."""
        self.ensure_available()
        cfg = self.get_effective_settings()
        rgb = self._to_rgb(frame)
        locations = self.backend.face_locations(rgb, model=cfg.face_detection_model)
        if len(locations) != 1:
            raise FaceRegistrationError(
                f"Capture rejected: exactly one face must be visible (found {len(locations)})."
            )
        encodings = self.backend.face_encodings(rgb, locations)
        if not encodings:
            raise FaceRegistrationError("Could not extract face features; try again.")
        return np.asarray(encodings[0], dtype=np.float64)

    @staticmethod
    def save_face_sample_image(
        employee_id: str,
        sample_index: int,
        frame: np.ndarray,
        faces_dir: Optional[str] = None,
    ) -> str:
        """Persist a captured face sample image to disk and return its path."""
        if cv2 is None:
            raise DependencyError("opencv-python (cv2) is required to save face images.")
        target_dir = faces_dir or AppSettings().faces_dir
        os.makedirs(target_dir, exist_ok=True)
        path = os.path.join(
            target_dir,
            f"{employee_id}_{int(time.time() * 1000)}_{sample_index}.jpg",
        )
        ok = cv2.imwrite(path, frame)
        if not ok:
            raise FaceRegistrationError(f"Failed to write sample image to {path}.")
        return path

    @staticmethod
    def cleanup_partial_files(paths: Sequence[str]) -> None:
        """Delete partial sample images when face registration is cancelled."""
        for path in paths:
            try:
                if os.path.exists(path):
                    os.remove(path)
            except OSError as exc:
                logger.warning("Failed to remove partial sample '%s': %s", path, exc)

    def complete_face_registration(
        self,
        actor_username: str,
        employee_id: str,
        samples: Sequence[np.ndarray],
        saved_paths: Sequence[str],
    ) -> None:
        """Average captured face samples, store encoding and image links, and audit."""
        cfg = self.get_effective_settings()
        if len(samples) < cfg.samples_required:
            self.cleanup_partial_files(saved_paths)
            raise FaceRegistrationError(
                f"Incomplete registration: {len(samples)}/{cfg.samples_required} samples captured."
            )

        avg_encoding = np.mean(np.asarray(samples, dtype=np.float64), axis=0).astype(np.float64)
        encoding_blob = encode_face_vector(avg_encoding)
        self.employee_repo.update_face_data(
            employee_id=employee_id,
            encoding_blob=encoding_blob,
            image_paths=list(saved_paths),
            created_at=now_iso(),
        )
        self.audit_repo.log(actor_username, AuditAction.REGISTER_FACE.value, employee_id)
        logger.info("Registered %d face samples for employee %s.", len(samples), employee_id)

    def process_recognition_frame(
        self,
        frame: np.ndarray,
        known_faces: Sequence[KnownFaceEntry],
        *,
        tolerance: Optional[float] = None,
        scale: Optional[float] = None,
        draw_overlay: bool = True,
    ) -> FrameRecognitionResult:
        """Detect and match all faces in a frame, drawing green/red overlays."""
        self.ensure_available()
        cfg = self.get_effective_settings()
        effective_tolerance = tolerance if tolerance is not None else cfg.tolerance
        effective_scale = scale if scale is not None else cfg.frame_scale
        inv_scale = (1.0 / effective_scale) if (0 < effective_scale < 1.0) else 1.0

        small = self._resize_frame(frame, effective_scale)
        rgb_small = self._to_rgb(small)

        locations = self.backend.face_locations(rgb_small, model=cfg.face_detection_model)
        encodings = self.backend.face_encodings(rgb_small, locations)

        known_encodings = [entry[2] for entry in known_faces]
        known_ids = [entry[0] for entry in known_faces]
        known_names = [entry[1] for entry in known_faces]

        annotated = frame.copy() if draw_overlay and hasattr(frame, "copy") else frame
        height, width = frame.shape[:2]

        frame_matches: Dict[str, FaceMatch] = {}
        unknown_count = 0

        for location, face_encoding in zip(locations, encodings):
            top, right, bottom, left = [int(round(v * inv_scale)) for v in location]
            top = max(0, min(top, height - 1))
            bottom = max(0, min(bottom, height))
            left = max(0, min(left, width - 1))
            right = max(0, min(right, width))

            matched = False
            best_emp_id: Optional[str] = None
            best_name = "UNKNOWN"
            best_distance: Optional[float] = None
         #هنا تحصل المقارنه 
            if known_encodings:
                distances = self.backend.face_distance(known_encodings, face_encoding)
                if len(distances) > 0:
                    idx = int(np.argmin(distances))
                    best_distance = float(distances[idx])
                    if best_distance <= effective_tolerance:
                        matched = True
                        best_emp_id = known_ids[idx]
                        best_name = known_names[idx]

            box = (left, top, right, bottom)
            if matched and best_emp_id is not None:
                # Keep best (lowest distance) match per employee to avoid duplicate entries.
                prev = frame_matches.get(best_emp_id)
                if prev is None or (
                    best_distance is not None
                    and prev.distance is not None
                    and best_distance < prev.distance
                ):
                    frame_matches[best_emp_id] = FaceMatch(
                        employee_id=best_emp_id,
                        name=best_name,
                        distance=best_distance,
                        box=box,
                        matched=True,
                    )
                color = BGR_GREEN
                label = best_name[:28]
            else:
                unknown_count += 1
                color = BGR_RED
                label = "UNKNOWN"

            if draw_overlay and cv2 is not None:
                cv2.rectangle(annotated, (left, top), (right, bottom), color, 2)
                cv2.putText(
                    annotated,
                    label,
                    (left, max(25, top - 10)),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.65,
                    color,
                    2,
                )

        return FrameRecognitionResult(
            frame=annotated,
            matches=frame_matches,
            detected_count=len(locations),
            unknown_count=unknown_count,
        )

    def audit_face_lookup(
        self,
        actor_username: str,
        employee_id: str,
        audited_ids: Set[str],
    ) -> bool:
        """Record FACE_LOOKUP audit log at most once per employee per session."""
        if employee_id in audited_ids:
            return False
        self.audit_repo.log(actor_username, AuditAction.FACE_LOOKUP.value, employee_id)
        audited_ids.add(employee_id)
        return True

    def create_live_session(
        self,
        known_faces: Sequence[KnownFaceEntry],
        *,
        required_stable_frames: Optional[int] = None,
        camera_index: Optional[int] = None,
        width: Optional[int] = None,
        height: Optional[int] = None,
        overlay_banner_fn: Optional[Callable[[FrameRecognitionResult, Dict[str, FaceMatch]], str]] = None,
    ) -> "LiveRecognitionSession":
        """Create and return an unstarted LiveRecognitionSession."""
        cfg = self.get_effective_settings()
        return LiveRecognitionSession(
            face_service=self,
            camera_service=self.create_camera(),
            known_faces=known_faces,
            camera_index=cfg.camera_index if camera_index is None else camera_index,
            width=cfg.camera_width if width is None else width,
            height=cfg.camera_height if height is None else height,
            required_stable_frames=(
                cfg.required_stable_frames
                if required_stable_frames is None
                else required_stable_frames
            ),
            overlay_banner_fn=overlay_banner_fn,
        )


class LiveRecognitionSession:
    """Manages background camera reading and multi-face recognition safely."""

    def __init__(
        self,
        face_service: FaceRecognitionService,
        camera_service: CameraService,
        known_faces: Sequence[KnownFaceEntry],
        *,
        camera_index: int = 0,
        width: Optional[int] = 1280,
        height: Optional[int] = 720,
        required_stable_frames: int = 2,
        overlay_banner_fn: Optional[Callable[[FrameRecognitionResult, Dict[str, FaceMatch]], str]] = None,
    ) -> None:
        self.face_service = face_service
        self.camera_service = camera_service
        self.known_faces = list(known_faces)
        self.camera_index = camera_index
        self.width = width
        self.height = height
        self.tracker = FaceStabilityTracker(required_stable_frames=required_stable_frames)
        self.overlay_banner_fn = overlay_banner_fn

        self.results_queue: queue.Queue[FrameRecognitionResult] = queue.Queue(maxsize=1)
        self.stop_event = threading.Event()
        self._worker: Optional[threading.Thread] = None

    @property
    def is_running(self) -> bool:
        """Return True while the worker thread is active and not stopped."""
        return bool(
            not self.stop_event.is_set()
            and self._worker is not None
            and self._worker.is_alive()
        )

    def start(self) -> None:
        """Open camera and start background recognition worker thread."""
        self.face_service.ensure_available()
        self.stop_event.clear()
        self.tracker.reset()
        self.camera_service.open(
            camera_index=self.camera_index,
            width=self.width,
            height=self.height,
        )
        self._worker = threading.Thread(
            target=self._run_loop,
            name="face-recognition-camera",
            daemon=True,
        )
        self._worker.start()
        logger.info("Live recognition session started.")

    def _publish_latest(self, result: FrameRecognitionResult) -> None:
        """Keep only the newest processed frame so UI never lags behind stale frames."""
        try:
            self.results_queue.put_nowait(result)
        except queue.Full:
            try:
                self.results_queue.get_nowait()
            except queue.Empty:
                pass
            try:
                self.results_queue.put_nowait(result)
            except queue.Full:
                pass

    def get_latest_result(self) -> Optional[FrameRecognitionResult]:
        """Drain queue and return only the most recent FrameRecognitionResult, if any."""
        latest: Optional[FrameRecognitionResult] = None
        while True:
            try:
                latest = self.results_queue.get_nowait()
            except queue.Empty:
                break
        return latest

    def _run_loop(self) -> None:
        while not self.stop_event.is_set():
            frame = self.camera_service.read_frame()
            if frame is None:
                if self.stop_event.is_set():
                    break
                time.sleep(0.03)
                continue

            try:
                result = self.face_service.process_recognition_frame(
                    frame,
                    self.known_faces,
                    draw_overlay=True,
                )
            except Exception as exc:
                logger.exception("Face processing error")
                self._publish_latest(FrameRecognitionResult(frame=None, error=str(exc)))
                continue

            stable_matches = self.tracker.update(result.matches)
            result.matches = stable_matches

            if cv2 is not None and result.frame is not None:
                banner = (
                    self.overlay_banner_fn(result, stable_matches)
                    if self.overlay_banner_fn is not None
                    else f"DETECTED: {result.detected_count}  |  MATCHED: {len(stable_matches)}"
                )
                cv2.putText(
                    result.frame,
                    banner,
                    (15, 30),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.7,
                    BGR_GREEN if stable_matches else BGR_RED,
                    2,
                )

            self._publish_latest(result)

    def stop(self, timeout: float = 1.5) -> None:
        """Stop background recognition thread and release the camera safely."""
        self.stop_event.set()
        self.camera_service.release()
        if self._worker is not None and self._worker.is_alive():
            self._worker.join(timeout=timeout)
        self._worker = None
        logger.info("Live recognition session stopped.")
