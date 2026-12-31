"""One customer must never see, change or point to another customer's rows."""

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, IntegrityError, ProgrammingError

from app.core.db import tenant_session

NO_POLICY = {"app_user", "job", "membership", "tenant"}  # read before a tenant is known


def test_every_customer_table_has_a_policy(engine):
    with engine.connect() as connection:
        open_tables = connection.scalars(
            text(
                "SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace"
                " WHERE n.nspname IN ('platform', 'ingest', 'core') AND c.relkind = 'r'"
                " AND NOT (c.relrowsecurity AND EXISTS (SELECT FROM pg_policy WHERE polrelid = c.oid))"
            )
        ).all()
    assert set(open_tables) == NO_POLICY


def test_every_view_uses_the_rights_of_whoever_asks(engine):
    with engine.connect() as connection:
        options = dict(
            connection.execute(
                text(
                    "SELECT c.relname, c.reloptions FROM pg_class c JOIN pg_namespace n"
                    " ON n.oid = c.relnamespace WHERE n.nspname = 'analytics' AND c.relkind = 'v'"
                )
            ).all()
        )
    assert len(options) == 4
    assert all("security_invoker=true" in (o or []) for o in options.values())


@pytest.mark.parametrize("table", ["core.employee", "core.overtime_event", "analytics.overtime_daily"])
def test_each_customer_sees_only_its_own_rows(customer, own_customer, table):
    query = f"SELECT DISTINCT tenant_id FROM {table}"
    assert customer.rows(query) == [(customer.tenant_id,)]
    assert own_customer.rows(query) == [(own_customer.tenant_id,)]
    with customer.engine.connect() as connection:
        assert connection.execute(text(query)).all() == []


def test_cannot_write_a_row_for_another_customer(customer, own_customer):
    with (
        pytest.raises(ProgrammingError, match="row-level security"),
        tenant_session(customer.engine, customer.tenant_id) as session,
    ):
        session.execute(
            text("INSERT INTO core.employee (tenant_id) VALUES (:other)"), {"other": own_customer.tenant_id}
        )


def test_cannot_point_to_another_customers_employee(customer, own_customer):
    theirs = own_customer.one("SELECT employee_id FROM core.employee LIMIT 1")[0]
    with (
        pytest.raises(IntegrityError, match="fk_employee_assignment"),
        tenant_session(customer.engine, customer.tenant_id) as session,
    ):
        session.execute(
            text(
                "INSERT INTO core.employee_assignment (tenant_id, employee_id, valid_during)"
                " VALUES (:mine, :theirs, '[2026-01-01,)')"
            ),
            {"mine": customer.tenant_id, "theirs": theirs},
        )


def test_reporting_role_cannot_read_names(customer):
    with tenant_session(customer.engine, customer.tenant_id) as session:
        session.execute(text("SET LOCAL ROLE oti_reporting"))
        assert session.scalar(text("SELECT count(*) FROM analytics.overtime_daily")) > 0
        with pytest.raises(DBAPIError, match="permission denied"), session.begin_nested():
            session.execute(text("SELECT full_name FROM core.employee_private"))


@pytest.mark.parametrize(
    "change",
    [
        "UPDATE ingest.mapping_event SET comment = 'changed'",
        "DELETE FROM ingest.mapping_event",
        "UPDATE platform.audit_log SET action = 'changed'",
        "DELETE FROM platform.audit_log",
    ],
)
def test_history_cannot_be_changed(customer, change):
    with pytest.raises(ProgrammingError, match="permission denied"):
        customer.rows(change)
