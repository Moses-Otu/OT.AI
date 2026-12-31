# Data dictionary

Every table and column in the database, with type, key and meaning. The tables are created by the migrations in [`backend/migrations`](../../backend/migrations/versions), and a test checks that this page lists the same columns.

- **PK** is the primary key, **FK** a foreign key, and **Req.** means a value is required.
- Every foreign key to a tenant-owned table includes `tenant_id`, for example `(tenant_id, employee_id)`. A row can therefore only point to rows of the same customer.
- UUID keys default to `uuidv7()`, which needs PostgreSQL 18 or later.
- What each table is for is explained in [canonical-model.md](canonical-model.md). Business terms are in [business-definitions.md](business-definitions.md).

## Canonical tables (`core`)

### `core.facility`

One physical site.

| Column | Type | Key | Req. | Meaning |
| --- | --- | --- | --- | --- |
| `facility_id` | uuid | PK | Yes | Primary key |
| `tenant_id` | uuid | FK tenant | Yes | The customer that owns the row |
| `name` | text |  | Yes | Display name |
| `facility_type` | text |  |  | Plant, warehouse or depot |
| `country_code` | char(2) |  |  | ISO 3166 two-letter code |
| `timezone` | text |  | Yes | IANA name used to interpret local times |

### `core.department`

One organisational unit. Current state only.

| Column | Type | Key | Req. | Meaning |
| --- | --- | --- | --- | --- |
| `department_id` | uuid | PK | Yes | Primary key |
| `tenant_id` | uuid | FK tenant | Yes | The customer that owns the row |
| `name` | text |  | Yes | Display name |
| `parent_department_id` | uuid | FK department |  | Unit above it today; empty at the top |

### `core.department_facility`

One department operating at one facility.

| Column | Type | Key | Req. | Meaning |
| --- | --- | --- | --- | --- |
| `tenant_id` | uuid | PK | Yes | The customer that owns the row |
| `department_id` | uuid | PK, FK department | Yes | Department |
| `facility_id` | uuid | PK, FK facility | Yes | Facility |

### `core.production_line`

One production line at one facility.

| Column | Type | Key | Req. | Meaning |
| --- | --- | --- | --- | --- |
| `production_line_id` | uuid | PK | Yes | Primary key |
| `tenant_id` | uuid |  | Yes | The customer that owns the row |
| `facility_id` | uuid | FK facility | Yes | Facility |
| `name` | text |  | Yes | Display name |

### `core.employee`

One person at one customer. Holds no name.

| Column | Type | Key | Req. | Meaning |
| --- | --- | --- | --- | --- |
| `employee_id` | uuid | PK | Yes | Primary key |
| `tenant_id` | uuid | FK tenant | Yes | The customer that owns the row |
| `hire_date` | date |  |  | Most recent start date |
| `termination_date` | date |  |  | Last day; empty while employed |

### `core.employee_private`

Restricted personal details of one employee.

| Column | Type | Key | Req. | Meaning |
| --- | --- | --- | --- | --- |
| `employee_id` | uuid | PK, FK employee | Yes | Internal employee ID, never the staff number |
| `tenant_id` | uuid |  | Yes | The customer that owns the row |
| `full_name` | text |  |  | Personal data; restricted role only |

### `core.employee_identifier`

One staff number, in one source system, for one person over a period.

| Column | Type | Key | Req. | Meaning |
| --- | --- | --- | --- | --- |
| `employee_identifier_id` | uuid | PK | Yes | Primary key |
| `tenant_id` | uuid |  | Yes | The customer that owns the row |
| `employee_id` | uuid | FK employee | Yes | Internal employee ID, never the staff number |
| `source_system_id` | uuid | FK source_system | Yes | System the data or code came from |
| `identifier_value` | text |  | Yes | Source value as text, e.g. 00412 |
| `valid_during` | daterange |  | Yes | Dates the row applies; start included, end excluded |
| `match_method` | text |  | Yes | same_system, crosswalk or user_confirmed |
| `confirmed_by` | uuid |  |  | User who confirmed the match, if any |

### `core.employee_assignment`

One employee in one department, facility and role for a period.

| Column | Type | Key | Req. | Meaning |
| --- | --- | --- | --- | --- |
| `employee_assignment_id` | uuid | PK | Yes | Primary key |
| `tenant_id` | uuid |  | Yes | The customer that owns the row |
| `employee_id` | uuid | FK employee | Yes | Internal employee ID, never the staff number |
| `department_id` | uuid | FK department |  | Department |
| `facility_id` | uuid | FK facility |  | Facility |
| `job_title` | text |  |  | As supplied |
| `grade` | text |  |  | As supplied |
| `employment_type` | text |  |  | E.g. permanent, contract, casual |
| `cost_centre_code` | text |  |  | As supplied |
| `is_primary` | boolean |  | Yes | One primary assignment at a time |
| `valid_during` | daterange |  | Yes | Dates the row applies; start included, end excluded |

### `core.shift_definition`

One named shift pattern.

| Column | Type | Key | Req. | Meaning |
| --- | --- | --- | --- | --- |
| `shift_definition_id` | uuid | PK | Yes | Primary key |
| `tenant_id` | uuid |  | Yes | The customer that owns the row |
| `facility_id` | uuid | FK facility |  | Facility |
| `name` | text |  | Yes | Display name |
| `start_local` | time |  | Yes | Planned local start |
| `end_local` | time |  | Yes | Earlier than the start means it ends the next day |
| `break_minutes` | integer |  |  | Planned break; empty if not supplied |

### `core.overtime_category`

One overtime type, using the customer's own label.

| Column | Type | Key | Req. | Meaning |
| --- | --- | --- | --- | --- |
| `overtime_category_id` | uuid | PK | Yes | Primary key |
| `tenant_id` | uuid | FK tenant | Yes | The customer that owns the row |
| `name` | text |  | Yes | Display name |

### `core.pay_element`

One pay code from payroll.

| Column | Type | Key | Req. | Meaning |
| --- | --- | --- | --- | --- |
| `pay_element_id` | uuid | PK | Yes | Primary key |
| `tenant_id` | uuid | FK tenant | Yes | The customer that owns the row |
| `code` | text |  | Yes | Payroll code, e.g. 2010 |
| `name` | text |  |  | Display name |
| `is_overtime` | boolean |  |  | Empty until a user confirms it |

### `core.pay_period`

One pay period in one pay calendar.

| Column | Type | Key | Req. | Meaning |
| --- | --- | --- | --- | --- |
| `pay_period_id` | uuid | PK | Yes | Primary key |
| `tenant_id` | uuid | FK tenant | Yes | The customer that owns the row |
| `pay_calendar` | text |  | Yes | E.g. monthly staff, fortnightly plant |
| `period_start` | date |  | Yes | First day covered |
| `period_end` | date |  | Yes | Last day covered |
| `payment_date` | date |  |  | Date paid |

### `core.scheduled_shift`

One employee's one planned shift.

| Column | Type | Key | Req. | Meaning |
| --- | --- | --- | --- | --- |
| `scheduled_shift_id` | uuid | PK | Yes | Primary key |
| `tenant_id` | uuid |  | Yes | The customer that owns the row |
| `employee_id` | uuid | FK employee | Yes | Internal employee ID, never the staff number |
| `shift_definition_id` | uuid | FK shift_definition |  | Shift pattern, if known |
| `facility_id` | uuid | FK facility |  | Facility |
| `department_id` | uuid | FK department |  | Department |
| `work_date` | date |  | Yes | Local date on which the shift starts |
| `planned_start` | timestamptz |  | Yes | Planned start |
| `planned_end` | timestamptz |  | Yes | Planned end |
| `dataset_id` | uuid | FK dataset | Yes | Dataset the row came from |
| `ingestion_run_id` | uuid | FK ingestion_run | Yes | Load that wrote the row |
| `source_row_number` | integer |  | Yes | Row position in the source file |
| `source_record_key` | text |  | Yes | Repeatable key of the source record; blocks double loading |
| `loaded_at` | timestamptz |  | Yes | When the row was written |

### `core.attendance_record`

One employee's one unbroken clocked period.

| Column | Type | Key | Req. | Meaning |
| --- | --- | --- | --- | --- |
| `attendance_record_id` | uuid | PK | Yes | Primary key |
| `tenant_id` | uuid |  | Yes | The customer that owns the row |
| `employee_id` | uuid | FK employee | Yes | Internal employee ID, never the staff number |
| `scheduled_shift_id` | uuid | FK scheduled_shift |  | Matched planned shift; empty when none matches |
| `facility_id` | uuid | FK facility |  | Facility |
| `department_id` | uuid | FK department |  | Department |
| `work_date` | date |  | Yes | Local date on which the shift starts |
| `clock_in` | timestamptz |  |  | Empty if the punch is missing |
| `clock_out` | timestamptz |  |  | Empty if the punch is missing; never guessed |
| `worked_minutes` | integer |  |  | From the source, or calculated when both punches exist |
| `dataset_id` | uuid | FK dataset | Yes | Dataset the row came from |
| `ingestion_run_id` | uuid | FK ingestion_run | Yes | Load that wrote the row |
| `source_row_number` | integer |  | Yes | Row position in the source file |
| `source_record_key` | text |  | Yes | Repeatable key of the source record; blocks double loading |
| `loaded_at` | timestamptz |  | Yes | When the row was written |

### `core.overtime_event`

One employee, work date and overtime category, from one source record.

| Column | Type | Key | Req. | Meaning |
| --- | --- | --- | --- | --- |
| `overtime_event_id` | uuid | PK | Yes | Primary key |
| `tenant_id` | uuid |  | Yes | The customer that owns the row |
| `employee_id` | uuid | FK employee | Yes | Internal employee ID, never the staff number |
| `overtime_category_id` | uuid | FK overtime_category |  | Customer overtime type |
| `facility_id` | uuid | FK facility |  | Facility |
| `department_id` | uuid | FK department |  | Department where the overtime was worked |
| `work_date` | date |  | Yes | Local date on which the shift starts |
| `started_at` | timestamptz |  |  | Start, if supplied |
| `ended_at` | timestamptz |  |  | End, if supplied |
| `requested_hours` | numeric(6,2) |  |  | Hours asked for |
| `approved_hours` | numeric(6,2) |  |  | Hours authorised |
| `worked_hours` | numeric(6,2) |  |  | Hours recorded as worked |
| `reported_cost` | numeric(14,2) |  |  | Cost claimed by the operational system; not what was paid |
| `currency_code` | char(3) |  |  | ISO 4217 code, e.g. NGN |
| `approval_status` | text |  |  | As supplied |
| `reason` | text |  |  | As supplied; may contain personal detail |
| `dataset_id` | uuid | FK dataset | Yes | Dataset the row came from |
| `ingestion_run_id` | uuid | FK ingestion_run | Yes | Load that wrote the row |
| `source_row_number` | integer |  | Yes | Row position in the source file |
| `source_record_key` | text |  | Yes | Repeatable key of the source record; blocks double loading |
| `loaded_at` | timestamptz |  | Yes | When the row was written |

### `core.payroll_line`

One employee, pay period and pay element, per source line.

| Column | Type | Key | Req. | Meaning |
| --- | --- | --- | --- | --- |
| `payroll_line_id` | uuid | PK | Yes | Primary key |
| `tenant_id` | uuid |  | Yes | The customer that owns the row |
| `employee_id` | uuid | FK employee | Yes | Internal employee ID, never the staff number |
| `pay_period_id` | uuid | FK pay_period | Yes | Period in which it was paid |
| `pay_element_id` | uuid | FK pay_element | Yes | Pay code |
| `department_id` | uuid | FK department |  | Department charged, if supplied |
| `earned_during` | daterange |  |  | Dates it was earned, if supplied |
| `hours` | numeric(8,2) |  |  | Paid hours; negative for a reversal |
| `amount` | numeric(14,2) |  | Yes | Paid amount; negative for a reversal |
| `currency_code` | char(3) |  | Yes | ISO 4217 code, e.g. NGN |
| `dataset_id` | uuid | FK dataset | Yes | Dataset the row came from |
| `ingestion_run_id` | uuid | FK ingestion_run | Yes | Load that wrote the row |
| `source_row_number` | integer |  | Yes | Row position in the source file |
| `source_record_key` | text |  | Yes | Repeatable key of the source record; blocks double loading |
| `loaded_at` | timestamptz |  | Yes | When the row was written |

### `core.production_record`

One line's output of one product on one date or shift.

| Column | Type | Key | Req. | Meaning |
| --- | --- | --- | --- | --- |
| `production_record_id` | uuid | PK | Yes | Primary key |
| `tenant_id` | uuid |  | Yes | The customer that owns the row |
| `production_line_id` | uuid | FK production_line | Yes | Production line |
| `shift_definition_id` | uuid | FK shift_definition |  | Shift, if supplied |
| `production_date` | date |  | Yes | Local production date |
| `product_code` | text |  |  | As supplied |
| `planned_quantity` | numeric(16,3) |  |  | Target output |
| `actual_quantity` | numeric(16,3) |  |  | Actual output |
| `quantity_unit` | text |  | Yes | E.g. cases, kg, litres |
| `downtime_minutes` | integer |  |  | Stopped time |
| `dataset_id` | uuid | FK dataset | Yes | Dataset the row came from |
| `ingestion_run_id` | uuid | FK ingestion_run | Yes | Load that wrote the row |
| `source_row_number` | integer |  | Yes | Row position in the source file |
| `source_record_key` | text |  | Yes | Repeatable key of the source record; blocks double loading |
| `loaded_at` | timestamptz |  | Yes | When the row was written |

## Source data tables (`ingest`)

### `ingest.source_system`

One customer system that issues data, such as an HR or clocking system.

| Column | Type | Key | Req. | Meaning |
| --- | --- | --- | --- | --- |
| `source_system_id` | uuid | PK | Yes | Primary key |
| `tenant_id` | uuid | FK tenant | Yes | The customer that owns the row |
| `name` | text |  | Yes | Display name |

### `ingest.dataset`

One named, recurring supply of data.

| Column | Type | Key | Req. | Meaning |
| --- | --- | --- | --- | --- |
| `dataset_id` | uuid | PK | Yes | Primary key |
| `tenant_id` | uuid |  | Yes | The customer that owns the row |
| `source_system_id` | uuid | FK source_system | Yes | System the data or code came from |
| `name` | text |  | Yes | Display name |
| `dataset_type` | text |  | Yes | E.g. overtime_records |
| `load_mode` | text |  | Yes | How a new version relates to earlier ones |
| `attribute_priority` | integer |  | Yes | Lowest number wins when two datasets describe the same employee |

### `ingest.dataset_version`

One delivery of a dataset.

| Column | Type | Key | Req. | Meaning |
| --- | --- | --- | --- | --- |
| `dataset_version_id` | uuid | PK | Yes | Primary key |
| `tenant_id` | uuid |  | Yes | The customer that owns the row |
| `dataset_id` | uuid | FK dataset | Yes | Dataset the row came from |
| `version_number` | integer |  | Yes | 1, 2, 3 within the dataset |
| `storage_key` | text |  | Yes | Location of the unchanged original file |
| `original_filename` | text |  | Yes | As uploaded |
| `file_sha256` | char(64) |  | Yes | Hash used to detect a repeated file |
| `file_format` | jsonb |  |  | Delimiter, encoding, sheet |
| `layout_fingerprint` | char(64) |  |  | Hash of the normalised column names. Types will be added with profiling |
| `row_count` | integer |  |  | Rows found |
| `period_covered` | daterange |  |  | Dates covered; confirmed by the user for replace_period |
| `status` | text |  | Yes | Current state |
| `uploaded_by` | uuid | FK app_user |  | User who uploaded it |
| `received_at` | timestamptz |  | Yes | When it arrived |

### `ingest.source_column`

One column found in one version.

| Column | Type | Key | Req. | Meaning |
| --- | --- | --- | --- | --- |
| `source_column_id` | uuid | PK | Yes | Primary key |
| `tenant_id` | uuid |  | Yes | The customer that owns the row |
| `dataset_version_id` | uuid | FK dataset_version | Yes | Dataset version it belongs to |
| `position` | integer |  | Yes | Order in the file |
| `source_name` | text |  | Yes | Header as supplied |
| `inferred_type` | text |  |  | Probable type |
| `inferred_unit` | text |  |  | Probable unit, e.g. minutes |
| `is_suspected_sensitive` | boolean |  | Yes | Hides values until a person decides |

### `ingest.column_profile`

Statistics for one source column.

| Column | Type | Key | Req. | Meaning |
| --- | --- | --- | --- | --- |
| `source_column_id` | uuid | PK, FK source_column | Yes | Column it describes |
| `tenant_id` | uuid |  | Yes | The customer that owns the row |
| `null_count` | integer |  | Yes | Empty values |
| `distinct_count` | integer |  | Yes | Different values |
| `min_value` | text |  |  | Empty for suspected sensitive columns |
| `max_value` | text |  |  | Empty for suspected sensitive columns |
| `median_value` | numeric |  |  | Numeric columns only |
| `format_patterns` | jsonb |  |  | Shapes such as 99/99/9999, not real values |

### `ingest.mapping_version`

One version of the meaning of a dataset layout. Locked once approved.

| Column | Type | Key | Req. | Meaning |
| --- | --- | --- | --- | --- |
| `mapping_version_id` | uuid | PK | Yes | Primary key |
| `tenant_id` | uuid |  | Yes | The customer that owns the row |
| `dataset_id` | uuid | FK dataset | Yes | Dataset the row came from |
| `version_number` | integer |  | Yes | 1, 2, 3 within the dataset |
| `layout_fingerprint` | char(64) |  | Yes | Layout it applies to |
| `status` | text |  | Yes | Current state |
| `record_key_columns` | text[] |  |  | Source columns that identify a record |
| `created_by` | uuid | FK app_user |  | Author |
| `approved_by` | uuid | FK app_user |  | Approver |
| `approved_at` | timestamptz |  |  | Approval time |

### `ingest.mapping_field`

One decision within a mapping version.

| Column | Type | Key | Req. | Meaning |
| --- | --- | --- | --- | --- |
| `mapping_field_id` | uuid | PK | Yes | Primary key |
| `tenant_id` | uuid |  | Yes | The customer that owns the row |
| `mapping_version_id` | uuid | FK mapping_version | Yes | Mapping version it belongs to |
| `source_name` | text |  |  | Source column; empty for a constant value |
| `decision` | text |  | Yes | mapped, ignored, do_not_import or unresolved |
| `target_table` | text |  |  | Canonical table |
| `target_field` | text |  |  | Canonical field |
| `conversion` | text |  |  | Name from the fixed conversion list |
| `conversion_options` | jsonb |  |  | E.g. a date format |
| `question` | text |  |  | Question asked when unclear |
| `answer` | text |  |  | What the user confirmed |
| `mapping_suggestion_id` | uuid | FK mapping_suggestion |  | Suggestion the user accepted; empty when they chose for themselves |
| `decided_by` | uuid | FK app_user |  | User who decided |
| `decided_at` | timestamptz |  |  | When they decided |

### `ingest.suggestion_run`

One attempt to suggest meanings for one dataset version.

| Column | Type | Key | Req. | Meaning |
| --- | --- | --- | --- | --- |
| `suggestion_run_id` | uuid | PK | Yes | Primary key |
| `tenant_id` | uuid |  | Yes | The customer that owns the row |
| `dataset_version_id` | uuid | FK dataset_version | Yes | Dataset version it belongs to |
| `source` | text |  | Yes | rules, previous_version or llm |
| `provider` | text |  |  | E.g. openai; LLM runs only |
| `model` | text |  |  | Exact model used; LLM runs only |
| `prompt_version` | text |  |  | Version of the instructions; LLM runs only |
| `contract_version` | text |  |  | Version of the request and response shapes |
| `catalogue_version` | text |  | Yes | Version of the canonical field list |
| `request_payload` | jsonb |  |  | Exactly what was sent, already anonymised |
| `request_sha256` | char(64) |  |  | Hash used to avoid paying for the same request twice |
| `status` | text |  | Yes | succeeded, refused, invalid or failed |
| `input_tokens` | integer |  |  | For cost tracking |
| `output_tokens` | integer |  |  | For cost tracking |
| `started_at` | timestamptz |  | Yes | Start |
| `finished_at` | timestamptz |  |  | End |

### `ingest.mapping_suggestion`

One possible meaning for one source column, from one run. Never changed by a user decision.

| Column | Type | Key | Req. | Meaning |
| --- | --- | --- | --- | --- |
| `mapping_suggestion_id` | uuid | PK | Yes | Primary key |
| `tenant_id` | uuid |  | Yes | The customer that owns the row |
| `suggestion_run_id` | uuid | FK suggestion_run | Yes | Run that produced it |
| `source_column_id` | uuid | FK source_column | Yes | Source column |
| `rank` | integer |  | Yes | 1 is the best candidate |
| `target_table` | text |  |  | Suggested canonical table; empty when nothing fits |
| `target_field` | text |  |  | Suggested canonical field; empty when nothing fits |
| `conversion` | text |  |  | Name from the fixed conversion list |
| `conversion_options` | jsonb |  |  | E.g. a date format |
| `reason` | text |  | Yes | Explanation shown to the user |
| `model_confidence` | text |  |  | The LLM's own rating; kept for comparison only |
| `confidence` | text |  | Yes | high, medium or low, worked out in Python |
| `check_status` | text |  | Yes | passed or rejected |
| `check_failures` | text[] |  |  | Codes of failed checks |

### `ingest.mapping_event`

One step in the history of a mapping version. Rows are only added, never changed.

| Column | Type | Key | Req. | Meaning |
| --- | --- | --- | --- | --- |
| `mapping_event_id` | uuid | PK | Yes | Primary key |
| `tenant_id` | uuid |  | Yes | The customer that owns the row |
| `mapping_version_id` | uuid | FK mapping_version | Yes | Mapping version it belongs to |
| `event_type` | text |  | Yes | created, field_decided, submitted, changes_requested, approved or retired |
| `app_user_id` | uuid | FK app_user |  | Who acted; empty for the worker |
| `source_name` | text |  |  | Column concerned, for field decisions |
| `old_value` | jsonb |  |  | Decision before |
| `new_value` | jsonb |  |  | Decision after |
| `comment` | text |  |  | Reason given |
| `occurred_at` | timestamptz |  | Yes | When |

### `ingest.reference_code`

One source code and the canonical row it means.

| Column | Type | Key | Req. | Meaning |
| --- | --- | --- | --- | --- |
| `reference_code_id` | uuid | PK | Yes | Primary key |
| `tenant_id` | uuid |  | Yes | The customer that owns the row |
| `source_system_id` | uuid | FK source_system | Yes | System the data or code came from |
| `code_type` | text |  | Yes | Which kind of thing the code names |
| `code_scope` | text |  | Yes | Site code when a code is only unique within a site; otherwise blank |
| `source_code` | text |  | Yes | Code as supplied |
| `department_id` | uuid | FK department |  | Set when the code is a department |
| `facility_id` | uuid | FK facility |  | Set when the code is a facility |
| `production_line_id` | uuid | FK production_line |  | Set when the code is a line |
| `shift_definition_id` | uuid | FK shift_definition |  | Set when the code is a shift |
| `overtime_category_id` | uuid | FK overtime_category |  | Set when the code is an overtime type |
| `pay_element_id` | uuid | FK pay_element |  | Set when the code is a pay element |
| `confirmed_by` | uuid | FK app_user |  | User who confirmed it |

### `ingest.ingestion_run`

One attempt to load one version with one mapping.

| Column | Type | Key | Req. | Meaning |
| --- | --- | --- | --- | --- |
| `ingestion_run_id` | uuid | PK | Yes | Primary key |
| `tenant_id` | uuid |  | Yes | The customer that owns the row |
| `dataset_version_id` | uuid | FK dataset_version | Yes | Version loaded |
| `mapping_version_id` | uuid | FK mapping_version | Yes | Mapping used |
| `status` | text |  | Yes | Current state |
| `rows_read` | integer |  |  | Rows in the file |
| `rows_loaded` | integer |  |  | Rows loaded |
| `rows_held` | integer |  |  | Rows held back |
| `started_at` | timestamptz |  | Yes | Start |
| `finished_at` | timestamptz |  |  | End |

### `ingest.raw_row`

One staged source row, without do_not_import columns.

| Column | Type | Key | Req. | Meaning |
| --- | --- | --- | --- | --- |
| `tenant_id` | uuid | PK | Yes | The customer that owns the row |
| `dataset_version_id` | uuid | PK, FK dataset_version | Yes | Dataset version it belongs to |
| `source_row_number` | integer | PK | Yes | Row position in the source file |
| `row_data` | jsonb |  | Yes | Source values as text |

### `ingest.row_issue`

One problem found in one load.

| Column | Type | Key | Req. | Meaning |
| --- | --- | --- | --- | --- |
| `row_issue_id` | uuid | PK | Yes | Primary key |
| `tenant_id` | uuid |  | Yes | The customer that owns the row |
| `ingestion_run_id` | uuid | FK ingestion_run | Yes | Load that wrote the row |
| `source_row_number` | integer |  |  | Row concerned; empty for a whole-file issue |
| `severity` | text |  | Yes | error holds the row; warning loads it |
| `issue_code` | text |  | Yes | E.g. unknown_employee |
| `source_name` | text |  |  | Column concerned |
| `resolution` | text |  |  | What was decided |
| `resolved_by` | uuid | FK app_user |  | User who resolved it |
| `resolved_at` | timestamptz |  |  | When |

## Platform tables (`platform`)

### `platform.tenant`

One customer organisation.

| Column | Type | Key | Req. | Meaning |
| --- | --- | --- | --- | --- |
| `tenant_id` | uuid | PK | Yes | Primary key |
| `name` | text |  | Yes | Display name |
| `status` | text |  | Yes | Current state |
| `llm_suggestions_enabled` | boolean |  | Yes | Off until the customer agrees to LLM use |
| `created_at` | timestamptz |  | Yes | When created |

### `platform.app_user`

One person who signs in.

| Column | Type | Key | Req. | Meaning |
| --- | --- | --- | --- | --- |
| `app_user_id` | uuid | PK | Yes | Primary key |
| `email` | text |  | Yes | Personal data |
| `created_at` | timestamptz |  | Yes | When created |

### `platform.membership`

One user's role at one customer.

| Column | Type | Key | Req. | Meaning |
| --- | --- | --- | --- | --- |
| `tenant_id` | uuid | PK, FK tenant | Yes | The customer that owns the row |
| `app_user_id` | uuid | PK, FK app_user | Yes | User |
| `role` | text | PK | Yes | admin, mapping_approver, hr_payroll or analyst |

### `platform.audit_log`

One sensitive action.

| Column | Type | Key | Req. | Meaning |
| --- | --- | --- | --- | --- |
| `audit_log_id` | uuid | PK | Yes | Primary key |
| `tenant_id` | uuid | FK tenant | Yes | The customer that owns the row |
| `app_user_id` | uuid | FK app_user |  | Who; empty for the worker |
| `action` | text |  | Yes | E.g. mapping.approve |
| `object_type` | text |  | Yes | Kind of thing affected |
| `object_id` | uuid |  |  | Which one |
| `occurred_at` | timestamptz |  | Yes | When |

### `platform.job`

One piece of background work. Holds IDs only, never source data.

| Column | Type | Key | Req. | Meaning |
| --- | --- | --- | --- | --- |
| `job_id` | uuid | PK | Yes | Primary key |
| `tenant_id` | uuid | FK tenant | Yes | The customer that owns the row |
| `job_type` | text |  | Yes | E.g. profile, load |
| `object_id` | uuid |  | Yes | Version or run to process |
| `status` | text |  | Yes | Current state |
| `attempts` | integer |  | Yes | Tries so far |
| `run_after` | timestamptz |  | Yes | Not before this time |
| `locked_at` | timestamptz |  |  | When a worker took it |
| `last_error` | text |  |  | Technical message without row values |
