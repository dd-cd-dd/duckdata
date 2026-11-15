# SAE clean tables: target schema (design, not yet built)

The design of `lake.data.bls.sae`, the analysis-ready tables of CES State and Area (BLS `sm`), at the level of
the OEWS [clean_tables.md](../../oews/clean_tables.md). It rests on the checked claims in
[verified_claims.jsonl](verified_claims.jsonl) (cited as `claim 0NN`); the patterns it follows are in
[clean-table-patterns.md](../../../../dev/clean-table-patterns.md), and where it departs from one the row and the
measurement are named. Nothing is built yet: no `dd_clean` module, no migration. When it is, this file becomes the
dataset's `clean_tables.md`.

Every figure below was measured on this worktree's lake, which holds one raw vintage: the files stamped
2026-10-20 14:00 UTC (data through September 2026, 2025 benchmark; 9,943,746 observations of 22,927 series).
`sae.<table>` is `lake.raw.bls.sae.<table>`; a target table is written `sae.state_monthly` for
`lake.data.bls.sae.state_monthly`.

| Table | Analyst question | Key (unique, non-null) | Raw rows that feed it | Rows, all history | Rows, latest |
|---|---|---|---|---:|---:|
| `state_monthly` | Jobs, hours and earnings of an industry in a state, month by month | `(date, state_code, industry_code)` | `area_code` `00000`, `state_code` not `00`/`99`, `M01`-`M12` | 1,829,094 | 4,162 (2026-09) |
| `state_annual` | The same, BLS's annual averages | `(year, state_code, industry_code)` | the same series, `M13` | 149,303 | 4,162 (2025) |
| `metro_monthly` | An industry in a metropolitan statistical area | `(date, metro_code, industry_code)` | `area_code` ending `0`, not `00000` (393 MSAs) | 4,353,969 | 9,977 |
| `metro_annual` | The same, annual averages | `(year, metro_code, industry_code)` | the same series, `M13` | 355,348 | 9,977 |
| `metro_division_monthly` | The parts of the 13 largest MSAs, and New York City | `(date, area_code, industry_code)` | `area_code` ending `4` (37 divisions) and `93561` | 913,059 | 2,091 |
| `metro_division_annual` | The same, annual averages | `(year, area_code, industry_code)` | the same series, `M13` | 74,520 | 2,091 |
| `diffusion_index` | How widespread employment growth is across states or MSAs | `(date, universe, span_months)` | `state_code` `00` and `99` (types `21`-`24`) | 3,432 | 8 |

All data types but `26` feed the three geographies; `26` (the 3-month average change) stays in raw (section 2).
The tables hold every other non-null raw value: 9,708,595 = 9,943,746 observations - 65 nulls - 235,086 type-26
values, counted in section 6.

**The latest data.** Every series ends in the same month (2026-09 in this vintage) and footnote `P` is on exactly
that month's rows (claim 004), so the latest release is one filter on every monthly table:

```sql
from lake.data.bls.sae.state_monthly where preliminary;                 -- 4,162 rows, 2026-09
from lake.data.bls.sae.state_annual where year = 2025;                 -- the latest annual averages
from lake.data.bls.sae.metro_monthly where preliminary and industry_code = '00000000';  -- 393 MSAs
```

History rides along: every release restates every series for its whole history (claim 041), so the table is
replaced whole from one raw vintage and holds 1939-01 to 2026-09 (claim 034).

## 1. Decisions

| Question | Decision | Why (measured) |
|---|---|---|
| Shape | **One table per geography and grain**: state, metro, metro division (with NYC), each monthly and annual, plus `diffusion_index` | The geographies overlap: U total nonfarm summed over all 484 areas in 2026-09 is 354,766.7 thousand, 2.2x the 160,096.0 of the 53 statewide units (claim 019). MSAs and divisions nest exactly (claim 018), metros filed under a state exceed it (DC 4.58x, claim 017). The OEWS split (`state` / `metro` / `metro_division`) applies unchanged |
| Two grains | **Monthly and annual tables, as `ces.monthly` / `ces.annual`** | `M13` is BLS's annual average, not derivable: hours and earnings are weighted (up to $123.27 a week off the 12-month mean, claim 029), 40 averages cover partial years (claim 028), and an analyst's float `avg()` of employment disagrees with BLS on about 10,690 series-years (claim 029). `M13` exists only on U series, so the annual tables have no adjusted column |
| Seasonal adjustment | **One column, `employment_seasonally_adjusted`, beside `employment`**, not a key column. Deviation from the pattern row "A variant that is a separate estimate (seasonal adjustment) as a key column" | That row rejects paired columns because they double the width, leave rows without a twin and make row flags ambiguous. None holds here. Only one measure is adjusted (type `01`; hours, earnings and PE never, claim 008), so the pair is one column. Every adjusted month has its unadjusted row: 0 S observations without a non-null U one (query in section 7), so no row exists for the adjusted value alone. `P` is on every observation of 2026-09 and no other (claim 004) and the lineage is per period, so `preliminary` and the three `dd_*` columns are the same for both. A key column would add 956,187 rows (766,236 state, 173,193 metro, 16,758 division) whose seven other measures are null by construction, and make every unfiltered sum count the adjusted month twice |
| Which measures | **Eight published level types: `01` U and S, `06`, `02`, `03`, `11`, `07`, `08`, `30`**. Type `26` stays in raw | `26` recomputes exactly: all 235,086 values equal `round((S01[t] - S01[t-3]) / 3, 1)` (claim 035); pattern row "derived columns that recompute exactly: left in raw". Weekly earnings are kept: `round(hours x hourly, 2)` misses on 3,239 monthly AE and 151 PE rows (claim 030); pattern row "derived columns that do not recompute are kept" |
| Diffusion indexes | **Kept, in their own table**. Deviation from the same pattern row | They do rebuild exactly from the S total nonfarm the state and metro tables hold, but only with a universe BLS does not document (387 U.S. MSAs, 386 before 2000, no PR, no divisions, no NYC) and a null-safe average over units with both months; over all 431 metro areas 15 of 429 months match (claim 036). A user cannot be expected to reproduce them. They are another grain (one value per universe, span and month, no area or industry), so they get a table, not columns |
| Units | **Jobs as whole jobs, `Int64`**: `round(value * 1000)` | Every jobs value is a multiple of 0.1 thousand (claim 009), so the conversion is exact; a bare cast is wrong on 29,889 values (claim 010). Hours and dollars stay `Float64` as published |
| Codes | **Verbatim**, `state_code` (FIPS, = `oews.state.state_fips`), `metro_code` (5-digit CBSA, = `oews.metro.metro_code`), `area_code`, `industry_code` (8 digits), each beside its name | They join back to raw, to `sm.*` documentation and to OEWS and QCEW (claim 045) without decoding |
| Industry level | **`industry_level`, a `Literal`, from a hand-kept map for the 22 `xx000000` codes, 43400089 and the 24 `90` codes, by shape for the rest** (section 3). Deviation from "level by lookup from a column that states it": `sae.industry` states none (claim 020) | It is what tells an analyst which rows add up: in 2026-09 the ten `supersector` rows sum exactly to total nonfarm in all 53 states (160,096.0, claim 023), while an unfiltered sum is 6.6x. 15 coexists with 10 and 20 in 116 areas (claim 022), so 10 and 20 must sit at another level than 15 |
| Supersector | **`supersector_code` (first two digits) and `supersector_name` from `sae.supersector`**, as `ces.monthly` | `supersector_code` equals `left(industry_code, 2)` on every series (claim 003). The two label tables name `43` differently (claim 021): each column keeps its own table's name |
| A metro's state | **Not carried** (pattern row "a state column on area tables: rejected where lossy") | A metro's `state_code` is a filing key: 47 metros are multi-state, divisions are filed apart from their MSA (claim 016) |
| A division's MSA | **Not carried** (open question 2) | No source column gives it (claim 018); it needs a hand-kept OMB map |
| New York City | **In `metro_division_*`, `area_type = 'nonstandard'`** (open question 1) | It lies inside division 35614 (claim 014): the one nesting left inside a geography table, behind `area_type` |
| `preliminary` | **One boolean per monthly and diffusion row**; none on annual rows | `P` is on whole rows only (claim 004). No `M13` carries `P` |
| Footnote `C` | **Dropped** (a knowledge-base note) | 41 values of 2024, mixed within cell-months, so a row flag would not be exact (claim 005) |
| Null values | **The 65 null observations are dropped as fillers**, so `employment` is NOT NULL | They are one series' 1982-1986 run with no other measure in those months (claim 006): a row of nulls would read as a published cell. In every other row the U employment value is present (0 exceptions, section 7) |
| Build grain | **Whole table, one table per transaction** (pattern row "replace the whole table") | Every release restates history (claim 041) and the lake holds one vintage (claim 001); rows kept from an earlier build would mix vintages |
| `year` dtype | **`Int16` (`smallint`)**, as `oews.*` and `ces.*`. Deviation from "one integer dtype, `Int64`" that both existing datasets already make | The raw `year` is `SMALLINT`: no cast from raw, and the tables join `ces.*` and `oews.*` on the same type |

## 2. Which raw row lands in which table

The route is a pure function of `series_id` (claim 003: `SM` + seasonal + state + area + industry + data type), so
the build reads `sae.data_1_alldata` alone and never joins `sae.series`. `area_code` is `substr(series_id, 6, 5)`.

| Raw rows | Table | Column |
|---|---|---|
| `state_code` `00` or `99` (types `21`-`24`) | `diffusion_index` | `universe` `states` (`00`) / `msas` (`99`); `span_months` 1, 3, 6, 12 from `21`-`24` |
| `area_code` `00000`, other `state_code`, `M01`-`M12` | `state_monthly` | type `01` U -> `employment`; `01` S -> `employment_seasonally_adjusted`; `06`, `02`, `03`, `11`, `07`, `08`, `30` (all U) -> their columns |
| the same, `M13` | `state_annual` | the same U columns (no S `M13` exists, claim 028) |
| `area_code` ending `0`, not `00000` | `metro_monthly` / `metro_annual` | as above |
| `area_code` ending `4`, or `93561` | `metro_division_monthly` / `metro_division_annual` | as above; `area_type` `metro_division` (ending `4`) / `nonstandard` (`93561`) |
| type `26` (537 series: statewide `00000000` and `05000000`, metro and division `00000000`) | none | derivable (claim 035) |
| `value` null (65 rows, claim 006) | none | fillers |

The last digit of the area code is exact: 393 MSAs end in `0`, the 37 divisions in `4`, NYC in `1`, the pseudo-area
`99999` in `9` (claim 013). A code that matches no route fails the build (`routed`, section 7).

**What a clean table does not reach** (everything else in raw is a value in exactly one table):

| Raw content | Size | Why it is left out |
|---|---|---|
| Type `26`, 3-month average change | 537 series, 235,086 values | Recomputes exactly from `employment_seasonally_adjusted`: `round((e[t] - e[t-3]) / 3000, 1)` thousand (claim 035) |
| The 65 null observations of `SMU53451040000000001` | 65 rows | Fillers with no number (claim 006); the gap is a knowledge-base note |
| Footnote `C` | 41 values | Mixed within rows; the values themselves are in the tables (claim 005) |
| `sae.series.state_code` of metro and division series | 14,531 series | A filing key that reads as containment (claim 016) |
| `sae.series` `benchmark_year`, `begin_*`, `end_*`, `footnote_codes` | 22,927 series | Constant (2025, 2026 M09, null) or what the rows already show (claims 001, 004, 005) |
| `series_id` | | Rebuilt as `'SM' \|\| seasonal \|\| state_code \|\| area_code \|\| industry_code \|\| data_type_code` (claim 003); `state_code` of a metro needs `sae.series` |

## 3. Decode rules

Each rule leaves a code it does not know null, and `labels_found` then refuses the table.

| Output | Rule |
|---|---|
| `date` | `year` + `period` `M01`-`M12` parsed `%YM%m`: the first of the month. Any other period fails the parse and the build |
| `employment`, `employment_seasonally_adjusted`, `production_employment` | `round(value * 1000)` cast to `Int64` |
| `industry_level` | `00000000` `total`; `05`, `06`, `07`, `08` `aggregate`; `15`, `30`, `40`, `50`, `55`, `60`, `65`, `70`, `80`, `90` `supersector`; `10`, `20`, `31`, `32`, `41`, `42`, `43` `supersector_part`; `43400089` `naics_sector` (NAICS 48-49); `90910000`, `90920000`, `90930000` `government_ownership`; any other `90` code `government_detail`; any other code by the shape of its last six digits: ends `000` `naics3`, ends `00` `naics4`, ends `0` `naics5`, else `naics6`. A new `xx000000` code is in no list and gets null. Of the 310 codes: total 1, aggregate 4, supersector 10, supersector_part 7, naics_sector 1, government_ownership 3, government_detail 20, naics3 83, naics4 163, naics5 9, naics6 9. Shape is the OEWS rule and shares its blind spot: a six-digit NAICS industry ending in 0 (449110, 561320) reads `naics5` (claim 020) |
| `area_type` | `metro_division` for an `area_code` ending `4`, `nonstandard` for `93561` |
| `universe`, `span_months` | `00` -> `states`, `99` -> `msas`; `21` -> 1, `22` -> 3, `23` -> 6, `24` -> 12 |
| `preliminary` | Footnote `P` on any of the row's observations (`str.contains`, the field can be a list). P is on all or none of a row's observations (checked, `footnote_whole_row`) |
| Names | `state_name` from `sae.state`, `metro_name` / `area_name` from `sae.area`, `industry_name` from `sae.industry`, `supersector_name` from `sae.supersector`, left-joined after the pivot |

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
| 3 | `state_code` | `varchar` | `String` | no | `series_id` chars 4-5 | verbatim FIPS; 53 values (50 states, DC `11`, PR `72`, VI `78`) |
| 4 | `state_name` | `varchar` | `String` | no | `sae.state.state_name` | left join |
| 5 | `industry_code` | `varchar` | `String` | no | `series_id` chars 11-18 | verbatim |
| 6 | `industry_name` | `varchar` | `String` | no | `sae.industry.industry_name` | left join |
| 7 | `industry_level` | `varchar` | `String` (`Literal`) | no | `industry_code` | section 3 |
| 8 | `supersector_code` | `varchar` | `String` | no | `industry_code` | first two characters |
| 9 | `supersector_name` | `varchar` | `String` | no | `sae.supersector.supersector_name` | left join |
| 10 | `employment` | `bigint` | `Int64` | no | type `01`, seasonal `U` | x 1000, rounded |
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

The measure names are `ces.monthly`'s (`production_` = production and nonsupervisory employees), so SAE and
national CES columns line up.

### `state_annual` (19 columns)

`year`, then columns 3-10 and 12-18 of `state_monthly` (no `date`, no `employment_seasonally_adjusted`, no
`preliminary`), then the lineage. Values are BLS's `M13`.

### `metro_monthly` (22 columns) and `metro_annual` (19)

As `state_monthly` / `state_annual` with `metro_code varchar not null` (`series_id` chars 6-10, verbatim CBSA) and
`metro_name varchar not null` (`sae.area.area_name`, e.g. `Dallas-Fort Worth-Arlington, TX`) in place of
`state_code` and `state_name`. The six Puerto Rico MSAs are rows (`metro_name like '%, PR'`); BLS's metro release
covers the other 387.

### `metro_division_monthly` (23 columns) and `metro_division_annual` (20)

As the metro tables with `area_code`, `area_name` and, after them, `area_type varchar not null` (`Literal`
`metro_division` | `nonstandard`).

### `diffusion_index` (9 columns)

| # | Column | DuckDB | polars | Null | From | Rule |
|---:|---|---|---|---|---|---|
| 1 | `year` | `smallint` | `Int16` | no | `year` | |
| 2 | `date` | `date` | `Date` | no | `year`, `period` | first of the month |
| 3 | `universe` | `varchar` | `String` (`Literal`) | no | `series_id` chars 4-5 | `states` (50 states + DC) / `msas` (U.S. MSAs) |
| 4 | `span_months` | `bigint` | `Int64` | no | data type | 1, 3, 6, 12 |
| 5 | `diffusion_index` | `double` | `Float64` | no | `value` | 0-100, seasonally adjusted total nonfarm, as published |
| 6 | `preliminary` | `boolean` | `Boolean` | no | `footnote_codes` | `P` |
| 7-9 | lineage | | | no | | |

### Null policy

Only the measures are nullable, and in the monthly and annual tables not `employment`; nothing is filled. A null
means "BLS publishes no such series for this area and industry, or not in this month". Non-null counts per column:

| Column | `state_monthly` | `state_annual` | `metro_monthly` | `metro_annual` | `metro_division_monthly` | `metro_division_annual` |
|---|---:|---:|---:|---:|---:|---:|
| rows = `employment` | 1,829,094 | 149,303 | 4,353,969 | 355,348 | 913,059 | 74,520 |
| `employment_seasonally_adjusted` | 766,236 | | 173,193 | | 16,758 | |
| `production_employment` | 28,817 | 2,331 | 11,496 | 928 | 855 | 69 |
| `avg_weekly_hours`, `avg_hourly_earnings`, `avg_weekly_earnings` | 126,720 | 10,159 | 90,111 | 7,216 | 8,190 | 654 |
| `production_avg_weekly_hours`, `production_avg_hourly_earnings` | 68,894 | 5,571 | 17,446 | 1,406 | 6,168 | 497 |
| `production_avg_weekly_earnings` | 68,870 | 5,569 | 17,434 | 1,405 | 6,288 | 507 |

Why the rest are null: adjusted employment exists for 34 statewide industries and for metro total nonfarm only, from
1990 (claim 026); no hours or earnings for government; metro all-employee hours and earnings only for total private,
production-employee ones for 17 industries (claim 032); AE hours from 2007, PE from 2001 (claim 033); PE
employment for 137 series only, and the PE triple is incomplete in 429 rows of 2001-2004 (claim 031), so each
column is null on its own.

## 5. Double counting

Within each table the areas do not overlap (except NYC, behind `area_type`) and adjusted employment is a column,
so the one nesting left is the industry hierarchy, behind `industry_level`. Sums of `employment` for 2026-09
(thousands of jobs as stored x 1000):

| Table | Unfiltered | `industry_level = 'total'` | `industry_level = 'supersector'` | Against |
|---|---:|---:|---:|---|
| `state_monthly` | 1,056,555,400 (4,162 rows, 6.6x) | 160,096,000 (53) | 160,096,000 (530) | Exact: all 53 units publish all ten supersectors and they sum to their total |
| `state_monthly`, adjusted column | 881,118,600 | 160,024,100 | 160,019,400 | 52 of 53 units publish all ten adjusted supersectors |
| `metro_monthly` | 791,528,000 (9,977) | 141,046,000 (393) | 138,995,900 (3,479) | In the 319 MSAs that publish all ten the sum is exact; the others fall short, never over |
| `metro_division_monthly` | 339,359,500 (2,091) | 53,624,700 (38) | 53,426,200 (376) | `area_type = 'metro_division'` gives 48,822,800, the 37 parts of 13 MSAs (which they sum to exactly, claim 018); NYC's 4,801,900 lies inside 35614 |
| `state_annual`, 2025 | 1,050,068,600 (4,162) | 159,211,400 (53) | | |

Rules for the knowledge base, all measured: only `total`, or `supersector` within one area, adds up (never sum
`aggregate`, `supersector_part`, `government_*` or NAICS levels with each other; detail is non-exhaustive, claim
024); `government_ownership` sums to `90` exactly on monthly rows (claim 023); annual rows add within 0.1 thousand
per identity, not exactly (claim 023). The 50 states + DC (`state_code not in ('72','78')`) are not national CES
total nonfarm: 159,109.4 against 159,254 thousand, U, 2026-09 (claim 037); `lake.data.bls.ces` is the national
figure. Metro rows never add to states (claim 017). `diffusion_index` has no additive measure: filter `universe` and
`span_months` before reading it.

## 6. Build

- **Module** `packages/dd_clean/src/dd_clean/bls/_sae.py`, lazy polars through `dd_clean._polars`, like
  `_oews.py`. `SaeTable` is a `Literal` of the seven `sae.<table>` names; one `SAE_TABLES` mapping gives each its
  `lake.data.bls.sae` name and `pl.Schema`, which the migration must match column for column.
- **Read** (`_polars.read`): `sae.data_1_alldata`'s `series_id, year, period, value, footnote_codes` and the three
  lineage columns, with the route of section 2 as the pushed-down `where` (for example
  `substr(series_id, 6, 5) = '00000' and substr(series_id, 4, 2) not in ('00', '99') and right(series_id, 2) <> '26'
  and value is not null and period <> 'M13'`), plus the four small label tables. `sae.series` is not read.
- **Pivot**: decode seasonal, area, industry and data type from `series_id`; `group_by` the key and `agg` one
  `when(seasonal, type).then(value).max()` per measure, `preliminary` and the lineage `max`, as `build_ces`; then
  the unit conversion, the level map and the label joins; sort by the key.
- **Grain**: whole table, one `_polars.replace` (`where = "true"`) per table, so each table holds one vintage.
- **Memory, measured**: the largest read is the metro rows, 4,861,317 monthly values (5,243,458 with `M13`) x 8
  columns: 265 MB read in 0.5 s. Read plus the metro monthly pivot (4,353,969 rows x 17 columns, 461 MB) peaked at
  2.6 GB RSS in 1.6 s. Every other table is smaller. This fits the 4 GB per-process budget; if labels push it over,
  the metro read can be split by year without changing the result.
- **Migration**: `incubator/V13__data_bls_sae_by_question.sql`: `create schema lake.data.bls.sae` and the seven
  tables of section 4, NOT NULL on every column but the nullable measures, a comment per table naming its key and
  what nests, the data type code beside each measure, as `V10` and `V8` do.

**Checks** (each a query of offending rows, before the write):

| Check | Invariant | Catches |
|---|---|---|
| `unique_key` | One row per key | A label table with a duplicate code fanning rows out |
| `labels_found` | Only the nullable measures are null | An unknown `xx000000` code (no `industry_level`), an unknown state, area, industry or data type span, a period that is not a month, an employment value missing where another measure is published |
| `effective_matches_period` | `dd_effective_date` is the first of the month after `date` (January 1 of `year + 1` for annual rows) | A rule changed in `dd_scrape` only |
| `values_reconcile` | Per year, the table's non-null measure values equal the raw non-null values of its route, type `26` aside | Two observations on one key and measure; a new data type the pivot drops |
| `routed` (assumption) | Every series of `sae.series` falls in exactly one route of section 2 | A new area-code kind or pseudo-state |
| `counts_whole` (assumption) | Every type `01`/`06` value x 1000 is within 1e-3 of an integer | A fraction the bigint would lose |
| `one_vintage` (assumption) | One `dd_as_at_date` over the rows read | A partial re-fetch mixing releases |
| `annual_unadjusted` (assumption) | No S series has an `M13` | An adjusted annual average the annual tables would mislabel |
| `footnote_whole_row` (assumption) | No row mixes `P` and non-`P` observations | `preliminary` becoming ambiguous |

Accounting identities (supersectors, divisions, diffusion rebuild) are reference figures, not asserts: California
and Puerto Rico break some on monthly rows and every annual identity is off by rounding (claim 023). A test pins
each measure to its type code on hand-made seed rows, including an S-only month, a `P` row, a Tacoma null and a
type-26 row.

## 7. Row counts and reference figures

Measured on raw (the queries count distinct cells of each route, non-null values only):

| Table | Rows | Latest period | Of which |
|---|---:|---:|---|
| `state_monthly` | 1,829,094 | 4,162 (2026-09) | 53 units, 1939-2026 |
| `state_annual` | 149,303 | 4,162 (2025) | |
| `metro_monthly` | 4,353,969 | 9,977 | 393 MSAs, 1949-2026 |
| `metro_annual` | 355,348 | 9,977 | |
| `metro_division_monthly` | 913,059 | 2,091 | 867,258 division rows (1,986 latest) + 45,801 NYC (105 industries) |
| `metro_division_annual` | 74,520 | 2,091 | 70,782 + 3,738 |
| `diffusion_index` | 3,432 | 8 | 2 universes x 4 spans x 429 months, 1991-01 to 2026-09 |

The three monthly tables hold 7,096,122 rows: the 7,096,182 monthly (state, area, industry) cells of raw less Tacoma's 60 null months. Their
non-null measure values (9,705,163) plus the 3,432 diffusion values are the 9,708,595 of section 1. Two assumption
queries behind section 1: rows with no U employment value but another measure, 0 in every route; S observations
with no non-null U twin, 0:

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
```

Reference figures the build must reproduce (thousands in the source become whole jobs in the tables):

| # | BLS figure (source) | Query on the target table | Measured on raw |
|---:|---|---|---|
| 1 | New Jersey, SA, +14,900 over the month ([state release](https://www.bls.gov/news.release/laus.nr0.htm)) | `select date, employment_seasonally_adjusted from sae.state_monthly where state_code = '34' and industry_code = '00000000' and date in ('2026-08-01', '2026-09-01')` | 4,362,500 -> 4,377,400 (+14,900) |
| 2 | South Carolina +12,500 (same) | as 1, `'45'` | 2,428,800 -> 2,441,300 |
| 3 | Wisconsin -13,700, the only decrease (same) | as 1, `'55'` | 3,057,000 -> 3,043,300 |
| 4 | Texas +154,300 over the year, SA (same) | as 1, `'48'`, dates `2025-09-01`, `2026-09-01` | 14,307,000 -> 14,461,300 |
| 5 | California +129,300 (same) | as 4, `'06'` | 18,022,300 -> 18,151,600 |
| 6 | North Carolina +67,000 (same) | as 4, `'37'` | 5,061,000 -> 5,128,000 |
| 7 | District of Columbia -25,800, the only loss (same) | as 4, `'11'` | 745,700 -> 719,900 |
| 8 | Dallas-Fort Worth-Arlington +43,900 over the year, not adjusted ([metro release](https://www.bls.gov/news.release/metro.nr0.htm)) | `select date, employment from sae.metro_monthly where metro_code = '19100' and industry_code = '00000000' and date in ('2025-09-01', '2026-09-01')` | 4,308,200 -> 4,352,100 (+1.0%) |
| 9 | Charlotte +25,400 (same) | as 8, `'16740'` | 1,381,600 -> 1,407,000 |
| 10 | Salt Lake City-Murray +22,400 (same) | as 8, `'41620'` | 841,000 -> 863,400 |
| 11 | Washington-Arlington-Alexandria -61,000, -1.8% (same) | as 8, `'47900'` | 3,353,000 -> 3,292,000 (-1.8%) |
| 12 | Bloomington IN -3,800, -4.7%; Flagstaff -2,800, -3.9% (same) | as 8, `'14020'`, `'22380'` | 80,600 -> 76,800 (-4.7%); 72,500 -> 69,700 (-3.9%) |
| 13 | California total private average hourly earnings 42.58 (P), 2026-09; 41.78, 2025-09 ([API, SMU06000000500000003](https://api.bls.gov/publicAPI/v2/timeseries/data/SMU06000000500000003)) | `select date, avg_hourly_earnings, preliminary from sae.state_monthly where state_code = '06' and industry_code = '05000000' and date in ('2025-09-01', '2026-09-01')` | 41.78; 42.58, preliminary |
| 14 | The same, 2025 annual average 41.32 | `select avg_hourly_earnings from sae.state_annual where state_code = '06' and industry_code = '05000000' and year = 2025` | 41.32 |
| 15 | Diffusion, 2026-09: states 49.0 (1 month), 79.4 (12); MSAs 41.9, 62.1 (series SMS00000000000000021/24, SMS99999990000000021/24) | `select universe, span_months, diffusion_index from sae.diffusion_index where date = '2026-09-01'` | 49.0, 58.8, 74.5, 79.4; 41.9, 52.1, 64.1, 62.1 |
| 16 | National CES total nonfarm SA 159,128 (P) ([API, CES0000000001](https://api.bls.gov/publicAPI/v2/timeseries/data/CES0000000001)); not the sum of states | `select sum(employment_seasonally_adjusted) from sae.state_monthly where industry_code = '00000000' and date = '2026-09-01' and state_code not in ('72', '78')` | 159,034,300 (93,700 short; with PR and VI 160,024,100) |

Internal figures a correct build also shows: the NY MSA (`metro_code` 35620) 10,019,900 = its four divisions
6,390,300 + 1,388,500 + 1,051,000 + 1,190,100 and NYC 4,801,900 (`area_type = 'nonstandard'`), 2026-09 U (claims
014, 018); section 5's totals; 0 rows with `employment` null.

## 8. Existing tables

None: `lake.data.bls.sae` does not exist and nothing reads it. What exists around the dataset and what the build
step must add or fix:

- The knowledge base has five files and no `clean_tables.md` or clean data dictionary; this file and a
  `sae_clean_data_dictionary.md` become them.
- `README.md` and `series_id_and_classifications.md` say `M13` is published only for complete years; 40 are partial
  (claim 028).
- `dd-clean bls build` (`packages/dd_clean/src/dd_clean/bls/__init__.py`) needs the seven table names.
- `docs/dev/clean-table-patterns.md` gains two rows when this is built: the adjusted column beside its unadjusted
  twin where one measure is adjusted and every adjusted value has a twin (the measurements of section 1), and the
  derived table kept because its universe is undocumented.

## 9. Open questions for the owner

1. **New York City**: kept in `metro_division_*` behind `area_type = 'nonstandard'` (its 4,801,900 jobs then count
   twice in an unfiltered division sum), or given its own pair of tables so no geography table nests? It has 105
   industries (45,801 monthly rows).
2. **A division's MSA**: add `metro_code` to the division tables from a hand-kept 37-row OMB Bulletin 23-01 map? It
   would be exact (U divisions sum to the parent on every month, claim 018) and could be checked by that identity,
   but it is the one fact not in BLS's files.
3. **Diffusion indexes**: kept as `diffusion_index` (this design), or left in raw as derivable like type `26`?
