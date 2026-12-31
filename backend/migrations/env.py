"""Alembic entry point. Migrations connect as the table owner, never as the application."""

from alembic import context
from sqlalchemy import create_engine, pool

from app.core import settings
from app.models import Base

OUR_SCHEMAS = {"platform", "ingest", "core"}


def include_name(name, type_, parent_names):
    return name in OUR_SCHEMAS if type_ == "schema" else True


url = context.config.get_main_option("sqlalchemy.url") or settings.MIGRATION_DATABASE_URL
with create_engine(url, poolclass=pool.NullPool).connect() as connection:
    context.configure(
        connection=connection,
        target_metadata=Base.metadata,
        include_schemas=True,
        include_name=include_name,
    )
    with context.begin_transaction():
        context.run_migrations()
