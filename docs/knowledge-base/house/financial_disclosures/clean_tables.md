# House financial disclosures: how the clean tables are derived

Why `duckdata.data.house.financial_disclosures` has its shape, the rules that turn raw into it, how to query it safely, what a build checks and what a person does when it refuses. Every column is in the [clean data dictionary](financial_disclosures_clean_data_dictionary.md). The DDL and comments are [V43](../../../../incubator/V43__data_house_financial_disclosures.sql), [V44](../../../../incubator/V44__data_house_ptr_transactions.sql) and [V45](../../../../incubator/V45__data_house_report_schedules.sql), the build is [`dd_clean/house/financial_disclosures`](../../../../packages/dd_clean/src/dd_clean/house/financial_disclosures/), the raw tables and the source are in the [sourcing file](../../../sourcing/house/FD_financial_disclosure_reports.md). Counts are of the lists read on 2026-12-31. On a local `duckdata.open_lake()` connection, swap the prefix `duckdata` for `lake`.

## Shape

| Table | Question |
|---|---|
| **`filings`** | **Who filed what, and when? Start here** |
| `documents` | Is its PDF held, how long is it, and has it text? |
| `pages` | What does it say? |
| **`ptr_transactions`** | **Who traded what, when and for how much? A row per trade of the e-filed trade reports** |
| `ptr_reports` | Was a trade report read, does it amend others, when was it signed? |
| **`schedule_a_assets`** | **Who owns what, and what did it bring in? A row per asset of the e-filed annual, candidate and like reports** |
| `schedule_b_transactions` | What did they trade in the year? |
| `schedule_c_earned_income` | Who paid them, or their spouse, for work? |
| `schedule_d_liabilities` | Whom do they owe, and how much? |
| `schedule_e_positions`, `schedule_f_agreements` | Which posts do they hold, what have they agreed on with an employer? |
| `schedule_g_gifts`, `schedule_h_travel`, `schedule_i_charity_payments` | What gifts and trips did they take, which fees went to charity? |
| `schedule_j_compensation` | Who paid a candidate or new filer over $5,000? |
| `investment_vehicles` | Which accounts, trusts and companies hold the assets and the shares traded, and whose are they? |
| **`schedule_reports`** | **Was a report read, what kind is it, how many lines has each schedule, what did the filer answer?** |
| **`notices`** | **Who asked for more time and until when, who withdrew, who says to be under $5,000? A row per letter** |
| `asset_types` | What does `[ST]` after an asset stand for? |

The Clerk lists the filings three times: an index file per year, a search for Members and a search for candidates. None has all of them, so `filings` unites the three and says how often each names a filing.

| Named by | Filings |
|---|---:|
| Index and member search | 23,557 |
| Index and candidate search | 18,210 |
| Index only: 521 withdrawals, 23 extensions, 8 FEC non-filers, 3 candidate reports, 2 gift waivers | 557 |
| Member search only: 975 PTRs of 2012 and 2013, 8 old amendments | 983 |
| Candidate search only: 3 PTRs, 4 old amendments | 7 |
| **All** | **43,314** |

A filing has one PDF, so the address of the PDF is the key of all tables but `asset_types`: `document_id`.

## Rules from raw

| Rule | Why |
|---|---|
| `document_id` of an index row is `ptr-pdfs/<year>/<doc_id>` for type `P`, else `financial-pdfs/<year>/<doc_id>`; that of a search row is in its link | `doc_id` alone is not a key: `9110829` is in six years. Built so, the index and the searches meet on 41,767 filings |
| Rows that repeat whole become one, counted in `index_rows`, `member_search_rows` and `candidate_search_rows` | The index repeats 19 rows, the searches 4 and 15. The three columns add up to the rows in raw |
| Name, seat and type come from the index; where only a search names the filing, from the search | The index has the name in parts. On all 41,767 filings that both name, the two agree today |
| `search_name` and `search_office` are kept beside them | The index is made once a day and the searches answer live, so they can differ for a day |
| A label of the search and a letter of the index stand for each other | They pair one to one on all 41,767, so a filing that has one gets the other. `PTR Amendment` is on no index row: it gets the `P` of its folder |
| `is_amendment` is null on PTRs from folder year 2014 | From then on the searches call every PTR an original. Some do amend an earlier one, and only the PDF says so: `ptr_reports.is_amendment` |
| Runs of spaces become one, outer ones go, and an empty text is null | The searches pad some seats and prefixes: `(CA48      )`. Nothing else in a text is changed |
| `KS/01` becomes `KS01` in `state_district` | One filing has it so. `search_office` keeps it |
| `bioguide_id` is that of the one person who sat in the House for the State on `filing_date`, or up to 400 days before, as the last report comes after the last day; without a date, on June 1 of `folder_year`. Only filings of the member search are looked up | [How all datasets find it](../members/clean_tables.md#which-datasets-have-the-id). 24,470 of 24,540 have one. The others are mostly of father and son of one name, as the Paynes and the Hunters, and of names the lists have otherwise, as Luna and Kamlager |
| Mistyped years, dates and districts stay | `folder_year` `2103`, `filing_date` 3013-06-14, `election_year` `2924`, district 68 of Oklahoma: the right value would be a guess |
| `dd_effective_date` of a filing without a date is the earliest of 31 December of its folder's year, the day of the list and the day its PDF was last changed | An upper bound. [ptr-pdfs/2013/2001355](https://disclosures-clerk.house.gov/public_disc/ptr-pdfs/2013/2001355.pdf) was last changed on 2013-03-20. `documents` and `pages` take the day from `filings` |

## Words shared with the Senate

Where the [Senate's reports](../../senate/financial_disclosures/clean_tables.md#words-shared-with-the-house) state the same fact, the column has the same name there, and the same words in it. What the report prints stays beside it, in the column that ends in `_as_published`. So trades of both chambers go into one query:

```sql
select chamber, owner, transaction_type, count(*) as trades, sum(amount_low) as at_least
from (
    select 'house' as chamber, *
    from duckdata.data.house.financial_disclosures.ptr_transactions
    where filing_status = 'New'
    union all by name
    select 'senate' as chamber, *
    from duckdata.data.senate.financial_disclosures.ptr_transactions
    where is_superseded is not true
)
where transaction_date between '2026-01-01' and '2026-12-31' and asset_type = 'stock'
group by all
order by all;
```

| Column | Word: what the House prints |
|---|---|
| `owner` | `spouse`: `SP`. `joint`: `JT`. `dependent_child`: `DC`. Null: blank, which is the filer or not stated. The Senate also has `self` |
| `transaction_type` | `purchase`: `P`. `sale_full`: `S`. `sale_partial`: `S (partial)`. `exchange`: `E` |
| `report_kind` | By letter of the index: `annual` `O`, `candidate` `C` and an `O` of a candidate, `new_filer` `H`, `termination` `T`, `ptr` `P`, `extension` `X`, `blind_trust` `B`, as in the Senate; `amendment` `A`, `withdrawal` `W`, `below_threshold` `D`, `termination_exemption` `E`, `gift_waiver` `G` and `ptr_waiver` `R` in the House alone. In the tables of the schedules by `report_type`, the report's own title |
| `asset_type` | By [code](schedules_and_value_bands.md#asset-codes), below |

| `asset_type` | `asset_type_as_published` |
|---|---|
| `stock` | `ST` |
| `private_stock` | `PS` |
| `stock_award` | `RS`, `SA` |
| `option` | `OP` |
| `corporate_bond` | `CS` |
| `government_security` | `GS` |
| `asset_backed_security` | `AB` |
| `mutual_fund` | `MF` |
| `exchange_traded_product` | `EF`, `ET` |
| `private_fund` | `HE`, `HN`, `IC` |
| `reit` | `RE`, `RF`, `RN` |
| `cryptocurrency` | `CT` |
| `commodity_or_currency` | `FU`, `FE` |
| `bank_deposit` | `BA` |
| `brokerage_account` | `BK`, `MA` |
| `retirement_account` | `4K`, `IH`, `IR`, `DB`, `PE` |
| `education_savings` | `5C`, `5F`, `5P` |
| `insurance` | `VI`, `WU` |
| `annuity` | `FN`, `VA` |
| `real_estate` | `RP` |
| `farm` | `FA` |
| `mineral_rights` | `MO` |
| `business` | `OL`, `OI` |
| `trust` | `TR`, `EQ`, `DS` |
| `intellectual_property` | `IP` |
| `personal_property` | `CO`, `PM` |
| `receivable` | `DO` |
| `other` | `OT` |

The Senate alone has `structured_note`, `deferred_compensation`, `custodial_account`. A code that is in no list is null and logged by the build.

| Same in both | In `duckdata.data.house` | In `duckdata.data.senate` |
|---|---|---|
| Day of filing: `filing_date` | `filings`, `schedule_reports` | Every table of reports and lines |
| Names: `filer_name`, `first_name`, `last_name`, `name_suffix` | `filings` | `reports` |
| Who: `bioguide_id`, `state_code` | `filings` | Every table of reports and lines |
| Year reported on: `report_year` | `schedule_reports`, the schedules, `notices` | Every table of annual reports |
| `owner`, `asset_name`, `asset_type`, `ticker`, `comment`, `filer_comments` | PTRs and schedules | PTRs and Parts |
| `transaction_type`, `transaction_date`, `amount`, `amount_low`, `amount_high` | `ptr_transactions`, `schedule_b_transactions` | `ptr_transactions`, `annual_transactions` |
| `value_low`, `value_high`, `income_types`, `income_low`, `income_high` | `schedule_a_assets` | `assets` |
| `position_held`, `entity_name` | `schedule_e_positions` | `positions` |
| `liability_type`; `terms`; `activity`, `duties`; `start_date`, `end_date`, `itinerary`; `value_usd`, `amount_usd` | Schedules D, F, I, J, H, G | Parts 7, 8, 1, 10, 6, 5 |
| `new_due_date`, `extension_days` | `notices` | `extension_notices` |
| `parse_status`, `parse_problems` | [One vocabulary](../../../dev/clean-table-patterns.md#parse_status) for all documents | |

These stay apart, as they are not the same:

| House | Senate | Why |
|---|---|---|
| `document_id`, `doc_id` | `report_id` | Each source's own id |
| `pdf_url`, `pdf_status` | `url`, `page_status` | A PDF; a web page |
| `transaction_id`, `filing_status` of a trade | `transaction_no`, `is_superseded` of a report | The House corrects single trades, the Senate files the whole report again |
| `is_amendment` alone | `is_amendment`, `amendment_no`, `amends_report_id` | The House does not say which report is amended, nor number the amendments |
| `source`, `creditor`, `parties` in one cell | Name and location in two | The House has one cell for both |
| `date_incurred`, `agreement_date` as text | `incurred_year`, `agreement_month` | Typed freely; chosen from a list |
| `asset_type_name` | `asset_category` | The House's words for a code; the Senate's group above the type |
| `owner` null | `owner` is `self` | The House leaves out its label for the filer, and for who forgets it. On 177 of 6,912 trades without one the account has an owner |
| `sale_full` where the filer did not mark the sale as partial | `sale_full` as chosen | The House has no code for a full sale |

## How the trades are read

`ptr_transactions` comes from the PDFs in `ptr-pdfs`, not from `pages`: `page_text` runs the cells of a table together, and a tick in a box is a drawing, not text. The build takes each run of text and each box with its place on the page ([`_forms.py`](../../../../packages/dd_clean/src/dd_clean/house/financial_disclosures/_forms.py)) and goes by the columns ([`_trades.py`](../../../../packages/dd_clean/src/dd_clean/house/financial_disclosures/_trades.py)).

| Rule | Why |
|---|---|
| A cell belongs to the last head of the table that begins at or left of it | The columns move a few points from filing to filing, the heads with them |
| A trade begins with the line that has its type or dates, and goes on to the next such line, over the end of a page too | Assets, amounts and descriptions wrap, and a page can end inside a trade |
| A label in lost capitals is known by its first letter and the lengths of its words | Since 2022 `Filing Status` is an `F`, five letters without a name, an `S` and five more |
| To 2021 a capital that the file calls `g` is read as `G` where the number of its glyph says so | The file spells General Electric's ticker `gE`; the page shows `GE` |
| `amount` stays as written; `amount_low` and `amount_high` are its ends | `Over $50,000,000` has no upper end. An exact amount is both ends |
| `ticker` is what ends `asset_name` in parentheses, before the code, if it is one to five capitals, with at most one more part as in `BRK.B` or `EFC$D`; `(Ticker: CCLFX)` and `(Symbol: CWGIX)` count | No list of tickers is asked, so nothing says that it is right. `ETF - TNA` without parentheses gives none, nor does a word such as `NYSE` or `IRA`, a plan such as `401(K)`, or the line's own code. Letters that are also a code or an owner, such as `SP` or `RE`, count only where the line is a share, an option or a stock unit, or has no code |
| The list of accounts below the trades ("Investment Vehicle Details", to 2021 "Asset Class Details") goes to `investment_vehicles` | It gives owner, place and share of an account that the trades only name. Join on `document_id` and `vehicle = subholding_of` |
| ` > ` in `subholding_of` of a trade becomes ` ⇒ ` | The line "Subholding Of" has the sign where the list below it and the other reports have the arrow. So all 15,362 names of accounts beside trades of 2024 to 2026 are in the list |
| A blank owner stays null, also where the account has an owner | The filer left it so. Of the 6,912 such trades of 2025 and 2026, the account has an owner on 177; where both are filled, they never differ |
| `capital_gain_over_200` is null where the form has no such box | The forms to early 2018 have none |
| A value that is not understood is null, and `ptr_reports.parse_problems` names it | Nothing is guessed |

Every report held has a row in `ptr_reports` with a `parse_status`:

| [`parse_status`](../../../dev/clean-table-patterns.md#parse_status) | Means |
|---|---|
| `parsed` | Every line of the table has a place, and every check below holds |
| `parsed_with_gaps` | Its trades are in `ptr_transactions`, but something is missing or odd: `parse_problems` says what, by page |
| `unparsed_scan` | A scan without text. Nobody has run OCR, so its trades are in no table |
| `unparsed_layout` | It has text, but no table of trades in this form |
| `unparsed_file` | The file cannot be opened |

A PTR prints no totals, so a report is checked against itself. It is `parsed` only if:

- the `Filing ID` printed on it is its own number;
- each trade has an asset, a known type, two dates, an amount, one filing status (`New`, `Amended` or `Deleted`), and a box for the capital gain where the form has that column;
- no line of the table is left over, and no section or label is unknown;
- it has a name, a status, a seat, a signature with a date, and an answer on public offerings.

### Trades read, by folder year

The filings listed on 2026-12-31, after the crawl had ended on 2027-01-01:

| Folder year | PTRs listed | Held | Parsed | With gaps | Scans | Other | Trades |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2026 | 539 | 539 | 466 | 0 | 73 | 0 | 7,391 |
| 2025 | 515 | 515 | 449 | 0 | 66 | 0 | 7,667 |
| 2024 | 451 | 451 | 394 | 0 | 57 | 0 | 2,738 |
| 2023 | 460 | 460 | 388 | 0 | 72 | 0 | 4,211 |
| 2022 | 624 | 624 | 504 | 1 | 119 | 0 | 3,625 |
| 2021 | 680 | 680 | 556 | 9 | 115 | 0 | 5,541 |
| 2020 | 733 | 733 | 579 | 17 | 136 | 1 | 6,995 |
| 2019 | 683 | 683 | 510 | 10 | 163 | 0 | 5,272 |
| 2018 | 830 | 830 | 526 | 7 | 297 | 0 | 4,284 |
| 2017 | 801 | 801 | 504 | 2 | 295 | 0 | 3,838 |
| 2016 | 765 | 765 | 442 | 8 | 315 | 0 | 3,943 |
| 2015 | 728 | 728 | 381 | 9 | 338 | 0 | 3,952 |
| 2014 | 708 | 708 | 280 | 5 | 423 | 0 | 1,930 |
| 2013 | 788 | 788 | 0 | 0 | 788 | 0 | 0 |
| 2012 | 198 | 198 | 0 | 0 | 198 | 0 | 0 |
| All | 9,503 | 9,503 | 5,979 | 68 | 3,455 | 1 | 61,387 |

- **5,979 of the 6,048 e-filed reports are `parsed`.** Of 67 only the answer on public offerings is missing, in the one opened because the question ends a page and its boxes begin the next. One has a label of its own, and `ptr-pdfs/2020/20005968` names two fonts alike and is `unparsed_layout`.
- **Counted another way,** by pairs of dates in `page_text`, the 6,047 that are read have the same 61,387 trades, report by report.
- **The day signed is the index's `filing_date` on all 5,979,** and the seat and last name are the index's.

This gives the table as it stands now:

```sql
select
    f.folder_year,
    count(*) as listed,
    count(r.document_id) as held,
    count(*) filter (where r.parse_status = 'parsed') as parsed,
    count(*) filter (where r.parse_status = 'unparsed_scan') as scans,
    count(*) filter (where r.parse_status not in ('parsed', 'unparsed_scan')) as look_at,
    sum(r.transaction_count) as trades
from duckdata.data.house.financial_disclosures.filings as f
left join duckdata.data.house.financial_disclosures.ptr_reports as r on f.document_id = r.document_id
where f.filing_type_code = 'P'
group by f.folder_year
order by f.folder_year desc;
```

## How the schedules are read

The reports of types `O`, `A`, `T`, `H` and `C` go the same way, by where things stand on the page ([`_schedules.py`](../../../../packages/dd_clean/src/dd_clean/house/financial_disclosures/_schedules.py)). Every cell of the form has its column in the table of its [schedule](schedules_and_value_bands.md#the-schedules).

| Rule | Why |
|---|---|
| A cell belongs to the head whose shaded box it stands under | The boxes give the exact edges of a column |
| A line of a table ends where the shading changes | Every other one is grey. So a line that goes on over the end of a page stays one |
| A text that ends in the hyphen of a word goes on without a space | `Profit-` above `Sharing` is a word cut by the column. The names of accounts, which a report prints twice, show it |
| `subholding_of` is what stands before the last `⇒` of an asset, and `asset_name` what follows | The form prints `My IRA ⇒ Apple Inc. (AAPL) [ST]`. All 6,549 such names in the reports of 2025 and 2026 are in `investment_vehicles` of the same report; of all years' 356,903 assets with one, 328 in 18 reports name an account that its list does not have |
| Amounts stay as written, and their ends are beside them. `None` is 0 and 0 | `Undetermined`, `Not Applicable`, `N/A` and a blank have no ends. "Over" has no upper one |
| `income` and `amount` are of the year reported, or on Form B of the current year to the day of filing; the `preceding_` columns are of the year before | Form B, of candidates and new filers, has two columns where Form A, of annual and termination reports, has one |
| `schedule_b_rows` and the like are 0 where the report says "None disclosed.", and null where its form has no such schedule or it was not read | No trades is not the same as no question about trades |
| A box that is not on the form is null | Only a sale has one for a gain over $200 |

`schedule_reports.parse_status` has the meanings above. The form prints no totals, so here too a report is checked against itself. It is `parsed` only if:

- the `Filing ID` printed on it is its own number, and it has just the schedules of Form A or of Form B;
- each schedule says "None disclosed." or has a table with heads that are known;
- the space between lines says the same as the shading about where each line of a table ends;
- no text is left over, no section or label is unknown, and nothing follows where it cannot;
- each line has what the form always has, with amounts, dates, owners and types of trade that are understood, and its boxes;
- it has a name, a known status and type, a seat, a year, the day filed, one answer to each question, the box of the certification and a signature with a date.

### Reports read, by folder year

Two programs have drawn the forms: one on all reports sampled that were filed to 2022-03-29, the other on all from 2022-04-10. Both are read, and the heads of the tables have hardly changed: `days_at_own_expense` is missing in 2013 and on a few reports of 2015, and the codes of assets begin in April 2018.

The filings listed on 2026-12-31, after the crawl had ended on 2027-01-01:

| Folder year | Reports listed | Held | Parsed | With gaps | Scans | Other | Assets | Trades |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 2026 | 957 | 957 | 915 | 0 | 42 | 0 | 26,260 | 288 |
| 2025 | 1,553 | 1,553 | 1,483 | 2 | 68 | 0 | 47,290 | 17,126 |
| 2024 | 1,254 | 1,254 | 1,182 | 0 | 72 | 0 | 39,996 | 8,980 |
| 2023 | 1,260 | 1,260 | 1,179 | 3 | 78 | 0 | 38,914 | 13,010 |
| 2022 | 1,495 | 1,495 | 1,380 | 2 | 113 | 0 | 41,436 | 9,436 |
| 2021 | 1,402 | 1,402 | 1,296 | 1 | 105 | 0 | 35,759 | 15,607 |
| 2020 | 1,379 | 1,379 | 1,255 | 2 | 122 | 0 | 39,759 | 14,075 |
| 2019 | 1,685 | 1,685 | 1,461 | 2 | 222 | 0 | 41,530 | 17,592 |
| 2018 | 1,758 | 1,758 | 1,448 | 2 | 306 | 2 | 50,168 | 8,403 |
| 2017 | 1,742 | 1,742 | 1,396 | 3 | 343 | 0 | 49,373 | 12,145 |
| 2016 | 1,387 | 1,386 | 1,015 | 1 | 370 | 0 | 28,339 | 8,328 |
| 2015 | 1,103 | 1,103 | 767 | 3 | 333 | 0 | 26,531 | 14,292 |
| 2014 | 1,531 | 1,529 | 816 | 3 | 709 | 1 | 26,025 | 7,611 |
| 2013 | 1,760 | 1,760 | 423 | 6 | 1,331 | 0 | 16,950 | 10,763 |
| 2012 | 874 | 874 | 0 | 0 | 874 | 0 | 0 | 0 |
| 2011 | 796 | 796 | 0 | 0 | 796 | 0 | 0 | 0 |
| 2010 | 643 | 643 | 0 | 0 | 643 | 0 | 0 | 0 |
| 2009 | 655 | 655 | 0 | 0 | 655 | 0 | 0 | 0 |
| 2008 | 576 | 576 | 0 | 0 | 576 | 0 | 0 | 0 |
| 2007 | 4 | 4 | 0 | 0 | 4 | 0 | 0 | 0 |
| 2006 | 4 | 4 | 0 | 0 | 4 | 0 | 0 | 0 |
| 2005 | 1 | 1 | 0 | 0 | 1 | 0 | 0 | 0 |
| 2004 | 1 | 1 | 0 | 0 | 1 | 0 | 0 | 0 |
| 2003 | 1 | 1 | 0 | 0 | 1 | 0 | 0 | 0 |
| 2103 | 1 | 1 | 0 | 0 | 1 | 0 | 0 | 0 |
| All | 23,822 | 23,819 | 16,016 | 30 | 7,770 | 3 | 508,330 | 157,656 |

- **16,016 of the 16,049 e-filed reports are `parsed`.** In most of the 30 with gaps the filer's form itself lacks something, in 21 of them only on Schedule B, mostly the type or the box of a trade in a college savings plan. The other three print no Schedule A.
- **7,770 are scans,** among them every report to folder year 2012, three in four of 2013, and fewer than one in ten since 2020.
- **Nothing is lost between page and table.** On 2,995 reports, the letters of the schedules and those of the rows were counted against each other: they differ only in parts of a footnote that the end of a page cuts.
- **The reports agree with the lists.** The day filed is the index's on 16,045 of 16,046, and the last name on all but Nydia Velázquez's five, which the index spells `Velasquez`. The seat differs on 287.
- **They agree with the PTRs.** Of 7,014 trades in shares with a ticker that Members dated 2025 on a PTR, Schedule B of the same Member's annual report has 6,984 with the same day, type and ticker.

The same by type of report, as it stands now:

```sql
select
    f.folder_year,
    f.filing_type_code,
    count(*) as listed,
    count(r.document_id) as held,
    count(*) filter (where r.parse_status = 'parsed') as parsed,
    count(*) filter (where r.parse_status = 'unparsed_scan') as scans,
    count(*) filter (where r.parse_status not in ('parsed', 'unparsed_scan')) as look_at,
    sum(r.schedule_a_rows) as assets,
    sum(r.schedule_b_rows) as trades
from duckdata.data.house.financial_disclosures.filings as f
left join duckdata.data.house.financial_disclosures.schedule_reports as r on f.document_id = r.document_id
where f.filing_type_code in ('O', 'A', 'T', 'H', 'C')
group by f.folder_year, f.filing_type_code
order by f.folder_year desc, f.filing_type_code;
```

## How the letters are read

The one-page letters of types `X`, `W`, `D`, `E`, `G`, `R` and `B` are in `notices`, a row per PDF held ([`_notices.py`](../../../../packages/dd_clean/src/dd_clean/house/financial_disclosures/_notices.py)). `notice_type` says which columns are filled:

| `notice_type` | Letter | Columns |
|---|---|---|
| `extension` | `X` | `request_date`, `extension_days`, `original_due_date`, `new_due_date`, `report_type_due`, `report_year`; for who left office `termination_date` |
| `withdrawal` | `W` | `withdrawal_state`, `withdrawal_date` |
| `below_threshold` | `D` | None: the letter has only a name, a seat and a signature |
| `termination_exemption` | `E` | `new_position`, `position_start` |
| `gift_waiver` | `G` | `waiver_granted_date`, `occasion`, `occasion_date` |

All but the extension also have `signed_by` and `signed_date`. `B` and `R` are free letters, found as scans only. `parse_status` has the meanings above: a scan is `unparsed_scan`, with no `notice_type`, and its letter is in `filings.filing_type_code`. A letter is `parsed` only if each label on it is known and what the form needs is there.

- **A few letters leave something out** and count as read: 54 of the 795 extensions of 2025 and 2026 have no length, but all have the new day.
- **Take the last `new_due_date` of a filer.** A second request adds to the first: on 63 of the 795 the new day is not the old one and `extension_days` together.
- **The day of a letter is not the day in the lists.** The index dates 549 of the 795 extensions after the `request_date`, and gives 215 of the 267 signed letters another day than `signed_date`.
- **They agree with the lists on who it is.** Of 1,062 letters read, one has another seat and one another last name.

## Querying the tables

- **Take the year from `filing_date`, not from `folder_year`.** An annual report from 2014 on is filed under the year it covers and handed in the year after.
- **Count undated filings too.** 1,701 have no `filing_date`, among them every PTR of 2012 and all but 8 of folder year 2013. Of the 8,525 PTRs with a date, 8,312 were filed in their `folder_year`.
- **Bound a date from above.** One filing is dated 3013.
- **Compare names with `ilike`.** Up to 2012 all are in capitals, and a person's name is typed in several ways. The Clerk gives no id of a person: group Members by `bioguide_id`, and candidates by name and State.
- **Count trades where `filing_status = 'New'`.** An `Amended` row repeats a trade with its correction, and a `Deleted` one withdraws it. Nothing in the source links either to the trade it means: its `transaction_id` is not printed on the original. So the trade as first reported stays among the `New`, at times with another amount: [20035444](https://disclosures-clerk.house.gov/public_disc/ptr-pdfs/2026/20035444.pdf) puts at $250,001 to $500,000 what [20030610](https://disclosures-clerk.house.gov/public_disc/ptr-pdfs/2025/20030610.pdf) had put at $1,000,001 to $5,000,000.
- **Count the scans beside the trades.** Who files on paper has no row in `ptr_transactions`, which is not the same as no trades.
- **Take a filer's last report of a year.** An amendment mostly repeats the whole report: of 93 compared with the first one, 90 had at least half of its assets. Adding reports up counts most assets twice. `printed_name` with `state_district` is good enough for that with Members only: a candidate may write both otherwise from one report to the next ([query](#a-candidates-last-report)).
- **Match people by `filings.bioguide_id`.** `printed_name`, in the tables from PDFs, has a title and another spelling: `Hon. Julia Letlow`. `document_id` leads from it to `filings`.
- **Tell Members from candidates by `filer_status`,** in every table of a schedule. Four in five reports read are of candidates.
- **Do not add `schedule_b_transactions` to `ptr_transactions`.** A Member's trade in shares is in both.
- **Add up `amount_low` and `amount_high`, never a middle,** and say how many rows have no `amount_high`.
- **Bound `transaction_date`.** It is typed: one trade is dated 2028.
- **Left join `documents`.** `pdf_status` says why a filing has no row there.

How many PTRs were filed in a year? The index lacks those of the first two.

```sql
select
    coalesce(year(filing_date), folder_year) as filed,
    count(*) as ptrs,
    count(*) filter (where index_rows = 0) as only_in_search
from duckdata.data.house.financial_disclosures.filings
where filing_type_code = 'P'
group by filed
order by filed
limit 4;
```

| filed | ptrs | only_in_search |
|---:|---:|---:|
| 2012 | 198 | 198 |
| 2013 | 780 | 780 |
| 2014 | 675 | 0 |
| 2015 | 731 | 0 |

Which filings name a company? Only those made online can be searched: a scan has pages without text.

```sql
select f.filing_date, f.filer_name, f.state_district, count(*) as pages, any_value(f.pdf_url) as pdf_url
from duckdata.data.house.financial_disclosures.pages as p
inner join duckdata.data.house.financial_disclosures.filings as f on p.document_id = f.document_id
where p.page_text ilike '%nvidia%' and f.filing_date < '2027-01-01'
group by f.document_id, f.filing_date, f.filer_name, f.state_district
order by f.filing_date desc
limit 3;
```

Which shares did most Members' households buy in 2026, in the reports that could be read?

```sql
select
    ticker,
    count(distinct printed_name) as filers,
    count(*) as purchases,
    sum(amount_low) as at_least,
    sum(amount_high) as at_most
from duckdata.data.house.financial_disclosures.ptr_transactions
where
    filing_status = 'New' and transaction_type = 'purchase' and asset_type = 'stock'
    and transaction_date between '2026-01-01' and '2026-12-31'
group by ticker
order by filers desc, purchases desc
limit 5;
```

What were Members worth at the end of 2025, by the reports that could be read? Debts are in `schedule_d_liabilities`.

```sql
with last_report as (
    select *
    from duckdata.data.house.financial_disclosures.schedule_reports
    where report_year = 2025 and form = 'A' and filer_status = 'Member'
    qualify row_number() over (
        partition by printed_name, state_district order by filing_date desc, document_id desc
    ) = 1
)

select
    a.printed_name,
    a.state_district,
    count(*) as assets,
    sum(a.value_low) as at_least,
    sum(a.value_high) as at_most,
    count(*) filter (where a.value_high is null) as without_upper_end
from last_report as r
inner join duckdata.data.house.financial_disclosures.schedule_a_assets as a on r.document_id = a.document_id
group by a.printed_name, a.state_district
order by at_least desc
limit 5;
```

### A candidate's last report

Take the name from `filings`, without case, by the first word of `first_name`, and the state without the district:

```sql
select r.document_id, f.filer_name, f.state_district, r.filing_date, r.schedule_a_rows
from duckdata.data.house.financial_disclosures.schedule_reports as r
inner join duckdata.data.house.financial_disclosures.filings as f on r.document_id = f.document_id
where r.filer_status = 'Congressional Candidate' and r.report_year = 2025
qualify row_number() over (
    partition by upper(f.last_name), upper(split_part(f.first_name, ' ', 1)), f.state_code
    order by r.filing_date desc, r.document_id desc
) = 1
order by r.schedule_a_rows desc
limit 5;
```

By `printed_name` and `state_district` ten candidates of the report years 2025 and 2026 would be there twice, most of them with a report that was replaced: Robert Tyler MacAllister, later Macallister, with 0 assets and with 83, or Jim Desmond, once under CA48 and once under CA49. This key is a guess too: two people of one name in a state would become one.

### Who filed late

The day it was due is in the last extension. An extension on paper is a scan, so its day is not known. For the annual reports for 2025:

```sql
with extensions as (
    select
        f.last_name,
        f.state_code,
        max(n.new_due_date) as due,
        bool_or(n.parse_status = 'unparsed_scan') as on_paper
    from duckdata.data.house.financial_disclosures.notices as n
    inner join duckdata.data.house.financial_disclosures.filings as f on n.document_id = f.document_id
    where
        f.filing_type_code = 'X' and f.folder_year = 2025
        and (n.report_type_due = 'Original Report' or n.report_type_due is null)
    group by f.last_name, f.state_code
)

select
    case
        when r.filing_date <= '2026-05-15' then 'by May 15'
        when r.filing_date <= e.due then 'within an extension'
        when e.due is not null then 'after the extended day'
        when e.on_paper then 'extension on paper'
        else 'no extension found'
    end as filed,
    count(*) as reports,
    max(r.filing_date - coalesce(e.due, '2026-05-15'::date)) as most_days_after
from duckdata.data.house.financial_disclosures.filings as r
left join extensions as e on r.last_name = e.last_name and r.state_code = e.state_code
where r.filing_type_code = 'O' and r.folder_year = 2025
group by filed
order by reports desc;
```

| filed | reports | most_days_after |
|---|---:|---:|
| within an extension | 206 | 0 |
| by May 15 | 167 | 0 |
| extension on paper | 46 | 152 |
| after the extended day | 8 | 72 |
| no extension found | 4 | 77 |

The fee of $200 begins [30 days after the due date](law_and_deadlines.md). Look at the PDFs before saying of anybody that a report was late.

### How much of a year can be read

```sql
select f.pdf_status, d.text_status, count(*) as filings, sum(d.page_count) as pages
from duckdata.data.house.financial_disclosures.filings as f
left join duckdata.data.house.financial_disclosures.documents as d on f.document_id = d.document_id
where f.filing_type_code = 'P' and f.folder_year = 2026
group by f.pdf_status, d.text_status;
```

Of the 539, 466 have text (1,338 pages) and 73 are scans (490 pages).

## How it is written

```sh
just build house financial_disclosures
```

A build first reads the PDFs that are new in raw or replaced there, then builds `filings` and `asset_types` anew from one lake snapshot and replaces the two together. Then it reads the PTRs, the reports with schedules and the letters that are new, 500 at a time, in 10 to 50 seconds each, the letters in 3. Last, it gives the tables made from PDFs the `dd_effective_date` of their filing where theirs differs. With no new PDF it takes 3 seconds. A change of a parser raises `PARSER_VERSION` in `_ptrs.py`, `_reports.py` or `_notices.py`, and the next build reads every PTR, report or letter again. It can run while a crawl is landing PDFs: a PDF not yet asked for is `not_fetched`, and a later build takes it up. A build that is stopped goes on where it was.

A filing that the Clerk takes off all three lists leaves `filings` with the next build, and its trades, lines, accounts and letter leave their tables, with a warning. The same goes for one whose type changes to another kind of form: it is then read as that. Its PDF stays in `documents` and `pages`. Raw keeps every version of the lists.

## What a person does when a check refuses

The command logs the check with the first rows that fail it and exits 1. `filings` and `asset_types` keep their rows; PDFs already read stay read.

| Message | Refuses | What to do |
|---|---|---|
| `holds nothing: just scrape ...` | A list that has never landed | Run the command it gives |
| `parts_whole` | A PDF in raw with a part missing or twice | Look at the landing in raw: it is broken |
| `unique_key` | A filing that one list names twice in different words | Read the rows in raw. Decide which holds, in `_filings.py` |
| `one_search` | A filing in both searches | As above |
| `types_known` | A letter or label of a filing that is new, or a pair of them that is | Find out what it is, and add it to `FILING_TYPES` |
| `offices_known` | A state, a form of a seat, or words before a seat that are new | Add it to `STATES`, `SEAT` or `ROLES` |
| A warning `filings: ... have no Bioguide ID` | Nothing: the filings are there, `bioguide_id` is null | If it names a new Member, scrape and build `house members`, then this again |
| A warning that no list has a code of an asset | Nothing: `asset_type` is null | Add the code to `HOUSE_ASSET_TYPES` in `_financial_disclosures.py` |
| A warning that names come apart at the last comma | A name that only a search has, with two commas or none. A prefix then stands in `first_name` | Nothing, or teach `NAME` in `_filings.py` the form |
| `years_read` | A "Filing Year" that is not a year or two | Read the row in raw |
| `rows_reconcile` | Counts that do not add up to the rows of a list | An error in the build |
| A conversion error | A date or an election year in another form | Read the row in raw |

A PDF that cannot be read stops nothing: it gets its `parse_status`. After a build, look for those to teach the parsers, in `_forms.py`, `_trades.py`, `_schedules.py` or `_notices.py`:

```sql
select document_id, parse_status, parse_problems
from duckdata.data.house.financial_disclosures.ptr_reports
where parse_status not in ('parsed', 'unparsed_scan')
union all
select document_id, parse_status, parse_problems
from duckdata.data.house.financial_disclosures.schedule_reports
where parse_status not in ('parsed', 'unparsed_scan')
union all
select document_id, parse_status, parse_problems
from duckdata.data.house.financial_disclosures.notices
where parse_status not in ('parsed', 'unparsed_scan');
```

Three findings are logged as warnings and refuse nothing:

- **Filings whose name or seat differs** between a search and the index. Today there is none.
- **Names that `NAME` takes apart otherwise than the index does.** The index is followed, so no row is wrong; but the rule also serves the names that only a search has. Today there is none.
- **Rows deleted** because their filing is listed no longer, or as another type.

## Deliberately left out

- **`row_no`**, the place of a row in its list, and **`filename`**, which is `folder_year` and `FD.txt`.
- **The padding** of names and offices in the searches: 12,038 offices have it, for a reason the Clerk does not give.
- **`content`**: the bytes of the PDFs stay in raw, in parts of at most 4 MiB.
- **The filing that an amendment amends.** Neither the lists nor the PTRs say. Filings of the same person and `folder_year` are the place to look.
- **An id of a person.** The source has none, and a match by name would be a guess.
- **OCR.** A scan has `text_status` `none`, and as a PTR, a report with schedules or a letter `parse_status` `unparsed_scan`.
- **What blind trusts and the Committee's letters on them say** (`B`, `R`): scans only.

## Reference figures

A later landing moves them; no check holds them.

| Figure | Value |
|---|---|
| `filings` | 43,314 |
| Sum of `index_rows`, `member_search_rows`, `candidate_search_rows` | 42,343, 24,544, 18,232 |
| Filings by letter | [data dictionary](financial_disclosures_clean_data_dictionary.md#filing-types) |
| Filings without a `filing_date`; those of them in the index | 1,701; 711 |
| `is_amendment` true, null | 3,830, 8,517 |
| Distinct `doc_id` | 43,309 |
| `asset_types` | 48 |
| PDFs held, their bytes and pages; PDFs not there | 43,251, 7,394,711,514, 259,808; 63 |
| `ptr_transactions`, `ptr_reports`; `schedule_reports`, `schedule_a_assets`, `schedule_b_transactions`; `notices` | 61,387, 9,503; 23,819, 508,330, 157,656; 9,929 |
| `ptr-pdfs/2026`: `documents`, `pages`, `ptr_transactions` | 539, 1,828, 7,391 |
| `ptr-pdfs/2025`: `documents`, `ptr_transactions` | 515, 7,667 |
| `ptr-pdfs/2024`: `documents`, `ptr_transactions` | 451, 2,738 |
| Trades of 2025 and 2026 by type: `P`, `S`, `S (partial)`, `E` | 7,690, 4,372, 2,924, 72 |
| Of them `Amended`, `Deleted` | 22, 5, in 20 reports |
| `schedule_reports` of folder years 2025 and 2026 | 2,511 |
| Rows of their schedules A to J | 73,550, 17,414, 4,870, 4,374, 4,734, 790, 7, 409, 1, 1,686 |
| `investment_vehicles` of them; of the PTRs of both years | 6,906; 1,109 |
| `schedule_reports` of folder year 2024; rows of their schedules A, B | 1,254; 39,996, 8,980 |
| `notices` of folder years 2024, 2025 and 2026; `parsed` of them | 598, 907, 455; 469, 734, 328 |
