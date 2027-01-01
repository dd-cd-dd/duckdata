# Senate post-employment reports: raw tables data dictionary (`duckdata.raw.senate.post_employment.*`)

Types from [V81](../../../../incubator/V81__raw_senate_post_employment.sql). How the tables are fetched and landed: [sourcing file](../../../sourcing/senate/PEN_post_employment_reports.md#raw-tables). Counts are of the run of 2027-01-01. Raw keeps every landing: read the [current ones](../../../dev/ARCHITECTURE.md#landings).

## Tables

| Table | One row per | Key | Landed | Rows |
|---|---|---|---|---:|
| [`duckdata.raw.senate.post_employment.separations`](#duckdatarawsenatepost_employmentseparations) | Person, office and report | `filename`, `row_no` | By `filename` | 5,072 |
| [`duckdata.raw.senate.post_employment.reports`](#duckdatarawsenatepost_employmentreports) | Link to a report, dead ones too | `filename`; also `row_no` | Whole | 37 |
| [`duckdata.raw.senate.post_employment.pages`](#duckdatarawsenatepost_employmentpages) | HTML page | `filename` | By `filename` | 23 |

## `duckdata.raw.senate.post_employment.separations`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `filename` | varchar | Always. | The report: `report2025.xml` is a running report, `2025/report2025.xml` an archive. [They overlap](reports_and_coverage.md#reports-overlap). 22 values. |
| `row_no` | bigint | Always. | The row's place in the file, from 1. |
| `first` | varchar | Always. | First name. All capitals to 2013. |
| `middle` | varchar | Null on 575 rows: the XML has no such element. A blank on 102, up to the archive of 2013. | Middle initial, seldom a name. |
| `last` | varchar | Always. | Last name, with a suffix where there is one. |
| `office_name` | varchar | Always. | The office left, 30 characters at most; 396 rows end in a space ([offices](names_and_offices.md#offices)). |
| `begin_date` | varchar | Always. | `MM/DD/YYYY`. First day barred: for staff the day after the last day of work ([dates](reports_and_coverage.md#dates)). From 2007-11-20 to 2026-12-15. |
| `end_date` | varchar | Always. | `MM/DD/YYYY`. Last day barred, one year or two after. One is `02/29/2009`, which is no day. |
| `mark` | varchar | Always; empty on 5,070 rows. | `*` on Biden (2017) and Pence (2021): `reports.note` explains it. Read from the page, as the XML lacks it. |
| `dd_effective_date` | date | Always. | `begin_date` as a date. |
| `dd_as_at_date` | timestamptz | Always. | `Last-Modified` of the XML. |
| `dd_sourced_at` | timestamptz | Always. | Start of the run that landed the file. The latest for a `filename` is current. |

## `duckdata.raw.senate.post_employment.reports`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `row_no` | bigint | Always. | The order in which links are met, from 1: 19 on the front page, then 18 on the report of 2026. |
| `filename` | varchar | Always. | Path of the XML below `/legislative/termination_disclosure/`. Joins `separations.filename`. |
| `label` | varchar | Always. | The link's text: `2026 Report`, `2025 Separation Archive`. A running report and its archive share one. |
| `linked_from` | varchar | Always. | Path of the page with the link. |
| `served` | boolean | Always. | True 22, false 15: the links of the running reports of 2008 to 2022 lead to the not-found page. |
| `last_modified` | timestamptz | Null on the 15 not served. | `Last-Modified` of the XML. 2026-09-02 on all archives. |
| `bytes` | bigint | Null on the 15 not served. | Size of the XML. |
| `sha256` | varchar | Null on the 15 not served. | SHA-256 of the XML. |
| `people` | bigint | Null on the 15 not served. | People in the report, 26 to 560. 0 would be an empty one. |
| `note` | varchar | Always; empty on all but 2. | The page's footnote: `*Notification was not required by statute.` in the archives of 2017 and 2021. |
| `dd_effective_date` | date | Always. | The day of `dd_as_at_date`. |
| `dd_as_at_date` | timestamptz | Always. | `Date` of the front page's response. |
| `dd_sourced_at` | timestamptz | Always. | Start of the run, one value per landing. The latest is current. |

## `duckdata.raw.senate.post_employment.pages`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `filename` | varchar | Always. | `post-employment.htm`, the front page, or a report's with `.htm` for `.xml`. |
| `url` | varchar | Always. | Full address of the page. |
| `bytes` | bigint | Always. | Size as served. |
| `sha256` | varchar | Always. | SHA-256 as served. Another on each download, by a token of the gateway's. |
| `content` | varchar | Always. | The HTML. Besides the rows it has the Senate's words on what the list is. |
| `dd_effective_date` | date | Always. | The day of `dd_as_at_date`. |
| `dd_as_at_date` | timestamptz | Always. | `Date` of the page's response. |
| `dd_sourced_at` | timestamptz | Always. | Start of the run. The latest for a `filename` is current. |
