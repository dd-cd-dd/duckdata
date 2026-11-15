# CES clean tables data dictionary (`lake.data.bls.ces.monthly`, `.annual`, `.diffusion`, `.collection_rates`)

## `lake.data.bls.ces.monthly`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| (table) | | One row per (`date`, `industry_code`, `seasonally_adjusted`) with at least one of the 27 measures; 808,868 rows in the 2026-11-06 vintage (405,669 unadjusted, 403,199 adjusted; 850 industries; 1939-01 to 2026-10). Rows have no guaranteed order (written clustered by `date`): use `order by`. | A pivot of `lake.raw.bls.ces.data_0_allcesseries` (periods `M01`-`M12`), one column per [CES data type](https://download.bls.gov/pub/time.series/ce/ce.datatype), labels from `ces.industry`. Holds one BLS vintage: every build replaces the whole table, because each BLS upload restates every series ([revisions_and_breaks.md](revisions_and_breaks.md)). Not in the table: quarterly averages (data types 19, 20, 25, 36, 37) and the 3-month average change (26), which recompute exactly from it; diffusion indexes (21-24) and survey rates (C1-C3, RR) have tables of their own. |
| `year` | smallint | Always (NOT NULL). | Calendar year of `date`. Joins to `ces.annual.year`. |
| `date` | date | Always. Months are contiguous within an (`industry_code`, `seasonally_adjusted`); the first month differs by industry (1990 for 740 of the 850, 1939 to 2001 for the rest) and the last is one of the two latest months (2026-09 or 2026-10 in the 2026-11-06 vintage). | First day of the reference month. The estimate refers to the pay period that includes the 12th ([HOM concepts](https://www.bls.gov/opub/hom/ces/concepts.htm)). |
| `industry_code` | varchar | Always; 850 values. | 8-digit CES industry code, verbatim (not QCEW's `industry_code`, which is NAICS: `31-33`, `1012`): `supersector_code` + a 6-digit code derived from NAICS 2022 (`65621100` = NAICS 6211 in supersector 65), or a CES aggregate (`00000000` total nonfarm, `05000000` total private, `31336001` motor vehicles and parts). Government is by ownership (`909xxxxx`). Not a NAICS code; see [series_id_and_classifications.md](series_id_and_classifications.md). |
| `industry_name` | varchar | Always. | `ces.industry.industry_name` as of the build's vintage. Unique per `industry_code`. |
| `display_level` | tinyint | Always; 0-7. | `ces.industry.display_level` verbatim, BLS's print indentation: 0 total nonfarm; 1 the four overlapping aggregates total private, goods-producing, service-providing, private service-providing; 2 the 11 supersector totals, the only level whose `employment` sums to total nonfarm (exactly, every month); 3 major sectors (19); 4-7 mostly 3- to 6-digit NAICS detail (84, 249, 316, 166 industries), partial and with overlapping alternative aggregates. Not a NAICS depth, and not OEWS's or QCEW's `industry_level` (text, `sector`, `naics3`). |
| `supersector_code` | varchar | Nullable: null exactly on the 5 industries at `display_level` 0-1 (`00000000`, `05000000`-`08000000`; 10,540 rows), which contain several supersectors. 11 values otherwise. | The `industry_code` of the industry's level-2 parent: the last `display_level` 2 row at or before it in `ce.industry.sort_sequence`, the industry itself on a level-2 row. `30000000` (manufacturing) holds the codes prefixed 30-32 (206 industries), `40000000` (trade, transportation, and utilities) 40-44 (186), every other supersector its own prefix. A group holds the supersector's total row and every level below it: `group by supersector_code` sums the whole subtree unless `display_level = 2` is also filtered. |
| `supersector_name` | varchar | Nullable: null exactly where `supersector_code` is. | The `industry_name` of `supersector_code`. |
| `naics_code` | varchar | Nullable: set on 706 industries, null on 144 (152,238 rows). Unique per industry where set. | BLS's NAICS reference in the OEWS / QCEW form, where it is one code: a 3- to 6-digit code right-padded with `0` to 6 characters (`3364` -> `336400`, `56132` -> `561320`), a 2-digit code as written (`23`), and `31-33` / `44-45` / `48-49` for manufacturing (`30000000`), retail trade (`42000000`) and transportation and warehousing (`43000000`), for which BLS prints `-`. Null for a list, a `part` code or `-`. Joins `lake.data.bls.oews.national_industry.naics_code` like for like only by ownership: every CES industry with a `naics_code` is private, while OEWS's 611xxx and 622xxx `national_industry` rows are all-owner (state and local schools and hospitals included), so match those to `oews.national_ownership` with `ownership = 'private'`, and QCEW to its private ownership rows. The coverage of the join is not yet measured. |
| `naics_text` | varchar | Nullable. Null for the 37 industries BLS gives no NAICS code (raw `-`; 65,080 rows): aggregates above NAICS sectors and all 21 government industries. | BLS's NAICS 2022 reference for the industry, free text verbatim: one plain code of 2-6 digits on 703 industries (`6211`), a list or partial on 110 (`3361,2,3` = 3361, 3362, 3363; `part 238`). |
| `seasonally_adjusted` | boolean | Always. 8 industries (residential and nonresidential specialty trade splits) exist only as false. | True = BLS's seasonally adjusted series (`S`, [X-13ARIMA-SEATS](https://www.bls.gov/web/empsit/cesseasadj.htm)); false = not adjusted (`U`). Two estimates of the same thing: filter to one, never sum across. |
| `employment` | bigint | Always (NOT NULL): BLS publishes it for every industry and month it publishes anything for. | Data type 01 x 1,000: all employees, jobs (not persons) on nonfarm payrolls in the reference pay period. Published to the nearest 100 jobs, or 1,000 for the 16 industries at `display_level` 0-2 and for `31000000`, `32000000`, `90910000`, `90920000`, `90930000`. |
| `women_employment` | bigint | Nullable. Published for 608 industries, from 1959 at the earliest. | Data type 10 x 1,000: women employees, jobs. |
| `production_employment` | bigint | Nullable. Published for 426 private industries, from 1939 at the earliest; never for government, total nonfarm or service-providing. | Data type 06 x 1,000: production and nonsupervisory employees, jobs. The group is production employees in goods-producing industries, construction employees in construction and nonsupervisory employees in private services ([HOM concepts](https://www.bls.gov/opub/hom/ces/concepts.htm)). |
| `avg_weekly_hours` | double | Nullable. Published for 549 private industries, from March 2006. | Data type 02: average hours paid per week, all employees, 1 decimal. Includes overtime and paid leave. |
| `avg_weekly_overtime_hours` | double | Nullable. Manufacturing only (71 industries), from March 2006. Holds one genuine 0. | Data type 04: average weekly hours paid at a premium rate, all employees. |
| `avg_hourly_earnings` | double | Nullable; as `avg_weekly_hours`. | Data type 03: average hourly earnings of all employees, current USD, 2 decimals. Gross payroll over hours paid; not a wage rate. |
| `avg_hourly_earnings_excl_overtime` | double | Nullable; as `avg_weekly_overtime_hours`. | Data type 15: average hourly earnings with overtime premium pay removed, assuming time and a half, USD. |
| `avg_weekly_earnings` | double | Nullable; as `avg_weekly_hours`. | Data type 11: average weekly earnings of all employees, USD. Exactly `avg_weekly_hours` x `avg_hourly_earnings` rounded to the cent on every row, when compared in decimal (the same test on the doubles fails on about 1% of rows, a binary floating-point artefact). |
| `real_avg_hourly_earnings` | double | Nullable; as `avg_weekly_hours`, and also null for October 2025 (permanently: no CPI after the [2025 lapse in appropriations](revisions_and_breaks.md)) and for the latest month until the Real Earnings release. | Data type 13: `avg_hourly_earnings` in constant 1982-84 USD, deflated by CPI-U (a seasonally adjusted CPI for adjusted rows). |
| `real_avg_weekly_earnings` | double | Nullable; as `real_avg_hourly_earnings`. | Data type 12: `avg_weekly_earnings` in constant 1982-84 USD, CPI-U. |
| `aggregate_weekly_hours` | bigint | Nullable; as `avg_weekly_hours`. | Data type 56 x 1,000: total hours paid per week to all employees, published to the nearest 1,000 hours. About `employment` x `avg_weekly_hours` (within 0.5%). |
| `aggregate_weekly_overtime_hours` | bigint | Nullable; as `avg_weekly_overtime_hours`, its one 0 included. | Data type 58 x 1,000: total overtime hours per week, all employees. |
| `aggregate_weekly_payrolls` | bigint | Nullable; as `avg_weekly_hours`. | Data type 57 x 1,000: total weekly payroll of all employees, USD, published to the nearest $1,000. |
| `aggregate_weekly_hours_index_2007` | double | Nullable; as `avg_weekly_hours`. | Data type 16: index of `aggregate_weekly_hours`, 2007 annual average = 100, 1 decimal. Adjusted rows are indexed to the unadjusted 2007 base. |
| `aggregate_weekly_payrolls_index_2007` | double | Nullable; as `avg_weekly_hours`. | Data type 17: index of `aggregate_weekly_payrolls`, 2007 = 100. |
| `production_avg_weekly_hours` | double | Nullable; published where `production_employment` is. | Data type 07: `avg_weekly_hours` for production and nonsupervisory employees. |
| `production_avg_weekly_overtime_hours` | double | Nullable. Manufacturing only (48 industries), from 1956. | Data type 09: `avg_weekly_overtime_hours` for production employees. |
| `production_avg_hourly_earnings` | double | Nullable; published where `production_employment` is. | Data type 08: `avg_hourly_earnings` for production and nonsupervisory employees, USD. |
| `production_avg_hourly_earnings_excl_overtime` | double | Nullable; as `production_avg_weekly_overtime_hours`. | Data type 33: `avg_hourly_earnings_excl_overtime` for production employees, USD. |
| `production_avg_weekly_earnings` | double | Nullable; published where `production_employment` is. | Data type 30: `avg_weekly_earnings` for production and nonsupervisory employees, USD. |
| `production_real_avg_hourly_earnings` | double | Nullable; where `production_employment` is, from 1964; null for October 2025 and for the latest month until the Real Earnings release. | Data type 32: `production_avg_hourly_earnings` in constant 1982-84 USD, deflated by CPI-W (not CPI-U: not comparable with `real_avg_hourly_earnings`). |
| `production_real_avg_weekly_earnings` | double | Nullable; as `production_real_avg_hourly_earnings`. | Data type 31: `production_avg_weekly_earnings` in constant 1982-84 USD, CPI-W. |
| `production_aggregate_weekly_hours` | bigint | Nullable; published where `production_employment` is. | Data type 81 x 1,000: total hours paid per week to production and nonsupervisory employees. |
| `production_aggregate_weekly_overtime_hours` | bigint | Nullable; as `production_avg_weekly_overtime_hours`. | Data type 83 x 1,000: total overtime hours per week, production employees. |
| `production_aggregate_weekly_payrolls` | bigint | Nullable; published where `production_employment` is. | Data type 82 x 1,000: total weekly payroll of production and nonsupervisory employees, USD. |
| `production_aggregate_weekly_hours_index_2002` | double | Nullable; published where `production_employment` is. | Data type 34: index of `production_aggregate_weekly_hours`, 2002 annual average = 100. A different base year from the all-employee index. |
| `production_aggregate_weekly_payrolls_index_2002` | double | Nullable; published where `production_employment` is. | Data type 35: index of `production_aggregate_weekly_payrolls`, 2002 = 100. |
| `preliminary` | boolean | Always (NOT NULL). True on every row of the two latest months and no other (2,042 rows in the 2026-11-06 vintage: 2026-09 and 2026-10). | True if the row's observations carry BLS footnote `P`: the two latest months, which the next two monthly releases revise ([ce.footnote](https://download.bls.gov/pub/time.series/ce/ce.footnote)). All of a row's observations carry it or none does. |
| `dd_effective_date` | date | Always (NOT NULL); the first day of the month after `date`. | Lineage: when, according to BLS's schedule, the row was meant to be first available: the Employment Situation release of the month after the reference month (`date` 2026-10-01 -> 2026-11-01; 1939-01-01 -> 1939-02-01). Nominal: a delayed release (October 2025), a revision or a benchmark never moves it, so it is not the date the row's current values were published; that is `dd_as_at_date`. The `max` over the row's raw observations, which all share it. |
| `dd_as_at_date` | timestamptz | Always (NOT NULL); one value across the table. | Lineage: when, according to the source, the data was last modified: BLS HTTP Last-Modified of `ce.data.0.AllCESSeries`, UTC. The vintage of every number in the table, e.g. 2026-11-06 13:30 for the first release of October 2026. An upper bound on when a value last changed, not a revision date: BLS restamps the file at every Employment Situation and Real Earnings release. The label tables' own stamps are not used. |
| `dd_sourced_at` | timestamptz | Always (NOT NULL). | Lineage: when we started to fetch the batch: UTC start of the `dd-scrape bls fetch` run that downloaded `ce.data.0.AllCESSeries` (the `max` over the row's raw observations). Not the time of the `dd-clean` build. Never earlier than `dd_as_at_date`. |

## `lake.data.bls.ces.annual`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| (table) | | One row per (`year`, `industry_code`) with at least one annual average; 33,152 rows in the 2026-11-06 vintage (850 industries, 1939 to 2025). Rows have no guaranteed order: use `order by`. No row for the current year. | BLS's annual averages: a pivot of the period `M13` rows of `lake.raw.bls.ces.data_0_allcesseries`, which exist only for unadjusted series and only for a series-year with all 12 months. Not derivable from `ces.monthly`: annual hours are employment-weighted and annual earnings hours-weighted ([HOM calculation](https://www.bls.gov/opub/hom/ces/calculation.htm)). Joins to `ces.monthly` on (`year`, `industry_code`, `seasonally_adjusted`), which takes its unadjusted months. One vintage, replaced whole by every build. |
| `year` | smallint | Always (NOT NULL). | Calendar year averaged. |
| `industry_code` | varchar | Always. | As in `ces.monthly`. |
| `industry_name` | varchar | Always. | As in `ces.monthly`. |
| `display_level` | tinyint | Always; 0-7. | As in `ces.monthly`: only level 2 sums to total nonfarm. |
| `supersector_code` | varchar | Nullable; null on the 5 industries at levels 0-1 (435 rows). | As in `ces.monthly`. |
| `supersector_name` | varchar | Nullable; null where `supersector_code` is. | As in `ces.monthly`. |
| `naics_code` | varchar | Nullable; null on 6,334 rows. | As in `ces.monthly`. |
| `naics_text` | varchar | Nullable; null for the 37 industries without one. | As in `ces.monthly`. |
| `seasonally_adjusted` | boolean | Always false. | BLS publishes annual averages only of the unadjusted series. There so that `join ces.monthly using (industry_code, year, seasonally_adjusted)` takes the 12 unadjusted months (10,200 rows for 2025) instead of fanning out over both adjustments. Not part of the key. |
| `employment` | bigint | Always (NOT NULL). | Annual average of data type 01 x 1,000: mean of the 12 months, jobs, not seasonally adjusted. |
| `women_employment` | bigint | Nullable; from 1959. | Annual average of data type 10 x 1,000, jobs. |
| `production_employment` | bigint | Nullable; from 1939, 426 industries. | Annual average of data type 06 x 1,000, jobs. |
| `avg_weekly_hours` | double | Nullable; from 2007 (the first complete year), 549 industries. | Annual data type 02: the year's aggregate hours over the year's employment. |
| `avg_weekly_overtime_hours` | double | Nullable; manufacturing only, from 2007. | Annual data type 04. |
| `avg_hourly_earnings` | double | Nullable; as `avg_weekly_hours`. | Annual data type 03: the year's aggregate payrolls over its aggregate hours, USD. |
| `avg_hourly_earnings_excl_overtime` | double | Nullable; as `avg_weekly_overtime_hours`. | Annual data type 15, USD. |
| `avg_weekly_earnings` | double | Nullable; as `avg_weekly_hours`. | Annual data type 11, USD. Unlike a month's, not the product of the annual hours and hourly earnings (it differs on 10,387 of 10,431 values). |
| `real_avg_hourly_earnings` | double | Nullable; as `avg_weekly_hours`. | Annual data type 13, 1982-84 USD (CPI-U). The 2025 value is the average of 11 months: October 2025 has no CPI (BLS footnote `B`). |
| `real_avg_weekly_earnings` | double | Nullable; as `avg_weekly_hours`. | Annual data type 12, 1982-84 USD (CPI-U). 2025 is an 11-month average. |
| `aggregate_weekly_hours` | bigint | Nullable; as `avg_weekly_hours`. | Annual average of data type 56 x 1,000: hours per week. |
| `aggregate_weekly_overtime_hours` | bigint | Nullable; as `avg_weekly_overtime_hours`. | Annual average of data type 58 x 1,000. |
| `aggregate_weekly_payrolls` | bigint | Nullable; as `avg_weekly_hours`. | Annual average of data type 57 x 1,000: USD per week. |
| `aggregate_weekly_hours_index_2007` | double | Nullable; as `avg_weekly_hours`. | Annual data type 16; 100.0 in 2007. |
| `aggregate_weekly_payrolls_index_2007` | double | Nullable; as `avg_weekly_hours`. | Annual data type 17; 100.0 in 2007. |
| `production_avg_weekly_hours` | double | Nullable; published where `production_employment` is. | Annual data type 07. |
| `production_avg_weekly_overtime_hours` | double | Nullable; manufacturing only, from 1956. | Annual data type 09. |
| `production_avg_hourly_earnings` | double | Nullable; published where `production_employment` is. | Annual data type 08, USD. |
| `production_avg_hourly_earnings_excl_overtime` | double | Nullable; manufacturing only, from 1956. | Annual data type 33, USD. |
| `production_avg_weekly_earnings` | double | Nullable; published where `production_employment` is. | Annual data type 30, USD. |
| `production_real_avg_hourly_earnings` | double | Nullable; from 1964. | Annual data type 32, 1982-84 USD (CPI-W). 2025 is an 11-month average (footnote `B`). |
| `production_real_avg_weekly_earnings` | double | Nullable; from 1964. | Annual data type 31, 1982-84 USD (CPI-W). 2025 is an 11-month average. |
| `production_aggregate_weekly_hours` | bigint | Nullable; published where `production_employment` is. | Annual average of data type 81 x 1,000. |
| `production_aggregate_weekly_overtime_hours` | bigint | Nullable; manufacturing only, from 1956. | Annual average of data type 83 x 1,000. |
| `production_aggregate_weekly_payrolls` | bigint | Nullable; published where `production_employment` is. | Annual average of data type 82 x 1,000, USD per week. |
| `production_aggregate_weekly_hours_index_2002` | double | Nullable; published where `production_employment` is. | Annual data type 34; 100.0 in 2002. |
| `production_aggregate_weekly_payrolls_index_2002` | double | Nullable; published where `production_employment` is. | Annual data type 35; 100.0 in 2002. |
| `real_earnings_omit_october` | boolean | Always (NOT NULL). True on 550 rows, all of 2025 (every 2025 row with a real-earnings value), false elsewhere. | BLS footnote `B` on the row's real-earnings averages (data types 12, 13, 31, 32; all of them or none): the four `real_*` / `production_real_*` columns are averages of 11 months, October missing because its CPI was never collected after the 2025 lapse in appropriations. Compare them with another year's only knowing that. |
| `dd_effective_date` | date | Always (NOT NULL); January 1 of `year` + 1. | Lineage: when, according to BLS's schedule, the annual average was meant to be first available: with December's Employment Situation release, in January of the next year (`year` 2025 -> 2026-01-01). Nominal, as in `ces.monthly`. |
| `dd_as_at_date` | timestamptz | Always (NOT NULL); one value across the table. | Lineage: BLS Last-Modified of `ce.data.0.AllCESSeries`, UTC: the vintage. An upper bound on when a value last changed, as in `ces.monthly`. |
| `dd_sourced_at` | timestamptz | Always (NOT NULL). | Lineage: UTC start of the `dd-scrape` run that downloaded the observations; not the time of the build. |

## `lake.data.bls.ces.diffusion`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| (table) | | One row per (`date`, `industry_code`); 860 rows (2 indexes x 430 months, 1991-01 to 2026-10, all four spans on every row). Rows have no guaranteed order. | BLS's diffusion indexes ([ce.datatype](https://download.bls.gov/pub/time.series/ce/ce.datatype) 21-24): the percent of industries in BLS's own list of 4-digit industries (not in the lake) with rising employment over the span, plus half of those unchanged. 50 means as many industries gaining as losing. A pivot of data types 21-24 of `lake.raw.bls.ces.data_0_allcesseries`; not computable from `ces.monthly`. |
| `year` | smallint | Always (NOT NULL). | Calendar year of `date`. |
| `date` | date | Always. | First day of the month the span ends in. |
| `industry_code` | varchar | Always; `05000000` (total private) or `30000000` (manufacturing). | The set of industries the index is over. Manufacturing's industries are also in total private's: never average across rows. |
| `industry_name` | varchar | Always. | `ce.industry.industry_name`. |
| `diffusion_index_1_month` | double | Always (NOT NULL). | Data type 21, seasonally adjusted (`CES..21`): over the 1-month span ending at `date`. |
| `diffusion_index_3_month` | double | Always. | Data type 22, seasonally adjusted. |
| `diffusion_index_6_month` | double | Always. | Data type 23, seasonally adjusted. |
| `diffusion_index_12_month` | double | Always. | Data type 24, not seasonally adjusted (`CEU..24`): BLS publishes the 12-month span unadjusted only. |
| `preliminary` | boolean | Always (NOT NULL). True on the two latest months (4 rows). | BLS footnote `P` on the row's indexes, all four or none. |
| `dd_effective_date` | date | Always; the first day of the month after `date`. | Lineage, as in `ces.monthly`. |
| `dd_as_at_date` | timestamptz | Always. | Lineage, as in `ces.monthly`. |
| `dd_sourced_at` | timestamptz | Always. | Lineage, as in `ces.monthly`. |

## `lake.data.bls.ces.collection_rates`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| (table) | | One row per `date` with at least one rate observation; 550 rows, 1981-01 to 2026-10. | How complete the sample behind a month's estimate was, at each of BLS's three closings ([ce.datatype](https://download.bls.gov/pub/time.series/ce/ce.datatype) C1-C3, RR), in percent as published. The rates describe the survey, not the industry their series are filed under, so the table has no industry. Their annual averages (`M13`) stay in `lake.raw.bls.ces`. |
| `year` | smallint | Always (NOT NULL). | Calendar year of `date`. |
| `date` | date | Always. | First day of the reference month. |
| `collection_rate_first_closing_pct` | double | Nullable; 549 of 550. Null for 2025-10 (the lapse, footnote `A`). | `CEU00000000C1`: percent of the sample collected by the first (preliminary) estimate. |
| `collection_rate_second_closing_pct` | double | Nullable; 545. Null before 1981-03, for 1982-05, 2025-09 (footnote `A`) and the latest month, not yet closed. 2025-10 carries footnotes `E`,`F`. | `CEU00000000C2`: collected by the second estimate. |
| `collection_rate_third_closing_pct` | double | Nullable; 547. Null for 1981-02 and the two latest months. | `CEU00000000C3`: collected by the third (final sample-based) estimate. |
| `private_response_rate_third_closing_pct` | double | Nullable; 209. From 2009-04; null for the two latest months. | `CEU05000000RR`: response rate, total private, at the third closing. |
| `dd_effective_date` | date | Always; the first day of the month after `date`. | Lineage, as in `ces.monthly`. |
| `dd_as_at_date` | timestamptz | Always. | Lineage, as in `ces.monthly`. |
| `dd_sourced_at` | timestamptz | Always. | Lineage, as in `ces.monthly`. |
