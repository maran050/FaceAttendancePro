"""Admin, audit log viewer, and system settings page."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, simpledialog, ttk

from core.constants import UserRole
from core.exceptions import FaceAttendanceError
from services.auth_service import AuthService
from services.settings_service import SettingsService
from ui.components.widgets import create_button, create_heading
from ui.styles.theme import COLORS


class SettingsPage(tk.Frame):
    """Provides admin user management, audit trail viewer, and system settings."""

    def __init__(
        self,
        parent: tk.Misc,
        root: tk.Tk,
        auth_service: AuthService,
        settings_service: SettingsService,
        current_username: str,
        current_role: str,
    ) -> None:
        super().__init__(parent, bg=COLORS["bg"])
        self.root = root
        self.auth_service = auth_service
        self.settings_service = settings_service
        self.current_username = current_username
        self.current_role = current_role

        self._build()

    def _build(self) -> None:
        create_heading(
            self,
            "Admin & Audit",
            "User permissions, system configuration, and activity log",
        )

        if self.current_role != UserRole.ADMIN.value:
            tk.Label(
                self,
                text="Audit log viewing and system settings require administrator access.",
                bg=COLORS["bg"],
                fg=COLORS["muted"],
            ).pack(anchor="w")
            return

        bar = tk.Frame(self, bg=COLORS["bg"])
        bar.pack(fill="x", pady=(0, 12))
        create_button(
            bar,
            "Create viewer account",
            self._create_viewer,
            COLORS["cyan"],
            COLORS["bg"],
        ).pack(side="left", padx=4)
        create_button(bar, "Change admin password", self._change_password).pack(
            side="left", padx=4
        )

        # Recognition & attendance settings panel.
        cfg = self.settings_service.get_effective_settings()
        settings_box = tk.Frame(
            self,
            bg=COLORS["panel"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
        )
        settings_box.pack(fill="x", pady=(0, 14))

        tk.Label(
            settings_box,
            text="SYSTEM SETTINGS",
            bg=COLORS["panel"],
            fg=COLORS["cyan"],
            font=("DejaVu Sans", 10, "bold"),
        ).grid(row=0, column=0, columnspan=5, sticky="w", padx=14, pady=(10, 6))

        self.tolerance_var = tk.StringVar(value=f"{cfg.tolerance:.2f}")
        self.late_after_var = tk.StringVar(value=cfg.late_after)
        self.grace_var = tk.StringVar(value=str(cfg.grace_minutes))
        self.camera_var = tk.StringVar(value=str(cfg.camera_index))

        fields = [
            ("Face Tolerance", self.tolerance_var),
            ("Late After (HH:MM)", self.late_after_var),
            ("Grace Minutes", self.grace_var),
            ("Camera Index", self.camera_var),
        ]
        for idx, (label, var) in enumerate(fields):
            tk.Label(
                settings_box,
                text=label,
                bg=COLORS["panel"],
                fg=COLORS["muted"],
                font=("DejaVu Sans", 8, "bold"),
            ).grid(row=1, column=idx, sticky="w", padx=14, pady=(0, 3))
            tk.Entry(
                settings_box,
                textvariable=var,
                bg=COLORS["bg"],
                fg=COLORS["text"],
                insertbackground=COLORS["cyan"],
                relief="flat",
                width=16,
            ).grid(row=2, column=idx, sticky="ew", padx=14, pady=(0, 12), ipady=5)
            settings_box.grid_columnconfigure(idx, weight=1)

        create_button(
            settings_box,
            "Save Settings",
            self._save_settings,
            COLORS["cyan"],
            COLORS["bg"],
        ).grid(row=2, column=4, padx=14, pady=(0, 12))

        self.tree = ttk.Treeview(
            self,
            columns=("user", "action", "details", "time"),
            show="headings",
        )
        for col, label in zip(
            ("user", "action", "details", "time"),
            ("User", "Action", "Details", "Timestamp"),
        ):
            self.tree.heading(col, text=label)
            self.tree.column(col, width=220)
        self.tree.pack(fill="both", expand=True)

        self._refresh_logs()

    def _refresh_logs(self) -> None:
        for item in self.tree.get_children():
            self.tree.delete(item)
        try:
            logs = self.auth_service.get_audit_logs(self.current_role, limit=500)
        except FaceAttendanceError as exc:
            messagebox.showerror("Audit logs", str(exc), parent=self.root)
            return

        for entry in logs:
            self.tree.insert(
                "",
                "end",
                values=(entry.username, entry.action, entry.details, entry.created_at),
            )

    def _create_viewer(self) -> None:
        username = simpledialog.askstring("New viewer", "Username:", parent=self.root)
        if not username:
            return
        password = simpledialog.askstring(
            "New viewer",
            "Temporary password:",
            show="*",
            parent=self.root,
        )
        if password is None:
            return
        try:
            self.auth_service.create_viewer(
                self.current_username,
                self.current_role,
                username,
                password,
            )
            self._refresh_logs()
        except FaceAttendanceError as exc:
            messagebox.showerror("Error", str(exc), parent=self.root)

    def _change_password(self) -> None:
        current = simpledialog.askstring(
            "Password",
            "Current password:",
            show="*",
            parent=self.root,
        )
        if current is None:
            return
        new_pwd = simpledialog.askstring(
            "Password",
            "New password (at least 12 characters):",
            show="*",
            parent=self.root,
        )
        if new_pwd is None:
            return
        try:
            self.auth_service.change_password(self.current_username, current, new_pwd)
            self._refresh_logs()
            messagebox.showinfo("Success", "Password updated.", parent=self.root)
        except FaceAttendanceError as exc:
            messagebox.showerror("Password", str(exc), parent=self.root)

    def _save_settings(self) -> None:
        try:
            tolerance = float(self.tolerance_var.get().strip())
            grace = int(self.grace_var.get().strip())
            cam_idx = int(self.camera_var.get().strip())
            late_after = self.late_after_var.get().strip()
        except ValueError:
            messagebox.showerror(
                "Invalid input",
                "Tolerance must be a decimal, and grace/camera must be integers.",
                parent=self.root,
            )
            return

        try:
            self.settings_service.update_settings(
                self.current_username,
                self.current_role,
                tolerance=tolerance,
                late_after=late_after,
                grace_minutes=grace,
                camera_index=cam_idx,
            )
            self._refresh_logs()
            messagebox.showinfo("Saved", "System settings updated.", parent=self.root)
        except FaceAttendanceError as exc:
            messagebox.showerror("Settings", str(exc), parent=self.root)
