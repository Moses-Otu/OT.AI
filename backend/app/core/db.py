"""Database session, and the building blocks shared by all table models."""

import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from decimal import Decimal
from typing import Annotated

from sqlalchemy import (
    CHAR,
    DateTime,
    Engine,
    ForeignKey,
    ForeignKeyConstraint,
    MetaData,
    Numeric,
    Text,
    UniqueConstraint,
    Uuid,
    create_engine,
    func,
    text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from app.core import settings


class Base(DeclarativeBase):
    metadata = MetaData(
        naming_convention={
            "pk": "pk_%(table_name)s",
            "fk": "fk_%(table_name)s_%(column_0_N_name)s",
            "uq": "uq_%(table_name)s_%(column_0_N_name)s",
            "ix": "ix_%(table_name)s_%(column_0_N_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
        }
    )
    type_annotation_map = {str: Text, uuid.UUID: Uuid, datetime: DateTime(timezone=True)}


Pk = Annotated[uuid.UUID, mapped_column(primary_key=True, server_default=text("uuidv7()"))]
CreatedAt = Annotated[datetime, mapped_column(server_default=func.now())]
Hours = Annotated[Decimal, mapped_column(Numeric(6, 2))]
Money = Annotated[Decimal, mapped_column(Numeric(14, 2))]
Currency = Annotated[str, mapped_column(CHAR(3))]
Sha256 = Annotated[str, mapped_column(CHAR(64))]


class TenantOwned:
    """Adds the tenant_id that every customer-owned row carries."""

    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("platform.tenant.tenant_id"))


def tenant_fk(target: str, column: str | None = None, ondelete: str | None = None) -> ForeignKeyConstraint:
    """Foreign key that includes tenant_id, so a row cannot point to another customer's row.

    target is "schema.table"; the referenced key is always "<table>_id".
    """
    key = f"{target.split('.')[1]}_id"
    return ForeignKeyConstraint(
        ["tenant_id", column or key], [f"{target}.tenant_id", f"{target}.{key}"], ondelete=ondelete
    )


def tenant_key(column: str) -> UniqueConstraint:
    """The unique pair that tenant_fk points to."""
    return UniqueConstraint("tenant_id", column)


def make_engine(url: str | None = None) -> Engine:
    # Without hide_parameters, a database error message would repeat employee data in the logs.
    return create_engine(url or settings.DATABASE_URL, hide_parameters=True)


@contextmanager
def tenant_session(engine: Engine, tenant_id: uuid.UUID) -> Iterator[Session]:
    """One transaction in which row-level security shows only this customer's rows."""
    with Session(engine, expire_on_commit=False) as session, session.begin():
        session.execute(text("SELECT set_config('app.tenant_id', :id, true)"), {"id": str(tenant_id)})
        yield session
