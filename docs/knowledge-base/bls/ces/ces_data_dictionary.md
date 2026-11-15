# CES national (`ce`) raw tables: data dictionary

## Data tables: `lake.raw.bls.ces.data_*` (default `ces.data_0_allcesseries`; every subset such as `ces.data_00a_totalnonfarm_employment` has the same columns)

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `series_id` | VARCHAR | Always populated; padding stripped. | 13-char key: `CE` + seasonal (`S`/`U`) + 8-char `industry_code` (first 2 = `supersector_code`) + 2-char `data_type_code`, e.g. `CEU0800000003` ([BLS series ID formats](https://www.bls.gov/help/hlpforma.htm)). Joins to `ces.series.series_id`. The primary key is `series_id`, `year`, `period`. |
| `year` | SMALLINT | Always populated. | Reference year, 1939 to current. A SMALLINT: widen it before arithmetic (`year * 100` overflows INT16). Only 108 series start in 1939. Most detailed series start in 1990, and all-employee hours and earnings start in 2006. |
| `period` | VARCHAR | Always populated. | `M01`-`M12` = reference month, where the reference period is the pay period that includes the 12th ([HOM concepts](https://www.bls.gov/opub/hom/ces/concepts.htm)). `M13` = annual average. It appears only on `U` series (not on data type 24) and only for complete years. Quarterly data types 19, 20, 25, 36 and 37 appear only at `M03`/`M06`/`M09`/`M12`. Joins to `ces.period.period`. |
| `value` | DOUBLE | Null only where BLS published `-` (unavailable). In the 2026-11-10 vintage that is 3,902 rows, all with footnote `A`: 3,901 at 2025 `M10` and 1 at 2025 `M09`. Otherwise always populated. | The observation, in the unit set by the data type. Every value is the decimal BLS printed, exactly: employment x 1,000 is a whole number of jobs on every row and no value has more than 2 decimals. Employment and aggregates are in thousands, hours are weekly hours, earnings are dollars (real earnings in 1982-84 dollars), and indexes and diffusion are index points. Collection and response rates are percent. Negative values are real, for example datatype 26 (3-month average change). |
| `footnote_codes` | VARCHAR | Null when the source field is empty (about 99.7% of rows). When present it holds one code or a comma-separated list (`E,F` occurs once). | Codes from `ces.footnote`. `P` (preliminary) marks the latest two months. `A`, `B`, `D`, `E` and `F` relate to the 2025 lapse in appropriations. A null value always has `A`, but `P` rows do carry values. |
| `dd_effective_date` | DATE | Always populated; varies per row, always the first day of a month. | Lineage: when, according to BLS's schedule, the observation was meant to be first available: the first day of the month after the reference month (`year` 2026, `period` `M10` -> 2026-11-01; 1939 `M01` -> 1939-02-01). An annual average (`M13`) of year Y is January 1 of Y+1, the month December's release first carries it (2025 `M13` -> 2026-01-01). Nominal: derived from `year` and `period` alone, so a delayed release (October 2025), a revision or a benchmark never moves it. |
| `dd_as_at_date` | TIMESTAMP WITH TIME ZONE | Always populated; constant across the table. | Lineage: when, according to the source, the data was last modified: the file's HTTP `Last-Modified`, which identifies the BLS release vintage. Each fetch replaces the table, and BLS overwrites history in place on revisions and benchmarks, so this column is the only vintage marker. It is an upper bound on when a row last changed, not a per-row revision date: BLS restamps the file at every Employment Situation and Real Earnings release whether or not a value changed. |
| `dd_sourced_at` | TIMESTAMP WITH TIME ZONE | Always populated; constant across the table. | Lineage: when we started to fetch this batch: UTC start (whole seconds) of the `dd-scrape` run that downloaded the file. A later run that finds the file unchanged leaves it as it is. Never earlier than `dd_as_at_date`. |

## `lake.raw.bls.ces.series`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `series_id` | VARCHAR | Always populated; unique (22,049 rows). | Series key. The layout is described in the data table above. Every data-table `series_id` is present here. |
| `supersector_code` | VARCHAR | Always populated. | 2-digit supersector, equal to chars 4-5 of `series_id`. Joins to `ces.supersector`. Keep it as a string (leading zeros). |
| `industry_code` | VARCHAR | Always populated. | 8-digit CES industry code (supersector + 6-digit NAICS-based code), equal to chars 4-11 of `series_id`. Joins to `ces.industry`. Codes are tied to the NAICS vintage (currently NAICS 2022) and can change at NAICS updates ([CES NAICS](https://www.bls.gov/ces/naics/)). |
| `data_type_code` | VARCHAR | Always populated. | 2-char measure code, equal to chars 12-13 of `series_id`: `01`-`83` or `C1`/`C2`/`C3`/`RR`. Joins to `ces.datatype`. This is the field that sets the unit of `value`. |
| `seasonal` | VARCHAR | Always populated. | `S` = seasonally adjusted (11,027 series), `U` = not adjusted (11,022). Joins to `ces.seasonal.seasonal_code`. Adjustment uses X-13ARIMA-SEATS ([CES seasonal adjustment](https://www.bls.gov/web/empsit/cesseasadj.htm)). |
| `series_title` | VARCHAR | Always populated. | Human-readable title combining measure, industry and adjustment. Up to 242 chars; the README's figure of 104 is wrong. |
| `footnote_codes` | VARCHAR | Null on 13,777 series; `I` on 8,272 (all `S`). | `I` = seasonally adjusted independently, meaning it is not summed into higher aggregates. Only meaningful on `S` series. |
| `begin_year` | SMALLINT | Always populated. | First year with data (1939-2009). |
| `begin_period` | VARCHAR | Always populated. | First period with data: `M01`, `M03`, `M04` or `M06`. Never `M13`, despite what [ce.txt](https://download.bls.gov/pub/time.series/ce/ce.txt) says. |
| `end_year` | SMALLINT | Always populated. | Last year with data. In the current vintage it is always the current year. |
| `end_period` | VARCHAR | Always populated; varies by series. | Last period with data. It is not uniform: in the 2026-11-10 vintage only 1,845 series reach `M10`, most stop at `M09`, and 2 rate series stop at `M08`. Do not assume a new month covers every series. |
| `dd_effective_date` | DATE | Always populated; constant. | Lineage: the file carries no period, so this is the UTC calendar date of `dd_as_at_date`: the day BLS posted the file. It moves with every re-upload. |
| `dd_as_at_date` | TIMESTAMP WITH TIME ZONE | Always populated; constant. | Lineage: source `Last-Modified`, i.e. the release vintage. |
| `dd_sourced_at` | TIMESTAMP WITH TIME ZONE | Always populated; constant. | Lineage: UTC start of the run that downloaded the file. |

## `lake.raw.bls.ces.industry`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `industry_code` | VARCHAR | Always populated; unique (850 rows). | 8-digit CES industry code, the key used by `ces.series.industry_code`. The first 2 digits are the supersector. |
| `naics_code` | VARCHAR | Always populated. The sentinel `-` (not null) appears on 37 aggregate rows, such as supersectors and government. | Free-text NAICS reference: a code of 2-6 digits, a `part 238x` partial, or a list such as `21221,3,9`. It is not a clean join key to QCEW or OEWS without normalising. Government is ownership-based (`-`), not NAICS 92. |
| `publishing_status` | VARCHAR | Always populated. | Which measures BLS publishes for the industry ([CES published series](https://www.bls.gov/web/empsit/cesseriespub.htm), [ce.txt](https://download.bls.gov/pub/time.series/ce/ce.txt)). `A` = AE, WE and PE with their hours and earnings. `B` = AE and WE. `C` = AE only. `E` = AE hours and earnings plus WE. `G` = AE with AWH and AHE. `H` = AE, WE, and PE hours and earnings. A second letter adds overtime measures: `O` = AE and PE overtime, `P` = PE overtime, `T` = AE overtime. Observed values are `A`, `AO`, `AT`, `B`, `C`, `E`, `ET`, `G` and `H`. |
| `industry_name` | VARCHAR | Always populated. | Industry title, e.g. `Total nonfarm`. |
| `display_level` | TINYINT | Always populated. | Print indentation, 0 (total nonfarm) to 7. Not a NAICS digit count and not a reliable roll-up key: only level 2 (the 11 supersector totals) sums to total nonfarm, and rows at one level can overlap (see [identifiers_and_crosswalks.md](identifiers_and_crosswalks.md#display_level-and-sort_sequence)). |
| `selectable` | BOOLEAN | Always populated (mapped from `T`/`F`). | BLS UI flag. It is always true in current data, so it carries no information. |
| `sort_sequence` | SMALLINT | Always populated. | Display order of the hierarchy (1-850). |
| `dd_effective_date` | DATE | Always populated; constant. | Lineage: the file carries no period, so this is the UTC calendar date of `dd_as_at_date`: the day BLS posted the file. It moves with every re-upload. |
| `dd_as_at_date` | TIMESTAMP WITH TIME ZONE | Always populated; constant. | Lineage: source `Last-Modified`. |
| `dd_sourced_at` | TIMESTAMP WITH TIME ZONE | Always populated; constant. | Lineage: UTC start of the run that downloaded the file. |

## `lake.raw.bls.ces.supersector`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `supersector_code` | VARCHAR | Always populated; unique (22 rows). | Codes: `00` total nonfarm, `05` total private, `06` goods-producing, `07` service-providing, `08` private service-providing, `10` mining and logging, `20` construction, `30` manufacturing (`31` durable, `32` nondurable), `40` trade, transportation and utilities (`41` wholesale, `42` retail, `43` transportation and warehousing, `44` utilities), `50` information, `55` financial activities, `60` professional and business services, `65` private education and health services, `70` leisure and hospitality, `80` other services, `90` government. Several codes are overlapping aggregates, so do not sum across them. |
| `supersector_name` | VARCHAR | Always populated. | Supersector title. |
| `dd_effective_date` | DATE | Always populated; constant. | Lineage: the file carries no period, so this is the UTC calendar date of `dd_as_at_date`: the day BLS posted the file. It moves with every re-upload. |
| `dd_as_at_date` | TIMESTAMP WITH TIME ZONE | Always populated; constant. | Lineage: source `Last-Modified`. |
| `dd_sourced_at` | TIMESTAMP WITH TIME ZONE | Always populated; constant. | Lineage: UTC start of the run that downloaded the file. |

## `lake.raw.bls.ces.datatype`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `data_type_code` | VARCHAR | Always populated; unique (41 rows). | Measure code ([ce.datatype](https://download.bls.gov/pub/time.series/ce/ce.datatype); definitions in [HOM concepts](https://www.bls.gov/opub/hom/ces/concepts.htm)). AE = all employees, PE = production and nonsupervisory employees.<br>Employment, in thousands: `01` AE, `06` PE, `10` women.<br>AE hours and earnings: `02` average weekly hours (AWH), `03` average hourly earnings (AHE), `04` overtime hours (manufacturing only), `11` average weekly earnings (AWE), `15` AHE excluding overtime.<br>PE hours and earnings: `07`, `08`, `09`, `30`, `33`.<br>Real earnings in 1982-84 dollars: `12`, `13` (AE, deflated by CPI-U) and `31`, `32` (PE, deflated by CPI-W).<br>Indexes: `16`, `17` (AE, 2007=100) and `34`, `35` (PE, 2002=100).<br>Aggregates in thousands: `56`-`58` (AE) and `81`-`83` (PE).<br>Diffusion indexes (0-100): `21`-`24`, for 1-, 3-, 6- and 12-month spans.<br>Quarterly averages (S only): `19`, `20`, `25`, `36`, `37`.<br>`26`: 3-month average change in AE.<br>Survey rates, in percent: `C1`-`C3` (collection rate at the 1st, 2nd and 3rd release, total nonfarm) and `RR` (response rate, total private), added 2024-12-06 ([notice](https://www.bls.gov/ces/notices/2024/ces-collection-rates-have-been-added-to-the-online-public-database.htm)). |
| `data_type_text` | VARCHAR | Always populated. | Label including unit and base year, e.g. `ALL EMPLOYEES, THOUSANDS`. |
| `dd_effective_date` | DATE | Always populated; constant. | Lineage: the file carries no period, so this is the UTC calendar date of `dd_as_at_date`: the day BLS posted the file. It moves with every re-upload. |
| `dd_as_at_date` | TIMESTAMP WITH TIME ZONE | Always populated; constant. | Lineage: source `Last-Modified`. |
| `dd_sourced_at` | TIMESTAMP WITH TIME ZONE | Always populated; constant. | Lineage: UTC start of the run that downloaded the file. |

## `lake.raw.bls.ces.period`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `period` | VARCHAR | Always populated; unique (13 rows). | `M01`-`M12` months and `M13` annual average. This is the join key for the data tables' `period` column. |
| `mm` | VARCHAR | Always populated; padding stripped. | Short label: `JAN`...`DEC`, and `AN AV` for `M13`. |
| `month` | VARCHAR | Always populated; padding stripped. | Long label, e.g. `January`, or `Annual Average` for `M13`. |
| `dd_effective_date` | DATE | Always populated; constant. | Lineage: the file carries no period, so this is the UTC calendar date of `dd_as_at_date`: the day BLS posted the file. It moves with every re-upload. |
| `dd_as_at_date` | TIMESTAMP WITH TIME ZONE | Always populated; constant. | Lineage: source `Last-Modified`. The file is static, last changed 2019-11-01. |
| `dd_sourced_at` | TIMESTAMP WITH TIME ZONE | Always populated; constant. | Lineage: UTC start of the run that downloaded the file. |

## `lake.raw.bls.ces.seasonal`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `seasonal_code` | VARCHAR | Always populated (2 rows). | `S` = seasonally adjusted, `U` = not seasonally adjusted. This is the join key for `ces.series.seasonal`. |
| `seasonal_text` | VARCHAR | Always populated. | Label for the code. |
| `dd_effective_date` | DATE | Always populated; constant. | Lineage: the file carries no period, so this is the UTC calendar date of `dd_as_at_date`: the day BLS posted the file. It moves with every re-upload. |
| `dd_as_at_date` | TIMESTAMP WITH TIME ZONE | Always populated; constant. | Lineage: source `Last-Modified`. The file is static, last changed 2018-10-11. |
| `dd_sourced_at` | TIMESTAMP WITH TIME ZONE | Always populated; constant. | Lineage: UTC start of the run that downloaded the file. |

## `lake.raw.bls.ces.footnote`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `footnote_code` | VARCHAR | Always populated; unique (7 rows). | Codes ([ce.footnote](https://download.bls.gov/pub/time.series/ce/ce.footnote)): `A` = data unavailable (2025 lapse in appropriations), `B` = the 2025 annual average omits October (no CPI), `D` = the 2025 annual average omits one observation, `E` = affected by the 2025 lapse, `F` = initial release of October 2025 data, `I` = seasonally adjusted independently, `P` = preliminary. The README ([ce.txt](https://download.bls.gov/pub/time.series/ce/ce.txt)) writes `p` in lowercase, but the data uses `P`. |
| `footnote_text` | VARCHAR | Always populated. | Footnote wording as published. |
| `dd_effective_date` | DATE | Always populated; constant. | Lineage: the file carries no period, so this is the UTC calendar date of `dd_as_at_date`: the day BLS posted the file. It moves with every re-upload. |
| `dd_as_at_date` | TIMESTAMP WITH TIME ZONE | Always populated; constant. | Lineage: source `Last-Modified`. |
| `dd_sourced_at` | TIMESTAMP WITH TIME ZONE | Always populated; constant. | Lineage: UTC start of the run that downloaded the file. |
