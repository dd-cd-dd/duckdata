# House post-employment notifications: raw tables data dictionary (`duckdata.raw.house.post_employment.*`)

Types from [V80](../../../../incubator/V80__raw_house_post_employment.sql). How the tables are fetched and landed: [sourcing file](../../../sourcing/house/PEN_post_employment_notifications.md#raw-tables). Counts are of the landing of 2027-01-01. Raw keeps every landing: read the [current one](../../../dev/ARCHITECTURE.md#landings).

## Tables

| Table | One row per | Key | Rows |
|---|---|---|---:|
| `duckdata.raw.house.post_employment.notifications_txt` | Person and office left, from `PostEmployment.txt` | `row_no`; also `employee_name`, `office_name`, `termination_date` | 5,291 |
| `duckdata.raw.house.post_employment.notifications_xml` | The same rows in the same order, from `PostEmployment.xml` | `row_no` | 5,291 |

## Columns of both tables

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `row_no` | bigint | Always. | The row's place in the file, from 1. The same in both tables. No identifier: it can shift when the list changes. |
| `employee_name` | varchar | Always. | `LAST,FIRST, M`, as typed; in the XML `LAST, FIRST, M`. `The Honorable` before the first name of Members from 2017 on ([forms](names_and_offices.md#names)). Row 1979 is `test,test`. |
| `office_name` | varchar | Always. | The office left: a Member as `LAST, FIRST M`, a committee, a support office, or a vacant district. Mostly cut at 30 characters; double spaces on 141 rows ([offices](names_and_offices.md#offices)). |
| `termination_date` | varchar | Always. | `MM/DD/YYYY`; one is `1/14/2008`. Last day on the payroll, or of the term ([dates](who_is_listed.md#dates)). From 2007-11-26 to 2026-12-03. |
| `lobbying_eligibility_date` | varchar | Always. | `MM/DD/YYYY`. The same day a year later, on every row. |
| `dd_effective_date` | date | Always. | `termination_date` as a date. |
| `dd_as_at_date` | timestamptz | Always. | `Last-Modified` of the ZIP, one value per landing: 2026-12-31 15:11:41 UTC. |
| `dd_sourced_at` | timestamptz | Always. | Start of the run, one value per landing. The latest is current. |
