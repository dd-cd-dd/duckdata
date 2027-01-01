# Report of the Secretary of the Senate: how the clean tables are derived

Why `duckdata.data.senate.disbursements` has its shape, how three publications of a report become one row, how to query it safely, and what a person does when a build refuses. Every column is in the [clean data dictionary](disbursements_clean_data_dictionary.md). The DDL and comments are [V91](../../../../incubator/V91__data_senate_disbursements.sql), for the lines [V92](../../../../incubator/V92__data_senate_disbursements_lines.sql), and for the mail [V93](../../../../incubator/V93__data_senate_disbursements_mail.sql). The build is [`disbursements.py`](../../../../packages/dd_clean/src/dd_clean/senate/disbursements.py) with [`_govinfo_scans.py`](../../../../packages/dd_clean/src/dd_clean/_govinfo_scans.py), which the [scans of the House](../../house/disbursement_scans/clean_tables.md) share, for the text of the scans and [`_disbursement_lines.py`](../../../../packages/dd_clean/src/dd_clean/senate/_disbursement_lines.py) for the lines. The raw tables are in the [sourcing file](../../../sourcing/senate/RSS_report_of_the_secretary_of_the_senate.md). On a local `duckdata.open_lake()` connection, swap the prefix `duckdata` for `lake`.

**Payments and pay are rows for April 2011 to September 2026,** all 31 reports. Of the scans of 1823 to 1994 there is the text only: [why](#what-is-not-read).

**Nor have all files landed.** Figures marked † are of 2027-01-01, when 142 of the 296 PDFs and 28,972 of the 57,280 page texts had. `report_parts.is_pdf_landed` and `page_texts_landed` say what is there. The other figures do not change as files land.

## Shape

| Table | What for | Rows |
|---|---|---:|
| **`reports`** | **Which reports there are, and what days each covers. Start here** | 221 |
| `report_parts` | The PDFs of each report, and which to count | 296 |
| **`lines`** | **Each payment, with payee, dates and amount; and pay by class** | 1,265,900 |
| **`salaries`** | **Each person's pay, by half-year and office** | 281,056 |
| `accounts` | The balance sheet of each office and funding year | 27,970 |
| `account_expenses` | What each of them spent by kind, beside the sum of its lines | 115,345 |
| `appropriations` | The summary at the front of each report | 2,781 |
| `mail_allocations` | Mail money and mass mail of each office, by quarter | 8,040 |
| `parses` | How far each PDF could be read | 222 |
| `pages` | The text of each page of those PDFs | 193,548 † |
| `documents` | Every file landed, and whether its text could be read | 29,127 † |
| `scanned_pages` | The text of each page of a scan, as GPO's program read it | 28,972 † |
| `scanned_words` | Each word of those, with its place on the page and its confidence | 17,640,180 † |
| `scanned_layout` | The blocks, lines and rules of those pages | 4,837,380 † |
| `files` | Every file GPO has of the reports, with size and hash | 114,868 |
| `catalogue_fields` | GPO's catalogue record of every package, value by value | 39,994 |
| `senate_documents` | All numbered Senate documents on govinfo since 1817 | 26,158 |

```mermaid
flowchart LR
  reports -- report_id --> report_parts
  report_parts -- document_id --> parses
  parses -- document_id --> accounts
  parses -- document_id --> appropriations
  parses -- document_id --> mail_allocations
  appropriations -- "document_id, appropriation_no" --> accounts
  accounts -- "document_id, account_no" --> account_expenses
  accounts -- "document_id, account_no" --> lines
  accounts -- "document_id, account_no" --> salaries
  report_parts -- document_id --> pages
  report_parts -- document_id --> documents
  report_parts -- "document_id = pdf_document_id" --> scanned_pages
  scanned_pages -- document_id --> scanned_words
  scanned_pages -- document_id --> scanned_layout
  report_parts -- package_id --> files
  report_parts -- package_id --> catalogue_fields
  senate_documents -- report_id --> reports
```

## Rules

| Rule | Why |
|---|---|
| A report is a numbered document, not a package: 229 packages are 221 reports | [Seven reports](coverage_and_comparability.md#two-editions-of-seven-reports) have a second edition in the series of Congress, and one (S. Doc. 102-19) is bound in two volumes, each a package |
| `report_id` is the package to read: the signed report, the scan, or the first of two volumes | `citation` is no key: to 1905 at least the numbers began anew each session, and nine citations are two reports each, as S. Doc. 22-2 |
| `is_counted` is true for the whole PDF of a signed report and for every scan, false for the two halves of a signed report and for the second edition | So each page counts once |
| A file `is_landed` if the lake has it with the hash GPO now records | A file GPO has changed since counts as not landed until the scrape fetches it again |
| A file GPO no longer records is not in `files`, and its rows leave the three `scanned_` tables | Raw keeps it |
| The title of a report is that of the package to read, with single spaces | The second edition's own is `report_parts.package_title` |
| `report_kind` is read from the title: [below](#kinds) | No field of the record says it |
| `issue_date_basis` is `year` where the record marks the day as not known, `period_end` where the date is the last day covered, and `day` for the rest | 14 scans have January 1 of a year that is all GPO knows; for others it puts the end of the half-year |
| **A scanned `Part 1` without a `Part 2` beside it is the whole report,** and is counted as such | Eight books, October 1983 to September 1986 and October 1990 to September 1991. GPO's records say `Issued in 2 pts.` of all eight. The title page of Part 2 stands inside each: S. Doc. 98-28 (page 977), 98-37 (937), 99-5 (929), 99-18 (889), 99-31 (833), 99-37 (865), 102-4 (969) and 102-10 (1113) |

### Periods

`period_start` and `period_end` are the first and last day covered, as the report's title states them, or for 25 reports the report itself. `period_source` says which and `period_page_no` the page, `period_basis` how.

| `period_basis` | Reports | Stated as | Read as |
|---|---:|---|---|
| `dates` | 129 | `from July 1, 1926, to June 30, 1927` | As stated |
| `day` | 41 | `in his possession on the 5th day of December, 1927` | That day, both first and last: all lists of property |
| `year_ending` | 27 | `the year ending December 4, 1858` | **The first day is ours:** a year before the day after |
| `year` | 19 | `during the year 1848` | **Both days are ours:** January 1 to December 31 |
| `month` | 1 | `the month of June, 1919` | The whole month |
| null | 4 | Nowhere | Null. An index, two answers to a question of the Senate, and a table of printing by session |

- **25 periods are from a page,** because the title has none, or one that is wrong or short. They are listed in the build as `STATED`, each with the page and the words, and the build looks for those words on that page once it has landed. In three the title says something else:

  | Report | Title | Page |
  |---|---|---|
  | `SERIALSET-01278_00_00-055-0054-0000` | year ending 1865 | year ending December 3, 1866 |
  | `SERIALSET-09784_00_00-002-0083-0000` | July 1, 1932, to February 28, 1933, and March 1, 1933 | and March 1, 1933, to June 30, 1933 |
  | `SERIALSET-11028_00_00-002-0184-0000` | July 1, 1944, to January 29, 1945 | The letter: July 1, 1944, to June 30, 1945 |
- **Receipts and expenditures are of these days.** A list of property in the same report (`has_property`) is of a day of its own, which is not carried.
- **`period_end` can be after `issue_date`,** on 12 reports. Six, of 1825 to 1835, are of `the year` and dated early that December, so they cannot hold all of it. Two are of a year with no day known. Four lists of property have December 1 as their date and are of the 4th to the 6th.
- **Years of the contingent fund overlap or leave days out.** `year ending December 2, 1855` is followed by `year ending November 30, 1856`, so 1855-12-01 and 02 are in both as we count. The reports state the last day only.

### Kinds

| `report_kind` | Reports | The title speaks of |
|---|---:|---|
| `receipts_and_expenditures` | 131 | Receipts and expenditures, or just `Report of the Secretary of the Senate` |
| `property` | 41 | The property in the Secretary's possession, and nothing else |
| `contingent_fund` | 31 | The contingent fund of the Senate, from which all but pay was paid |
| `staff_list` | 13 | The names, or the pay, of clerks and other staff |
| `other` | 4 | Payments for printing and books, a mileage claim, sums under one resolution |
| `index` | 1 | `General Index` to the reports, 1823 to January 1900 |

What these are: [the older reports](older_reports.md#what-the-series-is).

## The lines of a report

The PDFs are the only source, so each row is read off the page by where its parts stand: `payee_name` is what is below `PAYEE NAME`. The places come from the PDF itself, through `pypdf`. Nothing is read from a picture by machine, and nothing is guessed: what fits no column is kept in `parses.unread_lines`, 3 lines in all. Pages that are pictures [were typed by a person](#pages-typed-by-hand).

| `parse_status` | PDFs | Means |
|---|---:|---|
| `parsed` | 23 | Every sum printed below lines is the sum of those lines, to the cent, and no line of print was left over |
| `checks_failed` | 5 | All was read, and some sum is not that of its lines. All else of the report is as good |
| `parsed_with_gaps` | 3 | A line of print was left over: `unread_lines` has it |
| `unparsed_layout` | 0 | A page unlike the others. Nothing of the report is in the tables: `parse_problems` says why |
| `unparsed_scan` | 37 † | A scan |
| `not_landed` | 154 † | A scan whose file is not here yet |

The words are [those of the other datasets](../../../dev/clean-table-patterns.md#parse_status), but for `not_landed`, which only a dataset with a list of files to come can say.

**Why not from `pages`.** Its text has lost the columns. Of the 20 reports to March 2021 it has 3% to 16% of the payroll lines as name, title and amount on one line; the rest is run together out of order, as `29,666.66SENIOR POLICY ADVISOR FROM MAY. 2 TO JUL. 31SEIDMAN, LINDSEY WARD`. Since April 2021 each cell stands on a line of its own and nothing says which column it is from, and S. Doc. 118-2 and 118-8 lack most spaces.

### Layouts

| Reports | Layout | Read |
|---|---|---|
| April 2011 to March 2021, 20 reports | People first, then payments by kind, then the classes of pay | Yes |
| Since April 2021, 11 reports | People, classes of pay, payments | Yes |
| Committees, October 2016 to March 2017 | A sum of the people too, `PERSONNEL COMPENSATION` | Yes: a row of its own in `account_expenses` |
| Pay of Members (Section C) | Names, one sum | Yes. In the three reports from April 2011 to September 2012 the headings print each word over itself, piece by piece; the second print is dropped |
| Summary of appropriations (Section A) | A table over six or seven pages | Yes: from the text in 25 reports, [typed by a person](#pages-typed-by-hand) in six |
| Mail allocations (Section D) | A table per quarter | Yes, in `mail_allocations` |
| Letter, contents, notes | | No: in `pages` |

### Rules of the lines

| Rule | Why |
|---|---|
| A line without a document number, below one that has it, is a further line of that document: number, days and payee are filled in and `voucher_line_no` counts | The report prints them once |
| A line without an amount is the `detail` of the line above it | It is the route of a journey, mostly |
| `object_class` is the name of the sum below a line | The report has no heading above |
| `object_class_code` is the two digits that [`house.disbursements`](../../house/disbursements/README.md) has for the same class: 21 for travel, 25 for other services, 31 for equipment. Of net payroll it is told by `description`: 11 pay, 12 benefits, 13 former personnel | The Senate prints names alone. One code compares the two Chambers |
| A name or title broken over two lines is put together | The file has its parts one after the other |
| `office_name` and `funding_year` are those of the last balance sheet | So is the report laid out |
| Days and names are as printed, misprints too | `04/24/3013` is 3013-04-24 |
| The title and the days worked are apart in `salaries`: `CLERK FROM JUL. 1` is `CLERK` and `FROM JUL. 1` | Else every start gives a title of its own |

### Pay is there twice

`lines` has pay by class and `salaries` by person. **Never add the two.** The classes, all with `object_class = 'Net Payroll Expenses'`:

| `description` | People named |
|---|---|
| `PERSONNEL COMP. FULL-TIME PERMANENT` | Yes |
| `OTHER PERSONNEL COMPENSATION`, `RE-EMPLOYED ANNUITANTS`, `WHEN ACTUALLY EMPLOYED (WAE)` | In some accounts |
| `PERSONNEL BENEFITS` and the rarer ones | No |

So salaries are less than net payroll: 9,205.2 of 9,489.8 million dollars over the 31 reports.

**Members' own pay** is in `salaries` too, 3,223 rows. Its office was renamed, so go by the number of the appropriation:

```sql
select s.period_end, s.employee_name, s.position, s.days_worked, s.amount_usd
from duckdata.data.senate.disbursements.salaries as s
inner join duckdata.data.senate.disbursements.accounts as a using (document_id, account_no)
where a.appropriation_no = '0100'
order by s.period_end, s.salary_no;
```

With `<>` in place of `=` it is the staff alone.

### How the reading is checked

| Check | Column | Accounts checked | Hold |
|---|---|---:|---:|
| The rows of a balance sheet come to its totals | `accounts.sheet_adds_up` | 27,970 | 27,969 |
| **Lines come to the sums printed below them** | `accounts.lines_match` | 12,812 | 12,786 (99.8%) |
| Those sums are the figures of the balance sheet | `accounts.sheet_matches` | 12,812 | 11,298 (88.2%) |
| The people come to the classes of pay | `accounts.salaries_match` | 6,304 | 5,327 (84.5%) |
| The appropriations come to their total | `parses.summary_matches` | 27 reports | 27; the other four print none |

By fiscal year, in reports and accounts that have lines:

| Fiscal year | Reports | `parsed` | Accounts with lines | `lines_match` | `sheet_matches` | With people | `salaries_match` |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2011, April to September | 1 | 0 | 328 | 328 (100.0%) | 327 (99.7%) | 155 | 122 (78.7%) |
| 2012 | 2 | 1 | 690 | 690 (100.0%) | 684 (99.1%) | 308 | 213 (69.2%) |
| 2013 | 2 | 1 | 749 | 749 (100.0%) | 747 (99.7%) | 329 | 215 (65.3%) |
| 2014 | 2 | 2 | 680 | 680 (100.0%) | 677 (99.6%) | 309 | 225 (72.8%) |
| 2015 | 2 | 2 | 729 | 729 (100.0%) | 726 (99.6%) | 321 | 214 (66.7%) |
| 2016 | 2 | 2 | 717 | 717 (100.0%) | 709 (98.9%) | 307 | 242 (78.8%) |
| 2017 | 2 | 1 | 733 | 732 (99.9%) | 721 (98.4%) | 317 | 223 (70.3%) |
| 2018 | 2 | 2 | 695 | 695 (100.0%) | 691 (99.4%) | 311 | 225 (72.3%) |
| 2019 | 2 | 2 | 951 | 951 (100.0%) | 942 (99.1%) | 482 | 381 (79.0%) |
| 2020 | 2 | 2 | 908 | 908 (100.0%) | 821 (90.4%) | 488 | 415 (85.0%) |
| 2021 | 2 | 2 | 974 | 974 (100.0%) | 816 (83.8%) | 490 | 443 (90.4%) |
| 2022 | 2 | 1 | 933 | 932 (99.9%) | 709 (76.0%) | 486 | 454 (93.4%) |
| 2023 | 2 | 1 | 960 | 959 (99.9%) | 715 (74.5%) | 501 | 494 (98.6%) |
| 2024 | 2 | 1 | 895 | 875 (97.8%) | 665 (74.3%) | 494 | 479 (97.0%) |
| 2025 | 2 | 2 | 958 | 958 (100.0%) | 674 (70.4%) | 511 | 493 (96.5%) |
| 2026 | 2 | 1 | 912 | 909 (99.7%) | 674 (73.9%) | 495 | 489 (98.8%) |
| All | 31 | 23 | 12,812 | 12,786 (99.8%) | 11,298 (88.2%) | 6,304 | 5,327 (84.5%) |

Of the 30,593 sums printed below lines 30,567 (99.9%) are those of the lines, and in 26 of the 31 reports all are. Where sum and sheet differ, the median gap is $3,400 for net payroll since April 2021, $85 for travel and $80 for contracts before.

**Where they fail, it is the report that differs,** in every case we looked up on the page:

| What | Where |
|---|---|
| Sums of travel that are not those of the lines above, by up to $15,611 | S. Doc. 118-11, 20 offices; one each in 117-10 and 118-2, three in 119-8 |
| Pages bound out of order | S. Doc. 115-5, Foreign Relations, pages 2207 to 2214 |
| Net payroll on the sheet is not the sum of the classes | 937 sums since April 2021, 22 before |
| Fees moved between travel and other services, on the sheet but not below the lines | S. Doc. 116-14, 82 accounts |
| People come to more or less than their classes | Mostly leaders, the Sergeant at Arms and the Secretary before 2021: 897 of 977 |
| One person's title is wider than its column. Its end, `REDUCTION FROM SEP. 19`, is in `unread_lines`, so `days_worked` is null though part of the half-year was worked | S. Doc. 112-4, 112-7 and 113-2, a line each: all that is unread |
| The half-year on the sheet is the year to date | S. Doc. 114-17, [pay of Members](accounts_and_categories.md#signs) |

The figures of the summary misprinted or misread in the text, such as `13,070.028.09`, are mended where the row then adds up to its balance, and only there.

### Pages typed by hand

Some pages are pictures, or letters drawn as shapes. A person read them and typed them into [`_disbursement_pictures.txt`](../../../../packages/dd_clean/src/dd_clean/senate/_disbursement_pictures.txt), which goes through the same reader and the same checks as the text of the others.

| Pages | S. Doc. |
|---|---|
| The whole summary, Section A | 114-13, 114-17, 115-2, 115-5, 116-10, 117-8 |
| One page of it | 115-6, page 11 |
| A balance sheet with 16 payments | 118-8, page 352 |
| Blank, or the letter again before the second part: noted as such | 113-22, 113-25, 114-4, 118-13, 119-3, 119-5, 119-8 |

- **How sure:** each row comes to its balance and the rows to the printed total, but for 117-8, which prints none. The page of 118-8 comes to its sums. `parses.typed_pages` has the eight reports' pages.
- **A new report** whose pages after the first balance sheet include a picture is `parsed_with_gaps`, with `a picture` and the page in `unread_lines`. Look at the page. If it has figures, type it below a line `== <package> <page>`; if not, that line alone will do. Then raise `PARSER`.

### What is not read

| Reports | Why |
|---|---|
| October 1983 to September 1994, scans | Lines like today's, but read by a machine with errors in the amounts. Of four books tried, 4 of 449 offices have salaries that come to the total printed below them (October 1991 to September 1994, `scanned_words`). The check that holds for the others would fail nearly everywhere |
| 1823 to 1972, scans | A dozen forms of table over 150 years, some in prose, and a poorer text still: [layouts](older_reports.md) |

Both would need the pages to be read again from the pictures, by a better program, and a check of each sum. The words and their places are in `scanned_words`.

## The two texts of a scan

| | `pages` | `scanned_pages`, `scanned_words` |
|---|---|---|
| From | The text layer in the PDF, read by `pypdf` | GPO's [ALTO](https://www.loc.gov/standards/alto/) file for the page |
| For | All 296 PDFs | The 191 scans |
| Order | As in the PDF | Block by block, as the program saw them: margins first |
| Places, confidence | No | For each word |

- **They come from the same reading of the page as a rule,** yet differ in words here and there. Neither is always the better.
- **Neither keeps the columns of a table together.** In the scans, rebuild a row from `scanned_words`: words of one printed row have about the same `top_px`.
- **A hyphen at the end of a line** is a `-` in `page_text`, and `has_hyphen` of the word. `whole_word` has the word put together, on both halves.
- **Pixels are of the picture GPO read,** `width_px` by `height_px` of `scanned_pages`. Scans differ in scale, so compare shares of the page.
- **An empty `page_text`** is a blank page, or one the program took for a picture: see `Illustration` in `scanned_layout`.

## How to query it safely

**What was paid to whom,** without pay:

```sql
select payee_name, count(*) as payments, sum(amount_usd) as paid_usd
from duckdata.data.senate.disbursements.lines
where object_class is distinct from 'Net Payroll Expenses' and transaction_date >= date '2025-10-01'
group by payee_name
order by paid_usd desc
limit 20;
```

**A Senator's office over time,** of all its funding years:

```sql
select period_end, count(*) as funding_years, -sum(net_expenditures_usd) as spent_usd
from duckdata.data.senate.disbursements.accounts
where bioguide_id = 'C001035'
group by period_end
order by period_end;
```

`bioguide_id` is that of Susan Collins in [`senate.members`](../members/README.md). An office that is no Senator's has a name alone: look up first how it is written, `select distinct office_name ... where office_name ilike '%chaplain%'`.

**Pay by title,** of those there the whole half-year:

```sql
select period_end, count(*) as people, median(amount_usd) as median_usd
from duckdata.data.senate.disbursements.salaries
where position = 'LEGISLATIVE DIRECTOR' and days_worked is null
group by period_end
order by period_end;
```

**The page a row is from** opens at `report_parts.pdf_url || '#page=' || page_no`, by `document_id`.

**One text per page,** each report once:

```sql
select r.citation, r.period_start, r.period_end, p.page_no, p.page_text
from duckdata.data.senate.disbursements.reports as r
inner join duckdata.data.senate.disbursements.report_parts as f using (report_id)
inner join duckdata.data.senate.disbursements.pages as p using (document_id)
where f.is_counted and p.page_text ilike '%barber shop%'
order by r.period_start, f.part_no, p.page_no;
```

Without `f.is_counted` a page of a signed report comes back twice, and of a second edition three times.

**The printed rows of a scanned page,** from the places of its words:

```sql
select
    (w.top_px + w.height_px // 2) // 32 as row_no,
    string_agg(w.word, ' ' order by w.left_px) as printed_row,
    min(w.confidence) as least_confidence
from duckdata.data.senate.disbursements.scanned_words as w
where w.package_id = 'SERIALSET-14154_00_00-002-0016-0000' and w.page_no = 700
group by row_no
order by row_no;
```

The 32 pixels are for this scan. With too many, two rows fall together, and with too few one falls apart: try out what suits a scan, and expect some of both where a page lies askew.

**What is still to land:**

```sql
select
    r.report_id, r.citation, f.is_pdf_landed,
    f.page_count - f.page_texts_landed as texts_to_land
from duckdata.data.senate.disbursements.reports as r
inner join duckdata.data.senate.disbursements.report_parts as f using (report_id)
where f.is_counted and (not f.is_pdf_landed or not f.are_page_texts_landed)
order by r.period_end;
```

**A field of the catalogue,** such as GPO's count of pages:

```sql
select package_id, value
from duckdata.data.senate.disbursements.catalogue_fields
where field_path = 'physicalDescription/extent' and attribute is null;
```

- **Full accounts only:** `report_kind = 'receipts_and_expenditures'`, since December 1869. Before, the contingent fund and the pay of the staff are reports of their own.
- **What an appropriation spent, with and without its employer's contributions:** `appropriations` against `accounts`, by `document_id` and `appropriation_no`. [Why they differ](accounts_and_categories.md#agency-contributions).
- **Time series:** `period_end`, not `issue_date`. GPO dates a report up to 11 months after its last day. For payments `lines.transaction_date`.
- **Only what is checked:** join `accounts` and filter `lines_match`, or `parses` with `parse_status = 'parsed'`.
- **Count pages** with `reports.page_count`. It is null for a signed report whose PDF has not landed.

## Joining

| To | On |
|---|---|
| [Senators](../members/README.md) | `bioguide_id` of `accounts`, `mail_allocations` and, for a Senator's own pay, `salaries`. 14,523 of 14,540 accounts of a Senator have one, 6,525 of 6,552 allocations and 3,058 of 3,067 rows of pay: a surname that two Senators share is left without, and so is one misspelled |
| [Committees and offices](offices_and_senators.md), staff, payees | No id: `accounts.office_name`, `lines.payee_name` and `salaries.employee_name` are names as printed |
| The House's statements of disbursements | `period_start` and `period_end`: two quarters of the House make one half-year here. [What compares](coverage_and_comparability.md#against-the-house) |
| Other Senate documents, by the sender | `senate_documents`, by `citation`, and before 1905 by date too |
| govinfo | `details_url`, `pdf_url`; `package_id` is the id of GPO's API too |

## How it is written

```sh
just scrape --if-changed senate disbursements   # or --from-scratch ... --resume, to go on with the files
just build senate disbursements
```

1. `documents` and `pages` take in the files landed since the last build: about 3,000 pages a minute with two processes.
2. The three `scanned_` tables do the same, 2,000 files to a transaction: some 10,000 pages a minute.
3. The other five are made from one snapshot of the lake, checked, and replaced together in two or three seconds.
4. The lines are read from the reports that are new or whose file has changed, a transaction to each: about half a minute a report with two processes, 17 minutes for all. Raise `PARSER` in `_disbursement_lines.py` with every change of the reader, and the next build reads all 31 again.

A build may run while the scrape does, and a build that is stopped goes on where it was. With nothing new it takes three seconds, and the lines 0.2 of them.

## What a person does when a check refuses

A report that cannot be read stops nothing: look at `parses` after a build for `unparsed_layout`. `a balance sheet unlike the others` and the page mean a new layout, for which `_disbursement_reader.py` must be extended. Look for `parsed_with_gaps` too: `a picture` in `unread_lines` is [a page to type](#pages-typed-by-hand), and `dollars without the headings of the lines` a page the reader did not know for what it is.

When a check refuses, nothing of the five tables is replaced, and no report is read. What steps 1 and 2 wrote stays, and is right.

| Message | Refuses | What to do |
|---|---|---|
| `is empty: just scrape ...` | Files that have never landed | Run the command it gives |
| `known_packages` | A file of a package whose record has not landed | The landing is broken: scrape again |
| `unique_key` | Two rows of one key | Read them in raw: GPO names a file twice, or lists one PDF in two places |
| `known_files` | A file that is no PDF, cover page, page text or thumbnail | A new kind of file: give it a `file_kind` |
| `counted_once` | A report with no PDF to count, or two parts of one number | GPO has changed the files of a package: read `files` |
| `page_text_whole` | A page text in several parts, or twice in one landing | It has outgrown 4 MiB, or a landing is broken |
| `list_read` | A row of GPO's list without a Congress, kind, date or size that can be read | Read the row it prints: the list has a new form |
| `a record without ...` | A catalogue record with no title, citation or number | Read `packages.mods` |
| `text between the elements` | A record with text where no column takes it | The same |
| `not a page in ALTO and pixels` | A page text of another format | Extend `read_alto` |

**Warnings refuse nothing:** the tables are served with what GPO's catalogue says. None of these has been logged so far but the last.

| Message | Says | What to do |
|---|---|---|
| `senate_links` | The Senate's page links to a PDF that is not in its package | The Senate links a new edition. Scrape again |
| `senate_periods` | The Senate's page gives another period than GPO's title | One of them is wrong: read the report's cover. `reports` has both |
| `periods_quoted` | The words of a period read from a page are not on that page | GPO has read the page again. Look at it and correct `STATED` |
| `whole_is_its_parts` | A whole PDF has more pages than its two parts together, or over 25 fewer: most second parts repeat the 16 to 21 pages of title and contents | One of the three is of another edition |
| `scan_pages` | A scan's PDF has other pages than it has page texts | The page numbers of `scanned_` tables rest on it: compare `pdf_page_count` and `page_count` of `report_parts` |
| `document_repeats_title` | A row of GPO's list says more in `document` than number, part and title | Read the row in raw: the table lacks what is more |
| `in no column` | Elements and attributes of page texts that the build does not know, with their number | Extend `read_alto` |
| `who are not one person of` | How many Senators' offices, pay or mail are of a name that the members' tables do not have as one person | [How names are matched](../../house/members/clean_tables.md#matching-a-name) |

## Where each raw column went

| Raw | Clean |
|---|---|
| `report_files.package_id` | `report_parts`, by `pdf_url` |
| `.period`, `.details_url` | `reports.senate_period`, `.senate_details_url` |
| `.file_label`, `.file_size` | `report_parts.senate_label`, `.senate_file_size` |
| `.url` | `report_parts.pdf_url` |
| `senate_documents.browse_path`, `.row_no` | The same and `browse_row_no`; `congress`, its two years and the kind are read from the path |
| `.package_id`, `.publish_date` | The same, the second as a date |
| `.title` | `title` and `serial_set_volume`. GPO's `:;` before a subtitle is a colon |
| `.document` | `citation` and `part`; the rest is the title again, cut at 200 characters, which the build checks |
| `.pdf_file` | `pdf_url` |
| `.pdf_size` | `pdf_mib`, of KB, MB or GB of 1,024. The `D` before it stands exactly where the size is 200 MB or more |
| `packages.package_id`, `.url` | `report_parts.package_id`, `.catalogue_url` |
| `.mods` | `catalogue_fields`, every value below the outermost element; the chief ones in `reports` and `report_parts` too |
| `package_files`, every column | `files`, under the same names but `document_id` (`file_name`), `format_code` (`format_key`), `format_name` (`format_note`), `gpo_object_id` (`object_id`) |
| `documents.document_id`, `.url`, `.media_type`, `.bytes`, `.sha256` | `documents` |
| `.content` | PDFs: `pages`. Page texts: the `scanned_` tables. Cover pages: `report_parts.cover_text`. The Senate's page: `reports`, `report_parts` |
| The lineage columns | Every table. A report has those of the package to read, a file its own |

## Deliberately left out

- **The lines of the scans:** [what is not read](#what-is-not-read).
- **Any matching** of payees, staff or committees over the years. They are names as printed. Senators alone have an id.
- **The bytes of the files,** `documents.content`, with `part_no` and `parts`. They stay in raw.
- **Thumbnails** were never collected. `files.url` opens one.
- **Of a page text:** the boxes of the spaces between words, which the places of the words tell; the program's ids of elements, for which `box_no`, `word_no` and `line_box_no` stand; the page's `PHYSICAL_IMG_NR` and the other attributes of the `Page` element but its size; the name of the schema.
- **Of a catalogue record:** the attributes of its outermost element, which are GPO's internal id (also an `identifier`) and the version of the format.
- **Of the Senate's page:** its prose and navigation.
- **Any repair** of a name or title. GPO's `SETPEMBER` stays. Of the figures only misread ones of the summary are mended, and the year in the heading of one mail table.
- **Earlier landings.** A file GPO replaces stays in raw under its `dd_sourced_at`.

## Reference figures

A later report moves them; no check holds them.

| Figure | Value |
|---|---|
| Reports, packages, PDFs | 221, 229 and 296 |
| Files GPO records, raw and clean; their bytes | 114,868 and 114,868; 31,564,930,017 and the same |
| PDFs and links on the Senate's page | 93 links, 31 reports, each in `report_parts` |
| Periods of the 31 reports since 2011 | The same in GPO's title and on the Senate's page. Each begins the day after the one before, April 2011 to September 2026 |
| Pages of a scan by GPO's record (`extent`) and page texts | The same for each of 191: 57,280 |
| Pages of a recent PDF by GPO's record and as read | The same for all 13 packages whose record says: 6 signed reports, 7 of the congressional series |
| Pages of the 31 whole reports, and of them in neither part | 72,736, and 24: covers, which say `Part I` or `Part II` in a part |
| Values of the 229 catalogue records, raw and clean | 39,994 and 39,994: 16,539 attributes and 23,455 texts |
| Senate documents listed, raw and clean | 26,158 and 26,158, of 26,102 packages; 2,012 without a number |
| Reports in that list | 196, in 202 rows. The signed reports are not, nor is `SERIALSET-00145_00_00-002-0002-0000` |
| Size listed against bytes, 202 PDFs | 0.97 to 1.04 |
| Words in the page texts landed, raw and clean † | 17,640,180 and 17,640,180 |
| Blocks, lines and other boxes of them, raw and clean † | 4,837,380 and 4,837,380 |
