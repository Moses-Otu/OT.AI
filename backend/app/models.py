"""Imports every table model, so that Base.metadata is complete."""

from app.core.db import Base
from app.core.models import AppUser, AuditLog, Job, Membership, Tenant
from app.modules.canonical.models import (
    AttendanceRecord,
    Department,
    DepartmentFacility,
    Employee,
    EmployeeAssignment,
    EmployeeIdentifier,
    EmployeePrivate,
    Facility,
    OvertimeCategory,
    OvertimeEvent,
    PayElement,
    PayPeriod,
    PayrollLine,
    ProductionLine,
    ProductionRecord,
    ScheduledShift,
    ShiftDefinition,
)
from app.modules.datasets.models import Dataset, DatasetVersion, SourceSystem
from app.modules.identity.models import ReferenceCode
from app.modules.mapping.models import MappingEvent, MappingField, MappingVersion
from app.modules.profiling.models import ColumnProfile
from app.modules.schema_discovery.models import SourceColumn
from app.modules.suggestions.models import MappingSuggestion, SuggestionRun
from app.modules.transformation.models import IngestionRun
from app.modules.validation.models import RawRow, RowIssue

__all__ = [
    "AppUser",
    "AttendanceRecord",
    "AuditLog",
    "Base",
    "ColumnProfile",
    "Dataset",
    "DatasetVersion",
    "Department",
    "DepartmentFacility",
    "Employee",
    "EmployeeAssignment",
    "EmployeeIdentifier",
    "EmployeePrivate",
    "Facility",
    "IngestionRun",
    "Job",
    "MappingEvent",
    "MappingField",
    "MappingSuggestion",
    "MappingVersion",
    "Membership",
    "OvertimeCategory",
    "OvertimeEvent",
    "PayElement",
    "PayPeriod",
    "PayrollLine",
    "ProductionLine",
    "ProductionRecord",
    "RawRow",
    "ReferenceCode",
    "RowIssue",
    "ScheduledShift",
    "ShiftDefinition",
    "SourceColumn",
    "SourceSystem",
    "SuggestionRun",
    "Tenant",
]
