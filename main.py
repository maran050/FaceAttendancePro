"""Application entry point for FaceAttendancePro."""

from __future__ import annotations

import tkinter as tk

from core.logger import setup_logging
from ui.app import AttendanceApp


def main() -> None:
    """Initialize logging, create Tkinter root window, and launch AttendanceApp."""
    setup_logging()
    root = tk.Tk()
    AttendanceApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
