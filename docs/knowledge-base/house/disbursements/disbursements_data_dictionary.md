# Statement of Disbursements: raw data dictionary (`duckdata.raw.house.disbursements.*`)

Types from [V58](../../../../incubator/V58__raw_house_disbursements.sql). How files become tables: [sourcing](../../../sourcing/house/SOD_statement_of_disbursements.md#raw-tables). Counts are of the landing of 2026-12-31, and of `DETAIL` rows where a column of `detail` is described.

## Tables

| Table | One row per | Key | Rows |
|---|---|---|---:|
| [`duckdata.raw.house.disbursements.files`](#duckdatarawhousedisbursementsfiles) | File the House links, or serves without a link | `quarter`, `kind`; or `row_no` | 159 |
| [`duckdata.raw.house.disbursements.detail`](#duckdatarawhousedisbursementsdetail) | Row of a detail CSV, totals included | `quarter`, `row_no` | 5,041,639 |
| [`duckdata.raw.house.disbursements.summary`](#duckdatarawhousedisbursementssummary) | Row of a summary CSV, totals included | `quarter`, `row_no` | 264,801 |
| [`duckdata.raw.house.disbursements.documents`](#duckdatarawhousedisbursementsdocuments) | Part of a PDF | `document_id`, `part_no` | 194, of 73 PDFs |

| All tables | |
|---|---|
| Key | Within one landing: add `dd_sourced_at`. |
| Current landing | The greatest `dd_sourced_at`: of each `quarter` in `detail` and `summary`, of each `document_id` in `documents`, of the whole table in `files`. |
| Text | Every CSV field is `varchar` as sent: untrimmed, commas replaced by spaces at the source, blank as `''` or spaces. Trim before comparing. |
| Null | Only the seven columns marked so: the file has no such column. |

## Lineage columns

| Column | Type | Semantics |
|---|---|---|
| `dd_effective_date` | date | Quarter end plus 60 days, the House's own deadline for publishing. The same for all rows of a quarter; 2026-11-29 for 2026 Q3. In `files` too, per row. |
| `dd_as_at_date` | timestamptz | When the file was last changed on the House's server. In `files`, when the page that lists it was; for an unlinked file, its own. |
| `dd_sourced_at` | timestamptz | Start of the run that read it, the same in all four tables. |

## `duckdata.raw.house.disbursements.files`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `row_no` | integer | Always. | Place on the two pages, newest quarter first, then unlinked files. |
| `page` | varchar | Always. | `current` 6 (the latest quarter: its two CSVs, its book and the same in three volumes), `archive` 152, or `unlinked` 1: `2017Q4` `volume_1`, served but linked nowhere. |
| `quarter` | varchar | Always. | Calendar quarter reported, `2026Q3`. Joins `detail`, `summary`. |
| `kind` | varchar | Always. | `detail` 43, `summary` 43, `single_volume` 69, `volume_1` 2, `volume_2` 1, `volume_3` 1. `quarter`, a slash and `kind` make `documents.document_id`. |
| `title` | varchar | Always; `''` if unlinked. | Text of the link. |
| `note` | varchar | Always; `''` if none. | Text after the link, one line per list item: size, a revision date, what a volume contains. |
| `url` | varchar | Always. | Address of the file. Joins `detail.url`, `summary.url`, `documents.url`. |
| `media_type` | varchar | Always. | `text/csv` or `application/pdf`. |
| `bytes` | bigint | Always. | Size as the server states it, unpacked. |
| `last_modified` | timestamptz | Always. | When the file was last changed. `dd_as_at_date` of its rows in the other tables. |

## `duckdata.raw.house.disbursements.detail`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `quarter` | varchar | Always. | Calendar quarter in which the line was posted. The table is partitioned by it: filter on it. |
| `row_no` | integer | Always. | Place in the file from 1, without the header. Totals follow the rows they add up. |
| `organization` | varchar | Always. | Budget year and office: `2026 HON. ADAM SMITH`, `FISCAL YEAR 2026 CLERK OF THE HOUSE`. 1,341 to 1,770 values a year. [Names](offices_and_members.md#how-an-office-is-named). |
| `fiscal_year_or_legislative_year` | varchar | Null before 2022 Q4. | `LY2026` (January 3 to January 2) or `FY2026` (from October 1). [Calendars](coverage_and_comparability.md#three-calendars). |
| `organization_code` | varchar | Null before 2022 Q4; blank on 5%: House-wide accounts. | Payroll department code: `MA03TRL`, `10AG000`. [Codes](offices_and_members.md#office-codes). The district in it can be out of date before 2025 Q3. |
| `program` | varchar | Always. | What the money is for within the office: `OFFICIAL EXPENSES OF MEMBERS`. 114 to 156 values a year. [Programs](codes_and_categories.md#program-program-and-program_code). |
| `program_code` | varchar | Null before 2022 Q4. | Its code: `OTHER`, `AE400`, `INTRN`. 185 values. |
| `sort_subtotal_description` | varchar | Always. | Category of expense, 12 values. [Categories](codes_and_categories.md#category-sort_subtotal_description-and-budget_object_class). On a total, the category of the rows above it. |
| `budget_object_class` | varchar | Null before 2022 Q4; blank on totals. | First two digits of `budget_object_code`: `11` to `42`. `23` is two categories. |
| `sort_sequence` | varchar | Always. | `DETAIL` 4,661,539, `SUBTOTAL` 321,232, `GRAND TOTAL FOR ORGANIZATION` 58,868. Only `DETAIL` is spending. [Totals](coverage_and_comparability.md#which-rows-to-add). |
| `transaction_date` | varchar | Blank on 15%: payroll. | Day the House entered it, `1-Jul-26`; `28-MAR-2019` in 2019 Q1. |
| `data_source` | varchar | Blank on 15% before 2022 Q4: payroll. | Transaction code: `AP`, `GL`, `AR`. [Codes](codes_and_categories.md#transaction-code-data_source). |
| `document` | varchar | Blank on 15%: payroll. | Voucher number. Its [form and prefix](codes_and_categories.md#document-number-document) tell the kind of entry. Zero-padded in 2019 Q1 and 2024 Q4. Repeats over the lines of a voucher. |
| `vendor_name` | varchar | Blank on 11%: internal charges. | Payee: company, employee, Member (`HON. ...`), `WITNESS`, or the card company with a cut merchant name. [Payees](payees_and_pay.md#kinds-of-payee). |
| `vendor_id` | varchar | Null before 2022 Q4; blank on 46%: staff and transfers. | Number of the vendor in the House's finance system. `33707` is the card company; `MEMTX17SEP` a Member, by state and district. Zero-padded in 2024 Q4. [Vendor ID](payees_and_pay.md#vendor-id). |
| `perform_start_dt` | varchar | Blank on 137 rows, with `perform_end_dt`. | First day of the service, trip or pay period. |
| `perform_end_dt` | varchar | As above. | Last day. Holds typing errors: [dates](coverage_and_comparability.md#dates). |
| `description` | varchar | Almost always. | Label of the object code, `AIRFARE COMMERCIAL TRANSPORT`, with `QTY - n` on some lines. On pay, the job title, cut at 30 characters, with `(OTHER COMPENSATION)` or `(OVERTIME)`. On totals, `TRAVEL TOTALS:`. [Labels that changed](codes_and_categories.md#labels-that-changed). |
| `budget_object_code` | varchar | Null before 2022 Q4; blank on totals. | Four digits, 130 values. [All of them](codes_and_categories.md#object-code-budget_object_code). |
| `amount` | varchar | Always. | Dollars and cents, `-420` or `5400`, without thousands separators, padded with spaces in 2019 Q1. Negative: refund, correction, credit. In the eight shifted rows it is another field: take `unnamed`. |
| `unnamed` | varchar | Null but in eight files (2020 Q3, 2021 Q1, 2021 Q4 to 2022 Q3, 2023 Q3, 2025 Q3). | A last column without a header. Filled in one row of each, where a comma split `vendor_name` and every later field sits one column to the right; it is then the amount. |
| `url` | varchar | Always. | File the row comes from. Joins `files.url`. |

## `duckdata.raw.house.disbursements.summary`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `quarter` | varchar | Always. | Calendar quarter. Partitions the table. |
| `row_no` | integer | Always. | Place in the file from 1, without the header. |
| `organization` | varchar | Always. | As in `detail`, offices of the running budget year only. [What is left out](coverage_and_comparability.md#what-summary-leaves-out). |
| `program` | varchar | Always. | As in `detail`. |
| `description` | varchar | Always. | Category, as `detail.sort_subtotal_description`; or a total, `... TOTALS:` (75,757 rows): of the program, or `OFFICE TOTALS:`. |
| `ytd_amount` | varchar | Always. | Budget year to date, $. From January 3 for legislative years, October 1 for fiscal. |
| `qtd_amount` | varchar | Always. | The quarter, $. |
| `url` | varchar | Always. | File the row comes from. |

## `duckdata.raw.house.disbursements.documents`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | `<quarter>/<kind>` of `files`: `2026Q3/single_volume`, `2017Q4/volume_1`. |
| `url` | varchar | Always. | Address of the PDF. |
| `media_type` | varchar | Always. | `application/pdf`. |
| `bytes` | bigint | Always. | Size of the whole PDF. 675,481,505 over all 73. |
| `sha256` | varchar | Always. | Hash of the whole PDF, in hexadecimal. |
| `part_no` | integer | Always. | Part, from 1. Order by it to [put the PDF together](printed_book.md#reading-a-book). |
| `parts` | integer | Always. | Number of parts. |
| `content` | blob | Always. | The bytes, at most 4 MiB a part. |
