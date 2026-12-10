"""Live multi-face search and employee identification window."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox
from typing import Dict, Optional, Set, Tuple

from core.exceptions import FaceAttendanceError
from core.logger import get_logger
from models.employee import Employee, FaceMatch
from services.face_recognition_service import FaceRecognitionService, LiveRecognitionSession
from ui.styles.theme import FACE_SEARCH_COLORS

try:
    from PIL import Image, ImageTk
except ImportError:  # pragma: no cover
    Image = None  # type: ignore[assignment]
    ImageTk = None  # type: ignore[assignment]

logger = get_logger("ui.face_search")


class FaceSearchWindow(tk.Toplevel):
    """Displays live camera feed with multi-face recognition and employee details."""

    def __init__(
        self,
        parent: tk.Tk,
        face_service: FaceRecognitionService,
        actor_username: str,
        on_destroy_callback: Optional[object] = None,
    ) -> None:
        super().__init__(parent)
        self.parent = parent
        self.face_service = face_service
        self.actor_username = actor_username
        self.on_destroy_callback = on_destroy_callback

        self._session: Optional[LiveRecognitionSession] = None
        self._employee_data: Dict[str, Employee] = {}
        self._audited_ids: Set[str] = set()
        self._last_snapshot: Optional[Tuple[Tuple[str, float], ...]] = None
        self._closed = False

        try:
            self.face_service.ensure_available()
        except FaceAttendanceError as exc:
            messagebox.showerror("Dependency", str(exc), parent=parent)
            self.destroy()
            return

        if Image is None or ImageTk is None:
            messagebox.showerror(
                "Dependency",
                "Pillow is required for camera display.",
                parent=parent,
            )
            self.destroy()
            return

        known_faces, self._employee_data = self.face_service.load_known_faces()
        if not known_faces:
            messagebox.showwarning(
                "Face Search",
                "No valid registered face templates found.",
                parent=parent,
            )
            self.destroy()
            return

        self._session = self.face_service.create_live_session(known_faces)
        try:
            self._session.start()
        except FaceAttendanceError as exc:
            messagebox.showerror("Camera", str(exc), parent=parent)
            self.destroy()
            return

        self._build_ui()
        self.protocol("WM_DELETE_WINDOW", self.close)
        self._update_interface()

    def _build_ui(self) -> None:
        self.title("FACIAL RECOGNITION SYSTEM")
        self.geometry("1350x800")
        self.minsize(1000, 650)
        self.configure(bg=FACE_SEARCH_COLORS["bg"])
        self.transient(self.parent)

        header = tk.Frame(self, bg=FACE_SEARCH_COLORS["header"], height=65)
        header.pack(fill="x")
        header.pack_propagate(False)

        tk.Label(
            header,
            text="◈  FACIAL RECOGNITION SYSTEM",
            bg=FACE_SEARCH_COLORS["header"],
            fg=FACE_SEARCH_COLORS["accent"],
            font=("DejaVu Sans", 16, "bold"),
        ).pack(side="left", padx=22, pady=18)

        tk.Label(
            header,
            text="● LIVE MONITORING",
            bg=FACE_SEARCH_COLORS["header"],
            fg=FACE_SEARCH_COLORS["accent_soft"],
            font=("DejaVu Sans", 10, "bold"),
        ).pack(side="right", padx=25)

        content = tk.Frame(self, bg=FACE_SEARCH_COLORS["bg"])
        content.pack(fill="both", expand=True, padx=16, pady=16)

        camera_panel = tk.Frame(
            content,
            bg=FACE_SEARCH_COLORS["camera_panel"],
            highlightbackground=FACE_SEARCH_COLORS["camera_border"],
            highlightthickness=1,
        )
        camera_panel.pack(side="left", fill="both", expand=True, padx=(0, 12))

        tk.Label(
            camera_panel,
            text="LIVE CAMERA FEED  |  CAM 01",
            bg=FACE_SEARCH_COLORS["camera_panel"],
            fg=FACE_SEARCH_COLORS["accent_soft"],
            font=("DejaVu Sans", 11, "bold"),
        ).pack(anchor="w", padx=15, pady=12)

        self.camera_label = tk.Label(camera_panel, bg=FACE_SEARCH_COLORS["bg"])
        self.camera_label.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        info_panel = tk.Frame(
            content,
            bg=FACE_SEARCH_COLORS["header"],
            width=365,
            highlightbackground=FACE_SEARCH_COLORS["info_border"],
            highlightthickness=1,
        )
        info_panel.pack(side="right", fill="y")
        info_panel.pack_propagate(False)

        tk.Label(
            info_panel,
            text="IDENTIFIED EMPLOYEES",
            bg=FACE_SEARCH_COLORS["header"],
            fg=FACE_SEARCH_COLORS["accent"],
            font=("DejaVu Sans", 13, "bold"),
        ).pack(anchor="w", padx=16, pady=(18, 8))

        self.count_label = tk.Label(
            info_panel,
            text="DETECTED: 0   |   MATCHED: 0",
            bg=FACE_SEARCH_COLORS["header"],
            fg=FACE_SEARCH_COLORS["text_soft"],
            font=("DejaVu Sans", 9, "bold"),
        )
        self.count_label.pack(anchor="w", padx=16, pady=(0, 10))

        list_container = tk.Frame(info_panel, bg=FACE_SEARCH_COLORS["header"])
        list_container.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        self.employee_text = tk.Text(
            list_container,
            bg=FACE_SEARCH_COLORS["list_bg"],
            fg=FACE_SEARCH_COLORS["item_text"],
            insertbackground="#FFFFFF",
            relief="flat",
            wrap="word",
            font=("DejaVu Sans", 10),
            padx=10,
            pady=10,
            spacing1=3,
            spacing3=8,
        )
        scroll = tk.Scrollbar(list_container, command=self.employee_text.yview)
        self.employee_text.configure(yscrollcommand=scroll.set, state="disabled")
        self.employee_text.tag_configure(
            "heading",
            foreground=FACE_SEARCH_COLORS["accent_soft"],
            font=("DejaVu Sans", 10, "bold"),
        )
        scroll.pack(side="right", fill="y")
        self.employee_text.pack(side="left", fill="both", expand=True)

        self.footer_label = tk.Label(
            info_panel,
            text="WAITING FOR SUBJECTS...",
            bg=FACE_SEARCH_COLORS["header"],
            fg=FACE_SEARCH_COLORS["accent_soft"],
            font=("DejaVu Sans", 9, "bold"),
            wraplength=330,
        )
        self.footer_label.pack(anchor="w", padx=16, pady=(0, 14))

    def _render_employee_list(
        self,
        matches: Dict[str, FaceMatch],
        detected_count: int,
    ) -> None:
        employee_ids = sorted(
            matches,
            key=lambda emp_id: (self._employee_data[emp_id].name or "").lower(),
        )
        snapshot = tuple(
            (emp_id, round(matches[emp_id].distance or 0.0, 4))
            for emp_id in employee_ids
        )

        self.count_label.config(
            text=f"DETECTED: {detected_count}   |   MATCHED: {len(employee_ids)}"
        )

        if snapshot == self._last_snapshot:
            return
        self._last_snapshot = snapshot

        self.employee_text.configure(state="normal")
        self.employee_text.delete("1.0", "end")

        if not employee_ids:
            self.employee_text.insert(
                "end",
                "NO REGISTERED EMPLOYEE MATCHED\n\n"
                "The camera is scanning for registered employees...",
            )
            self.footer_label.config(text="WAITING FOR SUBJECTS...")
        else:
            for idx, emp_id in enumerate(employee_ids, start=1):
                emp = self._employee_data[emp_id]
                distance = matches[emp_id].distance or 0.0

                self.employee_text.insert("end", f"[{idx:02d}]  IDENTITY MATCHED\n", "heading")
                self.employee_text.insert("end", f"NAME: {emp.name or '---'}\n")
                self.employee_text.insert("end", f"EMPLOYEE ID: {emp_id}\n")
                self.employee_text.insert("end", f"PHONE: {emp.phone or '---'}\n")
                self.employee_text.insert("end", f"AGE: {emp.age or '---'}\n")
                self.employee_text.insert("end", f"RESIDENCE: {emp.residence or '---'}\n")
                self.employee_text.insert("end", f"BIRTH PLACE: {emp.birth_place or '---'}\n")
                self.employee_text.insert("end", f"BIRTH DATE: {emp.birth_date or '---'}\n")
                self.employee_text.insert("end", f"MATCH DISTANCE: {distance:.4f}\n")
                self.employee_text.insert("end", "-" * 34 + "\n\n")

                try:
                    self.face_service.audit_face_lookup(
                        self.actor_username,
                        emp_id,
                        self._audited_ids,
                    )
                except Exception as exc:
                    logger.warning("Audit log error for %s: %s", emp_id, exc)

            self.footer_label.config(text=f"{len(employee_ids)} EMPLOYEE(S) IDENTIFIED")

        self.employee_text.configure(state="disabled")

    def _update_interface(self) -> None:
        if self._closed or self._session is None:
            return
        if not self.winfo_exists():
            self.close()
            return

        latest = self._session.get_latest_result()
        if latest is not None:
            if latest.error:
                self.footer_label.config(
                    text=f"FACE PROCESSING ERROR: {latest.error[:90]}"
                )
            elif latest.frame is not None and Image is not None and ImageTk is not None:
                self._render_employee_list(latest.matches, latest.detected_count)
                display = latest.frame[:, :, ::-1]
                photo = ImageTk.PhotoImage(Image.fromarray(display))
                self.camera_label.config(image=photo)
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
        if callable(self.on_destroy_callback):
            self.on_destroy_callback()
