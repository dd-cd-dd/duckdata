# Senate financial disclosure reports: clean tables data dictionary (`duckdata.data.senate.financial_disclosures.*`)

Derivation, queries and checks: [clean_tables.md](clean_tables.md). Types and comments: [V47](../../../../incubator/V47__data_senate_financial_disclosures.sql), [V48](../../../../incubator/V48__data_senate_ptr_transactions.sql), [V49](../../../../incubator/V49__data_senate_annual_report_parts.sql). Counts are of the list read on 2026-12-31, those from inside reports of the 5,555 pages held on 2027-01-01 at 03:57 UTC, all that open. "With its page" means that the value comes from the report's page: null where `page_status` is not `held`.

## Tables

| Table | Grain and key | Rows | Raw that feeds it (`duckdata.raw.senate.financial_disclosures`) |
|---|---|---:|---|
| [`duckdata.data.senate.financial_disclosures.reports`](#duckdatadatasenatefinancial_disclosuresreports) | One row per report that any landing of the list names: `report_id`. | 5,745 | `reports`, `searches`, `report_pages`, `reports_not_opened` |
| [`duckdata.data.senate.financial_disclosures.ptr_reports`](#duckdatadatasenatefinancial_disclosuresptr_reports) | One row per periodic transaction report (PTR) of `reports`, read or not: `report_id`. | 2,448 | `reports`, `report_pages` |
| [`duckdata.data.senate.financial_disclosures.ptr_transactions`](#duckdatadatasenatefinancial_disclosuresptr_transactions) | One row per trade on a PTR filed online whose page is held: (`report_id`, `line_no`). | 16,953 from 1,839 PTRs read | `report_pages`, `reports` |
| [`duckdata.data.senate.financial_disclosures.annual_reports`](#duckdatadatasenatefinancial_disclosuresannual_reports) | One row per annual, new filer, candidate or termination report of `reports`, read or not: `report_id`. | 2,476 | `report_pages`, `reports` |
| [`duckdata.data.senate.financial_disclosures.annual_report_parts`](#duckdatadatasenatefinancial_disclosuresannual_report_parts) | One row per Part of each of them whose page was read: (`report_id`, `part`). | 20,427 from 1,857 reports read | `report_pages`, `reports` |
| [`duckdata.data.senate.financial_disclosures.honoraria`](#duckdatadatasenatefinancial_disclosureshonoraria) | One row per line of Part 1: (`report_id`, `line_no`). | 1,957 from 1,857 reports read | `report_pages`, `reports` |
| [`duckdata.data.senate.financial_disclosures.earned_income`](#duckdatadatasenatefinancial_disclosuresearned_income) | One row per line of Part 2: (`report_id`, `line_no`). | 4,123 from 1,857 reports read | `report_pages`, `reports` |
| [`duckdata.data.senate.financial_disclosures.assets`](#duckdatadatasenatefinancial_disclosuresassets) | One row per line of Part 3: (`report_id`, `line_no`). | 136,523 from 1,857 reports read | `report_pages`, `reports` |
| [`duckdata.data.senate.financial_disclosures.annual_transactions`](#duckdatadatasenatefinancial_disclosuresannual_transactions) | One row per line of Parts 4a and 4b: (`report_id`, `part`, `line_no`). | 56,694 from 1,857 reports read | `report_pages`, `reports` |
| [`duckdata.data.senate.financial_disclosures.gifts`](#duckdatadatasenatefinancial_disclosuresgifts) | One row per line of Part 5: (`report_id`, `line_no`). | 102 from 1,857 reports read | `report_pages`, `reports` |
| [`duckdata.data.senate.financial_disclosures.travel`](#duckdatadatasenatefinancial_disclosurestravel) | One row per line of Part 6: (`report_id`, `line_no`). | 326 from 1,857 reports read | `report_pages`, `reports` |
| [`duckdata.data.senate.financial_disclosures.liabilities`](#duckdatadatasenatefinancial_disclosuresliabilities) | One row per line of Part 7: (`report_id`, `line_no`). | 3,773 from 1,857 reports read | `report_pages`, `reports` |
| [`duckdata.data.senate.financial_disclosures.positions`](#duckdatadatasenatefinancial_disclosurespositions) | One row per line of Part 8: (`report_id`, `line_no`). | 4,425 from 1,857 reports read | `report_pages`, `reports` |
| [`duckdata.data.senate.financial_disclosures.agreements`](#duckdatadatasenatefinancial_disclosuresagreements) | One row per line of Part 9: (`report_id`, `line_no`). | 2,428 from 1,857 reports read | `report_pages`, `reports` |
| [`duckdata.data.senate.financial_disclosures.compensation`](#duckdatadatasenatefinancial_disclosurescompensation) | One row per line of Part 10: (`report_id`, `line_no`). | 1,703 from 1,857 reports read | `report_pages`, `reports` |
| [`duckdata.data.senate.financial_disclosures.extension_notices`](#duckdatadatasenatefinancial_disclosuresextension_notices) | One row per notice made online whose page is held: `report_id`. | 752 | `report_pages`, `reports` |
| [`duckdata.data.senate.financial_disclosures.report_files`](#duckdatadatasenatefinancial_disclosuresreport_files) | One row per file that a page held shows: `document_id`. | One per image or attachment | `report_pages`, `documents` |
| [`duckdata.data.senate.financial_disclosures.report_texts`](#duckdatadatasenatefinancial_disclosuresreport_texts) | One row per report filed online whose page is held: `report_id`. | 4,440 | `report_pages` |
| [`duckdata.data.senate.financial_disclosures.search_filters`](#duckdatadatasenatefinancial_disclosuressearch_filters) | One row per value of a filter of the site's search: (`facet`, `code`). | 59 | `searches` |
| [`duckdata.data.senate.financial_disclosures.documents`](#duckdatadatasenatefinancial_disclosuresdocuments) | One row per file held: `document_id`. | One per file landed | `documents` |
| [`duckdata.data.senate.financial_disclosures.pages`](#duckdatadatasenatefinancial_disclosurespages) | One row per page of a PDF held: (`document_id`, `page_no`). | One per page | `documents` |

| All tables | |
|---|---|
| Rebuilt | Whole and together, but for `documents` and `pages`, which take only files that are new or replaced. |
| Presence | "Always" is a not-null constraint. A null says that the source states nothing, or that the page is not held. |
| Row order | Not guaranteed: use `order by`. |
| Lineage columns | `dd_effective_date` (day of filing; of `search_filters` the day read), `dd_as_at_date`, `dd_sourced_at` end every table: [ARCHITECTURE.md](../../../dev/ARCHITECTURE.md#lineage). |

## Report kinds

| `report_kind` | `report_type_code` | Reports | On paper | Title |
|---|---|---:|---:|---|
| `annual` | `7` | 1,928 | 438 | `Annual Report for CY 2015`; on paper `Annual Report` |
| `candidate` | `7` | 501 | 0 | `Candidate Report`. Also of today's Senators, from when they ran |
| `new_filer` | `7` | 13 | 0 | `New Filer Report for 01/06/2020`, of an appointed Senator |
| `termination` | `7` | 34 | 3 | `Termination Report for 01/03/2021`; on paper `Termination` |
| `ptr` | `11` | 2,448 | 605 | `Periodic Transaction Report for 05/20/2015` |
| `extension` | `10` | 793 | 41 | `Annual Report for 2016 Due Date Extension 1`; on paper `Report Due Date Extension` |
| `blind_trust` | `14` | 23 | 23 | `Blind Trust` |
| `miscellaneous` | `15` | 5 | 5 | `Miscellaneous Information` |

## `duckdata.data.senate.financial_disclosures.reports`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `report_id` | varchar | Always. | Key. The UUID in the address, its case as sent: upper on 619 paper reports. Joins all the tables. |
| `report_kind` | varchar | Always. | [Kind](#report-kinds), from the title. |
| `title` | varchar | Always. | As listed, runs of spaces made one: `Periodic Transaction Report for 05/20/2015 (Amendment 1)`. |
| `is_paper` | boolean | Always. | Filed on paper, 1,115: all to 2013, and fewer each year since. Its page shows images only, which are in `report_files`. |
| `is_amendment` | boolean | Always. | The title says `(Amendment n)`, or `(Amendment)` on paper: 974. Online it restates the whole report; on paper it may hold a few pages. |
| `amendment_no` | bigint | 746. Null on an original and on paper. | 1 for the first amendment. Paper amendments have no number. |
| `amends_report_id` | varchar | 666. Null on an original, on paper, and where it is not listed or unclear which it is. | The version before this one: of an amendment 2, amendment 1. [Rule](clean_tables.md#versions-of-a-report). |
| `amended_by_report_id` | varchar | 666. Null where there is none, or it is unclear which. | The version after this one: the inverse of `amends_report_id`. |
| `is_superseded` | boolean | Null where a later version may be of this report or of another. | True if a later version is listed. Keep `is_superseded is not true` for one version of each. |
| `report_year` | bigint | Null on PTRs and paper. On candidate, new filer and most termination reports only once their page is held. | Annual report and notice: the calendar year covered, from the title. Others: the year eFD files the report under, from its page; mostly the year of filing. |
| `report_date` | date | PTRs, and termination and new filer reports whose title has a day. | Of a PTR the day of its first filing, in Washington, also on an amendment: count delays to it. On paper `filing_date`. Of the others the day the term ended or began. [Why not the title's day](clean_tables.md#rules-from-raw). |
| `filing_date` | date | Always. | Day of filing online; day of receipt on paper. 2012-01-13 on. `date_filed` in raw. |
| `filed_at` | timestamp | With its page. Never on paper. | Day and time on the page, which names no time zone. It is Washington's by all signs. |
| `filer_name` | varchar | Always. | `first_name`, `last_name`, `name_suffix`. In capitals on most paper reports. To count people use `bioguide_id`. |
| `first_name` | varchar | Always. | As listed, with middle names and nicknames: `RAFAEL EDWARD (TED)`. On one report `SENATOR TODD`. |
| `last_name` | varchar | Always. | As listed, up to the comma. |
| `name_suffix` | varchar | 378. | As listed, after the comma or at the end of the first name: `Jr`, `Jr.`, `JR`, `II`, `III`, `IV`. |
| `bioguide_id` | varchar | 5,271: all Senators and former Senators, and 47 reports of 12 candidates who sit or sat in Congress. | Id in the [Biographical Directory](https://bioguide.congress.gov/), [found by name, State and day](clean_tables.md#people). Null for candidates who never sat, and for a new Senator until `house members` is built again. |
| `filer_type_code` | varchar | Always. | `1` Senator (3,924), `4` candidate (521), `5` former Senator (1,300). |
| `filer_type_name` | varchar | Always. | The code in words. **What the filer is today**, on reports of any age. |
| `state_code` | varchar | 5,517. Null on 228 that no state lists, all of Senators or former Senators. | Postal code of the state whose filter lists the report. |
| `state_name` | varchar | As `state_code`. | The state in words. |
| `office` | varchar | Always. | As listed: `Carper, Thomas R. (Senator)`, `Senator`, `Candidate (Candidate)`. The words in parentheses are of the time of filing. |
| `listed_name` | varchar | Always. | `last_name` and `first_name` of raw, with what `filer_name` leaves out: `Duckworth, 2242854, Tammy`. |
| `name_on_page` | varchar | With its page. Never on paper. | `The Honorable Patrick J Toomey`; on an extension notice without `The Honorable` or `Mr.` |
| `office_on_page` | varchar | With its page, if in parentheses after the name. Null for candidates. | `Former Senator`, or the name of the office today: `Graham, Lindsey`. |
| `candidacy_state_code` | varchar | Candidates' reports, with its page. | `State of Candidacy`. Equal to `state_code` on all held. |
| `candidacy_date` | date | Candidates' reports whose filer gave it. | `Candidacy Commenced`. Typed by the filer. |
| `report_type_code` | varchar | Always. | The site's filter: `7`, `10`, `11`, `14`, `15`. Coarser than `report_kind`. |
| `report_type_name` | varchar | Always. | The code in words, from `search_filters`. |
| `filing_certified` | boolean | With its page. Never on paper or notices. | The box before `I certify that the statements I have made on this form are true ...`. |
| `filing_cannot_be_edited` | boolean | As `filing_certified`. | The box before `I understand that reports cannot be edited once filed ...`. |
| `filing_omitted_assets` | boolean | As `filing_certified`, without PTRs, which have no such box. | The box before `I omitted assets because they meet the three-part test for exemption`. True means that assets are missing from the report. |
| `filer_comments` | varchar | Annual and like reports with comments. | The comments at the end of the report, as one line. |
| `page_image_count` | bigint | With its page. | Images the page shows: the pages of a paper report. 0 on one filed online. |
| `attachment_count` | bigint | With its page. | Files attached to an annual or like report. |
| `url` | varchar | Always. | Address of the report. The site first asks a reader to agree to its terms. |
| `page_status` | varchar | Always. | `held`: read into this row. `not_opened`: listed, but the site leads back to the search. `not_fetched`: not asked for yet. |
| `not_opened_answer` | varchar | Reports that did not open when last asked for. | `302 /search/`, on all. With `page_status` `held` the page was read at another time. |
| `is_listed` | boolean | Always. | In the list as last read. False once the site takes the report down: eFD drops Senators six years after they leave. |

## `duckdata.data.senate.financial_disclosures.ptr_reports`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `report_id` | varchar | Always. | Key. Joins `reports` and `ptr_transactions`. |
| `parse_status` | varchar | Always. | `parsed`: every line is in `ptr_transactions`, as many as the page states. `checks_failed`: every line is, but the page states others. `unparsed_layout`: not as known, no lines. `unparsed_scan`: on paper. `not_opened`, `not_fetched`: no page, as in `reports`. [Rule](clean_tables.md#trades). |
| `parse_problems` | varchar | `unparsed_layout` and `checks_failed`. | The line that could not be read, or the two sets of counts: all, self, joint, spouse, child. |
| `transaction_count` | bigint | `parsed` and `checks_failed`. | Its rows in `ptr_transactions`. |
| `stated_transaction_count` | bigint | As `transaction_count`. | `(181 transactions total)` above the table of the page. |
| `stated_self_count`, `stated_joint_count`, `stated_spouse_count`, `stated_child_count` | bigint | As `transaction_count`. | `13 Self`, `52 Joint`, `116 Spouse`, `0 Dependent Child` beside it. |
| `title` | varchar | Always. | As in `reports`: `Periodic Transaction Report for 05/20/2015 (Amendment 1)`. |
| `report_date` | date | Always. | As in `reports`: the day of the first filing, also on an amendment. |
| `filing_date` | date | Always. | As in `reports`. |
| `filer_name` | varchar | Always. | As in `reports`. |
| `bioguide_id` | varchar | On all listed. | As in `reports`. |
| `state_code` | varchar | As in `reports`. | As in `reports`. |
| `is_amendment` | boolean | Always. | As in `reports`: 191 online, 32 on paper. |
| `amendment_no` | bigint | Amendments online. | As in `reports`. |
| `amends_report_id`, `amended_by_report_id` | varchar | 180 each, online only. | The version before and the one after. [Rule](clean_tables.md#versions-of-a-report). |
| `is_superseded` | boolean | Null where unclear. | As in `reports`. |
| `url` | varchar | Always. | As in `reports`. |

## `duckdata.data.senate.financial_disclosures.ptr_transactions`

Counts are of the 16,953 rows from the 1,839 PTRs read. What the page shows: [periodic_transactions.md](periodic_transactions.md#how-the-page-shows-a-trade).

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `report_id` | varchar | Always. | The report whose page has the line. Joins `ptr_reports` and `reports`. Key with `line_no`. |
| `line_no` | bigint | Always. | Place on the page, from 1 at the top. |
| `transaction_no` | bigint | Always. | `#` on the page, mostly from the highest down. Not a key: a few reports have a number twice. |
| `transaction_date` | date | Always. | Day of the trade as the filer gives it. 12 are after the day of filing: slips of the filer, kept. |
| `owner` | varchar | Always. | `joint` 7,125, `spouse` 6,288, `self` 3,164, `dependent_child` 376, seen from the filer: the [words shared with the House](clean_tables.md#words-shared-with-the-house). |
| `owner_as_published` | varchar | Always. | `Joint`, `Spouse`, `Self`, `Child`. |
| `transaction_type` | varchar | Always. | `purchase` 8,718, `sale_full` 4,614, `sale_partial` 3,485, `exchange` 136: the [words shared with the House](clean_tables.md#words-shared-with-the-house). |
| `transaction_type_as_published` | varchar | Always. | `Purchase`, `Sale (Full)`, `Sale (Partial)`, `Exchange`. |
| `ticker` | varchar | 12,787. | Symbol as on the page, of its day. Of an exchange that of the asset given. |
| `asset_name` | varchar | Always. | As the filer has it. Of an exchange the asset given. |
| `asset_type` | varchar | As `asset_type_as_published`. | `stock`, `option`, `corporate_bond`, ...: the [words shared with the House](clean_tables.md#words-shared-with-the-house). |
| `asset_type_as_published` | varchar | All but 917, filed in 2014 and 2015. | `Stock` 12,436, `Municipal Security` 1,225, `Other` 1,037, `Stock Option` 579, `Corporate Bond` 473, `Commodities/Futures Contract` 146, `Non-Public Stock` 133, `Cryptocurrency` 7. |
| `amount` | varchar | Always. | [Band](what_a_report_contains.md#bands) as written: `$1,001 - $15,000`. |
| `amount_low` | double | Always. | Lower bound in dollars, 1,001. 50,000,000 for `Over $50,000,000`, which the amount is above. |
| `amount_high` | double | All but those of an open band, 2. | Upper bound in dollars, 15,000. |
| `comment` | varchar | 1,551. | The filer's words: an account, a correction, an explanation. |
| `received_ticker` | varchar | Some exchanges. | Symbol of the asset received. |
| `received_asset_name` | varchar | 95 of 136 exchanges. | The asset received. |
| `bond_coupon` | varchar | Corporate bonds and municipal securities. | `Rate/Coupon` as typed: `5.0%`, `3.25`. |
| `bond_coupon_percent` | double | 1,618 of 1,698 bonds. | The rate in percent. Null if it was typed without the sign. |
| `bond_maturity` | varchar | Corporate bonds and municipal securities. | `Matures` as typed: `12/01/2029`, `08/15/31`. |
| `bond_maturity_date` | date | All but 1 bond, typed with a year of three digits. | That day; two digits of a year are 20xx. |
| `option_type` | varchar | Stock options. | With every page landed `Put` 382, `Call` 114, `Short Sale` 76, `Neither` 7. Not whether the option was bought or written. |
| `option_strike_price` | double | Stock options. | `Strike price`, in dollars. |
| `option_expiry` | varchar | Stock options. | `Expires` as typed. |
| `option_expiry_date` | date | Stock options. | That day, read as `bond_maturity_date` is. |
| `company` | varchar | Non-public stock, and some of type `Other`. | `Company`. |
| `company_location` | varchar | Where given: 377 of 386. | The place in parentheses after it: `Philadelphia, PA`, `Bengaluru, India`. |
| `asset_description` | varchar | Non-public stock, and some of type `Other`. | `Description`. |
| `crypto_platform` | varchar | Cryptocurrency. | `Exchange/Platform`: `OTC`. |
| `filer_name`, `bioguide_id`, `state_code`, `url` | as in `reports` | As in `reports`. | Of the report. |
| `report_date` | date | Always. | Day of the first filing. The days from trade to report run to this one. |
| `filing_date` | date | Always. | Day this version was filed: of an amendment often a year later. |
| `is_amendment`, `amendment_no`, `amends_report_id`, `is_superseded` | as in `reports` | As in `reports`. | Of the report. An amendment repeats the trades it does not change: count with `is_superseded is not true`. |

## `duckdata.data.senate.financial_disclosures.annual_reports`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `report_id` | varchar | Always. | Key: joins reports, annual_report_parts and the tables of the Parts. |
| `parse_status` | varchar | Always. | `parsed`: every line of every Part is a row. `checks_failed`: so it is, but a number on the page is missing or there twice. `parsed_with_gaps`: at least one Part could not be read. `unparsed_layout`: none. `unparsed_scan`: on paper. `not_opened`, `not_fetched`: no page, as in `reports`. [Rule](clean_tables.md#parts-of-annual-reports). |
| `parse_problems` | varchar | All but `parsed`, of reports read. | Each Part with what is odd: `Part 3: 5 follows 3`. |
| `line_count` | bigint | Reports read. | Lines in the tables of its Parts, together. |
| `title` | varchar | Always. | As in reports. |
| `report_date` | date | New filer and termination reports with a day in the title. | As in `reports`. |
| `amendment_no` | bigint | Amendments online. | As in `reports`. |
| `amends_report_id` | varchar | As in `reports`. | The version before it. [Rule](clean_tables.md#versions-of-a-report). |
| `amended_by_report_id` | varchar | As in `reports`. | The version after it. |
| `attachment_count` | bigint | With its page. | Files attached; `report_files` has them. |
| `filer_comments` | varchar | Few reports. | Comments at the end of the report, as one line. |
| `filer_name`, `bioguide_id`, `state_code`, `report_kind`, `report_year`, `filing_date`, `is_amendment`, `is_superseded`, `url` | as in `reports` | As in `reports`. | As in `reports`. |

## `duckdata.data.senate.financial_disclosures.annual_report_parts`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `report_id` | varchar | Always. | The report: joins annual_reports and reports; key with part. |
| `part` | varchar | Always. | 1, 2, 3, 4a, 4b, 5, 6, 7, 8, 9 or 10. |
| `part_name` | varchar | Always. | Heading of the Part: Assets, Liabilities, ... |
| `answer` | varchar | Null for `4a`, which asks nothing, and where the Part failed. | `Yes`: lines follow. `No`: the filer declares to have nothing. `Not required`: 4b, 5 and 6 of candidates and new filers. `This is not my first report.`: 10. |
| `line_count` | bigint | Null where the Part failed. | Its rows in the table of the Part. 0 for 4a may mean no trades or not asked: see `report_kind`. |
| `parse_status` | varchar | Always. | `parsed`, `checks_failed` or `unparsed_layout`. |
| `parse_problems` | varchar | All but `parsed`. | `5 follows 3`, or the line and the cell that could not be read. |
| `filer_name`, `bioguide_id`, `state_code`, `report_kind`, `report_year`, `filing_date`, `is_amendment`, `is_superseded`, `url` | as in `reports` | As in `reports`. | As in `reports`. |

## Tables of the Parts of annual reports

`honoraria`, `earned_income`, `assets`, `annual_transactions`, `gifts`, `travel`, `liabilities`, `positions`, `agreements`, `compensation`: a row per line of a Part. Counts below are from the 1,857 reports read, every version. All have these columns beside their own:

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `report_id` | varchar | Always. | The report whose page has the line. Joins `annual_reports`, `annual_report_parts` and `reports`. Key with `line_no`, in `annual_transactions` with `part` too. |
| `line_no` | bigint | Always. | Place in the table on the page, from 1 at the top. |
| `item_no` | bigint | Always. Not in `assets` (`asset_no`) and `annual_transactions` (`transaction_no`). | `#` on the page. Equal to `line_no`, but for travel on a few pages that number every trip 1. |
| `is_flagged` | boolean | Always. Not in `assets` and `annual_transactions`. | The page has a flag at the line, `Review before filing`: the form's warning to the filer, still there when it was filed. What it is about is not said. |
| `filer_name`, `bioguide_id`, `state_code` | varchar | As in `reports`. | Who filed the report. |
| `report_kind`, `report_year` | varchar, bigint | `report_year` always in these tables so far. | As in `reports`. A candidate's income covers [more than a year](what_a_report_contains.md#which-report-holds-which-part). |
| `filing_date` | date | Always. | As in `reports`. |
| `is_amendment`, `is_superseded` | boolean | `is_superseded` is null where unclear. | As in `reports`. Keep `is_superseded is not true`: an amendment repeats every line. |
| `url` | varchar | Always. | Address of the page. |

## `duckdata.data.senate.financial_disclosures.honoraria`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `payment_date` | date | Always. | Date on the page. One is of 2106: slips of the filer are kept. |
| `activity` | varchar | Always. | Appearance, Speech or Article. |
| `amount_usd` | double | Always. | Exact, in dollars. |
| `payer_name` | varchar | On all so far. | Who paid. |
| `payer_location` | varchar | On all so far. | City and state or country, as typed. |
| `recipient` | varchar | Always. | `A Charity`, `Self` or `Spouse`. [The charity is never named](what_a_report_contains.md#part-1-honoraria). |
| `comment` | varchar | 40. | The filer's words. |

## `duckdata.data.senate.financial_disclosures.earned_income`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `recipient` | varchar | Always. | Who was paid: Self or Spouse. |
| `income_type` | varchar | Always. | `Salary`, `Retirement`, `Royalties (Advance)`, or `Other (...)` with the filer's word. |
| `payer_name` | varchar | On all so far. | Who paid. |
| `payer_location` | varchar | On all so far. | City and state or country, as typed. |
| `amount` | varchar | Always. | As written: `$9,500.00` for the filer, always `> $1,000` for a spouse. |
| `amount_low` | double | Always. | That figure. 1,000 for `> $1,000`, which the income is above. |
| `amount_high` | double | All of the filer, none of a spouse. | The same figure. |
| `comment` | varchar | 281. | The filer's words. |

## `duckdata.data.senate.financial_disclosures.assets`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `asset_no` | varchar | Always. | Number on the page, a text: `2.1` is held in `2`, `2.1.4` in `2.1`. Not a key: [a few pages skip or repeat one](clean_tables.md#parts-of-annual-reports). |
| `parent_asset_no` | varchar | Holdings. | `asset_no` of the line it is held in. On a few pages that line is missing. |
| `has_holdings` | boolean | Always. | Other lines are held in it: an account, a company, a trust. Nearly all such lines have no value of their own. |
| `ticker` | varchar | About half. | The symbol, where the filer picked the asset from the form's list. |
| `asset_name` | varchar | All but lines left empty. | As the filer has it, without the ticker that the page puts before it. |
| `asset_category` | varchar | Always. | `Corporate Securities`, `Mutual Funds`, `Bank Deposit`, ...: [the group](what_a_report_contains.md#types-of-asset). |
| `asset_type` | varchar | Always. | `stock`, `mutual_fund`, `retirement_account`, `real_estate`, ...: the type, or where it has none of its own there the category, in the [words shared with the House](clean_tables.md#words-shared-with-the-house). |
| `asset_type_as_published` | varchar | Categories that have types. | `Stock`, `Mutual Fund`, `IRA`, `Residential`, ...: the kind within the group. |
| `owner` | varchar | Always. | `self`, `spouse`, `joint` or `dependent_child`, seen from the filer. |
| `owner_as_published` | varchar | Always. | `Self`, `Spouse`, `Joint` or `Child`. |
| `value` | varchar | All but lines with `--`, mostly accounts. | [Band](what_a_report_contains.md#bands) as written, `Unascertainable`, or `Over $1,000,000 and held independently by spouse or dependent child`. |
| `value_low` | double | As `value`, but not `Unascertainable`. | Lower bound in dollars. 0 for `None (or less than $1,001)`; 1,000,000 for `Over $1,000,000 ...`, which the value is above. |
| `value_high` | double | As `value_low`, but not for a band that is open. | Upper bound in dollars. 1,000 for `None (or less than $1,001)`. |
| `income_types` | varchar | Where the filer ticked any. | As listed, one text: `Dividends, Capital Gains, Other (Return of Capital)`. |
| `income` | varchar | All but lines left empty, or with an exact amount only. | Band for all its income types together. |
| `income_low` | double | As `income`. | Lower bound in dollars. 0 for `None (or less than $201)`. |
| `income_high` | double | As `income`, but not for a band that is open. | Upper bound in dollars. |
| `income_other_amount` | double | All lines with a type `Other (...)`. | Exact income of that type, which the page writes `Other $5,501.00` beside or in place of a band. One is below zero. The page does not say whether the band includes it: some bands do by their size, some cannot. |
| `account_types` | varchar | Bank deposits. | `Type`: `Checking, Savings`. |
| `company` | varchar | 8,068. | Company, of business entities, non-public stock and receivables. |
| `institution` | varchar | 1,155. | Institution, of education savings plans. |
| `provider` | varchar | 1,133. | Provider, of annuities and life insurance. |
| `debtor` | varchar | 224. | Debtor, of receivables from a person. |
| `asset_location` | varchar | Bank deposits, real estate, farms, business entities, non-public stock, funds, `Other`. | The place in parentheses: `Edina, MN`, `Fairmont, West Virginia`. |
| `asset_description` | varchar | Property, funds, companies, `Other`. | `Description`, without the place after it. |
| `bond_coupon` | varchar | 11,621. | Rate/Coupon as typed, of bonds: 5.0%, 3.25. |
| `bond_coupon_percent` | double | 9,535. | That rate in percent. |
| `bond_maturity` | varchar | 11,621. | Matures as typed: 12/01/2029, 9/15/29. |
| `bond_maturity_date` | date | 11,339. | That day, a year of two digits taken as 20xx. |
| `option_type` | varchar | Stock options. | With every page landed `Put` 833, `Call` 270, `Neither` 222, `Short Sale` 7: shares sold short, which one Senator lists as an option with the price they were sold at. |
| `option_strike_price` | double | 1,332. | Strike price of an option in dollars. |
| `option_expiry` | varchar | 1,332. | Expires as typed, of stock options. |
| `option_expiry_date` | date | 1,330. | That day, read as bond_maturity_date is. |
| `crypto_platform` | varchar | 56. | Exchange/Platform, of cryptocurrency. |
| `work_title` | varchar | 3. | Title, of book publishing rights. |
| `publisher` | varchar | 3. | Publisher, of those rights. |
| `comment` | varchar | 15,314. | Filer comment, under the name. |

## `duckdata.data.senate.financial_disclosures.annual_transactions`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `part` | varchar | Always. | `4a`: copied by eFD from the filer's online PTRs. `4b`: entered by the filer, trades that are not in 4a. |
| `transaction_no` | bigint | Always. | `#` on the page. |
| `transaction_date` | date | Always. | As the filer gives it. A few in 4b are of years such as 217 and 2108. |
| `owner` | varchar | Always. | `self`, `spouse`, `joint` or `dependent_child`, seen from the filer. |
| `owner_as_published` | varchar | Always. | `Self`, `Spouse`, `Joint` or `Child`. |
| `transaction_type` | varchar | Always. | `purchase`, `sale_full`, `sale_partial` or `exchange`. |
| `transaction_type_as_published` | varchar | Always. | `Purchase`, `Sale (Full)`, `Sale (Partial)` or `Exchange`. |
| `ticker` | varchar | 45,077. | As on the page, of its day; of an exchange the asset given. |
| `asset_name` | varchar | Always. | As the filer has it; of an exchange the asset given. |
| `amount` | varchar | Always. | Band as on the page: $1,001 - $15,000. |
| `amount_low` | double | Always. | Lower bound of the band in dollars; of Over $50,000,000 that figure. |
| `amount_high` | double | On all so far. | Upper bound of the band in dollars. |
| `comment` | varchar | 6,575. | The filer's words. |
| `received_ticker` | varchar | 131. | Of the asset received in an exchange. |
| `received_asset_name` | varchar | 167. | Asset received in an exchange. |
| `bond_coupon` | varchar | 1,777. | Rate/Coupon as typed, of bonds: 5.0%, 3.25. |
| `bond_coupon_percent` | double | 1,668. | That rate in percent. |
| `bond_maturity` | varchar | 1,777. | Matures as typed: 12/01/2029, 9/15/29. |
| `bond_maturity_date` | date | 1,774. | That day, a year of two digits taken as 20xx. |
| `option_type` | varchar | 560. | Put, Call or Neither, of stock options. |
| `option_strike_price` | double | 560. | Strike price of an option in dollars. |
| `option_expiry` | varchar | 560. | Expires as typed, of stock options. |
| `option_expiry_date` | date | 560. | That day, read as bond_maturity_date is. |
| `company` | varchar | 307. | Company, of non-public stock and some others. |
| `company_location` | varchar | 295. | Place in parentheses after the company: Philadelphia, PA. |
| `asset_description` | varchar | 298. | Description, mostly of non-public stock. |
| `crypto_platform` | varchar | None yet. | `Exchange/Platform`, as in `ptr_transactions`. |

## `duckdata.data.senate.financial_disclosures.gifts`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `gift_date` | date | Always. | Date on the page. |
| `recipient` | varchar | Always. | Self, Spouse or a dependent child. |
| `gift` | varchar | Always. | What was given, in the filer's words. |
| `value_usd` | double | Always. | Exact, in dollars. |
| `donor_name` | varchar | On all so far. | Who gave it. |
| `donor_location` | varchar | On all so far. | City and state or country, as typed. |
| `comment` | varchar | None so far. | The filer's words. |

## `duckdata.data.senate.financial_disclosures.travel`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `travel_dates` | varchar | Always. | As on the page: 02/19/2016 to 02/22/2016. |
| `start_date` | date | Always. | First day. |
| `end_date` | date | All but trips with one day given. | Last day. |
| `travelers` | varchar | Always. | Self, Spouse, Dependent Child: all who went. |
| `travel_type` | varchar | Always. | Outside activity, Privately-Sponsored, Personal friendship, ... |
| `itinerary` | varchar | On all so far. | In the filer's words: DC to Tokyo, Japan and return. |
| `reimbursed_for` | varchar | On all so far. | In the filer's words: Airfare, Lodging, Meals. |
| `amount_usd` | double | Few. | The amount under `Reimbursed For`, which the form does not ask for. |
| `payer_name` | varchar | On all so far. | Who paid. |
| `payer_location` | varchar | On all so far. | City and state or country, as typed. |
| `comment` | varchar | 199. | The filer's words. |

## `duckdata.data.senate.financial_disclosures.liabilities`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `incurred_year` | bigint | Always. | Year the debt was incurred. |
| `owner` | varchar | Always. | `self`, `spouse`, `joint` or `dependent_child`, in the [words shared with the House](clean_tables.md#words-shared-with-the-house). |
| `owner_as_published` | varchar | Always. | Who owes it, the page's "Debtor": `Self`, `Spouse`, `Joint` or `Child`. |
| `liability_type` | varchar | Always. | `Mortgage`, `Line of Credit`, `Promissory Note`, ..., or `Other (...)` with the filer's word. |
| `points` | varchar | 2,262. | Points paid, as typed: 0, None, .375. |
| `rate` | varchar | On all so far. | As on the page, which adds the sign to what was typed: `3.375%`, `Prime+2.75%`, `variable%`. |
| `rate_percent` | double | Where the rate is one number. | That number. |
| `term` | varchar | All but a few. | As typed: `30 years`, `30`, `On Demand`. |
| `amount` | varchar | Always. | [Band](what_a_report_contains.md#bands) as written. The highest owed in the period. |
| `amount_low` | double | On all so far. | Lower bound in dollars. 1,000,000 for `Over $1,000,000 (asset held independently by spouse or dependent child)`. |
| `amount_high` | double | All but those of an open band. | Upper bound in dollars. |
| `creditor_name` | varchar | On all so far. | Who is owed. |
| `creditor_location` | varchar | On all so far. | City and state or country, as typed. |
| `comment` | varchar | 1,149. | The filer's words. |

## `duckdata.data.senate.financial_disclosures.positions`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `position_dates` | varchar | Always. | As on the page: Jan 2015 to present. |
| `start_month` | date | Always. | First day of the month it began. |
| `end_month` | date | Positions that ended. | First day of the month it ended. |
| `is_current` | boolean | Always. | The page says to present, as of the day of filing. |
| `position_held` | varchar | Always. | Director, Trustee, ..., or Other (in the filer's words). |
| `entity_name` | varchar | On all so far. | Where it was held. |
| `entity_location` | varchar | On all so far. | City and state or country, as typed. |
| `entity_type` | varchar | Always. | Corporation, Nonprofit Organization, ..., or Other (...). |
| `comment` | varchar | 622. | The filer's words. |

## `duckdata.data.senate.financial_disclosures.agreements`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `agreement_month` | date | Always. | First day of the month on the page: Jul 2009. |
| `party_name` | varchar | On all so far. | Other party. |
| `party_location` | varchar | On all so far. | City and state or country, as typed. |
| `agreement_type` | varchar | Always. | Royalty Agreement, ..., or Other (in the filer's words). |
| `terms` | varchar | On all so far. | Status and terms, in the filer's words. |
| `comment` | varchar | 14. | The filer's words. |

## `duckdata.data.senate.financial_disclosures.compensation`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `source_name` | varchar | On all so far. | Who paid, or was served. |
| `source_location` | varchar | On all so far. | City and state or country, as typed. |
| `duties` | varchar | On all so far. | What the filer did, in their words. |
| `comment` | varchar | 17. | The filer's words. |

## `duckdata.data.senate.financial_disclosures.extension_notices`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `report_id` | varchar | Always. | Key. Joins `reports`, where the notice is a row of kind `extension`. |
| `extended_report_kind` | varchar | Always. | Report the time is for: `annual`, `candidate`, `new_filer`, `termination`. |
| `report_year` | bigint | Always. | Year of that report. With `bioguide_id` and the kind it leads to the report in `reports`. |
| `extension_no` | bigint | Always. | 1 for the first extension of that report, 2 for the next, as its page says. |
| `extension_days` | bigint | Always. | Days granted, as the notice says: up to 90. |
| `new_due_date` | date | Always. | Day the report is now due. |
| `filing_date` | date | Always. | Day of the notice. |
| `is_amendment` | boolean | Always. | The list calls the notice an amendment; its page does not. |
| `amendment_no` | bigint | Null unless `is_amendment`. | 1 for the first amendment. |
| `filer_name` | varchar | Always. | As in `reports`. |
| `bioguide_id` | varchar | Null for most candidates. | As in `reports`. |
| `state_code` | varchar | As in `reports`. | As in `reports`. |
| `notice_form` | varchar | Always. | `regular`, or `generic` on five of May 2015. From the address; the words are the same. |

## `duckdata.data.senate.financial_disclosures.report_files`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | Key. `paper/<report_id>/<page>` or `attachment/<report_id>/<file>`. Joins `documents` and `pages`. |
| `report_id` | varchar | Always. | The report. Joins `reports`. |
| `file_kind` | varchar | Always. | `page_image`, one page of a paper report, or `attachment` to a report filed online. |
| `file_no` | bigint | Always. | From 1 within the report: the page of a scan. |
| `file_title` | varchar | Attachments. | The name the filer gave it: `Romney--2018 PFD Appended Notes.pdf`. |
| `added_at` | timestamp | Attachments. | Day and time it was added, by the clock of the page. |
| `url` | varchar | Always. | Address. An image opens as it is; an attachment needs a signature that the report's page makes anew. |
| `is_held` | boolean | Always. | The file is in `documents`. False: not landed yet, or the site does not have it. |

## `duckdata.data.senate.financial_disclosures.report_texts`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `report_id` | varchar | Always. | Key. Joins `reports`. |
| `report_text` | varchar | Always. | The page from its heading to the comments. A line per paragraph, heading and table row; a tab between the cells of a row; `[x]` or `[ ]` for a box; `--` is the site's own for an empty value. |

## `duckdata.data.senate.financial_disclosures.search_filters`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `facet` | varchar | Always. | `filer_type`, `report_type` or `state`; `all` on the one row for the whole list. |
| `code` | varchar | Always. | Value of the filter, as in the columns `<facet>_code` of `reports`. Empty for `all`. |
| `name` | varchar | Always. | The words beside it on the search form. Empty for `all`. |
| `report_count` | bigint | Always. | Reports the site says it has. A build refuses a list that has not as many. |

## `duckdata.data.senate.financial_disclosures.documents`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | Key. Joins `report_files` and `pages`. |
| `url` | varchar | Always. | Address, without the signature. |
| `media_type` | varchar | Always. | As served: `image/gif` for a page image, `application/pdf`, or `binary/octet-stream` for 6 attachments, which are PDFs too. |
| `bytes` | bigint | Always. | Size. |
| `sha256` | varchar | Always. | Of the file. |
| `page_count` | integer | PDFs that can be read. | Pages of the PDF. |
| `text_page_count` | integer | As `page_count`. | Pages with any text. |
| `text_status` | varchar | Always. | `text`, `partial`, `none` by the pages that have text; `unreadable`; `not_pdf` on every page image: nobody has run OCR. |

## `duckdata.data.senate.financial_disclosures.pages`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always. | The PDF. |
| `page_no` | integer | Always. | From 1. |
| `page_text` | varchar | Always. Empty on a page without text. | Text in the order the file draws it. |
