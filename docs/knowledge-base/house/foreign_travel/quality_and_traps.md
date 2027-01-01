# Quality and traps

Errors in the reports as printed, and how the reports relate to other datasets. Counts are of the Record's texts of 1994 to 2026 landed 2027-01-01. Those with "about" are of a rough reading of the texts, the others of the [clean tables](clean_tables.md).

## The same report twice

| Case | Size | Example |
|---|---|---|
| Amended, corrected or added to | 220 reports | `AMENDED REPORT OF EXPENDITURES ...` |
| Two sections of one day with the same reports | 23 reports | 2010-05-24 |
| Printed again on a later day, word for word | 11 reports | 1999-02-04 and 1999-02-08; 2020-09-21 and 2020-09-29 |
| The Clerk's file of the same day | 470 files, 3 of which hold the reports of another day | `report_texts` holds both publishers' |
| A trip of one traveler or delegation in a committee's report too | 428 lines | Frank Wolf's trips of 2007 and 2008, also in the Appropriations Committee's |
| A cost of the whole group printed beside each traveler | 25 lines | 41,060.28 on 15 lines of 2006-12-05-28 |

74 headings occur more than once after the two publishers' copies are joined, and 62 of the 178 reports that a later one replaces are replaced by one not marked as amended. To count spending once, do not simply keep the last printing: two in five of the amended reports [name only some of the travelers, or only new ones](what_a_report_says.md#amended-reports). `travel_lines.is_counted` [matches them line by line](clean_tables.md#later-reports).

Some pairs are a judgement, above all the 137 that `add to` an earlier report: whether the lines left out of the later one were withdrawn, the Record does not say. They are counted.

## Amounts

Of 3,053 reports with a total, 2,644 equal what their lines spent, to the dollar. In about 69,000 rows with a total, 64,600 add across. Part of the rest is our reading, most of it is in the Record:

| Error | Example | Where |
|---|---|---|
| Comma for the decimal point, about 205 amounts | `40,135,73` for 40,135.73 | 1999-02-04, Intelligence. 35 on 2015-05-12, 17 on 2003-04-07 |
| Zeros for cents | `7,202,000` for 7,202.00; `4,140,000` for 4,140.00 | 1996-09-11; 1995-02-09 |
| Extra or wrong digits in a total | `2,457,106.71`, where the parts add to 247,106.71 | 2008-12-10, Armed Services |
| Point for the thousands comma | `417.941` | 2026 |
| Total that is not the sum | `2,238.23` for a row whose only part is 1,238.23 | 2012-02-09, Egypt |
| Footnote mark next to an amount | `(3)` in the transportation cell is a note, not 3 dollars or minus 3 | 2006-12-05 |

- **An amount can stand on the next line.** Where a traveler flew both ways, the cell is `(\3\)/` and the fare is alone on the line below: 1,528.10 for per diem, 368.19 below it, 1,896.29 in total (2026-04-16, Peru). 39 rows, all but one printed in 2026. About 90 lines hold nothing but amounts.
- **Dropping commas is not enough:** it turns `1,161,36` into 116,136 and adds millions to a sum. Two digits after the last comma are cents.
- **Check by adding across.** The parts and the total rarely carry the same error.
- **Dollars can stand under foreign currency,** a column to the left, without a word: 318 lines. `spent_usd` has them, the column as printed too.
- **Negative amounts** are refunds: `-387.20` for `Unused per diem refunded to State`, on 87 lines. Parentheses are used for refunds and for footnotes both.
- **Foreign currency cells** are not in dollars. Never add them to the others.
- **Nothing is adjusted for inflation.** The maxima for per diem move with exchange rates too.

## Dates

- **No year in a row.** Take it from the period in the title. A trip over New Year has both (`12/29` to `1/5`).
- **About 180 impossible dates** among 147,000, mostly day before month (`22/11` for 22 November, 2001-02-08), some slips (`3/39`).
- **About 110 rows leave before they arrive,** outside of New Year: `11/16` to `11/11`.
- **The period can be wrong too:** a trip to Kyoto of December `1977` printed on 1998-02-24, and a quarter of `Oct. 1 and Dec. 31, 2009` printed on 2009-01-08. 12 reports end after the day they were printed, by weeks: a quarter reported before it was over.
- **Impossible days in titles:** `SEPT. 31`, `JUNE 31`.
- **Days are not nights.** Arrival and departure on one day is a visit, or a change of planes.

## Countries

1,055 spellings, a third of them used once.

| Trap | Examples |
|---|---|
| Several names of one country | `United Kingdom`, `England`, `London`, `U.K`; `South Korea`, `Korea` |
| Misspelled | `Columbia`, `Ecaudor`, `Libera`, `Jarkarta` |
| Several countries in a cell, with one amount | `Thailand/Vietnam`, `Estonia/Russia/Georgia`, `MAR-EGY-TUR` |
| A city, a sea or a ship | `Kabul`, `Mediterranean`, `USS Kennedy` |
| The United States, on about 840 rows | `United States`, `USA`, `Hawaii`, `Guam` |
| Words that are no place | `Canceled trip--fees` |
| Long names run on to the next line | `Greece, Bosnia, Albania,` |
| Empty beside a date, about 900 rows | |

**The Intelligence Committee** gives a region: of about 5,000 dated rows, Europe 1,682, Asia 927, Middle East 866, Africa 512, South America 179. Some are smaller (`S.E. Asia`), and 102 name a country or city, most of them in 2007. 22 U.S.C. 1754(b)(2) lets the two Intelligence Committees leave out what would identify the country. So a count of visits to a country misses that committee's, without saying so.

CRS lists the destinations and how often the House went to each, 1993 to 2010, in tables A-3 to A-7 of [R41388](https://www.everycrsreport.com/reports/R41388.html).

## Names

7,115 spellings of names, without title and remarks, for a much smaller number of people.

- **`Hon.` marks a Member,** on two rows in five. It is missing for some (`Christopher H. Smith, MC`, `Rep. Darrell Issa`), and it is given to some who are none (`Hon. Christopher Hixon`, a name also printed without it). Delegates, former officials and senators on joint bodies may have it.
- **Spellings of one person:** `Hon. Darrell Issa`, `Hon. Darrell E. Issa`, `Hon. Darrel E. Issa`, `Hon. Darryl Issa`. `Hon. Sheila Jackson-Lee`, `Hon. Shelia Jackson-Lee`, `Hon. Jackson Lee`.
- **Footnote marks stick to names:** `Hon. Steny Hoyer \3\`.
- **Not people:** `Commercial airfare` on about 4,500 rows, `Commerical airfare`, `Delegation expenses`, `Misc. Embassy Costs`, `Hotel taxes`.
- **An empty name** repeats the traveler above, on more than two rows in five. A row of costs in between does not change who that is.
- **No party, state, office or job title.** Staff of a committee and of a Member's office are not told apart, except by the kind of report.

## Joining the raw tables

| From | To | On |
|---|---|---|
| `record_sections`, `daily` | `report_texts` | `filename = granule_id \|\| '.htm'` |
| `record_sections` | `documents` | `document_id = granule_id \|\| '.pdf'` |
| `search_results` | `report_texts`, `documents` | The last part of `txt_href`, `pdf_href` |
| `record_sections` | `search_results` | `dd_effective_date`; the days [that differ](coverage_and_comparability.md#days-that-only-one-publisher-has) do not match |

## Joining other datasets

Members have a Bioguide ID in the [clean tables](clean_tables.md#committees-and-names), which the other House and Senate datasets have too. The reports print no identifier, so a join of raw, or of staff, is by name and date and needs checking by hand.

| Dataset | Relation | Join |
|---|---|---|
| [Members of Congress](../members/README.md) | Who a `Hon.` is, and who signed | `travel_lines.bioguide_id`, `reports.signer_bioguide_id` |
| [Gift Travel Filings](../../../sourcing/house/GTF_gift_travel_filings.md) | The other kind of trip: paid by a private sponsor, approved by the Ethics Committee | Name and dates. A trip should be in one or the other. Adding a traveler's trips of both gives foreign travel less what governments paid |
| [Financial Disclosure Reports](../../../sourcing/house/FD_financial_disclosure_reports.md) | Reimbursed private travel and its sources, per year | Name and year. Official travel is not expected there |
| [Statement of Disbursements](../../../sourcing/house/SOD_statement_of_disbursements.md) | The House's own spending, by office and payee, domestic travel included | Name and quarter. Travel paid from the Treasury's foreign currency account should not be in it: inferred from the [separate account](law_and_deadlines.md#the-money), unverified |
| [Lobbying disclosures](../../../sourcing/senate/LDA_lobbying_disclosure.md), [foreign agents](../../../sourcing/doj/FARA_foreign_agents_registration.md) | Who sought to influence the travelers, and which countries retain agents | Country and quarter, or a Member's name in a filing |
| The Senate's reports of foreign travel | The same law and a similar table | Not collected. Joint delegations split between the two |

Trips that a foreign government paid for are in neither this dataset nor the gift travel filings. They are reported to the Ethics Committee under [5 U.S.C. 7342](https://uscode.house.gov/us/usc/t5/s7342/), within 30 days by the [handbook of 2022](https://democrats-cha.house.gov/sites/evo-subsites/democrats-cha.house.gov/files/evo-media-document/2022_117th_committees_congressional_handbook_10_256.pdf).
