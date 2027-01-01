# Codes and categories

What each code in a line means, how common it is, and where labels changed. Line counts are of `DETAIL` rows, dollars are net, both of the landing of 2026-12-31. Codes marked *from 2022 Q4* are null before it.

Two sources define codes: the House's [transaction codes](https://www.house.gov/the-house-explained/open-government/statement-of-disbursements/transaction-codes) page and its [glossary](https://www.house.gov/the-house-explained/open-government/statement-of-disbursements/glossary-of-terms). No published list of object, program or office codes was found; the tables below are read from the data.

## Transaction code: `data_source`

| `data_source` | Meaning | Lines | $ million |
|---|---|---:|---:|
| `AP` | Accounts payable: paid to a vendor, or a person reimbursed | 3,390,771 | 3,952.8 |
| `GL` | General ledger: payroll, charges between House accounts, adjustments | 838,395 | 7,583.8 |
| `AR` | Accounts receivable: money coming back, mostly student loan and leave recoveries | 12,246 | -10.3 |
| blank | Payroll, until 2022 Q3. The same lines are `GL` with a blank `document` after | 420,127 | 5,086.8 |

So "GL" jumps in 2022 Q4 because payroll moves into it. To compare over the break, treat a blank `data_source` as `GL`.

Books before 2010 Q4 print two-character codes in the same place. The House [maps and defines them](https://www.house.gov/the-house-explained/open-government/statement-of-disbursements/transaction-codes):

| Old | Now | Meaning |
|---|---|---|
| `CB` | `AP` | FedEx and UPS, consolidated bill |
| `C1`, `C2`, `C3` | `AP` | Bottled water, office supplies, Velocita Wireless: consolidated bills |
| `F1`, `F2` | `AP` | Maintenance of, and payment for, equipment over $500 recorded as a House asset |
| `P1` | `AP` | Payment or reimbursement on a standard voucher |
| `P2` | `AP` | Payment against a purchase order |
| `P5` | `AP` | Printing and production of a mass mailing |
| `P6` | `AP` | Student loan payment |
| `P7` | `AP` | E-mail and web services, consolidated bill |
| `P9` | `AP` | Automatic payment: district office, long-term car lease, vendor contract |
| `OP` | `AP` | Payment to a federal body |
| `O4`, `O5` | `AP` | To the Postal Service: franked mail; the postage of a mass mailing |
| `S6`, `S7` | `AP` | District rent in space leased from GSA; transit benefits |
| `HV` | `GL` | Adjustment of object code, year, office or program |
| `PR` | `GL` | Payroll and benefits |
| `SF` | `GL` | Credit for a flag purchase |
| `S1`, `S3`, `S4`, `S5`, `S8` | `GL` | Charges of the supply store; photography and graphics; recording studio; telecommunications; equipment plan |
| `CO`, `HR` | `AR` | Cash received by House accounts: from a federal body; by check or transfer |
| `P3` | not stated | *Read*: telephone companies' bills, all with vouchers `TEL`. 744 lines, $24.8 million |
| `IV`, `VS`, `JV` | not stated | *Read*: bills of the House's own shops and Clerk; one furniture contract; unemployment compensation entered and reversed. 165, 118 and 4 lines |

The old codes told more: after 2010 a purchase order, a mass mailing and a reimbursement are all `AP`.

## Document number: `document`

Blank on payroll (15% of lines). Otherwise its form tells where the line comes from:

| Form | Lines | Quarters | What it is |
|---|---:|---|---|
| Seven digits; six until 2018 Q3; eight with a leading 0 in 2019 Q1 and 2024 Q4 | 2,046,733 | all | An `AP` voucher |
| `X` and seven digits | 902,303 | from 2021 Q4 | `AP`: 38% to 47% card purchases, the rest mostly reimbursed travel. Probably the system that replaced `E`; unverified |
| `E` and seven digits | 433,067 | to 2019 Q4 | `AP`: expense claims of Members and staff, judging by the payees; unverified |
| `M` and seven digits | 8,643 | all | `AP`, almost all equipment maintenance |
| Three letters and seven digits | 544,728 | all | `GL`, by the prefixes below |
| `AC-` and digits | 10,709 | all | `AR` |
| `PRB-`, `ACC-` and others | 1,530 | all | `AR`; `PRB` is mostly benefits paid back for leave without pay |

One `AP` voucher number covers two lines on average and 2,889 at most; 26,796 of 1,706,844 cover several offices. Cut leading zeros before comparing numbers across quarters.

Prefixes of `GL` documents. Meanings are the House's own ([codes page](https://www.house.gov/the-house-explained/open-government/statement-of-disbursements/transaction-codes)) unless marked *read*: inferred from the lines.

| Prefix | Lines to 2022 Q3 | Lines from 2022 Q4 | Meaning |
|---|---:|---:|---|
| `EMS` | 165,609 | 96,425 | Telecommunications services |
| `FLG` | 57,131 | 32,549 | Credit for a flag purchase: -$10.8 million in all |
| `RMS`, `GFT` | 42,875 | 29,118 | Office Supply Store |
| `MNT`, `RPY`, `AMM`, `AMR` | 48,102 | 24,728 | Equipment plan or maintenance through the CAO |
| `PAY`, `PAD`, `PRR`, `MSP` | 1,685 | 2,625 | Payroll and benefits: few lines, $3.0 billion |
| `PRP` | 93 | 48 | *Read*: health insurance and other benefits, $259 million |
| `DOT` | 101 | 52 | *Read*: transit benefits, $19 million |
| `GLA` | 3,199 | 1,616 | Adjustment of year, expense or office code |
| `FRM` | 3,273 | 3,077 | Framing Office; nets to about zero |
| `LAW` | 740 | 489 | Public law documents |
| `GRP`, `PIX`, `PHT` | 9,064 | 0 | Photography and Graphics |
| `HRS`, `TAP` | 3,226 | 0 | House Recording Studio |
| `MED` | 4,865 | 13,553 | *Read*: graphics, photography and recording since the two above stopped |

## Category: `sort_subtotal_description` and `budget_object_class`

Twelve categories, the same in all 43 quarters. The class is the first two digits of the object code and follows the [federal object classes](https://www.whitehouse.gov/wp-content/uploads/2025/08/s83.pdf) of OMB Circular A-11. Commas are spaces in the CSV, so two categories carry double spaces.

| `sort_subtotal_description` | Class | $ million, 2016 Q1 to 2022 Q3 | $ million, 2022 Q4 to 2026 Q3 | Holds |
|---|---|---:|---:|---|
| `PERSONNEL COMPENSATION` | 11 | 5,087.4 | 4,129.3 | Pay by person and title |
| `PERSONNEL BENEFITS` | 12 | 1,905.1 | 1,539.8 | The employer's share of retirement, health, payroll tax; transit; student loans |
| `BENEFITS TO FORMER PERSONNEL` | 13 | 15.0 | 7.5 | Unemployment, gratuities to survivors |
| `TRAVEL` | 21 | 155.8 | 168.5 | Fares, lodging, meals, mileage, car leases |
| `TRANSPORTATION OF THINGS` | 22 | 0.4 | 0.8 | Freight |
| `RENT  COMMUNICATION  UTILITIES` | 23 | 451.7 | 322.4 | District rent, telephone, internet, town halls, postage |
| `FRANKED MAIL` | 23 | 95.3 | 83.6 | Postage of official mail, object code `2352` |
| `PRINTING AND REPRODUCTION` | 24 | 143.6 | 171.4 | Printing, advertisements, photography |
| `OTHER SERVICES` | 25 | 626.1 | 593.6 | Contracts, security, technology services, training |
| `SUPPLIES AND MATERIALS` | 26 | 224.3 | 219.2 | Supplies, software below the limit, subscriptions, food, water |
| `EQUIPMENT` | 31 | 379.8 | 291.5 | Computers, furniture, maintenance, warranties |
| `INSURANCE CLAIMS & INDEMNITIES` | 42 | 0.9 | 0.0 | Tort claims |

The books add two, which the CSVs never have: `OFFICE SUPPLY I/O SALES` (59 lines, 2010 Q4 to 2015 Q2) and `TELECOMMUNICATIONS CHARGES` (30 lines, 2011 Q1 to 2012 Q2). So `object_class` in the clean tables has 14 values.

Class `23` is two categories: group by the category, not the class. A House choice that federal tables do not share: franked mail stands apart, and software under the limit is a supply.

## Object code: `budget_object_code`

*From 2022 Q4.* Four digits, the House's own ([glossary, Budget Object Code](https://www.house.gov/the-house-explained/open-government/statement-of-disbursements/glossary-of-terms)). `description` is its label: the House says it is generated from the code. So for most lines the code adds stability, not detail: **there is no free text saying what was bought.**

- Codes `1100`, `1101` and `1103` carry the payee's **job title** in place of a label.
- About 880 lines a quarter add a quantity: `OFFICE SUPPLIES (OUTSIDE) QTY - 10`.
- `1104` accrued leave, `1106` bonus, `1107` severance and `1108` other lump sum are meant to be [masked as `1100`](https://usgpo.github.io/innovation/resources/CDTF20220929/SOD-Additional-Fields-September-29-2022.pptx). Seven lines of 2024 Q3 to 2025 Q2 stand under `1104` and `1106` all the same.
- `2107` and `2109` are Members' own lodging and meals: 99.5% of their payees are `HON ...`, all in Member offices, against 2% to 4% under `2105` and `2110`. They start in 2023 Q2, when a [new rule](payees_and_pay.md#members-as-payees) let Members claim them in Washington. Inference: no document gives the codes' meaning.
- The codes ending in `(TRANSFER)` are charges between House offices: one sells telephones, photographs, supplies or frames to the others and is credited what they pay ([glossary, Transfer](https://www.house.gov/the-house-explained/open-government/statement-of-disbursements/glossary-of-terms)).
- Telephone codes, by the same glossary: `2320` equipment, voice mailboxes and the telephone system in Washington; `2321` lines there, for fax and modem too; `2322` **mobile phones**, data and aircards with them, beside long distance calls, calling cards and audio conferences; `2323` maintenance and payment plans of district office telephones; `2325` their long distance calls and network access. So `2322`, `DC TELECOM TOLLS`, is the mobile phone bill of the House, $29.5 million, by the look of the definition and its size against `2320` and `2321`.
- `2602` is bottled water, `2340` news wires, `2619` goods the House's shops sell on, `1266` allowances in addition to salary.
- In two lines, of 2023 Q3 and 2025 Q3, the code column holds a description: the [shifted rows](../../../sourcing/house/SOD_statement_of_disbursements.md#difficulties).

All 130 codes, 2022 Q4 to 2026 Q3. "All" is every one of the 16 quarters.

| Code | `description` | Rows | $ million | Quarters |
|---|---|---:|---:|---|
| `1100` | job title + (OTHER COMPENSATION) | 22,826 | 93.14 | all |
| `1101` | job title | 269,643 | 4,032.53 | all |
| `1103` | job title + (OVERTIME) | 2,477 | 3.53 | all |
| `1104` | `ACCRUED LEAVE` | 3 | 0.00 | 2024Q3 to 2025Q1 (2) |
| `1105` | `UNPAID COMPENSATION` | 5 | 0.02 | 2023Q3 to 2025Q1 (3) |
| `1106` | `BONUS` | 4 | 0.01 | 2024Q3 to 2025Q2 (3) |
| `1180` | `SENIOR LEGISLATIVE ASSISTANT` | 5 | 0.05 | 2022Q4 to 2026Q3 (5) |
| `1201` | `FERS` | 105 | 284.76 | all |
| `1202` | `FERS RAE` | 50 | 21.26 | all |
| `1203` | `FURTHER FERS RAE` | 66 | 445.46 | all |
| `1210` | `FICA` | 128 | 241.64 | all |
| `1211` | `MEDICARE` | 127 | 58.14 | all |
| `1219` | `NAFI` | 51 | 0.14 | all |
| `1220` | `CSRS - FULL` | 48 | 0.56 | all |
| `1221` | `CSR - OFFSET` | 48 | 0.60 | all |
| `1230` | `TSP MATCHING` | 104 | 130.67 | all |
| `1233` | `TSP BASIC` | 146 | 39.33 | all |
| `1240` | `BASIC LIFE INSURANCE` | 104 | 6.04 | all |
| `1250` | `HEALTH INSURANCE F` | 109 | 178.73 | all |
| `1251` | `LEAVE WITHOUT PAY (LWOP)` | 592 | -0.03 | all |
| `1252` | `HEALTH INSURANCE A` | 197 | 60.32 | all |
| `1260` | `WORKERS COMPENSATION` | 7 | 10.38 | 2022Q4 to 2026Q3 (6) |
| `1266` | `ALLOW IN ADDITION TO SALARY` | 857 | -0.89 | all |
| `1275` | `TRANSIT BENEFITS` | 52 | 6.95 | all |
| `1276` | `TRANSIT BENEFITS-DSTR OFFICES` | 8,196 | 0.80 | all |
| `1280` | `STUDENT LOANS` | 76,469 | 54.83 | all |
| `1290` | `CHID CARE TUITION BENEFIT` | 44 | 0.16 | all |
| `1301` | `GRATUITIES` | 68 | 2.73 | 2022Q4 to 2026Q3 (15) |
| `1302` | `UNEMPLOYMENT COMPENSATION` | 17 | 4.82 | 2022Q4 to 2026Q3 (13) |
| `2101` | `AIRFARE COMMERCIAL TRANSPORT` | 152,694 | 57.52 | all |
| `2102` | `NON-AIRFARE COMMERCIAL TRANSP` | 9,368 | 1.93 | all |
| `2105` | `LODGING` | 48,111 | 32.76 | all |
| `2107` | `LODGING` | 11,688 | 18.53 | 2023Q2 to 2026Q3 |
| `2109` | `MEALS` | 9,228 | 4.30 | 2023Q2 to 2026Q3 |
| `2110` | `MEALS` | 106,130 | 4.45 | all |
| `2111` | `PER DIEM MEALS & INCIDENTALS` | 2,179 | 0.41 | all |
| `2115` | `WI-FI ON TRAVEL` | 8,873 | 0.22 | all |
| `2120` | `CAR RENTAL` | 18,039 | 6.98 | all |
| `2125` | `GASOLINE` | 22,408 | 1.10 | all |
| `2130` | `PRIVATE AUTO MILEAGE` | 95,496 | 23.71 | all |
| `2131` | `CAO OFF TRANSIT PASS (TRANSF)` | 11 | 0.00 | 2023Q4 to 2025Q3 (5) |
| `2135` | `TAXI/RIDE SHARE` | 93,037 | 6.34 | all |
| `2136` | `PARKING` | 32,174 | 1.65 | all |
| `2137` | `TOLLS` | 10,963 | 0.31 | all |
| `2140` | `CONSULT TRAVEL / RELATED EXP` | 125 | 0.22 | all |
| `2145` | `AUTOMOBILE LEASE` | 2,421 | 2.81 | all |
| `2155` | `WITNESS TRAVEL / RELATED EXP` | 59 | 0.03 | 2022Q4 to 2026Q3 (13) |
| `2165` | `DETAILEE TRAVEL` | 1 | 0.00 | 2024Q3 |
| `2175` | `FIELD HEARING SUPPORT COST` | 124 | 0.38 | all |
| `2199` | `MISCELLANEOUS TRAVEL` | 1,242 | 4.79 | all |
| `2201` | `FREIGHT CHARGES` | 927 | 0.81 | all |
| `2301` | `DISTRICT OFFICE RENT (FEDERAL)` | 1,762 | 8.70 | all |
| `2302` | `DISTRICT OFFICE RENT (PRIVATE)` | 38,358 | 105.99 | all |
| `2303` | `TEMPORARY SPACE RENTAL` | 4,554 | 6.41 | all |
| `2304` | `DISTRICT OFFICE PARKING` | 3,258 | 1.27 | all |
| `2310` | `FRANKABLE TELECOM/TELETOWNHALL` | 8,944 | 40.11 | all |
| `2320` | `DC TELECOM EQUIP (TRANSFER)` | 25,750 | 2.36 | all |
| `2321` | `DC TELECOM SERV (TRANSFER)` | 25,817 | 4.68 | all |
| `2322` | `DC TELECOM TOLLS (TRANSFER)` | 26,052 | 29.45 | all |
| `2323` | `DISTR OFF TELECOM EQ (TRANSF)` | 863 | 0.06 | 2022Q4 to 2024Q1 |
| `2325` | `DISTR OFF TELECOM TOLL (TRNSF)` | 18,064 | 10.64 | all |
| `2330` | `COMPUTER SERVICE` | 41 | 0.05 | 2022Q4 to 2026Q3 (13) |
| `2335` | `HIR GRAPHICS (TRANSFER)` | 7,212 | 1.21 | all |
| `2340` | `NEWS WIRE SERVICE` | 21 | 0.04 | 2023Q3 to 2026Q3 (10) |
| `2345` | `RECORDING (OUTSIDE)` | 818 | 2.81 | all |
| `2350` | `POSTAGE / COURIER / BOX RENTAL` | 30,188 | 1.80 | all |
| `2352` | `FRANKED MAIL` | 41,334 | 83.61 | all |
| `2360` | `UTILITIES` | 88,165 | 105.11 | all |
| `2370` | `EQUIP RENTAL (EFF 1/3/03)` | 1,251 | 1.65 | all |
| `2399` | `MISC. COMMUNICATIONS` | 37 | 0.06 | 2023Q1 to 2026Q3 (11) |
| `2401` | `FRANKABLE PRINTING & REPROD` | 6,165 | 75.69 | all |
| `2402` | `NON-FRANKABLE PRINTING & REPRO` | 34,356 | 13.06 | all |
| `2403` | `PHOTOGRAPHIC (TRANSFER)` | 6,346 | 0.37 | all |
| `2404` | `REPRODUCTION OF FED/PUBLIC LAW` | 496 | 0.07 | all |
| `2405` | `ADVERTISEMENTS` | 24,508 | 82.09 | all |
| `2499` | `MISCELLANEOUS PRINTING` | 70 | 0.07 | 2022Q4 to 2026Q2 |
| `2502` | `NON-TECHNOLOGY SERVICE CONTR` | 18,099 | 230.47 | all |
| `2503` | `CONSULTANT CONTRACT SERVICE` | 727 | 10.87 | all |
| `2508` | `EQUIPMENT INSTALLATION` | 691 | 4.68 | all |
| `2510` | `CLOSED CAPTIONING` | 2 | 0.00 | 2022Q4 to 2025Q1 (2) |
| `2511` | `FRAMING` | 51 | 0.01 | 2022Q4 to 2026Q2 (13) |
| `2513` | `INSURANCE` | 1,266 | 0.66 | all |
| `2514` | `JANITORIAL AND MAINT SERV` | 12,739 | 4.08 | all |
| `2515` | `LAUNDRY SERVICES` | 681 | 0.08 | all |
| `2525` | `STENOGRAPHIC REPORTING` | 1,453 | 3.01 | all |
| `2527` | `TRAINING` | 4,153 | 7.90 | all |
| `2529` | `TRANSLATN AND INTERPRET SERV` | 717 | 0.53 | all |
| `2536` | `SECURITY SERVICE` | 16,495 | 12.94 | all |
| `2540` | `REPRESENTATIONAL EXPENSES` | 101 | 0.04 | all |
| `2545` | `COMMITTEE SPECIALIZED TRAINING` | 4 | 0.00 | 2023Q1 to 2024Q2 (2) |
| `2550` | `FLAG FEE` | 76 | 0.89 | all |
| `2571` | `TECHNOLOGY SERVICE CONTRACTS` | 45,234 | 272.51 | all |
| `2572` | `WEB DEV HST EMAIL & RLTD SERV` | 10,732 | 26.39 | all |
| `2599` | `MISCELLANEOUS OTHER SERVICES` | 1,627 | 18.52 | all |
| `2601` | `AUTO EXPENSES` | 1,679 | 0.64 | all |
| `2602` | `WATER` | 36,210 | 3.04 | all |
| `2603` | `FOOD & BEVERAGE` | 65,676 | 17.40 | all |
| `2604` | `LEGISLATIVE PLNNG FOOD AND BEV` | 4,682 | 3.12 | all |
| `2605` | `FRAMING (TRANSFER)` | 3,149 | 0.00 | all |
| `2610` | `HABITATION EXPENSE` | 9,159 | 8.68 | all |
| `2613` | `MEDICAL SUPPLIES` | 1,239 | 4.33 | all |
| `2619` | `PURCHASES FOR RESALE` | 4,610 | 16.01 | all |
| `2620` | `OFFICE SUPPLIES (OUTSIDE)` | 126,467 | 46.85 | all |
| `2621` | `OFFICE SUPPLY (TRANSFER)` | 41,028 | 8.47 | all |
| `2622` | `PAPER AND RELATED EXP (BULK)` | 3 | 0.00 | 2023Q3 to 2024Q2 (2) |
| `2623` | `SOFTWARE LESS THAN $500` | 29,071 | 50.70 | all |
| `2630` | `PUBLICATIONS/REFERENCE MAT'L` | 60,351 | 59.22 | all |
| `2631` | `UNIFORMS` | 358 | 0.30 | all |
| `2699` | `MISC. SUPPLIES & MATERIALS` | 397 | 0.41 | all |
| `3104` | `OFF EQ OPER LS(NON-COMP) LESS THAN $25K` | 154 | 2.59 | 2022Q4 to 2026Q3 (14) |
| `3105` | `OFFICE EQUIP PURCH LESS THAN $25 000` | 2,528 | 31.02 | all |
| `3106` | `FURNITURE AND FIXTURE LESS THAN $25 000` | 1,518 | 23.62 | all |
| `3107` | `CARPET` | 193 | 3.32 | all |
| `3108` | `DRAPES` | 472 | 1.20 | all |
| `3109` | `DURABLE SUPPLIES & MATERIALS` | 7 | 0.12 | 2024Q1 to 2026Q2 (4) |
| `3112` | `COMPUTER HARDW PURCH LESS THAN $25 000` | 7,701 | 78.21 | all |
| `3113` | `COMPUTR HARDW OPER LS LESS THAN $25 000` | 7 | 0.05 | 2023Q1 to 2025Q3 (5) |
| `3115` | `COMPUTER SOFTW PURCH LESS THAN $10 000` | 1,646 | 37.80 | all |
| `3116` | `COMPUTR SOFTW OPER LS LESS THAN $10 000` | 21 | 0.06 | 2022Q4 to 2026Q3 (10) |
| `3118` | `MAINTENANCE / REPAIRS` | 32,335 | 62.95 | all |
| `3120` | `VEHICLES GREATER THAN OR = $25 000` | 46 | 4.06 | 2023Q4 to 2026Q3 (10) |
| `3122` | `OFFICE EQUIPMENT PURCH GREATER THAN OR =$25K` | 81 | 4.73 | 2022Q4 to 2026Q3 (15) |
| `3123` | `FURNITURE AND FIXTURES GREATER THAN OR =$25K` | 17 | 0.60 | 2022Q4 to 2026Q3 (10) |
| `3124` | `COMPUTER HARDW PURCH GREATER THAN OR =$25 000` | 128 | 14.70 | all |
| `3125` | `COMPUTER HARDW CAP LS GREATER THAN OR =$25K` | 39 | 6.94 | 2023Q2 to 2026Q3 (11) |
| `3126` | `COMPUTER SOFTWARE PURCH GREATER THAN OR =$10K` | 46 | 0.38 | 2022Q4 to 2026Q3 (11) |
| `3127` | `COMPUTER SOFTW CAP LS GREATER THAN OR =$10K` | 4 | 0.00 | 2023Q2 to 2024Q2 (3) |
| `3128` | `WARRANTIES` | 2,148 | 19.09 | all |
| `3131` | `EQUIPMENT PURCHASES` | 442 | 0.11 | all |
| `4201` | `FEDERAL TORT CLAIMS` | 26 | 0.01 | 2023Q2 to 2026Q3 (8) |

## Labels that changed

`description` is the only object label before 2022 Q4. It changed twice.

### 2010 Q4

With the new transaction codes came new labels. Of the 87 labels with more than 50 lines in the five quarters before, job titles apart, 47 never appear again: 361,824 of 574,090 lines, 63%. **A series by `description` over 2010 Q3 and Q4 breaks unless the two names are added up.** The pairs are read from the names, categories and sizes; no House list was found.

| Until 2010 Q3 | From 2010 Q4 | Lines, 2009 Q3 to 2010 Q3 | Lines, 2010 Q4 to 2011 Q3 |
|---|---|---:|---:|
| `OFFICE SUPPLIES OUTSIDE` | `OFFICE SUPPLIES (OUTSIDE)` | 47,454 | 25,253 |
| `STUDENT LOAN PAYMENT` | `STUDENT LOANS` | 40,616 | 29,330 |
| `TELECOM SVC, EQUIP & TOLLS` | `TELECOMSRV/EQ/TOLL CHARGE` | 37,927 | 23,584 |
| `PRIVATE OWNED VEHICLE MILEAGE` | `PRIVATE AUTO MILEAGE` | 30,947 | 22,932 |
| `POSTAGE/COURIER/BOX RENTAL`, `POSTAGE, COURIER ETC` | `POSTAGE / COURIER / BOX RENTAL` | 29,371 | 31,428 |
| `TAXI, PARKING, TOLLS` | `TAXI/PARKING/TOLLS` | 20,571 | 14,474 |
| `PUBLICATION REF MATERIAL` | `PUBLICATIONS/REFERENCE MAT'L` | 19,530 | 14,226 |
| `PRINTING AND REPRODUCTION` | `PRINTING & REPRODUCTION` | 19,305 | 12,635 |
| `DISTRICT OFFICE RENT - PRIVATE` | `DISTRICT OFFICE RENT (PRIVATE)` | 13,425 | 10,245 |
| `EQUIPMENT MAINTENANCE` | `MAINTENANCE / REPAIRS` | 12,904 | 9,889 |
| `COMP HARDWARE PURCH - $25000` | `COMPUTER HARDW PURCH LESS THAN $25,000` | 10,535 | 1,898 |
| `TRAVEL REIMBURSEMENT` | `TRAVEL SUBSISTENCE` | 10,161 | 7,394 |
| `DC TEL TOLLS (TRANSFER)` | `DC TELECOM TOLLS (TRANSFER)` | 7,797 | 6,239 |
| `DC TEL EQUIP (TRANSFER)` | `DC TELECOM EQUIP (TRANSFER)` | 7,788 | 6,077 |
| `DC TEL SERVICE (TRANSFER)` | `DC TELECOM SERV (TRANSFER)` | 7,731 | 6,081 |
| `WEB DEV,HOSTNG,EMAIL & REL SVC` | `WEB DEV HST,EMAIL & RLTD SERV` | 6,708 | 4,438 |
| `DISTRICT OFC TEL TOLLS (TRFR)` | `DISTR OFF TELECOM TOLL (TRNSF)` | 6,666 | 5,305 |
| `JANITORIAL & MAINTENANCE SVCS` | `JANITORIAL AND MAINT SERV` | 5,759 | 4,301 |
| `DISTRICT OFC TEL EQUIP (TRFR)` | `DISTR OFF TELECOM EQ (TRANSF)` | 5,160 | 4,057 |
| `NON-TECHNOLOGY SERVICE CONTRCT`, `NON TECHNOLOGY SERVICE CONTRCT` | `NON-TECHNOLOGY SERVICE CONTR` | 3,726 | 2,861 |
| `EQUIPMENT PURCHASE - $25000` | `OFFICE EQUIP PURCH LESS THAN $25,000` | 2,103 | 700 |
| `AUTOMOBILE LEASES` | `AUTOMOBILE LEASE` | 1,917 | 1,318 |
| `HABITATION EXPENSES` | `HABITATION EXPENSE` | 1,847 | 1,349 |
| `TRAINING EXPENSES` | `TRAINING` | 1,832 | 997 |
| `RECORDING (TRANSFER)` | `RECORDING - (TRANSFER)` | 1,810 | 1,044 |
| `DISTRICT OFFICE RENT - FEDERAL` | `DISTRICT OFFICE RENT (FEDERAL)` | 1,386 | 835 |
| `FURNITURE - $25000` | `FURNITURE AND FIXTURE LESS THAN $25,000` | 1,155 | 237 |
| `TRANSIT BENEFITS-DISTRICT OFC` | `TRANSIT BENEFITS-DSTR OFFICES` | 1,084 | 906 |
| `AUTOMOBILE EXPENSES` | `AUTO EXPENSES` | 774 | 432 |
| `EQUIPMENT RENTAL` | `EQUIP RENTAL (EFF 1/3/03)` | 713 | 458 |
| `COMP SOFTWARE PURCH - $10000` | `COMPUTER SOFTW PURCH LESS THAN $10,000` | 631 | 224 |

- From 2010 Q4 a quantity can hang on the label, `OFFICE SUPPLIES (OUTSIDE) QTY - 2`: cut it with `regexp_replace(description, ' QTY - .*', '')`. The right-hand counts are of the bare label.
- `COMP HARDWARE PURCH` falls for another reason: until 2010 Q3 each computer had a line.
- `BOTTLED WATER` becomes `WATER` in 2011 Q3.

### 2021 Q4

The labels changed a quarter before the new categories were really used. In **2021 Q4 everything moved to one of the new labels**, and the split came in 2022 Q1:

| Until 2021 Q3 | In 2021 Q4 | From 2022 Q1 |
|---|---|---|
| `COMMERCIAL TRANSPORTATION` | all `AIRFARE COMMERCIAL TRANSPORT` | that and `NON-AIRFARE COMMERCIAL TRANSP` |
| `TAXI/PARKING/TOLLS` | all `TAXI/RIDE SHARE` | that, `PARKING`, `TOLLS` and `WI-FI ON TRAVEL` |
| `PRINTING & REPRODUCTION` | all `FRANKABLE PRINTING & REPROD` | that and `NON-FRANKABLE PRINTING & REPRO` |
| `TELECOMSRV/EQ/TOLL CHARGE`, about 3,300 lines and $5 million to $5.7 million a quarter | all `FRANKABLE TELECOM/TELETOWNHALL` | mostly `UTILITIES`; the frankable label keeps town halls |

To compare over the break, add up the group. For telephone and internet, add `UTILITIES` too, so the series cannot be separated from electricity and water after 2021.

Other labels that start or stop: `TRAVEL SUBSISTENCE` last used 2017 Q2 (the [glossary](https://www.house.gov/the-house-explained/open-government/statement-of-disbursements/glossary-of-terms) says not since 2015); `CLIPPING SERVICE` to 2021 Q2; `RECORDING - (TRANSFER)` to 2021 Q4; `AGENCY DETAILEES` to 2022 Q3; `FIELD HEARING SUPPORT COST` from 2017 Q3; `LEGISLATIVE PLNNG FOOD AND BEV` and `NAFI` from 2018 Q1; `CHID CARE TUITION BENEFIT` (as spelt) from 2020 Q1; `PER DIEM MEALS & INCIDENTALS` from 2022 Q2; `VEHICLES >=$25,000` from 2023 Q4; `SOFTWARE LESS THAN $500` becomes `$1000` in 2025 Q3.

Some labels are spelt with and without an apostrophe, a slash or double spaces. From 2022 Q4 group by code.

## Program: `program` and `program_code`

What the money is for, one level below the office. 308 names in 69 quarters: 85 end before 2016, 117 go on over it and 106 start after. Those that end early are of 2009 and 2010 above all, such as `LEADERSHIP LUMP SUM PERSONNEL` and `NONPERSONNEL`, so a program is followed back to 2016 more easily than to 2009. The names exist in all quarters, 114 to 156 a year; the codes *from 2022 Q4*, when program and code go [one to one](https://usgpo.github.io/innovation/resources/CDTF20220929/SOD-Additional-Fields-September-29-2022.pptx), nearly: `COMMUNICATIONS`, `COMMUNICATION SERVICES` and `PROJECT MANAGEMENT` each have two codes, and `OCE00`, `10800` and `CXMXX` two names.

- `OTHER`, `OFFICIAL EXPENSES OF MEMBERS`, is the Members' Representational Allowance: 79% of the lines and 44% of the money since 2022 Q4. It also holds [vacant seats and older caucus lines](offices_and_members.md#how-an-office-is-named).
- `EXPEN` is the spending of committees and leadership, `SOEXP` salaries of officers and employees, `APEXP` the Appropriations Committee.
- `INTRN`, [intern allowances](member_allowances.md#interns), starts in 2019 Q2.
- `DOSMR` is the residential security of Members, paid by the Sergeant at Arms and not from a Member's allowance; `ESSJ6` the supplement after January 6, 2021.
- `WWSOE`, `GREEN & GOLD CAP SALARIES`, pays veterans and Gold Star family fellows, going by the job titles.

All 185 codes, 2022 Q4 to 2026 Q3:

| `program_code` | `program` | Rows | $ million | Quarters |
|---|---|---:|---:|---|
| `OTHER` | OFFICIAL EXPENSES OF MEMBERS | 1,534,449 | 3,283.10 | all |
| `AE400` | GOVERNMENT CONTRIBUTIONS | 86,762 | 1,532.48 | all |
| `EXPEN` | GENERAL EXPENDITURES | 116,063 | 835.68 | all |
| `SOEXP` | SALARIES OFFICERS & EMPLOYEES | 31,318 | 555.35 | all |
| `PERSN` | PERSONNEL | 5,285 | 110.70 | all |
| `APEXP` | APPROPRIATIONS COMMITTEE | 4,899 | 101.22 | all |
| `50000` | NETWORK SERVICES | 1,051 | 98.46 | all |
| `ADMIN` | ADMIN AND OPS | 35,243 | 76.34 | all |
| `INTRN` | INTERN ALLOWANCES | 42,886 | 72.52 | all |
| `NONPS` | NON - PERSONNEL | 17,977 | 61.55 | all |
| `DRAFT` | DRAFTING LEGISLATION | 1,900 | 55.85 | all |
| `TRANS` | CONGRESSIONAL TRANSITION | 3,473 | 31.78 | all |
| `WWSOE` | GREEN & GOLD CAP SALARIES | 2,881 | 29.84 | all |
| `4750D` | CELLULAR | 228 | 29.34 | all |
| `10580` | ENTERPRISE LICENSES | 71 | 28.59 | 2023Q1 to 2026Q3 |
| `B8910` | PROJECT MANAGEMENT | 481 | 24.83 | all |
| `50100` | WIDE AREA NETWORK | 1,591 | 22.78 | all |
| `EDSAP` | ENTERPRISE DATA STORAGE | 366 | 22.53 | all |
| `NETEX` | NET EXPENSE OF EQUIPMENT | 4,785 | 21.55 | all |
| `DOSMR` | RESIDENTIAL SECURITY PROGRAM | 10,788 | 20.88 | all |
| `EITSY` | ENTERPRISE INFRASTRUCTURE TECH | 378 | 20.75 | all |
| `CBROM` | COMMITTEE BROADCAST ROOM | 671 | 19.76 | all |
| `CCARE` | CHILD CARE CENTER | 3,038 | 17.04 | all |
| `AUDIT` | AUDIT ADVISORY INVESTIGATION | 541 | 16.21 | all |
| `MAILP` | MAIL AND PACKAGE DELIVERY | 352 | 16.11 | all |
| `MAILD` | DIGITAL MAIL | 55 | 15.57 | all |
| `FINPS` | PEOPLESOFT FINANCIALS | 594 | 14.75 | all |
| `MODRN` | HOUSE MODERNIZATION INITIATIVE | 420 | 14.02 | all |
| `DREX1` | DOCTOR STAFF & EQUIPMENT-NAVY | 42 | 13.57 | all |
| `47500` | TELECOMMUNICATIONS | 725 | 13.50 | all |
| `AE130` | EMPLOYEE COMPENSATION FUND | 23 | 13.34 | all |
| `50500` | CAMPUS NETWORKING | 473 | 13.17 | all |
| `95000` | COMMUNICATIONS EQUIPMENT | 358 | 12.55 | all |
| `WEBSL` | WEB SOLUTIONS | 867 | 12.51 | all |
| `89200` | COMMUNICATIONS | 2,946 | 11.54 | all |
| `4750K` | DO LONG DISTANCE | 191 | 10.53 | all |
| `89700` | COMMUNICATION SERVICES | 355 | 8.94 | all |
| `LRUSC` | USC CODIFICATION & MAINTENANCE | 249 | 8.46 | all |
| `LOCML` | LIBRARY OF CONGRESS MAILREIMB | 357 | 8.29 | all |
| `29900` | FURNITURE AND REFURBISHMENT | 602 | 7.03 | all |
| `50600` | HOUSE TECHNICAL SUPPORT | 84 | 6.97 | all |
| `93800` | CDN ENHANCE | 589 | 6.92 | all |
| `IAMXX` | IDENTITY ACCESS MANAGEMENT | 258 | 6.89 | all |
| `OCE00` | OFFICE CONGRESSIONAL CONDUCT | 2,061 | 6.88 | all |
| `CRENW` | CANNON RENEWAL | 462 | 6.67 | all |
| `10530` | ENTERPRISE TECHNOLOGY SYSTEMS | 120 | 6.49 | all |
| `4750I` | DC LOCAL SERVICE | 305 | 6.46 | all |
| `JAWS1` | JOINT AUDIBLE WARNING SYSTEM | 35 | 6.31 | all |
| `OTRVL` | OVERSEAS TRVL CAP POLICE REIMB | 145 | 6.22 | all |
| `LIMSY` | LIMS | 204 | 5.92 | all |
| `DOSEC` | MEMB DSTOFF SECUR ASSMNT | 1,605 | 5.75 | all |
| `89800` | COORDINATING SERVICES | 167 | 5.70 | 2023Q2 to 2026Q3 |
| `89600` | COMMUNICATIONS SERVICES | 1,622 | 5.53 | all |
| `ATLAS` | ATLAS | 319 | 5.31 | all |
| `86100` | CENTRAL WAREHOUSE/RCVG INIT | 58 | 5.21 | all |
| `CAOEQ` | CAO EQUIPMENT PROGRAM | 164 | 5.05 | all |
| `89500` | CAMPUS VOICE NETWORK ENHANCE | 321 | 4.98 | all |
| `REMDY` | REMEDY/CTS ACTIVITY | 117 | 4.82 | all |
| `CSAXX` | CONGRESSIONAL STAFF ACADEMY | 1,843 | 4.45 | all |
| `CLOUD` | CLOUD SERVICES | 237 | 4.21 | 2022Q4 to 2026Q1 |
| `HRSOP` | HOUSE RECORDING STUDIO OPS | 362 | 4.13 | all |
| `AE100` | SUPPLIES AND MATERIALS | 2,328 | 4.05 | all |
| `TELOP` | TELEPHONE OPERATORS | 11 | 3.88 | 2022Q4 to 2026Q1 |
| `SCRPX` | SUBSCRIPTIONS | 28 | 3.80 | all |
| `HRSBO` | HRS COMMITTEE BROADCAST OPS | 152 | 3.61 | all |
| `RAPID` | RAPID ALERT SYSTEM PILOT PROG | 5 | 3.53 | 2024Q4 to 2026Q3 |
| `AOCML` | AOC MAIL IPAC | 344 | 3.46 | all |
| `10500` | NETWORK SERVICES-OTHER | 315 | 3.39 | all |
| `BENCM` | BENEFITS AND COMPENSATION | 127 | 3.36 | all |
| `93300` | PROCESS & PROCEDURES | 75 | 3.34 | all |
| `P3016` | MICROSOFT COPILOT | 2 | 2.94 | 2025Q3 to 2026Q3 |
| `29901` | MODULAR FURNITURE | 257 | 2.85 | all |
| `SPTSY` | SUPPORT SYSTEMS OPERATIONS | 233 | 2.78 | all |
| `AE3GX` | MISC - GRATUITIES | 67 | 2.73 | all |
| `DIGIT` | DIGITAL SERVICE | 160 | 2.71 | 2023Q2 to 2026Q3 |
| `HWTRP` | HOUSE-WIDE TRAINING PROGRAMS | 114 | 2.56 | 2022Q4 to 2026Q2 |
| `RESTA` | FOOD SERVICE | 206 | 2.49 | all |
| `NMEMO` | NEW MEMBERS ORIENTATION | 432 | 2.48 | 2022Q4 to 2025Q4 |
| `EVSXX` | ELECTRONIC VOTING SYSTEM | 69 | 2.41 | all |
| `WELLP` | HOUSE WELLNESS PROGRAM | 480 | 2.37 | all |
| `57800` | CONSOLIDATED SERVICE CENTER | 59 | 2.32 | 2023Q1 to 2026Q3 |
| `P3007` | 508 ACCESSIBILITY & MOD | 134 | 2.28 | 2023Q4 to 2026Q3 |
| `85700` | FINISH SCHEDULE | 417 | 2.24 | all |
| `4750E` | PBX SWITCH MAINTENANCE | 17 | 2.05 | 2023Q1 to 2026Q3 |
| `P3015` | BUDGET & ACCOUNTING SOLUTION | 13 | 2.05 | 2025Q3 to 2026Q3 |
| `HRSFC` | HRS FLOOR COVERAGE | 152 | 1.98 | all |
| `10800` | EXERCISES ACTIVITY | 286 | 1.87 | all |
| `ENTAR` | ENTERPRISE ARCHITECTURE | 126 | 1.85 | all |
| `84900` | CARPET SERVICES | 337 | 1.82 | all |
| `CBADM` | ADMIN (COMM ROOM) | 361 | 1.81 | all |
| `29800` | CABINET & FINISHING SERVICES | 2,035 | 1.68 | all |
| `4750C` | TELEPHONES | 69 | 1.65 | all |
| `CRDAS` | DISTRIBUTED ANTENNA SERVICES | 49 | 1.64 | 2022Q4 to 2026Q2 |
| `CCHAS` | CAPITOL COMPLEX HEALTH& SAFETY | 20 | 1.58 | 2023Q2 to 2026Q3 |
| `HRSER` | EVENT ROOM AV | 144 | 1.57 | all |
| `B8920` | COMMUNICATIONS | 126 | 1.53 | all |
| `10532` | ENTERPRISE MOBILITY AND E-FAX | 58 | 1.43 | all |
| `85000` | DRAPERY & UPHOLSTERY SERVICES | 711 | 1.39 | all |
| `ESSJ6` | EMERG SECURITY SUPPL JAN 6 | 70 | 1.30 | 2022Q4 to 2024Q3 |
| `CBLIF` | LIFECYCLE (COMM ROOM) | 283 | 1.20 | all |
| `P3011` | HOUSE FLOOR AUDIO UPGRADE | 28 | 1.20 | 2025Q2 to 2026Q2 |
| `SHRPT` | SHAREPOINT DEVELOPMENT | 55 | 1.19 | 2023Q1 to 2026Q2 |
| `TECHM` | TECHNICAL MANAGEMENT | 74 | 1.08 | all |
| `CMSEC` | COMMUNICATIONS SECURITY | 447 | 1.05 | all |
| `BX001` | TECHNOLOGY SERVICES | 17 | 1.03 | 2026Q1 to 2026Q3 |
| `P3008` | CYBERSECURITY OTKA PROJECT | 4 | 0.98 | 2023Q4 |
| `HRSFH` | HRS FIELD HEARING | 2,107 | 0.94 | all |
| `CXMXX` | CUSTOMER EXPERIENCE MANAGEMENT | 98 | 0.93 | all |
| `P3014` | PS PEOPLESOFT IMAGE UPGRADE | 45 | 0.92 | 2025Q3 to 2026Q3 |
| `ISTSV` | ACCESS INFO SYST TECH SERVICES | 37 | 0.86 | all |
| `ITSVM` | CAO IT SERVICE MANAGEMENT | 53 | 0.85 | all |
| `87000` | ASSET OPERATIONS | 229 | 0.84 | all |
| `PDFEE` | POSTAL DELIVERY FEE | 43 | 0.83 | 2024Q1 to 2026Q2 |
| `P3009` | HRIS UPGRADE | 11 | 0.82 | 2024Q1 to 2025Q1 |
| `WWADM` | GREEN CAP EXPENSES | 2,469 | 0.77 | all |
| `AE3AX` | MISCELLANEOUS AUTOMOBILES | 438 | 0.77 | all |
| `P3010` | AVAYA HOUSE ERS UPGRADE | 12 | 0.72 | 2024Q4 to 2025Q1 |
| `P3005` | ORM APPIAN SOFTWARE PLATFORM | 15 | 0.70 | 2023Q4 to 2024Q4 |
| `P3006` | E-FORMS PHASE 2 PROJECT | 10 | 0.68 | 2023Q4 to 2024Q3 |
| `ESCOP` | ESCALATIONS OPERATIONS | 45 | 0.64 | 2023Q2 to 2026Q3 |
| `4750H` | DC LONG DISTANCE | 146 | 0.63 | all |
| `CEPEX` | CONGRESSIONAL EXCELLENCE PRGM | 99 | 0.61 | 2025Q1 to 2026Q3 |
| `CSWNG` | CANNON RENEWAL SWING SPACE | 86 | 0.56 | 2022Q4 to 2025Q4 |
| `CONEV` | CAO CONFERENCES AND EVENTS | 604 | 0.56 | 2024Q2 to 2026Q3 |
| `DIGAT` | ENTERPRISE DIGITAL AUTOMATION | 17 | 0.54 | 2026Q1 to 2026Q3 |
| `VMTRS` | VENDOR MANAGEMENT TRANSITION | 12 | 0.52 | 2024Q4 to 2025Q1 |
| `CAOTV` | CAO TV PROGRAM | 81 | 0.52 | all |
| `CTRTL` | CHILD CARE CENTER TRAINING | 155 | 0.48 | all |
| `P3003` | DISTRICT OFFICE WI-FI | 24 | 0.46 | 2023Q4 to 2025Q3 |
| `GYMNA` | HOUSE EXERCISE FACILITY | 58 | 0.42 | 2022Q4 to 2026Q1 |
| `29902` | NEW MEMBER FURNITURE PROGRAM | 86 | 0.40 | 2022Q4 to 2026Q2 |
| `HLPMX` | HOUSE LOGISTICS PROJECT MGMT | 34 | 0.40 | 2026Q1 to 2026Q3 |
| `B8970` | COMMUNICATION SERVICES | 13 | 0.39 | 2022Q4 to 2025Q3 |
| `MOD14` | WEBEOC MODERNIZATION PROJECT | 11 | 0.38 | 2026Q1 to 2026Q3 |
| `DOSMC` | RESIDENTIAL SECURITY CYBER | 61 | 0.38 | 2023Q4 to 2026Q3 |
| `SAFET` | CAO SAFETY PROGRAM | 316 | 0.37 | all |
| `WKFLO` | WORKFLOW COORDINATION | 14 | 0.37 | 2025Q3 to 2026Q3 |
| `10400` | BROADCAST SERVICES | 175 | 0.32 | all |
| `HIDXX` | HOUSE INTERIOR DESIGN | 6 | 0.25 | 2026Q2 to 2026Q3 |
| `AE200` | OFFICIAL MAIL | 97 | 0.24 | all |
| `89400` | COMMUNITY SECURITY | 13 | 0.23 | 2024Q4 to 2026Q3 |
| `GUNDS` | GUNSHOT DETECTION SYSTEM | 1 | 0.20 | 2024Q4 |
| `TADEV` | OFFICE OF TALENT & DEVELOPMENT | 329 | 0.20 | 2024Q2 to 2026Q3 |
| `P3013` | AVAYA VIRTUAL MIGRATION | 11 | 0.18 | 2025Q4 to 2026Q3 |
| `CONVT` | CONVENTIONS | 486 | 0.18 | 2024Q1 to 2026Q3 |
| `DOSE2` | MEMB DSTOFF SECUR ASSMNT OTH | 1,482 | 0.16 | 2022Q4 to 2025Q4 |
| `SABTR` | SEC. AWARENESS BRIEFING- TRVL | 1,114 | 0.15 | 2024Q4 to 2026Q3 |
| `94500` | PAGING | 17 | 0.14 | 2023Q1 to 2025Q3 |
| `RGDAS` | RAYBURN GARAGE CELLULAR DAS | 5 | 0.14 | 2023Q4 to 2024Q2 |
| `OELED` | OFFICIAL EXPENSES - LEADERSHIP | 118 | 0.12 | 2022Q4 to 2026Q2 |
| `MOD15` | CMTE ARCHIVE AND RECORDS MGMT | 11 | 0.12 | 2026Q1 to 2026Q3 |
| `TPDEV` | TRAINING PERSONNEL & DEVELOP | 150 | 0.12 | all |
| `MOD17` | CMS INNOVATION | 8 | 0.12 | 2026Q2 to 2026Q3 |
| `89100` | PROJECT MANAGEMENT | 20 | 0.11 | 2023Q1 to 2026Q1 |
| `P3012` | ENGINEERING QC STATION MOVE | 8 | 0.09 | 2025Q1 to 2025Q4 |
| `SCAMP` | SUMMER CAMP | 69 | 0.09 | 2023Q3 to 2026Q3 |
| `SAMXX` | CAO SOFTWARE ASSET MGT | 4 | 0.09 | 2023Q3 to 2023Q4 |
| `P3017` | MEDIA BROWSER REPLACEMENT PROJ | 1 | 0.07 | 2026Q3 |
| `P3001` | CAO CAREER TRAINING & PROF DEV | 1 | 0.06 | 2026Q1 |
| `AE3RX` | MISC - RECEPTIONS | 71 | 0.06 | all |
| `LRWEB` | NEW US CODE WEBSITE | 4 | 0.06 | 2026Q2 to 2026Q3 |
| `FAMRM` | FAMILY ROOM | 41 | 0.05 | all |
| `DSCTR` | DIST. SEC. SRVC. CENTER- TRVL | 380 | 0.05 | 2024Q4 to 2026Q3 |
| `4750L` | DO EQUIPMENT MAINTENANCE | 16 | 0.05 | 2022Q4 to 2025Q4 |
| `BX002` | BROADCAST COMMUNICATIONS | 3 | 0.04 | 2026Q3 |
| `RECPT` | RECEPTIONS | 60 | 0.03 | all |
| `10700` | SUPPORT TEAM | 22 | 0.03 | 2023Q3 to 2025Q4 |
| `INRES` | HOUSE INTERN RESOURCE OFFICE | 77 | 0.03 | 2024Q2 to 2026Q3 |
| `HCCCR` | HOUSE CHILD CARE RENOV | 33 | 0.03 | 2023Q3 to 2024Q1 |
| `89000` | MEMBER BRIEFING CENTER | 9 | 0.02 | 2023Q2 to 2024Q4 |
| `10600` | CAO SEAT MANAGEMENT | 8 | 0.02 | 2023Q1 to 2024Q1 |
| `MOD16` | FLAGTRACK 2.0 | 2 | 0.02 | 2026Q3 |
| `P3018` | PERSONNEL ONBOARDING PROJECT | 1 | 0.02 | 2026Q3 |
| `RC002` | REPUBLICAN POLICY COMMITTEE | 2 | 0.02 | 2022Q4 to 2023Q1 |
| `EMSUP` | EMERGENCY SUPPLEM - TRIAGE CTR | 10 | 0.02 | 2026Q1 |
| `CRVST` | CONSERVE STORE INSTALL ARTFCTS | 1 | 0.01 | 2026Q3 |
| `93900` | CHILD CARE CTR | 38 | 0.01 | 2023Q2 to 2026Q3 |
| `P3019` | SPEAKERS EVENT PORTAL | 1 | 0.01 | 2026Q3 |
| `4750J` | DO EQUIPMENT | 9 | 0.01 | 2023Q1 to 2023Q4 |
| `TRNSP` | ECMO TRANSPORTATION | 95 | 0.00 | all |
| `5010C` | FLAGSHIP | 2 | 0.00 | 2023Q4 |
| `CARES` | CARES SUPPLEMENTAL PL 116-136 | 3 | 0.00 | 2022Q4 to 2023Q1 |
| `BARBA` | BARBER | 1 | 0.00 | 2023Q2 |
| `B1050` | GENERAL EXPENSES | 9 | 0.00 | 2024Q1 to 2026Q3 |
| `NAFI1` | NAFI RETIREMENT | 2 | 0.00 | 2025Q4 |

## Appropriation: `appropriation`

The level above the office, printed as a heading in the books and in no CSV. The clean tables have it for all quarters: of 4,661,539 lines since 2016, all but 35 are found in their book ([how](clean_tables.md#appropriation-and-page-from-2016)). It tells apart what office and program do not: a leader's own budget from interns' pay, an officer's salaries from money without a year.

Headings stay as printed, so **one appropriation has several names**. Neighbours in a group below are the same money under another name where the quarters follow one another; the three spellings of officers' salaries were in use side by side. 54 headings, lines and dollars of all 69 quarters:

| Group | `appropriation` | Lines | $ million | Quarters |
|---|---|---:|---:|---|
| Members | `MEMBERS REPRESENTATION ALLOW` | 493,248 | 792.3 | 2009Q3 to 2010Q3 |
| | `MEMBERS REPRESENTATIONAL ALLOW` | 5,382,972 | 10,204.5 | 2010Q4 to 2026Q3 |
| | `INTERN ALLOWANCES` | 59,411 | 91.7 | 2019Q2 to 2026Q3 |
| Leadership | `HOUSE LEADERSHIP` | 39,053 | 229.8 | 2009Q3 to 2019Q4 |
| | `LEADERSHIP` | 43,772 | 200.7 | 2020Q1 to 2026Q3 |
| | `LEADERSHIP INTERN ALLOWANCES` | 174 | 0.3 | 2020Q3 to 2021Q4 |
| Committees | `SPECIAL & SELECT COMMITTEES` | 301,973 | 2,450.3 | all |
| | `COMMITTEES` | 3,294 | 38.7 | 2009Q3 to 2010Q3 |
| | `APPROPRIATIONS COMMITTEE` | 21,767 | 395.8 | 2010Q4 to 2026Q3 |
| | `HEARING ROOM ACTIVITIES` | 1,857 | 22.6 | 2009Q3 to 2020Q3 (44) |
| | `SPECIAL & SELECT COMM-NO YEAR` | 1,826 | 26.5 | 2020Q4 to 2026Q3 |
| | `COMMITTEE MAIL` | 323 | 0.0 | 2009Q3 to 2010Q3 |
| | `ALLOWANCES & EXPENSES - C MAIL` | 78 | 0.0 | 2020Q1 to 2026Q3 (26) |
| | `JOINT COMMITTEE ON TAXATION` | 13,674 | 192.4 | all |
| Officers | `SALARIES OFFICERS & EMPLOYEES` | 114,085 | 1,088.4 | 2009Q3 to 2026Q3 (61) |
| | `SALARIES, OFFICERS & EMPLOYEES` | 84,015 | 959.3 | 2010Q4 to 2021Q3 (27) |
| | `SALARIES, OFFICERS AND EMPLOYEES` | 44,953 | 541.1 | 2010Q4 to 2015Q4 (18) |
| | `CHIEF ADMINISTRATIVE OFFICER` | 76,986 | 933.4 | 2020Q2 to 2026Q3 |
| | `SALARIES OFCR EMPL NO YR FUND` | 1,393 | 12.3 | 2009Q3 to 2010Q3 |
| | `SOE NO YEAR` | 11,819 | 228.1 | 2010Q4 to 2026Q3 |
| | `SERGEANT AT ARMS NO YEAR` | 34,231 | 106.4 | 2014Q4 to 2026Q3 |
| | `LIFE CYCLE REPLACEMENT` | 627 | 8.1 | 2009Q3 to 2010Q3 |
| | `LIFE-CYCLE REPLACEMENT` | 1,678 | 81.3 | 2010Q4 to 2026Q3 |
| | `OEPPO` | 2,283 | 15.4 | 2009Q3 to 2014Q3 |
| | `CANNON RENEWAL` | 1,673 | 22.8 | 2014Q2 to 2026Q3 (48) |
| | `MODULAR FURNITURE PROGRAM NY` | 319 | 1.1 | 2009Q3 to 2010Q3 |
| | `HIR MODERNIZATION INITIATIVES` | 317 | 8.8 | 2021Q2 to 2026Q3 (21) |
| | `HOUSE TECHNICAL SUPPORT` | 22 | 0.0 | 2009Q3 to 2015Q3 (8) |
| | `HOUSE WELLNESS PROGRAM` | 1 | 0.1 | 2020Q4 |
| | `STAFF HR INFORMATION SYSTEM` | 1 | 0.0 | 2009Q4 |
| | `ATTENDING PHYSICIAN` | 15,154 | 68.6 | all |
| | `ATTENDING PHYSICIAN SUPPLEM` | 5 | -0.0 | 2009Q3 to 2010Q3 (2) |
| | `ATTENDING PHYSICIAN SUPPLEMENT` | 158 | 2.1 | 2010Q4 to 2021Q3 (12) |
| House-wide | `ALLOWANCES & EXPENSES` | 206,530 | 1,484.0 | all |
| | `GOVERNMENT CONTRIBUTIONS` | 327,968 | 3,954.7 | 2014Q1 to 2026Q3 |
| | `ALLOWANCES & EXPENSES-NO YEAR` | 17,950 | 65.1 | 2010Q4 to 2026Q3 |
| | `ALLOWANCES & EXPENSES-C ETHICS` | 2,932 | 9.5 | 2020Q4 to 2026Q3 |
| | `ALLW/EXP-TRANSITION ACTIVITIES` | 126 | 1.6 | 2009Q3 to 2010Q3 |
| | `TRANSITION ACTIVITIES` | 8,037 | 76.2 | 2014Q3 to 2026Q3 |
| | `MISC RECOVERIES & REFUNDS` | 2 | 0.0 | 2009Q3 to 2009Q4 |
| Revolving funds | `STATIONERY REVOLVING FUND` | 50,888 | 74.8 | all |
| | `NET EXPENSES OF EQUIPMENT` | 2,499 | 3.6 | 2009Q3 to 2010Q3 |
| | `NET EXPENSES - EQUIP REVOL FND` | 24,366 | 61.7 | 2010Q4 to 2026Q3 |
| | `NET EXP OF TELECOMMUNICATIONS` | 1,443 | 15.5 | 2009Q3 to 2010Q3 |
| | `TELECOM REVOLVING FUND` | 4,465 | 179.3 | 2010Q4 to 2026Q3 |
| | `HOUSE CHILD CARE CENTER` | 563 | 1.1 | 2009Q3 to 2010Q3 |
| | `CHILD CARE` | 197 | 0.0 | 2010Q4 to 2011Q1 |
| | `CHILD CARE REVOLVING FUND` | 9,610 | 36.9 | 2011Q1 to 2026Q3 |
| | `HOUSE SERVICES REVOLVING FUND` | 1,093 | 12.3 | all |
| | `HOUSE RECORDING STUDIO` | 34 | 0.4 | 2009Q3 to 2010Q3 |
| | `RECORDING STUDIO REVOLVING FND` | 115 | 3.2 | 2011Q4 to 2026Q3 (24) |
| | `PAGE REVOLVING FUND` | 286 | 0.5 | 2009Q3 to 2010Q3 |
| | `PAGE SCHOOL REVOLVING FUND` | 175 | 0.3 | 2010Q4 to 2013Q3 |
| | `PAGE DORM PHONE COSTS` | 9 | 0.0 | 2009Q4 |

- Benefits stood under `ALLOWANCES & EXPENSES` until `GOVERNMENT CONTRIBUTIONS` began in 2014 Q1; some lines did to 2016 Q3. For benefits, use the program `GOVERNMENT CONTRIBUTIONS`, the same in all years.
- The CAO's offices left the salaries heading for `CHIEF ADMINISTRATIVE OFFICER` in 2020 Q2.
- Interns of leadership and committees are under the heading of their office since 2022: [who pays interns](member_allowances.md#interns).
- The front of each book gives the balance of each appropriation under [other, shorter lists of names](printed_book.md#statement-of-accountability): all officers' headings, for one, are `Salaries, Officers and Employees`.

To follow the allowance of Members over the change of 2010 Q4:

```sql
select quarter, sum(amount_usd) as amount_usd
from duckdata.data.house.disbursements.transactions
where appropriation like 'MEMBERS REPRESENTATION%'
group by quarter
order by quarter;
```

## Sample query

An object code over time, with its label at the time:

```sql
with current_detail as (
    from duckdata.raw.house.disbursements.detail
    where (quarter, dd_sourced_at) in (
        select (quarter, max(dd_sourced_at)) from duckdata.raw.house.disbursements.detail group by quarter
    )
)
select quarter, trim(description) as label, count(*) as lines, sum(trim(amount)::decimal(18, 2)) as usd
from current_detail
where sort_sequence = 'DETAIL' and trim(budget_object_code) = '2107'
group by all
order by quarter;
```
