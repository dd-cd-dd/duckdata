# SAE (BLS `sm`) raw data dictionary

## lake.raw.bls.sae.series

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `series_id` | VARCHAR | Always; unique (22,927 rows in the 2026-10-20 vintage). | 20-char key `SM` + `seasonal`(1) + `state_code`(2) + `area_code`(5) + `industry_code`(8) + `data_type_code`(2), e.g. `SMU01000000000000001`; concatenating the columns rebuilds it exactly ([BLS id format](https://www.bls.gov/help/hlpforma.htm)). Join key to the data tables. |
| `state_code` | VARCHAR | Always; zero-padded string, never cast to int. | FIPS state code (01-56, `72` Puerto Rico, `78` Virgin Islands) plus BLS-only `00` All States and `99` All MSAs, which carry only the 8 diffusion-index series (types 21-24); there is no national or sum-of-states employment in `sm`. Joins to `sae.state`. |
| `area_code` | VARCHAR | Always; `00000` = statewide (8,396 series), `99999` = All MSAs. | 5-digit OMB CBSA code for an MSA or metropolitan division, plus nonstandard `93561` New York City; current history is on [OMB Bulletin 23-01](https://www.bls.gov/sae/notices/2024/upcoming-changes-to-metropolitan-statistical-area-delineations.htm) delineations (NECTAs dropped with Jan 2025 data). Geo key is (`state_code`, `area_code`), but each area appears under exactly one `state_code`; multi-state areas are filed under one state, and MSAs overlap their divisions, so metros do not sum to states. Last digit: `0` MSA, `4` division, `1` NYC, `9` All MSAs. |
| `supersector_code` | VARCHAR | Always; always equals `industry_code[1:2]`. | 2-digit CES supersector, redundant with `industry_code`. `sm`-specific: `15` Mining, Logging and Construction exists, `44` does not, `43` = Transportation and Utilities. Joins to `sae.supersector`. |
| `industry_code` | VARCHAR | Always; 8 chars. | 2-digit supersector + 6-digit NAICS 2022-based code right-padded with zeros (`20236000` = NAICS 236); `00000000` total nonfarm, `05000000` total private; some codes are CES constructs, not NAICS (government `90xxxxxx` by ownership, `43400089`) ([code structure](https://www.bls.gov/sae/additional-resources/state-and-area-ces-series-code-structure-under-naics.htm)). Not interchangeable with `ce` codes: `43000000` includes utilities here but not in `ce`; `ce` has no `15000000`, `41000000` or `43400089` ([identifiers](identifiers_and_crosswalks.md#ces-national)). |
| `data_type_code` | VARCHAR | Always; 13 codes. | Measure: `01` all-employee (AE) jobs, thousands; `02` AE avg weekly hours; `03` AE avg hourly earnings $; `11` AE avg weekly earnings $; `06` production/nonsupervisory (PE) jobs, thousands; `07`/`08`/`30` PE weekly hours / hourly earnings $ / weekly earnings $; `21`-`24` diffusion index 1/3/6/12-month span; `26` AE 3-month average change, thousands. Joins to `sae.data_type`. |
| `seasonal` | VARCHAR | Always; `S` (2,720) or `U` (20,207). | `S` seasonally adjusted, `U` not. Only types `01`, `21`-`24`, `26` have `S` series; hours and earnings are `U` only; metro SA exists only for total nonfarm. Every `S` employment series has a `U` twin. Compare against QCEW only with `U`. |
| `benchmark_year` | SMALLINT | Always; `2025` on every row of the current vintage. | Latest annual benchmark (re-anchoring to QCEW plus noncovered employment) applied to the series ([sm.txt](https://download.bls.gov/pub/time.series/sm/sm.txt), [benchmark article](https://www.bls.gov/sae/publications/benchmark-article/annual-benchmark-article.htm)). Changes once a year (2025 benchmark published 2026-04-08). |
| `footnote_codes` | VARCHAR | Null on every row (empty field in the file becomes null). | Series-level footnote, defined by the README but unused in `sm`. Ignore. |
| `begin_year` | SMALLINT | Always. | First year with data: 1939 for 46 NSA total nonfarm series, 1990 for most, 2001 for PE types, 2007 for AE hours/earnings. |
| `begin_period` | VARCHAR | Always; `M01`, `M02` or `M04`. | First month with data; type `26` starts at `M04` (needs three months of change). |
| `end_year` | SMALLINT | Always; 2026 for every series. | Last year with data. Discontinued series are deleted from the file rather than end-dated (about 900 detailed series removed with Jan 2026 data, [notice](https://www.bls.gov/sae/notices/2026/notice-of-publication-changes-with-the-release-of-january-2026-data.htm)), so this does not mark discontinuation. |
| `end_period` | VARCHAR | Always; `M09` for every series in the 2026-10-20 vintage. | Last month with data; equals the latest released month. |

## lake.raw.bls.sae.data_1_alldata

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `series_id` | VARCHAR | Always; padding stripped. | Joins to `sae.series.series_id`. (`series_id`, `year`, `period`) is unique. Same layout in any other `sae.data_*` table pulled by name (e.g. `sae.data_0_current`, a per-state file), which are subsets of this one. |
| `year` | SMALLINT | Always; 1939-2026. | Calendar year of the reference month. |
| `period` | VARCHAR | Always; `M01`-`M12`, plus `M13` on `U` series only. | Reference month (pay period including the 12th, [HOM concepts](https://www.bls.gov/opub/hom/sae/concepts.htm)); `M13` = annual average (employment: the exact mean of the 12 months, rounded; hours and earnings: weighted), published only for NSA series, through the last complete year, and also for 40 partial first years of 9 or 11 months ([methodology](methodology_and_comparability.md#annual-averages-m13)). Filter out `M13` before building monthly time series. Joins to `sae.period`. |
| `value` | DOUBLE | Null where the file has `-` (65 rows, all `SMU53451040000000001` Tacoma-Lakewood total nonfarm 1982-1986, no footnote); otherwise populated. | The estimate, in the unit of the series' data type: jobs in thousands (1 dp), hours (1 dp), dollars (2 dp), diffusion index 0-100 (>50 = more industries growing), or 3-month average change in thousands (can be negative). Revised in place: latest month preliminary, revised once the next month, then at each annual benchmark (NSA ~21 months, SA 5 years) ([Q&A](https://www.bls.gov/sae/questions-and-answers.htm)). |
| `footnote_codes` | VARCHAR | Null on almost all rows; `P` on the latest month of every series (22,927 rows), `C` on 41 rows (2024 values corrected on 2026-04-22). | `P` preliminary (will be revised), `C` corrected after publication ([errata](https://www.bls.gov/bls/errata/sae_errata.htm)). Joins to `sae.footnote.footnote_code`. Useful to flag the preliminary month. |

## lake.raw.bls.sae.state

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `state_code` | VARCHAR | Always; 55 rows. | 50 states + DC (FIPS), `72` Puerto Rico, `78` Virgin Islands, `00` All States, `99` All Metropolitan Statistical Areas. `sm.txt` lists stale codes 43/52 for PR/VI. |
| `state_name` | VARCHAR | Always. | Display name, e.g. `Puerto Rico`. |

## lake.raw.bls.sae.area

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `area_code` | VARCHAR | Always; 433 rows, every one used by `sae.series`. | `00000` Statewide, `99999` All Metropolitan Statistical Areas, `93561` New York City, NY; the rest are CBSA MSA codes (387 U.S. + 6 PR) and 37 metropolitan division codes ([MSA definitions](https://www.bls.gov/sae/additional-resources/metropolitan-statistical-area-definitions.htm)). `99999` means the opposite ("not in an MSA") in HMDA. |
| `area_name` | VARCHAR | Always. | OMB title, e.g. `Kansas City, MO-KS`; division titles contain `Metropolitan Division`. |

## lake.raw.bls.sae.industry

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `industry_code` | VARCHAR | Always; 310 rows. | 8-digit CES industry code (see `sae.series.industry_code`); 22 rows ending `000000` are supersector totals. No NAICS column, unlike `ces.industry`. |
| `industry_name` | VARCHAR | Always. | NAICS 2022 title (e.g. `Food and Beverage Retailers`); `sm.txt` still says NAICS 2012, which is stale. |

## lake.raw.bls.sae.supersector

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `supersector_code` | VARCHAR | Always; 22 rows. | `00` total nonfarm, `05` total private, `06` goods-producing, `07` service-providing, `08` private service-providing, `10` mining & logging, `15` mining, logging & construction, `20` construction, `30` manufacturing (`31` durable, `32` nondurable), `40` trade, transportation & utilities (`41` wholesale, `42` retail, `43` transportation & utilities), `50` information, `55` financial, `60` professional & business, `65` education & health, `70` leisure & hospitality, `80` other services, `90` government. |
| `supersector_name` | VARCHAR | Always. | Display name. |

## lake.raw.bls.sae.data_type

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `data_type_code` | VARCHAR | Always; 13 rows. | See `sae.series.data_type_code`. Read as string: `ce` has alphanumeric codes. |
| `data_type_text` | VARCHAR | Always. | Label carrying the unit, e.g. `All Employees, In Thousands`, `Average Hourly Earnings of Production Employees, In Dollars`. Earnings are gross average earnings incl. overtime, excl. benefits; hours are hours paid, not worked ([HOM concepts](https://www.bls.gov/opub/hom/sae/concepts.htm)). |

## lake.raw.bls.sae.period

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `period` | VARCHAR | Always; 13 rows `M01`-`M13`. | Period code used in the data tables; `M13` = annual average. Header in the file is `period mm month`, not the README's names. |
| `mm` | VARCHAR | Always. | 3-letter abbreviation (`JAN`); `AN AV` for `M13`. Padding stripped. |
| `month` | VARCHAR | Always. | Full name (`January`); `Annual Average` for `M13`. |

## lake.raw.bls.sae.seasonal

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `seasonal_code` | VARCHAR | Always; 2 rows. | `S` or `U`; joins to `sae.series.seasonal`. |
| `seasonal_text` | VARCHAR | Always. | `Seasonally Adjusted` / `Not Seasonally Adjusted`. |

## lake.raw.bls.sae.footnote

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `footnote_code` | VARCHAR | Always; 2 rows. | `C` or `P`; joins to `footnote_codes` in the data tables. |
| `footnote_text` | VARCHAR | Always. | `Correction` / `Preliminary`. |

## Lineage columns on every lake.raw.bls.sae.* table

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `dd_effective_date` | DATE | Always. Per row in the data tables (`sae.data_*`), always the first day of a month; one value per table elsewhere. | When, according to BLS's schedule, the datapoint was meant to be first available. Data tables: the first day of the month after the reference month (`year` 2026, `period` `M09` -> 2026-10-01); an annual average (`M13`) of year Y is January 1 of Y+1 (2025 `M13` -> 2026-01-01). Nominal: derived from `year` and `period` alone, so a delayed release, the later metro release, a revision or a benchmark never moves it. `sae.series` and the mapping tables carry no period: the UTC calendar date of `dd_as_at_date`, the day BLS posted the file (`sae.period` 2020-05-29, `sae.seasonal` 2018-10-12), which moves with every re-upload. |
| `dd_as_at_date` | TIMESTAMP WITH TIME ZONE | Always; one value per table. | When, according to the source, the data was last modified: the file's HTTP `Last-Modified` (UTC), i.e. the BLS publication vintage (e.g. 2026-10-20 14:00 for the Sep 2026 state release). Each fetch replaces the whole table, so this is the only record of which vintage the lake holds. An upper bound on when a row last changed, not a per-row revision date: every monthly publish restamps the files whether or not their content changed. |
| `dd_sourced_at` | TIMESTAMP WITH TIME ZONE | Always; one value per table. | When we started to fetch this batch: UTC start (whole seconds) of the `dd-scrape` run that downloaded the file. A later run that finds the file unchanged leaves it as it is. Never earlier than `dd_as_at_date`. |
