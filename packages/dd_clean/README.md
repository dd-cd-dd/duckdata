# dd-clean

Builds friendly, analysis-ready tables from the lake's raw tables: `lake.data.<source>.<dataset>.<table>` from
`lake.raw.<source>.<dataset>.<table>`. For BLS it reads `lake.raw.bls` (landed by `dd-scrape`, one schema per dataset
and one table per BLS file: `lake.raw.bls.oews.series`, `lake.raw.bls.oews.data_1_alldata`, ...) and writes
`lake.data.bls` (`lake.data.bls.oews.national`, `lake.data.bls.oews.geo`, `lake.data.bls.ces.monthly`,
`lake.data.bls.ces.annual`). A built table is named `<dataset>.<table>` on the CLI and in Python (`oews.national`),
which is its path under `lake.data.bls`; a raw table is named by its BLS file (`oe.series`), as `dd-scrape` fetches
it. All wrangling is [narwhals](https://narwhals-dev.github.io/narwhals/) over
DuckDB relations: every expression compiles to SQL that runs inside DuckDB over the DuckLake's parquet files, so the
six-million-row `lake.raw.bls.oews.series` and `data_1_alldata` never pass through Python. Run it from the repo root: the lake is
`duckdata.LAKE` (`ducklake:sqlite:duckdata/catalog.sqlite`), relative to the working directory, must be migrated
(`incubate migrate`, which runs `incubator/V7__data_bls_oews.sql`, `V8__data_bls_ces.sql` and `V9__data_bls_qcew.sql`) and must already hold the raw tables (`just seed`).

## Tables (`lake.data.bls`)

| Table | Grain | Key | Rows, May 2011 to May 2025 | Rows, May 2025 |
|---|---|---|---:|---:|
| `oews.national` | year x industry (444) x occupation, national | `(year, industry_code, occupation_code)` | 2,535,086 | 173,866 |
| `oews.geo` | year x area x occupation, cross-industry only | `(year, geo_area, occupation_code)` | 3,649,005 | 237,514 |

Both carry the occupation code, name and BLS display level, the OEWS measures as typed columns (`employment`,
`hourly_median_wage`, `annual_p90_wage`, ...), two top-code flags and the three lineage columns `dd_effective_date`,
`dd_as_at_date` and `dd_sourced_at` (see "Lineage" under Behaviour).
`oews.national` adds the industry (code, name, level) and its sector; `oews.geo` adds `geo_type` (`national`, `state`,
`metro`, `metro_division` through 2017, `nonmetro`), `geo_area` (the BLS 7-character `area_code`), `geo_name`, and the two area-relative measures
`employment_per_1000_jobs` and `location_quotient`. Every column is described in
`docs/knowledge-base/bls/oews/oews_clean_data_dictionary.md`; the design and its reasons are in
`docs/knowledge-base/bls/oews/clean_tables.md`.

The CES (national) tables, from the `ce` files:

| Table | Grain | Key | Rows, 2026-11-06 upload |
|---|---|---|---:|
| `ces.monthly` | month x industry (850) x seasonal adjustment, 1939-01 on | `(date, industry_code, seasonally_adjusted)` | 808,868 |
| `ces.annual` | year x industry: BLS's own annual averages, not seasonally adjusted | `(year, industry_code)` | 33,152 |

Both carry the CES industry (code, name, BLS display level), its supersector, BLS's free-text `naics_code`, 27 measures
as typed columns and the three lineage columns. The measures are jobs (`employment`, `women_employment`,
`production_employment`), then hours, earnings, aggregates and indexes for all employees (`avg_weekly_hours`,
`avg_hourly_earnings`, `aggregate_weekly_payrolls`, ...) and the same twelve for production and nonsupervisory
employees (`production_avg_weekly_hours`, ...). What BLS publishes in thousands is stored whole, as `bigint`:
`employment` is jobs, as in `oews.*`. `ces.monthly` adds `date` (the first of the month), `seasonally_adjusted` and
`preliminary`. Every column is described in `docs/knowledge-base/bls/ces/ces_clean_data_dictionary.md`; the design and
its reasons are in `docs/knowledge-base/bls/ces/clean_tables.md`.

## Querying the tables

Figures are from the May 2025 release.

- **Pick one `geo_type` before summing `oews.geo`.** The types nest, so All Occupations summed over the whole table
  counts every job several times: the nation's 155,495,730 is the `national` row alone.
- **Totals are rows, not sums.** `occupation_code = '000000'` is All Occupations and `industry_code = '000000'` is
  cross-industry: read them, don't add them up.
- **Partitions that add to the total** (to within BLS rounding). Occupations: `occupation_level = 3` (detailed), or
  `occupation_level = 0 and occupation_code <> '000000'` (the 22 major groups). Industries: `industry_level = 1`
  (private + government), `industry_level = 2 and industry_code not in ('999101', '999201', '999301')` (sectors), or
  `industry_level = 3`. Every level is described in `docs/knowledge-base/bls/oews/oews_clean_data_dictionary.md`. Suppressed cells are
  absent or null, so detail can fall short of the published total (Registered Nurses across sectors: 3,379,300 vs
  3,379,720).
- **A detailed occupation's major group** is `left(occupation_code, 2) || '0000'` (all 830 detailed codes). Minor and
  broad parents are not always published.
- **The nation is in both tables.** `oews.geo` where `geo_type = 'national'` is `oews.national` where
  `industry_code = '000000'` (all 1,394 rows identical), so a state-to-nation ratio is a self-join of `oews.geo` on
  `(year, occupation_code)`.
- **States and areas.** The 54 states include DC, Guam (`6600000`), Puerto Rico (`7200000`) and the Virgin Islands
  (`7800000`); `geo_type = 'state' and geo_area < '6000000'` keeps the 50 states and DC. Metro and nonmetro areas add
  up to neither a state nor the nation (150,764,350 vs 155,495,730 jobs). A metro's CBSA is `substr(geo_area, 3)` and
  it has no state code (`substr(geo_area, 1, 2)` is `'00'`); its states are the postal codes at the end of `geo_name`
  (`New York-Newark-Jersey City, NY-NJ`), while `lake.raw.bls.oews.area.state_code` is only its primary state
  (`docs/knowledge-base/bls/oews/clean_tables.md` section 3).
- **Ranking by pay.** A wage that is null while its unit's flag is true is top-coded (BLS footnote 5), so rank it first:
  `order by (annual_median_wage is null and annual_wages_top_coded) desc, annual_median_wage desc nulls last`. Plain
  `desc nulls last` puts, for example, Texas's Pediatric Surgeons at the bottom. Ordering by the flag alone is wrong
  too: p75 or p90 can set the flag while the median is published (Wisconsin's Orthopedic Surgeons, `291242`, a 572,060
  median).
- **Unpivot after `collect`.** narwhals' DuckDB `unpivot` runs on the default connection and cannot see `open_lake`'s
  relation (`InvalidInputException: ... not suitable for replacement scan`).

For the CES tables (figures from the 2026-11-06 upload; more in `docs/knowledge-base/bls/ces/clean_tables.md` section 5):

- **Always filter `seasonally_adjusted` in `ces.monthly`.** Adjusted and unadjusted are two estimates of the same
  jobs, so a sum or average across them double-counts. `true` for month-to-month change, `false` for levels compared
  with `ces.annual` or `oews.*`.
- **Totals are rows, not sums**, here too: `industry_code = '00000000'` is total nonfarm, `'05000000'` total private.
- **Only `industry_level = 2` adds up.** The 11 supersector totals sum to total nonfarm exactly, in every month and
  both adjustments. Every other level is partial or overlapping, so never `sum(employment)` without that filter.
- **Only job counts add across industries.** Hours, earnings and indexes are averages or ratios: read the aggregate
  industry's own row.
- **The latest month is thin and `preliminary`.** October 2026 has 350 rows against 1,692 for September, so
  `where date = (select max(date) ...)` keeps a fifth of the industries. `preliminary` rows are revised in the next
  two releases.
- **One vintage.** Each build replaces the whole table from one BLS upload (`dd_as_at_date`), and BLS revises
  history every month and at the February benchmark: a number can differ after the next build.
- **Annual figures come from `ces.annual`**, not from averaging `ces.monthly`: BLS weights annual hours and earnings.
  It joins to unadjusted `ces.monthly` on `(year, industry_code)`.
- **`naics_code` is text, not a key**: `6211`, `3361,2,3`, `part 238`, or null for the 37 industries without one.
  `regexp_full_match(naics_code, '[0-9]+')` keeps the 703 with one plain code.
- **`order by` when order matters.** The files are clustered by `date`, so date filters prune, but rows come back in
  no promised order.

## CLI (run from the repo root)

```sh
uv run dd-clean bls describe                          # every raw OEWS and CES table: rows, then each column and its dtype
uv run dd-clean bls describe oe.series ce.industry    # just these (BLS file names, as dd-scrape fetches them)
uv run dd-clean bls build                             # build and write the four OEWS and CES tables of lake.data.bls
uv run dd-clean bls build oews.geo ces.monthly        # just these
uv run dd-clean bls describe qcew.qtrly_singlefile    # a raw QCEW table (never part of a bare describe)
uv run dd-clean bls build qcew.quarterly qcew.annual  # the QCEW tables, by name only (the QCEW section below)
```

`describe` prints one line per table (`lake.raw.bls.oews.series  6,023,970 rows  series_id String, ...`); `build` prints
each table's rows per year, and for `oews.geo` per year and geo_type (`lake.data.bls.oews.geo 2025 metro  150,023
rows`). Results go to stdout, so they pipe. A table that fails is logged to stderr through
[loguru](https://loguru.readthedocs.io/) and the rest still run; the exit status is 1 if any failed. Building
the two OEWS tables, all 15 years, takes about 30 s and 1.2 GB peak RSS; on the 2026-11-06 CES upload (8.4 million
observations), building the two CES tables takes about 3 s and 1.5 GB (16 cores, warm cache; `ces.monthly` alone 2.3 s
and 1.5 GB, `ces.annual` 1.3 s and 0.4 GB).

## Python

```python
import narwhals as nw

from dd_clean.bls import (
    OEWS_FILES,
    OEWS_TABLES,
    build_ces,
    build_oews,
    collect,
    oews_years,
    scan,
    write_ces,
    write_oews,
)
from duckdata import open_lake

with open_lake() as con:  # in-memory DuckDB, the lake attached read-only as `lake`, session time zone UTC
    geo = scan(con, *OEWS_TABLES["oews.geo"])  # a LakeFrame: lazy, over DuckDB, schema verified
    collect(geo.filter(nw.col("geo_type") == "metro").select(nw.len()))  # pl.DataFrame: only this leaves DuckDB
    scan(con, *OEWS_FILES["oe.series"])  # raw tables open the same way, by BLS file name

with open_lake("write") as con:
    for year in oews_years(con):  # one workbook, one year of the table, per build
        write_oews(con, "oews.national", year, build_oews(con, "oews.national", year))
    write_ces(con, "ces.monthly", build_ces(con, "ces.monthly"))
```

| Module | Holds |
|---|---|
| `dd_clean/_lake.py` | `LakeFrame`; `scan(con, table, schema)`, any table as a lazy frame, refusing schema drift; `collect(lf)`, a `pl.DataFrame` |
| `dd_clean/bls/_oews.py` | `OEWS_FILES` and `OEWS_TABLES`, each raw file's and built table's `Table(name, schema)` for `scan(con, *table)`, the name being its full path (`dd_scrape.bls.bls_table` for a raw file, `duckdata.table("data", "bls.oews", ...)` for a built table); `oews_years(con)`, the years `lake.raw.bls.oews` holds a workbook for (through `duckdata.tables`); `build_oews(con, table, year)`; `oews_checks(con, table, year, built)`; `write_oews(con, table, year, built)` |
| `dd_clean/bls/_ces.py` | `CES_FILES` and `CES_TABLES`, the same for CES; `CES_MEASURES` (column -> data type code), `CES_COUNTS` (the columns stored x 1,000) and `CES_NULLABLE`; `build_ces(con, table)`; `ces_checks(con, table, built)`; `write_ces(con, table, built)` |
| `dd_clean/bls/_qcew.py` | `QCEW_FILES` and `QCEW_TABLES`; `qcew_years(con, table)`; `build_qcew(con, table, year)`; `qcew_checks(con, table, year, built)`; `write_qcew(con, table, year, built)` (the QCEW section below) |
| `dd_clean/cli.py` | The cyclopts entrypoint |

## Behaviour

- **Lazy until staged.** The builds are narwhals expressions over DuckDB relations, so they compile to SQL that streams
  over the lake's parquet files. Each observation's key is sliced out of its `series_id`, so the 6M-row `lake.raw.bls.oews.series` is
  never joined (it is read once, for the 444-row industry -> sector map).
- **Verified schemas.** `scan` raises `ValueError` unless the table is exactly the schema of its `OEWS_FILES` or
  `OEWS_TABLES` entry, column order included, naming the columns that differ.
- **Stage once, check, swap.** `write_oews` runs the build once into a temp table (`oews_national_stage`: the table name with `_` for its dot) and runs `oews_checks` on it, four
  `assert`s:

  | Check | Invariant |
  |---|---|
  | `unique_key` | One row per key (year x industry x occupation, year x area x occupation). DuckLake has no UNIQUE, and a duplicate key in a mapping table would repeat rows |
  | `labels_found` | Only measures are null: no code missing from its mapping table, no industry under two sectors, no unknown areatype |
  | `effective_matches_period` | Every `dd_effective_date` is the first of April of `year + 1`: the scheduled release month of that May's estimates |
  | `rows_reconcile` | The year holds exactly the keys of its workbook's rows, and the rows of one key agree on every name and value: the merge picked from nothing |

  A failed check raises `AssertionError` naming the check, with up to five offending rows as JSON lines (so never run
  the build under `python -O`); an empty build is refused too, with `ValueError`. Stage, checks and swap are one
  `duckdata.transaction`, which replaces the years the build holds: re-runs are idempotent, other years stay, and any
  failure keeps the previous rows and rolls the stage back with them.
- **CES: the same, replaced whole.** `build_ces` slices each observation's key out of its `series_id` (`lake.raw.bls.ces.series` is
  never read), keeps the 27 measure data types, pivots them and left-joins the 850-row industry and 22-row supersector
  labels. `write_ces` stages, runs `ces_checks` and swaps in one transaction like `write_oews`, but deletes every row
  of the table first: each BLS upload restates every series, so rows kept from an earlier build would mix vintages.
  A period that is not a month (`S01`) fails the date parse, so the build raises instead of filing it under one.
  `unique_key` and `labels_found` (only `naics_code` and the measures other than `employment` are null; an unknown
  seasonal code also fails it) are as above, `values_reconcile` holds each year to as many non-null measure cells as
  `lake.raw.bls.ces` publishes values for the table's series (the pivot merged or dropped nothing),
  `effective_matches_period` asserts every `dd_effective_date` is the first of the month after
  `date` (`ces.monthly`) or the first of January of `year + 1` (`ces.annual`), and `ces_checks` adds three of its own,
  on the table's raw observations:

  | Check | Invariant |
  |---|---|
  | `counts_whole` | Every raw value of the nine data types BLS publishes in thousands is a whole number once multiplied by 1,000, so the `bigint` columns lose nothing |
  | `one_vintage` | Every observation has the same `dd_as_at_date`: the table is one BLS upload, down to each measure of a row |
  | `annual_unadjusted` | `ces.annual` only: every annual average is of a not seasonally adjusted series, which is what the table's rows are read as |
- **Two sources of truth, one test.** `incubator/V7__data_bls_oews.sql` and the `OEWS_TABLES` schemas must agree on names, order,
  dtypes and nullability; a test checks them on a freshly hatched lake. The same holds for `V8__data_bls_ces.sql` and
  `CES_TABLES`, and for `V9__data_bls_qcew.sql` and `QCEW_TABLES`.
- **Lineage.** Every built table ends with `dd_effective_date` (`date`), `dd_as_at_date` and `dd_sourced_at` (both
  `timestamptz`), never null: `duckdata.LINEAGE` names them and each schema ends with `LINEAGE_SCHEMA`
  (`docs/dev/ARCHITECTURE.md`, "Lineage"). They come from the fact rows only: the joined label tables (CES industry
  and supersector, QCEW titles) contribute none, so a title re-upload cannot mask the data's vintage. A build that
  merges raw rows takes the `max` of each (OEWS, CES); a row-preserving one carries them through (QCEW).
  `dd_sourced_at` is the fetch run's start, never the build's clock.

  | Table | `dd_effective_date` | Example |
  |---|---|---|
  | `oews.national`, `oews.geo` | April 1 of `year + 1` | 2024 -> `2025-04-01` |
  | `ces.monthly` | `date` + 1 month | `2026-10-01` -> `2026-11-01` |
  | `ces.annual` | January 1 of `year + 1` | 2025 -> `2026-01-01` |
  | `qcew.quarterly` | Q1 -> August, Q2 -> December, Q3 -> March of `year + 1`, Q4 -> June of `year + 1` | 2026 Q1 -> `2026-08-01` |
  | `qcew.annual` | June 1 of `year + 1` | 2025 -> `2026-06-01` |
- **UTC.** DuckDB reports `timestamp with time zone` in the session's time zone; `duckdata.open_lake` pins it to `UTC`
  so `dd_as_at_date` and `dd_sourced_at` always read as `Datetime("us", "UTC")`.
- **No pyarrow.** narwhals' own `collect()` on DuckDB needs pyarrow, which is not a dependency; `collect` reads the
  relation's Arrow C stream straight into polars instead.

## QCEW (`qcew.quarterly`, `qcew.annual`)

Opt-in, as its fetch is: `uv run dd-scrape bls fetch --db qcew` (or `--year 2025`) lands the yearly files,
`incubator/V9__data_bls_qcew.sql` declares the tables, and `dd-clean bls build` builds them only when named.

| Table | Grain | Key | Rows, 2024 / 2025 |
|---|---|---|---:|
| `qcew.quarterly` | year x quarter x area x ownership x industry | `(year, quarter, area_code, ownership_code, industry_code)` | 14,455,966 / 13,321,548 |
| `qcew.annual` | year x area x ownership x industry: BLS's own annual averages | `(year, area_code, ownership_code, industry_code)` | 3,664,909 / 3,089,813 |

Both carry `area_type`, `area_code`, `area_name`, the ownership and industry (code and name), `industry_level`, BLS's
`agglvl_code`, whole-number measures (`establishments`, `employment_month1..3`, `total_wages`, `avg_weekly_wage`, ...;
`avg_establishments`, `avg_employment`, `avg_annual_pay` in the annual table) and the three lineage columns, carried
unchanged from the raw data row. Every column is
described in `docs/knowledge-base/bls/qcew/qcew_clean_data_dictionary.md`; the design, the rules and the measurements
are in `docs/knowledge-base/bls/qcew/clean_tables.md`.

Querying (figures are 2025 Q4, third month):

- **Every level is a row, and levels overlap.** `employment_month3` summed over the whole table is 4,875,271,155 jobs;
  the nation has 156,855,311. Fix one `area_type`, one ownership view and one `industry_level` first:
  `area_type = 'national' and ownership_code = '0' and industry_level = 'total'` is the nation's one row.
- **Totals are rows, not sums.** Suppressed detail is null, so wherever a child is suppressed the children fall short
  of their parent: read the total row. The nation is not exempt (607 `US000` rows are suppressed, all state- and
  local-government detail: local government is 15,126,088 jobs on its total row, 14,928,163 summed over `naics6`);
  only national private detail is complete. Only `establishments` adds up through suppression (from 2004).
- **A null is not a 0.** 58% of quarterly rows have null employment: BLS suppressed the cell. A null wage per job on a
  row with employment columns present means there were no jobs to divide by. `sum` skips nulls silently.
- **Ownership.** `'0'` is all ownerships and exists only at `industry_level = 'total'`; `'1'`, `'2'`, `'3'`, `'5'`
  (federal, state, local, private) add up to it where none of the four is suppressed (one is in 4.5% of county totals).
  All government is `ownership_code = '8'` (national and state totals only), not `industry_code = '92'`.
- **Areas.** `state` and `county` include Puerto Rico and the Virgin Islands (157,865,616 jobs);
  `left(area_code, 2) not in ('72', '78')` gives the national figure. `county` includes each state's
  `area_code like '%999'` "unknown" row, which the state total needs. `msa` joins `oews.geo` metros on
  `area_code = 'C' || substr(geo_area, 3, 4)`.
- **Annual questions go to `qcew.annual`**: four quarters can mix published and suppressed, and the current year has
  fewer than four and no annual row yet.

```python
from dd_clean.bls import build_qcew, qcew_years, write_qcew
from duckdata import open_lake

with open_lake("write") as con:
    for year in qcew_years(con, "qcew.quarterly"):  # the yearly files lake.raw.bls.qcew holds
        write_qcew(con, "qcew.quarterly", year, build_qcew(con, "qcew.quarterly", year))
```

- **One year at a time.** `build_qcew` reads one yearly file, lazily; `write_qcew` stages it, runs `qcew_checks` and
  replaces that year in one `duckdata.transaction`. A build holds at most one year (14.5M rows) whatever the history,
  re-runs are idempotent and other years stay.
- **Checks**, as `assert`s on the stage: `unique_key`; `labels_found` (only measures are null: every `agglvl_code` is in
  `QCEW_LEVELS` and every code has a title); `rows_reconcile` (one row per raw row that is a cell, and as many
  employment values as the yearly file publishes); `effective_matches_period` (every `dd_effective_date` is the first
  of the quarter's scheduled release month, or of June of `year + 1` in `qcew.annual`).
- **CLI.** `build` prints each year's rows as it lands (`lake.data.bls.qcew.quarterly 2025  13,321,548 rows`). A year
  that fails is logged and keeps its previous rows, the other years still run, and the table counts as failed.
- **Cost** (16 threads). Both tables for 2024-2025: 12 s into empty tables, 18 s replacing them, 7.8 GB peak RSS;
  `qcew.annual` alone 5 s and 2.3 GB. Time is linear in the years written (20 quarterly years, 288M rows, in 1 min
  55 s on copies of the 2024 file) and memory does not grow with the history. The memory is DuckDB staging and sorting
  a year in RAM because it may: its default limit is 80% of RAM, and past it the build spills to `.tmp/`. With
  `memory_limit = '2GB'` a quarterly year takes 13 s instead of 7 s at 2.5 GB.
- **Disk.** Replacing a year drops its parquet files whole, but DuckLake keeps them for time travel: every rebuild
  adds a full copy on disk (303 MB + 87 MB for the two years) until snapshots are expired with
  `ducklake_expire_snapshots` and `ducklake_cleanup_old_files`, which nothing in the repo runs yet
  (`docs/knowledge-base/bls/qcew/clean_tables.md` section 7).
- **Order.** A year is written in runs sorted by `QCEW_KEYS`, not as one sorted table: `ORDER BY` when order matters.

## Development

```sh
uv run pytest -q packages/dd_clean && just check
```
