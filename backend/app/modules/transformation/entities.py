"""Loads facilities, departments, employees and staff number crosswalks.

These rows are matched to what is already known and updated, so canonical IDs never change.
"""

from collections import defaultdict
from datetime import date, timedelta

from sqlalchemy import delete, select, update
from sqlalchemy.dialects.postgresql import Range, insert

from app.modules.canonical.models import (
    Department,
    DepartmentFacility,
    Employee,
    EmployeeAssignment,
    EmployeeIdentifier,
    EmployeePrivate,
    Facility,
)
from app.modules.datasets.models import SourceSystem
from app.modules.identity.service import save_code
from app.modules.transformation.context import LoadContext
from app.modules.transformation.conversions import Row


def require(ctx: LoadContext, row: Row, *targets: str) -> bool:
    """Adds an error for each missing required value. Returns whether the row can be loaded."""
    unreadable = {source for code, source in row.errors if code == "unreadable_value"}
    for target in targets:
        source = ctx.source_of(target)
        if row.values.get(target) is None and source not in unreadable:
            row.errors.append(("missing_value", source))
    return not row.errors


def _table_values(row: Row, table: str) -> dict:
    prefix = f"{table}."
    return {k.removeprefix(prefix): v for k, v in row.values.items() if k.startswith(prefix)}


def load_facilities(ctx: LoadContext, rows: list[Row]) -> None:
    for row in rows:
        if not require(ctx, row, "reference_code.source_code", "facility.name", "facility.timezone"):
            continue
        code, values = row.values["reference_code.source_code"], _table_values(row, "facility")
        if known := ctx.lookup.code("facility", code):
            facility = ctx.session.get_one(Facility, known)
            for name, value in values.items():
                setattr(facility, name, value)
            continue
        facility = Facility(tenant_id=ctx.tenant_id, **values)
        ctx.session.add(facility)
        ctx.session.flush()
        save_code(
            ctx.session, ctx.tenant_id, ctx.dataset.source_system_id, "facility", code, facility.facility_id
        )


def load_departments(ctx: LoadContext, rows: list[Row]) -> None:
    """A department listed at three sites is one department with three department_facility rows."""
    departments: dict[str, Department] = {}
    parents: dict[str, str | None] = {}
    for row in rows:
        ctx.resolve_codes(row)
        if not require(ctx, row, "reference_code.source_code", "department.name"):
            continue
        code, name = row.values["reference_code.source_code"], row.values["department.name"]
        if code not in departments:
            if known := ctx.lookup.code("department", code):
                departments[code] = ctx.session.get_one(Department, known)
                departments[code].name = name
            else:
                departments[code] = Department(tenant_id=ctx.tenant_id, name=name)
                ctx.session.add(departments[code])
                ctx.session.flush()
                save_code(
                    ctx.session,
                    ctx.tenant_id,
                    ctx.dataset.source_system_id,
                    "department",
                    code,
                    departments[code].department_id,
                )
        parents[code] = row.values.get("department.parent_department_id")
        if facility_id := row.values.get("department_facility.facility_id"):
            ctx.session.execute(
                insert(DepartmentFacility)
                .values(
                    tenant_id=ctx.tenant_id,
                    department_id=departments[code].department_id,
                    facility_id=facility_id,
                )
                .on_conflict_do_nothing()
            )
    # Parents are linked last, because a file may list a child before its parent.
    for code, parent_code in parents.items():
        parent = departments.get(parent_code) if parent_code else None
        if parent_code and parent is None:
            known = ctx.lookup.code("department", parent_code)
            parent = ctx.session.get(Department, known) if known else None
            if parent is None:
                for row in rows:
                    if row.values.get("reference_code.source_code") == code:
                        row.warnings.append(
                            ("unknown_parent_department", ctx.source_of("department.parent_department_id"))
                        )
        departments[code].parent_department_id = parent.department_id if parent else None


def load_employees(ctx: LoadContext, rows: list[Row]) -> None:
    """One file row is one role from a date.

    The same staff number with a different joining date is a different person.
    """
    people: dict[tuple[str, date], list[Row]] = defaultdict(list)
    for row in rows:
        ctx.resolve_codes(row)
        if require(
            ctx,
            row,
            "employee_identifier.identifier_value",
            "employee.hire_date",
            "employee_assignment.valid_during",
        ):
            key = (row.values["employee_identifier.identifier_value"], row.values["employee.hire_date"])
            people[key].append(row)

    for (number, hired), roles in sorted(people.items()):
        roles.sort(key=lambda r: r.values["employee_assignment.valid_during"])
        starts = [r.values["employee_assignment.valid_during"] for r in roles]
        if len(set(starts)) < len(starts):
            for row in roles:
                row.errors.append(("conflicting_record", ctx.source_of("employee_assignment.valid_during")))
            continue
        left = roles[-1].values.get("employee.termination_date")
        end = left + timedelta(days=1) if left else None
        if end and end <= starts[-1]:
            for row in roles:
                row.errors.append(("left_before_start", ctx.source_of("employee.termination_date")))
            continue

        held = Range(hired, end)
        same_number = ctx.session.scalars(
            select(EmployeeIdentifier).where(
                EmployeeIdentifier.source_system_id == ctx.dataset.source_system_id,
                EmployeeIdentifier.identifier_value == number,
            )
        ).all()
        known = next((i for i in same_number if i.valid_during.lower == hired), None)
        if any(i is not known and i.valid_during.overlaps(held) for i in same_number):
            # A corrected joining date and a reissued number look the same, so a person has to say which.
            for row in roles:
                row.errors.append(
                    ("identifier_already_in_use", ctx.source_of("employee_identifier.identifier_value"))
                )
            continue
        if known:
            employee = ctx.session.get_one(Employee, known.employee_id)
            private = ctx.session.get_one(EmployeePrivate, known.employee_id)
            # Numbers copied from this one by a crosswalk start and end with it.
            ctx.session.execute(
                update(EmployeeIdentifier)
                .where(
                    EmployeeIdentifier.employee_id == employee.employee_id,
                    EmployeeIdentifier.match_method == "crosswalk",
                    EmployeeIdentifier.valid_during == known.valid_during,
                )
                .values(valid_during=held)
            )
            known.valid_during = held
        else:
            employee = Employee(tenant_id=ctx.tenant_id)
            ctx.session.add(employee)
            ctx.session.flush()
            private = EmployeePrivate(tenant_id=ctx.tenant_id, employee_id=employee.employee_id)
            ctx.session.add(private)
            ctx.session.add(
                EmployeeIdentifier(
                    tenant_id=ctx.tenant_id,
                    employee_id=employee.employee_id,
                    source_system_id=ctx.dataset.source_system_id,
                    identifier_value=number,
                    valid_during=held,
                    match_method="same_system",
                )
            )
        employee.hire_date, employee.termination_date = hired, left
        private.full_name = roles[-1].values.get("employee_private.full_name")
        ctx.session.flush()

        ctx.session.execute(
            delete(EmployeeAssignment).where(EmployeeAssignment.employee_id == employee.employee_id)
        )
        for row, start, following in zip(roles, starts, [*starts[1:], end], strict=True):
            values = _table_values(row, "employee_assignment") | {"valid_during": Range(start, following)}
            ctx.session.add(
                EmployeeAssignment(tenant_id=ctx.tenant_id, employee_id=employee.employee_id, **values)
            )
        ctx.session.flush()


def load_crosswalk(ctx: LoadContext, rows: list[Row]) -> None:
    """Links numbers from other systems to the employee who holds the HR number when the file arrives."""
    systems = {s.name: s.source_system_id for s in ctx.session.scalars(select(SourceSystem))}
    prefix = "employee_identifier.identifier_value:"
    for row in rows:
        if not require(ctx, row, "employee_identifier.employee_id"):
            continue
        number = row.values["employee_identifier.employee_id"]
        holder = ctx.lookup.identifier(number, ctx.version.received_at.date())
        if holder is None:
            row.errors.append(("unknown_employee", ctx.source_of("employee_identifier.employee_id")))
            continue
        for target, value in row.values.items():
            if not target.startswith(prefix) or value is None:
                continue
            system_id = systems[target.removeprefix(prefix)]
            clash = ctx.session.scalars(
                select(EmployeeIdentifier).where(
                    EmployeeIdentifier.source_system_id == system_id,
                    EmployeeIdentifier.identifier_value == value,
                    EmployeeIdentifier.valid_during.overlaps(holder.valid_during),
                )
            ).first()
            if clash is None:
                ctx.session.add(
                    EmployeeIdentifier(
                        tenant_id=ctx.tenant_id,
                        employee_id=holder.employee_id,
                        source_system_id=system_id,
                        identifier_value=value,
                        valid_during=holder.valid_during,
                        match_method="crosswalk",
                    )
                )
                ctx.session.flush()
            elif clash.employee_id != holder.employee_id:
                row.errors.append(("identifier_belongs_to_another_employee", None))
                break
