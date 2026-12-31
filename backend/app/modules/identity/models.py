import uuid

from sqlalchemy import CheckConstraint, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, Pk, TenantOwned, tenant_fk

CODE_TYPES = (
    "department",
    "facility",
    "production_line",
    "shift_definition",
    "overtime_category",
    "pay_element",
)


class ReferenceCode(TenantOwned, Base):
    """What a source system's code means. Exactly one of the ID columns is filled."""

    __tablename__ = "reference_code"
    __table_args__ = (
        UniqueConstraint("tenant_id", "source_system_id", "code_type", "code_scope", "source_code"),
        tenant_fk("ingest.source_system"),
        *(tenant_fk(f"core.{code_type}") for code_type in CODE_TYPES),
        CheckConstraint(f"code_type IN ({', '.join(repr(t) for t in CODE_TYPES)})", name="code_type"),
        CheckConstraint(f"num_nonnulls({', '.join(f'{t}_id' for t in CODE_TYPES)}) = 1", name="one_target"),
        {"schema": "ingest"},
    )

    reference_code_id: Mapped[Pk]
    source_system_id: Mapped[uuid.UUID]
    code_type: Mapped[str]
    code_scope: Mapped[str] = mapped_column(server_default="")
    source_code: Mapped[str]
    department_id: Mapped[uuid.UUID | None]
    facility_id: Mapped[uuid.UUID | None]
    production_line_id: Mapped[uuid.UUID | None]
    shift_definition_id: Mapped[uuid.UUID | None]
    overtime_category_id: Mapped[uuid.UUID | None]
    pay_element_id: Mapped[uuid.UUID | None]
    confirmed_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("platform.app_user.app_user_id"))
