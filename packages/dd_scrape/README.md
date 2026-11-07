# dd-scrape

Pulls BLS `time.series` databases from `https://download.bls.gov/pub/time.series/` into the lake's `bls.raw` schema,
one table per BLS file, named after the file in lowercase with `_` for `.`: `lake.bls.raw.oe_series`,
`lake.bls.raw.ce_data_0_allcesseries`, `lake.bls.raw.sm_series`, and so on. Every fetch replaces the whole table
(narwhals over a polars lazy scan, streamed through `collect_batches()` into one DuckDB `create or replace table`
inside one DuckLake transaction). The schema comes from the `incubator/V1__bls_raw_schema.sql` migration, so hatch
and migrate the lake first: `uv run incubate init && uv run incubate migrate`. Run it from the repo root: the lake is `LAKE` (`ducklake:sqlite:duckdata/catalog.sqlite`, the
same as `incubator.lake_database()`) and its data path `duckdata/`, both relative to the working directory, so there
is no option to point it elsewhere. `series_id` is a column, not a table name. See `docs/oews-extraction-plan.md` and `docs/ces-extraction-plan.md` for why.

| Database | Directory | What | Default `fetch` |
|---|---|---|---|
| `oe` | `/pub/time.series/oe/` | OEWS: occupational employment and wages, annual (`A01`), 25-char ids | 10 fixed tables + `oe.data.1.AllData`, ~1.6 GB |
| `ce` | `/pub/time.series/ce/` | CES National: monthly from 1939 (`M01`..`M12`, `M13` = annual average), S/U, 13-char ids | 7 fixed tables + `ce.data.0.AllCESSeries`, ~356 MB |
| `sm` | `/pub/time.series/sm/` | CES State and Metro Area: monthly, mostly from 1990, 20-char ids | 9 fixed tables + `sm.data.1.AllData`, ~549 MB |

The *fixed* tables are the mapping files and the series file of each database, each with its own schema in
`_schemas.py`. Every other data file (the 54 per-supersector/re-slice `ce.data.*` files, the 85 per-state, per-supersector
and `0.Current` `sm.data.*` files, `oe.data.0.Current`) is a subset of its `All*` file. Each can still be fetched by name.
No code lists them: any `<prefix>.data.*` name is a data file (they all share one schema), and `discover` shows which
ones exist today. `sm/arcsm/` (the frozen SIC-era archive) is out of scope.

## CLI (run from the repo root)

```sh
uv run dd-scrape bls discover                     # list all three directories: name, kind (table/data/doc/unknown), size, modified
uv run dd-scrape bls discover --db sm             # one database (repeat --db for several)
uv run dd-scrape bls fetch                        # the defaults of oe, ce and sm (~2.5 GB of downloads)
uv run dd-scrape bls fetch --db ce --db sm        # just the CES defaults
uv run dd-scrape bls fetch ce.series sm.data.49.VirginIslands oe.release   # any files by name; each goes to its own database
uv run dd-scrape bls fetch --cache .cache         # downloads land in .cache/bls_<timestamp>/
uv run dd-scrape bls fetch --from-existing .cache/bls_20261014T123000Z    # skip files unchanged since that run's copies
```

`fetch` logs one line per file as it lands (`name  downloaded|not_modified  last-modified  bytes  rows ->
lake.bls.raw.table`), logs a failed file (including a lake that refuses the write, e.g. one not yet migrated) and
carries on, and exits 1 at the end if any file failed.

## Python

```python
from pathlib import Path

from dd_scrape.bls import CE, OE, SM, discover, fetch, start_run

[e.name for e in discover(SM) if e.kind == "data"]  # ['sm.data.0.Current', 'sm.data.1.AllData', ...]
run = start_run()  # creates .cache/bls_<timestamp>/; run.extracted_at is the dd_extracted_at of everything it writes
for name in CE.defaults:  # the 7 fixed tables, then ce.data.0.AllCESSeries
    print(fetch(CE, name, run=run))  # FetchResult(name, status, src_modified_at, bytes, rows, table)
fetch(OE, "oe.data.0.Current", run=run, from_run=Path(".cache/bls_20261014T123000Z"))
```

`dd_scrape.bls` is one data source of `dd_scrape`; `dd_scrape.cli` is the thin cyclopts entrypoint. Inside it,
`_common.py` is the engine (`discover`, `download`, `sink_bls_to_ducklake`, and `fetch` = download + sink),
`_schemas.py` holds every `pl.Schema`, the null tokens and the `BlsDatabase` descriptors `OE`, `CE` and `SM`: the
directory prefix, the fixed tables' schemas, the `All*` data file, which files are quoted, and the prose files. A name
that is not a file of the database is a `ValueError` before any request; a misspelt data file is an HTTP 404 at fetch
time.

## Behaviour

- **Polite.** Sequential requests over one kept-alive [niquests](https://niquests.readthedocs.io/) session, 1 s before each
  request, `User-Agent: dd-scrape/<version> (<contact>)` (Akamai 403s generic agents). The contact defaults to the
  author; set `DD_SCRAPE_CONTACT=you@example.com` when you run it yourself. Progress is logged with
  [loguru](https://loguru.readthedocs.io/) to stderr.
- **One directory per run, for lineage.** Every `fetch` invocation is a run: its raw downloads land in a fresh
  `.cache/bls_<timestamp>/` (ISO 8601 basic UTC, e.g. `bls_20261107T081500Z`), each file named
  `<name>_<timestamp>.gz` after the server's `Last-Modified` (`ce.series_20261014T123000Z.gz`), gzipped at level 1
  (about 10x smaller; level 6 saves only another fifth at 4x the CPU). polars reads the `.gz` directly, and the gzip
  header carries `Last-Modified` rather than the download time, so the same body always gives the same bytes. Every
  table carries two
  trailing `timestamp with time zone` columns: `dd_extracted_at`, the run's start, and `dd_src_modified_at`, the
  `Last-Modified` of the bytes it came from, so any row can be traced to the exact raw file. Sinking always re-runs
  and replaces the table, so `bls.raw` always matches the newest run.
- **All or nothing per table.** A file is streamed into the lake without ever being held in memory whole. Peak memory
  is mostly per-thread buffers and grows far more slowly than the file: at 16 threads about 1.6-1.75 GB max RSS for a
  350-550 MB data file, 2.8 GB for 4x that, and 3.9 GB for the 1.26 GB `oe.series` (that max RSS includes the file's
  mapped pages from the row-count pass; `set memory_limit` / `threads` on DuckDB if a hard cap matters). The replace
  commits only once every row has been cast and the rows written match an independent count, otherwise it rolls back,
  so a table is always either the previous fetch or this one. A token that fails its cast surfaces as
  `duckdb.InvalidInputException` (a `duckdb.Error`, as is a lake that refuses the write). Each sink opens its own
  short-lived DuckDB connection; the lake's SQLite catalog takes one writer at a time, so files are sunk sequentially.
  Replaced tables' parquet files stay under `duckdata/` until `ducklake_expire_snapshots` /
  `ducklake_cleanup_old_files` clears them.
- **Caching is explicit.** Nothing is cached unless you say against what: `--from-existing DIR` names an earlier run
  directory, and for each file its newest copy there (if any) sets `If-Modified-Since` from the stamp in its name. A
  `304` sinks that copy where it is (nothing is linked or copied, and the new run directory simply has no file for
  it); anything else is downloaded afresh. A download streams to a `.part` sibling and is renamed onto its stamped
  name only once complete, so a partial file never carries a valid stamp. Old run directories can be deleted freely.
- **Two retry layers, one each side of the response.** Before a response is returned, urllib3 retries connection
  failures and 408/429/500/502/503/504 up to 5 times with backoff, honouring `Retry-After`. After it is returned,
  [tenacity](https://tenacity.readthedocs.io/) repeats the whole request up to 4 times (exponential backoff with
  jitter, 5 s to 120 s) when the body fails mid-stream. A final 403/404 is not retried: it is logged, the file is
  skipped, and the run goes on.
- **Untrusted downloads.** The run directories hold only BLS bytes, and only polars reads them. Nothing executes from them.
- **Strict schemas** (`_schemas.py`: one `pl.Schema` per fixed table, `DATA_SCHEMA` for every data file). Every field is
  read as a string, stripped (headers, ids and values are space-padded), then cast strictly, so an unseen token raises
  instead of becoming null. Codes stay strings (`00000000`, `C1`, `11--12`); `ce.industry.naics_code` keeps its `-`
  sentinel; `oe.occupation` is the one file with RFC-4180 quoted fields. Nulls exist only where `NULL_TOKENS` says:
  `*.data.*.value` (`-` = suppressed) and `footnote_codes` (empty). Nothing else is checked: the table is the BLS
  file, typed, plus the two lineage columns.

## Development

```sh
uv run pytest -q && uv run pyrefly check && uv run ruff check && uv run ruff format --check
```
