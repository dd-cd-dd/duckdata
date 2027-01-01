# Offices, Senators and committees

Names as printed in Section B of the reports since April 2011, landing of 2027-01-01.

**The reports print no identifier of an office or a person.** Offices are names; the three letters in a [document number](accounts_and_categories.md#document-numbers) are the nearest to a code. For Senators the clean tables find the [Bioguide ID](#joining-to-other-data-on-senators).

## How an office is named

| Kind | Form | Notes |
|---|---|---|
| Senator | `SENATOR JOHN BOOZMAN` | First name first. Former Senators stay for two years, as late bills are paid: 117 names in the report to September 30, 2026 |
| Interns of a Senator | `INTERN COMPENSATION - BOOZMAN` | Since fiscal 2019. Surname, with an initial where two share it: `R SCOTT`, `T SCOTT`, `D GRAHAM` |
| Protection | `MEMBER PROTECTION - BOOZMAN` | Since fiscal 2026 |
| Leaders | `MAJORITY LEADER (R)`, `MINORITY WHIP (D)` | The post **and the party.** After a change of majority both parties' offices stand side by side, for their years |
| Vice President | `OFFICE OF THE VICE PRESIDENT (R) - VANCE` | |
| Former President pro tempore | `PRES PRO TEM EMERITUS (R)` | |
| Committee | `JUDICIARY S.RES. 94C (119TH)` | [Below](#committees) |
| National Security Working Group | `NATL SECURITY WORKING GRP-MAJ CO- CHAIR (REED)` | A name per Senator and post |
| Mail tables | `CAPITO MOORE`, `BLUNT ROCHESTER` | Surnames only, and not always as elsewhere: Section B has `SENATOR SHELLEY MOORE CAPITO` |

**Who won a seat in mid-year has less than a year's allotment.** Two Senators Graham are in the report to September 30, 2026: Lindsey, and Darline from the middle of 2026.

### Joining to other data on Senators

`bioguide_id` is in `accounts`, for a Senator's office and its accounts for interns and protection, in `mail_allocations`, and in `salaries` for a Senator's own pay. It joins [`senate.members` and `house.members`](../members/README.md), and the other House and Senate datasets. It is found by name among those who sat in the year of the money, or a year before; where the surname fits two and nothing tells them apart it is null. [How many have one](../../house/members/clean_tables.md#which-datasets-have-the-id). Party is not in the report; [the state follows from the allotment](#a-senators-state).

## The Senators' account

What Congress gave the whole account ([CRS R44399](https://www.everycrsreport.com/reports/R44399.html)):

| Fiscal year | $ million | Fiscal year | $ million |
|---|---:|---|---:|
| 2010 | 422.0 | 2021 | 461.0 |
| 2014 to 2017, each | 390.0 | 2022 | 486.3 |
| 2018 | 424.0 | 2023 | 512.0 |
| 2019 | 429.0 | 2024 | 552.6 |
| 2020 | 449.0 | 2025 | 607.4 |
| | | 2026 | 645.4 |

2027 was asked for at $733.1 million. Interns are in it: $5 million for 2019, $6 million for 2020 and 2021, $7 million since.

**Of a Senator's allotment for fiscal 2026** the report to September 30, 2026 shows, over 102 accounts:

| | $ |
|---|---:|
| Least, part of a year | 1,122,431 |
| Median | 4,420,183 |
| Most | 6,621,784 |
| Mean spent by September 30 | 4,207,972 |

- A full year is $4,296,524 (Delaware) to $6,621,784 (California): [by state](#a-senators-state).
- **More than 90% of it is pay,** and the median Senator spent 89% to 94% of the allotment in fiscal 2015 to 2025, says CRS. Late bills are still to come: take the report two years later for the final sum.
- **The employer's contributions are not in an allotment** but in the appropriation: 102 allotments make $470.1 million of $645.4 million; the committee reckoned with $165.3 million for contributions, and $7.0 million for interns ([S. Rept. 119-38](https://www.govinfo.gov/content/pkg/CRPT-119srpt38/html/CRPT-119srpt38.htm)). [Why](accounts_and_categories.md#agency-contributions).
- **What a Senator does not spend is not the Senator's to keep** or to carry over. It goes back to the Treasury after two years. Appropriations acts since 2016 put it to reducing the deficit (CRS).

### A Senator's state

The allotment goes by state, and **no two states have the same.** So `accounts.authorization_usd` tells the state, with the table of the Committee on Appropriations for the year. For fiscal 2026 that in [S. Rept. 119-38](https://www.govinfo.gov/content/pkg/CRPT-119srpt38/html/CRPT-119srpt38.htm) calls itself preliminary, yet 100 of the 102 accounts have exactly its figures, two for each state. The other two are of Senators who came in mid-year.

| State | $ | State | $ | State | $ |
|---|---:|---|---:|---|---:|
| Alabama | 4,452,685 | Louisiana | 4,351,726 | Ohio | 5,120,117 |
| Alaska | 4,420,183 | Maine | 4,315,824 | Oklahoma | 4,348,679 |
| Arizona | 4,674,030 | Maryland | 4,538,418 | Oregon | 4,359,050 |
| Arkansas | 4,337,087 | Massachusetts | 4,662,177 | Pennsylvania | 5,323,590 |
| California | 6,621,784 | Michigan | 4,996,900 | Rhode Island | 4,306,354 |
| Colorado | 4,463,868 | Minnesota | 4,457,177 | South Carolina | 4,446,918 |
| Connecticut | 4,326,682 | Mississippi | 4,334,518 | South Dakota | 4,320,265 |
| Delaware | 4,296,524 | Missouri | 4,565,900 | Tennessee | 4,665,643 |
| Florida | 6,175,958 | Montana | 4,329,999 | Texas | 6,557,223 |
| Georgia | 5,090,906 | Nebraska | 4,329,405 | Utah | 4,341,605 |
| Hawaii | 4,446,119 | Nevada | 4,345,201 | Vermont | 4,303,943 |
| Idaho | 4,334,036 | New Hampshire | 4,310,796 | Virginia | 4,764,147 |
| Illinois | 5,225,395 | New Jersey | 4,867,548 | Washington | 4,687,863 |
| Indiana | 4,559,824 | New Mexico | 4,333,716 | West Virginia | 4,313,374 |
| Iowa | 4,339,029 | New York | 5,974,903 | Wisconsin | 4,459,344 |
| Kansas | 4,336,671 | North Carolina | 5,102,075 | Wyoming | 4,320,809 |
| Kentucky | 4,346,605 | North Dakota | 4,318,550 |  |  |

Of it $677,100 is for legislative help, $129,284 to $449,243 for the office, and the rest for administrative and clerical help. Interns' money goes by state too, $64,300 to $101,300. Other years are in the committee's report on the Legislative Branch bill of that year (not compared).

**Interns:** $0.89 million to 459 people in October 2018 to March 2019, $3.75 million to 1,832 in April to September 2026. Other interns are paid from the Senator's own account or by committees: 2,271 payroll lines are titled `INTERN` in that report. [Pay](payees_and_pay.md#titles).

**Protection:** $750,000 a Senator for fiscal 2026. By September 30 79 of 102 offices had spent any: $10.7 million, $9.6 million of it in the last six months; $64.5 million was left.

## Committees

Each is an office by funding resolution. The letter is the period:

| Letter | Period | In the 119th Congress | All committees, $ |
|---|---|---|---:|
| B | March 1 to September 30, first year | S.Res. 94B, 2025 | 90,988,230 |
| C | The next fiscal year | S.Res. 94C, October 2025 to September 2026 | 155,979,823 |
| D | October 1 to February 28 | S.Res. 94D, 2026 to 2027 | 64,991,593 |

Sums from [S.Res. 94](https://www.govinfo.gov/content/pkg/BILLS-119sres94ats/html/BILLS-119sres94ats.htm), agreed to February 27, 2025.

| Congress | Resolution | Congress | Resolution |
|---|---|---|---|
| 110th, 111th | S.Res. 89, 73 | | |
| 112th | S.Res. 81 | 116th | S.Res. 70 |
| 113th | S.Res. 64, then 253 | 117th | S.Res. 70 |
| 114th | S.Res. 73 (the 111th had the same number) | 118th | S.Res. 59 |
| 115th | S.Res. 62 | 119th | S.Res. 94 |

- **A year of a committee is two or three resolutions.** Fiscal 2025 is 59D of the 118th and 94B of the 119th.
- **The resolution is in `accounts.funding_title`,** in many forms. Since April 2021 it stands alone, `S.RES. 94C (119TH)`. Before, the committee is put before it in short: `AGRICULTURE, NUTR & FOR S.RES.73C(111TH)`, `ARMED SERVICES - S.RES. 73C (111TH)`, `HOMELAND SEC.& GOV AFF. 81B (112TH)`. Take it apart with

  ```sql
  regexp_extract(funding_title, '(\d+) ?([A-D]) ?\((\d+)', ['resolution', 'period', 'congress'])
  ```

  which reads 2,665 of the 2,777 titles. The others are Ethics, by fiscal year, and 19 of Intelligence under Public Law 113-76.
- **In the report to March 31, 2021** the resolution is in `office_name` too, on 38 balance sheets: `ARMED SERVICES - S.RES. 70D(116TH)`. Group those by the words before it.
- **Names change:** `AGRICULTURE, NUTRITION & FORESTRY` became `... AND FORESTRY` in October 2023, and so with six others.
- **Appropriations** is under Salaries, officers and employees, **Ethics** by fiscal year (`COMMITTEE ON ETHICS - FY 2026`), the Joint Economic Committee an appropriation of its own.
- **Staff of both parties are in one office.** The report does not tell them apart. By an agreement of the leaders since the 112th Congress, described in S. Rept. 112-9, the minority has at least 40% of the money; Rule XXVII lets it ask for a third of that for staff ([CRS R43160](https://www.everycrsreport.com/reports/R43160.html)).
- **`SPECIAL RESERVES`** is a reserve for all, $14,946,800 in 94C and unspent.

Fiscal 2026, S.Res. 94C, to September 30, 2026:

| Committee | Allotted, $ | Spent, $ | Share |
|---|---:|---:|---:|
| Judiciary | 15,538,595 | 13,820,595 | 89% |
| Homeland Security and Governmental Affairs | 14,366,379 | 11,947,314 | 83% |
| Health, Education, Labor, and Pensions | 13,314,904 | 10,644,009 | 80% |
| Finance | 13,094,954 | 11,042,463 | 84% |
| Commerce, Science and Transportation | 10,730,903 | 9,927,830 | 93% |
| Armed Services | 10,444,856 | 9,225,078 | 88% |
| Foreign Relations | 10,402,781 | 9,278,761 | 89% |
| Intelligence | 9,019,709 | 8,953,613 | 99% |
| Banking, Housing and Urban Affairs | 8,813,681 | 7,067,802 | 80% |
| Budget | 7,937,962 | 5,453,438 | 69% |
| Agriculture, Nutrition and Forestry | 7,654,174 | 6,275,294 | 82% |
| Energy and Natural Resources | 7,533,571 | 5,815,436 | 77% |
| Environment and Public Works | 7,040,996 | 6,180,434 | 88% |
| Small Business and Entrepreneurship | 4,748,413 | 4,280,318 | 90% |
| Veterans' Affairs | 4,583,876 | 4,272,056 | 93% |
| Rules and Administration | 4,035,660 | 3,692,360 | 91% |
| Special Committee on Aging | 3,532,620 | 2,917,431 | 83% |
| Indian Affairs | 3,185,791 | 2,511,729 | 79% |

## Officers and shared accounts

The Secretary and the Sergeant at Arms each have two places: pay under 0110, everything else under 0126 and 0127. The Sergeant at Arms buys for all: computers, telephones, home state offices, security. Under Miscellaneous items stand accounts that are no office: child care center, consultants, foreign travel, postage, mobile devices, reception of foreign dignitaries, reserve for contingencies, resolution and reorganization reserve, federal employees' compensation.

## Other datasets

| Dataset | What they share | How to join |
|---|---|---|
| [House Statement of Disbursements](../../house/disbursements/README.md) | The House's counterpart: quarterly, with CSVs and vendor codes. Payees who sell to both | By normalised payee name. Do not add pay: the House's year of a Member is January to January. [Differences](coverage_and_comparability.md#against-the-house) |
| [Lobbying Disclosure Act filings](../lobbying_disclosures/README.md) | Former staff who lobby say so in `covered position` | By name of a person and title; payroll lines date the job to a half-year |
| [Members of Congress](../members/README.md) | Senators, terms, committees | `bioguide_id` |
| [Senate financial disclosures](../financial_disclosures/README.md) | Senators and candidates | `bioguide_id` |
| [Gift rule travel](../gift_travel/README.md) | Journeys paid by others, which this report does not have | `member_bioguide_id` there, then traveller and dates |
| Foreign travel in the Congressional Record | Journeys abroad, by committee and quarter. Here only the small `FOREIGN TRAVEL` account | By committee and quarter |
| [Federal awards](https://www.usaspending.gov/) | Nothing directly: the Senate does not report there (unverified) | Vendor name |
