"""Face registration, multi-face recognition, stability tracker, and thread cleanup tests."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any, List

import numpy as np
import pytest

from core.constants import UserRole
from core.exceptions import FaceRegistrationError
from services.camera_service import CameraService
from services.face_recognition_service import (
    FaceRecognitionService,
    FaceStabilityTracker,
)


class FakeVideoCapture:
    """Mock OpenCV VideoCapture yielding synthetic RGB/BGR frames."""

    def __init__(self, frames: List[np.ndarray]) -> None:
        self._frames = list(frames)
        self._index = 0
        self._opened = True
        self.released = False

    def isOpened(self) -> bool:
        return self._opened

    def set(self, _prop: int, _val: float) -> bool:
        return True

    def read(self) -> tuple[bool, Any]:
        if not self._opened or not self._frames:
            return False, None
        frame = self._frames[self._index % len(self._frames)]
        self._index += 1
        return True, frame.copy()

    def release(self) -> None:
        self._opened = False
        self.released = True


class FakeFaceBackend:
    """Mock face_recognition module supporting deterministic multi-face tests."""

    def __init__(self, locations: list, encodings: list) -> None:
        self._locations = locations
        self._encodings = encodings

    def face_locations(self, _rgb: np.ndarray, model: str = "hog") -> list:
        return list(self._locations)

    def face_encodings(self, _rgb: np.ndarray, _locs: list) -> list:
        return list(self._encodings)

    @staticmethod
    def face_distance(known_encodings: list, face_encoding: np.ndarray) -> np.ndarray:
        known_arr = np.asarray(known_encodings, dtype=np.float64)
        return np.linalg.norm(known_arr - face_encoding, axis=1)


def _basis_vec(index: int) -> np.ndarray:
    vec = np.zeros(128, dtype=np.float64)
    vec[index] = 1.0
    return vec


def test_face_registration_averages_encodings_and_cleans_partials(
    repos: dict,
    services: dict,
    temp_settings,
    tmp_path: Path,
) -> None:
    services["employee"].add_employee("admin", UserRole.ADMIN.value, "E50", "Face User")

    v1 = _basis_vec(0)
    v2 = _basis_vec(0) * 0.9
    backend = FakeFaceBackend(locations=[(10, 50, 50, 10)], encodings=[v1])

    face_svc = FaceRecognitionService(
        repos["employee"],
        repos["audit"],
        services["settings"],
        face_backend=backend,
    )

    frame = np.zeros((100, 100, 3), dtype=np.uint8)
    extracted = face_svc.detect_single_face_encoding(frame)
    assert extracted.shape == (128,)

    # Reject frame with 2 faces during registration
    two_face_backend = FakeFaceBackend(
        locations=[(10, 50, 50, 10), (10, 90, 50, 60)],
        encodings=[v1, v2],
    )
    face_svc_two = FaceRecognitionService(
        repos["employee"],
        repos["audit"],
        services["settings"],
        face_backend=two_face_backend,
    )
    with pytest.raises(FaceRegistrationError):
        face_svc_two.detect_single_face_encoding(frame)

    # Create 5 dummy image files and complete registration
    sample_paths = []
    for i in range(1, 6):
        p = tmp_path / f"sample_{i}.jpg"
        p.write_bytes(b"fake-jpeg")
        sample_paths.append(str(p))

    samples = [v1, v2, v1, v2, v1]
    face_svc.complete_face_registration("admin", "E50", samples, sample_paths)

    known, emp_map = face_svc.load_known_faces()
    assert len(known) == 1
    assert "E50" in emp_map
    assert len(repos["employee"].get_face_images("E50")) == 5

    # Cleanup removes partial files
    partial = tmp_path / "partial.jpg"
    partial.write_bytes(b"partial")
    face_svc.cleanup_partial_files([str(partial)])
    assert not partial.exists()


def test_multi_face_recognition_deduplicates_and_marks_unknown(
    repos: dict,
    services: dict,
) -> None:
    services["employee"].add_employee("admin", UserRole.ADMIN.value, "E1", "Alice")
    services["employee"].add_employee("admin", UserRole.ADMIN.value, "E2", "Bob")

    alice_vec = _basis_vec(1)
    bob_vec = _basis_vec(2)
    unknown_vec = _basis_vec(99)

    repos["employee"].update_face_data("E1", alice_vec.tobytes(), [], "2026-12-10T00:00:00")
    repos["employee"].update_face_data("E2", bob_vec.tobytes(), [], "2026-12-10T00:00:00")

    alice_close = alice_vec.copy()
    alice_close[0] = 0.05
    alice_far = alice_vec.copy()
    alice_far[0] = 0.15
    bob_close = bob_vec.copy()
    bob_close[0] = 0.02

    # Frame contains: Alice (close), Alice duplicate (slightly farther), Bob, and Unknown
    backend = FakeFaceBackend(
        locations=[
            (10, 40, 40, 10),
            (10, 80, 40, 50),
            (50, 40, 80, 10),
            (50, 80, 80, 50),
        ],
        encodings=[
            alice_close,
            alice_far,
            bob_close,
            unknown_vec,
        ],
    )
    face_svc = FaceRecognitionService(
        repos["employee"],
        repos["audit"],
        services["settings"],
        face_backend=backend,
    )

    known, _ = face_svc.load_known_faces()
    frame = np.zeros((400, 400, 3), dtype=np.uint8)
    result = face_svc.process_recognition_frame(frame, known, draw_overlay=False)

    assert result.detected_count == 4
    assert result.unknown_count == 1
    assert set(result.matches.keys()) == {"E1", "E2"}
    # Best (closest) match kept for Alice
    assert result.matches["E1"].distance < 0.2


def test_live_session_with_mocked_camera_stops_cleanly_and_audits_once(
    repos: dict,
    services: dict,
) -> None:
    services["employee"].add_employee("admin", UserRole.ADMIN.value, "E9", "Camera Subject")
    vec = _basis_vec(5)
    repos["employee"].update_face_data("E9", vec.tobytes(), [], "2026-12-10T00:00:00")

    fake_frame = np.zeros((240, 320, 3), dtype=np.uint8)
    fake_cap = FakeVideoCapture([fake_frame])

    backend = FakeFaceBackend(locations=[(10, 40, 40, 10)], encodings=[vec])
    face_svc = FaceRecognitionService(
        repos["employee"],
        repos["audit"],
        services["settings"],
        face_backend=backend,
        camera_factory=lambda: CameraService(capture_factory=lambda _idx: fake_cap),
    )

    known, _ = face_svc.load_known_faces()
    session = face_svc.create_live_session(known, required_stable_frames=2)
    session.start()
    try:
        latest = None
        deadline = time.time() + 2.0
        while time.time() < deadline:
            candidate = session.get_latest_result()
            if candidate is not None and "E9" in candidate.matches:
                latest = candidate
                break
            time.sleep(0.02)

        assert latest is not None
        assert "E9" in latest.matches

        audited = set()
        assert face_svc.audit_face_lookup("admin", "E9", audited) is True
        assert face_svc.audit_face_lookup("admin", "E9", audited) is False
    finally:
        session.stop(timeout=1.5)

    assert fake_cap.released is True
    assert session.is_running is False
    assert session._worker is None


def test_stability_tracker_requires_consecutive_frames() -> None:
    from models.employee import FaceMatch

    tracker = FaceStabilityTracker(required_stable_frames=2)
    match = FaceMatch(employee_id="E1", name="Test", distance=0.1, box=(0, 0, 10, 10), matched=True)

    assert tracker.update({"E1": match}) == {}
    assert "E1" in tracker.update({"E1": match})
    assert tracker.update({}) == {}
    assert tracker.update({"E1": match}) == {}
