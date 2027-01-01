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
| `investment_vehicles` | Which accounts, trusts and companies hold the assets? |
| **`schedule_reports`** | **Was a report read, what kind is it, how many lines has each schedule, what did the filer answer?** |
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
| Mistyped years, dates and districts stay | `folder_year` `2103`, `filing_date` 3013-06-14, `election_year` `2924`, district 68 of Oklahoma: the right value would be a guess |
| `dd_effective_date` of a filing without a date is the earliest of 31 December of its folder's year, the day of the list and the day its PDF was last changed | An upper bound. [ptr-pdfs/2013/2001355](https://disclosures-clerk.house.gov/public_disc/ptr-pdfs/2013/2001355.pdf) was last changed on 2013-03-20. `documents` and `pages` take the day from `filings` |

## How the trades are read

`ptr_transactions` comes from the PDFs in `ptr-pdfs`, not from `pages`: `page_text` runs the cells of a table together, and a tick in a box is a drawing, not text. The build takes each run of text and each box with its place on the page ([`_forms.py`](../../../../packages/dd_clean/src/dd_clean/house/financial_disclosures/_forms.py)) and goes by the columns ([`_trades.py`](../../../../packages/dd_clean/src/dd_clean/house/financial_disclosures/_trades.py)).

| Rule | Why |
|---|---|
| A cell belongs to the last head of the table that begins at or left of it | The columns move a few points from filing to filing, the heads with them |
| A trade begins with the line that has its type or dates, and goes on to the next such line, over the end of a page too | Assets, amounts and descriptions wrap, and a page can end inside a trade |
| A label in lost capitals is known by its first letter and the lengths of its words | Since 2022 `Filing Status` is an `F`, five letters without a name, an `S` and five more |
| To 2021 a capital that the file calls `g` is read as `G` where the number of its glyph says so | The file spells General Electric's ticker `gE`; the page shows `GE` |
| `amount` stays as written; `amount_low` and `amount_high` are its ends | `Over $50,000,000` has no upper end. An exact amount is both ends |
| `ticker` is what ends `asset` in parentheses, before the code, if it is one to five capitals, with at most one more part as in `BRK.B` or `EFC$D`; `(Ticker: CCLFX)` and `(Symbol: CWGIX)` count | No list of tickers is asked, so nothing says that it is right. `ETF - TNA` without parentheses gives none, nor does a word such as `NYSE` |
| `capital_gain_over_200` is null where the form has no such box | The forms to early 2018 have none |
| A value that is not understood is null, and `ptr_reports.parse_problems` names it | Nothing is guessed |

Every report held has a row in `ptr_reports` with a `parse_status`:

| `parse_status` | Means |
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

Of the PDFs held on 2027-01-01, while the crawl was still running:

| Folder year | PTRs listed | Held | Parsed | Scans | Trades |
|---|---:|---:|---:|---:|---:|
| 2026 | 539 | 539 | 466 | 73 | 7,391 |
| 2025 | 515 | 515 | 449 | 66 | 7,667 |
| 2012 to 2024 | 8,449 | 0 | | | |

- **All 915 e-filed reports held are `parsed`,** none with gaps. Counted another way, by pairs of dates and by status lines in `page_text`, they have the same 15,058 trades, report by report.
- **The day signed is the index's `filing_date` on all 915,** and the seat and last name are the index's.
- **Before 2025 the parser has met one e-filed report a year,** 2014 to 2024, and read all eleven whole. Both layouts are among them, but rarer forms of the years to 2021 may turn up as `parsed_with_gaps` or `unparsed_layout`.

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
| `subholding_of` is what stands before the last `⇒` of an asset, and `asset` what follows | The form prints `My IRA ⇒ Apple Inc. (AAPL) [ST]`. All 6,549 such names in the reports of 2025 and 2026 are in `investment_vehicles` of the same report |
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

Of the PDFs in the lake on 2027-01-01, while the crawl was still running:

| Folder year | Type | Listed | Held | Parsed | With gaps | Scans | Assets | Trades |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 2026 | `C` | 904 | 904 | 863 | 0 | 41 | 23,139 | |
| 2026 | `A`, `H`, `T` | 53 | 53 | 52 | 0 | 1 | 3,121 | 288 |
| 2025 | `O` | 431 | 431 | 399 | 2 | 30 | 19,029 | 15,315 |
| 2025 | `C` | 930 | 930 | 904 | 0 | 26 | 19,606 | |
| 2025 | `A` | 136 | 136 | 129 | 0 | 7 | 6,439 | 620 |
| 2025 | `H`, `T` | 56 | 56 | 51 | 0 | 5 | 2,216 | 1,191 |
| 2003 to 2024 | all | 21,311 | 0 | | | | | |

- **2,398 of the 2,400 e-filed reports are `parsed`.** In the two others the filer's form itself lacks something: two trades without a type, and a sale without its box.
- **595 more, of folder years 2013 to 2024, were read outside the lake,** 33 to 53 a year, all types among them, and all are `parsed`: 24,181 assets and 9,235 trades. They are a sample of 13,650, so rarer forms may still turn up.
- **By the kind of `doc_id`, 16,050 of the 23,822 reports listed can be read.** The other 7,772 are scans, among them every report to folder year 2012, three in four of 2013, and fewer than one in ten since 2020.
- **Nothing is lost between page and table.** On all 2,995, the letters of the schedules and those of the rows were counted against each other: they differ only in parts of a footnote that the end of a page cuts.
- **The reports agree with the lists.** The day filed is the index's on 2,399 of 2,400, one day off on the other; the last name on all. The seat differs on 34: the index has another district, on two of them in another state.
- **They agree with the PTRs.** Of 7,014 trades in shares with a ticker that Members dated 2025 on a PTR, Schedule B of the same Member's annual report has 6,984 with the same day, type and ticker.

This gives the table as it stands now:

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

## Querying the tables

- **Take the year from `filing_date`, not from `folder_year`.** An annual report from 2014 on is filed under the year it covers and handed in the year after.
- **Count undated filings too.** 1,701 have no `filing_date`, among them every PTR of 2012 and all but 8 of folder year 2013. Of the 8,525 PTRs with a date, 8,312 were filed in their `folder_year`.
- **Bound a date from above.** One filing is dated 3013.
- **Compare names with `ilike`.** Up to 2012 all are in capitals, and a person's name is typed in several ways. The Clerk gives no id of a person: use the name with `state_district`, and expect the district to change.
- **Count trades where `filing_status = 'New'`.** An `Amended` row repeats a trade with its correction, and a `Deleted` one withdraws it. Nothing in the source links either to the trade it means: its `transaction_id` is not printed on the original. So the trade as first reported stays among the `New`, at times with another amount: [20035444](https://disclosures-clerk.house.gov/public_disc/ptr-pdfs/2026/20035444.pdf) puts at $250,001 to $500,000 what [20030610](https://disclosures-clerk.house.gov/public_disc/ptr-pdfs/2025/20030610.pdf) had put at $1,000,001 to $5,000,000.
- **Count the scans beside the trades.** Who files on paper has no row in `ptr_transactions`, which is not the same as no trades.
- **Take a filer's last report of a year.** An amendment mostly repeats the whole report: of 93 compared with the first one, 90 had at least half of its assets. Adding reports up counts most assets twice.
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
    count(distinct filer_name) as filers,
    count(*) as purchases,
    sum(amount_low) as at_least,
    sum(amount_high) as at_most
from duckdata.data.house.financial_disclosures.ptr_transactions
where
    filing_status = 'New' and transaction_type_code = 'P' and asset_type_code = 'ST'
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
    where filing_year = 2025 and form = 'A' and filer_status = 'Member'
    qualify row_number() over (
        partition by filer_name, state_district order by filing_date desc, document_id desc
    ) = 1
)

select
    a.filer_name,
    a.state_district,
    count(*) as assets,
    sum(a.value_low) as at_least,
    sum(a.value_high) as at_most,
    count(*) filter (where a.value_high is null) as without_upper_end
from last_report as r
inner join duckdata.data.house.financial_disclosures.schedule_a_assets as a on r.document_id = a.document_id
group by a.filer_name, a.state_district
order by at_least desc
limit 5;
```

How much of a year can be read?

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

A build first reads the PDFs that are new in raw or replaced there, then builds `filings` and `asset_types` anew from one lake snapshot and replaces the two together. Then it reads the PTRs and the reports with schedules that are new, 500 at a time, in 20 to 45 seconds each. Last, it gives the tables made from PDFs the `dd_effective_date` of their filing where theirs differs. With no new PDF it takes 3 seconds. A change of a parser raises `PARSER_VERSION` in `_ptrs.py` or `_reports.py`, and the next build reads every PTR or report again. It can run while a crawl is landing PDFs: a PDF not yet asked for is `not_fetched`, and a later build takes it up. A build that is stopped goes on where it was.

A filing that the Clerk takes off all three lists leaves `filings` with the next build, while its PDF stays in `documents` and `pages`. Raw keeps every version of the lists.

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
| `names_parsed` | A name that only a search has and that does not come apart, or a rule for names that no longer gives the parts the index has | Add the new prefix or suffix to `NAME`. A name with two commas needs a decision |
| `years_read` | A "Filing Year" that is not a year or two | Read the row in raw |
| `rows_reconcile` | Counts that do not add up to the rows of a list | An error in the build |
| A conversion error | A date or an election year in another form | Read the row in raw |

A PDF that cannot be read stops nothing: it gets its `parse_status`. After a build, look for those to teach the parsers, in `_forms.py`, `_trades.py` or `_schedules.py`:

```sql
select document_id, parse_status, parse_problems
from duckdata.data.house.financial_disclosures.ptr_reports
where parse_status not in ('parsed', 'unparsed_scan')
union all
select document_id, parse_status, parse_problems
from duckdata.data.house.financial_disclosures.schedule_reports
where parse_status not in ('parsed', 'unparsed_scan');
```

One finding is logged as a warning and refuses nothing: filings whose name or seat differs between a search and the index. Today there is none.

## Deliberately left out

- **`row_no`**, the place of a row in its list, and **`filename`**, which is `folder_year` and `FD.txt`.
- **The padding** of names and offices in the searches: 12,038 offices have it, for a reason the Clerk does not give.
- **`content`**: the bytes of the PDFs stay in raw, in parts of at most 4 MiB.
- **The filing that an amendment amends.** Neither the lists nor the PTRs say. Filings of the same person and `folder_year` are the place to look.
- **An id of a person.** The source has none, and a match by name would be a guess.
- **OCR.** A scan has `text_status` `none`, and as a PTR or a report with schedules `parse_status` `unparsed_scan`.
- **The list of accounts below the trades of a PTR** ("Investment Vehicle Details", to 2021 "Asset Class Details"), with their owners and places. It is in `pages`; each trade has the name of its account in `subholding_of`.
- **The fields of the letters**: extensions, withdrawals and notices of types `X`, `W` and `D`, blind trusts and waivers. They are in `pages`, where they have text.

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
| `ptr-pdfs/2026`: `documents`, `pages`, `ptr_transactions` | 539, 1,828, 7,391 |
| `ptr-pdfs/2025`: `documents`, `ptr_transactions` | 515, 7,667 |
| Trades of both years by type: `P`, `S`, `S (partial)`, `E` | 7,690, 4,372, 2,924, 72 |
| Of them `Amended`, `Deleted` | 22, 5, in 20 reports |
| `schedule_reports` of folder years 2025 and 2026 | 2,511 |
| Rows of their schedules A to J | 73,550, 17,414, 4,870, 4,374, 4,734, 790, 7, 409, 1, 1,686 |
| `investment_vehicles` of them | 6,906 |
