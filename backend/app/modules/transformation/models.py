import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint
from sqlalchemy.orm import Mapped

from app.core.db import Base, CreatedAt, Pk, TenantOwned, tenant_fk, tenant_key


class IngestionRun(TenantOwned, Base):
    __tablename__ = "ingestion_run"
    __table_args__ = (
        tenant_key("ingestion_run_id"),
        tenant_fk("ingest.dataset_version"),
        tenant_fk("ingest.mapping_version"),
        CheckConstraint("status IN ('running', 'succeeded', 'failed')", name="status"),
        CheckConstraint(
            "status <> 'succeeded' OR (num_nulls(rows_read, rows_loaded, rows_held) = 0"
            " AND rows_read = rows_loaded + rows_held)",
            name="rows_balance",
        ),
        {"schema": "ingest"},
    )

    ingestion_run_id: Mapped[Pk]
    dataset_version_id: Mapped[uuid.UUID]
    mapping_version_id: Mapped[uuid.UUID]
    status: Mapped[str]
    rows_read: Mapped[int | None]
    rows_loaded: Mapped[int | None]
    rows_held: Mapped[int | None]
    started_at: Mapped[CreatedAt]
    finished_at: Mapped[datetime | None]
