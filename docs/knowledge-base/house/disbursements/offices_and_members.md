# Offices and Members

How an office is named and coded, which codes are Members, and what joins to other data. Counts are of `DETAIL` rows landed 2026-12-31.

## How an office is named

`organization` is a budget year and a name: `2026 HON. LORI TRAHAN`, `FISCAL YEAR 2026 CLERK OF THE HOUSE`.

| Form | Budget year | Who |
|---|---|---|
| `yyyy NAME` | Legislative: January 3 to January 2 | Members, leadership, caucuses, all committees but Appropriations and Joint Taxation |
| `FISCAL YEAR yyyy NAME` | Fiscal: October 1 to September 30 | Officers, House-wide accounts, Appropriations, Joint Taxation, Attending Physician |

From 2022 Q4 `fiscal_year_or_legislative_year` says it outright: `LY2026`, `FY2026`. The two never disagree, but a few offices written `yyyy NAME` are fiscal (`2026 OFFICIAL MAIL`, `2023 LOGISTICS`), so read the kind of year from the column. The House's [details page](https://www.house.gov/the-house-explained/open-government/statement-of-disbursements/details) still puts leadership on the fiscal year; the files have it on the legislative one.

The same office appears once per budget year: in 2026 Q3, `2024`, `2025` and `2026 HON. ...` are three organizations of one Member.

| What to select | How, from 2022 Q4 | Before |
|---|---|---|
| Members' offices | `organization_code` of two letters and two digits | `organization` like `% HON. %`, without the caucuses |
| Spending from a Member's allowance | and `program = 'OFFICIAL EXPENSES OF MEMBERS'` | the same |
| Committees | `10%`, and `11AP000` | by name |
| Leadership | `21%` | by name |

There are 441 to 448 Member names a quarter for 441 seats (435, five Delegates and the Resident Commissioner): a Member who left and the successor both appear, and the predecessor for some years after.

## Office codes

`organization_code` is null before 2022 Q4 and blank on 5% of lines after: House-wide accounts such as government contributions. It is the payroll department code ([slides](https://usgpo.github.io/innovation/resources/CDTF20220929/SOD-Additional-Fields-September-29-2022.pptx)). The shapes are read from the data; no list is published.

| Shape | Example | What |
|---|---|---|
| State, district, three letters | `MA03TRL` | A Member. The [district can be an old one](#the-district-in-a-code-can-be-out-of-date). Then the first two letters of the surname and the first of the first name (`TR`ahan, `L`ori). `00` is an at-large seat, Delegate or the Resident Commissioner. 704 codes |
| State, district, `V` and a year | `FL01V25` | A seat while vacant: `HON. 1ST DISTRICT OF FLORIDA`. 7 codes |
| `AACM` and three letters | `AACMRSC` | A caucus. 16 codes |
| Two digits first | `10AG000` | Committees `10`, `11`; leadership `21`; CAO `30`; Clerk `40`; Sergeant at Arms `50`; others `60` to `90` |
| `CONGRESSIO`, `SUSTAINABL` | | Caucuses' names cut short, 29 lines |

A name is not stable under a code: `30AO302` is Human Resources and then Sergeant at Arms, committees are renamed with each majority, the Oversight Committee has three spellings. Nor does a code always mean one body: `AACMCHC` is the Hispanic Caucus and, from 2025 Q2, also the Labor Caucus, which had `AACMLAC` in 2025 Q1.

All codes that are not Members or caucuses, 2022 Q4 to 2026 Q3:

| `organization_code` | Office, most used name | Year | $ million | Quarters |
|---|---|---|---:|---|
| `10AG000` | COMMITTEE ON AGRICULTURE | LY | 26.4 | all |
| `10BA000` | COMMITTEE ON FINANCIAL SERVICES | LY | 38.4 | all |
| `10BU000` | COMMITTEE ON BUDGET | LY | 22.2 | all |
| `10CC000` | SELECT COMM - CLIMATE CRISIS | LY | 0.6 | 2022Q4 to 2023Q2 |
| `10CM000` | COMMITTEE ON ENERGY & COMMERCE | LY | 48.9 | all |
| `10CM999` | COMM ON ENERGY & COMMERCE-MIN | LY | 3.7 | 2026Q1 to 2026Q3 |
| `10ED000` | SELECT COMM - ECON DISPARITY | LY | 0.7 | 2022Q4 to 2024Q3 |
| `10EE000` | COMMITTEE ON EDUCATION AND WORKFORCE | LY | 36.3 | all |
| `10GO000` | COMMITTEE ON OVERSIGHT AND ACCOUNTABILITY | LY | 57.0 | all |
| `10HC006` | GENERAL ADMIN - SPEC & SELECT | LY | 0.0 | 2024Q4 to 2026Q3 |
| `10HM000` | HOMELAND SECURITY | LY | 34.4 | all |
| `10HO000` | HOUSE ADMINISTRATION | LY | 29.2 | all |
| `10IR000` | COMMITTEE ON FOREIGN AFFAIRS | LY | 43.0 | all |
| `10IT000` | INTELLIGENCE | LY | 34.7 | all |
| `10JN000` | SELECT COMM ON JANUARY 6TH | LY | 6.5 | 2022Q4 to 2023Q2 |
| `10JU000` | COMMITTEE ON JUDICIARY | LY | 49.4 | all |
| `10MD000` | SELECT COMM - MODERNIZATION | LY | 0.3 | 2022Q4 to 2025Q2 |
| `10NS000` | ARMED SERVICES COMMITTEE | LY | 42.9 | all |
| `10RE000` | COMMITTEE ON NATURAL RESOURCES | LY | 32.7 | all |
| `10RU000` | COMMITTEE ON RULES | LY | 15.3 | all |
| `10SM000` | COMMITTEE ON SMALL BUSINESS | LY | 14.1 | all |
| `10SO000` | COMMITTEE ON ETHICS | LY | 17.3 | all |
| `10SY000` | COMM ON SCIENCE SPACE&TECH | LY | 26.6 | all |
| `10TF000` | TASK FORCE | LY | 1.6 | 2024Q3 to 2025Q4 |
| `10TI000` | TRANSPORTATION-INFRASTRUCTURE | LY | 42.5 | all |
| `10US000` | SELECT COMMITTEE COMPETITION US AND CHINA | LY | 17.0 | 2023Q1 to 2026Q3 |
| `10VR000` | COMMITTEE ON VETERANS AFFAIRS | LY | 22.6 | all |
| `10WM000` | COMMITTEE ON WAYS AND MEANS | LY | 48.0 | all |
| `11AP000` | COMMITTEE ON APPROPRIATIONS | FY | 101.8 | all |
| `21DA001` | DEMOCRATIC CAUCUS | LY | 12.0 | all |
| `21ML001` | OFFICE OF THE MAJORITY LEADER | LY | 1.1 | 2022Q4 to 2024Q3 |
| `21ML202` | OFFICE OF THE MAJORITY LEADER | LY | 13.3 | 2023Q1 to 2026Q3 |
| `21MW001` | OFFICE OF THE MAJORITY WHIP | LY | 0.6 | 2022Q4 to 2024Q2 |
| `21MW202` | OFFICE OF THE MAJORITY WHIP | LY | 11.2 | 2023Q1 to 2026Q3 |
| `21NL001` | OFFICE OF THE MINORITY LEADER | LY | 1.7 | 2022Q4 to 2024Q3 |
| `21NL202` | OFFICE OF THE MINORITY LEADER | LY | 33.7 | 2023Q1 to 2026Q3 |
| `21NW001` | OFFICE OF THE MINORITY WHIP | LY | 0.8 | 2022Q4 to 2025Q3 |
| `21NW202` | OFFICE OF THE MINORITY WHIP | LY | 10.5 | 2023Q1 to 2026Q3 |
| `21RC001` | REPUBLICAN CONFERENCE | LY | 10.7 | all |
| `21SH001` | OFFICE OF THE SPEAKER | LY | 3.2 | 2022Q4 to 2023Q4 |
| `21SH202` | OFFICE OF THE SPEAKER | LY | 7.2 | 2023Q1 to 2024Q3 |
| `21SH203` | OFFICE OF THE SPEAKER | LY | 25.4 | 2023Q4 to 2026Q3 |
| `30AO000` | CHIEF ADMIN OFCR OF THE HOUSE | FY | 790.4 | all |
| `30AO001` | CAO IMMEDIATE OFFICE | FY | 3.3 | all |
| `30AO005` | ENTERPRISE APPLICATIONS | FY | 10.2 | all |
| `30AO007` | OFFICE OF EMPLOYEE ADVOCACY | FY | 0.0 | 2025Q3 to 2025Q4 |
| `30AO011` | TRANSITION AIDES | FY | 1.3 | 2022Q4 to 2025Q1 |
| `30AO101` | HIR IMMEDIATE OFFICE | FY | 2.9 | 2025Q3 to 2026Q3 |
| `30AO106` | NETWORK ENGINEERING & OPS | FY | 3.2 | all |
| `30AO107` | IT CUSTOMER SOLUTIONS | FY | 3.9 | all |
| `30AO109` | ENTERPRISE OPERATIONS | FY | 0.3 | 2025Q2 to 2026Q2 |
| `30AO113` | HOUSE WEB SERVICES | FY | 4.5 | all |
| `30AO115` | ENTERPRISE INFRASTRUCTURE | FY | 5.8 | all |
| `30AO117` | NET EXPENSES TELECOMMUNICATION | FY | 50.7 | all |
| `30AO118` | CYBERSECURITY | FY | 46.0 | all |
| `30AO119` | ENTERPRISE ARCHITECTURE | FY | 4.2 | 2022Q4 to 2026Q1 |
| `30AO121` | DIGITAL SRVC AND INNOVATIONLAB | FY | 0.8 | 2023Q3 to 2026Q3 |
| `30AO201` | CUSTOMER EXPERIENCE CENTER IO | FY | 3.0 | all |
| `30AO203` | HOUSE CREATIVE SERVICES | FY | 0.1 | all |
| `30AO301` | OFFICE OF EMPLOYEE ASSISTANCE | FY | 0.3 | 2022Q4 to 2024Q4 |
| `30AO302` | HUMAN RESOURCES | FY | 0.4 | 2022Q4 to 2026Q1 |
| `30AO510` | HOUSE RECORDING STUDIO | FY | 9.7 | all |
| `30AO610` | LGTCS & SUPP IMMEDIATE OFFICE | FY | 6.8 | all |
| `30AO613` | NET EXP OF EQUIP | FY | 21.6 | all |
| `30AO620` | SERVICE MANAGEMENT | FY | 3.7 | all |
| `30AO650` | FURNISHINGS | FY | 3.4 | all |
| `30AO660` | ASSET MANAGEMENT | FY | 1.6 | all |
| `30AO661` | CAO MEMBER EQUIPMENT PROGRAM | FY | 5.6 | all |
| `30AO680` | OFFICE DESIGN & MOVE SERVICES | FY | 3.7 | all |
| `30AO685` | FURNITURE RESOURCE MANAGEMENT | FY | 1.6 | 2023Q2 to 2026Q3 |
| `30AO690` | LOGISTICS | FY | 8.1 | all |
| `30AO699` | COMMITTEE RENOVATION PROJECT | FY | 22.4 | all |
| `30AO701` | OFFICE OF EMPLOYEE ASSISTANCE | FY | 0.3 | 2025Q1 to 2026Q1 |
| `30AO702` | HOUSE HUMAN CAPITAL IO | FY | 0.1 | 2026Q1 to 2026Q2 |
| `30AO801` | ACQUISITIONS | FY | 17.8 | all |
| `30AO802` | OFFICE SUPPLY AND GIFT SHOP | FY | 0.0 | 2022Q4 to 2024Q4 |
| `30AO901` | FINANCE IMMEDIATE OFFICE | FY | 2.9 | all |
| `30AO904` | ASSET MANAGEMENT | FY | 0.0 | 2024Q4 to 2026Q2 |
| `30AOB01` | LIFE CYCLE REPLACEMENT | FY | 22.8 | 2023Q3 to 2026Q3 |
| `30BCDRE` | LIFE CYCLE REPLACEMENT | FY | 5.2 | 2022Q4 to 2023Q2 |
| `30CK000` | HOUSE CHILD CARE CENTER | FY | 16.9 | all |
| `30ESSJ6` | ESSJ6 SUPPLEMENTAL PL 117-31 | FY | 0.1 | 2022Q4 to 2023Q1 |
| `30HCCCR` | HOUSE CHILD CARE CTR RENOV | FY | 0.0 | 2023Q3 to 2024Q1 |
| `30SCAMP` | SUMMER CAMP | FY | 0.1 | 2023Q3 to 2026Q3 |
| `30SR000` | STATIONERY | FY | 20.7 | all |
| `40CL000` | CLERK OF THE HOUSE | FY | 155.0 | all |
| `50SG000` | SERGEANT AT ARMS | FY | 137.4 | all |
| `60CC000` | NEW MEMBER ORIENTATION | FY | 2.5 | 2022Q4 to 2025Q4 |
| `70DR000` | OFFICE OF ATTENDING PHYSICIAN | FY | 19.7 | all |
| `70JT000` | JOINT COMMMITTEE ON TAXATION | FY | 53.1 | all |
| `80PAYRO` | PAYROLL CONTRIBUTIONS/DEDUCTS | FY | 0.0 | 2025Q4 |
| `90DI000` | DIVERSITY & INCLUSION | FY | 3.2 | 2022Q4 to 2024Q3 |
| `90GC000` | OFFICE OF GENERAL COUNSEL | FY | 6.9 | all |
| `90IA000` | INTERPARLIAMENTARY AFFAIRS | FY | 3.5 | all |
| `90IG000` | OFFICE OF INSPECTOR GENERAL | FY | 19.0 | all |
| `90LG000` | LEGISLATIVE COUNSEL | FY | 58.6 | all |
| `90LR000` | LAW REVISION COUNSEL | FY | 14.2 | all |
| `90OTTA1` | TECHNICAL ASSISTANTS | FY | 3.3 | all |
| `90PL000` | OFFICE OF THE PARLIAMENTARIAN | FY | 6.5 | all |
| `90PL001` | COMPILATION OF PRECEDENTS | FY | 1.5 | all |
| `90WB000` | WHISTLEBLOWER OMBUDS | FY | 3.5 | all |
| `AACMAPA` | ASIAN PACIFIC AMERICAN CAUCUS | LY | 1.2 | all |
| `AACMBDC` | BLUE DOG COALITION | LY | 0.0 | 2022Q4 to 2023Q1 |
| `AACMCBC` | CONGRESSIONAL BLACK CAUCUS | LY | 2.4 | all |
| `AACMCEC` | EQUALITY CAUCUS | LY | 1.0 | all |
| `AACMCHC` | CONGRESSIONAL HISPANIC CAUCUS | LY | 1.9 | all |
| `AACMCPC` | CONGRESSIONAL PROGRESSIVE CAUCUS | LY | 1.9 | 2023Q1 to 2026Q3 |
| `AACMDWC` | DEMOCRATIC WOMENS CAUCUS | LY | 1.6 | 2023Q1 to 2026Q3 |
| `AACMLAC` | CONGRESSIONAL LABOR CAUCUS | LY | 0.0 | 2025Q1 |
| `AACMMSC` | REPUBLICAN MAIN STREET CAUCUS | LY | 0.8 | 2023Q1 to 2026Q3 |
| `AACMNDC` | NEW DEMOCRAT COALITION | LY | 2.6 | all |
| `AACMPCC` | CONGRESSIONAL PROCHOICE CAUCUS | LY | 0.6 | 2023Q4 to 2026Q3 |
| `AACMPSC` | PROBLEM SOLVERS CAUCUS | LY | 1.0 | all |
| `AACMRSC` | REPUBLICAN STUDY COMMITTEE | LY | 5.3 | all |
| `AACMSEE` | SUSTAINABLE ENERGY & ENVIRONMENT | LY | 0.8 | 2023Q1 to 2026Q3 |
| `AACMVAT` | VALUE ACTIONS TEAM | LY | 1.0 | all |
| `AACMWES` | CONGRESSIONAL WESTERN CAUCUS | LY | 2.2 | all |
| `AAHC001` | OTHER ADMINISTRATION | LY | 3.6 | all |

## The district in a code can be out of date

**Do not read a Member's district off the code before 2025 Q3.** New Members get the right one, but a code was not changed when the district was: Pete Sessions is `TX32SEP` until 2025 Q2, for a seat he lost in the 2018 election, while he sits for TX-17. In 2025 Q3 the House corrected 48 codes at once, on the lines of every budget year posted from then on.

Codes of sitting Members compared with the state and district that the same quarter's book prints in its [allowance table](printed_book.md#members-allowances):

| Quarters | Codes with another district than the book's |
|---|---|
| 2022 Q4 | 34 of 447 |
| 2023 Q1 to Q4 | 57 or 58 of about 441: the lines drawn after the 2020 census, in force since January 2023, came on top |
| 2024 | 56 |
| 2025 Q1 and Q2 | 47 |
| 2025 Q3 to 2026 Q3 | None, but Eric Swalwell, right as `CA14SWE` from 2025 Q3 to 2026 Q2, is `CA15SWE` again in 2026 Q3 |

An old code can even point at another Member's seat: `CA12PEN` is Nancy Pelosi, of CA-11 since 2023, when CA-12 was Barbara Lee's, whose code is `CA13LEB`.

What follows:

- The code identifies an office within a few years, not a district and not a person for good: 82 Member names have more than one code. The three letters usually stay, not always (Daniel Kildee `MI05KIA`, `MI08KID`), and are not unique.
- To follow a person, use the name, and check its spelling: Xavier Becerra is mostly `BECARRA` through 2017 Q4.
- American Samoa is `AQ`, its older code, here and `AS` in the book.

## Joining a Member to other datasets

**The source has no Bioguide ID. `offices` and `allowances` of the clean tables do,** found by name in the [lists of Members](../members/clean_tables.md#which-datasets-have-the-id):

| Table | By | Found |
|---|---|---|
| `offices` | The name after `HON.`, who sat in `budget_year`: an office can still be paid from long after. From 2022 Q4 also the State of `coded_district` | 59,034 of 59,198 offices of a Member. The rest are mostly `HON. MIKE ROGERS`, of Alabama or Michigan (78), and `HON. XAVIER BECARRA`, misspelt (43) |
| `allowances` | The same with the State | 30,782 of 30,811 rows with a Member's name |

On the 30,071 offices that have both, the two agree. For lines of spending join `offices`:

```sql
select o.bioguide_id, any_value(o.member_name) as member, sum(t.amount_usd) as travel_usd
from duckdata.data.house.disbursements.transactions as t
join duckdata.data.house.disbursements.offices as o using (quarter, organization)
where t.budget_year = 2025 and t.object_class = 'TRAVEL' and o.bioguide_id is not null
group by o.bioguide_id
order by travel_usd desc
limit 5;
```

The district is another matter. What works, by period:

| Quarters | Key | Checked |
|---|---|---|
| From 2025 Q3 | First four characters of `organization_code` and the date | Against the Clerk's [MemberData.xml](https://clerk.house.gov/xml/lists/MemberData.xml) of 2026-12-22 (2026-12-31): all 441 `statedistrict` values are found in 2026 Q3, and 435 of 445 offices agree on the surname too. Five differ by an accent (`GARCIA`, `García`), four had left during the year, one is Swalwell |
| 2022 Q4 to 2025 Q2 | A Member's own `vendor_id`, next paragraph; for the rest the name, with the district from the book's [allowance table](printed_book.md#members-allowances): join `allowances` on `quarter` and `organization` | Below |
| Before 2022 Q4 | The name alone, against the Members of that year or the same table, back to 2009 Q3 | |

**A Member's vendor ID has the better district.** Expenses claimed back by a Member have a `vendor_id` of `MEM`, state, district and three letters: Pete Sessions is `MEMTX17SEP` while his office is `TX32SEP`. 597 such IDs from 2022 Q4 on. Where payee and office have the same name, its district agreed with the book's for all but 1 to 4 of the 119 to 215 Members compared in each of eight quarters, 2022 Q4 to 2026 Q3; Mike Kelly (`MEMPA03KEM`, PA-16) is still wrong. Not every Member claims something: 375 of 445 offices have such a line in 2026 Q3.

- Join with the date: a seat changes hands within a year. In 2026 Q3, `CA01`, `GA13` and `GA14` have two offices each.
- Compare surnames without accents and case: the CSVs are almost all plain capitals.
- Third parties publish lists of names with their Bioguide IDs made by hand; [sourcing](../../../sourcing/house/SOD_statement_of_disbursements.md#links) links one. None is used.

| Dataset | Joins by | Gives |
|---|---|---|
| Members of the House (`house.members`, Clerk) | `bioguide_id` | Party, committees, term |
| Financial disclosures (`house.financial_disclosures`) | `bioguide_id` of `filings` | The Member's own income, where this dataset has the office's spending. Staff who file are in both, by name only |
| Gift travel (`house.gift_travel`) | `member_bioguide_id`; traveller's name to `vendor_name` on staff pay | Trips paid by others, which are **not** in the disbursements |
| Foreign travel by committees and delegations | Committee and traveller names | Paid from foreign currency and State Department money under [22 U.S.C. 1754](https://uscode.house.gov/us/usc/t22/s1754/), so not here; unverified whether a committee also charges some of it to its budget |
| Lobbying disclosures | Former staff as `covered position` text, by name | Who moved from a House payroll to lobbying |
| [Mass communications archive](https://masscommsdisclosure.house.gov/) | Member and period | The adverts and mailings themselves, whose cost is under `2310`, `2352`, `2401` and `2405` |
| Committee lists of the Clerk | By hand: the Clerk's `AG00` is `10AG000`, but Armed Services is `AS00` there and `10NS000` here, Education `ED00` and `10EE000`, Energy and Commerce `IF00` and `10CM000`, Intelligence `IG00` and `10IT000`, Transportation `PW00` and `10TI000` | |

Names of staff can be matched between quarters and datasets, but nothing proves two rows are one person ([names](payees_and_pay.md#names)).

## Caucuses

Caucuses have no budget of their own. An *eligible congressional member organization* may receive part of its Members' allowances by agreement and hire staff with it. It must be registered in the last Congress and this one, have at least 30 Members giving money and at least three staff ([ECMO handbook](https://cha.house.gov/sites/evo-subsites/republicans-cha.house.gov/files/migrated/documents/060E7EA242C1E8675C994EFB95BCDA9B98E30A9C5A9C7B92D280DF4650D6924E.ecmo-handbook-as-of-1-23-25.pdf)). Spending 2022 Q4 to 2026 Q3, $ million:

| Code | Caucus | | Code | Caucus | |
|---|---|---:|---|---|---:|
| `AACMRSC` | Republican Study Committee | 5.28 | `AACMPSC` | Problem Solvers | 1.04 |
| `AACMNDC` | New Democrat Coalition | 2.55 | `AACMVAT` | Value Action Team | 1.01 |
| `AACMCBC` | Congressional Black Caucus | 2.41 | `AACMCEC` | Equality Caucus | 1.00 |
| `AACMWES` | Western Caucus | 2.19 | `AACMMSC` | Republican Main Street | 0.81 |
| `AACMCPC` | Progressive Caucus | 1.95 | `AACMSEE` | Sustainable Energy & Environment | 0.76 |
| `AACMCHC` | Hispanic Caucus, Labor Caucus | 1.93 | `AACMPCC` | Pro-Choice Caucus | 0.60 |
| `AACMDWC` | Democratic Women's Caucus | 1.62 | `AACMBDC` | Blue Dog Coalition, to 2023 Q1 | 0.04 |
| `AACMAPA` | Asian Pacific American Caucus | 1.19 | `AACMLAC` | Labor Caucus, one quarter | 0.03 |

Older lines write some as `HON. ...` ("HON. BLUE DOG COALITION"), so a search for `HON.` finds caucuses too. All other caucuses spend nothing of their own.

## Vacant seats

When a Member dies or leaves, the rest of the allowance is spent at the direction of the Clerk ([Members' handbook](https://cha.house.gov/sites/evo-subsites/cha.house.gov/files/evo-media-document/members-congressional-handbook-6.25.26_0.pdf), general rule 9). Earlier costs stay under the Member's name; the rest goes to the seat (`HON. 20TH DISTRICT OF CALIFORNIA`). The [allowance table](member_allowances.md) lists the vacant seat too, with its share of the year.

## The Senate

The Senate is not in this data. The Secretary of the Senate reports on it each half year, April to September and October to March, under [2 U.S.C. 4108](https://uscode.house.gov/us/usc/t2/s4108/), on [govinfo](https://www.govinfo.gov/app/details/GPO-CDOC-119sdoc8) as Senate documents. It is a report of its own, in [`senate.disbursements`](../../senate/disbursements/README.md): [both Chambers in one query](../../senate/disbursements/coverage_and_comparability.md#against-the-house). Beside the calendar, it has no CSV, and shows some classes of expense only in summary, so the two do not add up to "Congress" line by line.

## Sample queries

Who sits behind each code in a quarter, ready to join to a list of Members (districts are right from 2025 Q3 on):

```sql
select distinct
    organization_code[1:2] as state,
    organization_code[3:4] as district,
    organization_code,
    regexp_replace(trim(organization), '^\d{4} HON\. ', '') as member_name
from duckdata.raw.house.disbursements.detail
where quarter = '2026Q3'
  and dd_sourced_at = (select max(dd_sourced_at) from duckdata.raw.house.disbursements.detail where quarter = '2026Q3')
  and fiscal_year_or_legislative_year = 'LY2026'
  and regexp_matches(organization_code, '^[A-Z]{2}\d{2}')
order by state, district;
```
