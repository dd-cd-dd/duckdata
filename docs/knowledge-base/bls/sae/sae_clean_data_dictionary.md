# SAE clean tables data dictionary (`lake.data.bls.sae.*`)

Counts measured 2026-11-15 on tables built from the 2026-10-20 upload (data through September 2026). Derivation
rules: [clean_tables.md](clean_tables.md). Built by `dd-clean bls build sae.<table>`, each table replaced whole.

## Tables

| Table | Grain and key | Rows | Column order |
|---|---|---|---|
| `lake.data.bls.sae.state_monthly` | One row per (`date`, `state_fips`, `industry_code`): a statewide unit (50 states, DC, PR, VI), all its published measures. | 1,829,094; 1939-01 to 2026-09; 4,162 in 2026-09. | `year`, `date`, `state_fips`, `state_name`, the industry columns, the nine measures, `preliminary`, lineage. |
| `lake.data.bls.sae.state_annual` | One row per (`year`, `state_fips`, `industry_code`): BLS's annual averages (`M13`). | 149,303; 1939 to 2025; 4,162 in 2025. | `year`, `state_fips`, `state_name`, the industry columns, the eight unadjusted measures, lineage. |
| `lake.data.bls.sae.metro_monthly` | One row per (`date`, `metro_code`, `industry_code`): one of 393 MSAs (387 U.S., 6 PR). | 4,353,969; 1949-01 to 2026-09; 9,977 in 2026-09. | `year`, `date`, `metro_code`, `metro_name`, then as `state_monthly`. |
| `lake.data.bls.sae.metro_annual` | One row per (`year`, `metro_code`, `industry_code`). | 355,348; 1949 to 2025; 9,977 in 2025. | `year`, `metro_code`, `metro_name`, then as `state_annual`. |
| `lake.data.bls.sae.metro_division_monthly` | One row per (`date`, `division_code`, `industry_code`): one of 37 metropolitan divisions; each lies inside a row of `metro_monthly`. | 867,258; 1949-01 to 2026-09; 1,986 in 2026-09. | `year`, `date`, `division_code`, `division_name`, then as `state_monthly`. |
| `lake.data.bls.sae.metro_division_annual` | One row per (`year`, `division_code`, `industry_code`). | 70,782; 1949 to 2025; 1,986 in 2025. | `year`, `division_code`, `division_name`, then as `state_annual`. |
| `lake.data.bls.sae.new_york_city_monthly` | One row per (`date`, `industry_code`): New York City (`93561`), inside division `35614`. | 45,801; 1950-01 to 2026-09; 105 in 2026-09. | `year`, `date`, the industry columns, the measures, `preliminary`, lineage. |
| `lake.data.bls.sae.new_york_city_annual` | One row per (`year`, `industry_code`). | 3,738; 1950 to 2025; 105 in 2025. | `year`, the industry columns, the measures, lineage. |
| `lake.data.bls.sae.diffusion_index` | One row per (`date`, `universe`, `span_months`). | 3,432: 2 universes x 4 spans x 429 months, 1991-01 to 2026-09; 8 in 2026-09. | `year`, `date`, `universe`, `span_months`, `diffusion_index`, `preliminary`, lineage. |

## Period and area columns

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `year` | smallint | Always; every table. 1939 to 2026 on monthly tables, to 2025 on annual ones. | Calendar year of the reference month; on an annual table the year averaged. |
| `date` | date | Always; monthly tables and `diffusion_index`. | First day of the reference month. The estimate refers to the pay period that includes the 12th ([HOM concepts](https://www.bls.gov/opub/hom/sae/concepts.htm)). |
| `state_fips` | varchar | Always; `state_*` tables. 53 values; 46 in 1939, all 53 from 1980. | 2-digit FIPS code as BLS writes it: the 50 states, DC `11`, Puerto Rico `72`, Virgin Islands `78`. Joins `oews.state.state_fips`; QCEW as `state_fips \|\| '000'`. |
| `state_name` | varchar | Always; `state_*` tables. | From `lake.raw.bls.sae.state`, e.g. `Puerto Rico`. |
| `metro_code` | varchar | Always; `metro_*` tables. 393 values, every one ending `0`. | 5-digit OMB CBSA code of an MSA on the July 2023 delineations, for all history. Joins `oews.metro.metro_code` (May 2024 on); QCEW as `'C' \|\| left(metro_code, 4)`. |
| `metro_name` | varchar | Always; `metro_*` tables. | OMB title from `lake.raw.bls.sae.area`, e.g. `Dallas-Fort Worth-Arlington, TX`; the six PR metros end `, PR`. The postal codes after the last `, ` are the metro's states. |
| `division_code` | varchar | Always; `metro_division_*` tables. 37 values, every one ending `4`. | 5-digit OMB metropolitan division code. Its MSA is not a column: [the 37-row map](identifiers_and_crosswalks.md#metropolitan-divisions-and-their-msa). |
| `division_name` | varchar | Always; `metro_division_*` tables. | OMB title, ending `Metropolitan Division`. |

## Industry columns (area tables)

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `industry_code` | varchar | Always. 310 codes over all area tables: 308 in `state_monthly`, 166 in `metro_monthly`, 186 in `metro_division_monthly`, 105 in `new_york_city_monthly`. Which exist for an area is set by BLS's publication rules. | 8-digit CES code as BLS writes it: 2-digit supersector + 6-digit NAICS-based code (`20236000` = NAICS 236). `00000000` total nonfarm, `05000000` total private. Not always the same industry as in `ces.*` ([clean_tables.md](clean_tables.md#5-using-the-tables)). |
| `industry_name` | varchar | Always. | From `lake.raw.bls.sae.industry` (NAICS 2022 titles). |
| `industry_level` | varchar | Always. `total` 1 code, `aggregate` 4, `supersector` 10, `supersector_part` 7, `government_ownership` 4, `government_detail` 19, `sector` 12, `naics3` 72, `naics4` 163, `naics5_6` 18. | What the code is, which says what adds up: filter one level before summing. `supersector` rows sum to `total`; `government_ownership` to `90000000` where all parts are published; `supersector_part`, `sector`, `naics3`, `naics4`, `naics5_6` each sum to less than their parent; `aggregate` and `government_detail` nest and are never summed. `sector`, `naics3`, `naics4` mean what they mean in `oews.national_industry`. |
| `supersector_code` | varchar | Always; 15 values. | The one of the ten summing supersectors (`15`, `30`, `40`, `50`, `55`, `60`, `65`, `70`, `80`, `90`) the code falls under: its first two digits with `10`, `20` -> `15`, `31`, `32` -> `30`, `41`, `42`, `43` -> `40`. Totals and aggregates keep `00`, `05`-`08`. Not the raw `supersector_code`, which is the first two digits, nor `ces.monthly`'s `supersector_code`, an 8-character `industry_code` (`30000000`) null on levels 0-1: the two never match, so join SAE and CES on `industry_code` ([CES](../ces/ces_clean_data_dictionary.md)). |
| `supersector_name` | varchar | Always. | From `lake.raw.bls.sae.supersector`, e.g. `Mining, Logging, and Construction`. |

## Measures (area tables)

Jobs are whole jobs (BLS publishes thousands with one decimal, so a multiple of 100); hours and dollars as
published. The data type and seasonal code of the source series are in brackets. Annual tables have every measure
but `employment_seasonally_adjusted`, each BLS's `M13` value, null where the series has fewer than 12 monthly
values that year (40 values in all).

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `employment_not_seasonally_adjusted` | bigint | Always (NOT NULL); every row has it. | All-employee jobs, not seasonally adjusted (`01` U): persons paid for any part of the pay period including the 12th, counted once per employer, by place of work; excludes the self-employed, farm, private-household and military ([HOM concepts](https://www.bls.gov/opub/hom/sae/concepts.htm)). Compare with QCEW and annual averages. Published 0s are real: 737 monthly and 53 annual values of 10 series, fewer than 50 jobs. |
| `employment_seasonally_adjusted` | bigint | Nullable; monthly tables only. Statewide for 34 industries, for metro, division and NYC total nonfarm only; from 1990 (Walla Walla 2000). | All-employee jobs, seasonally adjusted (`01` S). The figure the state release headlines for change over the month. Statewide total private and the goods- and service-providing aggregates are sums of adjusted parts; metro and division total nonfarm is adjusted directly, so divisions do not add to their MSA on this column. |
| `production_employment` | bigint | Nullable. 137 series: 28,817 statewide monthly rows, 11,496 metro, 855 division, none for NYC; from 2001. | Production and nonsupervisory employee jobs (`06` U): production workers in goods industries, nonsupervisory employees in services. |
| `avg_weekly_hours` | double | Nullable. Statewide for total private and most private supersectors, metro and division for total private only; none for government; from 2007 (2011 for 68 metros new under the 2023 delineations). | All-employee average weekly hours paid, not worked (`02` U). |
| `avg_hourly_earnings` | double | Nullable; present with `avg_weekly_hours`. | All-employee average hourly earnings, USD (`03` U): gross payroll incl. overtime premiums, excl. benefits and irregular bonuses, over hours paid. An average, not a wage rate. |
| `avg_weekly_earnings` | double | Nullable; present with `avg_weekly_hours`. | All-employee average weekly earnings, USD (`11` U). Hours x hourly earnings only approximately: off by $0.02 to $2.56 on 3,239 monthly rows. |
| `production_avg_weekly_hours` | double | Nullable. 314 series, mostly manufacturing; from 2001. | Production and nonsupervisory average weekly hours (`07` U). Reaches 80.0 in the Virgin Islands' manufacturing, 2025 M10-M12, as published. |
| `production_avg_hourly_earnings` | double | Nullable; as `production_avg_weekly_hours`. | Production and nonsupervisory average hourly earnings, USD (`08` U). |
| `production_avg_weekly_earnings` | double | Nullable; as `production_avg_weekly_hours`, but not always with it: on 429 rows of 2001-2004 only this or only the other two are published. | Production and nonsupervisory average weekly earnings, USD (`30` U). |
| `preliminary` | boolean | Always (NOT NULL); monthly tables and `diffusion_index`. | BLS footnote `P`: true on exactly the latest month (2026-09) and no other. Revised once, in the next release. |

## Non-null values

| Column | `state_monthly` | `state_annual` | `metro_monthly` | `metro_annual` | `metro_division_monthly` | `metro_division_annual` | `new_york_city_monthly` | `new_york_city_annual` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `employment_not_seasonally_adjusted` (= rows) | 1,829,094 | 149,303 | 4,353,969 | 355,348 | 867,258 | 70,782 | 45,801 | 3,738 |
| `employment_seasonally_adjusted` | 766,236 | | 173,193 | | 16,317 | | 441 | |
| `production_employment` | 28,817 | 2,330 | 11,496 | 928 | 855 | 69 | 0 | 0 |
| `avg_weekly_hours`, `avg_hourly_earnings`, `avg_weekly_earnings` | 126,720 | 10,158 | 90,111 | 7,210 | 7,953 | 635 | 237 | 19 |
| `production_avg_weekly_hours`, `production_avg_hourly_earnings` | 68,894 | 5,570 | 17,446 | 1,404 | 5,265 | 421 | 903 | 73 |
| `production_avg_weekly_earnings` | 68,870 | 5,568 | 17,434 | 1,403 | 5,385 | 431 | 903 | 73 |

## `lake.data.bls.sae.diffusion_index`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `universe` | varchar | Always; `states` or `msas`. | What the index averages over: `states` the 50 states + DC (series `SMS000000000000000xx`), `msas` the 387 U.S. MSAs, 386 before 2000 (`SMS999999900000000xx`): no PR, no divisions, no NYC. The `msas` universe is measured, not documented by BLS ([clean_tables.md](clean_tables.md#8-rejected-left-out-and-how-to-recompute-it)). |
| `span_months` | bigint | Always; 1, 3, 6 or 12. | The span of the change: data types `21`, `22`, `23`, `24`. |
| `diffusion_index` | double | Always (NOT NULL); 0 to 100, one decimal. | Mean over the units of 100 if adjusted total nonfarm rose over the span, 50 if unchanged, 0 if it fell. Over 50: more units grew than shrank. Unweighted: Wyoming counts as much as California. Not additive. |

## Lineage columns on every table

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `dd_effective_date` | date | Always. | The first of the month after `date` on monthly rows (2026-09 -> 2026-10-01), January 1 of `year + 1` on annual rows: when BLS schedules the period's first release. Nominal: a revision, a benchmark or a late release never moves it. The `max` over the observations a row merges, which all agree. |
| `dd_as_at_date` | timestamptz | Always; one value per build (2026-10-20 14:00 UTC). | The `Last-Modified` of `sm.data.1.AllData`: the BLS vintage every row of the table is from. |
| `dd_sourced_at` | timestamptz | Always; one value per build (2026-11-12 23:46:11 UTC). | When the `dd-scrape` run that downloaded the file started. Never the build's clock. |
