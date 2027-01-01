# House financial disclosures: clean tables data dictionary (`duckdata.data.house.financial_disclosures.*`)

Derivation, joins and checks: [clean_tables.md](clean_tables.md). Types and comments: [V43](../../../../incubator/V43__data_house_financial_disclosures.sql), for the PTRs [V44](../../../../incubator/V44__data_house_ptr_transactions.sql), and for the reports with schedules and the letters [V45](../../../../incubator/V45__data_house_report_schedules.sql). Counts are of the lists read on 2026-12-31.

## Tables

| Table | Grain and key | Rows | Raw that feeds it (`duckdata.raw.house.financial_disclosures`) |
|---|---|---:|---|
| [`duckdata.data.house.financial_disclosures.filings`](#duckdatadatahousefinancial_disclosuresfilings) | One row per filing: `document_id`. | 43,314 | `yearly_index`, `member_search`, `candidate_search`, `documents_missing`, and the days of `documents` |
| [`duckdata.data.house.financial_disclosures.documents`](#duckdatadatahousefinancial_disclosuresdocuments) | One row per PDF held: `document_id`. | One per PDF landed | `documents` |
| [`duckdata.data.house.financial_disclosures.pages`](#duckdatadatahousefinancial_disclosurespages) | One row per page of a PDF: (`document_id`, `page_no`). | One per page | `documents` |
| [`duckdata.data.house.financial_disclosures.ptr_transactions`](#duckdatadatahousefinancial_disclosuresptr_transactions) | One row per trade in an e-filed Periodic Transaction Report (PTR): (`document_id`, `line_no`). | 15,058 in folder years 2025 and 2026 | `documents` |
| [`duckdata.data.house.financial_disclosures.ptr_reports`](#duckdatadatahousefinancial_disclosuresptr_reports) | One row per PTR held, scans too: `document_id`. | One per PTR landed | `documents` |
| [`duckdata.data.house.financial_disclosures.schedule_a_assets`](#duckdatadatahousefinancial_disclosuresschedule_a_assets) | One row per asset in an e-filed annual, new filer, candidate or termination report, or an amendment: (`document_id`, `line_no`). | 73,550 in folder years 2025 and 2026 | `documents` |
| [`duckdata.data.house.financial_disclosures.schedule_b_transactions`](#duckdatadatahousefinancial_disclosuresschedule_b_transactions) | One row per trade in them. Key as above. | 17,414 in folder years 2025 and 2026 | `documents` |
| [`duckdata.data.house.financial_disclosures.schedule_c_earned_income`](#duckdatadatahousefinancial_disclosuresschedule_c_earned_income) | One row per source of earned income. Key as above. | 4,870 in folder years 2025 and 2026 | `documents` |
| [`duckdata.data.house.financial_disclosures.schedule_d_liabilities`](#duckdatadatahousefinancial_disclosuresschedule_d_liabilities) | One row per debt. Key as above. | 4,374 in folder years 2025 and 2026 | `documents` |
| [`duckdata.data.house.financial_disclosures.schedule_e_positions`](#duckdatadatahousefinancial_disclosuresschedule_e_positions) | One row per position held outside the House. Key as above. | 4,734 in folder years 2025 and 2026 | `documents` |
| [`duckdata.data.house.financial_disclosures.schedule_f_agreements`](#duckdatadatahousefinancial_disclosuresschedule_f_agreements) | One row per agreement. Key as above. | 790 in folder years 2025 and 2026 | `documents` |
| [`duckdata.data.house.financial_disclosures.schedule_g_gifts`](#duckdatadatahousefinancial_disclosuresschedule_g_gifts) | One row per gift. Key as above. | 7 in folder years 2025 and 2026 | `documents` |
| [`duckdata.data.house.financial_disclosures.schedule_h_travel`](#duckdatadatahousefinancial_disclosuresschedule_h_travel) | One row per trip that others paid for. Key as above. | 409 in folder years 2025 and 2026 | `documents` |
| [`duckdata.data.house.financial_disclosures.schedule_i_charity_payments`](#duckdatadatahousefinancial_disclosuresschedule_i_charity_payments) | One row per payment to a charity instead of a fee. Key as above. | 1 in folder years 2025 and 2026 | `documents` |
| [`duckdata.data.house.financial_disclosures.schedule_j_compensation`](#duckdatadatahousefinancial_disclosuresschedule_j_compensation) | One row per payer of over $5,000. Key as above. | 1,686 in folder years 2025 and 2026 | `documents` |
| [`duckdata.data.house.financial_disclosures.investment_vehicles`](#duckdatadatahousefinancial_disclosuresinvestment_vehicles) | One row per account, trust or company listed at the end of such a report or of a PTR. Key as above. | 8,015 in folder years 2025 and 2026 | `documents` |
| [`duckdata.data.house.financial_disclosures.schedule_reports`](#duckdatadatahousefinancial_disclosuresschedule_reports) | One row per such report held, scans too: `document_id`. | One per report landed | `documents` |
| [`duckdata.data.house.financial_disclosures.notices`](#duckdatadatahousefinancial_disclosuresnotices) | One row per letter held (types `X`, `W`, `D`, `E`, `G`, `R`, `B`), scans too: `document_id`. | 1,362 in folder years 2025 and 2026 | `documents` |
| [`duckdata.data.house.financial_disclosures.asset_types`](#duckdatadatahousefinancial_disclosuresasset_types) | One row per asset code: `asset_type_code`. | 48 | `asset_type_codes` |

| All tables | |
|---|---|
| Rebuilt | `filings` and `asset_types` whole, together. The others only for PDFs that are new or replaced. |
| Presence | "Always" is a not-null constraint. A null says that the source states nothing. |
| Row order | Not guaranteed: use `order by`. |
| Lineage columns | `dd_effective_date`, `dd_as_at_date`, `dd_sourced_at` end every table: [ARCHITECTURE.md](../../../dev/ARCHITECTURE.md#lineage). |

## `duckdata.data.house.financial_disclosures.filings`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | Key. Folder, year and number of the PDF's address: `ptr-pdfs/2024/20024612`. PTRs are in `ptr-pdfs`, all others in `financial-pdfs`. Joins `documents` and `pages`. |
| `doc_id` | varchar | Always. | The Clerk's `DocID`. Unique but for `9110829`, which is in six years. 8 digits (27,668): filed online. 7 digits (15,182): a scan in every sample. 4 digits (464): some withdrawals. |
| `folder_year` | bigint | Always. | Year the Clerk files it under. To 2012 mostly the year of filing; from 2014 the year an annual report covers, but the year a PTR was filed. `2103` is mistyped on one. |
| `filing_type_code` | varchar | Always. | [Letter of the index](#filing-types). Where only a search names the filing, the letter that its label has in the index. |
| `filing_type_name` | varchar | Always. | Label of the search. Where only the index names the filing, the label that its letter has in the searches. |
| `report_kind` | varchar | Always. | The type in the [words shared with the Senate](clean_tables.md#words-shared-with-the-senate): `annual`, `candidate`, `new_filer`, `termination`, `ptr`, `extension`, ... An `O` of a candidate is `candidate`. |
| `is_amendment` | boolean | 34,797. Null on the 8,517 PTRs from folder year 2014. | True on the 3,830 labelled `FD Amendment` or `PTR Amendment`. Since 2014 the lists call every PTR an original: only its PDF says that it amends one: `ptr_reports.is_amendment`. |
| `filing_date` | date | 41,613. Null on 711 the index gives none, most of type `W`, and on the 990 that only a search names. | As the index has it, 2008-04-22 on. One is mistyped, `3013-06-14`. |
| `filer_name` | varchar | Always. | `first_name`, `last_name` and `name_suffix`. The Clerk gives no id of a person. |
| `name_prefix` | varchar | 26,983. | As typed: `Hon.` and `HONORABLE` for Members, `Mr.`, `Dr.`, `Ms.`. |
| `first_name` | varchar | Always so far. Null for a name only a search has, and without a comma. | With middle names, and at times a title or degree. In capitals to 2012 and on most of 2013. |
| `last_name` | varchar | Always. | In capitals to 2012 and on most of 2013. At times with a degree: `Dunn, MD, FACS`. |
| `name_suffix` | varchar | 1,619. | As typed: `Jr.`, `Jr`, `JR.`, `II`, `III`. |
| `bioguide_id` | varchar | 24,470 of the 24,540 of the member search. | [Bioguide ID](../members/bioguide_ids.md) of a Member or former Member, [found by name, State and day](clean_tables.md#rules-from-raw). Null for a candidate, and where nobody or more than one fits. |
| `filer_role` | varchar | 42,757. Null where neither search names the filing. | `member` 23,657, `former_member` 883, `candidate` 18,217: which search names it, and what that writes before the seat. |
| `state_code` | varchar | 42,819. Null on 495 withdrawals. | Postal code of the state of the seat. American Samoa is both `AS` and `AQ`. `CE`, on two filings of Robert Hurt, is unexplained. |
| `state_name` | varchar | 42,817. Null where `state_code` is null or `CE`. | The state in words, the same for `AS` and `AQ`. |
| `district` | bigint | 42,813. Null too on six filings with a state alone. | District of the seat, as listed; a few cannot be, as Oklahoma's 68th. 0 on 1,086: a state with one seat, a delegate, or a district not given. |
| `state_district` | varchar | 42,819. | The two together, `CA12`: the `statedistrict` of the [Clerk's list of Members](https://clerk.house.gov/xml/lists/MemberData.xml). |
| `filing_year_start` | bigint | 24,540, those of the member search. | Its "Filing Year": to folder year 2013 mostly the year reported on, after that `folder_year`. `2102` on one. |
| `filing_year_end` | bigint | As `filing_year_start`. | The second year on the 509 that show two (`2012 - 2013`), most of them terminations and extensions; else the same year. |
| `election_year` | bigint | 17,816, of the candidate search. Null where that shows 0. | Election the candidate stands in. A few are mistyped: `2089`, `2924`. |
| `search_name` | varchar | 42,757. | The whole name as the search shows it: `Rouda, Hon.. Harley E. Jr.`. |
| `search_office` | varchar | 42,757. | The office as the search shows it: `CA48`, `Former Member (CA48)`, `Congressional Candidate (CA48)`. |
| `index_rows` | bigint | Always. | Rows of the yearly index that name the filing: 0 on 990, 2 or 3 on 18 that it repeats. |
| `member_search_rows` | bigint | Always. | Rows of the member search that name it. |
| `candidate_search_rows` | bigint | Always. | Rows of the candidate search that name it. Never above 0 together with `member_search_rows`. |
| `pdf_url` | varchar | Always. | Address of the PDF at the Clerk. |
| `pdf_status` | varchar | Always. | `held`: it is in `documents`. `missing`: the Clerk answered that there is none. `not_fetched`: the crawl has not asked for it yet. |
| `pdf_missing_status` | bigint | Where the Clerk ever answered so, even if the PDF has been served since. | `404` or `410`. |
| `pdf_missing_at` | timestamptz | As `pdf_missing_status`. | When the Clerk gave that answer. |
| `dd_effective_date` | date | Always. | `filing_date`. Where that is null or to come, the earliest of 31 December of `folder_year`, the day of the list and the day the PDF was last changed: an upper bound. |
| `dd_as_at_date` | timestamptz | Always. | The latest of the lists that name it: when an index file was made, or a search answered. |
| `dd_sourced_at` | timestamptz | Always. | Start of the last scrape that landed one of those lists. |

### Filing types

| `filing_type_code` | `filing_type_name` | Filings | Folder years |
|---|---|---:|---|
| `A` | `FD Amendment` | 3,750 | 2003 to 2026, and `2103` |
| `B` | `Blind Trust` | 25 | 2012 to 2025 |
| `C` | `Candidate/Misc` | 10,454 | 2013 to 2026 |
| `D` | `FEC Non-Filer` | 2,397 | 2011 to 2026 |
| `E` | `Term. Exemption` | 40 | 2013 to 2025 |
| `G` | `Gift Waiver` | 56 | 2010 to 2025 |
| `H` | `New Filer` | 396 | 2014 to 2026 |
| `O` | `FD Original` | 8,593 | 2008 to 2025 |
| `P` | `PTR Original` | 9,423 | 2012 to 2026 |
| `P` | `PTR Amendment` | 80 | 2012 to 2013 |
| `R` | `PTR Waiver` | 3 | 2012 to 2013 |
| `T` | `Termination` | 629 | 2009 to 2026 |
| `W` | `Withdrawal` | 1,155 | 2011 to 2026 |
| `X` | `Extension` | 6,313 | 2011 to 2026 |

## `duckdata.data.house.financial_disclosures.documents`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | Key. Joins `filings`. |
| `url` | varchar | Always. | Address it was read from; `filings.pdf_url`. |
| `media_type` | varchar | Always. | `application/pdf`. |
| `bytes` | bigint | Always. | Size of the file. |
| `sha256` | varchar | Always. | Of the file as served. The bytes are in `duckdata.raw.house.financial_disclosures.documents`. |
| `page_count` | integer | Null where the file cannot be read. | Pages. |
| `text_page_count` | integer | As `page_count`. | Pages that have any text. |
| `text_status` | varchar | Always. | `text`: every page has text. `partial`: some have. `none`: a scan. `unreadable`: pypdf cannot open it. `not_pdf`. |
| `dd_effective_date` | date | Always. | That of the filing. |
| `dd_as_at_date` | timestamptz | Always. | When the Clerk last changed the file (`Last-Modified`). |
| `dd_sourced_at` | timestamptz | Always. | Start of the scrape that landed this version. |

## `duckdata.data.house.financial_disclosures.pages`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | Joins `filings` and `documents`. |
| `page_no` | integer | Always. | From 1. |
| `page_text` | varchar | Always. | Text in the order the file draws it, not by column. Empty on a page without text, as all of a scan. Small capitals are lost: `Filing ID` reads `F I`. |
| `dd_effective_date` | date | Always. | That of the filing. |
| `dd_as_at_date` | timestamptz | Always. | As in `documents`. |
| `dd_sourced_at` | timestamptz | Always. | As in `documents`. |

## `duckdata.data.house.financial_disclosures.ptr_transactions`

Counts are of the 15,058 trades of folder years 2025 and 2026. "Always" below `page_no` is for a PTR with `parse_status` `parsed`: in one with gaps any of them can be null.

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | The PTR. Joins `ptr_reports` and `filings`, which has the `filing_date`. |
| `line_no` | bigint | Always. | Place in the PTR, from 1. |
| `page_no` | bigint | Always. | Page of the PDF on which the trade begins; joins `pages`. |
| `printed_name` | varchar | Always. | As printed on the PTR, with the title: `Hon. Julia Letlow`. |
| `filer_status` | varchar | Always. | As printed: `Member`, `Former Member`. |
| `state_district` | varchar | Always. | As printed: `LA05`. |
| `transaction_id` | varchar | On the 27 that amend or delete. | Ten digits, the filing system's number of the trade that is corrected. The original does not show it. |
| `filing_status` | varchar | Always. | `New` 15,031, `Amended` 22: a correction of a trade reported before, `Deleted` 5: one withdrawn. |
| `owner` | varchar | As `owner_as_published`. | `spouse`, `joint` or `dependent_child`. Never `self`: the House prints no code of the filer, and a blank may be an owner left out. |
| `owner_as_published` | varchar | 8,315. Null where left blank. | `SP` 5,865, `JT` 1,827, `DC` 623. [Blank need not mean the filer](schedules_and_value_bands.md#owner-labels). |
| `asset_name` | varchar | Always. | The whole cell as one line, ticker and code included: `3M Company Common Stock (MMM) [ST]`. |
| `asset_type` | varchar | As `asset_type_as_published`. | `stock`, `option`, `corporate_bond`, ...: the code in the [words shared with the Senate](clean_tables.md#words-shared-with-the-senate). |
| `asset_type_as_published` | varchar | On all of 2025 and 2026. By one sample a year, not on the forms to January 2018, and on those since February 2019. | [Code](schedules_and_value_bands.md#asset-codes) in brackets that ends `asset_name`, chosen by the filer: `ST` 13,540, `GS` 879, `OT` 238. |
| `asset_type_name` | varchar | As `asset_type_as_published`, if it is in `asset_types`. | The House's words for it. |
| `ticker` | varchar | 13,683: every `ST` and `OP`, 70 of the 238 `OT`. | What stands in parentheses at the end of `asset_name`, where it has [the form of a ticker](clean_tables.md#how-the-trades-are-read). Not checked against any list. |
| `transaction_type` | varchar | As `transaction_type_as_published`. | `purchase`, `sale_full`, `sale_partial`, `exchange`. `sale_full` is a sale not marked as partial. |
| `transaction_type_as_published` | varchar | Always. | As written: `P` 7,690, `S` 4,372, `S (partial)` 2,924, `E` 72. |
| `transaction_date` | date | Always. | Day of the trade as typed: one is in 2028. |
| `notification_date` | date | Always. | Day the filer heard of it, as typed: 49 are before the trade. |
| `amount` | varchar | Always. | As written: a [band](schedules_and_value_bands.md#value-bands), on 17 an exact amount, on 13 `Spouse/DC Over $1,000,000`. |
| `amount_low` | double | Always. | Lower end in dollars. For `Over $1,000,000` it is 1000000; for an exact amount, that. |
| `amount_high` | double | Null where the band is "over". | Upper end in dollars. For an exact amount the same as `amount_low`. |
| `capital_gain_over_200` | boolean | On all of 2025 and 2026. Null where the form has no such box: by the samples, to January 2018. | Whether the box "Cap. Gains > $200?" is ticked: 2,522. |
| `subholding_of` | varchar | 13,241. | Account or vehicle the asset is held in, as the filer names it, with `⇒` between levels: `W.S.B Trust ⇒ UBS Financial Services 26`. The `vehicle` of a row in `investment_vehicles`, without exception so far. |
| `description` | varchar | 2,020. | The filer's words, as one line: terms of an option, rate of a bond. |
| `location` | varchar | 267. | Place of an asset, mostly just `US`. |
| `comment` | varchar | 306. | The filer's words on this trade, as one line. |
| `dd_effective_date` | date | Always. | That of the filing: the day the PTR was filed. |
| `dd_as_at_date` | timestamptz | Always. | As in `documents`. |
| `dd_sourced_at` | timestamptz | Always. | As in `documents`. |

## `duckdata.data.house.financial_disclosures.ptr_reports`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | Key. Joins `filings`, `documents` and `ptr_transactions`. |
| `parse_status` | varchar | Always. | `parsed`, `parsed_with_gaps`, `unparsed_scan`, `unparsed_layout` or `unparsed_file`: [what each means](clean_tables.md#how-the-trades-are-read). |
| `parse_problems` | varchar | Where the status is `parsed_with_gaps` or `unparsed_layout`. | What was not understood, a line each, with the page. |
| `transaction_count` | bigint | Always. | Its rows in `ptr_transactions`. 0 on a PTR that was not parsed, which does have trades. |
| `is_amendment` | boolean | Null on a PTR not parsed, or whose statuses were not all read. | Whether any of its trades is `Amended` or `Deleted`. True on 20 of 915. |
| `printed_name` | varchar | On parsed PTRs, as all below. | As printed, with the title. |
| `filer_status` | varchar | On parsed PTRs. | `Member` 914, `Former Member` 1. |
| `state_district` | varchar | On parsed PTRs. | As printed: `LA05`. |
| `signed_by` | varchar | On parsed PTRs. | Name under "Digitally Signed". |
| `signed_date` | date | On parsed PTRs. | Day under "Digitally Signed", the `filing_date` of the index on all 915. |
| `initial_public_offering` | boolean | On parsed PTRs. | The answer to whether shares were bought in an initial public offering: yes on 3. |
| `filer_comments` | varchar | 21. | The filer's words on the whole report, as one line, such as that an adviser trades without asking. |
| `sha256` | varchar | Always. | Of the PDF that was read, as in `documents`. |
| `parser_version` | bigint | Always. | Of our parser. |
| `dd_effective_date` | date | Always. | That of the filing. |
| `dd_as_at_date` | timestamptz | Always. | As in `documents`. |
| `dd_sourced_at` | timestamptz | Always. | As in `documents`. |

## Columns that every table of a schedule has

Those of the tables `schedule_a_assets` to `schedule_j_compensation` and `investment_vehicles`. Counts there are of the reports of folder years 2025 and 2026. "Always" is for a report with `parse_status` `parsed`, but for the keys, `page_no` and the lineage: in one with gaps any other column can be null.

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | The report. Joins `schedule_reports` and `filings`; in `investment_vehicles` it can be a PTR, and then joins `ptr_reports`. |
| `line_no` | bigint | Always. | Place in the schedule, from 1; in `investment_vehicles`, in that list. Key with `document_id`. |
| `page_no` | bigint | Always. | Page of the PDF on which the line begins; joins `pages`. |
| `printed_name` | varchar | Always. | As printed on the report, with the title: `Hon. John Kevin Ellzey Sr`. |
| `filer_status` | varchar | Always. | As printed: `Member`, `Former Member`, `Congressional Candidate`. |
| `state_district` | varchar | Always. | As printed: `TX06`. On 34 of 2,400 reports the index has another district. |
| `report_kind` | varchar | As `report_type`. | `report_type` in the [words shared with the Senate](clean_tables.md#words-shared-with-the-senate): `annual`, `amendment`, `candidate`, `new_filer`, `termination`. |
| `report_type` | varchar | Always, but null for an account of a PTR. | As printed: `Annual Report`, `Amendment Report`, `Candidate Report`, `New Filer Report`, `Terminated Filer Report`. [An amendment repeats the report](clean_tables.md#querying-the-tables). |
| `report_year` | bigint | As `report_type`. | As printed: the year an annual report covers; on others mostly the year of filing. |
| `dd_effective_date` | date | Always. | That of the filing: the day the report was filed. |
| `dd_as_at_date` | timestamptz | Always. | As in `documents`. |
| `dd_sourced_at` | timestamptz | Always. | As in `documents`. |

## `duckdata.data.house.financial_disclosures.schedule_a_assets`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `asset_name` | varchar | Always. | As written, with ticker and code, but without the account: `Apple Inc. (AAPL) [ST]`. |
| `subholding_of` | varchar | 57,213. | Account or vehicle that holds it, as the filer names it, with `⇒` between levels; the `vehicle` of a row in `investment_vehicles`. |
| `asset_type` | varchar | As `asset_type_as_published`. | `stock`, `option`, `corporate_bond`, ...: the code in the [words shared with the Senate](clean_tables.md#words-shared-with-the-senate). |
| `asset_type_as_published` | varchar | Where filed since 2018-04-22, by 2,995 reports read. | [Code](schedules_and_value_bands.md#asset-codes) in brackets that ends `asset_name`, chosen by the filer. |
| `asset_type_name` | varchar | As `asset_type_as_published`, if it is in `asset_types`. | The House's words for it, from `asset_types`. |
| `ticker` | varchar | 49,792. | What stands in parentheses at the end of `asset_name`, where it has [the form of a ticker](clean_tables.md#how-the-trades-are-read). Not checked against any list. |
| `owner` | varchar | As `owner_as_published`. | `spouse`, `joint` or `dependent_child`. Never `self`: the House prints no code of the filer, and a blank may be an owner left out. |
| `owner_as_published` | varchar | 27,608. | `SP` 13,141, `JT` 10,848, `DC` 3,619. [Blank need not mean the filer](schedules_and_value_bands.md#owner-labels). |
| `value` | varchar | Always. | As written: a [band](schedules_and_value_bands.md#value-bands), on 173 an exact amount, `None` on 4,762, `Undetermined` on 536. |
| `value_low` | double | Null where `Undetermined`. | Lower end in dollars. 0 for `None`; for `Over $50,000,000`, 50000000. |
| `value_high` | double | Null too where the band is "over". | Upper end in dollars. For an exact amount the same as `value_low`. |
| `income_types` | varchar | Always. | As written, with commas between: `Dividends`, `Tax-Deferred`, `None`, `Capital Gains, Dividends`, or words of the filer. |
| `income` | varchar | 40,554. Blank where `income_types` is `Tax-Deferred` or `None`, with few exceptions. | As written: a [band of income](schedules_and_value_bands.md#income-bands), an exact amount, `None` or `Not Applicable`. Of the year reported; on form B, of the current year to the day of filing. |
| `income_low` | double | Null where blank or `Not Applicable`. | Lower end in dollars; 0 for `None`. |
| `income_high` | double | Null too where the band is "over". | Upper end in dollars. |
| `preceding_income` | varchar | 29,614, all on form B. | The same for the year before. |
| `preceding_income_low` | double | As `income_low`. | Lower end in dollars. |
| `preceding_income_high` | double | As `income_high`. | Upper end in dollars. |
| `traded_over_1000` | boolean | 22,284, all on form A. | Whether the box "Tx. > $1,000?" is ticked, 6,699: a trade is in Schedule B. |
| `description` | varchar | 13,038. | The filer's words, as one line. |
| `location` | varchar | 5,394. | Place of an asset that is no security: `Clarksville, TN, US`. |
| `comment` | varchar | 526. | The filer's words on this line, as one line. |

## `duckdata.data.house.financial_disclosures.schedule_b_transactions`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `asset_name` | varchar | Always. | As written, with ticker and code, but without the account: `Apple Inc. (AAPL) [ST]`. |
| `subholding_of` | varchar | 15,530. | As in `schedule_a_assets`. |
| `asset_type` | varchar | As `asset_type_as_published`. | `stock`, `option`, `corporate_bond`, ...: the code in the [words shared with the Senate](clean_tables.md#words-shared-with-the-senate). |
| `asset_type_as_published` | varchar | Where filed since 2018-04-22, by 2,995 reports read. | [Code](schedules_and_value_bands.md#asset-codes) in brackets that ends `asset_name`, chosen by the filer. |
| `asset_type_name` | varchar | As `asset_type_as_published`, if it is in `asset_types`. | The House's words for it, from `asset_types`. |
| `ticker` | varchar | 15,614. | What stands in parentheses at the end of `asset_name`, where it has [the form of a ticker](clean_tables.md#how-the-trades-are-read). Not checked against any list. |
| `owner` | varchar | As `owner_as_published`. | `spouse`, `joint` or `dependent_child`. Never `self`: the House prints no code of the filer, and a blank may be an owner left out. |
| `owner_as_published` | varchar | 9,122. | `SP` 5,716, `JT` 2,933, `DC` 473. [Blank need not mean the filer](schedules_and_value_bands.md#owner-labels). |
| `transaction_type` | varchar | As `transaction_type_as_published`. | `purchase`, `sale_full`, `sale_partial`, `exchange`. `sale_full` is a sale not marked as partial. |
| `transaction_type_as_published` | varchar | Always. | As written: `P` 9,370, `S` 4,348, `S (partial)` 3,637, `E` 57. |
| `transaction_date_text` | varchar | Always. | As written: a day, or `Quarterly`, `Monthly` or `Bi-weekly` on 49 rows that stand for many trades. |
| `transaction_date` | date | 17,365. | The day, where `transaction_date_text` is one. As typed: the earliest is in 2014. |
| `amount` | varchar | Always. | As written, mostly a [band](schedules_and_value_bands.md#value-bands). |
| `amount_low` | double | Always. | Lower end in dollars. For `Over $1,000,000` it is 1000000. |
| `amount_high` | double | Null where the band is "over". | Upper end in dollars. For an exact amount the same as `amount_low`. |
| `capital_gain_over_200` | boolean | 7,984: on sales alone, the only ones with the box. | Whether the box "Cap. Gains > $200?" is ticked: 2,551. |
| `description` | varchar | 2,626. | The filer's words, as one line. |
| `location` | varchar | 704. | As in `schedule_a_assets`. |
| `comment` | varchar | 105. | The filer's words on this line, as one line. |

## `duckdata.data.house.financial_disclosures.schedule_c_earned_income`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `source` | varchar | Always. | Who paid, as written. |
| `income_type` | varchar | Always. | In words of the filer: `Salary`, `Spouse Salary`, `Pension`. |
| `amount` | varchar | 4,797. | As written: dollars or `N/A`, as of a spouse the sum need not be stated. Of the year reported; on form B, of the current year to the day of filing. |
| `amount_usd` | double | 3,211. Null where blank, `N/A` or a lone `$`. | The same as a number. |
| `preceding_amount` | varchar | 4,235, all on form B. | The same for the year before. |
| `preceding_amount_usd` | double | 3,284. | The same as a number. |
| `comment` | varchar | 172. | The filer's words on this line, as one line. |

## `duckdata.data.house.financial_disclosures.schedule_d_liabilities`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `owner` | varchar | As `owner_as_published`. | `spouse`, `joint` or `dependent_child`. Never `self`: the House prints no code of the filer, and a blank may be an owner left out. |
| `owner_as_published` | varchar | 1,896. | `JT` 1,361, `SP` 514, `DC` 21. [Blank need not mean the filer](schedules_and_value_bands.md#owner-labels). |
| `creditor` | varchar | Always. | As written. |
| `date_incurred` | varchar | Always. | As written: `October 2020`, `2014`. |
| `liability_type` | varchar | Always. | In words of the filer: `Mortgage on personal residence`. |
| `amount` | varchar | Always. | As written: a [band](schedules_and_value_bands.md#value-bands), the lowest `$10,000 - $15,000`, or an exact amount. |
| `amount_low` | double | Always. | Lower end in dollars. |
| `amount_high` | double | Null where the band is "over". | Upper end in dollars. |
| `comment` | varchar | 236. | The filer's words on this line, as one line. |

## `duckdata.data.house.financial_disclosures.schedule_e_positions`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `position_held` | varchar | Always. | In words of the filer: `Board Member`, `Trustee`. |
| `entity_name` | varchar | Always. | As written. |
| `comment` | varchar | 370. | The filer's words on this line, as one line. |

## `duckdata.data.house.financial_disclosures.schedule_f_agreements`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `agreement_date` | varchar | Always. | As written: `January 2019`. |
| `parties` | varchar | Always. | As written. |
| `terms` | varchar | Always. | As written. |
| `comment` | varchar | 19. | The filer's words on this line, as one line. |

## `duckdata.data.house.financial_disclosures.schedule_g_gifts`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `source` | varchar | Always. | Who gave it, as written, mostly with the place. |
| `description` | varchar | Always. | As written. |
| `value` | varchar | Always. | As written: `$2,400`. |
| `value_usd` | double | Always. | The same as a number. |
| `comment` | varchar | 1. | The filer's words on this line, as one line. |

## `duckdata.data.house.financial_disclosures.schedule_h_travel`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `source` | varchar | Always. | Who paid for the trip, as written. |
| `start_date` | date | Always. | First day. |
| `end_date` | date | Always. | Last day. |
| `itinerary` | varchar | Always. | As written: `Washington, DC - Amman, Jordan - Washington, DC`. |
| `days_at_own_expense` | bigint | Always in 2025. Not on the forms of 2013 and some of 2015. | As written, mostly 0. |
| `lodging_included` | boolean | Always. | Whether the box "Lodging?" is ticked. |
| `food_included` | boolean | Always. | Whether the box "Food?" is ticked. |
| `family_included` | boolean | Always. | Whether the box "Family?" is ticked: 192. |
| `comment` | varchar | 65. | The filer's words on this line, as one line. |

## `duckdata.data.house.financial_disclosures.schedule_i_charity_payments`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `source` | varchar | Always. | Who paid, as written. |
| `activity` | varchar | Always. | As written: `Speech`. |
| `activity_date` | date | Always. | As written. |
| `amount` | varchar | Always. | As written: `$2,000`. |
| `amount_usd` | double | Always. | The same as a number. |
| `charity_name` | varchar | On 8 of the 17 rows in 2,995 reports read. | As written. |
| `comment` | varchar | None yet. | The filer's words on this line, as one line. |

## `duckdata.data.house.financial_disclosures.schedule_j_compensation`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `source` | varchar | Always. | Name and address of who paid, as written. |
| `duties` | varchar | Always. | What the filer did for it, as written. The form asks for no amount. |
| `comment` | varchar | 56. | The filer's words on this line, as one line. |

## `duckdata.data.house.financial_disclosures.investment_vehicles`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `vehicle` | varchar | Always. | As the filer names it, with those that hold it before it and `⇒` between: what `subholding_of` has in the schedules A and B and the PTR of the same `document_id`. |
| `owner` | varchar | As `owner_as_published`. | `spouse`, `joint` or `dependent_child`. Never `self`: the House prints no code of the filer, and a blank may be an owner left out. |
| `owner_as_published` | varchar | 2,654 of the 6,906 in reports, 456 of the 1,109 in PTRs. | `SP`, `JT` or `DC`, as printed after the name. [Blank need not mean the filer](schedules_and_value_bands.md#owner-labels). |
| `interest_percent` | double | 234 in reports, 82 in PTRs. | Share that is owned, as printed after the name: `(50% Interest)`. |
| `location` | varchar | 1,784 in reports, 401 in PTRs. | As written. |
| `description` | varchar | 1,034 in reports, 120 in PTRs. | The filer's words, as one line. |
| `comment` | varchar | 25, in reports. | The filer's words, as one line. |

## `duckdata.data.house.financial_disclosures.schedule_reports`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | Key. Joins `filings`, `documents` and the tables of the schedules. |
| `parse_status` | varchar | Always. | `parsed`, `parsed_with_gaps`, `unparsed_scan`, `unparsed_layout` or `unparsed_file`: [what each means](clean_tables.md#how-the-trades-are-read). |
| `parse_problems` | varchar | Where the status is `parsed_with_gaps` or `unparsed_layout`. | What was not understood, a line each, with the page. |
| `form` | varchar | On parsed reports, as all below. | `A`: with schedules A to I, 479. `B`: with A, C to F and J, 1,921. Amendments use either. |
| `printed_name` | varchar | On parsed reports. | As printed, with the title. |
| `filer_status` | varchar | On parsed reports. | `Congressional Candidate` 1,916, `Member` 435, `Former Member` 49. |
| `state_district` | varchar | On parsed reports. | As printed: `TX06`. |
| `report_kind` | varchar | As `report_type`. | `report_type` in the [words shared with the Senate](clean_tables.md#words-shared-with-the-senate): `annual`, `amendment`, `candidate`, `new_filer`, `termination`. |
| `report_type` | varchar | On parsed reports. | As in the tables of the schedules. |
| `report_year` | bigint | On parsed reports. | As printed: the year an annual report covers; on others mostly the year of filing. |
| `filing_date` | date | On parsed reports. | As printed. The `filing_date` of the index on all but one. |
| `period_start` | date | 1,916, all on form B. | First day of "Period Covered". |
| `period_end` | date | As `period_start`. | Last day of it, as the filer typed it. |
| `initial_public_offering` | boolean | On form A. | The answer to whether shares were bought in an initial public offering. |
| `trust_excluded` | boolean | On parsed reports. | The answer to whether details of a blind or excepted trust are left out: yes on 30. |
| `assets_excluded` | boolean | On parsed reports. | The answer to whether a spouse's or child's assets, income, trades or debts are left out as exempt: yes on 36. |
| `certified` | boolean | On parsed reports. | Whether the box under "I CERTIFY" is ticked: always so far. |
| `signed_by` | varchar | On parsed reports. | Name under "Digitally Signed". |
| `signed_date` | date | On parsed reports. | Day under "Digitally Signed". |
| `filer_comments` | varchar | 38. | The filer's words on the whole report, as one line. |
| `schedule_a_rows` | bigint | On parsed reports. | Its rows in `schedule_a_assets`. 0 where the report says "None disclosed." |
| `schedule_b_rows` | bigint | On form A. | Its rows in `schedule_b_transactions`. 0 where the report says "None disclosed." |
| `schedule_c_rows` | bigint | On parsed reports. | Its rows in `schedule_c_earned_income`. 0 where the report says "None disclosed." |
| `schedule_d_rows` | bigint | On parsed reports. | Its rows in `schedule_d_liabilities`. 0 where the report says "None disclosed." |
| `schedule_e_rows` | bigint | On parsed reports. | Its rows in `schedule_e_positions`. 0 where the report says "None disclosed." |
| `schedule_f_rows` | bigint | On parsed reports. | Its rows in `schedule_f_agreements`. 0 where the report says "None disclosed." |
| `schedule_g_rows` | bigint | On form A. | Its rows in `schedule_g_gifts`. 0 where the report says "None disclosed." |
| `schedule_h_rows` | bigint | On form A. | Its rows in `schedule_h_travel`. 0 where the report says "None disclosed." |
| `schedule_i_rows` | bigint | On form A. | Its rows in `schedule_i_charity_payments`. 0 where the report says "None disclosed." |
| `schedule_j_rows` | bigint | On form B. | Its rows in `schedule_j_compensation`. 0 where the report says "None disclosed." |
| `investment_vehicle_rows` | bigint | On parsed reports. | Its rows in `investment_vehicles`. |
| `sha256` | varchar | Always. | Of the PDF that was read, as in `documents`. |
| `parser_version` | bigint | Always. | Of our parser. |
| `dd_effective_date` | date | Always. | That of the filing. |
| `dd_as_at_date` | timestamptz | Always. | As in `documents`. |
| `dd_sourced_at` | timestamptz | Always. | As in `documents`. |

## `duckdata.data.house.financial_disclosures.notices`

Counts are of the 1,062 letters that could be read of folder years 2025 and 2026: 795 extensions, 168 `below_threshold`, 96 withdrawals and 3 exemptions. "Always" is for a letter with `parse_status` `parsed`, but for the keys, the status and the lineage.

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | Key. Joins `filings`, `documents` and `pages`. |
| `parse_status` | varchar | Always. | `parsed`, `parsed_with_gaps`, `unparsed_scan`, `unparsed_layout` or `unparsed_file`: [what each means](clean_tables.md#how-the-trades-are-read). |
| `parse_problems` | varchar | Where the status is `parsed_with_gaps` or `unparsed_layout`. | What was not understood, a line each. |
| `notice_type` | varchar | Always. Null on a scan: take `filings.filing_type_code`. | `extension`, `withdrawal`, `below_threshold`, `termination_exemption` or `gift_waiver`: [the letter and columns of each](clean_tables.md#how-the-letters-are-read). |
| `printed_name` | varchar | Always. | As printed, with the title. |
| `filer_status` | varchar | Always. | `Congressional Candidate` 806, `Member` 227, `Former Member` 29. |
| `state_district` | varchar | Always. | As printed: `VA05`. The seat in `filings` on all but one. |
| `request_date` | date | On extensions. | Day it was asked for. The index dates 549 of the 795 later. |
| `extension_days` | bigint | 741 extensions. Null where the letter leaves the number out. | Days asked for: 90 on 553, 30 on 111, 60 on 71. |
| `original_due_date` | date | On extensions. | Day the report was due before any extension. |
| `new_due_date` | date | On extensions. | Day it is due now. On 63 not `original_due_date` and `extension_days` together, as a second request adds to the first. |
| `report_type_due` | varchar | On extensions. | As printed: `Candidate Report` 542, `Original Report` 223 (the annual one), `Terminated Filer Report` 25, `New Filer Report` 5. |
| `report_year` | bigint | On extensions. | Of the report due, as printed: the year an annual one covers. |
| `termination_date` | date | 25, the extensions of who left office. | Last day in office. |
| `withdrawal_state` | varchar | On withdrawals. | State under whose laws the candidate withdrew, in words: `Texas`. |
| `withdrawal_date` | date | On withdrawals. | Day of it. |
| `new_position` | varchar | 3, the exemptions. | Federal post that exempts from a last report, as typed: `U.S. Senate`. |
| `position_start` | date | As `new_position`. | First day in it. |
| `waiver_granted_date` | date | On gift waivers. The five of 2025 and 2026 are scans. | Day the Committee on Ethics waived the gift rule. |
| `occasion` | varchar | On gift waivers. | Of the gifts: `Wedding/Engagement`. |
| `occasion_date` | date | On gift waivers. | Day of it, or the day expected. |
| `signed_by` | varchar | On all but extensions, which are not signed. | Name under the letter. |
| `signed_date` | date | As `signed_by`. | Day under it. The index's `filing_date` is another day on 215 of the 267. |
| `sha256` | varchar | Always. | Of the PDF that was read, as in `documents`. |
| `parser_version` | bigint | Always. | Of our parser. |
| `dd_effective_date` | date | Always. | That of the filing. |
| `dd_as_at_date` | timestamptz | Always. | As in `documents`. |
| `dd_sourced_at` | timestamptz | Always. | As in `documents`. |

## `duckdata.data.house.financial_disclosures.asset_types`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `asset_type_code` | varchar | Always. | Key. Two letters or digits, which a PDF of a filing made online prints in brackets after an asset: `[ST]`. |
| `asset_type_name` | varchar | Always. | The [House's words](https://fd.house.gov/reference/asset-type-codes.aspx): `Stocks (including ADRs)`. |
| `asset_type` | varchar | Always. | The code in the [words shared with the Senate](clean_tables.md#words-shared-with-the-senate). |
| `dd_effective_date` | date | Always. | UTC day of `dd_as_at_date`. |
| `dd_as_at_date` | timestamptz | Always. | When the House's e-filing site served the list. |
| `dd_sourced_at` | timestamptz | Always. | Start of the scrape that landed the list. |
