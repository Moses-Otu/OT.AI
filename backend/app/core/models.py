"""Tables in the platform schema: customers, users, roles, audit log and jobs."""

import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, Index, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, CreatedAt, Pk, TenantOwned


class Tenant(Base):
    __tablename__ = "tenant"
    __table_args__ = {"schema": "platform"}

    tenant_id: Mapped[Pk]
    name: Mapped[str]
    status: Mapped[str] = mapped_column(server_default="active")
    llm_suggestions_enabled: Mapped[bool] = mapped_column(server_default=text("false"))
    created_at: Mapped[CreatedAt]


class AppUser(Base):
    __tablename__ = "app_user"
    __table_args__ = {"schema": "platform"}

    app_user_id: Mapped[Pk]
    email: Mapped[str] = mapped_column(unique=True)
    created_at: Mapped[CreatedAt]


class Membership(Base):
    __tablename__ = "membership"
    __table_args__ = (
        CheckConstraint("role IN ('admin', 'mapping_approver', 'hr_payroll', 'analyst')", name="role"),
        {"schema": "platform"},
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("platform.tenant.tenant_id"), primary_key=True)
    app_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("platform.app_user.app_user_id"), primary_key=True
    )
    role: Mapped[str] = mapped_column(primary_key=True)


class AuditLog(TenantOwned, Base):
    __tablename__ = "audit_log"
    __table_args__ = (Index(None, "tenant_id", "occurred_at"), {"schema": "platform"})

    audit_log_id: Mapped[Pk]
    app_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("platform.app_user.app_user_id"))
    action: Mapped[str]
    object_type: Mapped[str]
    object_id: Mapped[uuid.UUID | None]
    occurred_at: Mapped[CreatedAt]


class Job(TenantOwned, Base):
    __tablename__ = "job"
    __table_args__ = (
        CheckConstraint("status IN ('queued', 'running', 'succeeded', 'failed')", name="status"),
        Index("ix_job_queue", "run_after", postgresql_where=text("status = 'queued'")),
        {"schema": "platform"},
    )

    job_id: Mapped[Pk]
    job_type: Mapped[str]
    object_id: Mapped[uuid.UUID]
    status: Mapped[str] = mapped_column(server_default="queued")
    attempts: Mapped[int] = mapped_column(server_default="0")
    run_after: Mapped[CreatedAt]
    locked_at: Mapped[datetime | None]
    last_error: Mapped[str | None]
