import uuid
from decimal import Decimal

from sqlalchemy import Numeric
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, TenantOwned, tenant_fk


class ColumnProfile(TenantOwned, Base):
    __tablename__ = "column_profile"
    __table_args__ = (tenant_fk("ingest.source_column"), {"schema": "ingest"})

    source_column_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    null_count: Mapped[int]
    distinct_count: Mapped[int]
    min_value: Mapped[str | None]
    max_value: Mapped[str | None]
    median_value: Mapped[Decimal | None] = mapped_column(Numeric)
    format_patterns: Mapped[dict | None] = mapped_column(JSONB)
