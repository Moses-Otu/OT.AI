# Canonical model

The canonical model is the one shape that every customer's data is converted into. It has 17 tables: 12 for entities and reference lists, and 5 for events. Planned, clocked, claimed and paid time are kept in separate tables, because the differences between them are what the product exists to find.

Every column is listed in [data-dictionary.md](data-dictionary.md), and the relationships are drawn in [entity-relationships.md](entity-relationships.md).

## Four terms

| Term | Meaning | Example |
| --- | --- | --- |
| Dataset | A named, recurring supply of data from a customer. Each delivery is a new version. | "Plant overtime sheet", version 4 |
| Database table | Our storage structure. It has the same shape for every customer. | `core.overtime_event` |
| Business entity | Something that keeps its identity while its details change. | An employee, a department, a facility |
| Business event | Something that happened at a point or over a period in time. It can be corrected, but it does not evolve. | One employee worked 3 overtime hours on 12 May |

One dataset can feed several tables: a payroll file supplies pay periods, pay elements and payroll lines. One table can be fed by several datasets: each plant may send its own overtime sheet.

Entities need identity matching and history. Events need a clear grain and protection against being loaded twice. **Grain** means what exactly one row stands for.

## Entities and reference lists

| Table | One row is | History |
| --- | --- | --- |
| `facility` | One physical site | Current state only |
| `department` | One organisational unit | Current state only |
| `department_facility` | One department operating at one site | Current state only |
| `production_line` | One line at one site | Current state only |
| `employee` | One person at one customer | Hire and termination dates |
| `employee_private` | One employee's restricted details | Current state only |
| `employee_identifier` | One staff number, in one system, for one person | Dated |
| `employee_assignment` | One person in one department, site and role | Dated |
| `shift_definition` | One named shift pattern | Current state only |
| `overtime_category` | One of the customer's overtime types | Current state only |
| `pay_element` | One payroll code | Current state only |
| `pay_period` | One period in one pay calendar | Its own dates |

## Events

| Table | One row is | Main measures |
| --- | --- | --- |
| `scheduled_shift` | One person's one planned shift | Planned start and end |
| `attendance_record` | One person's one unbroken clocked period | Clock in, clock out, worked minutes |
| `overtime_event` | One person, work date and overtime category, from one source record | Requested, approved and worked hours; reported cost |
| `payroll_line` | One person, pay period and pay element, per source line | Paid hours and amount |
| `production_record` | One line's output of one product on one date or shift | Planned and actual quantity, downtime |

`production_record` has no employee. It connects to overtime only through facility and date, so it can show that both rose together, not that one person's overtime produced a given case.

## Source identifiers and canonical identifiers

A **canonical identifier** is a UUID we generate, such as `employee_id`. It never changes and means nothing outside the platform. A **source identifier** is a value a customer's system uses, such as `staff_no`. It is stored as text, with the system that issued it.

Source identifiers live in two places:

- `core.employee_identifier` for people. It is dated, because staff numbers change and get reissued.
- `ingest.reference_code` for department, site, line, shift, overtime type and pay codes. It has a scope, because a code such as `L1` can exist at two sites.

```mermaid
flowchart LR
  A["HR staff_no 00412<br/>from 2 Feb 2026"] --> E(("employee_id<br/>person A"))
  B["Clock badge BDG-88133"] --> E
  C["Payroll ref P3377"] --> E
  D["HR staff_no 00412<br/>until 30 Nov 2025"] --> F(("employee_id<br/>person B"))
```

### Matching rules for employees

1. The same number in the same source system, on a date inside its valid period, matches automatically.
2. A match between systems needs a crosswalk file from the customer or a user's confirmation.
3. Similar names can prompt a question to a user. They never merge two people.
4. An unknown number holds the row back as `unknown_employee`. The user can link it, or create the employee.
5. An employee file that gives a number still in use a different joining date is held as `identifier_already_in_use`. It could be a corrected date or a new person, and a user has to say which.

If two employee records later prove to be one person, a user confirms the merge. The identifiers move to the surviving employee and the affected dataset versions are loaded again.

## Departments and facilities

A department is an organisational unit and a facility is a place, so neither contains the other. Packaging can operate at three plants, and one plant can host many departments. `department_facility` records which combinations exist.

An employee's home department and site come from `employee_assignment`, on the date in question. An event's own `department_id` and `facility_id` say where the work happened. The two can differ when someone is loaned to another team, and that difference is worth reporting.

## Time

- **Work date** is the local date on which a shift starts. A 22:00 to 06:00 shift belongs to one date.
- **Matching clocked time to shifts:** a clocked period belongs to the planned shift it overlaps most, if they share at least half of the shorter one. It then takes that shift's work date, so arriving at 00:30 for a 22:00 shift counts towards the day the shift started. Loading a new roster matches attendance again. Without a match, the work date is the clock-in date.
- **Clock times** use `timestamptz`. Local source times are converted using the facility's time zone.
- **Valid periods** use `daterange`, with the start included and the end excluded. The database refuses overlapping periods for one staff number, and for one employee's primary assignment.
- **Pay period** says when overtime was paid. `earned_during` says when it was earned, if the source supplies it.
- **Department changes** are kept on the assignment. The department hierarchy itself keeps only today's version, so old totals roll up through the current structure.

## Overtime hours and cost

Overtime hours can be requested, approved, worked or paid. The first three are separate columns on `overtime_event`; paid hours are on `payroll_line`.

`payroll_line.amount` is what was paid. `overtime_event.reported_cost` is what the operational system claimed. A report uses one, or compares the two. It never adds them.

Payroll is per pay period and overtime is per day, so no foreign key links them. They are compared after overtime is added up to employee and pay period.

The model stores no multipliers, thresholds or eligibility rules. It records what customers report and calculates no entitlement.

## Corrections and repeated loads

Every event row stores its dataset, load, source row number and a source record key. The key comes from the source's own record ID or, if there is none, from the columns the user confirmed as identifying a record. A unique rule on dataset and key stops the same record from loading twice.

A new dataset version replaces the rows it covers, according to the dataset's load mode:

| Load mode | Effect |
| --- | --- |
| `replace_all` | Every row from this dataset is replaced |
| `replace_period` | Rows from this dataset inside the confirmed period are replaced |
| `upsert` | Matching keys are updated and new keys added; nothing is removed |

The canonical tables hold current values. Earlier values can be rebuilt from the preserved files.

Two different datasets can describe the same overtime, for example a plant sheet and a head office summary. The unique rule cannot catch that. Validation therefore looks for the same employee, date and category in another dataset, and holds the row for a user to decide.

When two datasets describe the same employee, the one with the lowest `attribute_priority` supplies the details.

## Support for analytics

Reports will read views in the `analytics` schema, each with a stated grain.

| View | Grain | Question |
| --- | --- | --- |
| `overtime_daily` | Facility, department, category, date | Where and when is overtime happening? |
| `overtime_vs_payroll` | Employee, pay period | Does paid overtime match worked overtime? |
| `attendance_vs_schedule` | Employee, work date | Was extra time worked but not recorded? |
| `overtime_vs_output` | Facility, date, quantity unit | Does overtime rise with production? |

Each event type is added up to the shared grain before it is joined. This matters: in the [synthetic files](../examples/synthetic-data/README.md), joining overtime rows directly to payroll rows turns 152 overtime hours into 410, because each overtime row repeats once per payroll line.

These are ordinary views at first. A slow view becomes a materialised view, and a very large event table can be partitioned by date, once measurements show the need.
