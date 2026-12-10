"""Employee, authentication, and settings service tests."""

from __future__ import annotations

import pytest

from config.settings import DEFAULT_ADMIN_PASSWORD, DEFAULT_ADMIN_USERNAME
from core.constants import UserRole
from core.exceptions import (
    AuthenticationError,
    DuplicateRecordError,
    NotFoundError,
    PermissionDeniedError,
    ValidationError,
)


def test_add_list_search_and_deactivate_employee(services: dict) -> None:
    emp_service = services["employee"]

    created = emp_service.add_employee(
        "admin",
        UserRole.ADMIN.value,
        "E101",
        "Sara Ali",
        age="28",
        residence="Riyadh",
        phone="0500000001",
        birth_place="Jeddah",
        birth_date="1998-03-15",
    )
    assert created.employee_id == "E101"
    assert created.name == "Sara Ali"

    all_employees = emp_service.list_employees()
    assert len(all_employees) == 1
    assert all_employees[0].residence == "Riyadh"

    found = emp_service.search_employees("Sara")
    assert len(found) == 1
    assert found[0].employee_id == "E101"

    profile, faces = emp_service.get_employee_profile("E101")
    assert profile.phone == "0500000001"
    assert faces == []

    emp_service.deactivate_employee("admin", UserRole.ADMIN.value, "E101")
    with pytest.raises(NotFoundError):
        emp_service.get_active_employee("E101")

    emp_service.activate_employee("admin", UserRole.ADMIN.value, "E101")
    assert emp_service.get_active_employee("E101").active is True


def test_duplicate_employee_and_permission_checks(services: dict) -> None:
    emp_service = services["employee"]

    with pytest.raises(PermissionDeniedError):
        emp_service.add_employee("viewer1", UserRole.VIEWER.value, "E200", "Blocked")

    with pytest.raises(ValidationError):
        emp_service.add_employee("admin", UserRole.ADMIN.value, "", "No ID")

    emp_service.add_employee("admin", UserRole.ADMIN.value, "E200", "First")
    with pytest.raises(DuplicateRecordError):
        emp_service.add_employee("admin", UserRole.ADMIN.value, "E200", "Second")


def test_auth_login_viewer_creation_and_password_change(services: dict) -> None:
    auth = services["auth"]

    user = auth.authenticate(DEFAULT_ADMIN_USERNAME, DEFAULT_ADMIN_PASSWORD)
    assert user.role == "admin"

    with pytest.raises(AuthenticationError):
        auth.authenticate(DEFAULT_ADMIN_USERNAME, "wrong-password")

    auth.create_viewer("admin", UserRole.ADMIN.value, "viewer1", "ViewerPass123!")
    viewer = auth.authenticate("viewer1", "ViewerPass123!")
    assert viewer.role == "viewer"

    with pytest.raises(PermissionDeniedError):
        auth.get_audit_logs(UserRole.VIEWER.value)

    auth.change_password("admin", DEFAULT_ADMIN_PASSWORD, "NewStrongAdminPass123!")
    updated = auth.authenticate("admin", "NewStrongAdminPass123!")
    assert updated.username == "admin"

    logs = auth.get_audit_logs(UserRole.ADMIN.value)
    actions = {entry.action for entry in logs}
    assert {"LOGIN", "CREATE_VIEWER", "CHANGE_PASSWORD"}.issubset(actions)


def test_settings_service_persists_overrides(services: dict) -> None:
    settings_svc = services["settings"]
    updated = settings_svc.update_settings(
        "admin",
        UserRole.ADMIN.value,
        tolerance=0.45,
        late_after="08:30",
        grace_minutes=15,
        camera_index=1,
    )
    assert updated.tolerance == pytest.approx(0.45)
    assert updated.late_after == "08:30"
    assert updated.grace_minutes == 15
    assert updated.camera_index == 1

    with pytest.raises(ValidationError):
        settings_svc.update_settings(
            "admin",
            UserRole.ADMIN.value,
            tolerance=0.99,
            late_after="08:30",
            grace_minutes=10,
            camera_index=0,
        )
