# OEWS clean schema (`packages/dd_clean`, lake schema `bls.data`)

The design for the two analysis-ready OEWS tables, written 2026-11-07 against release `2025A01` (May 2025).
Three candidate designs were scored by two judges, and both picked SIMPLICITY-FIRST as the base. This doc keeps that base,
applies both judges' grafts, drops what they rejected, and settles the points where they disagreed (section 1). `packages/dd_clean`
implements exactly this.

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

## 1. Where the judges disagreed

| Question | Judge 1 | Judge 2 | Decision | Why |
|---|---|---|---|---|
| Table ownership | V2 declares tables (NOT NULL) | V2 schema-only, create or replace | **V2 declares both tables** | CTAS drops NOT NULL. Declared NOT NULL is enforced by DuckLake for free, and `describe` then shows the true nullability. One parity test guards against drift |
| History | Keep it: per-year delete + insert | Rely on DuckLake snapshots | **Keep it** | time.series only ever holds the current release. Time travel is not an analyst interface, and snapshot expiry would erase history |
| Post-write check | None (DDL enforces) | Scan the written table, count nulls | **Checks before the write only: schema and unique key on the stage, one value reconciliation of the stage against `bls.raw`** | NOT NULL makes the null count redundant. The pipeline runs once. The reconciliation was added after both judges (section 11) |
| `scan_data` | Rejected (2nd `from_native` site) | Add it | **Add it** | The stage check, the parity test and analysts all need a typed reader of `bls.data`. `from_native` stays in `_raw.py` behind a generic `scan` |
| Measure names | Short (`hourly_median`) | Self-describing (`hourly_median_wage`) | **Self-describing** | Spelled out once, read forever. Both judges wanted the `_pct` suffix on the RSE columns |
| Sector parent | `sector_code` (name optional) | No parent columns | **`sector_code` + `sector_name`** | The code is free from the `oe_series` we already join, and it is the only roll-up path from detail to sector. Every code column in these tables has its name next to it |
| Whole-number guard on employment | Not raised | Guard in a check, or a test | **No runtime guard** | 0 of the published values are non-whole (re-checked on the May 2025 lake). The stage checks count values and never inspect them, so a guard would be one more check. Listed in section 11 |

## 2. `oews_national` (28 columns, in this order)

DuckDB types are in brackets (shown once per dtype). Only the measures are nullable; every other column is NOT NULL in V2.

| Column | nw dtype [duckdb] | Nullable | Meaning | Source |
|---|---|---|---|---|
| `year` | `Int16` [smallint] | no | OEWS reference year. The estimates are for May of this year | `oe_data.year` |
| `industry_code` | `String` [varchar] | no | BLS OEWS industry code, verbatim: `000000` cross-industry, `000001` private, `999001` all government, `31--34`, `113300`, `221111` | `oe_series.industry_code` |
| `industry_name` | `String` | no | | `oe_industry.industry_name` |
| `industry_level` | `Int8` [tinyint] | no | 0 cross-industry; 1 ownership (private / all government); 2 sector-style (incl. 999101/201/301 Federal/State/Local); 3, 4, 5 are 3-, 4- and 5/6-digit. Filter to one level before summing | `oe_industry.display_level` |
| `sector_code` | `String` | no | Parent sector, 1:1 with industry_code (21 values: `00--01`, `31--34`, `99-100` ...) | `oe_series.sector_code` |
| `sector_name` | `String` | no | | `oe_sector.sector_name` |
| `occupation_code` | `String` | no | 6-char SOC without the hyphen. `000000` is All Occupations | `oe_series.occupation_code` |
| `occupation_name` | `String` | no | | `oe_occupation.occupation_name` |
| `occupation_level` | `Int8` | no | 0 is the total plus the 22 major groups (`110000`); 1 minor; 2 broad; 3 detailed. Filter to one level before summing | `oe_occupation.display_level` |
| `employment` | `Int64` [bigint] | yes | Jobs. Excludes self-employed; totals include occupations not shown (series fn 1) | dt 01 |
| `employment_rse_pct` | `Float64` [double] | yes | Relative standard error of employment, percent (series fn 3) | dt 02 |
| `hourly_mean_wage` | `Float64` | yes | USD/hour | dt 03 |
| `hourly_p10_wage` | `Float64` | yes | | dt 06 |
| `hourly_p25_wage` | `Float64` | yes | | dt 07 |
| `hourly_median_wage` | `Float64` | yes | | dt 08 |
| `hourly_p75_wage` | `Float64` | yes | | dt 09 |
| `hourly_p90_wage` | `Float64` | yes | | dt 10 |
| `annual_mean_wage` | `Float64` | yes | USD/year. Hourly x 2,080 where an hourly wage exists, else reported directly (series fn 2) | dt 04 |
| `annual_p10_wage` | `Float64` | yes | (series fn 2) | dt 11 |
| `annual_p25_wage` | `Float64` | yes | | dt 12 |
| `annual_median_wage` | `Float64` | yes | | dt 13 |
| `annual_p75_wage` | `Float64` | yes | | dt 14 |
| `annual_p90_wage` | `Float64` | yes | | dt 15 |
| `mean_wage_rse_pct` | `Float64` | yes | Relative standard error of the mean wage, percent (series fn 3) | dt 05 |
| `hourly_wages_top_coded` | `Boolean` [boolean] | no | True if any hourly measure in the row has obs footnote 5. In such a row, every null `hourly_*` is at or above $115.00/h (2025) | obs fn 5 on 03, 06-10 |
| `annual_wages_top_coded` | `Boolean` | no | Same for annual measures: at or above $239,200/yr (2025) | obs fn 5 on 04, 11-15 |
| `dd_extracted_at` | `Datetime("us","UTC")` [timestamptz] | no | The `dd-scrape` run that landed the values | `oe_data_1_alldata`, max per key |
| `dd_src_modified_at` | `Datetime("us","UTC")` | no | BLS Last-Modified of `oe.data.1.AllData` | `oe_data_1_alldata`, max per key |

Datatypes 16 and 17 are left out because BLS never publishes them for areatype N, so they would always be null.

## 3. `oews_geo` (28 columns, in this order)

| Column | nw dtype [duckdb] | Nullable | Meaning | Source |
|---|---|---|---|---|
| `year` | `Int16` [smallint] | no | As in oews_national | `oe_data.year` |
| `geo_type` | `String` [varchar], typed `GeoType` | no | `national` / `state` / `metro` / `nonmetro` (section 5) | `oe_series.areatype_code` + `area_code` |
| `geo_area` | `String` | no | The 7-char BLS area_code, verbatim and unique across all 583 areas. geo_type is a function of it | `oe_series.area_code` |
| `geo_name` | `String` | no | `National`, `California`, `Abilene, TX`, `North Northeastern Ohio nonmetropolitan area (noncontiguous)` | `oe_area.area_name` |
| `occupation_code` | `String` | no | As in oews_national | `oe_series` |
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

## 4. datatype_code -> column (private `_MEASURES: Final[Mapping[str, OewsMeasure]]` in `_oews.py`, the only place 01-17 are spelled out)

| Code | BLS datatype | Column | national | geo |
|---|---|---|:-:|:-:|
| 01 | Employment | `employment` (cast Int64) | x | x |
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

Top-code flag code sets: hourly = `{03, 06, 07, 08, 09, 10}`, annual = `{04, 11, 12, 13, 14, 15}`, derived from `_MEASURES`
(the `hourly_*` / `annual_*` columns) rather than spelled out again. The build asserts
`collect_schema() == OEWS_SCHEMAS[t]`, which keeps `_MEASURES` and `OEWS_SCHEMAS` from drifting apart.

## 5. geo_type and geo_area

The rule is a nested `nw.when` chain (`_GEO_TYPES`, folded) whose last `when` has **no `otherwise`**. An unknown areatype
therefore gets no value, and the NOT NULL on `geo_type` fails the insert instead of the code guessing.

| areatype_code | Condition | geo_type | geo_area example |
|---|---|---|---|
| `N` | | `national` | `0000000` |
| `S` | | `state` | `0600000` = FIPS + `00000` |
| `M` | `area_code` starts with `00` | `metro` | `0010180` = `00` + CBSA `10180` |
| `M` | otherwise | `nonmetro` | `0100001` (FIPS + `0000X`), `4900010`, `3900002` |

- **Correction to the brief.** "nonmetro = name ends in 'nonmetropolitan area'" is wrong for `3900002`, "North Northeastern Ohio
  nonmetropolitan area (noncontiguous)". The `00` prefix gives exactly 393 metros and 135 nonmetros, and no state FIPS is `00`.
  The cross-check `area_name contains 'nonmetropolitan area'` agrees on all 528 M areas. It runs in tests, not in the build.
- `GeoType = Literal["national", "state", "metro", "nonmetro"]`. There is no `county`, because OEWS publishes no county level.
- Census joins: CBSA = `substr(geo_area, 3)` for metros, and state FIPS = `substr(geo_area, 1, 2)` for states and nonmetros. A
  metro's state is deliberately not carried: BLS records only a "primary state", so a state filter on it would silently drop
  multi-state CBSAs. `geo_name` already spells every state out (`New York-Newark-Jersey City, NY-NJ`).

## 6. Metadata flow

| Metadata | Where it goes |
|---|---|
| Names (industry, sector, occupation, area) | Denormalised into each row by **left joins after the pivot**, on at most 237k rows. A code missing from its mapping table gives a null name, which fails the NOT NULL insert (Constraint Error) instead of dropping the row. Each year keeps the label vintage it was built with. `selectable`, `sort_sequence` and `occupation_description` stay in `bls.raw` |
| Hierarchy | `industry_level`, `occupation_level` = raw `display_level` (Int8), unchanged: ordered, honest, no relabelling. Parent = `sector_code`/`sector_name` (national only) |
| Datatypes | Pivoted to columns via `_MEASURES` (section 4) |
| Series footnotes 1, 2, 3 | Constant per datatype (1 on 01; 2 on 04, 11-15; 3 on 02, 05), so they are not stored per row. Their meaning is written in the docstring under `OEWS_SCHEMAS` and in the V2 `--` comments. `comment on` is not possible: DuckLake rejects it for nested-schema tables ("Too many qualifications found") |
| Obs footnote 5 (top-coded) | `hourly_wages_top_coded`, `annual_wages_top_coded`. Matched with `str.contains("5", literal=True)` and not `== "5"`, so a multi-code value still matches. Two flags are needed, not one: 4 annual-only keys (fn 4 hourly) have only annual p90 top-coded |
| Obs footnotes 4, 8 | Dropped. They only explain why a value is null, and the null pattern shows that (section 7) |
| Release (`2025A01`, "May 2025"), period `A01`, seasonal `U` | Dropped. `year` carries the release, and OEWS always refers to May |
| Lineage | `dd_extracted_at`, `dd_src_modified_at` from `oe_data_1_alldata`, `.max()` per key in the pivot group_by, so every lake layer ends with the same pair. No `dd_built_at`: DuckLake snapshots record the write |

## 7. Null policy

- **Nullable: the measure columns only** (15 national, 17 geo). A null always means "BLS published no number for this cell". Nothing is filled
  or imputed: there is no 0 for a suppressed value, no cap for a top-coded value (16 genuine published values sit exactly at 115.00 / 239,200), no 1.0
  location quotient for the nation, and no annual = hourly x 2,080.
- **Everything else is NOT NULL**, and DuckLake enforces it through the V2 DDL: keys, names, levels, geo columns, flags and lineage. The flags are
  `fill_null(False)` at row level before `.any()`, because DuckDB's `bool_or` over all-null input returns NULL.
- How to read a null, without any status columns (the footnote-8 blocks and footnote-4 basis are constant per key, verified):

| Pattern in a row | Cause | Keys (May 2025) |
|---|---|---:|
| `employment`, `employment_rse_pct` (and 16, 17) null | fn 8, employment not released | 13,419 |
| all 13 wage columns null incl. `mean_wage_rse_pct`, flags false | fn 8, wages not released | 3,938 |
| all 6 `hourly_*` null, annual present | fn 4, annual-only occupation | 15,873 |
| all 6 `annual_*` null, hourly present | fn 4, hourly-only occupation | 618 |
| some `hourly_*` / `annual_*` null with that unit's flag true | fn 5, at or above the cap | 374 |
| `employment_per_1000_jobs`, `location_quotient` null and `geo_type = 'national'` | not produced nationally | 1,104 |

The footnotes explain all 191,336 raw null values, and no raw value is null without one.

## 8. V2 migration and the write

`incubator/V2__bls_data_oews.sql` creates the schema and declares both tables. It uses lowercase SQL, is sqlfluff-clean, and has
`not null` on every non-measure column. It has no PK, UNIQUE or CHECK, because DuckLake raises NotImplemented on them. The conftest
`lake` fixture picks it up automatically.

```sql
-- Where `dd-clean bls build` writes the friendly OEWS tables. Declared here, not created by the
-- build, so DuckLake enforces NOT NULL and keeps earlier years: each build replaces only the
-- years it read. Column meanings: dd_clean.bls.OEWS_SCHEMAS. Measures are the only nullable
-- columns; a null means BLS published no number.
create schema if not exists lake.bls.data;

create table lake.bls.data.oews_national (
    year smallint not null,
    industry_code varchar not null,
    industry_name varchar not null,
    industry_level tinyint not null,
    sector_code varchar not null,
    sector_name varchar not null,
    occupation_code varchar not null,
    occupation_name varchar not null,
    occupation_level tinyint not null,
    employment bigint,             -- 01, excludes self-employed
    employment_rse_pct double,     -- 02
    hourly_mean_wage double,       -- 03
    hourly_p10_wage double,        -- 06
    hourly_p25_wage double,        -- 07
    hourly_median_wage double,     -- 08
    hourly_p75_wage double,        -- 09
    hourly_p90_wage double,        -- 10
    annual_mean_wage double,       -- 04, hourly x 2080 where hourly exists
    annual_p10_wage double,        -- 11
    annual_p25_wage double,        -- 12
    annual_median_wage double,     -- 13
    annual_p75_wage double,        -- 14
    annual_p90_wage double,        -- 15
    mean_wage_rse_pct double,      -- 05
    hourly_wages_top_coded boolean not null,
    annual_wages_top_coded boolean not null,
    dd_extracted_at timestamptz not null,
    dd_src_modified_at timestamptz not null
);

create table lake.bls.data.oews_geo (
    year smallint not null,
    geo_type varchar not null,     -- national | state | metro | nonmetro
    geo_area varchar not null,     -- BLS 7-char area_code
    geo_name varchar not null,
    occupation_code varchar not null,
    occupation_name varchar not null,
    occupation_level tinyint not null,
    employment bigint,
    employment_rse_pct double,
    employment_per_1000_jobs double,  -- 16, null on national rows
    location_quotient double,         -- 17, null on national rows
    hourly_mean_wage double,
    hourly_p10_wage double,
    hourly_p25_wage double,
    hourly_median_wage double,
    hourly_p75_wage double,
    hourly_p90_wage double,
    annual_mean_wage double,
    annual_p10_wage double,
    annual_p25_wage double,
    annual_median_wage double,
    annual_p75_wage double,
    annual_p90_wage double,
    mean_wage_rse_pct double,
    hourly_wages_top_coded boolean not null,
    annual_wages_top_coded boolean not null,
    dd_extracted_at timestamptz not null,
    dd_src_modified_at timestamptz not null
);
```

`write_oews(con, t, lf)` takes a connection from `open_lake(mode="write")` and the frame to write (normally `build_oews(con, t)`):

1. `lf` is checked against `OEWS_SCHEMAS[t]` before anything runs, then `con.register("oews_build", lf.to_native())` and
   `create or replace temp table oews_stage as from oews_build`.
   The 6M-row pipeline runs **once**, before the lake transaction. This has to happen outside the transaction, because DuckDB lets one
   transaction write to only one attached database.
2. `scan(con, "oews_stage", OEWS_SCHEMAS[t])` checks the staged schema. Two one-row `collect`s give the row count and the
   number of distinct keys (`_KEYS[t]`), which must be equal: DuckLake cannot enforce UNIQUE, and a duplicate key in a mapping
   table would fan the left joins out into rows that pass every other check. A mismatch raises `ValueError` before the lake
   transaction opens.
3. **Reconciliation: the pivot lost nothing.** Two small collects, one row per year each: on the stage,
   `group_by(year).agg(col(measures).count())` summed across the measures (the non-null measure cells); on `bls.raw`,
   `oe_series` filtered by `_SERIES[t]`, inner-joined to `oe_data_1_alldata` rows whose `value` is not null, `group_by(year).agg(len())`.
   They must be equal, else `ValueError` with both `(year, count)` lists, before the lake transaction opens. It catches what no
   other check sees: a second observation of one key and datatype in a year (merged by `max`) and a datatype missing from
   `_MEASURES` (left behind). The raw side re-reads the 6M-row join once more, but only to count it. May 2025: 1,960,686
   national and 3,887,998 geo values, equal on both sides. Being a count, it cannot see a value in the wrong column (two
   `_MEASURES` entries swapped); a test pins every entry instead (section 10).
4. `begin; delete from lake.bls.data.<t> where year in (select year from oews_stage); insert into lake.bls.data.<t> by name from oews_stage;`
   then `commit` only if the insert wrote every staged row (otherwise roll back and raise `ValueError`).
   Any error rolls back, so the previous version stays. The result is one DuckLake snapshot, so readers never see a half-written year.
   Re-runs are idempotent, and years that are no longer in `bls.raw` survive.
5. Drop the stage, unregister, and return the row count.

There are two sources of truth (V2 DDL and `OEWS_SCHEMAS`). One test keeps them in sync: on a hatched, empty test lake,
`scan_data(con, t)` must succeed (exact names, order and dtypes), and `duckdb_columns().is_nullable` must be true exactly for the
measure columns. Every later schema change ships as V3+.

## 9. Pipeline shape (`build_oews(con, t) -> LakeFrame`, lazy: it only reads the catalog)

1. **Series first.** `scan_raw(con, "oe.series")` is filtered to `areatype_code == "N"` (national, 2,017,155 series) or
   `industry_code == "000000"` (geo, 4,023,375 series): private `_SERIES[t]`, the filter and the pivot keys, shared with
   the reconciliation in `write_oews`. It then selects `series_id`, `datatype_code` and the key columns
   (national: `industry_code, sector_code, occupation_code`; geo: `areatype_code, area_code, occupation_code`). Filtering before the
   join lets DuckDB push the predicate into the parquet scan. The series lineage columns are never selected, so the join cannot collide on them.
2. **Join the data.** `scan_raw(con, "oe.data.1.AllData")` selects `series_id, year, value, footnote_codes, dd_extracted_at, dd_src_modified_at`,
   and is **inner**-joined to the filtered series on `series_id`. Every data series_id exists in `oe_series`. series_id encodes the key plus
   the datatype, so a key has at most one value per datatype.
3. **Row-level flags.** `with_columns` adds `hourly_wages_top_coded = (footnote_codes.str.contains("5", literal=True) & datatype_code.is_in(HOURLY)).fill_null(False)`,
   and the same for annual.
4. **Pivot: the only step of the build that touches about 6M rows** (`write_oews`'s reconciliation re-reads the join, but only to count it, section 8). `group_by(year, *keys).agg(...)` with one
   `nw.when(nw.col("datatype_code") == code).then(nw.col("value")).max().alias(column)` per `_MEASURES` entry (15 for national: 16 and 17 are left out),
   the two flags `.any()`, and both lineage columns `.max()`, then `employment.cast(nw.Int64)` (DuckDB `max` over the
   Float64 `value` gives Float64). Output: at most 237k rows. DuckDB runs it as one `GROUP BY` with
   `max(CASE WHEN datatype_code = '01' THEN value END)` per measure: one pass over the joined rows, no second scan, no cross join.
5. **Labels.** Left joins on the wide frame. National: `oe_industry` (name, display_level), `oe_sector` (name), `oe_occupation` (name, display_level).
   Geo: `oe_area` on `(areatype_code, area_code)` for `area_name` (its key: an area whose series disagree on its areatype gets
   no name and fails the insert), and `oe_occupation`. Each mapping frame selects only its key and the needed columns before the join.
6. **Derive and shape.** Geo adds `geo_type` with the when chain from section 5. Then rename (`area_code` -> `geo_area`, `display_level` -> `*_level`, ...),
   `select` in `OEWS_SCHEMAS[t]` order without casts (so step 7 compares real dtypes), and `sort` by
   the key (`_KEYS[t]`).
7. Check `collect_schema() == OEWS_SCHEMAS[t]` (catalog only) and raise `ValueError` on drift.

Nothing leaves DuckDB. `build_oews` never executes anything. `write_oews` materialises the result into a DuckDB temp table and
collects a few rows of counts (section 8). Tests `collect` the small seeded results.

## 10. Public API and layout

`dd_clean.bls` keeps every current export (`LINEAGE_DTYPE, OEWS_FILES, RAW_SCHEMAS, LakeFrame, OewsFile, collect, open_lake, scan_raw`) and adds:

| Name | Signature / type |
|---|---|
| `OewsTable` | `type OewsTable = Literal["oews_national", "oews_geo"]` |
| `OEWS_TABLES` | `Final[tuple[OewsTable, ...]] = ("oews_national", "oews_geo")` |
| `GeoType` | `type GeoType = Literal["national", "state", "metro", "nonmetro"]` |
| `OewsMeasure` | `type OewsMeasure = Literal[...]`, the 17 measure column names |
| `BLS_DATA` | `Final = "bls.data"`, mirroring `dd_scrape`'s `BLS_RAW` |
| `OEWS_SCHEMAS` | `Final[Mapping[OewsTable, nw.Schema]]`, written out literally. Its docstring holds every column's meaning, the series footnotes and the 2025 caps |
| `build_oews` | `(con: duckdb.DuckDBPyConnection, table: OewsTable) -> LakeFrame` |
| `write_oews` | `(con: duckdb.DuckDBPyConnection, table: OewsTable, lf: LakeFrame) -> int` (rows written) |
| `scan_data` | `(con: duckdb.DuckDBPyConnection, table: OewsTable) -> LakeFrame`, checked against `OEWS_SCHEMAS[table]` |

Changed: `open_lake(*, mode: Literal["read", "write"] = "read")`. `"write"` attaches without `read_only`, and both modes pin the session to UTC.

```
incubator/V2__bls_data_oews.sql   schema + both tables (section 8)
packages/dd_clean/src/dd_clean/
  bls/_raw.py     open_lake(mode=); check_schema(lf, expected, what), the one schema comparison;
                  scan(con, table, expected) -> LakeFrame, the generalised scan_raw body (the only nw.from_native
                  site, under the pyrefly sub-config); scan_raw = scan(..., RAW_SCHEMAS[name])
  bls/_oews.py    OewsTable, OEWS_TABLES, GeoType, OewsMeasure, BLS_DATA, OEWS_SCHEMAS, private _MEASURES / _HOURLY /
                  _ANNUAL / _GEO_TYPES / _KEYS / _SERIES, build_oews, write_oews, scan_data. Only uses the LakeFrame alias.
  bls/__init__.py re-exports (scan and check_schema stay unexported)
  cli.py          + `dd-clean bls build [TABLES...]` (default OEWS_TABLES): opens the lake with mode="write", logs
                  "lake.bls.data.oews_national  134,477 rows", and for oews_geo one more line per year and geo_type
                  ("lake.bls.data.oews_geo  2025 metro  150,023 rows"). A failed table is logged, the rest still run, exit 1
packages/dd_clean/tests/test_clean_oews.py
```

Tests extend the conftest seed with keys for national (a detailed industry and the `000000` row), a state, a territory, a metro,
a regular nonmetro and `3900002` "(noncontiguous)", plus fn 4 (an annual-only key with only annual p90 top-coded), fn 5 and fn 8 rows.
Two All Occupations keys, the nation's and California's, carry every datatype (15 and 17) with their real May 2025 values, no
two equal.
They assert:

- `build_oews` matches `OEWS_SCHEMAS`.
- V2 parity, as described in section 8.
- Every `_MEASURES` entry lands in its column: on the two fully published keys each measure column is spelled out against
  its real value, so swapping any two entries fails a test (the reconciliation, which only counts, would not notice).
- Pivoted values land in their columns elsewhere too (a detailed industry, the `3900002` nonmetro, a top-coded null with
  its flag, a fn-4 annual-only key, a footnote-8 null), Int64 employment, and no other cell is filled.
- geo_type for every seeded area, plus the name-contains cross-check.
- Flag semantics, including the 4-key annual-only case.
- National geo rows equal oews_national where `industry_code = '000000'` on the shared columns.
- `write_oews` is idempotent, and a row from another year survives.
- A missing mapping row (or an area under another areatype than its series) makes the insert fail with
  `duckdb.ConstraintException`, and a duplicate mapping key makes `write_oews` raise `ValueError`; either way the previous
  rows stay.
- The reconciliation passes on the seed, and a tampered `bls.raw` (a second observation of one key, a datatype outside
  `_MEASURES`) makes `write_oews` raise `ValueError` with both counts, keeping the previous rows.
- `dd-clean bls build` logs each table's rows and oews_geo's rows per geo_type.

## 11. Deliberately not done

- **Per-measure `_status` columns, and the `*_released` / `wage_basis` columns**: the null pattern plus the two flags already tell the cause (section 7).
- **oews_geo as a 370k superset with every national industry**: it would double-count, and national detail belongs to oews_national.
- **Industry, sector or state columns in oews_geo**: they would be constant, or a lossy primary state.
- **Rewriting codes** (hyphenated SOC, a mixed-format geo_area, Literal level labels): these break joins back to `bls.raw` and mislabel 999101/201/301 and the 5/6-digit levels.
- **Build-time gates** (same fetch run across the 11 tables, `oe_datatype` vs `_MEASURES` equality, period/seasonal/release asserts, a footnote whitelist, pre-pivot uniqueness): both judges rejected them, and reconciliation counts with them. Two exceptions run on the staged (at most 237k-row) result in `write_oews`: the key-uniqueness check, which guards the only silent corruption the label joins can produce, and, added after the judges, the one per-year value reconciliation (section 8), which guards the only silent loss the pivot can produce. So a new BLS datatype, or a second period in a year (merged by `max`), now fails the build loudly instead of being ignored. Neither occurs in OEWS today; the fix for either is a `_MEASURES` / V3 change, or a period filter.
- **A whole-number guard before the employment Int64 cast**: 0 non-whole values today, and DuckDB rounds silently, so if BLS ever publishes fractional employment it would be rounded without notice.
- **Int64 annual wages**: all money stays Float64, so there is one dtype and no migration the day cents appear.
- **`dd_cleaned_at`, a stored release description, and a frozen footnote-text table**: DuckLake snapshots and `year` cover the first two. The 2025 caps live in the docstring.
- **Mapping or dimension tables in `bls.data`, and `comment on`**: names are inlined, and DuckLake rejects comments on nested-schema tables.
- **Extending `dd-clean bls describe` to `bls.data`**: `scan_data` makes it a small follow-up.
