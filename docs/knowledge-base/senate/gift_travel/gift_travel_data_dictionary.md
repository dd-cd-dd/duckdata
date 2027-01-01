# Senate gift rule travel: raw tables data dictionary (`duckdata.raw.senate.gift_travel.*`)

Types from [V54](../../../../incubator/V54__raw_senate_gift_travel.sql). How the tables are fetched and landed: [sourcing file](../../../sourcing/senate/GRT_gift_rule_travel_filings.md#raw-tables). Counts are of the landing of 2026-12-31, whose last PDF came in on 2027-01-01. Raw keeps every landing of the index: read the last `dd_sourced_at` ([landings](../../../dev/ARCHITECTURE.md#landings)). For most uses the [clean tables](gift_travel_clean_data_dictionary.md) are easier.

## Tables

| Table | One row per | Key | Rows |
|---|---|---|---:|
| [`duckdata.raw.senate.gift_travel.filings`](#duckdatarawsenategift_travelfilings) | Filing in the Senate's index, whole at each landing | `document_id`, `dd_sourced_at` | 1,992 |
| [`duckdata.raw.senate.gift_travel.documents`](#duckdatarawsenategift_traveldocuments) | Part of at most 4 MiB of a filing's PDF | `document_id`, `dd_sourced_at`, `part_no` | 22,625, of 1,992 PDFs |

## Lineage columns (last three of both tables; model: [ARCHITECTURE.md](../../../dev/ARCHITECTURE.md#lineage))

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `dd_effective_date` | date | Always. | `date_received` of the filing. |
| `dd_as_at_date` | timestamptz | Always. | `filings`: when the Senate made the ZIP of the index, one value for a landing. `documents`: when the Senate last changed the PDF. Both are `Last-Modified`. |
| `dd_sourced_at` | timestamptz | Always. | Start of the scrape. `filings`: the greatest marks the current index. `documents`: the greatest of each `document_id` marks the current PDF. |

## `duckdata.raw.senate.gift_travel.filings`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. Unique in a landing. | `{reporting_year}/{token}` out of `doc_url`. Token of 17 to 22 letters and digits, case-sensitive, without order. The key of `documents`. |
| `last_name` | varchar | Always. | XML `LastName`. Of the traveller, in capitals, suffix included: `BURTON JR`. |
| `first_name` | varchar | Always. | XML `FirstName`. With a middle name or initial, and a nickname in brackets: `ROLLAND (RON)`. |
| `office_name` | varchar | Always. 119 values. | XML `OfficeName`. The Senator who supervises the traveller, or is the traveller, `LAST, FIRST`; not the committee. Six filings have the Secretary of the Senate, `BERRY, SONCERIA`. [Names](names_and_joins.md#the-office-is-a-senator). |
| `reporting_year` | integer | Always. 2023 to 2026. | XML `ReportingYear`. Year of `transaction_date`, neither of the trip nor always of receipt: 2 filings of 2024 were received in 2023. |
| `begin_travel_date` | date | Always. 2021-08-22 to 2026-11-23. | XML `BeginTravelDate`. First day of the trip as typed by the Senate; [some are wrong](coverage_and_quality.md#wrong-dates). |
| `end_travel_date` | date | Always. Never before `begin_travel_date`, never after `date_received`. | XML `EndTravelDate`. Last day, likewise. The filing is due 30 days later. |
| `date_received` | date | Always. 2023-01-02 to 2026-12-23, weekdays only. | XML `DateReceived`. Day the Office of Public Records received it, as stamped on each page. |
| `transaction_date` | date | Always. Never before `date_received`. | XML `TransactionDate`. Day the PDF was put up, by the file's own date for all but one: the day of receipt for 1,283, the next for 505, up to 392 days later for the rest. |
| `pages` | integer | Always. 2 to 230, median 20. | XML `Pages`. Pages of the PDF. |
| `report_title` | varchar | Always. 2 values. | XML `ReportTitle`. `Employee Reimbursed Travel` (1,885) or `Member Reimbursed Travel` (107). An amendment has the title of what it amends. |
| `doc_url` | varchar | Always. | XML `DocURL`. Address of the PDF, `https://giftrule-disclosure.senate.gov/media/{document_id}.pdf`. |

## `duckdata.raw.senate.gift_travel.documents`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | The filing. Stays when the Senate drops the filing. |
| `url` | varchar | Always. | Address it was read from; that of `doc_url`. |
| `media_type` | varchar | Always. | As served: `application/pdf`. |
| `bytes` | bigint | Always. | Size of the whole file, on every part. |
| `sha256` | varchar | Always. | Hash of the whole file, on every part, in hexadecimal. |
| `part_no` | integer | Always. From 1. | Place of the part. `part_no = 1` gives a row per PDF. |
| `parts` | integer | Always. 1 to 292. | Parts of the file. |
| `content` | blob | Always. | Bytes of the part, at most 4 MiB. Put together in the order of `part_no` they are the PDF ([how](../../../dev/extraction-patterns.md#documents)). Page images; one file has some text. |
