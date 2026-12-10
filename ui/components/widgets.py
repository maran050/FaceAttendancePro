"""Shared reusable Tkinter widgets and visual helpers."""

from __future__ import annotations

import os
import tkinter as tk
from typing import Callable, List, Optional, Sequence, Tuple

from ui.styles.theme import COLORS, FONTS

try:
    from PIL import Image, ImageTk
except ImportError:  # pragma: no cover
    Image = None  # type: ignore[assignment]
    ImageTk = None  # type: ignore[assignment]


def create_button(
    parent: tk.Misc,
    text: str,
    command: Callable[[], None],
    bg: Optional[str] = None,
    fg: Optional[str] = None,
    width: Optional[int] = None,
) -> tk.Button:
    """Create a flat styled action button matching the application theme."""
    return tk.Button(
        parent,
        text=text,
        command=command,
        bg=bg or COLORS["header"],
        fg=fg or COLORS["text"],
        activebackground=COLORS["cyan2"],
        activeforeground="white",
        relief="flat",
        bd=0,
        cursor="hand2",
        font=FONTS["button"],
        padx=12,
        pady=9,
        width=width,
    )


def create_heading(parent: tk.Misc, title: str, subtitle: str = "") -> None:
    """Render a standardized page heading and optional subtitle."""
    tk.Label(
        parent,
        text=title,
        bg=COLORS["bg"],
        fg=COLORS["text"],
        font=FONTS["heading"],
    ).pack(anchor="w")
    if subtitle:
        tk.Label(
            parent,
            text=subtitle,
            bg=COLORS["bg"],
            fg=COLORS["muted"],
            font=FONTS["subheading"],
        ).pack(anchor="w", pady=(4, 18))
    else:
        tk.Frame(parent, bg=COLORS["bg"], height=18).pack()


class StatCard(tk.Frame):
    """Dashboard KPI summary card with top accent bar."""

    def __init__(self, parent: tk.Misc, title: str, value: object, accent: str) -> None:
        super().__init__(
            parent,
            bg=COLORS["card"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
        )
        tk.Frame(self, bg=accent, height=3).pack(fill="x")
        tk.Label(
            self,
            text=title.upper(),
            bg=COLORS["card"],
            fg=COLORS["muted"],
            font=FONTS["card_title"],
        ).pack(anchor="w", padx=18, pady=(18, 6))
        tk.Label(
            self,
            text=str(value),
            bg=COLORS["card"],
            fg=accent,
            font=FONTS["card_value"],
        ).pack(anchor="w", padx=18, pady=(0, 17))


class DonutChart(tk.Canvas):
    """Donut chart widget visualizing Present / Late / Absent breakdown."""

    def __init__(
        self,
        parent: tk.Misc,
        present: int,
        late: int,
        absent: int,
    ) -> None:
        super().__init__(
            parent,
            width=230,
            height=190,
            bg=COLORS["card"],
            highlightthickness=0,
        )
        total = max(present + late + absent, 1)
        start = 90.0
        for val, color in (
            (present, COLORS["cyan"]),
            (late, COLORS["yellow"]),
            (absent, COLORS["red"]),
        ):
            extent = 360.0 * val / total
            if extent > 0:
                self.create_arc(
                    25,
                    10,
                    205,
                    190,
                    start=start,
                    extent=-extent,
                    style="arc",
                    outline=color,
                    width=22,
                )
            start -= extent
        self.create_text(
            115,
            91,
            text=str(present),
            fill=COLORS["text"],
            font=("DejaVu Sans", 22, "bold"),
        )
        self.create_text(
            115,
            117,
            text="PRESENT",
            fill=COLORS["muted"],
            font=("DejaVu Sans", 8, "bold"),
        )


def render_face_gallery(
    parent: tk.Misc,
    paths: Sequence[str],
    photo_refs: List[object],
    thumb: Tuple[int, int] = (150, 150),
) -> None:
    """Render registered face thumbnail cards inside the given parent container."""
    if not paths:
        tk.Label(
            parent,
            text="No face photos saved. Register this employee's face first.",
            bg=COLORS["bg"],
            fg=COLORS["muted"],
        ).pack(anchor="w", pady=15)
        return

    rendered = 0
    for index, path in enumerate(paths):
        if not os.path.isfile(path):
            continue
        cell = tk.Frame(
            parent,
            bg=COLORS["card"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
        )
        cell.grid(row=rendered // 4, column=rendered % 4, padx=8, pady=8, sticky="n")
        if Image is not None and ImageTk is not None:
            try:
                with Image.open(path) as img:
                    rgb_img = img.convert("RGB")
                    rgb_img.thumbnail(thumb)
                    photo = ImageTk.PhotoImage(rgb_img)
                photo_refs.append(photo)
                tk.Label(cell, image=photo, bg=COLORS["card"]).pack(padx=5, pady=5)
            except Exception:
                tk.Label(
                    cell,
                    text="Image unavailable",
                    bg=COLORS["card"],
                    fg=COLORS["muted"],
                ).pack(padx=20, pady=30)
        else:
            tk.Label(
                cell,
                text=os.path.basename(path),
                bg=COLORS["card"],
                fg=COLORS["text"],
            ).pack(padx=12, pady=30)

        tk.Label(
            cell,
            text=f"Face sample {index + 1}",
            bg=COLORS["card"],
            fg=COLORS["muted"],
            font=FONTS["small"],
        ).pack(pady=(0, 6))
        rendered += 1

    if rendered == 0:
        tk.Label(
            parent,
            text="Face photo files were not found on disk.",
            bg=COLORS["bg"],
            fg=COLORS["muted"],
        ).pack(anchor="w", pady=15)
