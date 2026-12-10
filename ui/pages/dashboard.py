"""Dashboard overview page."""

from __future__ import annotations

import tkinter as tk

from services.attendance_service import AttendanceService
from ui.components.widgets import DonutChart, StatCard, create_heading
from ui.styles.theme import COLORS


class DashboardPage(tk.Frame):
    """Displays daily attendance KPIs, recent activity, and donut breakdown."""

    def __init__(
        self,
        parent: tk.Misc,
        attendance_service: AttendanceService,
    ) -> None:
        super().__init__(parent, bg=COLORS["bg"])
        self.attendance_service = attendance_service
        self._render()

    def _render(self) -> None:
        create_heading(self, "Dashboard", "Attendance overview and latest employee activity")
        summary = self.attendance_service.get_dashboard_summary()

        cards = tk.Frame(self, bg=COLORS["bg"])
        cards.pack(fill="x", pady=(0, 22))
        metrics = [
            ("Present Today", summary.present_today, COLORS["green"]),
            ("Late Today", summary.late_today, COLORS["yellow"]),
            ("Absent", summary.absent_today, COLORS["red"]),
            ("Total Employees", summary.total_employees, COLORS["blue"]),
        ]
        for idx, (title, value, accent) in enumerate(metrics):
            cards.grid_columnconfigure(idx, weight=1)
            StatCard(cards, title, value, accent).grid(
                row=0,
                column=idx,
                sticky="nsew",
                padx=(0 if idx == 0 else 12, 0),
            )

        lower = tk.Frame(self, bg=COLORS["bg"])
        lower.pack(fill="both", expand=True)

        activity = tk.Frame(
            lower,
            bg=COLORS["card"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
        )
        activity.pack(side="left", fill="both", expand=True, padx=(0, 12))
        tk.Label(
            activity,
            text="Recent Activity",
            bg=COLORS["card"],
            fg=COLORS["text"],
            font=("DejaVu Sans", 13, "bold"),
        ).pack(anchor="w", padx=20, pady=18)

        if not summary.recent_activity:
            tk.Label(
                activity,
                text="No attendance activity recorded yet.",
                bg=COLORS["card"],
                fg=COLORS["muted"],
            ).pack(anchor="w", padx=22, pady=12)
        else:
            for record in summary.recent_activity:
                line = tk.Frame(activity, bg=COLORS["card"])
                line.pack(fill="x", padx=18, pady=7)
                tk.Label(
                    line,
                    text="●",
                    bg=COLORS["card"],
                    fg=COLORS["cyan"],
                    font=("Arial", 16),
                ).pack(side="left", padx=(0, 12))
                display_name = record.employee_name or record.employee_id
                tk.Label(
                    line,
                    text=(
                        f"{display_name}  ({record.employee_id})\n"
                        f"{record.attendance_date}  •  {record.check_in or '--'}  •  {record.status}"
                    ),
                    bg=COLORS["card"],
                    fg=COLORS["text"],
                    justify="left",
                    font=("DejaVu Sans", 9),
                ).pack(side="left")

        stats = tk.Frame(
            lower,
            bg=COLORS["card"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
            width=330,
        )
        stats.pack(side="left", fill="both")
        stats.pack_propagate(False)
        tk.Label(
            stats,
            text="Attendance Snapshot",
            bg=COLORS["card"],
            fg=COLORS["text"],
            font=("DejaVu Sans", 13, "bold"),
        ).pack(anchor="w", padx=20, pady=18)

        DonutChart(
            stats,
            present=summary.present_today,
            late=summary.late_today,
            absent=summary.absent_today,
        ).pack(pady=4)

        for label, val, color in (
            ("Present", summary.present_today, COLORS["cyan"]),
            ("Late", summary.late_today, COLORS["yellow"]),
            ("Absent", summary.absent_today, COLORS["red"]),
        ):
            row = tk.Frame(stats, bg=COLORS["card"])
            row.pack(fill="x", padx=35, pady=5)
            tk.Label(row, text="●", fg=color, bg=COLORS["card"]).pack(side="left")
            tk.Label(row, text=label, fg=COLORS["muted"], bg=COLORS["card"]).pack(side="left", padx=8)
            tk.Label(
                row,
                text=str(val),
                fg=COLORS["text"],
                bg=COLORS["card"],
                font=("DejaVu Sans", 9, "bold"),
            ).pack(side="right")
