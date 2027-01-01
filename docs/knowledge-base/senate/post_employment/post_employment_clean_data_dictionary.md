# Senate post-employment notifications: clean tables data dictionary (`duckdata.data.senate.post_employment.*`)

Derivation, joins and checks: [clean_tables.md](clean_tables.md). Types from [V83](../../../../incubator/V83__data_senate_post_employment.sql). Counts are of the reports read on 2027-01-01.

## Tables

| Table | Grain and key | Rows | Raw that feeds it (`duckdata.raw.senate.post_employment`) |
|---|---|---:|---|
| [`duckdata.data.senate.post_employment.notifications`](#duckdatadatasenatepost_employmentnotifications) | One row per person, office and day of leaving: `notification_id` | 4,282 | `separations`, `reports` |
| [`duckdata.data.senate.post_employment.report_entries`](#duckdatadatasenatepost_employmentreport_entries) | One row per line of a report: (`filename`, `row_no`); also (`filename`, `notification_id`) | 5,072 | `separations`, `reports` |
| [`duckdata.data.senate.post_employment.reports`](#duckdatadatasenatepost_employmentreports) | One row per link to a report: `filename` | 37 | `reports` |
| [`duckdata.data.senate.post_employment.web_pages`](#duckdatadatasenatepost_employmentweb_pages) | One row per page: `page_url` | 23 | `pages` |

| All tables | |
|---|---|
| Rebuilt | Together, from the reports the last run found served, replaced whole. |
| Presence | "Always" is a not-null constraint. |
| Row order | Not guaranteed: use `order by`. |
| Lineage columns | `dd_effective_date`, `dd_as_at_date`, `dd_sourced_at` end every table, as in raw: [ARCHITECTURE.md](../../../dev/ARCHITECTURE.md#lineage). |

## `duckdata.data.senate.post_employment.notifications`

The shape of [`duckdata.data.house.post_employment.notifications`](../../house/post_employment/post_employment_clean_data_dictionary.md).

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `notification_id` | varchar | Always. | 16 hexadecimal digits made of the chamber, last and first name, office and `termination_date`, whatever the capitals and spaces. The same in every report that lists the person. |
| `chamber` | varchar | Always. | `senate`. |
| `person_name` | varchar | Always. | First, middle and last name and suffix, in the source's capitals. |
| `name_as_published` | varchar | Always. | `Last, First Middle`, as the report's page prints it, without the `*`. |
| `first_name` | varchar | Always today. | `first`; some are two names, as `Rey Anthony`. Null if the Senate sends a blank. |
| `middle_name` | varchar | 3,704. | `middle`, mostly an initial. Null where blank or not sent. |
| `last_name` | varchar | Always. | `last`, without the suffix. |
| `name_suffix` | varchar | 2. | `Jr.`, `III`. Few are published. |
| `nickname` | varchar | Never. | The House's only. |
| `first_name_key` | varchar | Always today. | First word of `first_name`, lower-case letters alone. For joins. |
| `last_name_key` | varchar | Always. | `last_name`, lower-case letters alone. Joins `house.members.name_keys.last_name_keys`, which has Senators too. |
| `person_kind` | varchar | Always. | `member` 121: a Senator; `vice president` 2; `officer or employee` 4,159. Read from the period, not stated: [rules](clean_tables.md#who-is-a-senator). |
| `member_known_by` | varchar | 123: every `member` and `vice president`. | `two years` 122, `own office` 1. |
| `bioguide_id` | varchar | 120. | [Bioguide ID](../../house/members/bioguide_ids.md) of the person, where they were a Senator: [how it is found](clean_tables.md#joining). Null for staff, and where nobody or more than one fits. |
| `office_name` | varchar | Always. | The office left, with single spaces. Cut at 30 characters. 444 spellings. |
| `office_kind` | varchar | Always. | `member` 2,277, `committee` 1,765, `leadership` 202, `vice president` 26, `administration` 10, `other` 2. `unclassified` for one the build does not know: none. |
| `committee_code` | varchar | 1,647. Null for other offices and ended committees. | Code of the committee today: `SSAP00`. Joins `senate.members.committees`. |
| `committee_name` | varchar | 1,765: every committee. | Its name today; of a subcommittee, that of its committee. `Displaced committee` as the source has it. |
| `leadership_office` | varchar | 202: every office of the leadership. | One name for all its spellings, with the consultants: `Majority Leader`, `President Pro Tempore`. 12 values. |
| `office_party` | varchar | 937. | `D` 389, `R` 460, `N` 88. `N` is as published, its meaning unverified: since 2019 the only form of Environment and Public Works and of Intelligence, so [no sign of non-partisan staff](names_and_offices.md#parentheses). |
| `office_member_last_name` | varchar | 2,294. | The Senator or Vice President whose office it is, or whose staff of a committee. |
| `office_member_first_name` | varchar | 63. | An initial, where the office has one: `SENATOR UDALL (T)`. |
| `office_member_last_name_key` | varchar | 2,294. | `office_member_last_name`, lower-case letters alone. |
| `office_member_first_name_key` | varchar | 63. | That initial in lower case. |
| `office_member_bioguide_id` | varchar | 2,268. | Bioguide ID of the Senator of `office_member_last_name`, found likewise. |
| `office_state` | varchar | 161. | State in the name of the office: `SENATOR SMITH (OR)`. |
| `office_district` | smallint | Never. | The House's only. |
| `termination_date` | date | Always. | `begin_date`: first day of the restriction, for staff the day after their last ([dates](clean_tables.md#dates)). The House's is [the last day](../../house/post_employment/who_is_listed.md#comparing-with-the-senate). |
| `termination_year` | smallint | Always. | Its year. |
| `restriction_start_date` | date | Always. | `begin_date`, as `termination_date` here. The same thing in both chambers. |
| `restriction_end_date` | date | 4,281. Null where the source gives `02/29/2009`. | `end_date`: last day of the restriction. |
| `eligibility_date` | date | 4,281. Null on the same one. | The day after: first day free. |
| `restriction_days` | integer | 4,281. Null on the same one. | Days from `termination_date` to `eligibility_date`: 365 or 366, for Senators 730 or 731. |
| `is_in_force` | boolean | 4,281. Null on the same one. | Whether the restriction ran on the day the last run read the reports. True on 294. |
| `repeats_notification_id` | varchar | Never. | The House's only: repeats are one row here. |
| `termination_date_as_published` | varchar | Always. | `begin_date`, `MM/DD/YYYY`. |
| `end_date_as_published` | varchar | Always. | `end_date`, `MM/DD/YYYY`. |
| `source_filename` | varchar | Always. | Report the row is from: the last changed of those that list it. Joins `reports`. |
| `source_row_no` | bigint | Always. | Its line there. Joins `report_entries.row_no`. |
| `dd_effective_date` | date | Always. | `termination_date`. |
| `dd_as_at_date` | timestamptz | Always. | When the Senate last changed that report. |
| `dd_sourced_at` | timestamptz | Always. | Start of the scrape that landed it. |

## `duckdata.data.senate.post_employment.report_entries`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `notification_id` | varchar | Always. | Joins `notifications`. |
| `filename` | varchar | Always. | Joins `reports`. |
| `row_no` | bigint | Always. | Place in the report, from 1. |
| `report_year` | smallint | Always. | Year in the file's name. |
| `report_kind` | varchar | Always. | `archive` 3,996, `running` 1,076. |
| `is_source` | boolean | Always. | Whether `notifications` has its row from this line. True on one line of each. |
| `is_corrected` | boolean | Always. | Whether the line has other dates than the notification, as a later report changed them. True on 1 ([corrections](clean_tables.md#corrections)). |
| `first_name` | varchar | Always. | `first`, without outer spaces. |
| `middle_name` | varchar | 4,395. | `middle`. Null where blank or not sent. |
| `last_name` | varchar | Always. | `last`, with any suffix. |
| `office_name` | varchar | Always. | With single spaces. |
| `begin_date` | date | Always. | First day of the restriction. |
| `end_date` | date | 5,071. Null for `02/29/2009`. | Last day of the restriction. |
| `begin_date_as_published` | varchar | Always. | `MM/DD/YYYY`. |
| `end_date_as_published` | varchar | Always. | `MM/DD/YYYY`. |
| `mark` | varchar | 2: Biden and Pence. | `*`, printed after the name on the page; not in the XML. |
| `mark_note` | varchar | 2. | What the page says it means: `Notification was not required by statute.` |
| `dd_effective_date` | date | Always. | `begin_date`. |
| `dd_as_at_date` | timestamptz | Always. | When the Senate last changed the report. |
| `dd_sourced_at` | timestamptz | Always. | Start of the scrape that landed the report. |

## `duckdata.data.senate.post_employment.reports`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `filename` | varchar | Always. | `2023/report2023.xml`, an archive, or `report2023.xml`, a running report. |
| `report_year` | smallint | Always. | 2008 to 2026. The report of 2008 begins with November 2007. |
| `report_kind` | varchar | Always. | `running` 19: kept through the year, then left as it was. `archive` 18: made after it. |
| `label` | varchar | Always. | Words of the link: `2008 Separation Archive`. |
| `link_no` | bigint | Always. | Order in which the run met the links, from 1. |
| `linked_from_url` | varchar | Always. | Page that has the link. Joins `web_pages.page_url`. |
| `is_served` | boolean | Always. | False on 15: the running reports of 2008 to 2022, whose links are dead. |
| `people` | bigint | 22: those served. | Lines in the report, all in `report_entries`. |
| `note` | varchar | 2: the archives of 2017 and 2021. | Footnote of the page, with its `*`. |
| `xml_url` | varchar | Always. | Address of the XML. |
| `xml_modified_at` | timestamptz | 22. | Its `Last-Modified`. |
| `xml_bytes` | bigint | 22. | Its size. |
| `xml_sha256` | varchar | 22. | Its SHA-256. |
| `page_url` | varchar | Always. | Address of the page with the same people. Joins `web_pages`. |
| `dd_effective_date` | date | Always. | Day of `dd_as_at_date`. |
| `dd_as_at_date` | timestamptz | Always. | When the front page was served. |
| `dd_sourced_at` | timestamptz | Always. | Start of the scrape. |

## `duckdata.data.senate.post_employment.web_pages`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `page_url` | varchar | Always. | Address of the page. |
| `page_kind` | varchar | Always. | `front page` 1, `report` 22. |
| `title` | varchar | Always. | The page's title. |
| `page_text` | varchar | Always. | The text it shows, the site's menus included: a line to a block or table row, cells parted by a vertical bar. |
| `bytes` | bigint | Always. | Size of the HTML as served. |
| `sha256` | varchar | Always. | SHA-256 of it. Another on each download, as the site puts a token in the page. |
| `dd_effective_date` | date | Always. | Day of `dd_as_at_date`. |
| `dd_as_at_date` | timestamptz | Always. | When the page was served. |
| `dd_sourced_at` | timestamptz | Always. | Start of the scrape that landed it. |
