"""Application composition root, DI container, and Tkinter main window controller."""

from __future__ import annotations

import tkinter as tk
from dataclasses import dataclass
from typing import Callable, List, Optional

from config.settings import AppSettings
from core.constants import APP_TITLE
from core.logger import get_logger
from database.connection import DatabaseManager
from database.initialization import initialize_database
from models.user import User
from repositories.attendance_repository import AttendanceRepository
from repositories.audit_repository import AuditRepository
from repositories.employee_repository import EmployeeRepository
from repositories.settings_repository import SettingsRepository
from repositories.user_repository import UserRepository
from services.attendance_service import AttendanceService
from services.auth_service import AuthService
from services.employee_service import EmployeeService
from services.face_recognition_service import FaceRecognitionService
from services.settings_service import SettingsService
from ui.components.header import HeaderBar
from ui.components.sidebar import NavItem, Sidebar
from ui.pages.attendance import AttendancePage, prompt_and_open_attendance_camera
from ui.pages.dashboard import DashboardPage
from ui.pages.employees import EmployeesPage
from ui.pages.face_search import FaceSearchWindow
from ui.pages.login import LoginView
from ui.pages.settings import SettingsPage
from ui.styles.theme import COLORS, configure_ttk_styles

logger = get_logger("ui.app")


@dataclass
class AppContainer:
    """Dependency injection container wiring database, repositories, and services."""

    settings: AppSettings
    db: DatabaseManager
    employee_repo: EmployeeRepository
    attendance_repo: AttendanceRepository
    user_repo: UserRepository
    audit_repo: AuditRepository
    settings_repo: SettingsRepository
    settings_service: SettingsService
    auth_service: AuthService
    employee_service: EmployeeService
    attendance_service: AttendanceService
    face_service: FaceRecognitionService

    @classmethod
    def build(cls, settings: Optional[AppSettings] = None) -> "AppContainer":
        """Construct and initialize the full dependency graph."""
        cfg = settings or AppSettings()
        db = DatabaseManager(db_path=cfg.db_file)
        initialize_database(db)

        employee_repo = EmployeeRepository(db)
        attendance_repo = AttendanceRepository(db)
        user_repo = UserRepository(db)
        audit_repo = AuditRepository(db)
        settings_repo = SettingsRepository(db)

        settings_service = SettingsService(settings_repo, audit_repo, defaults=cfg)
        auth_service = AuthService(user_repo, audit_repo)
        employee_service = EmployeeService(employee_repo, audit_repo)
        attendance_service = AttendanceService(
            attendance_repo,
            employee_repo,
            audit_repo,
            settings_service,
        )
        face_service = FaceRecognitionService(
            employee_repo,
            audit_repo,
            settings_service,
        )

        return cls(
            settings=cfg,
            db=db,
            employee_repo=employee_repo,
            attendance_repo=attendance_repo,
            user_repo=user_repo,
            audit_repo=audit_repo,
            settings_repo=settings_repo,
            settings_service=settings_service,
            auth_service=auth_service,
            employee_service=employee_service,
            attendance_service=attendance_service,
            face_service=face_service,
        )


class AttendanceApp:
    """Main Tkinter application shell coordinating navigation and page views."""

    def __init__(
        self,
        root: tk.Tk,
        container: Optional[AppContainer] = None,
    ) -> None:
        self.root = root
        self.container = container or AppContainer.build()
        self.current_user: Optional[User] = None
        self.sidebar: Optional[Sidebar] = None
        self.content: Optional[tk.Frame] = None
        self._face_search_window: Optional[FaceSearchWindow] = None
        self._child_windows: List[tk.Toplevel] = []

        self.root.title(f"{APP_TITLE} | Face Attendance")
        self.root.geometry("1440x900")
        self.root.minsize(1120, 720)
        self.root.configure(bg=COLORS["bg"])
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

        configure_ttk_styles()
        self._show_login()

    def _show_login(self) -> None:
        login = LoginView(
            self.root,
            auth_service=self.container.auth_service,
            on_success=self._on_authenticated,
        )
        login.pack(fill="both", expand=True)

    def _on_authenticated(self, user: User) -> None:
        self.current_user = user
        self._build_workspace()

    def _build_workspace(self) -> None:
        assert self.current_user is not None
        self.root.title(f"{APP_TITLE} | Attendance Dashboard")
        self.root.geometry("1440x900")
        self.root.configure(bg=COLORS["bg"])

        for widget in self.root.winfo_children():
            widget.destroy()

        HeaderBar(
            self.root,
            username=self.current_user.username,
            role=self.current_user.role,
        ).pack(fill="x")

        body = tk.Frame(self.root, bg=COLORS["bg"])
        body.pack(fill="both", expand=True)

        nav_items = [
            NavItem("dashboard", "⌂", "Panel", self.show_dashboard),
            NavItem("attendance", "◷", "Attendance", self.run_attendance),
            NavItem("employees", "▤", "Employees", self.show_employees),
            NavItem("face_search", "▧", "Face Search", self.open_face_search),
            NavItem("reports", "▥", "Reports", self.show_reports),
            NavItem("settings", "◉", "Admin & Audit", self.show_settings),
        ]
        self.sidebar = Sidebar(body, nav_items)
        self.sidebar.pack(side="left", fill="y")

        self.content = tk.Frame(body, bg=COLORS["bg"])
        self.content.pack(side="left", fill="both", expand=True, padx=28, pady=24)

        self.show_dashboard()

    def _swap_page(
        self,
        nav_key: str,
        page_factory: Callable[[tk.Frame], tk.Frame],
    ) -> None:
        if self.content is None:
            return
        for widget in self.content.winfo_children():
            widget.destroy()
        if self.sidebar is not None:
            self.sidebar.set_active(nav_key)
        page = page_factory(self.content)
        page.pack(fill="both", expand=True)

    def _register_child_window(self, win: tk.Toplevel) -> None:
        self._child_windows = [w for w in self._child_windows if self._window_exists(w)]
        self._child_windows.append(win)

    @staticmethod
    def _window_exists(win: Optional[tk.Toplevel]) -> bool:
        if win is None:
            return False
        try:
            return bool(win.winfo_exists())
        except tk.TclError:
            return False

    def show_dashboard(self) -> None:
        """Render the main attendance dashboard."""
        self._swap_page(
            "dashboard",
            lambda parent: DashboardPage(parent, self.container.attendance_service),
        )

    def show_employees(self) -> None:
        """Render the employees directory and face profile page."""
        if self.current_user is None:
            return
        user = self.current_user
        self._swap_page(
            "employees",
            lambda parent: EmployeesPage(
                parent,
                root=self.root,
                employee_service=self.container.employee_service,
                face_service=self.container.face_service,
                current_username=user.username,
                current_role=user.role,
                register_window_cb=self._register_child_window,
            ),
        )

    def show_reports(self) -> None:
        """Render daily/monthly attendance reports page."""
        if self.current_user is None:
            return
        user = self.current_user
        self._swap_page(
            "reports",
            lambda parent: AttendancePage(
                parent,
                root=self.root,
                attendance_service=self.container.attendance_service,
                current_username=user.username,
                on_start_scan=self.run_attendance,
            ),
        )

    def show_settings(self) -> None:
        """Render admin, audit log, and settings page."""
        if self.current_user is None:
            return
        user = self.current_user
        self._swap_page(
            "settings",
            lambda parent: SettingsPage(
                parent,
                root=self.root,
                auth_service=self.container.auth_service,
                settings_service=self.container.settings_service,
                current_username=user.username,
                current_role=user.role,
            ),
        )

    def run_attendance(self) -> None:
        """Prompt IN/OUT mode and open live attendance scanning window."""
        if self.current_user is None:
            return
        win = prompt_and_open_attendance_camera(
            parent=self.root,
            face_service=self.container.face_service,
            attendance_service=self.container.attendance_service,
            actor_username=self.current_user.username,
            on_close_callback=self.show_dashboard,
        )
        if win is not None:
            self._register_child_window(win)

    def open_face_search(self) -> None:
        """Open live multi-face recognition search window (singleton)."""
        if self.current_user is None:
            return
        if self._window_exists(self._face_search_window):
            assert self._face_search_window is not None
            self._face_search_window.lift()
            return

        win = FaceSearchWindow(
            parent=self.root,
            face_service=self.container.face_service,
            actor_username=self.current_user.username,
            on_destroy_callback=lambda: setattr(self, "_face_search_window", None),
        )
        if self._window_exists(win):
            self._face_search_window = win
            self._register_child_window(win)

    def on_close(self) -> None:
        """Safely close active camera windows/threads and database connections."""
        if self._window_exists(self._face_search_window):
            assert self._face_search_window is not None
            self._face_search_window.close()

        for win in list(self._child_windows):
            if self._window_exists(win):
                close_fn = getattr(win, "close", None)
                if callable(close_fn):
                    close_fn()
                else:
                    try:
                        win.destroy()
                    except tk.TclError:
                        pass
        self._child_windows.clear()

        self.container.db.close()
        try:
            self.root.destroy()
        except tk.TclError:
            pass
