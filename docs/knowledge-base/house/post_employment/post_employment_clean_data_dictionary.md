# House post-employment notifications: clean table data dictionary (`duckdata.data.house.post_employment.*`)

Derivation, joins and checks: [clean_tables.md](clean_tables.md). Types from [V82](../../../../incubator/V82__data_house_post_employment.sql). Counts are of the list read on 2027-01-01.

## Tables

| Table | Grain and key | Rows | Raw that feeds it (`duckdata.raw.house.post_employment`) |
|---|---|---:|---|
| `duckdata.data.house.post_employment.notifications` | One row per person and office left: `notification_id` | 5,291 | `notifications_txt`; `notifications_xml` is compared with it |

| The table | |
|---|---|
| Rebuilt | From the last landing, replaced whole. |
| Presence | "Always" is a not-null constraint. |
| Row order | Not guaranteed: use `order by`. |
| Shape | That of [`duckdata.data.senate.post_employment.notifications`](../../senate/post_employment/post_employment_clean_data_dictionary.md). |

## `duckdata.data.house.post_employment.notifications`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `notification_id` | varchar | Always. | 16 hexadecimal digits made of the chamber, name, office and `termination_date`. Stays as long as the Clerk changes none of them. |
| `chamber` | varchar | Always. | `house`. |
| `person_name` | varchar | Always. | First, middle and last name and suffix, in the source's capitals: `John C. Carney Jr.`. |
| `name_as_published` | varchar | Always. | `employee_name`: `LAST,FIRST, M` or `Last,The Honorable First M.`. |
| `first_name` | varchar | Always today. | Given names, without `The Honorable`, a nickname, or initials after the first. Null where no comma tells them from the last name: `last_name` then has the whole. |
| `middle_name` | varchar | 3,992. | Initials after the first name, mostly one. Null where none is given. |
| `last_name` | varchar | Always. | Without the suffix. |
| `name_suffix` | varchar | 22. | `Jr.`, `JR.`, `Sr.`, `II`, `III`, `IV`, as published. |
| `nickname` | varchar | 5. | The name in quotation marks: `Bud`. |
| `first_name_key` | varchar | Always today. | First word of `first_name`, lower-case letters alone. For joins. |
| `last_name_key` | varchar | Always. | `last_name`, lower-case letters alone. Joins `house.members.name_keys.last_name_keys`. |
| `person_kind` | varchar | Always. | `member` 681, `officer or employee` 4,609, `test` 1. Read from the name and office, not stated: [rules](clean_tables.md#who-is-a-member). |
| `member_known_by` | varchar | 681: every `member`. | `title` 385, `own office` 296. |
| `bioguide_id` | varchar | 672. | [Bioguide ID](../members/bioguide_ids.md) of the person, where they were a Member: [how it is found](clean_tables.md#joining). Null for staff, and where nobody or more than one fits. |
| `office_name` | varchar | Always. | The office left, with single spaces. Mostly cut at 30 characters. 1,339 spellings. |
| `office_kind` | varchar | Always. | `member` 2,937, `committee` 1,848, `administration` 270, `leadership` 221, `member organization` 14, `test` 1. `unclassified` for one the build does not know: none. |
| `committee_code` | varchar | 1,792. Null for other offices, ended committees and task forces. | Code of the committee today: `AP00`. Joins `house.members.committees`. |
| `committee_name` | varchar | 1,848: every committee. | Its name today, or its last one. `Task force` where the source says no more. |
| `leadership_office` | varchar | 221: every office of the leadership. | One name for all its spellings: `Speaker`, `Majority Leader`, `Republican Conference`. 13 values; `Former Speaker` and `Training and program development` among them. |
| `office_party` | varchar | 34. | `D` or `R`, where the name of a leadership office says it. |
| `office_member_last_name` | varchar | 2,797. Null for other offices, but for one of leadership, and for vacant districts. | The Member whose office it is, without a suffix. |
| `office_member_first_name` | varchar | 2,792. Null on 5 offices named by the last name alone. | Given names and initials: `STEPHEN F.`. |
| `office_member_last_name_key` | varchar | 2,797. | `office_member_last_name`, lower-case letters alone. |
| `office_member_first_name_key` | varchar | 2,792. Null where `office_member_first_name` is. | Its first word that is no initial, lower-case letters alone, nicknames apart: `michael` of `K. MICHAEL`. All the initials where there is nothing else: `gk`. |
| `office_member_bioguide_id` | varchar | 2,784. | Bioguide ID of the Member of `office_member_last_name`, found likewise. |
| `office_state` | varchar | 140: offices named by their district, but for one. | Postal code, `PR` included. |
| `office_district` | smallint | 141. | Number of the district, 0 at large. |
| `termination_date` | date | Always. | Last day on the payroll, or of the term ([dates](who_is_listed.md#dates)). The Senate's is [the day after](who_is_listed.md#comparing-with-the-senate). |
| `termination_year` | smallint | Always. | Its year. |
| `restriction_start_date` | date | Always. | First day of the restriction: the day after `termination_date`. Made here, as the Senate publishes this day. The same thing in both chambers. |
| `restriction_end_date` | date | Always; the Senate's may be null. | Last day of the restriction: the day before `eligibility_date`. Made here, as the Senate publishes this day. |
| `eligibility_date` | date | Always; the Senate's may be null. | `lobbying_eligibility_date`: first day free. |
| `restriction_days` | integer | Always; the Senate's may be null. | Days from `termination_date` to `eligibility_date`: 365 on 4,648, 366 on 643. |
| `is_in_force` | boolean | Always; the Senate's may be null. | Whether the restriction ran on the day of `dd_sourced_at`. True on 257. |
| `repeats_notification_id` | varchar | 2. | On the earlier of two rows for one Member, office and day: the later row's `notification_id`. Filter `is null` to count departures. |
| `termination_date_as_published` | varchar | Always. | `MM/DD/YYYY`; one is `1/14/2008`. |
| `end_date_as_published` | varchar | Always. | `lobbying_eligibility_date`, `MM/DD/YYYY`. |
| `source_filename` | varchar | Always. | `PostEmployment.txt`. |
| `source_row_no` | bigint | Always. | `row_no` of `notifications_txt`. Shifts when the list does. |
| `dd_effective_date` | date | Always. | `termination_date`, as in raw. |
| `dd_as_at_date` | timestamptz | Always. | When the Clerk last wrote the file: 2026-12-31 15:11:41 UTC. |
| `dd_sourced_at` | timestamptz | Always. | Start of the scrape that landed the list. |
