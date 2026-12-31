import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, Index, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Text

from app.core.db import Base, CreatedAt, Pk, Sha256, TenantOwned, tenant_fk, tenant_key


class MappingVersion(TenantOwned, Base):
    __tablename__ = "mapping_version"
    __table_args__ = (
        tenant_key("mapping_version_id"),
        UniqueConstraint("tenant_id", "dataset_id", "version_number"),
        tenant_fk("ingest.dataset"),
        CheckConstraint("status IN ('draft', 'in_review', 'approved', 'retired')", name="status"),
        CheckConstraint(
            "(status IN ('approved', 'retired')) = (approved_by IS NOT NULL AND approved_at IS NOT NULL)",
            name="approval",
        ),
        Index(
            "uq_mapping_version_one_approved_per_layout",
            "tenant_id",
            "dataset_id",
            "layout_fingerprint",
            unique=True,
            postgresql_where=text("status = 'approved'"),
        ),
        {"schema": "ingest"},
    )

    mapping_version_id: Mapped[Pk]
    dataset_id: Mapped[uuid.UUID]
    version_number: Mapped[int]
    layout_fingerprint: Mapped[Sha256]
    status: Mapped[str]
    record_key_columns: Mapped[list[str] | None] = mapped_column(ARRAY(Text))
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("platform.app_user.app_user_id"))
    approved_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("platform.app_user.app_user_id"))
    approved_at: Mapped[datetime | None]


class MappingField(TenantOwned, Base):
    __tablename__ = "mapping_field"
    __table_args__ = (
        tenant_fk("ingest.mapping_version"),
        tenant_fk("ingest.mapping_suggestion"),
        CheckConstraint("decision IN ('mapped', 'ignored', 'do_not_import', 'unresolved')", name="decision"),
        CheckConstraint(
            "(decision = 'mapped') = (target_table IS NOT NULL AND target_field IS NOT NULL)", name="target"
        ),
        Index(None, "tenant_id", "mapping_version_id"),
        {"schema": "ingest"},
    )

    mapping_field_id: Mapped[Pk]
    mapping_version_id: Mapped[uuid.UUID]
    source_name: Mapped[str | None]
    decision: Mapped[str]
    target_table: Mapped[str | None]
    target_field: Mapped[str | None]
    conversion: Mapped[str | None]
    conversion_options: Mapped[dict | None] = mapped_column(JSONB)
    question: Mapped[str | None]
    answer: Mapped[str | None]
    mapping_suggestion_id: Mapped[uuid.UUID | None]
    decided_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("platform.app_user.app_user_id"))
    decided_at: Mapped[datetime | None]


class MappingEvent(TenantOwned, Base):
    """History of a mapping version. The application role may add rows but not change them."""

    __tablename__ = "mapping_event"
    __table_args__ = (
        tenant_fk("ingest.mapping_version"),
        CheckConstraint(
            "event_type IN ('created', 'field_decided', 'submitted', 'changes_requested', 'approved',"
            " 'retired')",
            name="event_type",
        ),
        CheckConstraint(
            "event_type NOT IN ('field_decided', 'submitted', 'changes_requested', 'approved')"
            " OR app_user_id IS NOT NULL",
            name="has_user",
        ),
        Index(None, "tenant_id", "mapping_version_id"),
        {"schema": "ingest"},
    )

    mapping_event_id: Mapped[Pk]
    mapping_version_id: Mapped[uuid.UUID]
    event_type: Mapped[str]
    app_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("platform.app_user.app_user_id"))
    source_name: Mapped[str | None]
    old_value: Mapped[dict | None] = mapped_column(JSONB)
    new_value: Mapped[dict | None] = mapped_column(JSONB)
    comment: Mapped[str | None]
    occurred_at: Mapped[CreatedAt]
