# The Members' Representational Allowance

One budget a year for each Member's staff, travel, offices and mail, the MRA ([2 U.S.C. 5341](https://uscode.house.gov/us/usc/t2/s5341/)). The lines show what was spent of it (`program` `OFFICIAL EXPENSES OF MEMBERS`); the amount itself is in no CSV, **only in the PDF**, in the last part of each [book](printed_book.md#members-allowances), and from there in the clean table [`allowances`](clean_tables.md#books-read-for-their-other-tables). Figures here are read from the books and lines landed 2026-12-31.

## Amounts by year

From the table in the year's first-quarter book (2009: third). Totals are the sum of its rows, vacant seats included. The [allowances before 1995](../disbursement_scans/member_allowances.md) were several, each with its own rule.

| Year | Lowest $ | Median $ | Highest $ | Total, $ million | Change |
|---|---:|---:|---:|---:|---|
| 2009 | | 1,475,685 | 1,965,836 | 656 | |
| 2010 | 1,419,973 | 1,514,335 | 2,032,377 | 672 | |
| 2011 | 1,348,974 | 1,438,618 | 1,930,758 | 638 | 5% below 2010 ([H.Res. 22](https://www.congress.gov/bill/112th-congress/house-resolution/22)) |
| 2012 | 1,262,640 | 1,346,374 | 1,807,189 | 599 | 88.92% of 2010: a further 6.4% cut |
| 2013 | 1,153,545 | 1,240,212 | 1,771,339 | 545 | Recalculated for new districts; 8.2% less on average |
| 2014 | 1,165,080 | 1,252,531 | 1,789,052 | 552 | +1% |
| 2015 | 1,165,080 | 1,252,531 | 1,789,052 | 554 | Unchanged |
| 2016 | 1,176,731 | 1,265,056 | 1,806,943 | 560 | +1% |
| 2017 | | 1,311,750 | 1,856,943 | 582 | +3.9% of the average; +$25,000 more in mid-year (highest then 1,881,943) |
| 2018 | 1,276,731 | 1,365,056 | 1,906,943 | 604 | +$25,000 |
| 2019 | 1,289,498 | 1,378,707 | 1,926,012 | 610 | +1% |
| 2020 | 1,351,748 | 1,440,957 | 1,988,262 | 638 | +$62,250 |
| 2021 | | 1,505,737 | 2,053,262 | 666 | +$65,000 |
| 2022 | 1,714,265 | 1,822,208 | 2,484,447 | 806 | +21% |
| 2023 | | 1,920,650 | 2,484,447 | 850 | New formula; no Member below 2022 |
| 2024 | | 1,920,650 | 2,484,447 | 850 | Unchanged by district |
| 2025 | | 1,920,850 | 2,484,447 | 850 | Unchanged by district |
| 2026 | 1,771,403 | 1,920,650 | 2,484,447 | 850 | Unchanged by district |

The lowest is left out where a seat held for part of the year pulls it down. The highest is always the Resident Commissioner of Puerto Rico. Reasons are the book's own text above the table, or [CRS R40962](https://www.everycrsreport.com/reports/R40962.html).

## The formula

| Part | To 2022 (as of 2016) | From 2023 ([resolution 118-13](https://cha.house.gov/sites/evo-subsites/republicans-cha.house.gov/files/migrated/documents/19845848F5D56CD5A257170E447AD3A307AFF4F87F774C1300F1647D9060A40D.cmte-res-118-13-adopting-the-mra-formula.pdf)) |
|---|---|---|
| Staff | $944,671 for everyone ($994,671 from 2020) | $1,434,751 for everyone |
| Office | $256,574 ($268,824 from 2020) | $134,412 for everyone |
| Travel | 64 times a rate per mile ($0.96 under 500 miles, falling with distance) times the miles to the farthest point of the district, plus 10% | $20,000, plus 90 one-way trips at government fares, plus 75 days of lodging and meals at the district's federal per diem |
| District rent | 2,500 square feet at the federal rental rate | The same |
| Mail | 45% of three first-class letters to every address | 25% of the same |

Since 2012 the formula has mostly been a description: amounts were the year before's, raised or cut. The parts are not limits, and a Member may spend all of it on staff. At most 18 permanent and 4 other employees ([2 U.S.C. 5321](https://uscode.house.gov/us/usc/t2/s5321/)).

## Comparing spending with the allowance

- **Same year on both sides.** Add up lines by budget year (`LY2025`), not by calendar quarter.
- **Wait.** Bills come late. Of the spending charged to 2024, 5% was posted after the year's end and 0.6% after March 2025:

| Budget year 2024, posted in | $ million |
|---|---:|
| 2024 Q1 to Q4 | 761.84 |
| 2025 Q1 | 37.08 |
| 2025 Q2 to Q4 | 4.48 |
| 2026 Q1 to Q3 | 0.35 |

- **How much is used:** budget year 2025 stands at $819.8 million of $850 million, 96%; 2024 at $803.8 million, 95%. That leaves out the money given to [caucuses](offices_and_members.md#caucuses).
- **Members who served part of a year** have part of an allowance. Each book reprices the seat: the vacant one, the one who left and the successor.
- **Only the allowance:** the intern money of a Member is under the same office, $16.8 million for 2025, so an office's total is not what it spent of its allowance. Of 439 offices, 153 seem to overspend that way and none does.
- **Amended later:** the 2017 Q3 book raises every allowance by $25,000, and the 2017 Q4 book prints that table again, mended. The 2017 Q3 book also reprints four allowances of 2016, of seats whose Member had left: the vacant 8th of Ohio, Chaka Fattah, Mark Takai and Ed Whitfield. The amounts are those printed in 2016. In `allowances`, `is_current` marks the last printing for a quarter.
- **There is no pool:** what one Member does not spend goes to nobody else, and no carry-over ([FAQ](https://www.house.gov/the-house-explained/open-government/statement-of-disbursements/frequently-asked-questions)). What is left stays in the appropriation until that lapses.

Spending of budget year 2025 by category: staff 74.0%, rent, communication and utilities 8.7%, travel 4.4%, printing 4.2%, other services 3.8%, supplies 2.3%, franked mail 1.7%, equipment 0.8%.

## What the allowance does not pay

| Paid elsewhere | Where |
|---|---|
| The Member's salary | Not in this data |
| Staff benefits, student loans | [`GOVERNMENT CONTRIBUTIONS`](payees_and_pay.md#benefits) |
| Most interns | [Below](#interns) |
| Home security of Members | Sergeant at Arms, `RESIDENTIAL SECURITY PROGRAM`, from 2022 Q3: $20.9 million since 2022 Q4 |
| Washington office space, furniture and carpet | House officers and the Architect of the Capitol |

So spending on "security" in a Member's lines misses most of it.

## Interns

Paid from a separate allowance since 2019 (P.L. 115-244), `program` `INTERN ALLOWANCES`, from 2019 Q2. Before, paid interns came out of the allowance.

| Year | $ million | Names | Year | $ million | Names |
|---|---:|---:|---|---:|---:|
| 2019 | 5.8 | 2,698 | 2023 | 16.3 | 5,250 |
| 2020 | 6.0 | 2,670 | 2024 | 18.5 | 5,776 |
| 2021 | 7.9 | 3,638 | 2025 | 19.1 | 6,125 |
| 2022 | 11.9 | 4,559 | 2026, to Q3 | 15.8 | 5,959 |

Leadership since 2020 and committees since 2022 have intern money of their own ([resolution 119-20](https://cha.house.gov/sites/evo-subsites/republicans-cha.house.gov/files/migrated/documents/2C4835DDE43B258377531E385931605C6107C9F1FD7F3CEFEE0ED7C48EA423C8.cmte-res-119-20-committee-house-paid-internship-program-allocation-2026.pdf): $2.6 million for committees in 2026). In the clean tables `appropriation` tells which: `INTERN ALLOWANCES` is the Members' intern money, `LEADERSHIP`, `SPECIAL & SELECT COMMITTEES` and `APPROPRIATIONS COMMITTEE` pay their own, and some 900 lines, $0.1 million, are paid from an allowance (`MEMBERS REPRESENTATIONAL ALLOW`), mostly for the first days of a year. So do titles: `PAID INTERN - HOUSE PROGRAM`, `DISTRICT OFFICE PAID INTERN -`, `COMM. HOUSE PAID INTERN`, `SPEAKER PAID INTERN`. An office can also pay interns from its allowance, and volunteers are not in the data.

## Money the House gives to it

Appropriated for the allowances of all Members, by fiscal year, $ million ([CRS R40962](https://www.everycrsreport.com/reports/R40962.html)):

| 1996 | 2009 | 2010 | 2011 | 2012 | 2013 | 2014 to 2016 | 2017, 2018 |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 360.5 | 609.0 | 660.0 | 613.1 | 573.9 | 543.9 | 554.3 | 562.6 |

| 2019 | 2020 | 2021 | 2022 | 2023, 2024 | 2025, 2026 |
|---:|---:|---:|---:|---:|---:|
| 573.6 | 615.0 | 640.0 | 774.4 | 810.0 | 850.0 |

It can be less than the sum of the allowances, since not all of them are used up.

## Sample query

What each Member's office has spent of one budget year, over all quarters it was posted in:

```sql
with current_detail as (
    from duckdata.raw.house.disbursements.detail
    where (quarter, dd_sourced_at) in (
        select (quarter, max(dd_sourced_at)) from duckdata.raw.house.disbursements.detail group by quarter
    )
)
select trim(organization) as office,
       count(distinct quarter) as quarters,
       sum(trim(amount)::decimal(18, 2)) as usd
from current_detail
where quarter >= '2025Q1'
  and sort_sequence = 'DETAIL'
  and trim(program) = 'OFFICIAL EXPENSES OF MEMBERS'
  and starts_with(trim(organization), '2025 HON.')
  and coalesce(trim(unnamed), '') = ''
group by all
order by usd desc;
```
