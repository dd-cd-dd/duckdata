# dd-clean

Builds friendly, analysis-ready tables from the lake's raw tables. For BLS it reads `bls.raw` (landed by
`dd-scrape`, one table per BLS file: `lake.bls.raw.oe_series`, `lake.bls.raw.oe_data_1_alldata`, ...) and writes
`bls.data` (`oews_national`, `oews_geo`). All wrangling is [narwhals](https://narwhals-dev.github.io/narwhals/) over
DuckDB relations: every expression compiles to SQL that runs inside DuckDB over the DuckLake's parquet files, so the
six-million-row `oe_series` and `oe_data_1_alldata` never pass through Python. Run it from the repo root: the lake is
`duckdata.LAKE` (`ducklake:sqlite:duckdata/catalog.sqlite`), relative to the working directory, must be migrated
(`incubate migrate`, which runs `incubator/V2__bls_data_oews.sql`) and must already hold the raw tables (`just seed`).

## Tables (`lake.bls.data`)

| Table | Grain | Key | Rows, May 2025 |
|---|---|---|---:|
| `oews_national` | year x industry (444) x occupation, national | `(year, industry_code, occupation_code)` | 134,477 |
| `oews_geo` | year x area x occupation, cross-industry only | `(year, geo_area, occupation_code)` | 236,799 |

Both carry the occupation code, name and BLS display level, the OEWS measures as typed columns (`employment`,
`hourly_median_wage`, `annual_p90_wage`, ...), two top-code flags and the lineage pair `dd_extracted_at` /
`dd_src_modified_at`.
`oews_national` adds the industry (code, name, level) and its sector; `oews_geo` adds `geo_type` (`national`, `state`,
`metro`, `nonmetro`), `geo_area` (the BLS 7-character `area_code`), `geo_name`, and the two area-relative measures
`employment_per_1000_jobs` and `location_quotient`. Every column is described under `dd_clean.bls.OEWS_SCHEMAS`; the
design and its reasons are in `docs/dev/oews-clean-schema.md`.

## Querying the tables

Figures are from the May 2025 release.

- **Pick one `geo_type` before summing `oews_geo`.** The four types nest, so All Occupations summed over the whole table
  is 462,793,230 jobs, not the nation's 155,495,730.
- **Totals are rows, not sums.** `occupation_code = '000000'` is All Occupations and `industry_code = '000000'` is
  cross-industry: read them, don't add them up.
- **Partitions that add to the total** (to within BLS rounding). Occupations: `occupation_level = 3` (detailed), or
  `occupation_level = 0 and occupation_code <> '000000'` (the 22 major groups). Industries: `industry_level = 1`
  (private + government), `industry_level = 2 and industry_code not in ('999101', '999201', '999301')` (sectors), or
  `industry_level = 3`. Every level is described in `docs/dev/oews-clean-schema.md` section 2. Suppressed cells are
  absent or null, so detail can fall short of the published total (Registered Nurses across sectors: 3,379,300 vs
  3,379,720).
- **A detailed occupation's major group** is `left(occupation_code, 2) || '0000'` (all 830 detailed codes). Minor and
  broad parents are not always published.
- **The nation is in both tables.** `oews_geo` where `geo_type = 'national'` is `oews_national` where
  `industry_code = '000000'` (all 1,104 rows identical), so a state-to-nation ratio is a self-join of `oews_geo` on
  `(year, occupation_code)`.
- **States and areas.** The 54 states include DC, Guam (`6600000`), Puerto Rico (`7200000`) and the Virgin Islands
  (`7800000`); `geo_type = 'state' and geo_area < '6000000'` keeps the 50 states and DC. Metro and nonmetro areas add
  up to neither a state nor the nation (150,764,350 vs 155,495,730 jobs). A metro's CBSA is `substr(geo_area, 3)` and
  it has no state code (`substr(geo_area, 1, 2)` is `'00'`); its states are the postal codes at the end of `geo_name`
  (`New York-Newark-Jersey City, NY-NJ`), while `bls.raw.oe_area.state_code` is only its primary state
  (`docs/dev/oews-clean-schema.md` section 5).
- **Ranking by pay.** A wage that is null while its unit's flag is true is top-coded (BLS footnote 5), so rank it first:
  `order by (annual_median_wage is null and annual_wages_top_coded) desc, annual_median_wage desc nulls last`. Plain
  `desc nulls last` puts, for example, Texas's Pediatric Surgeons at the bottom. Ordering by the flag alone is wrong
  too: p75 or p90 can set the flag while the median is published (Wisconsin's Orthopedic Surgeons, `291242`, a 572,060
  median).
- **Unpivot after `collect`.** narwhals' DuckDB `unpivot` runs on the default connection and cannot see `open_lake`'s
  relation (`InvalidInputException: ... not suitable for replacement scan`).

## CLI (run from the repo root)

```sh
uv run dd-clean bls describe                          # every raw OEWS table: rows, then each column and its dtype
uv run dd-clean bls describe oe.series oe.industry    # just these (BLS file names, as dd-scrape fetches them)
uv run dd-clean bls build                             # build and write lake.bls.data.oews_national and oews_geo
uv run dd-clean bls build oews_geo                    # just this one
```

`describe` prints one line per table (`lake.bls.raw.oe_series  6,023,970 rows  series_id String, ...`); `build` prints
each table's rows per year, and for `oews_geo` per year and geo_type (`lake.bls.data.oews_geo 2025 metro  150,023
rows`), as read back from the table. Those lines are the commands' results and go to stdout, bare, so they pipe
(`dd-clean bls describe | sort -k2`, `... > tables.txt`). Both log a table that fails (`oews_geo: CatalogException:
...`) to stderr through [loguru](https://loguru.readthedocs.io/) and carry on, and exit 1 at the end if any failed. On the May 2025 lake, `build` takes about 2.5 s and 0.85 GB peak RSS.

## Python

```python
import narwhals as nw

from dd_clean.bls import build_oews, collect, scan_data, scan_raw, write_oews
from duckdata import open_lake

with open_lake() as con:  # in-memory DuckDB, the lake attached read-only as `lake`, session time zone UTC
    series = scan_raw(con, "oe.series")  # a LakeFrame (lazy, over DuckDB), checked == RAW_SCHEMAS["oe.series"]
    national = series.filter(nw.col("areatype_code") == "N").select("series_id", "industry_code")
    collect(national.head(5))  # nw.DataFrame[pl.DataFrame]: the only point anything leaves DuckDB
    geo = scan_data(con, "oews_geo")  # checked == OEWS_SCHEMAS["oews_geo"]
    collect(geo.filter(nw.col("geo_type") == "metro").select(nw.len()))

with open_lake("write") as con:  # the lake attached writable
    write_oews(con, "oews_national", build_oews(con, "oews_national"))
```

`dd_clean.bls` is one data source of `dd_clean`; `dd_clean.cli` is the thin cyclopts entrypoint. The lake is opened by
`duckdata.open_lake` (and written in `duckdata.transaction`); `_raw.py` holds the one schema check; `_oews.py` holds the friendly tables.

## Behaviour

- **Strict reads.** `RAW_SCHEMAS` is each BLS file's `pl.Schema` from `dd_scrape` as an `nw.Schema`, plus the lineage
  columns `dd_extracted_at` and `dd_src_modified_at` (`Datetime("us", "UTC")`). `scan_raw` and `scan_data` compare the
  table's schema, column order included, and raise `ValueError` giving the differing columns and the actual order.
- **Strict writes.** `write_oews` first checks the lake table's own schema (so V2 is applied), then runs the frame once
  into a temp table. Nothing is written unless the frame is exactly `OEWS_SCHEMAS[table]`, its key is unique (a
  repeated key, from a duplicate row in a mapping table or an industry under two sector_codes in `oe_series`, is
  named), and per year its non-null measure cells equal the non-null raw values of the table's series; an empty build
  is refused. One transaction then replaces the years it
  holds: re-runs are idempotent, other years stay, and a failure (a code missing from its mapping table fails V2's NOT
  NULL with `duckdb.ConstraintException`) keeps the previous rows. Design: `docs/dev/oews-clean-schema.md` section 8.
- **Two sources of truth, one test.** `incubator/V2__bls_data_oews.sql` and `OEWS_SCHEMAS` must agree on names, order,
  dtypes and nullability; a test checks them on a freshly hatched lake.
- **Read-only by default.** `duckdata.open_lake()` attaches the lake `read_only`; only `open_lake("write")` can write.
- **UTC.** DuckDB reports `timestamp with time zone` in the session's time zone, which depends on the machine; the
  session is pinned to `UTC` so the lineage columns always read as `Datetime("us", "UTC")`.
- **No pyarrow.** narwhals' own `collect()` on DuckDB goes through pyarrow, which is not a dependency; `collect` reads
  the relation's Arrow C stream straight into polars instead.

## Development

```sh
uv run pytest -q packages/dd_clean && just check
```
