"""Shared pytest fixtures using isolated temporary SQLite databases."""

from __future__ import annotations

from pathlib import Path
from typing import Iterator

import pytest

from config.settings import AppSettings
from database.connection import DatabaseManager
from database.initialization import initialize_database
from repositories.attendance_repository import AttendanceRepository
from repositories.audit_repository import AuditRepository
from repositories.employee_repository import EmployeeRepository
from repositories.settings_repository import SettingsRepository
from repositories.user_repository import UserRepository
from services.attendance_service import AttendanceService
from services.auth_service import AuthService
from services.employee_service import EmployeeService
from services.settings_service import SettingsService


@pytest.fixture()
def temp_settings(tmp_path: Path) -> AppSettings:
    """Provide isolated AppSettings pointing to temporary directories."""
    faces_dir = tmp_path / "faces"
    logs_dir = tmp_path / "logs"
    faces_dir.mkdir(parents=True, exist_ok=True)
    logs_dir.mkdir(parents=True, exist_ok=True)
    return AppSettings(
        db_file=str(tmp_path / "test_attendance.db"),
        faces_dir=str(faces_dir),
        logs_dir=str(logs_dir),
        log_file=str(logs_dir / "test.log"),
    )


@pytest.fixture()
def db_manager(temp_settings: AppSettings) -> Iterator[DatabaseManager]:
    """Provide an initialized temporary DatabaseManager and close it after test."""
    db = DatabaseManager(db_path=temp_settings.db_file)
    initialize_database(db)
    yield db
    db.close()


@pytest.fixture()
def repos(db_manager: DatabaseManager) -> dict:
    """Return initialized repository instances."""
    return {
        "employee": EmployeeRepository(db_manager),
        "attendance": AttendanceRepository(db_manager),
        "user": UserRepository(db_manager),
        "audit": AuditRepository(db_manager),
        "settings": SettingsRepository(db_manager),
    }


@pytest.fixture()
def services(repos: dict, temp_settings: AppSettings) -> dict:
    """Return initialized business service instances."""
    settings_service = SettingsService(
        repos["settings"],
        repos["audit"],
        defaults=temp_settings,
    )
    auth_service = AuthService(repos["user"], repos["audit"])
    employee_service = EmployeeService(repos["employee"], repos["audit"])
    attendance_service = AttendanceService(
        repos["attendance"],
        repos["employee"],
        repos["audit"],
        settings_service,
    )
    return {
        "settings": settings_service,
        "auth": auth_service,
        "employee": employee_service,
        "attendance": attendance_service,
    }
