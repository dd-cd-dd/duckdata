# Codes

Every code in the filings and what it means. The API publishes the lists, and `constants` holds them whole: `list`, `value`, `name`. Most coded keys also come with the name, in a column that ends in `_display`.

Counts by type over all years are the API's of 2026-12-31. Counts of other codes are of the filings for 1999 and 2016, read from the lake on 2027-01-01.

| `list` | Codes | Used by |
|---|---:|---|
| `filing/filingtypes` | 50 | `filings.filing_type` |
| `filing/lobbyingactivityissues` | 79 | `general_issue_code` |
| `filing/governmententities` | 257 | `government_entities[].id` |
| `general/countries` | 251 | `country`, `ppb_country` |
| `general/states` | 59 | `state`, `ppb_state` |
| `lobbyist/prefixes`, `lobbyist/suffixes` | 7, 23 | `prefix`, `suffix` |
| `contribution/itemtypes` | 5 | `contribution_type` |

The methods of expenses, the periods and the types of contribution reports have no list. They are below.

## Filing types

`filing_type` of `filings`. Registrations are `RR` (123,126) and their amendments `RA` (19,826). Of the other 48 codes the first character is the period, the next the kind, and a last `Y` says **no lobbying activity**:

| For | Report | Termination | Amendment | Amended termination |
|---|---:|---:|---:|---:|
| First quarter | `Q1` 308,801<br>`Q1Y` 43,204 | `1T` 9,685<br>`1TY` 11,143 | `1A` 16,499<br>`1AY` 1,511 | `1@` 686<br>`1@Y` 615 |
| Second quarter | `Q2` 314,510<br>`Q2Y` 41,858 | `2T` 9,454<br>`2TY` 8,050 | `2A` 15,245<br>`2AY` 1,433 | `2@` 721<br>`2@Y` 498 |
| Third quarter | `Q3` 313,059<br>`Q3Y` 44,059 | `3T` 8,698<br>`3TY` 7,327 | `3A` 12,898<br>`3AY` 1,308 | `3@` 593<br>`3@Y` 405 |
| Fourth quarter | `Q4` 283,819<br>`Q4Y` 41,790 | `4T` 13,646<br>`4TY` 8,982 | `4A` 13,095<br>`4AY` 1,374 | `4@` 1,089<br>`4@Y` 572 |
| Mid-year, to 2007 | `MM` 124,455<br>`MMY` 13,424 | `MT` 9,463<br>`MTY` 6,885 | `MA` 6,180<br>`MAY` 867 | `M@` 914<br>`M@Y` 801 |
| Year-end, to 2007 | `YY` 121,198<br>`YYY` 14,695 | `YT` 11,787<br>`YTY` 7,184 | `YA` 5,389<br>`YAY` 953 | `Y@` 1,235<br>`Y@Y` 775 |

- **`YY` is a year-end report with activity,** `YYY` one without. For "no activity" test the length, `length(filing_type) = 3`, not the last letter.
- **`MM` and `YY` mean two things.** In `filings` they are half-yearly activity reports of before 2008, in `contributions` the two halves of any year.
- **The House writes the same codes without the last `Y`,** and states no activity in `no_lobbying`.

| `filing_type` of `contributions` | Means | Reports for 2016 |
|---|---|---:|
| `MM` | January to June | 16,057 |
| `YY` | July to December | 15,661 |
| `MA` | Amendment, January to June | 856 |
| `YA` | Amendment, July to December | 555 |

`filer_type` is `lobbyist` (23,450 for 2016) or `organization` (9,679), which `filer_type_display` calls "Registrant".

## Periods

`filing_period` is `first_quarter` to `fourth_quarter`, `mid_year` or `year_end`. A registration has one too, that of the client's effective date and not of the day it was sent: of the 2,638 for 2016, 933 are of the first quarter.

## Expense methods

`expenses_method`, of organisations' reports since 2008. Who uses B or C must use it for the whole calendar year (guidance, section 6).

| Code | Means | Reports for 2016 | With an amount |
|---|---|---:|---:|
| `a` | By the definitions of the Lobbying Disclosure Act | 8,090 | 6,542 |
| `b` | By section 6033(b)(8) of the tax code: charities that report lobbying to the IRS | 1,040 | 827 |
| `c` | By section 162(e) of the tax code: lobbying costs that cannot be deducted | 1,442 | 1,360 |

One report has a capital `A`. Method A counts federal lobbying of covered officials. B and C take figures made for the tax return, and with them **state and grass-roots lobbying**, so amounts by different methods are not alike ([guidance](https://lobbyingdisclosure.house.gov/ldaguidance.pdf), section 6).

**Agencies and lobbyists are not alike either.** For the executive branch a filer by B or C must take the tax code's definition of a covered official, which fewer people meet. So there may be [fewer lobbyists and fewer contacts on the report](https://lobbyingdisclosure.house.gov/ldaguidance.pdf) (section 4). For Congress all three methods use the Act's definitions.

## Issue areas

`lobbying_activities[].general_issue_code`, 79 codes, the last added on [2009-09-22](https://lobbyingdisclosure.house.gov/092209_TARIssueCode.pdf): `TAR`. A filer picks as many as apply, none of them the main one, and near ones overlap: health is spread over `HCR`, `MMM`, `MED` and `PHA`. A code stands once at most on a filing, so these are counts of reports. `HOM` and `INT` do not occur for 1999.

| Code | Issue area | 1999 | 2016 | LD-1, 2016 |
|---|---|---:|---:|---:|
| `ACC` | Accounting | 36 | 228 | 16 |
| `ADV` | Advertising | 71 | 157 | 10 |
| `AER` | Aerospace | 207 | 534 | 44 |
| `AGR` | Agriculture | 940 | 2,881 | 106 |
| `ALC` | Alcohol and Drug Abuse | 154 | 301 | 22 |
| `ANI` | Animals | 118 | 446 | 28 |
| `APP` | Apparel/Clothing Industry/Textiles | 81 | 66 | 10 |
| `ART` | Arts/Entertainment | 189 | 249 | 19 |
| `AUT` | Automotive Industry | 140 | 507 | 34 |
| `AVI` | Aviation/Airlines/Airports | 657 | 1,860 | 76 |
| `BAN` | Banking | 833 | 1,835 | 82 |
| `BEV` | Beverage Industry | 80 | 185 | 8 |
| `BNK` | Bankruptcy | 429 | 233 | 17 |
| `BUD` | Budget/Appropriations | 3,652 | 13,611 | 430 |
| `CAW` | Clean Air and Water (quality) | 703 | 1,893 | 55 |
| `CDT` | Commodities (big ticket) | 42 | 177 | 8 |
| `CHM` | Chemicals/Chemical Industry | 143 | 636 | 37 |
| `CIV` | Civil Rights/Civil Liberties | 160 | 434 | 24 |
| `COM` | Communications/Broadcasting/Radio/TV | 475 | 1,132 | 62 |
| `CON` | Constitution | 86 | 200 | 6 |
| `CPI` | Computer Industry | 445 | 886 | 65 |
| `CPT` | Copyright/Patent/Trademark | 724 | 2,507 | 62 |
| `CSP` | Consumer Issues/Safety/Products | 410 | 1,614 | 84 |
| `DEF` | Defense | 2,120 | 5,830 | 301 |
| `DIS` | Disaster Planning/Emergencies | 185 | 542 | 37 |
| `DOC` | District of Columbia | 30 | 62 | 8 |
| `ECN` | Economics/Economic Development | 364 | 1,183 | 111 |
| `EDU` | Education | 996 | 3,952 | 182 |
| `ENG` | Energy/Nuclear | 1,125 | 5,496 | 215 |
| `ENV` | Environment/Superfund | 1,949 | 3,881 | 141 |
| `FAM` | Family issues/Abortion/Adoption | 127 | 277 | 14 |
| `FIN` | Financial Institutions/Investments/Securities | 687 | 3,500 | 164 |
| `FIR` | Firearms/Guns/Ammunition | 92 | 192 | 17 |
| `FOO` | Food Industry (safety, labeling, etc.) | 381 | 1,243 | 54 |
| `FOR` | Foreign Relations | 468 | 1,496 | 119 |
| `FUE` | Fuel/Gas/Oil | 299 | 788 | 38 |
| `GAM` | Gaming/Gambling/Casino | 177 | 403 | 12 |
| `GOV` | Government Issues | 871 | 2,463 | 209 |
| `HCR` | Health Issues | 2,491 | 10,307 | 572 |
| `HOM` | Homeland Security | 0 | 2,836 | 138 |
| `HOU` | Housing | 465 | 1,222 | 50 |
| `IMM` | Immigration | 387 | 1,754 | 62 |
| `IND` | Indian/Native American Affairs | 400 | 1,467 | 54 |
| `INS` | Insurance | 462 | 1,269 | 49 |
| `INT` | Intelligence | 0 | 457 | 25 |
| `LAW` | Law Enforcement/Crime/Criminal Justice | 504 | 1,498 | 84 |
| `LBR` | Labor Issues/Antitrust/Workplace | 966 | 3,136 | 101 |
| `MAN` | Manufacturing | 208 | 777 | 83 |
| `MAR` | Marine/Maritime/Boating/Fisheries | 479 | 1,225 | 56 |
| `MED` | Medical/Disease Research/Clinical Labs | 443 | 1,078 | 77 |
| `MIA` | Media (information/publishing) | 46 | 109 | 8 |
| `MMM` | Medicare/Medicaid | 1,369 | 5,327 | 245 |
| `MON` | Minting/Money/Gold Standard | 51 | 45 | 5 |
| `NAT` | Natural Resources | 748 | 2,845 | 122 |
| `PHA` | Pharmacy | 233 | 964 | 74 |
| `POS` | Postal | 210 | 410 | 12 |
| `REL` | Religion | 34 | 81 | 8 |
| `RES` | Real Estate/Land Use/Conservation | 261 | 618 | 52 |
| `RET` | Retirement | 289 | 1,047 | 36 |
| `ROD` | Roads/Highway | 199 | 432 | 20 |
| `RRR` | Railroads | 259 | 584 | 23 |
| `SCI` | Science/Technology | 563 | 1,618 | 91 |
| `SMB` | Small Business | 235 | 745 | 46 |
| `SPO` | Sports/Athletics | 55 | 218 | 21 |
| `TAR` | Tariff (miscellaneous tariff bills) | 0 | 286 | 6 |
| `TAX` | Taxation/Internal Revenue Code | 3,529 | 11,493 | 321 |
| `TEC` | Telecommunications | 1,197 | 2,421 | 126 |
| `TOB` | Tobacco | 279 | 342 | 15 |
| `TOR` | Torts | 200 | 307 | 6 |
| `TOU` | Travel/Tourism | 79 | 291 | 23 |
| `TRA` | Transportation | 1,647 | 5,970 | 224 |
| `TRD` | Trade (domestic/foreign) | 1,881 | 4,802 | 156 |
| `TRU` | Trucking/Shipping | 115 | 295 | 16 |
| `UNM` | Unemployment | 16 | 49 | 6 |
| `URB` | Urban Development/Municipalities | 229 | 643 | 41 |
| `UTI` | Utilities | 600 | 572 | 25 |
| `VET` | Veterans | 128 | 1,358 | 72 |
| `WAS` | Waste (hazardous/solid/interstate/nuclear) | 419 | 189 | 12 |
| `WEL` | Welfare | 181 | 169 | 12 |

All codes of both years are on the list.

- **`TAR` or `TRD`:** `TAR` is for bills that suspend or reduce a duty on single goods, `TRD` for trade at large ([notice](https://lobbyingdisclosure.house.gov/092209_TARIssueCode.pdf)).

## Houses and agencies

`government_entities[]` has an `id` and a `name` of a list of 257. The most named in activity reports:

| `id` | Name | Reports, 1999 | Reports, 2016 |
|---:|---|---:|---:|
| 2 | HOUSE OF REPRESENTATIVES | 19,715 | 54,697 |
| 1 | SENATE | 19,422 | 54,173 |
| 34 | Health & Human Services, Dept of (HHS) | 1,360 | 3,194 |
| 49 | Environmental Protection Agency (EPA) | 1,535 | 3,018 |
| 136 | Centers For Medicare and Medicaid Services (CMS) | 658 | 2,883 |
| 40 | Transportation, Dept of (DOT) | 1,415 | 2,746 |
| 12 | White House Office | 1,053 | 2,697 |
| 23 | Agriculture, Dept of (USDA) | 1,142 | 2,667 |
| 25 | Defense, Dept of (DOD) | 1,775 | 2,656 |
| 41 | Treasury, Dept of | 1,588 | 2,497 |
| 24 | Commerce, Dept of (DOC) | 1,581 | 2,296 |
| 18 | Office of Management & Budget (OMB) | 686 | 2,105 |
| 39 | State, Dept of (DOS) | 1,253 | 2,088 |
| 36 | Interior, Dept of (DOI) | 919 | 2,074 |
| 33 | Energy, Dept of | 1,195 | 2,021 |

- **Names are today's.** `136` is called Centers for Medicare and Medicaid Services on reports for 1999, though the agency got that name [in 2001](https://www.federalregister.gov/documents/2001/07/05/01-16800/centers-for-medicare-and-medicaid-services-statement-of-organization-functions-and-delegations-of).
- **A bureau stands beside its department:** contact with the FDA (`135`) may be under it, under `34`, or under both. `11` Executive Office of the President, `12` White House Office and `18` OMB are three entries.
- **Entries that are no agency:** `194` "PLEASE DO NOT USE THIS ONE", `195` "NONE", `300` "UNDETERMINED".
- **One body under two entries:** `86` Postal Rate Commission and `213` Postal Regulatory Commission; `203` OPIC and `301` its successor, the U.S. International Development Finance Corporation; `211` Access Board beside two entries with its full name, `199` and `227`.
- **The House's names differ:** `Agriculture - Dept of (USDA)` there is `Agriculture, Dept of (USDA)` here.

## Countries and states

- **Countries have two letters,** as ISO 3166. `00` is "* Undetermined". In a client or foreign entity of a filing an undetermined country is **blank**, with that name in `country_display`: 1,603 filings for 2016.
- **`registrant_country` and `registrant_ppb_country` are names,** not codes: `United States of America`.
- **The House's codes have three letters** and are [not ISO](../../house/lobbying_disclosures/codes.md#countries). Match by name.
- **States** are the 50, DC, five territories and three military post areas: `AA`, `AE`, `AP`.

## Contribution types

| `contribution_type` | Name | Means | Contributions, 2016 | Million dollars, as filed |
|---|---|---|---:|---:|
| `feca` | FECA | To a candidate, leadership PAC or party committee, under the Federal Election Campaign Act | 180,054 | 436.5 |
| `he` | Honorary Expenses | Event or gift that honours or recognises a covered official | 1,793 | 21.4 |
| `me` | Meeting Expenses | Meeting, retreat or conference held by or for covered officials | 332 | 2.9 |
| `ple` | Presidential Library Expenses | To a presidential library foundation | 41 | 2.9 |
| `pic` | Presidential Inaugural Committee | To an inaugural committee | 33 | 11.5 |

The sums count a gift as often as it is reported, and some [`feca` amounts are impossible](amounts.md#impossible-amounts).

## Prefixes and suffixes

Prefixes: `dr`, `mr`, `mrs`, `ms`, `mx`, `ptr`, `rev`. Suffixes: `jr`, `sr`, `i` to `v`, and degrees and titles, such as `esq`, `jd`, `md`, `phd`. Most lobbyists have neither.

```sql
-- what a code stands for
select list, value, name
from duckdata.raw.senate.lobbying_disclosures.constants
where value in ('TAR', '4@Y', 'feca')
qualify dd_sourced_at = max(dd_sourced_at) over (partition by list);
```
