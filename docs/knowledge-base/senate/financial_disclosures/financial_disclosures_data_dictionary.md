# Senate financial disclosures: raw tables data dictionary (`duckdata.raw.senate.financial_disclosures.*`)

Types from [V46](../../../../incubator/V46__raw_senate_financial_disclosures.sql). How each table is fetched and landed: [sourcing file](../../../sourcing/senate/EFD_financial_disclosure_reports.md#raw-tables). Counts are of the run of 2026-12-31 22:33 UTC, those of `report_pages` of the 3,910 pages held on 2027-01-01 at 02:48 UTC, with 1,645 reports still to be asked for. `searches` and `reports` keep every reading of the list: read the rows of the last `dd_sourced_at` ([landings](../../../dev/ARCHITECTURE.md#landings)). Text is as served.

## Tables

| Table | One row per | Key | Rows |
|---|---|---|---:|
| [`duckdata.raw.senate.financial_disclosures.searches`](#duckdatarawsenatefinancial_disclosuressearches) | Search a run made | `facet`, `code` | 59 |
| [`duckdata.raw.senate.financial_disclosures.reports`](#duckdatarawsenatefinancial_disclosuresreports) | Report listed | `report_id` | 5,745 |
| [`duckdata.raw.senate.financial_disclosures.report_pages`](#duckdatarawsenatefinancial_disclosuresreport_pages) | Report whose page opened | `report_id` | 3,910 |
| [`duckdata.raw.senate.financial_disclosures.reports_not_opened`](#duckdatarawsenatefinancial_disclosuresreports_not_opened) | Report listed whose page did not open | `report_id` | 190 |
| [`duckdata.raw.senate.financial_disclosures.documents`](#duckdatarawsenatefinancial_disclosuresdocuments) | Part of a file a page shows | `document_id`, `part_no` | 7,432 files shown; 215 had landed by 2027-01-01 at 02:48 UTC |

## Lineage columns (last three of every table; model: [ARCHITECTURE.md](../../../dev/ARCHITECTURE.md#lineage))

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `dd_effective_date` | date | Always. | The report's `date_filed`, for its page and files too. `searches`: the UTC day of the answer. |
| `dd_as_at_date` | timestamptz | Always. | `documents`: the file's `Last-Modified`, from 2012-09-10 on. Every other table: when the site answered. |
| `dd_sourced_at` | timestamptz | Always. | Start of the run, one value in all tables it wrote. |

## `duckdata.raw.senate.financial_disclosures.searches`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `facet` | varchar | Always. | The filter: `all` (1 row, none), `filer_type` (3), `report_type` (5), `state` (50; no territory and no District of Columbia). |
| `code` | varchar | Always. | The filter's value as the site sends it: see the codes below. Empty for `all`. |
| `label` | varchar | Always. | Its text in the search form. Empty for `all`. |
| `records_total` | bigint | Always. | Reports the site says the search finds. 5,745 for `all`; filer types and report types each add up to it, states to 5,517. |

| `facet` | `code` | `label` | `records_total` |
|---|---|---|---:|
| `filer_type` | `1` | Senator | 3,924 |
| `filer_type` | `4` | Candidate | 521 |
| `filer_type` | `5` | Former Senator | 1,300 |
| `report_type` | `7` | Annual: also new filer, candidate and termination reports | 2,476 |
| `report_type` | `10` | Due Date Extension | 793 |
| `report_type` | `11` | Periodic Transactions | 2,448 |
| `report_type` | `14` | Blind Trusts | 23 |
| `report_type` | `15` | Other Documents | 5 |
| `state` | `AK` to `WY` | Alabama to Wyoming | 5,517 |

## `duckdata.raw.senate.financial_disclosures.reports`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `report_id` | varchar | Always. | UUID of the report, the site's own. Upper case on 619 paper reports; keep the case. |
| `path` | varchar | Always. | Address on `efdsearch.senate.gov`. The word after `/search/view/` is the kind of page: `annual` 2,035, `ptr` 1,843, `paper` 1,115, `extension-notice/regular` 747, `extension-notice/generic` 5. |
| `title` | varchar | Always. | Kind, period and version: `Annual Report for CY 2024 (Amendment 1)`. In a PTR the date is the day of filing in UTC; in a termination or new filer report the day of leaving or starting. Candidate reports have no year, and two spaces before a bracket. Paper amendments have no number. |
| `first_name` | varchar | Always. | As typed, often with a trailing or double space. |
| `last_name` | varchar | Always. | As typed: upper case on paper, suffixes inside (`Perdue , Jr`), a number in two (`Duckworth, 2242854`). [Names](names_and_joins.md#one-person-several-names). |
| `office` | varchar | Always. | Text of the site: `Carper, Thomas R. (Senator)`, `Candidate (Candidate)`, `Senator`. HTML entities remain on 1 row. [Forms](names_and_joins.md#office). |
| `date_filed` | date | Always. | Day filed (online, Eastern time) or received (paper). 2012-01-13 to 2026-12-30. |
| `filer_type_code` | varchar | Always. | `1`, `4` or `5`. What the filer is on the day of the search, not when filing. [Filer type](coverage_and_comparability.md#filer-type-is-todays). |
| `report_type_code` | varchar | Always. | `7`, `10`, `11`, `14` or `15`. |
| `state_code` | varchar | Null on 228. | Postal code of the state whose search lists the report. The nulls are Senators and former Senators no state lists. |

## `duckdata.raw.senate.financial_disclosures.report_pages`

Not in the published lake: some pages hold signed links into the Senate's file store, and whether to republish them is not decided. What a page says is in the clean tables, its words in [`report_texts`](financial_disclosures_clean_data_dictionary.md#duckdatadatasenatefinancial_disclosuresreport_texts), and the page itself is on eFD at the `url` of [`reports`](financial_disclosures_clean_data_dictionary.md#duckdatadatasenatefinancial_disclosuresreports).

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `report_id` | varchar | Always. | As in `reports`. |
| `url` | varchar | Always. | Address asked. |
| `html` | varchar | Always. | The page as served, 8,589 to 1,013,563 characters. Four layouts: `annual`, `ptr`, `extension-notice` and `paper`, the last a viewer without the report's text. Fixed text is today's. Links to attachments have expired. [What is in it](what_a_report_contains.md). |

## `duckdata.raw.senate.financial_disclosures.reports_not_opened`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `report_id` | varchar | Always. | As in `reports`. |
| `url` | varchar | Always. | Address asked. |
| `answer` | varchar | Always. | Status and where it led: `302 /search/` on all. [Expired reports](coverage_and_comparability.md#reports-that-should-have-gone). |

## `duckdata.raw.senate.financial_disclosures.documents`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | `paper/<report_id>/<page>`, pages from 1, or `attachment/<report_id>/<file>.pdf`. |
| `url` | varchar | Always. | Address without its signature. Those of attachments answer 403 as they stand. |
| `media_type` | varchar | Always. | As served: `image/gif` (pages of paper reports), `application/pdf` (attachments) or `binary/octet-stream` (6 attachments, PDFs put on S3 without a type). |
| `bytes` | bigint | Always. | Size of the whole file. A page has a median of 122,420. |
| `sha256` | varchar | Always. | Hash of the whole file. |
| `part_no` | integer | Always. | Place of the part, from 1. |
| `parts` | integer | Always. | Parts of the file; 1 for all but the largest. |
| `content` | blob | Always. | The part's bytes. Join parts in order of `part_no`. |
