"""Centralized dark theme colors, fonts, and ttk style setup."""

from __future__ import annotations

from tkinter import ttk
from typing import Dict, Tuple

from config.settings import C

COLORS: Dict[str, str] = dict(C)

FACE_SEARCH_COLORS: Dict[str, str] = {
    "bg": "#080D12",
    "header": "#111B23",
    "camera_panel": "#101820",
    "camera_border": "#34434D",
    "info_border": "#6D2929",
    "list_bg": "#0B1218",
    "accent": "#FF3535",
    "accent_soft": "#FF4545",
    "text_soft": "#D5DDE3",
    "item_text": "#F05A5A",
    "success": "#22E875",
}

FONTS: Dict[str, Tuple[str, ...]] = {
    "heading": ("DejaVu Sans", 20, "bold"),
    "subheading": ("DejaVu Sans", 9),
    "section": ("DejaVu Sans", 13, "bold"),
    "card_title": ("DejaVu Sans", 8, "bold"),
    "card_value": ("DejaVu Sans", 27, "bold"),
    "body": ("DejaVu Sans", 10),
    "body_bold": ("DejaVu Sans", 10, "bold"),
    "button": ("DejaVu Sans", 9, "bold"),
    "small": ("DejaVu Sans", 8),
    "small_bold": ("DejaVu Sans", 8, "bold"),
}


def configure_ttk_styles() -> None:
    """Configure ttk Treeview and Combobox dark styles."""
    style = ttk.Style()
    style.theme_use("clam")
    style.configure(
        "Treeview",
        background=COLORS["card"],
        foreground=COLORS["text"],
        fieldbackground=COLORS["card"],
        rowheight=34,
        borderwidth=0,
        font=FONTS["body"],
    )
    style.configure(
        "Treeview.Heading",
        background=COLORS["header"],
        foreground=COLORS["cyan"],
        relief="flat",
        font=FONTS["body_bold"],
        padding=9,
    )
    style.map(
        "Treeview",
        background=[("selected", "#164653")],
        foreground=[("selected", "white")],
    )
    style.configure(
        "TCombobox",
        fieldbackground=COLORS["panel"],
        background=COLORS["panel"],
        foreground=COLORS["text"],
    )
