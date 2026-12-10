"""Application UI pages package."""

from .attendance import AttendanceCameraWindow, AttendancePage
from .dashboard import DashboardPage
from .employees import EmployeesPage
from .face_search import FaceSearchWindow
from .login import LoginView
from .settings import SettingsPage

__all__ = [
    "AttendanceCameraWindow",
    "AttendancePage",
    "DashboardPage",
    "EmployeesPage",
    "FaceSearchWindow",
    "LoginView",
    "SettingsPage",
]
