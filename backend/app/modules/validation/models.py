import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, Index
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, Pk, TenantOwned, tenant_fk


class RawRow(TenantOwned, Base):
    __tablename__ = "raw_row"
    __table_args__ = (tenant_fk("ingest.dataset_version"), {"schema": "ingest"})

    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("platform.tenant.tenant_id"), primary_key=True)
    dataset_version_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    source_row_number: Mapped[int] = mapped_column(primary_key=True)
    row_data: Mapped[dict] = mapped_column(JSONB)


class RowIssue(TenantOwned, Base):
    __tablename__ = "row_issue"
    __table_args__ = (
        tenant_fk("ingest.ingestion_run"),
        CheckConstraint("severity IN ('error', 'warning')", name="severity"),
        Index(None, "tenant_id", "ingestion_run_id"),
        {"schema": "ingest"},
    )

    row_issue_id: Mapped[Pk]
    ingestion_run_id: Mapped[uuid.UUID]
    source_row_number: Mapped[int | None]
    severity: Mapped[str]
    issue_code: Mapped[str]
    source_name: Mapped[str | None]
    resolution: Mapped[str | None]
    resolved_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("platform.app_user.app_user_id"))
    resolved_at: Mapped[datetime | None]
