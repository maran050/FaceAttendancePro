"""Repository for employee and employee_faces persistence."""

from __future__ import annotations

import sqlite3
from typing import List, Optional, Sequence

from core.exceptions import DatabaseError, DuplicateRecordError
from core.utils import decode_face_vector
from models.employee import Employee, EmployeeFace
from repositories.base_repository import BaseRepository


class EmployeeRepository(BaseRepository):
    """Handles all SQL operations for employees and their registered face images."""

    @staticmethod
    def _row_to_employee(row: sqlite3.Row, face_count: int = 0) -> Employee:
        """Map a SQLite row into an Employee domain model."""
        return Employee(
            employee_id=row["employee_id"],
            name=row["name"],
            encoding=decode_face_vector(row["encoding"]),
            active=bool(row["active"]),
            created_at=row["created_at"],
            age=row["age"],
            residence=row["residence"],
            phone=row["phone"],
            birth_place=row["birth_place"],
            birth_date=row["birth_date"],
            face_count=face_count,
        )

    def get_all(self) -> List[Employee]:
        """Return all employees ordered by name, including registered face counts."""
        try:
            with self.db.connection() as conn:
                rows = conn.execute(
                    """
                    SELECT e.*, COUNT(ef.id) AS face_count
                    FROM employees e
                    LEFT JOIN employee_faces ef ON ef.employee_id = e.employee_id
                    GROUP BY e.employee_id
                    ORDER BY e.name
                    """
                ).fetchall()
            return [self._row_to_employee(r, face_count=int(r["face_count"])) for r in rows]
        except sqlite3.Error as exc:
            raise DatabaseError(f"Failed to fetch employees: {exc}") from exc

    def search(self, query: str) -> List[Employee]:
        """Search employees by ID, name, phone, or residence."""
        pattern = f"%{query.strip()}%"
        try:
            with self.db.connection() as conn:
                rows = conn.execute(
                    """
                    SELECT e.*, COUNT(ef.id) AS face_count
                    FROM employees e
                    LEFT JOIN employee_faces ef ON ef.employee_id = e.employee_id
                    WHERE e.employee_id LIKE ?
                       OR e.name LIKE ?
                       OR COALESCE(e.phone, '') LIKE ?
                       OR COALESCE(e.residence, '') LIKE ?
                    GROUP BY e.employee_id
                    ORDER BY e.name
                    """,
                    (pattern, pattern, pattern, pattern),
                ).fetchall()
            return [self._row_to_employee(r, face_count=int(r["face_count"])) for r in rows]
        except sqlite3.Error as exc:
            raise DatabaseError(f"Failed to search employees: {exc}") from exc

    def get_by_id(self, employee_id: str) -> Optional[Employee]:
        """Return an employee by ID, or None if not found."""
        try:
            with self.db.connection() as conn:
                row = conn.execute(
                    "SELECT * FROM employees WHERE employee_id = ?",
                    (employee_id,),
                ).fetchone()
                if row is None:
                    return None
                count_row = conn.execute(
                    "SELECT COUNT(*) AS n FROM employee_faces WHERE employee_id = ?",
                    (employee_id,),
                ).fetchone()
            return self._row_to_employee(row, face_count=int(count_row["n"]) if count_row else 0)
        except sqlite3.Error as exc:
            raise DatabaseError(f"Failed to fetch employee '{employee_id}': {exc}") from exc

    def get_active_by_id(self, employee_id: str) -> Optional[Employee]:
        """Return an active employee by ID, or None if missing or inactive."""
        try:
            with self.db.connection() as conn:
                row = conn.execute(
                    "SELECT * FROM employees WHERE employee_id = ? AND active = 1",
                    (employee_id,),
                ).fetchone()
            return self._row_to_employee(row) if row is not None else None
        except sqlite3.Error as exc:
            raise DatabaseError(f"Failed to fetch active employee '{employee_id}': {exc}") from exc

    def get_active_with_encodings(self) -> List[Employee]:
        """Return all active employees that have a valid 128-d face encoding."""
        try:
            with self.db.connection() as conn:
                rows = conn.execute(
                    """
                    SELECT employee_id, name, encoding, active, created_at,
                           age, residence, phone, birth_place, birth_date
                    FROM employees
                    WHERE active = 1
                      AND encoding IS NOT NULL
                    ORDER BY name
                    """
                ).fetchall()
            employees: List[Employee] = []
            for row in rows:
                emp = self._row_to_employee(row)
                if emp.encoding is not None:
                    employees.append(emp)
            return employees
        except sqlite3.Error as exc:
            raise DatabaseError(f"Failed to load employee face templates: {exc}") from exc

    def count_active(self) -> int:
        """Return the number of active employees."""
        try:
            with self.db.connection() as conn:
                row = conn.execute(
                    "SELECT COUNT(*) AS n FROM employees WHERE active = 1"
                ).fetchone()
            return int(row["n"]) if row is not None else 0
        except sqlite3.Error as exc:
            raise DatabaseError(f"Failed to count active employees: {exc}") from exc

    def create(self, employee: Employee) -> None:
        """Insert a new employee record."""
        try:
            with self.db.transaction() as conn:
                conn.execute(
                    """
                    INSERT INTO employees (
                        employee_id, name, created_at,
                        age, residence, phone, birth_place, birth_date
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        employee.employee_id,
                        employee.name,
                        employee.created_at,
                        employee.age,
                        employee.residence,
                        employee.phone,
                        employee.birth_place,
                        employee.birth_date,
                    ),
                )
        except sqlite3.IntegrityError as exc:
            raise DuplicateRecordError(
                f"Employee ID '{employee.employee_id}' already exists."
            ) from exc
        except sqlite3.Error as exc:
            raise DatabaseError(f"Failed to create employee: {exc}") from exc

    def set_active(self, employee_id: str, active: bool) -> bool:
        """Activate or deactivate an employee; returns True if a row was updated."""
        try:
            with self.db.transaction() as conn:
                cur = conn.execute(
                    "UPDATE employees SET active = ? WHERE employee_id = ?",
                    (1 if active else 0, employee_id),
                )
                return cur.rowcount > 0
        except sqlite3.Error as exc:
            raise DatabaseError(f"Failed to update employee status: {exc}") from exc

    def update_face_data(
        self,
        employee_id: str,
        encoding_blob: bytes,
        image_paths: Sequence[str],
        created_at: str,
    ) -> None:
        """Atomically update employee encoding and insert registered face image paths."""
        try:
            with self.db.transaction() as conn:
                cur = conn.execute(
                    "UPDATE employees SET encoding = ? WHERE employee_id = ?",
                    (encoding_blob, employee_id),
                )
                if cur.rowcount == 0:
                    raise DatabaseError(f"Employee '{employee_id}' not found during face update.")
                conn.executemany(
                    """
                    INSERT INTO employee_faces (employee_id, image_path, created_at)
                    VALUES (?, ?, ?)
                    """,
                    [(employee_id, path, created_at) for path in image_paths],
                )
        except sqlite3.Error as exc:
            raise DatabaseError(f"Failed to save face registration data: {exc}") from exc

    def get_face_images(self, employee_id: str) -> List[EmployeeFace]:
        """Return saved face image metadata ordered by insertion ID."""
        try:
            with self.db.connection() as conn:
                rows = conn.execute(
                    """
                    SELECT id, employee_id, image_path, created_at
                    FROM employee_faces
                    WHERE employee_id = ?
                    ORDER BY id
                    """,
                    (employee_id,),
                ).fetchall()
            return [
                EmployeeFace(
                    id=int(r["id"]),
                    employee_id=r["employee_id"],
                    image_path=r["image_path"],
                    created_at=r["created_at"],
                )
                for r in rows
            ]
        except sqlite3.Error as exc:
            raise DatabaseError(f"Failed to load employee face images: {exc}") from exc
