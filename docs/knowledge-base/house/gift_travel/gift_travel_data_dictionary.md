# House gift travel: raw tables data dictionary (`duckdata.raw.house.gift_travel.*`)

Types from [V50](../../../../incubator/V50__raw_house_gift_travel.sql). How each table is fetched and landed: [sourcing file](../../../sourcing/house/GTF_gift_travel_filings.md#raw-tables). What the values mean: [README](README.md). Counts are of the lists landed 2026-12-31. Text is as sent, untrimmed; "empty" is `''`, and no column is null.

## Tables

| Table | One row per | Key | Rows |
|---|---|---|---:|
| [`duckdata.raw.house.gift_travel.yearly_index`](#duckdatarawhousegift_travelyearly_index) | Row of a yearly file: a filing, or in the 2018 and 2019 files a filing's destination | `filename`, `row_no` | 10,173 |
| [`duckdata.raw.house.gift_travel.search_results`](#duckdatarawhousegift_travelsearch_results) | Filing online now | `doc_id` | 10,004 |
| [`duckdata.raw.house.gift_travel.documents`](#duckdatarawhousegift_traveldocuments) | Part of at most 4 MiB of a filing's PDF | `document_id`, `part_no` | 1 to 18 a PDF |

Keys hold within one landing. `yearly_index.doc_id`, `search_results.doc_id` and `documents.document_id` are the same number.

## Lineage columns (last three of every table; model: [ARCHITECTURE.md](../../../dev/ARCHITECTURE.md#lineage))

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `dd_effective_date` | date | Always. | The day the filing was due: return date plus 15 days, not moved for weekends or holidays. On the 31 blank rows of `yearly_index`, the UTC date of `dd_as_at_date`. |
| `dd_as_at_date` | timestamptz | Always. | `yearly_index`: `Last-Modified` of the ZIP. `search_results`: when the search answered. `documents`: `Last-Modified` of the PDF, the nearest thing to a date of filing. |
| `dd_sourced_at` | timestamptz | Always. | Start of the run that landed the row. The greatest is current: per `filename`, for the whole of `search_results`, per `document_id`. |

## `duckdata.raw.house.gift_travel.yearly_index`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `filename` | varchar | Always. | The ZIP: `2018Travel.zip` to `2026Travel.zip`. By year of travel in 2018 and 2019, by filing year from 2020. |
| `row_no` | integer | Always. | Place in the file, from 1. |
| `doc_id` | varchar | Always. | The Clerk's nine-digit number of the filing, element `DocID`. 10,038 distinct. Repeats in the 2018 and 2019 files, one row per destination, and 95 are in two files. |
| `filer_name` | varchar | Empty on the 31 blank rows. | Who travelled, first name first, free text: `Ami Bera`. 121 filings have double spaces in it. |
| `member_name` | varchar | Always, blank rows too. | `Last, First` of the Member who travelled, or whom the traveller works for. With middle initials in the 2018 and 2019 files. |
| `state` | varchar | Empty on 57 rows, 52 of them in the 2020 file. | State of that Member's seat, two letters. 56 values: 50 states, `DC`, `PR`, `GU`, `VI`, `MP`, and `AQ` for American Samoa. |
| `district` | varchar | Empty with `state`. | `01` to `52`, two digits from 2020 on; `2` for `02` in the 2018 and 2019 files. `00` is at large, a delegate or the resident commissioner. |
| `year` | varchar | Always. | Filing year, the one in the PDF's address. On the 31 blank rows not the year of filing. Equals the file's year from 2020 on; in the older files it is 2018 to 2021. |
| `destination` | varchar | Empty on the blank rows. | Places of official activity: `Cambridge, MD`, `Israel`. In the 2018 and 2019 files one a row; from 2020 all of them, sorted and joined by commas, up to 115 characters. |
| `filing_type` | varchar | Always. | `Original` or `Amendment`. Always `Original` on a blank row, whatever it was. |
| `departure_date` | varchar | Empty on the blank rows. | Day the sponsor began to pay, `M/D/YYYY` unpadded. |
| `return_date` | varchar | Empty on the blank rows. | Day the sponsor ceased to pay, `M/D/YYYY` unpadded. |
| `travel_sponsor` | varchar | Empty on the blank rows. | Who paid, free text of up to 668 characters. Several sponsors stand in the one cell, on 517 filings with line feeds. |

## `duckdata.raw.house.gift_travel.search_results`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `doc_id` | varchar | Always. | The Clerk's number, from the PDF's address. The table is sorted by it; the page's own order is arbitrary. |
| `pdf_path` | varchar | Always. | `gtimages/ST/2026/600009403.pdf`, after `https://disclosures-clerk.house.gov/`. `ST`, staff, 8,163; `MT`, mostly Members, 1,841. The year is the filing year. |
| `member_name` | varchar | Always. | As in `yearly_index`, whose value it equals on every filing of 2020 and later. |
| `is_amendment` | boolean | Always. | True where the page writes `(Amendment)` beside the name: 387. |
| `filer_name` | varchar | Always. | As in `yearly_index`. |
| `destinations` | varchar[] | Always, 1 to 4. | One place each, in the page's order. Use it rather than `yearly_index.destination`, whose joining commas cannot be told from those inside a place. |
| `travel_dates` | varchar | Always. | `MM/DD/YYYY - MM/DD/YYYY`, departure and return. |
| `travel_dates_sort` | varchar | Always. | The departure again, `YYYY/MM/DD`: the page's sort key. |
| `sponsor` | varchar | Always. | As `travel_sponsor`. |

## `duckdata.raw.house.gift_travel.documents`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | The filing's `doc_id`. |
| `url` | varchar | Always. | Address the PDF was read from. |
| `media_type` | varchar | Always. | As served: `application/pdf`. |
| `bytes` | bigint | Always. | Size of the whole PDF, not of the part. |
| `sha256` | varchar | Always. | Of the whole PDF. |
| `part_no` | integer | Always. | Place of the part, from 1. |
| `parts` | integer | Always. | How many parts the PDF has. |
| `content` | blob | Always. | The part's bytes, at most 4,194,304. All parts in order are the PDF byte for byte. |
