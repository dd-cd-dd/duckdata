# SAE (BLS `sm`) raw data dictionary

## duckdata.raw.bls.sae.series

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `series_id` | VARCHAR | Always; unique (22,927 rows in the 2026-10-20 vintage). | 20-char key `SM` + `seasonal`(1) + `state_code`(2) + `area_code`(5) + `industry_code`(8) + `data_type_code`(2), e.g. `SMU01000000000000001`; concatenating the columns rebuilds it exactly ([anatomy](identifiers_and_crosswalks.md#series-id)). Join key to the data tables. |
| `state_code` | VARCHAR | Always; zero-padded string, never cast to int. | FIPS state code (01-56, `72` Puerto Rico, `78` Virgin Islands) plus BLS-only `00` All States and `99` All MSAs, which carry only the 8 diffusion-index series ([states](identifiers_and_crosswalks.md#states)). Joins to `sae.state`. |
| `area_code` | VARCHAR | Always; `00000` = statewide (8,396 series), `99999` = All MSAs. | 5-digit OMB CBSA code of an MSA (last digit `0`) or metropolitan division (`4`) on the July 2023 delineations, plus nonstandard `93561` New York City. Each area is filed under exactly one `state_code`, multi-state areas included, so metros do not sum to states ([areas](identifiers_and_crosswalks.md#areas)). |
| `supersector_code` | VARCHAR | Always; always equals `industry_code[1:2]`. | 2-digit CES supersector, redundant with `industry_code`. Joins to `sae.supersector`. Not the clean tables' `supersector_code` ([clean dictionary](sae_clean_data_dictionary.md#industry-columns-area-tables)). |
| `industry_code` | VARCHAR | Always; 8 chars. | 2-digit supersector + 6-digit NAICS 2022-based code right-padded with zeros (`20236000` = NAICS 236); `00000000` total nonfarm, `05000000` total private. Some codes are CES constructs, and some mean another industry in `ce` ([industries](identifiers_and_crosswalks.md#industries), [CES national](identifiers_and_crosswalks.md#ces-national)). |
| `data_type_code` | VARCHAR | Always; 13 codes. | Measure: `01` all-employee (AE) jobs, thousands; `02` AE avg weekly hours; `03` AE avg hourly earnings $; `11` AE avg weekly earnings $; `06` production/nonsupervisory (PE) jobs, thousands; `07`/`08`/`30` PE weekly hours / hourly earnings $ / weekly earnings $; `21`-`24` diffusion index 1/3/6/12-month span; `26` AE 3-month average change, thousands. Joins to `sae.data_type`. |
| `seasonal` | VARCHAR | Always; `S` (2,720) or `U` (20,207). | `S` seasonally adjusted, `U` not. Only types `01`, `21`-`24`, `26` have `S` series; metro `S` exists only for total nonfarm ([where each exists](identifiers_and_crosswalks.md#data-types-and-where-each-exists)). |
| `benchmark_year` | SMALLINT | Always; `2025` on every row of the current vintage. | Latest annual benchmark applied to the series; changes once a year ([revisions](methodology_and_comparability.md#revisions)). |
| `footnote_codes` | VARCHAR | Null on every row (empty field in the file becomes null). | Series-level footnote, unused in `sm`. Ignore. |
| `begin_year` | SMALLINT | Always. | First year with data: 1939 for 46 NSA total nonfarm series, 1990 for most, 2001 for PE types, 2007 for AE hours/earnings. |
| `begin_period` | VARCHAR | Always; `M01`, `M02` or `M04`. | First month with data; type `26` starts at `M04` (needs three months of change). |
| `end_year` | SMALLINT | Always; 2026 for every series. | Last year with data. Does not mark discontinuation: discontinued series are deleted from the file ([deleted series](methodology_and_comparability.md#deleted-series-and-missing-values)). |
| `end_period` | VARCHAR | Always; `M09` for every series in the 2026-10-20 vintage. | Last month with data; equals the latest released month. |

## duckdata.raw.bls.sae.data_1_alldata

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `series_id` | VARCHAR | Always; padding stripped. | Joins to `sae.series.series_id`. (`series_id`, `year`, `period`) is unique. Same layout in any other `sae.data_*` table pulled by name (e.g. `sae.data_0_current`, a per-state file), which are subsets of this one. |
| `year` | SMALLINT | Always; 1939-2026. | Calendar year of the reference month. |
| `period` | VARCHAR | Always; `M01`-`M12`, plus `M13` on `U` series only. | Reference month (pay period including the 12th); `M13` = BLS's annual average, including 40 partial first years ([methodology](methodology_and_comparability.md#annual-averages-m13)). Filter out `M13` before building monthly time series. Joins to `sae.period`. |
| `value` | DOUBLE | Null where the file has `-` (65 rows, all `SMU53451040000000001` Tacoma-Lakewood total nonfarm 1982-1986, no footnote); otherwise populated. | The estimate, in the unit of the series' data type: jobs in thousands (1 dp), hours (1 dp), dollars (2 dp), diffusion index 0-100 (above 50 = employment rose in more states / MSAs than it fell), or 3-month average change in thousands (can be negative). Revised in place ([revisions](methodology_and_comparability.md#revisions)). |
| `footnote_codes` | VARCHAR | Null on almost all rows; `P` on the latest month of every series (22,927 rows), `C` on 41 rows (2026-10-20 vintage). | `P` preliminary (will be revised), `C` corrected after publication ([corrections](methodology_and_comparability.md#corrections)). Joins to `sae.footnote.footnote_code`. |

## duckdata.raw.bls.sae.state

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `state_code` | VARCHAR | Always; 55 rows. | 50 states + DC (FIPS), `72` Puerto Rico, `78` Virgin Islands, `00` All States, `99` All Metropolitan Statistical Areas. |
| `state_name` | VARCHAR | Always. | Display name, e.g. `Puerto Rico`. |

## duckdata.raw.bls.sae.area

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `area_code` | VARCHAR | Always; 433 rows, every one used by `sae.series`. | `00000` Statewide, `99999` All Metropolitan Statistical Areas, `93561` New York City, NY; the rest are CBSA MSA codes (387 U.S. + 6 PR) and 37 metropolitan division codes ([MSA definitions](https://www.bls.gov/sae/additional-resources/metropolitan-statistical-area-definitions.htm)). `99999` means the opposite ("not in an MSA") in HMDA. |
| `area_name` | VARCHAR | Always. | OMB title, e.g. `Kansas City, MO-KS`; division titles contain `Metropolitan Division`. |

## duckdata.raw.bls.sae.industry

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `industry_code` | VARCHAR | Always; 310 rows. | 8-digit CES industry code (see `sae.series.industry_code`); 22 rows ending `000000` are supersector totals. No NAICS column, unlike `ces.industry`. |
| `industry_name` | VARCHAR | Always. | NAICS 2022 title (e.g. `Food and Beverage Retailers`). |

## duckdata.raw.bls.sae.supersector

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `supersector_code` | VARCHAR | Always; 22 rows. | `00` total nonfarm, `05` total private, `06` goods-producing, `07` service-providing, `08` private service-providing, `10` mining & logging, `15` mining, logging & construction, `20` construction, `30` manufacturing (`31` durable, `32` nondurable), `40` trade, transportation & utilities (`41` wholesale, `42` retail, `43` transportation & utilities), `50` information, `55` financial, `60` professional & business, `65` education & health, `70` leisure & hospitality, `80` other services, `90` government. |
| `supersector_name` | VARCHAR | Always. | Display name. |

## duckdata.raw.bls.sae.data_type

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `data_type_code` | VARCHAR | Always; 13 rows. | See `sae.series.data_type_code`. Read as string: `ce` has alphanumeric codes. |
| `data_type_text` | VARCHAR | Always. | Label carrying the unit, e.g. `All Employees, In Thousands`, `Average Hourly Earnings of Production Employees, In Dollars`. Earnings are gross average earnings incl. overtime, excl. benefits; hours are hours paid, not worked ([HOM concepts](https://www.bls.gov/opub/hom/sae/concepts.htm)). |

## duckdata.raw.bls.sae.period

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `period` | VARCHAR | Always; 13 rows `M01`-`M13`. | Period code used in the data tables; `M13` = annual average. |
| `mm` | VARCHAR | Always. | 3-letter abbreviation (`JAN`); `AN AV` for `M13`. Padding stripped. |
| `month` | VARCHAR | Always. | Full name (`January`); `Annual Average` for `M13`. |

## duckdata.raw.bls.sae.seasonal

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `seasonal_code` | VARCHAR | Always; 2 rows. | `S` or `U`; joins to `sae.series.seasonal`. |
| `seasonal_text` | VARCHAR | Always. | `Seasonally Adjusted` / `Not Seasonally Adjusted`. |

## duckdata.raw.bls.sae.footnote

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `footnote_code` | VARCHAR | Always; 2 rows. | `C` or `P`; joins to `footnote_codes` in the data tables. |
| `footnote_text` | VARCHAR | Always. | `Correction` / `Preliminary`. |

## Lineage columns on every duckdata.raw.bls.sae.* table

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `dd_effective_date` | DATE | Always. Per row in the data tables, one value per upload elsewhere. | Data tables: the first day of the month after the reference month; `M13` of year Y is January 1 of Y+1. Elsewhere the UTC date of `dd_as_at_date` ([lineage](../../../sourcing/bls/SAE_state_and_metro_area_employment_hours_and_earnings.md#fetch-and-change-detection)). |
| `dd_as_at_date` | TIMESTAMP WITH TIME ZONE | Always; one value per upload. | The file's HTTP `Last-Modified`: the BLS vintage of the upload. A table keeps every upload fetched; read the current one, the last `dd_sourced_at` holding the latest `dd_as_at_date` ([query](../../../sourcing/bls/README.md#which-upload-is-current)). |
| `dd_sourced_at` | TIMESTAMP WITH TIME ZONE | Always; one value per upload. | UTC start of the `dd-scrape` run that downloaded the file. |
