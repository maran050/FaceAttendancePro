"""Attendance and dashboard summary domain models."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional


@dataclass(slots=True)
class AttendanceRecord:
    """Represents an attendance record for an employee on a specific date."""

    employee_id: str
    attendance_date: str
    check_in: Optional[str] = None
    check_out: Optional[str] = None
    status: str = "Present"
    id: Optional[int] = None
    employee_name: Optional[str] = None


@dataclass(slots=True)
class AttendanceActionResult:
    """Outcome of a check-in or check-out attempt."""

    recorded: bool
    employee_id: str
    mode: str
    message: str
    status: Optional[str] = None
    timestamp: Optional[str] = None


@dataclass(slots=True)
class DashboardSummary:
    """Aggregated attendance metrics displayed on the dashboard."""

    present_today: int
    late_today: int
    absent_today: int
    total_employees: int
    recent_activity: List[AttendanceRecord] = field(default_factory=list)
