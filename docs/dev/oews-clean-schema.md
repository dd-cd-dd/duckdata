# OEWS clean schema (`packages/dd_clean`, lake schema `bls.data`)

The design of the two analysis-ready OEWS tables, written against release `2025A01` (May 2025). `packages/dd_clean`
implements it.

The user's brief: "oews_national should contain data in a wide format for all industries. oews_geo should be the same,
except with some extra columns marking the level of geographic fidelity."

| Table | Grain | Key (unique, non-null) | Rows, May 2025 |
|---|---|---|---:|
| `lake.bls.data.oews_national` | year x industry x occupation, national (areatype N), all 444 industries | `(year, industry_code, occupation_code)` | **134,477** |
| `lake.bls.data.oews_geo` | year x area x occupation, cross-industry (`000000`) only | `(year, geo_area, occupation_code)` | **236,799** |

Derivation: there are 370,172 series keys in total. Subtracting S (37,408) and M (198,287) leaves 134,477 national keys. Check:
15 x 134,477 + 17 x (37,408 + 198,287) = 2,017,155 + 4,006,815 = 6,023,970 data rows. oews_geo = 1,104 national
(industry `000000`) + 37,408 state + 198,287 metro and nonmetro = 236,799. Out of 444 x 1,104 = 490,176 possible national
cells, BLS publishes 134,477.

## 1. Decisions

| Question | Decision | Why |
|---|---|---|
| Table ownership | **V2 declares both tables**, NOT NULL on every non-measure column | CTAS drops NOT NULL. Declared NOT NULL is enforced by DuckLake for free, and `describe` then shows the true nullability. One parity test guards against drift |
| History | **Keep it: per-year delete + insert** | time.series only ever holds the current release. Time travel is not an analyst interface, and snapshot expiry would erase history |
| Checks | **Three named checks on the stage, before the write; no post-write scan** | The build runs once into a temp table; `oews_checks` then asserts `unique_key`, `labels_found` and `values_reconcile` over it, one query of offending rows each (section 8). NOT NULL stays as the backstop under `labels_found` |
| Reading | **One `scan(con, table, schema)`** in `dd_clean/_lake.py` | Raw tables, built tables and the stage all open the same way, schema verified. `OEWS_FILES` and `OEWS_TABLES` hold each one's `Table(name, schema)`, so it is `scan(con, *OEWS_TABLES["oews_geo"])` |
| Measure names | **Self-describing** (`hourly_median_wage`, not `hourly_median`) | Spelled out once, read forever. The RSE columns carry a `_pct` suffix |
| Sector parent | **`sector_code` + `sector_name`** | The code comes from `oe_series` (areatype N) grouped by `industry_code` (444 rows), the only table that states it, and it is the only roll-up path from detail to sector (section 9). Every code column in these tables has its name next to it |
| Whole-number guard on employment | **None** | 0 of the published values are non-whole (checked on the May 2025 lake). The checks count values and never inspect them, so a guard would be one more check. Listed in section 11 |

## 2. `oews_national` (28 columns, in this order)

DuckDB types are in brackets (shown once per dtype). Only the measures are nullable; every other column is NOT NULL in V2.

| Column | nw dtype [duckdb] | Nullable | Meaning | Source |
|---|---|---|---|---|
| `year` | `Int16` [smallint] | no | OEWS reference year. The estimates are for May of this year | `oe_data.year` |
| `industry_code` | `String` [varchar] | no | BLS OEWS industry code, verbatim: `000000` cross-industry, `000001` private, `999001` all government, `31--34`, `113300`, `221111` | `series_id` chars 12-17 |
| `industry_name` | `String` | no | | `oe_industry.industry_name` |
| `industry_level` | `Int8` [tinyint] | no | 0 cross-industry (`000000`); 1 ownership (`000001` private, `999001` all government), which sums to the total; 2 the 20 sectors (`11--12` ... `81--82`, `99-100`) plus `999101`/`201`/`301` (Federal/State/Local by ownership, which overlap `99-100` and sectors 48-49, 61 and 62): drop those three and level 2 sums to the total; 3 the 3-digit NAICS plus `999000`, which sums to the total (levels 2 and 3 only to within BLS rounding: +10 and +100 jobs in May 2025); 4 the 4-digit NAICS plus `999100`/`200`/`300` plus 6 ownership splits of 611 and 622 (`611002`/`003`/`005`, `622002`/`003`/`005`; a last digit of 2 is state, 3 local, 5 private); 5 the 62 published 5/6-digit NAICS plus 24 ownership splits of 6111-6117 and 6221-6223 (`611102` ...). Levels 4 and 5 are partial, and their ownership splits overlap their NAICS siblings, so drop codes starting 611 or 622 whose last digit is 2, 3 or 5 before summing them | `oe_industry.display_level` |
| `sector_code` | `String` | no | Parent sector, 1:1 with industry_code (21 values: `00--01`, `31--34`, `99-100` ...) | `oe_series.sector_code` via `industry_code` |
| `sector_name` | `String` | no | | `oe_sector.sector_name` |
| `occupation_code` | `String` | no | 6-char SOC without the hyphen. `000000` is All Occupations | `series_id` chars 18-23 |
| `occupation_name` | `String` | no | | `oe_occupation.occupation_name` |
| `occupation_level` | `Int8` | no | 0 All Occupations (`000000`) and the 22 major groups, so exclude `000000` before summing level 0; 1 the 88 published minor groups, partial; 11 of them carry the code of their only broad group (`195010` is minor group 19-5000; likewise `351010`, `371010`, `373010`, `396010`, `411010`, `414010`, `436010`, `473010`, `515110`, `531040`); 2 the 163 broad groups that have more than one detailed occupation, partial (a broad group with a single detailed occupation is published only under the detailed code); 3 the 830 detailed occupations, 7 of them broad groups published without detail (`131020`, `132020`, `292010`, `311120`, `397010`, `474090`, `512090`): the only other complete partition. These are BLS display levels, not the xlsx `O_GROUP` | `oe_occupation.display_level` |
| `employment` | `Int64` [bigint] | yes | Jobs. Excludes self-employed; totals include occupations not shown (series fn 1) | dt 01 |
| `employment_rse_pct` | `Float64` [double] | yes | Relative standard error of employment, percent (series fn 3) | dt 02 |
| `hourly_mean_wage` | `Float64` | yes | USD/hour | dt 03 |
| `hourly_p10_wage` | `Float64` | yes | | dt 06 |
| `hourly_p25_wage` | `Float64` | yes | | dt 07 |
| `hourly_median_wage` | `Float64` | yes | | dt 08 |
| `hourly_p75_wage` | `Float64` | yes | | dt 09 |
| `hourly_p90_wage` | `Float64` | yes | | dt 10 |
| `annual_mean_wage` | `Float64` | yes | USD/year, always a multiple of $10. BLS's unrounded hourly x 2,080, rounded, where an hourly wage exists (up to $15.20 off the published hourly x 2,080 in May 2025, so keep both units), else reported directly (series fn 2) | dt 04 |
| `annual_p10_wage` | `Float64` | yes | (series fn 2) | dt 11 |
| `annual_p25_wage` | `Float64` | yes | | dt 12 |
| `annual_median_wage` | `Float64` | yes | | dt 13 |
| `annual_p75_wage` | `Float64` | yes | | dt 14 |
| `annual_p90_wage` | `Float64` | yes | | dt 15 |
| `mean_wage_rse_pct` | `Float64` | yes | Relative standard error of the mean wage, percent (series fn 3) | dt 05 |
| `hourly_wages_top_coded` | `Boolean` [boolean] | no | True if any hourly measure in the row has obs footnote 5; the null `hourly_*` are those cells. BLS words fn 5 as ">= $115.00 per hour or $239,200 per year" (2025); that is its wording, not a fill value: published, unflagged wages go well above it (up to $467.53/h in May 2025) | obs fn 5 on 03, 06-10 |
| `annual_wages_top_coded` | `Boolean` | no | Same for annual measures | obs fn 5 on 04, 11-15 |
| `dd_extracted_at` | `Datetime("us","UTC")` [timestamptz] | no | The `dd-scrape` run that landed the values | `oe_data_1_alldata`, max per key |
| `dd_src_modified_at` | `Datetime("us","UTC")` | no | BLS Last-Modified of `oe.data.1.AllData` | `oe_data_1_alldata`, max per key |

Datatypes 16 and 17 are left out because BLS never publishes them for areatype N, so they would always be null.

## 3. `oews_geo` (28 columns, in this order)

| Column | nw dtype [duckdb] | Nullable | Meaning | Source |
|---|---|---|---|---|
| `year` | `Int16` [smallint] | no | As in oews_national | `oe_data.year` |
| `geo_type` | `String` [varchar] | no | `national` / `state` / `metro` / `nonmetro` (section 5) | `series_id` char 4 (areatype) + `geo_area` |
| `geo_area` | `String` | no | The 7-char BLS area_code, verbatim and unique across all 583 areas. geo_type is a function of it | `series_id` chars 5-11 |
| `geo_name` | `String` | no | `National`, `California`, `Abilene, TX`, `North Northeastern Ohio nonmetropolitan area (noncontiguous)` | `oe_area.area_name` |
| `occupation_code` | `String` | no | As in oews_national | `series_id` chars 18-23 |
| `occupation_name` | `String` | no | | `oe_occupation` |
| `occupation_level` | `Int8` [tinyint] | no | As in oews_national | `oe_occupation.display_level` |
| `employment` | `Int64` [bigint] | yes | As in oews_national | dt 01 |
| `employment_rse_pct` | `Float64` [double] | yes | | dt 02 |
| `employment_per_1000_jobs` | `Float64` | yes | This occupation's jobs per 1,000 jobs in the area. Always null on national rows | dt 16 |
| `location_quotient` | `Float64` | yes | Area share of the occupation / national share (1.0 = national average). Always null on national rows | dt 17 |
| `hourly_mean_wage` ... `hourly_p90_wage` | `Float64` | yes | Same six columns, same order, as in oews_national | dt 03, 06-10 |
| `annual_mean_wage` ... `annual_p90_wage` | `Float64` | yes | Same six columns, same order | dt 04, 11-15 |
| `mean_wage_rse_pct` | `Float64` | yes | | dt 05 |
| `hourly_wages_top_coded` | `Boolean` | no | As in oews_national | obs fn 5 |
| `annual_wages_top_coded` | `Boolean` | no | | obs fn 5 |
| `dd_extracted_at` | `Datetime("us","UTC")` [timestamptz] | no | | `oe_data_1_alldata` |
| `dd_src_modified_at` | `Datetime("us","UTC")` | no | | `oe_data_1_alldata` |

oews_geo has no industry columns. They would hold `000000` / cross-industry / 0 on every row, so "the same" is read as the
same measures plus the geo columns. The user can overrule this. The 1,104 national rows equal the oews_national rows
with `industry_code = '000000'` on every shared column. The two tables join on `(year, occupation_code)`.

| geo_type | Areas | Rows |
|---|---:|---:|
| national | 1 | 1,104 |
| state | 54 (50 + DC + Guam 66, Puerto Rico 72, Virgin Islands 78) | 37,408 |
| metro | 393 | 150,023 |
| nonmetro | 135 | 48,264 |

## 4. datatype_code -> column (`OEWS_MEASURES: Final[Mapping[str, str]]` in `_oews.py`, column -> code; with `_HOURLY_WAGES` and `_ANNUAL_WAGES`, which it includes, the only place 01-17 are spelled out)

| Code | BLS datatype | Column | national | geo |
|---|---|---|:-:|:-:|
| 01 | Employment | `employment` (cast to Int64 after the pivot) | x | x |
| 02 | Employment percent relative standard error | `employment_rse_pct` | x | x |
| 03 | Hourly mean wage | `hourly_mean_wage` | x | x |
| 04 | Annual mean wage | `annual_mean_wage` | x | x |
| 05 | Wage percent relative standard error | `mean_wage_rse_pct` | x | x |
| 06 | Hourly 10th percentile wage | `hourly_p10_wage` | x | x |
| 07 | Hourly 25th percentile wage | `hourly_p25_wage` | x | x |
| 08 | Hourly median wage | `hourly_median_wage` | x | x |
| 09 | Hourly 75th percentile wage | `hourly_p75_wage` | x | x |
| 10 | Hourly 90th percentile wage | `hourly_p90_wage` | x | x |
| 11 | Annual 10th percentile wage | `annual_p10_wage` | x | x |
| 12 | Annual 25th percentile wage | `annual_p25_wage` | x | x |
| 13 | Annual median wage | `annual_median_wage` | x | x |
| 14 | Annual 75th percentile wage | `annual_p75_wage` | x | x |
| 15 | Annual 90th percentile wage | `annual_p90_wage` | x | x |
| 16 | Employment per 1,000 jobs | `employment_per_1000_jobs` | | x |
| 17 | Location Quotient | `location_quotient` | | x |

Top-code flag code sets: hourly = `{03, 06, 07, 08, 09, 10}`, annual = `{04, 11, 12, 13, 14, 15}`. They are the values of
`_HOURLY_WAGES` and `_ANNUAL_WAGES`, the two column -> code mappings `OEWS_MEASURES` is assembled from, so they are not
spelled out again.

`OEWS_MEASURES` and the `OEWS_TABLES` schemas are kept in step without comparing the two: a schema measure missing from `OEWS_MEASURES`
fails the build's final `select` with `ColumnNotFoundError`; an `OEWS_MEASURES` entry the schema lacks is pivoted but dropped
by that `select` (as 16 and 17 are for oews_national, where they are all null) and, if it held values, fails
`values_reconcile` (they are left behind); and `scan` verifies the staged dtypes against the schema.

## 5. geo_type and geo_area

The rule is one flat `nw.when` chain with **no `otherwise`**. An unknown areatype therefore gets no value, and the
`labels_found` check refuses the build instead of the code guessing.

| areatype_code | Condition | geo_type | geo_area example |
|---|---|---|---|
| `N` | | `national` | `0000000` |
| `S` | | `state` | `0600000` = FIPS + `00000` |
| `M` | `area_code` starts with `00` | `metro` | `0010180` = `00` + CBSA `10180` |
| `M` | otherwise | `nonmetro` | state FIPS + a 5-digit nonmetro number: `0100001`, `3900002`; Utah has `4900010`, `4900011` |

- **Correction to the brief.** "nonmetro = name ends in 'nonmetropolitan area'" is wrong for `3900002`, "North Northeastern Ohio
  nonmetropolitan area (noncontiguous)". The `00` prefix gives exactly 393 metros and 135 nonmetros, and no state FIPS is `00`.
  The cross-check `area_name contains 'nonmetropolitan area'` agrees on all 528 M areas on the May 2025 lake; it is not run
  in the build.
- There is no `county` geo_type, because OEWS publishes no county level.
- Census joins: CBSA = `substr(geo_area, 3)` for metros; state FIPS = `substr(geo_area, 1, 2)` for states and nonmetros only
  (it is `00` for every metro). A metro's state is deliberately not carried: BLS records only a primary state
  (`bls.raw.oe_area.state_code`), so a filter or rollup on it drops multi-state CBSAs from every other state. A metro's
  states are the postal codes after the last `, ` in `geo_name`, split on `-` (`New York-Newark-Jersey City, NY-NJ`); all
  393 metros follow this form, and 43 span more than one state.

## 6. Metadata flow

| Metadata | Where it goes |
|---|---|
| Names (industry, sector, occupation, area) | Denormalised into each row by **left joins after the pivot**, on at most 237k rows. A code missing from its mapping table gives a null name, which fails the `labels_found` check instead of dropping the row. Each year keeps the label vintage it was built with. `selectable`, `sort_sequence` and `occupation_description` stay in `bls.raw` |
| Hierarchy | `industry_level`, `occupation_level` = raw `display_level` (Int8), unchanged: ordered, honest, no relabelling. Parent = `sector_code`/`sector_name` (national only) |
| Datatypes | Pivoted to columns via `OEWS_MEASURES` (section 4) |
| Series footnotes 1, 2, 3 | Constant per datatype (1 on 01; 2 on 04, 11-15; 3 on 02, 05), so they are not stored per row. Their meaning is written in the data dictionary (`docs/knowledge-base/bls/oews/oews_clean_data_dictionary.md`) and in the V2 `--` comments. `comment on` is not possible: DuckLake rejects it for nested-schema tables ("Too many qualifications found") |
| Obs footnote 5 (top-coded) | `hourly_wages_top_coded`, `annual_wages_top_coded`. Matched with `str.contains("5", literal=True)` and not `== "5"`, so a multi-code value still matches. Two flags are needed, not one: 4 annual-only keys (fn 4 hourly) have only annual p90 top-coded |
| Obs footnotes 4, 8 | Dropped. They only explain why a value is null, and the null pattern shows that (section 7) |
| Release (`2025A01`, "May 2025"), period `A01`, seasonal `U` | Dropped. `year` carries the release, and OEWS always refers to May |
| Lineage | `dd_extracted_at`, `dd_src_modified_at` from `oe_data_1_alldata`, `.max()` per key in the pivot group_by, so every lake layer ends with the same pair. No `dd_built_at`: DuckLake snapshots record the write |

## 7. Null policy

- **Nullable: the measure columns only** (15 national, 17 geo). A null always means "BLS published no number for this cell". Nothing is filled
  or imputed: there is no 0 for a suppressed value, no cap for a top-coded value (16 genuine published values sit exactly at 115.00 / 239,200), no 1.0
  location quotient for the nation, and no annual = hourly x 2,080.
- **Everything else is NOT NULL**, and DuckLake enforces it through the V2 DDL: keys, names, levels, geo columns, flags and lineage. The flags'
  footnote-5 test is `fill_null(False)` before it is masked and `.any()`-ed, because DuckDB's `bool_or` over all-null input
  returns NULL.
- How to read a null, without any status columns (the footnote-8 blocks and footnote-4 basis are constant per key, verified):

| Pattern in a row | Cause | Keys (May 2025) |
|---|---|---:|
| `employment`, `employment_rse_pct` (and 16, 17) null | fn 8, employment not released | 13,419 |
| all 13 wage columns null incl. `mean_wage_rse_pct`, flags false | fn 8, wages not released | 3,938 |
| all 6 `hourly_*` null, annual present | fn 4, annual-only occupation | 15,873 |
| all 6 `annual_*` null, hourly present | fn 4, hourly-only occupation | 618 |
| all 12 wage columns null, `mean_wage_rse_pct` present, both flags true | fn 5, the whole distribution is top-coded | 359 |
| some but not all `hourly_*` / `annual_*` null with that unit's flag true | fn 5, top-coded (BLS: ">= $115.00/h or $239,200/yr", its wording, not a fill value) | 15 |
| `employment_per_1000_jobs`, `location_quotient` null and `geo_type = 'national'` | not produced nationally | 1,104 |

The footnotes explain all 191,336 raw null values, and no raw value is null without one.

## 8. V2 migration and the write

`incubator/V2__bls_data_oews.sql` creates the schema and declares both tables. It uses lowercase SQL, is sqlfluff-clean, and has
`not null` on every non-measure column. It has no PK, UNIQUE or CHECK, because DuckLake raises NotImplemented on them. The test lake
is hatched from it like any other migration.

The DDL lives only in that file, with a `--` comment per column (OEWS datatype code, meaning); this doc does not copy it.
Its columns must equal the `OEWS_TABLES` schemas in names, order and dtypes, and its nullability must be "measures only"; the parity
test in section 10 checks both. Every later schema change ships as V3+.

`write_oews(con, t, built)` takes a connection from `duckdata.open_lake("write")` and the frame to write (normally
`OEWS_BUILDS[t](con)`):

1. `scan(con, *OEWS_TABLES[t])` checks the lake table itself is exactly its schema (and so that V2 is applied) before any work.
2. Everything from here on is inside one `duckdata.transaction(con)`. `built` is registered and staged with `create temp
   table <t>_stage as from oews_built`: the 6M-row pipeline runs **once**. DuckDB lets one transaction write to only one
   attached database, but its `temp` database does not count (staging in `memory.main` does, and fails with "a single
   transaction can only write to a single attached database"). `scan` verifies the stage is exactly
   `OEWS_TABLES[t].schema`; an empty stage (`bls.raw` holds no observations) is refused with `ValueError`.
3. `oews_checks(con, t, stage)` asserts the checks below in order, each a plain `assert` over the first five rows of one
   query on the stage: the first with any raises `AssertionError` naming the check, with those rows as JSON lines. (Being
   `assert`s, `python -O` would skip them.) Each table's key lives once, in `_KEYS`: its build sorts by it and
   `unique_key` asserts it.

   | Check | Invariant | Violations (the sample) | Catches |
   |---|---|---|---|
   | `unique_key` | One row per key: year x industry x occupation, year x area x occupation | Keys with more than one row, and their row count | A duplicate key in a mapping table fanning a label join out. DuckLake cannot enforce UNIQUE |
   | `labels_found` | Only the measures are null | The non-measure columns of rows where any is null | A code missing from `oe_industry` / `oe_sector` / `oe_occupation` / `oe_area`, an industry under two sectors in `oe_series`, an areatype the `geo_type` rule does not know |
   | `values_reconcile` | Per year, the non-null measure cells equal the non-null `value`s `bls.raw` holds for the table's series | `year, built, published` for years where the two counts differ (0 for a year one side lacks) | A second observation of one key and datatype in a year (merged by `max`) and a datatype missing from `OEWS_MEASURES` (left behind) |

   `values_reconcile` counts the raw side from the same `_observations(con, t)` frame the pivot reads, with no join: one
   filtered scan of the data file. May 2025: 1,960,686 national and 3,887,998 geo values, equal on both sides. A year BLS
   publishes only as nulls counts 0 on both. Being a count, it cannot see a value in the wrong column (two `OEWS_MEASURES`
   entries swapped); a test pins every entry instead (section 10).
4. `delete from lake.bls.data.<t> where year in (select year from <t>_stage); insert into lake.bls.data.<t> by name from
   <t>_stage`, then drop the stage, unregister and commit. The result is one DuckLake snapshot, so readers never see a
   half-written year. Re-runs are idempotent, and years that are no longer in `bls.raw` survive.
5. Any error in steps 2 to 4 rolls the transaction back: the previous version stays, and the stage and the registered
   build go with it, so there is no cleanup code. It returns `None`; `dd-clean bls build` reads the counts back from the
   table.

## 9. Pipeline shape (`build_oews_national(con)`, `build_oews_geo(con)` -> `LakeFrame`, lazy: they only read the catalog)

1. **Observations first** (`_observations(con, t)`, shared with `values_reconcile`). series_id is `OEU` + areatype (1) +
   area (7) + industry (6) + occupation (6) + datatype (2), 25 chars
   (`docs/knowledge-base/bls/oews/identifiers_and_classifications.md`), so `areatype_code`, `area_code`, `industry_code`,
   `occupation_code` and `datatype_code` are `str.slice`d out of `oe.data.1.AllData`'s own `series_id` beside `year, value,
   footnote_codes, dd_extracted_at, dd_src_modified_at`, then filtered (national: `areatype_code = 'N'`, 2,017,155
   observations; geo: `industry_code = '000000'`, 4,023,375). DuckDB pushes the filter into the parquet scan as
   `substr(series_id, ...) = ...`. **There is no join before the pivot**: `oe_series` (6M rows) is not read to recover
   codes every observation already carries.
2. **Pivot** (`_pivot(observations, key)`): the only step of the build that touches about 6M rows.
   `observations.group_by(*key).agg(...)` (national key: `year, industry_code, occupation_code`; geo: `year,
   areatype_code, area_code, occupation_code`) with one `nw.when(datatype_code == code).then(value).max()` per
   `OEWS_MEASURES` entry (all 17 for either table: the build's final `select` drops 16 and 17 from oews_national), the two
   flags, `(top_coded & datatype_code.is_in(_HOURLY_WAGES.values())).any()` and the same over `_ANNUAL_WAGES`, where
   `top_coded` is `footnote_codes.str.contains("5", literal=True).fill_null(False)`, and both lineage columns `.max()`;
   then `employment` is cast to Int64. DuckDB runs it as one `GROUP BY` with `max(CASE WHEN ...)` per measure and `bool_or` per
   flag: one pass over the filtered observations. Output: at most 237k rows.
3. **Labels**, left-joined onto the wide frame. National: an `industries` frame of `oe_industry` (name, display_level),
   its sector code and `oe_sector` (name), then `oe_occupation`. Geo: `oe_area` on `(areatype_code, area_code)` for the
   name (an area filed under another areatype than its series gets none), `geo_area` and the `geo_type` when chain from
   section 5, then `oe_occupation`.
4. **Industry -> sector.** Only `oe_series.sector_code` states it: `oe_industry` has no parent column and `oe_sector`
   only names the 21 sectors. So `oe_series` (areatype N, about 2M rows, 35 ms) is grouped by `industry_code` and the
   sector taken `when(min == max)`: exactly one row per industry, so the join cannot fan out, and an industry filed
   under two sectors gets null for `labels_found` to report. (On the May 2025 lake all 444 industries have exactly one.
   The sector is also the one whose code, read as a half-open range of 2-digit NAICS prefixes (`31--34`, `99-100`),
   contains the industry's first two digits; that held for all 444 but is an inferred convention, so it is not used.)
5. `select` in `OEWS_TABLES[t].schema` order, `sort` by the table's `_KEYS` entry.

Peak memory for `dd-clean bls build` of both tables on the May 2025 lake is about 0.85 GB, and the geo build finishes under a
512MB DuckDB `memory_limit` at default threads.

Nothing leaves DuckDB but schemas and the checks' samples. The builds never execute anything; `write_oews` materialises the
result into a DuckDB temp table. Tests `collect` the small seeded results.

## 10. Public API and layout

`dd_clean.bls` exports the following; connections come from `duckdata.open_lake` (`docs/dev/duckdata-lake-tooling.md`), which `dd_clean` does not re-export:

| Name | Signature / type |
|---|---|
| `OewsFile`, `OewsTable` | `Literal`s: the raw OEWS files `dd_clean` reads; `"oews_national"` and `"oews_geo"` |
| `Table` | `NamedTuple(name: str, schema: nw.Schema)`: a lake table's qualified name and exact schema, the arguments of `scan` |
| `OEWS_FILES` | `Mapping[OewsFile, Table]`, in fetch order: each raw table, its schema the file's `dd_scrape` schema plus lineage |
| `OEWS_TABLES` | `Mapping[OewsTable, Table]`, in build order: each table's own columns written out, then the 17 both end with |
| `OEWS_MEASURES` | `Mapping[str, str]`: the 17 measure columns (the only nullable ones) -> their datatype codes |
| `BLS_DATA` | `Final = "bls.data"`, mirroring `dd_scrape`'s `BLS_RAW` |
| `LakeFrame` | `nw.LazyFrame[duckdb.DuckDBPyRelation]` |
| `scan` | `(con, table: str, schema: nw.Schema) -> LakeFrame`, verified against `schema`: `scan(con, *OEWS_FILES[name])`, `scan(con, *OEWS_TABLES[name])` |
| `collect` | `(lf: LakeFrame) -> pl.DataFrame`, through the Arrow C stream (no pyarrow) |
| `build_oews_national`, `build_oews_geo` | `(con) -> LakeFrame`; `OEWS_BUILDS` maps each `OewsTable` to its build |
| `oews_checks` | `(con, table, built) -> None`: three `assert`s, `AssertionError` naming the broken invariant with up to five offending rows |
| `write_oews` | `(con, table: OewsTable, built: LakeFrame) -> None`, one `duckdata.transaction` |

```
incubator/V2__bls_data_oews.sql   schema + both tables (section 8)
packages/dd_clean/src/dd_clean/
  _lake.py        LakeFrame, scan(con, table, schema) and collect(lf): the only nw.from_native site, and the only module
                  under the pyrefly sub-config
  bls/_oews.py    everything OEWS: the names and schemas above, private _observations and _pivot, the two
                  builds, oews_checks, write_oews
  bls/__init__.py re-exports
  cli.py          dd-clean bls describe [FILES...] and build [TABLES...]: build prints each table's rows per year, and for
                  oews_geo per year and geo_type ("lake.bls.data.oews_geo 2025 metro  150,023 rows"). Results are
                  printed to stdout; a failed table (ValueError, AssertionError, duckdb.Error) is logged (stderr), the
                  rest still run, exit 1
```

The tests (`packages/dd_clean/tests`) run on a real lake hatched from the repo's migrations, seeded once per session and copied
per test. The seed has national keys (the `000000` row, a detailed industry), a state, a territory, a metro, the `3900002`
nonmetro, and footnote 4, 5 and 8 rows; the nation's All Occupations carries all 15 national datatypes with their real May 2025
values, no two equal, and California's carries 01, 16 and 17. They pin every `OEWS_MEASURES` entry to its column, the flags, all
four geo_types, each of the three checks failing with its offending rows (a missing label, an industry under two sectors, an unknown areatype; both reconciliation failures; a duplicate mapping key), the V2 NOT NULL backstop, an empty
build, an all-null year, idempotency, V2 parity, the pyarrow block, UTC lineage, the HUGEINT cast and the CLI.

## 11. Deliberately not done

- **Per-measure `_status` columns, and the `*_released` / `wage_basis` columns**: the null pattern plus the two flags already tell the cause (section 7).
- **oews_geo as a 370k superset with every national industry**: it would double-count, and national detail belongs to oews_national.
- **Industry, sector or state columns in oews_geo**: they would be constant, or a lossy primary state (rolling metros and nonmetros up by `oe_area.state_code` gives New Jersey 471,190 jobs against its state row's 4,285,720 in May 2025).
- **Rewriting codes** (hyphenated SOC, a mixed-format geo_area, Literal level labels): these break joins back to `bls.raw` and mislabel 999101/201/301 and the 5/6-digit levels.
- **Build-time gates** (same fetch run across the 11 tables, `oe_datatype` vs `OEWS_MEASURES` equality, period/seasonal/release asserts, a footnote whitelist, pre-pivot uniqueness): each guards something that does not happen in OEWS or that a cheaper check already catches. `write_oews` runs only the schema checks and the three checks of section 8 on the staged (at most 237k-row) result. So a new BLS datatype, or a second period in a year (merged by `max`), fails the write loudly instead of being ignored. Neither occurs in OEWS today; the fix for either is a `OEWS_MEASURES` / V3 change, or a period filter.
- **A whole-number guard before the employment Int64 cast**: 0 non-whole values today, and DuckDB rounds silently, so if BLS ever publishes fractional employment it would be rounded without notice.
- **Int64 annual wages**: all money stays Float64, so there is one dtype and no migration the day cents appear.
- **`dd_cleaned_at`, a stored release description, and a frozen footnote-text table**: DuckLake snapshots and `year` cover the first two. BLS's 2025 footnote-5 wording lives in the data dictionary.
- **Mapping or dimension tables in `bls.data`, and `comment on`**: names are inlined, and DuckLake rejects comments on nested-schema tables.
- **Extending `dd-clean bls describe` to `bls.data`**: `scan` already reads both, so it is a small follow-up.
