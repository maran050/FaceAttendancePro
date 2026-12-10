"""Login screen presentation view."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox
from typing import Callable

from core.constants import APP_TITLE, BRAND_TITLE
from core.exceptions import AuthenticationError, DatabaseError
from models.user import User
from services.auth_service import AuthService
from ui.components.widgets import create_button
from ui.styles.theme import COLORS


class LoginView(tk.Frame):
    """Dark-themed sign-in view delegating authentication to AuthService."""

    def __init__(
        self,
        parent: tk.Tk,
        auth_service: AuthService,
        on_success: Callable[[User], None],
    ) -> None:
        super().__init__(parent, bg=COLORS["bg"])
        self.root = parent
        self.auth_service = auth_service
        self.on_success = on_success

        self.root.title(f"{APP_TITLE} | Sign in")
        self.root.geometry("480x440")

        card = tk.Frame(
            self,
            bg=COLORS["panel"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
        )
        card.place(relx=0.5, rely=0.5, anchor="center", width=360, height=340)

        tk.Label(
            card,
            text="◇",
            bg=COLORS["panel"],
            fg=COLORS["cyan"],
            font=("DejaVu Sans", 42, "bold"),
        ).pack(pady=(22, 0))
        tk.Label(
            card,
            text=BRAND_TITLE,
            bg=COLORS["panel"],
            fg=COLORS["text"],
            font=("DejaVu Sans", 19, "bold"),
        ).pack()
        tk.Label(
            card,
            text="FACE ATTENDANCE SYSTEM",
            bg=COLORS["panel"],
            fg=COLORS["muted"],
            font=("DejaVu Sans", 8, "bold"),
        ).pack(pady=(3, 18))

        tk.Label(
            card,
            text="USERNAME",
            bg=COLORS["panel"],
            fg=COLORS["muted"],
            font=("DejaVu Sans", 8, "bold"),
        ).pack(anchor="w", padx=35)
        self.username_entry = tk.Entry(
            card,
            bg=COLORS["bg"],
            fg=COLORS["text"],
            insertbackground=COLORS["cyan"],
            relief="flat",
            font=("DejaVu Sans", 11),
        )
        self.username_entry.pack(fill="x", padx=35, ipady=9, pady=(5, 12))
        self.username_entry.insert(0, "admin")

        tk.Label(
            card,
            text="PASSWORD",
            bg=COLORS["panel"],
            fg=COLORS["muted"],
            font=("DejaVu Sans", 8, "bold"),
        ).pack(anchor="w", padx=35)
        self.password_entry = tk.Entry(
            card,
            show="*",
            bg=COLORS["bg"],
            fg=COLORS["text"],
            insertbackground=COLORS["cyan"],
            relief="flat",
            font=("DejaVu Sans", 11),
        )
        self.password_entry.pack(fill="x", padx=35, ipady=9, pady=(5, 14))
        self.password_entry.focus_set()

        create_button(
            card,
            "SIGN IN",
            self._handle_login,
            COLORS["cyan"],
            COLORS["bg"],
        ).pack(fill="x", padx=35, ipady=8)

        tk.Label(
            card,
            text="Default: admin / ChangeMe123!",
            bg=COLORS["panel"],
            fg=COLORS["muted"],
            font=("DejaVu Sans", 8),
        ).pack(pady=12)

        self.password_entry.bind("<Return>", lambda _event: self._handle_login())

    def _handle_login(self) -> None:
        username = self.username_entry.get().strip()
        password = self.password_entry.get()
        try:
            user = self.auth_service.authenticate(username, password)
        except AuthenticationError as exc:
            messagebox.showerror("Login failed", str(exc), parent=self.root)
            return
        except DatabaseError as exc:
            messagebox.showerror("Database error", str(exc), parent=self.root)
            return

        self.destroy()
        self.on_success(user)
