# Report of the Secretary of the Senate: clean tables data dictionary (`duckdata.data.senate.disbursements.*`)

Derivation, joins and checks: [clean_tables.md](clean_tables.md). Types from [V91](../../../../incubator/V91__data_senate_disbursements.sql), [V92](../../../../incubator/V92__data_senate_disbursements_lines.sql) and [V93](../../../../incubator/V93__data_senate_disbursements_mail.sql). Counts are of 2027-01-01. Those marked † grow while the scans land.

## Tables

| Table | Grain and key | Rows | Raw that feeds it (`duckdata.raw.senate.disbursements`) |
|---|---|---:|---|
| [`duckdata.data.senate.disbursements.reports`](#duckdatadatasenatedisbursementsreports) | One row per report: `report_id` | 221 | `packages`, `report_files` |
| [`duckdata.data.senate.disbursements.report_parts`](#duckdatadatasenatedisbursementsreport_parts) | One row per PDF: `document_id`; also `url` | 296 | `package_files`, `packages`, `report_files`, `documents` |
| [`duckdata.data.senate.disbursements.lines`](#duckdatadatasenatedisbursementslines) | One row per line with an amount: (`document_id`, `line_no`) | 1,265,875 | `documents` |
| [`duckdata.data.senate.disbursements.salaries`](#duckdatadatasenatedisbursementssalaries) | One row per line of pay: (`document_id`, `salary_no`) | 280,752 | `documents` |
| [`duckdata.data.senate.disbursements.accounts`](#duckdatadatasenatedisbursementsaccounts) | One row per balance sheet: (`document_id`, `account_no`) | 27,960 | `documents` |
| [`duckdata.data.senate.disbursements.account_expenses`](#duckdatadatasenatedisbursementsaccount_expenses) | One row per kind of expense on one: (`document_id`, `account_no`, `expense_no`) | 115,311 | `documents` |
| [`duckdata.data.senate.disbursements.appropriations`](#duckdatadatasenatedisbursementsappropriations) | One row per line of the summary in front: (`document_id`, `line_no`) | 2,781 | `documents` |
| [`duckdata.data.senate.disbursements.mail_allocations`](#duckdatadatasenatedisbursementsmail_allocations) | One row per office and quarter: (`document_id`, `line_no`) | 8,040 | `documents` |
| [`duckdata.data.senate.disbursements.parsed_documents`](#duckdatadatasenatedisbursementsparsed_documents) | One row per PDF that counts: `document_id` | 222 | `documents` |
| [`duckdata.data.senate.disbursements.pages`](#duckdatadatasenatedisbursementspages) | One row per page of a PDF: (`document_id`, `page_no`) | 176,041 † | `documents` |
| [`duckdata.data.senate.disbursements.documents`](#duckdatadatasenatedisbursementsdocuments) | One row per file landed: `document_id` | 10,312 † | `documents` |
| [`duckdata.data.senate.disbursements.scanned_pages`](#duckdatadatasenatedisbursementsscanned_pages) | One row per page text landed: `document_id`; also (`package_id`, `page_no`) | 10,178 † | `documents`, `package_files` |
| [`duckdata.data.senate.disbursements.scanned_words`](#duckdatadatasenatedisbursementsscanned_words) | One row per word: (`document_id`, `word_no`) | 6,614,825 † | `documents`, `package_files` |
| [`duckdata.data.senate.disbursements.scanned_layout`](#duckdatadatasenatedisbursementsscanned_layout) | One row per box: (`document_id`, `box_no`) | 1,869,441 † | `documents`, `package_files` |
| [`duckdata.data.senate.disbursements.files`](#duckdatadatasenatedisbursementsfiles) | One row per file GPO records: `document_id`; also `url` | 114,868 | `package_files`, `documents` |
| [`duckdata.data.senate.disbursements.catalogue_fields`](#duckdatadatasenatedisbursementscatalogue_fields) | One row per value of a record: (`package_id`, `field_no`) | 39,994 | `packages` |
| [`duckdata.data.senate.disbursements.senate_documents`](#duckdatadatasenatedisbursementssenate_documents) | One row per PDF of a Senate document: `url`; also (`browse_path`, `browse_row_no`) | 26,158 | `senate_documents` |

| All tables | |
|---|---|
| Rebuilt | `documents`, `pages`, the three `scanned_` tables and the seven read off the reports take in the files landed since the last build. The other five are replaced whole, together. |
| Dollars | Columns in `_usd` are dollars of the day, to the cent, held as double: round a sum to 2 places before comparing it. |
| Presence | "Always" is a not-null constraint. |
| Row order | Not guaranteed: use `order by`. |
| Lineage columns | `dd_effective_date`, `dd_as_at_date`, `dd_sourced_at` end every table: [ARCHITECTURE.md](../../../dev/ARCHITECTURE.md#lineage). What they say here is in the last table. |

## `duckdata.data.senate.disbursements.reports`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `report_id` | varchar | Always. | The govinfo package to read it in: of its first volume, if it has two. `GPO-CDOC-119sdoc8`, `SERIALSET-01278_00_00-055-0054-0000`. The same in every build, unless GPO adds a signed report or a first volume. |
| `citation` | varchar | Always. | `S. Doc. 119-8`. **No key:** to 1905 two sessions of a Congress can share one, and nine are two reports each. Joins `senate_documents.citation`. |
| `congress` | integer | Always. | Congress it was sent to. |
| `session` | integer | Always. | Session of the Congress. 0 is a special session of the Senate, one report; two reports of the 67th Congress have 4. |
| `document_kind_code` | varchar | Always. | `SDOC` 155, `SMDOC` 63, `SEDOC` 2, `SRPT` 1. |
| `document_kind_name` | varchar | Always. | In the same order: `Senate Document`, `Senate Miscellaneous Document`, `Senate Executive Document`, `Senate Report`. |
| `document_no` | integer | Always. | Number in its series, which began anew each session to 1905 at least. |
| `title` | varchar | Always. | As GPO catalogues it; long for scans, with what the Senate did with it. |
| `report_kind` | varchar | Always. | `receipts and expenditures` 131, `property` 41, `contingent fund` 31, `staff` 13, `other` 4, `index` 1. Read from the title: [kinds](clean_tables.md#kinds). |
| `has_property` | boolean | Always. | Whether the title names a list of the property in the Secretary's hands. True on 47, 41 of them nothing else. |
| `period_start` | date | 217. Null where neither title nor report says. | First day covered. Ours where `period_basis` is `year ending` or `year`: [periods](clean_tables.md#periods). |
| `period_end` | date | 217: the same. | Last day covered; the day itself for a list of property. |
| `period_basis` | varchar | 217: the same. | How it is stated: `dates` 129, `day` 41, `year ending` 27, `year` 19, `month` 1. [What each means](clean_tables.md#periods). |
| `period_source` | varchar | 217: the same. | Where: `title` 192, `page 1` 20, `page 2` 4, `page 3` 1. |
| `issue_date` | date | Always. | GPO's date of issue. Read it with `issue_date_basis`. |
| `issue_date_basis` | varchar | Always. | `day` 165, `period end` 42, `year` 14. `year`: only the year is known, and the date is January 1. `period end`: the date is the last day covered, and may stand in for the day of issue. |
| `page_count` | integer | Null where it is no scan and a PDF has not landed. | Pages of its counted PDFs. |
| `package_count` | integer | Always. | govinfo packages that hold it or a part of it: 1, or 2 on 8 reports. |
| `details_url` | varchar | Always. | Its page on govinfo. |
| `senate_period` | varchar | 31. Null for reports before 2011. | Period as the Senate's page writes it. |
| `senate_details_url` | varchar | 31. Null for reports before 2011. | Link of the Senate's page to govinfo. |

## `duckdata.data.senate.disbursements.report_parts`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | File name of the PDF; joins `documents`, `pages` and `files`. |
| `report_id` | varchar | Always. | Joins `reports`. |
| `package_id` | varchar | Always. | govinfo package the file is in; joins `files` and `catalogue_fields`. |
| `edition` | varchar | Always. | `scan` 191, `signed report` 93, `congressional series` 12. The congressional series has second editions of seven signed reports. |
| `part_no` | integer | 83. | As GPO names it, 1 or 2. **Eight scans named 1 [hold both parts](clean_tables.md#rules).** |
| `is_counted` | boolean | Always. | True for the PDFs that together hold the report once. |
| `is_landed` | boolean | Always. | Whether the lake has the file, as GPO now records it. |
| `page_count` | integer | Null until the PDF has landed. | Pages of the PDF. |
| `scan_page_count` | integer | 191. Null if it is no scan. | Pages GPO has a machine-read text of. Equal to the pages of the PDF, which the build checks. |
| `scan_pages_landed` | integer | 191. Null if it is no scan. | Those of them in `scanned_pages`. |
| `text_status` | varchar | Null until it lands. | `text`: every page has some; `partial`: a blank page or more; `none`; `unreadable`. |
| `url` | varchar | Always. | The PDF on govinfo. |
| `bytes` | bigint | Always. | Size of the file. |
| `sha256` | varchar | Always. | Hash of the file, by GPO's record. |
| `serial_set_no` | varchar | 191. Null if it is no scan. | Volume of the Congressional Serial Set scanned: 12670-2. |
| `serial_set_title` | varchar | 191. Null if it is no scan. | That volume's title. |
| `package_title` | varchar | Always. | Title of the package. Another than `reports.title` in a second edition or volume. |
| `package_issue_date` | date | Always. | GPO's date of issue of this edition. |
| `senate_label` | varchar | 93: all signed reports. | Link on the Senate's page: Full Report, Part I or Part II. |
| `senate_file_size` | varchar | 93: the same. | Size as that page writes it, `6.3 MB`. |
| `cover_document_id` | varchar | 12: all of the congressional series. | GPO's web page for the PDF, in files. For the congressional series only. |
| `cover_text` | varchar | Null where `cover_document_id` is, and until it has landed. | What that page says: title page, period, day tabled. Not the report. |
| `catalogue_url` | varchar | Always. | The package's catalogue record (MODS), all in `catalogue_fields`. |

## `duckdata.data.senate.disbursements.lines`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | The PDF. Joins `parsed_documents`, `report_parts` and `pages`. |
| `line_no` | integer | Always. | Place in the PDF, from 1. `salaries` has numbers of its own. |
| `page_no` | integer | Always. | Page of the PDF, from 1: joins `pages`. Not the number printed on it. |
| `account_no` | integer | Always. | Joins `accounts`, with `document_id`. |
| `office` | varchar | Always. | `accounts.office`. |
| `funding_year` | varchar | Null where a resolution is named instead. | `accounts.funding_year`. |
| `expense_kind` | varchar | 97 nulls: no sum is printed below. They come to nothing in each account, but for 53 lines of S. Doc. 115-5, whose pages are bound out of order. | `Travel and Transportation of Persons`, `Other Contractual Services`, `Acquisition of Assets`, or `Net Payroll Expenses`: [classes of pay](clean_tables.md#pay-is-there-twice). |
| `document_number` | varchar | Null for classes of pay, and on 15 payments with nothing printed above them to go by. | Number of the voucher or payment: [forms](accounts_and_categories.md#document-numbers). Filled in on the further lines of a document, where the report leaves it blank. |
| `document_line_no` | integer | The same. | Line of that document, from 1. Only 1 has number, days and payee in print. |
| `posted_date` | date | The same. | Day it was entered in the books. |
| `payee` | varchar | Null for classes of pay and on 54 payments: [without a name](payees_and_pay.md#payments-without-a-name). | As printed, a name broken over two lines put together. No identifier. |
| `service_start` | date | Null where not printed. | First day of the service, journey or subscription. As printed: [some years are misprints](reading_the_report.md#dates). |
| `service_end` | date | Null where not printed. | Last day of it. 2101-12-31 and the like stand for no end. |
| `description` | varchar | Null where not printed. | The [label](accounts_and_categories.md#descriptions) of the payment, or the class of pay. |
| `detail` | varchar | Null where nothing follows. | What is printed below the line without an amount: mostly the route of a journey. |
| `amount_usd` | double | Always. | Positive is spent, negative a refund or correction. |

## `duckdata.data.senate.disbursements.salaries`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | The PDF. Joins `parsed_documents`, `report_parts` and `pages`. |
| `salary_no` | integer | Always. | Place in the PDF among the salaries, from 1. |
| `page_no` | integer | Always. | Page of the PDF, from 1: joins `pages`. Not the number printed on it. |
| `account_no` | integer | Always. | Joins `accounts`, with `document_id`. |
| `office` | varchar | Always. | `accounts.office`. |
| `funding_year` | varchar | Null where a resolution is named instead. | `accounts.funding_year`. |
| `period_start` | date | Always. | First day of the half-year, from the balance sheet. |
| `period_end` | date | Always. | Last day of it. |
| `employee` | varchar | 30 nulls, where pay has a label and no name. | `LAST, FIRST MIDDLE`, as printed. Two people of one name cannot be told apart. |
| `position` | varchar | 39 nulls. | Title, without the days. Free text of each office. |
| `days_worked` | varchar | 104,314. Null where the title has no days. | The part of the half-year it is for, as printed: `FROM DEC. 16`, `TO JAN. 3 AND FROM FEB. 1`. Some are lists of days. |
| `amount_usd` | double | Always. | Pay of the half-year or of those days. [Not a salary](payees_and_pay.md#staff-pay). |

## `duckdata.data.senate.disbursements.accounts`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | The PDF. Joins `parsed_documents`, `report_parts` and `pages`. |
| `account_no` | integer | Always. | Place in the PDF, from 1. Ours: the Senate numbers none. |
| `page_no` | integer | Always. | Page of the PDF, from 1: joins `pages`. Not the number printed on it. |
| `period_start` | date | Always. | First day of the half-year: that of the report. |
| `period_end` | date | Always. | Last day of it: that of the report. |
| `sheet_period_end` | date | Always. | Last day as the sheet prints it. Another than `period_end` on three sheets of S. Doc. 116-14, which have April 30, 2020, a misprint. |
| `office` | varchar | Always. | Heading of the sheet: a Senator, committee, officer, fund or item. [Names change](offices_and_senators.md#how-an-office-is-named). |
| `appropriation_no` | varchar | Always. | [Four digits](accounts_and_categories.md#appropriations). Joins `appropriations`, with `document_id`. Ours, by the title: the sheets print no number. |
| `appropriation` | varchar | Always. | Appropriation it is paid from, as the sheet names it. |
| `funding_year` | varchar | 2,684 nulls: a resolution is named instead. | Year or years the money is of: `2026`, `2026-2028`, `1115`, `X (REVOLVING)`. [Labels](accounts_and_categories.md#funding-years). |
| `first_funding_year` | integer | 3,363 nulls: money without a year, or by resolution. | First fiscal year of it. |
| `last_funding_year` | integer | The same. | Last of it: the same year for money of one year. |
| `funding_title` | varchar | 2,777. Null where a funding year is named alone. | What committees have in its place: `S.RES. 94C (119TH)`, `ARMED SERVICES - S.RES. 73C (111TH)`, `COMMITTEE ON ETHICS - FY 2013`. [Taking it apart](offices_and_senators.md#committees). |
| `authorization_usd` | double | Always. | The year's allotment. |
| `supplementals_usd` | double | Always. | Added since. |
| `transfers_usd` | double | Always. | Moved in or out. |
| `rescissions_usd` | double | 4 nulls, left blank in print. | Rescinded or withdrawn. |
| `available_usd` | double | Always. | Net funds available: the sum of the four, as printed. |
| `net_expenditures_usd` | double | Always. | Of the period. **Negative is spent,** except on some sheets of the [pay of Members](accounts_and_categories.md#signs) to 2014. |
| `net_expenditures_to_date_usd` | double | Always. | Since the funding year began. |
| `unexpended_usd` | double | Always. | Balance left at `period_end`. |
| `line_count` | integer | Always. | Its rows in `lines`. |
| `salary_count` | integer | Always. | Its rows in `salaries`. |
| `salaries_usd` | double | Always. | Their sum. |
| `sheet_adds_up` | boolean | Always. | Whether the sheet's own rows come to its totals. False on one, a misprint of S. Doc. 113-22. |
| `lines_match` | boolean | 15,158 nulls: no lines and none expected. | Whether its lines come to each sum printed below them. [Checks](clean_tables.md#how-the-reading-is-checked). |
| `sheet_matches` | boolean | The same. | Whether those sums are the figures of the sheet. |
| `salaries_match` | boolean | 21,666 nulls: no people. | Whether its people come to the classes of pay they belong to. |

## `duckdata.data.senate.disbursements.account_expenses`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | The PDF. Joins `parsed_documents`, `report_parts` and `pages`. |
| `account_no` | integer | Always. | Joins `accounts`, with `document_id`. |
| `expense_no` | integer | Always. | Place on the sheet, from 1. |
| `expense_kind` | varchar | Always. | [Kind of expense](accounts_and_categories.md#kinds-of-expense) as printed, with `and` for `&`. One kind can be twice on a sheet. |
| `net_expenditures_usd` | double | Null where blank, or where the sheet lacks the kind. | Of the period. Negative is spent, as in `accounts`. |
| `net_expenditures_to_date_usd` | double | The same. | Since the funding year began. |
| `printed_sum_usd` | double | Null where no lines are printed. | Sum below the lines. Positive is spent. |
| `printed_sum_page_no` | integer | The same. | Page of the PDF it is on. |
| `line_count` | integer | Always. | Lines above it. |
| `line_sum_usd` | double | The same. | What those come to. It differs from `printed_sum_usd` in 26 of 30,593. |

## `duckdata.data.senate.disbursements.appropriations`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | The PDF. Joins `parsed_documents`, `report_parts` and `pages`. |
| `line_no` | integer | Always. | Place in the summary, from 1. |
| `page_no` | integer | Always. | Page of the PDF, from 1: joins `pages`. Not the number printed on it. |
| `appropriation_no` | varchar | 27 nulls: the totals. | [Four digits](accounts_and_categories.md#appropriations). |
| `appropriation` | varchar | The same. | Title, as printed. |
| `funding_year` | varchar | Always. | `2026`, `2628` or `2026-2028`, `X` or `X (REVOLVING)`, or `TOTALS`. |
| `first_funding_year` | integer | 487 nulls: money without a year, and totals. | As in `accounts`. |
| `last_funding_year` | integer | The same. | As in `accounts`. |
| `is_total` | boolean | Always. | The line of totals: leave it out before adding up. S. Doc. 117-8, 117-10, 117-14 and 118-2 print none. |
| `available_usd` | double | Always. | Funds available when the half-year began. |
| `supplementals_usd` | double | Always. | Added in it. |
| `transfers_usd` | double | Always. | Moved in or out. |
| `rescissions_usd` | double | Always. | Rescinded or withdrawn. |
| `net_expenditures_usd` | double | Always. | Negative is spent. With [agency contributions](accounts_and_categories.md#agency-contributions), which no office has. |
| `receipts_usd` | double | 1,524 nulls: the summary has no such column. | Of the revolving funds. |
| `unexpended_usd` | double | Always. | Balance at the end: the sum of the others. |

## `duckdata.data.senate.disbursements.mail_allocations`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | The PDF. Joins `parsed_documents`, `report_parts` and `pages`. |
| `line_no` | integer | Always. | Place in the PDF among the lines of mail, from 1. |
| `page_no` | integer | Always. | Page of the PDF, from 1: joins `pages`. Not the number printed on it. |
| `quarter_end` | date | Always. | Last day of the quarter. A report has two quarters. |
| `office` | varchar | Always. | A Senator's surname, a committee or an officer. [Not always as in `accounts`](offices_and_senators.md#how-an-office-is-named). |
| `allocation_usd` | double | 6,552. Null if not a Senator. | Of the **whole fiscal year**, and there again in each quarter: never add quarters. |
| `pieces` | integer | Always. | Pieces of [mass mail](mail_allocations.md) sent in the quarter; mostly 0. |
| `pieces_per_capita` | double | 6,552: the same. | By inhabitant of the state, as printed. |
| `cost_usd` | double | Always. | Postage, paper and other operating expenses. |
| `cost_per_capita_usd` | double | 6,552: the same. | As printed. |

## `duckdata.data.senate.disbursements.parsed_documents`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | File name of a PDF that `report_parts.is_counted`. |
| `report_id` | varchar | Always. | Joins `reports`. |
| `parse_status` | varchar | Always. | `exact` 23, `differs` 8, `not parsed` 16 †, `not landed` 175 †, `failed` 0. [What each means](clean_tables.md#the-lines-of-a-report). |
| `status_note` | varchar | 15. Null for others. | Why it failed, or which pages are pictures, [typed by a person](clean_tables.md#pages-typed-by-hand), blank ones among them. |
| `parser_version` | integer | Always. | Version of our reader. |
| `sha256` | varchar | Always. | Hash of the file read. |
| `page_count` | integer | Null where the PDF has not landed. | Its pages. |
| `account_count` | integer | Always. | Its rows in `accounts`. 0 for a PDF that is not read, as all counts. |
| `line_count` | integer | Always. | Its rows in `lines`. |
| `salary_count` | integer | Always. | Its rows in `salaries`. |
| `sum_count` | integer | Always. | Sums printed below lines. |
| `matched_sum_count` | integer | Always. | Those equal to their lines, to the cent. |
| `summary_matches` | boolean | 27, all true. Null where no total is printed, and for scans. | Whether `appropriations` come to the printed total. |
| `unread_count` | integer | Always. | Lines of print that fit no column, 3 in all, and pages that are pictures and not typed yet: none. |
| `unread_text` | varchar | Null where there are none. | Each of them, after its page number. |

## `duckdata.data.senate.disbursements.pages`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | PDF the page is of; joins `report_parts`. |
| `page_no` | integer | Always. | Page of the PDF, from 1; not the number printed on it. |
| `page_text` | varchar | Always. | In the order of the file; '' for a page without text. |

## `duckdata.data.senate.disbursements.documents`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | File name on govinfo, or `report_secsen.htm`, the Senate's page. |
| `url` | varchar | Always. | Where the file is served. |
| `media_type` | varchar | Always. | `application/pdf`, `text/xml` or `text/html`. |
| `bytes` | bigint | Always. | Size of the file. |
| `sha256` | varchar | Always. | Hash of the file. |
| `page_count` | integer | Null if it is no PDF. | Pages of the PDF. |
| `text_page_count` | integer | Null if it is no PDF. | Those with text. |
| `text_status` | varchar | Always. | `text`: every page has some; `partial`; `none`; `unreadable`; `not_pdf`: a page text, a cover page or the Senate's own page. |

## `duckdata.data.senate.disbursements.scanned_pages`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | File the text is from; joins `files` and `scanned_words`. |
| `package_id` | varchar | Always. | govinfo package of the scan. |
| `pdf_document_id` | varchar | Always. | PDF of the scan; joins, with `page_no`, pages, and `report_parts`. |
| `page_no` | integer | Always. | Page of the PDF, from 1. |
| `page_text` | varchar | Always. | A line per line read, a blank one between blocks; '' if nothing was read. |
| `word_count` | integer | Always. | Words read; 0 for a blank page or one taken for a picture. |
| `mean_confidence` | double | Null where no word was read. | Mean of `scanned_words.confidence`, 0 to 1. |
| `width_px` | integer | Always. | Width of the page image. |
| `height_px` | integer | Always. | Height of the page image. |
| `ocr_software` | varchar | Always. | Program that read the page, with its version: ABBYY FineReader 11, Tesseract 4 or 5. |
| `ocr_date` | date | Null where the file does not say. | Day it was read. |
| `image_file` | varchar | Null where the file does not say. | Image it was read from, as the file names it. |

## `duckdata.data.senate.disbursements.scanned_words`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | File the word is from; joins `scanned_pages`. |
| `package_id` | varchar | Always. | govinfo package of the scan. |
| `page_no` | integer | Always. | Page of the PDF, from 1. |
| `word_no` | integer | Always. | Place of the word in the file, from 1: block by block, not row by row. |
| `line_box_no` | integer | Always. | Line it is in: `box_no` in `scanned_layout`. |
| `word` | varchar | Always. | As read, marks included. |
| `left_px` | integer | Always. | Left edge, from the left of the page. |
| `top_px` | integer | Always. | Top edge, from the top of the page. |
| `width_px` | integer | Always. | Width of the word. |
| `height_px` | integer | Always. | Height of the word. |
| `confidence` | double | Always. | How sure the software was, 0 to 1. [Not correctness](older_reports.md#how-good-the-text-is). |
| `style` | varchar | Null for plain. | `subscript`, `superscript`. |
| `hyphen_part` | integer | Null for a whole word. | 1 or 2: half of a word broken over two lines. |
| `whole_word` | varchar | The same. | The broken word put together. |
| `has_hyphen` | boolean | Always. | Whether a hyphen follows at the line's end; word is without it. |

## `duckdata.data.senate.disbursements.scanned_layout`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | File the box is from; joins `scanned_pages`. |
| `package_id` | varchar | Always. | govinfo package of the scan. |
| `page_no` | integer | Always. | Page of the PDF, from 1. |
| `box_no` | integer | Always. | Place of the box in the file, from 1; a box comes before those in it. |
| `parent_box_no` | integer | Null for the margins and the print space. | Box it is in. |
| `box_kind` | varchar | Always. | As [ALTO](https://www.loc.gov/standards/alto/) names it: `TextLine`, `TextBlock`, `ComposedBlock`, `GraphicalElement`, `Illustration`, `PrintSpace` and the four margins. |
| `block_type` | varchar | Null where not said. | As sent: `container`, `table`, `separatorsBox`. |
| `language` | varchar | Null where the file does not say. | Language the block was read in, `en-US`. |
| `left_px` | integer | Always. | Left edge, from the left of the page. |
| `top_px` | integer | Always. | Top edge, from the top of the page. |
| `width_px` | integer | Always. | Width of the box. |
| `height_px` | integer | Always. | Height of the box. |
| `polygon` | varchar | Null for a rectangle. | Corners of a block that is no rectangle, as sent. |

## `duckdata.data.senate.disbursements.files`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | File name, unique on govinfo. |
| `package_id` | varchar | Always. | govinfo package it is in. |
| `file_kind` | varchar | Always. | `page text` 57,280, `page thumbnail` 57,280, `pdf` 296, `cover page` 12. |
| `page_no` | integer | 114,560. Null for a PDF and a cover page. | Page of the PDF, from 1: the rank of the image's number in the package. |
| `volume_image_no` | integer | 114,560. Null as `page_no` is. | Number of the page's image in the bound volume. |
| `url` | varchar | Always. | The file on govinfo. |
| `media_type` | varchar | Always. | `application/pdf`, `text/html`, `text/xml` or `image/gif`. |
| `bytes` | bigint | Always. | Size of the file. |
| `sha256` | varchar | Always. | Hash of the file, as GPO states it. |
| `format_code` | varchar | Always. | [PRONOM](https://www.nationalarchives.gov.uk/PRONOM/) key: `fmt/101` 57,280, `fmt/4` 57,280, `fmt/477` 191, `fmt/20` 84, `fmt/276` 19, `fmt/96` 12, `fmt/18` 2. |
| `format_name` | varchar | Always. | The format in words. |
| `signer` | varchar | 296. Null for a file without a signature, all but PDFs. | Who signed the file. |
| `gpo_object_id` | varchar | Always. | GPO's id of this version of the file. |
| `is_landed` | boolean | Always. | Whether the lake has the file, as GPO now records it. |

## `duckdata.data.senate.disbursements.catalogue_fields`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `package_id` | varchar | Always. | govinfo package; joins `report_parts` and files. |
| `field_no` | integer | Always. | Place of the value in the record, from 1. |
| `field_path` | varchar | Always. | Element, by the names of [MODS](https://www.loc.gov/standards/mods/) below `mods`: `relatedItem/titleInfo/title`. |
| `field_position` | varchar | Always. | The same with numbers, to tell repeats: `relatedItem[3]/titleInfo[1]/title[1]`. |
| `attribute` | varchar | 16,539. Null for the element's text. | Attribute the value is of. |
| `value` | varchar | Always. | As sent, without the spaces around it. `''` on 34 attributes that GPO sends empty. |

## `duckdata.data.senate.disbursements.senate_documents`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `url` | varchar | Always. | The PDF on govinfo. |
| `package_id` | varchar | Always. | govinfo package; recent ones have a PDF per part. |
| `report_id` | varchar | 202. Null for a document that is none of them. | Joins `reports`: 196 of them. Signed reports are not in GPO's list, their second editions are. |
| `citation` | varchar | 24,146. Null for front matter and indexes, which have no number. | `S. Doc. 98-28`, `S. Mis. Doc.`, `S. Ex. Doc.`; on 16 rows a document of the House. `Senate Document 116-13` and `S. Doc 117-12` are written like the others. |
| `part` | varchar | 71. Null for others. | Of a document in several PDFs, as written: `Volume 10 Part 3`, `Part II`. |
| `title` | varchar | Always. | As GPO lists it, without the number and the volume of the Serial Set. `: ` where GPO writes `:;` before a subtitle. |
| `serial_set_volume` | varchar | 25,817. Null if made digital. | Bound volume scanned, number and title. |
| `congress` | integer | Always. | Congress it is listed under. The citation says another on one row: `S. Doc. 1-38`, listed under the 101st. |
| `congress_start_year` | integer | Always. | Year that Congress began, as listed. |
| `congress_end_year` | integer | Always. | Year it ended, as listed. |
| `document_kind_code` | varchar | Always. | `SDOC` 17,079, `SEDOC` 4,664, `SMDOC` 4,415. |
| `document_kind_name` | varchar | Always. | In the same order: `Senate Document`, `Senate Executive Document`, `Senate Miscellaneous Document`. |
| `publish_date` | date | Always. | GPO's date; January 1 or a period's end where the day is not known. |
| `pdf_mib` | double | Always. | Size of the PDF in MiB, as listed: rounded to a tenth of its unit. Within 4% of the bytes, on the 202 rows that are in `files` too. |
| `browse_path` | varchar | Always. | Where GPO's list has it: Congress, kind, range of numbers. |
| `browse_row_no` | integer | Always. | Its place there, from 1. |

## Lineage columns

`dd_sourced_at` is the start of the scrape that landed the row.

| Table | `dd_effective_date` | `dd_as_at_date` |
|---|---|---|
| `reports` | issue_date: of the edition to read. | When GPO last changed the package's catalogue record. |
| `report_parts` | package_issue_date. | When GPO last changed the record the file is in. |
| `lines` | GPO's date of issue of the package. | When GPO last changed the record the file is in. |
| `salaries` | GPO's date of issue of the package. | When GPO last changed the record the file is in. |
| `accounts` | GPO's date of issue of the package. | When GPO last changed the record the file is in. |
| `account_expenses` | GPO's date of issue of the package. | When GPO last changed the record the file is in. |
| `appropriations` | GPO's date of issue of the package. | When GPO last changed the record the file is in. |
| `mail_allocations` | GPO's date of issue of the package. | When GPO last changed the record the file is in. |
| `parsed_documents` | GPO's date of issue of the package. | When GPO last changed the record the file is in. |
| `pages` | GPO's date of issue of the package. | When GPO last changed the record the file is in. |
| `documents` | GPO's date of issue; the day read for the Senate's page. | When GPO last changed the record the file is in. |
| `scanned_pages` | GPO's date of issue of the package. | When GPO last changed the record the file is in. |
| `scanned_words` | GPO's date of issue of the package. | When GPO last changed the record the file is in. |
| `scanned_layout` | GPO's date of issue of the package. | When GPO last changed the record the file is in. |
| `files` | GPO's date of issue of the package. | When GPO last changed the record the file is in. |
| `catalogue_fields` | GPO's date of issue of the package. | When GPO last changed the record. |
| `senate_documents` | publish_date. | When GPO's list was read: it says no more. |
