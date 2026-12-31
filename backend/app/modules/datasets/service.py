"""Registers each delivered file as a numbered, unchangeable dataset version."""

import hashlib
import io
import uuid
from datetime import date

import polars as pl
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import Range
from sqlalchemy.orm import Session

from app.core import storage
from app.modules.datasets.models import Dataset, DatasetVersion
from app.modules.schema_discovery.models import SourceColumn


class DuplicateFile(Exception):
    """This exact file was already delivered to this dataset."""


class MissingPeriod(Exception):
    """A replace_period dataset needs to know which dates the file covers."""


def read_as_text(content: bytes) -> pl.DataFrame:
    """Reads every column as text, so that 00412 keeps its zeros."""
    return pl.read_csv(io.BytesIO(content), infer_schema=False)


def layout_fingerprint(column_names: list[str]) -> str:
    """Identifies a layout by its column names. Inferred types join it once profiling exists."""
    names = "\n".join(name.strip().lower() for name in column_names)
    return hashlib.sha256(names.encode()).hexdigest()


def register_version(
    session: Session,
    dataset: Dataset,
    filename: str,
    content: bytes,
    uploaded_by: uuid.UUID,
    period: tuple[date, date] | None = None,
) -> DatasetVersion:
    """Stores a file and records it. period is the first and last date covered, both included."""
    if dataset.load_mode == "replace_period" and period is None:
        raise MissingPeriod(filename)
    sha256 = hashlib.sha256(content).hexdigest()
    versions = select(DatasetVersion).where(DatasetVersion.dataset_id == dataset.dataset_id)
    if session.scalar(versions.where(DatasetVersion.file_sha256 == sha256)):
        raise DuplicateFile(filename)
    frame = read_as_text(content)
    latest = session.scalar(
        select(func.max(DatasetVersion.version_number)).where(DatasetVersion.dataset_id == dataset.dataset_id)
    )
    version = DatasetVersion(
        tenant_id=dataset.tenant_id,
        dataset_id=dataset.dataset_id,
        version_number=(latest or 0) + 1,
        storage_key=storage.save(dataset.tenant_id, sha256, content),
        original_filename=filename,
        file_sha256=sha256,
        layout_fingerprint=layout_fingerprint(frame.columns),
        row_count=frame.height,
        period_covered=Range(*period, bounds="[]") if period else None,
        status="received",
        uploaded_by=uploaded_by,
    )
    session.add(version)
    session.flush()
    session.add_all(
        SourceColumn(
            tenant_id=dataset.tenant_id,
            dataset_version_id=version.dataset_version_id,
            position=position,
            source_name=name,
        )
        for position, name in enumerate(frame.columns, start=1)
    )
    session.flush()
    return version
