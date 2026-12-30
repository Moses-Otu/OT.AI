# Data flow

Every dataset follows the same eight steps. A new customer needs a new mapping, not new code, and nothing reaches the canonical tables without an approved mapping.

```mermaid
flowchart TD
  R[1. Receive<br/>store file, register version] --> P[2. Profile<br/>measure columns, infer layout]
  P --> K{Known layout,<br/>similar values?}
  K -- No --> M[3. Map<br/>suggest, check and ask]
  M --> A[4. Approve<br/>a person signs off]
  A --> V
  K -- Yes --> V[5. Validate<br/>types, ranges, logic]
  V --> I[6. Identify<br/>employees and codes]
  I --> L[7. Load<br/>one transaction]
  L --> N[8. Analyse<br/>views over core]
  V -. held rows .-> Q[Issue list]
  I -. held rows .-> Q
  Q -. fixed, run again .-> V
```

## The steps

### 1. Receive

The user registers a dataset once: its name, type, source system and load mode. Each file then becomes a numbered version.

The original file is stored unchanged, with a SHA-256 hash. Sending the same file to the same dataset again is refused, with a link to the existing version. Direct connections to customer systems will later deliver files into this same step.

### 2. Profile and discover the schema

**Profiling** measures what is there: blanks, distinct counts, ranges and formats. **Schema discovery** interprets it: probable types, units, keys and layout. Neither decides meaning.

The file is read as text, straight from storage. Nothing is copied into `ingest.raw_row` yet, because nobody has said which columns must not be imported.

### 3 and 4. Map and approve

Python rules, and an LLM where the customer has agreed to it, suggest what each column means. Python checks the suggestions and a person approves the result. [source-mapping.md](../data-model/source-mapping.md) and [data-intelligence-layer.md](data-intelligence-layer.md) describe these steps. A known layout with similar values skips them and uses its approved mapping.

### 5. Validate

The worker stages the rows as text in `ingest.raw_row`, without `do_not_import` columns. It then converts and checks them.

| Level | Example checks | Result |
| --- | --- | --- |
| File | No rows, missing required column, confirmed period does not match the dates | The load stops |
| Row, error | Unreadable date, clock-out before clock-in, exact duplicate, money without a currency | The row is held |
| Row, warning | Missing clock-out, very long shift, date outside the employee's assignment | The row loads with a flag |
| Across datasets | Same employee, date and category already supplied by another dataset | The row is held for a decision |

Checks based on a customer's policy, such as a weekly maximum, stay off until the customer sets them.

### 6. Identify

Staff numbers are looked up in `core.employee_identifier` on the row's date. Department, site, shift, overtime and pay codes are looked up in `ingest.reference_code`. An unknown value holds the row; it never becomes a guessed employee.

### 7. Load

One transaction replaces the rows covered by the new version and writes the results of the run. If anything fails, the earlier data stays as it was. Running the same load twice gives the same result.

The number of rows read always equals the number loaded plus the number held. When any rows are held, the reports for that period say so.

### 8. Analyse

Reports read views in the `analytics` schema. They never read source data.

## Order for a new customer

Events need something to point to, so the order matters:

1. Facilities
2. Departments
3. Employees, and a crosswalk if staff numbers differ between systems
4. Shift schedules
5. Attendance, overtime, payroll and production, in any order

If events arrive early, their rows are held and can be run again once the employees exist.

## Version status

```mermaid
stateDiagram-v2
  [*] --> received
  received --> profiled
  profiled --> awaiting_approval: new layout or unusual values
  profiled --> loading: known layout
  awaiting_approval --> loading: mapping approved
  loading --> loaded
  loading --> failed
  failed --> loading: run again
  loaded --> superseded: later version replaces all its rows
```

## How datasets relate

Datasets never join to each other directly. They connect because their rows point to the same canonical employee, place or date.

```mermaid
flowchart LR
  S1[Shift schedule<br/>staff_no] --> E((employee))
  S2[Attendance<br/>badge_no] --> E
  S3[Overtime<br/>staff_no] --> E
  S4[Payroll<br/>payroll_ref] --> E
  S3 --> F((facility<br/>and date))
  S5[Production<br/>site_code] --> F
```

The [synthetic files](../examples/synthetic-data/README.md) show this with three numbering systems, and list the totals a correct load should give.
