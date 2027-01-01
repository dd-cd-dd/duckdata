# Senate gift rule travel: clean tables data dictionary (`duckdata.data.senate.gift_travel.*`)

Derivation, joins and checks: [clean_tables.md](clean_tables.md). Where the filings come from: [sourcing](../../../sourcing/senate/GRT_gift_rule_travel_filings.md). Types from [V55](../../../../incubator/V55__data_senate_gift_travel.sql) and [V56](../../../../incubator/V56__data_senate_gift_travel_trip_documents.sql). Counts are of the index of 2026-12-31.

## Tables

| Table | Grain and key | Rows | Raw that feeds it (`duckdata.raw.senate.gift_travel`) |
|---|---|---:|---|
| [`duckdata.data.senate.gift_travel.filings`](#duckdatadatasenategift_travelfilings) | One row per filing: `document_id`. | 1,992 | `filings`, every landing; `documents` for `pdf_held` |
| [`duckdata.data.senate.gift_travel.documents`](#duckdatadatasenategift_traveldocuments) | One row per PDF held, its last version: `document_id`. | 1,992 | `documents` |
| [`duckdata.data.senate.gift_travel.pages`](#duckdatadatasenategift_travelpages) | One row per page of those PDFs: (`document_id`, `page_no`). | 43,700 | `documents` |
| [`duckdata.data.senate.gift_travel.trip_documents`](#duckdatadatasenategift_traveltrip_documents) | One row per PDF held: `document_id`. | 1,992 | `documents`, by the two clean tables above |

| All tables | |
|---|---|
| Rebuilt | `filings` and `trip_documents` whole on each build. `documents` and `pages` for the PDFs landed since the last one. |
| Presence | "Always" is a not-null constraint. |
| Row order | Not guaranteed: use `order by`. |
| Lineage columns | `dd_effective_date`, `dd_as_at_date`, `dd_sourced_at` end every table: [ARCHITECTURE.md](../../../dev/ARCHITECTURE.md#lineage). |

## `duckdata.data.senate.gift_travel.filings`

| Field | Type | Presence | Semantics | Raw column |
|---|---|---|---|---|
| `document_id` | varchar | Always. | `{year}/{token}` of the PDF's address. Joins `documents` and `pages`. | `document_id` |
| `filer_name` | varchar | Always. | `filer_first_name` and `filer_last_name`: who travelled. | Made of the two |
| `filer_last_name` | varchar | Always. | Of the traveller, in capitals, as sent: `CHESTNUT TUTOR`, `BURTON JR`. | `last_name` |
| `filer_first_name` | varchar | Always. | With a middle name or initial, and a nickname in brackets, as sent: `ROLLAND (RON)`. | `first_name` |
| `filer_role` | varchar | Always. | `member` (107): the Senator of `member_name`. `employee` (1,885): Senate staff. | From `report_title` |
| `member_name` | varchar | Always. | The Senator the filer is or works for, `LAST, FIRST`, as sent; 119 spellings. Committee staff are under a Senator too. | `office_name` |
| `member_last_name` | varchar | Always. | `member_name` before the comma, without a stop: `BUTLER`. | From `office_name` |
| `member_first_name` | varchar | Always. | `member_name` after the comma. | From `office_name` |
| `member_bioguide_id` | varchar | 1,986. Null on the 6 of the Secretary of the Senate's office, `BERRY, SONCERIA`. | [Bioguide ID](https://bioguide.congress.gov/) of that Senator; 117. | [Found by name and day](clean_tables.md#shape) |
| `report_title` | varchar | Always. | `Employee Reimbursed Travel` or `Member Reimbursed Travel`. | `report_title` |
| `begin_travel_date` | date | Always. | First day of the trip, as the Senate typed it. | `begin_travel_date` |
| `end_travel_date` | date | Always. | Last day of the trip, likewise. Never before the first. | `end_travel_date` |
| `date_received` | date | Always. | Day the Secretary of the Senate received the filing. | `date_received` |
| `transaction_date` | date | Always. | Day the PDF was put up: that of receipt on 1,283 filings, up to 392 days later on the others. | `transaction_date` |
| `reporting_year` | bigint | Always. | Year of `transaction_date`, which is not always that of the trip. | `reporting_year` |
| `opens_with_amendment_cover` | boolean | Always so far. Null for a PDF landed after 2026-12-31, until someone looks. | Whether page 1 is the cover sheet of an amendment: true on 172. An amendment can come without one. | Seen on the PDF |
| `trip_id` | varchar | Always. | `document_id` of the trip's first filing, the same on all its filings. A trip: same filer and office, dates that begin on one day or share more than a day. 1,889. | Derived |
| `trip_filing_no` | bigint | Always. | Numbers the filings of a trip by `date_received`, cover sheets last, then `transaction_date`, `document_id`. Filter on 1 to count trips. | Derived |
| `trip_filing_count` | bigint | Always. | How many the trip has: 1 on 1,790, 2 on 190, 3 on 12. | Derived |
| `page_count` | bigint | Always. | Pages of the PDF, by the index; 2 to 230. | `pages` |
| `pdf_url` | varchar | Always. | Address of the PDF. | `doc_url` |
| `pdf_held` | boolean | Always. | Whether the lake has the PDF, so whether `documents` has a row. | From `documents` |
| `in_index` | boolean | Always. | Whether the index last landed lists the filing. False: the Senate has dropped it. | From the landings |
| `index_version_count` | bigint | Always. | How many different things the landings say of the filing. Above 1, the row is the last of them. | From the landings |
| `dd_effective_date` | date | Always. | `date_received`. | `dd_effective_date` |
| `dd_as_at_date` | timestamptz | Always. | When the Senate made the last landed index that lists the filing. | `dd_as_at_date` |
| `dd_sourced_at` | timestamptz | Always. | Start of the scrape that landed that index. | `dd_sourced_at` |

## `duckdata.data.senate.gift_travel.documents`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | Joins `filings` and `pages`. |
| `url` | varchar | Always. | Address it was read from; `filings.pdf_url`. |
| `media_type` | varchar | Always. | `application/pdf`. |
| `bytes` | bigint | Always. | Size of the file. |
| `sha256` | varchar | Always. | Of the file as served. |
| `page_count` | integer | Null where `text_status` is `unreadable` or `not_pdf`. | Pages counted in the file. |
| `text_page_count` | integer | As `page_count`. | Pages with any text. |
| `text_status` | varchar | Always. | `text`, `partial` or `none`: every page has text, some have, none has (a scan). `unreadable`, `not_pdf`. `none` on 1,991 and `partial` on one. |
| `dd_effective_date` | date | Always. | `date_received` of the filing when the PDF landed. |
| `dd_as_at_date` | timestamptz | Always. | `Last-Modified` of the PDF. |
| `dd_sourced_at` | timestamptz | Always. | Start of the scrape that landed this version. |

## `duckdata.data.senate.gift_travel.pages`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | Joins `filings` and `documents`. |
| `page_no` | integer | Always. | From 1. |
| `page_text` | varchar | Always; empty on a page without text. | Text the file itself holds, in the order it is drawn. No OCR. |
| `dd_effective_date` | date | Always. | As in `documents`. |
| `dd_as_at_date` | timestamptz | Always. | As in `documents`. |
| `dd_sourced_at` | timestamptz | Always. | As in `documents`. |

## `duckdata.data.senate.gift_travel.trip_documents`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | Joins `filings`, `documents` and `pages`. |
| `parse_status` | varchar | Always. | `unparsed_scan`: no form of the PDF has text, so sponsor, destination, purpose and cost are in its images alone; on all 1,992. `unparsed_layout`: a form, or page 1, has text that nothing reads yet; none. `unparsed_file`: not readable as a PDF; none. |
| `form_page_nos` | integer[] | Always; empty on all 1,992. | Pages whose text has the title of a form. |
| `text_page_nos` | integer[] | Always; empty on 1,991. | Pages with any text. `[11, 18]` of `2023/KgTaIVKRp06skdkXdFxaew`: an invitation and an agenda. |
| `sha256` | varchar | Always. | Of the PDF looked at; that of `documents`. |
| `dd_effective_date` | date | Always. | As in `documents`. |
| `dd_as_at_date` | timestamptz | Always. | As in `documents`. |
| `dd_sourced_at` | timestamptz | Always. | As in `documents`. |
