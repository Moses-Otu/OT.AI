"""The canonical model: 12 tables for entities and reference lists, 5 for events.

Column meanings are in docs/data-model/data-dictionary.md.
"""

import uuid
from datetime import date, datetime, time
from decimal import Decimal

from sqlalchemy import CHAR, CheckConstraint, ForeignKey, Index, Numeric, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import DATERANGE, ExcludeConstraint, Range
from sqlalchemy.orm import Mapped, declared_attr, mapped_column

from app.core.db import Base, CreatedAt, Currency, Hours, Money, Pk, TenantOwned, tenant_fk, tenant_key

CORE = {"schema": "core"}

# --- Structure ---------------------------------------------------------------------------------


class Facility(TenantOwned, Base):
    __tablename__ = "facility"
    __table_args__ = (tenant_key("facility_id"), CORE)

    facility_id: Mapped[Pk]
    name: Mapped[str]
    facility_type: Mapped[str | None]
    country_code: Mapped[str | None] = mapped_column(CHAR(2))
    timezone: Mapped[str]


class Department(TenantOwned, Base):
    __tablename__ = "department"
    __table_args__ = (
        tenant_key("department_id"),
        tenant_fk("core.department", "parent_department_id"),
        CORE,
    )

    department_id: Mapped[Pk]
    name: Mapped[str]
    parent_department_id: Mapped[uuid.UUID | None]


class DepartmentFacility(TenantOwned, Base):
    __tablename__ = "department_facility"
    __table_args__ = (tenant_fk("core.department"), tenant_fk("core.facility"), CORE)

    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("platform.tenant.tenant_id"), primary_key=True)
    department_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    facility_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)


class ProductionLine(TenantOwned, Base):
    __tablename__ = "production_line"
    __table_args__ = (tenant_key("production_line_id"), tenant_fk("core.facility"), CORE)

    production_line_id: Mapped[Pk]
    facility_id: Mapped[uuid.UUID]
    name: Mapped[str]


# --- People ------------------------------------------------------------------------------------


class Employee(TenantOwned, Base):
    __tablename__ = "employee"
    __table_args__ = (tenant_key("employee_id"), CORE)

    employee_id: Mapped[Pk]
    hire_date: Mapped[date | None]
    termination_date: Mapped[date | None]


class EmployeePrivate(TenantOwned, Base):
    """Personal details. The reporting role cannot read this table."""

    __tablename__ = "employee_private"
    __table_args__ = (tenant_fk("core.employee"), CORE)

    employee_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    full_name: Mapped[str | None]


class EmployeeIdentifier(TenantOwned, Base):
    """One staff number in one source system, for one person over a period."""

    __tablename__ = "employee_identifier"
    __table_args__ = (
        tenant_fk("core.employee"),
        tenant_fk("ingest.source_system"),
        ExcludeConstraint(
            ("tenant_id", "="),
            ("source_system_id", "="),
            ("identifier_value", "="),
            ("valid_during", "&&"),
            name="ex_employee_identifier_no_overlap",
            using="gist",
        ),
        CheckConstraint(
            "match_method IN ('same_system', 'crosswalk', 'user_confirmed')", name="match_method"
        ),
        Index(None, "tenant_id", "employee_id"),
        CORE,
    )

    employee_identifier_id: Mapped[Pk]
    employee_id: Mapped[uuid.UUID]
    source_system_id: Mapped[uuid.UUID]
    identifier_value: Mapped[str]
    valid_during: Mapped[Range[date]] = mapped_column(DATERANGE, server_default=text("'(,)'"))
    match_method: Mapped[str]
    confirmed_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("platform.app_user.app_user_id"))


class EmployeeAssignment(TenantOwned, Base):
    __tablename__ = "employee_assignment"
    __table_args__ = (
        tenant_fk("core.employee"),
        tenant_fk("core.department"),
        tenant_fk("core.facility"),
        ExcludeConstraint(
            ("tenant_id", "="),
            ("employee_id", "="),
            ("valid_during", "&&"),
            name="ex_employee_assignment_one_primary",
            using="gist",
            where=text("is_primary"),
        ),
        CORE,
    )

    employee_assignment_id: Mapped[Pk]
    employee_id: Mapped[uuid.UUID]
    department_id: Mapped[uuid.UUID | None]
    facility_id: Mapped[uuid.UUID | None]
    job_title: Mapped[str | None]
    grade: Mapped[str | None]
    employment_type: Mapped[str | None]
    cost_centre_code: Mapped[str | None]
    is_primary: Mapped[bool] = mapped_column(server_default=text("true"))
    valid_during: Mapped[Range[date]] = mapped_column(DATERANGE)


# --- Customer-defined reference lists ----------------------------------------------------------


class ShiftDefinition(TenantOwned, Base):
    __tablename__ = "shift_definition"
    __table_args__ = (tenant_key("shift_definition_id"), tenant_fk("core.facility"), CORE)

    shift_definition_id: Mapped[Pk]
    facility_id: Mapped[uuid.UUID | None]
    name: Mapped[str]
    start_local: Mapped[time]
    end_local: Mapped[time]  # earlier than start_local means it ends the next day
    break_minutes: Mapped[int | None]


class OvertimeCategory(TenantOwned, Base):
    __tablename__ = "overtime_category"
    __table_args__ = (tenant_key("overtime_category_id"), UniqueConstraint("tenant_id", "name"), CORE)

    overtime_category_id: Mapped[Pk]
    name: Mapped[str]


class PayElement(TenantOwned, Base):
    __tablename__ = "pay_element"
    __table_args__ = (tenant_key("pay_element_id"), UniqueConstraint("tenant_id", "code"), CORE)

    pay_element_id: Mapped[Pk]
    code: Mapped[str]
    name: Mapped[str | None]
    is_overtime: Mapped[bool | None]  # empty until a user confirms it


class PayPeriod(TenantOwned, Base):
    __tablename__ = "pay_period"
    __table_args__ = (
        tenant_key("pay_period_id"),
        UniqueConstraint("tenant_id", "pay_calendar", "period_start"),
        CheckConstraint("period_end >= period_start", name="dates"),
        CORE,
    )

    pay_period_id: Mapped[Pk]
    pay_calendar: Mapped[str]
    period_start: Mapped[date]
    period_end: Mapped[date]
    payment_date: Mapped[date | None]


# --- Events ------------------------------------------------------------------------------------


class Event(TenantOwned):
    """Columns that trace every event row back to its file, row and load."""

    dataset_id: Mapped[uuid.UUID]
    ingestion_run_id: Mapped[uuid.UUID]
    source_row_number: Mapped[int]
    source_record_key: Mapped[str]
    loaded_at: Mapped[CreatedAt]


def event_args(*extra) -> tuple:
    return (
        UniqueConstraint("tenant_id", "dataset_id", "source_record_key"),
        tenant_fk("ingest.dataset"),
        tenant_fk("ingest.ingestion_run"),
        Index(None, "tenant_id", "ingestion_run_id"),
        *extra,
        CORE,
    )


class EmployeeEvent(Event):
    employee_id: Mapped[uuid.UUID]

    @declared_attr.directive
    def __table_args__(cls) -> tuple:
        return event_args(tenant_fk("core.employee"), *cls.extra_args())

    @classmethod
    def extra_args(cls) -> tuple:
        return ()


class ScheduledShift(EmployeeEvent, Base):
    __tablename__ = "scheduled_shift"

    @classmethod
    def extra_args(cls) -> tuple:
        return (
            tenant_key("scheduled_shift_id"),
            tenant_fk("core.shift_definition"),
            tenant_fk("core.facility"),
            tenant_fk("core.department"),
            CheckConstraint("planned_end > planned_start", name="times"),
            Index(None, "tenant_id", "employee_id", "work_date"),
        )

    scheduled_shift_id: Mapped[Pk]
    shift_definition_id: Mapped[uuid.UUID | None]
    facility_id: Mapped[uuid.UUID | None]
    department_id: Mapped[uuid.UUID | None]
    work_date: Mapped[date]
    planned_start: Mapped[datetime]
    planned_end: Mapped[datetime]


class AttendanceRecord(EmployeeEvent, Base):
    __tablename__ = "attendance_record"

    @classmethod
    def extra_args(cls) -> tuple:
        return (
            # Reloading a schedule replaces its shifts, so the match is cleared and made again.
            tenant_fk("core.scheduled_shift", ondelete="SET NULL (scheduled_shift_id)"),
            tenant_fk("core.facility"),
            tenant_fk("core.department"),
            CheckConstraint("clock_out > clock_in", name="times"),
            Index(None, "tenant_id", "employee_id", "work_date"),
            Index(None, "tenant_id", "scheduled_shift_id"),
        )

    attendance_record_id: Mapped[Pk]
    scheduled_shift_id: Mapped[uuid.UUID | None]
    facility_id: Mapped[uuid.UUID | None]
    department_id: Mapped[uuid.UUID | None]
    work_date: Mapped[date]
    clock_in: Mapped[datetime | None]
    clock_out: Mapped[datetime | None]
    worked_minutes: Mapped[int | None]


class OvertimeEvent(EmployeeEvent, Base):
    __tablename__ = "overtime_event"

    @classmethod
    def extra_args(cls) -> tuple:
        return (
            tenant_fk("core.overtime_category"),
            tenant_fk("core.facility"),
            tenant_fk("core.department"),
            CheckConstraint("reported_cost IS NULL OR currency_code IS NOT NULL", name="currency"),
            Index(None, "tenant_id", "employee_id", "work_date"),
            Index(None, "tenant_id", "work_date"),
        )

    overtime_event_id: Mapped[Pk]
    overtime_category_id: Mapped[uuid.UUID | None]
    facility_id: Mapped[uuid.UUID | None]
    department_id: Mapped[uuid.UUID | None]
    work_date: Mapped[date]
    started_at: Mapped[datetime | None]
    ended_at: Mapped[datetime | None]
    requested_hours: Mapped[Hours | None]
    approved_hours: Mapped[Hours | None]
    worked_hours: Mapped[Hours | None]
    reported_cost: Mapped[Money | None]
    currency_code: Mapped[Currency | None]
    approval_status: Mapped[str | None]
    reason: Mapped[str | None]


class PayrollLine(EmployeeEvent, Base):
    __tablename__ = "payroll_line"

    @classmethod
    def extra_args(cls) -> tuple:
        return (
            tenant_fk("core.pay_period"),
            tenant_fk("core.pay_element"),
            tenant_fk("core.department"),
            Index(None, "tenant_id", "employee_id", "pay_period_id"),
        )

    payroll_line_id: Mapped[Pk]
    pay_period_id: Mapped[uuid.UUID]
    pay_element_id: Mapped[uuid.UUID]
    department_id: Mapped[uuid.UUID | None]
    earned_during: Mapped[Range[date] | None] = mapped_column(DATERANGE)
    hours: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    amount: Mapped[Money]
    currency_code: Mapped[Currency]


class ProductionRecord(Event, Base):
    __tablename__ = "production_record"
    __table_args__ = event_args(
        tenant_fk("core.production_line"),
        tenant_fk("core.shift_definition"),
        Index(None, "tenant_id", "production_date"),
    )

    production_record_id: Mapped[Pk]
    production_line_id: Mapped[uuid.UUID]
    shift_definition_id: Mapped[uuid.UUID | None]
    production_date: Mapped[date]
    product_code: Mapped[str | None]
    planned_quantity: Mapped[Decimal | None] = mapped_column(Numeric(16, 3))
    actual_quantity: Mapped[Decimal | None] = mapped_column(Numeric(16, 3))
    quantity_unit: Mapped[str]
    downtime_minutes: Mapped[int | None]
