# CES national: identifiers and crosswalks

How a CES national series is identified, how its industry codes and hierarchy work, and how CES concepts line up
with the other datasets. Field definitions are in the [data dictionary](ces_data_dictionary.md); how the clean
tables decode the codes, what adds up and the join queries are in [clean_tables.md](clean_tables.md). Naming and the
reference vintage are in the [README](README.md).

## `series_id` anatomy

The id is positional and 13 characters long ([BLS series ID formats](https://www.bls.gov/help/hlpforma.htm)):

```
C E U 0 8 0 0 0 0 0 0 0 3
└─┘ │ └─┘ └─────────┘ └─┘
 │  │  │       │       └── 12-13  data_type_code   (03 = average hourly earnings of all employees)
 │  │  │       └────────── 6-11   6-digit NAICS-based code (000000 = the supersector total)
 │  │  └────────────────── 4-5    supersector_code (08 = private service-providing)
 │  └───────────────────── 3      seasonal         (U = not seasonally adjusted, S = adjusted)
 └──────────────────────── 1-2    survey prefix    (CE)
```

- Positions 4-11 together are `industry_code`; BLS prints it as `08-000000`.
- `raw.bls.ces.series` carries every component as a column, and the columns concatenate back to `series_id` on all 22,049 rows (2026-11-10 upload), so the id never needs parsing.
- There is no geography: every series is national, covering the 50 states and DC ([benchmark technical notes](https://www.bls.gov/web/empsit/cestn.htm)). Puerto Rico and the Virgin Islands are estimated only by the state and area program; BLS text stating their exclusion from the national total outright was not found (unverified).
- All codes are strings: `data_type_code` is not always numeric (`C1`, `C2`, `C3`, `RR`), and `supersector_code`/`industry_code` have leading zeros.

## Seasonal code

| `seasonal` | Series (2026-11-10 upload) | Notes |
|---|---:|---|
| `S` | 11,027 | Seasonally adjusted. Never has `M13` (annual average) rows |
| `U` | 11,022 | Not seasonally adjusted. Has `M13` rows, except data type `24` |

The two are separate estimates of the same thing: never add them. Most (industry, data type) pairs exist in both forms. The exceptions:

| Only as | Data types | Count |
|---|---|---:|
| `S` | `19`, `20`, `25`, `36`, `37` (quarterly averages), `21`, `22`, `23` (1-, 3-, 6-month diffusion), `26` (3-month average change) | 19 series |
| `U` | `24` (12-month diffusion), `C1`, `C2`, `C3`, `RR` (survey rates) | 6 series |
| `U` | `01` for 8 industries that have no adjusted counterpart (850 `U` against 842 `S`): the residential / nonresidential splits `20238101`, `20238102`, `20238201`, `20238202`, `20238301`, `20238302`, `20238901`, `20238902` | 8 series |

Where both forms exist they cover the same months, with one exception: `CES9091999901` (Other Federal government) starts 1975 `M01`, its `U` twin 1975 `M03`.

## Supersectors and the aggregation hierarchy

`raw.bls.ces.supersector` has 22 codes. They are not 22 disjoint sectors: 5 are cross-cutting aggregates and several nest inside others.

```
00 Total nonfarm
├── 05 Total private
│   ├── 06 Goods-producing
│   │   ├── 10 Mining and logging
│   │   ├── 20 Construction
│   │   └── 30 Manufacturing
│   │       ├── 31 Durable goods
│   │       └── 32 Nondurable goods
│   └── 08 Private service-providing
│       ├── 40 Trade, transportation, and utilities
│       │   ├── 41 Wholesale trade
│       │   ├── 42 Retail trade
│       │   ├── 43 Transportation and warehousing
│       │   └── 44 Utilities
│       ├── 50 Information
│       ├── 55 Financial activities
│       ├── 60 Professional and business services
│       ├── 65 Private education and health services
│       ├── 70 Leisure and hospitality
│       └── 80 Other services
└── 90 Government
07 Service-providing = 08 + 90
```

Every identity in the tree holds exactly in all-employee jobs (checked 2026 `M09`, both adjustments), except `40` = `41` + `42` + `43` + `44`, which holds only to within 500 jobs because the components are published to one decimal and the total to none. Which rows may be summed is in [clean_tables.md](clean_tables.md#what-adds-up).

- A supersector's own total is not always `<SS>000000`: wholesale trade is `41420000` and utilities `44220000` (supersector + NAICS sector 42 / 22); there is no `41000000` or `44000000`.
- Total nonfarm is the top for all employees and women; total private is the top for every other measure ([HOM calculation](https://www.bls.gov/opub/hom/ces/calculation.htm)). That is why hours and earnings do not exist under `00`, `07` or `90`.

## Industry codes

`raw.bls.ces.industry` has 850 codes, all used by `raw.bls.ces.series`. `industry_code` = `supersector_code` (2) + a 6-digit code derived from NAICS 2022: a NAICS code right-padded with zeros (`10211000` is NAICS 211 in supersector 10), except where CES combines or splits NAICS industries, where the code is a CES construct ([ce.txt](https://download.bls.gov/pub/time.series/ce/ce.txt)). Codes are stable only within a NAICS vintage: [classification vintages](methodology_and_comparability.md#classification-vintages).

### `naics_code` is free text

| Form | Rows | Example |
|---|---:|---|
| Plain NAICS code, 2 to 6 digits | 703 | `211`, `2123`, `212114` |
| `-` (no NAICS equivalent) | 37 | The aggregates `00`-`10`, `30`-`32`, `40`, `42`, `43`, `55`, `60`, `65`, `70`, and all 21 government rows |
| Lists and partials | 110 | `21221,3,9` (= 212210, 212230, 212290), `3274,9`, `part 238` |

- A supersector that coincides with one NAICS sector carries that sector's code instead of `-` (`20000000` is `23`).
- Government (`90`) is defined by ownership, not by NAICS sector 92: federal, state and local government establishments of any industry (hospitals, education, utilities, the Postal Service) are in `90` and absent from the private industry with the same activity.
- `10` Mining and logging is NAICS 21 plus logging (NAICS 1133), the only part of NAICS sector 11 in scope.
- The 703 plain codes are 15 two-digit, 73 three-digit, 216 four-digit, 268 five-digit and 131 six-digit.
- The clean tables carry it twice: verbatim as `naics_text` (`-` nulled) and, where it is one code, as `naics_code` in the OEWS workbook form (706 industries, all private; rules in [clean_tables.md](clean_tables.md#rules-column-by-column)).

### `display_level` and `sort_sequence`

`sort_sequence` (1 to 850) orders the codes as BLS prints them, roughly a depth-first walk of the hierarchy, and `display_level` is the indentation:

| `display_level` | Codes | Typical content |
|---:|---:|---|
| 0 | 1 | Total nonfarm |
| 1 | 4 | `05`, `06`, `07`, `08` |
| 2 | 11 | Supersectors |
| 3 | 19 | Major industry sectors: durable and nondurable goods, wholesale, retail, transportation and warehousing, utilities, the 2-digit NAICS sectors inside `10`, `55`, `60`, `65`, `70`, and federal, state and local government |
| 4 | 84 | 3-digit NAICS (73), CES combinations and government groups |
| 5 | 249 | 4-digit NAICS (216), combinations, government detail |
| 6 | 316 | 5-digit NAICS (268) and combinations |
| 7 | 166 | 6-digit NAICS (131) and combinations |

The file has no parent column, and "the nearest preceding row (by `sort_sequence`) with a smaller `display_level`" is only an approximation of the parent. Checked against all-employee unadjusted 2025 values and the "Next Highest Published Level" column of [CES Published Series](https://www.bls.gov/web/empsit/cesseriespub.htm) (fetched 2026-11-10; the only authoritative parent, not in the lake):

| Where | What the nearest-preceding rule gives | Actual |
|---|---|---|
| Level 1 (`05`, `06`, `07`, `08`) | All four under `00` | `05` and `07` are under `00`; `06` and `08` are under `05`. The four overlap and sum to 2.57 x total nonfarm |
| Level 2 (the 11 supersectors `10` ... `90`) | All under `08` Private service-providing, the last level-1 row | `10`, `20`, `30` are under `06`; `40` ... `80` under `08`; `90` under `07` |
| `90919999` Other Federal government (level 5, listed after `90919120` U.S. Postal Service, level 4) | Under the Postal Service | A component of `90911000` Federal, except U.S. Postal Service (= `90916220` + `90919110` + `90919999`, exact); BLS lists `90910000` as its next level |
| `2023810x` ... `2023890x`, and the level-5 and level-6 rows that follow `20238002` | Under `20238002` Nonresidential specialty trade contractors | Under `20238000` Specialty trade contractors (level 5) and its 4-digit groups (level 6) |

Levels can also be skipped (`10113300` Logging is level 5 directly under level 2), so "level 4" is not a synonym for "3-digit NAICS".

### Overlapping aggregates and incomplete detail

Even with the right parent, children do not always partition it: of the 280 industries with at least one row beneath them, the all-employee children (2025, unadjusted) sum to the parent within rounding for 244, exceed it for 12 and fall short for 24. Only `display_level` = 2 sums to total nonfarm ([what adds up](clean_tables.md#what-adds-up)).

Alternative aggregates published beside the industries they are made of, at the same `display_level`:

| Code | Name | Overlaps |
|---|---|---|
| `20238001`, `20238002` | Residential / nonresidential specialty trade contractors | Together equal `20238000`, which is also split into `20238100`, `20238200`, `20238300`, `20238900` |
| `20238101`/`02`, `20238201`/`02`, `20238301`/`02`, `20238901`/`02` | Residential / nonresidential split of each 4-digit specialty trade group | Each pair equals its `202381/2/3/900` group, which is also split by 5-digit NAICS. These 8 exist only unadjusted, from 2001 |
| `31336001` | Motor vehicles and parts (NAICS 3361, 3362, 3363) | = `31336100` + `31336200` + `31336300`, all also listed under `31336000` |
| `65620001` | Health care (NAICS 621, 622, 623) | = `65621000` + `65622000` + `65623000`, all also listed under `65620000` |
| `55523150` | Investment banking and securities intermediation | Part of `55523200`, listed before it under `55523000` |

Summing every child of `20000000`, `20238000`, `31336000`, `65620000` or `55523000` therefore double-counts (ratios 1.40 to 1.78).

For 24 parents the published children cover only part of the parent, because the remaining detail is not published (`43492100` Couriers and express delivery services has one child covering 22% of it). Detail series also start later than their parents, so before 1990 almost no parent can be rebuilt from its children.

### `publishing_status`

One or two letters stating which measures BLS publishes for the industry: a base letter, optionally followed by an overtime letter ([ce.txt](https://download.bls.gov/pub/time.series/ce/ce.txt), table 3 of [CES Published Series](https://www.bls.gov/web/empsit/cesseriespub.htm)). The data-type sets were computed from `raw.bls.ces.series` (unadjusted series, ignoring the diffusion and rate series attached to `00`, `05` and `30`) and match the code exactly for every industry.

| Status | Industries | BLS definition | Data types present |
|---|---:|---|---|
| `A` | 364 | AE, women, PE; hours and earnings for AE and PE | `01` `02` `03` `06` `07` `08` `10` `11` `12` `13` `16` `17` `30` `31` `32` `34` `35` `56` `57` `81` `82` |
| `AO` | 48 | `A` + overtime for AE and PE | `A` set + `04` `09` `15` `33` `58` `83` |
| `AT` | 13 | `A` + overtime for AE only | `A` set + `04` `15` `58` |
| `B` | 66 | AE and women | `01` `10` |
| `C` | 234 | AE only | `01` |
| `E` | 106 | AE with hours and earnings; women | `01` `02` `03` `10` `11` `12` `13` `16` `17` `56` `57` |
| `ET` | 10 | `E` + overtime for AE | `E` set + `04` `15` `58` |
| `G` | 8 | AE with hours and earnings | `01` `02` `03` `11` `12` `13` `16` `17` `56` `57` |
| `H` | 1 | AE, women, PE with PE hours and earnings | `01` `06` `07` `08` `10` `30` `31` `32` `34` `35` `81` `82` |

`D`, `F` and a standalone `O`, `P` or `T` are defined by BLS but do not occur. Overtime suffixes occur only in manufacturing (`30`, `31`, `32`). The status does not predict release timing.

## Data types by availability

`data_type_code` sets the unit and meaning of `value`; definitions and formulas are in [methodology_and_comparability.md](methodology_and_comparability.md#derived-measures). AE = all employees, PE = production and nonsupervisory employees.

| Codes | Measure | Series (`S` + `U`) | Earliest observation | Supersectors |
|---|---|---:|---|---|
| `01` | All employees (AE) | 842 + 850 | 1939 `M01` | all 22 |
| `10` | Women employees | 608 + 608 | 1959 `M01` (12 series; total nonfarm from 1964) | all 22 |
| `06` | Production and nonsupervisory employees (PE) | 426 + 426 | 1939 `M01` | private only |
| `02`, `03`, `11` | AE weekly hours, hourly earnings, weekly earnings | 549 + 549 each | 2006 `M03` | private only |
| `12`, `13` | AE real weekly and hourly earnings | 549 + 549 each | 2006 `M03` | private only |
| `16`, `17`, `56`, `57` | AE aggregate hours and payrolls, and their indexes | 549 + 549 each | 2006 `M03` | private only |
| `04`, `15`, `58` | AE overtime hours, earnings excluding overtime, aggregate overtime hours | 71 + 71 each | 2006 `M03` | `30`, `31`, `32` |
| `07`, `08`, `30` | PE weekly hours, hourly earnings, weekly earnings | 426 + 426 each | 1939 `M01` | private only |
| `31`, `32` | PE real weekly and hourly earnings | 426 + 426 each | 1964 `M01` | private only |
| `34`, `35`, `81`, `82` | PE aggregate hours and payrolls, and their indexes | 426 + 426 each | 1939 `M01` | private only |
| `09`, `33`, `83` | PE overtime hours, earnings excluding overtime, aggregate overtime hours | 48 + 48 each | 1956 `M01` | `30`, `31`, `32` |
| `21`, `22`, `23` | Diffusion index, 1-, 3-, 6-month span | 2 + 0 each | 1991 `M01` | `05`, `30` |
| `24` | Diffusion index, 12-month span | 0 + 2 | 1991 `M01` | `05`, `30` |
| `25` | AE quarterly average | 5 + 0 | 1939 `M03` | `00`, `05`, `06`, `07`, `30` |
| `26` | AE 3-month average change | 2 + 0 | 1939 `M04` | `00`, `05` |
| `19`, `36` | AE and PE weekly hours, quarterly average | 2 + 0 each | 2006 `M06`, 1939 `M03` | `05`, `30` |
| `20`, `37` | AE and PE overtime hours, quarterly average | 1 + 0 each | 2006 `M06`, 1956 `M03` | `30` |
| `C1`, `C2`, `C3` | Collection rate at first, second, third closing | 0 + 1 each | 1981 | `00` |
| `RR` | Response rate at third closing | 0 + 1 | 2009 `M04` | `05` |

"Private only" means every supersector except `00`, `07` and `90`. Government (`90`) has only `01` and `10` ([HOM concepts](https://www.bls.gov/opub/hom/ces/concepts.htm)). `begin_year` clusters on two years: 10,418 series begin in 1990 and 10,311 in 2006 (2026-11-10 upload); only 108 begin in 1939.

## Other datasets

Concept and scope differences. Join keys, runnable queries and match rates are in [clean_tables.md](clean_tables.md#joins).

### QCEW

[QCEW](../qcew/README.md) is a quarterly census of jobs covered by unemployment insurance, published about 5 to 6 months after the quarter ([QCEW overview](https://www.bls.gov/cew/overview.htm)). CES depends on it twice:

- **Frame.** The CES sample is drawn from the BLS Longitudinal Database, built from QCEW records ([HOM design](https://www.bls.gov/opub/hom/ces/design.htm)). New firms reach the frame months after they open, which is the reason for the CES birth-death model.
- **Benchmark.** Each February the unadjusted March level of CES is replaced by a universe count that is about 97% QCEW: [annual benchmark](methodology_and_comparability.md#annual-benchmark).

So CES is anchored to QCEW in one month a year, and only up to the last benchmarked March.

| Aspect | CES national | QCEW |
|---|---|---|
| Source | Sample survey of about 622,000 worksites | Administrative count of all UI-covered establishments |
| Employment | Jobs paid in the pay period including the 12th | Same reference period, UI-covered jobs |
| Scope | Nonfarm payroll: excludes agriculture (except logging), private households; includes UI-exempt jobs such as railroads, some nonprofits and religious organizations, students | UI-covered: includes covered agriculture and private households; excludes railroads and other UI-exempt jobs |
| Pay | Regular payroll only; excludes irregular bonuses | Total quarterly wages including bonuses |
| Geography | Nation only (50 states and DC) | County, MSA, state, nation |
| Frequency and lag | Monthly, 3 weeks | Monthly employment within a quarterly release, 5 to 6 months |
| Seasonal adjustment | Both forms | Not adjusted: compare with unadjusted CES |
| Supersectors | `10` is NAICS 21 plus logging; government by ownership | Groups NAICS 11 with 21; has public administration. Do not join on supersector names |
| Industry history | Reconstructed on NAICS 2022 back to 1990 or earlier | Each year is on the NAICS version in force at the time ([QCEW industry classification](https://www.bls.gov/cew/classifications/industry/home.htm)), so detailed comparisons are sound only from 2022, or for industries unchanged across NAICS revisions |

Sources for the scope row: [HOM CES concepts](https://www.bls.gov/opub/hom/ces/concepts.htm), [HOM QCEW concepts](https://www.bls.gov/opub/hom/cew/concepts.htm), [CES FAQ](https://www.bls.gov/web/empsit/cesfaq.htm).

Size of the gap, March 2025, not seasonally adjusted, jobs (`data.bls.ces.monthly` against `data.bls.qcew.national_quarterly` `employment_month3` of 2025 Q1):

| | CES | QCEW | CES minus QCEW |
|---|---:|---:|---:|
| Total (`00000000`; ownership `all`) | 157,540,000 | 154,686,369 | +2.85 million (+1.8%) |
| Private (`05000000`; `private`) | 133,646,000 | 131,752,512 (including 1,113,783 in NAICS 11) | +1.89 million |
| Government (`90000000`; `federal` + `state` + `local`) | 23,894,000 | 22,933,857 | +0.96 million |

The gap is scope, not error: CES adds non-covered employment and drops most of agriculture. A national ratio far from this range indicates a mismatch of vintage, units or ownership.

### SAE: CES state and metro area (`sm`)

Same survey, sample, concepts and reference period, but estimated independently: states are not forced to sum to the national figure, and SAE is benchmarked and released on its own schedule. Supersector codes mean the same in both except `43` and `44` (here `43000000` is transportation and warehousing and utilities are `44220000`; in `sm`, `43000000` includes utilities and there is no `44`), and `sm` has `15000000`, which does not exist here. Diffusion indexes `21`-`24` average over industries here and over areas in `sm`. Details and the measured gaps are in the [SAE knowledge base](../sae/identifiers_and_crosswalks.md#ces-national).

### OEWS

[OEWS](../oews/README.md) estimates employment and wages by occupation, once a year, from a separate survey ([OEWS technical notes](https://www.bls.gov/oes/current/oes_tec.htm)). It shares the QCEW frame and the NAICS 2022 classification with CES but little else:

| Aspect | CES national | OEWS |
|---|---|---|
| Dimension | Industry only; no occupation | Occupation, by area or by industry (national) |
| Reference | Every month | May, built from six semiannual panels over three years |
| Employment level | Benchmarked to March QCEW | Scaled to the average of May and the previous November QCEW |
| Time series use | Designed for it | Discouraged by BLS ([OEWS FAQ](https://www.bls.gov/oes/oes_ques.htm)) |
| Wages | Average hourly earnings = payroll / hours paid, including overtime pay | Straight-time wage rates by occupation; excludes overtime pay and nonproduction bonuses |
| Scope | Nonfarm payroll | Similar, also excludes most of agriculture and private households |

- Levels: CES unadjusted total nonfarm for May 2025 is 159,032,000 against OEWS May 2025 All Occupations 155,495,730, 3.54 million (2.2%) apart, by scope (CES counts UI-exempt payroll jobs). Compare unadjusted CES, never adjusted, with OEWS.
- CES average hourly earnings and the OEWS mean hourly wage for the same industry differ by construction (overtime, hours paid, reference period). They are not substitutes.
- Valid uses together: OEWS occupational shares within an industry applied to a CES industry employment level for the same May; CES as the monthly indicator between OEWS annual points.

### Datasets outside the lake

| Dataset | Relation to CES national |
|---|---|
| Current Population Survey (household survey) | Published in the same Employment Situation release. Counts people, not jobs; includes the self-employed, agriculture, private households and people on unpaid leave; reference week rather than pay period. Levels and monthly changes differ by design ([comparison of the two surveys](https://www.bls.gov/web/empsit/ces_cps_trends.htm), [technical note](https://www.bls.gov/news.release/empsit.tn.htm)) |
| Consumer Price Index | Deflator for data types `12`, `13`, `31`, `32` (CPI-U for AE, CPI-W for PE). A month without CPI has no real earnings (October 2025) |

## References

| Document | What it covers |
|---|---|
| [BLS series ID formats](https://www.bls.gov/help/hlpforma.htm) | Official position table for the `CE` series id |
| [ce.txt](https://download.bls.gov/pub/time.series/ce/ce.txt) | README shipped with the files: series id, data type list, `publishing_status` letters (inaccurate in places; see the [sourcing file](../../../sourcing/bls/CES_current_employment_statistics_national.md#quirks)) |
| [CES Published Series](https://www.bls.gov/web/empsit/cesseriespub.htm) | Every CES industry with NAICS code, next-highest published level, AE start year and published data types |
| [CES industry classification overview](https://www.bls.gov/ces/naics/) | CES code structure under NAICS and the history of NAICS conversions |
| [HOM CES: calculation](https://www.bls.gov/opub/hom/ces/calculation.htm) | Aggregation path from basic cells to total nonfarm |
| [HOM CES: concepts](https://www.bls.gov/opub/hom/ces/concepts.htm) | Industry classification basis, scope of hours and earnings |
| [HOM CES: design](https://www.bls.gov/opub/hom/ces/design.htm) | QCEW-based sampling frame |
| [Technical notes for the CES national benchmark](https://www.bls.gov/web/empsit/cestn.htm) | Geographic coverage of the national estimates (50 states and DC) |
| [HOM QCEW: concepts](https://www.bls.gov/opub/hom/cew/concepts.htm) | QCEW coverage and comparison with CES and other programs |
| [QCEW overview](https://www.bls.gov/cew/overview.htm), [QCEW industry classification](https://www.bls.gov/cew/classifications/industry/home.htm) | QCEW timing; NAICS version used for each QCEW year |
| [CES FAQ](https://www.bls.gov/web/empsit/cesfaq.htm) | CES versus QCEW and CPS; earnings caveats |
| [Comparing the household and payroll surveys](https://www.bls.gov/web/empsit/ces_cps_trends.htm) | CES versus CPS concept table |
| [OEWS technical notes](https://www.bls.gov/oes/current/oes_tec.htm), [OEWS FAQ](https://www.bls.gov/oes/oes_ques.htm) | OEWS concepts, benchmark, time-series caveat |
