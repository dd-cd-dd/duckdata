# Periodic transaction reports (PTRs)

Type `P`: the trades of a Member, spouse and dependent children, reported within weeks. Required since [July 3, 2012](https://ethics.house.gov/wp-content/uploads/2012/04/Stock-Act-Pink-Sheet.pdf) by section 6 of the [STOCK Act](https://www.govinfo.gov/content/pkg/PLAW-112publ105/html/PLAW-112publ105.htm), now [5 U.S.C. 13105(l)](https://www.law.cornell.edu/uscode/text/5/13105).

The Clerk gives the trades in the PDFs only. Those of the e-filed ones are in `duckdata.data.house.financial_disclosures.ptr_transactions`, a row each ([how they are read](clean_tables.md#how-the-trades-are-read)). The figures below are of the 466 e-filed PTRs in the folder of 2026: 7,391 trades. The 73 scans of that folder are not in them.

## What is reported

A purchase, sale or exchange of over $1,000, gross, whatever the gain or loss. Each trade stands alone: three purchases of $900 are not reported. By the [guide](https://ethics.house.gov/wp-content/uploads/2026/07/7-8-2026-2025-Published-Instruction-Guide.pdf):

| Reported | Not reported |
|---|---|
| Shares, also of private companies | Mutual funds, ETFs, other [excepted funds](schedules_and_value_bands.md#a-assets-and-unearned-income) |
| Corporate, municipal and government bonds | Bonds called, redeemed or matured; certificates of deposit |
| Options, futures | The grant of an option by an employer |
| Cryptocurrency, by [guidance of June 2018](https://ethics.house.gov/wp-content/uploads/2018/06/Cryptocurrencies-Pink-Sheet.pdf) | Stablecoins backed one to one |
| Private real estate funds | Real property; public REITs |
| | The Thrift Savings Plan and other federal retirement |
| | Trades between filer, spouse and children; inheritances; stock splits |

- **Real property and fund trades are in Schedule B** of the next annual report.
- **Filers report more than they must.** ETFs and money market funds stand on PTRs too, as on [8221321](https://disclosures-clerk.house.gov/public_disc/ptr-pdfs/2026/8221321.pdf). So the absence of funds from a filer's PTRs means nothing, nor does their presence.
- **A trust may be [exempt](filing_types.md#notices)** by a waiver, type `R`.

## The columns

| On the PDF | Values | Note |
|---|---|---|
| ID | Ten digits, or blank | Only on a trade that amends or deletes one reported before |
| Owner | `SP`, `DC`, `JT`, blank | [Optional](schedules_and_value_bands.md#owner-labels) |
| Asset | Free text, often with a ticker in parentheses and a [code](schedules_and_value_bands.md#asset-codes) in brackets | Neither is checked by anyone, as far as is documented |
| Transaction type | `P`, `S`, `S (partial)`, `E` | 3,854, 1,612, 1,876 and 49 in 2026 |
| Date | Day of the trade | Typed: one of 2026 says 2028 |
| Notification date | Day the filer heard of it | The deadline runs from it |
| Amount | [Band](schedules_and_value_bands.md#value-bands) | 6,220 of 7,391 are $1,001 to $15,000 |
| Cap. gains > $200? | A box | On the form since between January 2018 and February 2019, by the samples |
| Filing status | `New`, `Amended`, `Deleted` | 7,373, 17 and 1 in 2026 |
| Subholding of | Account or vehicle | "Merrill Lynch Investment Account #025" |
| Description, Location, Comments | Free text | The guide asks for an option's strike price, expiry and put or call, in the asset or here |

Below the trades: the accounts' names, owners and places (in `investment_vehicles`), a question on initial public offerings, the certification and "Digitally Signed", with the date of signature.

## Amendments

- **No list marks one since 2014.** The index says `P`, the search `PTR Original`. The search has 80 rows `PTR Amendment`, all of 2012 and 2013.
- **E-filed: read each trade's filing status.** `Amended` replaces the trade with that ID, `Deleted` removes it. In 2026, 14 of 466 filings have such a trade: `ptr_reports.is_amendment`. [20035196](https://disclosures-clerk.house.gov/public_disc/ptr-pdfs/2026/20035196.pdf) amends one and deletes another.
- **The ID does not lead to the original.** Originals print none, so the earlier trade is found by asset, date and owner only.
- **On paper: a box** "Amendment" with the date of the report it amends, or a [letter](https://disclosures-clerk.house.gov/public_disc/ptr-pdfs/2024/8221334.pdf).
- **A filer can also file the same trades anew.** A long PTR that covers old years may repeat trades reported in their time, all marked `New`. Compare on filer, asset, date, type and amount before adding up.

## When trades reach the list

Due by the earlier of 30 days after notification and 45 days after the trade. From the trade to the signature, for the 7,391 trades of 2026:

| Days | Trades | Without 20035402 |
|---|---:|---:|
| 30 or fewer | 2,873 | 2,845 |
| 31 to 45 | 957 | 928 |
| 46 to 75 | 139 | 97 |
| Over 75 | 3,422 | 508 |

- **One filing is most of the late ones.** [20035402](https://disclosures-clerk.house.gov/public_disc/ptr-pdfs/2026/20035402.pdf), signed 2026-12-22, lists 3,013 trades dated 2019 to 2026, one of them 2028. All say `New`. Whether some had been reported before was not checked.
- **By filing, most are timely:** the oldest trade was at most 45 days old on 428 of the 466, 46 to 75 on 10 and older on 28.
- **Late by this count is not late by law.** An amendment repeats an old trade, a filer may owe nothing for a trade that need not be reported, and a date may be mistyped. Nor is the fee or its waiver [published](law_and_deadlines.md#late-filing-and-penalties).
- **E-filed PTRs are up within a day** of filing, scans within three as a rule ([publication lag](../../../sourcing/house/FD_financial_disclosure_reports.md#updates-and-revisions)).

## Trades are in two reports

A Member's trades must be on a PTR and again in Schedule B of the annual report ([memorandum of June 2020](https://ethics.house.gov/wp-content/uploads/2020/04/STOCK-Act-6.11.2020-Final.pdf)). Use one:

| For | Use |
|---|---|
| Timing, recent trades | PTRs |
| A whole year, funds and real property included | Schedule B |
| A new Member's first year, a candidate | Neither: Form B has no Schedule B, and candidates file no PTRs |

Schedule B may put regular repeat trades in one row. So the two do not reconcile row by row.

## How many

Rows `P` by the year of filing, and filers told apart by last name and seat. Before 2014 the PTRs are in the [searches only](coverage_and_gaps.md#trade-reports-of-2012-and-2013).

| Filed in | PTRs | Filers | Scans, by folder year |
|---|---:|---:|---:|
| 2014 | 675 | 115 | 60% |
| 2015 | 731 | 127 | 46% |
| 2016 | 777 | 123 | 41% |
| 2017 | 803 | 130 | 37% |
| 2018 | 832 | 112 | 36% |
| 2019 | 691 | 120 | 24% |
| 2020 | 735 | 119 | 19% |
| 2021 | 683 | 126 | 17% |
| 2022 | 621 | 119 | 19% |
| 2023 | 469 | 109 | 16% |
| 2024 | 445 | 98 | 13% |
| 2025 | 518 | 108 | 13% |
| 2026 | 545 | 117 | 14% |

- **About a quarter of the House files any PTR in a year.** The others had no such trade, hold funds only, or did not report.
- **Count trades, not filings.** One filer sends a PTR per trade, another one per month. In 2020 one filer sent 136.
- **Scans fall from 60% to 14%.** A series of trades taken from the text alone rises with e-filing. Count the scans of each year beside it.

## Traps in counting money

1. A band is not an amount: give a lower and an upper total ([bands](schedules_and_value_bands.md#value-bands)).
2. A purchase and its sale are two trades; "volume" is not wealth, and nothing here gives a price, a number of shares or a profit.
3. An option's band is that of the trade in the option, not of the shares under it. Filers may differ: unverified.
4. `S (partial)` leaves some of the holding; how much is not stated.
5. The filer may not have chosen the trade: a manager, spouse or trustee may have. The notification date hints at it, no field says it.
