# OEWS clean tables: how they are derived

Why `lake.data.bls.oews.national` and `lake.data.bls.oews.geo` have the shape they have and the rules that turn a
workbook row into a clean one. Column by column they are in the [clean data dictionary](oews_clean_data_dictionary.md);
how to read their nulls is in [suppression_and_top_coding.md](suppression_and_top_coding.md), and the field-by-field
correspondence between the workbooks and `time.series` in
[identifiers_and_classifications.md](identifiers_and_classifications.md). The build is `dd_clean/bls/_oews.py`; the
patterns it shares with every other clean table are in [clean-table-patterns.md](../../../dev/clean-table-patterns.md).

Both tables are built from the yearly all-data workbooks, May 2011 on. Counts were read from a lake holding all 15
workbooks as BLS served them on 2026-11-10. Tables are written `oews.<table>` for short: `oews.national` and `oews.geo`
are `lake.data.bls.oews.national` and `.geo`, and a raw table such as `oews.oesm25all` or `oews.industry` is
`lake.raw.bls.oews.<table>`.

| Table | Grain | Key (unique, non-null) | Rows, May 2011 to May 2025 | Rows, May 2025 |
|---|---|---|---:|---:|
| `lake.data.bls.oews.national` | year x industry x occupation, the nation, every industry | `(year, industry_code, occupation_code)` | 2,535,086 | 173,866 |
| `lake.data.bls.oews.geo` | year x area x occupation, cross-industry (`000000`) only | `(year, geo_area, occupation_code)` | 3,649,005 | 237,514 |

Rows per year (the workbook's rows of each table's scope, repeats merged, section 4):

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
| Codes | **Translated to the `time.series` codes** (`industry_code` `31--34`, `611002`; `geo_area` `0010180`; `occupation_code` without the hyphen) | They are BLS's own series codes, they fold ownership into one key column, and the tables keep the keys they had. Checked on May 2025: the workbook build has exactly the 444 industry codes of `oe.industry`, and all 134,477 + 236,799 rows of the `time.series` build with the same level and sector on every one (section 7) |
| Grain of a build | **One year per transaction: delete the year, insert it** | A year is one workbook. A failed year keeps its previous rows and the others still land; the stage stays at one workbook (at most 260k rows); a re-posted year can be rebuilt alone |
| Measure names | **Self-describing** (`hourly_median_wage`, not `hourly_median`) | Spelled out once, read forever. The RSE columns carry a `_pct` suffix |
| Sector parent | **`sector_code` + `sector_name`** | The first two characters of the workbook's `naics` name the sector; its name is the title of the sector's own row in the same workbook |
| Whole-number guard on employment | **None** | 0 of the published values are non-whole in any of the 15 workbooks. Listed in section 8 |

## 2. `oews.geo`: scope and areas by year

`oews.geo` holds the cross-industry (`000000`) rows of every area and has no industry columns: they would hold
`000000` / cross-industry / 0 on every row. Its national rows equal the `oews.national` rows with
`industry_code = '000000'` on every shared column, and the two tables join on `(year, occupation_code)`.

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

## 3. Translating the workbook's codes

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

## 4. Repeated rows

From May 2017 a workbook repeats a row under each group it belongs to, the copies differing only in `o_group` or
`i_group`: an occupation that is a `broad` group and its only `detailed` occupation, and an industry that is both
`3-digit` and `4-digit` (`327000`). They share a key, so the build merges them with `group_by(key)`: `max` of every
column, `any` of the flags. The detailed level wins (3 over 2), and an industry's level does not depend on `i_group`.

| Year | Keys with more than one row | | Year | Keys | | Year | Keys |
|---|---:|---|---|---:|---|---|---:|
| 2017 | 3,086 | | 2020 | 4,322 | | 2023 | 3,490 |
| 2018 | 3,040 | | 2021 | 3,370 | | 2024 | 3,511 |
| 2019 | 4,348 | | 2022 | 3,465 | | 2025 | 3,509 |

`max` is safe only because the copies agree, which `rows_reconcile` asserts (section 6): two different names or numbers
under one key fail the year. A number against an empty or marked cell is not a difference, and the number is kept:
that happens once in 15 years (May 2017, state government `999201`, occupation `152090`: `tot_emp` is `290` on the
`broad` row and `**` on the `detailed` one).

## 5. Metadata flow and null policy

| Metadata | Where it goes |
|---|---|
| Names (industry, sector, occupation, area) | Each row's own workbook titles, so a year keeps the names of its release. Only `sector_name` is joined (from the sector's row of the same workbook) |
| Hierarchy | `industry_level`, `occupation_level` (section 3). Parent = `sector_code`/`sector_name` (national only) |
| `*`, `**` | Null. They only say why a value is missing, and the null pattern shows that |
| `#` (top-coded) | Null, with `hourly_wages_top_coded` / `annual_wages_top_coded`. Two flags are needed, not one: an annual-only occupation can be top-coded in annual cells only |
| `annual`, `hourly` (only that unit is published) | Dropped: the other unit's six columns are null |
| `i_group`, `own_code`, `prim_state`, `pct_total`, `pct_rpt` | Not carried (section 3) |
| Lineage | `dd_effective_date`, `dd_as_at_date`, `dd_sourced_at` of the year's workbook table, so every lake layer ends with the same three (`duckdata.LINEAGE`; the schemas end with `dd_scrape.bls.LINEAGE_SCHEMA`). Each is the `max` over the workbook rows merged into one, which is the workbook's one value: all three are constant per `year`. They come from the fact rows only, and `dd_sourced_at` is never the build's own clock. No `dd_built_at`: DuckLake snapshots record the write |

- **Nullable: the measure columns only** (15 national, 17 geo). A null always means "BLS published no number for this cell". Nothing is filled
  or imputed: there is no 0 for a suppressed value, no cap for a top-coded value, no 1.0 location quotient for the nation, and no annual = hourly x 2,080.
- **Everything else is NOT NULL**, and DuckLake enforces it through the migration's DDL: keys, names, levels, geo columns, flags and lineage.
- How to read a null pattern, with counts: [suppression_and_top_coding.md](suppression_and_top_coding.md#reading-nulls-in-the-clean-tables).

## 6. What a build guarantees

A build replaces one year at a time (delete the year, insert it, one transaction), so a year that fails keeps its
previous rows and a year whose workbook is no longer in `raw.bls.oews` survives. Before a year is written,
`oews_checks` asserts four invariants on it, each naming its offending rows:

| Check | Invariant | Violations (the sample) | Catches |
|---|---|---|---|
| `unique_key` | One row per key: year x industry x occupation, year x area x occupation | Keys with more than one row, and their row count | A sector with two titles fanning the `sector_name` join out. DuckLake cannot enforce UNIQUE |
| `labels_found` | Only the measures are null | The non-measure columns of rows where any is null | An untitled industry, occupation or area; a sector with no row of its own; an `area_type`, `o_group` or NAICS sector the rules of section 3 do not know |
| `effective_matches_period` | `dd_effective_date` is April 1 of `year + 1` | Key and `dd_effective_date` of rows where the day is not 1, the month not 4 or the year not `year + 1` | A workbook stamped under another year's file name, or the release rule changed in `dd_scrape` and not here |
| `rows_reconcile` | The year holds exactly the keys of its workbook's rows, and the rows of one key agree on every name and value | `key, problem` where problem is `its rows in raw.bls.oews differ`, `in raw.bls.oews, not built` or `built, not in raw.bls.oews` | A repeated row whose copies differ (section 4), and a frame that is not this year's build (filtered, or another year's) |

`rows_reconcile` reads the workbook again through the same decoding the build starts from, so it does not
re-implement the translation. It cannot see a value in the wrong column; a test pins every measure to its workbook
column instead.

## 7. What changed for May 2025, and what the history changes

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
[comparability_over_time.md](comparability_over_time.md)):

- **Occupations**: hybrid 2000/2010 SOC in 2011 (no minor or broad groups), 2010 SOC 2012 to 2018, hybrid 2010/2018 in
  2019 and 2020, 2018 SOC from 2021. A code is not mapped across vintages. From 2015 to 2018 the total row of an
  industry is titled `Industry Total`, not `All Occupations`.
- **Industries**: 2007 NAICS in 2011, 2012 NAICS 2012 to 2016, 2017 NAICS 2017 to 2021, 2022 NAICS from 2022; 491 to 500
  industry codes before 2017, 450 from 2017, 444 from 2022. The 21 sector codes are the same in every year.
- **Areas**: section 2. Metropolitan divisions end with 2017; area definitions change in 2015 and 2024.
- **Top-coding**: 3,217 to 9,259 oews.national rows and 5,232 to 8,608 oews.geo rows a year carry a flag through
  2024; 30 and 350 in 2025, when BLS began publishing most of those percentiles.

## 8. Deliberately not done

- **Per-measure `_status` columns, and the `*_released` / `wage_basis` columns**: the null pattern plus the two flags already tell the cause (section 5).
- **An `ownership` column, or the workbook's codes as they are** (`31-33`, `611000` four times): one key column and BLS's own series codes were kept (section 1). `own_code` is also not clean enough to key on (section 3).
- **Crosswalking occupations, industries or areas across vintages**: each year is published as BLS classified it. `year` is a vintage label, not a panel index.
- **Dropping the broad and minor groups that hold one detailed occupation** (to match `time.series`): they are published rows, at their own `occupation_level`.
- **Reading May 2025 from `time.series`**: section 1. Its one extra is the footnote codes, which the markers replace.
- **`pct_total`, `pct_rpt`, `prim_state` columns**: not in every year (`pct_rpt` from 2021, `prim_state` from 2020), and not asked for. They are in `raw.bls.oews`.
- **1997 to 2010**: not in `raw.bls.oews` (per-level legacy `.xls` files; see the [sourcing file](../../../sourcing/bls/OEWS_occupational_employment_and_wage_statistics.md), "History").
- **The MB3 research estimates for 2015 to 2020**: BLS's recomputation of those years under the current method is a separate product, not fetched. The official files are what the tables hold.
- **oews.geo as a superset with every national industry**: it would double-count, and national detail belongs to oews.national.
- **Industry, sector or state columns in oews.geo**: they would be constant, or a lossy primary state.
- **Build-time gates** (a marker whitelist beyond the cast, an `i_group` cross-check of `industry_level`, a per-year row-count floor): each guards something a cheaper check already catches. `write_oews` runs only the schema checks and the four checks of section 6 on the staged year.
- **A whole-number guard before the employment Int64 cast**: 0 non-whole values in 15 years, and DuckDB rounds silently, so if BLS ever publishes fractional employment it would be rounded without notice.
- **Int64 annual wages**: all money stays Float64, so there is one dtype and no migration the day cents appear.
- **`dd_cleaned_at`, a stored release description, and a top-code threshold column**: DuckLake snapshots and `year` cover the first two; the thresholds by year were not looked up.
- **Mapping or dimension tables in `data.bls.oews`, and `comment on`**: names are inlined, and DuckLake rejects comments on nested-schema tables.
