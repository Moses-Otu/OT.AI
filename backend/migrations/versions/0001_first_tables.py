"""Create the platform, ingest and core tables.

Generated from the SQLAlchemy models. Security and views are in 0002.
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")
    for schema in ("platform", "ingest", "core"):
        op.execute(f"CREATE SCHEMA {schema}")
    op.create_table(
        "app_user",
        sa.Column("app_user_id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column("email", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("app_user_id", name=op.f("pk_app_user")),
        sa.UniqueConstraint("email", name=op.f("uq_app_user_email")),
        schema="platform",
    )
    op.create_table(
        "tenant",
        sa.Column("tenant_id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), server_default="active", nullable=False),
        sa.Column("llm_suggestions_enabled", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("tenant_id", name=op.f("pk_tenant")),
        schema="platform",
    )
    op.create_table(
        "department",
        sa.Column("department_id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("parent_department_id", sa.Uuid(), nullable=True),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["tenant_id", "parent_department_id"],
            ["core.department.tenant_id", "core.department.department_id"],
            name=op.f("fk_department_tenant_id_parent_department_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["platform.tenant.tenant_id"], name=op.f("fk_department_tenant_id")
        ),
        sa.PrimaryKeyConstraint("department_id", name=op.f("pk_department")),
        sa.UniqueConstraint("tenant_id", "department_id", name=op.f("uq_department_tenant_id_department_id")),
        schema="core",
    )
    op.create_table(
        "employee",
        sa.Column("employee_id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column("hire_date", sa.Date(), nullable=True),
        sa.Column("termination_date", sa.Date(), nullable=True),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["platform.tenant.tenant_id"], name=op.f("fk_employee_tenant_id")
        ),
        sa.PrimaryKeyConstraint("employee_id", name=op.f("pk_employee")),
        sa.UniqueConstraint("tenant_id", "employee_id", name=op.f("uq_employee_tenant_id_employee_id")),
        schema="core",
    )
    op.create_table(
        "facility",
        sa.Column("facility_id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("facility_type", sa.Text(), nullable=True),
        sa.Column("country_code", sa.CHAR(length=2), nullable=True),
        sa.Column("timezone", sa.Text(), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["platform.tenant.tenant_id"], name=op.f("fk_facility_tenant_id")
        ),
        sa.PrimaryKeyConstraint("facility_id", name=op.f("pk_facility")),
        sa.UniqueConstraint("tenant_id", "facility_id", name=op.f("uq_facility_tenant_id_facility_id")),
        schema="core",
    )
    op.create_table(
        "overtime_category",
        sa.Column("overtime_category_id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["platform.tenant.tenant_id"], name=op.f("fk_overtime_category_tenant_id")
        ),
        sa.PrimaryKeyConstraint("overtime_category_id", name=op.f("pk_overtime_category")),
        sa.UniqueConstraint("tenant_id", "name", name=op.f("uq_overtime_category_tenant_id_name")),
        sa.UniqueConstraint(
            "tenant_id",
            "overtime_category_id",
            name=op.f("uq_overtime_category_tenant_id_overtime_category_id"),
        ),
        schema="core",
    )
    op.create_table(
        "pay_element",
        sa.Column("pay_element_id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column("code", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=True),
        sa.Column("is_overtime", sa.Boolean(), nullable=True),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["platform.tenant.tenant_id"], name=op.f("fk_pay_element_tenant_id")
        ),
        sa.PrimaryKeyConstraint("pay_element_id", name=op.f("pk_pay_element")),
        sa.UniqueConstraint("tenant_id", "code", name=op.f("uq_pay_element_tenant_id_code")),
        sa.UniqueConstraint(
            "tenant_id", "pay_element_id", name=op.f("uq_pay_element_tenant_id_pay_element_id")
        ),
        schema="core",
    )
    op.create_table(
        "pay_period",
        sa.Column("pay_period_id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column("pay_calendar", sa.Text(), nullable=False),
        sa.Column("period_start", sa.Date(), nullable=False),
        sa.Column("period_end", sa.Date(), nullable=False),
        sa.Column("payment_date", sa.Date(), nullable=True),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.CheckConstraint("period_end >= period_start", name=op.f("ck_pay_period_dates")),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["platform.tenant.tenant_id"], name=op.f("fk_pay_period_tenant_id")
        ),
        sa.PrimaryKeyConstraint("pay_period_id", name=op.f("pk_pay_period")),
        sa.UniqueConstraint(
            "tenant_id",
            "pay_calendar",
            "period_start",
            name=op.f("uq_pay_period_tenant_id_pay_calendar_period_start"),
        ),
        sa.UniqueConstraint("tenant_id", "pay_period_id", name=op.f("uq_pay_period_tenant_id_pay_period_id")),
        schema="core",
    )
    op.create_table(
        "source_system",
        sa.Column("source_system_id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["platform.tenant.tenant_id"], name=op.f("fk_source_system_tenant_id")
        ),
        sa.PrimaryKeyConstraint("source_system_id", name=op.f("pk_source_system")),
        sa.UniqueConstraint("tenant_id", "name", name=op.f("uq_source_system_tenant_id_name")),
        sa.UniqueConstraint(
            "tenant_id", "source_system_id", name=op.f("uq_source_system_tenant_id_source_system_id")
        ),
        schema="ingest",
    )
    op.create_table(
        "audit_log",
        sa.Column("audit_log_id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column("app_user_id", sa.Uuid(), nullable=True),
        sa.Column("action", sa.Text(), nullable=False),
        sa.Column("object_type", sa.Text(), nullable=False),
        sa.Column("object_id", sa.Uuid(), nullable=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["app_user_id"], ["platform.app_user.app_user_id"], name=op.f("fk_audit_log_app_user_id")
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["platform.tenant.tenant_id"], name=op.f("fk_audit_log_tenant_id")
        ),
        sa.PrimaryKeyConstraint("audit_log_id", name=op.f("pk_audit_log")),
        schema="platform",
    )
    op.create_index(
        op.f("ix_audit_log_tenant_id_occurred_at"),
        "audit_log",
        ["tenant_id", "occurred_at"],
        unique=False,
        schema="platform",
    )
    op.create_table(
        "job",
        sa.Column("job_id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column("job_type", sa.Text(), nullable=False),
        sa.Column("object_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.Text(), server_default="queued", nullable=False),
        sa.Column("attempts", sa.Integer(), server_default="0", nullable=False),
        sa.Column("run_after", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("locked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "status IN ('queued', 'running', 'succeeded', 'failed')", name=op.f("ck_job_status")
        ),
        sa.ForeignKeyConstraint(["tenant_id"], ["platform.tenant.tenant_id"], name=op.f("fk_job_tenant_id")),
        sa.PrimaryKeyConstraint("job_id", name=op.f("pk_job")),
        schema="platform",
    )
    op.create_index(
        "ix_job_queue",
        "job",
        ["run_after"],
        unique=False,
        schema="platform",
        postgresql_where=sa.text("status = 'queued'"),
    )
    op.create_table(
        "membership",
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("app_user_id", sa.Uuid(), nullable=False),
        sa.Column("role", sa.Text(), nullable=False),
        sa.CheckConstraint(
            "role IN ('admin', 'mapping_approver', 'hr_payroll', 'analyst')", name=op.f("ck_membership_role")
        ),
        sa.ForeignKeyConstraint(
            ["app_user_id"], ["platform.app_user.app_user_id"], name=op.f("fk_membership_app_user_id")
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["platform.tenant.tenant_id"], name=op.f("fk_membership_tenant_id")
        ),
        sa.PrimaryKeyConstraint("tenant_id", "app_user_id", "role", name=op.f("pk_membership")),
        schema="platform",
    )
    op.create_table(
        "department_facility",
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("department_id", sa.Uuid(), nullable=False),
        sa.Column("facility_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["tenant_id", "department_id"],
            ["core.department.tenant_id", "core.department.department_id"],
            name=op.f("fk_department_facility_tenant_id_department_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "facility_id"],
            ["core.facility.tenant_id", "core.facility.facility_id"],
            name=op.f("fk_department_facility_tenant_id_facility_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["platform.tenant.tenant_id"], name=op.f("fk_department_facility_tenant_id")
        ),
        sa.PrimaryKeyConstraint(
            "tenant_id", "department_id", "facility_id", name=op.f("pk_department_facility")
        ),
        schema="core",
    )
    op.create_table(
        "employee_assignment",
        sa.Column("employee_assignment_id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column("employee_id", sa.Uuid(), nullable=False),
        sa.Column("department_id", sa.Uuid(), nullable=True),
        sa.Column("facility_id", sa.Uuid(), nullable=True),
        sa.Column("job_title", sa.Text(), nullable=True),
        sa.Column("grade", sa.Text(), nullable=True),
        sa.Column("employment_type", sa.Text(), nullable=True),
        sa.Column("cost_centre_code", sa.Text(), nullable=True),
        sa.Column("is_primary", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("valid_during", postgresql.DATERANGE(), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        postgresql.ExcludeConstraint(
            (sa.column("tenant_id"), "="),
            (sa.column("employee_id"), "="),
            (sa.column("valid_during"), "&&"),
            where=sa.text("is_primary"),
            using="gist",
            name="ex_employee_assignment_one_primary",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "department_id"],
            ["core.department.tenant_id", "core.department.department_id"],
            name=op.f("fk_employee_assignment_tenant_id_department_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "employee_id"],
            ["core.employee.tenant_id", "core.employee.employee_id"],
            name=op.f("fk_employee_assignment_tenant_id_employee_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "facility_id"],
            ["core.facility.tenant_id", "core.facility.facility_id"],
            name=op.f("fk_employee_assignment_tenant_id_facility_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["platform.tenant.tenant_id"], name=op.f("fk_employee_assignment_tenant_id")
        ),
        sa.PrimaryKeyConstraint("employee_assignment_id", name=op.f("pk_employee_assignment")),
        schema="core",
    )
    op.create_table(
        "employee_identifier",
        sa.Column("employee_identifier_id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column("employee_id", sa.Uuid(), nullable=False),
        sa.Column("source_system_id", sa.Uuid(), nullable=False),
        sa.Column("identifier_value", sa.Text(), nullable=False),
        sa.Column("valid_during", postgresql.DATERANGE(), server_default=sa.text("'(,)'"), nullable=False),
        sa.Column("match_method", sa.Text(), nullable=False),
        sa.Column("confirmed_by", sa.Uuid(), nullable=True),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        postgresql.ExcludeConstraint(
            (sa.column("tenant_id"), "="),
            (sa.column("source_system_id"), "="),
            (sa.column("identifier_value"), "="),
            (sa.column("valid_during"), "&&"),
            using="gist",
            name="ex_employee_identifier_no_overlap",
        ),
        sa.CheckConstraint(
            "match_method IN ('same_system', 'crosswalk', 'user_confirmed')",
            name=op.f("ck_employee_identifier_match_method"),
        ),
        sa.ForeignKeyConstraint(
            ["confirmed_by"],
            ["platform.app_user.app_user_id"],
            name=op.f("fk_employee_identifier_confirmed_by"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "employee_id"],
            ["core.employee.tenant_id", "core.employee.employee_id"],
            name=op.f("fk_employee_identifier_tenant_id_employee_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "source_system_id"],
            ["ingest.source_system.tenant_id", "ingest.source_system.source_system_id"],
            name=op.f("fk_employee_identifier_tenant_id_source_system_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["platform.tenant.tenant_id"], name=op.f("fk_employee_identifier_tenant_id")
        ),
        sa.PrimaryKeyConstraint("employee_identifier_id", name=op.f("pk_employee_identifier")),
        schema="core",
    )
    op.create_index(
        op.f("ix_employee_identifier_tenant_id_employee_id"),
        "employee_identifier",
        ["tenant_id", "employee_id"],
        unique=False,
        schema="core",
    )
    op.create_table(
        "employee_private",
        sa.Column("employee_id", sa.Uuid(), nullable=False),
        sa.Column("full_name", sa.Text(), nullable=True),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["tenant_id", "employee_id"],
            ["core.employee.tenant_id", "core.employee.employee_id"],
            name=op.f("fk_employee_private_tenant_id_employee_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["platform.tenant.tenant_id"], name=op.f("fk_employee_private_tenant_id")
        ),
        sa.PrimaryKeyConstraint("employee_id", name=op.f("pk_employee_private")),
        schema="core",
    )
    op.create_table(
        "production_line",
        sa.Column("production_line_id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column("facility_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["tenant_id", "facility_id"],
            ["core.facility.tenant_id", "core.facility.facility_id"],
            name=op.f("fk_production_line_tenant_id_facility_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["platform.tenant.tenant_id"], name=op.f("fk_production_line_tenant_id")
        ),
        sa.PrimaryKeyConstraint("production_line_id", name=op.f("pk_production_line")),
        sa.UniqueConstraint(
            "tenant_id", "production_line_id", name=op.f("uq_production_line_tenant_id_production_line_id")
        ),
        schema="core",
    )
    op.create_table(
        "shift_definition",
        sa.Column("shift_definition_id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column("facility_id", sa.Uuid(), nullable=True),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("start_local", sa.Time(), nullable=False),
        sa.Column("end_local", sa.Time(), nullable=False),
        sa.Column("break_minutes", sa.Integer(), nullable=True),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["tenant_id", "facility_id"],
            ["core.facility.tenant_id", "core.facility.facility_id"],
            name=op.f("fk_shift_definition_tenant_id_facility_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["platform.tenant.tenant_id"], name=op.f("fk_shift_definition_tenant_id")
        ),
        sa.PrimaryKeyConstraint("shift_definition_id", name=op.f("pk_shift_definition")),
        sa.UniqueConstraint(
            "tenant_id", "shift_definition_id", name=op.f("uq_shift_definition_tenant_id_shift_definition_id")
        ),
        schema="core",
    )
    op.create_table(
        "dataset",
        sa.Column("dataset_id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column("source_system_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("dataset_type", sa.Text(), nullable=False),
        sa.Column("load_mode", sa.Text(), nullable=False),
        sa.Column("attribute_priority", sa.Integer(), server_default="100", nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "load_mode IN ('replace_all', 'replace_period', 'upsert')", name=op.f("ck_dataset_load_mode")
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "source_system_id"],
            ["ingest.source_system.tenant_id", "ingest.source_system.source_system_id"],
            name=op.f("fk_dataset_tenant_id_source_system_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["platform.tenant.tenant_id"], name=op.f("fk_dataset_tenant_id")
        ),
        sa.PrimaryKeyConstraint("dataset_id", name=op.f("pk_dataset")),
        sa.UniqueConstraint("tenant_id", "dataset_id", name=op.f("uq_dataset_tenant_id_dataset_id")),
        sa.UniqueConstraint("tenant_id", "name", name=op.f("uq_dataset_tenant_id_name")),
        schema="ingest",
    )
    op.create_table(
        "dataset_version",
        sa.Column("dataset_version_id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column("dataset_id", sa.Uuid(), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("storage_key", sa.Text(), nullable=False),
        sa.Column("original_filename", sa.Text(), nullable=False),
        sa.Column("file_sha256", sa.CHAR(length=64), nullable=False),
        sa.Column("file_format", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("layout_fingerprint", sa.CHAR(length=64), nullable=True),
        sa.Column("row_count", sa.Integer(), nullable=True),
        sa.Column("period_covered", postgresql.DATERANGE(), nullable=True),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("uploaded_by", sa.Uuid(), nullable=True),
        sa.Column("received_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "status IN ('received', 'profiled', 'awaiting_approval', 'loading', 'loaded', 'failed', 'superseded')",
            name=op.f("ck_dataset_version_status"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "dataset_id"],
            ["ingest.dataset.tenant_id", "ingest.dataset.dataset_id"],
            name=op.f("fk_dataset_version_tenant_id_dataset_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["platform.tenant.tenant_id"], name=op.f("fk_dataset_version_tenant_id")
        ),
        sa.ForeignKeyConstraint(
            ["uploaded_by"], ["platform.app_user.app_user_id"], name=op.f("fk_dataset_version_uploaded_by")
        ),
        sa.PrimaryKeyConstraint("dataset_version_id", name=op.f("pk_dataset_version")),
        sa.UniqueConstraint(
            "tenant_id",
            "dataset_id",
            "file_sha256",
            name=op.f("uq_dataset_version_tenant_id_dataset_id_file_sha256"),
        ),
        sa.UniqueConstraint(
            "tenant_id",
            "dataset_id",
            "version_number",
            name=op.f("uq_dataset_version_tenant_id_dataset_id_version_number"),
        ),
        sa.UniqueConstraint(
            "tenant_id", "dataset_version_id", name=op.f("uq_dataset_version_tenant_id_dataset_version_id")
        ),
        schema="ingest",
    )
    op.create_table(
        "mapping_version",
        sa.Column("mapping_version_id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column("dataset_id", sa.Uuid(), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("layout_fingerprint", sa.CHAR(length=64), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("record_key_columns", postgresql.ARRAY(sa.Text()), nullable=True),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("approved_by", sa.Uuid(), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "(status IN ('approved', 'retired')) = (approved_by IS NOT NULL AND approved_at IS NOT NULL)",
            name=op.f("ck_mapping_version_approval"),
        ),
        sa.CheckConstraint(
            "status IN ('draft', 'in_review', 'approved', 'retired')", name=op.f("ck_mapping_version_status")
        ),
        sa.ForeignKeyConstraint(
            ["approved_by"], ["platform.app_user.app_user_id"], name=op.f("fk_mapping_version_approved_by")
        ),
        sa.ForeignKeyConstraint(
            ["created_by"], ["platform.app_user.app_user_id"], name=op.f("fk_mapping_version_created_by")
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "dataset_id"],
            ["ingest.dataset.tenant_id", "ingest.dataset.dataset_id"],
            name=op.f("fk_mapping_version_tenant_id_dataset_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["platform.tenant.tenant_id"], name=op.f("fk_mapping_version_tenant_id")
        ),
        sa.PrimaryKeyConstraint("mapping_version_id", name=op.f("pk_mapping_version")),
        sa.UniqueConstraint(
            "tenant_id",
            "dataset_id",
            "version_number",
            name=op.f("uq_mapping_version_tenant_id_dataset_id_version_number"),
        ),
        sa.UniqueConstraint(
            "tenant_id", "mapping_version_id", name=op.f("uq_mapping_version_tenant_id_mapping_version_id")
        ),
        schema="ingest",
    )
    op.create_index(
        "uq_mapping_version_one_approved_per_layout",
        "mapping_version",
        ["tenant_id", "dataset_id", "layout_fingerprint"],
        unique=True,
        schema="ingest",
        postgresql_where=sa.text("status = 'approved'"),
    )
    op.create_table(
        "reference_code",
        sa.Column("reference_code_id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column("source_system_id", sa.Uuid(), nullable=False),
        sa.Column("code_type", sa.Text(), nullable=False),
        sa.Column("code_scope", sa.Text(), server_default="", nullable=False),
        sa.Column("source_code", sa.Text(), nullable=False),
        sa.Column("department_id", sa.Uuid(), nullable=True),
        sa.Column("facility_id", sa.Uuid(), nullable=True),
        sa.Column("production_line_id", sa.Uuid(), nullable=True),
        sa.Column("shift_definition_id", sa.Uuid(), nullable=True),
        sa.Column("overtime_category_id", sa.Uuid(), nullable=True),
        sa.Column("pay_element_id", sa.Uuid(), nullable=True),
        sa.Column("confirmed_by", sa.Uuid(), nullable=True),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "code_type IN ('department', 'facility', 'production_line', 'shift_definition', 'overtime_category', 'pay_element')",
            name=op.f("ck_reference_code_code_type"),
        ),
        sa.CheckConstraint(
            "num_nonnulls(department_id, facility_id, production_line_id, shift_definition_id, overtime_category_id, pay_element_id) = 1",
            name=op.f("ck_reference_code_one_target"),
        ),
        sa.ForeignKeyConstraint(
            ["confirmed_by"], ["platform.app_user.app_user_id"], name=op.f("fk_reference_code_confirmed_by")
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "department_id"],
            ["core.department.tenant_id", "core.department.department_id"],
            name=op.f("fk_reference_code_tenant_id_department_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "facility_id"],
            ["core.facility.tenant_id", "core.facility.facility_id"],
            name=op.f("fk_reference_code_tenant_id_facility_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "overtime_category_id"],
            ["core.overtime_category.tenant_id", "core.overtime_category.overtime_category_id"],
            name=op.f("fk_reference_code_tenant_id_overtime_category_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "pay_element_id"],
            ["core.pay_element.tenant_id", "core.pay_element.pay_element_id"],
            name=op.f("fk_reference_code_tenant_id_pay_element_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "production_line_id"],
            ["core.production_line.tenant_id", "core.production_line.production_line_id"],
            name=op.f("fk_reference_code_tenant_id_production_line_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "shift_definition_id"],
            ["core.shift_definition.tenant_id", "core.shift_definition.shift_definition_id"],
            name=op.f("fk_reference_code_tenant_id_shift_definition_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "source_system_id"],
            ["ingest.source_system.tenant_id", "ingest.source_system.source_system_id"],
            name=op.f("fk_reference_code_tenant_id_source_system_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["platform.tenant.tenant_id"], name=op.f("fk_reference_code_tenant_id")
        ),
        sa.PrimaryKeyConstraint("reference_code_id", name=op.f("pk_reference_code")),
        sa.UniqueConstraint(
            "tenant_id",
            "source_system_id",
            "code_type",
            "code_scope",
            "source_code",
            name=op.f("uq_reference_code_tenant_id_source_system_id_code_type_code_scope_source_code"),
        ),
        schema="ingest",
    )
    op.create_table(
        "ingestion_run",
        sa.Column("ingestion_run_id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column("dataset_version_id", sa.Uuid(), nullable=False),
        sa.Column("mapping_version_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("rows_read", sa.Integer(), nullable=True),
        sa.Column("rows_loaded", sa.Integer(), nullable=True),
        sa.Column("rows_held", sa.Integer(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "status <> 'succeeded' OR (num_nulls(rows_read, rows_loaded, rows_held) = 0 AND rows_read = rows_loaded + rows_held)",
            name=op.f("ck_ingestion_run_rows_balance"),
        ),
        sa.CheckConstraint(
            "status IN ('running', 'succeeded', 'failed')", name=op.f("ck_ingestion_run_status")
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "dataset_version_id"],
            ["ingest.dataset_version.tenant_id", "ingest.dataset_version.dataset_version_id"],
            name=op.f("fk_ingestion_run_tenant_id_dataset_version_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "mapping_version_id"],
            ["ingest.mapping_version.tenant_id", "ingest.mapping_version.mapping_version_id"],
            name=op.f("fk_ingestion_run_tenant_id_mapping_version_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["platform.tenant.tenant_id"], name=op.f("fk_ingestion_run_tenant_id")
        ),
        sa.PrimaryKeyConstraint("ingestion_run_id", name=op.f("pk_ingestion_run")),
        sa.UniqueConstraint(
            "tenant_id", "ingestion_run_id", name=op.f("uq_ingestion_run_tenant_id_ingestion_run_id")
        ),
        schema="ingest",
    )
    op.create_table(
        "mapping_event",
        sa.Column("mapping_event_id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column("mapping_version_id", sa.Uuid(), nullable=False),
        sa.Column("event_type", sa.Text(), nullable=False),
        sa.Column("app_user_id", sa.Uuid(), nullable=True),
        sa.Column("source_name", sa.Text(), nullable=True),
        sa.Column("old_value", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("new_value", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "event_type IN ('created', 'field_decided', 'submitted', 'changes_requested', 'approved', 'retired')",
            name=op.f("ck_mapping_event_event_type"),
        ),
        sa.CheckConstraint(
            "event_type NOT IN ('field_decided', 'submitted', 'changes_requested', 'approved') OR app_user_id IS NOT NULL",
            name=op.f("ck_mapping_event_has_user"),
        ),
        sa.ForeignKeyConstraint(
            ["app_user_id"], ["platform.app_user.app_user_id"], name=op.f("fk_mapping_event_app_user_id")
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "mapping_version_id"],
            ["ingest.mapping_version.tenant_id", "ingest.mapping_version.mapping_version_id"],
            name=op.f("fk_mapping_event_tenant_id_mapping_version_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["platform.tenant.tenant_id"], name=op.f("fk_mapping_event_tenant_id")
        ),
        sa.PrimaryKeyConstraint("mapping_event_id", name=op.f("pk_mapping_event")),
        schema="ingest",
    )
    op.create_index(
        op.f("ix_mapping_event_tenant_id_mapping_version_id"),
        "mapping_event",
        ["tenant_id", "mapping_version_id"],
        unique=False,
        schema="ingest",
    )
    op.create_table(
        "raw_row",
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("dataset_version_id", sa.Uuid(), nullable=False),
        sa.Column("source_row_number", sa.Integer(), nullable=False),
        sa.Column("row_data", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.ForeignKeyConstraint(
            ["tenant_id", "dataset_version_id"],
            ["ingest.dataset_version.tenant_id", "ingest.dataset_version.dataset_version_id"],
            name=op.f("fk_raw_row_tenant_id_dataset_version_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["platform.tenant.tenant_id"], name=op.f("fk_raw_row_tenant_id")
        ),
        sa.PrimaryKeyConstraint(
            "tenant_id", "dataset_version_id", "source_row_number", name=op.f("pk_raw_row")
        ),
        schema="ingest",
    )
    op.create_table(
        "source_column",
        sa.Column("source_column_id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column("dataset_version_id", sa.Uuid(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("source_name", sa.Text(), nullable=False),
        sa.Column("inferred_type", sa.Text(), nullable=True),
        sa.Column("inferred_unit", sa.Text(), nullable=True),
        sa.Column("is_suspected_sensitive", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["tenant_id", "dataset_version_id"],
            ["ingest.dataset_version.tenant_id", "ingest.dataset_version.dataset_version_id"],
            name=op.f("fk_source_column_tenant_id_dataset_version_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["platform.tenant.tenant_id"], name=op.f("fk_source_column_tenant_id")
        ),
        sa.PrimaryKeyConstraint("source_column_id", name=op.f("pk_source_column")),
        sa.UniqueConstraint(
            "tenant_id",
            "dataset_version_id",
            "position",
            name=op.f("uq_source_column_tenant_id_dataset_version_id_position"),
        ),
        sa.UniqueConstraint(
            "tenant_id", "source_column_id", name=op.f("uq_source_column_tenant_id_source_column_id")
        ),
        schema="ingest",
    )
    op.create_table(
        "suggestion_run",
        sa.Column("suggestion_run_id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column("dataset_version_id", sa.Uuid(), nullable=False),
        sa.Column("source", sa.Text(), nullable=False),
        sa.Column("provider", sa.Text(), nullable=True),
        sa.Column("model", sa.Text(), nullable=True),
        sa.Column("prompt_version", sa.Text(), nullable=True),
        sa.Column("contract_version", sa.Text(), nullable=True),
        sa.Column("catalogue_version", sa.Text(), nullable=False),
        sa.Column("request_payload", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("request_sha256", sa.CHAR(length=64), nullable=True),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("input_tokens", sa.Integer(), nullable=True),
        sa.Column("output_tokens", sa.Integer(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "source <> 'llm' OR num_nulls(provider, model, prompt_version, contract_version, request_payload, request_sha256) = 0",
            name=op.f("ck_suggestion_run_llm_details"),
        ),
        sa.CheckConstraint(
            "source IN ('rules', 'previous_version', 'llm')", name=op.f("ck_suggestion_run_source")
        ),
        sa.CheckConstraint(
            "status IN ('succeeded', 'refused', 'invalid', 'failed')", name=op.f("ck_suggestion_run_status")
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "dataset_version_id"],
            ["ingest.dataset_version.tenant_id", "ingest.dataset_version.dataset_version_id"],
            name=op.f("fk_suggestion_run_tenant_id_dataset_version_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["platform.tenant.tenant_id"], name=op.f("fk_suggestion_run_tenant_id")
        ),
        sa.PrimaryKeyConstraint("suggestion_run_id", name=op.f("pk_suggestion_run")),
        sa.UniqueConstraint(
            "tenant_id", "suggestion_run_id", name=op.f("uq_suggestion_run_tenant_id_suggestion_run_id")
        ),
        schema="ingest",
    )
    op.create_table(
        "overtime_event",
        sa.Column("overtime_event_id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column("overtime_category_id", sa.Uuid(), nullable=True),
        sa.Column("facility_id", sa.Uuid(), nullable=True),
        sa.Column("department_id", sa.Uuid(), nullable=True),
        sa.Column("work_date", sa.Date(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("requested_hours", sa.Numeric(precision=6, scale=2), nullable=True),
        sa.Column("approved_hours", sa.Numeric(precision=6, scale=2), nullable=True),
        sa.Column("worked_hours", sa.Numeric(precision=6, scale=2), nullable=True),
        sa.Column("reported_cost", sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column("currency_code", sa.CHAR(length=3), nullable=True),
        sa.Column("approval_status", sa.Text(), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("employee_id", sa.Uuid(), nullable=False),
        sa.Column("dataset_id", sa.Uuid(), nullable=False),
        sa.Column("ingestion_run_id", sa.Uuid(), nullable=False),
        sa.Column("source_row_number", sa.Integer(), nullable=False),
        sa.Column("source_record_key", sa.Text(), nullable=False),
        sa.Column("loaded_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "reported_cost IS NULL OR currency_code IS NOT NULL", name=op.f("ck_overtime_event_currency")
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "dataset_id"],
            ["ingest.dataset.tenant_id", "ingest.dataset.dataset_id"],
            name=op.f("fk_overtime_event_tenant_id_dataset_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "department_id"],
            ["core.department.tenant_id", "core.department.department_id"],
            name=op.f("fk_overtime_event_tenant_id_department_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "employee_id"],
            ["core.employee.tenant_id", "core.employee.employee_id"],
            name=op.f("fk_overtime_event_tenant_id_employee_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "facility_id"],
            ["core.facility.tenant_id", "core.facility.facility_id"],
            name=op.f("fk_overtime_event_tenant_id_facility_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "ingestion_run_id"],
            ["ingest.ingestion_run.tenant_id", "ingest.ingestion_run.ingestion_run_id"],
            name=op.f("fk_overtime_event_tenant_id_ingestion_run_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "overtime_category_id"],
            ["core.overtime_category.tenant_id", "core.overtime_category.overtime_category_id"],
            name=op.f("fk_overtime_event_tenant_id_overtime_category_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["platform.tenant.tenant_id"], name=op.f("fk_overtime_event_tenant_id")
        ),
        sa.PrimaryKeyConstraint("overtime_event_id", name=op.f("pk_overtime_event")),
        sa.UniqueConstraint(
            "tenant_id",
            "dataset_id",
            "source_record_key",
            name=op.f("uq_overtime_event_tenant_id_dataset_id_source_record_key"),
        ),
        schema="core",
    )
    op.create_index(
        op.f("ix_overtime_event_tenant_id_employee_id_work_date"),
        "overtime_event",
        ["tenant_id", "employee_id", "work_date"],
        unique=False,
        schema="core",
    )
    op.create_index(
        op.f("ix_overtime_event_tenant_id_ingestion_run_id"),
        "overtime_event",
        ["tenant_id", "ingestion_run_id"],
        unique=False,
        schema="core",
    )
    op.create_index(
        op.f("ix_overtime_event_tenant_id_work_date"),
        "overtime_event",
        ["tenant_id", "work_date"],
        unique=False,
        schema="core",
    )
    op.create_table(
        "payroll_line",
        sa.Column("payroll_line_id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column("pay_period_id", sa.Uuid(), nullable=False),
        sa.Column("pay_element_id", sa.Uuid(), nullable=False),
        sa.Column("department_id", sa.Uuid(), nullable=True),
        sa.Column("earned_during", postgresql.DATERANGE(), nullable=True),
        sa.Column("hours", sa.Numeric(precision=8, scale=2), nullable=True),
        sa.Column("amount", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("currency_code", sa.CHAR(length=3), nullable=False),
        sa.Column("employee_id", sa.Uuid(), nullable=False),
        sa.Column("dataset_id", sa.Uuid(), nullable=False),
        sa.Column("ingestion_run_id", sa.Uuid(), nullable=False),
        sa.Column("source_row_number", sa.Integer(), nullable=False),
        sa.Column("source_record_key", sa.Text(), nullable=False),
        sa.Column("loaded_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["tenant_id", "dataset_id"],
            ["ingest.dataset.tenant_id", "ingest.dataset.dataset_id"],
            name=op.f("fk_payroll_line_tenant_id_dataset_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "department_id"],
            ["core.department.tenant_id", "core.department.department_id"],
            name=op.f("fk_payroll_line_tenant_id_department_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "employee_id"],
            ["core.employee.tenant_id", "core.employee.employee_id"],
            name=op.f("fk_payroll_line_tenant_id_employee_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "ingestion_run_id"],
            ["ingest.ingestion_run.tenant_id", "ingest.ingestion_run.ingestion_run_id"],
            name=op.f("fk_payroll_line_tenant_id_ingestion_run_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "pay_element_id"],
            ["core.pay_element.tenant_id", "core.pay_element.pay_element_id"],
            name=op.f("fk_payroll_line_tenant_id_pay_element_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "pay_period_id"],
            ["core.pay_period.tenant_id", "core.pay_period.pay_period_id"],
            name=op.f("fk_payroll_line_tenant_id_pay_period_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["platform.tenant.tenant_id"], name=op.f("fk_payroll_line_tenant_id")
        ),
        sa.PrimaryKeyConstraint("payroll_line_id", name=op.f("pk_payroll_line")),
        sa.UniqueConstraint(
            "tenant_id",
            "dataset_id",
            "source_record_key",
            name=op.f("uq_payroll_line_tenant_id_dataset_id_source_record_key"),
        ),
        schema="core",
    )
    op.create_index(
        op.f("ix_payroll_line_tenant_id_employee_id_pay_period_id"),
        "payroll_line",
        ["tenant_id", "employee_id", "pay_period_id"],
        unique=False,
        schema="core",
    )
    op.create_index(
        op.f("ix_payroll_line_tenant_id_ingestion_run_id"),
        "payroll_line",
        ["tenant_id", "ingestion_run_id"],
        unique=False,
        schema="core",
    )
    op.create_table(
        "production_record",
        sa.Column("production_record_id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column("production_line_id", sa.Uuid(), nullable=False),
        sa.Column("shift_definition_id", sa.Uuid(), nullable=True),
        sa.Column("production_date", sa.Date(), nullable=False),
        sa.Column("product_code", sa.Text(), nullable=True),
        sa.Column("planned_quantity", sa.Numeric(precision=16, scale=3), nullable=True),
        sa.Column("actual_quantity", sa.Numeric(precision=16, scale=3), nullable=True),
        sa.Column("quantity_unit", sa.Text(), nullable=False),
        sa.Column("downtime_minutes", sa.Integer(), nullable=True),
        sa.Column("dataset_id", sa.Uuid(), nullable=False),
        sa.Column("ingestion_run_id", sa.Uuid(), nullable=False),
        sa.Column("source_row_number", sa.Integer(), nullable=False),
        sa.Column("source_record_key", sa.Text(), nullable=False),
        sa.Column("loaded_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["tenant_id", "dataset_id"],
            ["ingest.dataset.tenant_id", "ingest.dataset.dataset_id"],
            name=op.f("fk_production_record_tenant_id_dataset_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "ingestion_run_id"],
            ["ingest.ingestion_run.tenant_id", "ingest.ingestion_run.ingestion_run_id"],
            name=op.f("fk_production_record_tenant_id_ingestion_run_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "production_line_id"],
            ["core.production_line.tenant_id", "core.production_line.production_line_id"],
            name=op.f("fk_production_record_tenant_id_production_line_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "shift_definition_id"],
            ["core.shift_definition.tenant_id", "core.shift_definition.shift_definition_id"],
            name=op.f("fk_production_record_tenant_id_shift_definition_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["platform.tenant.tenant_id"], name=op.f("fk_production_record_tenant_id")
        ),
        sa.PrimaryKeyConstraint("production_record_id", name=op.f("pk_production_record")),
        sa.UniqueConstraint(
            "tenant_id",
            "dataset_id",
            "source_record_key",
            name=op.f("uq_production_record_tenant_id_dataset_id_source_record_key"),
        ),
        schema="core",
    )
    op.create_index(
        op.f("ix_production_record_tenant_id_ingestion_run_id"),
        "production_record",
        ["tenant_id", "ingestion_run_id"],
        unique=False,
        schema="core",
    )
    op.create_index(
        op.f("ix_production_record_tenant_id_production_date"),
        "production_record",
        ["tenant_id", "production_date"],
        unique=False,
        schema="core",
    )
    op.create_table(
        "scheduled_shift",
        sa.Column("scheduled_shift_id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column("shift_definition_id", sa.Uuid(), nullable=True),
        sa.Column("facility_id", sa.Uuid(), nullable=True),
        sa.Column("department_id", sa.Uuid(), nullable=True),
        sa.Column("work_date", sa.Date(), nullable=False),
        sa.Column("planned_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("planned_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("employee_id", sa.Uuid(), nullable=False),
        sa.Column("dataset_id", sa.Uuid(), nullable=False),
        sa.Column("ingestion_run_id", sa.Uuid(), nullable=False),
        sa.Column("source_row_number", sa.Integer(), nullable=False),
        sa.Column("source_record_key", sa.Text(), nullable=False),
        sa.Column("loaded_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.CheckConstraint("planned_end > planned_start", name=op.f("ck_scheduled_shift_times")),
        sa.ForeignKeyConstraint(
            ["tenant_id", "dataset_id"],
            ["ingest.dataset.tenant_id", "ingest.dataset.dataset_id"],
            name=op.f("fk_scheduled_shift_tenant_id_dataset_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "department_id"],
            ["core.department.tenant_id", "core.department.department_id"],
            name=op.f("fk_scheduled_shift_tenant_id_department_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "employee_id"],
            ["core.employee.tenant_id", "core.employee.employee_id"],
            name=op.f("fk_scheduled_shift_tenant_id_employee_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "facility_id"],
            ["core.facility.tenant_id", "core.facility.facility_id"],
            name=op.f("fk_scheduled_shift_tenant_id_facility_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "ingestion_run_id"],
            ["ingest.ingestion_run.tenant_id", "ingest.ingestion_run.ingestion_run_id"],
            name=op.f("fk_scheduled_shift_tenant_id_ingestion_run_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "shift_definition_id"],
            ["core.shift_definition.tenant_id", "core.shift_definition.shift_definition_id"],
            name=op.f("fk_scheduled_shift_tenant_id_shift_definition_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["platform.tenant.tenant_id"], name=op.f("fk_scheduled_shift_tenant_id")
        ),
        sa.PrimaryKeyConstraint("scheduled_shift_id", name=op.f("pk_scheduled_shift")),
        sa.UniqueConstraint(
            "tenant_id",
            "dataset_id",
            "source_record_key",
            name=op.f("uq_scheduled_shift_tenant_id_dataset_id_source_record_key"),
        ),
        sa.UniqueConstraint(
            "tenant_id", "scheduled_shift_id", name=op.f("uq_scheduled_shift_tenant_id_scheduled_shift_id")
        ),
        schema="core",
    )
    op.create_index(
        op.f("ix_scheduled_shift_tenant_id_employee_id_work_date"),
        "scheduled_shift",
        ["tenant_id", "employee_id", "work_date"],
        unique=False,
        schema="core",
    )
    op.create_index(
        op.f("ix_scheduled_shift_tenant_id_ingestion_run_id"),
        "scheduled_shift",
        ["tenant_id", "ingestion_run_id"],
        unique=False,
        schema="core",
    )
    op.create_table(
        "column_profile",
        sa.Column("source_column_id", sa.Uuid(), nullable=False),
        sa.Column("null_count", sa.Integer(), nullable=False),
        sa.Column("distinct_count", sa.Integer(), nullable=False),
        sa.Column("min_value", sa.Text(), nullable=True),
        sa.Column("max_value", sa.Text(), nullable=True),
        sa.Column("median_value", sa.Numeric(), nullable=True),
        sa.Column("format_patterns", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["tenant_id", "source_column_id"],
            ["ingest.source_column.tenant_id", "ingest.source_column.source_column_id"],
            name=op.f("fk_column_profile_tenant_id_source_column_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["platform.tenant.tenant_id"], name=op.f("fk_column_profile_tenant_id")
        ),
        sa.PrimaryKeyConstraint("source_column_id", name=op.f("pk_column_profile")),
        schema="ingest",
    )
    op.create_table(
        "mapping_suggestion",
        sa.Column("mapping_suggestion_id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column("suggestion_run_id", sa.Uuid(), nullable=False),
        sa.Column("source_column_id", sa.Uuid(), nullable=False),
        sa.Column("rank", sa.Integer(), nullable=False),
        sa.Column("target_table", sa.Text(), nullable=True),
        sa.Column("target_field", sa.Text(), nullable=True),
        sa.Column("conversion", sa.Text(), nullable=True),
        sa.Column("conversion_options", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("model_confidence", sa.Text(), nullable=True),
        sa.Column("confidence", sa.Text(), nullable=False),
        sa.Column("check_status", sa.Text(), nullable=False),
        sa.Column("check_failures", postgresql.ARRAY(sa.Text()), nullable=True),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "check_status IN ('passed', 'rejected')", name=op.f("ck_mapping_suggestion_check_status")
        ),
        sa.CheckConstraint(
            "confidence IN ('high', 'medium', 'low')", name=op.f("ck_mapping_suggestion_confidence")
        ),
        sa.CheckConstraint(
            "model_confidence IN ('high', 'medium', 'low')",
            name=op.f("ck_mapping_suggestion_model_confidence"),
        ),
        sa.CheckConstraint(
            "(target_table IS NULL) = (target_field IS NULL)", name=op.f("ck_mapping_suggestion_target")
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "source_column_id"],
            ["ingest.source_column.tenant_id", "ingest.source_column.source_column_id"],
            name=op.f("fk_mapping_suggestion_tenant_id_source_column_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "suggestion_run_id"],
            ["ingest.suggestion_run.tenant_id", "ingest.suggestion_run.suggestion_run_id"],
            name=op.f("fk_mapping_suggestion_tenant_id_suggestion_run_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["platform.tenant.tenant_id"], name=op.f("fk_mapping_suggestion_tenant_id")
        ),
        sa.PrimaryKeyConstraint("mapping_suggestion_id", name=op.f("pk_mapping_suggestion")),
        sa.UniqueConstraint(
            "tenant_id",
            "mapping_suggestion_id",
            name=op.f("uq_mapping_suggestion_tenant_id_mapping_suggestion_id"),
        ),
        sa.UniqueConstraint(
            "tenant_id",
            "suggestion_run_id",
            "source_column_id",
            "rank",
            name=op.f("uq_mapping_suggestion_tenant_id_suggestion_run_id_source_column_id_rank"),
        ),
        schema="ingest",
    )
    op.create_table(
        "row_issue",
        sa.Column("row_issue_id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column("ingestion_run_id", sa.Uuid(), nullable=False),
        sa.Column("source_row_number", sa.Integer(), nullable=True),
        sa.Column("severity", sa.Text(), nullable=False),
        sa.Column("issue_code", sa.Text(), nullable=False),
        sa.Column("source_name", sa.Text(), nullable=True),
        sa.Column("resolution", sa.Text(), nullable=True),
        sa.Column("resolved_by", sa.Uuid(), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.CheckConstraint("severity IN ('error', 'warning')", name=op.f("ck_row_issue_severity")),
        sa.ForeignKeyConstraint(
            ["resolved_by"], ["platform.app_user.app_user_id"], name=op.f("fk_row_issue_resolved_by")
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "ingestion_run_id"],
            ["ingest.ingestion_run.tenant_id", "ingest.ingestion_run.ingestion_run_id"],
            name=op.f("fk_row_issue_tenant_id_ingestion_run_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["platform.tenant.tenant_id"], name=op.f("fk_row_issue_tenant_id")
        ),
        sa.PrimaryKeyConstraint("row_issue_id", name=op.f("pk_row_issue")),
        schema="ingest",
    )
    op.create_index(
        op.f("ix_row_issue_tenant_id_ingestion_run_id"),
        "row_issue",
        ["tenant_id", "ingestion_run_id"],
        unique=False,
        schema="ingest",
    )
    op.create_table(
        "attendance_record",
        sa.Column("attendance_record_id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column("scheduled_shift_id", sa.Uuid(), nullable=True),
        sa.Column("facility_id", sa.Uuid(), nullable=True),
        sa.Column("department_id", sa.Uuid(), nullable=True),
        sa.Column("work_date", sa.Date(), nullable=False),
        sa.Column("clock_in", sa.DateTime(timezone=True), nullable=True),
        sa.Column("clock_out", sa.DateTime(timezone=True), nullable=True),
        sa.Column("worked_minutes", sa.Integer(), nullable=True),
        sa.Column("employee_id", sa.Uuid(), nullable=False),
        sa.Column("dataset_id", sa.Uuid(), nullable=False),
        sa.Column("ingestion_run_id", sa.Uuid(), nullable=False),
        sa.Column("source_row_number", sa.Integer(), nullable=False),
        sa.Column("source_record_key", sa.Text(), nullable=False),
        sa.Column("loaded_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.CheckConstraint("clock_out > clock_in", name=op.f("ck_attendance_record_times")),
        sa.ForeignKeyConstraint(
            ["tenant_id", "dataset_id"],
            ["ingest.dataset.tenant_id", "ingest.dataset.dataset_id"],
            name=op.f("fk_attendance_record_tenant_id_dataset_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "department_id"],
            ["core.department.tenant_id", "core.department.department_id"],
            name=op.f("fk_attendance_record_tenant_id_department_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "employee_id"],
            ["core.employee.tenant_id", "core.employee.employee_id"],
            name=op.f("fk_attendance_record_tenant_id_employee_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "facility_id"],
            ["core.facility.tenant_id", "core.facility.facility_id"],
            name=op.f("fk_attendance_record_tenant_id_facility_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "ingestion_run_id"],
            ["ingest.ingestion_run.tenant_id", "ingest.ingestion_run.ingestion_run_id"],
            name=op.f("fk_attendance_record_tenant_id_ingestion_run_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "scheduled_shift_id"],
            ["core.scheduled_shift.tenant_id", "core.scheduled_shift.scheduled_shift_id"],
            name=op.f("fk_attendance_record_tenant_id_scheduled_shift_id"),
            ondelete="SET NULL (scheduled_shift_id)",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["platform.tenant.tenant_id"], name=op.f("fk_attendance_record_tenant_id")
        ),
        sa.PrimaryKeyConstraint("attendance_record_id", name=op.f("pk_attendance_record")),
        sa.UniqueConstraint(
            "tenant_id",
            "dataset_id",
            "source_record_key",
            name=op.f("uq_attendance_record_tenant_id_dataset_id_source_record_key"),
        ),
        schema="core",
    )
    op.create_index(
        op.f("ix_attendance_record_tenant_id_employee_id_work_date"),
        "attendance_record",
        ["tenant_id", "employee_id", "work_date"],
        unique=False,
        schema="core",
    )
    op.create_index(
        op.f("ix_attendance_record_tenant_id_ingestion_run_id"),
        "attendance_record",
        ["tenant_id", "ingestion_run_id"],
        unique=False,
        schema="core",
    )
    op.create_index(
        op.f("ix_attendance_record_tenant_id_scheduled_shift_id"),
        "attendance_record",
        ["tenant_id", "scheduled_shift_id"],
        unique=False,
        schema="core",
    )
    op.create_table(
        "mapping_field",
        sa.Column("mapping_field_id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column("mapping_version_id", sa.Uuid(), nullable=False),
        sa.Column("source_name", sa.Text(), nullable=True),
        sa.Column("decision", sa.Text(), nullable=False),
        sa.Column("target_table", sa.Text(), nullable=True),
        sa.Column("target_field", sa.Text(), nullable=True),
        sa.Column("conversion", sa.Text(), nullable=True),
        sa.Column("conversion_options", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("question", sa.Text(), nullable=True),
        sa.Column("answer", sa.Text(), nullable=True),
        sa.Column("mapping_suggestion_id", sa.Uuid(), nullable=True),
        sa.Column("decided_by", sa.Uuid(), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "(decision = 'mapped') = (target_table IS NOT NULL AND target_field IS NOT NULL)",
            name=op.f("ck_mapping_field_target"),
        ),
        sa.CheckConstraint(
            "decision IN ('mapped', 'ignored', 'do_not_import', 'unresolved')",
            name=op.f("ck_mapping_field_decision"),
        ),
        sa.ForeignKeyConstraint(
            ["decided_by"], ["platform.app_user.app_user_id"], name=op.f("fk_mapping_field_decided_by")
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "mapping_suggestion_id"],
            ["ingest.mapping_suggestion.tenant_id", "ingest.mapping_suggestion.mapping_suggestion_id"],
            name=op.f("fk_mapping_field_tenant_id_mapping_suggestion_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "mapping_version_id"],
            ["ingest.mapping_version.tenant_id", "ingest.mapping_version.mapping_version_id"],
            name=op.f("fk_mapping_field_tenant_id_mapping_version_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["platform.tenant.tenant_id"], name=op.f("fk_mapping_field_tenant_id")
        ),
        sa.PrimaryKeyConstraint("mapping_field_id", name=op.f("pk_mapping_field")),
        schema="ingest",
    )
    op.create_index(
        op.f("ix_mapping_field_tenant_id_mapping_version_id"),
        "mapping_field",
        ["tenant_id", "mapping_version_id"],
        unique=False,
        schema="ingest",
    )


def downgrade() -> None:
    for schema in ("core", "ingest", "platform"):
        op.execute(f"DROP SCHEMA {schema} CASCADE")
