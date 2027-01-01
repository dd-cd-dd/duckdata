# Senate financial disclosure reports: clean tables data dictionary (`duckdata.data.senate.financial_disclosures.*`)

Derivation, queries and checks: [clean_tables.md](clean_tables.md). Types and comments: [V47](../../../../incubator/V47__data_senate_financial_disclosures.sql). Counts are of the list read on 2026-12-31. "With its page" means that the value comes from the report's page: null where `page_status` is not `held`.

## Tables

| Table | Grain and key | Rows | Raw that feeds it (`duckdata.raw.senate.financial_disclosures`) |
|---|---|---:|---|
| [`duckdata.data.senate.financial_disclosures.reports`](#duckdatadatasenatefinancial_disclosuresreports) | One row per report that any landing of the list names: `report_id`. | 5,745 | `reports`, `searches`, `report_pages`, `reports_not_opened` |
| [`duckdata.data.senate.financial_disclosures.extension_notices`](#duckdatadatasenatefinancial_disclosuresextension_notices) | One row per notice made online whose page is held: `report_id`. | 752 when all are held | `report_pages`, `reports` |
| [`duckdata.data.senate.financial_disclosures.report_files`](#duckdatadatasenatefinancial_disclosuresreport_files) | One row per file that a page held shows: `document_id`. | One per image or attachment | `report_pages`, `documents` |
| [`duckdata.data.senate.financial_disclosures.report_texts`](#duckdatadatasenatefinancial_disclosuresreport_texts) | One row per report filed online whose page is held: `report_id`. | 4,630 less those that do not open | `report_pages` |
| [`duckdata.data.senate.financial_disclosures.search_filters`](#duckdatadatasenatefinancial_disclosuressearch_filters) | One row per value of a filter of the site's search: (`facet`, `code`). | 59 | `searches` |
| [`duckdata.data.senate.financial_disclosures.documents`](#duckdatadatasenatefinancial_disclosuresdocuments) | One row per file held: `document_id`. | One per file landed | `documents` |
| [`duckdata.data.senate.financial_disclosures.pages`](#duckdatadatasenatefinancial_disclosurespages) | One row per page of a PDF held: (`document_id`, `page_no`). | One per page | `documents` |

| All tables | |
|---|---|
| Rebuilt | Whole and together, but for `documents` and `pages`, which take only files that are new or replaced. |
| Presence | "Always" is a not-null constraint. A null says that the source states nothing, or that the page is not held. |
| Row order | Not guaranteed: use `order by`. |
| Lineage columns | `dd_effective_date` (day of filing; of `search_filters` the day read), `dd_as_at_date`, `dd_sourced_at` end every table: [ARCHITECTURE.md](../../../dev/ARCHITECTURE.md#lineage). |

## Report kinds

| `report_kind` | `report_type_code` | Reports | On paper | Title |
|---|---|---:|---:|---|
| `annual` | `7` | 1,928 | 438 | `Annual Report for CY 2015`; on paper `Annual Report` |
| `candidate` | `7` | 501 | 0 | `Candidate Report`. Also of today's Senators, from when they ran |
| `new_filer` | `7` | 13 | 0 | `New Filer Report for 01/06/2020`, of an appointed Senator |
| `termination` | `7` | 34 | 3 | `Termination Report for 01/03/2021`; on paper `Termination` |
| `ptr` | `11` | 2,448 | 605 | `Periodic Transaction Report for 05/20/2015` |
| `extension` | `10` | 793 | 41 | `Annual Report for 2016 Due Date Extension 1`; on paper `Report Due Date Extension` |
| `blind_trust` | `14` | 23 | 23 | `Blind Trust` |
| `miscellaneous` | `15` | 5 | 5 | `Miscellaneous Information` |

## `duckdata.data.senate.financial_disclosures.reports`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `report_id` | varchar | Always. | Key. The UUID in the address, its case as sent: upper on 619 paper reports. Joins all the tables. |
| `report_kind` | varchar | Always. | [Kind](#report-kinds), from the title. |
| `title` | varchar | Always. | As listed, runs of spaces made one: `Periodic Transaction Report for 05/20/2015 (Amendment 1)`. |
| `is_paper` | boolean | Always. | Filed on paper, 1,115: all to 2013, and fewer each year since. Its page shows images only, which are in `report_files`. |
| `is_amendment` | boolean | Always. | The title says `(Amendment n)`, or `(Amendment)` on paper: 974. Online it restates the whole report; on paper it may hold a few pages. |
| `amendment_no` | bigint | 746. Null on an original and on paper. | 1 for the first amendment. Paper amendments have no number. |
| `amends_report_id` | varchar | 578 with 1,410 pages held. Null on an original, on paper, and where it is not listed or unclear which it is. | The version before this one: of an amendment 2, amendment 1. [Rule](clean_tables.md#versions-of-a-report). |
| `amended_by_report_id` | varchar | 578 with 1,410 pages held. Null where there is none, or it is unclear which. | The version after this one: the inverse of `amends_report_id`. |
| `is_superseded` | boolean | Null where a later version may be of this report or of another. | True if a later version is listed. Keep `is_superseded is not true` for one version of each. |
| `report_year` | bigint | Null on PTRs and paper. On candidate, new filer and most termination reports only once their page is held. | Annual report and notice: the calendar year covered, from the title. Others: the year eFD files the report under, from its page; mostly the year of filing. |
| `report_date` | date | PTRs, and termination and new filer reports whose title has a day. | The day in the title. Of a PTR the day it was first filed, not of a trade; of the others the day the term ended or began. From the page if held: the list gives the UTC day, which is one later for reports filed in the evening. |
| `date_filed` | date | Always. | Day of filing online; day of receipt on paper. 2012-01-13 on. |
| `filed_at` | timestamp | With its page. Never on paper. | Day and time on the page, which names no time zone. It is Washington's by all signs. |
| `filer_name` | varchar | Always. | `first_name`, `last_name`, `name_suffix`. In capitals on most paper reports. To count people use `bioguide_id`. |
| `first_name` | varchar | Always. | As listed, with middle names and nicknames: `RAFAEL EDWARD (TED)`. On one report `SENATOR TODD`. |
| `last_name` | varchar | Always. | As listed, up to the comma. |
| `name_suffix` | varchar | 378. | As listed, after the comma or at the end of the first name: `Jr`, `Jr.`, `JR`, `II`, `III`, `IV`. |
| `bioguide_id` | varchar | 5,271: all Senators and former Senators, and 47 reports of 12 candidates who sit or sat in Congress. | Id in the [Biographical Directory](https://bioguide.congress.gov/), [matched by name](clean_tables.md#people). Null on a candidate does not prove that they never sat. |
| `filer_type_code` | varchar | Always. | `1` Senator (3,924), `4` candidate (521), `5` former Senator (1,300). |
| `filer_type_name` | varchar | Always. | The code in words. **What the filer is today**, on reports of any age. |
| `state_code` | varchar | 5,517. Null on 228 that no state lists, all of Senators or former Senators. | Postal code of the state whose filter lists the report. |
| `state_name` | varchar | As `state_code`. | The state in words. |
| `office` | varchar | Always. | As listed: `Carper, Thomas R. (Senator)`, `Senator`, `Candidate (Candidate)`. The words in parentheses are of the time of filing. |
| `listed_name` | varchar | Always. | `last_name` and `first_name` of raw, with what `filer_name` leaves out: `Duckworth, 2242854, Tammy`. |
| `name_on_page` | varchar | With its page. Never on paper. | `The Honorable Patrick J Toomey`; on an extension notice without `The Honorable` or `Mr.` |
| `office_on_page` | varchar | With its page, if in parentheses after the name. Null for candidates. | `Former Senator`, or the name of the office today: `Graham, Lindsey`. |
| `candidacy_state_code` | varchar | Candidates' reports, with its page. | `State of Candidacy`. Equal to `state_code` on all held. |
| `candidacy_date` | date | Candidates' reports whose filer gave it. | `Candidacy Commenced`. Typed by the filer. |
| `report_type_code` | varchar | Always. | The site's filter: `7`, `10`, `11`, `14`, `15`. Coarser than `report_kind`. |
| `report_type_name` | varchar | Always. | The code in words, from `search_filters`. |
| `filing_certified` | boolean | With its page. Never on paper or notices. | The box before `I certify that the statements I have made on this form are true ...`. |
| `filing_cannot_be_edited` | boolean | As `filing_certified`. | The box before `I understand that reports cannot be edited once filed ...`. |
| `filing_omitted_assets` | boolean | As `filing_certified`, without PTRs, which have no such box. | The box before `I omitted assets because they meet the three-part test for exemption`. True means that assets are missing from the report. |
| `filer_comments` | varchar | Annual and like reports with comments. | The comments at the end of the report, as one line. |
| `page_image_count` | bigint | With its page. | Images the page shows: the pages of a paper report. 0 on one filed online. |
| `attachment_count` | bigint | With its page. | Files attached to an annual or like report. |
| `url` | varchar | Always. | Address of the report. The site first asks a reader to agree to its terms. |
| `page_status` | varchar | Always. | `held`: read into this row. `not_opened`: listed, but the site leads back to the search. `not_fetched`: not asked for yet. |
| `not_opened_answer` | varchar | Reports that did not open when last asked for. | `302 /search/`, on all. With `page_status` `held` the page was read at another time. |
| `is_listed` | boolean | Always. | In the list as last read. False once the site takes the report down: eFD drops Senators six years after they leave. |

## `duckdata.data.senate.financial_disclosures.extension_notices`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `report_id` | varchar | Always. | Key. Joins `reports`, where the notice is a row of kind `extension`. |
| `extended_report_kind` | varchar | Always. | Report the time is for: `annual`, `candidate`, `new_filer`, `termination`. |
| `report_year` | bigint | Always. | Year of that report. With `bioguide_id` and the kind it leads to the report in `reports`. |
| `extension_no` | bigint | Always. | 1 for the first extension of that report, 2 for the next. |
| `extension_days` | bigint | Always. | Days granted, as the notice says: up to 90. |
| `new_due_date` | date | Always. | Day the report is now due. |
| `date_filed` | date | Always. | Day of the notice. |
| `is_amendment` | boolean | Always. | The list calls the notice an amendment; its page does not. |
| `amendment_no` | bigint | Null unless `is_amendment`. | 1 for the first amendment. |
| `filer_name` | varchar | Always. | As in `reports`. |
| `bioguide_id` | varchar | Null for most candidates. | As in `reports`. |
| `state_code` | varchar | As in `reports`. | As in `reports`. |
| `notice_form` | varchar | Always. | `regular`, or `generic` on five of May 2015. From the address; the words are the same. |

## `duckdata.data.senate.financial_disclosures.report_files`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | Key. `paper/<report_id>/<page>` or `attachment/<report_id>/<file>`. Joins `documents` and `pages`. |
| `report_id` | varchar | Always. | The report. Joins `reports`. |
| `file_kind` | varchar | Always. | `page_image`, one page of a paper report, or `attachment` to a report filed online. |
| `file_no` | bigint | Always. | From 1 within the report: the page of a scan. |
| `file_title` | varchar | Attachments. | The name the filer gave it: `Romney--2018 PFD Appended Notes.pdf`. |
| `added_at` | timestamp | Attachments. | Day and time it was added, by the clock of the page. |
| `url` | varchar | Always. | Address. An image opens as it is; an attachment needs a signature that the report's page makes anew. |
| `is_held` | boolean | Always. | The file is in `documents`. False: not landed yet, or the site does not have it. |

## `duckdata.data.senate.financial_disclosures.report_texts`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `report_id` | varchar | Always. | Key. Joins `reports`. |
| `report_text` | varchar | Always. | The page from its heading to the comments. A line per paragraph, heading and table row; a tab between the cells of a row; `[x]` or `[ ]` for a box; `--` is the site's own for an empty value. |

## `duckdata.data.senate.financial_disclosures.search_filters`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `facet` | varchar | Always. | `filer_type`, `report_type` or `state`; `all` on the one row for the whole list. |
| `code` | varchar | Always. | Value of the filter, as in the columns `<facet>_code` of `reports`. Empty for `all`. |
| `name` | varchar | Always. | The words beside it on the search form. Empty for `all`. |
| `report_count` | bigint | Always. | Reports the site says it has. A build refuses a list that has not as many. |

## `duckdata.data.senate.financial_disclosures.documents`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | Key. Joins `report_files` and `pages`. |
| `url` | varchar | Always. | Address, without the signature. |
| `media_type` | varchar | Always. | As served: `image/gif` for a page image, `application/pdf`. |
| `bytes` | bigint | Always. | Size. |
| `sha256` | varchar | Always. | Of the file. |
| `page_count` | integer | PDFs that can be read. | Pages of the PDF. |
| `text_page_count` | integer | As `page_count`. | Pages with any text. |
| `text_status` | varchar | Always. | `text`, `partial`, `none` by the pages that have text; `unreadable`; `not_pdf` on every page image: nobody has run OCR. |

## `duckdata.data.senate.financial_disclosures.pages`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | The PDF. |
| `page_no` | integer | Always. | From 1. |
| `page_text` | varchar | Always. Empty on a page without text. | Text in the order the file draws it. |
