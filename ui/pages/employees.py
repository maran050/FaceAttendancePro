"""Employees directory, profile viewer, and face registration UI."""

from __future__ import annotations

import queue
import threading
import time
import tkinter as tk
from tkinter import messagebox, simpledialog, ttk
from typing import Any, Callable, Dict, List, Optional

from core.constants import UserRole
from core.exceptions import FaceAttendanceError
from core.logger import get_logger
from models.employee import Employee
from services.employee_service import EmployeeService
from services.face_recognition_service import FaceRecognitionService
from ui.components.widgets import create_button, create_heading, render_face_gallery
from ui.styles.theme import COLORS

try:
    from PIL import Image, ImageTk
except ImportError:  # pragma: no cover
    Image = None  # type: ignore[assignment]
    ImageTk = None  # type: ignore[assignment]

logger = get_logger("ui.employees")


class EmployeesPage(tk.Frame):
    """Employee directory table with search, creation, profile view, and face registration."""

    def __init__(
        self,
        parent: tk.Misc,
        root: tk.Tk,
        employee_service: EmployeeService,
        face_service: FaceRecognitionService,
        current_username: str,
        current_role: str,
        register_window_cb: Optional[Callable[[tk.Toplevel], None]] = None,
    ) -> None:
        super().__init__(parent, bg=COLORS["bg"])
        self.root = root
        self.employee_service = employee_service
        self.face_service = face_service
        self.current_username = current_username
        self.current_role = current_role
        self.register_window_cb = register_window_cb
        self.photo_refs: List[object] = []
        self.search_var = tk.StringVar()

        self._build()
        self.refresh()

    def _build(self) -> None:
        create_heading(self, "Employees", "Employee directory and registered face profiles")

        bar = tk.Frame(self, bg=COLORS["bg"])
        bar.pack(fill="x", pady=(0, 12))

        create_button(
            bar,
            "＋  Add Employee",
            self._open_add_dialog,
            COLORS["cyan"],
            COLORS["bg"],
        ).pack(side="left", padx=(0, 8))
        create_button(bar, "Register Face", self._register_face).pack(side="left", padx=4)
        create_button(bar, "View Profile", self._view_selected_employee).pack(side="left", padx=4)
        create_button(
            bar,
            "Deactivate",
            self._deactivate_employee,
            COLORS["header"],
        ).pack(side="left", padx=4)

        search_box = tk.Frame(bar, bg=COLORS["bg"])
        search_box.pack(side="right")
        entry = tk.Entry(
            search_box,
            textvariable=self.search_var,
            bg=COLORS["panel"],
            fg=COLORS["text"],
            insertbackground=COLORS["cyan"],
            relief="flat",
            width=24,
            font=("DejaVu Sans", 10),
        )
        entry.pack(side="left", ipady=7, padx=(0, 6))
        entry.bind("<Return>", lambda _e: self.refresh())
        create_button(search_box, "Search", self.refresh).pack(side="left")

        wrap = tk.Frame(
            self,
            bg=COLORS["card"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
        )
        wrap.pack(fill="both", expand=True)

        cols = ("employee_id", "name", "phone", "residence", "face", "active")
        self.tree = ttk.Treeview(wrap, columns=cols, show="headings")
        headers = ("Employee ID", "Full Name", "Phone", "Residence", "Face Images", "Status")
        widths = (130, 220, 150, 210, 110, 100)
        for col, label, width in zip(cols, headers, widths):
            self.tree.heading(col, text=label)
            self.tree.column(col, width=width, anchor="center")
        self.tree.pack(fill="both", expand=True, padx=10, pady=10)
        self.tree.bind("<Double-1>", lambda _e: self._view_selected_employee())

    def refresh(self) -> None:
        """Reload employee rows from EmployeeService."""
        for item in self.tree.get_children():
            self.tree.delete(item)
        query = self.search_var.get().strip()
        employees = (
            self.employee_service.search_employees(query)
            if query
            else self.employee_service.list_employees()
        )
        for emp in employees:
            self.tree.insert(
                "",
                "end",
                values=(
                    emp.employee_id,
                    emp.name,
                    emp.phone or "—",
                    emp.residence or "—",
                    emp.face_count,
                    "Active" if emp.active else "Inactive",
                ),
            )

    def _require_admin(self) -> bool:
        if self.current_role != UserRole.ADMIN.value:
            messagebox.showwarning(
                "Permission denied",
                "This operation requires administrator access.",
                parent=self.root,
            )
            return False
        return True

    def _selected_id(self) -> Optional[str]:
        selected = self.tree.selection()
        if not selected:
            messagebox.showinfo("Select employee", "Choose an employee first.", parent=self.root)
            return None
        return str(self.tree.item(selected[0], "values")[0])

    def _open_add_dialog(self) -> None:
        if not self._require_admin():
            return
        AddEmployeeDialog(
            self.root,
            employee_service=self.employee_service,
            actor_username=self.current_username,
            actor_role=self.current_role,
            on_saved=self.refresh,
        )

    def _view_selected_employee(self) -> None:
        emp_id = self._selected_id()
        if not emp_id:
            return
        try:
            employee, faces = self.employee_service.get_employee_profile(emp_id)
        except FaceAttendanceError as exc:
            messagebox.showerror("Employee error", str(exc), parent=self.root)
            return
        EmployeeProfileDialog(self.root, employee, faces, self.photo_refs)

    def _deactivate_employee(self) -> None:
        if not self._require_admin():
            return
        emp_id = self._selected_id()
        if not emp_id:
            return
        if not messagebox.askyesno("Confirm", f"Deactivate {emp_id}?", parent=self.root):
            return
        try:
            self.employee_service.deactivate_employee(
                self.current_username,
                self.current_role,
                emp_id,
            )
            self.refresh()
        except FaceAttendanceError as exc:
            messagebox.showerror("Error", str(exc), parent=self.root)

    def _register_face(self) -> None:
        if not self._require_admin():
            return
        if Image is None or ImageTk is None:
            messagebox.showerror(
                "Dependency",
                "Pillow is required for camera preview.",
                parent=self.root,
            )
            return

        selected = self.tree.selection()
        default_id = str(self.tree.item(selected[0], "values")[0]) if selected else ""
        emp_id = simpledialog.askstring(
            "Face registration",
            "Employee ID:",
            initialvalue=default_id,
            parent=self.root,
        )
        if not emp_id:
            return

        try:
            employee = self.face_service.verify_employee_for_registration(
                self.current_role,
                emp_id,
            )
        except FaceAttendanceError as exc:
            messagebox.showerror("Face registration", str(exc), parent=self.root)
            return

        dialog = FaceRegistrationDialog(
            self.root,
            face_service=self.face_service,
            employee=employee,
            actor_username=self.current_username,
            on_complete=self.refresh,
        )
        if self.register_window_cb is not None:
            self.register_window_cb(dialog)


class AddEmployeeDialog(tk.Toplevel):
    """Modal dialog for creating a new employee profile."""

    def __init__(
        self,
        parent: tk.Tk,
        employee_service: EmployeeService,
        actor_username: str,
        actor_role: str,
        on_saved: Callable[[], None],
    ) -> None:
        super().__init__(parent)
        self.employee_service = employee_service
        self.actor_username = actor_username
        self.actor_role = actor_role
        self.on_saved = on_saved

        self.title("Add employee")
        self.configure(bg=COLORS["panel"])
        self.geometry("510x600")
        self.transient(parent)
        self.grab_set()

        tk.Label(
            self,
            text="NEW EMPLOYEE PROFILE",
            bg=COLORS["panel"],
            fg=COLORS["cyan"],
            font=("DejaVu Sans", 15, "bold"),
        ).pack(anchor="w", padx=24, pady=(22, 14))

        fields = [
            ("Employee ID *", "employee_id"),
            ("Full name *", "name"),
            ("Age", "age"),
            ("Residence / Address", "residence"),
            ("Phone number", "phone"),
            ("Place of birth", "birth_place"),
            ("Date of birth (YYYY-MM-DD)", "birth_date"),
        ]
        self.entries: Dict[str, tk.Entry] = {}
        for label, key in fields:
            tk.Label(
                self,
                text=label,
                bg=COLORS["panel"],
                fg=COLORS["muted"],
                font=("DejaVu Sans", 9, "bold"),
            ).pack(anchor="w", padx=25, pady=(6, 2))
            entry = tk.Entry(
                self,
                bg=COLORS["bg"],
                fg=COLORS["text"],
                insertbackground=COLORS["cyan"],
                relief="flat",
                font=("DejaVu Sans", 10),
            )
            entry.pack(fill="x", padx=25, ipady=7)
            self.entries[key] = entry

        tk.Label(
            self,
            text="* Required fields. All other information is optional.",
            bg=COLORS["panel"],
            fg=COLORS["muted"],
            font=("DejaVu Sans", 8),
        ).pack(anchor="w", padx=25, pady=12)

        create_button(
            self,
            "SAVE EMPLOYEE",
            self._save,
            COLORS["cyan"],
            COLORS["bg"],
        ).pack(fill="x", padx=25, pady=18)

    def _save(self) -> None:
        try:
            self.employee_service.add_employee(
                self.actor_username,
                self.actor_role,
                self.entries["employee_id"].get(),
                self.entries["name"].get(),
                age=self.entries["age"].get(),
                residence=self.entries["residence"].get(),
                phone=self.entries["phone"].get(),
                birth_place=self.entries["birth_place"].get(),
                birth_date=self.entries["birth_date"].get(),
            )
        except FaceAttendanceError as exc:
            messagebox.showerror("Validation / Save Error", str(exc), parent=self)
            return

        self.destroy()
        self.on_saved()


class EmployeeProfileDialog(tk.Toplevel):
    """Modal window displaying employee details and saved face thumbnails."""

    def __init__(
        self,
        parent: tk.Tk,
        employee: Employee,
        faces: List[Any],
        photo_refs: List[object],
    ) -> None:
        super().__init__(parent)
        self.title(f"Employee profile | {employee.name}")
        self.geometry("850x680")
        self.configure(bg=COLORS["bg"])

        head = tk.Frame(self, bg=COLORS["header"], height=90)
        head.pack(fill="x")
        head.pack_propagate(False)
        tk.Label(
            head,
            text=employee.name,
            bg=COLORS["header"],
            fg=COLORS["text"],
            font=("DejaVu Sans", 18, "bold"),
        ).pack(anchor="w", padx=24, pady=(18, 3))
        tk.Label(
            head,
            text=f"EMPLOYEE ID: {employee.employee_id}",
            bg=COLORS["header"],
            fg=COLORS["cyan"],
            font=("DejaVu Sans", 9, "bold"),
        ).pack(anchor="w", padx=24)

        info = tk.Frame(
            self,
            bg=COLORS["panel"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
        )
        info.pack(fill="x", padx=18, pady=16)

        details = [
            ("Age", employee.age),
            ("Phone", employee.phone),
            ("Residence", employee.residence),
            ("Place of birth", employee.birth_place),
            ("Date of birth", employee.birth_date),
            ("Status", "Active" if employee.active else "Inactive"),
        ]
        for idx, (label, value) in enumerate(details):
            row, col = divmod(idx, 3)
            cell = tk.Frame(info, bg=COLORS["panel"])
            cell.grid(row=row, column=col, sticky="ew", padx=18, pady=12)
            info.grid_columnconfigure(col, weight=1)
            tk.Label(
                cell,
                text=label.upper(),
                bg=COLORS["panel"],
                fg=COLORS["muted"],
                font=("DejaVu Sans", 8, "bold"),
            ).pack(anchor="w")
            tk.Label(
                cell,
                text=value or "Not provided",
                bg=COLORS["panel"],
                fg=COLORS["text"],
                font=("DejaVu Sans", 10),
            ).pack(anchor="w", pady=3)

        tk.Label(
            self,
            text="REGISTERED FACE IMAGES",
            bg=COLORS["bg"],
            fg=COLORS["cyan"],
            font=("DejaVu Sans", 10, "bold"),
        ).pack(anchor="w", padx=22)

        gallery = tk.Frame(self, bg=COLORS["bg"])
        gallery.pack(fill="both", expand=True, padx=18, pady=12)
        render_face_gallery(
            gallery,
            [f.image_path for f in faces],
            photo_refs=photo_refs,
            thumb=(150, 150),
        )

        create_button(self, "CLOSE", self.destroy).pack(pady=(0, 14))


class FaceRegistrationDialog(tk.Toplevel):
    """Non-blocking Tkinter camera dialog for capturing 5 employee face samples."""

    def __init__(
        self,
        parent: tk.Tk,
        face_service: FaceRecognitionService,
        employee: Employee,
        actor_username: str,
        on_complete: Callable[[], None],
    ) -> None:
        super().__init__(parent)
        self.face_service = face_service
        self.employee = employee
        self.actor_username = actor_username
        self.on_complete = on_complete

        self.cfg = face_service.get_effective_settings()
        self.samples: List[Any] = []
        self.saved_paths: List[str] = []
        self._latest_frame: Any = None
        self._frame_queue: queue.Queue[Any] = queue.Queue(maxsize=1)
        self._stop_event = threading.Event()
        self._worker: Optional[threading.Thread] = None
        self._camera = face_service.create_camera()
        self._completed = False

        self.title(f"Face Registration | {employee.name}")
        self.geometry("820x640")
        self.configure(bg=COLORS["bg"])
        self.transient(parent)

        try:
            self._camera.open(camera_index=self.cfg.camera_index)
        except FaceAttendanceError as exc:
            messagebox.showerror("Camera", str(exc), parent=parent)
            self.destroy()
            return

        self._build_ui()
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.bind("<KeyPress-s>", lambda _e: self._capture_sample())
        self.bind("<KeyPress-S>", lambda _e: self._capture_sample())
        self.bind("<KeyPress-q>", lambda _e: self.close())
        self.bind("<KeyPress-Q>", lambda _e: self.close())

        self._worker = threading.Thread(
            target=self._camera_loop,
            name="face-registration-camera",
            daemon=True,
        )
        self._worker.start()
        self._poll_frame()

    def _build_ui(self) -> None:
        header = tk.Frame(self, bg=COLORS["header"], height=56)
        header.pack(fill="x")
        header.pack_propagate(False)
        tk.Label(
            header,
            text=f"Register Face: {self.employee.name} ({self.employee.employee_id})",
            bg=COLORS["header"],
            fg=COLORS["text"],
            font=("DejaVu Sans", 13, "bold"),
        ).pack(side="left", padx=18)

        self.progress_label = tk.Label(
            header,
            text=f"Samples: 0 / {self.cfg.samples_required}",
            bg=COLORS["header"],
            fg=COLORS["green"],
            font=("DejaVu Sans", 11, "bold"),
        )
        self.progress_label.pack(side="right", padx=18)

        self.preview_label = tk.Label(self, bg=COLORS["card"])
        self.preview_label.pack(fill="both", expand=True, padx=16, pady=12)

        self.status_label = tk.Label(
            self,
            text="Press S or click 'Capture Sample' for 5 clear face angles.",
            bg=COLORS["bg"],
            fg=COLORS["cyan"],
            font=("DejaVu Sans", 10),
        )
        self.status_label.pack(pady=(0, 8))

        btn_bar = tk.Frame(self, bg=COLORS["bg"])
        btn_bar.pack(pady=(0, 14))
        create_button(
            btn_bar,
            "Capture Sample (S)",
            self._capture_sample,
            COLORS["cyan"],
            COLORS["bg"],
        ).pack(side="left", padx=8)
        create_button(btn_bar, "Cancel (Q)", self.close, COLORS["red"], "white").pack(
            side="left", padx=8
        )

    def _camera_loop(self) -> None:
        while not self._stop_event.is_set():
            frame = self._camera.read_frame()
            if frame is None:
                if self._stop_event.is_set():
                    break
                time.sleep(0.03)
                continue
            try:
                self._frame_queue.put_nowait(frame)
            except queue.Full:
                try:
                    self._frame_queue.get_nowait()
                except queue.Empty:
                    pass
                try:
                    self._frame_queue.put_nowait(frame)
                except queue.Full:
                    pass

    def _poll_frame(self) -> None:
        if self._stop_event.is_set() or not self.winfo_exists():
            return

        latest = None
        while True:
            try:
                latest = self._frame_queue.get_nowait()
            except queue.Empty:
                break

        if latest is not None and Image is not None and ImageTk is not None:
            self._latest_frame = latest
            rgb = latest[:, :, ::-1]
            img = Image.fromarray(rgb)
            img.thumbnail((780, 470))
            photo = ImageTk.PhotoImage(img)
            self.preview_label.configure(image=photo)
            self.preview_label.image = photo

        self.after(20, self._poll_frame)

    def _capture_sample(self) -> None:
        if self._latest_frame is None:
            self.status_label.configure(text="Waiting for camera frame...", fg=COLORS["yellow"])
            return

        frame = self._latest_frame.copy()
        try:
            encoding = self.face_service.detect_single_face_encoding(frame)
            path = self.face_service.save_face_sample_image(
                self.employee.employee_id,
                len(self.samples) + 1,
                frame,
                faces_dir=self.cfg.faces_dir,
            )
        except FaceAttendanceError as exc:
            self.status_label.configure(text=str(exc), fg=COLORS["red"])
            return

        self.samples.append(encoding)
        self.saved_paths.append(path)
        count = len(self.samples)
        self.progress_label.configure(text=f"Samples: {count} / {self.cfg.samples_required}")
        self.status_label.configure(
            text=f"Captured sample {count}/{self.cfg.samples_required}. Slightly change angle.",
            fg=COLORS["green"],
        )

        if count >= self.cfg.samples_required:
            try:
                self.face_service.complete_face_registration(
                    self.actor_username,
                    self.employee.employee_id,
                    self.samples,
                    self.saved_paths,
                )
            except FaceAttendanceError as exc:
                messagebox.showerror("Save failed", str(exc), parent=self)
                self.close()
                return

            self._completed = True
            self.close()
            messagebox.showinfo(
                "Success",
                "Face template and five face photos saved.",
                parent=self.master,
            )
            self.on_complete()

    def close(self) -> None:
        """Stop camera thread, release camera, and clean up partial samples if incomplete."""
        self._stop_event.set()
        self._camera.release()
        if self._worker is not None and self._worker.is_alive():
            self._worker.join(timeout=1.0)
        if not self._completed and self.saved_paths:
            self.face_service.cleanup_partial_files(self.saved_paths)
            self.saved_paths.clear()
        try:
            if self.winfo_exists():
                self.destroy()
        except tk.TclError:
            pass
