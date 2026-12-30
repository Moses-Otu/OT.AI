# Architecture decisions

Thirteen decisions shape the design. Decisions 1 to 10 were accepted on 30 December 2026. Decisions 11 to 13 cover LLM-assisted mapping and are proposed, awaiting review. Decisions 2, 4 and 5 are the costliest to reverse, because every table and load depends on them.

When a decision changes, add a new entry and mark the old one as superseded. Do not rewrite it.

| ADR | Decision |
| --- | --- |
| [1](#adr-1-one-application-organised-into-modules) | One application, organised into modules |
| [2](#adr-2-shared-tables-with-tenant-ids-composite-keys-and-row-level-security) | Shared tables with tenant IDs, composite keys and row-level security |
| [3](#adr-3-original-files-kept-unchanged) | Original files kept unchanged |
| [4](#adr-4-a-canonical-model-with-separate-events) | A canonical model with separate events |
| [5](#adr-5-our-own-ids-with-source-ids-in-a-dated-lookup) | Our own IDs, with source IDs in a dated lookup |
| [6](#adr-6-human-approved-versioned-mappings) | Human-approved, versioned mappings |
| [7](#adr-7-dated-assignments-with-current-only-departments) | Dated assignments, with current-only departments |
| [8](#adr-8-current-values-in-canonical-tables) | Current values in canonical tables |
| [9](#adr-9-a-postgresql-job-table-and-a-worker) | A PostgreSQL job table and a worker |
| [10](#adr-10-polars-for-transformation) | Polars for transformation |
| [11](#adr-11-llm-suggestions-between-deterministic-steps) | LLM suggestions between deterministic steps (proposed) |
| [12](#adr-12-a-small-interface-for-llm-providers) | A small interface for LLM providers (proposed) |
| [13](#adr-13-only-anonymised-column-descriptions-leave-the-platform) | Only anonymised column descriptions leave the platform (proposed) |

## ADR 1: One application, organised into modules

- **Problem it solves:** the product has several distinct jobs, such as profiling and mapping, that must not become tangled.
- **Why this approach:** one codebase and one database transaction are the easiest to build, test and understand.
- **Alternatives:** microservices, or one codebase without module boundaries.
- **Trade-offs:** code review has to protect the boundaries, and all modules are released together.
- **Future support:** a module with clear service calls can be split out if load ever requires it.

## ADR 2: Shared tables with tenant IDs, composite keys and row-level security

- **Problem it solves:** one customer must never see or link to another customer's employees.
- **Why this approach:** two independent guards protect against a single coding mistake, and there is one schema to migrate.
- **Alternatives:** a schema for each customer, or a database for each customer.
- **Trade-offs:** keys are wider, every transaction must set its tenant, and customers share database capacity.
- **Future support:** analytics and AI features inherit the same guards. A large customer could still be moved to its own database.

## ADR 3: Original files kept unchanged

- **Problem it solves:** some mappings will be wrong, and customers will ask where a figure came from.
- **Why this approach:** any load can be repeated from the original, and any figure traced to a file and row. Rows are staged in PostgreSQL only after approval, so unwanted sensitive columns stay out of the database.
- **Alternatives:** keep only the transformed data, or keep the files without staged rows.
- **Trade-offs:** more storage, and personal data in more places. Retention rules are required.
- **Future support:** a new canonical field can be filled from old files, for as long as they are kept.

## ADR 4: A canonical model with separate events

- **Problem it solves:** every customer's files differ, while analytics needs one shape.
- **Why this approach:** each table has one clear grain, so totals are safe, and planned, worked and paid time can be compared.
- **Alternatives:** one wide table, separate tables for each customer, or generic attribute and value rows.
- **Trade-offs:** more joins and more design work first. A customer field outside the model stays in the raw data until someone adds it.
- **Future support:** reports and ML features work for every customer without custom code.

## ADR 5: Our own IDs, with source IDs in a dated lookup

- **Problem it solves:** staff numbers differ between systems, change, and get reissued.
- **Why this approach:** history stays with the person when a number changes.
- **Alternatives:** use the staff number as the key, or match people by name.
- **Trade-offs:** every load needs a lookup, and uncertain matches need a person's time.
- **Future support:** new sources, such as leave or training records, attach to the same employee.

## ADR 6: Human-approved, versioned mappings

- **Problem it solves:** `ot_hrs` can mean requested, approved, worked or paid hours. A wrong guess gives a believable wrong answer.
- **Why this approach:** the meaning is confirmed once, recorded and reused.
- **Alternatives:** map automatically by name, or write an import script for each customer.
- **Trade-offs:** the first upload is slower and needs someone who knows the data.
- **Future support:** an AI model can become another source of suggestions, with the approval step unchanged. Past answers will measure how good its suggestions are.

## ADR 7: Dated assignments, with current-only departments

- **Problem it solves:** people move departments, and last year's overtime should stay where it belonged.
- **Why this approach:** it keeps the history that affects most reports and skips history nobody has asked for.
- **Alternatives:** full history on every table, or no history.
- **Trade-offs:** after a reorganisation, old totals roll up through the new hierarchy.
- **Future support:** a dated hierarchy table can be added without changing the event tables.

## ADR 8: Current values in canonical tables

- **Problem it solves:** customers resend corrected files, and totals must not double.
- **Why this approach:** each load replaces the rows it covers, so reports need no version filter.
- **Alternatives:** keep every version of every canonical row.
- **Trade-offs:** answering "what did we believe in March?" means loading old versions again.
- **Future support:** history can be added to the tables that need it, starting from the preserved files.

## ADR 9: A PostgreSQL job table and a worker

- **Problem it solves:** large files take longer than a web request, and the work must survive a restart.
- **Why this approach:** the upload and its job are saved together, with no extra infrastructure.
- **Alternatives:** FastAPI background tasks, Celery with Redis, or an orchestration framework.
- **Trade-offs:** we maintain a little retry and locking code, and very high job volumes would outgrow it.
- **Future support:** scheduled connections to customer systems and model training can use the same queue.

## ADR 10: Polars for transformation

- **Problem it solves:** automatic type guessing can turn `00412` into `412` without warning.
- **Why this approach:** Polars has strict column types and handles large files well. Every column is read as text and converted only by the approved mapping.
- **Alternatives:** pandas throughout, or transformation in SQL only.
- **Trade-offs:** fewer people know Polars, and there will be two libraries once ML starts.
- **Future support:** data converts to pandas once, where scikit-learn or Statsmodels needs it.

## ADR 11: LLM suggestions between deterministic steps

- **Problem it solves:** name rules miss unusual, abbreviated or foreign-language column names, and mapping by hand is slow.
- **Why this approach:** the LLM does only what needs judgement about language. Python measures the data first and checks the answers after, and a person approves.
- **Alternatives:** rules only, letting the LLM map automatically, or having it write transformation code.
- **Trade-offs:** another supplier, a cost for each new layout, and a prompt to test and maintain. Suggestions can differ between identical requests.
- **Future support:** stored suggestions and decisions show how often each source is right, so improvement can be measured.

## ADR 12: A small interface for LLM providers

- **Problem it solves:** prices, terms, quality and data location rules change, and some customers may forbid a provider.
- **Why this approach:** one method and shared Pydantic contracts keep OpenAI code in one file.
- **Alternatives:** call OpenAI directly from the mapping code, or adopt a multi-provider library or LLM framework.
- **Trade-offs:** features unique to one provider stay unused unless the interface grows. A new provider still needs its prompt tested.
- **Future support:** a regional or self-hosted model can be added for one customer without changing the pipeline.

## ADR 13: Only anonymised column descriptions leave the platform

- **Problem it solves:** useful suggestions need context, but employee and payroll records must not be sent to a third party.
- **Why this approach:** the request is built from an explicit list of allowed fields. File values are replaced by invented values or rounded ranges, except for a fixed list of harmless words.
- **Alternatives:** send masked real rows, send column names only, or host a model ourselves.
- **Trade-offs:** the LLM sees less, so some columns that real values would explain become questions for the user. Column names can still reveal a little.
- **Future support:** the stored requests give customers and auditors proof of what was shared.

## Open questions

The design uses these defaults until the product owner decides. The first three could change the tables.

| Question | Default in use |
| --- | --- |
| Which date owns a night shift: the start date or the date with most hours? | Start date |
| Must customers see figures as they were known on a past date? | No, current figures only |
| Must past reports keep the department hierarchy from before a reorganisation? | No, today's hierarchy |
| Which overtime cost is official when payroll and operations disagree? | Payroll, with the difference shown |
| Who may see individual names and pay? | HR and payroll roles only |
| What is the smallest group a report may show without that role? | Not set; needed before the first dashboard |
| Is LLM use off until each customer agrees? | Yes, off by default |
| Must OpenAI's zero data retention be in place before real customer files are used? | Not set; needed before the first customer uses it |
| May the author of a mapping approve it? | Yes, if they hold the approver role |
| Which countries come first, and must data stay in them? | Not set; needed before the first customer |
| How long are original files kept? | 24 months, set per customer |
| Which dataset types will the first customer supply? | Employees, overtime and payroll |
| Will customers mostly upload files or connect systems? | Uploads first |
