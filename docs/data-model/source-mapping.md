# Source mapping

A mapping records what a customer's column means. A person approves it before any data loads, because a matching name is only a hint.

## Why names are not enough

| Customer field | Business field | Where it lands | What must be confirmed |
| --- | --- | --- | --- |
| `staff_no` | Employee | Looked up in `employee_identifier` to find `employee_id` | Which system issued the number |
| `ot_hrs` | Overtime hours | `requested_hours`, `approved_hours` or `worked_hours`; `payroll_line.hours` in a payroll file | Which stage, and hours or minutes |
| `ot_amount` | Overtime cost | `overtime_event.reported_cost`; `payroll_line.amount` in a payroll file | Total or hourly rate, and currency |

`staff_no` is never copied into `employee_id`. The first is the customer's value and the second is ours.

## Lifecycle

```mermaid
stateDiagram-v2
  [*] --> Draft: new layout arrives
  Draft --> InReview: every field decided
  InReview --> Draft: changes requested
  InReview --> Approved: approver signs off
  Approved --> Retired: newer version approved for the same layout
  Retired --> [*]
```

An approved version is locked. To change it, the user creates a new version from it.

### 1. Create

Python rules compare each source column with the canonical field list. They use the column name, a synonym list, the inferred type and unit, the profiled values, and earlier mappings from the same customer.

If the customer has switched it on, an LLM then suggests meanings from column names, types and anonymised samples. Python checks every suggestion before anyone sees it. [data-intelligence-layer.md](../architecture/data-intelligence-layer.md) describes this step.

Each suggestion shows a reason and a confidence of high, medium or low. Confidence only orders the review; it never approves anything.

### 2. Resolve ambiguity

A column with several possible meanings stays `unresolved`, with a specific question. A mapping with an unresolved column cannot be submitted for review.

These always need an explicit answer, however confident the suggestion:

- Required fields
- Every hours field: which stage, and which unit
- Every money field: total or rate, and which currency
- Every date with an unclear order, such as 04/05/2026
- Which columns identify one record

### 3. Preview

The user sees 20 rows before and after conversion, the number of rows that would load, and the rows that would be held with reasons. Names and amounts are masked for users without the `hr_payroll` role.

### 4. Approve

A user with the `mapping_approver` role signs off. The platform stores who and when, and adds the approval to the mapping's history. Whether the author may approve their own mapping is an [open question](../decisions/architecture-decisions.md#open-questions).

### 5. Reuse

Each file's column names and types are reduced to a **layout fingerprint**. Until profiling is built, it covers the names only.

```mermaid
flowchart TD
  A[New file for a dataset] --> B{Same layout as an<br/>approved mapping?}
  B -- No --> C[New draft, filled in from<br/>the closest version]
  C --> D[User reviews only<br/>the differences]
  D --> E[Approve]
  B -- Yes --> F{Values look like<br/>earlier versions?}
  F -- No --> G[Pause and ask the user]
  G -- Meaning changed --> C
  G -- Data is right --> H
  F -- Yes --> H[Load with the<br/>approved mapping]
  E --> H
```

The value check matters because a column can keep its name and change its meaning. If typical overtime moves from 2 to 120, the column has probably switched from hours to minutes.

## What a column can become

| Decision | Effect |
| --- | --- |
| `mapped` | Converted and loaded into a canonical field |
| `ignored` | Kept in the raw data, not loaded |
| `do_not_import` | Never staged in the database. Used for bank details, national IDs, medical reasons and similar. |
| `unresolved` | Blocks review until the user decides |

## Storage

Seven tables in the `ingest` schema hold the framework. Their columns are in the [data dictionary](data-dictionary.md).

- `mapping_version`: the dataset, version number, layout fingerprint, status, record key columns and approval.
- `suggestion_run`: one attempt to suggest meanings, by rules, an earlier version or an LLM.
- `mapping_suggestion`: every suggested meaning, with its reason, confidence and check results.
- `mapping_event`: the history of decisions, submissions, change requests and approvals. Rows are only added.
- `mapping_field`: one decision per source column, with its target, conversion, answer, and who decided. A column that feeds two canonical fields has two rows. A constant, such as a currency for the whole file, has no source column.
- `reference_code`: what a source system's code means, for example `WKDY` for the customer's weekday overtime.
- `ingestion_run`: which mapping version each load used.

Only one approved version can exist for each dataset and layout; the database enforces this. A dataset can have several approved layouts at once, for customers whose files alternate.

The example below is the approved mapping for [`overtime_records.csv`](../examples/synthetic-data/overtime_records.csv):

| Source column | Target | Conversion | Confirmed answer |
| --- | --- | --- | --- |
| `staff_no` | `overtime_event.employee_id` | `lookup_employee` | Issued by the HR system |
| `ot_date` | `overtime_event.work_date` | `parse_date` (`YYYY-MM-DD`) | Date the shift started |
| `ot_type` | `overtime_event.overtime_category_id` | `lookup_code` | `WKDY` weekday, `REST` rest day |
| `ot_hrs` | `overtime_event.worked_hours` | `parse_decimal` | Worked, in hours |
| `ot_amount` | `overtime_event.reported_cost` | `parse_decimal` | Total for the record |
| none | `overtime_event.currency_code` | `constant` (`NGN`) | Naira for the whole file |
| `site_code` | `overtime_event.facility_id` | `lookup_code` | Site where it was worked |
| `dept_code` | `overtime_event.department_id` | `lookup_code` | Department where it was worked |
| `status` | `overtime_event.approval_status` | `trim` | Status when exported |
| `reason` | `overtime_event.reason` | `trim` | Free text |

Its record key is `staff_no`, `ot_date` and `ot_type`.

[`overtime_records_v2_layout_change.csv`](../examples/synthetic-data/overtime_records_v2_layout_change.csv) replaces `ot_hrs` with `ot_mins` and drops `reason`. It opens a new draft that asks about those two differences only.

## Conversions

Conversions come from a fixed list in the Python code. Users choose from it and cannot enter code or formulas.

| Conversion | Does |
| --- | --- |
| `trim` | Removes surrounding spaces |
| `parse_date`, `parse_time`, `parse_datetime` | Reads a stated format. Clock times use the site's time zone |
| `parse_decimal` | Reads a stated decimal and thousands separator |
| `parse_integer` | Reads a whole number |
| `minutes_to_hours` | Divides by 60 |
| `constant` | Uses one value for the whole file |
| `lookup_employee` | Finds the employee through `employee_identifier` on the row's date. Payroll checks both ends of the pay period |
| `lookup_code` | Finds the canonical row through `reference_code` |
| `identifier_for_system` | Records the value as the employee's number in a named system, for crosswalk files |

A wide file with one column per overtime type, such as `ot_weekday` and `ot_sunday`, needs one more conversion that turns columns into rows. It is planned but not designed here.

The list of canonical fields also lives in the Python code. It changes through code review, together with the tables.
