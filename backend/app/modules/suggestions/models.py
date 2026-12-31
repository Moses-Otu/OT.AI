import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, UniqueConstraint
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Text

from app.core.db import Base, CreatedAt, Pk, Sha256, TenantOwned, tenant_fk, tenant_key


class SuggestionRun(TenantOwned, Base):
    __tablename__ = "suggestion_run"
    __table_args__ = (
        tenant_key("suggestion_run_id"),
        tenant_fk("ingest.dataset_version"),
        CheckConstraint("source IN ('rules', 'previous_version', 'llm')", name="source"),
        CheckConstraint("status IN ('succeeded', 'refused', 'invalid', 'failed')", name="status"),
        CheckConstraint(
            "source <> 'llm' OR num_nulls(provider, model, prompt_version, contract_version,"
            " request_payload, request_sha256) = 0",
            name="llm_details",
        ),
        {"schema": "ingest"},
    )

    suggestion_run_id: Mapped[Pk]
    dataset_version_id: Mapped[uuid.UUID]
    source: Mapped[str]
    provider: Mapped[str | None]
    model: Mapped[str | None]
    prompt_version: Mapped[str | None]
    contract_version: Mapped[str | None]
    catalogue_version: Mapped[str]
    request_payload: Mapped[dict | None] = mapped_column(JSONB)
    request_sha256: Mapped[Sha256 | None]
    status: Mapped[str]
    input_tokens: Mapped[int | None]
    output_tokens: Mapped[int | None]
    started_at: Mapped[CreatedAt]
    finished_at: Mapped[datetime | None]


class MappingSuggestion(TenantOwned, Base):
    __tablename__ = "mapping_suggestion"
    __table_args__ = (
        tenant_key("mapping_suggestion_id"),
        UniqueConstraint("tenant_id", "suggestion_run_id", "source_column_id", "rank"),
        tenant_fk("ingest.suggestion_run"),
        tenant_fk("ingest.source_column"),
        CheckConstraint("(target_table IS NULL) = (target_field IS NULL)", name="target"),
        CheckConstraint("model_confidence IN ('high', 'medium', 'low')", name="model_confidence"),
        CheckConstraint("confidence IN ('high', 'medium', 'low')", name="confidence"),
        CheckConstraint("check_status IN ('passed', 'rejected')", name="check_status"),
        {"schema": "ingest"},
    )

    mapping_suggestion_id: Mapped[Pk]
    suggestion_run_id: Mapped[uuid.UUID]
    source_column_id: Mapped[uuid.UUID]
    rank: Mapped[int]
    target_table: Mapped[str | None]
    target_field: Mapped[str | None]
    conversion: Mapped[str | None]
    conversion_options: Mapped[dict | None] = mapped_column(JSONB)
    reason: Mapped[str]
    model_confidence: Mapped[str | None]
    confidence: Mapped[str]
    check_status: Mapped[str]
    check_failures: Mapped[list[str] | None] = mapped_column(ARRAY(Text))
