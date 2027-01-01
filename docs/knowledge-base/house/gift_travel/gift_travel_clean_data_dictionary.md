# House gift travel: clean tables data dictionary (`duckdata.data.house.gift_travel.*`)

Derivation, safe queries and checks: [clean_tables.md](clean_tables.md). Types from [V51](../../../../incubator/V51__data_house_gift_travel.sql). Counts are of the lists as of 2026-12-31.

## Tables

| Table | Grain and key | Rows | Raw that feeds it (`duckdata.raw.house.gift_travel`) |
|---|---|---:|---|
| [`duckdata.data.house.gift_travel.filings`](#duckdatadatahousegift_travelfilings) | One row per filing: `document_id`. | 10,038 | `yearly_index`, `search_results` |
| [`duckdata.data.house.gift_travel.destinations`](#duckdatadatahousegift_traveldestinations) | One row per place a filing names: (`document_id`, `destination_no`). | 11,316 | `search_results`, `yearly_index` |
| [`duckdata.data.house.gift_travel.index_entries`](#duckdatadatahousegift_travelindex_entries) | One row per yearly file and filing in it: (`index_file`, `document_id`). | 10,133 | `yearly_index` |
| [`duckdata.data.house.gift_travel.documents`](#duckdatadatahousegift_traveldocuments) | One row per PDF held: `document_id`. | up to 10,004 | `documents` |
| [`duckdata.data.house.gift_travel.pages`](#duckdatadatahousegift_travelpages) | One row per page of a PDF held: (`document_id`, `page_no`). | about 25 a PDF | `documents` |

| All tables | |
|---|---|
| Joins | `document_id` is the same in all five. Every row of `destinations`, `index_entries`, `documents` and `pages` has its filing. |
| Rebuilt | `filings`, `destinations` and `index_entries` whole and together. `documents` and `pages` by the PDF, when one lands. |
| Presence | "Always" is a not-null constraint. |
| Lists | Empty, never null, where nothing was sent. |
| Row order | Not guaranteed: use `order by`. |
| Lineage columns | `dd_effective_date`, `dd_as_at_date`, `dd_sourced_at` end every table, as in raw: [ARCHITECTURE.md](../../../dev/ARCHITECTURE.md#lineage). |

## `duckdata.data.house.gift_travel.filings`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | The Clerk's `DocID`, nine digits. |
| `filing_year` | bigint | Always. | Year the Clerk filed it under, and the folder of its PDF: 2018 to 2026. Not always the year of the trip. |
| `is_amendment` | boolean | Always. | Listed as an amendment: 389. The Clerk does not say of which filing. |
| `filer_name` | varchar | 10,022. Null on 16 withdrawn filings. | Who travelled, first name first. Free text: one person can have several spellings. |
| `filer_role_code` | varchar | 10,004. Null if the search never listed the filing. | Folder of the PDF: `MT` or `ST`. |
| `filer_role` | varchar | As `filer_role_code`. | `member` (`MT`, 1,841) or `employee` (`ST`, 8,163). About 1 in 150 is in the wrong folder. |
| `member_name` | varchar | Always. | Member the filer is or works for: `Stefanik, Elise`. A few head another office, such as `Swagel, Phillip`. |
| `member_last_name` | varchar | Always. | `member_name` before the comma. |
| `member_first_name` | varchar | Always. | `member_name` after the comma. Often the formal name: `Panetta, James` is Jimmy Panetta. |
| `state_code` | varchar | 9,991. Null where the Clerk gives none, mostly former Members in 2020. | State of the Member's seat. American Samoa is `AQ`, not the postal `AS`. |
| `state_name` | varchar | As `state_code`. | The state in words. |
| `district` | bigint | As `state_code`. | The Member's latest district, on filings of any year. 0 is at large or a delegate. |
| `state_district` | varchar | As `state_code`. | Both, `CA12`, `AK00`. Has the form of `statedistrict` in the Clerk's [Member list](https://clerk.house.gov/xml/lists/MemberData.xml). |
| `departure_date` | date | 10,022. Null as `filer_name`. | Day the sponsor started paying. A few are mistyped. |
| `return_date` | date | 10,022. Null as `filer_name`. | Day the sponsor stopped paying. |
| `destinations` | varchar[] | Always; empty on 16 withdrawn filings. | The places as typed, up to 4. `destinations` (the table) has them a row each. |
| `sponsor` | varchar | 10,022. Null as `filer_name`. | Who paid, on one line; 848 spellings. |
| `sponsor_lines` | varchar[] | Always; empty as `destinations`. | `sponsor` in its lines as typed; several on 517. A line is a sponsor, or a part of a long name. |
| `trip_filing_no` | bigint | 10,007. Null on the 31 withdrawn. | Numbers the filings of one filer (ignoring case) with the same dates: originals first, then by `document_id`. 1 is one row per trip. |
| `trip_filing_count` | bigint | As `trip_filing_no`. | How many there are, up to 4. Above 1 on 797 filings: amended, or filed again. |
| `pdf_url` | varchar | 10,004. Null as `filer_role_code`. | Address of the PDF at the Clerk. |
| `pdf_held` | boolean | Always. | Whether the PDF is in `documents`. |
| `in_index` | boolean | Always. | In the yearly files as last read. |
| `in_search` | boolean | Always. | In the search as last read, so still online. |
| `is_withdrawn` | boolean | Always. | The yearly file has a blank row for it, and the search does not list it: 31. That it was withdrawn is inferred. |
| `dd_effective_date` | date | Always. | Day the filing was due: 15 days after `return_date`, weekends ignored. For the 16 without dates, the day of the yearly file. |
| `dd_as_at_date` | timestamptz | Always. | When the last list that names it was made or answered. |
| `dd_sourced_at` | timestamptz | Always. | Start of the last scrape that landed a list naming it. |

## `duckdata.data.house.gift_travel.destinations`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | The filing. |
| `destination_no` | bigint | Always. | From 1, in the order of the search, which need not be that of the trip. |
| `destination` | varchar | Always. | As typed: `Cambridge, MD`. A place abroad is often the country alone. 5 rows hold several places, a few none (`n/a`). |
| `country` | varchar | 11,254. | Country the text names, one spelling each: `UAE` is `United Arab Emirates`, `Scotland` is `United Kingdom`. Null for a city alone, no place, or several countries. |
| `us_state_code` | varchar | 8,088. Null outside the United States. | State, DC or territory, postal code. |
| `dd_effective_date` | date | Always. | As the filing's. |
| `dd_as_at_date` | timestamptz | Always. | As the filing's. |
| `dd_sourced_at` | timestamptz | Always. | As the filing's. |

## `duckdata.data.house.gift_travel.index_entries`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `index_file` | varchar | Always. | `2020Travel.zip`. 95 filings are in the 2018 or 2019 file and a later one. |
| `document_id` | varchar | Always. | `DocID`. |
| `first_row_no` | bigint | Always. | The filing's first row in the file, from 1. Its other rows follow. |
| `row_count` | bigint | Always. | Its rows: one per destination in 2018 and 2019, up to 3; else 1. |
| `filing_year` | bigint | Always. | `Year`. On a blank row the file's own, not that of the filing. |
| `filing_type` | varchar | Always. | `Original` or `Amendment`. A blank row has `Original`, also for an amendment. |
| `filer_name` | varchar | 10,102. Null on the 31 blank rows. | `FilerName`, as sent. |
| `member_name` | varchar | Always. | `MemberName`, as sent. In 2018 and 2019 with middle initials: `Stefanik, Elise M.` |
| `state_code` | varchar | 10,076. | `State`. |
| `district_code` | varchar | 10,076. | `District`, as sent: `03`, but `3` in 2018 and 2019. |
| `departure_date` | date | 10,102. Null as `filer_name`. | `DepartureDate`. |
| `return_date` | date | 10,102. Null as `filer_name`. | `ReturnDate`. |
| `destination` | varchar | 10,102. Null as `filer_name`. | `Destination`, as sent: places joined by commas. The several rows of 2018 and 2019 are joined the same way. Three have `&amp;` for `&`. |
| `sponsor` | varchar | 10,102. Null as `filer_name`. | `TravelSponsor`, as sent, with its line breaks. |
| `dd_effective_date` | date | Always. | 15 days after `return_date`; the day of the file on a blank row. |
| `dd_as_at_date` | timestamptz | Always. | `Last-Modified` of the ZIP. |
| `dd_sourced_at` | timestamptz | Always. | Start of the scrape that landed the file. |

## `duckdata.data.house.gift_travel.documents`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | The filing. |
| `url` | varchar | Always. | Address it was read from; that of `filings.pdf_url`. |
| `media_type` | varchar | Always. | `application/pdf`. |
| `bytes` | bigint | Always. | Size of the file. |
| `sha256` | varchar | Always. | Of the file as served, in hexadecimal. |
| `page_count` | integer | Null where the file cannot be read. | Pages. |
| `text_page_count` | integer | Null as `page_count`. | Pages with any text of their own. |
| `text_status` | varchar | Always. | `text`: every page has text. `partial`: some have. `none`: a scan. `unreadable`, `not_pdf`: not read. |
| `dd_effective_date` | date | Always. | Day the filing was due. |
| `dd_as_at_date` | timestamptz | Always. | `Last-Modified` of the PDF, the nearest thing to a day of filing. |
| `dd_sourced_at` | timestamptz | Always. | Start of the scrape that landed this version. |

## `duckdata.data.house.gift_travel.pages`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | The PDF. |
| `page_no` | integer | Always. | From 1. |
| `page_text` | varchar | Always; empty for a page without text. | Text the file itself holds, in the order of the file. A form filled by hand gives only its printed words. |
| `dd_effective_date` | date | Always. | As the PDF's. |
| `dd_as_at_date` | timestamptz | Always. | As the PDF's. |
| `dd_sourced_at` | timestamptz | Always. | As the PDF's. |
