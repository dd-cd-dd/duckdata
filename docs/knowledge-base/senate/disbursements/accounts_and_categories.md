# Accounts, kinds of expense, labels and document numbers

Counts and dollars are of the 31 reports since April 2011, landing of 2027-01-01: tables `appropriations`, `accounts`, `account_expenses` and `lines` ([clean tables](clean_tables.md)).

## Appropriations

Section A has a row per appropriation and funding year. Section B's offices hang under them. Net spending of April to September 2026:

| No. | Appropriation | $ million |
|---|---|---:|
| 0100 | Compensation of Members | 12.3 |
| 0107 | Expense allowances of the Vice President, President pro tempore, leaders, whips, conference and policy chairs | 0.05 |
| 0108 | Representation allowances for the Majority and Minority Leaders | 0 |
| 0110 | Salaries, officers and employees | 144.0 |
| 0115 | Payment to the next of kin of a Senator who died | In 5 reports, $541,400 in all |
| 0123 | Miscellaneous items | 13.8 |
| 0126 | Secretary of the Senate | 8.9 |
| 0127 | Sergeant at Arms and Doorkeeper | 102.7 |
| 0128 | Expenses of inquiries and investigations: the committees | 96.8 |
| 0129 | Caucus on International Narcotics Control | 0.28 |
| 0130 | Senators' Official Personnel and Office Expense Account | 323.2 |
| 0132 | Official mail costs | 0.11 |
| 0171 | Senate Legal Counsel | 0.58 |
| 0172 | Expense allowances of the Secretary, Sergeant at Arms and party secretaries | 0.01 |
| 0175 | Sergeant at Arms business continuity fund | 0.41 |
| 0176 | Sergeant at Arms fellowships fund | 0.75 |
| 0181 | Joint Economic Committee | 2.2 |
| 0184 | Settlements and awards reserve | To March 2021, never spent |
| 0185 | Legislative Counsel | 4.7 |
| 0186 | Inaugural ceremonies | 0; $8.2 million since 2011 |
| 0190 | Congressional accessibility services | 0.61 |
| 0174, 0199 | Capitol Guide Service, to September 2013; statement of appropriations, in the report of 2011 | Both 0 |
| 6275, 6276 | State and local taxes, and other payroll withholdings, held for others: control accounts, to September 2015 and 2014 | $6.9 and $0.1 million in all |

**6275 and 6276 are not spending,** but money withheld from pay and passed on. They are in the printed totals of their reports. The number is `accounts.appropriation_no` and `appropriations.appropriation_no`; on the balance sheets, which print titles only, it is ours.

In 1993 the same numbers were in use, with more: 0101 and 0102 mileage, 0118 folding documents, 0165 automobiles, 0170 Capitol Guide Service, 0177 Capitol Police, 0180 Joint Committee on Printing, 0182 policy committees, 0183 Fair Employment Practices, 6875 suspense.

**Revolving funds** sell things, and have receipts:

| No. | Fund | Net spending, April to September 2026, $ | Receipts, $ |
|---|---|---:|---:|
| 0140 | Stationery | 292,280 | 651,992 |
| 4046 | Computer Center | 0 | 0 |
| 4051 | Health Promotion | 0 | 0 |
| 4052 | Public Records | 0 | 1,034 |
| 4062 | Gift Shop | 839,271 | 960,086 |
| 4086 | Photographic Studio | -26,844 | 2,513 |
| 4087 | Recording Studio | -14,699 | 2,149 |
| 4101 | Daniel Webster Page Residence | 188,459 | 193,970 |
| 4326 | Hair Care | 193,842 | 184,535 |

## Funding years

| Label | Meaning |
|---|---|
| `2026` | One year. Pays bills of that year until September 30, 2028 |
| `2026-2028` | Three years: part of the Senators' accounts, committees and miscellaneous items |
| `2026-2030` | Five years: Sergeant at Arms and Secretary |
| `1115`, `0913` | The same before 2021: 2011 to 2015, 2009 to 2013. Columns `first_funding_year` and `last_funding_year` have both forms as years |
| `X`, since April 2021 `X (NO-YEAR)` | No year limit |
| `X (REVOLVING)` | A revolving fund, since April 2021. Before, `X` too |
| `S.RES. 94C (119TH)` | A committee's funding resolution, in place of a year: [letters](offices_and_senators.md#committees) |

The report to September 30, 2026 has 1,175 balance sheets: 359 for fiscal 2026 alone, 281 for 2025, 253 for 2024, 76 by resolution. **Spending of a half-year is not spending of a budget year:** add the years up for the one, one year over several reports for the other.

## Kinds of expense

An office's balance sheet has these lines, after the federal [object classes](https://www.whitehouse.gov/wp-content/uploads/2025/08/s83.pdf). CRS calls the two similar, not identical ([R44399](https://www.everycrsreport.com/reports/R44399.html)). The numbers are our matching, not the report's.

| Line | Object class | April to September 2026, $ million | Itemised |
|---|---|---:|---|
| Net payroll expenses | 11, 12 | 417.7 | By person |
| Acquisition of assets | 31 | 50.2 | By payment |
| Other contractual services | 25 | 44.6 | By payment |
| Rent, communications and utilities | 23 | 20.4 | No |
| Supplies and materials | 26 | 11.3 | No |
| Travel and transportation of persons | 21 | 10.6 | By payment |
| Member protection expenses, since October 2025 | | 9.6 | No |
| Transportation of things | 22 | 0.5 | No |
| Printing and reproduction | 24 | 0.02 | No |
| Land and structures | 32 | 1.2 | No |
| Grants, subsidies and contributions | 41 | 0.4 | No |
| Insurance claims | 42 | 0.004 | No |
| Replacement checks | | 0.1 | No |
| Net revenues, the receipts of the revolving funds | | -2.0 | No |

Payments itemised add up to $105.28 million where the balance sheets have $105.38 million for the same three classes.

Over the years, $ million, from the balance sheets:

| Half-year | Net payroll | Assets | Contracts | Rent etc. | Supplies | Travel |
|---|---:|---:|---:|---:|---:|---:|
| April to September 2011 | 264.4 | 30.0 | 32.8 | 20.9 | 8.3 | 8.1 |
| April to September 2012 | 257.5 | 29.4 | 29.7 | 19.9 | 8.3 | 7.4 |
| April to September 2013 | 261.5 | 21.1 | 26.8 | 18.1 | 7.9 | 6.6 |
| April to September 2014 | 263.7 | 18.0 | 24.0 | 18.3 | 7.3 | 7.6 |
| April to September 2016 | 287.6 | 30.5 | 22.5 | 17.5 | 7.8 | 8.1 |
| April to September 2018 | 292.3 | 21.0 | 24.7 | 17.8 | 7.7 | 8.1 |
| April to September 2019 | 302.7 | 20.9 | 24.4 | 18.9 | 9.0 | 9.2 |
| April to September 2020 | 312.2 | 27.4 | 27.7 | 21.8 | 7.2 | 2.6 |
| April to September 2021 | 322.9 | 21.3 | 24.4 | 18.0 | 7.2 | 4.8 |
| April to September 2022 | 348.1 | 30.1 | 24.9 | 22.1 | 7.5 | 8.3 |
| April to September 2023 | 372.1 | 37.1 | 34.3 | 19.8 | 9.9 | 11.0 |
| April to September 2024 | 398.7 | 26.5 | 35.9 | 18.8 | 9.6 | 10.1 |
| April to September 2025 | 405.6 | 37.2 | 39.2 | 20.7 | 10.4 | 10.5 |
| April to September 2026 | 417.7 | 50.2 | 44.6 | 20.4 | 11.3 | 10.6 |

### Agency contributions

**Section A is larger than all offices in Section B together,** by $148.3 million of $712.9 million in April to September 2026:

| Part of the gap | $ million |
|---|---:|
| Employer's contributions for the staff of Senators (0130) | 78.07 |
| For that of the officers, leaders and small offices (0110) | 43.64 |
| For that of committees (0128) | 24.44 |
| Revolving funds: Section A has spending before receipts, the balance sheets after | 2.00 |
| Official mail (0132), which has no balance sheet | 0.11 |

The contributions are the employer's share of retirement, health and life insurance, thrift plan and payroll tax. No office's balance sheet shows them. That the gap is these is our inference:

| Evidence | |
|---|---|
| Law | The Senators' account pays them for its staff ([2 U.S.C. 6313](https://uscode.house.gov/us/usc/t2/s6313/)); [S.Res. 94](https://www.govinfo.gov/content/pkg/BILLS-119sres94ats/html/BILLS-119sres94ats.htm) sets committees' apart from their limits; for the others there is a line of its own inside 0110, $94,567,000 for fiscal 2026 ([Pub. L. 119-37](https://www.govinfo.gov/content/pkg/PLAW-119publ37/html/PLAW-119publ37.htm)) |
| Share of net payroll | 0130: 32% to 37% in every report. 0128: 30% to 43%, in most 31% to 37%. 0110: 34% in 2011, 43% to 44% since October 2019 |
| Why 0110 is higher | Its line also covers the Joint Economic Committee, the Legislative Counsel and the Senate Legal Counsel ([S. Rept. 119-38](https://www.govinfo.gov/content/pkg/CRPT-119srpt38/html/CRPT-119srpt38.htm)) |
| Where it is zero | There: 0171, 0181 and 0185, and at 0100, 0129 and 0190, Section A equals Section B to the cent in nearly every report |
| Older books | Those of 1992 to 1994 print the contributions, by month and account |

Other gaps are small: up to $0.4 million in 0123 from April 2020 to March 2023 and $0.1 million in 0126 in three reports, unexplained. In 0127, $0.7 million is missing on one side in October 2021 to March 2022 and on the other in the half-year after.

To compare an office with one of the House: the House books contributions [in one account as well](../../../sourcing/house/SOD_statement_of_disbursements.md), so leave them out on both sides.

## Signs

Spending is negative in Section A and the balance sheets, positive in the lines below. The balance sheets of Compensation of Members in the seven reports from April 2011 to September 2014 have spending as positive too. That of April to September 2016 repeats the year to date, $23.2 million, as the half-year, which Section A has as $11.7 million. A negative line is a refund or correction: 137 lines worth $3.5 million in April to September 2026, 164 worth $14.1 million in October 2022 to March 2023.

## Descriptions

The label of a payment comes from a list that changed twice. **No label runs through all years but a few on travel.**

| Reports | Distinct labels | Payments | $ million |
|---|---:|---:|---:|
| April 2011 to March 2021 | 60 | 804,006 | 1,187.4 |
| April 2021 to March 2022 | 116 | 59,212 | 117.6 |
| Since April 2022 | 113 | 387,206 | 766.9 |

| To March 2021 | April 2021 to March 2022 | Since April 2022 |
|---|---|---|
| `STAFF TRANSPORTATION` | The same | The same |
| `STAFF PER DIEM`, `STAFF INCIDENTALS` | The same | The same |
| `SENATOR'S TRANSPORTATION`, `SENATOR'S PER DIEM` | `SENATORS TRANSPORTATION` | `SENATOR TRANSPORTATION`, `SENATOR PER DIEM` from October 2023 |
| `PURCHASED EQUIPMENT (EXPENDABLE)` | `PURCH IT & VOICE/DATA COMM EQUIP (EXP)`, `PURCH AUDIO/VIDEO/PHOTO EQUIP-EXPENDABLE`, `PURCH PCS & LANS (EXPENDABLE)` and more | `VOICE & DATA COMM EQUIPMENT`, `AUDIO, VISUAL EQUIPMENT`, `IT EQUIPMENT` |
| `PURCHASED SOFTWARE (EXPENDABLE)` | `SOFTWARE-PURCH - LICENSES (EXP)` | `SOFTWARE LICENSE`, `SOFTWARE COTS` |
| `EXT DEV SOFTWARE (EXPENDABLE)` | `SOFTWARE-EXT DEV (EXP)` | `SOFTWARE CUSTOM DEVELOPED` |
| `SOFTWARE MAINTENANCE` | `SOFT MAINT - ALL APPLICATIONS` | `APPLICATION SOFTWARE MAINT`, `SOFTWARE MAINT` |
| `TECHNICAL SUPPORT` | `TECH SUPPORT - OPERATIONAL SUPPORT` | `TECHNICAL SUPPORT` |
| `EQUIPMENT/VEHICLE MAINTENANCE & REPAIR` | `MAINT - IT & VOICE/DATA COMM EQUIP`, `MAINT - OFFICE EQUIPMENT` and more | `VOICE, DATA COMM EQP MAINT`, `TRANSPORTATION EQUIP MAINT` and more |
| `MANAGEMENT & PROFESSIONAL SUPPORT SERVICES` | `PROF SERV - MANAGEMENT CONSULTANTS` | `MANAGEMENT CONSULTANTS` |
| `TRAINING/CONFERENCE/REGISTRATION FEES` | `TRAINING/CONFERENCE FEES` | `TRAIN/ORIENT/CONFERENCE FEES` |
| `TYPING & STENOGRAPHIC SERVICES` | `STENOGRAPHIC SERVICES` | `STENOGRAPHIC SERVICES`, `TRANSCRIPTS, STUDIES, OFF DOC` |
| `FEES AND OTHER CHARGES` | `TICKET PREPARATION FEE` and others | `TICKET FEES`, `SERVICE CHARGES & OTHER FEES` |

The matching is ours, by wording and size; the Senate publishes none. Since October 2025 `&` is written `AND`: `VOICE AND DATA COMM EQUIPMENT`. Match labels with that replaced.

Largest since April 2022, with `&` and `AND` taken as one:

| Label | Payments | $ million |
|---|---:|---:|
| `VOICE & DATA COMM EQUIPMENT` | 9,073 | 139.0 |
| `APPLICATION SOFTWARE MAINT` | 2,226 | 106.5 |
| `SOFTWARE LICENSE` | 4,334 | 106.1 |
| `TECHNICAL SUPPORT` | 1,680 | 99.7 |
| `AUDIO, VISUAL EQUIPMENT` | 3,493 | 51.6 |
| `STAFF TRANSPORTATION` | 202,360 | 44.4 |
| `MANAGEMENT CONSULTANTS` | 424 | 26.7 |
| `IT EQUIPMENT` | 3,691 | 20.0 |
| `STAFF PER DIEM` | 62,734 | 17.9 |
| `VOICE, DATA COMM EQP MAINT` | 1,144 | 15.7 |
| `PHYSICAL SECURITY` | 548 | 15.5 |
| `SOFTWARE CUSTOM DEVELOPED` | 464 | 14.0 |
| `SENATOR TRANSPORTATION` | 19,130 | 11.8 |
| `IT SECURITY` | 132 | 8.7 |
| `SOFTWARE MAINT` | 313 | 6.7 |
| `AUDIO, VISUAL EQUIP MAINT` | 966 | 6.1 |
| `RECORDS ARCHIVAL` | 154 | 5.9 |
| `TRAIN/ORIENT/CONFERENCE FEES` | 3,033 | 5.8 |
| `STUDIES, ANALYSES, & EVALS` | 101 | 5.2 |
| `FEDERAL - MONITOR, GUARD SVC` | 130 | 5.2 |

Smaller in money, but of many payments: `SENATOR PER DIEM` (4,102, $2.7 million), `STAFF INCIDENTALS` (29,194, $2.0 million), `CLIPPING SERVICES` (947, $2.0 million), `FINANCIAL DISCLOSURE PREP` (422, $1.1 million).

Rarer ones tell of particular programs: `WITNESS TRANSPORTATION` and `WITNESS PER DIEM` (committee witnesses), `NOMINATING BOARD TRANSPORTATION` (boards that advise Senators on nominations), `OFFICIAL RECIPROCAL GIFTS`, `INTERPRETING SERVICES`, `PHOTO STUDIO CERTIFICATION` and `RECORDING STUDIO CERTIFICATION` (charges between offices, to 2021).

## Document numbers

The report does not explain them. What follows is read from the data.

| Form | Example | What | Reports |
|---|---|---|---|
| `D`, 3 letters, `2`, year, 5 digits | `DCRT21100597` | Voucher of an office; the letters are the office, the year the fiscal one | To early 2019 |
| `D`, 3 letters, year in 4 digits, 4 digits | `DALS20260146` | The same | Since early 2019 |
| `DSAA`, year, `M`, 5 digits | | Purchase of the Sergeant at Arms | |
| `V2`, year, 7 digits | | Voucher to a vendor | To September 2020 |
| `VSAA2`, `VSEC2`, year, 5 digits | | Vendors of the Sergeant at Arms and the Secretary | October 2019 to September 2025, and 90 documents of the half-year after |
| `VSA`, `VSC`, year, 5 digits | `VSA2606886` | The same | Since October 2025 |
| `CV` | `CV202104197` | Charge of one office to another, mostly of the photo and recording studios; payee `SERGEANT AT ARMS` | To September 2022 |
| `CD`, `CR`, `TDEP`, `BTC` | `TDEP22300656` | Money back, payee `FINANCIAL CLERK US SENATE`. `CD` is a certificate of deposit in the books of the 1990s; the others unverified | |
| `JE` | `JE202100009` | Journal entry, a correction between accounts | |
| `IV` | `IV0004653700` | Unverified | |
| 8 or 10 digits | `0002888236` | 10 digits: mostly charges between offices, as `CV` before. 8 digits: mostly staff travel. By their payees and labels | Since April 2021 |

A document has one or more lines: of the 45,913 payments of April to September 2026, 11,441 are further lines of the document above, without repeating its number. The three letters are mostly the first of the Senator's name (`DBLA`, `DMCR`), and are not unique over time.
