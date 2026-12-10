# dd-clean

Builds friendly, analysis-ready tables from the lake's raw tables: `lake.data.<source>.<dataset>.<table>` from
`lake.raw.<source>.<dataset>.<table>`. For BLS it reads `lake.raw.bls` (landed by `dd-scrape`, one schema per dataset
and one table per BLS file: `lake.raw.bls.oews.series`, `lake.raw.bls.oews.data_1_alldata`, ...) and writes
`lake.data.bls` (`lake.data.bls.oews.state`, `lake.data.bls.oews.series`, `lake.data.bls.ces.monthly`, ...). A built
table is named `<dataset>.<table>` on the CLI and in Python (`oews.state`), which is its path under `lake.data.bls`; a
raw table is named by its BLS file (`oe.series`), as `dd-scrape` fetches it. The OEWS, CES, SAE and QCEW builds are
lazy [polars](https://pola.rs/): DuckDB only reads the lake, with the projection and row filter pushed into its scan,
and writes the result (`dd_clean/_polars.py`). `describe` and the FRED series metadata builds read the lake as
[narwhals](https://narwhals-dev.github.io/narwhals/) frames over DuckDB relations (`dd_clean/_lake.py`), so the rows
never pass through Python before the write. For FRED it reads `lake.raw.fred.series` and `lake.raw.fred.catalog`
(landed by `dd-scrape fred`) and writes the six tables of `lake.data.fred.series` (`observations`, `_series`,
`_releases`, `_categories`, `_sources`, `_fred_tags`), named `series.observations`, `series._series` and so on on the
CLI ([FRED](#fred-lakedatafredseries) below). For HMDA it reads the snapshot files of `lake.raw.ffiec.hmda` (landed by
`dd-scrape ffiec hmda fetch`) and writes the eight tables of `lake.data.ffiec.hmda`, named `hmda.loans` and so
on on the CLI ([HMDA](#hmda-lakedataffiechmda) below). Run it from the repo root: the lake is
`duckdata.LAKE` (`ducklake:postgres:`), must be migrated
(`incubate migrate`, which runs `incubator/V8__data_bls_ces.sql`, `V9__data_bls_qcew.sql`,
`V10__data_bls_oews_by_question.sql`, `V12__data_bls_ces_by_question.sql`, `V13__data_bls_sae_by_question.sql`,
`V14__data_bls_qcew_by_geography.sql`, `V18__data_fred_series.sql`, `V19__data_fred_series_metadata.sql` and
`V22__data_ffiec_hmda.sql`) and must already hold the raw tables (`just seed` for BLS,
`just refresh fred-catalog fred-series` for FRED, `dd-scrape ffiec hmda fetch` for HMDA).

## Tables (`lake.data.bls`)

| Table | Grain | Key | Rows, May 2011 to May 2025 (2026-05-15 release) | Rows, May 2025 |
|---|---|---|---:|---:|
| `oews.national_occupation` | year x occupation: the nation, all industries, all owners | `(year, occupation_code)` | 20,149 | 1,394 |
| `oews.national_industry` | year x industry x occupation: the nation, every industry level | `(year, naics_code, occupation_code)` | 2,229,923 | 152,332 |
| `oews.national_ownership` | year x industry x owner x occupation: the nation | `(year, naics_code, ownership, occupation_code)` | 285,014 | 20,140 |
| `oews.state` | year x state x occupation (50 states, DC, Guam, Puerto Rico, Virgin Islands) | `(year, state_fips, occupation_code)` | 559,114 | 37,408 |
| `oews.metro` | year x metropolitan area x occupation | `(year, metro_code, occupation_code)` | 2,175,496 | 150,023 |
| `oews.metro_division` | year x metropolitan division x occupation, May 2011 to May 2017 only | `(year, division_code, occupation_code)` | 136,948 | none |
| `oews.nonmetro` | year x nonmetropolitan area x occupation | `(year, nonmetro_code, occupation_code)` | 757,298 | 48,689 |
| `oews.series` | BLS series x year: the current `time.series` release, long | `(series_id, year)` | 6,023,970 (May 2025 only) | 6,023,970 |

The seven workbook tables are one per question an analyst asks, so no query over one table double counts across
geographies. Each starts with `year` and `methodology_code` (how that May was estimated and classified; one code is one
consistent panel), then its own dimensions (`metro`, `metro_division` and `nonmetro` also carry `area_vintage`, the
area definitions' first May), then `occupation_code` (`15-1252`, as the workbook writes it), `occupation_name`,
`occupation_group` (`total` | `major` | `minor` | `broad` | `detailed`), `employment` and `employment_rse_pct`, the
table's own measures (`pct_of_industry_employment` in the two industry tables, `employment_per_1000_jobs` and
`location_quotient` in the four area tables), the twelve wages (`hourly_median_wage`, `annual_p90_wage`, ...) and
`mean_wage_rse_pct`, two top-code flags and the three lineage columns `dd_effective_date`, `dd_as_at_date` and
`dd_sourced_at` (see "Lineage" under Behaviour). `oews.national_industry` adds `naics_code` (`31-33`, `541500`,
`3250A1`), `industry_name`, `industry_level` (`sector` | `naics3` | ... | `naics6`) and its sector; `oews.national_ownership`
adds `naics_code` (`000000` or a 611xxx / 622xxx industry), `industry_name` and `ownership` (`private` | `government` |
`federal` | `state` | `local`). `oews.series` has one row per series: its `series_id`, the area, industry (BLS's
`industry_code` and the workbook tables' `naics_code` and `ownership`, which here also takes `all`) and occupation,
`measure` (a workbook tables' measure column name), `value` and `value_status` (`published` | `not_released` |
`top_coded` | `not_applicable`). Every column is described in
`docs/knowledge-base/bls/oews/oews_clean_data_dictionary.md`; the design and its reasons are in
`docs/knowledge-base/bls/oews/clean_tables.md`.

The CES (national) tables, from the `ce` files:

| Table | Grain | Key | Rows, 2026-11-10 upload |
|---|---|---|---:|
| `ces.monthly` | month x industry (850) x seasonal adjustment, 1939-01 on | `(date, industry_code, seasonally_adjusted)` | 808,868 |
| `ces.annual` | year x industry: BLS's own annual averages, not seasonally adjusted | `(year, industry_code)` | 33,152 |
| `ces.diffusion` | month x diffusion index (total private, manufacturing), 1991-01 on | `(date, industry_code)` | 860 |
| `ces.collection_rates` | month: collection and response rates of the survey, 1981-01 on | `(date)` | 550 |

`ces.monthly` and `ces.annual` carry the CES industry (code, name, BLS `display_level`), its level-2 supersector
(`supersector_industry_code`, null on levels 0-1), `naics_code` in the OEWS form where unambiguous and BLS's
free-text `naics_text`, 27 measures as typed columns and the three lineage columns. The measures are jobs (`employment`, `women_employment`,
`production_employment`), then hours, earnings, aggregates and indexes for all employees (`avg_weekly_hours`,
`avg_hourly_earnings`, `aggregate_weekly_payrolls`, ...) and the same twelve for production and nonsupervisory
employees (`production_avg_weekly_hours`, ...). What BLS publishes in thousands is stored whole, as `bigint`:
`employment` is jobs, as in `oews.*`. `ces.monthly` adds `date` (the first of the month), `seasonally_adjusted` and
`preliminary`; `ces.annual` adds `seasonally_adjusted` (always false) and `real_earnings_omit_october` (footnote `B`).
`ces.diffusion` has the 1-, 3-, 6- and 12-month diffusion indexes and `preliminary`; `ces.collection_rates` the three
closings' collection rates and the private response rate, in percent. Every column is described in
`docs/knowledge-base/bls/ces/ces_clean_data_dictionary.md`; the design and its reasons are in `docs/knowledge-base/bls/ces/clean_tables.md`.

The SAE (CES state and area) tables, from `sm.data.1.AllData`, one per geography and grain so that no table holds
two geographies that overlap, each replaced whole:

| Table | Grain | Key | Rows, 2026-10-20 upload |
|---|---|---|---:|
| `sae.state_monthly` / `sae.state_annual` | month / year x state (50, DC, PR, VI) x industry | `(date \| year, state_fips, industry_code)` | 1,829,094 / 149,303 |
| `sae.metro_monthly` / `sae.metro_annual` | month / year x MSA (393) x industry | `(date \| year, metro_code, industry_code)` | 4,353,969 / 355,348 |
| `sae.metro_division_monthly` / `sae.metro_division_annual` | month / year x metropolitan division (37) x industry | `(date \| year, division_code, industry_code)` | 867,258 / 70,782 |
| `sae.new_york_city_monthly` / `sae.new_york_city_annual` | month / year x industry, New York City | `(date \| year, industry_code)` | 45,801 / 3,738 |
| `sae.diffusion_index` | month x universe (states, MSAs) x span | `(date, universe, span_months)` | 3,432 |

An area row holds every measure of its cell: `employment_not_seasonally_adjusted`, `employment_seasonally_adjusted`
(monthly only), `production_employment` (jobs, stored whole) and the six hours and earnings, with `industry_level`
saying which rows add up. Every column is described in `docs/knowledge-base/bls/sae/sae_clean_data_dictionary.md`; the
design and its reasons, the joins and the figures a build reproduces are in `docs/knowledge-base/bls/sae/clean_tables.md`.

## Querying the tables

Figures are from the May 2025 estimates (2026-05-15 release).

- **Totals are rows, not sums.** `occupation_code = '00-0000'` is All Occupations, `naics_code = '000000'` all
  industries, and each level of a hierarchy is a row beside its parts: read a total, don't add one up.
- **Filter the level before summing.** In `oews.national_industry` industries nest: `industry_level = 'sector'`
  (155,495,740 jobs) and `industry_level = 'naics3'` (155,495,830) each add up to the nation's 155,495,730, finer levels
  do not (`naics4`: 146,777,970). In `oews.national_occupation` the `major` groups add up to `00-0000` exactly; the
  `detailed` occupations fall 13,890 short. Suppressed cells are absent or null, so detail can fall short of the published total
  (Registered Nurses, `29-1141`, across sectors: 3,379,300 vs 3,379,720).
- **`government` overlaps in `oews.national_ownership`.** Under `naics_code = '000000'`, `private` + `government`
  (132,782,040 + 22,713,690) is every job and `federal` + `state` + `local` is `government`: never add `government` to
  the other three. Under a 611xxx / 622xxx industry the owners are `state`, `local` and `private` and do not overlap.
  Those industries lie inside the `000000` rows and inside each other (`611000` holds `611100`), so fix `naics_code`
  before summing by `ownership`: over every `naics_code`, private reads 150,613,510 jobs.
- **A detailed occupation's major group** is `left(occupation_code, 2) || '-0000'` (all 830 detailed codes). Minor and
  broad parents are not always published.
- **States and areas.** `oews.state` has 54 `state_fips`: the 50 states, DC (`11`), Guam (`66`), Puerto Rico (`72`) and
  the Virgin Islands (`78`); `state_fips < '60'` keeps the 50 states and DC, which add up to the nation (155,495,750).
  `oews.metro` and `oews.nonmetro` do not overlap but add up to neither a state nor the nation (134,368,660 +
  16,494,340 jobs). `oews.metro_division` lies inside `oews.metro`: never add the two. A metro's code is its CBSA and it
  has no state column; its states are the postal codes at the end of `metro_name` (`New York-Newark-Jersey City,
  NY-NJ`), while `lake.raw.bls.oews.area.state_code` is only its primary state. `oews.nonmetro.state_fips` joins
  `oews.state`. An area code is comparable only within one `area_vintage`.
- **`oews.series` against the workbook tables.** Its `area_code` is `state_fips || '00000'` for a state, `'00' ||
  metro_code` for a metro and `nonmetro_code` for a nonmetro area; `naics_code` and `ownership` (`all` for an industry
  as a whole) and `occupation_code` are the workbook tables'. Filter `area_type`, `ownership` and `measure` before
  aggregating. It has no series for an occupation group that holds a single detailed occupation (39,389 rows of the
  three national tables, 290 of them in `oews.national_occupation`), nor for the nonmetro areas `6600001` and
  `7800001`.
- **Ranking by pay.** A wage that is null while its unit's flag is true is top-coded (BLS footnote 5), so rank it first:
  `order by (annual_median_wage is null and annual_wages_top_coded) desc, annual_median_wage desc nulls last`. Plain
  `desc nulls last` puts, for example, Texas's Pediatric Surgeons (`oews.state`) at the bottom. Ordering by the flag
  alone is wrong too: p75 or p90 can set the flag while the median is published (Wisconsin's Orthopedic Surgeons,
  `29-1242`, a 572,060 median).
- **Unpivot after `collect`.** narwhals' DuckDB `unpivot` runs on the default connection and cannot see `open_lake`'s
  relation (`InvalidInputException: ... not suitable for replacement scan`).

For the CES tables (figures from the 2026-11-10 upload; more in [`docs/knowledge-base/bls/ces/clean_tables.md`](../../docs/knowledge-base/bls/ces/clean_tables.md#querying-the-tables)):

- **Always filter `seasonally_adjusted` in `ces.monthly`.** Adjusted and unadjusted are two estimates of the same
  jobs, so a sum or average across them double-counts. `true` for month-to-month change, `false` for levels compared
  with `ces.annual` or `oews.*`.
- **Totals are rows, not sums**, here too: `industry_code = '00000000'` is total nonfarm, `'05000000'` total private.
- **Only `display_level = 2` adds up.** The 11 supersector totals sum to total nonfarm exactly, in every month and
  both adjustments. Every other level is partial or overlapping, so never `sum(employment)` without that filter;
  `group by supersector_industry_code` sums each supersector's whole subtree unless it is also filtered.
- **Only job counts add across industries.** Hours, earnings and indexes are averages or ratios: read the aggregate
  industry's own row.
- **The latest month is thin and `preliminary`.** October 2026 has 350 rows against 1,692 for September, so
  `where date = (select max(date) ...)` keeps a fifth of the industries. `preliminary` rows are revised in the next
  two releases.
- **One vintage.** Each build replaces the whole table from one BLS upload (`dd_as_at_date`), and BLS revises
  history every month and at the February benchmark: a number can differ after the next build.
- **Annual figures come from `ces.annual`**, not from averaging `ces.monthly`: BLS weights annual hours and earnings.
  It joins to `ces.monthly` `using (year, industry_code, seasonally_adjusted)`, which takes the unadjusted months.
- **`naics_code` is the OEWS form** (`336400`, `23`, `31-33`) on the 706 industries with one NAICS code, null
  otherwise; BLS's text (`6211`, `3361,2,3`, `part 238`) is `naics_text`. CES `industry_code` is not QCEW's.
- **`order by` when order matters.** The files are clustered by `date`, so date filters prune, but rows come back in
  no promised order.

For the SAE tables (figures from the 2026-10-20 upload; more in [`docs/knowledge-base/bls/sae/clean_tables.md`](../../docs/knowledge-base/bls/sae/clean_tables.md#using-the-tables)):

- **The latest month is `where preliminary`**: every series ends in the same month, so it keeps 4,162 state rows and
  9,977 metro rows of 2026-09. The latest annual averages are `year = 2025`.
- **Filter `industry_level` before summing.** The ten `supersector` rows add up to `total` (exactly in all 53 states
  in 2026-09; an unfiltered sum is 6.6x); `aggregate` and `government_detail` rows nest and are never summed.
- **Areas do not add up across tables.** Divisions lie inside `sae.metro_*`, New York City inside division `35614`,
  metros do not sum to states and states do not sum to `ces.monthly` (159,034,300 against 159,128,000 adjusted).
- **Pick the employment column, not a row.** `employment_seasonally_adjusted` for change over the month (statewide for
  34 industries, total nonfarm only elsewhere), `employment_not_seasonally_adjusted` for levels and for QCEW.
- **Codes join OEWS verbatim, QCEW through an expression**: `using (metro_code)` with `oews.metro`, but
  `'C' || left(metro_code, 4)` and `state_fips || '000'` with `qcew.*`; a verbatim QCEW join returns no rows.

## CLI (run from the repo root)

```sh
uv run dd-clean bls describe                          # every raw OEWS, CES and SAE table: rows, then each column and its dtype
uv run dd-clean bls describe oe.series ce.industry    # just these (BLS file names, as dd-scrape fetches them)
uv run dd-clean bls build                             # build and write the eight OEWS, four CES and nine SAE tables of lake.data.bls
uv run dd-clean bls build oews.state ces.monthly      # just these
uv run dd-clean bls build oews.metro --year 2025      # one year of a yearly table
uv run dd-clean bls describe qcew.qtrly_singlefile    # a raw QCEW table (never part of a bare describe)
uv run dd-clean bls build qcew.county_quarterly      # a QCEW table, by name only (the QCEW section below)
uv run dd-clean fred build                            # the six tables of lake.data.fred.series, observations first (the FRED section below)
uv run dd-clean fred build series._releases           # just this one
uv run dd-clean ffiec build                            # the eight tables of lake.data.ffiec.hmda, every snapshot year (the HMDA section below)
uv run dd-clean ffiec build hmda.loans --year 2024   # one table, one activity year
```

`describe` prints one line per table (`lake.raw.bls.oews.series  6,023,970 rows  series_id String, ...`); `build` prints
each OEWS workbook table's rows per year as the year lands (`lake.data.bls.oews.state 2025  37,408 rows`), `oews.series`
its rows once, and each CES and SAE table its rows once. Results go to stdout, so they pipe. A table that fails is logged
to stderr through [loguru](https://loguru.readthedocs.io/) and the rest still run; the exit status is 1 if any failed.
A bare `build` took 100 s on 2026-11-13, when it built the eight OEWS and two CES tables; on the 2026-11-10 CES upload (8.4 million
observations), building the four CES tables with their checks takes about 5 s at a peak RSS of 2.2 GB (`ces.monthly`
reads its 8.1 million observations in four year bands, the largest 2.8 million). The nine SAE tables take about 19 s
and peak at 3.3 GB together (`sae.metro_monthly` alone 7 s and 3.1 GB, 2026-11-15).

## Python

```python
import narwhals as nw
import polars as pl

from dd_clean.bls import (
    OEWS_FILES,
    OEWS_TABLES,
    build_ces,
    build_oews,
    build_oews_series,
    collect,
    oews_years,
    scan,
    write_ces,
    write_oews,
    write_oews_series,
)
from duckdata import open_lake

with open_lake() as con:  # in-memory DuckDB, the lake attached read-only as `lake`, session time zone UTC
    state = OEWS_TABLES["oews.state"]  # DataTable(name, schema, key): lake.data.bls.oews.state
    pl.DataFrame(  # DuckDB runs the filter and projection; only these rows reach polars
        con.table(state.name)
        .filter("year = 2025 and occupation_code = '00-0000'")
        .select("state_fips", "state_name", "employment")
    )
    lf = scan(con, state.name, nw.Schema.from_polars(state.schema))  # or as a lazy narwhals frame
    collect(lf.filter(nw.col("year") == 2025).select(nw.len()))  # pl.DataFrame: only this leaves DuckDB
    scan(con, *OEWS_FILES["oe.series"])  # raw tables open the same way, by BLS file name
    oews_years(con, "oews.metro_division")  # [2011, ..., 2017]: the workbooks it can be built from
    build_oews(con, "oews.state", 2025).collect()  # a build without the write: one row per key

with open_lake("write") as con:
    for year in oews_years(con, "oews.state"):  # one workbook, one year of the table, per build
        write_oews(con, "oews.state", year, build_oews(con, "oews.state", year))
    write_oews_series(con, build_oews_series(con))  # the whole table: one release
    write_ces(con, "ces.monthly", build_ces(con, "ces.monthly"))
```

| Module | Holds |
|---|---|
| `dd_clean/_lake.py` | `LakeFrame`; `scan(con, table, schema, version=)`, any table as a lazy narwhals frame over DuckDB at lake snapshot `version` (the latest by default), refusing schema drift; `collect(lf)`, a `pl.DataFrame`. The one module that calls `nw.from_native` |
| `dd_clean/_polars.py` | `verified(con, table, schema, version=)`, a table's relation once its schema is exactly `schema`; `read(con, table, schema, columns=, where=, version=)`, rows as a lazy polars frame, the projection and filter run in DuckDB's scan, at lake snapshot `version` (the latest by default); `snapshot(con)`, the latest snapshot's id, to pin a build's reads to; `replace(con, table, schema, rows, where=, parameters=)`, delete what `where` selects and insert `rows` in one transaction |
| `dd_clean/bls/_oews.py` | `OEWS_FILES`, each raw file's `Table(name, schema)` for `scan(con, *table)`, the name being its full path (`dd_scrape.bls.bls_table`); `OEWS_TABLES`, each workbook table's `DataTable(name, schema, key)` (a `pl.Schema`); `OEWS_VINTAGES` (year -> `methodology_code`, `area_vintage`); `oews_years(con, table)`, the years `lake.raw.bls.oews` holds a workbook for (through `duckdata.tables`); `build_oews(con, table, year)`; `oews_checks(con, table, year, built)`; `write_oews(con, table, year, built)` |
| `dd_clean/bls/_oews_series.py` | `OEWS_SERIES`, the `DataTable` of `oews.series`; `build_oews_series(con)`; `oews_series_checks(con, built)`; `write_oews_series(con, built)` |
| `dd_clean/bls/_ces.py` | `CES_FILES`, each raw file's `Table(name, schema)` for `scan`; `CES_TABLES`, each table's `DataTable(name, schema, key)`; `CES_MEASURES` (column -> data type code), `CES_COUNTS` (the columns stored x 1,000), `CES_DIFFUSION`, `CES_RATES`, `CES_SUPERSECTORS`, `CES_REAL_EARNINGS`, `CES_RAW_ONLY` (the data types no table takes) and `CES_NULLABLE` (per table); `build_ces(con, table)` -> `CesBuild(rows, version)`; `ces_checks(con, table, built, version)`; `write_ces(con, table, built)` |
| `dd_clean/bls/_sae.py` | `SAE_FILES` and `SAE_TABLES` (each table's `DataTable(name, schema, key)`); `SAE_MEASURES` (column -> seasonal code and data type), `SAE_COUNTS`, `SAE_NULLABLE`; `industry_level(code)` and `supersector_code(code)`, the two hand-kept code rules; `sae_bands(con, table)`, the slices of years a build is collected in; `build_sae(con, table)`; `sae_checks(con, table, built)`; `write_sae(con, table)`, which builds, checks and replaces the whole table |
| `dd_clean/bls/_qcew.py` | `QCEW_FILES`, each raw table's `Table(name, schema)`; `QCEW_TABLES`, each table's `QcewDataTable(name, schema, key, geography, grain)` (a `pl.Schema`); `QCEW_LEVELS` (`agglvl_code` -> geography, `aggregation_level`); `qcew_periods(con, grain)`, the `QcewPeriod(year, qtr)`s of a single file; `build_qcew(con, table, period)`; `qcew_checks(con, table, period, built)`; `write_qcew(con, table, period, built)` (the QCEW section below) |
| `dd_clean/fred/_series.py` | `FredTable`, the CLI's table names; `RAW` and `CATALOG`, the raw tables' paths; `OBSERVATIONS`, the `DataTable` of `fred.series.observations`, and `OBSERVATIONS_NULLABLE`; `AsAtBasis` and `AS_AT_BASES`; `build_observations(con, version)`; `observations_checks(con, built, version)`; `write_observations(con)`, which builds, checks and replaces the whole table; `write_built(con, target, build, checks)`, the same for each metadata table (the FRED section below) |
| `dd_clean/fred/_meta_series.py` | `SERIES`, the `DataTable` of `fred.series._series`, and `SERIES_NULLABLE`; `PublicationPeriodicity` and `PUBLICATION_PERIODICITIES`; `build_series(con, version)`, a `LakeFrame`; `series_checks(con, built, version)`; `write_series(con)` |
| `dd_clean/fred/_meta_releases.py` | `RELEASES`, `RELEASES_NULLABLE`; `build_releases`, `releases_checks`, `write_releases`, with the same signatures |
| `dd_clean/fred/_meta_categories.py` | `CATEGORIES`, `CATEGORIES_NULLABLE`; `build_categories`, `categories_checks`, `write_categories` |
| `dd_clean/fred/_meta_sources.py` | `SOURCES`, `SOURCES_NULLABLE`; `build_sources`, `sources_checks`, `write_sources` |
| `dd_clean/fred/_meta_fred_tags.py` | `TagGroup` and `TAG_GROUPS`; `FRED_TAGS`, `FRED_TAGS_NULLABLE`; `build_fred_tags`, `fred_tags_checks`, `write_fred_tags` |
| `dd_clean/cli.py` | The cyclopts entrypoint |

## Behaviour

- **OEWS: lazy polars, DuckDB as IO.** `read` hands a build only the columns and rows it asks for (DuckDB runs the
  projection and the `area_type` filter in its scan of the lake, then streams the rows into polars as Arrow, no
  pyarrow); every rule after that is a polars expression. A workbook table reads one year's workbook rows; `oews.series`
  reads `data_1_alldata` and `series` (6,023,970 rows each, 2026-05-15 release) and joins them whole, with the area, industry and
  occupation names. Measured (`dd_clean/_polars.py`): `data_1_alldata`'s 7 columns in 0.5 s at 0.96 GB peak RSS, 2.0 GB
  with `series`'s 6 beside them; a year of metro rows peaks at 0.23 GB.
- **Verified schemas.** `read`, `verified` and `scan` raise `ValueError` unless the table is exactly the schema of its
  `OEWS_FILES`, `OEWS_TABLES` or `OEWS_SERIES` entry, column order included, naming the columns that differ.
- **Collect once, check, replace.** `write_oews` collects the build once and runs `oews_checks` on the frame, four
  `assert`s:

  | Check | Invariant |
  |---|---|
  | `unique_key` | One row per the table's key. DuckLake has no UNIQUE, and a duplicate key would repeat rows |
  | `labels_found` | Only measures are null: no untitled code, no industry without its sector row, no `o_group`, NAICS or area code the build does not know, no year past the last in `OEWS_VINTAGES` |
  | `effective_matches_period` | Every `dd_effective_date` is the first of April of `year + 1`: the scheduled release month of that May's estimates |
  | `rows_reconcile` | The year holds exactly the keys of its workbook's rows for this table, the rows of one key agree on every name, value and flag (the merge picked from nothing), and every workbook row has an `area_type` some table takes |

  `write_oews_series` runs `oews_series_checks`: `unique_key` (one row per `series_id`), `labels_found` (only `value`
  is null), `value_matches_status` (`value` is null exactly when `value_status` is not `published`),
  `effective_matches_period`, `single_period` (`data_1_alldata` holds one `(year, period)`, `A01`) and
  `rows_reconcile` (the rows are the series of `raw.bls.oews.series` and the observations of `data_1_alldata`, one to
  one). A failed check raises `AssertionError` naming the check, with up to five offending rows as JSON lines (so never
  run the build under `python -O`); an empty build is refused too, with `ValueError`. `_polars.replace` then deletes
  the year (`write_oews`) or every row (`write_oews_series`: rows kept from an earlier build would mix releases) and
  inserts the frame in one `duckdata.transaction`, checking the inserted count before the commit: re-runs are
  idempotent, other years stay, and any failure keeps the previous rows.
- **CES: polars, replaced whole.** `build_ces` reads the table's observations (its data types and periods pushed into
  DuckDB's scan, every read at the lake snapshot the build started on), slices each one's key out of its `series_id` (`lake.raw.bls.ces.series` is never read), pivots one
  column per data type (per data type and seasonal code in `ces.diffusion`, per series in `ces.collection_rates`) and
  left-joins the industry labels, the supersector and `naics_code` derived on the 850-row `ce.industry` first.
  `write_ces` collects it once, runs `ces_checks` on the frame and `_polars.replace` swaps every row of the table in one
  `duckdata.transaction`: each BLS upload restates every series, so rows kept from an earlier build would mix
  vintages. A period that is not a month (`S01`) fails the date parse, so the build raises instead of filing it under
  one. The checks (`unique_key`, `fixed_adjustment`, `known_data_types`, `labels_found`, `supersector_parent`, `naics_code_unique`,
  `effective_matches_period`, `values_reconcile`, `counts_whole`, `one_vintage`, `annual_unadjusted`,
  `footnote_b_scoped`, `preliminary_whole_row`) are tabulated with the tables they cover in
  [`docs/knowledge-base/bls/ces/clean_tables.md`](../../docs/knowledge-base/bls/ces/clean_tables.md#what-a-build-guarantees).
- **Two sources of truth, one test.** `incubator/V10__data_bls_oews_by_question.sql` and the `OEWS_TABLES` and `OEWS_SERIES` schemas must agree on names, order,
  dtypes and nullability; a test checks them on a freshly hatched lake. The same holds for `V12__data_bls_ces_by_question.sql` and
  `CES_TABLES`, for `V13__data_bls_sae_by_question.sql` and `SAE_TABLES`, for `V14__data_bls_qcew_by_geography.sql` and
  `QCEW_TABLES`, for `V18__data_fred_series.sql` and `OBSERVATIONS`, and for `V19__data_fred_series_metadata.sql` and `SERIES`, `RELEASES`,
  `CATEGORIES`, `SOURCES` and `FRED_TAGS`.
- **Lineage.** Every built table ends with `dd_effective_date` (`date`), `dd_as_at_date` and `dd_sourced_at` (both
  `timestamptz`), never null: `duckdata.LINEAGE` names them and each schema ends with `LINEAGE_SCHEMA`
  (`docs/dev/ARCHITECTURE.md`, "Lineage"). They come from the fact rows only: the joined label tables (CES industry,
  QCEW titles) contribute none, so a title re-upload cannot mask the data's vintage. A build that
  merges raw rows takes the `max` of each (the OEWS workbook tables, CES, SAE, FRED `series._series` over its
  observations); a row-preserving one carries them through (`oews.series`, QCEW, FRED `series._releases`,
  `_categories`, `_fred_tags`), and FRED `series._sources`, whose row joins two fact rows, takes the later of each.
  `dd_sourced_at` is the fetch run's start, never the build's clock.

  | Table | `dd_effective_date` | Example |
  |---|---|---|
  | `oews.*` (all eight) | April 1 of `year + 1` | 2024 -> `2025-04-01` |
  | `ces.monthly` | `date` + 1 month | `2026-10-01` -> `2026-11-01` |
  | `ces.annual` | January 1 of `year + 1` | 2025 -> `2026-01-01` |
  | `ces.diffusion`, `ces.collection_rates` | `date` + 1 month | `2026-10-01` -> `2026-11-01` |
  | `sae.*_monthly`, `sae.diffusion_index` | `date` + 1 month | `2026-09-01` -> `2026-10-01` |
  | `sae.*_annual` | January 1 of `year + 1` | 2025 -> `2026-01-01` |
  | `qcew.*_quarterly` | Q1 -> August, Q2 -> December, Q3 -> March of `year + 1`, Q4 -> June of `year + 1` | 2026 Q1 -> `2026-08-01` |
  | `qcew.*_annual` | June 1 of `year + 1` | 2025 -> `2026-06-01` |
  | `fred.series.observations` | `date`, FRED's own period label | `2026-11-01` -> `2026-11-01` |
  | `fred.series._series` | max `date` over the series' observations | FEDFUNDS -> `2026-11-01` |
  | `fred.series._releases`, `_categories`, `_sources`, `_fred_tags` | the UTC date of `dd_as_at_date` (no period) | `2026-12-06 21:16:38Z` -> `2026-12-06` |

  `fred.series.observations` is the one exception to carrying `dd_as_at_date`: it is re-derived as the value's ALFRED
  vintage at 00:00 America/Chicago (FRED's `Last-Modified` where ALFRED holds none, as `as_at_basis` says), the
  publication date of the value rather than the API's timestamp (`docs/dev/ARCHITECTURE.md`, "Lineage").
- **UTC.** DuckDB reports `timestamp with time zone` in the session's time zone; `duckdata.open_lake` pins it to `UTC`
  so `dd_as_at_date` and `dd_sourced_at` always read as `Datetime("us", "UTC")`.
- **No pyarrow.** narwhals' own `collect()` on DuckDB needs pyarrow, which is not a dependency; `collect` reads the
  relation's Arrow C stream straight into polars instead.

## QCEW (`qcew.<geography>_<grain>`, twelve tables)

Opt-in, as its fetch is: `uv run dd-scrape bls fetch --db qcew` (or `--year 2025`) lands the yearly files,
`incubator/V14__data_bls_qcew_by_geography.sql` declares the tables, and `dd-clean bls build` builds them only when
named. One table per geography the single files publish and per grain; a raw row lands in the table its `agglvl_code`
names, and the rollups `91`-`96` (USMSA, USCMS, USNMS, ownerships 8 and 9) in none.

| Table | One row per | Key | Rows, all loaded (2025 Q1-2026 Q1 / 2025; 2026-08-28 release) |
|---|---|---|---:|
| `qcew.national_quarterly` | quarter x ownership x industry | `(year, quarter, ownership_code, industry_code)` | 22,413 |
| `qcew.state_quarterly` | quarter x state (DC, PR, VI) x ownership x industry | `(year, quarter, area_code, ownership_code, industry_code)` | 681,405 |
| `qcew.county_quarterly` | quarter x county (and each state's `SS999`) x ownership x industry | same | 14,525,515 |
| `qcew.msa_quarterly` | quarter x MSA (x ownership x industry through 2025 Q2) | same | 1,138,546 |
| `qcew.microsa_quarterly` | quarter x MicroSA, totals only | `(year, quarter, area_code)` | 2,710 |
| `qcew.csa_quarterly` | quarter x CSA, totals only | `(year, quarter, area_code)` | 920 |
| `qcew.<geography>_annual` | the same per year: BLS's own annual averages | the same without `quarter` | 4,492 / 136,719 / 2,947,425 / 393 / 542 / 184 |

Quarterly tables carry `year`, `quarter`, `date` (first day of the quarter) and `preliminary`; area tables `area_code`,
`area_name` and `in_us_total` (false for Puerto Rico and Virgin Islands areas, which `US000` excludes), `state_*` and
`county_*` also `state_fips`, `msa_*` also `metro_code` (the 5-digit CBSA code, which joins `oews.metro`); the national,
state, county and MSA tables `ownership_code`, `ownership`, `industry_code`, `industry_name`, `aggregation_level`
and `agglvl_code`; then the whole-number measures (`establishments`, `employment_month1..3`, `total_wages`,
`ui_taxable_wages`, `ui_contributions`, `avg_weekly_wage`; annual `avg_establishments`, `avg_employment`, ...,
`avg_annual_pay`) and the three lineage columns, carried from the raw data row. The design, the rules and the
measurements: `docs/knowledge-base/bls/qcew/clean_tables.md`; every column: `qcew_clean_data_dictionary.md` beside it.

Querying:

- **One filter per table.** Areas of one table are disjoint; within it only `aggregation_level` nests (`total` >
  `ownership_total` > `domain` > `supersector` > `sector` > `naics3`..`naics6`), so `aggregation_level = 'total'` is
  one row per area: 154,771,941 jobs for the nation in 2026 Q1 (2026-08-28 release), and the states and counties `where in_us_total` sum
  to the same. Never add rows of two tables: states are their counties, MSAs lie in CSAs.
- **Totals are rows, not sums.** Suppressed cells are null, so below `total` the detail falls short wherever a cell
  is suppressed. A sum of leaves stands for the whole only when none is null:
  `case when count(*) = count(x) then sum(x) end`, never a bare `sum(x)`.
- **The latest data.** `where date = (select max(date) from ...)` (2026 Q1); annual
  `where year = (select max(year) from ...)` (2025). `preliminary` says which rows BLS will still revise.

```python
from dd_clean.bls import build_qcew, qcew_periods, write_qcew
from duckdata import open_lake

with open_lake("write") as con:
    for period in qcew_periods(con, "quarterly"):  # every (year, quarter) lake.raw.bls.qcew holds
        write_qcew(con, "qcew.county_quarterly", period, build_qcew(con, "qcew.county_quarterly", period))
```

- **One period at a time.** `build_qcew` reads one quarter (annual: one year) of one geography's levels into polars;
  `write_qcew` collects it, runs `qcew_checks` and replaces that period in one transaction. A county quarter is
  2.9M rows; it collects at 2.9 GB RSS and is checked at 3.2 GB. All twelve tables over 2025 Q1-2026 Q1 and 2025
  in one run: 68 s, 4.1 GB peak, of which DuckDB's parquet write of a period is 1.9 GB.
- **Checks**, as `assert`s on the collected frame: `unique_key`; `labels_found` (only measures are null, and nothing in
  `csa_*`); `effective_matches_period`; `rows_reconcile` (the frame's keys are exactly the period's raw
  cells of the table's levels, with as many employment values as raw publishes); and three assumptions about raw:
  `levels_known` (no `agglvl_code` outside `QCEW_LEVELS` and the rollups), `disclosure_domain` (null, `N` or `-`) and
  `suppressed_zero` (an `N` row holds 0 in every measure but establishments, and in those too before 2004).
- **Settle.** After a table's periods, `settle_qcew` deletes the periods raw no longer holds and resets `preliminary`
  on every row of all twelve tables where it is stale, so a run with `--year` or one table name leaves none behind.
- **CLI.** `build` prints each period as it lands (`lake.data.bls.qcew.county_quarterly 2026 Q1  2,908,274 rows`).
  A period that fails is logged and keeps its previous rows, the others still run, and the table counts as failed.
- **Order.** Rows are sorted by the key in each write; a scan returns sorted runs: `ORDER BY` when order matters.

## FRED (`lake.data.fred.series`)

`incubator/V18__data_fred_series.sql` and `V19__data_fred_series_metadata.sql` declare the tables; `dd-clean fred
build` replaces them whole from `lake.raw.fred.series`, and `_series`, `_categories` and `_sources` also from
`lake.raw.fred.catalog`, which must be crawled first (and again after adding a series).

| Table | Grain | Key | Rows, 2026-12-09 (4,904 series) |
|---|---|---|---:|
| `series.observations` | every published version of every value | `(series_id, date, dd_as_at_date)` | 9,697,373 (1,209,417 `latest`) |
| `series._series` | series | `(series_id)` | 4,904 |
| `series._releases` | series x release interval | `(series_id, realtime_start)` | 5,005 |
| `series._categories` | series x category it is filed in | `(series_id, id)` | 4,964 |
| `series._sources` | series x source of its current release | `(series_id, source_id)` | 4,904 |
| `series._fred_tags` | series x FRED tag | `(series_id, name)` | 70,440 |

`series.observations` carries `series_id`, `date`, the `units` and `seasonal_adjustment_short` in force at the row's
vintage, `value` (a double, null where FRED sent `.`), `latest` (today's value of each date: filter it, or revisions
count twice), `as_at_basis` (`vintage` | `first_vintage` | `last_modified`) and the lineage columns, `dd_as_at_date`
being the value's publication date. The five metadata tables are flat and start with `series_id`, and each holds
exactly the series of `observations`: `_series` has the current labels and notes, catalog `group_popularity`,
`first_date`/`last_date` of the latest values, `publications`, `last_publication` and `publication_periodicity`, and
`dd_tags`, an empty placeholder that each build resets; `_releases` the release over time, today's row `current`;
`_categories` each filing's path over `major`, `minor` and `detail_1` to `detail_7`; `_sources` the sources of the
current release; `_fred_tags` FRED's tags, the `cc` one the licence. Every column is described in
`docs/knowledge-base/fred/series/series_clean_data_dictionary.md`; the design, the checks, the traps and the figures a
build reproduces are in [`docs/knowledge-base/fred/series/clean_tables.md`](../../docs/knowledge-base/fred/series/clean_tables.md).

- **CLI.** `dd-clean fred build` prints each table once (`lake.data.fred.series.observations  9,697,373 rows`, then
  `lake.data.fred.series._series  4,904 rows` and so on, padded to columns); a table that fails is logged, keeps its
  previous rows, the others still run, and the exit status is 1. Tables are built in the order above, whatever order
  they are named in. Measured 2026-12-09, read-only (no write): `series.observations` built and checked in 8.4 s at
  5.8 GB peak RSS; the five metadata tables built and checked together in 5.3 s at 1.9 GB.
- **`observations`: lazy polars.** A polars expression over the rows `read` hands it.
- **The metadata tables: lazy narwhals.** Each `build_*` is a `LakeFrame` over `scan(..., version=)` that DuckDB runs
  as one query; `write_built` collects it once, runs the table's checks on the polars frame and refuses an empty
  build. The narwhals formulations that DuckDB does not support, and their workarounds, are in
  [`docs/dev/clean-table-patterns.md`](../../docs/dev/clean-table-patterns.md#build-and-write).
- **One snapshot, replaced whole.** Every read of a table's build, its checks' included, is pinned to one lake
  snapshot, and `_polars.replace` swaps every row in one transaction. The checks (`values_numeric`,
  `vintages_or_none`, `versions_contiguous`, `unique_key`, `labels_found`, `effective_matches_period`,
  `as_at_not_after_snapshot`, `rows_reconcile`, `values_reconcile` for `observations`; `series_found`, `unique_key`,
  `nulls_where_documented`, `effective_matches_period` and `rows_reconcile` for each metadata table, with
  `catalog_found`, `lineage_reconcile`, `coverage_reconcile`, `publications_reconcile`, `labels_reconcile` on
  `_series`, `intervals_contiguous` and `one_current` on `_releases`, `path_found` on `_categories`, `one_current` on
  `_sources`, `groups_known`, `one_licence` and `one_pull` on `_fred_tags`) restate the builds in DuckDB SQL where they
  reconcile, and are tabulated in [`clean_tables.md`](../../docs/knowledge-base/fred/series/clean_tables.md#what-a-build-guarantees).
  One bad series fails its whole table.
- **Order.** Every metadata table reads `observations`, so build `observations` first; a `_series` built after a fetch
  that `observations` has not seen fails `lineage_reconcile`.

## HMDA (`lake.data.ffiec.hmda`)

```sh
uv run dd-clean ffiec build                                          # all eight tables, every snapshot year in raw
uv run dd-clean ffiec build hmda.loans hmda.applicants     # just these
uv run dd-clean ffiec build hmda.loans --year 2024 --year 2025  # just these years
```

Reads the snapshot partitions of `lake.raw.ffiec.hmda.lar` and `ts` (`hmda.snapshot_<year>_lar`, `_ts`); the dynamic
product stays in raw. Needs `incubator/V22__data_ffiec_hmda.sql` migrated and the snapshot files fetched
(`dd-scrape ffiec hmda fetch`); `just refresh hmda` runs the fetch and then this build.

| Table | Grain | Key | Rows, 2018-2025 (built 2026-12-08) |
|---|---|---|---:|
| `hmda.filers` | filer x year (the Transmittal Sheet) | `(activity_year, lei)` | 39,262 |
| `hmda.loans` | LAR record | `(loan_id)` | 137,678,531 |
| `hmda.applicants` | applicant, plus the first co-applicant if any | `(loan_id, applicant_role)` | 202,206,485 |
| `hmda.underwriting` | LAR record | `(loan_id)` | 137,678,531 |
| `hmda.repayment_terms` | LAR record | `(loan_id)` | 137,678,531 |
| `hmda.origination_fees` | originated or purchased loan | `(loan_id)` | 89,050,188 |
| `hmda.subject_properties` | LAR record | `(loan_id)` | 137,678,531 |
| `hmda.census_tracts` | census tract x year | `(activity_year, census_tract)` | 627,934 |

`loans` is the hub, one row per record of the public LAR keyed by `loan_id`, the raw row's DuckLake `rowid`; the other
loan-grain tables join it `using (activity_year, loan_id)`, `filers` on `(activity_year, lei)` and `census_tracts` on
`(activity_year, census_tract)` of `subject_properties`. Codes are labels, a yes/no code is a boolean, a free value is
a number with a `<name>_status` (`reported`, `not_applicable`, `exempt`), repeat slots are a `varchar[]` with a status,
and bands, outliers and typed sentinels are kept as published. Every column is described, with its measured presence
and the raw code of each label, in `docs/knowledge-base/ffiec/hmda/hmda_clean_data_dictionary.md`; the design, the rule
deriving every column, the checks, the traps and the figures a build reproduces are in
[`docs/knowledge-base/ffiec/hmda/clean_tables.md`](../../docs/knowledge-base/ffiec/hmda/clean_tables.md).

- **CLI.** `dd-clean ffiec build` prints each table's rows as each year lands
  (`lake.data.ffiec.hmda.loans 2024  12,229,298 rows`, padded to columns); a year that fails a check is logged
  and keeps its previous rows, the other years and tables still run, and the exit status is 1. Measured on the live
  lake 2026-12-08 (Postgres catalog): all eight tables and eight years in 15 min 27 s at 4.47 GB peak RSS, 8.14 GB in
  550 files.
- **One table and year per transaction, in bands.** A year of a loan-grain table does not fit in memory, so its
  `rowid` range is split into bands of 1,000,000 and a polars IO source yields each band built and checked, read on a
  second read-only connection, into one `insert` inside the transaction that deletes the year
  (`dd_clean/ffiec/hmda/_write.py`). `census_tracts` and `filers` are built whole and replaced. Every read of a build is
  pinned to one lake snapshot.
- **`loan_id` is valid for one load of raw.** A partition fetched again gets new row ids, so that year must be rebuilt
  in every table; each table but `loans` and `filers` checks that `loans` holds this load's keys (`keys_in_loans`) and
  fails otherwise.
- **Order.** Tables are built `filers`, `loans`, then the rest, whatever order they are named in.
- **Checks.** The code lists are each column's whole domain (`labels_found`): a raw value outside them fails the year
  instead of becoming a null. The full list is in
  [`clean_tables.md`](../../docs/knowledge-base/ffiec/hmda/clean_tables.md#what-a-build-guarantees).

## Development

```sh
just test -q packages/dd_clean && just fix   # fix applies every automatic fix, then runs the read-only `just check`
```

The FRED test seeds use vintages up to 2026-12-05 06:00 UTC, and `as_at_not_after_snapshot` compares them with the
seeded lake's real commit time: a reseed must keep its vintages in the past.
