# Codes

Every code in the forms, what it means and how often it occurs in the crawl of 2026-12-31. The House publishes no code list for its XML: names are those of [LDA.gov's constants](https://lda.gov/api/redoc/v1/), which take the same codes, unless marked otherwise.

## Report types

`report_type` of `reports`. The first character is the quarter; on half-yearly reports of before 2008 it is `M` for mid-year or `Y` for year-end.

| Code | Means | Reports | For years |
|---|---|---:|---|
| `1@` | 1st Quarter - Termination Amendment | 582 | 2008 to 2026 |
| `1A` | 1st Quarter - Amendment | 12,918 | 2008 to 2026 |
| `1T` | 1st Quarter - Termination | 14,286 | 2009 to 2026 |
| `2@` | 2nd Quarter - Termination Amendment | 530 | 2009 to 2026 |
| `2A` | 2nd Quarter - Amendment | 11,305 | 2008 to 2026 |
| `2T` | 2nd Quarter - Termination | 11,153 | 2009 to 2026 |
| `3@` | 3rd Quarter - Termination Amendment | 539 | 2008 to 2026 |
| `3A` | 3rd Quarter - Amendment | 10,918 | 2008 to 2026 |
| `3T` | 3rd Quarter - Termination | 11,401 | 2009 to 2026 |
| `4@` | 4th Quarter - Termination Amendment | 755 | 2009 to 2026 |
| `4A` | 4th Quarter - Amendment | 11,288 | 2008 to 2026 |
| `4T` | 4th Quarter - Termination | 16,679 | 2009 to 2026 |
| `M@` | Mid-Year Termination Amendment | 1 | 2007 |
| `MA` | Mid-Year Amendment | 11 | 2004 to 2007 |
| `MM` | Mid-Year Report | 7 | 2003 to 2007 |
| `MT` | Mid-Year Termination | 1 | 2006 |
| `Q1` | 1st Quarter - Report | 261,879 | 2008 to 2026 |
| `Q2` | 2nd Quarter - Report | 242,856 | 2008 to 2026 |
| `Q3` | 3rd Quarter - Report | 268,507 | 2008 to 2026 |
| `Q4` | 4th Quarter - Report | 255,239 | 2008 to 2026 |
| `Y@` | Year-End Termination Amendment | 5 | 2004 to 2007 |
| `YA` | Year-End Amendment | 7 | 2004 to 2007 |
| `YT` | Year-End Termination | 3 | 2005 to 2007 |
| `YY` | Year-End Report | 3 | 2005 to 2007 |

**No activity is not in the code here.** LDA.gov adds a `Y` for it (`Q3Y`, `3TY`); the House states it in `no_lobbying`.

`report_type` of `contribution_reports` is `MM` for January to June and `YY` for July to December. An amendment has the same code, and `amendment` is `True` (`true` to the end of 2018): 329,330 `MM` reports, 15,210 `MM` amendments, 308,455 `YY` reports, 11,659 `YY` amendments.

## Registration types

| `report_type` | `reg_type` | Means | Registrations | For years |
|---|---|---|---:|---|
| `RA` | `3` | Amendment of a registration | 9,477 | 2002 to 2026 |
| `RR` | `1` | New registrant, with its first client | 377 | 2009 to 2015 |
| `RR` | `2` | New client of an existing registrant | 57,626 | 2002 to 2026 |
| `RR` | `3` | A pair the form does not explain | 1 | 2011 to 2011 |

## Expense methods

`expenses_method`, of organisations' reports. On firms' it is blank, or by mistake `N/A` (622 reports), a letter (35) or `0` (27). Whoever uses B or C must use it for the whole calendar year (guidance, section 6).

| Code | Means | Reports | With an amount |
|---|---|---:|---:|
| `A` | Amounts by the definitions of the Lobbying Disclosure Act | 126,559 | 104,479 |
| `B` | Amounts by section 6033(b)(8) of the tax code: charities that report lobbying to the IRS | 13,627 | 10,971 |
| `C` | Amounts by section 162(e) of the tax code: lobbying costs that cannot be deducted | 19,688 | 18,478 |

Method A counts federal lobbying of covered officials. B and C take figures an organisation already computes for its taxes, and with them **state lobbying, grass-roots lobbying and, by C, other executive branch contacts**, so amounts by different methods are not alike.

## Issue areas

`alis[].issue_area_code` of `reports` and `alis` of `registrations`. 79 codes, the last added on [2009-09-22](https://lobbyingdisclosure.house.gov/092209_TARIssueCode.pdf): `TAR`. A filer picks as many as apply; there is no main one. The codes are the filer's choice, and near ones overlap: health is spread over `HCR`, `MMM`, `MED` and `PHA`.

| Code | Issue area | LD-2 reports | LD-1 |
|---|---|---:|---:|
| `ACC` | Accounting | 3,741 | 301 |
| `ADV` | Advertising | 2,366 | 148 |
| `AER` | Aerospace | 9,350 | 1,043 |
| `AGR` | Agriculture | 53,944 | 2,735 |
| `ALC` | Alcohol and Drug Abuse | 3,861 | 314 |
| `ANI` | Animals | 7,753 | 479 |
| `APP` | Apparel/Clothing Industry/Textiles | 1,289 | 158 |
| `ART` | Arts/Entertainment | 3,909 | 302 |
| `AUT` | Automotive Industry | 9,346 | 600 |
| `AVI` | Aviation/Airlines/Airports | 25,680 | 1,612 |
| `BAN` | Banking | 31,545 | 1,874 |
| `BEV` | Beverage Industry | 2,744 | 192 |
| `BNK` | Bankruptcy | 2,070 | 116 |
| `BUD` | Budget/Appropriations | 237,645 | 11,250 |
| `CAW` | Clean Air and Water (quality) | 24,852 | 1,172 |
| `CDT` | Commodities (big ticket) | 2,424 | 170 |
| `CHM` | Chemicals/Chemical Industry | 8,625 | 516 |
| `CIV` | Civil Rights/Civil Liberties | 9,398 | 782 |
| `COM` | Communications/Broadcasting/Radio/TV | 15,672 | 863 |
| `CON` | Constitution | 3,002 | 237 |
| `CPI` | Computer Industry | 17,110 | 1,424 |
| `CPT` | Copyright/Patent/Trademark | 28,188 | 1,013 |
| `CSP` | Consumer Issues/Safety/Products | 24,813 | 1,401 |
| `DEF` | Defense | 106,904 | 7,673 |
| `DIS` | Disaster Planning/Emergencies | 14,379 | 994 |
| `DOC` | District of Columbia | 792 | 61 |
| `ECN` | Economics/Economic Development | 20,368 | 2,028 |
| `EDU` | Education | 59,963 | 3,362 |
| `ENG` | Energy/Nuclear | 83,925 | 5,524 |
| `ENV` | Environment/Superfund | 61,357 | 3,346 |
| `FAM` | Family issues/Abortion/Adoption | 4,241 | 321 |
| `FIN` | Financial Institutions/Investments/Securities | 53,851 | 3,393 |
| `FIR` | Firearms/Guns/Ammunition | 3,206 | 233 |
| `FOO` | Food Industry (safety, labeling, etc.) | 15,863 | 951 |
| `FOR` | Foreign Relations | 22,947 | 1,889 |
| `FUE` | Fuel/Gas/Oil | 11,286 | 901 |
| `GAM` | Gaming/Gambling/Casino | 5,588 | 313 |
| `GOV` | Government Issues | 39,872 | 3,562 |
| `HCR` | Health Issues | 169,866 | 11,037 |
| `HOM` | Homeland Security | 39,803 | 2,245 |
| `HOU` | Housing | 22,716 | 1,483 |
| `IMM` | Immigration | 32,684 | 1,392 |
| `IND` | Indian/Native American Affairs | 19,349 | 989 |
| `INS` | Insurance | 19,613 | 1,037 |
| `INT` | Intelligence | 6,143 | 470 |
| `LAW` | Law Enforcement/Crime/Criminal Justice | 23,701 | 1,582 |
| `LBR` | Labor Issues/Antitrust/Workplace | 47,047 | 2,102 |
| `MAN` | Manufacturing | 18,641 | 2,253 |
| `MAR` | Marine/Maritime/Boating/Fisheries | 19,313 | 1,081 |
| `MED` | Medical/Disease Research/Clinical Labs | 16,169 | 1,457 |
| `MIA` | Media (information/publishing) | 2,150 | 227 |
| `MMM` | Medicare/Medicaid | 83,066 | 4,194 |
| `MON` | Minting/Money/Gold Standard | 629 | 53 |
| `NAT` | Natural Resources | 44,613 | 2,695 |
| `PHA` | Pharmacy | 15,489 | 1,124 |
| `POS` | Postal | 6,049 | 223 |
| `REL` | Religion | 1,021 | 118 |
| `RES` | Real Estate/Land Use/Conservation | 9,128 | 898 |
| `RET` | Retirement | 14,959 | 501 |
| `ROD` | Roads/Highway | 6,531 | 527 |
| `RRR` | Railroads | 7,936 | 404 |
| `SCI` | Science/Technology | 32,967 | 3,053 |
| `SMB` | Small Business | 15,190 | 1,076 |
| `SPO` | Sports/Athletics | 4,258 | 362 |
| `TAR` | Tariff (miscellaneous tariff bills) | 7,999 | 712 |
| `TAX` | Taxation/Internal Revenue Code | 168,673 | 6,781 |
| `TEC` | Telecommunications | 39,783 | 2,166 |
| `TOB` | Tobacco | 6,009 | 257 |
| `TOR` | Torts | 3,985 | 103 |
| `TOU` | Travel/Tourism | 5,376 | 501 |
| `TRA` | Transportation | 94,668 | 4,769 |
| `TRD` | Trade (domestic/foreign) | 82,122 | 4,843 |
| `TRU` | Trucking/Shipping | 4,530 | 325 |
| `UNM` | Unemployment | 1,378 | 116 |
| `URB` | Urban Development/Municipalities | 11,652 | 861 |
| `UTI` | Utilities | 8,891 | 630 |
| `VET` | Veterans | 20,854 | 1,267 |
| `WAS` | Waste (hazardous/solid/interstate/nuclear) | 3,032 | 264 |
| `WEL` | Welfare | 2,981 | 243 |

No other code occurs. 158,239 reports have a page without a code, mostly for no activity.

## Contribution types

| `type` | Means | Contributions | Million dollars, as filed |
|---|---|---:|---:|
| `FECA` | Contribution under the Federal Election Campaign Act: to a candidate, leadership PAC or party committee | 3,091,256 | 6,699.3 |
| `Honorary Expenses` | Event or gift that honours or recognises a covered official | 28,601 | 493.9 |
| `Meeting Expenses` | Meeting, retreat or conference held by or for covered officials | 4,988 | 42.3 |
| `Presidential Library Expenses` | To a presidential library foundation | 735 | 143.3 |
| `Presidential Inaugural Comm` | To a presidential inaugural committee | 444 | 115.9 |

The sums count a gift as often as it is reported: [contributions repeat](amounts.md#contributions-repeat).

The names are the House's; the clean tables have LDA.gov's code and name for them, `feca`, `he`, `me`, `ple`, `pic`. The type is the filer's choice too: what looks like one gift of $50,000,000 to a library foundation is `FECA` on one report and `Presidential Library Expenses` on another.

## Houses and agencies

The clean tables have LDA.gov's number and name for each: `1` is `SENATE`, `2` `HOUSE OF REPRESENTATIVES`, and the House's own name is in `entity_name_as_published`. What follows are the House's.

The names most often in `alis[].federal_agencies`, of 278 ([how to split it](reading_the_fields.md#federal_agencies)):

| Name | Issues |
|---|---:|
| `U.S. HOUSE OF REPRESENTATIVES` | 1,983,753 |
| `U.S. SENATE` | 1,962,399 |
| `White House Office` | 110,660 |
| `Health & Human Services - Dept of (HHS)` | 100,469 |
| `Agriculture - Dept of (USDA)` | 82,962 |
| `Environmental Protection Agency (EPA)` | 77,629 |
| `Treasury - Dept of` | 76,258 |
| `Commerce - Dept of (DOC)` | 75,523 |
| `Transportation - Dept of (DOT)` | 74,114 |
| `Defense - Dept of (DOD)` | 70,239 |
| `Centers For Medicare and Medicaid Services (CMS)` | 65,485 |
| `Energy - Dept of` | 64,422 |
| `Executive Office of the President (EOP)` | 62,309 |
| `State - Dept of (DOS)` | 50,876 |
| `Interior - Dept of (DOI)` | 50,686 |

`Executive Office of the President (EOP)`, `White House Office` and `Office of Management & Budget (OMB)` are three entries, and a bureau stands beside its department: contact with the FDA may be under it, under `Health & Human Services`, or under both.

## Countries

Three letters, mostly those of the International Olympic Committee and not of ISO 3166: `GER`, `SUI`, `NED`, `DEN`. A join on ISO codes loses these. That the list is the Committee's is inference: some entries, such as `CAY` and `IVB`, fit it, others (`GBR`, `USA`) fit both. Foreign entities on registrations are most often of:

`GBR` 820, `CAN` 561, `GER` 502, `JPN` 385, `CHN` 380, `SUI` 355, `NED` 322, `FRA` 308, `KOR` 241, `CAY` 208, `ISR` 195, `AUS` 188, `LUX` 180, `DEN` 178, `IRL` 168.
