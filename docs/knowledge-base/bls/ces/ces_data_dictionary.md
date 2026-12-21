# CES national (`ce`) raw tables: data dictionary

## Lineage columns (every `duckdata.raw.bls.ces.*` table)

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `dd_effective_date` | DATE | Always populated. Per row in the data tables; constant across an upload in every other table. | Lineage ([ARCHITECTURE.md](../../../dev/ARCHITECTURE.md#lineage)): when, according to BLS's schedule, the row was meant to be first available. Data tables: the first day of the month after the reference month (`year` 2026, `period` `M10` -> 2026-11-01); an annual average (`M13`) of year Y is January 1 of Y+1. Nominal: a delayed release, a revision or a benchmark never moves it. `series` and the code tables carry no period, so it is the UTC calendar date of `dd_as_at_date`. |
| `dd_as_at_date` | TIMESTAMP WITH TIME ZONE | Always populated; constant across an upload. | Lineage: the file's HTTP `Last-Modified`, which identifies the BLS release vintage. A table keeps every upload fetched, and this is the only vintage marker: read the current one, the last `dd_sourced_at` holding the latest `dd_as_at_date` ([query](../../../sourcing/bls/README.md#which-upload-is-current)). An upper bound on when a row last changed, not a per-row revision date: BLS restamps the files at every Employment Situation and Real Earnings release. `period` (2019-11-01) and `seasonal` (2018-10-11) are static files. |
| `dd_sourced_at` | TIMESTAMP WITH TIME ZONE | Always populated; constant across an upload. | Lineage: UTC start (whole seconds) of the `dd-scrape` run that downloaded the file. A later run that finds the file unchanged writes nothing. Never earlier than `dd_as_at_date`. |

## Data tables: `duckdata.raw.bls.ces.data_*` (default `data_0_allcesseries`; every subset such as `data_00a_totalnonfarm_employment` has the same columns)

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `series_id` | VARCHAR | Always populated; padding stripped. | 13-char key, e.g. `CEU0800000003` ([anatomy](identifiers_and_crosswalks.md#series_id-anatomy)). Joins to `series.series_id`. The primary key is `series_id`, `year`, `period`. |
| `year` | SMALLINT | Always populated. | Reference year, 1939 to current. A SMALLINT: widen it before arithmetic (`year * 100` overflows INT16). Only 108 series start in 1939; most detailed series start in 1990, all-employee hours and earnings in 2006. |
| `period` | VARCHAR | Always populated. | `M01`-`M12` = reference month (the pay period that includes the 12th). `M13` = annual average: only on `U` series (not data type 24) and only for complete years. Quarterly data types 19, 20, 25, 36 and 37 appear only at `M03`/`M06`/`M09`/`M12`. Joins to `period.period`. |
| `value` | DOUBLE | Null only where BLS published `-` (unavailable): 3,902 rows, all with footnote `A` ([2025 lapse](methodology_and_comparability.md#the-2025-lapse-in-appropriations)). Otherwise always populated. | The observation, in the unit set by the data type ([units](methodology_and_comparability.md#units-and-precision)): employment and aggregates are in thousands. Every value is the decimal BLS printed, exactly. Negative values are real (data type 26). |
| `footnote_codes` | VARCHAR | Null when the source field is empty (about 99.7% of rows). | Codes from `footnote`, one or a comma-separated list (`E,F` occurs once): test membership. `P` (preliminary) marks the latest two months and carries a value. `A`, `B`, `D`, `E`, `F` come from the 2025 lapse. |

## `duckdata.raw.bls.ces.series`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `series_id` | VARCHAR | Always populated; unique (22,049 rows, 2026-11-10 upload). | Series key. Every data-table `series_id` is present here. |
| `supersector_code` | VARCHAR | Always populated. | 2-digit supersector, equal to chars 4-5 of `series_id`. Joins to `supersector`. Keep it as a string (leading zeros). |
| `industry_code` | VARCHAR | Always populated. | 8-digit CES industry code (supersector + 6-digit NAICS-based code), equal to chars 4-11 of `series_id`. Joins to `industry`. Codes are tied to the NAICS vintage (currently NAICS 2022) and can change at NAICS updates ([CES NAICS](https://www.bls.gov/ces/naics/)). |
| `data_type_code` | VARCHAR | Always populated. | 2-char measure code, equal to chars 12-13 of `series_id`: `01`-`83` or `C1`/`C2`/`C3`/`RR`. Joins to `datatype`. Sets the unit of `value`. |
| `seasonal` | VARCHAR | Always populated. | `S` = seasonally adjusted (11,027 series), `U` = not adjusted (11,022). Joins to `seasonal.seasonal_code`. |
| `series_title` | VARCHAR | Always populated. | Human-readable title combining measure, industry and adjustment. Up to 242 chars. |
| `footnote_codes` | VARCHAR | Null on 13,777 series; `I` on 8,272 (all `S`; 2026-11-10 upload). | `I` = seasonally adjusted independently: not summed into higher aggregates ([footnote `I`](methodology_and_comparability.md#footnote-i)). |
| `begin_year` | SMALLINT | Always populated. | First year with data (1939-2009). |
| `begin_period` | VARCHAR | Always populated. | First period with data: `M01`, `M03`, `M04` or `M06`. |
| `end_year` | SMALLINT | Always populated. | Last year with data. Always the current year: a dropped series is removed with its history. |
| `end_period` | VARCHAR | Always populated; varies by series. | Last period with data. Only 1,845 series reach the newest month (2026-11-10 upload) ([latest-month coverage](methodology_and_comparability.md#latest-month-coverage)). |

## `duckdata.raw.bls.ces.industry`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `industry_code` | VARCHAR | Always populated; unique (850 rows). | 8-digit CES industry code, the key used by `series.industry_code`. The first 2 digits are the supersector. |
| `naics_code` | VARCHAR | Always populated. The sentinel `-` (not null) appears on 37 aggregate rows, including all government rows. | Free-text NAICS reference: a code of 2-6 digits, a `part 238x` partial, or a list such as `21221,3,9` ([forms](identifiers_and_crosswalks.md#naics_code-is-free-text)). Not a join key without normalising; the clean tables' `naics_code` and `naics_text` are. |
| `publishing_status` | VARCHAR | Always populated. | Which measures BLS publishes for the industry: `A`, `AO`, `AT`, `B`, `C`, `E`, `ET`, `G` or `H` ([meanings](identifiers_and_crosswalks.md#publishing_status)). |
| `industry_name` | VARCHAR | Always populated. | Industry title, e.g. `Total nonfarm`. |
| `display_level` | TINYINT | Always populated. | Print indentation, 0 (total nonfarm) to 7. Not a NAICS digit count and not a tree; only level 2 sums to total nonfarm ([details](identifiers_and_crosswalks.md#display_level-and-sort_sequence)). |
| `selectable` | BOOLEAN | Always populated (mapped from `T`/`F`). | BLS UI flag. Always true in current data. |
| `sort_sequence` | SMALLINT | Always populated. | Display order of the hierarchy (1-850). |

## `duckdata.raw.bls.ces.supersector`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `supersector_code` | VARCHAR | Always populated; unique (22 rows). | `00` total nonfarm, `05` total private, `06` goods-producing, `07` service-providing, `08` private service-providing, `10` mining and logging, `20` construction, `30` manufacturing (`31` durable, `32` nondurable), `40` trade, transportation and utilities (`41` wholesale, `42` retail, `43` transportation and warehousing, `44` utilities), `50` information, `55` financial activities, `60` professional and business services, `65` private education and health services, `70` leisure and hospitality, `80` other services, `90` government. Codes overlap: do not sum across them ([tree](identifiers_and_crosswalks.md#supersectors-and-the-aggregation-hierarchy)). |
| `supersector_name` | VARCHAR | Always populated. | Supersector title. |

## `duckdata.raw.bls.ces.datatype`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `data_type_code` | VARCHAR | Always populated; unique (41 rows). | Measure code ([ce.datatype](https://download.bls.gov/pub/time.series/ce/ce.datatype)): `01`-`83` and the survey rates `C1`, `C2`, `C3`, `RR`. Which exist where: [availability](identifiers_and_crosswalks.md#data-types-by-availability); units: [units](methodology_and_comparability.md#units-and-precision); formulas: [derived measures](methodology_and_comparability.md#derived-measures). |
| `data_type_text` | VARCHAR | Always populated. | Label including unit and base year, e.g. `ALL EMPLOYEES, THOUSANDS`. |

## `duckdata.raw.bls.ces.period`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `period` | VARCHAR | Always populated; unique (13 rows). | `M01`-`M12` months and `M13` annual average. Join key for the data tables' `period`. |
| `mm` | VARCHAR | Always populated; padding stripped. | Short label: `JAN`...`DEC`, and `AN AV` for `M13`. |
| `month` | VARCHAR | Always populated; padding stripped. | Long label, e.g. `January`, or `Annual Average` for `M13`. |

## `duckdata.raw.bls.ces.seasonal`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `seasonal_code` | VARCHAR | Always populated (2 rows). | `S` = seasonally adjusted, `U` = not seasonally adjusted. Join key for `series.seasonal`. |
| `seasonal_text` | VARCHAR | Always populated. | Label for the code. |

## `duckdata.raw.bls.ces.footnote`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `footnote_code` | VARCHAR | Always populated; unique (7 rows). | Codes ([ce.footnote](https://download.bls.gov/pub/time.series/ce/ce.footnote)): `A` = data unavailable, `B` = the 2025 annual average omits October, `D` = the 2025 annual average omits one observation, `E` = affected by the 2025 lapse, `F` = initial release of October 2025 data, `I` = seasonally adjusted independently, `P` = preliminary. Where each occurs: [lapse table](methodology_and_comparability.md#the-2025-lapse-in-appropriations). |
| `footnote_text` | VARCHAR | Always populated. | Footnote wording as published. |
