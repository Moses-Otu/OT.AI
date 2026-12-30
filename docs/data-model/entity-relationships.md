# Entity relationships

Events connect through shared employees, places and dates. They do not join directly to each other, except that a clocked period can be matched to a planned shift.

`tenant_id` is on every table and is left out of the diagrams. Foreign keys include it, as [ADR 2](../decisions/architecture-decisions.md#adr-2-shared-tables-with-tenant-ids-composite-keys-and-row-level-security) explains.

## People and places

```mermaid
erDiagram
  department |o--o{ department : "is parent of"
  department ||--o{ department_facility : "operates at"
  facility ||--o{ department_facility : "hosts"
  facility ||--o{ production_line : "contains"
  facility |o--o{ shift_definition : "uses"
  employee ||--o| employee_private : "has restricted"
  employee ||--o{ employee_identifier : "is known by"
  employee ||--o{ employee_assignment : "holds"
  department |o--o{ employee_assignment : "is home of"
  facility |o--o{ employee_assignment : "is base of"

  facility {
    uuid facility_id PK
    text name
    text timezone
  }
  department {
    uuid department_id PK
    uuid parent_department_id FK
    text name
  }
  department_facility {
    uuid department_id PK, FK
    uuid facility_id PK, FK
  }
  production_line {
    uuid production_line_id PK
    uuid facility_id FK
    text name
  }
  shift_definition {
    uuid shift_definition_id PK
    uuid facility_id FK
    time start_local
    time end_local
  }
  employee {
    uuid employee_id PK
    date hire_date
    date termination_date
  }
  employee_private {
    uuid employee_id PK, FK
    text full_name
  }
  employee_identifier {
    uuid employee_identifier_id PK
    uuid employee_id FK
    uuid source_system_id FK
    text identifier_value
    daterange valid_during
  }
  employee_assignment {
    uuid employee_assignment_id PK
    uuid employee_id FK
    uuid department_id FK
    uuid facility_id FK
    daterange valid_during
  }
```

## Events

The four employee events can also carry a department, and all but payroll can carry a facility. Those links are listed in the table below the diagram to keep it readable.

```mermaid
erDiagram
  employee ||--o{ scheduled_shift : "is planned for"
  employee ||--o{ attendance_record : "clocks"
  employee ||--o{ overtime_event : "works"
  employee ||--o{ payroll_line : "is paid"
  shift_definition |o--o{ scheduled_shift : "describes"
  scheduled_shift |o--o{ attendance_record : "is matched to"
  overtime_category |o--o{ overtime_event : "classifies"
  pay_period ||--o{ payroll_line : "covers"
  pay_element ||--o{ payroll_line : "classifies"
  production_line ||--o{ production_record : "produces"
  shift_definition |o--o{ production_record : "ran during"

  scheduled_shift {
    uuid scheduled_shift_id PK
    uuid employee_id FK
    uuid shift_definition_id FK
    date work_date
    timestamptz planned_start
    timestamptz planned_end
  }
  attendance_record {
    uuid attendance_record_id PK
    uuid employee_id FK
    uuid scheduled_shift_id FK
    date work_date
    timestamptz clock_in
    timestamptz clock_out
  }
  overtime_event {
    uuid overtime_event_id PK
    uuid employee_id FK
    uuid overtime_category_id FK
    date work_date
    numeric requested_hours
    numeric approved_hours
    numeric worked_hours
    numeric reported_cost
  }
  payroll_line {
    uuid payroll_line_id PK
    uuid employee_id FK
    uuid pay_period_id FK
    uuid pay_element_id FK
    numeric hours
    numeric amount
  }
  production_record {
    uuid production_record_id PK
    uuid production_line_id FK
    uuid shift_definition_id FK
    date production_date
    numeric actual_quantity
  }
  pay_period {
    uuid pay_period_id PK
    date period_start
    date period_end
  }
  pay_element {
    uuid pay_element_id PK
    text code
    boolean is_overtime
  }
  overtime_category {
    uuid overtime_category_id PK
    text name
  }
```

| Event | Department link | Facility link |
| --- | --- | --- |
| `scheduled_shift` | Where the shift was planned | Where the shift was planned |
| `attendance_record` | Where the person clocked, if known | Where the person clocked, if known |
| `overtime_event` | Where the overtime was worked | Where the overtime was worked |
| `payroll_line` | Department charged | None; use the employee's assignment |
| `production_record` | None | Through its production line |

## Source data

These tables record what arrived, what it means and how it was loaded.

```mermaid
erDiagram
  source_system ||--o{ dataset : "supplies"
  dataset ||--o{ dataset_version : "is delivered as"
  dataset_version ||--o{ source_column : "contains"
  source_column ||--o| column_profile : "is measured by"
  dataset_version ||--o{ raw_row : "is staged as"
  dataset ||--o{ mapping_version : "is interpreted by"
  mapping_version ||--o{ mapping_field : "consists of"
  mapping_version ||--o{ mapping_event : "has history"
  dataset_version ||--o{ suggestion_run : "is interpreted in"
  suggestion_run ||--o{ mapping_suggestion : "proposes"
  source_column ||--o{ mapping_suggestion : "receives"
  mapping_suggestion |o--o{ mapping_field : "is accepted as"
  dataset_version ||--o{ ingestion_run : "is loaded by"
  mapping_version ||--o{ ingestion_run : "is used by"
  ingestion_run ||--o{ row_issue : "reports"
  source_system ||--o{ reference_code : "issues"
  source_system ||--o{ employee_identifier : "issues"
```

Each `reference_code` row also points to exactly one canonical row: a department, facility, production line, shift definition, overtime category or pay element.

Every event row also points to its `dataset` and `ingestion_run`. From any figure you can therefore reach the load, the mapping version, the file and the row.

## Reading the lines

| Symbol | Meaning |
| --- | --- |
| `\|\|` | Exactly one |
| `\|o` | None or one |
| `o{` | None or many |
