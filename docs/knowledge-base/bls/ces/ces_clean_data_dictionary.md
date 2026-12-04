# CES clean tables data dictionary (`duckdata.data.bls.ces.*`)

Derivation rules, joins and safe querying: [clean_tables.md](clean_tables.md). Counts are from the 2026-11-10 upload named in the [README](README.md).

## Tables

| Table | Grain and key | Rows | Source and scope |
|---|---|---|---|
| `duckdata.data.bls.ces.monthly` | One row per (`date`, `industry_code`, `seasonally_adjusted`) with an employment value. | 808,868: 405,669 unadjusted (850 industries), 403,199 adjusted (842); 1,054 months, 1939-01 to 2026-10; 1,692 for 2026-09, 350 for 2026-10. 41 columns. | The 27 measure data types of `duckdata.raw.bls.ces.data_0_allcesseries`, periods `M01`-`M12`, one column each ([ce.datatype](https://download.bls.gov/pub/time.series/ce/ce.datatype)), industry labels from `ce.industry`. Not here: quarterly averages (19, 20, 25, 36, 37) and the 3-month average change (26), which recompute from it. |
| `duckdata.data.bls.ces.annual` | One row per (`year`, `industry_code`) with an annual average. | 33,152: 850 industries, 1939 to 2025. No row for the current year. 40 columns. | The same 27 data types, period `M13`: BLS's annual averages, which exist only for unadjusted series and complete years. Not derivable from `monthly`: [annual averages](methodology_and_comparability.md#annual-averages-m13). |
| `duckdata.data.bls.ces.diffusion` | One row per (`date`, `industry_code`): total private and manufacturing. | 860: 430 months, 1991-01 to 2026-10, all four spans on every row. 12 columns. | Data types 21-24 ([diffusion indexes](methodology_and_comparability.md#diffusion-indexes)). Not computable from `monthly`: BLS's component list is not in the lake. |
| `duckdata.data.bls.ces.collection_rates` | One row per `date` with at least one rate. | 550: 1981-01 to 2026-10. 9 columns. | `CEU00000000C1`-`C3` and `CEU05000000RR`, percent ([collection and response rates](methodology_and_comparability.md#collection-and-response-rates)). They describe the survey, so there is no industry column. Their annual averages stay in `duckdata.raw.bls.ces`. |

| All tables | |
|---|---|
| Vintage | Each table holds one BLS vintage: a build replaces it whole ([revisions](methodology_and_comparability.md#revisions)). |
| Row order | Not guaranteed (written clustered by the key): use `order by`. |
| Lineage columns | `dd_effective_date`, `dd_as_at_date`, `dd_sourced_at` end every table: [ARCHITECTURE.md](../../../dev/ARCHITECTURE.md#lineage). |

## `duckdata.data.bls.ces.monthly`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `year` | smallint | Always (NOT NULL). | Calendar year of `date`. Joins to `annual.year`. |
| `date` | date | Always. Months are contiguous within an (`industry_code`, `seasonally_adjusted`); the first month differs by industry (1990 for 740 of the 850, 1939 to 2001 for the rest) and the last is one of the two latest months. | First day of the reference month. The estimate refers to the pay period that includes the 12th ([HOM concepts](https://www.bls.gov/opub/hom/ces/concepts.htm)). |
| `industry_code` | varchar | Always; 850 values. | 8-digit CES industry code, verbatim: a 2-digit supersector + a 6-digit code derived from NAICS 2022 (`65621100` = NAICS 6211 in supersector 65), or a CES aggregate (`00000000` total nonfarm, `05000000` total private). Government is by ownership (`909xxxxx`). Not a NAICS code and not QCEW's `industry_code`: [identifiers_and_crosswalks.md](identifiers_and_crosswalks.md#industry-codes). |
| `industry_name` | varchar | Always. | `ce.industry.industry_name` as of the build's vintage. Unique per `industry_code`. |
| `display_level` | tinyint | Always; 0-7. | BLS's print indentation, verbatim: 0 total nonfarm; 1 four overlapping aggregates (total private, goods-producing, service-providing, private service-providing); 2 the 11 supersector totals; 3 major sectors (19); 4-7 mostly 3- to 6-digit NAICS detail (84, 249, 316, 166 industries). Only level 2 sums to total nonfarm ([what adds up](clean_tables.md#what-adds-up)). Not OEWS's or QCEW's `industry_level`. |
| `supersector_industry_code` | varchar | Nullable: null exactly on the 5 industries at `display_level` 0-1 (10,540 rows). 11 values otherwise. | The `industry_code` of the industry's level-2 parent (itself on a level-2 row): `30000000` holds the codes prefixed 30-32, `40000000` those prefixed 40-44, every other supersector its own prefix. A group holds the supersector's total row and every level below it, so also filter `display_level` before summing. Differs from SAE's 2-digit `supersector_code` ([SAE](../sae/sae_clean_data_dictionary.md)). |
| `supersector_industry_name` | varchar | Nullable: null exactly where `supersector_industry_code` is. | The `industry_name` of `supersector_industry_code`. |
| `naics_code` | varchar | Nullable: set on 706 industries, all private, null on 144 (152,238 rows). Unique per industry where set. | BLS's NAICS reference in the OEWS workbook form, where it is one code: a 3- to 6-digit code right-padded with `0` to 6 characters (`3364` -> `336400`), a 2-digit code as written (`23`), and `31-33` / `44-45` / `48-49` for `30000000`, `42000000`, `43000000`. Null for a list, a `part` code or `-`. Join keys and match rates: [joins](clean_tables.md#joins). |
| `naics_text` | varchar | Nullable. Null for the 37 industries BLS gives no NAICS code (raw `-`; 65,080 rows): aggregates above NAICS sectors, `30000000`, `42000000`, `43000000`, and all 21 government industries. | BLS's NAICS 2022 reference, free text verbatim: one plain code of 2-6 digits on 703 industries (`6211`; QCEW's `industry_code` form), a list or partial on 110 (`3361,2,3` = 3361, 3362, 3363; `part 238`). |
| `seasonally_adjusted` | boolean | Always. 8 industries (residential and nonresidential specialty trade splits) exist only as false. | True = BLS's seasonally adjusted series (`S`, [X-13ARIMA-SEATS](https://www.bls.gov/web/empsit/cesseasadj.htm)); false = not adjusted (`U`). Two estimates of the same thing: filter to one, never sum across. |
| `employment` | bigint | Always (NOT NULL). | Data type 01 x 1,000: all employees, jobs (not persons) on nonfarm payrolls in the reference pay period. Published to the nearest 100 jobs, or 1,000 for the 16 industries at `display_level` 0-2 and for `31000000`, `32000000`, `90910000`, `90920000`, `90930000`. |
| `women_employment` | bigint | Nullable. Published for 608 industries, from 1959 at the earliest. | Data type 10 x 1,000: women employees, jobs. |
| `production_employment` | bigint | Nullable. Published for 426 private industries, from 1939 at the earliest; never for government, total nonfarm or service-providing. | Data type 06 x 1,000: production and nonsupervisory employees, jobs ([definition by industry](methodology_and_comparability.md#concepts)). |
| `avg_weekly_hours` | double | Nullable. Published for 549 private industries, from March 2006. | Data type 02: average hours paid per week, all employees, 1 decimal. Includes overtime and paid leave. |
| `avg_weekly_overtime_hours` | double | Nullable. Manufacturing only (71 industries), from March 2006. Holds one genuine 0. | Data type 04: average weekly hours paid at a premium rate, all employees. |
| `avg_hourly_earnings` | double | Nullable; as `avg_weekly_hours`. | Data type 03: average hourly earnings of all employees, current USD, 2 decimals. Gross payroll over hours paid; not a wage rate. |
| `avg_hourly_earnings_excl_overtime` | double | Nullable; as `avg_weekly_overtime_hours`. | Data type 15: average hourly earnings with overtime premium pay removed, assuming time and a half, USD. |
| `avg_weekly_earnings` | double | Nullable; as `avg_weekly_hours`. | Data type 11: average weekly earnings of all employees, USD. `avg_weekly_hours` x `avg_hourly_earnings` rounded to the cent (exact in decimal arithmetic; the same test on the doubles fails on about 1% of rows, a floating-point artefact). |
| `real_avg_hourly_earnings` | double | Nullable; as `avg_weekly_hours`. Also null for 2025-10 ([lapse](methodology_and_comparability.md#the-2025-lapse-in-appropriations)) and for the latest month until the Real Earnings release. | Data type 13: `avg_hourly_earnings` in constant 1982-84 USD, deflated by CPI-U (a seasonally adjusted CPI for adjusted rows). |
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
| `production_real_avg_hourly_earnings` | double | Nullable; where `production_employment` is, from 1964; null for 2025-10 (lapse) and for the latest month until the Real Earnings release. | Data type 32: `production_avg_hourly_earnings` in constant 1982-84 USD, deflated by CPI-W (not CPI-U: not comparable with `real_avg_hourly_earnings`). |
| `production_real_avg_weekly_earnings` | double | Nullable; as `production_real_avg_hourly_earnings`. | Data type 31: `production_avg_weekly_earnings` in constant 1982-84 USD, CPI-W. |
| `production_aggregate_weekly_hours` | bigint | Nullable; published where `production_employment` is. | Data type 81 x 1,000: total hours paid per week to production and nonsupervisory employees. |
| `production_aggregate_weekly_overtime_hours` | bigint | Nullable; as `production_avg_weekly_overtime_hours`. | Data type 83 x 1,000: total overtime hours per week, production employees. |
| `production_aggregate_weekly_payrolls` | bigint | Nullable; published where `production_employment` is. | Data type 82 x 1,000: total weekly payroll of production and nonsupervisory employees, USD. |
| `production_aggregate_weekly_hours_index_2002` | double | Nullable; published where `production_employment` is. | Data type 34: index of `production_aggregate_weekly_hours`, 2002 annual average = 100. A different base year from the all-employee index. |
| `production_aggregate_weekly_payrolls_index_2002` | double | Nullable; published where `production_employment` is. | Data type 35: index of `production_aggregate_weekly_payrolls`, 2002 = 100. |
| `preliminary` | boolean | Always (NOT NULL). True on every row of the two latest months and no other (2,042 rows). | BLS footnote `P` on the row's observations (all of them or none): the next two monthly releases revise the row. `where preliminary` is the latest release. |
| `dd_effective_date` | date | Always (NOT NULL). | Lineage: the first day of the month after `date`, when BLS schedules the row's first release. Nominal: a delay, revision or benchmark never moves it. |
| `dd_as_at_date` | timestamptz | Always (NOT NULL); one value across the table. | Lineage: BLS `Last-Modified` of `ce.data.0.AllCESSeries`, UTC: the vintage of every number in the table. An upper bound on when a value last changed, not a revision date. |
| `dd_sourced_at` | timestamptz | Always (NOT NULL). | Lineage: UTC start of the `dd-scrape` run that downloaded the observations; not the time of the build. |

## `duckdata.data.bls.ces.annual`

Measure columns are the annual average (`M13`) of the `monthly` column of the same name, in the same units, unadjusted.

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `year` | smallint | Always (NOT NULL). | Calendar year averaged. |
| `industry_code` | varchar | Always. | As in `monthly`. |
| `industry_name` | varchar | Always. | As in `monthly`. |
| `display_level` | tinyint | Always; 0-7. | As in `monthly`. |
| `supersector_industry_code` | varchar | Nullable; null on the 5 industries at levels 0-1 (435 rows). | As in `monthly`. |
| `supersector_industry_name` | varchar | Nullable; null where `supersector_industry_code` is. | As in `monthly`. |
| `naics_code` | varchar | Nullable; null on 6,334 rows. | As in `monthly`. |
| `naics_text` | varchar | Nullable; null for the 37 industries without one (2,680 rows). | As in `monthly`. |
| `seasonally_adjusted` | boolean | Always false. | BLS publishes annual averages only of the unadjusted series. Present so that `join monthly using (industry_code, year, seasonally_adjusted)` takes the 12 unadjusted months. Not part of the key. |
| `employment` | bigint | Always (NOT NULL). | Data type 01 x 1,000: mean of the 12 months, jobs. |
| `women_employment` | bigint | Nullable; from 1959. | Data type 10 x 1,000, jobs. |
| `production_employment` | bigint | Nullable; from 1939, 426 industries. | Data type 06 x 1,000, jobs. |
| `avg_weekly_hours` | double | Nullable; from 2007 (the first complete year), 549 industries. | Data type 02: the year's aggregate hours over the year's employment (employment-weighted, not the mean of the months). |
| `avg_weekly_overtime_hours` | double | Nullable; manufacturing only, from 2007. | Data type 04; weighted as `avg_weekly_hours`. |
| `avg_hourly_earnings` | double | Nullable; as `avg_weekly_hours`. | Data type 03: the year's aggregate payrolls over its aggregate hours (hours-weighted), USD. |
| `avg_hourly_earnings_excl_overtime` | double | Nullable; as `avg_weekly_overtime_hours`. | Data type 15, USD. |
| `avg_weekly_earnings` | double | Nullable; as `avg_weekly_hours`. | Data type 11, USD. Unlike a month's, not the product of the row's hours and hourly earnings (it differs on 10,387 of 10,431 values). |
| `real_avg_hourly_earnings` | double | Nullable; as `avg_weekly_hours`. | Data type 13, 1982-84 USD (CPI-U). 2025 is an 11-month average (`real_earnings_omit_october`). |
| `real_avg_weekly_earnings` | double | Nullable; as `avg_weekly_hours`. | Data type 12, 1982-84 USD (CPI-U). 2025 is an 11-month average. |
| `aggregate_weekly_hours` | bigint | Nullable; as `avg_weekly_hours`. | Data type 56 x 1,000: hours per week. |
| `aggregate_weekly_overtime_hours` | bigint | Nullable; as `avg_weekly_overtime_hours`. | Data type 58 x 1,000. |
| `aggregate_weekly_payrolls` | bigint | Nullable; as `avg_weekly_hours`. | Data type 57 x 1,000: USD per week. |
| `aggregate_weekly_hours_index_2007` | double | Nullable; as `avg_weekly_hours`. | Data type 16; 100.0 in 2007. |
| `aggregate_weekly_payrolls_index_2007` | double | Nullable; as `avg_weekly_hours`. | Data type 17; 100.0 in 2007. |
| `production_avg_weekly_hours` | double | Nullable; published where `production_employment` is. | Data type 07. |
| `production_avg_weekly_overtime_hours` | double | Nullable; manufacturing only, from 1956. | Data type 09. |
| `production_avg_hourly_earnings` | double | Nullable; published where `production_employment` is. | Data type 08, USD. |
| `production_avg_hourly_earnings_excl_overtime` | double | Nullable; manufacturing only, from 1956. | Data type 33, USD. |
| `production_avg_weekly_earnings` | double | Nullable; published where `production_employment` is. | Data type 30, USD. Not the product of the row's hours and hourly earnings. |
| `production_real_avg_hourly_earnings` | double | Nullable; from 1964. | Data type 32, 1982-84 USD (CPI-W). 2025 is an 11-month average. |
| `production_real_avg_weekly_earnings` | double | Nullable; from 1964. | Data type 31, 1982-84 USD (CPI-W). 2025 is an 11-month average. |
| `production_aggregate_weekly_hours` | bigint | Nullable; published where `production_employment` is. | Data type 81 x 1,000. |
| `production_aggregate_weekly_overtime_hours` | bigint | Nullable; manufacturing only, from 1956. | Data type 83 x 1,000. |
| `production_aggregate_weekly_payrolls` | bigint | Nullable; published where `production_employment` is. | Data type 82 x 1,000, USD per week. |
| `production_aggregate_weekly_hours_index_2002` | double | Nullable; published where `production_employment` is. | Data type 34; 100.0 in 2002. |
| `production_aggregate_weekly_payrolls_index_2002` | double | Nullable; published where `production_employment` is. | Data type 35; 100.0 in 2002. |
| `real_earnings_omit_october` | boolean | Always (NOT NULL). True on 550 rows, all of 2025 (every 2025 row with a real-earnings value). | BLS footnote `B`: the row's four `real_*` / `production_real_*` columns are averages of 11 months, October missing ([lapse](methodology_and_comparability.md#the-2025-lapse-in-appropriations)). |
| `dd_effective_date` | date | Always (NOT NULL). | Lineage: January 1 of `year` + 1, when December's release first carries the average. Nominal, as in `monthly`. |
| `dd_as_at_date` | timestamptz | Always (NOT NULL); one value across the table. | Lineage, as in `monthly`. |
| `dd_sourced_at` | timestamptz | Always (NOT NULL). | Lineage, as in `monthly`. |

## `duckdata.data.bls.ces.diffusion`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `year` | smallint | Always (NOT NULL). | Calendar year of `date`. |
| `date` | date | Always. | First day of the month the span ends in. |
| `industry_code` | varchar | Always; `05000000` (total private) or `30000000` (manufacturing). | The set of industries the index is over. Manufacturing's industries are also in total private's: never average across rows. |
| `industry_name` | varchar | Always. | `ce.industry.industry_name`. |
| `diffusion_index_1_month` | double | Always (NOT NULL). | Data type 21, seasonally adjusted: percent of component industries with rising employment over the 1-month span ending at `date`, plus half of those unchanged. |
| `diffusion_index_3_month` | double | Always. | Data type 22, seasonally adjusted. |
| `diffusion_index_6_month` | double | Always. | Data type 23, seasonally adjusted. |
| `diffusion_index_12_month` | double | Always. | Data type 24, not seasonally adjusted: BLS publishes the 12-month span unadjusted only. |
| `preliminary` | boolean | Always (NOT NULL). True on the two latest months (4 rows). | BLS footnote `P` on the row's indexes, all four or none. |
| `dd_effective_date` | date | Always; the first day of the month after `date`. | Lineage, as in `monthly`. |
| `dd_as_at_date` | timestamptz | Always. | Lineage, as in `monthly`. |
| `dd_sourced_at` | timestamptz | Always. | Lineage, as in `monthly`. |

## `duckdata.data.bls.ces.collection_rates`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `year` | smallint | Always (NOT NULL). | Calendar year of `date`. |
| `date` | date | Always. | First day of the reference month. |
| `collection_rate_first_closing_pct` | double | Nullable; 549 of 550. Null for 2025-10 (lapse). | `CEU00000000C1`: percent of the sample collected by the first (preliminary) estimate. |
| `collection_rate_second_closing_pct` | double | Nullable; 545. Null before 1981-03, for 1982-05, 2025-09 (lapse) and the latest month, not yet closed. | `CEU00000000C2`: collected by the second estimate. |
| `collection_rate_third_closing_pct` | double | Nullable; 547. Null for 1981-02 and the two latest months. | `CEU00000000C3`: collected by the third (final sample-based) estimate. |
| `private_response_rate_third_closing_pct` | double | Nullable; 209. From 2009-04; null for the two latest months. | `CEU05000000RR`: response rate, total private, at the third closing. |
| `dd_effective_date` | date | Always; the first day of the month after `date`. | Lineage, as in `monthly`. |
| `dd_as_at_date` | timestamptz | Always. | Lineage, as in `monthly`. |
| `dd_sourced_at` | timestamptz | Always. | Lineage, as in `monthly`. |
