"""Each test run creates its own database on a PostgreSQL 18 server and drops it afterwards.

By default it uses the server from compose.yaml. Set OTI_TEST_ADMIN_URL to use another one, whose
superuser may create databases and on which the roles in dev/create-database.sql exist.
"""

import os
import uuid
from dataclasses import dataclass
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, create_engine, make_url, select, text

from app import sample_data
from app.core import settings
from app.core.db import tenant_session
from app.models import AppUser
from app.modules.transformation.service import LoadResult, load_version

ADMIN_URL = make_url(
    os.environ.get("OTI_TEST_ADMIN_URL", "postgresql+psycopg://postgres:postgres@localhost:5432/postgres")
)


@dataclass
class Customer:
    engine: Engine
    tenant_id: uuid.UUID
    results: dict[str, LoadResult]

    def rows(self, query: str, **params) -> list:
        with tenant_session(self.engine, self.tenant_id) as session:
            return session.execute(text(query), params).all()

    def one(self, query: str, **params):
        return self.rows(query, **params)[0]

    def register(self, sample: sample_data.SampleFile, content: str | None = None) -> uuid.UUID:
        with tenant_session(self.engine, self.tenant_id) as session:
            user_id = session.scalar(select(AppUser.app_user_id))
            data = content.encode() if content is not None else None
            return sample_data.register(session, self.tenant_id, user_id, sample, data)

    def deliver(self, sample: sample_data.SampleFile, content: str) -> LoadResult:
        return load_version(self.engine, self.tenant_id, self.register(sample, content))


def sample_file(filename: str) -> sample_data.SampleFile:
    return next(s for s in sample_data.OTHER_FILES if s.filename == filename)


def sample_text(filename: str) -> str:
    return (sample_data.SAMPLE_DIR / filename).read_text()


@pytest.fixture(scope="session")
def database(tmp_path_factory):
    name = f"oti_test_{uuid.uuid4().hex[:8]}"
    admin = create_engine(ADMIN_URL, isolation_level="AUTOCOMMIT")
    with admin.connect() as connection:
        connection.execute(text(f"CREATE DATABASE {name} OWNER oti_owner"))
    settings.FILE_STORAGE_DIR = tmp_path_factory.mktemp("files")

    def url(setting: str) -> str:
        login = make_url(setting)
        return ADMIN_URL.set(
            database=name, username=login.username, password=login.password
        ).render_as_string(hide_password=False)

    config = Config(Path(__file__).parents[1] / "alembic.ini")
    config.set_main_option("sqlalchemy.url", url(settings.MIGRATION_DATABASE_URL).replace("%", "%%"))
    command.upgrade(config, "head")
    engine = create_engine(url(settings.DATABASE_URL))
    yield engine, config
    engine.dispose()
    with admin.connect() as connection:
        connection.execute(text(f"DROP DATABASE {name}"))
    admin.dispose()


@pytest.fixture(scope="session")
def engine(database) -> Engine:
    return database[0]


@pytest.fixture(scope="session")
def customer(engine) -> Customer:
    """The sample customer. Tests that share it must not change its data."""
    return Customer(engine, *sample_data.load_sample_data(engine, "Shared customer"))


@pytest.fixture
def own_customer(engine) -> Customer:
    """A fresh copy of the sample customer, for tests that change data."""
    return Customer(engine, *sample_data.load_sample_data(engine, f"Customer {uuid.uuid4()}"))
