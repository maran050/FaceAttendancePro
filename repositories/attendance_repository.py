"""Repository for attendance persistence and reporting queries."""

from __future__ import annotations

import sqlite3
from typing import List, Optional

from core.exceptions import DatabaseError
from models.attendance import AttendanceRecord
from repositories.base_repository import BaseRepository


class AttendanceRepository(BaseRepository):
    """Handles all SQL operations for employee attendance and reporting."""

    @staticmethod
    def _row_to_record(row: sqlite3.Row) -> AttendanceRecord:
        """Map a SQLite row into an AttendanceRecord domain model."""
        keys = row.keys()
        return AttendanceRecord(
            id=int(row["id"]) if "id" in keys and row["id"] is not None else None,
            employee_id=row["employee_id"],
            attendance_date=row["attendance_date"],
            check_in=row["check_in"],
            check_out=row["check_out"],
            status=row["status"],
            employee_name=row["name"] if "name" in keys else None,
        )

    def get_by_employee_and_date(
        self,
        employee_id: str,
        attendance_date: str,
    ) -> Optional[AttendanceRecord]:
        """Return an attendance record for a given employee and date."""
        try:
            with self.db.connection() as conn:
                row = conn.execute(
                    """
                    SELECT id, employee_id, attendance_date, check_in, check_out, status
                    FROM attendance
                    WHERE employee_id = ? AND attendance_date = ?
                    """,
                    (employee_id, attendance_date),
                ).fetchone()
            return self._row_to_record(row) if row is not None else None
        except sqlite3.Error as exc:
            raise DatabaseError(f"Failed to query attendance record: {exc}") from exc

    def record_check_in(
        self,
        employee_id: str,
        attendance_date: str,
        check_in: str,
        status: str,
    ) -> None:
        """Insert a new check-in record inside a transaction."""
        try:
            with self.db.transaction() as conn:
                conn.execute(
                    """
                    INSERT INTO attendance (employee_id, attendance_date, check_in, status)
                    VALUES (?, ?, ?, ?)
                    """,
                    (employee_id, attendance_date, check_in, status),
                )
        except sqlite3.Error as exc:
            raise DatabaseError(f"Failed to record check-in: {exc}") from exc

    def record_check_out(
        self,
        employee_id: str,
        attendance_date: str,
        check_out: str,
    ) -> bool:
        """Update check-out timestamp for an existing check-in record."""
        try:
            with self.db.transaction() as conn:
                cur = conn.execute(
                    """
                    UPDATE attendance
                    SET check_out = ?
                    WHERE employee_id = ? AND attendance_date = ?
                    """,
                    (check_out, employee_id, attendance_date),
                )
                return cur.rowcount > 0
        except sqlite3.Error as exc:
            raise DatabaseError(f"Failed to record check-out: {exc}") from exc

    def count_present_on_date(self, attendance_date: str) -> int:
        """Count employees who checked in on the specified date."""
        try:
            with self.db.connection() as conn:
                row = conn.execute(
                    """
                    SELECT COUNT(*) AS n
                    FROM attendance
                    WHERE attendance_date = ? AND check_in IS NOT NULL
                    """,
                    (attendance_date,),
                ).fetchone()
            return int(row["n"]) if row is not None else 0
        except sqlite3.Error as exc:
            raise DatabaseError(f"Failed to count present employees: {exc}") from exc

    def count_late_on_date(self, attendance_date: str) -> int:
        """Count employees marked Late on the specified date."""
        try:
            with self.db.connection() as conn:
                row = conn.execute(
                    """
                    SELECT COUNT(*) AS n
                    FROM attendance
                    WHERE attendance_date = ? AND status = 'Late'
                    """,
                    (attendance_date,),
                ).fetchone()
            return int(row["n"]) if row is not None else 0
        except sqlite3.Error as exc:
            raise DatabaseError(f"Failed to count late employees: {exc}") from exc

    def get_recent_activity(self, limit: int = 8) -> List[AttendanceRecord]:
        """Return recent attendance activity joined with employee names."""
        try:
            with self.db.connection() as conn:
                rows = conn.execute(
                    """
                    SELECT a.id, a.employee_id, e.name, a.attendance_date,
                           a.check_in, a.check_out, a.status
                    FROM attendance a
                    JOIN employees e USING(employee_id)
                    ORDER BY a.id DESC
                    LIMIT ?
                    """,
                    (limit,),
                ).fetchall()
            return [self._row_to_record(r) for r in rows]
        except sqlite3.Error as exc:
            raise DatabaseError(f"Failed to load recent activity: {exc}") from exc

    def get_daily_report(self, attendance_date: str) -> List[AttendanceRecord]:
        """Return attendance records for a specific YYYY-MM-DD date."""
        try:
            with self.db.connection() as conn:
                rows = conn.execute(
                    """
                    SELECT a.id, a.employee_id, e.name, a.attendance_date,
                           a.check_in, a.check_out, a.status
                    FROM attendance a
                    JOIN employees e USING(employee_id)
                    WHERE a.attendance_date = ?
                    ORDER BY e.name
                    """,
                    (attendance_date,),
                ).fetchall()
            return [self._row_to_record(r) for r in rows]
        except sqlite3.Error as exc:
            raise DatabaseError(f"Failed to fetch daily report: {exc}") from exc

    def get_monthly_report(self, year_month: str) -> List[AttendanceRecord]:
        """Return attendance records for a specific YYYY-MM month."""
        try:
            with self.db.connection() as conn:
                rows = conn.execute(
                    """
                    SELECT a.id, a.employee_id, e.name, a.attendance_date,
                           a.check_in, a.check_out, a.status
                    FROM attendance a
                    JOIN employees e USING(employee_id)
                    WHERE substr(a.attendance_date, 1, 7) = ?
                    ORDER BY a.attendance_date, e.name
                    """,
                    (year_month,),
                ).fetchall()
            return [self._row_to_record(r) for r in rows]
        except sqlite3.Error as exc:
            raise DatabaseError(f"Failed to fetch monthly report: {exc}") from exc
