"""Left navigation sidebar component."""

from __future__ import annotations

import tkinter as tk
from dataclasses import dataclass
from typing import Callable, Dict, Sequence

from ui.styles.theme import COLORS


@dataclass(frozen=True, slots=True)
class NavItem:
    """Represents a single navigation entry in the sidebar."""

    key: str
    icon: str
    label: str
    command: Callable[[], None]


class Sidebar(tk.Frame):
    """Left workspace navigation bar with active item highlight."""

    def __init__(self, parent: tk.Misc, items: Sequence[NavItem]) -> None:
        super().__init__(parent, bg=COLORS["sidebar"], width=205)
        self.pack_propagate(False)
        self._buttons: Dict[str, tk.Button] = {}

        tk.Label(
            self,
            text="WORKSPACE",
            bg=COLORS["sidebar"],
            fg=COLORS["muted"],
            font=("DejaVu Sans", 8, "bold"),
        ).pack(anchor="w", padx=22, pady=(28, 14))

        for item in items:
            btn = tk.Button(
                self,
                text=f"{item.icon}   {item.label}",
                command=item.command,
                anchor="w",
                bg=COLORS["sidebar"],
                fg=COLORS["text"],
                activebackground="#1A3D49",
                activeforeground=COLORS["cyan"],
                relief="flat",
                bd=0,
                padx=20,
                pady=14,
                cursor="hand2",
                font=("DejaVu Sans", 10, "bold"),
            )
            btn.pack(fill="x", padx=8, pady=2)
            self._buttons[item.key] = btn

        tk.Label(
            self,
            text="SYSTEM ONLINE",
            bg=COLORS["sidebar"],
            fg=COLORS["green"],
            font=("DejaVu Sans", 8, "bold"),
        ).pack(side="bottom", anchor="w", padx=22, pady=22)

    def set_active(self, active_key: str) -> None:
        """Visually highlight the active navigation item."""
        for key, btn in self._buttons.items():
            if key == active_key:
                btn.configure(bg="#1A3D49", fg=COLORS["cyan"])
            else:
                btn.configure(bg=COLORS["sidebar"], fg=COLORS["text"])
