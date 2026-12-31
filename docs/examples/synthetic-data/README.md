# Synthetic data

These files imitate one FMCG customer with two plants and a distribution centre. Every person, number and amount is invented. The company, rates and overtime multipliers are fictional and are not a recommended policy.

The main files cover 4 to 17 May 2026, a single 14-day pay period.

| File | Dataset type | Rows | One row is |
| --- | --- | --- | --- |
| [`employees.csv`](employees.csv) | Employee records | 26 | One employee's role from a date |
| [`employee_crosswalk.csv`](employee_crosswalk.csv) | Employee identifiers | 24 | One employee's number in three systems |
| [`departments.csv`](departments.csv) | Organisational structure | 8 | One department at one site |
| [`facilities.csv`](facilities.csv) | Facility information | 3 | One site |
| [`shift_schedule.csv`](shift_schedule.csv) | Shift schedules | 240 | One planned shift |
| [`attendance.csv`](attendance.csv) | Attendance records | 243 | One clock-in and clock-out |
| [`overtime_records.csv`](overtime_records.csv) | Overtime records | 67 | One overtime claim |
| [`payroll.csv`](payroll.csv) | Payroll records | 59 | One pay element for one employee |
| [`production.csv`](production.csv) | Production records | 102 | One line's output on one shift |
| [`overtime_records_v2_layout_change.csv`](overtime_records_v2_layout_change.csv) | Overtime records, next version | 21 | One overtime claim, 18 to 24 May |

The last file has no matching attendance or payroll. It exists to test a changed layout.

## Problems planted on purpose

| Situation | Where | Expected handling |
| --- | --- | --- |
| Three systems, three numbers for each person | HR, clock and payroll files | Linked through the crosswalk |
| Leading zeros | `00401` and all staff numbers | Kept, because identifiers are text |
| Reissued staff number | `00412` left on 30 Nov 2025; a new person started on 2 Feb 2026 | Two employees, separated by date |
| Department transfer | `00406` moved from Production to Packaging on 1 Mar 2026 | Two dated assignments |
| Loan to another department | `00417`, 7 May: home is Packaging, overtime was in Production | Both departments kept |
| Exact duplicate row | `00403`, 7 May, in overtime | Second row held |
| Unknown staff number | `00999`, 13 May, in overtime | Row held as `unknown_employee` |
| Missing clock-out | `BDG-88130`, 6 May | Loaded with a warning; no time guessed |
| Extra time with no overtime record | `BDG-88142` (`00415`), night shift of 5 May, 9 h 34 min clocked | Shown as unrecorded extra time |
| Overtime recorded but not paid | `00408`, 7 May, 1 hour | Shown in the payroll comparison |
| Unclear pay element | `2050 EXTRA DUTY`, paid to `P3363` | A user confirms whether it is overtime |
| Payroll reversal | `2990 OT ADJUSTMENT`, paid to `P3405`, -1 hour | Loaded as a negative line |
| Pending claim already in payroll | `00421`, 7 May | Loaded with its status, for review |
| Same line code at two sites | `L1` at `LAG1` and `IBD1` | Code scoped by site |
| Different date formats | `DD/MM/YYYY` in attendance, `YYYY-MM-DD` elsewhere | Format confirmed in the mapping |
| Night shifts crossing midnight | Shift `N`, 22:00 to 06:00 | Work date is the start date |
| Hours become minutes | `ot_mins` in the version 2 file | New mapping draft |

## Expected results

A correct load of the overtime and payroll files gives these totals. The [backend tests](../../../backend/tests/test_sample_load.py) check them.

| Measure | Rows | Hours | Amount (NGN) |
| --- | --- | --- | --- |
| Overtime rows in the file | 67 | 156.0 | 455,000.00 |
| Held: one duplicate, one unknown employee | 2 | 4.0 | 9,000.00 |
| Overtime loaded | 65 | 152.0 | 446,000.00 |
| Payroll elements `2010` and `2020` | 33 | 151.0 | 443,750.00 |
| Unpaid difference, employee `00408` | | 1.0 | 2,250.00 |

Payroll element `2050` adds 3 hours and 10,800.00 if a user confirms it as overtime. Element `2990` takes off 1 hour and 2,850.00.

The production, attendance and overtime files share busy days on 7, 8, 14 and 15 May. That pattern was built in, so it says nothing about real plants.
