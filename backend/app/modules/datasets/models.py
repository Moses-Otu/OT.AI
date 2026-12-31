import uuid
from datetime import date

from sqlalchemy import CheckConstraint, ForeignKey, UniqueConstraint
from sqlalchemy.dialects.postgresql import DATERANGE, JSONB, Range
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, CreatedAt, Pk, Sha256, TenantOwned, tenant_fk, tenant_key


class SourceSystem(TenantOwned, Base):
    __tablename__ = "source_system"
    __table_args__ = (
        tenant_key("source_system_id"),
        UniqueConstraint("tenant_id", "name"),
        {"schema": "ingest"},
    )

    source_system_id: Mapped[Pk]
    name: Mapped[str]


class Dataset(TenantOwned, Base):
    __tablename__ = "dataset"
    __table_args__ = (
        tenant_key("dataset_id"),
        UniqueConstraint("tenant_id", "name"),
        tenant_fk("ingest.source_system"),
        CheckConstraint("load_mode IN ('replace_all', 'replace_period', 'upsert')", name="load_mode"),
        {"schema": "ingest"},
    )

    dataset_id: Mapped[Pk]
    source_system_id: Mapped[uuid.UUID]
    name: Mapped[str]
    dataset_type: Mapped[str]
    load_mode: Mapped[str]
    attribute_priority: Mapped[int] = mapped_column(server_default="100")


class DatasetVersion(TenantOwned, Base):
    __tablename__ = "dataset_version"
    __table_args__ = (
        tenant_key("dataset_version_id"),
        UniqueConstraint("tenant_id", "dataset_id", "version_number"),
        UniqueConstraint("tenant_id", "dataset_id", "file_sha256"),
        tenant_fk("ingest.dataset"),
        CheckConstraint(
            "status IN ('received', 'profiled', 'awaiting_approval', 'loading', 'loaded', 'failed',"
            " 'superseded')",
            name="status",
        ),
        {"schema": "ingest"},
    )

    dataset_version_id: Mapped[Pk]
    dataset_id: Mapped[uuid.UUID]
    version_number: Mapped[int]
    storage_key: Mapped[str]
    original_filename: Mapped[str]
    file_sha256: Mapped[Sha256]
    file_format: Mapped[dict | None] = mapped_column(JSONB)
    layout_fingerprint: Mapped[Sha256 | None]
    row_count: Mapped[int | None]
    period_covered: Mapped[Range[date] | None] = mapped_column(DATERANGE)
    status: Mapped[str]
    uploaded_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("platform.app_user.app_user_id"))
    received_at: Mapped[CreatedAt]
