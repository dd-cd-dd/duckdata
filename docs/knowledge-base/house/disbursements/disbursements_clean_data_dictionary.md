# House disbursements: clean tables data dictionary (`duckdata.data.house.disbursements.*`)

Derivation, joins, traps and checks: [clean_tables.md](clean_tables.md). Types from [V59](../../../../incubator/V59__data_house_disbursements.sql). Counts are of the files as landed 2026-12-31: CSVs of 2016 Q1 to 2026 Q3, books since 2009 Q3.

## Tables

| Table | Grain and key | Rows | Raw that feeds it (`duckdata.raw.house.disbursements`) |
|---|---|---:|---|
| [`duckdata.data.house.disbursements.transactions`](#duckdatadatahousedisbursementstransactions) | One row per `DETAIL` line of a detail CSV: (`quarter`, `line_no`). | 4,661,539 | `detail` |
| [`duckdata.data.house.disbursements.offices`](#duckdatadatahousedisbursementsoffices) | One row per office of a quarter and budget year: (`quarter`, `organization`). | 45,624 | `detail`, `summary` |
| [`duckdata.data.house.disbursements.summary`](#duckdatadatahousedisbursementssummary) | One row per line of a summary CSV: (`quarter`, `line_no`). | 189,044 | `summary` |
| [`duckdata.data.house.disbursements.totals`](#duckdatadatahousedisbursementstotals) | One row per printed total: (`quarter`, `file_kind`, `line_no`). | 455,857 | `detail`, `summary` |
| [`duckdata.data.house.disbursements.office_pages`](#duckdatadatahousedisbursementsoffice_pages) | One row per page and office on it: (`document_id`, `page_no`, `organization`). | 175,743 | `documents` |
| [`duckdata.data.house.disbursements.files`](#duckdatadatahousedisbursementsfiles) | One row per file offered: (`quarter`, `kind`). | 159 | `files` |
| [`duckdata.data.house.disbursements.documents`](#duckdatadatahousedisbursementsdocuments) | One row per PDF: `document_id`. | 73 | `documents` |
| [`duckdata.data.house.disbursements.pages`](#duckdatadatahousedisbursementspages) | One row per page of a PDF: (`document_id`, `page_no`). | 210,969 | `documents` |

| All tables | |
|---|---|
| Rebuilt | `documents` and `pages` by PDF, `files` whole, the others by quarter and together. |
| Presence | "Always" is a not-null constraint; else the rows that have a value. 1,950,764 rows of `transactions` are of 2022 Q4 or later, when the CSVs gained six columns. |
| Row order | Not guaranteed: use `order by`. |
| Lineage columns | `dd_effective_date`, `dd_as_at_date`, `dd_sourced_at` end every table, as in raw: [ARCHITECTURE.md](../../../dev/ARCHITECTURE.md#lineage). |

## `duckdata.data.house.disbursements.transactions`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `quarter` | varchar | Always. | Calendar quarter of the report, as 2026Q3. |
| `quarter_start` | date | Always. | First day of quarter, for date arithmetic and charts. |
| `line_no` | integer | Always. | Place of the row in the CSV from 1, its header apart. Totals are in totals, so it has gaps. |
| `organization` | varchar | Always. | Office under one budget year, as sent: 2026 HON. ADAM SMITH, FISCAL YEAR 2026 CLERK OF THE HOUSE. |
| `office_name` | varchar | Always. | organization without its year, single-spaced: groups an office over budget years. Spellings vary. |
| `budget_year` | integer | Always. | Budget year charged, from organization. Late bills are charged to earlier years than that of the quarter. |
| `budget_year_type` | varchar | 4,516,731. | legislative (January 3 to January 2) or fiscal (from October 1). Null before 2022Q4 where organization does not tell: neither HON. nor FISCAL YEAR. |
| `organization_code` | varchar | 1,848,707. | Code of the office: LA04JOM is Louisiana 4 and three characters. Null before 2022Q4 and on rows without one, mostly government contributions. |
| `member_name` | varchar | 3,735,865. | Member whose office it is: office_name after HON. Null for every other office, caucuses and vacant seats (18TH DISTRICT OF TEXAS) included. |
| `coded_district` | varchar | 1,567,985. | State and district in the code of a Member's or vacant seat's office: LA04, 00 at large, AQ American Samoa. Often a former district until 2025Q2: do not join on it before 2025Q3. Null for other offices and before 2022Q4. |
| `program` | varchar | Always. | Program charged, single-spaced: OFFICIAL EXPENSES OF MEMBERS, INTERN ALLOWANCES. |
| `program_code` | varchar | 1,950,764. | Code of program, as OTHER. Null before 2022Q4. |
| `object_class` | varchar | Always. | Kind of spending, one of 12, single-spaced: TRAVEL, RENT COMMUNICATION UTILITIES (the source drops commas). |
| `object_class_code` | varchar | 1,950,764. | Two-digit federal object class: 11 pay, 21 travel. FRANKED MAIL shares 23 with rent. Null before 2022Q4. |
| `object_code` | varchar | 1,950,764. | Four-digit budget object code of the House, finer than object_class_code. Null before 2022Q4. |
| `description` | varchar | 4,661,537. | What was bought, from the object code; in pay the job title, with (OTHER COMPENSATION) or (OVERTIME). Null on 2 rows. |
| `transaction_date` | date | 3,947,662. | Day the entry was made in the House's system. Null on nearly all pay. |
| `transaction_code` | varchar | 4,241,412. | AP, AR or GL; null on pay before 2022Q4, GL after. |
| `transaction_code_name` | varchar | 4,241,412. | Accounts Payable, Accounts Receivable or General Ledger. |
| `voucher_no` | varchar | 3,947,790. | Voucher or document number. A GL charge's first letters say what for: EMS telecommunications, FLG flags. The book pads a number with zeros to 8 digits. |
| `payee_name` | varchar | 4,118,436. | Who was paid: a vendor, an employee, a Member. Null on internal GL charges. The source has spaces for commas. |
| `card_merchant` | varchar | 524,686. | Merchant of a House card purchase, where payee_name adds one to CITI PCARD or CITIBANK. Cut short by the source. |
| `vendor_id` | varchar | 1,057,468. | House's number of the payee, zeros in front dropped; MEM, state, district and letters for a Member. Null for employees and before 2022Q4. 33707 is Citibank. |
| `service_start_date` | date | 4,661,402. | First day the goods or services are for. |
| `service_end_date` | date | 4,661,402. | Last day they are for; can be years ahead, or before the start, as sent. |
| `amount_usd` | decimal(18,2) | Always. | Dollars charged to the office; below zero for a refund or correction. |
| `repair` | varchar | 12. | What the build mended in the row: cells_shifted (a comma in the payee had split it) or century (a service date sent with the year 0026, 1818 or 3019). Null where nothing. |
| `file_name` | varchar | Always. | CSV the row is from; joins files, which has its address. |
| `document_id` | varchar | Always. | Book that prints the row; joins documents, pages and, with organization, office_pages. |

## `duckdata.data.house.disbursements.offices`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `quarter` | varchar | Always. | Calendar quarter of the report, as 2026Q3. |
| `quarter_start` | date | Always. | First day of quarter, for date arithmetic and charts. |
| `organization` | varchar | Always. | Office under one budget year, as sent: 2026 HON. ADAM SMITH, FISCAL YEAR 2026 CLERK OF THE HOUSE. |
| `office_name` | varchar | Always. | organization without its year, single-spaced: groups an office over budget years. Spellings vary. |
| `budget_year` | integer | Always. | Budget year charged, from organization. Late bills are charged to earlier years than that of the quarter. |
| `budget_year_type` | varchar | 43,697. | legislative (January 3 to January 2) or fiscal (from October 1). Null before 2022Q4 where organization does not tell: neither HON. nor FISCAL YEAR. |
| `organization_codes` | varchar[] | Always. | Codes its transactions carry: one, two for the 2023 Speaker. Empty before 2022Q4 and where none has one. |
| `member_name` | varchar | 37,185. | Member whose office it is: office_name after HON. Null for every other office, caucuses and vacant seats (18TH DISTRICT OF TEXAS) included. |
| `coded_district` | varchar | 13,834. | State and district in the code of a Member's or vacant seat's office: LA04, 00 at large, AQ American Samoa. Often a former district until 2025Q2: do not join on it before 2025Q3. Null for other offices and before 2022Q4. |
| `transaction_count` | integer | Always. | Rows of transactions; 0 where only the summary CSV has the office. |
| `amount_usd` | decimal(18,2) | 45,426. | Sum of its transactions, in dollars; equal to its printed total. Null where it has none. |
| `summary_amount_usd` | decimal(18,2) | 23,099. | Sum of its rows of summary. Null where the summary CSV leaves the office out; differs from amount_usd in a few. |
| `document_id` | varchar | Always. | Book that prints the office; joins documents and pages. |

## `duckdata.data.house.disbursements.summary`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `quarter` | varchar | Always. | Calendar quarter of the report, as 2026Q3. |
| `quarter_start` | date | Always. | First day of quarter, for date arithmetic and charts. |
| `line_no` | integer | Always. | Place of the row in the CSV from 1, its header apart. Totals are in totals, so it has gaps. |
| `organization` | varchar | Always. | Office under one budget year, as sent: 2026 HON. ADAM SMITH, FISCAL YEAR 2026 CLERK OF THE HOUSE. |
| `office_name` | varchar | Always. | organization without its year, single-spaced: groups an office over budget years. Spellings vary. |
| `budget_year` | integer | Always. | Budget year charged, from organization. Late bills are charged to earlier years than that of the quarter. |
| `budget_year_type` | varchar | 182,922. | legislative (January 3 to January 2) or fiscal (from October 1). Null before 2022Q4 where organization does not tell: neither HON. nor FISCAL YEAR. |
| `member_name` | varchar | 164,151. | Member whose office it is: office_name after HON. Null for every other office, caucuses and vacant seats (18TH DISTRICT OF TEXAS) included. |
| `program` | varchar | Always. | Program charged, single-spaced: OFFICIAL EXPENSES OF MEMBERS, INTERN ALLOWANCES. |
| `object_class` | varchar | Always. | Kind of spending, one of 12, single-spaced: TRAVEL, RENT COMMUNICATION UTILITIES (the source drops commas). |
| `amount_usd` | decimal(18,2) | Always. | Spent in the quarter, in dollars. |
| `ytd_amount_usd` | decimal(18,2) | Always. | Spent of the budget year to the end of the quarter, in dollars. |
| `file_name` | varchar | Always. | CSV the row is from; joins files, which has its address. |

## `duckdata.data.house.disbursements.totals`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `quarter` | varchar | Always. | Calendar quarter of the report, as 2026Q3. |
| `quarter_start` | date | Always. | First day of quarter, for date arithmetic and charts. |
| `file_kind` | varchar | Always. | CSV the total is printed in: detail or summary. |
| `line_no` | integer | Always. | Place of the row in that CSV from 1, its header apart. |
| `organization` | varchar | Always. | Office under one budget year, as sent: 2026 HON. ADAM SMITH, FISCAL YEAR 2026 CLERK OF THE HOUSE. |
| `office_name` | varchar | Always. | organization without its year, single-spaced: groups an office over budget years. Spellings vary. |
| `total_of` | varchar | Always. | What it adds up: object_class (within a program, detail only), program or office. |
| `program` | varchar | 360,634. | Program added up, single-spaced; null for an office. |
| `object_class` | varchar | 257,433. | Kind of spending added up, single-spaced; null for a program or an office. |
| `amount_usd` | decimal(18,2) | Always. | Total of the quarter, in dollars. |
| `ytd_amount_usd` | decimal(18,2) | 75,757. | Total of the budget year to the end of the quarter; null in the detail CSVs, which have none. |
| `file_name` | varchar | Always. | CSV the row is from; joins files, which has its address. |

## `duckdata.data.house.disbursements.office_pages`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | Book, as 2026Q3/single_volume; joins documents and pages. |
| `page_no` | integer | Always. | Page of the PDF from 1, not the number printed on it; joins pages. |
| `quarter` | varchar | Always. | Calendar quarter of the report, as 2026Q3. |
| `organization` | varchar | Always. | Office under one budget year, as sent: 2026 HON. ADAM SMITH, FISCAL YEAR 2026 CLERK OF THE HOUSE. |

## `duckdata.data.house.disbursements.files`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `quarter` | varchar | Always. | Calendar quarter of the report, as 2026Q3. |
| `quarter_start` | date | Always. | First day of quarter, for date arithmetic and charts. |
| `kind` | varchar | Always. | detail or summary (the CSVs), single_volume (the whole book) or volume_1 to volume_3 (the same in parts). |
| `document_id` | varchar | 73. | Of a PDF: joins documents and pages. Null for a CSV. |
| `listed_on` | varchar | Always. | House page that links it: current, archive, or unlinked for a book the House serves without a link. |
| `listing_no` | integer | Always. | Place among the links of the two pages from 1, newest quarter first. |
| `link_text` | varchar | 158. | Text of the link; null if unlinked. |
| `link_note` | varchar | 158. | Text after the link: size, any revision date, contents of a volume. Null if unlinked or without. |
| `file_name` | varchar | Always. | Last part of url, decoded; joins transactions, totals and summary. |
| `url` | varchar | Always. | Address of the file on house.gov. |
| `media_type` | varchar | Always. | text/csv or application/pdf. |
| `bytes` | bigint | Always. | Size of the file in bytes, unpacked. |
| `last_modified_at` | timestamp with time zone | Always. | When the House last changed the file. |

## `duckdata.data.house.disbursements.documents`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | <quarter>/<kind>: 2026Q3/single_volume, 2017Q4/volume_1. |
| `url` | varchar | Always. | Address of the file on house.gov. |
| `media_type` | varchar | Always. | application/pdf. |
| `bytes` | bigint | Always. | Size of the file in bytes. |
| `sha256` | varchar | Always. | Hash of the file, in hexadecimal. |
| `page_count` | integer | All rows. | Pages of the PDF; null if it could not be read. |
| `text_page_count` | integer | All rows. | Pages that have text. |
| `text_status` | varchar | Always. | text (every page has some), partial (the others are blank), none, unreadable or not_pdf. |

## `duckdata.data.house.disbursements.pages`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | PDF the page is of; joins documents, files and office_pages. |
| `page_no` | integer | Always. | Page of the PDF from 1, not the number printed on it. |
| `page_text` | varchar | Always. | Text of the page, a printed line a line; empty if it has none. |
