# Schedules, value bands and codes

What the reports of types [`O`, `A`, `T`, `H` and `C`](filing_types.md#reports) hold. Those filed online are read into [tables, one per schedule](clean_tables.md#how-the-schedules-are-read); scans are not. The source, unless another is linked, is the [guide for calendar year 2025](https://ethics.house.gov/wp-content/uploads/2026/07/7-8-2026-2025-Published-Instruction-Guide.pdf); layouts are those of [Form A](https://ethics.house.gov/wp-content/uploads/2026/02/Final-CY-2025-Financial-Disclosure-Form-A-1.pdf) and [Form B](https://ethics.house.gov/wp-content/uploads/2026/02/Final-CY-2025-Financial-Disclosure-Form-B-1.pdf).

## The schedules

| Schedule | Holds | Form A | Form B | From | Whose |
|---|---|---|---|---|---|
| A | Assets, and income not earned by work | Yes | Yes | Worth over $1,000 at the end of the period, or income over $200 | Household |
| B | Transactions | Yes | No | Over $1,000 | Household |
| C | Earned income | Yes | Yes | $200 from a source; a spouse's over $1,000 | Filer, spouse |
| D | Liabilities | Yes | Yes | Over $10,000 at any time in the period | Household |
| E | Positions held outside the House | Yes | Yes | Any | Filer |
| F | Agreements on future jobs, leave, pensions | Yes | Yes | Any | Filer |
| G | Gifts | Yes | No | Over the [minimal value](#thresholds-by-year) from one source | Household |
| H | Travel paid by others | Yes | No | The same | Household |
| I | Payments to charity instead of a fee for a speech or article | Yes | No | $200 | Filer |
| J | Clients and employers who paid over $5,000 in the two years before | No | Yes | Over $5,000 in a year | Filer |

Form A is the annual and termination report, Form B that of candidates and new filers. So a candidate's report shows no transactions, gifts or travel. Reports to 2012 number the schedules [in another order](forms_and_system_history.md#the-schedules-changed-names).

### A: assets and unearned income

- **Asset, owner, value, type of income, income,** and on Form A a box for "Tx. > $1,000?", which points to Schedule B. Form B has two income columns, for the current year and the one before.
- **The value is at the end of the period,** by any fair method the filer names. "None" with income means it was sold during the year.
- **Cash** counts from $5,000 over all accounts that bear interest.
- **Left out:** homes that are not let, a second one too, household goods, federal retirement and the Thrift Savings Plan, debts owed by family.
- **Excepted investment funds** (mutual funds, ETFs and others held by 100 or more, not run by the filer, and publicly traded or widely diversified) are named without what they hold. Everything else, such as an IRA, a managed account or a family company that invests, lists each holding.
- **Holdings inside a vehicle** are shown as `vehicle ⇒ holding`, and its name returns in "Investment Vehicle Details". Do not add the vehicle to its holdings.
- **Income is gross,** except capital gains. Dividends paid into the fund again are income.

### B: transactions

- **Purchases, sales, partial sales and exchanges** over $1,000, by date and band, of securities and of real property held for income. Funds and ETFs are included, unlike in [PTRs](periodic_transaction_reports.md).
- **Regular repeat trades of one asset** may be one row, with "Monthly" or a like word for the date.
- **A box** marks a sale with a capital gain over $200.

### C to J

- **C has exact amounts,** alone among the schedules. Of a spouse's income only the source is stated. The House salary is not listed.
- **D states the highest balance in the period.** Members, and only they, must include mortgages on their homes, [since the reports filed in May 2012](https://ethics.house.gov/wp-content/uploads/2012/04/Stock-Act-Pink-Sheet.pdf). Credit cards count if over $10,000 at the end of the period.
- **E leaves out** religious, social, fraternal and political posts and honorary ones.
- **G and H state the source,** and G the value; H gives no cost. Trips paid by private sponsors for official work are also in the House's gift travel filings, with costs: [joins](identifiers_and_joins.md#gift-travel).
- **I:** a payment may not pass $2,000, and the list of charities goes to the Committee in confidence.

## Value bands

For assets (A), debts (D) and transactions (B and PTRs). The letters are the columns of the paper forms; a letter does not mean the same on two schedules. E-filed PDFs print the amounts.

| Amount | A: value | B and PTR: amount | D: debt |
|---|---|---|---|
| None | A | | |
| $1 to $1,000 | B | | |
| $1,001 to $15,000 | C | A | |
| $10,001 to $15,000 | | | A |
| $15,001 to $50,000 | D | B | B |
| $50,001 to $100,000 | E | C | C |
| $100,001 to $250,000 | F | D | D |
| $250,001 to $500,000 | G | E | E |
| $500,001 to $1,000,000 | H | F | F |
| $1,000,001 to $5,000,000 | I | G | G |
| $5,000,001 to $25,000,000 | J | H | H |
| $25,000,001 to $50,000,000 | K | I | I |
| Over $50,000,000 | L | J | J |
| Spouse's or child's own, over $1,000,000 | M | K | K |

- **The law asks for ten bands,** from "not more than $15,000" to "over $50,000,000" ([5 U.S.C. 13104(d)](https://www.law.cornell.edu/uscode/text/5/13104)). The form cuts the lowest in finer pieces.
- **The last band is a ceiling, not a size.** A spouse's asset of $2 million and one of $2 billion read alike.
- **An exact amount is allowed** instead of a band ([13104(b)(2)(B)](https://www.law.cornell.edu/uscode/text/5/13104)). 7 of the 7,391 trades on the e-filed PTRs of 2026 have one, all of them low: $15.00, $344.99, $2,722.50.
- **Do not add midpoints.** The bands widen fivefold as they rise, so a total rests on the few largest rows. State a total as two: the sum of the lower ends and the sum of the upper ends, with the number of rows that have no upper end.

A portfolio of 20 assets in band C and one in band J is worth between $5.02 million and $25.3 million. The 20 make 1% of the upper figure.

## Income bands

For the income of Schedule A.

| Band | Amount | Band | Amount |
|---|---|---|---|
| I | None | VII | $15,001 to $50,000 |
| II | $1 to $200 | VIII | $50,001 to $100,000 |
| III | $201 to $1,000 | IX | $100,001 to $1,000,000 |
| IV | $1,001 to $2,500 | X | $1,000,001 to $5,000,000 |
| V | $2,501 to $5,000 | XI | Over $5,000,000 |
| VI | $5,001 to $15,000 | XII | Spouse's or child's own, over $1,000,000 |

Types of income: None, Dividends, Rent, Interest, Capital Gains, Excepted/Blind Trust, Tax-Deferred, or another the filer names. "Tax-Deferred" is ticked for retirement accounts, whose income need not be stated.

## Owner labels

| Label | Owner |
|---|---|
| `SP` | Spouse |
| `DC` | Dependent child |
| `JT` | Joint, with spouse or child |
| blank | The filer, or not stated: the labels are optional |

Of the 7,391 trades on the e-filed PTRs of 2026: `SP` 3,399, blank 2,944, `JT` 636, `DC` 412. One filing makes [3,013 of them](periodic_transaction_reports.md#when-trades-reach-the-list), 2,616 of those `SP`; without it blank is 58%. Where the trade is in an account, the list of accounts below the trades may name the owner that the trade does not: it does for 177 of the 6,912 blank ones of 2025 and 2026 ([`investment_vehicles`](financial_disclosures_clean_data_dictionary.md#duckdatadatahousefinancial_disclosuresinvestment_vehicles)).

## Asset codes

E-filed PDFs print a two-character code in brackets after an asset, such as `Apple Inc. (AAPL) [ST]`. The filing system has a [list of 48](https://fd.house.gov/reference/asset-type-codes.aspx), in `duckdata.raw.house.financial_disclosures.asset_type_codes`.

| Group | Codes |
|---|---|
| Shares | `ST` stocks and ADRs, `PS` stock not publicly traded, `RS` restricted stock units, `SA` stock appreciation rights |
| Bonds | `GS` government and agency, `CS` corporate, `AB` asset-backed |
| Derivatives and currency | `OP` options, `FU` futures, `FE` foreign exchange, `CT` cryptocurrency |
| Funds | `MF` mutual funds, `EF` ETFs, `ET` exchange traded notes, `HE` and `HN` hedge and private equity funds (excepted or not), `RE`, `RF`, `RN` REITs, `IC` investment clubs |
| Accounts | `BA` bank, money market, CDs, `BK` brokerage, `MA` managed, `IH` IRA in cash, `IR` IRA, `4K` 401(k) and like |
| Education | `5C`, `5F`, `5P` 529 plans |
| Pensions and insurance | `PE`, `DB` pensions, `FN`, `VA` annuities, `VI`, `WU` insurance |
| Property | `RP` real property, `FA` farms, `MO` mineral rights, `CO` collectibles, `PM` precious metals, `IP` intellectual property, `DS` Delaware statutory trusts |
| Businesses | `OL` in a trade, `OI` holding investments |
| Other | `TR` trusts, `EQ` excepted or blind trusts, `DO` debts owed to the filer, `OT` other |

- **The filer picks the code.** On the PTRs of 2026: `ST` 6,710, `GS` 419, `CS` 72, `OT` 66, `OI` 32, `OP` 31, `HN` 27, then `PS`, `VA`, `OL`, `CT`, `AB` and `RS` with 27 in all.
- **Codes begin in 2018.** Of 595 e-filed reports read from folder years 2013 to 2024, none filed to 2018-04-15 has a code and all with assets from 2018-04-22 have. Scans have none.
- **The list is today's.** It has no dates; a code it once had and dropped would be missing.

## Thresholds by year

By the year the reports cover, from that year's guide or form.

| Year | Senior staff rate | Gift or travel, minimal value | A single gift is ignored if under |
|---|---:|---:|---:|
| 2010 | $119,553.60 | $335 | $134 |
| 2011, 2012 | $119,553.60 | $350 | $140 |
| 2013 | $119,553.60 | $350 | $140 |
| 2014 | $120,749 | $375 | $150 |
| 2015 | $121,956 | $375 | $150 |
| 2016 | $123,175 | $375 | $150 |
| 2017 | $124,406 | $390 | $156 |
| 2018 | $126,148 | $390 | $156 |
| 2019 | $127,914 | $390 | $156 |
| 2020 | $131,239 | $415 | $166 |
| 2021 | $132,552 | $415 | $166 |
| 2022 | $135,468 | $415 | $166 |
| 2023 | $141,022 | $480 | $192 |
| 2024 | $147,649 | $480 | $192 |
| 2025 | $150,160 | $480 | $192 |
| 2026 | $151,661 | $525 | $210 |

Guides: [2010](https://ethics.house.gov/wp-content/uploads/2023/12/65-259_FormA_CX3_SF.pdf), [2011](https://ethics.house.gov/wp-content/uploads/2023/12/73-495_FormA.pdf), [2012](https://ethics.house.gov/wp-content/uploads/2023/12/CY-2012-Form-A-Instruction-Book_0.pdf), [2013](https://ethics.house.gov/wp-content/uploads/2023/12/Reduced-87-542-New-4-25-2014_0.pdf), [2014](https://ethics.house.gov/wp-content/uploads/2023/12/Info-and-Instructions-2_0.pdf), [2015](https://ethics.house.gov/wp-content/uploads/2023/12/CY-2015-Instruction-Guide-for-FD-Statements-and-Periodic-Transaction-Reports-1-of-2_1_0.pdf), [2016](https://ethics.house.gov/wp-content/uploads/2023/12/2016-Instructions_0.pdf), [2017](https://ethics.house.gov/wp-content/uploads/2023/12/CY-2017-Instruction-Guide-for-Financial-Disclosure-Statements-and-PTRs_0_0.pdf), [2018](https://ethics.house.gov/wp-content/uploads/2023/12/CY-2018-Instruction-Guide-for-Financial-Disclosure-Statements-and-PTRs.pdf), [2019](https://ethics.house.gov/wp-content/uploads/2023/12/CY-2019-Instruction-Guide-for-Financial-Disclosure-Statements-and-PTRs-1.pdf), [2020](https://ethics.house.gov/wp-content/uploads/2023/12/CY-2020-Instruction-Guide-for-Financial-Disclosure-Statements-and-PTRs_1.pdf), [2021](https://ethics.house.gov/wp-content/uploads/2023/12/FINAL-2021-FD-Instructions_1.pdf), [2022](https://ethics.house.gov/wp-content/uploads/2024/11/Updated-Final-Combined-2023-Instruction-Guide_1.pdf), [2023](https://ethics.house.gov/wp-content/uploads/2024/11/FDInstructionGuide_current_2023.pdf), [2024](https://ethics.house.gov/wp-content/uploads/2025/04/2024-Final-Instruction-Guide-4-15-2025.pdf), [2025](https://ethics.house.gov/wp-content/uploads/2026/07/7-8-2026-2025-Published-Instruction-Guide.pdf); for 2026 the [pay memorandum](https://ethics.house.gov/wp-content/uploads/2026/01/2026-Annual-Pay-Memo.pdf).

- **The senior staff rate is 120% of the lowest GS-15 pay.** It decides which staff file, not which Members.
- **The other thresholds do not move:** $1,000 for assets and trades, $200 for income, $10,000 for debts have been the same since the 2010 forms. Inflation makes them stricter each year.
- **Outside earned income** of Members and senior staff is capped at 15% of Executive Schedule II pay ([5 U.S.C. 13143](https://www.law.cornell.edu/uscode/text/5/13143)): $31,815 for 2024, $33,285 for 2025, $33,855 for 2026.
