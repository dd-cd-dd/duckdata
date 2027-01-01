# House financial disclosures: clean tables data dictionary (`duckdata.data.house.financial_disclosures.*`)

Derivation, joins and checks: [clean_tables.md](clean_tables.md). Types and comments: [V43](../../../../incubator/V43__data_house_financial_disclosures.sql), and for the PTRs [V44](../../../../incubator/V44__data_house_ptr_transactions.sql). Counts are of the lists read on 2026-12-31.

## Tables

| Table | Grain and key | Rows | Raw that feeds it (`duckdata.raw.house.financial_disclosures`) |
|---|---|---:|---|
| [`duckdata.data.house.financial_disclosures.filings`](#duckdatadatahousefinancial_disclosuresfilings) | One row per filing: `document_id`. | 43,314 | `yearly_index`, `member_search`, `candidate_search`, `documents_missing`, and the days of `documents` |
| [`duckdata.data.house.financial_disclosures.documents`](#duckdatadatahousefinancial_disclosuresdocuments) | One row per PDF held: `document_id`. | One per PDF landed | `documents` |
| [`duckdata.data.house.financial_disclosures.pages`](#duckdatadatahousefinancial_disclosurespages) | One row per page of a PDF: (`document_id`, `page_no`). | One per page | `documents` |
| [`duckdata.data.house.financial_disclosures.ptr_transactions`](#duckdatadatahousefinancial_disclosuresptr_transactions) | One row per trade in an e-filed Periodic Transaction Report (PTR): (`document_id`, `transaction_no`). | 15,058 in folder years 2025 and 2026 | `documents` |
| [`duckdata.data.house.financial_disclosures.ptr_reports`](#duckdatadatahousefinancial_disclosuresptr_reports) | One row per PTR held, scans too: `document_id`. | One per PTR landed | `documents` |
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
| `is_amendment` | boolean | 34,797. Null on the 8,517 PTRs from folder year 2014. | True on the 3,830 labelled `FD Amendment` or `PTR Amendment`. Since 2014 the lists call every PTR an original: only its PDF says that it amends one: `ptr_reports.is_amendment`. |
| `filing_date` | date | 41,613. Null on 711 the index gives none, most of type `W`, and on the 990 that only a search names. | As the index has it, 2008-04-22 on. One is mistyped, `3013-06-14`. |
| `filer_name` | varchar | Always. | `first_name`, `last_name` and `name_suffix`. The Clerk gives no id of a person. |
| `name_prefix` | varchar | 26,983. | As typed: `Hon.` and `HONORABLE` for Members, `Mr.`, `Dr.`, `Ms.`. |
| `first_name` | varchar | Always. | With middle names, and at times a title or degree. In capitals to 2012 and on most of 2013. |
| `last_name` | varchar | Always. | In capitals to 2012 and on most of 2013. At times with a degree: `Dunn, MD, FACS`. |
| `name_suffix` | varchar | 1,619. | As typed: `Jr.`, `Jr`, `JR.`, `II`, `III`. |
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
| `transaction_no` | bigint | Always. | Place in the PTR, from 1. |
| `page_no` | bigint | Always. | Page of the PDF on which the trade begins; joins `pages`. |
| `filer_name` | varchar | Always. | As printed on the PTR, with the title: `Hon. Julia Letlow`. |
| `filer_status` | varchar | Always. | As printed: `Member`, `Former Member`. |
| `state_district` | varchar | Always. | As printed: `LA05`. |
| `transaction_id` | varchar | On the 27 that amend or delete. | Ten digits, the filing system's number of the trade that is corrected. The original does not show it. |
| `filing_status` | varchar | Always. | `New` 15,031, `Amended` 22: a correction of a trade reported before, `Deleted` 5: one withdrawn. |
| `owner_code` | varchar | 8,315. Null where left blank. | `SP` 5,865, `JT` 1,827, `DC` 623. [Blank need not mean the filer](schedules_and_value_bands.md#owner-labels). |
| `owner_name` | varchar | As `owner_code`. | `spouse`, `joint`, `dependent child`. |
| `asset` | varchar | Always. | The whole cell as one line, ticker and code included: `3M Company Common Stock (MMM) [ST]`. |
| `asset_type_code` | varchar | On all of 2025 and 2026. By one sample a year, not on the forms to January 2018, and on those since February 2019. | [Code](schedules_and_value_bands.md#asset-codes) in brackets that ends `asset`, chosen by the filer: `ST` 13,540, `GS` 879, `OT` 238. |
| `asset_type_name` | varchar | As `asset_type_code`, if it is in `asset_types`. | The House's words for it. |
| `ticker` | varchar | 13,684: every `ST` and `OP`, 70 of the 238 `OT`. | What stands in parentheses at the end of `asset`, where it has [the form of a ticker](clean_tables.md#how-the-trades-are-read). Not checked against any list. |
| `transaction_type_code` | varchar | Always. | As written: `P` 7,690, `S` 4,372, `S (partial)` 2,924, `E` 72. |
| `transaction_type_name` | varchar | Always. | `purchase`, `sale`, `partial sale`, `exchange`. |
| `transaction_date` | date | Always. | Day of the trade as typed: one is in 2028. |
| `notification_date` | date | Always. | Day the filer heard of it, as typed: 49 are before the trade. |
| `amount` | varchar | Always. | As written: a [band](schedules_and_value_bands.md#value-bands), on 17 an exact amount, on 13 `Spouse/DC Over $1,000,000`. |
| `amount_low` | double | Always. | Lower end in dollars. For `Over $1,000,000` it is 1000000; for an exact amount, that. |
| `amount_high` | double | Null where the band is "over". | Upper end in dollars. For an exact amount the same as `amount_low`. |
| `capital_gain_over_200` | boolean | On all of 2025 and 2026. Null where the form has no such box: by the samples, to January 2018. | Whether the box "Cap. Gains > $200?" is ticked: 2,522. |
| `subholding_of` | varchar | 13,241. | Account or vehicle the asset is held in, as the filer names it, with `>` between levels: `W.S.B Trust > UBS Financial Services 26`. |
| `description` | varchar | 2,020. | The filer's words, as one line: terms of an option, rate of a bond. |
| `location` | varchar | 267. | Place of an asset, mostly just `US`. |
| `comments` | varchar | 306. | The filer's words on this trade, as one line. |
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
| `filer_name` | varchar | On parsed PTRs, as all below. | As printed, with the title. |
| `filer_status` | varchar | On parsed PTRs. | `Member` 914, `Former Member` 1. |
| `state_district` | varchar | On parsed PTRs. | As printed: `LA05`. |
| `signed_by` | varchar | On parsed PTRs. | Name under "Digitally Signed". |
| `signed_date` | date | On parsed PTRs. | Day under "Digitally Signed", the `filing_date` of the index on all 915. |
| `initial_public_offering` | boolean | On parsed PTRs. | The answer to whether shares were bought in an initial public offering: yes on 3. |
| `comments` | varchar | 21. | The filer's words on the whole report, as one line, such as that an adviser trades without asking. |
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
| `dd_effective_date` | date | Always. | UTC day of `dd_as_at_date`. |
| `dd_as_at_date` | timestamptz | Always. | When the House's e-filing site served the list. |
| `dd_sourced_at` | timestamptz | Always. | Start of the scrape that landed the list. |
