# Backend architecture

The backend is one FastAPI codebase, organised by business module. It runs as an API process and a worker process.

The table models, `transformation`, `identity` and file registration in `datasets` exist. The rest is the planned structure, and the code samples below show the pattern to follow. The [backend README](../../backend/README.md) says how to run what exists.

## Structure

```text
backend/
  app/
    main.py              creates the app, includes the module routers
    worker.py            runs jobs from platform.job
    core/                settings, database session, tenant context, auth, file storage
    modules/
      datasets/          registration, upload, versions, status
      profiling/         column statistics
      schema_discovery/  types, units, keys, layout fingerprint
      suggestions/       rules, LLM request, checks, providers
      mapping/           decisions, versions, approval, history
      validation/        checks and row issues
      identity/          employee and code matching
      transformation/    conversions and the canonical load
      canonical/         core models and the canonical field list, no routes
      analytics/         read-only queries and routes
      ml/                README only for now
  migrations/            Alembic
  tests/
```

## Modules

| Module | Owns these tables | Uses |
| --- | --- | --- |
| `datasets` | `source_system`, `dataset`, `dataset_version` | File storage, jobs |
| `profiling` | `column_profile` | `datasets` |
| `schema_discovery` | `source_column` | `profiling` |
| `suggestions` | `suggestion_run`, `mapping_suggestion` | `schema_discovery`, `canonical` |
| `mapping` | `mapping_version`, `mapping_field`, `mapping_event` | `suggestions`, `canonical` |
| `validation` | `raw_row`, `row_issue` | `mapping` |
| `identity` | `reference_code`; also writes `core.employee_identifier` | `canonical` |
| `transformation` | `ingestion_run`; also writes the other `core` tables | `validation`, `identity`, `canonical` |
| `analytics` | The `analytics` views | `canonical` |
| `ml` | None | `analytics` |

A module calls another module's service and does not query its tables. The `canonical` models are the exception, because identity, transformation and analytics all need them. The canonical field list lives there too, so that suggestions, mapping and transformation share one definition.

Dependencies run one way, down the table. `profiling` never calls `transformation`.

## Files in a module

| File | Does | Must not |
| --- | --- | --- |
| `router.py` | Turns HTTP into a service call and checks permission | Contain business rules or queries |
| `schemas.py` | Defines Pydantic request and response shapes | Act as database models |
| `service.py` | Holds business rules, queries and the transaction | Know about HTTP |
| `models.py` | Defines SQLAlchemy tables | Be returned from a route |

A module has only the files it needs. There is no separate repository layer: services use the SQLAlchemy session directly, which already does that job.

## How the layers interact

```mermaid
sequenceDiagram
  participant C as Frontend
  participant R as router.py
  participant S as service.py
  participant D as PostgreSQL
  participant W as Worker
  C->>R: POST approve mapping version
  R->>R: check role, validate with Pydantic
  R->>S: approve(session, mapping_version_id, user_id)
  S->>D: lock the row, check the rules
  S->>D: save approval and load job in one transaction
  S-->>R: MappingVersion model
  R-->>C: 202 with a Pydantic response
  W->>D: take the next job
  W->>D: validate, identify and load
  C->>R: GET dataset version
  R-->>C: status, rows loaded, rows held
```

The same request in code:

```python
# modules/mapping/models.py
import uuid
from datetime import datetime

from sqlalchemy import DateTime
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class MappingVersion(Base):
    __tablename__ = "mapping_version"
    __table_args__ = {"schema": "ingest"}

    mapping_version_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    tenant_id: Mapped[uuid.UUID]
    version_number: Mapped[int]
    status: Mapped[str]
    approved_by: Mapped[uuid.UUID | None]
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
```

```python
# modules/mapping/schemas.py
import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class MappingVersionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    mapping_version_id: uuid.UUID
    version_number: int
    status: str
    approved_at: datetime | None
```

```python
# modules/mapping/service.py
import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.jobs import enqueue
from app.modules.mapping.models import MappingVersion


class MappingNotFound(Exception):
    pass


class MappingNotReady(Exception):
    pass


def approve(session: Session, mapping_version_id: uuid.UUID, user_id: uuid.UUID) -> MappingVersion:
    mapping = session.scalar(
        select(MappingVersion)
        .where(MappingVersion.mapping_version_id == mapping_version_id)
        .with_for_update()
    )
    if mapping is None:
        raise MappingNotFound
    if mapping.status != "in_review":
        raise MappingNotReady
    mapping.status = "approved"
    mapping.approved_by = user_id
    mapping.approved_at = datetime.now(timezone.utc)
    enqueue(session, mapping.tenant_id, "load_waiting_versions", mapping.mapping_version_id)
    return mapping
```

```python
# modules/mapping/router.py
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.auth import CurrentUser, require_role
from app.core.db import tenant_session
from app.modules.mapping import service
from app.modules.mapping.schemas import MappingVersionOut

router = APIRouter(prefix="/mapping-versions", tags=["mapping"])


@router.post("/{mapping_version_id}/approve", status_code=202, response_model=MappingVersionOut)
def approve_mapping(
    mapping_version_id: uuid.UUID,
    user: Annotated[CurrentUser, Depends(require_role("mapping_approver"))],
    session: Annotated[Session, Depends(tenant_session)],
):
    try:
        return service.approve(session, mapping_version_id, user.user_id)
    except service.MappingNotFound:
        raise HTTPException(404, "Mapping version not found")
    except service.MappingNotReady:
        raise HTTPException(409, "Only a mapping in review can be approved")
```

Four things to notice:

- **The response is a separate shape.** `tenant_id` and `approved_by` exist on the model but not in the response. A new database column is not exposed until someone adds it to `schemas.py`.
- **The service raises its own errors.** The router turns them into HTTP codes, so the worker can call the same service.
- **There is no tenant filter in the query.** `tenant_session` sets `app.tenant_id`, and row-level security does the filtering. Another customer's mapping gives a 404.
- **`tenant_session` owns the transaction.** It commits when the request succeeds and rolls back on any error, so the approval and the job are saved together or not at all.

The sample leaves out two steps: retiring the earlier approved version for the same layout, and adding the `mapping_event` row.

Routes are ordinary `def` functions with a synchronous SQLAlchemy session. FastAPI runs them in a thread pool, which is simpler to write and debug than async database code. Slow work is in the worker anyway.

## Main routes

| Route | Purpose |
| --- | --- |
| `POST /datasets` | Register a dataset |
| `POST /datasets/{id}/versions` | Upload a file; replies 202 |
| `GET /dataset-versions/{id}` | Status, row counts |
| `GET /dataset-versions/{id}/profile` | Column statistics |
| `GET /dataset-versions/{id}/issues` | Held rows and warnings |
| `GET /mapping-versions/{id}` | Suggestions and questions |
| `PATCH /mapping-versions/{id}/fields/{field_id}` | Decide one column |
| `POST /mapping-versions/{id}/request-changes` | Send back to draft with a comment |
| `GET /mapping-versions/{id}/history` | Who decided and approved what |
| `GET /suggestion-runs/{id}` | What was sent to the LLM and what came back |
| `POST /mapping-versions/{id}/preview` | 20 rows before and after |
| `POST /mapping-versions/{id}/approve` | Lock the mapping and start the load |
| `GET /identity/unmatched` | Unknown staff numbers and codes |
| `POST /identity/matches` | Confirm a match |
| `GET /analytics/overtime` | Overtime by site, department, category and date |

## Background jobs

Uploads can take longer than a web request and must survive a restart. FastAPI's documentation presents `BackgroundTasks` for [small tasks and suggests bigger tools for heavy work](https://fastapi.tiangolo.com/tutorial/background-tasks/). A table in PostgreSQL is enough here:

```sql
SELECT job_id, tenant_id, job_type, object_id
FROM platform.job
WHERE status = 'queued' AND run_after <= now()
ORDER BY run_after
LIMIT 1
FOR UPDATE SKIP LOCKED;
```

`SKIP LOCKED` lets several workers run without taking the same job. The worker marks the job as running and commits, then does the work in a separate transaction. A job left running past a time limit returns to the queue. This is safe because loads can be repeated.

## Data processing

Polars does the file work. Every column is read as text and converted only by the approved mapping, so `00412` keeps its zeros. Pandas appears only where scikit-learn or Statsmodels needs it.

## LLM suggestions

The worker calls the LLM while it prepares a mapping draft, so a slow provider never blocks a web request. Only `suggestions/providers/openai_provider.py` imports the OpenAI library. [data-intelligence-layer.md](data-intelligence-layer.md) covers the contracts, checks and fallbacks.

## ML

The `ml` module stays empty until there is a model to build. When it starts, it will read `analytics` views and take a cut-off date, so that training never uses information from after the date being predicted.

## Testing

The first tests to write are the ones where a mistake would do the most harm:

1. One tenant cannot read or reference another tenant's rows.
2. Loading the same version twice changes nothing.
3. Rows read equal rows loaded plus rows held.
4. A request to the LLM contains no value from the source file, except words on the fixed list.
5. A consequential field cannot be approved without an explicit answer.
6. The synthetic files give the [expected results](../examples/synthetic-data/README.md#expected-results).
