"""Top application header bar component."""

from __future__ import annotations

import tkinter as tk

from core.constants import APP_TITLE
from ui.styles.theme import COLORS


class HeaderBar(tk.Frame):
    """Displays application brand and logged-in user badge."""

    def __init__(self, parent: tk.Misc, username: str, role: str) -> None:
        super().__init__(parent, bg=COLORS["header"], height=76)
        self.pack_propagate(False)

        brand = tk.Frame(self, bg=COLORS["header"])
        brand.pack(side="left", padx=24)

        tk.Label(
            brand,
            text="◇",
            bg=COLORS["header"],
            fg=COLORS["cyan"],
            font=("DejaVu Sans", 30, "bold"),
        ).pack(side="left")

        tk.Label(
            brand,
            text=APP_TITLE,
            bg=COLORS["header"],
            fg=COLORS["text"],
            font=("DejaVu Sans", 19, "bold"),
        ).pack(side="left", padx=8)

        tk.Label(
            self,
            text=f"{username}  •  {role.upper()}",
            bg=COLORS["header"],
            fg=COLORS["muted"],
            font=("DejaVu Sans", 10),
        ).pack(side="right", padx=28)
