# dd-scrape

Pulls BLS `time.series` databases from `https://download.bls.gov/pub/time.series/` into `raw/`, one zstd parquet per
BLS file, named after the file: `raw/oe.series.parquet`, `raw/ce.data.0.AllCESSeries.parquet`, `raw/sm.series.parquet`, and so on.
`series_id` is a column, not a file name. See `docs/oews-extraction-plan.md` and `docs/ces-extraction-plan.md` for why.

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
uv run dd-scrape bls fetch                        # the defaults of oe, ce and sm (~2.5 GB on disk)
uv run dd-scrape bls fetch --db ce --db sm        # just the CES defaults
uv run dd-scrape bls fetch ce.series sm.data.49.VirginIslands oe.release   # any files by name; each goes to its own database
uv run dd-scrape bls fetch --out raw --cache .cache/bls --force            # downloads land in .cache/bls/{oe,ce,sm}
uv run dd-scrape --verbose bls fetch ...          # DEBUG: response status and headers
```

`fetch` prints one line per file as it lands (`name  downloaded|not_modified  bytes  rows -> raw/name.parquet`), logs a
failed file and carries on, and exits 1 at the end if any file failed.

## Python

```python
from pathlib import Path

from dd_scrape.bls import CACHE_ROOT, CE, OE, SM, discover, fetch

[e.name for e in discover(SM) if e.kind == "data"]  # ['sm.data.0.Current', 'sm.data.1.AllData', ...]
for name in CE.defaults:  # the 7 fixed tables, then ce.data.0.AllCESSeries
    print(fetch(CE, name, cache=CACHE_ROOT / CE.prefix))  # FetchResult(name, status, bytes, rows, parquet)
fetch(OE, "oe.data.0.Current", cache=CACHE_ROOT / "oe", out=Path("raw"), force=True)
```

`dd_scrape.bls` is one data source of `dd_scrape`; `dd_scrape.cli` is the thin cyclopts entrypoint. Inside it,
`_common.py` is the engine (HTTP, cache, scan, sink), `_schemas.py` holds every `pl.Schema` and the null tokens, and
`OE`, `CE` and `SM` are `Database` descriptors: the directory prefix, the fixed tables' schemas, the `All*` data file,
which files are quoted, and the prose files. A name that is not a file of the database is a `ValueError` before any
request; a misspelt data file is an HTTP 404 at fetch time.

## Behaviour

- **Polite.** Sequential requests over one kept-alive [niquests](https://niquests.readthedocs.io/) session, 1 s before each
  request, `User-Agent: dd-scrape/<version> (<contact>)` (Akamai 403s generic agents). The contact defaults to the
  author; set `DD_SCRAPE_CONTACT=you@example.com` when you run it yourself. Progress and retries are logged with
  [loguru](https://loguru.readthedocs.io/) to stderr (`--verbose` for DEBUG).
- **Cached by mtime.** The raw download is kept at `.cache/bls/<db>/<name>` with its mtime set to the server's
  `Last-Modified`; the next run sends it back as `If-Modified-Since` and a `304` keeps the file. `--force` downloads
  unconditionally. Conversion always re-runs (it is fast), so `raw/` always matches the cache. A download that fails
  part-way is deleted, so a partial file can never pass as the cached one.
- **Retries.** niquests/urllib3 retry connection failures and 408/429/500/502/503/504 up to 5 times with backoff,
  honouring `Retry-After`; on top, [tenacity](https://tenacity.readthedocs.io/) retries the whole request up to 4 times
  (exponential backoff with jitter, 5 s to 120 s) when the body fails mid-stream. A final 403/404 is not retried: it is
  logged, the file is skipped, and the run goes on.
- **Untrusted downloads.** The cache directories hold only BLS bytes, and only polars reads them. Nothing executes from them.
- **Strict schemas** (`_schemas.py`: one `pl.Schema` per fixed table, `DATA_SCHEMA` for every data file). Every field is
  read as a string, stripped (headers, ids and values are space-padded), then cast strictly, so an unseen token raises
  instead of becoming null. Codes stay strings (`00000000`, `C1`, `11--12`); `ce.industry.naics_code` keeps its `-`
  sentinel; `oe.occupation` is the one file with RFC-4180 quoted fields. Nulls exist only where `NULL_TOKENS` says:
  `*.data.*.value` (`-` = suppressed) and `footnote_codes` (empty). Nothing else is checked: the parquet is the BLS
  file, typed.

## Development

```sh
uv run pytest -q && uv run pyrefly check && uv run ruff check && uv run ruff format --check
```
