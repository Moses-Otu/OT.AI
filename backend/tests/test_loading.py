"""Repeated, corrected and faulty files."""

from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy.exc import IntegrityError

from app.modules.datasets.service import DuplicateFile
from app.modules.transformation.service import NoApprovedMapping, load_version
from tests.conftest import sample_file, sample_text

OVERTIME = sample_file("overtime_records.csv")
SCHEDULE = sample_file("shift_schedule.csv")
CONTENT = "SELECT {columns} FROM core.{table} ORDER BY source_record_key"


def overtime(customer) -> list:
    columns = "source_record_key, employee_id, work_date, worked_hours, reported_cost, department_id"
    return customer.rows(CONTENT.format(columns=columns, table="overtime_event"))


def test_loading_the_same_version_twice_changes_nothing(own_customer):
    before = overtime(own_customer)
    versions = own_customer.rows("SELECT dataset_version_id FROM ingest.dataset_version ORDER BY received_at")
    results = [load_version(own_customer.engine, own_customer.tenant_id, v[0]) for v in versions]
    assert [(r.rows_read, r.rows_loaded, r.rows_held) for r in results] == [
        (r.rows_read, r.rows_loaded, r.rows_held) for r in own_customer.results.values()
    ]
    assert overtime(own_customer) == before
    assert own_customer.one("SELECT count(*) FROM core.employee")[0] == 25
    assert own_customer.one("SELECT count(*) FROM core.employee_assignment")[0] == 26


def test_the_same_file_is_refused(own_customer):
    with pytest.raises(DuplicateFile):
        own_customer.register(OVERTIME)


def test_a_corrected_file_replaces_its_period_only(own_customer):
    lines = sample_text("overtime_records.csv").splitlines()
    corrected = "\n".join([lines[0], lines[1].replace(",3,", ",2,"), *lines[3:]])
    result = own_customer.deliver(OVERTIME, corrected)
    assert (result.rows_loaded, result.rows_held) == (64, 2)
    by_period = own_customer.one(
        "SELECT count(*) FILTER (WHERE work_date < '2026-05-18'),"
        " count(*) FILTER (WHERE work_date >= '2026-05-18') FROM core.overtime_event"
    )
    assert by_period == (64, 21)
    statuses = own_customer.rows(
        "SELECT version_number, v.status FROM ingest.dataset_version v JOIN ingest.dataset USING (dataset_id)"
        " WHERE name = 'Overtime sheet' ORDER BY 1"
    )
    assert statuses == [(1, "superseded"), (2, "loaded"), (3, "loaded")]


def test_a_date_outside_the_period_stops_the_whole_file(own_customer):
    before = overtime(own_customer)
    result = own_customer.deliver(
        OVERTIME, sample_text("overtime_records.csv").replace("2026-05-04", "2026-04-04")
    )
    assert (result.status, result.issue_code) == ("failed", "date_outside_period")
    assert overtime(own_customer) == before


def test_rows_that_contradict_each_other_are_both_held(own_customer):
    header, first, *rest = sample_text("overtime_records.csv").splitlines()
    result = own_customer.deliver(OVERTIME, "\n".join([header, first, first.replace(",3,", ",2,"), *rest]))
    codes = own_customer.rows(
        "SELECT issue_code, count(*) FROM ingest.row_issue WHERE ingestion_run_id = :run"
        " GROUP BY 1 ORDER BY 1",
        run=result.ingestion_run_id,
    )
    assert codes == [("conflicting_record", 2), ("duplicate_record", 1), ("unknown_employee", 1)]


def test_bad_values_hold_the_row_and_name_the_column(own_customer):
    header = sample_text("overtime_records.csv").splitlines()[0]
    rows = [
        "00401,2026-05-05,WKDY,two,100,LAG1,PRD,Approved,",
        "00402,2026-05-05,WKDY,30,100,LAG1,PRD,Approved,",
        "00403,2026-05-05,XMAS,2,100,LAG1,PRD,Approved,",
        "00404,,WKDY,2,100,LAG1,PRD,Approved,",
        "00405,2026-05-05,WKDY,2,100,LAG1,PRD,Approved,",
    ]
    result = own_customer.deliver(OVERTIME, "\n".join([header, *rows]))
    assert (result.rows_loaded, result.rows_held) == (1, 4)
    issues = own_customer.rows(
        "SELECT source_row_number, issue_code, source_name FROM ingest.row_issue"
        " WHERE ingestion_run_id = :run ORDER BY 1",
        run=result.ingestion_run_id,
    )
    assert issues == [
        (1, "unreadable_value", "ot_hrs"),
        (2, "impossible_hours", "ot_hrs"),
        (3, "unknown_overtime_category", "ot_type"),
        (4, "missing_value", "ot_date"),
    ]


def test_overtime_already_reported_by_another_dataset_is_held(own_customer):
    summary = replace(OVERTIME, dataset="Head office summary", filename="summary.csv")
    header, first, *_ = sample_text("overtime_records.csv").splitlines()
    new = "00401,2026-05-04,WKDY,2,4500.00,LAG1,PRD,Approved,"
    result = own_customer.deliver(summary, "\n".join([header, first, new]))
    assert (result.rows_loaded, result.rows_held) == (1, 1)
    assert own_customer.rows(
        "SELECT issue_code FROM ingest.row_issue WHERE ingestion_run_id = :run", run=result.ingestion_run_id
    ) == [("reported_by_another_dataset",)]


def test_a_new_layout_waits_for_a_person(own_customer):
    version_id = own_customer.register(OVERTIME, "staff_no,ot_date\n00401,2026-05-05\n")
    own_customer.rows(
        "UPDATE ingest.mapping_version SET status = 'retired' WHERE layout_fingerprint ="
        " (SELECT layout_fingerprint FROM ingest.dataset_version WHERE dataset_version_id = :id) RETURNING 1",
        id=version_id,
    )
    with pytest.raises(NoApprovedMapping):
        load_version(own_customer.engine, own_customer.tenant_id, version_id)


def test_reloading_the_roster_matches_attendance_again(own_customer):
    matched = "SELECT count(scheduled_shift_id) FROM core.attendance_record"
    before = own_customer.one(matched)[0]
    header, *rows = sample_text("shift_schedule.csv").splitlines()
    result = own_customer.deliver(SCHEDULE, "\n".join([header, *reversed(rows)]))
    assert result.rows_loaded == 240
    assert own_customer.one(matched)[0] == before == 234


def test_arriving_after_midnight_counts_towards_the_shift_that_started(own_customer):
    attendance = sample_file("attendance.csv")
    header = sample_text("attendance.csv").splitlines()[0]
    late = "BDG-88106,05/05/2026 00:30,05/05/2026 06:02,LAG1-G1"  # 00403 is on nights from 4 May
    own_customer.deliver(attendance, f"{header}\n{late}\n")
    assert own_customer.rows("SELECT work_date FROM core.attendance_record") == [(date(2026, 5, 4),)]


def test_do_not_import_columns_never_reach_the_database(own_customer):
    header, first, *_ = sample_text("overtime_records.csv").splitlines()
    secret = replace(OVERTIME, dataset="Sheet with bank details", filename="bank.csv")
    version_id = own_customer.register(secret, f"{header},bank_account\n{first},0123456789\n")
    own_customer.rows(
        "INSERT INTO ingest.mapping_field (tenant_id, mapping_version_id, source_name, decision)"
        " SELECT m.tenant_id, m.mapping_version_id, 'bank_account', 'do_not_import'"
        " FROM ingest.mapping_version m JOIN ingest.dataset USING (dataset_id)"
        " WHERE name = 'Sheet with bank details' RETURNING 1"
    )
    load_version(own_customer.engine, own_customer.tenant_id, version_id)
    row = own_customer.one("SELECT row_data FROM ingest.raw_row WHERE dataset_version_id = :v", v=version_id)[
        0
    ]
    assert "staff_no" in row
    assert "bank_account" not in row


def test_a_failed_load_records_no_row_values(own_customer):
    version_id = own_customer.register(
        OVERTIME, sample_text("overtime_records.csv").replace("6750.00", "99999999999999.00", 1)
    )
    with pytest.raises(Exception, match="numeric field overflow"):
        load_version(own_customer.engine, own_customer.tenant_id, version_id)
    assert own_customer.rows(
        "SELECT status, issue_code FROM ingest.ingestion_run JOIN ingest.row_issue USING (ingestion_run_id)"
        " WHERE dataset_version_id = :id",
        id=version_id,
    ) == [("failed", "unexpected_error")]


def test_minutes_become_hours(customer):
    hours = customer.one(
        "SELECT min(worked_hours), max(worked_hours) FROM core.overtime_event WHERE work_date >= '2026-05-18'"
    )
    assert hours == (Decimal("1.00"), Decimal("4.00"))


def test_one_staff_number_cannot_belong_to_two_people_at_once(own_customer):
    with pytest.raises(IntegrityError, match="ex_employee_identifier_no_overlap"):
        own_customer.rows(
            "INSERT INTO core.employee_identifier"
            " (tenant_id, employee_id, source_system_id, identifier_value, valid_during, match_method)"
            " SELECT tenant_id, employee_id, source_system_id, identifier_value, valid_during, match_method"
            " FROM core.employee_identifier LIMIT 1 RETURNING 1"
        )


def issue_codes(customer, result) -> list[str]:
    return [
        row[0]
        for row in customer.rows(
            "SELECT issue_code FROM ingest.row_issue WHERE ingestion_run_id = :run"
            " ORDER BY source_row_number",
            run=result.ingestion_run_id,
        )
    ]


EMPLOYEES = sample_file("employees.csv")
EMPLOYEE_HEADER = sample_text("employees.csv").splitlines()[0]
PAYROLL = sample_file("payroll.csv")
PAYROLL_HEADER = sample_text("payroll.csv").splitlines()[0]


def test_a_number_still_in_use_is_not_given_to_someone_else(own_customer):
    name = "SELECT full_name FROM core.employee_private ORDER BY 1"
    before = own_customer.rows(name)
    new = "00401,New Person,Operator,G2,PRD,LAG1,Permanent,2026-04-01,,2026-04-01"
    result = own_customer.deliver(EMPLOYEES, f"{EMPLOYEE_HEADER}\n{new}\n")
    assert issue_codes(own_customer, result) == ["identifier_already_in_use"]
    assert own_customer.rows(name) == before


def test_a_leaver_frees_every_number_they_held(own_customer):
    row = next(r for r in sample_text("employees.csv").splitlines() if r.startswith("00401,")).split(",")
    row[EMPLOYEE_HEADER.split(",").index("date_left")] = "2026-06-30"
    result = own_customer.deliver(EMPLOYEES, f"{EMPLOYEE_HEADER}\n{','.join(row)}\n")
    assert result.rows_held == 0
    ends = own_customer.rows(
        "SELECT upper(valid_during) FROM core.employee_identifier WHERE employee_id ="
        " (SELECT employee_id FROM core.employee_identifier WHERE identifier_value = '00401')"
    )
    assert ends == [(date(2026, 7, 1),)] * 3


def test_someone_who_joins_during_a_pay_period_is_found(own_customer):
    joiner = "00499,New Joiner,Operator,G2,PRD,LAG1,Permanent,2026-05-11,,2026-05-11"
    own_customer.deliver(EMPLOYEES, f"{EMPLOYEE_HEADER}\n{joiner}\n")
    crosswalk = sample_file("employee_crosswalk.csv")
    header = sample_text(crosswalk.filename).splitlines()[0]
    linked = own_customer.deliver(crosswalk, f"{header}\n00499,BDG-99999,P9999\n")
    assert linked.rows_held == 0
    first = sample_text("payroll.csv").splitlines()[1].split(",")
    result = own_customer.deliver(PAYROLL, f"{PAYROLL_HEADER}\n{','.join(['P9999', *first[1:]])}\n")
    assert issue_codes(own_customer, result) == []
