# Periodic transaction reports (PTRs)

The trades a Senator must report within weeks: what is reportable, how the page shows it, and what goes wrong in counting. Page numbers are the printed ones of the Ethics Committee's [instructions for calendar year 2025](https://www.ethics.senate.gov/wp-content/uploads/2026/07/acfec831-2c03-4c3b-a020-e914de75a5b0-cy25-fd-instructions.pdf).

2,448 reports on 2026-12-31: 1,843 online, 605 on paper. Counts of trades are of the 1,839 online PTRs held on 2027-01-01 at 03:57 UTC, 16,953 lines, amendments included: they say how the data looks. To say how the Senate trades, [count one version](#amendments-repeat-the-trades).

The trades of those filed online are rows of `duckdata.data.senate.financial_disclosures.ptr_transactions`, and `ptr_reports` says which PTRs could be read: [how](clean_tables.md#trades).

## What must be reported

A purchase, sale or exchange of over $1,000 in stocks, bonds, commodity futures or other securities, by the filer, the spouse or a dependent child ([13105(l)](https://www.law.cornell.edu/uscode/text/5/13105), p. 43). That includes non-public stock, municipal and agency bonds, and cryptocurrency.

**Not reportable on a PTR** (pp. 43 to 45):

| Left out | Where else it may be |
|---|---|
| Mutual funds, exchange-traded funds and other excepted investment funds | Part 4b of the next annual report, once a year |
| US Treasury securities | Nowhere as a trade; Part 3 if still held |
| Real property; money market funds, savings, certificates of deposit | Real property: Part 4b |
| What a fund or a qualified blind trust buys and sells inside itself | Nowhere |
| Trades between filer, spouse and dependent child; gifts; inheritances | Nowhere |
| Trades before entering the Senate, and **all trades of candidates** | Nowhere: Part 4b is not required of them |
| Maturity, redemption or call of a bond; stock splits; options that expire | Nowhere |

Filers report more than they must: lines with funds, and comments such as "Transaction not required to be disclosed but disclosing anyway for full transparency".

Who files: Senators and staff above the pay threshold (p. 43). The four PTRs under the filer type *candidate* are of a former Senator who ran again.

## When

[30 days after written notice of the trade, and no later than 45 days after the trade](https://www.law.cornell.edu/uscode/text/5/13105), whether or not the filer knew of it. No extension is possible (p. 44). The $200 penalty starts another 30 days later, so after day 75.

Days from the trade to the filing, first versions only (13,987 lines, 1,648 reports):

| Days | Lines | Reports with such a line |
|---|---:|---:|
| Filed before the trade | 9 | 9 |
| 0 to 30 | 10,080 | 1,364 |
| 31 to 45 | 2,369 | 455 |
| 46 to 75 | 156 | 57 |
| Over 75 | 1,373 | 118 |

The median is 24 days. Read a long delay with care:

- A trade dated after its report is a typing error of the filer, and so may be one dated a year early.
- A line over 45 days is not by itself a breach: the trade may not have needed a PTR. Notices, waivers and penalties are not published.
- **Leave amendments out.** Their lines are a median of 383 days old, because they repeat the trades of the first report.

## How the page shows a trade

| Column | Holds |
|---|---|
| `#` | Number of the line, listed from the highest down. 1 to 703 |
| `Transaction Date` | `MM/DD/YYYY`, the day of the trade |
| `Owner` | `Self`, `Spouse`, `Joint`, `Child` |
| `Ticker` | Symbol with a link to Yahoo Finance, or `--` (4,166 lines). An exchange has two, one may be `--` |
| `Asset Name` | Name; for a bond `Rate/Coupon` and `Matures`, for an option `Option Type`, `Strike price`, `Expires`; for an exchange both assets, `(Exchanged)` and `(Received)` |
| `Asset Type` | `Stock` 12,436, `Municipal Security` 1,225, `Other` 1,037, `Stock Option` 579, `Corporate Bond` 473, `Commodities/Futures Contract` 146, `Non-Public Stock` 133, `Cryptocurrency` 7, empty 917 |
| `Type` | `Purchase` 8,718, `Sale (Full)` 4,614, `Sale (Partial)` 3,485, `Exchange` 136 |
| `Amount` | A [band](what_a_report_contains.md#bands). 11,248 lines are `$1,001 - $15,000` |
| `Comment` | Free text or `--`. Account nicknames (`R`, `sep`, `IRA`), corrections, explanations |

Above the table stand the totals: `(181 transactions total) 13 Self 52 Joint 116 Spouse 0 Dependent Child`.

Traps:

- **`Asset Type` is empty before 2016.** All 647 lines filed in 2014 and 270 of 1,461 filed in 2015 lack it, among them stocks.
- **`Stock` covers more than stock.** At least 436 `Stock` lines name an exchange-traded fund (`ETF`, `iShares`), and bank notes tied to a share (207 lines with `Autocall`) are `Corporate Bond` or empty.
- **The type is the trade, not the direction of the bet.** A `Purchase` with `Option Type: Put` may be a put bought or one sold; comments such as "Obligation to purchase stock of ABBV for $80" show sold ones.
- **Tickers are of their day.** `DISCA`, `FDC` and `FEYE` no longer trade (inference from mergers; check a symbol history before a price join).
- The same line may stand twice in one report: 807 sets of equal lines. They can be two trades on one day, so do not drop them unseen.

## Dates in the title

- **The date in the title is the filing, not a trade.** `Periodic Transaction Report for 08/31/2017` was filed then.
- **In the list it is the day in UTC on some.** 74 of 1,652 first versions carry the day after `date_filed`; the 74 of them held were filed after 7 pm Eastern. The page itself has the Washington day, and so has `report_date` of the clean tables.
- **An amendment keeps the day of the first filing**: `... for 06/04/2015 (Amendment 2)` was filed on 2016-09-01. Mostly it is the Washington day, where the title of the first version has the one in UTC, so a join on the title loses some: join on `amends_report_id`. 180 of 191 amendments are [joined](clean_tables.md#trades); 11 find two or three first versions of that day.

## Amendments repeat the trades

An online amendment holds the whole report again. 2,487 of 2,966 lines of the amendments held equal a line of the version before in date, asset, owner, type and band. A report of 127 trades filed in June 2015 has two amendments, each with 127 lines, and so counts three times. Counted plainly, the 16,953 lines are 13,373 different ones.

**Use the last version of each report**: [how to choose it](coverage_and_comparability.md#count-one-version-of-a-report).

Part 4a of the next annual report repeats the trades once more. [Parts 4a and 4b](what_a_report_contains.md#parts-4a-and-4b-trades).

## Who files on paper

605 PTRs are scans: 241 of the 243 received before February 2014, when online filing had just begun, and 364 since, from 52 in 2019 down to 9 in 2026. They are not spread evenly: Burr filed all 100 of his on paper, Blumenthal 127 of 131, Boozman 74 of 145. **So a ranking from the online tables alone leaves out some of the most frequent filers.**

PTRs filed by year, and the number of people who filed them:

| Year | PTRs | Filers | Year | PTRs | Filers |
|---|---:|---:|---|---:|---:|
| 2012 (from July) | 60 | 15 | 2020 | 179 | 33 |
| 2013 | 169 | 20 | 2021 | 145 | 35 |
| 2014 | 131 | 19 | 2022 | 119 | 27 |
| 2015 | 189 | 27 | 2023 | 115 | 30 |
| 2016 | 202 | 30 | 2024 | 129 | 24 |
| 2017 | 219 | 33 | 2025 | 167 | 31 |
| 2018 | 235 | 31 | 2026 | 159 | 32 |
| 2019 | 230 | 35 | | | |

Years before 2019 lack Senators whose reports have expired: [coverage](coverage_and_comparability.md#senators-who-have-left).

## A PTR is not proof of a decision

The report does not say who decided. The instructions count trades a broker makes alone in a discretionary account (p. 44), and a trust's trades may be marked as its trustee's. The line names the owner: of the 16,953, 7,125 are `Joint`, 6,288 `Spouse`, 3,164 `Self`, 376 `Child`.
