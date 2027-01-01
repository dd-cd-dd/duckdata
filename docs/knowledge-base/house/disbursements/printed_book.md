# The printed book (PDF)

Each quarter is also a book, printed as a House document: 69 of them from 2009 Q3 to 2026 Q3, 206,769 pages, in `duckdata.raw.house.disbursements.documents` as `<quarter>/single_volume`. Read from the lake 2026-12-31 with `pdftotext -layout`; every book has a text layer.

## Parts

Pages of the 2026 Q3 book. Its printed page numbers are 8 behind the PDF's at the start of the body and 5 behind in the index.

| Part | PDF page | In the CSVs |
|---|---:|---|
| Title, House document number, date of referral | 1, 2 | No |
| Letter of submittal from the CAO to the Speaker | 3 | No |
| Contents | 4, 5 | No |
| [Statement of Accountability](#statement-of-accountability), Summary of Transactions by Appropriations, general fund receipts | 6 to 8 | No |
| Body, office by office: totals for the year and the quarter by category, then the lines | 9 to 3213 | Yes: lines in `detail`, totals in `summary` |
| Listing of Excluded Information | 3214 | No |
| Mass mailings; mass communications, with amended tables of the quarter before | 3215 to 3241 | No |
| [Members' allowances](#members-allowances): the formula, then a table | 3242 to 3255 | No |
| Alphabetical index of officers and employees | 3256 to 3320 | Names, without pages |

The body repeats the CSV: all 1,507 office totals of 2026 Q3 are printed in it. It differs in form: commas kept (`RENT, COMMUNICATION, UTILITIES`), entry dates without the year, leading zeros on voucher numbers, `DO` for a payee repeated from the line above, and no codes. Up to 2015 Q4 it is the only source of the lines, and the clean tables [read them from it](clean_tables.md#books-read-for-their-lines); after, they take each line's [appropriation and page](clean_tables.md#appropriation-and-page-from-2016) from it.

## What only the book has

All are [read into clean tables](clean_tables.md#books-read-for-their-other-tables).

| Table | Books | Since | Clean table |
|---|---|---|---|
| Statement of Accountability | All 69 | 2009 Q3 | `accountability` |
| Summary of Transactions by Appropriations | All 69 | 2009 Q3 | `appropriations` |
| General fund receipts, and Members' gifts of salary | All 69 | 2009 Q3 | `general_fund_receipts` |
| Members' allowances with state and district | All 69 | 2009 Q3 | `allowances` |
| Mass mailings and communications in one table | 7 | 2009 Q3 to 2011 Q1 | `mass_communications`, `both` |
| Mass mailings (by post) | 62 | 2011 Q2 | `mass_communications`, `mailings` |
| Mass communications (all else) | 62 | 2011 Q2 | `mass_communications`, `communications` |
| Listing of Excluded Information | 54 | 2013 Q2; no such heading before | `excluded_payees` |
| Index of officers and employees | All 69 | 2009 Q3 | `employee_index` |
| [Appropriation](codes_and_categories.md#appropriation-appropriation) an office's lines are paid from, as a heading | All 69 | 2009 Q3 | `transactions.appropriation` |

## Statement of Accountability

One page: what was there at the start of the quarter, what came in, what was spent, what is left. 2026 Q3, $:

| Line | Amount |
|---|---:|
| Disbursements for salaries and expenses and canceled checks | 483,868,499.87 |
| Lapsed appropriations transferred to the general fund of the Treasury | 7,194,610.60 |
| Deposited in the general fund | 14,702.92 |

The next two pages split this by appropriation and fiscal year, with the balance before and after, transfers in, and "net disbursements". Their total, 491,077,813.39, is the three lines above together. So **net disbursements include money that lapsed** since 2013 Q4, before that the transfers do: appropriations two years past their year end at exactly zero, mostly in the July to September book. In 2026 Q3 that is the 2024 line of the Members' allowances ($6,966,903.35), the Attending Physician and Joint Taxation. Do not read those as spending.

### Why the lines add up to more

The lines add up to more than "disbursements" in every one of the 69 quarters, by $1.4 million to $12.2 million: $157.1 million to 2015 Q4 and $316.3 million since, 1.9% of spending in both ([each quarter](coverage_and_comparability.md#every-quarter)).

Each line stands under an appropriation in the book, so the gap can be split. The names of the two sides are matched by hand; "net" is "net disbursements" of the summary, which also counts what lapsed or went to the Architect of the Capitol, so those are added back:

| Part | 2026 Q3: lines, $ | Net, $ | Difference, $ | Difference, 2016 Q1 to 2026 Q3, $ million |
|---|---:|---:|---:|---:|
| Telecommunications fund | 3,117,267.03 | 432,317.81 | 2,684,949.22 | 126.90 |
| Equipment fund | 1,056,536.42 | -237,033.49 | 1,293,569.91 | 47.90 |
| Stationery fund | 1,276,169.75 | 24,262.59 | 1,251,907.16 | 42.77 |
| Child care fund | 1,057,104.20 | -37,623.89 | 1,094,728.09 | 25.96 |
| House Services fund | 247,032.87 | -216,535.58 | 463,568.45 | 6.97 |
| House Recording fund | 69,120.00 | -85,910.05 | 155,030.05 | 3.21 |
| **The six revolving funds** | **6,823,230.27** | **-120,522.61** | **6,943,752.88** | **253.71** |
| Members' allowances | 203,147,872.06 | 207,012,674.96 | -3,864,802.90 | -88.92 |
| Leadership, and interns of Members and leadership | 12,641,564.13 | 12,680,435.48 | -38,871.35 | -3.45 |
| Committees, Joint Taxation, Attending Physician, hearing rooms | 58,478,625.16 | 58,521,899.78 | -43,274.62 | -7.40 |
| Allowances and expenses, benefits among them | 110,876,732.53 | 114,140,320.58 | -3,263,588.05 | -31.51 |
| Officers' salaries, House Technical Support, modernization | 102,008,870.87 | 98,818,367.80 | 3,190,503.07 | 27.03 |
| Suspense account | | 9,934.48 | -9,934.48 | 0.00 |
| Lapsed, in the net figures above | | -7,194,610.60 | 7,194,610.60 | 143.57 |
| Transferred to the Architect, in the net figures above | | | | 23.30 |
| **All** | **493,976,895.02** | **483,868,499.87** | **10,108,395.15** | **316.33** |

- **Four fifths of it is revolving funds.** Such a fund buys telephones or paper, and offices pay it for them. The lines show both the purchase and the office's charge. The statement shows the fund net of what it took in, which goes straight back into it, by [definition](https://www.house.gov/the-house-explained/open-government/statement-of-disbursements/glossary-of-terms).
- **So the lines count some spending twice:** once when the fund buys and once when the office is charged. To count money that left the House, leave the funds out with the filter below, or use the statement.
- **Bills entered on the last days of a quarter are counted when they are paid, in the next.** In 2026 Q3 the lines of the Joint Committee on Taxation exceed its statement by $25,314.60: to the cent its four `AP` lines of September 29. Such a difference is reversed later: the committee's differences of 2009 Q4 to 2026 Q2 add up to $0.00, taking off what lapsed. Where nobody waits for payment there is none: Members' interns, all pay, are $4,863,173.12 in both. No House page says so; it follows from the figures.
- **Members, leadership and committees come out even** over the years, once what lapsed is taken off.
- **Not explained: $62.6 million since 2016,** in the two large groups of officers and House-wide money. Both take in money from others, and the statement moves some between names: House Technical Support has $50 million of net disbursements from 2016 to 2020 and not one line. Whether the lines there also count charges twice is unverified.

```sql
select quarter, sum(amount_usd) as amount_usd
from duckdata.data.house.disbursements.transactions
where appropriation is null
   or not regexp_matches(appropriation, 'REVOL|^NET EXP|^CHILD CARE|^HOUSE CHILD CARE|^HOUSE RECORDING')
group by quarter
order by quarter;
```

## Members' allowances

Name, state, district (`00` at large) and the year's amount, on the pages before the index: 3242 to 3255 of the 2026 Q3 book, 927 to 940 of its volume 3. It is the one table with a Member's **correct district in every quarter**, which the [office codes](offices_and_members.md#the-district-in-a-code-can-be-out-of-date) lack before 2025 Q3; `allowances.organization` ties it to the office. Vacant seats are listed as `20th District of Florida`. Amounts by year: [member_allowances.md](member_allowances.md#amounts-by-year).

## Mass mailings and mass communications

A mass mailing is unsolicited mail of the same content to 500 people or more over the legislative year; a mass communication the same by other means: telephone, text, e-mail, internet. Mail is tabled under [P.L. 104-197, section 311](https://uscode.house.gov/us/usc/t2/s506/), the rest under CHA's resolution 110-10; the books cite both. One row per Member: pieces, pieces per address of the district, cost, cost per address.

Sums over the current rows of `mass_communications`, amendments applied. Until 2011 Q1 one table has both: 628.7 million pieces for $82.5 million.

| Year | Mail pieces, million | Mail cost, $ million | Other messages, million | Other cost, $ million |
|---|---:|---:|---:|---:|
| 2011, from Q2 | 78.0 | 28.08 | 889 | 7.43 |
| 2012 | 62.0 | 23.16 | 1,128 | 7.45 |
| 2013 | 40.0 | 15.35 | 807 | 5.74 |
| 2014 | 40.1 | 15.80 | 632 | 5.11 |
| 2015 | 42.1 | 16.67 | 569 | 5.67 |
| 2016 | 42.3 | 15.88 | 770 | 4.82 |
| 2017 | 45.5 | 16.20 | 604 | 6.31 |
| 2018 | 56.8 | 19.84 | 1,013 | 5.07 |
| 2019 | 45.5 | 16.37 | 961 | 6.15 |
| 2020 | 63.7 | 20.82 | 2,391 | 11.18 |
| 2021 | 60.2 | 21.93 | 2,438 | 10.92 |
| 2022 | 79.1 | 35.57 | 5,031 | 19.14 |
| 2023 | 72.0 | 35.19 | 5,500 | 22.68 |
| 2024 | 66.2 | 32.02 | 5,572 | 29.23 |
| 2025 | 39.2 | 20.87 | 2,424 | 26.89 |
| 2026, to Q3 | 33.9 | 18.58 | 3,277 | 30.65 |

The quarter with the most mail is the last of each odd year. Mass mail is barred for a time before an election ([39 U.S.C. 3210](https://uscode.house.gov/us/usc/t39/s3210/)).

Costs here include printing and production, so they overlap `FRANKED MAIL` and `PRINTING AND REPRODUCTION` in the lines and must not be added to them. Names are spelt by hand: `Honroable`, `Bean, Andy` for Aaron Bean. The material itself is on [masscommsdisclosure.house.gov](https://masscommsdisclosure.house.gov/).

## Amended tables

Most books reprint mail or message tables of earlier quarters for the Members whose numbers changed, headed "Amended". They hold only those Members, the right figure for them, and are the only revision the House marks. A full series takes the first table of a quarter and replaces Members found in any later amended one: `mass_communications` with `is_current`.

## Errors in the books

| Book | Error | Use instead |
|---|---|---|
| 2016 Q4 | The mass **mailing** table, headed October 1, 2016 to January 2, 2017, is that of 2016 Q3 again: all 424 rows read are identical, 16,392,733 pieces | The 2017 Q3 book, which prints the whole table as "Amended": 4,609,823 pieces, $1,935,452.80 |
| 2017 Q4 | The Statement of Accountability and transactions are those of 2017 Q3 | [Volume 1](../../../sourcing/house/SOD_statement_of_disbursements.md#difficulties), landed as `2017Q4/volume_1`, pages 6 to 8 |
| 2010 Q4 | Statement of Accountability later corrected | The 2011 Q1 book, which has both quarters |
| 2013 Q2 | The lines of 2013 HON. SANFORD D. BISHOP, JR. for supplies add up to $8,734.04, $351.00 more than the total under them; his program and office totals are as much too low | The lines or the totals: which is right is not stated |
| 2014 Q2 | The summary of FISCAL YEAR 2014 OEM has -$28,100.25 for equipment, the lines $10,633.75 | Which is right is not stated |
| 2014 Q3, 2015 Q2, 2015 Q3 | Government contributions have, 200 pages after the first, a second summary of totals without a line: $200,000.00 of the year to date; $719,855.00; -$719,855.00 | The lines, which agree with the first; the amounts are in `totals` |
| 2011 Q2 | In the summary, Hearing Room Activity ends $2,000.00 too high and the 2010 line of Allowances and Expenses as much too low | The column totals are right |
| 2014 Q3 | In the summary, six lines do not add up across, by $20.00 to $1,497.00, which cancel out | The column totals are right |
| 2015 Q3, 2016 Q2 | Total funds available is not the sum of the lines above it: 849,513,125.60, not 578,225,470.43; 1,180,017,397.55, not 884,351,923.08 | The balances, which agree with the summary |
| 2025 Q4 | The 2024 line of the Members' allowances begins $10.01 too high or ends as much too low, and the total before is $10.01 less than its column | Which is right is not stated |
| 2009 Q3, 2019 Q3, 2019 Q4, 2020 Q2, 2020 Q3, 2021 Q1 | An appropriation heading is left out, so offices stand under the one before: CAO offices under House Leadership in 2009, 32,015 lines of Members' allowances under Intern Allowances in 2019 and 2020, 4,778 lines of committees under the Members' allowances in 2021 | `transactions.appropriation`, [mended](clean_tables.md#repairs) and marked in `repair` |
| 2011 Q2 to 2011 Q4, 2013 Q1, 2014 | The allowance table lacks seats: one in 2011, three in 2013 Q1, two to four in 2014, two of them printed under another district (Bill Shuster `PA 01`, Trey Gowdy `SC 06`) | The table of a quarter without the gap |
| 2017 Q2 | The allowance table has three caucuses, `AA CM`, with $1,342,633.00 | `state <> 'AA'` leaves them out |
| 2011 Q2 to 2023 Q4 | 47 rows of mail or messages, in 14 books, have an average per address that does not fit the other, as Gary Peters in 2011 | `table_parses.failed_checks` has each |

## The 69 books

Dates are those printed inside. Eleven letters are dated before the quarter they report had ended, and four books were referred to committee on paper before their letter.

| Quarter | House Document | Letter of submittal | Referred | Pages |
|---|---|---|---|---:|
| 2009Q3 | 111-68 | 2009-10-06 | 2009-10-20 | 3,404 |
| 2009Q4 | 111-86 | 2010-01-08 | 2010-01-13 | 3,175 |
| 2010Q1 | 111-102 | 2010-04-08 | 2010-04-13 | 3,696 |
| 2010Q2 | 111-135 | 2010-07-08 | 2010-07-27 | 3,464 |
| 2010Q3 | 111-151 | 2010-10-06 | 2010-11-15 | 3,395 |
| 2010Q4 | 112-6 | 2011-01-07 | 2011-01-11 | 2,723 |
| 2011Q1 | 112-15 | 2011-05-13 | 2011-05-23 | 3,293 |
| 2011Q2 | 112-42 | 2011-07-01 | 2011-07-05 | 3,061 |
| 2011Q3 | 112-63 | 2011-10-05 | 2011-10-05 | 2,856 |
| 2011Q4 | 112-80 | 2012-01-05 | 2012-01-17 | 2,801 |
| 2012Q1 | 112-106 | 2012-05-07 | 2012-05-08 | 3,295 |
| 2012Q2 | 112-122 | 2012-07-03 | 2012-07-09 | 2,838 |
| 2012Q3 | 112-144 | 2012-09-25 | 2012-09-25 | 2,583 |
| 2012Q4 | 112-160 | 2012-12-26 | 2013-01-02 | 2,477 |
| 2013Q1 | 113-17 | 2013-03-25 | 2013-04-09 | 3,041 |
| 2013Q2 | 113-41 | 2013-06-24 | 2013-06-26 | 2,665 |
| 2013Q3 | 113-65 | 2013-09-25 | 2013-09-26 | 2,643 |
| 2013Q4 | 113-77 | 2013-12-19 | 2013-12-19 | 2,434 |
| 2014Q1 | 113-104 | 2014-03-29 | 2014-04-29 | 2,910 |
| 2014Q2 | 113-141 | 2014-07-29 | 2014-07-29 | 2,626 |
| 2014Q3 | 113-156 | 2014-09-30 | 2014-11-12 | 2,503 |
| 2014Q4 | 114-8 | 2015-02-05 | 2015-02-09 | 2,488 |
| 2015Q1 | 114-29 | 2015-04-27 | 2015-04-27 | 2,923 |
| 2015Q2 | 114-52 | 2015-07-22 | 2015-07-23 | 2,658 |
| 2015Q3 | 114-61 | 2015-09-29 | 2015-09-30 | 2,524 |
| 2015Q4 | 114-82 | 2015-12-16 | 2015-12-16 | 2,592 |
| 2016Q1 | 114-120 | 2016-03-31 | 2016-04-11 | 2,928 |
| 2016Q2 | 114-149 | 2016-07-13 | 2016-07-14 | 2,801 |
| 2016Q3 | 114-182 | 2016-10-03 | 2016-11-14 | 2,537 |
| 2016Q4 | 114-191 | 2016-12-30 | 2016-12-30 | 2,480 |
| 2017Q1 | 115-31 | 2017-03-30 | 2017-04-12 | 2,929 |
| 2017Q2 | 115-52 | 2017-07-10 | 2017-07-12 | 2,731 |
| 2017Q3 | 115-70 | 2017-10-06 | 2017-10-16 | 2,675 |
| 2017Q4 | 115-89 | 2018-01-08 | 2018-01-11 | 2,575 |
| 2018Q1 | 115-112 | 2018-04-09 | 2018-04-09 | 3,101 |
| 2018Q2 | 115-138 | 2018-07-06 | 2018-07-06 | 2,710 |
| 2018Q3 | 115-161 | 2018-10-05 | 2018-10-09 | 2,590 |
| 2018Q4 | 116-6 | 2019-01-04 | 2019-01-08 | 2,562 |
| 2019Q1 | 116-26 | 2019-04-05 | 2019-04-04 | 3,053 |
| 2019Q2 | 116-47 | 2019-07-05 | 2019-07-09 | 3,140 |
| 2019Q3 | 116-72 | 2019-10-04 | 2019-10-08 | 3,105 |
| 2019Q4 | 116-93 | 2020-01-06 | 2020-01-08 | 3,136 |
| 2020Q1 | 116-116 | 2020-04-06 | 2020-04-07 | 3,471 |
| 2020Q2 | 116-136 | 2020-07-07 | 2020-07-07 | 2,427 |
| 2020Q3 | 116-158 | 2020-10-06 | 2020-10-06 | 2,485 |
| 2020Q4 | 117-5 | 2021-01-06 | 2021-01-04 | 2,416 |
| 2021Q1 | 117-33 | 2021-04-06 | 2021-04-30 | 2,898 |
| 2021Q2 | 117-48 | 2021-07-07 | 2021-07-09 | 2,732 |
| 2021Q3 | 117-65 | 2021-10-06 | 2021-10-12 | 2,819 |
| 2021Q4 | 117-84 | 2022-01-06 | 2022-01-18 | 2,888 |
| 2022Q1 | 117-107 | 2022-04-06 | 2022-04-07 | 3,261 |
| 2022Q2 | 117-130 | 2022-07-05 | 2022-07-07 | 3,163 |
| 2022Q3 | 117-146 | 2022-10-07 | 2022-10-11 | 3,339 |
| 2022Q4 | 118-5 | 2023-01-09 | 2023-01-04 | 3,021 |
| 2023Q1 | 118-27 | 2023-04-06 | 2023-04-13 | 3,610 |
| 2023Q2 | 118-50 | 2023-07-06 | 2023-07-06 | 3,416 |
| 2023Q3 | 118-69 | 2023-10-16 | 2023-10-25 | 3,464 |
| 2023Q4 | 118-98 | 2024-01-05 | 2024-01-11 | 3,240 |
| 2024Q1 | 118-128 | 2024-04-04 | 2024-04-05 | 3,884 |
| 2024Q2 | 118-149 | 2024-07-05 | 2024-07-05 | 3,470 |
| 2024Q3 | 118-170 | 2024-10-04 | 2024-10-04 | 3,357 |
| 2024Q4 | 119-5 | 2025-01-07 | 2025-01-06 | 3,361 |
| 2025Q1 | 119-36 | 2025-04-04 | 2025-04-07 | 3,635 |
| 2025Q2 | 119-65 | 2025-07-07 | 2025-07-10 | 3,533 |
| 2025Q3 | 119-100 | 2025-10-06 | 2025-10-06 | 3,441 |
| 2025Q4 | 119-125 | 2026-01-07 | 2026-01-07 | 2,723 |
| 2026Q1 | 119-148 | 2026-04-06 | 2026-04-13 | 3,810 |
| 2026Q2 | 119-170 | 2026-07-07 | 2026-07-14 | 3,464 |
| 2026Q3 | 119-198 | 2026-10-06 | 2026-10-15 | 3,320 |

Chief Administrative Officers who signed: Daniel P. Beard (to 2010 Q2), Daniel J. Strodel (to 2013 Q4), Ed Cassidy (2014 Q1 to 2015 Q4), Will Plaster (2016 Q1 and Q2), Philip G. Kiko (2016 Q3 to 2020 Q3), Catherine L. Szpindor (2020 Q4 to 2025 Q3), Anne M. Dressendorfer Binsted, acting (since 2025 Q4).

## Reading a book

Books come in parts of 4 MiB: put them together in order.

```python
import subprocess
from pathlib import Path

import duckdb

with duckdb.connect() as con:
    con.execute("attach 'ducklake:https://lake.mallard.fish/catalog.duckdb' as duckdata (read_only)")
    parts = con.execute(
        """
        select content from duckdata.raw.house.disbursements.documents
        where document_id = '2026Q3/volume_3'
          and dd_sourced_at = (select max(dd_sourced_at) from duckdata.raw.house.disbursements.documents
                               where document_id = '2026Q3/volume_3')
        order by part_no
        """
    ).fetchall()
Path("volume_3.pdf").write_bytes(b"".join(content for (content,) in parts))
subprocess.run(["pdftotext", "-layout", "volume_3.pdf"], check=True)
```
