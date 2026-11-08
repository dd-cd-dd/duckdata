# dd-scrape

Pulls BLS `time.series` databases from `https://download.bls.gov/pub/time.series/` and the QCEW CSV files from
`https://data.bls.gov/cew/data/files/` into the lake's `bls.raw` schema. A `time.series` file is one table named
after the file in lowercase with `_` for `.` (`lake.bls.raw.oe_series`, `lake.bls.raw.ce_data_0_allcesseries`,
`lake.bls.raw.sm_series`, ...), and every fetch replaces the whole table (narwhals over a polars lazy scan, streamed
through `collect_batches()` into one DuckDB `create or replace table` inside one DuckLake transaction). A QCEW file
lands in the one table of its schema, named without the year (every `qcew.<y>_qtrly_singlefile` in
`lake.bls.raw.qcew_qtrly_singlefile`, every annual one in `lake.bls.raw.qcew_annual_singlefile`, each title in its own,
e.g. `lake.bls.raw.qcew_area_titles`), partitioned by its `filename` column, and a fetch replaces only that file's rows
(one DuckLake transaction: `delete ... where filename = <name>`, a whole-partition drop, then `insert`). The `bls.raw`
schema comes from the `incubator/V1__bls_raw_schema.sql` migration and the seven QCEW tables, typed and partitioned by
`filename`, from `incubator/V4__bls_raw_qcew.sql` (the time.series tables are created by their sink), so hatch and
migrate the lake first: `uv run incubate init && uv run incubate migrate`. Run it from the repo root: the lake is
`LAKE` (`ducklake:sqlite:duckdata/catalog.sqlite`, the same as `incubator.lake_database()`) and its data path `duckdata/`, both relative to the working directory, so there
is no option to point it elsewhere. `series_id` is a column, not a table name. See `docs/oews-extraction-plan.md`,
`docs/ces-extraction-plan.md` and `docs/qcew-extraction-plan.md` for why.

| Database | Directory | What | Default `fetch` |
|---|---|---|---|
| `oe` | `/pub/time.series/oe/` | OEWS: occupational employment and wages, annual (`A01`), 25-char ids | 10 fixed tables + `oe.data.1.AllData`, ~1.6 GB |
| `ce` | `/pub/time.series/ce/` | CES National: monthly from 1939 (`M01`..`M12`, `M13` = annual average), S/U, 13-char ids | 7 fixed tables + `ce.data.0.AllCESSeries`, ~356 MB |
| `sm` | `/pub/time.series/sm/` | CES State and Metro Area: monthly, mostly from 1990, 20-char ids | 9 fixed tables + `sm.data.1.AllData`, ~549 MB |
| `qcew` | `data.bls.gov/cew/data/files/<y>/csv/` | QCEW: quarterly (`qtr` 1-4) and annual (`A`) census of UI-covered establishments, employment and wages by area × ownership × NAICS, 1990-, no series_id | 5 titles + every listed `<y>_{qtrly,annual}_singlefile`, ~11 GB zipped / 76 GB CSV, **opt-in** |

The *fixed* tables are the mapping files and the series file of each database, each with its own schema in
its dataset module (`_oews.py`, `_ces.py`, `_qcew.py`). Every other data file (the 54 per-supersector/re-slice `ce.data.*` files, the 85 per-state, per-supersector
and `0.Current` `sm.data.*` files, `oe.data.0.Current`) is a subset of its `All*` file. Each can still be fetched by name.
No code lists them: any `<prefix>.data.*` name is a data file (they all share one schema), and `discover` shows which
ones exist today. `sm/arcsm/` (the frozen SIC-era archive) is out of scope.

`qcew` is not a `time.series` database: BLS retired `time.series/en/` (404), and QCEW is now the program's zipped CSVs.
Its listing is the links of `https://www.bls.gov/cew/downloadable-data-files.htm`: an href is a data file only when it
is exactly the URL the descriptor would build for `qcew.<year>_{qtrly,annual}_singlefile`, so SIC, by-area, by-size
and other products are never picked up, and one HEAD per file gives its size and `Last-Modified`. Each yearly file is
the superset of that year's other products but no file spans years, so every listed year is a default, and the years
of one kind share a table, one `filename` partition each. The five title CSVs (`qcew.area_titles`, `industry_titles`, `ownership_titles`, `size_titles`,
`agglevel_titles`) come from `www.bls.gov/cew/classifications/`. A zip's one member is CRC-checked and gzipped into the
run directory like any other download (a second member is a `ValueError`, a bad CRC a `zipfile.BadZipFile`), with one
change on the way: every QCEW raw file gets a trailing `filename` column (header `"filename"`, every row the BLS file
name, e.g. `"qcew.2024_qtrly_singlefile"`, appended before each line's terminator as the body streams), so every qcew
schema ends in `filename: String` and the yearly files of one kind share a table partitioned by it. The
files are comma-separated with every code double-quoted. Suppression is `disclosure_code = "N"` with every measure
written as `0`, kept as published; an empty `disclosure_code`, `lq_disclosure_code` or `oty_disclosure_code` (disclosed,
no flag) is the only null. Because the full set is about 50 times anything else in the lake, `qcew` is **opt-in**:
the default `--db` is still `oe`, `ce` and `sm`, so `just seed` does not pull it. A bare `--db qcew` downloads only
what BLS has changed since the lake's copy: the current year's zip grows in place each quarter and the previous year
is finalised with the next Q1, so a refresh is typically the page, 78 HEADs and two or three zips. Every other file
is `unchanged`: its rows in the lake already carry the `Last-Modified` BLS serves now (see "Caching is explicit"
below). `--force` downloads and sinks everything regardless; qcew ignores `--from-existing`.

## CLI (run from the repo root)

```sh
uv run dd-scrape bls discover                     # list the oe, ce and sm directories: name, kind (table/data/doc/unknown), size, modified
uv run dd-scrape bls discover --db sm             # one database (repeat --db for several)
uv run dd-scrape bls fetch                        # the defaults of oe, ce and sm (~2.5 GB of downloads)
uv run dd-scrape bls fetch --db ce --db sm        # just the CES defaults
uv run dd-scrape bls discover --db qcew           # the QCEW download page: 5 titles + every yearly singlefile, sized by HEAD
uv run dd-scrape bls fetch qcew.2026_qtrly_singlefile qcew.area_titles   # QCEW is opt-in: name files, or --db qcew for all
uv run dd-scrape bls fetch --db qcew              # every QCEW file BLS changed since the lake's copy (~11 GB into an empty lake)
uv run dd-scrape bls fetch --db qcew --force      # every QCEW file, whatever the lake holds
uv run dd-scrape bls fetch ce.series sm.data.49.VirginIslands oe.release   # any files by name; each goes to its own database
uv run dd-scrape bls fetch --cache .cache         # downloads land in .cache/bls_<timestamp>/
uv run dd-scrape bls fetch --from-existing .cache/bls_20261014T123000Z    # oe/ce/sm: skip files unchanged since that run's copies
uv run dd-scrape bls fetch --help                 # the flags above with their defaults; --cache, --from-existing and --force are FetchArgs' fields
```

`fetch` logs one line per file as it lands (`name  downloaded|not_modified|unchanged  last-modified  bytes  rows ->
lake.bls.raw.table`): `downloaded` is a fresh raw file, sunk; `not_modified` (oe/ce/sm) a `304` against the
`--from-existing` copy, which was sunk; `unchanged` (qcew) a file whose rows in the lake already came from the upload
BLS serves now, neither downloaded nor sunk (0 B, 0 rows). It logs a failed file (including a lake that refuses the
write or the qcew lookup, e.g. one not yet migrated) and carries on, and exits 1 at the end if any file failed.

## Python

```python
from pathlib import Path

from dd_scrape.bls import CACHE_ROOT, CE, CesArgs, OewsArgs, QcewArgs, ces, oews, qcew, start_run

[e.name for e in ces.discover(CE) if e.kind == "data"]  # ['ce.data.0.AllCESSeries', 'ce.data.00a...', ...]
run = start_run(CACHE_ROOT)  # creates .cache/bls_<timestamp>/; run.extracted_at is the dd_extracted_at of everything it writes
for name in oews.defaults():  # the 10 fixed tables, then oe.data.1.AllData (offline: OE has an All* file)
    print(oews.fetch(run, name, OewsArgs()))  # FetchResult(name, status, src_modified_at, bytes, rows, table)
ces.fetch(run, "ce.footnote", CesArgs(dataset="ce", from_existing=Path(".cache/bls_20261014T123000Z")))
qcew.fetch(run, "qcew.2026_qtrly_singlefile", QcewArgs())  # zip -> .gz (+ filename column) -> its rows of lake.bls.raw.qcew_qtrly_singlefile, or "unchanged"
qcew.fetch(run, "qcew.area_titles", QcewArgs(force=True))  # downloaded and sunk whatever the lake holds
qcew.partition_modified("qcew.area_titles")  # the dd_src_modified_at the lake holds for that file (None: never sunk)
qcew.defaults()  # the 5 titles, then every yearly singlefile the download page links (one GET, no HEAD)
```

`dd_scrape.bls` is one data source of `dd_scrape`; `dd_scrape.cli` is the thin cyclopts entrypoint, which dispatches
each `--db` prefix through its `DATASETS` table to the module that owns the database. Each dataset module owns how its
database is pulled, with the same four functions: `discover` (list the files), `defaults` (what a bare fetch pulls),
`download` (one raw file into the run directory, conditionally against an earlier copy) and `fetch` (download, then
sink, taking the module's own args model). `oews` serves `OE` (`OewsArgs`); `ces` serves `CE` and `SM`, its `discover`
and `defaults` taking the descriptor and its `fetch` reading `CesArgs.dataset`; `qcew` serves `QCEW` (`QcewArgs`).
The `fetch` flags are the fields of the shared `FetchArgs` (`cache`, `from_existing`, `force`), which cyclopts exposes
directly as `--cache`, `--from-existing` and `--force` (`Parameter(name="*")` on the class; the flag help is its
`Attributes` section), and each `DATASETS` row holds its module's model with `dataset` set, evolved with those flags
before the call. Not every module reads every flag yet: `from_existing` is oe/ce/sm's, `force` is qcew's, and the
flag help says so. The differences between the datasets are code in those modules, not flags on a descriptor: `oews` and `ces`
parse the IIS `<pre>` directory listing and stream a file straight to gzip, and `oews` alone reads `oe.occupation`
quoted; `qcew` takes its defaults from the links of its download page (no yearly file is a superset of another; its
`discover` HEADs each), decides per file against the lake (`partition_modified`, then a `head` when the lake holds
the file), unpacks the one member of each zip, reads every file comma-separated and quoted, and sinks through its own
`replace_file_partition` into `qcew_table(name)`. `_common.py` holds the primitives
they share, none of which branches on the dataset: the session and the polite, retried request (`polite`, `RETRY`),
runs (`start_run`, `Run`), the gzipped raw file (`store_raw`), the typed read of a file (`typed_file`, which takes the
file's `separator` and whether it is `quoted` explicitly and nulls only its descriptor's `null_tokens`), the
`time.series` sink (`replace_raw_table`, tab-separated, one table per file), the args models (`FetchArgs` and its
per-dataset subclasses), and the name checks (`is_data_file`, `file_schema`, `file_url`).
`_schemas.py` holds what every database shares (the `BlsDatabase` type, `DATA_SCHEMA`, the `time.series` URL and
null-token defaults) and
`_oews.py`, `_ces.py` and `_qcew.py` hold the descriptors `OE`, `CE` and `SM`, and `QCEW` with their schemas: the
prefix, the fixed tables' schemas, the data-file name patterns and their schemas, the `All*` data files (none for
`qcew`), the prose files, the URL template of each file, and the columns that may be null. A name that is not a file of the database is a
`ValueError` before any request; a misspelt data file is an HTTP 404 at fetch time. The offline
`BlsDatabase.defaults` property is what `oews.defaults` and `ces.defaults` return; it stays on the type because
`dd_clean` reads `OE.defaults`, and it raises `ValueError` for `QCEW` (no `All*` superset, so only the listing can
answer).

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
  `Last-Modified` of the bytes it came from, so any row can be traced to the exact raw file. Every file a run gets is
  sunk again, replacing the table (for qcew, the file's rows of it), so `bls.raw` always matches the newest run; the
  one exception is a qcew file that is `unchanged`, whose rows are already the upload BLS serves.
- **All or nothing per table.** A file is streamed into the lake without ever being held in memory whole. Peak memory
  is mostly per-thread buffers and grows far more slowly than the file: at 16 threads about 1.6-1.75 GB max RSS for a
  350-550 MB data file, 2.8 GB for 4x that, and 3.9 GB for the 1.26 GB `oe.series` (that max RSS includes the file's
  mapped pages from the row-count pass; `set memory_limit` / `threads` on DuckDB if a hard cap matters). The replace
  commits only once every row has been cast and the rows written match an independent count, otherwise it rolls back,
  so a table (for qcew, one file's partition of it) is always either the previous fetch or this one. A qcew table is
  never created by the sink: `V4__bls_raw_qcew.sql` declares all seven (columns exactly the typed frame's, NOT NULL
  but the three `*disclosure_code`, partitioned by `filename`), so a lake not migrated through V4 fails the sink with
  `duckdb.CatalogException`. A token that fails its cast surfaces as
  `duckdb.InvalidInputException` (a `duckdb.Error`, as is a lake that refuses the write). Each sink opens its own
  short-lived DuckDB connection; the lake's SQLite catalog takes one writer at a time, so files are sunk sequentially.
  Replaced tables' parquet files stay under `duckdata/` until `ducklake_expire_snapshots` /
  `ducklake_cleanup_old_files` clears them.
- **Caching is explicit.** What a download is compared against is always named. For the `time.series` databases it
  is an earlier run directory, `--from-existing DIR`: each file's newest copy there (if any) sets `If-Modified-Since`
  from the stamp in its name. A `304` sinks that copy where it is (nothing is linked or copied, and the new run
  directory simply has no file for it); anything else, and every file without the flag, is downloaded afresh (they
  do not read `--force` yet). For `qcew` it is the lake itself, and `--from-existing` is ignored: before downloading a
  file, `fetch` reads `max(dd_src_modified_at)` of its `filename` partition (`qcew.partition_modified`, a read-only
  attach); when there is one, a HEAD gets the `Last-Modified` BLS serves now, and if the two are the same instant the
  file is `unchanged` (no GET, no sink, 0 B, 0 rows). A different stamp, earlier or later, or an empty partition (no
  HEAD then) is downloaded and sunk. `--force` skips the lookup and the HEAD and downloads and sinks every file. A
  qcew sink cut short rolls back whole, so the lake always holds a file's previous upload, its new one, or none: a
  run that died is resumed by running it again. A lake not migrated through V4 fails the lookup before any request
  (with `--force`, the sink after the download). A download streams to a `.part` sibling and is renamed onto its
  stamped name only once complete and deleted if it fails, so a partial file never carries a valid stamp nor
  lingers. Old run directories can be deleted freely.
- **Two retry layers, one each side of the response.** Before a response is returned, urllib3 retries connection
  failures and 408/429/500/502/503/504 up to 5 times with backoff, honouring `Retry-After`. After it is returned,
  [tenacity](https://tenacity.readthedocs.io/) repeats the whole request up to 4 times (exponential backoff with
  jitter, 5 s to 120 s) when the body fails mid-stream. A final 403/404 is not retried: it is logged, the file is
  skipped, and the run goes on.
- **Untrusted downloads.** The run directories hold only BLS bytes, and only polars reads them. Nothing executes from them.
- **Strict schemas** (`_schemas.py` and the dataset modules: one `pl.Schema` per fixed table, and per data-file name pattern (`db.data`):
  `DATA_SCHEMA` for every `time.series` `<prefix>.data.*`, `QCEW_QTRLY_SCHEMA`/`QCEW_ANNUAL_SCHEMA` for the qcew
  singlefiles). Every field is read as a string, stripped (headers, ids and values are space-padded), then cast
  strictly, so an unseen token raises instead of becoming null. Codes stay strings (`00000000`, `C1`, `11--12`);
  `ce.industry.naics_code` keeps its `-` sentinel; `oe.occupation` is the one file with RFC-4180 quoted fields. Nulls
  exist only where the descriptor's `null_tokens` says: for oe/ce/sm `*.data.*.value` (`-` = suppressed) and
  `footnote_codes` (empty), and for `qcew` `disclosure_code`, `lq_disclosure_code` and `oty_disclosure_code`
  (empty = disclosed; `N` and `-` stay text, suppressed measures stay `0`). Every `qcew` file is comma-separated and RFC-4180 quoted; QCEW wages are Int64
  (they pass 2^31). Nothing else is checked: the table is the BLS file, typed, plus the two lineage columns.

## Development

```sh
uv run pytest -q && uv run pyrefly check && uv run ruff check && uv run ruff format --check
```
