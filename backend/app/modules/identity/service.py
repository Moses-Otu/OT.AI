"""Finds the canonical row behind a customer's staff number or code."""

import uuid
from collections import defaultdict
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.canonical.models import EmployeeAssignment, EmployeeIdentifier
from app.modules.identity.models import ReferenceCode


class IdentityLookup:
    """Holds one source system's identifiers in memory, so a load does not query once per row."""

    def __init__(self, session: Session, source_system_id: uuid.UUID) -> None:
        self._employees = defaultdict(list)
        for known in session.scalars(
            select(EmployeeIdentifier).where(EmployeeIdentifier.source_system_id == source_system_id)
        ):
            self._employees[known.identifier_value].append(known)
        self._assignments = defaultdict(list)
        for employee_id, valid in session.execute(
            select(EmployeeAssignment.employee_id, EmployeeAssignment.valid_during)
        ):
            self._assignments[employee_id].append(valid)
        self._codes = {
            (code.code_type, code.code_scope, code.source_code): getattr(code, f"{code.code_type}_id")
            for code in session.scalars(
                select(ReferenceCode).where(ReferenceCode.source_system_id == source_system_id)
            )
        }

    def identifier(self, value: str, on: date) -> EmployeeIdentifier | None:
        """The identifier record in force on a date. A reissued number has one record per person."""
        return next((known for known in self._employees.get(value, ()) if on in known.valid_during), None)

    def employee(self, value: str, on: date) -> uuid.UUID | None:
        known = self.identifier(value, on)
        return known.employee_id if known else None

    def is_assigned(self, employee_id: uuid.UUID, on: date) -> bool:
        return any(on in valid for valid in self._assignments[employee_id])

    def code(self, code_type: str, value: str, scope: str = "") -> uuid.UUID | None:
        return self._codes.get((code_type, scope, value))


def save_code(
    session: Session,
    tenant_id: uuid.UUID,
    source_system_id: uuid.UUID,
    code_type: str,
    source_code: str,
    target_id: uuid.UUID,
    scope: str = "",
    confirmed_by: uuid.UUID | None = None,
) -> None:
    session.add(
        ReferenceCode(
            tenant_id=tenant_id,
            source_system_id=source_system_id,
            code_type=code_type,
            code_scope=scope,
            source_code=source_code,
            confirmed_by=confirmed_by,
            **{f"{code_type}_id": target_id},
        )
    )
