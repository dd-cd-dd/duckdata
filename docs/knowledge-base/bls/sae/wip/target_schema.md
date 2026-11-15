# SAE clean tables: target schema

The design of `lake.data.bls.sae`, the analysis-ready tables of CES State and Area (BLS `sm`), at the level of
the OEWS [clean_tables.md](../../oews/clean_tables.md). It rests on the checked claims in
[verified_claims.jsonl](verified_claims.jsonl) (cited as `claim 0NN`); the patterns it follows are in
[clean-table-patterns.md](../../../../dev/clean-table-patterns.md), and where it departs from one the row and the
measurement are named. The proof-of-concept build is `packages/dd_clean/src/dd_clean/bls/_sae.py` with
`incubator/V13__data_bls_sae_by_question.sql`; where it differs from the first design, section 6 says so and why.
This file becomes the dataset's `clean_tables.md`. Section 10 records the review that changed it.

Every figure below was measured on this worktree's lake, which holds one raw vintage: the files stamped
2026-10-20 14:00 UTC (data through September 2026, 2025 benchmark; 9,943,746 observations of 22,927 series).
`sae.<table>` is `lake.raw.bls.sae.<table>`; a target table is written `sae.state_monthly` for
`lake.data.bls.sae.state_monthly`.

| Table | Analyst question | Key (unique, non-null) | Raw rows that feed it | Rows, all history | Rows, latest |
|---|---|---|---|---:|---:|
| `state_monthly` | Jobs, hours and earnings of an industry in a state (50 states, DC, PR, VI), month by month | `(date, state_fips, industry_code)` | `area_code` `00000`, `state_code` not `00`/`99`, `M01`-`M12` | 1,829,094 | 4,162 (2026-09) |
| `state_annual` | The same, BLS's annual averages | `(year, state_fips, industry_code)` | the same series, `M13` | 149,303 | 4,162 (2025) |
| `metro_monthly` | An industry in one of the 393 metropolitan statistical areas (387 U.S. + 6 PR) | `(date, metro_code, industry_code)` | `area_code` ending `0`, not `00000` | 4,353,969 | 9,977 |
| `metro_annual` | The same, annual averages | `(year, metro_code, industry_code)` | the same series, `M13` | 355,348 | 9,977 |
| `metro_division_monthly` | An industry in one of the 37 metropolitan divisions of the 13 largest MSAs | `(date, division_code, industry_code)` | `area_code` ending `4` | 867,258 | 1,986 |
| `metro_division_annual` | The same, annual averages | `(year, division_code, industry_code)` | the same series, `M13` | 70,782 | 1,986 |
| `new_york_city_monthly` | An industry in New York City (the five boroughs, BLS's one nonstandard area) | `(date, industry_code)` | `area_code` `93561` | 45,801 | 105 |
| `new_york_city_annual` | The same, annual averages | `(year, industry_code)` | the same series, `M13` | 3,738 | 105 |
| `diffusion_index` | How widespread employment growth is across the 50 states + DC or the 387 U.S. MSAs | `(date, universe, span_months)` | `state_code` `00` and `99` (types `21`-`24`) | 3,432 | 8 |

No two rows of one table describe overlapping geographies, so the only nesting left inside a table is the
industry hierarchy, behind `industry_level` (section 5). All data types but `26` feed the area tables; `26` (the
3-month average change) stays in raw (section 2). The tables hold every other non-null raw value except 40
partial-year annual averages: 9,708,555 = 9,943,746 observations - 65 nulls - 235,086 type-26 values - 40, counted
in section 7.

**The latest data.** Every series ends in the same month (2026-09 in this vintage) and footnote `P` is on exactly
that month's rows (claim 004), so the latest release is one filter on every monthly table:

```sql
from lake.data.bls.sae.state_monthly where preliminary;                 -- 4,162 rows, 2026-09
from lake.data.bls.sae.state_annual where year = 2025;                 -- the latest annual averages
from lake.data.bls.sae.metro_monthly where preliminary and industry_code = '00000000';  -- 393 MSAs
```

The same `where preliminary` works on `metro_division_monthly` (1,986 rows), `new_york_city_monthly` (105) and
`diffusion_index` (8). Each monthly row holds every published measure of its cell: employment unadjusted and
seasonally adjusted, production employment, and all-employee and production-employee hours and earnings. History
rides along: every release restates every series for its whole history (claim 041), so each table is replaced
whole from one raw vintage and holds 1939-01 to 2026-09 (claim 034).

## 1. Decisions

| Question | Decision | Why (measured) |
|---|---|---|
| Shape | **One table per geography and grain**: state, metro, metro division and New York City, each monthly and annual, plus `diffusion_index` | The geographies overlap: U total nonfarm summed over all 484 areas in 2026-09 is 354,766.7 thousand, 2.2x the 160,096.0 of the 53 statewide units (claim 019). Divisions nest exactly in their MSA (claim 018), metros filed under a state exceed it (DC 4.58x, claim 017), and NYC (4,801.9) lies inside division 35614 (6,390.3, claim 014). The OEWS split (`state` / `metro` / `metro_division`) applies, and NYC gets its own pair so that no geography table nests: kept in the division table, it inflated an unfiltered 2026-09 division total by 9.8% (53,624,700 against 48,822,800) |
| Two grains | **Monthly and annual tables, as `ces.monthly` / `ces.annual`** | `M13` is BLS's annual average, not derivable: hours and earnings are weighted (up to $123.27 a week off the 12-month mean, claim 029), and an analyst's float `avg()` of employment disagrees with BLS on about 10,690 series-years (claim 029). `M13` exists only on U series, so the annual tables have no adjusted column |
| Partial-year averages | **Null**: an annual measure is null when its series has fewer than 12 monthly values that year | 40 `M13` values average 9 or 11 months (claim 028): PR total-private AE hours and earnings from M04 of 2013/2015, 2005 PE series from M02. A row-level `months_in_average` would be wrong: on all 40 rows the employment of the same row covers 12 months, so the count differs between measures of one row. Nulling keeps every row (none of the 40 is employment) and makes every non-null annual value a 12-month average |
| Seasonal adjustment | **Two columns, `employment_not_seasonally_adjusted` and `employment_seasonally_adjusted`**, not a key column. Deviation from the pattern row "A variant that is a separate estimate (seasonal adjustment) as a key column" | That row rejects paired columns because they double the width, leave rows without a twin and make row flags ambiguous. None holds here. Only one measure is adjusted (type `01`; hours, earnings and PE never, claim 008), so the pair is one extra column. Every adjusted month has its unadjusted row: 0 S observations without a non-null U one (query in section 7). `P` is on every observation of 2026-09 and no other (claim 004) and the lineage is per period, so `preliminary` and the three `dd_*` columns are the same for both. A key column would add 956,628 rows (766,236 state, 173,193 metro, 16,317 division, 441 NYC) whose seven other measures are null by construction, and make every unfiltered sum count the adjusted month twice. Neither column is called `employment`: in `ces.monthly` that name is adjusted or not by the key `seasonally_adjusted`, and the state release's over-the-month change is on adjusted data (New Jersey 2026-09: +14.9 thousand adjusted, +27.9 unadjusted) |
| Which measures | **Eight published level types: `01` U and S, `06`, `02`, `03`, `11`, `07`, `08`, `30`**. Type `26` stays in raw | `26` recomputes exactly: all 235,086 values equal `round((S01[t] - S01[t-3]) / 3, 1)` (claim 035); pattern row "derived columns that recompute exactly: left in raw". Weekly earnings are kept: `round(hours x hourly, 2)` misses on 3,239 monthly AE and 151 PE rows (claim 030); pattern row "derived columns that do not recompute are kept". Every measure but `employment_seasonally_adjusted` is unadjusted: BLS adjusts nothing else |
| Diffusion indexes | **Kept, in their own table**. Deviation from the same pattern row | They do rebuild exactly from the S total nonfarm the state and metro tables hold, but only with a universe BLS does not document (387 U.S. MSAs, 386 before 2000, no PR, no divisions, no NYC) and a null-safe average over units with both months; over all 431 metro areas 15 of 429 months match (claim 036). A user cannot be expected to reproduce them. They are another grain (one value per universe, span and month, no area or industry), so they get a table, not columns |
| Units | **Jobs as whole jobs, `Int64`**: `round(value * 1000)` | Every jobs value is a multiple of 0.1 thousand (claim 009), so the conversion is exact; a bare cast is wrong on 29,889 values (claim 010). Hours and dollars stay `Float64` as published |
| Codes | **Verbatim values under OEWS's column names**: `state_fips` (as `oews.state.state_fips`), `metro_code` (5-digit CBSA, as `oews.metro.metro_code`), `division_code` (as `oews.metro_division.division_code`), `industry_code` (8 digits), each beside its `_name` | OEWS joins by name with `using (...)`, within one delineation vintage (claim 045). QCEW does not take SAE codes verbatim: its `area_code` is `state_fips \|\| '000'` for a state and `'C' \|\| left(metro_code, 4)` for an MSA (every SAE MSA code ends in `0`, so the rule has no exception here), and it has no division or NYC (claim 045) |
| Industry level | **`industry_level`, a `Literal`, hand-kept for the 22 `xx000000` codes, 43400089 and the 24 `90` codes, by shape for the rest** (section 3). Deviation from "level by lookup from a column that states it": `sae.industry` states none (claim 020) | It tells an analyst which rows add up (section 5). In 2026-09 the ten `supersector` rows sum exactly to total nonfarm in all 53 states (claim 023), while an unfiltered sum is 6.6x. 15 coexists with 10 and 20 in 116 areas (claim 022), so 10 and 20 sit at another level than 15. The shape rule alone put the eleven `xxNN0000` NAICS sectors beside their own 3-digit children (California's `naics3` rows summed to 22,523.3 thousand against 18,113.7 total nonfarm), so they get `sector`. The name is OEWS's (`oews.*.industry_level`, text), and so are the values `sector`, `naics3` and `naics4`, which mean the same NAICS levels there; `naics5_6` (OEWS has `naics5` and `naics6`, which shape cannot tell apart here, section 3) and the levels above `sector` are SAE's own. `ces.*.industry_level` is BLS's numeric display level, a different column under the same name |
| Supersector | **`supersector_code`: the one of the ten summing supersectors a row falls under**, `left(industry_code, 2)` with 10 and 20 -> 15, 31 and 32 -> 30, 41, 42 and 43 -> 40; `supersector_name` from `sae.supersector` | The raw `supersector_code` is `left(industry_code, 2)` (claim 003), which puts 2,073 detail rows of 2026-09 U under 10, 20, 31, 32, 41, 42 or 43, codes of no `supersector` row, so `where supersector_code = '30'` missed all manufacturing detail. Totals and aggregates keep their own code (00, 05-08) |
| A metro's state | **Not carried** (pattern row "a state column on area tables: rejected where lossy") | A metro's `state_code` is a filing key: 47 metros are multi-state, divisions are filed apart from their MSA (claim 016) |
| A division's MSA | **Not carried** (open question 1) | No source column gives it (claim 018); it needs a hand-kept OMB map |
| `preliminary` | **One boolean per monthly and diffusion row**; none on annual rows | `P` is on whole rows only (claim 004). No `M13` carries `P` |
| Footnote `C` | **Dropped** (a knowledge-base note) | 41 values of 2024, mixed within cell-months, so a row flag would not be exact (claim 005) |
| Null values | **The 65 null observations are dropped as fillers**, so `employment_not_seasonally_adjusted` is NOT NULL | They are one series' 1982-1986 run with no other measure in those months (claim 006): a row of nulls would read as a published cell. In every other row the U employment value is present (0 exceptions, section 7) |
| Build grain | **Whole table, one table per transaction** (pattern row "replace the whole table") | Every release restates history (claim 041) and the lake holds one vintage (claim 001); rows kept from an earlier build would mix vintages |
| `year` dtype | **`Int16` (`smallint`)**, as `oews.*` and `ces.*`. Deviation from "one integer dtype, `Int64`" that both existing datasets already make | The raw `year` is `SMALLINT`: no cast from raw, and the tables join `ces.*` and `oews.*` on the same type |

## 2. Which raw row lands in which table

The route is a pure function of `series_id` (claim 003: `SM` + seasonal + state + area + industry + data type), so
the build reads `sae.data_1_alldata` alone and never joins `sae.series`. `area_code` is `substr(series_id, 6, 5)`.

| Raw rows | Table | Column |
|---|---|---|
| `state_code` `00` or `99` (types `21`-`24`) | `diffusion_index` | `universe` `states` (`00`) / `msas` (`99`); `span_months` 1, 3, 6, 12 from `21`-`24` |
| `area_code` `00000`, other `state_code`, `M01`-`M12` | `state_monthly` | type `01` U -> `employment_not_seasonally_adjusted`; `01` S -> `employment_seasonally_adjusted`; `06`, `02`, `03`, `11`, `07`, `08`, `30` (all U) -> their columns |
| the same, `M13` | `state_annual` | the same U columns (no S `M13` exists, claim 028); null where the series has fewer than 12 monthly values that year |
| `area_code` ending `0`, not `00000` | `metro_monthly` / `metro_annual` | as above |
| `area_code` ending `4` | `metro_division_monthly` / `metro_division_annual` | as above |
| `area_code` `93561` | `new_york_city_monthly` / `new_york_city_annual` | as above |
| type `26` (537 series: statewide `00000000` and `05000000`, metro and division `00000000`) | none | derivable (claim 035) |
| `value` null (65 rows, claim 006) | none | fillers |

The last digit of the area code is exact: 393 MSAs end in `0`, the 37 divisions in `4`, NYC in `1`, the pseudo-area
`99999` in `9` (claim 013); 0 series of a real state fall outside these routes. A code that matches no route fails
the build (`routed`, section 6).

**What a clean table does not reach** (everything else in raw is a value in exactly one table):

| Raw content | Size | Why it is left out |
|---|---|---|
| Type `26`, 3-month average change | 537 series, 235,086 values | Recomputes exactly from `employment_seasonally_adjusted`: `round((e[t] - e[t-3]) / 3000, 1)` thousand (claim 035) |
| The 65 null observations of `SMU53451040000000001` | 65 rows | Fillers with no number (claim 006); the gap is a knowledge-base note |
| Partial-year `M13` values | 40 values (7 state, 24 metro, 9 division) | Averages of 9 or 11 months beside 12-month ones, unmarked in raw (claim 028); a row-level count would be wrong (section 1) |
| Footnote `C` | 41 values | Mixed within rows; the values themselves are in the tables (claim 005) |
| `sae.series.state_code` of metro, division and NYC series | 14,531 series | A filing key that reads as containment (claim 016) |
| `sae.series` `benchmark_year`, `begin_*`, `end_*`, `footnote_codes` | 22,927 series | Constant (2025, 2026 M09, null) or what the rows already show (claims 001, 004, 005) |
| `series_id` | | Rebuilt as `'SM' \|\| seasonal \|\| state_code \|\| area_code \|\| industry_code \|\| data_type_code` (claim 003); the `state_code` of a metro, division or NYC series needs `sae.series` |

## 3. Decode rules

Each rule leaves a code it does not know null, and `labels_found` then refuses the table.

| Output | Rule |
|---|---|
| `date` | `year` + `period` `M01`-`M12` parsed `%YM%m`: the first of the month. Any other period fails the parse and the build |
| `employment_not_seasonally_adjusted`, `employment_seasonally_adjusted`, `production_employment` | `round(value * 1000)` cast to `Int64` |
| `industry_level` | In this order: `00000000` `total`; `05`, `06`, `07`, `08` (as `xx000000`) `aggregate`; `15`, `30`, `40`, `50`, `55`, `60`, `65`, `70`, `80`, `90` `supersector`; `10`, `20`, `31`, `32`, `41`, `42`, `43` `supersector_part`; `90910000`, `90920000`, `90930000`, `90940000` `government_ownership`; any other `90` code `government_detail`; any other `xx000000` code null (a new supersector fails the build); `43400089` (NAICS 48-49) or a code ending `0000` (`xxNN0000`, a NAICS 2-digit sector such as `65620000` Health Care and Social Assistance) `sector`; ending `000` `naics3`; ending `00` `naics4`; else `naics5_6`. Of the 310 codes: total 1, aggregate 4, supersector 10, supersector_part 7, government_ownership 4, government_detail 19, sector 12, naics3 72, naics4 163, naics5_6 18 |
| `supersector_code` | `left(industry_code, 2)`, then `10`, `20` -> `15`; `31`, `32` -> `30`; `41`, `42`, `43` -> `40`. Fifteen values: `00`, `05`-`08`, the ten supersectors |
| `universe`, `span_months` | `00` -> `states`, `99` -> `msas`; `21` -> 1, `22` -> 3, `23` -> 6, `24` -> 12 |
| `preliminary` | Footnote `P` on any of the row's observations (`str.contains`, the field can be a list). P is on all or none of a row's observations (checked, `footnote_whole_row`) |
| Annual measures | `M13` value, null when the same series has fewer than 12 non-null monthly values in that year (40 values) |
| Names | `state_name` from `sae.state`, `metro_name` / `division_name` from `sae.area.area_name`, `industry_name` from `sae.industry`, `supersector_name` from `sae.supersector` (by the mapped `supersector_code`), left-joined after the pivot |

`naics5_6` is one level because shape cannot tell five from six digits here. By the NAICS 2022 manual
([census.gov/naics](https://www.census.gov/naics/); not in any lake table), six of the nine codes ending in one `0`
are five-digit industries that are also their own only six-digit industry (`42449110`, `50512110`, `55522110`,
`60561320`, `65624120`, `70721120`), `60561420` and `42449120` are five-digit industries with unpublished six-digit
children, and `70722590` (Limited-Service Restaurants and Other Eating Places) is a CES combination of
six-digit industries beside `70722511` Full-Service Restaurants (claim 020). One level keeps such siblings
together and nests nowhere (check `levels_disjoint`).

## 4. Columns

Every table ends with `dd_effective_date date`, `dd_as_at_date timestamptz`, `dd_sourced_at timestamptz` (polars
`Date`, `Datetime("us", "UTC")` twice), NOT NULL, the `max` over the raw observations the row merges. Within a row
they agree: `dd_effective_date` is a function of the period (claim 002) and the lake holds one vintage (claim 001).
`dd_effective_date` is the first of the month after `date` on monthly rows and January 1 of `year + 1` on annual
rows.

### `state_monthly` (22 columns)

| # | Column | DuckDB | polars | Null | From | Rule |
|---:|---|---|---|---|---|---|
| 1 | `year` | `smallint` | `Int16` | no | `year` | as is |
| 2 | `date` | `date` | `Date` | no | `year`, `period` | first of the month (section 3) |
| 3 | `state_fips` | `varchar` | `String` | no | `series_id` chars 4-5 | verbatim FIPS; 53 values (50 states, DC `11`, PR `72`, VI `78`) |
| 4 | `state_name` | `varchar` | `String` | no | `sae.state.state_name` | left join |
| 5 | `industry_code` | `varchar` | `String` | no | `series_id` chars 11-18 | verbatim |
| 6 | `industry_name` | `varchar` | `String` | no | `sae.industry.industry_name` | left join |
| 7 | `industry_level` | `varchar` | `String` (`Literal`) | no | `industry_code` | section 3 |
| 8 | `supersector_code` | `varchar` | `String` | no | `industry_code` | section 3 |
| 9 | `supersector_name` | `varchar` | `String` | no | `sae.supersector.supersector_name` | left join on column 8 |
| 10 | `employment_not_seasonally_adjusted` | `bigint` | `Int64` | no | type `01`, seasonal `U` | x 1000, rounded |
| 11 | `employment_seasonally_adjusted` | `bigint` | `Int64` | yes | type `01`, seasonal `S` | x 1000, rounded |
| 12 | `production_employment` | `bigint` | `Int64` | yes | type `06` | x 1000, rounded |
| 13 | `avg_weekly_hours` | `double` | `Float64` | yes | type `02` | as published |
| 14 | `avg_hourly_earnings` | `double` | `Float64` | yes | type `03` | USD |
| 15 | `avg_weekly_earnings` | `double` | `Float64` | yes | type `11` | USD |
| 16 | `production_avg_weekly_hours` | `double` | `Float64` | yes | type `07` | |
| 17 | `production_avg_hourly_earnings` | `double` | `Float64` | yes | type `08` | USD |
| 18 | `production_avg_weekly_earnings` | `double` | `Float64` | yes | type `30` | USD |
| 19 | `preliminary` | `boolean` | `Boolean` | no | `footnote_codes` | `P` on the row |
| 20-22 | lineage | | | no | | |

The hours and earnings names are `ces.monthly`'s (`production_` = production and nonsupervisory employees). The
employment names are not, on purpose (section 1), and an `industry_code` does not always mean the same industry in
both datasets (section 5).

### `state_annual` (19 columns)

`year`, then columns 3-10 and 12-18 of `state_monthly` (no `date`, no `employment_seasonally_adjusted`, no
`preliminary`), then the lineage. Values are BLS's `M13`, null where the year is partial (section 3).

### `metro_monthly` (22 columns) and `metro_annual` (19)

As `state_monthly` / `state_annual` with `metro_code varchar not null` (`series_id` chars 6-10, verbatim CBSA) and
`metro_name varchar not null` (`sae.area.area_name`, e.g. `Dallas-Fort Worth-Arlington, TX`) in place of
`state_fips` and `state_name`. The six Puerto Rico MSAs are rows (`metro_name like '%, PR'`); BLS's metro release
covers the other 387.

### `metro_division_monthly` (22 columns) and `metro_division_annual` (19)

As the metro tables with `division_code` (`series_id` chars 6-10, ending `4`) and `division_name`
(`sae.area.area_name`, e.g. `New York-Jersey City-White Plains, NY-NJ`) in place of `metro_code` and `metro_name`.

### `new_york_city_monthly` (20 columns) and `new_york_city_annual` (17)

As `state_monthly` / `state_annual` without the two area columns (3 and 4): the table holds one area, so the key is
`(date, industry_code)` / `(year, industry_code)`. `production_employment` is null on every row (BLS publishes no
NYC PE employment) and is kept so that every area table has the same measures.

### `diffusion_index` (9 columns)

| # | Column | DuckDB | polars | Null | From | Rule |
|---:|---|---|---|---|---|---|
| 1 | `year` | `smallint` | `Int16` | no | `year` | |
| 2 | `date` | `date` | `Date` | no | `year`, `period` | first of the month |
| 3 | `universe` | `varchar` | `String` (`Literal`) | no | `series_id` chars 4-5 | `states` (50 states + DC) / `msas` (387 U.S. MSAs) |
| 4 | `span_months` | `bigint` | `Int64` | no | data type | 1, 3, 6, 12 |
| 5 | `diffusion_index` | `double` | `Float64` | no | `value` | 0-100, seasonally adjusted total nonfarm, as published |
| 6 | `preliminary` | `boolean` | `Boolean` | no | `footnote_codes` | `P` |
| 7-9 | lineage | | | no | | |

### Null policy

Only the measures are nullable, and never `employment_not_seasonally_adjusted`; nothing is filled. A null means
"BLS publishes no such series for this area and industry, or not in this month", and on annual rows also "the year
is partial". Non-null counts per column:

| Column | `state_monthly` | `state_annual` | `metro_monthly` | `metro_annual` | `metro_division_monthly` | `metro_division_annual` | `new_york_city_monthly` | `new_york_city_annual` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| rows = `employment_not_seasonally_adjusted` | 1,829,094 | 149,303 | 4,353,969 | 355,348 | 867,258 | 70,782 | 45,801 | 3,738 |
| `employment_seasonally_adjusted` | 766,236 | | 173,193 | | 16,317 | | 441 | |
| `production_employment` | 28,817 | 2,330 | 11,496 | 928 | 855 | 69 | 0 | 0 |
| `avg_weekly_hours`, `avg_hourly_earnings`, `avg_weekly_earnings` | 126,720 | 10,158 | 90,111 | 7,210 | 7,953 | 635 | 237 | 19 |
| `production_avg_weekly_hours`, `production_avg_hourly_earnings` | 68,894 | 5,570 | 17,446 | 1,404 | 5,265 | 421 | 903 | 73 |
| `production_avg_weekly_earnings` | 68,870 | 5,568 | 17,434 | 1,403 | 5,385 | 431 | 903 | 73 |

Why the rest are null: adjusted employment exists for 34 statewide industries and for metro, division and NYC
total nonfarm only, from 1990 (claim 026); no hours or earnings for government; metro all-employee hours and
earnings only for total private, production-employee ones for 17 industries (claim 032); AE hours from 2007, PE
from 2001 (claim 033); PE employment for 137 series only, and the PE triple is incomplete in 429 rows of 2001-2004
(claim 031), so each column is null on its own; 40 annual values are partial years (section 3).

## 5. Double counting

Within each table the areas do not overlap and adjusted employment is a column, so the one nesting left is the
industry hierarchy, behind `industry_level`. Sums of employment for 2026-09 (thousands of jobs as stored x 1000):

| Table | Unfiltered | `industry_level = 'total'` | `industry_level = 'supersector'` | Against |
|---|---:|---:|---:|---|
| `state_monthly` | 1,056,555,400 (4,162 rows, 6.6x) | 160,096,000 (53) | 160,096,000 (530) | Exact: all 53 units publish all ten supersectors and they sum to their total |
| `state_monthly`, adjusted column | 881,118,600 | 160,024,100 | 160,019,400 | 52 of 53 units publish all ten adjusted supersectors |
| `metro_monthly` | 791,528,000 (9,977) | 141,046,000 (393) | 138,995,900 (3,479) | In the 319 MSAs that publish all ten the sum is exact; the others fall short, never over |
| `metro_division_monthly` | 306,852,500 (1,986) | 48,822,800 (37) | 48,624,300 (366) | The 37 divisions sum exactly to their 13 MSAs (claim 018); 33 publish all ten supersectors, exactly |
| `new_york_city_monthly` | 32,507,000 (105) | 4,801,900 (1) | 4,801,900 (10) | Exact; NYC lies inside division 35614 (claim 014), which is why it is not in that table |
| `state_annual`, 2025 | 1,050,068,600 (4,162) | 159,211,400 (53) | | |

Which levels add up within one area and month (measured over every monthly U row of every area table, 1939-2026:
area-months where the level's sum exceeds total nonfarm by more than 0.05 thousand):

| `industry_level` | Sum it within itself? | Measured |
|---|---|---|
| `total` | one row | |
| `supersector` | **yes, exhaustive**: equals total nonfarm where all ten are published (claim 023) | 0 of 213,324 |
| `government_ownership` | **yes, exhaustive where all its parts are published**: federal + state + local, or federal + total state and local, equals `90000000`. 90940000 replaces the state/local split in 12 areas (6 Alabama and 5 Arizona MSAs, DC statewide) that never publish 90920000 or 90930000. Where a part is unpublished the sum falls short of `90000000`, except that BLS's own state + local exceeds its government total in 7 metro area-months where federal is unpublished, by up to 1.0 thousand (Ponce 2006-07, 2009-07, 2010-10; Mayaguez 2009-07; Muncie 2023-08, 2024-06, 2024-07): the table holds raw exactly | Against total nonfarm, 0 of 199,557. Against `90000000`: 0 differences in the 194,100 area-months that publish federal and either state and local or 90940000 (`90910000 + 90940000 = 90000000` in all 5,028 of the latter, claim 023); among the other 5,457, 4,995 short of it and 7 over (the 5,002 differences: 312 state, 4,534 metro, 156 division) |
| `supersector_part`, `sector`, `naics3`, `naics4`, `naics5_6` | **yes, but partial**: the codes of one level never nest, but detail is non-exhaustive, so the sum falls short of the parent (claim 024) | 0 of 195,486 / 119,361 / 107,619 / 60,237 / 26,478 |
| `aggregate` | **no**: 05, 06, 07, 08 nest (05 = 06 + 08, 07 = 08 + 90) | exceeds total in all 213,324 |
| `government_detail` | **no**: overlapping constructs, not a partition. 90922000 State excl. Education holds 90922622 State Hospitals (Massachusetts 2026-09: 83.4 and 4.2); 90931611 Local Education holds 90936111 Elementary and Secondary (New York: 588.7 and 521.9); 90912991 Federal excl. DoD and 90912993 excl. Postal Service overlap | read row by row |

Never sum two levels with each other. On adjusted employment the same holds, except that Puerto Rico's adjusted
supersectors exceed its total in 13 months of 2001-2002 (claim 023). Annual rows add within 0.1 thousand per
identity, not exactly (claim 023). The 50 states + DC (`state_fips not in ('72','78')`) are not national CES total
nonfarm: 159,109.4 against 159,254 thousand, U, 2026-09 (claim 037); `lake.data.bls.ces` is the national figure.
Metro rows never add to states (claim 017). `diffusion_index` has no additive measure: filter `universe` and
`span_months` before reading it.

**Joining other datasets.** OEWS: `using (state_fips)`, `using (metro_code)`, `using (division_code)`, exact only
within one delineation vintage (OEWS May 2024 on; OEWS published divisions 2011-2017 only, claim 045). QCEW:
`qcew.area_code = s.state_fips || '000'` and `qcew.area_code = 'C' || left(m.metro_code, 4)` (QCEW knowledge base,
from the BLS area guide); a verbatim join returns 0 rows without an error, and divisions and NYC have no QCEW area.
National CES: compare `employment_seasonally_adjusted` with `ces.monthly` rows `where seasonally_adjusted` and
`employment_not_seasonally_adjusted` with `where not seasonally_adjusted`, never one join on `(date,
industry_code)`, which returns two CES rows per SAE row. An `industry_code` joins CES only where it means the same
industry: not `15000000` (no CES code), `41000000` (CES wholesale is `41420000`), `43000000` (SAE includes
utilities, CES does not), `43220000` (CES utilities is `44220000`) or `43400089` (CES transportation and
warehousing is `43000000`) (CES knowledge base, claim 021). `ces.*.industry_level` is a number and does not join
this one.

## 6. Build

- **Module** `packages/dd_clean/src/dd_clean/bls/_sae.py`, lazy polars through `dd_clean._polars`, like
  `_oews.py`. `SaeTable` is a `Literal` of the nine `sae.<table>` names; one `SAE_TABLES` mapping gives each its
  `lake.data.bls.sae` name and `pl.Schema`, which the migration must match column for column.
- **Read** (`_polars.read`): `sae.data_1_alldata`'s `series_id, year, period, value, footnote_codes` and the three
  lineage columns, with the route of section 2 as the pushed-down `where` (for example
  `substr(series_id, 6, 5) = '00000' and substr(series_id, 4, 2) not in ('00', '99') and right(series_id, 2) <> '26'
  and value is not null`), plus the four small label tables. `sae.series` is read by the `routed` check only.
- **Pivot**: decode seasonal, state, area, industry and data type from `series_id`; `group_by` the key and `agg`
  one `when(measure).then(value).max()` per measure, `preliminary` and the lineage `max`, as `build_ces`; then the
  unit conversion, `industry_level`, `supersector_code` and the label joins; sort by the key. An annual table reads
  its route's monthly rows beside its `M13` rows and nulls an `M13` value whose series has fewer than 12 monthly
  values that year (a count per `series_id` and `year`).
- **Grain**: the route is read once per table; the lazy pivot is collected a slice of years at a time
  (`sae_bands`: consecutive years of about 150,000 raw observations of the table's grain each, together covering
  every year), polars pushing each slice's `year` filter down to the rows read. The year is in every key, so the
  slices concatenate into the table in key order. The checks run a slice at a time against a second read; the
  table is then written whole, one `_polars.replace` (`where = "true"`), so it holds one vintage.
- **Memory, measured** (2026-11-15, `/usr/bin/time -v` of `dd-clean bls build`, every check and the lake insert
  included, DuckDB's default threads): peak RSS 2.8-3.2 GB on `metro_monthly` (7-8 s), 1.9 GB or less on every
  other table (one run of all nine: 3.3 GB in 19 s, against 4.5 GB in 18.5 s); pivoting whole tables, as the first build did, peaked at 4.19 GB and 3.10 GB.
  A pivot peaks at about 1 KB per row it builds (0.12 GB for a metro year, 2.2 GB above the read for the whole of
  `metro_monthly`), so the slices keep it small. What bounds a build is then the route's raw rows (`metro_monthly`:
  4,861,317 x 8 columns, 0.65 GB), the table's rows (4,353,969 x 22, 0.83 GB, twice while copied into one chunk)
  and the insert, which reads the Arrow stream as a copy and writes a parquet file per DuckDB thread.
- **Migration**: `incubator/V13__data_bls_sae_by_question.sql`: `create schema lake.data.bls.sae` and the nine
  tables of section 4, NOT NULL on every column but the nullable measures, a comment per table naming its key, one
  header comment on which `industry_level` values add up (section 5), the data type code beside each measure, as
  `V10` and `V8` do.

**Checks** (each a query of offending rows, before the write). First those read straight from raw: `routed`,
`annual_unadjusted` and the `sae.industry` half of `levels_disjoint`. Then, a slice of years at a time, the others
in this order. Last `one_vintage`, over every slice's observations:

| Check | Invariant | Catches |
|---|---|---|
| `unique_key` | One row per key (per slice of years; the date or year is in every key) | A label table with a duplicate code fanning rows out |
| `labels_found` | Only the nullable measures are null | An unknown `xx000000` code (no `industry_level`), an unknown state, area, industry or data type span, a period that is not a month, an employment value missing where another measure is published |
| `effective_matches_period` | `dd_effective_date` is the first of the month after `date` (January 1 of `year + 1` for annual rows) | A rule changed in `dd_scrape` only |
| `values_reconcile` | Per year and measure (seasonal code and data type), the count of the table's non-null measure values equals the count of raw non-null values of its route, type `26` aside, and their sum equals raw's (jobs as `round(value * 1000)`, exactly; hours and dollars within 1e-9 of the sum). On annual tables raw's side counts only the `M13` values of series with all of `M01`-`M12` that year, from its own read of raw, not through the build's partial-year rule. Value equality is proven cell by cell outside the build (section 7) | Two observations on one key and measure; a new data type the pivot drops; a lost rounding (a bare cast is a job short on 29,875 area values); a changed partial-year rule |
| `levels_disjoint` | Over `sae.industry` and the level map: no two codes of one of `sector`, `naics3`, `naics4`, `naics5_6` where the last six digits of one, trailing zeros removed, are a prefix of the other's; and no area and period of the table (its built rows, one per raw cell by `values_reconcile`) publishes 90940000 beside 90920000 or 90930000 | A new code that would make a level sum count a job twice |
| `routed` (assumption) | Every series of `sae.series` and of `sae.data_1_alldata` falls in exactly one route of section 2 | A new area-code kind or pseudo-state, whose rows would land in no table |
| `counts_whole` (assumption) | Every type `01`/`06` value x 1000 is within 1e-3 of an integer | A fraction the bigint would lose |
| `one_vintage` (assumption) | One `dd_as_at_date` over the rows read | A partial re-fetch mixing releases |
| `annual_unadjusted` (assumption) | No S series of the table's route has an `M13`, on every table | An adjusted annual average the annual tables would mislabel and a monthly build would drop unseen |
| `footnote_whole_row` (assumption) | No row mixes `P` and non-`P` observations | `preliminary` becoming ambiguous |

Accounting identities (supersectors, divisions, diffusion rebuild) are reference figures, not asserts: California
and Puerto Rico break some on monthly rows and every annual identity is off by rounding (claim 023). A test pins
each measure to its type code on hand-made seed rows, including an S-only month, a `P` row, a Tacoma null, a
type-26 row and a partial-year `M13`.

## 7. Row counts and reference figures

Measured on raw (the queries count distinct cells of each route, non-null values only):

| Table | Rows | Latest period | Of which |
|---|---:|---:|---|
| `state_monthly` | 1,829,094 | 4,162 (2026-09) | 53 units, 1939-2026 |
| `state_annual` | 149,303 | 4,162 (2025) | |
| `metro_monthly` | 4,353,969 | 9,977 | 393 MSAs, 1949-2026 |
| `metro_annual` | 355,348 | 9,977 | |
| `metro_division_monthly` | 867,258 | 1,986 | 37 divisions, 1949-2026 |
| `metro_division_annual` | 70,782 | 1,986 | |
| `new_york_city_monthly` | 45,801 | 105 | 105 industries, 1950-2026 |
| `new_york_city_annual` | 3,738 | 105 | |
| `diffusion_index` | 3,432 | 8 | 2 universes x 4 spans x 429 months, 1991-01 to 2026-09 |

The four monthly area tables hold 7,096,122 rows: the 7,096,182 monthly (state, area, industry) cells of raw less
Tacoma's 60 null months. The eight area tables hold 9,705,123 non-null measure values (raw's 9,705,163 non-null
non-26 values of their routes, less the 40 partial-year averages); with the 3,432 diffusion values that is the
9,708,555 of the introduction. Two assumption queries behind section 1: rows with no U employment value but
another measure, 0 in every route; S observations with no non-null U twin, 0:

```sql
-- S employment observations without a non-null U value in the same month: 0
select count(*) from (select substr(series_id,4,15), year, period from lake.raw.bls.sae.data_1_alldata
  where series_id like 'SMS%01' except select substr(series_id,4,15), year, period
  from lake.raw.bls.sae.data_1_alldata where series_id like 'SMU%01' and value is not null);
-- (state, area, industry, year, period) cells with a non-null value but no non-null U employment: 0 outside
-- Tacoma's 65 all-null cells
with c as (select s.state_code, s.area_code, s.industry_code, d.year, d.period,
    count(*) filter (where s.data_type_code = '01' and s.seasonal = 'U' and d.value is not null) u01,
    count(d.value) filter (where s.data_type_code <> '26') n
  from lake.raw.bls.sae.data_1_alldata d join lake.raw.bls.sae.series s using (series_id)
  where s.state_code not in ('00', '99') group by all)
select count(*) filter (where u01 = 0 and n > 0) from c;
-- partial-year M13 values: 40 (state 7, metro 24, division 9; none of type 01)
select count(*) from (select series_id, year from lake.raw.bls.sae.data_1_alldata
  where series_id like 'SMU%' and value is not null and substr(series_id, 4, 2) not in ('00', '99')
  group by all having count(*) filter (where period = 'M13') = 1 and count(*) filter (where period <> 'M13') < 12);
```

Reference figures the build must reproduce (thousands in the source become whole jobs in the tables):

| # | BLS figure (source) | Query on the target table | Measured on raw |
|---:|---|---|---|
| 1 | New Jersey, SA, +14,900 over the month ([state release](https://www.bls.gov/news.release/laus.nr0.htm)) | `select date, employment_seasonally_adjusted from sae.state_monthly where state_fips = '34' and industry_code = '00000000' and date in ('2026-08-01', '2026-09-01')` | 4,362,500 -> 4,377,400 (+14,900; unadjusted +27,900) |
| 2 | South Carolina +12,500 (same) | as 1, `'45'` | 2,428,800 -> 2,441,300 |
| 3 | Wisconsin -13,700, the only decrease (same) | as 1, `'55'` | 3,057,000 -> 3,043,300 |
| 4 | Texas +154,300 over the year, SA (same) | as 1, `'48'`, dates `2025-09-01`, `2026-09-01` | 14,307,000 -> 14,461,300 |
| 5 | California +129,300 (same) | as 4, `'06'` | 18,022,300 -> 18,151,600 |
| 6 | North Carolina +67,000 (same) | as 4, `'37'` | 5,061,000 -> 5,128,000 |
| 7 | District of Columbia -25,800, the only loss (same) | as 4, `'11'` | 745,700 -> 719,900 |
| 8 | Dallas-Fort Worth-Arlington +43,900 over the year, not adjusted ([metro release](https://www.bls.gov/news.release/metro.nr0.htm)) | `select date, employment_not_seasonally_adjusted from sae.metro_monthly where metro_code = '19100' and industry_code = '00000000' and date in ('2025-09-01', '2026-09-01')` | 4,308,200 -> 4,352,100 (+1.0%) |
| 9 | Charlotte +25,400 (same) | as 8, `'16740'` | 1,381,600 -> 1,407,000 |
| 10 | Salt Lake City-Murray +22,400 (same) | as 8, `'41620'` | 841,000 -> 863,400 |
| 11 | Washington-Arlington-Alexandria -61,000, -1.8% (same) | as 8, `'47900'` | 3,353,000 -> 3,292,000 (-1.8%) |
| 12 | Bloomington IN -3,800, -4.7%; Flagstaff -2,800, -3.9% (same) | as 8, `'14020'`, `'22380'` | 80,600 -> 76,800 (-4.7%); 72,500 -> 69,700 (-3.9%) |
| 13 | California total private average hourly earnings 42.58 (P), 2026-09; 41.78, 2025-09 ([API, SMU06000000500000003](https://api.bls.gov/publicAPI/v2/timeseries/data/SMU06000000500000003)) | `select date, avg_hourly_earnings, preliminary from sae.state_monthly where state_fips = '06' and industry_code = '05000000' and date in ('2025-09-01', '2026-09-01')` | 41.78; 42.58, preliminary |
| 14 | The same, 2025 annual average 41.32 | `select avg_hourly_earnings from sae.state_annual where state_fips = '06' and industry_code = '05000000' and year = 2025` | 41.32 |
| 15 | Diffusion, 2026-09: states 49.0 (1 month), 79.4 (12); MSAs 41.9, 62.1 (series SMS00000000000000021/24, SMS99999990000000021/24) | `select universe, span_months, diffusion_index from sae.diffusion_index where date = '2026-09-01'` | 49.0, 58.8, 74.5, 79.4; 41.9, 52.1, 64.1, 62.1 |
| 16 | National CES total nonfarm SA 159,128 (P) ([API, CES0000000001](https://api.bls.gov/publicAPI/v2/timeseries/data/CES0000000001)); not the sum of states | `select sum(employment_seasonally_adjusted) from sae.state_monthly where industry_code = '00000000' and date = '2026-09-01' and state_fips not in ('72', '78')` | 159,034,300 (93,700 short; with PR and VI 160,024,100) |

Internal figures a correct build also shows, 2026-09 U (claims 014, 018): the NY MSA (`metro_monthly`, `metro_code`
35620) 10,019,900 = its four divisions in `metro_division_monthly` 35614 6,390,300 + 35004 1,388,500 + 35084
1,051,000 + 29484 1,190,100; `new_york_city_monthly` total nonfarm 4,801,900, less than 35614. California
`naics3` rows sum to 13,252,600 and `sector` rows to 10,035,900, both under its 18,113,700 total nonfarm;
section 5's totals; 0 rows with `employment_not_seasonally_adjusted` null; 0 partial-year values in the annual
tables.

## 8. Existing tables

None: `lake.data.bls.sae` does not exist and nothing reads it. What exists around the dataset and what the build
step must add or fix:

- The knowledge base has five files and no `clean_tables.md` or clean data dictionary; this file and a
  `sae_clean_data_dictionary.md` become them. `relationships_to_other_datasets.md` gains the OEWS, QCEW and CES
  join rules of section 5.
- `README.md` and `series_id_and_classifications.md` say `M13` is published only for complete years; 40 are partial
  (claim 028).
- `dd-clean bls build` (`packages/dd_clean/src/dd_clean/bls/__init__.py`) needs the nine table names.
- `docs/dev/clean-table-patterns.md` has three rows from this build: the adjusted column beside its unadjusted
  twin where one measure is adjusted and every adjusted value has a twin (the measurements of section 1), the
  derived table kept because its universe is undocumented, and the `sae_bands` slice-of-years pivot with DuckDB's
  default threads and its measured peak (section 6).

## 9. Open questions for the owner

1. **A division's MSA**: add `metro_code` to the division tables from a hand-kept 37-row OMB Bulletin 23-01 map? It
   would be exact (U divisions sum to the parent on every month, claim 018) and could be checked by that identity,
   but it is the one fact not in BLS's files.
2. **Diffusion indexes**: kept as `diffusion_index` (this design), or left in raw as derivable like type `26`?

## 10. Review

Two critics reviewed the first draft (commit 2a10f85); each finding was reproduced on raw before the design changed.

- **`naics3` double counted (analyst, major)**: reproduced (467 sector rows in 181 areas over 936 `naics3` children;
  California `naics3` 22,523.3 against 18,113.7). The eleven `xxNN0000` codes and 43400089 are now `sector`
  (12 codes, `naics3` 72); added `levels_disjoint`; section 5 now says level by level what sums. Over all history
  no summable level exceeds total nonfarm in any area-month. Claim 020 amended.
- **Government levels (analyst, major)**: reproduced (12 areas with 90940000 never publish 90920000/90930000 in any
  month; federal + 90940000 = 90000000 in all 5,028 U area-months; the Massachusetts and New York nestings).
  90940000 moved to `government_ownership`. `government_detail` is overlapping constructs (federal excl. DoD and
  excl. Postal Service overlap), so no non-nesting split exists: it is documented as never summed. Claim 023 amended.
- **NYC in the division tables (analyst, major)**: reproduced (53,624,700 against 48,822,800, +9.8%). NYC has its own
  pair, `new_york_city_monthly` / `new_york_city_annual`; `area_type` is gone; former open question 1 is closed.
- **Codes do not join QCEW verbatim (analyst, major)**: confirmed from the QCEW knowledge base (`SS000`,
  `'C' || first four CBSA digits`); this worktree's QCEW tables are empty, so it was not measured here. The Codes
  decision is corrected, the columns take OEWS's names (`state_fips`, `division_code`, `division_name`) so OEWS
  joins by name, and section 5 gives the QCEW expressions. Claim 045 amended.
- **SAE does not line up with CES (analyst, major)**: reproduced the New Jersey figures (+14.9 adjusted, +27.9
  unadjusted) and, from `information_schema` and the CES knowledge base, the CES key and code differences.
  `employment` is renamed `employment_not_seasonally_adjusted`, the "line up" sentence is removed and section 5
  lists the codes that differ. Rejected in part: `industry_level` keeps its name, because `oews.*.industry_level` is
  already the text column with this vocabulary (V10) and SAE follows OEWS; section 5 says CES's is numeric.
- **`supersector_code` did not match the `supersector` level (analyst, minor)**: reproduced (2,073 detail rows
  under 10/20/31/32/41/42/43). It is now the parent among the ten supersectors.
- **Partial-year annual averages unmarked (analyst, minor)**: reproduced (40: 02, 03, 11 7 each; 07, 08, 30 6 each;
  06 1). `months_in_average` was rejected because it would be wrong on the row: all 40 sit on rows whose employment
  has 12 months. The 40 values are null instead (counts in section 4), and listed in section 2. Claim 028 amended.
- **`naics5`/`naics6` mislabelled (analyst, minor)**: reproduced the 9 single-zero codes. A hand map was not added,
  because shape cannot tell them apart and part of the finding's list was wrong (`42449120` Home Furnishings
  Retailers is five-digit NAICS 44912, which has six-digit children). The two levels are merged into `naics5_6` (18
  codes), which does not nest (`levels_disjoint`).
- **Memory claim covered only part of the build (fidelity, major)**: reproduced (the whole-table build with label
  joins, sort, checks and write peaked at 4.13-4.20 GB). Year chunks, per-chunk checks and `threads = 4` are now
  part of the design, measured end to end at 3.33-3.50 GB over four runs (section 6). Later replaced by the
  `sae_bands` slices with DuckDB's default threads: 2.8-3.2 GB on `metro_monthly`, 3.3 GB for all nine (section 6).

A second review, of the built tables (four reviewers: code, an independent SQL rebuild, the published source, repo
conventions), each finding reproduced first:

- **Unrouted observations dropped unseen (code, major)**: reproduced (two `data_1_alldata` rows of area `12345`,
  not in `sae.series`, landed in no table and no check failed). `routed` now reads the series of both files, by
  counting the route predicates in the scan. On the real lake 0 series of either file are on no route.
- **A dropped rounding passes (conventions, major)**: reproduced (29,875 area jobs values a bare cast puts a job
  short; claim 010's 29,889 includes type `26`). `values_reconcile` now compares sums as well as counts, and a
  seed (Dallas 2023-07, 4,191.9) pins a value a bare cast truncates.
- **The partial-year rule half covered (conventions, major)**: reproduced (40 partial values: 21 of 9 months, 19 of
  11). `values_reconcile` counts complete years from its own read of raw on annual tables, and an 11-month seed
  pins a null.
- **An adjusted `M13` accepted by a monthly build (code, minor)**: `annual_unadjusted` now runs on every table.
- **`government_ownership` sums (code and rebuild, minor)**: reproduced (5,002 area-months off `90000000` where
  a part is unpublished, 7 of them over); section 5 and V13's header now say where it is exact.
- **`naics_sector` beside OEWS's `sector` (conventions, minor)**: renamed `sector`; section 1 says which values
  are shared with OEWS.
- **Untested level and supersector maps (conventions, minor)**: every hand-kept code and parent is now a test case
  (`supersector_code` is a function, as `industry_level` is).
