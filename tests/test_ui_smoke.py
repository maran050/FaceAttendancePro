"""Tkinter UI smoke tests executed when an X display (e.g. Xvfb) is available."""

from __future__ import annotations

import os
import tkinter as tk

import numpy as np
import pytest

from core.constants import UserRole
from services.camera_service import CameraService
from services.face_recognition_service import FaceRecognitionService
from tests.test_face_recognition import FakeFaceBackend, FakeVideoCapture, _basis_vec
from ui.app import AppContainer, AttendanceApp
from ui.pages.attendance import AttendanceCameraWindow
from ui.pages.face_search import FaceSearchWindow

pytestmark = pytest.mark.skipif(
    not os.environ.get("DISPLAY"),
    reason="Tkinter UI smoke test requires DISPLAY (run with xvfb-run).",
)


def test_app_boots_logs_in_and_switches_pages_cleanly(temp_settings) -> None:
    container = AppContainer.build(temp_settings)
    container.employee_service.add_employee(
        "admin",
        UserRole.ADMIN.value,
        "E777",
        "UI Test User",
        phone="0555",
    )

    root = tk.Tk()
    try:
        app = AttendanceApp(root, container=container)
        user = container.auth_service.authenticate("admin", "ChangeMe123!")
        app._on_authenticated(user)

        app.show_dashboard()
        app.show_employees()
        app.show_reports()
        app.show_settings()
        root.update()
    finally:
        app.on_close()


def test_face_search_and_attendance_camera_windows_close_cleanly(temp_settings) -> None:
    container = AppContainer.build(temp_settings)
    container.employee_service.add_employee(
        "admin",
        UserRole.ADMIN.value,
        "E888",
        "Camera UI User",
    )
    vec = _basis_vec(3)
    container.employee_repo.update_face_data("E888", vec.tobytes(), [], "2026-12-10T00:00:00")

    fake_frame = np.zeros((240, 320, 3), dtype=np.uint8)
    fake_cap = FakeVideoCapture([fake_frame])
    backend = FakeFaceBackend(locations=[(10, 40, 40, 10)], encodings=[vec])
    container.face_service = FaceRecognitionService(
        container.employee_repo,
        container.audit_repo,
        container.settings_service,
        face_backend=backend,
        camera_factory=lambda: CameraService(capture_factory=lambda _idx: fake_cap),
    )

    root = tk.Tk()
    try:
        search_win = FaceSearchWindow(
            parent=root,
            face_service=container.face_service,
            actor_username="admin",
        )
        for _ in range(5):
            root.update()
        search_win.close()
        assert fake_cap.released is True

        fake_cap_att = FakeVideoCapture([fake_frame])
        container.face_service = FaceRecognitionService(
            container.employee_repo,
            container.audit_repo,
            container.settings_service,
            face_backend=backend,
            camera_factory=lambda: CameraService(capture_factory=lambda _idx: fake_cap_att),
        )
        att_win = AttendanceCameraWindow(
            parent=root,
            face_service=container.face_service,
            attendance_service=container.attendance_service,
            actor_username="admin",
            mode="IN",
        )
        for _ in range(5):
            root.update()
        att_win.close()
        assert fake_cap_att.released is True
    finally:
        container.db.close()
        root.destroy()
