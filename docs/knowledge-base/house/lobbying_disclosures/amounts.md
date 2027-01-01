# Amounts and counting

What the dollar figures state, what a blank one means, and how to add them up without counting twice. Counts are of the crawl of 2026-12-31.

## What the figure is

| Column | Filed by | States |
|---|---|---|
| `reports.income` | Firms, `self_select` `N`, or blank to early 2015 | All the client owes or pays the firm for lobbying in the quarter, fees and expenses |
| `reports.expenses` | Organisations, `self_select` `Y` | All they spent on their own lobbying: staff, overheads, outside firms, the lobbying share of dues to associations |
| `contributions[].amount` | LD-203 filers | One gift, to the cent, as typed |

No report has both `income` and `expenses`. Both are good-faith estimates ([2 USC 1604(c)](https://uscode.house.gov/us/usc/t2/s1604/)), so **a figure is per client and quarter, never per issue, bill or lobbyist**. Sharing it out over issue areas is the analyst's assumption.

## Rounding

Above $5,000 the estimate is rounded to the nearest $10,000. Before 2008 it was to the nearest $20,000, above $10,000.

- **Not all round.** 88% of incomes and 74% of expenses are whole ten thousands. The law asks for rounding, the form takes any figure.
- **The least is $5,000,** and there is no zero.
- **A change of $10,000** can be a dollar. Small clients move between $5,000, $10,000 and $20,000 by rounding alone.

## A blank amount

A blank is not a zero. The printed form has a box "less than $5,000", which the XML leaves out.

| Filer | `no_lobbying` | Blank amounts | Means |
|---|---|---:|---|
| Firm | `Y` | 124,100 | No activity. A retainer may still have been paid: some give an amount beside `Y` |
| Firm | not `Y` | 115,365 | Activity, for under $5,000 |
| Organisation | `Y` | 9,996 | No activity |
| Organisation | not `Y` | 15,950 | Activity, for under $5,000 |

14% of firms' reports with activity have no amount. For a lower bound count them as 0, for an upper one as $5,000; never drop them from a count of clients.

## Amendments replace

An amendment (`report_type` ending in `A`, or `@` for an amended termination) is a whole new report, and the one it amends stays. Of 48,859 amendments, 46,223 have the report they amend in the same ZIP, under the same `house_id`.

- **Take the last by `house_id` and `filename`,** by `dd_effective_date` and then the time in `signed_date`. In 7,126 cases there are two or more without the amendment box ticked, such as a report and a termination; the last is taken there too, by our reading.
- **It can be worth a lot.** One organisation's second quarter of 2022 was filed as $130,090,000 and amended to $640,000 the next day.
- **A termination** (`T`) is that quarter's report, not an extra one.

```sql
-- dollars reported for a quarter: each client's last report
with archives as (
    from duckdata.raw.house.lobbying_disclosures.archives
    qualify dd_sourced_at = max(dd_sourced_at) over (partition by filename)
),
last_reports as (
    select r.*
    from duckdata.raw.house.lobbying_disclosures.reports r
    join archives using (filename, dd_sourced_at)
    where filename = 'LD/2026_3rdQuarter_XML.zip'
    qualify row_number() over (
        partition by house_id
        order by strptime(signed_date, '%-m/%-d/%Y %-I:%M:%S %p') desc, member_name desc
    ) = 1
)
select
    self_select = 'Y' as in_house,
    count(*) as clients,
    sum(try_cast(nullif(income, '') as decimal(18, 2))) as income,
    sum(try_cast(nullif(expenses, '') as decimal(18, 2))) as expenses
from last_reports
group by all;
```

By year, in millions of dollars:

| For year | All filings, both columns | Last reports: income | Last reports: expenses |
|---|---:|---:|---:|
| 2013 | 4,330 | 1,394 | 2,417 |
| 2014 | 4,247 | 1,389 | 2,437 |
| 2015 | 4,309 | 1,413 | 2,401 |
| 2016 | 4,129 | 1,388 | 2,348 |
| 2017 | 5,389 | 1,522 | 2,485 |
| 2018 | 4,460 | 1,572 | 2,536 |
| 2019 | 4,557 | 1,623 | 2,554 |
| 2020 | 4,572 | 1,735 | 2,467 |
| 2021 | 4,845 | 1,935 | 2,570 |
| 2022 | 5,394 | 2,093 | 2,815 |
| 2023 | 5,455 | 2,168 | 2,930 |
| 2024 | 5,632 | 2,257 | 3,043 |
| 2025 (no Q2) | 4,999 | 2,154 | 2,507 |
| 2026 (to Q3) | 5,304 | 2,415 | 2,629 |

## What must not be added

- **Income and expenses.** An organisation's expenses include what it paid outside firms, who report the same money as income. `income + expenses` counts it twice. For one client, take its own expenses if it files for itself, else the incomes of its firms. For the whole of lobbying, neither sum is right: expenses lack the clients without staff lobbyists, incomes the staff.
- **Subcontracts.** Firm A pays firm B to work for P. Both report, B with the client "A on behalf of P". P's money is in both.
- **Dues.** An association's lobbying is in its expenses and, as the lobbying share of dues, may be in its members'.
- **Methods.** Expenses by [method B or C](codes.md#expense-methods) follow the tax code and take in state and grass-roots lobbying; by A they do not. 21% of organisations' reports use B or C, 22% of those with an amount, and some of the largest spenders are among them. An organisation must keep to one method in a calendar year, so a jump in January can be a change of method.

## Impossible amounts

Amounts are as typed, and some are absurd. Look at the top of any ranking before using it.

- **Amended later:** expenses of $999,999,999 for the second quarter of 2017, income of $140,000,000 for the first of 2013 and $63,000,000 for the third of 2015. Taking the last report removes them.
- **Brought in by an amendment:** the Association of Fish and Wildlife Agencies reported $115,000 for the fourth quarter of 2014 and amended it in 2016 to $11,500,000. That is its last report, between quarters of $115,000 and $70,000, and adds $11.4 million to the expenses of 2014 above.
- **Never amended:** $3,500,000 of income from the Industrial Energy Consumers of America for the second quarter of 2023, between quarters of $130,000 and $370,000. And one association reports $20,000,000 of income a quarter since 2025 from a client that calls itself a state. It alone is 2.5% of the income for 2026.
- **How many:** 270 last reports are ten times or more the middle amount of the same `house_id`, of those with four amounts at least. 35 of them are for $1 million or more, $117 million together. Some are real campaigns, so look at each:

```sql
with amounts as (
    select
        registrant_name,
        client_name,
        report_year,
        report_period,
        coalesce(income_usd, expenses_usd) as usd,
        median(usd) over (partition by house_id) as usual_usd,
        count(usd) over (partition by house_id) as reports
    from duckdata.data.house.lobbying_disclosures.reports
    where is_latest
)
from amounts
where usd >= 10 * usual_usd and reports >= 4 and usd >= 1e6
order by usd / usual_usd desc;
```

- **Large and plausible:** the biggest organisations spend $20 to $35 million in a quarter.

## Contributions repeat

- **One gift in several reports.** A PAC's gift is due from its organisation and from each lobbyist who sits on its board; board members of a corporate or association PAC [may refer to the organisation's report instead](law_and_forms.md#ld-203-contribution-report). 155,780 gifts not from `Self` stand in more than one report of the same half-year, 411,663 rows in all, with the same contributor, payee, amount and day.
- **Amendments repeat the whole list.** 26,869 reports are amendments; take the last by registrant, lobbyist and period.
- **It is not campaign finance data.** Only gifts of registrants, lobbyists and their PACs from $200 are here. The FEC has them all, with committee numbers.
- **Negative amounts** (15,098) are refunds and voided cheques (inference).
- **Blank items.** Reports of up to the end of 2018 have a blank item first in `contributions`, 373,879 in all. Filter on `type`.

Reports, and the contributions on them without the blank items:

| Half-year | Reports | Contributions |
|---|---:|---:|
| 2008 first | 20,216 | 112,941 |
| 2008 second | 19,294 | 91,176 |
| 2009 first | 19,521 | 87,339 |
| 2009 second | 19,044 | 80,354 |
| 2010 first | 18,826 | 96,093 |
| 2010 second | 19,015 | 96,127 |
| 2011 first | 18,588 | 83,322 |
| 2011 second | 18,225 | 78,664 |
| 2012 first | 17,995 | 95,992 |
| 2012 second | 17,533 | 87,299 |
| 2013 first | 18,161 | 89,761 |
| 2013 second | 17,189 | 75,772 |
| 2014 first | 17,078 | 99,998 |
| 2014 second | 16,591 | 85,285 |
| 2015 first | 16,765 | 84,774 |
| 2015 second | 16,520 | 79,164 |
| 2016 first | 16,904 | 101,138 |
| 2016 second | 16,223 | 81,111 |
| 2017 first | 17,462 | 88,070 |
| 2017 second | 16,884 | 77,110 |
| 2018 first | 17,165 | 97,486 |
| 2018 second | 16,925 | 83,956 |
| 2019 first | 17,257 | 85,790 |
| 2019 second | 17,140 | 78,166 |
| 2020 first | 17,161 | 69,338 |
| 2020 second | 16,857 | 94,220 |
| 2021 first | 17,361 | 55,963 |
| 2021 second | 17,472 | 68,091 |
| 2022 first | 18,152 | 87,015 |
| 2022 second | 18,181 | 77,025 |
| 2023 first | 18,533 | 75,767 |
| 2023 second | 18,530 | 72,592 |
| 2024 first | 18,800 | 93,135 |
| 2024 second | 18,454 | 76,051 |
| 2025 first | 19,365 | 80,548 |
| 2025 second | 19,372 | 68,314 |
| 2026 first | 19,230 | 90,524 |
| 2026 second | 665 | 553 |
