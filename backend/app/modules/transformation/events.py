"""Loads shifts, attendance, overtime, payroll and production.

A new version replaces the rows it covers, so loading the same version twice changes nothing.
"""

import json
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import delete, insert, or_, select, text

from app.modules.canonical.models import (
    AttendanceRecord,
    Facility,
    OvertimeEvent,
    PayElement,
    PayPeriod,
    PayrollLine,
    ProductionRecord,
    ScheduledShift,
)
from app.modules.transformation.context import LoadContext, LoadStopped
from app.modules.transformation.conversions import Row
from app.modules.transformation.entities import require

LONG_ATTENDANCE = timedelta(hours=16)  # a prompt to check, not a policy


@dataclass(frozen=True)
class EventType:
    model: type
    date_target: str
    required: tuple[str, ...]
    prepare: Callable[["EventLoad", Row], None] | None = None
    # The dates on which to look up the staff number. Payroll uses both ends of the pay period, so that
    # someone who joined or left during it is still found.
    employee_dates: tuple[str, ...] = ()

    @property
    def table(self) -> str:
        return self.model.__tablename__


class EventLoad:
    """One load of one event file."""

    def __init__(self, ctx: LoadContext, event: EventType, record_key_columns: list[str]) -> None:
        self.ctx = ctx
        self.event = event
        self.key_columns = record_key_columns
        self.timezones = {
            facility_id: ZoneInfo(name)
            for facility_id, name in ctx.session.execute(select(Facility.facility_id, Facility.timezone))
        }
        self.pay_periods: dict[tuple[str, date], PayPeriod] = {}
        self.unconfirmed_elements = set(
            ctx.session.scalars(select(PayElement.pay_element_id).where(PayElement.is_overtime.is_(None)))
        )

    def get(self, row: Row, name: str):
        return row.values.get(f"{self.event.table}.{name}")

    def put(self, row: Row, name: str, value) -> None:
        row.values[f"{self.event.table}.{name}"] = value

    def error(self, row: Row, code: str, name: str) -> None:
        row.errors.append((code, self.ctx.source_of(f"{self.event.table}.{name}")))

    def timezone(self, row: Row) -> ZoneInfo | None:
        zone = self.timezones.get(self.get(row, "facility_id"))
        if zone is None and not any(code == "unknown_facility" for code, _ in row.errors):
            self.error(row, "missing_facility", "facility_id")
        return zone

    def run(self, rows: list[Row]) -> None:
        self._hold_repeats(rows)
        for row in rows:
            self._prepare(row)
        ready = [row for row in rows if not row.errors]
        self._check_period(ready)
        if self.event.model is OvertimeEvent:
            self._hold_overtime_from_other_datasets(ready)
            ready = [row for row in ready if not row.errors]
        self._replace(ready)

    def key(self, row: Row) -> str:
        return json.dumps([row.raw[column] for column in self.key_columns], ensure_ascii=False)

    def _hold_repeats(self, rows: list[Row]) -> None:
        by_key = defaultdict(list)
        for row in rows:
            by_key[self.key(row)].append(row)
        for same_key in by_key.values():
            first, *others = same_key
            if all(row.raw == first.raw for row in others):
                for row in others:
                    row.errors.append(("duplicate_record", None))
            else:  # the file contradicts itself, so a person has to choose
                for row in same_key:
                    row.errors.append(("conflicting_record", None))

    def _prepare(self, row: Row) -> None:
        self.ctx.resolve_codes(row)
        if self.event.prepare:
            self.event.prepare(self, row)
        if hasattr(self.event.model, "employee_id"):
            target = f"{self.event.table}.employee_id"
            targets = self.event.employee_dates or (self.event.date_target,)
            dates = [row.values[t] for t in targets if row.values.get(t)]
            self.ctx.resolve_employee(row, target, dates)
            employee_id = None if row.errors else row.values[target]
            if employee_id and dates and not any(self.ctx.lookup.is_assigned(employee_id, d) for d in dates):
                row.warnings.append(("outside_assignment", self.ctx.source_of(self.event.date_target)))
        if not row.errors:
            require(self.ctx, row, *self.event.required)

    def _check_period(self, rows: list[Row]) -> None:
        period = self.ctx.version.period_covered
        if self.ctx.dataset.load_mode == "replace_period" and any(
            row.values[self.event.date_target] not in period for row in rows
        ):
            raise LoadStopped("date_outside_period")

    def _hold_overtime_from_other_datasets(self, rows: list[Row]) -> None:
        dates = [self.get(row, "work_date") for row in rows]
        if not dates:
            return
        claimed = set(
            self.ctx.session.execute(
                select(
                    OvertimeEvent.employee_id, OvertimeEvent.work_date, OvertimeEvent.overtime_category_id
                ).where(
                    OvertimeEvent.dataset_id != self.ctx.dataset.dataset_id,
                    OvertimeEvent.work_date.between(min(dates), max(dates)),
                )
            ).all()
        )
        for row in rows:
            if (
                tuple(self.get(row, n) for n in ("employee_id", "work_date", "overtime_category_id"))
                in claimed
            ):
                self.error(row, "reported_by_another_dataset", "work_date")

    def _replace(self, rows: list[Row]) -> None:
        ctx, model = self.ctx, self.event.model
        columns = {column.key for column in model.__table__.columns}
        prefix = f"{self.event.table}."
        records = [
            {k.removeprefix(prefix): v for k, v in row.values.items() if k.startswith(prefix)}
            | {
                "tenant_id": ctx.tenant_id,
                "dataset_id": ctx.dataset.dataset_id,
                "ingestion_run_id": ctx.ingestion_run_id,
                "source_row_number": row.number,
                "source_record_key": self.key(row),
            }
            for row in rows
        ]
        if records and (unknown := set(records[0]) - columns):
            raise LoadStopped(f"unknown_target_field: {', '.join(sorted(unknown))}")

        covered = [model.source_record_key.in_([r["source_record_key"] for r in records])]
        if ctx.dataset.load_mode == "replace_all":
            covered.append(text("true"))
        elif ctx.dataset.load_mode == "replace_period":
            period = ctx.version.period_covered
            if model is PayrollLine:
                periods = select(PayPeriod.pay_period_id).where(PayPeriod.period_start.op("<@")(period))
                covered.append(PayrollLine.pay_period_id.in_(periods))
            else:
                date_column = getattr(model, self.event.date_target.split(".")[1])
                covered.append(date_column.op("<@")(period))
        ctx.session.execute(delete(model).where(model.dataset_id == ctx.dataset.dataset_id, or_(*covered)))
        if records:
            ctx.session.execute(insert(model), records)


def _local(day: date, clock: time, zone: ZoneInfo) -> datetime:
    return datetime.combine(day, clock, zone).astimezone(UTC)


def _prepare_shift(load: EventLoad, row: Row) -> None:
    """Turns a roster date and two clock times into two moments. An end before the start is the next day."""
    zone = load.timezone(row)
    day, start, end = (load.get(row, name) for name in ("work_date", "planned_start", "planned_end"))
    if zone and day and start and end:
        load.put(row, "planned_start", _local(day, start, zone))
        load.put(row, "planned_end", _local(day + timedelta(days=end <= start), end, zone))


def _prepare_attendance(load: EventLoad, row: Row) -> None:
    zone = load.timezone(row)
    clock_in, clock_out = load.get(row, "clock_in"), load.get(row, "clock_out")
    load.put(row, "work_date", clock_in.date() if clock_in else None)
    if not zone or not clock_in:
        return
    clock_in = clock_in.replace(tzinfo=zone).astimezone(UTC)
    load.put(row, "clock_in", clock_in)
    if clock_out is None:
        load.put(row, "worked_minutes", None)
        row.warnings.append(("missing_clock_out", load.ctx.source_of("attendance_record.clock_out")))
        return
    clock_out = clock_out.replace(tzinfo=zone).astimezone(UTC)
    load.put(row, "clock_out", clock_out)
    load.put(row, "worked_minutes", int((clock_out - clock_in).total_seconds() // 60))
    if clock_out <= clock_in:
        load.error(row, "end_before_start", "clock_out")
    elif clock_out - clock_in > LONG_ATTENDANCE:
        row.warnings.append(("long_attendance", load.ctx.source_of("attendance_record.clock_out")))


def _prepare_overtime(load: EventLoad, row: Row) -> None:
    for name in ("requested_hours", "approved_hours", "worked_hours"):
        hours = load.get(row, name)
        if hours is not None and not Decimal(0) < hours <= Decimal(24):
            load.error(row, "impossible_hours", name)
    if load.get(row, "reported_cost") is not None and load.get(row, "currency_code") is None:
        load.error(row, "missing_currency", "reported_cost")


def _prepare_payroll(load: EventLoad, row: Row) -> None:
    calendar, start, end, paid_on = (
        row.values.get(f"pay_period.{name}")
        for name in ("pay_calendar", "period_start", "period_end", "payment_date")
    )
    if not (calendar and start and end) or end < start:
        row.errors.append(("invalid_pay_period", load.ctx.source_of("pay_period.period_start")))
        return
    if (calendar, start) not in load.pay_periods:
        session = load.ctx.session
        period = session.scalar(
            select(PayPeriod).where(PayPeriod.pay_calendar == calendar, PayPeriod.period_start == start)
        )
        if period is None:
            period = PayPeriod(
                tenant_id=load.ctx.tenant_id, pay_calendar=calendar, period_start=start, period_end=end
            )
            session.add(period)
        period.payment_date = paid_on
        session.flush()
        load.pay_periods[calendar, start] = period
    period = load.pay_periods[calendar, start]
    if period.period_end != end:
        row.errors.append(("conflicting_pay_period", load.ctx.source_of("pay_period.period_end")))
    load.put(row, "pay_period_id", period.pay_period_id)
    if load.get(row, "pay_element_id") in load.unconfirmed_elements:
        row.warnings.append(("unconfirmed_pay_element", load.ctx.source_of("payroll_line.pay_element_id")))


EVENT_TYPES = {
    "shift_schedules": EventType(
        ScheduledShift,
        "scheduled_shift.work_date",
        (
            "scheduled_shift.employee_id",
            "scheduled_shift.work_date",
            "scheduled_shift.planned_start",
            "scheduled_shift.planned_end",
        ),
        _prepare_shift,
    ),
    "attendance_records": EventType(
        AttendanceRecord,
        "attendance_record.work_date",
        ("attendance_record.employee_id", "attendance_record.clock_in"),
        _prepare_attendance,
    ),
    "overtime_records": EventType(
        OvertimeEvent,
        "overtime_event.work_date",
        ("overtime_event.employee_id", "overtime_event.work_date"),
        _prepare_overtime,
    ),
    "payroll_records": EventType(
        PayrollLine,
        "pay_period.period_start",
        (
            "payroll_line.employee_id",
            "payroll_line.pay_element_id",
            "payroll_line.amount",
            "payroll_line.currency_code",
        ),
        _prepare_payroll,
        employee_dates=("pay_period.period_start", "pay_period.period_end"),
    ),
    "production_records": EventType(
        ProductionRecord,
        "production_record.production_date",
        (
            "production_record.production_line_id",
            "production_record.production_date",
            "production_record.quantity_unit",
        ),
    ),
}

# Matches each clocked period to the planned shift it overlaps most. The overlap must be at least half
# of the shorter one, so that staying on into the next shift does not count as working it. A record with
# no clock-out is treated as four hours long, for matching only. The shift then decides the work date,
# so arriving after midnight for a 22:00 shift still counts towards the day the shift started.
MATCH_SHIFTS = text("""
    WITH pairs AS (
        SELECT a.attendance_record_id, s.scheduled_shift_id, s.work_date,
               least(coalesce(a.clock_out, a.clock_in + interval '4 hours'), s.planned_end)
                   - greatest(a.clock_in, s.planned_start) AS overlap,
               least(coalesce(a.clock_out, a.clock_in + interval '4 hours') - a.clock_in,
                     s.planned_end - s.planned_start) AS shorter
        FROM core.attendance_record a
        JOIN core.scheduled_shift s USING (tenant_id, employee_id)
        WHERE a.scheduled_shift_id IS NULL AND a.work_date BETWEEN s.work_date - 1 AND s.work_date + 1
    ), best AS (
        SELECT DISTINCT ON (attendance_record_id) *
        FROM pairs WHERE overlap >= shorter / 2
        ORDER BY attendance_record_id, overlap DESC, scheduled_shift_id
    )
    UPDATE core.attendance_record a
    SET scheduled_shift_id = best.scheduled_shift_id, work_date = best.work_date
    FROM best WHERE a.attendance_record_id = best.attendance_record_id
""")


def load_events(ctx: LoadContext, rows: list[Row], record_key_columns: list[str]) -> None:
    event = EVENT_TYPES[ctx.dataset.dataset_type]
    EventLoad(ctx, event, record_key_columns).run(rows)
    if event.model in (ScheduledShift, AttendanceRecord):
        ctx.session.execute(MATCH_SHIFTS)


def is_event(dataset_type: str) -> bool:
    return dataset_type in EVENT_TYPES
