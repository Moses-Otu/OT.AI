"""The synthetic files must give the totals listed in docs/examples/synthetic-data/README.md."""

from datetime import date
from decimal import Decimal

FORTNIGHT = "work_date BETWEEN '2026-05-04' AND '2026-05-17'"
STAFF = "core.employee_identifier JOIN ingest.source_system USING (tenant_id, source_system_id)"


def staff(customer, number: str) -> list:
    return customer.rows(
        f"SELECT employee_id, valid_during FROM {STAFF}"
        " WHERE name = 'HR system' AND identifier_value = :number ORDER BY valid_during",
        number=number,
    )


def current(customer, number: str):
    return staff(customer, number)[-1].employee_id


def test_rows_read_equal_rows_loaded_plus_held(customer):
    counts = {name: (r.rows_read, r.rows_loaded, r.rows_held) for name, r in customer.results.items()}
    assert counts == {
        "facilities.csv": (3, 3, 0),
        "departments.csv": (8, 8, 0),
        "employees.csv": (26, 26, 0),
        "employee_crosswalk.csv": (24, 24, 0),
        "shift_schedule.csv": (240, 240, 0),
        "attendance.csv": (243, 243, 0),
        "overtime_records.csv": (67, 65, 2),
        "overtime_records_v2_layout_change.csv": (21, 21, 0),
        "payroll.csv": (59, 59, 0),
        "production.csv": (102, 102, 0),
    }


def test_issues_are_exactly_the_planted_ones(customer):
    issues = customer.rows("SELECT issue_code, severity, source_row_number FROM ingest.row_issue ORDER BY 1")
    assert issues == [
        ("duplicate_record", "error", 7),
        ("missing_clock_out", "warning", 62),
        ("unconfirmed_pay_element", "warning", 23),
        ("unknown_employee", "error", 67),
    ]


def test_overtime_totals(customer):
    total = customer.one(
        f"SELECT sum(worked_hours), sum(reported_cost) FROM core.overtime_event WHERE {FORTNIGHT}"
    )
    assert total == (Decimal("152.00"), Decimal("446000.00"))
    assert (
        customer.one(f"SELECT sum(worked_hours) FROM analytics.overtime_daily WHERE {FORTNIGHT}")[0]
        == total[0]
    )


def test_payroll_totals(customer):
    lines = customer.rows(
        "SELECT code, sum(hours), sum(amount) FROM core.payroll_line"
        " JOIN core.pay_element USING (tenant_id, pay_element_id) WHERE code <> '1000' GROUP BY 1 ORDER BY 1"
    )
    totals = {code: (hours, amount) for code, hours, amount in lines}
    assert totals["2010"][0] + totals["2020"][0] == Decimal("151.00")
    assert totals["2010"][1] + totals["2020"][1] == Decimal("443750.00")
    assert totals["2050"] == (Decimal("3.00"), Decimal("10800.00"))
    assert totals["2990"] == (Decimal("-1.00"), Decimal("-2850.00"))


def test_payroll_comparison_finds_the_unpaid_hour_and_the_reversal(customer):
    differences = customer.rows(
        "SELECT employee_id, hours_difference, reported_cost - paid_cost FROM analytics.overtime_vs_payroll"
        " WHERE pay_period_id IS NOT NULL AND hours_difference <> 0"
    )
    assert {row.employee_id: tuple(row[1:]) for row in differences} == {
        current(customer, "00408"): (Decimal("1.00"), Decimal("2250.00")),
        current(customer, "00416"): (Decimal("1.00"), Decimal("2850.00")),
    }


def test_comparison_keeps_overtime_that_has_no_pay_period(customer):
    compared, all_overtime = (
        customer.one(f"SELECT sum(worked_hours) FROM {source}")[0]
        for source in ("analytics.overtime_vs_payroll", "core.overtime_event")
    )
    assert compared == all_overtime


def test_reissued_staff_number_is_two_people(customer):
    earlier, later = staff(customer, "00412")
    assert earlier.employee_id != later.employee_id
    assert date(2025, 11, 30) in earlier.valid_during
    assert date(2025, 12, 1) not in earlier.valid_during
    assert date(2026, 2, 2) in later.valid_during
    owners = customer.rows(
        "SELECT DISTINCT employee_id FROM core.overtime_event WHERE employee_id IN (:a, :b)",
        a=earlier.employee_id,
        b=later.employee_id,
    )
    assert owners == [(later.employee_id,)]


def test_three_systems_lead_to_one_employee(customer):
    numbers = customer.rows(
        f"SELECT name, identifier_value FROM {STAFF} WHERE employee_id = :id ORDER BY name",
        id=current(customer, "00412"),
    )
    assert numbers == [
        ("Clocking system", "BDG-88133"),
        ("HR system", "00412"),
        ("Payroll system", "P3377"),
    ]


def test_transfer_keeps_both_departments(customer):
    history = customer.rows(
        "SELECT name, lower(valid_during) FROM core.employee_assignment"
        " JOIN core.department USING (tenant_id, department_id) WHERE employee_id = :id ORDER BY 2",
        id=current(customer, "00406"),
    )
    assert [name for name, _ in history] == ["Production", "Packaging"]
    assert history[1][1] == date(2026, 3, 1)


def test_one_department_spans_several_sites(customer):
    assert customer.rows(
        "SELECT d.name, count(f.facility_id) FROM core.department d"
        " LEFT JOIN core.department_facility f USING (tenant_id, department_id) GROUP BY 1 ORDER BY 1"
    ) == [("Engineering", 2), ("Operations", 0), ("Packaging", 2), ("Production", 2), ("Warehouse", 1)]


def test_night_shift_belongs_to_the_date_it_starts(customer):
    shift = customer.one(
        "SELECT a.work_date, a.clock_in AT TIME ZONE 'Africa/Lagos', a.clock_out AT TIME ZONE 'Africa/Lagos',"
        " a.worked_minutes, s.work_date FROM core.attendance_record a"
        " JOIN core.scheduled_shift s USING (tenant_id, scheduled_shift_id)"
        " WHERE a.employee_id = :id AND a.work_date = '2026-05-05'",
        id=current(customer, "00415"),
    )
    assert shift[0] == shift[4] == date(2026, 5, 5)
    assert shift[1].date() == date(2026, 5, 5)
    assert shift[2].date() == date(2026, 5, 6)
    assert shift[3] == 9 * 60 + 34


def test_unrecorded_extra_time_stands_out(customer):
    largest = customer.one(
        "SELECT employee_id, work_date, unrecorded_extra_minutes FROM analytics.attendance_vs_schedule"
        " ORDER BY unrecorded_extra_minutes DESC NULLS LAST LIMIT 1"
    )
    assert largest == (current(customer, "00415"), date(2026, 5, 5), 94)


def test_only_rest_day_work_has_no_planned_shift(customer):
    unmatched = customer.one(
        "SELECT count(*), bool_and(extract(isodow FROM work_date) >= 6) FROM core.attendance_record"
        " WHERE scheduled_shift_id IS NULL"
    )
    assert unmatched == (9, True)


def test_output_view_does_not_repeat_overtime(customer):
    assert customer.one(f"SELECT sum(overtime_hours) FROM analytics.overtime_vs_output WHERE {FORTNIGHT}")[
        0
    ] == Decimal("152.00")
