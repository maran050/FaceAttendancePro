"""Attendance recording, dashboard metrics, and Excel report export service."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import List, Optional

from core.constants import AttendanceMode, AttendanceStatus, AuditAction
from core.exceptions import DependencyError, ValidationError
from core.logger import get_logger
from core.utils import today_iso, validate_date_format, validate_month_format
from models.attendance import AttendanceActionResult, AttendanceRecord, DashboardSummary
from repositories.attendance_repository import AttendanceRepository
from repositories.audit_repository import AuditRepository
from repositories.employee_repository import EmployeeRepository
from services.settings_service import SettingsService

logger = get_logger("services.attendance")


class AttendanceService:
    """Manages attendance check-in/check-out, dashboard KPIs, and reporting."""

    def __init__(
        self,
        attendance_repo: AttendanceRepository,
        employee_repo: EmployeeRepository,
        audit_repo: AuditRepository,
        settings_service: SettingsService,
    ) -> None:
        self.attendance_repo = attendance_repo
        self.employee_repo = employee_repo
        self.audit_repo = audit_repo
        self.settings_service = settings_service

    def get_dashboard_summary(self, target_date: Optional[str] = None) -> DashboardSummary:
        """Compute dashboard metrics and recent activity for the specified date."""
        day = target_date or today_iso()
        total = self.employee_repo.count_active()
        present = self.attendance_repo.count_present_on_date(day)
        late = self.attendance_repo.count_late_on_date(day)
        absent = max(total - present, 0)
        recent = self.attendance_repo.get_recent_activity(limit=8)
        return DashboardSummary(
            present_today=present,
            late_today=late,
            absent_today=absent,
            total_employees=total,
            recent_activity=recent,
        )

    def record_attendance(
        self,
        actor_username: str,
        employee_id: str,
        mode: str,
        now: Optional[datetime] = None,
    ) -> AttendanceActionResult:
        """Record an employee check-in or check-out with late-threshold rules."""
        normalized_mode = mode.strip().upper()
        if normalized_mode not in (AttendanceMode.CHECK_IN.value, AttendanceMode.CHECK_OUT.value):
            raise ValidationError("Attendance mode must be 'IN' or 'OUT'.")

        current_dt = now or datetime.now()
        day = current_dt.date().isoformat()
        clock = current_dt.strftime("%H:%M:%S")
        existing = self.attendance_repo.get_by_employee_and_date(employee_id, day)

        if normalized_mode == AttendanceMode.CHECK_IN.value:
            if existing is not None:
                msg = f"{employee_id}: already checked in today."
                logger.info(msg)
                return AttendanceActionResult(
                    recorded=False,
                    employee_id=employee_id,
                    mode=normalized_mode,
                    message=msg,
                    status=existing.status,
                    timestamp=existing.check_in,
                )

            cfg = self.settings_service.get_effective_settings()
            start_time = datetime.strptime(cfg.late_after, "%H:%M").time()
            grace_limit = (
                datetime.combine(current_dt.date(), start_time)
                + timedelta(minutes=cfg.grace_minutes)
            ).time()
            status = (
                AttendanceStatus.LATE.value
                if current_dt.time() > grace_limit
                else AttendanceStatus.PRESENT.value
            )
            self.attendance_repo.record_check_in(employee_id, day, clock, status)
            self.audit_repo.log(
                actor_username,
                AuditAction.CHECK_IN.value,
                f"{employee_id} at {clock}; {status}",
            )
            msg = f"CHECK-IN {employee_id} at {clock} ({status})"
            logger.info(msg)
            return AttendanceActionResult(
                recorded=True,
                employee_id=employee_id,
                mode=normalized_mode,
                message=msg,
                status=status,
                timestamp=clock,
            )

        # Check-out flow.
        if existing is None or not existing.check_in:
            msg = f"{employee_id}: check-in required before check-out."
            logger.info(msg)
            return AttendanceActionResult(
                recorded=False,
                employee_id=employee_id,
                mode=normalized_mode,
                message=msg,
            )

        if existing.check_out:
            msg = f"{employee_id}: already checked out."
            logger.info(msg)
            return AttendanceActionResult(
                recorded=False,
                employee_id=employee_id,
                mode=normalized_mode,
                message=msg,
                status=existing.status,
                timestamp=existing.check_out,
            )

        self.attendance_repo.record_check_out(employee_id, day, clock)
        self.audit_repo.log(
            actor_username,
            AuditAction.CHECK_OUT.value,
            f"{employee_id} at {clock}",
        )
        msg = f"CHECK-OUT {employee_id} at {clock}"
        logger.info(msg)
        return AttendanceActionResult(
            recorded=True,
            employee_id=employee_id,
            mode=normalized_mode,
            message=msg,
            status=existing.status,
            timestamp=clock,
        )

    def get_daily_report(self, date_str: str) -> List[AttendanceRecord]:
        """Validate YYYY-MM-DD and return daily attendance records."""
        validated = validate_date_format(date_str)
        return self.attendance_repo.get_daily_report(validated)

    def get_monthly_report(self, month_str: str) -> List[AttendanceRecord]:
        """Validate YYYY-MM and return monthly attendance records."""
        validated = validate_month_format(month_str)
        return self.attendance_repo.get_monthly_report(validated)

    def export_report_to_excel(
        self,
        actor_username: str,
        records: List[AttendanceRecord],
        output_path: str,
    ) -> str:
        """Export attendance report rows to an .xlsx workbook and record an audit log."""
        if not records:
            raise ValidationError("No attendance data to export.")

        try:
            from openpyxl import Workbook
        except ImportError as exc:
            raise DependencyError("openpyxl is required to export Excel files.") from exc

        wb = Workbook()
        ws = wb.active
        ws.title = "Attendance"
        ws.append(["Employee ID", "Name", "Date", "Check-in", "Check-out", "Status"])
        for record in records:
            ws.append(
                [
                    record.employee_id,
                    record.employee_name or "",
                    record.attendance_date,
                    record.check_in or "",
                    record.check_out or "",
                    record.status,
                ]
            )
        for col in ws.columns:
            ws.column_dimensions[col[0].column_letter].width = 20

        wb.save(output_path)
        self.audit_repo.log(actor_username, AuditAction.EXPORT_REPORT.value, output_path)
        logger.info("Exported attendance report (%d rows) to %s", len(records), output_path)
        return output_path
