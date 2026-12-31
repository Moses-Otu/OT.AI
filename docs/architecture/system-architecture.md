# System architecture

Overtime Intelligence is one Next.js frontend, one FastAPI application and one PostgreSQL database. Customers upload workforce and operational files, a person confirms what the columns mean, and the platform loads them into a shared canonical model for reporting.

**Status:** design approved on 30 December 2026. The database tables and file loader are in [`backend/`](../../backend/README.md). The API, worker and screens are not built yet.

## Overview

```mermaid
flowchart TB
  U[Customer user] --> FE[Next.js frontend]
  FE -->|HTTPS, JSON| API[FastAPI API process]
  subgraph BE[One Python codebase]
    API
    W[Worker process]
  end
  API --> DB[(PostgreSQL)]
  W --> DB
  API -->|store original| FS[(File storage)]
  W -->|read original| FS
  W -.->|anonymised column descriptions, if switched on| LLM[[LLM provider]]
```

| Part | Responsible for | Not responsible for |
| --- | --- | --- |
| Next.js frontend | Uploads, mapping review, issue lists, dashboards | Business rules, direct database access |
| API process | Requests, permissions, short reads and writes | Processing whole files |
| Worker process | Profiling, validation, transformation, loading | Serving users |
| PostgreSQL | System of record for everything except original files | Storing file contents |
| File storage | Unchanged original files | Anything searchable |
| LLM provider (OpenAI first) | Suggesting what columns mean | Approving, transforming or storing anything |

The API and the worker are the same codebase and share the same modules. They are two processes, not two services: they are released together and use one database.

File storage is any S3-compatible store in production and a local folder in development.

## Database schemas

| Schema | Purpose |
| --- | --- |
| `platform` | Customers, users, roles, audit log, jobs |
| `ingest` | Datasets, versions, profiles, mappings, loads, issues |
| `core` | The canonical model |
| `analytics` | Read-only views for reporting |

## Keeping customers apart

Two guards work independently.

1. **Composite foreign keys.** Each tenant-owned table has `tenant_id`, and foreign keys include it. One customer's row cannot point to another customer's employee.
2. **Row-level security.** PostgreSQL filters every query by the current tenant, even if a developer forgets to.

```sql
ALTER TABLE core.employee ENABLE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON core.employee
  USING (tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid);
```

The application sets `app.tenant_id` at the start of each transaction. If it is missing, no rows are visible.

Both guards are needed. [PostgreSQL's documentation](https://www.postgresql.org/docs/current/ddl-rowsecurity.html) states that foreign key checks always bypass row-level security, and that table owners normally bypass it too. The application therefore connects as a role that does not own the tables.

| Database role | Used for |
| --- | --- |
| `oti_owner` | Owns the tables and runs migrations |
| `oti_app` | The application. It can add to the audit log and mapping history, and cannot change them |
| `oti_reporting` | Reports. It reads canonical tables and views, and cannot read names, source data or user accounts |

Views need the same care. A view normally reads tables with its owner's rights, which would skip the policies. Every `analytics` view is therefore created with `security_invoker = true`, so it runs with the rights of the user who queries it.

`platform.job` and the tables used for sign-in have to be read before a tenant is known. They sit outside the policy and hold no employee data. The worker reads the tenant from the job and then sets it like any request.

## Protecting employee data

| Measure | Detail |
| --- | --- |
| Collect less | Columns marked `do_not_import` are never staged in the database |
| Separate names | Names are in `core.employee_private`, which reporting roles cannot read |
| Mask by default | Previews mask names and amounts unless the user has the `hr_payroll` role |
| Profile safely | Columns suspected to be sensitive store no example or extreme values |
| Keep logs clean | Logs and job errors hold IDs and row numbers, never row values |
| Limit the LLM | It receives column descriptions and anonymised samples, never rows, and only if the customer has agreed |
| Protect files | Original files are encrypted, their access is audited, and they are deleted on a schedule |
| Audit | Approvals, exports and views of individual pay are recorded in `platform.audit_log` |

Original files can contain columns nobody wanted. They are the most sensitive store in the system and should have the narrowest access.

`employee_id` alone does not make data anonymous. A report on a department of two people still reveals individuals, so small groups need a display rule. The minimum size is an [open question](../decisions/architecture-decisions.md#open-questions).

## Not included yet

ML models, an AI agent, a vector database, a graph database, microservices and orchestration frameworks are left out on purpose. The LLM mapping step is a single checked request with no tools, not an agent. ML and later AI features will read the `analytics` views, under the same tenant and privacy controls.

## Related documents

- [Backend architecture](backend-architecture.md)
- [Data flow](data-flow.md)
- [Data Intelligence Layer](data-intelligence-layer.md)
- [Canonical model](../data-model/canonical-model.md)
- [Architecture decisions](../decisions/architecture-decisions.md)
