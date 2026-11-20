# OEWS clean tables data dictionary (`lake.data.bls.oews.*`)

Counts measured on the lake rebuilt 2026-11-13. Derivation rules: [clean_tables.md](clean_tables.md).

## Tables

| Table | Grain and key | Rows | Column order |
|---|---|---|---|
| `lake.data.bls.oews.national_occupation` | One row per (`year`, `occupation_code`): the nation, all industries, all owners. | 20,149 for May 2011 to May 2025; 819 in 2011, 1,316 to 1,396 from 2012; 1,394 in 2025. | `year`, `methodology_code`, occupation columns, `employment`, `employment_rse_pct`, the 13 wage columns, the two flags, lineage. |
| `lake.data.bls.oews.national_industry` | One row per (`year`, `naics_code`, `occupation_code`): the nation, each industry as BLS scopes it. No cross-industry row, no ownership slice. | 2,229,923; 79,080 in 2011, 144,832 to 163,405 from 2012; 152,332 in 2025. | `year`, `methodology_code`, `naics_code`, `industry_name`, `industry_level`, `sector_code`, `sector_name`, occupation columns, `employment`, `employment_rse_pct`, `pct_of_industry_employment`, wages, flags, lineage. |
| `lake.data.bls.oews.national_ownership` | One row per (`year`, `naics_code`, `ownership`, `occupation_code`): the nation by owner, for all industries (`000000`) and the 12 industries of education (611xxx) and hospitals (622xxx). | 285,014; 10,080 in 2011, 18,737 to 20,140 from 2012; 20,140 in 2025. | `year`, `methodology_code`, `naics_code`, `industry_name`, `ownership`, occupation columns, `employment`, `employment_rse_pct`, `pct_of_industry_employment`, wages, flags, lineage. |
| `lake.data.bls.oews.state` | One row per (`year`, `state_fips`, `occupation_code`): all industries. 54 areas in every year. | 559,114; 36,085 to 37,725 a year; 37,408 in 2025. | `year`, `methodology_code`, `state_fips`, `state_name`, occupation columns, `employment`, `employment_rse_pct`, `employment_per_1000_jobs`, `location_quotient`, wages, flags, lineage. |
| `lake.data.bls.oews.metro` | One row per (`year`, `metro_code`, `occupation_code`): all industries. 380 metros in 2011-2014, 394 to 396 in 2015-2023, 393 from 2024. | 2,175,496; 138,711 to 150,176 a year; 150,023 in 2025. | `year`, `methodology_code`, `area_vintage`, `metro_code`, `metro_name`, then as `state` from the occupation columns. |
| `lake.data.bls.oews.metro_division` | One row per (`year`, `division_code`, `occupation_code`): all industries. May 2011 to May 2017 only; 34 divisions through 2014, then 38. Every division lies inside a row of `metro`. | 136,948; 18,583 to 20,432 a year; none after 2017. | `year`, `methodology_code`, `area_vintage`, `division_code`, `division_name`, then as `state` from the occupation columns. |
| `lake.data.bls.oews.nonmetro` | One row per (`year`, `nonmetro_code`, `occupation_code`): all industries. 172 areas in 2011-2014, 167 in 2015-2017, 134 to 136 in 2018-2023, 137 from 2024. | 757,298; 45,308 to 55,470 a year; 48,689 in 2025. | `year`, `methodology_code`, `area_vintage`, `nonmetro_code`, `nonmetro_name`, `state_fips`, then as `state` from the occupation columns. |
| `lake.data.bls.oews.series` | One row per (`series_id`, `year`): the current `time.series` release, long. One year (2025), replaced whole by each build. | 6,023,970: national 2,017,155, state 635,936, metro 2,550,391, nonmetro 820,488. | As listed under [`series`](#lakedatablsoewsseries). |

## Columns shared by the seven workbook tables

Built by `dd-clean bls build oews.<table>` from `lake.raw.bls.oews.oesm<YY>all`, one year at a time.

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `year` | smallint | Always (NOT NULL); 2011 to 2025 (`metro_division`: 2011 to 2017). Each build replaces the years `raw.bls.oews` holds a workbook for and keeps any other. | OEWS reference year; estimates refer to May of this year. Each year is a 3-year pooled cross-section classified as of its own release; BLS [does not encourage time-series use](https://www.bls.gov/oes/oes_ques.htm#qf1). See [comparability](methodology_and_comparability.md). |
| `methodology_code` | varchar | Always. `D11` (2011), `D12` (2012-2015), `D16` (2016), `D17` (2017-2018), `D19` (2019-2020), `M21` (2021), `M22` (2022-2024), `M25` (2025). | How the year was estimated and classified (estimator, wage ceiling, SOC and NAICS vintage): [methodology_code](methodology_and_comparability.md#methodology_code). Rows of one code are one consistent panel; rows of two are not directly comparable. A function of `year`. |
| `occupation_code` | varchar | Always. Nationally 819 codes in 2011, 1,316 to 1,396 from 2012; fewer are published per area (852 across states, 847 across metros, 774 across nonmetro areas in 2025). | SOC code as the workbook writes it (`occ_code`): `15-1252`; `00-0000` All Occupations; some codes are OEWS aggregates (`13-1020`). SOC vintage by `methodology_code`. Joins SOC and O*NET files of the matching vintage as it is. |
| `occupation_name` | varchar | Always. | Workbook `occ_title` of the row's year. In `national_industry` the `00-0000` row is `Industry Total` in 2015-2018, `All Occupations` otherwise. |
| `occupation_group` | varchar | Always; `total`, `major`, `minor`, `broad`, `detailed`; in 2011 only `total`, `major` and `detailed`. | From workbook `o_group`. A code the workbook lists as both broad and detailed is `detailed`. A broad or minor group with a single detailed occupation is its own row with the same numbers. Groups nest: filter one before summing. |
| `employment` | bigint | Nullable. Null when BLS released no employment estimate (workbook `**`). Null rows in May 2025: `national_occupation` 0, `national_industry` 10,184, `national_ownership` 518, `state` 1,318, `metro` 2,939, `nonmetro` 760. | Workbook `tot_emp`: wage-and-salary jobs (not persons), rounded to 10, excluding the self-employed; totals include occupations not shown separately, so detailed rows do not sum to them. `99999` is a BLS placeholder, not a count, kept as published on 31 rows (exclude it from sums): 26 in `national_ownership` 2011, 1 in `national_industry` 2012, 4 in `national_occupation` 2013. |
| `employment_rse_pct` | double | Nullable; null with `employment`, and on `national_occupation` 2013 `53-4090` (`99999`). | Workbook `emp_prse`: percent relative standard error of `employment` ([methods](https://www.bls.gov/oes/methods_25.pdf)). A 90% interval is about +/-1.6 x RSE. |
| `hourly_mean_wage` | double | Nullable. Null when wages are not released or for annual-only occupations (teachers, pilots) (workbook `*`), or top-coded (`#`, see `hourly_wages_top_coded`). | Workbook `h_mean`: employment-weighted mean straight-time gross pay, USD/hour, to the cent; excludes overtime, shift differentials, nonproduction bonuses and benefits ([concepts](https://www.bls.gov/opub/hom/oews/concepts.htm)). |
| `hourly_p10_wage` | double | Nullable; same causes as `hourly_mean_wage`. | Workbook `h_pct10`: 10th percentile hourly wage, USD. |
| `hourly_p25_wage` | double | Nullable; same causes as `hourly_mean_wage`. | Workbook `h_pct25`: 25th percentile hourly wage, USD. |
| `hourly_median_wage` | double | Nullable; same causes as `hourly_mean_wage`. | Workbook `h_median`: median hourly wage, USD. Usually the headline wage. |
| `hourly_p75_wage` | double | Nullable; same causes as `hourly_mean_wage`. | Workbook `h_pct75`: 75th percentile hourly wage, USD. |
| `hourly_p90_wage` | double | Nullable; same causes, top-coding most often here. | Workbook `h_pct90`: 90th percentile hourly wage, USD. |
| `annual_mean_wage` | double | Nullable. Null when wages are not released or for hourly-only occupations (actors, musicians) (`*`), or top-coded (`#`, see `annual_wages_top_coded`). | Workbook `a_mean`: USD/year. BLS hourly x 2,080 where an hourly wage exists, else the reported annual wage. A multiple of $10 in every year. |
| `annual_p10_wage` | double | Nullable; same causes as `annual_mean_wage`. | Workbook `a_pct10`: 10th percentile annual wage, USD (same 2,080-hour rule). |
| `annual_p25_wage` | double | Nullable; same causes as `annual_mean_wage`. | Workbook `a_pct25`: 25th percentile annual wage, USD. |
| `annual_median_wage` | double | Nullable; same causes as `annual_mean_wage`. | Workbook `a_median`: median annual wage, USD. |
| `annual_p75_wage` | double | Nullable; same causes as `annual_mean_wage`. | Workbook `a_pct75`: 75th percentile annual wage, USD. |
| `annual_p90_wage` | double | Nullable; same causes, top-coding most often here. | Workbook `a_pct90`: 90th percentile annual wage, USD. |
| `mean_wage_rse_pct` | double | Nullable; null when wages are not released (`*`), or for `-100`, BLS's placeholder for no RSE (1,332 rows in 2011, 2012 and 2014). Still present when the whole wage distribution is top-coded. | Workbook `mean_prse`: percent relative standard error of the mean wage. No RSE is published for percentiles. |
| `hourly_wages_top_coded` | boolean | Always (NOT NULL); false when no hourly cell is `#`. Rows with either flag, per year through 2024 / in 2025: `national_occupation` 35-83 / 0; `national_industry` 2,920-8,554 / 26; `national_ownership` 262-831 / 4; `state` 1,046-1,774 / 98; `metro` 3,324-5,104 / 212; `metro_division` 777-1,149; `nonmetro` 652-1,010 / 40. | True if any hourly cell of the row is `#` in the workbook; exactly those hourly cells are null. `#` means "at or above the year's ceiling", a lower bound that changes with `methodology_code` (under $90, $100, then $115 an hour). From May 2025 BLS publishes many formerly top-coded percentiles ([FAQ](https://www.bls.gov/oes/oes_ques.htm)), so true becomes rare. When ranking by a wage, order by the flag first: the null is the highest value. |
| `annual_wages_top_coded` | boolean | Always (NOT NULL); false when no annual cell is `#`. | Same for annual cells. Separate from the hourly flag because annual-only occupations can be top-coded in annual cells only. |
| `dd_effective_date` | date | Always (NOT NULL); one value per `year`. | Lineage: the first day of the month BLS schedules the year's first release in, April 1 of `year + 1` (`2025-04-01` for `year` 2024). Nominal: May 2025 really came out on 2026-05-15 and still reads `2026-04-01`; a correction or re-post never moves it. Taken from the year's workbook rows and checked at write. |
| `dd_as_at_date` | timestamptz | Always (NOT NULL); one value per `year`. | Lineage: BLS HTTP `Last-Modified` of the year's workbook zip in UTC (`2026-05-15 13:22:15+00` for `year` 2024). A timestamp despite its name. BLS re-posts every year's zip at each release, so it is an upper bound on when the row last changed and dates the posting, not the estimates. |
| `dd_sourced_at` | timestamptz | Always (NOT NULL); one value per `year`. | Lineage: UTC start of the `dd-scrape bls fetch` run that downloaded the year's workbook, never the build's own clock. Not of analytic interest. |

## `lake.data.bls.oews.national_occupation`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| (table) | | Workbook rows with `area_type` `1` and `naics` `000000`. | Only the shared columns. No area-relative measures: BLS never publishes `jobs_1000`, `loc_quotient` or `pct_total` for the nation's cross-industry rows. |

## `lake.data.bls.oews.national_industry`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `naics_code` | varchar | Always. 455 codes in 2011, 454 in 2012-2014, 464 in 2015-2016, 414 in 2017-2021, 408 from 2022. | Workbook `naics`, as written: the 20 sectors (`11`, `31-33`, `99`), NAICS right-padded with zeros (`541500`), OEWS combinations (`3250A1`, from 2017), OEWS government codes (`999100`, `999200`, `999300`, `999000`). On the NAICS vintage of its `methodology_code`. Never `000000` and never an ownership slice. |
| `industry_name` | varchar | Always. | Workbook `naics_title` of the row's year, so wording changes across years. `491100` in 2011 and `722511` in 2012 are untitled in their workbook and carry the next year's title. |
| `industry_level` | varchar | Always; `sector`, `naics3`, `naics4`, `naics5`, `naics6`. May 2025: 20, 85, 241, 52 and 10 codes. | By the shape of `naics_code`: under 6 characters `sector`; ending `000` `naics3`; ending `00` or holding a letter `naics4`; ending `0` `naics5`; else `naics6`. Industries nest and not every industry is published at every level: filter one level before summing; only `sector` and `naics3` add up to the nation. |
| `sector_code` | varchar | Always; the same 20 values in every year. | The year's sector row that holds `naics_code`: `31-33`, `48-49`, `99` (government excluding state and local schools, hospitals and USPS). A sector row is its own sector. |
| `sector_name` | varchar | Always. | Workbook `naics_title` of the sector's row in the same year, e.g. `Utilities`. |
| `pct_of_industry_employment` | double | Nullable; null when employment is not released (`**`). Set on 142,148 of 152,332 rows in 2025. | Workbook `pct_total`: the occupation's share of the industry's jobs, percent. |

## `lake.data.bls.oews.national_ownership`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `naics_code` | varchar | Always. `000000` plus 12 industries of 611xxx and 622xxx in every year. | `000000` for all industries (workbook `naics` `000001`, `999001`, `999101`, `999201`, `999301`), else the workbook `naics` of an education or hospital industry, the only ones published by owner. |
| `industry_name` | varchar | Always. | `Cross-industry` for `000000`; else the industry's all-owner title of the same year, never naming an owner. |
| `ownership` | varchar | Always. Under `000000`: `private`, `government`, `federal`, `state`, `local`. Under 611xxx / 622xxx: `private` (12 industries), `state` (9), `local` (9). | The owner of the establishments. Under `000000`, `government` is the sum of `federal`, `state` and `local` (never add it to them) and `private` + `government` is every job. Under 611xxx / 622xxx the owners do not overlap, but those industries lie inside the `000000` rows and inside each other (`611000` holds `611100`): fix `naics_code` before summing by `ownership`. From workbook `naics` (`000000`) or `own_code` `2` / `3` / `5` (611xxx, 622xxx). |
| `pct_of_industry_employment` | double | Nullable; null when employment is not released and on `000000` rows (except `government` 2019). Set on 14,055 of 20,140 rows in 2025. | Workbook `pct_total`: the occupation's share of the owner's jobs in the industry, percent. |

## `lake.data.bls.oews.state`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `state_fips` | varchar | Always; 54 values in every year. | Workbook `area` for `area_type` `2` (states, DC `11`) and `3` (territories Guam `66`, Puerto Rico `72`, Virgin Islands `78`): 2-digit FIPS. The territories are not in the national tables; the other 51 add up to the nation within 50 jobs (2024: +6,130). |
| `state_name` | varchar | Always. | Workbook `area_title`, e.g. `California`. |
| `employment_per_1000_jobs` | double | Nullable; null when employment is not released. Set on 36,090 of 37,408 rows in 2025. | Workbook `jobs_1000`: the occupation's jobs per 1,000 jobs in the area ([About the data](https://www.bls.gov/oes/current/oes_abo.htm)). Also in `metro`, `metro_division` and `nonmetro`. |
| `location_quotient` | double | Nullable; null when employment is not released. | Workbook `loc_quotient`: (area occupation share of employment) / (U.S. occupation share); above 1 means more concentrated than nationally ([FAQ](https://www.bls.gov/oes/oes_ques.htm)). Also in `metro`, `metro_division` and `nonmetro`. |

## `lake.data.bls.oews.metro`, `metro_division`, `nonmetro`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `area_vintage` | smallint | Always. `2011` (2011-2014), `2015` (2015-2017), `2018` (2018-2023), `2024` (2024-); `metro_division` has `2011` and `2015` only. | The first May of the year's area definitions; an area code is comparable only within one vintage ([area_vintage](methodology_and_comparability.md#methodology_code)). A function of `year`. `state` has none. |
| `metro_code` | varchar | `metro` only; always. | Workbook `area` for `area_type` `4`: the 5-digit CBSA code (`10180`); a NECTA code in New England before May 2024, none shared with the CBSA codes that replace them. A metro that spans states is one row under no state. |
| `metro_name` | varchar | `metro` only; always. | Workbook `area_title`, e.g. `Abilene, TX`. A metro's states are the postal codes after the last `, ` split on `-` (`New York-Newark-Jersey City, NY-NJ`). |
| `division_code` | varchar | `metro_division` only; always. | Workbook `area` for `area_type` `5`: the 5-digit metropolitan (or NECTA) division code. Joins to nothing; never add `metro_division` to `metro`. |
| `division_name` | varchar | `metro_division` only; always. | Workbook `area_title`. |
| `nonmetro_code` | varchar | `nonmetro` only; always. From 2021 includes `6600001` (Guam) and `7800001` (Virgin Islands). | Workbook `area` for `area_type` `6`: state FIPS + a 5-digit serial (`3900002`). An OEWS-defined group of a state's non-metro counties: not stable across `area_vintage`, joins to nothing outside OEWS. |
| `nonmetro_name` | varchar | `nonmetro` only; always. | Workbook `area_title`. |
| `state_fips` | varchar | `nonmetro` only; always. | The first two characters of `nonmetro_code`; joins `state.state_fips`. |
| `employment_per_1000_jobs`, `location_quotient` | double | Nullable, as in `state`; `location_quotient` is 1.0 with null `employment` on `nonmetro` 2013 `5000001` `00-0000`. | As in `state`, per 1,000 jobs in the area and against the nation. |

## `lake.data.bls.oews.series`

Built by `dd-clean bls build oews.series` from `lake.raw.bls.oews.series`, `data_1_alldata`, `area`, `industry`
and `occupation`. Columns in this order.

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `series_id` | varchar | Always (NOT NULL); 6,023,970 distinct. | BLS series id, 25 characters: `OEU` + area type (1) + `area_code` (7) + `industry_code` (6) + occupation code without its hyphen (6) + datatype (2). |
| `year` | smallint | Always; 2025 on every row. | The release's reference year (May). The annual period `A01` is not carried. |
| `methodology_code` | varchar | Always; `M25`. | As in the workbook tables. |
| `area_type` | varchar | Always; `national` (1 area), `state` (54), `metro` (393), `nonmetro` (135). | From the series' area type: `N`, `S`, `M` with `area_code` starting `00`, other `M`. Every area type shares the table: filter it before aggregating. |
| `area_code` | varchar | Always. | BLS's 7 characters: `0000000` nation; `state_fips` + `00000`; `00` + `metro_code`; `nonmetro_code`. No series for nonmetro `6600001` and `7800001`. |
| `area_name` | varchar | Always. | `oe.area` name (`National`, where the workbooks say `U.S.`). |
| `industry_code` | varchar | Always; 444 codes on national rows, `000000` on every other. | BLS series code: sectors as ranges (`31--34`, `99-100`), ownership folded in (`611002`, `000001`, `999101`). |
| `industry_name` | varchar | Always. | `oe.industry` name; names the owner of a slice. |
| `naics_code` | varchar | Always. | `industry_code` as the workbook tables write it: `31-33`, `611000`, `000000`. |
| `ownership` | varchar | Always; `all` (409 industry codes), `private` (13), `government` (1), `federal` (1), `state` (10), `local` (10). | As `national_ownership.ownership`, plus `all` for an industry as a whole. Filter it before aggregating. |
| `occupation_code` | varchar | Always; 1,104 codes nationally. | SOC code with its hyphen (`15-1252`). No series for the 290 broad and minor groups with a single published child. |
| `occupation_name` | varchar | Always. | `oe.occupation` name; shorter than the workbook's on 2 codes. |
| `measure` | varchar | Always; the 15 measure column names of `national_occupation` on national rows, those and `employment_per_1000_jobs`, `location_quotient` on the others. | The series' datatype as the workbook tables' measure column, e.g. `hourly_median_wage`. One row per measure: filter it before aggregating. |
| `value` | double | Nullable; null on 191,336 rows, exactly those whose `value_status` is not `published`. | The observation in its measure's unit. |
| `value_status` | varchar | Always; `published` 5,832,634, `not_released` 88,052, `not_applicable` 98,946, `top_coded` 4,338. | From the observation's footnote: none, `8` (estimate not released), `4` (paid in the other unit), `5` (at or above $115.00 an hour or $239,200 a year). |
| `dd_effective_date` | date | Always; `2026-04-01`. | Lineage of `data_1_alldata`: April 1 of `year + 1`. |
| `dd_as_at_date` | timestamptz | Always. | Lineage: BLS `Last-Modified` of `oe.data.1.AllData`, UTC. |
| `dd_sourced_at` | timestamptz | Always. | Lineage: UTC start of the `dd-scrape bls fetch` run that downloaded it. |
