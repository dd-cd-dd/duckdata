# House disbursements: clean tables data dictionary (`duckdata.data.house.disbursements.*`)

Derivation, joins, traps and checks: [clean_tables.md](clean_tables.md). Types from [V59](../../../../incubator/V59__data_house_disbursements.sql), [V60](../../../../incubator/V60__data_house_disbursements_books.sql) and [V61](../../../../incubator/V61__data_house_disbursements_tables.sql). Counts are of the files as landed 2026-12-31: CSVs of 2016 Q1 to 2026 Q3, books since 2009 Q3.

## Tables

| Table | Grain and key | Rows | Raw that feeds it (`duckdata.raw.house.disbursements`) |
|---|---|---:|---|
| [`duckdata.data.house.disbursements.transactions`](#duckdatadatahousedisbursementstransactions) | One row per line of spending, of a detail CSV or to 2015 Q4 of a book: (`quarter`, `line_no`). | 7,412,465 | `detail`, `documents` |
| [`duckdata.data.house.disbursements.offices`](#duckdatadatahousedisbursementsoffices) | One row per office of a quarter and budget year: (`quarter`, `organization`). | 71,512 | `detail`, `summary`, `documents` |
| [`duckdata.data.house.disbursements.summary`](#duckdatadatahousedisbursementssummary) | One row per line of a summary CSV or to 2015 Q4 of a book's summaries: (`quarter`, `line_no`). | 295,407 | `summary`, `documents` |
| [`duckdata.data.house.disbursements.totals`](#duckdatadatahousedisbursementstotals) | One row per printed total: (`quarter`, `file_kind`, `line_no`). | 683,213 | `detail`, `summary`, `documents` |
| [`duckdata.data.house.disbursements.office_pages`](#duckdatadatahousedisbursementsoffice_pages) | One row per page and office on it: (`document_id`, `page_no`, `organization`). | 272,645 | `documents` |
| [`duckdata.data.house.disbursements.parses`](#duckdatadatahousedisbursementsparses) | One row per PDF, how it was read: `document_id`. | 73 | `documents` |
| [`duckdata.data.house.disbursements.allowances`](#duckdatadatahousedisbursementsallowances) | One row per Member or vacant seat of a book's table: (`document_id`, `line_no`). | 30,936 | `documents` |
| [`duckdata.data.house.disbursements.accountability`](#duckdatadatahousedisbursementsaccountability) | One row per statement: (`document_id`, `period_quarter`). | 71 | `documents` |
| [`duckdata.data.house.disbursements.appropriations`](#duckdatadatahousedisbursementsappropriations) | One row per appropriation and its years, of a statement: (`document_id`, `line_no`). | 3,515 | `documents` |
| [`duckdata.data.house.disbursements.general_fund_receipts`](#duckdatadatahousedisbursementsgeneral_fund_receipts) | One row per receipt of a statement: (`document_id`, `line_no`). | 284 | `documents` |
| [`duckdata.data.house.disbursements.mass_communications`](#duckdatadatahousedisbursementsmass_communications) | One row per Member, kind and table: (`document_id`, `line_no`). | 58,674 | `documents` |
| [`duckdata.data.house.disbursements.excluded_payees`](#duckdatadatahousedisbursementsexcluded_payees) | One row per name listed: (`document_id`, `line_no`). | 165 | `documents` |
| [`duckdata.data.house.disbursements.employee_index`](#duckdatadatahousedisbursementsemployee_index) | One row per name and page given: (`document_id`, `line_no`). | 995,612 | `documents` |
| [`duckdata.data.house.disbursements.table_parses`](#duckdatadatahousedisbursementstable_parses) | One row per PDF and table, how it was read: (`document_id`, `table_name`). | 511 | `documents` |
| [`duckdata.data.house.disbursements.files`](#duckdatadatahousedisbursementsfiles) | One row per file offered: (`quarter`, `kind`). | 159 | `files` |
| [`duckdata.data.house.disbursements.documents`](#duckdatadatahousedisbursementsdocuments) | One row per PDF: `document_id`. | 73 | `documents` |
| [`duckdata.data.house.disbursements.pages`](#duckdatadatahousedisbursementspages) | One row per page of a PDF: (`document_id`, `page_no`). | 210,969 | `documents` |

| All tables | |
|---|---|
| Rebuilt | `documents` and `pages` by PDF; `files` whole; `table_parses` and the seven tables it checks whole and together; the others by quarter and together. |
| Presence | "Always" is a not-null constraint; else the rows that have a value. 1,950,764 rows of `transactions` are of 2022 Q4 or later, when the CSVs gained six columns. |
| Row order | Not guaranteed: use `order by`. |
| Lineage columns | `dd_effective_date`, `dd_as_at_date`, `dd_sourced_at` end every table, as in raw: [ARCHITECTURE.md](../../../dev/ARCHITECTURE.md#lineage). |

## `duckdata.data.house.disbursements.transactions`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `quarter` | varchar | Always. | Calendar quarter of the report, as 2026Q3. |
| `quarter_start` | date | Always. | First day of quarter, for date arithmetic and charts. |
| `line_no` | integer | Always. | Place of the row in the CSV from 1, its header apart; to 2015Q4 among the lines, summary lines and totals of the book. It has gaps. |
| `organization` | varchar | Always. | Office under one budget year, as sent: 2026 HON. ADAM SMITH, FISCAL YEAR 2026 CLERK OF THE HOUSE. Has its commas until 2015Q4. |
| `office_name` | varchar | Always. | organization without its year, single-spaced: groups an office over budget years. Spellings vary. |
| `budget_year` | integer | Always. | Budget year charged, from organization. Late bills are charged to earlier years than that of the quarter. |
| `budget_year_type` | varchar | 7,152,274. | legislative (January 3 to January 2) or fiscal (from October 1). Null before 2022Q4 where organization does not tell: neither HON. nor FISCAL YEAR. |
| `organization_code` | varchar | 1,848,707. | Code of the office: LA04JOM is Louisiana 4 and three characters. Null before 2022Q4 and on rows without one, mostly government contributions. |
| `member_name` | varchar | 5,922,970. | Member whose office it is: office_name after HON. Null for every other office, caucuses and vacant seats (18TH DISTRICT OF TEXAS) included. |
| `coded_district` | varchar | 1,567,985. | State and district in the code of a Member's or vacant seat's office: LA04, 00 at large, AQ American Samoa. Often a former district until 2025Q2: do not join on it before 2025Q3. Null for other offices and before 2022Q4. |
| `appropriation` | varchar | 7,412,430. | Heading of the book the row is under, as MEMBERS REPRESENTATIONAL ALLOW: the fund it is paid from. Spellings change. Six books leave headings out, put back here: repair marks those rows. Null on the few rows from 2016Q1 not found in the book. |
| `program` | varchar | Always. | Program charged, single-spaced: OFFICIAL EXPENSES OF MEMBERS, INTERN ALLOWANCES. |
| `program_code` | varchar | 1,950,764. | Code of program, as OTHER. Null before 2022Q4. |
| `object_class` | varchar | Always. | Kind of spending, one of 14, single-spaced: TRAVEL, RENT COMMUNICATION UTILITIES (without the commas of the book). |
| `object_class_code` | varchar | 1,950,764. | Two-digit federal object class: 11 pay, 21 travel. FRANKED MAIL shares 23 with rent. Null before 2022Q4. |
| `object_code` | varchar | 1,950,764. | Four-digit budget object code of the House, finer than object_class_code. Null before 2022Q4. |
| `description` | varchar | 7,412,460. | What was bought, from the object code; in pay the job title, with (OTHER COMPENSATION) or (OVERTIME). Null on 5 rows. |
| `transaction_date` | date | 6,312,528. | Day the entry was made in the House's system. Null on nearly all pay. The book prints no year: until 2015Q4 it is that of the quarter, and null on 17 rows of another month. |
| `transaction_code` | varchar | 6,606,475. | AP, AR or GL; null on pay before 2022Q4, GL after. Until 2010Q3 one of 31 older codes, as P1 or HV. |
| `transaction_code_name` | varchar | 6,605,444. | Accounts Payable, Accounts Receivable or General Ledger; of an older code, what the House says replaced it. Null for IV, JV, P3 and VS, of which it says nothing. |
| `voucher_no` | varchar | 6,312,686. | Voucher or document number. A GL charge's first letters say what for: EMS telecommunications, FLG flags. The book pads a number with zeros to 8 digits. |
| `payee_name` | varchar | 6,497,721. | Who was paid: a vendor, an employee (last name first), a Member. Single-spaced, a space for a comma: SMITH JOHN A. Null on internal GL charges. |
| `payee_printed` | varchar | 6,497,688. | payee_name as the book prints it, a comma after the last name: SMITH, JOHN A. Until 2010Q3 DO is the payee of the line above, filled in but on 10 rows. Null where payee_name or page_no is. |
| `card_merchant` | varchar | 562,563. | Merchant of a House card purchase, where payee_name adds one to CITI PCARD or CITIBANK. Cut short by the source. |
| `vendor_id` | varchar | 1,057,468. | House's number of the payee, zeros in front dropped; MEM, state, district and letters for a Member. Null for employees and before 2022Q4. 33707 is Citibank. |
| `service_start_date` | date | 7,408,362. | First day the goods or services are for. Until 2015Q4 two digits of the year are printed: 70 to 99 are read as 19xx, all others as 20xx. |
| `service_end_date` | date | 7,408,360. | Last day they are for; can be years ahead, or before the start, as sent. |
| `amount_usd` | decimal(18,2) | Always. | Dollars charged to the office; below zero for a refund or correction. |
| `repair` | varchar | 40,608. | What the build mended in the row: cells_shifted (a comma in the payee had split it), century (a service date sent with the year 0026, 1818 or 3019) or appropriation_inferred (the book leaves the heading out and prints the row under the one before: appropriation is told by program or office). Several stand with a comma between. Null where nothing. |
| `file_name` | varchar | Always. | File the row is from, a CSV or to 2015Q4 the book; joins files, which has its address. |
| `document_id` | varchar | Always. | Book that prints the row; joins documents, pages and, with organization, office_pages. |
| `page_no` | integer | 7,412,430. | Page of the book's PDF, from 1, that prints the row; joins pages. Null where appropriation is. |

## `duckdata.data.house.disbursements.offices`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `quarter` | varchar | Always. | Calendar quarter of the report, as 2026Q3. |
| `quarter_start` | date | Always. | First day of quarter, for date arithmetic and charts. |
| `organization` | varchar | Always. | Office under one budget year, as sent: 2026 HON. ADAM SMITH, FISCAL YEAR 2026 CLERK OF THE HOUSE. Has its commas until 2015Q4. |
| `office_name` | varchar | Always. | organization without its year, single-spaced: groups an office over budget years. Spellings vary. |
| `budget_year` | integer | Always. | Budget year charged, from organization. Late bills are charged to earlier years than that of the quarter. |
| `budget_year_type` | varchar | 68,241. | legislative (January 3 to January 2) or fiscal (from October 1). Null before 2022Q4 where organization does not tell: neither HON. nor FISCAL YEAR. |
| `organization_codes` | varchar[] | Always. | Codes its transactions carry: one, two for the 2023 Speaker. Empty before 2022Q4 and where none has one. |
| `member_name` | varchar | 59,198. | Member whose office it is: office_name after HON. Null for every other office, caucuses and vacant seats (18TH DISTRICT OF TEXAS) included. |
| `bioguide_id` | varchar | 59,034. | [Bioguide ID](../members/bioguide_ids.md) of that Member, [found by name and budget year](offices_and_members.md#joining-a-member-to-other-datasets). Null where two Members have the name, or nobody: 164. |
| `coded_district` | varchar | 13,834. | State and district in the code of a Member's or vacant seat's office: LA04, 00 at large, AQ American Samoa. Often a former district until 2025Q2: do not join on it before 2025Q3. Null for other offices and before 2022Q4. |
| `transaction_count` | integer | Always. | Rows of transactions; 0 where only the summary has the office. |
| `amount_usd` | decimal(18,2) | 71,253. | Sum of its transactions, in dollars; equal to its printed total but where parses says otherwise. Null where it has none. |
| `summary_amount_usd` | decimal(18,2) | 36,834. | Sum of its rows of summary. Null where the summary leaves the office out; differs from amount_usd in a few. |
| `document_id` | varchar | Always. | Book that prints the office; joins documents and pages. |

## `duckdata.data.house.disbursements.summary`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `quarter` | varchar | Always. | Calendar quarter of the report, as 2026Q3. |
| `quarter_start` | date | Always. | First day of quarter, for date arithmetic and charts. |
| `line_no` | integer | Always. | Place of the row in the CSV from 1, its header apart; to 2015Q4 among the lines, summary lines and totals of the book. It has gaps. |
| `organization` | varchar | Always. | Office under one budget year, as sent: 2026 HON. ADAM SMITH, FISCAL YEAR 2026 CLERK OF THE HOUSE. Has its commas until 2015Q4. |
| `office_name` | varchar | Always. | organization without its year, single-spaced: groups an office over budget years. Spellings vary. |
| `budget_year` | integer | Always. | Budget year charged, from organization. Late bills are charged to earlier years than that of the quarter. |
| `budget_year_type` | varchar | 284,692. | legislative (January 3 to January 2) or fiscal (from October 1). Null before 2022Q4 where organization does not tell: neither HON. nor FISCAL YEAR. |
| `member_name` | varchar | 257,187. | Member whose office it is: office_name after HON. Null for every other office, caucuses and vacant seats (18TH DISTRICT OF TEXAS) included. |
| `appropriation` | varchar | 295,379. | Heading of the book the row is under, as MEMBERS REPRESENTATIONAL ALLOW: the fund it is paid from. Spellings change. Six books leave headings out, put back here: repair marks those rows. Null on the few rows from 2016Q1 not found in the book. |
| `program` | varchar | 295,397. | Program charged, single-spaced: OFFICIAL EXPENSES OF MEMBERS, INTERN ALLOWANCES. Null on 10 rows until 2010Q3, where the book prints none. |
| `object_class` | varchar | Always. | Kind of spending, one of 14, single-spaced: TRAVEL, RENT COMMUNICATION UTILITIES (without the commas of the book). |
| `amount_usd` | decimal(18,2) | Always. | Spent in the quarter, in dollars. |
| `ytd_amount_usd` | decimal(18,2) | Always. | Spent of the budget year to the end of the quarter, in dollars. |
| `repair` | varchar | 1,951. Null for others. | `appropriation_inferred`, as in `transactions`: the book leaves the heading out and prints the row under the one before, so the build tells `appropriation` by program or office. |
| `file_name` | varchar | Always. | File the row is from, a CSV or to 2015Q4 the book; joins files, which has its address. |
| `document_id` | varchar | Always. | Book that prints the row; joins documents and pages. |
| `page_no` | integer | 295,379. | Page of the book's PDF, from 1, that prints the row; joins pages. Null where appropriation is. |

## `duckdata.data.house.disbursements.totals`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `quarter` | varchar | Always. | Calendar quarter of the report, as 2026Q3. |
| `quarter_start` | date | Always. | First day of quarter, for date arithmetic and charts. |
| `file_kind` | varchar | Always. | CSV the total is printed in: detail or summary. Until 2015Q4 the part of the office in the book: its lines or the summary before them. |
| `line_no` | integer | Always. | Place of the row in the CSV from 1, its header apart; to 2015Q4 among the lines, summary lines and totals of the book. It has gaps. |
| `organization` | varchar | Always. | Office under one budget year, as sent: 2026 HON. ADAM SMITH, FISCAL YEAR 2026 CLERK OF THE HOUSE. Has its commas until 2015Q4. |
| `office_name` | varchar | Always. | organization without its year, single-spaced: groups an office over budget years. Spellings vary. |
| `total_of` | varchar | Always. | What it adds up: object_class (within a program, detail only), program or office. |
| `appropriation` | varchar | 683,156. | Heading of the book the row is under, as MEMBERS REPRESENTATIONAL ALLOW: the fund it is paid from. Spellings change. Six books leave headings out, put back here: repair marks those rows. Null on the few rows from 2016Q1 not found in the book. |
| `program` | varchar | 547,900. | Program added up, single-spaced; null for an office. |
| `object_class` | varchar | 401,021. | Kind of spending added up, single-spaced; null for a program or an office. |
| `amount_usd` | decimal(18,2) | Always. | Total of the quarter, in dollars. |
| `ytd_amount_usd` | decimal(18,2) | 105,162. | Total of the budget year to the end of the quarter; null where file_kind is detail. |
| `repair` | varchar | 4,154. Null for others. | `appropriation_inferred`, as in `transactions`: the book leaves the heading out and prints the row under the one before, so the build tells `appropriation` by program or office. |
| `file_name` | varchar | Always. | File the row is from, a CSV or to 2015Q4 the book; joins files, which has its address. |
| `document_id` | varchar | Always. | Book that prints the row; joins documents and pages. |
| `page_no` | integer | 683,156. | Page of the book's PDF, from 1, that prints the row; joins pages. Null where appropriation is. |

## `duckdata.data.house.disbursements.office_pages`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | Book, as 2026Q3/single_volume; joins documents and pages. |
| `page_no` | integer | Always. | Page of the PDF from 1, not the number printed on it; joins pages. |
| `quarter` | varchar | Always. | Calendar quarter of the report, as 2026Q3. |
| `organization` | varchar | Always. | Office under one budget year, as sent: 2026 HON. ADAM SMITH, FISCAL YEAR 2026 CLERK OF THE HOUSE. |

## `duckdata.data.house.disbursements.parses`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | PDF, as 2012Q3/single_volume; joins documents and pages. |
| `quarter` | varchar | Always. | Calendar quarter of the report, as 2026Q3. |
| `parse_status` | varchar | Always. | `parsed` (every line read, every sum right), `checks_failed` (every line read, a sum off: see `unreconciled`), `parsed_with_gaps` (see `unread_lines`), `unparsed_layout` (no line found) or `part_of_book` (a volume, not read). |
| `first_page` | integer | 69. | First page of the PDF with offices, from 1; null, as all counts, for a PDF not read. |
| `last_page` | integer | 69. | Last page of the PDF with offices. The tables after them: table_parses. |
| `transaction_count` | integer | 69. | Lines of payments read. |
| `summary_count` | integer | 69. | Lines of summaries read. |
| `total_count` | integer | 69. | Totals read. |
| `office_count` | integer | 69. | Offices with transactions. |
| `offices_reconciled` | integer | 69. | Of those, the offices whose transactions add up to every total printed for them, their programs and object classes. |
| `sums_checked` | integer | 69. | Sums compared with the printed totals: of each office, program and object class of transactions and summary. |
| `sums_reconciled` | integer | 69. | Of those, the ones equal to the cent. |
| `unreconciled` | varchar[] | Always. | Each of the others, with both figures. Empty if none. |
| `unread_lines` | varchar[] | Always. | Page and text of each line among the offices that could not be read. Empty if none. |
| `csv_row_count` | integer | 43. | Rows of transactions, summary and totals the quarter's CSVs gave. Null until 2015Q4 and for a volume. |
| `csv_rows_located` | integer | 43. | Of those, the rows found as one line of the book, which have a page_no. |

## `duckdata.data.house.disbursements.allowances`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `quarter` | varchar | Always. | Calendar quarter of the book, as 2026Q3. |
| `line_no` | integer | Always. | Place of the row among those of the PDF, from 1. |
| `allowance_year` | integer | Always. | Legislative year of the allowance, January 3 to January 2. |
| `period_quarter` | varchar | Always. | Calendar quarter the amount is of: before quarter for an amended table, in 2017Q4 that of 2017Q3, in 2017Q3 four rows of the year 2016, given here as 2016Q4. |
| `is_current` | boolean | Always. | Whether no later book amends this Member's amount of the quarter. |
| `member_name` | varchar | Always. | Member as printed: Bishop, Sanford D. Jr. A vacant seat is 20th District of Florida; 2017Q2 has three caucuses. |
| `bioguide_id` | varchar | 30,782. | [Bioguide ID](../members/bioguide_ids.md) of that Member, [found by name, state and year](offices_and_members.md#joining-a-member-to-other-datasets). Null for a vacant seat or a caucus (125), and where nobody or more than one fits (29). |
| `state` | varchar | Always. | Postal code of the state or territory; AA for a caucus. AS and MP where the book has AQ and NMI. |
| `district` | varchar | Always. | District as two digits, 00 at large; CM for a caucus. Misprinted in 2014 for Shuster (PA 01, not 09) and Gowdy (SC 06, not 04). |
| `amount_usd` | decimal(18,2) | Always. | Allowance, in dollars. |
| `organization` | varchar | 30,563. | The Member's office of that budget year; with quarter joins offices and transactions. Matched by name: null where not exactly one office of the quarter has it, as for a vacant seat. |
| `document_id` | varchar | Always. | PDF that prints it, as 2026Q3/single_volume; joins documents and pages. |
| `page_no` | integer | Always. | Page of the PDF, from 1; joins pages. |

## `duckdata.data.house.disbursements.accountability`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `quarter` | varchar | Always. | Calendar quarter of the book, as 2026Q3. |
| `period_quarter` | varchar | Always. | Calendar quarter the statement is of: not that of the book where it corrects or repeats the one before. |
| `period_start` | date | Always. | First day of the period as printed. |
| `period_end` | date | Always. | Last day of the period as printed. |
| `is_current` | boolean | Always. | Whether no later book prints the statement of this quarter again. |
| `opening_balance_usd` | decimal(18,2) | Always. | Unexpended balance at the start of the period, in dollars. |
| `appropriations_usd` | decimal(18,2) | Always. | Appropriated in the period, in dollars, less what was transferred or taken back: can be below zero. |
| `receipts_usd` | decimal(18,2) | Always. | Received for the general fund of the Treasury, Members' gifts of salary among it, in dollars. |
| `available_usd` | decimal(18,2) | Always. | Total funds available, in dollars: the three before together, misprinted in 2015Q3 and 2016Q2. |
| `disbursements_usd` | decimal(18,2) | Always. | Disbursements for salaries and expenses and canceled checks, in dollars. |
| `architect_usd` | decimal(18,2) | 4. | Transferred to the Architect of the Capitol, in dollars. Null where the statement has no such line. |
| `lapsed_usd` | decimal(18,2) | 29. | Lapsed appropriations given back to the Treasury, in dollars. Null where the statement has no such line. |
| `deposited_usd` | decimal(18,2) | Always. | Receipts deposited in the general fund, in dollars. |
| `total_disbursed_usd` | decimal(18,2) | Always. | Total funds disbursed, in dollars: the four before together. |
| `closing_balance_usd` | decimal(18,2) | Always. | Unexpended balance at the end of the period, in dollars. |
| `document_id` | varchar | Always. | PDF that prints it, as 2026Q3/single_volume; joins documents and pages. |
| `page_no` | integer | Always. | Page of the PDF, from 1; joins pages. |

## `duckdata.data.house.disbursements.appropriations`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `quarter` | varchar | Always. | Calendar quarter of the book, as 2026Q3. |
| `period_quarter` | varchar | Always. | Calendar quarter the summary is of: not that of the book where it corrects or repeats the one before. |
| `line_no` | integer | Always. | Place of the row among those of the PDF, from 1. |
| `is_current` | boolean | Always. | Whether no later book prints the summary of this quarter again. |
| `appropriation` | varchar | Always. | Appropriation or fund, as printed: Members' Representational Allowance. Names change a little over the years. Two are printed Intern Allowance: here the one they stand under follows, as in Intern Allowance-House Leadership Offices. |
| `available_years` | varchar | 3,263. | Fiscal years it can be spent for: 2026, 2026/2027 or no year. Null where none is printed. |
| `opening_balance_usd` | decimal(18,2) | Always. | Balance before, in dollars. |
| `transfers_usd` | decimal(18,2) | 3,342. | Appropriated or moved in, in dollars; below zero for what left. Turned to this sign until 2011Q1, which prints what left above zero. Null where the cell is blank. |
| `net_disbursements_usd` | decimal(18,2) | 3,467. | Spent, in dollars, less what a revolving fund took in: below zero if that was more. From 2013Q4 also counts a balance that lapsed, until then in transfers_usd. Null where the cell is blank. |
| `closing_balance_usd` | decimal(18,2) | Always. | Balance after, in dollars. |
| `document_id` | varchar | Always. | PDF that prints it, as 2026Q3/single_volume; joins documents and pages. |
| `page_no` | integer | Always. | Page of the PDF, from 1; joins pages. |

## `duckdata.data.house.disbursements.general_fund_receipts`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `quarter` | varchar | Always. | Calendar quarter of the book, as 2026Q3. |
| `period_quarter` | varchar | Always. | Calendar quarter the receipts are of: not that of the book where it corrects or repeats the one before. |
| `line_no` | integer | Always. | Place of the row among those of the PDF, from 1. |
| `is_current` | boolean | Always. | Whether no later book prints the receipts of this quarter again. |
| `kind` | varchar | Always. | miscellaneous (one row a quarter) or gift (a Member's gift to reduce the public debt). |
| `member_name` | varchar | 213. | Who gave, as printed: Stefanik, Elise M. Spellings vary. Null but for a gift, and for one of 2022Q4 without a name. |
| `amount_usd` | decimal(18,2) | Always. | Received, in dollars. |
| `document_id` | varchar | Always. | PDF that prints it, as 2026Q3/single_volume; joins documents and pages. |
| `page_no` | integer | Always. | Page of the PDF, from 1; joins pages. |

## `duckdata.data.house.disbursements.mass_communications`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `quarter` | varchar | Always. | Calendar quarter of the book, as 2026Q3. |
| `period_quarter` | varchar | Always. | Calendar quarter the messages were sent in: before quarter for an amended row, back to 2009Q1. |
| `period_start` | date | Always. | First day of the period as printed. |
| `period_end` | date | Always. | Last day of the period as printed; January 2 for a fourth quarter. |
| `line_no` | integer | Always. | Place of the row among those of the PDF, from 1. |
| `is_current` | boolean | Always. | Whether no later book amends this Member's row of the period and kind. |
| `kind` | varchar | Always. | mailings (by post), communications (telephone, text, e-mail, internet) or both, the one table until 2011Q1. |
| `member_name` | varchar | Always. | Member as printed, without Honorable: typed by hand, so spellings vary. Two are Rogers, Mike until 2014Q4. |
| `state` | varchar | 56,029. | State of the Member, from allowances of the period by name. Null where not exactly one name there is the same. |
| `district` | varchar | 56,029. | District of the Member, two digits, found as state. |
| `pieces` | bigint | 58,671. | Pieces or messages sent; 0 for none. Null on 3 rows with the cell blank. |
| `pieces_per_address` | decimal(18,4) | Always. | Pieces for each address of the district, as printed. |
| `cost_usd` | decimal(18,2) | 58,672. | Cost in dollars, printing and production with it. Null on 2 rows with the cell blank. |
| `cost_per_address_usd` | decimal(18,4) | Always. | Cost for each address of the district, in dollars, as printed. |
| `document_id` | varchar | Always. | PDF that prints it, as 2026Q3/single_volume; joins documents and pages. |
| `page_no` | integer | Always. | Page of the PDF, from 1; joins pages. |

## `duckdata.data.house.disbursements.excluded_payees`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `quarter` | varchar | Always. | Calendar quarter of the book with the list, as 2026Q3. |
| `line_no` | integer | Always. | Place of the name in the list, from 1. |
| `period_quarter` | varchar | Always. | Calendar quarter whose book left the name out. |
| `payee_name` | varchar | Always. | Name as printed; can repeat in a list. |
| `document_id` | varchar | Always. | PDF that prints it, as 2026Q3/single_volume; joins documents and pages. |
| `page_no` | integer | Always. | Page of the PDF, from 1; joins pages. |

## `duckdata.data.house.disbursements.employee_index`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `quarter` | varchar | Always. | Calendar quarter of the book, as 2026Q3. |
| `line_no` | integer | Always. | Place of the row among those of the PDF, from 1. |
| `entry_no` | integer | Always. | Place of the name in the index, from 1: the same on each row of an entry. |
| `employee_name` | varchar | Always. | Name as printed, last name first: SMITH, JOHN A. Without the dot of a last initial, lost in the leader dots. |
| `cited_printed_page` | integer | Always. | Page the index gives: the number printed on it. |
| `cited_page_no` | integer | Always. | The same page as counted in the PDF, from 1; joins pages and office_pages. |
| `document_id` | varchar | Always. | PDF that prints it, as 2026Q3/single_volume; joins documents and pages. |
| `page_no` | integer | Always. | Page of the PDF the entry itself is on, from 1. |

## `duckdata.data.house.disbursements.table_parses`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | PDF, as 2026Q3/single_volume; joins documents and pages. |
| `quarter` | varchar | Always. | Calendar quarter of the PDF, as 2026Q3. |
| `table_name` | varchar | Always. | Table of this schema the rows are in, as allowances. |
| `parse_status` | varchar | Always. | `parsed` (every line read, every check passed), `checks_failed` (see `failed_checks`), `parsed_with_gaps` (see `unread_lines`), `not_printed` (the book has no such table) or `part_of_book` (not read: a volume repeats the whole book). |
| `first_page` | integer | 471. | First page of the PDF with the table, from 1; null if not read or printed. |
| `last_page` | integer | 471. | Last page of the PDF with the table. |
| `row_count` | integer | 486. | Rows read, the totals left out of the table among them; 0 for a list that says it is empty. Null if not read. |
| `checks_made` | integer | 486. | Sums compared with printed ones; for allowances whether all 441 seats are there, for mail whether the averages agree, for the index whether a page has the name. 0 where the book gives nothing to check. |
| `checks_passed` | integer | 486. | Of those, the ones that held. |
| `failed_checks` | varchar[] | Always. | Each of the others, with both figures. Empty if none. |
| `unread_lines` | varchar[] | Always. | Page and text of each line of the table that could not be read. Empty if none. |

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
| `page_count` | integer | 73. | Pages of the PDF; null if it could not be read. |
| `text_page_count` | integer | 73. | Pages that have text. |
| `text_status` | varchar | Always. | text (every page has some), partial (the others are blank), none, unreadable or not_pdf. |

## `duckdata.data.house.disbursements.pages`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | PDF the page is of; joins documents, files and office_pages. |
| `page_no` | integer | Always. | Page of the PDF from 1, not the number printed on it. |
| `page_text` | varchar | Always. | Text of the page, a printed line a line; empty if it has none. |
