"""Attendance recording, late calculation, reporting, and Excel export tests."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import openpyxl
import pytest

from core.constants import UserRole
from core.exceptions import ValidationError


def test_check_in_present_late_and_check_out(services: dict) -> None:
    emp_svc = services["employee"]
    att_svc = services["attendance"]

    emp_svc.add_employee("admin", UserRole.ADMIN.value, "E1", "On Time")
    emp_svc.add_employee("admin", UserRole.ADMIN.value, "E2", "Late Person")

    # 09:05 is within 09:00 + 10 min grace -> Present
    r1 = att_svc.record_attendance("admin", "E1", "IN", now=datetime(2026, 12, 10, 9, 5, 0))
    assert r1.recorded is True
    assert r1.status == "Present"

    # Duplicate check-in on same day is ignored cleanly
    dup = att_svc.record_attendance("admin", "E1", "IN", now=datetime(2026, 12, 10, 9, 6, 0))
    assert dup.recorded is False

    # 09:15 exceeds 09:00 + 10 min grace -> Late
    r2 = att_svc.record_attendance("admin", "E2", "IN", now=datetime(2026, 12, 10, 9, 15, 0))
    assert r2.recorded is True
    assert r2.status == "Late"

    # Check-out works after check-in
    co1 = att_svc.record_attendance("admin", "E1", "OUT", now=datetime(2026, 12, 10, 17, 0, 0))
    assert co1.recorded is True

    # Duplicate check-out is ignored
    co1_dup = att_svc.record_attendance("admin", "E1", "OUT", now=datetime(2026, 12, 10, 17, 5, 0))
    assert co1_dup.recorded is False

    summary = att_svc.get_dashboard_summary(target_date="2026-12-10")
    assert summary.total_employees == 2
    assert summary.present_today == 2
    assert summary.late_today == 1
    assert summary.absent_today == 0


def test_check_out_without_check_in_is_rejected(services: dict) -> None:
    services["employee"].add_employee("admin", UserRole.ADMIN.value, "E3", "No Checkin")
    res = services["attendance"].record_attendance(
        "admin",
        "E3",
        "OUT",
        now=datetime(2026, 12, 10, 17, 0, 0),
    )
    assert res.recorded is False
    assert "required" in res.message.lower()


def test_daily_monthly_reports_and_excel_export(services: dict, tmp_path: Path) -> None:
    services["employee"].add_employee("admin", UserRole.ADMIN.value, "E10", "Report User")
    services["attendance"].record_attendance(
        "admin",
        "E10",
        "IN",
        now=datetime(2026, 12, 10, 8, 55, 0),
    )

    daily = services["attendance"].get_daily_report("2026-12-10")
    assert len(daily) == 1
    assert daily[0].employee_name == "Report User"

    monthly = services["attendance"].get_monthly_report("2026-12")
    assert len(monthly) == 1

    with pytest.raises(ValidationError):
        services["attendance"].get_daily_report("2026/12/10")

    out_file = tmp_path / "report.xlsx"
    services["attendance"].export_report_to_excel("admin", monthly, str(out_file))
    assert out_file.is_file()

    wb = openpyxl.load_workbook(out_file)
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    assert rows[0] == ("Employee ID", "Name", "Date", "Check-in", "Check-out", "Status")
    assert rows[1][0] == "E10"
    assert rows[1][1] == "Report User"
