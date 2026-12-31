"""Loads the synthetic files in docs/examples/synthetic-data for one fictional customer.

Run with: python -m app.sample_data

It stands in for the screens that do not exist yet. The mappings and reference lists below are what a
user would confirm there. The files then go through the same loader as any customer's files.
"""

import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime, time
from pathlib import Path

from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

from app.core.db import make_engine, tenant_session
from app.models import (
    AppUser,
    AuditLog,
    Dataset,
    MappingEvent,
    MappingField,
    MappingVersion,
    Membership,
    OvertimeCategory,
    PayElement,
    ProductionLine,
    ReferenceCode,
    ShiftDefinition,
    SourceSystem,
    Tenant,
)
from app.modules.datasets.service import register_version
from app.modules.identity.service import save_code
from app.modules.transformation.service import LoadResult, load_version

SAMPLE_DIR = Path(__file__).resolve().parents[2] / "docs" / "examples" / "synthetic-data"
CUSTOMER = "Sample FMCG customer"
HR, CLOCK, PAYROLL, PLANT = "HR system", "Clocking system", "Payroll system", "Production system"
FORTNIGHT = (date(2026, 5, 4), date(2026, 5, 17))

ISO = {"format": "%Y-%m-%d"}
CLOCK_TIME = {"format": "%d/%m/%Y %H:%M"}
SHIFT_TIME = {"format": "%H:%M"}

# (source column, "table.field", conversion, options). None as the source column means a constant.
type Columns = list[tuple[str | None, str, str, dict | None]]


@dataclass(frozen=True)
class SampleFile:
    filename: str
    dataset: str
    dataset_type: str
    system: str
    load_mode: str
    columns: Columns
    ignored: tuple[str, ...] = ()
    record_key: tuple[str, ...] = ()
    period: tuple[date, date] | None = None


def overtime_columns(hours: tuple[str, str]) -> Columns:
    source, conversion = hours
    return [
        ("staff_no", "overtime_event.employee_id", "lookup_employee", None),
        ("ot_date", "overtime_event.work_date", "parse_date", ISO),
        ("ot_type", "overtime_event.overtime_category_id", "lookup_code", None),
        (source, "overtime_event.worked_hours", conversion, None),
        ("ot_amount", "overtime_event.reported_cost", "parse_decimal", None),
        (None, "overtime_event.currency_code", "constant", {"value": "NGN"}),
        ("site_code", "overtime_event.facility_id", "lookup_code", None),
        ("dept_code", "overtime_event.department_id", "lookup_code", None),
        ("status", "overtime_event.approval_status", "trim", None),
    ]


FACILITIES = SampleFile(
    "facilities.csv",
    "Sites",
    "facilities",
    HR,
    "upsert",
    [
        ("site_code", "reference_code.source_code", "trim", None),
        ("site_name", "facility.name", "trim", None),
        ("site_type", "facility.facility_type", "trim", None),
        ("country", "facility.country_code", "trim", None),
        ("time_zone", "facility.timezone", "trim", None),
    ],
    ignored=("town",),
)

OTHER_FILES = [
    SampleFile(
        "departments.csv",
        "Departments",
        "departments",
        HR,
        "upsert",
        [
            ("dept_code", "reference_code.source_code", "trim", None),
            ("dept_name", "department.name", "trim", None),
            ("parent_dept_code", "department.parent_department_id", "trim", None),
            ("site_code", "department_facility.facility_id", "lookup_code", None),
        ],
    ),
    SampleFile(
        "employees.csv",
        "Employees",
        "employee_records",
        HR,
        "upsert",
        [
            ("staff_no", "employee_identifier.identifier_value", "trim", None),
            ("full_name", "employee_private.full_name", "trim", None),
            ("job_title", "employee_assignment.job_title", "trim", None),
            ("grade", "employee_assignment.grade", "trim", None),
            ("dept_code", "employee_assignment.department_id", "lookup_code", None),
            ("site_code", "employee_assignment.facility_id", "lookup_code", None),
            ("contract_type", "employee_assignment.employment_type", "trim", None),
            ("date_joined", "employee.hire_date", "parse_date", ISO),
            ("date_left", "employee.termination_date", "parse_date", ISO),
            ("effective_from", "employee_assignment.valid_during", "parse_date", ISO),
        ],
    ),
    SampleFile(
        "employee_crosswalk.csv",
        "Staff number crosswalk",
        "employee_identifiers",
        HR,
        "upsert",
        [
            ("hr_staff_no", "employee_identifier.employee_id", "lookup_employee", None),
            (
                "clock_badge_no",
                "employee_identifier.identifier_value",
                "identifier_for_system",
                {"source_system": CLOCK},
            ),
            (
                "payroll_ref",
                "employee_identifier.identifier_value",
                "identifier_for_system",
                {"source_system": PAYROLL},
            ),
        ],
    ),
    SampleFile(
        "shift_schedule.csv",
        "Shift roster",
        "shift_schedules",
        HR,
        "replace_period",
        [
            ("staff_no", "scheduled_shift.employee_id", "lookup_employee", None),
            ("roster_date", "scheduled_shift.work_date", "parse_date", ISO),
            ("shift_code", "scheduled_shift.shift_definition_id", "lookup_code", None),
            ("planned_start", "scheduled_shift.planned_start", "parse_time", SHIFT_TIME),
            ("planned_end", "scheduled_shift.planned_end", "parse_time", SHIFT_TIME),
            ("site_code", "scheduled_shift.facility_id", "lookup_code", None),
            ("dept_code", "scheduled_shift.department_id", "lookup_code", None),
        ],
        record_key=("staff_no", "roster_date", "shift_code"),
        period=FORTNIGHT,
    ),
    SampleFile(
        "attendance.csv",
        "Clocking export",
        "attendance_records",
        CLOCK,
        "replace_period",
        [
            ("badge_no", "attendance_record.employee_id", "lookup_employee", None),
            ("time_in", "attendance_record.clock_in", "parse_datetime", CLOCK_TIME),
            ("time_out", "attendance_record.clock_out", "parse_datetime", CLOCK_TIME),
            ("terminal", "attendance_record.facility_id", "lookup_code", None),
        ],
        record_key=("badge_no", "time_in"),
        period=FORTNIGHT,
    ),
    SampleFile(
        "overtime_records.csv",
        "Overtime sheet",
        "overtime_records",
        HR,
        "replace_period",
        [
            *overtime_columns(("ot_hrs", "parse_decimal")),
            ("reason", "overtime_event.reason", "trim", None),
        ],
        record_key=("staff_no", "ot_date", "ot_type"),
        period=FORTNIGHT,
    ),
    SampleFile(
        "overtime_records_v2_layout_change.csv",
        "Overtime sheet",
        "overtime_records",
        HR,
        "replace_period",
        overtime_columns(("ot_mins", "minutes_to_hours")),
        record_key=("staff_no", "ot_date", "ot_type"),
        period=(date(2026, 5, 18), date(2026, 5, 24)),
    ),
    SampleFile(
        "payroll.csv",
        "Payroll run",
        "payroll_records",
        PAYROLL,
        "replace_period",
        [
            ("payroll_ref", "payroll_line.employee_id", "lookup_employee", None),
            (None, "pay_period.pay_calendar", "constant", {"value": "Fortnightly"}),
            ("period_start", "pay_period.period_start", "parse_date", ISO),
            ("period_end", "pay_period.period_end", "parse_date", ISO),
            ("paid_on", "pay_period.payment_date", "parse_date", ISO),
            ("element_code", "payroll_line.pay_element_id", "lookup_code", None),
            ("hours", "payroll_line.hours", "parse_decimal", None),
            ("amount", "payroll_line.amount", "parse_decimal", None),
            ("currency", "payroll_line.currency_code", "trim", None),
        ],
        ignored=("element_name",),
        record_key=("payroll_ref", "period_start", "element_code"),
        period=FORTNIGHT,
    ),
    SampleFile(
        "production.csv",
        "Line output",
        "production_records",
        PLANT,
        "replace_period",
        [
            (
                "line_code",
                "production_record.production_line_id",
                "lookup_code",
                {"scope_column": "site_code"},
            ),
            ("prod_date", "production_record.production_date", "parse_date", ISO),
            ("shift_code", "production_record.shift_definition_id", "lookup_code", None),
            ("sku", "production_record.product_code", "trim", None),
            ("planned_cases", "production_record.planned_quantity", "parse_decimal", None),
            ("actual_cases", "production_record.actual_quantity", "parse_decimal", None),
            (None, "production_record.quantity_unit", "constant", {"value": "cases"}),
            ("downtime_min", "production_record.downtime_minutes", "parse_integer", None),
        ],
        ignored=("site_code",),  # used only to tell line L1 at one site from L1 at another
        record_key=("site_code", "line_code", "prod_date", "shift_code", "sku"),
        period=FORTNIGHT,
    ),
]


def create_customer(engine: Engine, name: str) -> tuple[uuid.UUID, uuid.UUID]:
    with Session(engine) as session, session.begin():
        if session.scalar(select(Tenant).where(Tenant.name == name)):
            raise SystemExit(f"{name} is already loaded. Recreate the database to start again.")
        tenant = Tenant(name=name)
        email = "approver@example.com"
        user = session.scalar(select(AppUser).where(AppUser.email == email)) or AppUser(email=email)
        session.add_all([tenant, user])
        session.flush()
        session.add(
            Membership(tenant_id=tenant.tenant_id, app_user_id=user.app_user_id, role="mapping_approver")
        )
        return tenant.tenant_id, user.app_user_id


def create_reference_lists(session: Session, tenant_id: uuid.UUID, user_id: uuid.UUID) -> None:
    """The shifts, overtime types, pay elements and lines a user would confirm."""
    systems = {s.name: s.source_system_id for s in session.scalars(select(SourceSystem))}
    sites = {
        code.source_code: code.facility_id
        for code in session.scalars(select(ReferenceCode).where(ReferenceCode.code_type == "facility"))
    }

    def add(entity, code_type: str, code: str, *system_names: str, scope: str = "") -> None:
        session.add(entity)
        session.flush()
        for name in system_names:
            target_id = getattr(entity, f"{code_type}_id")
            save_code(session, tenant_id, systems[name], code_type, code, target_id, scope, user_id)

    for code, name, start, end in (
        ("M", "Morning", 6, 14),
        ("A", "Afternoon", 14, 22),
        ("N", "Night", 22, 6),
    ):
        shift = ShiftDefinition(tenant_id=tenant_id, name=name, start_local=time(start), end_local=time(end))
        add(shift, "shift_definition", code, HR, PLANT)
    for code, name in (("WKDY", "Weekday"), ("REST", "Rest day")):
        add(OvertimeCategory(tenant_id=tenant_id, name=name), "overtime_category", code, HR)
    for code, name, is_overtime in (
        ("1000", "Basic pay", False),
        ("2010", "Overtime weekday", True),
        ("2020", "Overtime rest day", True),
        ("2050", "Extra duty", None),  # left unconfirmed on purpose: the name does not say
        ("2990", "Overtime adjustment", True),
    ):
        element = PayElement(tenant_id=tenant_id, code=code, name=name, is_overtime=is_overtime)
        add(element, "pay_element", code, PAYROLL)
    for site, line in (("LAG1", "L1"), ("LAG1", "L2"), ("IBD1", "L1")):
        entity = ProductionLine(tenant_id=tenant_id, facility_id=sites[site], name=f"{site} line {line}")
        add(entity, "production_line", line, PLANT, scope=site)
    for site, facility_id in sites.items():
        for gate in ("G1", "G2"):
            save_code(
                session, tenant_id, systems[CLOCK], "facility", f"{site}-{gate}", facility_id,
                confirmed_by=user_id,
            )  # fmt: skip


def register(
    session: Session,
    tenant_id: uuid.UUID,
    user_id: uuid.UUID,
    sample: SampleFile,
    content: bytes | None = None,
) -> uuid.UUID:
    """Registers a file, and records a mapping for it if its layout has no approved one yet."""
    dataset = session.scalar(select(Dataset).where(Dataset.name == sample.dataset))
    if dataset is None:
        system_id = session.scalar(
            select(SourceSystem.source_system_id).where(SourceSystem.name == sample.system)
        )
        dataset = Dataset(
            tenant_id=tenant_id,
            source_system_id=system_id,
            name=sample.dataset,
            dataset_type=sample.dataset_type,
            load_mode=sample.load_mode,
        )
        session.add(dataset)
        session.flush()
    if content is None:
        content = (SAMPLE_DIR / sample.filename).read_bytes()
    version = register_version(session, dataset, sample.filename, content, user_id, sample.period)
    known = select(MappingVersion).where(
        MappingVersion.dataset_id == dataset.dataset_id,
        MappingVersion.layout_fingerprint == version.layout_fingerprint,
        MappingVersion.status == "approved",
    )
    if session.scalar(known) is None:
        approve_mapping(session, tenant_id, user_id, dataset, version.layout_fingerprint, sample)
    return version.dataset_version_id


def approve_mapping(
    session: Session,
    tenant_id: uuid.UUID,
    user_id: uuid.UUID,
    dataset: Dataset,
    layout_fingerprint: str,
    sample: SampleFile,
) -> None:
    now = datetime.now(UTC)
    versions = select(func.count()).select_from(MappingVersion)
    number = session.scalar(versions.where(MappingVersion.dataset_id == dataset.dataset_id)) + 1
    mapping = MappingVersion(
        tenant_id=tenant_id,
        dataset_id=dataset.dataset_id,
        version_number=number,
        layout_fingerprint=layout_fingerprint,
        status="approved",
        record_key_columns=list(sample.record_key),
        created_by=user_id,
        approved_by=user_id,
        approved_at=now,
    )
    session.add(mapping)
    session.flush()
    common = {"tenant_id": tenant_id, "mapping_version_id": mapping.mapping_version_id}
    decided = {"decided_by": user_id, "decided_at": now}
    for source, target, conversion, options in sample.columns:
        table, field = target.split(".")
        session.add(
            MappingField(
                **common,
                **decided,
                source_name=source,
                decision="mapped",
                target_table=table,
                target_field=field,
                conversion=conversion,
                conversion_options=options,
            )
        )
    for source in sample.ignored:
        session.add(MappingField(**common, **decided, source_name=source, decision="ignored"))
    for event_type in ("created", "submitted", "approved"):
        session.add(MappingEvent(**common, event_type=event_type, app_user_id=user_id))
        session.flush()
    session.add(
        AuditLog(
            tenant_id=tenant_id,
            app_user_id=user_id,
            action="mapping.approve",
            object_type="mapping_version",
            object_id=mapping.mapping_version_id,
        )
    )


def load_sample_data(engine: Engine, customer: str = CUSTOMER) -> tuple[uuid.UUID, dict[str, LoadResult]]:
    tenant_id, user_id = create_customer(engine, customer)
    with tenant_session(engine, tenant_id) as session:
        session.add_all(SourceSystem(tenant_id=tenant_id, name=n) for n in (HR, CLOCK, PAYROLL, PLANT))

    results = {}

    def load(sample: SampleFile) -> None:
        with tenant_session(engine, tenant_id) as session:
            version_id = register(session, tenant_id, user_id, sample)
        results[sample.filename] = load_version(engine, tenant_id, version_id)

    load(FACILITIES)
    with tenant_session(engine, tenant_id) as session:
        create_reference_lists(session, tenant_id, user_id)
    for sample in OTHER_FILES:
        load(sample)
    return tenant_id, results


def main() -> None:
    _, results = load_sample_data(make_engine())
    print(f"{'File':<42}{'Read':>6}{'Loaded':>8}{'Held':>6}  Status")
    for filename, r in results.items():
        print(f"{filename:<42}{r.rows_read:>6}{r.rows_loaded:>8}{r.rows_held:>6}  {r.issue_code or r.status}")


if __name__ == "__main__":
    main()
