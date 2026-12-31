import uuid

from sqlalchemy import UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, Pk, TenantOwned, tenant_fk, tenant_key


class SourceColumn(TenantOwned, Base):
    __tablename__ = "source_column"
    __table_args__ = (
        tenant_key("source_column_id"),
        UniqueConstraint("tenant_id", "dataset_version_id", "position"),
        tenant_fk("ingest.dataset_version"),
        {"schema": "ingest"},
    )

    source_column_id: Mapped[Pk]
    dataset_version_id: Mapped[uuid.UUID]
    position: Mapped[int]
    source_name: Mapped[str]
    inferred_type: Mapped[str | None]
    inferred_unit: Mapped[str | None]
    is_suspected_sensitive: Mapped[bool] = mapped_column(server_default=text("false"))
