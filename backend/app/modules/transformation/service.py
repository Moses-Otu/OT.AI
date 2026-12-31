"""Loads one dataset version into the canonical tables, using an approved mapping."""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import Engine, delete, insert, select, update

from app.core import storage
from app.core.db import tenant_session
from app.modules.datasets.models import Dataset, DatasetVersion
from app.modules.datasets.service import read_as_text
from app.modules.identity.service import IdentityLookup
from app.modules.mapping.models import MappingField, MappingVersion
from app.modules.transformation import entities, events
from app.modules.transformation.context import LoadContext, LoadStopped
from app.modules.transformation.conversions import Row, convert
from app.modules.transformation.models import IngestionRun
from app.modules.validation.models import RawRow, RowIssue

ENTITY_LOADERS = {
    "facilities": entities.load_facilities,
    "departments": entities.load_departments,
    "employee_records": entities.load_employees,
    "employee_identifiers": entities.load_crosswalk,
}


class NoApprovedMapping(Exception):
    """The file's layout has no approved mapping, so a person has to review one first."""


@dataclass(frozen=True)
class LoadResult:
    ingestion_run_id: uuid.UUID
    status: str
    rows_read: int
    rows_loaded: int
    rows_held: int
    issue_code: str | None = None  # why the whole file was stopped


def load_version(engine: Engine, tenant_id: uuid.UUID, dataset_version_id: uuid.UUID) -> LoadResult:
    """Everything happens in one transaction. If it fails, earlier data stays and the failure is recorded."""
    with tenant_session(engine, tenant_id) as session:
        version = session.get_one(DatasetVersion, dataset_version_id)
        mapping_id = session.scalar(
            select(MappingVersion.mapping_version_id).where(
                MappingVersion.dataset_id == version.dataset_id,
                MappingVersion.layout_fingerprint == version.layout_fingerprint,
                MappingVersion.status == "approved",
            )
        )
    if mapping_id is None:
        raise NoApprovedMapping(version.original_filename)
    try:
        return _load(engine, tenant_id, dataset_version_id, mapping_id)
    except Exception as error:
        # Only our own short codes are stored. Database messages can contain row values.
        code = error.issue_code if isinstance(error, LoadStopped) else "unexpected_error"
        run_id = _record_failure(engine, tenant_id, dataset_version_id, mapping_id, code)
        if not isinstance(error, LoadStopped):
            raise
        return LoadResult(run_id, "failed", 0, 0, 0, code)


def _load(
    engine: Engine, tenant_id: uuid.UUID, dataset_version_id: uuid.UUID, mapping_id: uuid.UUID
) -> LoadResult:
    with tenant_session(engine, tenant_id) as session:
        version = session.get_one(DatasetVersion, dataset_version_id)
        # Two loads of one dataset wait for each other, so neither can undo the other's rows.
        dataset = session.get_one(Dataset, version.dataset_id, with_for_update=True)
        mapping = session.get_one(MappingVersion, mapping_id)
        fields = list(
            session.scalars(select(MappingField).where(MappingField.mapping_version_id == mapping_id))
        )
        frame = read_as_text(storage.read(version.storage_key))
        if frame.is_empty():
            raise LoadStopped("no_rows")
        run = IngestionRun(
            tenant_id=tenant_id,
            dataset_version_id=dataset_version_id,
            mapping_version_id=mapping_id,
            status="running",
        )
        session.add(run)
        session.flush()

        rows = convert(frame, fields)
        _stage(session, version, fields, rows)
        ctx = LoadContext(
            session,
            dataset,
            version,
            fields,
            run.ingestion_run_id,
            IdentityLookup(session, dataset.source_system_id),
        )
        if events.is_event(dataset.dataset_type):
            events.load_events(ctx, rows, mapping.record_key_columns)
        else:
            ENTITY_LOADERS[dataset.dataset_type](ctx, rows)

        _save_issues(session, run, rows)
        held = sum(bool(row.errors) for row in rows)
        run.status, run.finished_at = "succeeded", datetime.now(UTC)
        run.rows_read, run.rows_loaded, run.rows_held = len(rows), len(rows) - held, held
        _supersede(session, dataset, version)
        version.status = "loaded"
        return LoadResult(run.ingestion_run_id, run.status, len(rows), len(rows) - held, held)


def _stage(session, version: DatasetVersion, fields: list[MappingField], rows: list[Row]) -> None:
    """Keeps a searchable copy of each row, without the columns nobody wants imported."""
    unwanted = {f.source_name for f in fields if f.decision == "do_not_import"}
    session.execute(delete(RawRow).where(RawRow.dataset_version_id == version.dataset_version_id))
    session.execute(
        insert(RawRow),
        [
            {
                "tenant_id": version.tenant_id,
                "dataset_version_id": version.dataset_version_id,
                "source_row_number": row.number,
                "row_data": {k: v for k, v in row.raw.items() if k not in unwanted},
            }
            for row in rows
        ],
    )


def _save_issues(session, run: IngestionRun, rows: list[Row]) -> None:
    session.add_all(
        RowIssue(
            tenant_id=run.tenant_id,
            ingestion_run_id=run.ingestion_run_id,
            source_row_number=row.number,
            severity=severity,
            issue_code=code,
            source_name=source_name,
        )
        for row in rows
        for severity, issues in (("error", row.errors), ("warning", row.warnings))
        for code, source_name in issues
    )


def _supersede(session, dataset: Dataset, version: DatasetVersion) -> None:
    """Marks earlier versions whose rows have all been replaced by this one."""
    replaced = update(DatasetVersion).where(
        DatasetVersion.dataset_id == dataset.dataset_id,
        DatasetVersion.dataset_version_id != version.dataset_version_id,
        DatasetVersion.status == "loaded",
    )
    if dataset.load_mode == "replace_period":
        replaced = replaced.where(DatasetVersion.period_covered.contained_by(version.period_covered))
    if dataset.load_mode != "upsert":
        session.execute(replaced.values(status="superseded"))


def _record_failure(
    engine: Engine, tenant_id: uuid.UUID, version_id: uuid.UUID, mapping_id: uuid.UUID, code: str
) -> uuid.UUID:
    with tenant_session(engine, tenant_id) as session:
        run = IngestionRun(
            tenant_id=tenant_id,
            dataset_version_id=version_id,
            mapping_version_id=mapping_id,
            status="failed",
            finished_at=datetime.now(UTC),
        )
        session.add(run)
        session.flush()
        session.add(
            RowIssue(
                tenant_id=tenant_id,
                ingestion_run_id=run.ingestion_run_id,
                severity="error",
                issue_code=code,
            )
        )
        version = session.get_one(DatasetVersion, version_id)
        if version.status != "loaded":
            version.status = "failed"
        return run.ingestion_run_id
