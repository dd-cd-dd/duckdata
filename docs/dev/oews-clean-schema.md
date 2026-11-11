# OEWS clean schema (`packages/dd_clean`, lake schema `lake.data.bls.oews`)

The design of the two analysis-ready OEWS tables. `packages/dd_clean` implements it. The tables were first built from
the `time.series` files, which hold the current release only (May 2025); since 2026-11-10 they are built from the
yearly all-data workbooks, May 2011 on, with the same columns and keys. Counts were read from a lake holding all 15
workbooks as BLS served them on 2026-11-10. Tables are written `oews.<table>` for short: `oews.national` and `oews.geo`
(the names `dd-clean bls build` takes) are `lake.data.bls.oews.national` and `.geo`, and a raw table such as
`oews.oesm25all` or `oews.industry` is `lake.raw.bls.oews.<table>`.

The user's brief: "oews.national should contain data in a wide format for all industries. oews.geo should be the same,
except with some extra columns marking the level of geographic fidelity."

| Table | Grain | Key (unique, non-null) | Rows, May 2011 to May 2025 | Rows, May 2025 |
|---|---|---|---:|---:|
| `lake.data.bls.oews.national` | year x industry x occupation, the nation, every industry | `(year, industry_code, occupation_code)` | 2,535,086 | 173,866 |
| `lake.data.bls.oews.geo` | year x area x occupation, cross-industry (`000000`) only | `(year, geo_area, occupation_code)` | 3,649,005 | 237,514 |

Rows per year (the workbook's rows of each table's scope, repeats merged, section 6):

| Year | national | geo | Year | national | geo | Year | national | geo |
|---|---:|---:|---|---:|---:|---|---:|---:|
| 2011 | 89,979 | 249,410 | 2016 | 184,559 | 257,714 | 2021 | 170,295 | 234,060 |
| 2012 | 178,332 | 255,562 | 2017 | 171,289 | 254,247 | 2022 | 172,353 | 235,406 |
| 2013 | 179,130 | 256,739 | 2018 | 172,893 | 229,317 | 2023 | 173,977 | 237,222 |
| 2014 | 179,838 | 256,561 | 2019 | 166,067 | 226,492 | 2024 | 174,279 | 238,009 |
| 2015 | 183,344 | 257,992 | 2020 | 164,885 | 222,760 | 2025 | 173,866 | 237,514 |

## 1. Decisions

| Question | Decision | Why |
|---|---|---|
| Source | **The all-data workbooks (`lake.raw.bls.oews.oesm<YY>all`) for every year, May 2025 included.** The `time.series` tables are not read by any build | `time.series` holds one release. One source for every year means one set of rules and one vintage of names per year; two sources would give May 2025 different names and fewer rows than May 2024. `dd-clean bls describe` still verifies the `time.series` tables |
| Codes | **Translated to the `time.series` codes** (`industry_code` `31--34`, `611002`; `geo_area` `0010180`; `occupation_code` without the hyphen) | They are BLS's own series codes, they fold ownership into one key column, and the tables keep the keys they had. Checked on May 2025: the workbook build has exactly the 444 industry codes of `oe.industry`, and all 134,477 + 236,799 rows of the `time.series` build with the same level and sector on every one (section 9) |
| Schema | **Unchanged by the move to the workbooks: no migration.** `V7__data_bls_oews.sql` still declares both tables | No column was added or retyped. `geo_type` gained a value (`metro_division`), which is data, not DDL. (The lineage and schema hierarchy refactor later replaced the two stamps with three, moved the tables to `lake.data.bls.oews` and rewrote the migrations from scratch, which is why the file is V7: [plan](lineage-and-schema-refactor-plan.md)) |
| Table ownership | **V7 declares both tables**, NOT NULL on every non-measure column | CTAS drops NOT NULL. Declared NOT NULL is enforced by DuckLake for free, and `describe` then shows the true nullability. One parity test guards against drift |
| Grain of a build | **One year per transaction: delete the year, insert it** | A year is one workbook. A failed year keeps its previous rows and the others still land; the stage stays at one workbook (at most 260k rows); a re-posted year can be rebuilt alone |
| Checks | **Four named checks on the stage, before the write; no post-write scan** | `oews_checks` asserts `unique_key`, `labels_found`, `effective_matches_period` and `rows_reconcile`, one query of offending rows each (section 8). NOT NULL stays as the backstop under `labels_found` |
| Reading | **One `scan(con, table, schema)`** in `dd_clean/_lake.py` | Raw tables, built tables and the stage all open the same way, schema verified. A workbook's expected schema is `dd_scrape.bls.oews.file_schema(name)` plus the lineage columns, so a year opens with the columns its own year has |
| Measure names | **Self-describing** (`hourly_median_wage`, not `hourly_median`) | Spelled out once, read forever. The RSE columns carry a `_pct` suffix |
| Sector parent | **`sector_code` + `sector_name`** | The first two characters of the workbook's `naics` name the sector; its name is the title of the sector's own row in the same workbook |
| Whole-number guard on employment | **None** | 0 of the published values are non-whole in any of the 15 workbooks. Listed in section 11 |

## 2. `oews.national` (29 columns, in this order)

DuckDB types are in brackets (shown once per dtype). Only the measures are nullable; every other column is NOT NULL in V7.
"Workbook" is the raw table of the row's year; its columns are in the
[sourcing file](../sourcing/bls/OEWS_occupational_employment_and_wage_statistics.md).

| Column | nw dtype [duckdb] | Nullable | Meaning | Source |
|---|---|---|---|---|
| `year` | `Int16` [smallint] | no | OEWS reference year. The estimates are for May of this year | The workbook's table name (`oews.oesm25all` is 2025) |
| `industry_code` | `String` [varchar] | no | BLS OEWS industry code as `time.series` writes it: `000000` cross-industry, `000001` private, `999001` all government, `31--34`, `113300`, `221111`, `611002` (section 5) | `naics`, `own_code` |
| `industry_name` | `String` | no | The workbook's title, as that year wrote it. An ownership split ends `, State Government Owned`, `, Local Government Owned` or `, Privately Owned` in every year | `naics_title` |
| `industry_level` | `Int8` [tinyint] | no | 0 cross-industry (`000000`); 1 ownership (`000001` private, `999001` all government), which sums to the total; 2 the 20 sectors (`11--12` ... `81--82`, `99-100`) plus `999101`/`201`/`301` (Federal/State/Local by ownership, which overlap `99-100` and sectors 48-49, 61 and 62): drop those three and level 2 sums to the total; 3 the 3-digit NAICS plus `999000`; 4 the 4-digit NAICS, the OEWS combinations of them (`3250A1`, from 2017), `999100`/`200`/`300` and the ownership splits of 611 and 622 (`611002`/`003`/`005`, `622002`/`003`/`005`; a last digit of 2 is state, 3 local, 5 private); 5 the published 5/6-digit NAICS plus the ownership splits of the 4-digit industries of 611 and 622 (`611102` ...). Levels 4 and 5 are partial, and their ownership splits overlap their NAICS siblings, so drop codes starting 611 or 622 whose last digit is 2, 3 or 5 before summing them | The shape of `naics`, `own_code` (section 5) |
| `sector_code` | `String` | no | Parent sector, a function of `industry_code` (21 values in every year: `00--01`, `31--34`, `99-100` ...) | First two characters of `naics` |
| `sector_name` | `String` | no | | `naics_title` of the sector's own row (of `000000` for `00--01`) |
| `occupation_code` | `String` | no | 6-char SOC without the hyphen. `000000` is All Occupations. The SOC vintage is the year's (section 9) | `occ_code` |
| `occupation_name` | `String` | no | | `occ_title` |
| `occupation_level` | `Int8` | no | 0 All Occupations (`000000`) and the 22 major groups, so exclude `000000` before summing level 0; 1 minor groups; 2 broad groups; 3 detailed occupations, including the broad groups BLS publishes as if detailed (`131020`), which the workbook lists under both and the table holds once, as 3. Levels 1 and 2 exist from 2012: in 2011 every row is 0 or 3 | `o_group` |
| `employment` | `Int64` [bigint] | yes | Jobs. Excludes self-employed; totals include occupations not shown | `tot_emp` |
| `employment_rse_pct` | `Float64` [double] | yes | Relative standard error of employment, percent | `emp_prse` |
| `hourly_mean_wage` | `Float64` | yes | USD/hour | `h_mean` |
| `hourly_p10_wage` | `Float64` | yes | | `h_pct10` |
| `hourly_p25_wage` | `Float64` | yes | | `h_pct25` |
| `hourly_median_wage` | `Float64` | yes | | `h_median` |
| `hourly_p75_wage` | `Float64` | yes | | `h_pct75` |
| `hourly_p90_wage` | `Float64` | yes | | `h_pct90` |
| `annual_mean_wage` | `Float64` | yes | USD/year, a multiple of $10 in every year. BLS's unrounded hourly x 2,080, rounded, where an hourly wage exists, else reported directly | `a_mean` |
| `annual_p10_wage` | `Float64` | yes | | `a_pct10` |
| `annual_p25_wage` | `Float64` | yes | | `a_pct25` |
| `annual_median_wage` | `Float64` | yes | | `a_median` |
| `annual_p75_wage` | `Float64` | yes | | `a_pct75` |
| `annual_p90_wage` | `Float64` | yes | | `a_pct90` |
| `mean_wage_rse_pct` | `Float64` | yes | Relative standard error of the mean wage, percent | `mean_prse` |
| `hourly_wages_top_coded` | `Boolean` [boolean] | no | True if any hourly cell of the row is `#`; the `#` cells are null. The threshold `#` stands for belongs to the year's release | `#` in `h_mean`, `h_pct10` ... `h_pct90` |
| `annual_wages_top_coded` | `Boolean` | no | Same for annual measures | `#` in `a_mean`, `a_pct10` ... `a_pct90` |
| `dd_effective_date` | `Date` [date] | no | When BLS meant the year to be available: April 1 of `year + 1`, the first day of the month its first release is scheduled in (May 2024 -> `2025-04-01`). Nominal: a late release or a re-post never moves it | The workbook's table |
| `dd_as_at_date` | `Datetime("us","UTC")` [timestamptz] | no | BLS Last-Modified of the workbook's zip: an upper bound on when the row last changed, since BLS re-posts every zip at each release (`2026-05-15 13:22:15+00` for 2024) | The workbook's table |
| `dd_sourced_at` | `Datetime("us","UTC")` | no | Start of the `dd-scrape` run that downloaded the workbook | The workbook's table |

`jobs_1000` and `loc_quotient` are left out because BLS never fills them on national rows. `pct_total` (the occupation's
share of the industry's employment) and `pct_rpt` (share of establishments reporting the occupation, 2021 on) have no
column: they stay in `raw.bls.oews`.

## 3. `oews.geo` (29 columns, in this order)

| Column | nw dtype [duckdb] | Nullable | Meaning | Source |
|---|---|---|---|---|
| `year` | `Int16` [smallint] | no | As in oews.national | The workbook's table name |
| `geo_type` | `String` [varchar] | no | `national` / `state` / `metro` / `metro_division` / `nonmetro` (section 5) | `area_type` |
| `geo_area` | `String` | no | The 7-char area code as `time.series` writes it, unique across the areas of a year. geo_type is not a function of it alone: a metro and a division both start `00` | `area`, `area_type` |
| `geo_name` | `String` | no | `U.S.`, `California`, `Abilene, TX`, `North Northeastern Ohio nonmetropolitan area (noncontiguous)` | `area_title` |
| `occupation_code` | `String` | no | As in oews.national | `occ_code` |
| `occupation_name` | `String` | no | | `occ_title` |
| `occupation_level` | `Int8` [tinyint] | no | As in oews.national | `o_group` |
| `employment` | `Int64` [bigint] | yes | As in oews.national | `tot_emp` |
| `employment_rse_pct` | `Float64` [double] | yes | | `emp_prse` |
| `employment_per_1000_jobs` | `Float64` | yes | This occupation's jobs per 1,000 jobs in the area. Always null on national rows | `jobs_1000` |
| `location_quotient` | `Float64` | yes | Area share of the occupation / national share (1.0 = national average). Always null on national rows | `loc_quotient` |
| `hourly_mean_wage` ... `hourly_p90_wage` | `Float64` | yes | Same six columns, same order, as in oews.national | `h_mean`, `h_pct10` ... |
| `annual_mean_wage` ... `annual_p90_wage` | `Float64` | yes | Same six columns, same order | `a_mean`, `a_pct10` ... |
| `mean_wage_rse_pct` | `Float64` | yes | | `mean_prse` |
| `hourly_wages_top_coded` | `Boolean` | no | As in oews.national | `#` |
| `annual_wages_top_coded` | `Boolean` | no | | `#` |
| `dd_effective_date` | `Date` [date] | no | As in oews.national | The workbook's table |
| `dd_as_at_date` | `Datetime("us","UTC")` [timestamptz] | no | | The workbook's table |
| `dd_sourced_at` | `Datetime("us","UTC")` | no | | The workbook's table |

oews.geo has no industry columns. They would hold `000000` / cross-industry / 0 on every row, so "the same" is read as the
same measures plus the geo columns. The user can overrule this. The national rows equal the oews.national rows
with `industry_code = '000000'` on every shared column. The two tables join on `(year, occupation_code)`.

Areas by year (rows in May 2025: national 1,394, state 37,408, metro 150,023, nonmetro 48,689):

| Years | state | metro | metro_division | nonmetro |
|---|---:|---:|---:|---:|
| 2011-2014 | 54 | 380 | 34 | 172 |
| 2015-2016 | 54 | 394 | 38 | 167 |
| 2017 | 54 | 395 | 38 | 167 |
| 2018 | 54 | 395 | none | 134 |
| 2019-2020 | 54 | 396 | none | 134 |
| 2021-2023 | 54 | 396 | none | 136 |
| 2024-2025 | 54 | 393 | none | 137 |

The 54 states are the 50, DC, Guam `66`, Puerto Rico `72` and the Virgin Islands `78`. From 2021 the nonmetro areas
include `6600001` (Guam) and `7800001` (Virgin Islands), which `time.series` does not carry.

## 4. Workbook column -> column (`OEWS_MEASURES: Final[Mapping[str, str]]` in `_oews.py`, column -> workbook column; with `_HOURLY_WAGES` and `_ANNUAL_WAGES`, which it includes, the only place they are spelled out)

| Workbook column | `time.series` datatype | Column | national | geo |
|---|---|---|:-:|:-:|
| `tot_emp` | 01 | `employment` (cast to Int64 after the merge) | x | x |
| `emp_prse` | 02 | `employment_rse_pct` | x | x |
| `h_mean` | 03 | `hourly_mean_wage` | x | x |
| `a_mean` | 04 | `annual_mean_wage` | x | x |
| `mean_prse` | 05 | `mean_wage_rse_pct` | x | x |
| `h_pct10` | 06 | `hourly_p10_wage` | x | x |
| `h_pct25` | 07 | `hourly_p25_wage` | x | x |
| `h_median` | 08 | `hourly_median_wage` | x | x |
| `h_pct75` | 09 | `hourly_p75_wage` | x | x |
| `h_pct90` | 10 | `hourly_p90_wage` | x | x |
| `a_pct10` | 11 | `annual_p10_wage` | x | x |
| `a_pct25` | 12 | `annual_p25_wage` | x | x |
| `a_median` | 13 | `annual_median_wage` | x | x |
| `a_pct75` | 14 | `annual_p75_wage` | x | x |
| `a_pct90` | 15 | `annual_p90_wage` | x | x |
| `jobs_1000` | 16 | `employment_per_1000_jobs` | | x |
| `loc_quotient` | 17 | `location_quotient` | | x |

All 17 are in every workbook from 2011 (a test pins that). A measure cell is a number or one of three markers
(`_UNPUBLISHED`): `*` wage not available, `**` employment not available, `#` top-coded. All three become null and `#`
also sets the unit's flag. No other text occurs in any of the 15 workbooks; if one ever does, the cast to `Float64`
fails the year's build (`duckdb.ConversionException`) instead of the cell being nulled.

`OEWS_MEASURES` and the `OEWS_TABLES` schemas are kept in step without comparing the two: a schema measure missing from
`OEWS_MEASURES` fails the build's final `select` with `ColumnNotFoundError`, an `OEWS_MEASURES` entry the schema lacks is
decoded but dropped by that `select` (as the two area-relative ones are for oews.national), and `scan` verifies the
staged dtypes against the schema.

## 5. Translating the workbook's codes

Every rule leaves a code it does not know null (no `otherwise`), and `labels_found` then refuses the year instead of
the build guessing.

**Areas** (`_GEO_TYPES`):

| `area_type` | geo_type | `area` | geo_area |
|---|---|---|---|
| `1` | `national` | `99` | `0000000` |
| `2` state, `3` territory | `state` | 2-digit FIPS | FIPS + `00000`: `0600000` |
| `4` | `metro` | 5-digit MSA (or, in New England before 2024, NECTA) code | `00` + code: `0010180` |
| `5` (through 2017) | `metro_division` | 5-digit division code | `00` + code: `0035644` |
| `6` | `nonmetro` | state FIPS + a 5-digit nonmetro number | as written: `0100001`, `3900002` |

- There is no `county` geo_type, because OEWS publishes no county level.
- A division is a part of a metro that is also published whole, so `metro` and `metro_division` rows overlap: filter
  on `geo_type` before summing.
- Census joins: CBSA = `substr(geo_area, 3)` for metros; state FIPS = `substr(geo_area, 1, 2)` for states and nonmetros only
  (it is `00` for every metro). A metro's state is deliberately not carried: the workbook's `prim_state` (2020 on) is a
  primary state only, so a filter or rollup on it drops multi-state CBSAs from every other state. A metro's states are
  the postal codes after the last `, ` in `geo_name`, split on `-` (`New York-Newark-Jersey City, NY-NJ`).

**Industries.** The workbook identifies an industry by `naics` and `own_code`; `time.series` by one code.

| Workbook row | industry_code | industry_level |
|---|---|---|
| `naics` shorter than 6 characters: a sector (`11`, `31-33`, `99`) | The sector as a half-open range of 2-digit NAICS (`_SECTORS`): `11--12`, `31--34`, `99-100` | 2 |
| `naics` starts `611` or `622`, is 6 characters, and `own_code` is `2`, `3` or `5`: an ownership split | `naics` with `own_code` as its last character: `611000` + `2` -> `611002` | 1 + its industry's |
| Any other | `naics` | `000000` 0; `000001`, `999001` 1; `999101`, `999201`, `999301` 2; ending `000` 3; ending `00` or holding a letter (`3250A1`) 4; else 5 |

- `sector_code` is `_SECTORS` of the first two characters of `naics` for every row: `00` (cross-industry, both
  `000000` and `000001`) is `00--01`, `32` is `31--34`, `99` is `99-100`.
- The split rule is by shape, not by `i_group`, because `i_group` exists only from 2017 and names the splits
  (`3-digit, ownership`) only from 2019. In every year the 12 industries of 611 and 622 (and sector 61) carry
  `own_code` `235` on their all-owner rows and `2`, `3`, `5` on their splits, 2012 included (where every other
  cross-ownership row is coded `5`). `own_code` is otherwise not used: its nulls (1,154 rows of `999000` in 2016) and
  its drift (`5` for `1235` in 2012, `35` in 2014) do not reach the tables.
- The level rule reproduces `oe.industry.display_level` for all 444 codes of May 2025, and `i_group` for every row of
  2017 to 2025 once the twins below are merged.
- A split's `industry_name` is its title with any owner the title already names removed (`, State government owned`
  and, once, ` - Privately owned`, through 2015) and the `_OWNERSHIP_SPLITS` ending added. Without it a split has its
  industry's exact title from 2016 on. Every other name is the workbook's, including its older wordings
  (`Sector 99 - Federal, State, and Local Government (OES Designation)` in 2011).
- Two industries have no title on any row of their workbook: `491100` in 2011 and `722511` in 2012. `_MISSING_TITLES`
  gives them the title the next year's workbook uses. A third would fail `labels_found`.

**Occupations.** `occupation_code` is `occ_code` without the hyphen. `occupation_level` is `_OCCUPATION_LEVELS` of
`o_group` (`total` and `major` 0, `minor` 1, `broad` 2, `detail` / `detailed` 3). In 2011 only the total and major rows
have an `o_group`; the 796 other codes are all detailed occupations, so a blank is 3 in that year only.

## 6. Repeated rows

From May 2017 a workbook repeats a row under each group it belongs to, the copies differing only in `o_group` or
`i_group`: an occupation that is a `broad` group and its only `detailed` occupation, and an industry that is both
`3-digit` and `4-digit` (`327000`). They share a key, so the build merges them with `group_by(key)`: `max` of every
column, `any` of the flags. The detailed level wins (3 over 2), and an industry's level does not depend on `i_group`.

| Year | Keys with more than one row | | Year | Keys | | Year | Keys |
|---|---:|---|---|---:|---|---|---:|
| 2017 | 3,086 | | 2020 | 4,322 | | 2023 | 3,490 |
| 2018 | 3,040 | | 2021 | 3,370 | | 2024 | 3,511 |
| 2019 | 4,348 | | 2022 | 3,465 | | 2025 | 3,509 |

`max` is safe only because the copies agree, which `rows_reconcile` asserts (section 8): two different names or numbers
under one key fail the year. A number against an empty or marked cell is not a difference, and the number is kept:
that happens once in 15 years (May 2017, state government `999201`, occupation `152090`: `tot_emp` is `290` on the
`broad` row and `**` on the `detailed` one).

## 7. Metadata flow and null policy

| Metadata | Where it goes |
|---|---|
| Names (industry, sector, occupation, area) | Each row's own workbook titles, so a year keeps the names of its release. Only `sector_name` is joined (from the sector's row of the same workbook) |
| Hierarchy | `industry_level`, `occupation_level` (section 5). Parent = `sector_code`/`sector_name` (national only) |
| `*`, `**` | Null. They only say why a value is missing, and the null pattern shows that |
| `#` (top-coded) | Null, with `hourly_wages_top_coded` / `annual_wages_top_coded`. Two flags are needed, not one: an annual-only occupation can be top-coded in annual cells only |
| `annual`, `hourly` (only that unit is published) | Dropped: the other unit's six columns are null |
| `i_group`, `own_code`, `prim_state`, `pct_total`, `pct_rpt` | Not carried (sections 2 and 5) |
| Lineage | `dd_effective_date`, `dd_as_at_date`, `dd_sourced_at` of the year's workbook table, so every lake layer ends with the same three (`duckdata.LINEAGE`; the schemas end with `dd_scrape.bls.LINEAGE_SCHEMA`). Each is the `max` over the workbook rows merged into one, which is the workbook's one value: all three are constant per `year`. They come from the fact rows only, and `dd_sourced_at` is never the build's own clock. No `dd_built_at`: DuckLake snapshots record the write |

- **Nullable: the measure columns only** (15 national, 17 geo). A null always means "BLS published no number for this cell". Nothing is filled
  or imputed: there is no 0 for a suppressed value, no cap for a top-coded value, no 1.0 location quotient for the nation, and no annual = hourly x 2,080.
- **Everything else is NOT NULL**, and DuckLake enforces it through the V7 DDL: keys, names, levels, geo columns, flags and lineage.
- How to read a null, without any status columns (rows of May 2025; the national cross-industry rows are in both tables):

| Pattern in a row | Cause | national | geo |
|---|---|---:|---:|
| `employment`, `employment_rse_pct` (and the two area-relative measures) null | `**`, employment not released | 10,702 | 5,017 |
| all 13 wage columns null incl. `mean_wage_rse_pct`, flags false | `*`, wages not released | 1,941 | 2,466 |
| all 6 `hourly_*` null, annual present, hourly flag false | `*`, annual-only occupation | 3,187 | 12,912 |
| all 6 `annual_*` null, hourly present, annual flag false | `*`, hourly-only occupation | 310 | 315 |
| all 12 wage columns null, both flags true | `#`, the whole distribution is top-coded | 24 | 338 |
| some but not all `hourly_*` / `annual_*` null with that unit's flag true | `#`, upper percentiles top-coded | 6 | 12 |
| `employment_per_1000_jobs`, `location_quotient` null and `geo_type = 'national'` | not produced nationally | | 1,394 |

In May 2025 no row lacks both its employment and its wages. The workbooks of 2015 to 2018 have 79 to 107 such rows a
year (every measure `*` or `**`); they are kept, all measures null.

## 8. V7 migration and the write

`incubator/V7__data_bls_oews.sql` creates the schema `lake.data.bls.oews` (its parents `lake.data` and `lake.data.bls` are V1's) and declares both tables. It uses lowercase SQL, is sqlfluff-clean, and has
`not null` on every non-measure column. It has no PK, UNIQUE or CHECK, because DuckLake raises NotImplemented on them. The test lake
is hatched from it like any other migration. Its `--` comments date from the `time.series` build (they give datatype
codes and May 2025 counts); the columns are unchanged, so no further migration was needed for the history.

Its columns must equal the `OEWS_TABLES` schemas in names, order and dtypes, and its nullability must be "measures only"; the parity
test in section 10 checks both. Every later schema change ships as V10+.

`oews_years(con)` lists the years `raw.bls.oews` holds a workbook table for (`oews.oesm<YY>all`), and
`write_oews(con, t, year, built)` takes a connection from `duckdata.open_lake("write")` and the frame to write
(normally `build_oews(con, t, year)`):

1. `scan(con, *OEWS_TABLES[t])` checks the lake table itself is exactly its schema (and so that V7 is applied) before any work.
2. Everything from here on is inside one `duckdata.transaction(con)`. `built` is registered and staged with `create temp
   table <stage> as from oews_built`, the stage being `t` with `_` for its dot plus `_stage` (`oews_national_stage`: a
   temp table name cannot hold a dot): the build runs **once**. DuckDB lets one transaction write to only one
   attached database, but its `temp` database does not count. `scan` verifies the stage is exactly
   `OEWS_TABLES[t].schema`; an empty stage is refused with `ValueError`.
3. `oews_checks(con, t, year, stage)` asserts the checks below in order, each a plain `assert` over the first five rows of one
   query: the first with any raises `AssertionError` naming the check, with those rows as JSON lines. (Being
   `assert`s, `python -O` would skip them.) Each table's key lives once, in `_KEYS`: its build groups and sorts by it and
   `unique_key` asserts it.

   | Check | Invariant | Violations (the sample) | Catches |
   |---|---|---|---|
   | `unique_key` | One row per key: year x industry x occupation, year x area x occupation | Keys with more than one row, and their row count | A sector with two titles fanning the `sector_name` join out. DuckLake cannot enforce UNIQUE |
   | `labels_found` | Only the measures are null | The non-measure columns of rows where any is null | An untitled industry, occupation or area; a sector with no row of its own; an `area_type`, `o_group` or NAICS sector the rules of section 5 do not know |
   | `effective_matches_period` | `dd_effective_date` is April 1 of `year + 1` | Key and `dd_effective_date` of rows where the day is not 1, the month not 4 or the year not `year + 1` | A workbook stamped under another year's file name, or the release rule changed in `dd_scrape` and not here |
   | `rows_reconcile` | The year holds exactly the keys of its workbook's rows, and the rows of one key agree on every name and value | `key, problem` where problem is `its rows in raw.bls.oews differ`, `in raw.bls.oews, not built` or `built, not in raw.bls.oews` | A repeated row whose copies differ (section 6), and a frame that is not this year's build (filtered, or another year's) |

   `rows_reconcile` reads the workbook again through the same private `_rows(con, t, year)` the build starts from (the
   decoded rows before the merge), so it does not re-implement the translation. It cannot see a value in the wrong
   column (two `OEWS_MEASURES` entries swapped); a test pins every entry instead (section 10).
4. `delete from lake.data.bls.<t> where year = <year>; insert into lake.data.bls.<t> by name from <stage>`, then drop
   the stage, unregister and commit. The result is one DuckLake snapshot, so readers never see a half-written year.
   Re-runs are idempotent, and a year whose workbook is no longer in `raw.bls.oews` survives.
5. Any error in steps 2 to 4 rolls the transaction back: the previous version stays, and the stage and the registered
   build go with it, so there is no cleanup code. It returns `None`; `dd-clean bls build` reads the counts back from the
   table.

The first build after this change replaces the May 2025 rows the `time.series` build wrote: same keys and numbers on
the rows both have, more rows, and the workbook's names (section 9).

## 9. What changed for May 2025, and what the history changes

Checked by building May 2025 both ways on one lake (2026-11-10):

| | `time.series` build | Workbook build |
|---|---|---|
| oews.national rows | 134,477 | 173,866: the same 134,477 keys, plus 39,389 rows of 290 broad and minor occupation groups that `time.series` leaves out because they hold a single detailed occupation |
| oews.geo rows | 236,799 | 237,514: the same keys, plus 290 such groups for the nation and the nonmetro areas `6600001` and `7800001` |
| `industry_code`, `industry_level`, `sector_code` | | Equal on all 134,477 shared rows; the same 444 industry codes |
| The 15 national measures and both flags | | Equal on every shared row of both tables |
| `employment_per_1000_jobs`, `location_quotient` | | Differ in the last digit on 122 and 127 of 236,799 shared rows (`1.33` against `1.34`): the two BLS files round differently |
| `occupation_level` | 1 for 11 minor groups published under their only broad group's code (`195010`) | 2: the workbook lists the minor group (`195000`) and the broad group separately |
| Names | `oews.industry`, `oews.sector`, `oews.occupation`, `oews.area` | The workbook's: `U.S.` for `National`, `Utilities` for `Sector 22 - Utilities`, and 462 rows whose occupation name `time.series` abbreviates |

What the older years add, all of it kept as published (comparability:
[knowledge base](../knowledge-base/bls/oews/comparability_over_time.md)):

- **Occupations**: hybrid 2000/2010 SOC in 2011 (no minor or broad groups), 2010 SOC 2012 to 2018, hybrid 2010/2018 in
  2019 and 2020, 2018 SOC from 2021. A code is not mapped across vintages. From 2015 to 2018 the total row of an
  industry is titled `Industry Total`, not `All Occupations`.
- **Industries**: 2007 NAICS in 2011, 2012 NAICS 2012 to 2016, 2017 NAICS 2017 to 2021, 2022 NAICS from 2022; 491 to 500
  industry codes before 2017, 450 from 2017, 444 from 2022. The 21 sector codes are the same in every year.
- **Areas**: section 3. Metropolitan divisions end with 2017; area definitions change in 2015 and 2024.
- **Top-coding**: 3,217 to 9,259 oews.national rows and 5,232 to 8,608 oews.geo rows a year carry a flag through
  2024; 30 and 350 in 2025, when BLS began publishing most of those percentiles.

## 10. Pipeline shape, public API and layout

`build_oews(con, t, year)` -> `LakeFrame`, lazy (it only reads the catalog):

1. `_rows(con, t, year)`: `scan` the year's workbook table, filter to the table's scope (`area_type = '1'` for
   national, `naics = '000000'` for geo), and `select` every column of the table but `sector_name`: `year` as a
   literal, the three lineage columns (`*LINEAGE`), the translated codes and levels (section 5), the two flags, and each measure as
   `when(~is_in(_UNPUBLISHED)).then(cell).cast(Float64)`.
2. Merge the repeated rows: `group_by(key)`, `any` of the flags and `max` of everything else (the lineage columns included); `employment` to Int64.
3. National only: left-join `sector_name` from the rows where `industry_level = 0` or `industry_code = sector_code`.
4. `select` in `OEWS_TABLES[t].schema` order, `sort` by the key.

A year of one table builds, is checked and is written in about 1 s; all 15 years of both tables in about 30 s, the
process peaking near 1.2 GB RSS (DuckDB's default memory settings; not tuned).

`dd_clean.bls` exports the following; connections come from `duckdata.open_lake` (`docs/dev/duckdata-lake-tooling.md`), which `dd_clean` does not re-export:

| Name | Signature / type |
|---|---|
| `OewsTable`, `GeoType` | `Literal`s: `"oews.national"` and `"oews.geo"`; the five `geo_type` values |
| `OewsFile`, `OEWS_FILES` | The `time.series` files and their raw tables: what `dd-clean bls describe` verifies. No build reads them |
| `Table` | `NamedTuple(name: str, schema: nw.Schema)`: a lake table's qualified name (from `duckdata.table("data", "bls.oews", ...)` or `dd_scrape.bls.bls_table(...)`) and exact schema, the arguments of `scan` |
| `OEWS_TABLES` | `Mapping[OewsTable, Table]`, in build order: each table's own columns written out, then the 15 wage and top-code columns and the three lineage columns both end with |
| `OEWS_MEASURES` | `Mapping[str, str]`: the 17 measure columns (the only nullable ones) -> their workbook columns |
| `LakeFrame` | `nw.LazyFrame[duckdb.DuckDBPyRelation]` |
| `scan` | `(con, table: str, schema: nw.Schema) -> LakeFrame`, verified against `schema` |
| `collect` | `(lf: LakeFrame) -> pl.DataFrame`, through the Arrow C stream (no pyarrow) |
| `oews_years` | `(con) -> list[int]`: the years with a workbook table in `raw.bls.oews`; `ValueError` if none |
| `build_oews` | `(con, table: OewsTable, year: int) -> LakeFrame` |
| `oews_checks` | `(con, table, year, built) -> None`: four `assert`s, `AssertionError` naming the broken invariant with up to five offending rows |
| `write_oews` | `(con, table: OewsTable, year: int, built: LakeFrame) -> None`, one `duckdata.transaction` |

```
incubator/V7__data_bls_oews.sql   schema + both tables (section 8)
packages/dd_clean/src/dd_clean/
  _lake.py        LakeFrame, scan(con, table, schema) and collect(lf): the only nw.from_native site, and the only module
                  under the pyrefly sub-config
  bls/_oews.py    everything OEWS: the names and schemas above, the translation tables of section 5, private _rows,
                  oews_years, build_oews, oews_checks, write_oews
  bls/__init__.py re-exports
  cli.py          dd-clean bls describe [FILES...] and build [TABLES...] (oews.national, oews.geo): build writes
                  an OEWS table one year at a time and prints each year's rows as it lands, for oews.geo per geo_type
                  ("lake.data.bls.oews.geo 2025 metro  150,023 rows"). A year that fails (ValueError, AssertionError,
                  duckdb.Error) is logged (stderr) and keeps its previous rows; the other years and tables still
                  run, exit 1
```

The tests (`packages/dd_clean/tests`) run on a real lake hatched from the repo's migrations, seeded once per session and copied
per test. The seed has four small workbooks, each with its own year's columns: 2011 (blank `o_group`, an untitled
industry), 2012 (`detail`, `own_code` `5` on cross-industry rows, splits that name their owner, a metropolitan
division), 2017 (a row repeated under two `i_group`s, another under `broad` and `detailed` with one employment cell
unpublished, an OEWS combination) and 2025 (a state, a territory, a metro, the `3900002` nonmetro, a split, and `*`,
`**` and `#` cells; the nation's All Occupations carries all 15 national measures with their real May 2025 values, no
two equal). They pin every `OEWS_MEASURES` entry to its column, the flags, all five geo_types, each check failing with
its offending rows (five ways to lose a label, repeated rows that differ in a value or a name, a frame of another year
or a filtered one, a sector with two titles), an unknown marker failing the cast, the V7 NOT NULL backstop, an empty
build, idempotency, V7 parity, `oews_years`, the pyarrow block, UTC lineage and the CLI (every year, a failed year, no
workbook at all).

## 11. Deliberately not done

- **Per-measure `_status` columns, and the `*_released` / `wage_basis` columns**: the null pattern plus the two flags already tell the cause (section 7).
- **An `ownership` column, or the workbook's codes as they are** (`31-33`, `611000` four times): one key column and BLS's own series codes were kept (section 1). `own_code` is also not clean enough to key on (section 5).
- **Crosswalking occupations, industries or areas across vintages**: each year is published as BLS classified it. `year` is a vintage label, not a panel index.
- **Dropping the broad and minor groups that hold one detailed occupation** (to match `time.series`): they are published rows, at their own `occupation_level`.
- **Reading May 2025 from `time.series`**: section 1. Its one extra is the footnote codes, which the markers replace.
- **`pct_total`, `pct_rpt`, `prim_state` columns**: not in every year (`pct_rpt` from 2021, `prim_state` from 2020), and not asked for. They are in `raw.bls.oews`.
- **1997 to 2010**: not in `raw.bls.oews` (per-level legacy `.xls` files; see the [extraction plan](oews-extraction-plan.md), section 8.1).
- **The MB3 research estimates for 2015 to 2020**: BLS's recomputation of those years under the current method is a separate product, not fetched. The official files are what the tables hold.
- **oews.geo as a superset with every national industry**: it would double-count, and national detail belongs to oews.national.
- **Industry, sector or state columns in oews.geo**: they would be constant, or a lossy primary state.
- **Build-time gates** (a marker whitelist beyond the cast, an `i_group` cross-check of `industry_level`, a per-year row-count floor): each guards something a cheaper check already catches. `write_oews` runs only the schema checks and the four checks of section 8 on the staged year.
- **A whole-number guard before the employment Int64 cast**: 0 non-whole values in 15 years, and DuckDB rounds silently, so if BLS ever publishes fractional employment it would be rounded without notice.
- **Int64 annual wages**: all money stays Float64, so there is one dtype and no migration the day cents appear.
- **`dd_cleaned_at`, a stored release description, and a top-code threshold column**: DuckLake snapshots and `year` cover the first two; the thresholds by year were not looked up.
- **Mapping or dimension tables in `data.bls.oews`, and `comment on`**: names are inlined, and DuckLake rejects comments on nested-schema tables.
- **Extending `dd-clean bls describe` to the workbook tables and to `data.bls.oews`**: `oews_years` and `scan` already read both, so it is a small follow-up.
