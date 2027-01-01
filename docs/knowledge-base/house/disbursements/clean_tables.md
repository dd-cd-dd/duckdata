# House disbursements: how the clean tables are derived

Why `duckdata.data.house.disbursements` has its shape, the rules that turn raw into it, how to query it safely, what a build checks and what a person does when it refuses. Every column is in the [clean data dictionary](disbursements_clean_data_dictionary.md). The DDL and comments are [V59](../../../../incubator/V59__data_house_disbursements.sql), [V60](../../../../incubator/V60__data_house_disbursements_books.sql) and [V61](../../../../incubator/V61__data_house_disbursements_tables.sql), the build is [`disbursements.py`](../../../../packages/dd_clean/src/dd_clean/house/disbursements.py) with [`_disbursement_books.py`](../../../../packages/dd_clean/src/dd_clean/house/_disbursement_books.py) for the lines of the books and [`_disbursement_tables.py`](../../../../packages/dd_clean/src/dd_clean/house/_disbursement_tables.py) for their other tables, the raw tables are in the [sourcing file](../../../sourcing/house/SOD_statement_of_disbursements.md#raw-tables). Counts are of the files as landed 2026-12-31, 2009 Q3 to 2026 Q3. On a local `duckdata.open_lake()` connection, swap the prefix `duckdata` for `lake`.

## Shape

One table per question, each row as wide as the source allows.

| Table | Question | Made from | Rows |
|---|---|---|---:|
| **`transactions`** | **What was paid, to whom, by which office? Start here** | detail CSVs, `DETAIL` rows; books to 2015 Q4 | 7,412,465 |
| `offices` | What did an office spend in a quarter? | `transactions` and `summary` | 71,512 |
| `summary` | What has an office spent in its budget year so far? | summary CSVs, lines; books to 2015 Q4 | 295,407 |
| `totals` | What totals did the House print? | both CSVs, total rows; books to 2015 Q4 | 683,213 |
| `office_pages` | On which pages of the book is an office? | `pages` and `offices` | 272,645 |
| `parses` | Was a book read whole, does it add up, and are the rows of the CSVs in it? | `pages` and the CSVs | 73 |
| `allowances` | What may a Member spend this year, and for which district? | `pages` | 30,936 |
| `accountability` | What did the House have, get and spend in a quarter? | `pages` | 71 |
| `appropriations` | What is left of each appropriation? | `pages` | 3,515 |
| `general_fund_receipts` | Which Members gave back salary? | `pages` | 284 |
| `mass_communications` | How much mass mail did a Member send, at what cost? | `pages` | 58,674 |
| `excluded_payees` | Which names did the book before leave out? | `pages` | 165 |
| `employee_index` | On which pages is an employee? | `pages` | 995,612 |
| `table_parses` | Was each of those seven read whole, and does it agree? | `pages` | 511 |
| `files` | Which files does the House offer now? | the two House pages | 159 |
| `documents` | Which books are there, and have they text? | the PDFs | 73 |
| `pages` | What does a page say? | the PDFs | 210,969 |

Before 2016 there are no CSVs: the rows of 2009 Q3 to 2015 Q4, 2,750,926 of `transactions`, are read from the text of [the books](#books-read-for-their-lines).

## Rules

| Rule | Why |
|---|---|
| One shape for both layouts: what the files lack before 2022 Q4 is null | Those six columns cannot be told from the older rows, nor from the books |
| `appropriation`, `page_no` and `payee_printed` come from the book in every quarter | No CSV has them: [how a row finds its line](#appropriation-and-page-from-2016) |
| Totals have a table of their own | Left among the rows they triple every sum |
| `organization` is as sent; `office_name` and `budget_year` are its two halves | The source puts the budget year in the name: `2026 HON. ADAM SMITH`, `FISCAL YEAR 2026 CLERK OF THE HOUSE` |
| `budget_year_type` is the source's code from 2022 Q4. Before, `FISCAL YEAR` means fiscal and `HON.` legislative; the rest is null | Committees and leadership have no prefix, but so have 20 offices that turn out to be on the fiscal year |
| `member_name` is what follows `HON.`, unless it is a vacant seat (`18TH DISTRICT OF TEXAS`) or, in 2022 Q4, a caucus | Filter `member_name is not null` for the offices of Members |
| `coded_district` is the first four characters of a Member's `organization_code` | `LA04JOM` is Louisiana 4. It is the code's district and [often a former one until 2025 Q2](offices_and_members.md#the-district-in-a-code-can-be-out-of-date), hence the name |
| `program`, `object_class` and `office_name` have single spaces | The CSVs put a space for a comma: `RENT  COMMUNICATION  UTILITIES`, and the books' commas become one here. So these names compare over 2016; `organization` keeps the commas of the book |
| `payee_name` has a space for a comma in all years, `SMITH JOHN A.`; `payee_printed` is the book's form, `SMITH, JOHN A.` | So a person has one name over 2016: of 11,774 names on the payroll for 2015, 9,343 are there for 2016 too, and hardly one before the commas went |
| Padding goes, and a blank cell is null | The source fills blanks with spaces in some columns and files only |
| `card_merchant` is what follows `CITI PCARD-` or `CITIBANK -` in `payee_name` | From 2016 Q1, 524,686 of the 1,026,216 rows paid by card name the merchant; before, 37,877 rows do |
| An office's pages are found by its heading | See [Pages](#pages) |

### Repairs

All are made in the build; raw keeps what was sent. The 12 rows of the CSVs with `cells_shifted` or `century` in `repair` are printed in the book as mended, each checked by voucher and amount.

| Repair | Rows | `repair` |
|---|---:|---|
| A comma split the payee, so the cells after it sit one column to the right: they are moved back and the payee gets its comma again, where the book prints a semicolon. One row in each of 2020 Q3, 2021 Q1, 2021 Q4, 2022 Q1, 2022 Q2, 2022 Q3, 2023 Q3 and 2025 Q3 | 8 | `cells_shifted` |
| A service date has the year 1818 (2018 Q3), 3019 (2019 Q1) or 0026 (two in 2026 Q2): read as 2018, 2019 and 2026, which the row's other date bears out | 4 | `century` |
| The book leaves the heading of its appropriation out, so `appropriation` is inferred: see below | 40,596 | `appropriation_inferred` |
| `VENDOR ID` is padded with zeros to 10 digits in 2024 Q4: dropped | 60,365 | |
| 2019 Q1 writes `28-MAR-2019`, the others `1-Jul-26`: both are dates | 108,131 | |

`appropriation` is mended in rows of six books. A book prints an appropriation above its first office only, and where it leaves one out the offices after it stand under the one before. They are put back by program or office, which is our inference and not what is printed:

| Book | Printed under | Put under | Rows |
|---|---|---|---:|
| 2009 Q3 | `HOUSE LEADERSHIP` | `SALARIES OFFICERS & EMPLOYEES`: the offices of the CAO | 3,803 |
| 2019 Q3, 2019 Q4, 2020 Q2, 2020 Q3 | `INTERN ALLOWANCES` | `MEMBERS REPRESENTATIONAL ALLOW`: official expenses of Members | 32,015 |
| 2021 Q1 | `MEMBERS REPRESENTATIONAL ALLOW` | `SPECIAL & SELECT COMMITTEES`: committees | 4,778 |

So mended, the lines of each appropriation differ from the balances at the front of those books by no more than in other quarters. `repair` marks each of these rows of `transactions`, and the table above has the heading they are printed under. `summary` and `totals` are mended by the same rule and have no such column: tell theirs by book, program and office.

```sql
select quarter, appropriation, count(*) as lines, sum(amount_usd) as amount_usd
from duckdata.data.house.disbursements.transactions
where contains(repair, 'appropriation_inferred')
group by all
order by quarter;
```

Nothing else is corrected: misspelt names, 175 services that end before they start, one that starts in 2048, and rows repeated in full are as the House sent them.

### Appropriation and page, from 2016

Each book since 2016 is read like the older ones, and each row of a CSV looked up in it: an office, program, category, voucher, description, dates, payee and amount that agree are the same line. Where several rows are alike in all of these, they are as many lines, in order.

- **Found:** 4,661,504 of 4,661,539 rows of `transactions`, and 644,816 of 644,901 of `summary` and `totals`. `parses.csv_rows_located` has the count of each book.
- **Not found:** 120 rows, 35 of them transactions, have no `appropriation` and no `page_no`. They are left null and not guessed.
- **Only these three columns come from the book.** Amounts, codes and dates of these years are those of the CSV.

```sql
select quarter, csv_row_count - csv_rows_located as not_found
from duckdata.data.house.disbursements.parses
where csv_row_count > csv_rows_located
order by quarter;
```

### Books read for their lines

`pages` has each printed line of a book as a line, in reading order, with the leader dots that fill a column. That keeps the columns apart: the lines of the 2016 Q1, 2016 Q2 and 2017 Q1 books, read the same way, match the CSVs in number (305,472), in order and, commas and the zeros before a voucher number aside, in every date, code, voucher, category and amount. They differ in 89 cells, all printed so: 55 `HEALTH INSURANCE` without the plan's letter and 34 payees worded otherwise.

| Rule | Why |
|---|---|
| The offices are on the pages from the first with the column headings to the last with the printer's `VerDate` mark | The mail and allowance tables after them have none. `parses` has both pages |
| A heading is known by its place: appropriation, office, program, object class. A total closes it | The House's own names change and repeat: an office, its program and its class can share one |
| The appropriation and office a page repeats with `—Con.` must be those being read | Else the line is unread |
| `DO` is the payee of the line above, 220,000 times until 2010 Q3 | 10 begin an object class or follow a line without payee: they keep `DO` |
| The year of an entry date is the quarter's. On 17 rows the month is not of the quarter: `transaction_date` is null | The book prints `07–23` |
| A service year of 70 to 99 is 19xx, all others 20xx | Two digits are printed. Misprints stay: 12 rows have a year from 2025 on, up to 2061 |
| A transaction code of before 2010 Q4 stays; `transaction_code_name` is that of [what replaced it](codes_and_categories.md#transaction-code-data_source) | `P3`, `IV`, `VS` and `JV`, 1,031 rows, have none: the House does not say |
| Curly quotes and long dashes become plain ones | As in the CSVs; until 2010 Q3 a minus is a dash |
| Where a summary prints no program, `program` is null | 10 rows of 2009 Q3 to 2010 Q3, one office |

Every line between those pages was read in all 69 books. In the 26 that the rows come from, each office's rows were added up against every total printed for it, its programs and its object classes:

| Year | Books | Rows | Offices | Add up to the cent | Books where all sums do |
|---|---:|---:|---:|---:|---:|
| 2009, from Q3 | 2 | 250,004 | 1,970 | 1,970 | 2 |
| 2010 | 4 | 500,855 | 4,154 | 4,154 | 4 |
| 2011 | 4 | 441,661 | 4,158 | 4,158 | 4 |
| 2012 | 4 | 405,401 | 4,059 | 4,059 | 4 |
| 2013 | 4 | 388,956 | 3,873 | 3,872 | 3 |
| 2014 | 4 | 378,213 | 3,809 | 3,809 | 3 |
| 2015 | 4 | 385,836 | 3,804 | 3,804 | 2 |
| All | 26 | 2,750,926 | 25,827 | 25,826 | 22 |

With the summaries that is 255,321 sums, of which 11 are off. In the 43 books since 2016 all of 490,753 sums agree. The 11 are [errors of the House](printed_book.md#errors-in-the-books), and `parses.unreconciled` has each. `parse_status` is in the [words of all datasets](../../../dev/clean-table-patterns.md#parse_status):

```sql
select document_id, parse_status, unnest(unreconciled) as sum_off
from duckdata.data.house.disbursements.parses
where parse_status = 'checks_failed';
```

### Books read for their other tables

Seven tables come from the pages before and after the offices, for all 69 quarters: no CSV has them. Each row has its `document_id` and `page_no`. Every line of these tables was read; what each is checked against, and how it came out:

| Table | Books with it | Checked against | Checks | Passed | Books that agree |
|---|---|---|---:|---:|---:|
| `accountability` | 69, and `2017Q4/volume_1` | Its own three sums; the balances of the summary by appropriation | 355 | 351 | 68 of 70 |
| `appropriations` | The same | Before + transfers - net = after, line by line; the four column totals | 3,870 | 3,860 | 67 of 70 |
| `general_fund_receipts` | The same | The printed total; the receipts of `accountability` | 140 | 140 | 70 of 70 |
| `allowances` | 69 | No total is printed. Whether all 441 seats are there | 69 | 61 | 61 of 69 |
| `mass_communications` | 69 | No total is printed. Pieces and cost, each divided by its average per address, give as many addresses; the two tables have as many Members | 23,815 | 23,767 | 54 of 69 |
| `excluded_payees` | 54, from 2013 Q2; 7 of them say there is none | Nothing to check against | 0 | 0 | |
| `employee_index` | 69 | The name is on the page it gives | 995,612 | 995,611 | 68 of 69 |

`table_parses.failed_checks` has each that failed. Nearly all are [misprints of the House](printed_book.md#errors-in-the-books), and the rows are kept as printed. One is not: in the 2013 Q2 index the text of `BANICKI, ELIZABETH` is overprinted, and her name is garbled.

| Rule | Why |
|---|---|
| `is_current` marks the last printing of a statement, of a Member's mail of a quarter and of a Member's allowance as of a quarter | Books reprint them, amended: 818 rows of mail in 60 books, 450 allowances in two. Filter it, or a quarter counts twice |
| `quarter` is the book, `period_quarter` what the table is of | The two differ in amended tables, and in the 2017 Q4 book |
| The Total rows of the statements are checked and left out | The balances are in `accountability` |
| `transfers_usd` is above zero for what came in | Books to 2011 Q1 print what left above zero |
| Of two amounts in a line both are balances; of three the middle one is what was spent, or what lapsed if it equals the first and nothing is left | To 2010 Q3 zeros are left blank. The columns add up to their totals so |
| `allowances.organization` and the `state` of `mass_communications` are found by name: the same words in any order, or the last name and first given name, if exactly one fits | 30,563 of 30,936 and 56,029 of 58,674 rows. Of the rest of `allowances`, 103 are vacant seats; of the mail, most are short names (`Himes, Jim`) and misspellings. From 2025 Q3, all 2,192 offices found have the allowance's district in their code |
| `AQ` becomes `AS` and `NMI` `MP` in `allowances`; `coded_district` keeps `AQ` | The books change between them |

### Where each raw column went

| Raw table | Columns | Clean |
|---|---|---|
| `detail`, `DETAIL` rows | `organization` | `organization`, `office_name`, `budget_year`, `member_name` |
| | `fiscal_year_or_legislative_year` | `budget_year_type`; its year is always `budget_year`, which the build checks |
| | `organization_code`, `program_code`, `budget_object_class`, `budget_object_code` | `organization_code` and `coded_district`, `program_code`, `object_class_code`, `object_code` |
| | `program`, `sort_subtotal_description`, `description` | `program`, `object_class`, `description` |
| | `transaction_date`, `perform_start_dt`, `perform_end_dt` | `transaction_date`, `service_start_date`, `service_end_date` |
| | `data_source`, `document` | `transaction_code` and its name, `voucher_no` |
| | `vendor_name`, `vendor_id` | `payee_name` and `card_merchant`, `vendor_id` |
| | `amount`, `unnamed` | `amount_usd`; `unnamed` only held the shifted cells |
| `detail`, total rows | `organization`, `program`, `sort_subtotal_description`, `sort_sequence`, `description`, `amount` | `totals`: the same names, `total_of`, `amount_usd` |
| `summary` | `organization`, `program`, `description`, `ytd_amount`, `qtd_amount` | `summary` or `totals`: `object_class` or `total_of`, `ytd_amount_usd`, `amount_usd` |
| `detail`, `summary` | `quarter`, `row_no`, `url` | `quarter` and `quarter_start`, `line_no`, `file_name` (`files.url` has the address) |
| `files` | all ten | `files`: `page` is `listed_on`, `row_no` is `listing_no`, `title` and `note` are `link_text` and `link_note`, `last_modified` is `last_modified_at` |
| `documents` | all but the parts | `documents`; the text of `content` is in `pages`, its lines to 2015 Q4 in `transactions`, `summary` and `totals`, where they also give later rows their appropriation and page, and its other tables in those [above](#books-read-for-their-other-tables) |

## Querying the tables

- **Sum `transactions`**, not `summary`, for what the House spent: `summary` has only the offices of the budget year running in the quarter, $22.1 of $24.7 billion.
- **Group by `office_name`, filter by `budget_year`.** In one quarter an office pays bills of several budget years, each a row of `offices`.
- **A quarter is when it was paid.** For when the service was, use `service_start_date`.
- **Never add up `totals`** across `total_of`, nor both files.
- **Names are no keys.** A Member's spelling changes, employees have no id, and two vendors can share a name. From 2022 Q4 use `vendor_id` for vendors and `organization_code` for offices, though [a Member's code can change](offices_and_members.md#the-district-in-a-code-can-be-out-of-date).
- **It is gross.** Revolving funds buy what offices then pay them for, and both are rows, so the sums exceed the book's Statement of Accountability in every quarter ([why](printed_book.md#why-the-lines-add-up-to-more)).

- **Filter `is_current`** in `accountability`, `appropriations`, `general_fund_receipts`, `mass_communications` and `allowances`.
- **An office is not an allowance.** The same office holds a Member's allowance and the interns' money beside it, $16.8 million for 2025. To compare with `allowances`, filter `transactions` by `program = 'OFFICIAL EXPENSES OF MEMBERS'`, or by `appropriation`.

What does the House spend on? In 2026 Q3, staff pay is $259.3 of $494.0 million.

```sql
select object_class, count(*) as transactions, sum(amount_usd) as amount_usd
from duckdata.data.house.disbursements.transactions
where quarter = '2026Q3'
group by object_class
order by amount_usd desc;
```

Which Members' offices spent the most of their 2025 allowance, whenever the bills came?

```sql
select office_name, sum(amount_usd) as amount_usd
from duckdata.data.house.disbursements.transactions
where budget_year = 2025 and member_name is not null and program = 'OFFICIAL EXPENSES OF MEMBERS'
group by office_name
order by amount_usd desc
limit 10;
```

How much of the 2025 allowance did each district's office use? None used more than it had.

```sql
with spent as (
    select office_name, sum(amount_usd) as spent_usd
    from duckdata.data.house.disbursements.transactions
    where budget_year = 2025 and program = 'OFFICIAL EXPENSES OF MEMBERS'
    group by office_name
)
select a.state, a.district, a.member_name, a.amount_usd as allowance_usd, s.spent_usd
from duckdata.data.house.disbursements.allowances as a
inner join duckdata.data.house.disbursements.offices as o using (quarter, organization)
inner join spent as s using (office_name)
where a.quarter = '2025Q4' and a.allowance_year = 2025 and a.is_current
order by a.state, a.district;
```

### Pages

`document_id` is the book that prints a transaction and `page_no` its page. Here, a payment of Speaker Johnson's office for advertisements:

```sql
select p.page_no, p.page_text
from duckdata.data.house.disbursements.transactions as t
inner join duckdata.data.house.disbursements.pages as p using (document_id, page_no)
where t.quarter = '2026Q3' and t.line_no = 60023;
```

`office_pages` has all pages of an office, also those without one of its lines.

An office's heading is at the top of every left-hand page, with `—Con.` after it, and where the office begins. A right-hand page without one goes on with the last office of the page before. Of 2,232,368 pairs of an office and a voucher since 2016, all but 163 are on a page of that office; the rest are nearly all payroll and benefits entries. A page can also hold only an office's heading or totals.

The book words some offices otherwise: caucuses gain or lose `HON.`, and five names in `IN_BOOK` are matched by hand, such as the Democratic Whip, printed as `OFFICE OF THE MINORITY WHIP`. Every office has its pages, and to 2015 Q4 every page a row is read from is among them.

The PDF's pages are counted from 1: page 20 of the file is printed 12. Volumes repeat the pages of their quarter's whole book, so search `pages` with `document_id like '%/single_volume'`. The one exception is `2017Q4/volume_1`, pages 6 to 8: that quarter's own Statement of Accountability, in whose place the whole book reprints that of 2017 Q3. The bytes of a PDF are in [`duckdata.raw.house.disbursements.documents`](../../../sourcing/house/SOD_statement_of_disbursements.md#raw-tables).

### Joining other datasets

| To | By |
|---|---|
| Members in other House datasets | `offices.bioguide_id`, by `quarter` and `organization`: [how it is found](offices_and_members.md#joining-a-member-to-other-datasets) |
| A Member as payee | `vendor_id` like `MEMLA04%` |
| The files | `files` by `file_name`, or by `document_id` |

## How it is written

`just build house disbursements` reads the books not read yet, then pins one lake snapshot and builds the quarters one by one from the current landing of each CSV, or from the book of a quarter that has none. On 2027-01-01 the first build, with 73 books to read, took 33 minutes on a busy machine, and a build with none to read seven. The six tables of a quarter are replaced in one transaction, and after the last quarter the seven tables of [the books' other pages](#books-read-for-their-other-tables) with `table_parses`. So a quarter that lands or is revised needs the same command again, and a build that is killed goes on with the books it had not read. A quarter whose book has not landed yet has no `office_pages`; the log says so.

## What a person does when a check refuses

The command stops at the quarter it names and exits 1. Quarters before it are replaced, it and those after keep their rows.

| Check | Refuses | What to do |
|---|---|---|
| `files_listed` | A CSV in raw that the last listing does not have | The scrape stopped between the two: finish it with `--resume` |
| `rows_reconcile` | A raw row that is in neither `transactions`, `summary` nor `totals`, or in two | Look for a new `SORT SEQUENCE` or a description with `TOTALS:` |
| `total_known` | A total that is of no object class, program or office of its row | Read the row in raw; the House may print a new kind |
| `totals_reconcile` | In the CSVs, rows that do not add up to the total printed for their object class, program or office. Has never happened | A cell misread, or an error of the House's: compare the book. If it is the House's, name the office in the check |
| `book_adds_up` | A book with more than one office in 20 that misses a printed total, more unread lines than offices, or none | The layout or the text of `pages` has changed: read the lines the message quotes in the book. Fewer are logged and in `parses` |
| `book_tables_read` | A table of a book, the excluded names apart, that no page has. More than 20 lines unread, and more than one in 20 rows; the same of checks failed in `mass_communications` and `employee_index`. Fewer than 430 of the 441 seats; more than half of the sums of `accountability` or the receipts wrong, or a fifth of those of `appropriations` | Read the lines the message quotes in `pages`: a layout has changed. Fewer are logged and in `table_parses` |
| A warning `... have no Bioguide ID` | Nothing: the offices are there, `bioguide_id` is null | If it names a new Member, scrape and build `house members`, then this again |
| `budget_year_agrees` | A budget year code of another year than the office's name | Decide which of the two is right, or give the code's year a column |
| `offices_unique` | An office under two budget year types or two districts | Read its codes in raw |
| `members_have_districts` | From 2022 Q4, a name after `HON.` without a district, or the reverse | A caucus or the like: add it to `NO_PERSON` |
| `files_agree` | More than one office in 20 whose sums differ between the two CSVs, or a book's lines and summary | One of them may be of another version or quarter. Fewer are logged: see below |
| `rows_in_book` | More than one row in 20 of a quarter's CSVs that is not a line of its book. Fewer are logged | The book is another quarter's, or its layout has changed: compare a few rows with `pages` |
| `offices_in_book` | More than one office in 20 without a heading in the book. Fewer are logged | The book is another quarter's, or its headings have changed. One office alone: find its voucher in `pages` and add the heading to `IN_BOOK` |
| A conversion error | An amount or a date in a new form | Read the cell in raw |
| A not-null constraint | A blank where there never was one | If the file is right, allow it in a new migration |

### Offices that differ between lines and summary

17 in 69 quarters, logged by each build. In `offices`, `amount_usd` is that of the lines and `summary_amount_usd` the summary's. That of the lines equals its own printed total but in 2013 Q2.

| Quarter | Office | Lines | Summary |
|---|---|---:|---:|
| 2013 Q2 | 2013 HON. SANFORD D. BISHOP, JR. | 304,449.06 | 304,098.06 |
| 2014 Q2 | FISCAL YEAR 2014 OEM | 548,413.42 | 509,679.42 |
| 2017 Q1 | FISCAL YEAR 2017 STATIONERY | 849,847.66 | 857,855.16 |
| 2019 Q1 | FISCAL YEAR 2019 HOUSE CHILD CARE CENTER | 544,539.10 | 544,319.42 |
| 2019 Q2 | FISCAL YEAR 2019 HOUSE CHILD CARE CENTER | 626,495.01 | 626,714.69 |
| 2020 Q4 | 2020 DEMOCRATIC CAUCUS | 698,125.13 | 659,701.13 |
| 2020 Q4 | 2020 OFFICE OF THE MAJORITY LEADER | 947,300.64 | 929,720.64 |
| 2020 Q4 | 2020 OFFICE OF THE MINORITY WHIP | 580,390.07 | 579,840.07 |
| 2020 Q4 | 2020 OFFICE OF THE SPEAKER | 1,958,825.99 | 1,945,505.99 |
| 2020 Q4 | 2020 REPUBLICAN CONFERENCE | 460,368.08 | 455,368.08 |
| 2021 Q2 | 2021 COMM ON OVERSIGHT & REFORM | 2,767,093.28 | 1,828,336.52 |
| 2021 Q3 | 2021 COMM ON OVERSIGHT & REFORM | 2,884,415.43 | 2,731,803.06 |
| 2021 Q4 | FISCAL YEAR 2022 NET EXP OF EQUIP | 1,191,371.85 | 1,191,905.85 |
| 2022 Q1 | FISCAL YEAR 2022 COMMITTEE RENOVATION PROJECT | 44,395.54 | 84,884.00 |
| 2022 Q3 | FISCAL YEAR 2022 STATIONERY | 936,387.88 | 945,237.08 |
| 2023 Q2 | FISCAL YEAR 2023 NEW MEMBER ORIENTATION | -151.07 | 60,866.34 |
| 2024 Q3 | FISCAL YEAR 2024 NET EXP OF EQUIP | 1,083,511.90 | 1,083,761.90 |

In 2021 Q2 and Q3 the summary has the difference under `FISCAL YEAR 2021 COMM ON OVERSIGHT & REFORM`, an office the detail file does not have. In 2022 Q4 it calls 12 caucuses by another name than the detail file, which puts `HON.` before them; each of the two names is a row of `offices`, with one amount null.

## Deliberately left out

- **Codes, program and object class on a total that is not of them.** There the source repeats the row above: in all 380,100 total rows of the detail files.
- **Spaces** around cells, and double ones in `program`, `object_class` and `office_name`.
- **Object class codes before 2022 Q4.** The names map one to one, but for `FRANKED MAIL` and `RENT COMMUNICATION UTILITIES`, both 23; the files did not state them.
- **A check of `ytd_amount_usd` in the CSVs.** The lines of 25 offices do not add up to the total printed; those of the quarter all do. The books are checked.
- **Text of the books around their tables:** title, letter of submittal, contents, and the formula of the allowances. It is in `pages`.
- **Superseded files.** Raw keeps every version landed; query it by `dd_sourced_at`.

## Reference figures

A later quarter adds to them; no check holds them.

| Figure | Value |
|---|---|
| `transactions`, all quarters | 7,412,465 rows, $24,703,752,405.42 |
| `transactions`, from books and from CSVs | 2,750,926 rows, $8,090,686,154.43; 4,661,539 rows, $16,613,066,250.99 |
| `transactions`, 2016 Q1 and 2026 Q3 | $300,739,507.71 and $493,976,895.02 |
| From CSVs, by `transaction_code`: `AP`, `GL`, `AR`, null | 3,390,771; 838,395; 12,246; 420,127 |
| `totals` of an office, a program, an object class | 135,313; 146,879; 401,021 |
| `offices` in `transactions` only, in `summary` only | 34,678; 259 |
| Members named in `transactions` | 1,294 spellings |
| `summary.amount_usd` | $22,139,832,679.70 |
| `allowances` of 2026 Q1 | 441 rows, $850,261,976.00 |
| `mass_communications`, current rows of 2025 | 39.2 million pieces of mail, $20.9 million; 2,424 million other messages, $26.9 million |
| `documents` by `text_status` | `text` 73: 210,969 pages, each with text; the 69 whole books have 206,769 |
