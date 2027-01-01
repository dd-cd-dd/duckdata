# House disbursements: how the clean tables are derived

Why `duckdata.data.house.disbursements` has its shape, the rules that turn raw into it, how to query it safely, what a build checks and what a person does when it refuses. Every column is in the [clean data dictionary](disbursements_clean_data_dictionary.md). The DDL and comments are [V59](../../../../incubator/V59__data_house_disbursements.sql), the build is [`disbursements.py`](../../../../packages/dd_clean/src/dd_clean/house/disbursements.py), the raw tables are in the [sourcing file](../../../sourcing/house/SOD_statement_of_disbursements.md#raw-tables). Counts are of the files as landed 2026-12-31, 2016 Q1 to 2026 Q3. On a local `duckdata.open_lake()` connection, swap the prefix `duckdata` for `lake`.

## Shape

One table per question, each row as wide as the source allows.

| Table | Question | Made from | Rows |
|---|---|---|---:|
| **`transactions`** | **What was paid, to whom, by which office? Start here** | detail CSVs, `DETAIL` rows | 4,661,539 |
| `offices` | What did an office spend in a quarter? | `transactions` and `summary` | 45,624 |
| `summary` | What has an office spent in its budget year so far? | summary CSVs, lines | 189,044 |
| `totals` | What totals did the House print? | both CSVs, total rows | 455,857 |
| `office_pages` | On which pages of the book is an office? | `pages` and `offices` | 175,743 |
| `files` | Which files does the House offer now? | the two House pages | 159 |
| `documents` | Which books are there, and have they text? | the PDFs | 73 |
| `pages` | What does a page say? | the PDFs | 210,969 |

Before 2016 there are no CSVs: for 2009 Q3 to 2015 Q4 the lake has the text of `pages` only.

## Rules

| Rule | Why |
|---|---|
| One shape for both layouts: what the files lack before 2022 Q4 is null | Those six columns cannot be told from the older rows |
| Totals have a table of their own | Left among the rows they triple every sum |
| `organization` is as sent; `office_name` and `budget_year` are its two halves | The source puts the budget year in the name: `2026 HON. ADAM SMITH`, `FISCAL YEAR 2026 CLERK OF THE HOUSE` |
| `budget_year_type` is the source's code from 2022 Q4. Before, `FISCAL YEAR` means fiscal and `HON.` legislative; the rest is null | Committees and leadership have no prefix, but so have 20 offices that turn out to be on the fiscal year |
| `member_name` is what follows `HON.`, unless it is a vacant seat (`18TH DISTRICT OF TEXAS`) or, in 2022 Q4, a caucus | Filter `member_name is not null` for the offices of Members |
| `coded_district` is the first four characters of a Member's `organization_code` | `LA04JOM` is Louisiana 4. It is the code's district and [often a former one until 2025 Q2](offices_and_members.md#the-district-in-a-code-can-be-out-of-date), hence the name |
| `program`, `object_class` and `office_name` have single spaces | The CSVs put a space for a comma: `RENT  COMMUNICATION  UTILITIES`. Other text keeps them |
| Padding goes, and a blank cell is null | The source fills blanks with spaces in some columns and files only |
| `card_merchant` is what follows `CITI PCARD-` or `CITIBANK -` in `payee_name` | 524,686 of the 1,026,216 rows paid by card name the merchant |
| An office's pages are found by its heading | See [Pages](#pages) |

### Repairs

All are made in the build; raw keeps what was sent. The 12 rows with a `repair` are printed in the book as mended, each checked by voucher and amount.

| Repair | Rows | `repair` |
|---|---:|---|
| A comma split the payee, so the cells after it sit one column to the right: they are moved back and the payee gets its comma again, where the book prints a semicolon. One row in each of 2020 Q3, 2021 Q1, 2021 Q4, 2022 Q1, 2022 Q2, 2022 Q3, 2023 Q3 and 2025 Q3 | 8 | `cells_shifted` |
| A service date has the year 1818 (2018 Q3), 3019 (2019 Q1) or 0026 (two in 2026 Q2): read as 2018, 2019 and 2026, which the row's other date bears out | 4 | `century` |
| `VENDOR ID` is padded with zeros to 10 digits in 2024 Q4: dropped | 60,365 | |
| 2019 Q1 writes `28-MAR-2019`, the others `1-Jul-26`: both are dates | 108,131 | |

Nothing else is corrected: misspelt names, 175 services that end before they start, one that starts in 2048, and rows repeated in full are as the House sent them.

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
| `documents` | all but the parts | `documents`; the text of `content` is in `pages` |

## Querying the tables

- **Sum `transactions`**, not `summary`, for what the House spent: `summary` has only the offices of the budget year running in the quarter, $14.7 of $16.6 billion.
- **Group by `office_name`, filter by `budget_year`.** In one quarter an office pays bills of several budget years, each a row of `offices`.
- **A quarter is when it was paid.** For when the service was, use `service_start_date`.
- **Never add up `totals`** across `total_of`, nor both files.
- **Names are no keys.** A Member's spelling changes, employees have no id, and two vendors can share a name. From 2022 Q4 use `vendor_id` for vendors and `organization_code` for offices, though [a Member's code can change](offices_and_members.md#the-district-in-a-code-can-be-out-of-date).
- **It is gross.** Revolving funds buy what offices then pay them for, and both are rows, so the sums exceed the book's Statement of Accountability in every quarter ([why](printed_book.md#why-the-lines-add-up-to-more)).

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
from duckdata.data.house.disbursements.offices
where budget_year = 2025 and member_name is not null
group by office_name
order by amount_usd desc
limit 10;
```

### Pages

`document_id` is the book that prints a transaction, and `office_pages` the pages with its office. A voucher number narrows it to the page; the book pads a number with zeros to 8 digits. Here, a payment of Speaker Johnson's office for advertisements:

```sql
select p.page_no, p.page_text
from duckdata.data.house.disbursements.transactions as t
inner join duckdata.data.house.disbursements.office_pages as o using (document_id, organization)
inner join duckdata.data.house.disbursements.pages as p using (document_id, page_no)
where t.quarter = '2026Q3' and t.line_no = 60023 and contains(p.page_text, lpad(t.voucher_no, 8, '0'));
```

An office's heading is at the top of every left-hand page, with `—Con.` after it, and where the office begins. A right-hand page without one goes on with the last office of the page before. Of 2,232,368 pairs of an office and a voucher, all but 163 are on a page of that office; the rest are nearly all payroll and benefits entries. A page can also hold only an office's heading or totals.

The book words some offices otherwise: caucuses gain or lose `HON.`, and five names in `IN_BOOK` are matched by hand, such as the Democratic Whip, printed as `OFFICE OF THE MINORITY WHIP`. Every office in the CSVs has its pages.

The PDF's pages are counted from 1: page 20 of the file is printed 12. Volumes repeat the pages of their quarter's whole book, so search `pages` with `document_id like '%/single_volume'`. The one exception is `2017Q4/volume_1`, pages 6 to 8: that quarter's own Statement of Accountability, in whose place the whole book reprints that of 2017 Q3. The bytes of a PDF are in [`duckdata.raw.house.disbursements.documents`](../../../sourcing/house/SOD_statement_of_disbursements.md#raw-tables).

### Joining other datasets

| To | By |
|---|---|
| Members in other House datasets | `coded_district` with the date from 2025 Q3 on only, and `member_name` before; American Samoa is `AQ00`. There is no Bioguide ID: [what works when](offices_and_members.md#joining-a-member-to-other-datasets) |
| A Member as payee | `vendor_id` like `MEMLA04%` |
| The files | `files` by `file_name`, or by `document_id` |

## How it is written

`just build house disbursements` reads the books not read yet, then pins one lake snapshot and builds the quarters one by one from the current landing of each CSV. On 2027-01-01 the 73 books took 42 minutes on a busy machine, and a build with none to read took one to one and a half minutes. The five tables of a quarter are replaced in one transaction. So a quarter that lands or is revised needs the same command again, and a build that is killed goes on with the books it had not read. A quarter whose book has not landed yet has no `office_pages`; the log says so.

## What a person does when a check refuses

The command stops at the quarter it names and exits 1. Quarters before it are replaced, it and those after keep their rows.

| Check | Refuses | What to do |
|---|---|---|
| `files_listed` | A CSV in raw that the last listing does not have | The scrape stopped between the two: finish it with `--resume` |
| `rows_reconcile` | A raw row that is in neither `transactions`, `summary` nor `totals`, or in two | Look for a new `SORT SEQUENCE` or a description with `TOTALS:` |
| `total_known` | A total that is of no object class, program or office of its row | Read the row in raw; the House may print a new kind |
| `totals_reconcile` | Rows that do not add up to the total printed for their object class, program or office. Has never happened | A cell misread, or an error of the House's: compare the book. If it is the House's, name the office in the check |
| `budget_year_agrees` | A budget year code of another year than the office's name | Decide which of the two is right, or give the code's year a column |
| `offices_unique` | An office under two budget year types or two districts | Read its codes in raw |
| `members_have_districts` | From 2022 Q4, a name after `HON.` without a district, or the reverse | A caucus or the like: add it to `NO_PERSON` |
| `files_agree` | More than one office in 20 whose sums differ between the two CSVs | One of them may be of another version or quarter. Fewer are logged: see below |
| `offices_in_book` | More than one office in 20 without a heading in the book. Fewer are logged | The book is another quarter's, or its headings have changed. One office alone: find its voucher in `pages` and add the heading to `IN_BOOK` |
| A conversion error | An amount or a date in a new form | Read the cell in raw |
| A not-null constraint | A blank where there never was one | If the file is right, allow it in a new migration |

### Offices that differ between the two CSVs

15 in 43 quarters, logged by each build. In `offices`, `amount_usd` is the detail file's and `summary_amount_usd` the summary's. The detail file's equals its own printed total each time.

| Quarter | Office | Detail | Summary |
|---|---|---:|---:|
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
- **A check of `ytd_amount_usd`.** The lines of 25 offices do not add up to the total printed; those of the quarter all do.
- **Which appropriation a row is of.** An office or program can have several totals, each of another appropriation by the look of it, and two can follow each other with no row between: the source does not say which rows belong to which.
- **What only the books have:** line items before 2016, allowances, balances, mail tables and the index of employees. Their text is in `pages`.
- **Superseded files.** Raw keeps every version landed; query it by `dd_sourced_at`.

## Reference figures

A later quarter adds to them; no check holds them.

| Figure | Value |
|---|---|
| `transactions`, all quarters | 4,661,539 rows, $16,613,066,250.99 |
| `transactions`, 2016 Q1 and 2026 Q3 | $300,739,507.71 and $493,976,895.02 |
| By `transaction_code`: `AP`, `GL`, `AR`, null | 3,390,771; 838,395; 12,246; 420,127 |
| `totals` of an office, a program, an object class | 95,223; 103,201; 257,433 |
| `offices` in `transactions` only, in `summary` only | 22,525; 198 |
| Members named in `transactions` | 981 spellings |
| `summary.amount_usd` | $14,681,948,169.35 |
| `documents` by `text_status` | `text` 73: 210,969 pages, each with text; the 69 whole books have 206,769 |
