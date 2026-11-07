# dd-clean

Builds friendly, analysis-ready tables from the lake's raw tables. For BLS it reads `bls.raw` (landed by
`dd-scrape`, one table per BLS file: `lake.bls.raw.oe_series`, `lake.bls.raw.oe_data_1_alldata`, ...) and will write
`bls.data` (`oews_national`, `oews_geo`). All wrangling is [narwhals](https://narwhals-dev.github.io/narwhals/) over
DuckDB relations: every expression compiles to SQL that runs inside DuckDB over the DuckLake's parquet files, so the
six-million-row `oe_series` and `oe_data_1_alldata` never pass through Python. Run it from the repo root: the lake is
`dd_scrape.bls.LAKE` (`ducklake:sqlite:duckdata/catalog.sqlite`), relative to the working directory, and must already
hold the raw tables (`just seed`).

## CLI (run from the repo root)

```sh
uv run dd-clean bls describe                          # every raw OEWS table: rows, then each column and its dtype
uv run dd-clean bls describe oe.series oe.industry    # just these (BLS file names, as dd-scrape fetches them)
```

`describe` logs one line per table (`lake.bls.raw.oe_series  6,023,970 rows  series_id String, ...`), logs a table
that is missing or has drifted from its expected schema and carries on, and exits 1 at the end if any failed.

## Python

```python
import narwhals as nw

from dd_clean.bls import RAW_SCHEMAS, collect, open_lake, scan_raw

with open_lake() as con:  # in-memory DuckDB, the lake attached read-only as `lake`, session time zone UTC
    series = scan_raw(con, "oe.series")  # nw.LazyFrame[duckdb.DuckDBPyRelation], checked == RAW_SCHEMAS["oe.series"]
    national = series.filter(nw.col("areatype_code") == "N").select("series_id", "industry_code")
    collect(national.head(5))  # nw.DataFrame[pl.DataFrame]: the only point anything leaves DuckDB
```

`dd_clean.bls` is one data source of `dd_clean`; `dd_clean.cli` is the thin cyclopts entrypoint. Inside it, `_raw.py`
is the reading layer: `open_lake`, `scan_raw`, `collect`, and the expected schema of every raw OEWS table.

## Behaviour

- **Strict reads.** `RAW_SCHEMAS` is each BLS file's `pl.Schema` from `dd_scrape` as an `nw.Schema`, plus the lineage
  columns `dd_extracted_at` and `dd_src_modified_at` (`Datetime("us", "UTC")`). `scan_raw` compares the table's schema,
  column order included, and raises `ValueError` naming every missing, unexpected and retyped column on any drift.
- **Read-only.** `open_lake` attaches the lake `read_only`, so nothing on its connection can write to it.
- **UTC.** DuckDB reports `timestamp with time zone` in the session's time zone, which depends on the machine; the
  session is pinned to `UTC` so the lineage columns always read as `Datetime("us", "UTC")`.
- **No pyarrow.** narwhals' own `collect()` on DuckDB goes through pyarrow, which is not a dependency; `collect` reads
  the relation's Arrow C stream straight into polars instead.

## Development

```sh
uv run pytest -q packages/dd_clean && just check
```
