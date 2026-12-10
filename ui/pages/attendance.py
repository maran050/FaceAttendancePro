"""Attendance reports, Excel export, and live attendance camera window."""

from __future__ import annotations

import time
import tkinter as tk
from datetime import date
from tkinter import filedialog, messagebox, simpledialog, ttk
from typing import Callable, Dict, List, Optional

from core.constants import AttendanceMode
from core.exceptions import FaceAttendanceError
from core.logger import get_logger
from models.attendance import AttendanceRecord
from services.attendance_service import AttendanceService
from services.face_recognition_service import FaceRecognitionService, LiveRecognitionSession
from ui.components.widgets import create_button, create_heading
from ui.styles.theme import COLORS

try:
    from PIL import Image, ImageTk
except ImportError:  # pragma: no cover
    Image = None  # type: ignore[assignment]
    ImageTk = None  # type: ignore[assignment]

logger = get_logger("ui.attendance")


class AttendancePage(tk.Frame):
    """Daily and monthly attendance reports with Excel export and scan launcher."""

    def __init__(
        self,
        parent: tk.Misc,
        root: tk.Tk,
        attendance_service: AttendanceService,
        current_username: str,
        on_start_scan: Optional[Callable[[], None]] = None,
    ) -> None:
        super().__init__(parent, bg=COLORS["bg"])
        self.root = root
        self.attendance_service = attendance_service
        self.current_username = current_username
        self.on_start_scan = on_start_scan
        self._records: List[AttendanceRecord] = []

        self._build()
        self.fetch_report()

    def _build(self) -> None:
        create_heading(self, "Attendance Reports", "Daily and monthly attendance records")

        controls = tk.Frame(self, bg=COLORS["bg"])
        controls.pack(fill="x", pady=(0, 10))

        self.period_var = tk.StringVar(value="Daily")
        ttk.Combobox(
            controls,
            textvariable=self.period_var,
            values=["Daily", "Monthly"],
            state="readonly",
            width=12,
        ).pack(side="left", padx=5)

        self.value_var = tk.StringVar(value=date.today().isoformat())
        tk.Entry(
            controls,
            textvariable=self.value_var,
            bg=COLORS["panel"],
            fg=COLORS["text"],
            insertbackground=COLORS["cyan"],
            relief="flat",
            width=16,
        ).pack(side="left", ipady=7, padx=5)

        create_button(
            controls,
            "GENERATE",
            self.fetch_report,
            COLORS["cyan"],
            COLORS["bg"],
        ).pack(side="left", padx=5)
        create_button(controls, "EXPORT EXCEL", self.export_excel).pack(side="left", padx=5)

        if self.on_start_scan is not None:
            create_button(
                controls,
                "OPEN ATTENDANCE CAMERA",
                self.on_start_scan,
                COLORS["green"],
                COLORS["bg"],
            ).pack(side="right", padx=5)

        cols = ("id", "name", "date", "in", "out", "status")
        self.tree = ttk.Treeview(self, columns=cols, show="headings")
        headers = ("Employee ID", "Name", "Date", "Check-in", "Check-out", "Status")
        for col, label in zip(cols, headers):
            self.tree.heading(col, text=label)
            self.tree.column(col, width=150, anchor="center")
        self.tree.pack(fill="both", expand=True, pady=8)

    def fetch_report(self) -> None:
        """Query daily or monthly attendance records and populate the table."""
        for item in self.tree.get_children():
            self.tree.delete(item)

        val = self.value_var.get().strip()
        try:
            if self.period_var.get() == "Daily":
                records = self.attendance_service.get_daily_report(val)
            else:
                records = self.attendance_service.get_monthly_report(val)
        except FaceAttendanceError as exc:
            messagebox.showerror("Date format", str(exc), parent=self.root)
            return

        self._records = records
        for record in records:
            self.tree.insert(
                "",
                "end",
                values=(
                    record.employee_id,
                    record.employee_name or "",
                    record.attendance_date,
                    record.check_in or "",
                    record.check_out or "",
                    record.status,
                ),
            )

    def export_excel(self) -> None:
        """Export currently displayed records to an Excel workbook."""
        if not self._records:
            messagebox.showinfo("No data", "Generate a report first.", parent=self.root)
            return

        path = filedialog.asksaveasfilename(
            defaultextension=".xlsx",
            filetypes=[("Excel workbook", "*.xlsx")],
            initialfile="attendance_report.xlsx",
            parent=self.root,
        )
        if not path:
            return

        try:
            saved_path = self.attendance_service.export_report_to_excel(
                self.current_username,
                self._records,
                path,
            )
        except FaceAttendanceError as exc:
            messagebox.showerror("Export failed", str(exc), parent=self.root)
            return

        messagebox.showinfo("Export complete", f"Saved: {saved_path}", parent=self.root)


class AttendanceCameraWindow(tk.Toplevel):
    """Non-blocking live attendance camera window updating Tkinter on the main thread."""

    def __init__(
        self,
        parent: tk.Tk,
        face_service: FaceRecognitionService,
        attendance_service: AttendanceService,
        actor_username: str,
        mode: str,
        on_close_callback: Optional[Callable[[], None]] = None,
    ) -> None:
        super().__init__(parent)
        self.parent = parent
        self.face_service = face_service
        self.attendance_service = attendance_service
        self.actor_username = actor_username
        self.mode = mode.strip().upper()
        self.on_close_callback = on_close_callback

        self._cfg = face_service.get_effective_settings()
        self._last_seen: Dict[str, float] = {}
        self._session: Optional[LiveRecognitionSession] = None
        self._closed = False

        self.title(f"Attendance Camera | Mode: {self.mode}")
        self.geometry("1120x720")
        self.configure(bg=COLORS["bg"])
        self.transient(parent)

        known_faces, self._employee_map = face_service.load_known_faces()
        if not known_faces:
            messagebox.showwarning(
                "No face templates",
                "Register employee faces first.",
                parent=parent,
            )
            self.destroy()
            return

        self._session = face_service.create_live_session(
            known_faces,
            required_stable_frames=self._cfg.required_stable_frames,
            overlay_banner_fn=lambda res, stable: (
                f"MODE: {self.mode} | DETECTED: {res.detected_count} | MATCHED: {len(stable)}"
            ),
        )
        try:
            self._session.start()
        except FaceAttendanceError as exc:
            messagebox.showerror("Camera / Dependency Error", str(exc), parent=parent)
            self.destroy()
            return

        self._build_ui()
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.bind("<KeyPress-q>", lambda _e: self.close())
        self.bind("<KeyPress-Q>", lambda _e: self.close())
        self._update_interface()

    def _build_ui(self) -> None:
        header = tk.Frame(self, bg=COLORS["header"], height=60)
        header.pack(fill="x")
        header.pack_propagate(False)

        tk.Label(
            header,
            text=f"LIVE ATTENDANCE CAMERA  •  MODE: {self.mode}",
            bg=COLORS["header"],
            fg=COLORS["cyan"],
            font=("DejaVu Sans", 14, "bold"),
        ).pack(side="left", padx=20)

        create_button(header, "Close (Q)", self.close, COLORS["red"], "white").pack(
            side="right", padx=16, pady=10
        )

        body = tk.Frame(self, bg=COLORS["bg"])
        body.pack(fill="both", expand=True, padx=14, pady=14)

        self.camera_label = tk.Label(body, bg=COLORS["card"])
        self.camera_label.pack(side="left", fill="both", expand=True, padx=(0, 12))

        log_panel = tk.Frame(
            body,
            bg=COLORS["panel"],
            width=330,
            highlightbackground=COLORS["border"],
            highlightthickness=1,
        )
        log_panel.pack(side="right", fill="y")
        log_panel.pack_propagate(False)

        tk.Label(
            log_panel,
            text="ATTENDANCE EVENTS",
            bg=COLORS["panel"],
            fg=COLORS["cyan"],
            font=("DejaVu Sans", 11, "bold"),
        ).pack(anchor="w", padx=14, pady=(14, 8))

        self.log_text = tk.Text(
            log_panel,
            bg=COLORS["card"],
            fg=COLORS["text"],
            relief="flat",
            wrap="word",
            font=("DejaVu Sans", 9),
            padx=10,
            pady=10,
            state="disabled",
        )
        self.log_text.pack(fill="both", expand=True, padx=10, pady=(0, 12))

    def _append_log(self, line: str) -> None:
        self.log_text.configure(state="normal")
        self.log_text.insert("1.0", f"{line}\n")
        self.log_text.configure(state="disabled")

    def _update_interface(self) -> None:
        if self._closed or self._session is None or not self.winfo_exists():
            return

        latest = self._session.get_latest_result()
        if latest is not None:
            if latest.error:
                self._append_log(f"ERROR: {latest.error}")
            elif latest.frame is not None:
                now_ts = time.time()
                for emp_id in latest.matches:
                    if now_ts - self._last_seen.get(emp_id, 0.0) > self._cfg.attendance_cooldown_seconds:
                        try:
                            outcome = self.attendance_service.record_attendance(
                                self.actor_username,
                                emp_id,
                                self.mode,
                            )
                            emp = self._employee_map.get(emp_id)
                            emp_label = emp.name if emp is not None else emp_id
                            self._append_log(f"{emp_label}: {outcome.message}")
                        except FaceAttendanceError as exc:
                            self._append_log(f"{emp_id}: {exc}")
                        self._last_seen[emp_id] = now_ts

                if Image is not None and ImageTk is not None:
                    rgb = latest.frame[:, :, ::-1]
                    img = Image.fromarray(rgb)
                    img.thumbnail((740, 600))
                    photo = ImageTk.PhotoImage(img)
                    self.camera_label.configure(image=photo)
                    self.camera_label.image = photo

        self.after(15, self._update_interface)

    def close(self) -> None:
        """Stop background recognition thread, release camera, and close window."""
        if self._closed:
            return
        self._closed = True
        if self._session is not None:
            self._session.stop()
            self._session = None
        try:
            if self.winfo_exists():
                self.destroy()
        except tk.TclError:
            pass
        if self.on_close_callback is not None:
            self.on_close_callback()


def prompt_and_open_attendance_camera(
    parent: tk.Tk,
    face_service: FaceRecognitionService,
    attendance_service: AttendanceService,
    actor_username: str,
    on_close_callback: Optional[Callable[[], None]] = None,
) -> Optional[AttendanceCameraWindow]:
    """Validate dependencies, prompt IN/OUT mode, and open AttendanceCameraWindow."""
    try:
        face_service.ensure_available()
    except FaceAttendanceError as exc:
        messagebox.showerror("Dependency", str(exc), parent=parent)
        return None

    if Image is None or ImageTk is None:
        messagebox.showerror(
            "Dependency",
            "Pillow is required for camera display.",
            parent=parent,
        )
        return None

    mode = simpledialog.askstring(
        "Attendance mode",
        "Type IN for check-in or OUT for check-out:",
        parent=parent,
    )
    if not mode or mode.strip().upper() not in (
        AttendanceMode.CHECK_IN.value,
        AttendanceMode.CHECK_OUT.value,
    ):
        return None

    win = AttendanceCameraWindow(
        parent=parent,
        face_service=face_service,
        attendance_service=attendance_service,
        actor_username=actor_username,
        mode=mode.strip().upper(),
        on_close_callback=on_close_callback,
    )
    return win if win.winfo_exists() else None
