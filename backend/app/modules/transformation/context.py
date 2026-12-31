"""What every loader needs while it works on one dataset version."""

import uuid
from dataclasses import dataclass
from datetime import date

from sqlalchemy.orm import Session

from app.modules.datasets.models import Dataset, DatasetVersion
from app.modules.identity.service import IdentityLookup
from app.modules.mapping.models import MappingField
from app.modules.transformation.conversions import Row


class LoadStopped(Exception):
    """A problem with the whole file. Nothing is loaded and earlier data stays as it was."""

    def __init__(self, issue_code: str) -> None:
        super().__init__(issue_code)
        self.issue_code = issue_code


@dataclass
class LoadContext:
    session: Session
    dataset: Dataset
    version: DatasetVersion
    fields: list[MappingField]
    ingestion_run_id: uuid.UUID
    lookup: IdentityLookup

    @property
    def tenant_id(self) -> uuid.UUID:
        return self.dataset.tenant_id

    def source_of(self, target: str) -> str | None:
        """The source column mapped to "table.field", for pointing at the right column in an issue."""
        return next(
            (f.source_name for f in self.fields if f"{f.target_table}.{f.target_field}" == target), None
        )

    def resolve_codes(self, row: Row) -> None:
        """Replaces each code in the row with the ID of the canonical row it means."""
        for f in self.fields:
            target = f"{f.target_table}.{f.target_field}"
            value = row.values.get(target)
            if f.conversion != "lookup_code" or value is None:
                continue
            options = f.conversion_options or {}
            code_type = options.get("code_type", f.target_field.removesuffix("_id"))
            scope = row.raw[options["scope_column"]] if "scope_column" in options else ""
            row.values[target] = self.lookup.code(code_type, value, scope or "")
            if row.values[target] is None:
                row.errors.append((f"unknown_{code_type}", f.source_name))

    def resolve_employee(self, row: Row, target: str, dates: list[date]) -> None:
        """Replaces a staff number with the employee who held it on the given dates."""
        number = row.values.get(target)
        if number is None or not dates:
            return
        holders = {self.lookup.employee(number, on) for on in dates} - {None}
        row.values[target] = next(iter(holders), None)
        if len(holders) != 1:
            code = "ambiguous_employee" if holders else "unknown_employee"
            row.errors.append((code, self.source_of(target)))
