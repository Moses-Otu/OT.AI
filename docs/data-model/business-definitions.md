# Business definitions

These are the meanings the platform uses. Where a customer uses a word differently, the mapping translates it.

No definition here states a customer's overtime policy. Thresholds, rates, eligibility and approval rules belong to the customer.

## Overtime

| Term | Definition |
| --- | --- |
| Overtime | Time that the customer's own system records as overtime. The platform does not decide what qualifies. |
| Requested hours | Overtime hours asked for before or after the work |
| Approved hours | Overtime hours authorised by the customer |
| Worked hours | Overtime hours recorded as worked |
| Paid hours | Hours on payroll lines whose pay element is confirmed as overtime |
| Overtime category | The customer's own label, such as weekday or rest day |
| Reported cost | The overtime cost stated by the operational system |
| Paid overtime cost | The sum of payroll amounts whose pay element is confirmed as overtime, including reversals |
| Unrecorded extra time | Clocked time beyond the planned shift with no overtime record. It is a prompt to check, not proof of overtime. |

"Overtime hours" on its own is ambiguous. Every report must say which of the four kinds it shows.

"Overtime cost" means paid overtime cost by default. Reported cost is shown beside it for comparison. This default awaits confirmation: see [open questions](../decisions/architecture-decisions.md#open-questions).

## People and organisation

| Term | Definition |
| --- | --- |
| Employee | One person who works for one customer, of any contract type. The same person at two customers is two employees. |
| Staff number | An identifier issued by a customer's system. It can change or be reissued. |
| Home department | The department in the employee's primary assignment on a given date |
| Working department | The department recorded on the shift or overtime itself |
| Department | An organisational unit, which may span several sites |
| Facility | A physical site, such as a plant, warehouse or depot |
| Production line | A line at one facility that makes products |

## Time and pay

| Term | Definition |
| --- | --- |
| Work date | The local date on which the shift starts |
| Shift definition | A named pattern, such as Night 22:00 to 06:00 |
| Scheduled shift | One employee's planned shift on one date |
| Attendance record | One unbroken period between clocking in and out |
| Pay period | The dates a payroll run covers |
| Pay element | A payroll code, such as basic pay or weekday overtime |
| Reversal | A negative payroll line that corrects an earlier one |

## Data

| Term | Definition |
| --- | --- |
| Dataset | A named, recurring supply of data |
| Dataset version | One delivery of a dataset. It never changes after it arrives. |
| Layout | The set of column names and types in a file |
| Mapping | The approved record of what each source column means |
| Held row | A row not loaded because of an error. It is counted and shown to the user. |
| Grain | What exactly one row stands for |
| Tenant | One customer organisation |
