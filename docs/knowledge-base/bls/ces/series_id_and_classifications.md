# CES national: series ID and classifications

How a CES national series is identified and how its code systems work. Field definitions are in the [data dictionary](ces_data_dictionary.md). Counts are from the files stamped 2026-11-06 13:30 GMT (data through October 2026) and were computed on `ce.series`, `ce.industry` and `ce.data.0.AllCESSeries`.

## `series_id` anatomy

The id is positional and 13 characters long ([BLS series ID formats](https://www.bls.gov/help/hlpforma.htm), [ce.txt](https://download.bls.gov/pub/time.series/ce/ce.txt) section 3):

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
- `ces.series` carries every component as a column, and the columns concatenate back to `series_id` on all 22,049 rows, so the id never needs parsing.
- A series is one (adjustment, industry, measure) combination. There is no geography: every series is national, covering the 50 states and DC ([benchmark technical notes](https://www.bls.gov/web/empsit/cestn.htm)). Puerto Rico and the Virgin Islands are estimated only by the state and area program; BLS text stating their exclusion from the national total outright was not found (unverified).
- `data_type_code` is not always numeric (`C1`, `C2`, `C3`, `RR`), and `supersector_code`/`industry_code` have leading zeros. All codes are strings.
- [ce.txt](https://download.bls.gov/pub/time.series/ce/ce.txt) gives the `series_id` length as 17. That is the padded field width in the file, not the id length.

## Seasonal code

| `seasonal` | Series | Notes |
|---|---:|---|
| `S` | 11,027 | Seasonally adjusted. Never has `M13` (annual average) rows |
| `U` | 11,022 | Not seasonally adjusted. Has `M13` rows, except data type `24` |

Most (industry, data type) pairs exist in both forms. The exceptions:

| Only as | Data types | Count |
|---|---|---:|
| `S` | `19`, `20`, `25`, `36`, `37` (quarterly averages), `21`, `22`, `23` (1-, 3-, 6-month diffusion), `26` (3-month average change) | 19 series |
| `U` | `24` (12-month diffusion), `C1`, `C2`, `C3`, `RR` (survey rates) | 6 series |
| `U` | `01` for 8 industries that have no adjusted counterpart (850 `U` against 842 `S`): the residential / nonresidential splits `20238101`, `20238102`, `20238201`, `20238202`, `20238301`, `20238302`, `20238901`, `20238902` | 8 series |

Where both forms exist they cover the same months, with one exception: `CES9091999901` (Other Federal government, `S`) starts 1975 `M01`, its `U` twin `CEU9091999901` 1975 `M03`.

The [CES FAQ](https://www.bls.gov/web/empsit/cesfaq.htm) says the flat files hold only seasonally adjusted data. That is wrong for the files as served.

## Supersectors and the aggregation hierarchy

`ces.supersector` has 22 codes. They are not 22 disjoint sectors: 5 are cross-cutting aggregates and several nest inside others.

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

Checked on data type `01` for 2026 `M09`, both `S` and `U`: `00` = `05` + `90`, `05` = `06` + `08`, `07` = `08` + `90`, `06` = `10` + `20` + `30`, `30` = `31` + `32`, `08` = `40` + `50` + `55` + `60` + `65` + `70` + `80`, and `90` = federal + state + local, all exactly. `40` equals `41` + `42` + `43` + `44` only to within rounding (0.1 to 0.5 thousand), because the components are published to one decimal and the total to none.

Consequences:

- Never sum across all `supersector_code` values or all `industry_code` values. Pick one level of the tree.
- A supersector's own total is not always `<SS>000000`. Wholesale trade is `41420000` and utilities `44220000` (supersector + NAICS sector 42 / 22); there is no `41000000` or `44000000`. Join through `supersector_code` plus `display_level`, or look the code up, rather than constructing it.
- The five supersectors BLS calls major aggregates (`00`, `05`, `06`, `07`, `08`) have a single industry each, the `000000` total.
- BLS builds the estimates bottom-up: basic cells roll up through 6-, 5-, 4- and 3-digit levels to major industry sectors, supersectors, and finally total private and total nonfarm. Total nonfarm is the top for all employees and women; total private is the top for every other measure ([HOM calculation](https://www.bls.gov/opub/hom/ces/calculation.htm)). That is why hours and earnings series do not exist under `00`, `07` or `90`.
- Sums of published children can differ from a published parent in the last digit because each series is rounded separately.

## Industry codes

`ces.industry` has 850 codes; all 850 are used by `ces.series`.

### Structure

`industry_code` = `supersector_code` (2) + a 6-digit code derived from NAICS. The 6 digits are a NAICS code right-padded with zeros (`10211000` is NAICS 211 in supersector 10), except where CES combines or splits NAICS industries, where the code is a CES construct ([ce.txt](https://download.bls.gov/pub/time.series/ce/ce.txt): "the industry code used in the survey corresponds to the NAICS code, except in those cases where multiple industries have been combined").

The current vintage is NAICS 2022 ([HOM concepts](https://www.bls.gov/opub/hom/ces/concepts.htm)). Codes are stable only within a NAICS vintage; see [revisions_and_breaks.md](revisions_and_breaks.md#classification-vintages).

### `naics_code` is free text

| Form | Rows | Example |
|---|---:|---|
| Plain NAICS code, 2 to 6 digits | 703 | `211`, `2123`, `212114` |
| `-` (no NAICS equivalent) | 37 | The aggregates `00`-`10`, `30`-`32`, `40`, `42`, `43`, `55`, `60`, `65`, `70`, and all 21 government rows |
| Lists and partials | 110 | `21221,3,9` (= 212210, 212230, 212290), `3274,9`, `part 238` |

- A supersector that coincides with one NAICS sector carries that sector's code instead of `-` (`20000000` is `23`).
- Government (`90`) is defined by ownership, not by NAICS sector 92: federal, state and local government establishments of any industry (hospitals, education, utilities, the Postal Service) are in `90` and absent from the private industry with the same activity. All 21 codes under `90` have `naics_code` `-`.
- `10` Mining and logging is NAICS 21 plus logging (NAICS 1133), the only part of NAICS sector 11 in scope.
- The 703 plain codes are 15 two-digit, 73 three-digit, 216 four-digit, 268 five-digit and 131 six-digit.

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

The file has no parent column. `display_level` is an indentation depth for BLS tables, not a tree, and "the nearest preceding row (by `sort_sequence`) with a smaller `display_level`" is only an approximation of the parent. Checked against all-employee (`01`, `U`) 2025 values and against the "Next Highest Published Level" column of [CES Published Series](https://www.bls.gov/web/empsit/cesseriespub.htm) (fetched 2026-11-10; that column is the only authoritative parent and is not in the lake):

| Where | What the nearest-preceding rule gives | Actual |
|---|---|---|
| Level 1 (`05`, `06`, `07`, `08`) | All four under `00` | `05` and `07` are under `00`; `06` and `08` are under `05`. The four overlap and sum to 2.57 x total nonfarm |
| Level 2 (the 11 supersectors `10` ... `90`) | All under `08` Private service-providing, the last level-1 row | `10`, `20`, `30` are under `06`; `40` ... `80` under `08`; `90` under `07` |
| `90919999` Other Federal government (level 5, listed after `90919120` U.S. Postal Service, level 4) | Under the Postal Service | A component of `90911000` Federal, except U.S. Postal Service (= `90916220` + `90919110` + `90919999`, exact); BLS lists `90910000` as its next level |
| `2023810x` ... `2023890x`, and the level-5 and level-6 rows that follow `20238002` | Under `20238002` Nonresidential specialty trade contractors | Under `20238000` Specialty trade contractors (level 5) and its 4-digit groups (level 6) |

Levels can also be skipped (`10113300` Logging is level 5 directly under level 2), so "level 4" is not a synonym for "3-digit NAICS", and 133 of 850 rows sit more than one level below the row above them in the tree.

### Overlapping aggregates and incomplete detail

Even with the right parent, children do not always partition it. Of the 280 industries that have at least one row beneath them, the all-employee children (2025, `U`) sum to the parent within rounding for 244, exceed it for 12 and fall short for 24.

**Alternative aggregates that overlap their siblings** (each is published beside the industries it is made of, at the same `display_level`):

| Code | Name | Overlaps |
|---|---|---|
| `20238001`, `20238002` | Residential / nonresidential specialty trade contractors | Together equal `20238000`, which is also split into `20238100`, `20238200`, `20238300`, `20238900`. BLS rakes the pair to the published total ([HOM calculation](https://www.bls.gov/opub/hom/ces/calculation.htm)) |
| `20238101`/`02`, `20238201`/`02`, `20238301`/`02`, `20238901`/`02` | Residential / nonresidential split of each 4-digit specialty trade group | Each pair equals its `202381/2/3/900` group, which is also split by 5-digit NAICS. These 8 have `01` only as `U` series, from 2001 |
| `31336001` | Motor vehicles and parts (NAICS 3361, 3362, 3363) | = `31336100` + `31336200` + `31336300`, all also listed under `31336000` |
| `65620001` | Health care (NAICS 621, 622, 623) | = `65621000` + `65622000` + `65623000`, all also listed under `65620000` |
| `55523150` | Investment banking and securities intermediation | Part of `55523200`, listed before it under `55523000` |

Summing every child of `20000000`, `20238000`, `31336000`, `65620000` or `55523000` therefore double-counts (ratios 1.40 to 1.78).

**Incomplete detail.** For 24 parents the published children cover only part of the parent, because the remaining detail is not published (BLS publishes a series only where sample and disclosure standards are met). Examples: `43492100` Couriers and express delivery services has one child covering 22% of it; `80813000` 45%; `32311500` Dairy product manufacturing 33%. Detail series also start later than their parents (most in 1990), so before 1990 almost no parent can be rebuilt from its children.

**What does partition total nonfarm.** `display_level` = 2 (the 11 supersector totals `10000000`, `20000000`, `30000000`, `40000000`, `50000000`, `55000000`, `60000000`, `65000000`, `70000000`, `80000000`, `90000000`) sums to `00000000` exactly in every month from 1939, `S` and `U` (1,054 months each, maximum difference 0). No other `display_level` does: for March 2025 `U`, levels 3 to 7 sum to 140,644; 162,414; 141,457; 71,709 and 40,881 thousand against 157,540.

### `publishing_status`

One or two letters stating which measures BLS publishes for the industry. The single letters are defined in [ce.txt](https://download.bls.gov/pub/time.series/ce/ce.txt) and in table 3 of [CES Published Series](https://www.bls.gov/web/empsit/cesseriespub.htm); [ce.txt](https://download.bls.gov/pub/time.series/ce/ce.txt) also defines the overtime letters `O` (AE and PE overtime), `P` (PE overtime) and `T` (AE overtime) and says the status is "one or two character(s)", but never spells out a two-letter value; the data confirm they are a base letter plus an overtime letter. The data-type sets below were computed from `ces.series` (`U` series, ignoring the diffusion and rate series attached to `00`, `05` and `30`) and match the code exactly for every industry.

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

`D`, `F` and a standalone `O`, `P` or `T` are defined by BLS but do not occur. Overtime suffixes occur only in manufacturing (`30`, `31`, `32`), the only sector where overtime hours are collected.

## Data types by availability

`data_type_code` sets the unit and meaning of `value`. Definitions and formulas are in [measures_and_methodology.md](measures_and_methodology.md). Availability in the 2026-11-06 files:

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

"Private only" means every supersector except `00`, `07` and `90`. Government (`90`) has only `01` and `10`: CES produces no hours or earnings for government ([HOM concepts](https://www.bls.gov/opub/hom/ces/concepts.htm)).

`begin_year` in `ces.series` clusters on two years: 10,418 series begin in 1990 (the start of most detailed NAICS-basis employment and PE series) and 10,311 in 2006 (all AE hours and earnings). Only 108 series begin in 1939.

## References

| Document | What it covers |
|---|---|
| [BLS series ID formats](https://www.bls.gov/help/hlpforma.htm) | Official position table for the `CE` series id |
| [ce.txt](https://download.bls.gov/pub/time.series/ce/ce.txt) | README shipped with the files: series id, data type list, `publishing_status` letters (inaccurate in places; see the [sourcing file](../../../sourcing/bls/CES_current_employment_statistics_national.md)) |
| [CES Published Series](https://www.bls.gov/web/empsit/cesseriespub.htm) | Every CES industry with NAICS code, next-highest published level, AE start year and published data types |
| [CES industry classification overview](https://www.bls.gov/ces/naics/) | CES code structure under NAICS and the history of NAICS conversions |
| [HOM: calculation](https://www.bls.gov/opub/hom/ces/calculation.htm) | Aggregation path from basic cells to total nonfarm |
| [HOM: concepts](https://www.bls.gov/opub/hom/ces/concepts.htm) | Industry classification basis, scope of hours and earnings |
| [Technical notes for the CES national benchmark](https://www.bls.gov/web/empsit/cestn.htm) | Geographic coverage of the national estimates (50 states and DC) |
