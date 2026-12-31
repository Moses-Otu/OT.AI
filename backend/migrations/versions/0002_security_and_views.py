"""Add database roles, row-level security and the analytics views."""

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

# platform.job and the sign-in tables are read before a tenant is known, so they have no policy.
# They hold no employee data.
TENANT_TABLES = (
    "platform.audit_log",
    "ingest.source_system",
    "ingest.dataset",
    "ingest.dataset_version",
    "ingest.source_column",
    "ingest.column_profile",
    "ingest.suggestion_run",
    "ingest.mapping_suggestion",
    "ingest.mapping_version",
    "ingest.mapping_field",
    "ingest.mapping_event",
    "ingest.reference_code",
    "ingest.ingestion_run",
    "ingest.raw_row",
    "ingest.row_issue",
    "core.facility",
    "core.department",
    "core.department_facility",
    "core.production_line",
    "core.employee",
    "core.employee_private",
    "core.employee_identifier",
    "core.employee_assignment",
    "core.shift_definition",
    "core.overtime_category",
    "core.pay_element",
    "core.pay_period",
    "core.scheduled_shift",
    "core.attendance_record",
    "core.overtime_event",
    "core.payroll_line",
    "core.production_record",
)

# Roles belong to the whole database server, so another database may already have created them.
CREATE_ROLES = """
DO $$
BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'oti_app') THEN
    CREATE ROLE oti_app NOLOGIN;
  END IF;
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'oti_reporting') THEN
    CREATE ROLE oti_reporting NOLOGIN;
  END IF;
END $$
"""

GRANTS = (
    "GRANT USAGE ON SCHEMA platform, ingest, core, analytics TO oti_app",
    "GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA platform TO oti_app",
    "GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA ingest, core TO oti_app",
    # History can be added to, never changed.
    "REVOKE UPDATE ON platform.audit_log FROM oti_app",
    "REVOKE UPDATE, DELETE ON ingest.mapping_event FROM oti_app",
    "GRANT SELECT ON ALL TABLES IN SCHEMA analytics TO oti_app",
    # Reports can read canonical data, but not names, source data or user accounts.
    # The application switches to this role for reports, and does not gain its rights otherwise.
    "GRANT oti_reporting TO oti_app WITH INHERIT FALSE, SET TRUE",
    "GRANT USAGE ON SCHEMA core, analytics TO oti_reporting",
    "GRANT SELECT ON ALL TABLES IN SCHEMA core, analytics TO oti_reporting",
    "REVOKE ALL ON core.employee_private FROM oti_reporting",
)

# security_invoker makes a view run with the rights of whoever queries it. Without it, a view runs
# as its owner and skips row-level security.
VIEWS = {
    "overtime_daily": """
        SELECT tenant_id, facility_id, department_id, overtime_category_id, work_date, currency_code,
               count(*) AS overtime_events,
               sum(requested_hours) AS requested_hours,
               sum(approved_hours) AS approved_hours,
               sum(worked_hours) AS worked_hours,
               sum(reported_cost) AS reported_cost
        FROM core.overtime_event
        GROUP BY tenant_id, facility_id, department_id, overtime_category_id, work_date, currency_code
    """,
    # Each side is added up before the join, so neither repeats the other's rows. Amounts are left
    # empty when a total would mix currencies. Overtime outside every pay period is kept, with an
    # empty pay_period_id.
    "overtime_vs_payroll": """
        WITH paid AS (
            SELECT l.tenant_id, l.employee_id, l.pay_period_id,
                   sum(l.hours) FILTER (WHERE e.is_overtime) AS paid_hours,
                   CASE WHEN count(DISTINCT l.currency_code) FILTER (WHERE e.is_overtime) = 1
                        THEN sum(l.amount) FILTER (WHERE e.is_overtime) END AS paid_cost,
                   count(*) FILTER (WHERE e.is_overtime IS NULL) AS unconfirmed_lines
            FROM core.payroll_line l
            JOIN core.pay_element e USING (tenant_id, pay_element_id)
            GROUP BY l.tenant_id, l.employee_id, l.pay_period_id
        ), worked AS (
            SELECT o.tenant_id, o.employee_id, p.pay_period_id,
                   sum(o.worked_hours) AS worked_hours,
                   CASE WHEN count(DISTINCT o.currency_code) = 1 THEN sum(o.reported_cost) END
                       AS reported_cost
            FROM core.overtime_event o
            LEFT JOIN LATERAL (
                SELECT paid.pay_period_id
                FROM paid
                JOIN core.pay_period pp USING (tenant_id, pay_period_id)
                WHERE paid.tenant_id = o.tenant_id AND paid.employee_id = o.employee_id
                  AND o.work_date BETWEEN pp.period_start AND pp.period_end
                ORDER BY pp.period_start, pp.pay_period_id
                LIMIT 1
            ) p ON true
            GROUP BY o.tenant_id, o.employee_id, p.pay_period_id
        )
        SELECT tenant_id, employee_id, pay_period_id,
               coalesce(worked.worked_hours, 0) AS worked_hours,
               coalesce(paid.paid_hours, 0) AS paid_hours,
               coalesce(worked.worked_hours, 0) - coalesce(paid.paid_hours, 0) AS hours_difference,
               worked.reported_cost, paid.paid_cost,
               coalesce(paid.unconfirmed_lines, 0) AS unconfirmed_lines
        FROM paid FULL JOIN worked USING (tenant_id, employee_id, pay_period_id)
    """,
    "attendance_vs_schedule": """
        WITH planned AS (
            SELECT tenant_id, employee_id, work_date,
                   sum(extract(epoch FROM planned_end - planned_start) / 60)::integer AS planned_minutes
            FROM core.scheduled_shift GROUP BY tenant_id, employee_id, work_date
        ), clocked AS (
            SELECT tenant_id, employee_id, work_date, sum(worked_minutes)::integer AS clocked_minutes,
                   count(*) FILTER (WHERE worked_minutes IS NULL) AS incomplete_records
            FROM core.attendance_record GROUP BY tenant_id, employee_id, work_date
        ), overtime AS (
            SELECT tenant_id, employee_id, work_date, sum(worked_hours) * 60 AS overtime_minutes
            FROM core.overtime_event GROUP BY tenant_id, employee_id, work_date
        )
        SELECT tenant_id, employee_id, work_date,
               coalesce(planned_minutes, 0) AS planned_minutes,
               clocked_minutes,
               coalesce(incomplete_records, 0) AS incomplete_records,
               coalesce(overtime_minutes, 0)::integer AS overtime_minutes,
               greatest(clocked_minutes - coalesce(planned_minutes, 0) - coalesce(overtime_minutes, 0), 0)
                   ::integer AS unrecorded_extra_minutes
        FROM planned
        FULL JOIN clocked USING (tenant_id, employee_id, work_date)
        FULL JOIN overtime USING (tenant_id, employee_id, work_date)
    """,
    # One row per quantity unit, because cases and kilograms cannot be added. Overtime hours are
    # therefore repeated when a site reports several units on one date.
    "overtime_vs_output": """
        WITH output AS (
            SELECT r.tenant_id, l.facility_id, r.production_date AS work_date, r.quantity_unit,
                   sum(r.planned_quantity) AS planned_quantity,
                   sum(r.actual_quantity) AS actual_quantity,
                   sum(r.downtime_minutes) AS downtime_minutes
            FROM core.production_record r
            JOIN core.production_line l USING (tenant_id, production_line_id)
            GROUP BY r.tenant_id, l.facility_id, r.production_date, r.quantity_unit
        ), overtime AS (
            SELECT tenant_id, facility_id, work_date, sum(worked_hours) AS worked_hours
            FROM core.overtime_event GROUP BY tenant_id, facility_id, work_date
        )
        SELECT tenant_id, facility_id, work_date, quantity_unit,
               planned_quantity, actual_quantity, downtime_minutes,
               coalesce(worked_hours, 0) AS overtime_hours
        FROM output FULL JOIN overtime USING (tenant_id, facility_id, work_date)
    """,
}


def upgrade() -> None:
    op.execute(CREATE_ROLES)
    for table in TENANT_TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(
            f"CREATE POLICY tenant_isolation ON {table}"
            " USING (tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid)"
        )
    op.execute("CREATE SCHEMA analytics")
    for name, query in VIEWS.items():
        op.execute(f"CREATE VIEW analytics.{name} WITH (security_invoker = true) AS {query}")
    for grant in GRANTS:
        op.execute(grant)


def downgrade() -> None:
    op.execute("DROP SCHEMA analytics CASCADE")
    for table in TENANT_TABLES:
        op.execute(f"DROP POLICY tenant_isolation ON {table}")
        op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")
    for schema in ("platform", "ingest", "core"):
        op.execute(f"REVOKE ALL ON ALL TABLES IN SCHEMA {schema} FROM oti_app, oti_reporting")
        op.execute(f"REVOKE ALL ON SCHEMA {schema} FROM oti_app, oti_reporting")
