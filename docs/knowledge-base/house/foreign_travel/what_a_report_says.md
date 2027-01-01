# What a report says

What a report and each of its columns state, and what they do not. Counts are of the 4,048 reports of the [clean tables](clean_tables.md) built 2027-01-01, or where they say "about" or speak of lines of a text, of a rough reading.

## Who reports

A section of the Record, `EXPENDITURE REPORTS CONCERNING OFFICIAL FOREIGN TRAVEL`, holds the reports received since the last: 5 in the median section, 54 in the largest (2007-02-16). Each has a title that names the reporter and the period.

| Reporter in the title | Reports | Period | Who authorizes, who signs |
|---|---:|---|---|
| A committee: standing, select or joint | 2,702 | A calendar quarter | The chair does both |
| `DELEGATION TO <countries>`, `TRAVEL TO <countries>` | 707 | The days of the trip | The Speaker authorizes. The leader of the group signs, in recent years mostly the Speaker |
| One traveler by name | 430 | The days of the trip | The Speaker authorizes. The traveler signs, in recent years mostly the Speaker |
| The Commission on Security and Cooperation in Europe, and other commissions | 108 | A quarter | Its chair or co-chair from the House |
| An interparliamentary group, such as `MEXICO-U.S. INTERPARLIAMENTARY GROUP` or the NATO Parliamentary Assembly | 101 | The trip, or a calendar year | The chair of the House's side |

- **Committee or trip follows from who authorized it,** not from who traveled: a chair can only authorize members and staff of the committee ([22 U.S.C. 1754(b)(1)(B)](https://uscode.house.gov/us/usc/t22/s1754/)). Everybody else needs the Speaker.
- **Personal staff and officers** of the House stand in the Speaker's reports: `CHAPLAIN MARGARET KIBBEN` (trip of December 2024) and `DR. BRIAN MONAHAN` (2023) have reports of their own.
- **Joint committees** report to the House if the House disburses their funds. So the Joint Committee on Taxation is here even when a senator chairs it (`On Behalf Of: Chairman Mike Crapo`, 2026).
- **One trip can be spread over several reports,** each with its own authorization: a footnote of 1994 reads `Will be reported by the Committee on Armed Services`.
- **A trip has no identifier.** CRS found that it is "not possible to identify discrete trips" ([R41388](https://www.everycrsreport.com/reports/R41388.html), page 8).

## The columns

The form has had these columns and its first two footnotes since the reports [printed on 1977-03-22](https://www.govinfo.gov/content/pkg/GPO-CRECB-1977-pt7/pdf/GPO-CRECB-1977-pt7-5-1.pdf).

| Column | Meaning |
|---|---|
| Name of Member or employee | `Hon.` before a Member. Empty where the row continues the traveler above. Also the label of a cost that is nobody's: `Commercial airfare`, `Delegation expenses`, `Misc. Embassy Costs` |
| Date: Arrival, Departure | Month and day in the country, without a year. Four in five travelers arrive in the next country on the day they left the last, one in ten the day after |
| Country | Free text: a country, several, a city, a region |
| Per diem | "Lodging and meals", by footnote `\1\`. A daily allowance, paid up to a [maximum by place](https://fam.state.gov/fam/14fam/14fam0570.html) |
| Transportation | Commercial tickets, and some ground transport. `(\3\)` or the like stands for a footnote, mostly `Military air transportation` |
| Other purposes | Everything else: interpreters, control rooms, receptions, security, the delegation's shared costs |
| Total | The row's sum |
| Committee total | The report's sum, under that label in delegations' reports too |

Each of the last four is a pair:

- **Foreign currency:** the amount in the currency spent. The form has no place for its name. Filled on about 2 in 100 rows, and never on more than 9 in 100 in any year of printing. Where both are filled, the two are nearly always different amounts: of 2,146 such pairs, 56 are equal.
- **U.S. dollar equivalent or U.S. currency:** footnote `\2\`, "If foreign currency is used, enter U.S. dollar equivalent; if U.S. currency is used, enter amount expended". **This is the amount to use.**

Dots fill an empty cell. Empty is not zero: it is also how an unknown or unreported cost looks.

### Where the airfare is

Its place varies with the office, and one report can mix them:

- in the transportation column of the traveler's first country
- on a row of its own below the traveler, `Commercial airfare`, without dates or country
- as one sum for the whole group, `Delegation expenses`

So transportation by country is not meaningful, and transportation by person is only where the rows allow it. In some reports the separate row is the only place a traveler's ticket is found.

### Footnotes

`\1\` and `\2\` are the form's. From `\3\` on, each report has its own, so a number means nothing outside its report.

| Footnote | How often |
|---|---|
| `Military air transportation.` and its spellings | 1,295 reports speak of military air |
| `Commercial airfare.`, `Round trip airfare.` | Tens |
| `Indicates delegation costs.` | Tens |
| `Represents refund of unused per diem.`, `Returned $500.00 to U.S. Treasury via cashiers check.` | Tens |
| `Cancellation fee for lodging in Poland. Gregory Dotson did not travel on the STAFFDEL.` | 111 lines speak of cancelling, as a footnote or in a row |
| `Two nights at personal expense.`, `Did not accept per diem.` | A few |
| `Figures not available at time of filing.`, `Incomplete. Information on per diem not provided by the Department of State.` | A few: an amended report may follow |
| `In accordance with title 22, United States Code, Section 1754(b)(2), information as would identify the foreign countries [...] is omitted.` | Intelligence Committee |

**Refunds:** travelers are to return per diem they did not spend. Some reports show the net amount, some the full one and a negative row (`Return of unused per diem`), some only a footnote. What was not returned is not shown.

## Nil reports

A committee that spent nothing sends the form with a box ticked. It is printed as a table with one sentence:

> Please Note: If there were no expenditures during the calendar quarter noted above, please check the box at right to so indicate and return. x

- **828 reports** have it, the first on 1998-05-05, as `reports.parse_status` `nothing_spent`. None of them has a traveler row. Of the reports printed in 2020 to 2022, the years of the pandemic, they are three in five: 167 of 272.
- **No report is not nil.** Nothing marks a committee that did not file, and before 1998 nobody printed a nil report.
- **Nearly all are of committees.** A few are of the Commission on Security and Cooperation in Europe, a task force, an interparliamentary group or a traveler.

## Amended reports

220 titles begin `AMENDED`, `(AMENDED)`, `(ADDENDUM)`, `CORRECTED` or `AMENDMENT TO`. In the clean tables 116 of them replace an earlier report, 74 add to one, and 30 follow none that was found.

- **It may replace the first report or add to it,** and its heading does not say which. CRS found both kinds ([R41388](https://www.everycrsreport.com/reports/R41388.html), note 11). Compare the travelers. Of 90 pairs of a first report and one amended report of the same title, printed later:

| The amended report | Pairs | To count once |
|---|---:|---|
| Names at least four in five of the first's travelers | 41 | It replaces the first |
| Names some of them, such as 2 rows for a first report of 60 | 25 | Replace those travelers' rows, keep the rest. Inferred, not stated in the reports |
| Names only others: 3 rows, where the Armed Services Committee's first had 53 (1994-05-17) | 20 | Add it to the first. Inferred, too |
| Has rows where the first had none | 4 | It replaces the first |

- **Why they come:** costs recognized later, such as "receptions, ground transportation, security", are to be reported "in the form of an amended report" ([handbook of 2022](https://democrats-cha.house.gov/sites/evo-subsites/democrats-cha.house.gov/files/evo-media-document/2022_117th_committees_congressional_handbook_10_256.pdf), page 34). So first figures are more often too low.
- **They do not name what they replace.** Match them by reporter and period. A few correct the title itself, so the pair differs.
- **Some corrections are not marked.** 62 of the 178 reports that a later one replaces are replaced by one without such a word.

## The signature

Under the table stands who sent it, and when: `HON. GLEN THOMPSON, Apr. 23, 2024.`

- **From 2026-02-11** some reports are signed by staff: a box `FOR HOUSE STAFF SIGNERS`, then the staff member's name, and `On Behalf Of:` the chair. 19 of the 105 reports printed since that day.
- **The date is typed,** with slips: years of 1012 and 3015 (printed 2012-07-17 and 2015-11-18), and 11 signatures dated after the printing.

## What is left out

[CRS IF10142](https://www.everycrsreport.com/reports/IF10142.html) calls the reports what appears to be "the largest publicly available component of official congressional international travel expenditures", and of limited use, because these are not in them:

- **What the executive branch spends:** the State Department, which arranges trips, staffs them and hosts travelers, and the Defense Department, with its aircraft and other support.
- **What the legislative branch spends in support:** leadership, committees and officers, the Attending Physician, the Capitol Police.
- **"Arguably, any costs for international travel by Congress using appropriated funds paid in U.S. dollars."** The [law](law_and_deadlines.md#the-duty-today) does ask for dollars from appropriated funds, and the form for "U.S. currency", and airfares bought in dollars do stand in the reports. Whether all are there cannot be told from them.

Further gaps, from [R41388](https://www.everycrsreport.com/reports/R41388.html) and the reports themselves:

- **The price of a military flight.** The report says that an aircraft was used, never what it cost. A bill of 2009 to have the Defense Department state it, H.R. 3036, was not acted on (R41388, page 9). A delegation by military plane therefore looks cheaper than one by airline.
- **Spouses.** They may come "when necessary for protocol purposes only and at no cost to the federal government", by the Speaker's rules of 2010 as R41388 gives them. The reports do not say whether one did.
- **Purpose, people met, findings.** The form has no place for them. A committee may publish a trip report elsewhere.

From fiscal year 2004 on, the sums obligated in the House's Treasury account are larger than those reported: $11 million against $9.4 million in 2009 (R41388, table 2). In 2025 the account paid out $13 million, and the reports come to $8 million: [the account by year](clean_tables.md#how-well-it-reconciles).
