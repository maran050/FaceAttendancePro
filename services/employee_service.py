"""Employee management and search business logic."""

from __future__ import annotations

from typing import List, Optional, Tuple

from core.constants import AuditAction, UserRole
from core.exceptions import NotFoundError, PermissionDeniedError, ValidationError
from core.logger import get_logger
from core.utils import now_iso
from models.employee import Employee, EmployeeFace
from repositories.audit_repository import AuditRepository
from repositories.employee_repository import EmployeeRepository

logger = get_logger("services.employee")


class EmployeeService:
    """Encapsulates employee CRUD, search, activation, and profile retrieval."""

    def __init__(
        self,
        employee_repo: EmployeeRepository,
        audit_repo: AuditRepository,
    ) -> None:
        self.employee_repo = employee_repo
        self.audit_repo = audit_repo

    @staticmethod
    def _require_admin(actor_role: str) -> None:
        if actor_role != UserRole.ADMIN.value:
            raise PermissionDeniedError("This operation requires administrator access.")

    def list_employees(self) -> List[Employee]:
        """Return all employees sorted by name with face counts."""
        return self.employee_repo.get_all()

    def search_employees(self, query: str) -> List[Employee]:
        """Search employees by ID, name, phone, or residence."""
        cleaned = query.strip()
        if not cleaned:
            return self.employee_repo.get_all()
        return self.employee_repo.search(cleaned)

    def get_employee_profile(self, employee_id: str) -> Tuple[Employee, List[EmployeeFace]]:
        """Fetch an employee record and all registered face images."""
        employee = self.employee_repo.get_by_id(employee_id.strip())
        if employee is None:
            raise NotFoundError(f"Employee '{employee_id}' not found.")
        faces = self.employee_repo.get_face_images(employee.employee_id)
        return employee, faces

    def get_active_employee(self, employee_id: str) -> Employee:
        """Fetch an active employee or raise NotFoundError."""
        cleaned_id = employee_id.strip()
        if not cleaned_id:
            raise ValidationError("Employee ID is required.")
        employee = self.employee_repo.get_active_by_id(cleaned_id)
        if employee is None:
            raise NotFoundError("Active employee not found. Add employee first.")
        return employee

    def add_employee(
        self,
        actor_username: str,
        actor_role: str,
        employee_id: str,
        name: str,
        *,
        age: Optional[str] = None,
        residence: Optional[str] = None,
        phone: Optional[str] = None,
        birth_place: Optional[str] = None,
        birth_date: Optional[str] = None,
    ) -> Employee:
        """Validate and create a new employee profile (admin only)."""
        self._require_admin(actor_role)

        cleaned_id = employee_id.strip()
        cleaned_name = name.strip()
        if not cleaned_id or not cleaned_name:
            raise ValidationError("Employee ID and full name are required.")

        employee = Employee(
            employee_id=cleaned_id,
            name=cleaned_name,
            active=True,
            created_at=now_iso(),
            age=age.strip() or None if age else None,
            residence=residence.strip() or None if residence else None,
            phone=phone.strip() or None if phone else None,
            birth_place=birth_place.strip() or None if birth_place else None,
            birth_date=birth_date.strip() or None if birth_date else None,
        )
        self.employee_repo.create(employee)
        self.audit_repo.log(
            actor_username,
            AuditAction.ADD_EMPLOYEE.value,
            f"{cleaned_id} - {cleaned_name}",
        )
        logger.info("Added employee %s (%s).", cleaned_id, cleaned_name)
        return employee

    def deactivate_employee(
        self,
        actor_username: str,
        actor_role: str,
        employee_id: str,
    ) -> None:
        """Deactivate an employee account (admin only)."""
        self._require_admin(actor_role)
        cleaned_id = employee_id.strip()
        updated = self.employee_repo.set_active(cleaned_id, False)
        if not updated:
            raise NotFoundError(f"Employee '{cleaned_id}' not found.")
        self.audit_repo.log(
            actor_username,
            AuditAction.DEACTIVATE_EMPLOYEE.value,
            cleaned_id,
        )
        logger.info("Deactivated employee %s.", cleaned_id)

    def activate_employee(
        self,
        actor_username: str,
        actor_role: str,
        employee_id: str,
    ) -> None:
        """Re-activate a previously deactivated employee (admin only)."""
        self._require_admin(actor_role)
        cleaned_id = employee_id.strip()
        updated = self.employee_repo.set_active(cleaned_id, True)
        if not updated:
            raise NotFoundError(f"Employee '{cleaned_id}' not found.")
        self.audit_repo.log(
            actor_username,
            AuditAction.ACTIVATE_EMPLOYEE.value,
            cleaned_id,
        )
        logger.info("Activated employee %s.", cleaned_id)
