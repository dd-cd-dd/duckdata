# Amounts and counting

What the dollar figures state, what a null one means, and how to add them up without counting twice. Counts are of the filings for 1999 and 2016, read from the lake on 2027-01-01, unless marked as the API's.

## What the figure is

| Column | Filed by | States |
|---|---|---|
| `filings.income` | Firms | All the client owes or pays the firm for lobbying in the period, fees and expenses |
| `filings.expenses` | Organisations | All they spent on their own lobbying: staff, overheads, outside firms, the lobbying share of dues to associations |
| `contribution_items[].amount` | LD-203 filers | One gift, to the cent, as typed |

Both are text (`"20000.00"`) and cast to `decimal(18, 2)` without a failure. No filing has both income and expenses. They are good-faith estimates ([2 USC 1604(c)](https://uscode.house.gov/us/usc/t2/s1604/)), so **a figure is per client and period, never per issue, bill or lobbyist**. Sharing it out over issues is the analyst's assumption.

**Tell firm from organisation by the column that is filled,** not by `client.client_self_select`. That flag is null on most firms' reports, and true on 167 reports for 2016 with income.

## Rounding

| For periods | Estimate rounded to | Below it, only the statement |
|---|---|---|
| To the end of 2007 | $20,000, if above $10,000 | "less than $10,000" |
| From 2008 | $10,000, if above $5,000 | "less than $5,000" |

Sources: [Public Law 104-65](https://www.govinfo.gov/content/pkg/PLAW-104publ65/html/PLAW-104publ65.htm), section 5(c), and [2 USC 1604(c)](https://uscode.house.gov/us/usc/t2/s1604/).

- **Not all round.** 95% of incomes for 1999 and 87% for 2016 are whole ten thousands, and 89% and 72% of expenses.
- **Small clients move by rounding.** A step of $10,000 can be one dollar, and was $20,000 before 2008.
- **The least for 2016 is $5,000,** and there is no zero. For 1999 there are 222 incomes and 22 expenses of zero.

| | Filled | Tenth | Middle | Nine tenths | Largest |
|---|---:|---:|---:|---:|---:|
| Income, 1999, half-year | 13,574 | 20,000 | 40,000 | 120,000 | 6,572,000 |
| Income, 2016, quarter | 42,784 | 10,000 | 30,000 | 60,000 | 912,216 |
| Expenses, 1999, half-year | 2,536 | 20,000 | 120,000 | 860,000 | 9,780,000 |
| Expenses, 2016, quarter | 8,729 | 20,000 | 104,000 | 690,000 | 26,000,000, [a slip](#impossible-amounts) |

## A null amount

A null is not a zero. The printed form has a box "less than $5,000", which the API leaves out, as the House does.

| | Reports for 2016 | Without an amount | Means |
|---|---:|---:|---|
| With activity | 58,791 | 8,697 | Under $5,000 |
| No activity (`filing_type` of three characters) | 10,343 | 8,924 | Nothing stated. The other 1,419 give an amount: a retainer may still be paid |

For a lower bound count the first as 0, for an upper one as $5,000. Never drop them from a count of clients.

### Amounts that are only in the document

For old filings a null can also mean that **nobody copied the amount from the page**, and the record does not tell which. The [document](../../../sourcing/senate/LDA_lobbying_disclosure.md#not-collected) does, a PDF of page images. On 2027-01-01 we read 84 of those without an amount:

| Reports for | Read | How chosen | "Less than $10,000" | An amount | Neither |
|---|---:|---|---:|---:|---:|
| 1999 | 50 | At random from 6,687 | 49 | **0** | 1 |
| 2000 to 2007 | 28 | All we had met, in clusters of one filer or day | 13 | **8**, of $20,000 to $100,000 | 7 |
| 2008 by the record, posted in 2007 | 6 | All we had met | 6 | **0** | 0 |

- **For 1999 a null is "less than $10,000",** as good as always: with none in 50, at most some 6% can have an amount.
- **For 2003 to 2007 some amounts are missing from the record.** The eight are reports of 2003, 2005, 2006 and 2007. How many there are in all is unverified: 28 reports, four of them one firm's on one day, do not give a share.
- **The type of an old record is not sure either.** Two of the 50 for 1999 have "No Lobbying Activity" ticked too, yet are typed as with activity; and among those for 2000 to 2007 are two letters and a blank registration form, filed as reports.

How many there can be at most, by the API's counts of 2026-12-31: of 1,603,119 activity reports with activity 223,436 have no amount. Some 30,500 of those were posted before April 2008, when paper was still about: 27,044 to the end of 2007 and 3,537 in the three months after. There are some more, as PDFs were still posted in 2009. For the years in the lake, this counts them by kind of document:

```sql
select
    filing_year,
    filing_document_content_type,
    count(*) as reports_with_activity,
    count(*) filter (income is null and expenses is null) as without_amount
from (
    from duckdata.raw.senate.lobbying_disclosures.filings
    where filing_year in (1999, 2016)
    qualify dd_sourced_at = max(dd_sourced_at) over (partition by filing_uuid)
)
where filing_type not in ('RR', 'RA') and length(filing_type) = 2
group by all
order by all;
```

**So totals for 2003 to 2007 are too low,** by an unknown amount, and those for 1999 hardly. Registrations never have one: the form does not ask.

## Amendments stand beside

An amendment (`filing_type` with `A` or `@` second) is a whole new report. The one it amends stays, and neither names the other. The 69,134 reports for 2016 are 65,990 of one registrant, client and quarter; 2,831 of those have two to six.

One company's first quarter of 2016, in full:

| `filing_type` | `dt_posted` | `expenses` |
|---|---|---:|
| `Q1` | 2016-04-20 12:05 | 2,630,000 |
| `1A` | 2016-04-20 13:54 | 2,570,000 |
| `1A` | 2016-07-20 08:29 | 26,000,000 |
| `1A` | 2016-07-20 08:31 | 2,600,000 |
| `1A` | 2016-10-28 14:53 | 2,610,000 |

The quarter cost $2.61 million. The sum of the rows is $36.4 million.

- **Take the last by registrant, client and period,** by `dt_posted`. That is our rule; the Senate states none.
- **A termination** (`T`) is that quarter's report, not an extra one. 425 quarters of 2016 have two reports without the amendment box, mostly `Q4` and `4T`, and the last is taken there too.
- **An amendment can stand alone:** 565 quarters of 2016 have one and no first report, often because the filer ticked the box by mistake (inference).
- **For 1999** reports have a day and no time, and 138 groups of two or more share registrant, client, period, type and day: 150 rows too many that no date can order.

```sql
-- dollars for a year, each client's last report of a quarter
with last_reports as (
    select filing_year, income::decimal(18, 2) as income, expenses::decimal(18, 2) as expenses
    from (
        from duckdata.raw.senate.lobbying_disclosures.filings
        where filing_year = 2016 and filing_type not in ('RR', 'RA')
        qualify dd_sourced_at = max(dd_sourced_at) over (partition by filing_uuid)
    )
    qualify row_number() over (
        partition by filing_year, filing_period, client ->> 'id'
        order by dt_posted::timestamptz desc, filing_uuid
    ) = 1
)
select filing_year, count(*) as reports, sum(income) as income, sum(expenses) as expenses
from last_reports
group by all;
```

| Million dollars | All reports: income | Last reports: income | All reports: expenses | Last reports: expenses |
|---|---:|---:|---:|---:|
| 1999 | 890.2 | 834.7 | 919.7 | 844.6 |
| 2016 | 1,460.6 | 1,385.9 | 2,644.9 | 2,344.8 |

Reports for 1999 have a day and no time, and which of several of one day is last is arbitrary. Another tie-break moves the sums for 1999 by about a million: the clean tables, which [take the amendment first](clean_tables.md#which-filing-counts), give 834.5 and 845.5.

The House's copy gives [1,388 and 2,348 for 2016](../../house/lobbying_disclosures/amounts.md#amendments-replace).

## What must not be added

- **Income and expenses.** An organisation's expenses include the fees of its outside firms, who report the same money as income ([guidance](https://lobbyingdisclosure.house.gov/ldaguidance.pdf), section 6). For one client, take its own expenses if it files for itself, else the incomes of its firms. For all of lobbying neither sum is right: expenses lack the clients without lobbyists of their own, incomes the staff.
- **Subcontracts.** Firm A pays firm B to work for P. Both report, and P's money is in both.
- **Dues.** An association's lobbying is in its expenses and, as the lobbying share of dues, in its members'.
- **Methods.** Expenses by [method B or C](codes.md#expense-methods) take in state and grass-roots lobbying. 23% of the reports for 2016 that state a method use one of them.
- **Contingent fees.** A fee that depends on the outcome is reported whole in the quarter it falls due, and as "less than $5,000" in those before, though the work was done in them ([guidance](https://lobbyingdisclosure.house.gov/ldaguidance.pdf), section 5). A single high quarter can be that.
- **Half-years and quarters.** An amount for a period to 2007 is for six months.

## Impossible amounts

Amounts are as typed. Look at the top of any ranking before using it.

- **Put right by an amendment:** the $26,000,000 [above](#amendments-stand-beside), and $7,000,000 for an association that amended it to $70,000 an hour later. Taking the last report removes them.
- **Never amended:** they stay. Compare an amount with the same client's other quarters: [the House's page has a query](../../house/lobbying_disclosures/amounts.md#impossible-amounts).
- **Contributions:** several `feca` items for 2016 are of $2.5 million to $5,012,500, where a PAC may give a candidate [$5,000 an election](https://www.fec.gov/help-candidates-and-committees/candidate-taking-receipts/contribution-limits/). They are probably $5,000.00 without the point (inference), and a few of them make a good part of the $436.5 million of that type.

## Contributions repeat

- **One gift in several reports.** A PAC's gift is due from its organisation and from each lobbyist who controls it or sits on its board. Of the contributions of 2016, 12,554 gifts by PACs stand in more than one report, 29,856 rows in all with the same contributor, payee, amount and day; 2,735 of them are on both an organisation's and a lobbyist's.
- **Amendments repeat the whole list.** 1,411 reports for 2016 are amendments; take the last by registrant, lobbyist and half-year.
- **Most reports list nothing:** 21,704 of 33,129. `no_contributions` is true on exactly those.
- **Negative amounts,** 853 for 2016, are refunds and voided cheques (inference).
- **Under $200:** 6,875 of the `feca` items. The [$200 is for all gifts to one recipient](https://uscode.house.gov/us/usc/t2/s1604/) in the half-year, so single ones may be less.
- **It is not campaign finance data.** Only gifts of registrants, lobbyists and their PACs are here. The FEC has them all, with committee numbers.

```sql
-- what one half-year's reports list, by type of contribution
with reports as (
    select filing_uuid, contribution_items
    from duckdata.raw.senate.lobbying_disclosures.contributions
    where filing_year = 2016 and filing_period = 'mid_year'
    qualify dd_sourced_at = max(dd_sourced_at) over (partition by filing_uuid)
),
items as (
    select unnest(from_json(contribution_items, '["json"]')) as item from reports
)
select
    item ->> 'contribution_type_display' as contribution_type,
    count(*) as items,
    median((item ->> 'amount')::decimal(18, 2)) as median_usd
from items
group by all
order by items desc;
```
