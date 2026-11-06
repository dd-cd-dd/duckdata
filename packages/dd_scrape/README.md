# dd-scrape

Pulls BLS `time.series` databases from `https://download.bls.gov/pub/time.series/` into `raw/`, one zstd parquet per
BLS file, named after the file: `raw/oe.series.parquet`, `raw/ce.data.0.AllCESSeries.parquet`, `raw/sm.series.parquet`, and so on.
`series_id` is a column, not a file name. See `docs/oews-extraction-plan.md` and `docs/ces-extraction-plan.md` for why.

| Database | Directory | What | Default `fetch` |
|---|---|---|---|
| `oe` | `/pub/time.series/oe/` | OEWS: occupational employment and wages, annual (`A01`), 25-char ids | 11 files, ~1.6 GB |
| `ce` | `/pub/time.series/ce/` | CES National: monthly from 1939 (`M01`..`M12`, `M13` = annual average), S/U, 13-char ids | `ce.data.0.AllCESSeries` + `ce.series` + 6 mappings, ~356 MB (~48 MB gzip on the wire) |
| `sm` | `/pub/time.series/sm/` | CES State and Metro Area: monthly, mostly from 1990, 20-char ids | `sm.data.1.AllData` + `sm.series` + 8 mappings, ~549 MB |

Every other data file (the 54 per-supersector/re-slice `ce.data.*` files, the 85 per-state, per-supersector and
`0.Current` `sm.data.*` files) is a subset of its `All*` file. Each can still be fetched by name. No code lists them:
any `<prefix>.data.*` name is a data file (they all share one schema), and `discover` shows which ones exist today.
`sm/arcsm/` (the frozen SIC-era archive) is out of scope.

## CLI (run from the repo root)

```sh
# OEWS. The bare discover/fetch/inspect commands are aliases of `oews ...` and behave exactly as before.
uv run dd-scrape oews discover                    # list the directory: name, size, modified, kind (table/data/doc/unknown)
uv run dd-scrape oews fetch                       # every table except oe.data.0.Current (identical to 1.AllData)
uv run dd-scrape fetch oe.release oe.areatype     # same as `oews fetch oe.release oe.areatype`
uv run dd-scrape oews fetch --out raw --cache .cache/bls/oe --force
uv run dd-scrape oews inspect OEUM001018000000000000001

# CES (ce national + sm state and metro)
uv run dd-scrape ces discover                     # both listings; --db ce or --db sm for one
uv run dd-scrape ces fetch                        # defaults of both databases (~905 MB on disk)
uv run dd-scrape ces fetch --db ce                # just the ce defaults
uv run dd-scrape ces fetch ce.series sm.data.49.VirginIslands   # any file by name; each goes to its own database
uv run dd-scrape ces fetch --out raw --cache-root .cache/bls --force   # downloads land in .cache/bls/ce and .cache/bls/sm
uv run dd-scrape ces inspect CES0000000001        # 13-char ce id or 20-char sm id; labels and rows from raw/ if present

uv run dd-scrape --verbose ces fetch ...          # DEBUG: response status and headers
```

## Python

```python
from pathlib import Path

from dd_scrape.bls import CACHE_ROOT, CE, OE, SM, ces, discover, fetch, oews

# FetchResult(name, status, bytes, rows, parquet), one per file as it lands in raw/
for result in fetch(CE, ["ce.footnote", "ce.series"], cache=CACHE_ROOT / CE.prefix):
    print(result)
results = list(fetch(SM, SM.defaults, cache=Path(".cache/bls/sm")))  # a lazy iterator: consume it
ces.parse_series_id("SMU19197802023800001")  # SmSeriesId(survey='SM', seasonal='U', state_code='19', ...)
oews.parse_series_id("OEUM001018000000000000001")  # SeriesId(survey='OE', seasonal='U', areatype_code='M', ...)
```

`dd_scrape.bls` is one data source of `dd_scrape`; `dd_scrape.cli` is the thin cyclopts entrypoint. Inside it,
`_common.py` is the engine (HTTP, cache, scan, sink, invariants). `oews.OE`, `ces.CE` and `ces.SM` are `Database`
descriptors, which hold the null tokens, `series_id` layout, footnote sets and the schemas of the *fixed* tables
(mapping files and the series file, a Literal per database in `_schemas.py`, which holds every `pl.Schema`). Data files
are not enumerated: `data_file("ce", "ce.data.Goog")` validates a name against the `<prefix>.data.*` pattern and
returns a `DataFile`; every engine function takes `T | DataFile`. Every engine function takes the descriptor first, so
`fetch(CE, ["sm.series"], ...)` is a type error, and a `DataFile` of another database is a `ValueError` before any
request. A misspelt data file is a 404 at fetch time.

## Behaviour

- **Polite.** Sequential requests over one kept-alive [niquests](https://niquests.readthedocs.io/) session, 1 s between
  requests, `User-Agent: dd-scrape/<version> (<contact>)`, redirects not followed.
  The contact defaults to the author; set `DD_SCRAPE_CONTACT=you@example.com` when you run it yourself.
  Progress and retries are logged with [loguru](https://loguru.readthedocs.io/) to stderr (`--verbose` for DEBUG).
- **Compressed transfer.** Requests send `Accept-Encoding: gzip`. A gzip body is inflated as it streams, and the
  gzip trailer (CRC32 + length) must check out, so a truncated download is caught even when the response is chunked with no
  `Content-Length`. Most files over a few hundred KB arrive that way. An identity body is checked against `Content-Length` when there is one.
  Any other encoding is refused. The cache always holds the decompressed file.
- **Conditional.** `<cache>/<name>.meta.json` stores `Last-Modified`, and the next run sends `If-Modified-Since`. A `304` skips the download.
  Conversion always re-runs, so `raw/` always matches the cache.
- **Untrusted downloads.** The cache directories (`.cache/bls/<db>`) hold only BLS bytes, and only polars reads them. Nothing executes from them.
- **Retries** (tenacity): 5 attempts with exponential backoff and jitter (capped at 300 s, never sooner than a numeric
  `Retry-After` on 429/503) on HTTP 408, 429, 500, 502, 503, 504; on network failures before the response (DNS, unreachable,
  refused, reset, timeout, TLS handshake); and on failures mid-body (reset, timeout, TLS errors, truncated, short or corrupt bodies).
  The body is streamed undecoded (`Response.iter_raw`) and inflated by `zlib`, so the wire-byte count and the gzip trailer check see exactly what the server sent.
  Every other status (403, 404, ...) and TLS certificate errors fail immediately. A local disk error is never retried.
- **Keeps going, except on a host refusal.** `fetch` and `discover` report a failed file or listing on stderr, move on
  to the next, and exit 1 if any failed. A 403, or a 429/503 that outlives every retry, refuses the client rather than
  one file, so it stops the whole run (both `ce` and `sm`) and names the requests it did not send.
- **Atomic.** Downloads and parquet files are written as `.part` and renamed only after they pass the checks.
- **Strict schemas** (`_schemas.py`: `db.schemas` per fixed table, `DATA_SCHEMA` for every data file). Every column is read as a string, stripped (the ids and values are space-padded), then cast strictly, so an unseen token raises instead of becoming null.
  Codes stay strings (`00000000`, `C1`, `11--12`). `ce.industry.naics_code` keeps its `-` sentinel.
  Nulls exist only where `db.nullable` documents them: `*.data.*.value` (`-` = suppressed) and `footnote_codes` (empty).
  Each written file is re-scanned to check that:
  - no undocumented column has nulls;
  - data files: `value` is null exactly when the footnote explains it (oe `4 5 8`, ce `A`, sm never), every footnote is
    in the database's set, `period` is valid (oe `A01`, CES `M01`..`M13`), `M13` appears only on `U` series, and every
    `series_id` has the database's length and prefix. ce also checks that quarterly datatypes `19 20 25 36 37` appear only in `M03 M06 M09 M12`;
  - series files: each id equals the concatenation of its code columns, the length is exact, `begin_period`/`end_period`
    are valid, `footnote_codes` is in the series set (oe `1 2 3`, ce `I`, sm none), and for CES `supersector_code == industry_code[:2]`;
  - every raw line (blank ones included) has the right field count, and the parquet has the same row count as the source.

## Development

```sh
uv run pytest && uv run pyrefly check && uv run ruff check && uv run ruff format --check
```
