# dd-scrape

Pulls BLS `time.series` databases from `https://download.bls.gov/pub/time.series/` and the QCEW CSV files from
`https://data.bls.gov/cew/data/files/` into the lake's raw layer, `lake.raw.<source>.<dataset>.<table>`: for BLS one
schema per database (`oe` -> `lake.raw.bls.oews`, `ce` -> `lake.raw.bls.ces`, `sm` -> `lake.raw.bls.sae`, `qcew` ->
`lake.raw.bls.qcew`; `bls_dataset`). A `time.series` file is one table named by the file name after its first dot, in
lowercase with `_` for `.` (`oe.series` -> `lake.raw.bls.oews.series`, `ce.data.0.AllCESSeries` ->
`lake.raw.bls.ces.data_0_allcesseries`, `sm.series` -> `lake.raw.bls.sae.series`, ...; `bls_table`), and every sink
replaces the whole table (a polars lazy scan, streamed
through `collect_batches()` into one DuckDB `create or replace table` inside one DuckLake transaction). A QCEW file
lands in the one table of its schema, named without the year (every `qcew.<y>_qtrly_singlefile` in
`lake.raw.bls.qcew.qtrly_singlefile`, every annual one in `lake.raw.bls.qcew.annual_singlefile`, each title in its own,
e.g. `lake.raw.bls.qcew.area_titles`), partitioned by its `filename` column, and a fetch replaces only that file's rows
(one DuckLake transaction: `delete ... where filename = <name>`, a whole-partition drop, then `insert`). The layers and
sources come from the `incubator/V1__lake.sql` migration, each dataset's schema from its own file
(`V2__raw_bls_oews.sql`, `V3__raw_bls_ces.sql`, `V4__raw_bls_sae.sql`) and the seven QCEW tables, typed and partitioned
by `filename`, from `V5__raw_bls_qcew.sql` (the time.series tables are created by their sink), so hatch and
migrate the lake first: `uv run incubate init && uv run incubate migrate`. Run it from the repo root: the lake is
`duckdata.LAKE` (`ducklake:postgres:`, the same as `incubator.lake_database()`) and its data path `duckdata/`, relative to the working directory, so there
is no option to point it elsewhere. `series_id` is a column, not a table name. Source file names never change: the CLI,
the cache and the `filename` column spell a file as BLS does (`oe.series`, `sm.data_type`,
`qcew.2024_qtrly_singlefile`), and `--db` takes BLS's own database codes. See `docs/dev/ARCHITECTURE.md` for the
layout and each dataset's file under `docs/sourcing/bls/` for its source. HMDA, FRED's catalog and FRED series have
their own sections below.

OEWS also has a second source, because its `time.series` directory only ever holds the current release: the yearly
all-data workbooks at `https://www.bls.gov/oes/special-requests/oesm<YY>all.zip` (May 2011 on), each its own all-text
table (`oe.oesm19all` -> `lake.raw.bls.oews.oesm19all`). See "OEWS history" below.

| Database | Directory | What | Default `fetch` |
|---|---|---|---|
| `oe` | `/pub/time.series/oe/` | OEWS: occupational employment and wages, annual (`A01`), 25-char ids | 10 fixed tables + `oe.data.1.AllData`, ~1.6 GB, then every `oe.oesm<YY>all` history workbook `tables.htm` links (15 zips, ~1.1 GB) |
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
is exactly the URL `_qcew.file_url` builds for `qcew.<year>_{qtrly,annual}_singlefile`, so SIC, by-area, by-size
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
is `unchanged`: its rows in the lake already carry the `Last-Modified` BLS serves now (see "The lake is the
baseline" below; oe, ce and sm work the same way). `--force` downloads and sinks everything regardless.

## CLI (run from the repo root)

```sh
uv run dd-scrape bls discover                     # list the oe, ce and sm directories: name, kind (table/data/doc/unknown), size, modified
uv run dd-scrape bls discover --db sm             # one database (repeat --db for several)
uv run dd-scrape bls fetch                        # the defaults of oe, ce and sm BLS changed since the lake's copy (~3.6 GB into an empty lake)
uv run dd-scrape bls fetch --force                # the defaults of oe, ce and sm, whatever the lake holds
uv run dd-scrape bls fetch --db ce --db sm        # just the CES defaults
uv run dd-scrape bls discover --db qcew           # the QCEW download page: 5 titles + every yearly singlefile, sized by HEAD
uv run dd-scrape bls fetch qcew.2026_qtrly_singlefile qcew.area_titles   # QCEW is opt-in: name files, or --db qcew for all
uv run dd-scrape bls fetch --db qcew              # every QCEW file BLS changed since the lake's copy (~11 GB into an empty lake)
uv run dd-scrape bls fetch --db qcew --force      # every QCEW file, whatever the lake holds
uv run dd-scrape bls fetch --year 2025            # QCEW only: that year's annual and quarterly files (repeat --year; not with names)
uv run dd-scrape bls fetch --quarter 2026-Q2      # QCEW only: the year's zip whole, but only that quarter's rows compared, replaced
                                                  # (plus any quarter of the file the lake holds no row of; repeat --quarter)
uv run dd-scrape bls fetch ce.series sm.data.49.VirginIslands oe.release   # any files by name; each goes to its own database
uv run dd-scrape bls fetch oe.oesm11all oe.oesm19all   # OEWS history: the May 2011 and May 2019 all-data workbooks, one table each
uv run dd-scrape bls fetch --cache .cache         # downloads land in .cache/raw/bls/<oews|ces|sae|qcew>/<timestamp>/
uv run dd-scrape bls fetch --help                 # the flags above with their defaults; --force is FetchArgs' field
```

What a command returns goes to stdout, one record per line with no log prefix, so it pipes
(`dd-scrape bls discover | sort`, `... > files.txt`, `... 2>/dev/null`); progress (the run directory, each
`GET`/`HEAD`) and failures go to stderr through [loguru](https://loguru.readthedocs.io/). `dd-scrape ffiec hmda` does
the same.

`discover` prints one line per file (`name  kind  bytes  last-modified`). `fetch` prints one line per file as it
lands (`name  downloaded|unchanged  last-modified  bytes  rows -> lake.raw.bls.<dataset>.<table>`): `downloaded` is a fresh raw
file, sunk; `unchanged` a file whose rows in the lake already came from the upload BLS serves now, neither downloaded
nor sunk (0 B, 0 rows). It logs a failed file (including a lake that refuses the write or the lookup, e.g. one not
yet migrated) and carries on, and exits 1 at the end if any file failed.

## Python

```python
from datetime import UTC, datetime

from dd_scrape.bls import CACHE_ROOT, CE, CesArgs, OewsArgs, QcewArgs, Run, bls_dataset, bls_table, ces, effective_date, oews, qcew, table_as_at

[e.name for e in ces.discover(CE) if e.kind == "data"]  # ['ce.data.0.AllCESSeries', 'ce.data.00a...', ...]
run = Run(datetime.now(UTC).replace(microsecond=0), CACHE_ROOT)  # run.sourced_at is the dd_sourced_at of everything it writes
run.dir("bls.oews").mkdir(parents=True)  # .cache/raw/bls/oews/<timestamp>/, where its oe files land (no exist_ok: a run owns its directories)
run.dir("bls.ces").mkdir(parents=True)  # one run shares one stamp across its dataset directories
run.dir("bls.qcew").mkdir(parents=True)
bls_dataset("ce.footnote"), bls_table("ce.footnote")  # ('bls.ces', 'lake.raw.bls.ces.footnote'); ValueError for an unknown prefix
for name in oews.defaults():  # the 10 fixed tables, oe.data.1.AllData, then the history workbooks (one GET of tables.htm; OE.defaults is the offline part)
    print(oews.fetch(run, name, OewsArgs()))  # FetchResult(name, status, as_at, bytes, rows, table)
ces.fetch(run, "ce.footnote", CesArgs(dataset="ce"))  # "unchanged" when lake.raw.bls.ces.footnote came from the upload served now
ces.fetch(run, "ce.footnote", CesArgs(dataset="ce", force=True))  # downloaded and sunk whatever the lake holds
table_as_at(CE, "ce.footnote")  # the dd_as_at_date of lake.raw.bls.ces.footnote (None: no such table yet)
oews.fetch(run, "oe.oesm19all", OewsArgs())  # zip -> its .xlsx, gzipped -> lake.raw.bls.oews.oesm19all, every cell text, or "unchanged"
qcew.fetch(run, "qcew.2026_qtrly_singlefile", QcewArgs())  # zip -> .gz (+ filename column) -> its rows of lake.raw.bls.qcew.qtrly_singlefile, or "unchanged"
qcew.fetch(run, "qcew.area_titles", QcewArgs(force=True))  # downloaded and sunk whatever the lake holds
qcew.partition_as_at("qcew.area_titles")  # the dd_as_at_date the lake holds for that file (None: never sunk)
effective_date("ce.data.0.AllCESSeries", datetime(2026, 11, 10, 13, 30, tzinfo=UTC))  # the pl.Expr every sink stamps dd_effective_date with; ValueError for an unknown name shape
qcew.defaults()  # the 5 titles, then every yearly singlefile the download page links (one GET, no HEAD)
```

`dd_scrape.bls`'s `app` (the `dd-scrape bls` commands, registered on the root app in `dd_scrape.cli`) sends each `--db`
prefix, and each named file by the text before its first dot, to the module that owns its database (`oews`, `ces`,
`qcew`). Before the run starts, that database's `file_schema` (`_common.file_schema` for
`ce` and `sm`, `oews.file_schema` for `oe`, `qcew.file_schema` for `qcew`) rejects any name it does not have. Each module has `discover`,
`defaults`, `download` and `fetch`; how the datasets differ is code in those modules, not flags on a descriptor.
`_common.py` holds what they share; the run model (`Run`, `RawFile`, `FetchResult`, `CACHE_ROOT`, `RUN_STAMP`) is
`dd_scrape._run`'s, shared with HMDA and re-exported from `dd_scrape.bls`.

## Behaviour

- **Polite.** Sequential requests over one kept-alive [niquests](https://niquests.readthedocs.io/) session, 1 s before each
  request, `User-Agent: dd-scrape/<version> (<contact>)` (Akamai 403s generic agents). The contact defaults to the
  author; set `DD_SCRAPE_CONTACT=you@example.com` when you run it yourself. Progress (each request, the run directory)
  is logged with [loguru](https://loguru.readthedocs.io/) to stderr; results are printed to stdout.
- **One directory per run and dataset, for lineage.** Every `fetch` invocation is a run: its raw downloads land in a
  fresh `.cache/raw/bls/<dataset>/<timestamp>/` per dataset it touches (ISO 8601 basic UTC, e.g.
  `.cache/raw/bls/ces/20261107T081500Z/`; the cache mirrors the lake path `lake.raw.bls.<dataset>`), each file named
  `<name>_<timestamp>.gz` after the server's `Last-Modified` (`ce.series_20261014T123000Z.gz`). One `fetch` over
  several datasets shares one timestamp across its dataset directories; they are created before the first request,
  and one that already exists is an error (two runs of one dataset in the same second must not share a directory).
  Files are gzipped at level 1
  (about 10x smaller; level 6 saves only another fifth at 4x the CPU). polars reads the `.gz` directly, and the gzip
  header carries `Last-Modified` rather than the download time, so the same body always gives the same bytes. Every
  table ends with three lineage columns, never null (`docs/dev/ARCHITECTURE.md`, "Lineage"): `dd_effective_date`
  (`date`), the first day of the month BLS schedules the row's first release in; `dd_as_at_date` (`timestamp with
  time zone`), the `Last-Modified` of the bytes it came from; and `dd_sourced_at` (`timestamp with time zone`), the
  run's start. The last two are a raw file's name and its run directory's, so any row can be traced to the exact raw
  file. Every file a run
  downloads is sunk, replacing the table (for qcew, the file's rows of it), so `lake.raw.bls` always holds the upload BLS
  served at the last fetch; a file that is `unchanged` is neither downloaded nor sunk, its rows already being that
  upload, so a run directory holds only the files that changed.
- **Effective date.** `effective_date(name, as_at)` (`_common.py`) is the one derivation for every BLS file, chosen by
  the shape of the file name, and every sink appends it with `dd_scrape._lineage.stamp` after the typed cast:

  | File | `dd_effective_date` | Example |
  |---|---|---|
  | `oe.data.*` | per row: `A01` (May) of `year` -> April of `year + 1` | `(2025, A01)` -> `2026-04-01` |
  | `oe.oesm<YY>all` | constant, from the file name: April of 20YY + 1 (the workbook has no year column) | `oe.oesm24all` -> `2025-04-01` |
  | `ce.data.*`, `sm.data.*` | per row: the month after; `M13` (annual average) -> January of `year + 1` | `(2026, M10)` -> `2026-11-01` |
  | `qcew.<year>_qtrly_singlefile` | per row, by `qtr`: August, December, March of `year + 1`, June of `year + 1` | `(2025, 4)` -> `2026-06-01` |
  | `qcew.<year>_annual_singlefile` | per row: June of `year + 1` | `2025` -> `2026-06-01` |
  | any other `oe`/`ce`/`sm` file, `qcew.*_titles` | no period: the UTC date of `dd_as_at_date` | `ce.period` -> `2019-11-01` |

  It is nominal: a late release, a revision or a re-upload never moves a period row's date (that moves
  `dd_as_at_date`). The mapping is strict: an unknown period code raises in polars, a name of no known shape
  (`xx.series`, the year-less `qcew.qtrly_singlefile`) is a `ValueError`, and a null `year` or period gives a null
  date, which fails the sink. `oews` also refuses, before its sink commits, an `oe.release` whose `description` does
  not start with `May `: the constant that `A01` is May.
- **Never null.** A table the sink creates (`oe`, `ce`, `sm`) gets `alter table ... set not null` on the three lineage
  columns in the sink's transaction, on every sink; the qcew and hmda tables declare them `not null` in their
  migrations. A null in any of them rolls the sink back.
- **All or nothing per table.** A file is streamed into the lake without ever being held in memory whole. Peak memory
  is mostly per-thread buffers and grows far more slowly than the file: at 16 threads about 1.6-1.75 GB max RSS for a
  350-550 MB data file, 2.8 GB for 4x that, and 3.9 GB for the 1.26 GB `oe.series` (that max RSS includes the file's
  mapped pages from the row-count pass; `set memory_limit` / `threads` on DuckDB if a hard cap matters). The replace
  commits only once every row has been cast and the rows written match an independent count, otherwise it rolls back,
  so a table (for qcew, one file's partition of it) is always either the previous fetch or this one. A qcew table is
  never created by the sink: `V5__raw_bls_qcew.sql` declares all seven (columns exactly the typed frame's, NOT NULL
  but the three `*disclosure_code`, partitioned by `filename`), so a lake not migrated through V5 fails the sink with
  `duckdb.CatalogException`. A token that fails its cast surfaces as
  `duckdb.InvalidInputException` (a `duckdb.Error`, as is a lake that refuses the write). Each sink opens its own
  short-lived connection (`duckdata.open_lake("write")`) and writes in one `duckdata.transaction`; files are sunk sequentially.
  Replaced tables' parquet files stay under `duckdata/` until `ducklake_expire_snapshots` /
  `ducklake_cleanup_old_files` clears them.
- **The lake is the baseline.** What a download is compared against is what the lake already holds, never an earlier
  run directory: every row carries the `Last-Modified` of the upload it came from (`dd_as_at_date`), and one sink
  writes a table (for qcew, a file's `filename` partition) whole, so that stamp is one per file. Before downloading a
  file, `fetch` reads it on a read-only attach: `max(dd_as_at_date)` of the file's table for oe, ce and sm
  (`table_as_at`, which finds the table through `duckdata.tables`; a table that does not exist yet, which the sink
  would create, holds nothing) and of its partition
  for qcew (`qcew.partition_as_at`). When there is one, a HEAD gets the `Last-Modified` BLS serves now, and if the
  two are the same instant the file is `unchanged` (no GET, no sink, 0 B, 0 rows). A different stamp, earlier or
  later, or nothing held (no HEAD then) is downloaded and sunk: the lake follows the server, rollbacks included. That
  is why it is a HEAD and an equality test rather than an `If-Modified-Since` GET: `download.bls.gov` answers `304` to
  any date at or after the file's, so a conditional GET would keep the newer rows of a file BLS rolled back. The HEAD
  costs one request per file the lake holds, the same as a `304` for a file that has not changed, and one extra only
  for a file that has. `--force` skips the lookup and the HEAD and downloads and sinks every file. A sink cut short
  rolls back whole, so the lake always holds a file's previous upload, its new one, or none: a run that died is resumed
  by running it again (the one file whose download completed but whose sink did not is downloaded again). A lake
  without the file's dataset schema (`lake.raw.bls.oews`, ...), or for qcew not migrated through V5, fails the lookup
  before any request (with
  `--force`, the sink after the download). A download streams through gzip onto its stamped name and is deleted if
  it fails, so a failed download leaves nothing behind. Old run directories can be deleted freely: nothing reads them
  again.
- **Two retry layers, one each side of the response.** Before a response is returned, urllib3 retries connection
  failures and 408/429/500/502/503/504 up to 5 times with backoff, honouring `Retry-After`. After it is returned,
  [tenacity](https://tenacity.readthedocs.io/) repeats the whole request up to 4 times (exponential backoff with
  jitter, 5 s to 120 s) when the body fails mid-stream. A final 403/404, or a 429/503 urllib3 gave up on, is not
  retried: it is logged, the file is skipped, and the run goes on.
- **Untrusted downloads.** The run directories hold only BLS bytes, and only polars reads them. Nothing executes from them.
- **Strict schemas** (`_schemas.py` and the dataset modules: one `pl.Schema` per fixed table, and per kind of data
  file: `DATA_SCHEMA` for every `time.series` `<prefix>.data.<stem>`, `QCEW_QTRLY_SCHEMA`/`QCEW_ANNUAL_SCHEMA` for the
  two yearly qcew kinds, which `_qcew` recognises). Every field is read as a string, stripped (headers, ids and values are space-padded), then cast
  strictly, so an unseen token raises instead of becoming null. Codes stay strings (`00000000`, `C1`, `11--12`);
  `ce.industry.naics_code` keeps its `-` sentinel; `oe.occupation` is the one file with RFC-4180 quoted fields. Nulls
  exist only where each sink says: for oe/ce/sm `*.data.*.value` (`-` = suppressed) and
  `footnote_codes` (empty), and for `qcew` `disclosure_code`, `lq_disclosure_code` and `oty_disclosure_code`
  (empty = disclosed; `N` and `-` stay text, suppressed measures stay `0`). Every `qcew` file is comma-separated and RFC-4180 quoted; QCEW wages are Int64
  (they pass 2^31). Nothing else is checked: the table is the BLS file, typed, plus the three lineage columns.

## OEWS history (`oe.oesm<YY>all`)

`/pub/time.series/oe/` holds one release (May 2025 today), so earlier years come from the all-data workbooks BLS
links on `https://www.bls.gov/oes/tables.htm`: one zip per year from May 2011, 15 today, ~1.13 GB and 6.2 million
rows in all. They are `oe` files like any other: listed by `discover` as `data` (one GET of the page, one HEAD per
zip), part of oe's defaults, fetched by name, compared with the lake by `Last-Modified`, replaced whole. The
differences are in `_oews.py`:

- **Names.** `oe.oesm<YY>all`, two ASCII digits, matched whole before any request or write; table
  `lake.raw.bls.oews.oesm<YY>all`. The per-level zips (`oesm25nat`, ...) and 1997 to 2010 (which have no all-data
  file) are not history files. No migration: like every `lake.raw.bls.oews` table, the sink creates it.
- **Download.** Neither the HEAD nor the GET follows redirects and only a 200 counts: BLS answers a zip it does not
  have with a 301 to its home page. The zip (80 MB at most) is read in memory and must hold exactly one `.xlsx`
  (its inner path drifts by year); that member, CRC-checked, is what lands gzipped in the run directory.
- **Read.** The first sheet by position, header in row 0, every cell as text, by `fastexcel` (calamine). The header
  is stripped, lowercased, spaces made `_`, and four drifted spellings renamed (`group` -> `o_group`, `loc_q` ->
  `loc_quotient`, `pct_tot` -> `pct_total`, `jobs_1000_orig` -> `jobs_1000`); it must then be exactly the year's
  columns in order (29 for 2011 to 2016, 30 from 2017 with `i_group`, 31 in 2020 with `prim_state`, 32 from 2021
  with `pct_rpt`), else the sink fails.
- **Cells.** Stripped; an empty one is null (BLS writes "unset" as a space, an empty string or nothing, depending on
  the year); everything else is as published. The sentinels `*`, `**`, `#` and `~` stay text, `annual` / `hourly`
  stay `1` or `TRUE`, numbers are the strings calamine renders (`0.064`, `204350`). Every column is `varchar` and
  nullable; there is no `year` column (the table name carries it). Decoding is `dd_clean`'s job.
- **Cost.** About 8 s and 1.1 to 1.3 GB peak RSS per workbook. BLS re-posts every zip at each release, so once a
  year all of them are `downloaded` again; otherwise a refresh is the page and one HEAD per zip.

See the "History" section of
`docs/sourcing/bls/OEWS_occupational_employment_and_wage_statistics.md`.

## HMDA (`dd-scrape ffiec hmda`, `dd_scrape.ffiec.hmda`)

The national loan-level HMDA files from `https://files.ffiec.cfpb.gov` (anonymous HTTPS, no account) into the
lake's `lake.raw.ffiec.hmda` schema: the 2018+ public LAR (99 columns, one row per loan or application) and its transmittal
sheet (TS, 10 columns, one row per filer), for the frozen yearly `snapshot` product and the weekly rebuilt `dynamic`
one. Files are named `hmda.<snapshot|dynamic>_<year>_<lar|ts>`, a grammar every name passes, matched whole, before
any request or write. There is no listing: URLs are built from fixed patterns and discovery HEADs each product's TS
and LAR year by year from 2018 up to the first year with neither. Every LAR file lands in `lake.raw.ffiec.hmda.lar`, every TS in `lake.raw.ffiec.hmda.ts`
(both declared by `incubator/V6__raw_ffiec_hmda.sql`), one `filename` partition per file, so snapshot and dynamic rows of
one year sit side by side. The package is self-contained (own session, retry and sink; nothing from `dd_scrape.bls`): it shares only the run
model of `dd_scrape._run`, so its downloads land in `.cache/raw/ffiec/hmda/<stamp>/` (`run.dir("ffiec.hmda")`). The
source is `ffiec`, as in `docs/sourcing/ffiec`, and `dd_scrape.ffiec` holds the `dd-scrape ffiec` app that registers it. See
`docs/sourcing/ffiec/HMDA_home_mortgage_disclosure_act.md`.

- **Download.** One streamed GET, spooled in 1 MiB chunks into an anonymous temporary file in the run directory
  (up to ~1.5 GB of disk, no RAM) and checked against `Content-Length`; `zipfile` then picks the one member that is
  not a directory or under `__MACOSX/` (ZIP64 and data descriptors need nothing special), and its deflate stream is
  copied as is between a gzip header (stamped with `Last-Modified`) and the central directory's CRC and size into
  `<name>_<Last-Modified>.gz`: no inflate, no recompression, and the `.gz` is the zip's size less its headers (224 B
  less for the 2025 snapshot LAR). A member is never on disk un-gzipped; a short body, a member that is not plain
  deflate, or 0/2+ members is a `ValueError` and leaves no `.gz`; a corrupt stream or CRC passes the download and is
  found by the sink's line pass, before the lake is opened.
- **Close to source.** Every column is text but `activity_year` (Int16, and it must be the name's year) and the TS
  `lar_count` (Int64). Sentinels (`NA`, `Exempt`, `1111`, `8888`, `9999`), ranges (`20%-<30%`), leading zeros and
  unnormalised numbers (`275000.0`, `36.2800000000000011`) are kept verbatim, empty fields stay `""` (the 2018/2019
  snapshots' literal `""` reads as `""` too), and every lake column is NOT NULL. The one header difference, the 2018
  snapshot's `loan_to_value_ratio`, is renamed `combined_loan_to_value_ratio`; any other drift is refused.
- **Sink.** One pass over the `.gz`'s physical lines first counts the rows and refuses, before the lake is opened,
  any row without exactly the kind's number of fields (polars alone would pad a short row with `""`) or not of the
  name's year. polars then streams the `.gz` into one DuckLake transaction (`delete` the partition, `insert ... by
  name`, DuckDB at 2 threads and a 65,536-row partitioned flush, which at its defaults would hold about 6 GB per
  million rows), committed only when the rows written equal that count; a non-integer `lar_count` or a count mismatch
  rolls back and leaves the previous partition. Measured on the 2025 snapshot LAR (13,543,606 rows, equal to the TS
  `sum(lar_count)`): 1 min 27 s and 4.33 GB peak RSS for the whole `fetch`. **Lineage**: every row's `dd_effective_date` is March 1 of the year after the
  file's activity year (the filing deadline, 12 CFR 1003.5(a)), so `hmda.snapshot_2025_lar` and `hmda.dynamic_2025_lar`
  both carry `2026-03-01` and differ in `dd_as_at_date`, their zips' `Last-Modified`; `dd_sourced_at` is the run's
  start. **Lake as baseline**: a file whose partition already carries
  the `Last-Modified` served now (its `dd_as_at_date`) is `unchanged` (one HEAD, no GET); `--force` skips that check (the lake is still read first, so an unmigrated lake
  fails before any GET).
- **Everything by default.** A bare `ffiec hmda fetch` is every published file: both products, 2018-2025 today, 32 zips and
  ~15.4 GB (~7.7 GB per product). `--product` and `--year` filter what discovery finds (so they cost its HEADs, and
  an unpublished year selects nothing); names are taken as given, with no discovery, and exclude both options. Per
  product, year by year, TS before LAR. A selection that comes out empty is an error.
- **Polite, retried, logged** as bls, with its own niquests session: 0.25 s before each request (no rate limit was
  seen), the same urllib3 `Retry` and tenacity layers. A failed file is logged and the run goes on, exit 1 at the end.
  Stdout carries only the results, as bls: `discover` one line per file as its HEAD answers (`name  bytes
  last-modified`), `fetch` one per file as it lands (`name  downloaded|unchanged  last-modified  bytes  rows ->
  lake.raw.ffiec.hmda.<lar|ts>`); requests, the run directory and failures are on stderr.

```sh
uv run dd-scrape ffiec hmda discover                                  # HEAD every snapshot and dynamic TS/LAR zip, 2018 up to the first unpublished year (36 HEADs, no GET)
uv run dd-scrape ffiec hmda discover --product dynamic                # one product
uv run dd-scrape ffiec hmda fetch hmda.snapshot_2025_ts               # exactly the named files
uv run dd-scrape ffiec hmda fetch                                     # EVERYTHING: both products, every published year, ~15.4 GB of zips
uv run dd-scrape ffiec hmda fetch --product snapshot                  # every published snapshot year: ~7.7 GB of zips
uv run dd-scrape ffiec hmda fetch --year 2023 --year 2024             # those years' TS + LAR, both products
uv run dd-scrape ffiec hmda fetch --product dynamic --year 2025       # that year's dynamic TS + LAR
uv run dd-scrape ffiec hmda fetch --force hmda.snapshot_2025_ts       # whatever the lake holds
```

```python
from datetime import UTC, datetime

from dd_scrape.ffiec import hmda

next(hmda.discover(("snapshot",)))  # ListingEntry(name='hmda.snapshot_2018_ts', size=228057, modified=...): a generator
run = hmda.Run(datetime.now(UTC).replace(microsecond=0), hmda.CACHE_ROOT)
run.dir("ffiec.hmda").mkdir(parents=True)  # .cache/raw/ffiec/hmda/<timestamp>/
hmda.fetch(run, "hmda.snapshot_2025_ts")  # FetchResult(name, status, as_at, bytes, rows, table)
hmda.partition_as_at("hmda.snapshot_2025_ts")  # the dd_as_at_date the partition holds (None: never sunk)
```

## FRED catalog (`dd-scrape fred catalog`, `dd_scrape.fred.catalog`)

FRED's catalog from `https://api.stlouisfed.org/fred` (needs `FRED_API_KEY`) into `lake.raw.fred.catalog`, declared by
`incubator/V15__raw_fred_catalog.sql`: one table per endpoint swept, one row per item of its response lists. The
measured facts behind every choice (rate limit, status codes, the request plan) are in
`docs/sourcing/fred/requests.md`.

| Table | Endpoint | Asked for | Requests |
|---|---|---|---:|
| `releases` | `releases` | once | 1 |
| `sources` | `sources` | once | 1 |
| `source_releases` | `source/releases` | every source (`source_id`) | 127 |
| `release_series` | `release/series` | every release (`release_id`): every series, once | 1,131 |
| `category_children` | `category/children` | every category from the root, 0 (`category_id`) | 5,202 |
| `category_series` | `category/series` | every category but the root (`category_id`) | 5,602 |

- **Sweeps are data.** `SWEEPS` holds one `Sweep` per table (request template, id parameter, list key, item fields,
  which sweeps each item's `id` leads to); `fetch` (one request), `crawl` (the roots) and `land` (the six tables)
  have no per-endpoint code. The limiter, the retries, the held files and the schedule are `dd_scrape.fred._api`'s
  (`Api.hold`, `crawl`, `begin`), shared with the series scraper below.
- **As published.** Columns are the id asked for (where the endpoint takes one), then the item's fields under FRED's
  names in response order with their JSON types (dates and timestamps stay the strings FRED sent), then lineage.
  `notes` and `link` are null where FRED omits the key (it never sends them null or empty); every other column is
  NOT NULL. A key FRED adds to an item is not read until `SWEEPS` and the migration declare it: it stays in the held
  responses. The envelope is paging state and is not kept; its `count` is checked. Nothing is derived, joined or
  deduplicated: a release appears once per source in `source_releases`, a series once per category in
  `category_series`.
- **Schedule.** 8 threads behind one limiter of 118 request starts per rolling 60 s, retries included. The further
  pages of a listing go to the front of the queue as soon as page 0 gives `count`; what a response discovers (a
  release's series, a category's children and series) goes to the back, so the tree is walked breadth-first. About
  12,064 requests, 100 minutes.
- **Retries.** A 429 waits until 1 s into the next UTC minute and spends no retry. A timeout, a reset, a 502, the
  generic 500 and a 200 that does not read as the page expected (no `Last-Modified`, not JSON, no list, no `count` on
  a paged listing, a type FRED never sent) are retried 5 times with back-off, 2 s doubling to 32 s. Anything else (400, 404, a 500 with its own
  message, the edge's 403) fails at once. The first request to fail for good stops the crawl before another starts.
- **Resumable.** Every response is one gzipped line in
  `.cache/raw/fred/catalog/<stamp>/<table>/<id>_<offset>.json.gz` (`id` is 0 where the endpoint takes none): FRED's
  JSON object as sent behind two keys of ours, `id` and `last_modified`, written aside, fsynced, then renamed. A
  file that exists is complete and is never requested again: `--resume` re-enters the latest run directory, reads
  what it holds for the requests it leads to and fetches only the rest. Nothing stops two processes crawling one
  directory: never resume a run that is still going. This is the one dataset whose cache is read
  back. A run that ends early (a failed request, Ctrl-C, a failed landing) exits non-zero, names the run directory
  and says to run again with `--resume`; the API key is never in a file, a log line or an error.
- **All or nothing.** The six tables are replaced in one transaction, only after every response is held, the pages
  of every listing hold the `count` each of them states, and the lake wrote as many rows as the pages hold items. A
  listing that changed between its pages fails the landing and names its ids: delete `<table>/<id>_*.json.gz` for
  each, then `--resume`.
- **Lineage.** `dd_as_at_date` is the `Last-Modified` of the response that delivered the row: hours before the run
  for a list FRED serves from its cache, during the run for a series page (so it can be later than `dd_sourced_at`).
  `dd_effective_date` is its UTC date, as for any row with no period. `dd_sourced_at` is the run's start, kept by a
  resumed run.
- **Measured** (2026-12-04, 213 live requests pruned to sweeps 1-3, five releases and a 14-category subtree, killed
  twice and resumed): 198 responses each answered once, 42,960 items landed equal to the bodies received field by
  field. Offline at the real size (7,533 files, 2.48 GB of JSON, 1.92M rows): a resume re-reads everything held in
  4 s, and landing takes 10 s at 4.1 GB peak RSS.

```bash
uv run dd-scrape fred catalog fetch            # the whole catalog: 12,064 requests, about 100 minutes
uv run dd-scrape fred catalog fetch --resume   # continue the latest run after it died: nothing held is requested again
```

## FRED series (`dd-scrape fred series`, `dd_scrape.fred.series`)

All FRED holds about the series ids it is given (without any, the 18 of `dd_scrape.fred.included`: S&P 500 prices,
Fed interest rates and job postings), into `lake.raw.fred.series`, declared by
`incubator/V16__raw_fred_series.sql`: `observations` (every value each observation has held, one row per vintage it
changed in), `series` (the versions of its metadata), `release` (the release that carried it over time) and `tags`.
The request plan and what was measured are in `docs/sourcing/fred/series.md`; what the columns mean, and where the
as-at date is missing, in `docs/knowledge-base/fred/series/`.

- **Plan.** Per series: `series/vintagedates`, then `series/observations` over the whole realtime range
  (`1776-07-04` to `9999-12-31`) in one request per 1,999 vintage dates, `series` and `series/release` over the whole
  range, and `series/tags`. A series ALFRED does not hold (SP500) answers the first with a 400 that is held as its
  answer; the rest is then asked without a range and its realtime fields land null. 5 requests for most series, 7 for
  DFF. `ENDPOINTS` holds the five endpoints and `fetch` what each response leads to.
- **Everything.** Each page leads to the next until `count` is reached; a range with more vintage dates than one
  request may span is cut, never capped. FRED clips a row to the range asked: `land` keeps, per date in vintage order,
  the rows whose value differs from the one before, which is FRED's own row over the whole range.
- **Schedule, retries, resume.** As the catalog: `dd_scrape.fred._api`, one file per response in
  `.cache/raw/fred/series/<stamp>/<endpoint>/<id>_<realtime_start>_<realtime_end>_<offset>.json.gz`. `--resume`
  continues the latest run for the ids given; a range that gained vintage dates since it was cut asks for its own
  vintage dates and is cut again.
- **Landing.** One transaction once every response is held. `observations` is insert-only: a row is written unless
  the row most recently sourced for its (`series_id`, `date`, `realtime_start`) has the same `value`, so a second pull
  adds nothing and what FRED stops serving stays. The series' rows in `series`, `release` and `tags` are replaced.
  Each table's columns are `COLUMNS[table]`, which a test compares with V16.
- **Lineage.** `dd_as_at_date` is the `Last-Modified` of the response that carried the row; `dd_effective_date` is an
  observation's own `date` and, in the other three tables, the UTC date of `dd_as_at_date`; `dd_sourced_at` is the
  run's start.
- **Measured** (2026-12-04, live): DFEDTARU, PAYEMS and SP500 interrupted with 13 of 16 responses held, resumed with
  3 requests, 22,869 observations landed equal to the counts the API states (6,563, 13,697, 2,609); a second run
  adding DFF wrote DFF's 28,119 rows and none for the other three. The 18 included series: 95 requests in 37 s,
  165,968 observations in the lake equal to what FRED serves, as of today and as of 44 of 44 vintage dates asked.

```bash
uv run dd-scrape fred series fetch                             # the series of dd_scrape.fred.included
uv run dd-scrape fred series fetch SP500 DFF PAYEMS            # these three instead: 17 requests, a few seconds
uv run dd-scrape fred series fetch SP500 DFF PAYEMS --resume   # continue the latest run after it died
```

## Full rebuild

Wiping the cache and the lake and rebuilding full history, one process per dataset in parallel. Run from the repo
root (the lake path and `.cache` are cwd-relative). Never run Python with `-O` (the checks are `assert`s). Disk: about
30 GB of cache and 35 GB of lake. Wall clock: about 35-40 minutes.

**1. Serial preamble** (one process, before anything else starts):

```sh
export UV_ENV_FILE=.env               # in every shell: a bare `uv run` does not load the catalog's connection
just clean-slate                      # rm -rf .cache/ duckdata/ : cache, lake, catalog and migration state; restarts the compose Postgres
uv run incubate init
uv run incubate migrate               # V1..V17
mkdir -p .cache                       # home of the lock files below
```

`duckdata/incubator.duckdb` is exclusively locked while `incubate` runs: finish this first, and do not run `incubate`
again during the rebuild.

**2. One process per dataset, in parallel.** Each runs its commands in order, in the foreground, and nothing else
writes its tables.

| Dataset | Commands | Volume | Duration |
|---|---|---|---|
| **oews** | `flock .cache/download.bls.gov.lock uv run dd-scrape bls fetch --db oe` then `uv run dd-clean bls build oews.national_occupation oews.national_industry oews.national_ownership oews.state oews.metro oews.metro_division oews.nonmetro oews.series` | 11 time.series files (about 125 MB gz) + 15 workbooks 2011-2025 (1.13 GB of zips) | fetch about 5 min; build not timed alone (a bare `dd-clean bls build`, the eight OEWS and two CES tables, took 100 s on 2026-11-13) |
| **ces** | `flock .cache/download.bls.gov.lock uv run dd-scrape bls fetch --db ce` then `uv run dd-clean bls build ces.monthly ces.annual ces.diffusion ces.collection_rates` | 8 files, 57 MB gz; `ce.data.0.AllCESSeries` is the whole history (1939 on) | fetch about 30 s (plus lock wait), build about 1 min |
| **sae** | `flock .cache/download.bls.gov.lock uv run dd-scrape bls fetch --db sm` then `uv run dd-clean bls build sae.state_monthly sae.state_annual sae.metro_monthly sae.metro_annual sae.metro_division_monthly sae.metro_division_annual sae.new_york_city_monthly sae.new_york_city_annual sae.diffusion_index` | 10 files, 58 MB gz; `sm.data.1.AllData` is the whole history | fetch about 30 s (plus lock wait), build about 20 s at 3.3 GB peak |
| **qcew** | `uv run dd-scrape bls fetch --db qcew` then `flock .cache/heavy.lock uv run dd-clean bls build qcew.national_quarterly qcew.state_quarterly qcew.county_quarterly qcew.msa_quarterly qcew.microsa_quarterly qcew.csa_quarterly qcew.national_annual qcew.state_annual qcew.county_annual qcew.msa_annual qcew.microsa_annual qcew.csa_annual` | 5 titles + 36 annual + 37 quarterly files, 1990-2026; about 11 GB down, 15 GB cache, 15.8 GB raw parquet, 5.8 GB data | fetch about 31 min, build 3-4 min (peak about 7.8 GB RSS) |
| **hmda** | `flock .cache/heavy.lock uv run dd-scrape ffiec hmda fetch` (no clean build exists) | 32 zips (snapshot + dynamic, 2018-2025, TS and LAR); 15.4 GB down, 14 GB cache, 14 GB lake | about 30 min (peak 4.3 GB RSS per 13.5M-row LAR; the 26M-row 2020/2021 files are larger, unmeasured) |

Full history needs no flag: the BLS `All*` files and the yearly QCEW/HMDA/OEWS file lists are the whole history, and
on an empty lake every file is "never sunk". Do not pass `--force`.

**Rules.**

1. **One writer process per table.** Writers of the same table conflict even on different `filename` partitions
   (`duckdb.TransactionException: ... Transaction conflict`, nothing written). One process per dataset satisfies it,
   because no table is shared between datasets. Never split one dataset across processes: not HMDA snapshot and
   dynamic (both write `lar` and `ts`), not QCEW by year, not OEWS time.series and workbooks.
2. **A dataset's build starts only after its own fetch has exited 0** (the build reads its raw tables; CES
   `one_vintage` also needs both CES tables built in one invocation).
3. **One process per BLS host.** `download.bls.gov` serves the oe, ce and sm time.series files behind Akamai: the
   three fetches take `.cache/download.bls.gov.lock` and run one after another (about 7 minutes in total, in any
   order). QCEW's zips come from `data.bls.gov` and HMDA's from `files.ffiec.cfpb.gov`, so they run freely alongside.
   `www.bls.gov` is shared between the OEWS workbooks and about 11 small QCEW requests and deliberately not locked.
4. **Memory.** `.cache/heavy.lock` keeps the two big-memory steps (HMDA's sink, QCEW's build) from overlapping.
5. **Retry.** A failed file (network, zip, lake conflict, or `Failed to commit DuckLake transaction`,
   which `duckdata.open_lake`'s `ducklake_max_retry_count = 100` makes rare between writers of different
   tables) is logged and skipped and the command exits 1. On a non-zero exit rerun the *same* command, after waiting
   30 s, then 60 s, then 120 s: a rerun fetches only what the lake lacks (files already sunk answer `unchanged` after
   one HEAD) and a build rerun is idempotent. After the third failed rerun, stop and report the stderr; do not use
   `--force`, do not delete anything, do not touch another dataset's tables. A 403 means the User-Agent contact was
   rejected or the host is throttling: stop and report rather than retry (`DD_SCRAPE_CONTACT` sets the contact).
6. `download.bls.gov` ignores `Range`: a broken download restarts that file. A QCEW or SAE release landing mid-run is
   harmless (each file is replaced whole). A Sunday 10:00-12:00 UTC run can straddle HMDA's weekly dynamic rebuild; a
   rerun fixes it.
7. Verification only reads, with `open_lake()` (a read-only attach): no ad hoc writes.

**3. Verification** (per dataset, after its last command exits 0; `uv run python` from the repo root). `show()`
prints inside DuckDB, so no pytz is needed. `T0` is the instant the preamble started (UTC).

```python
from duckdata import open_lake, table, tables

with open_lake() as con:
    for layer, dataset in [("raw", "bls.oews"), ("data", "bls.oews")]:   # the schemas of the dataset being checked
        for name in tables(con, layer, dataset):
            con.sql(f"""
                select '{layer}.{dataset}.{name}' as tbl, count(*) as n,
                    count(*) filter (where dd_effective_date is null or dd_as_at_date is null
                                     or dd_sourced_at is null) as null_stamps,
                    min(dd_effective_date) as eff_min, max(dd_effective_date) as eff_max,
                    min(dd_as_at_date) as as_at_min, max(dd_as_at_date) as as_at_max,
                    min(dd_sourced_at) as src_min, max(dd_sourced_at) as src_max,
                    count(*) filter (where dd_effective_date
                                     <> (dd_as_at_date at time zone 'UTC')::date) as eff_not_as_at,
                    count(*) filter (where day(dd_effective_date) <> 1) as eff_not_day_1,
                    count(*) filter (where dd_as_at_date > dd_sourced_at) as as_at_after_sourced
                from {table(layer, dataset, name)}
            """).show(max_width=250)
```

Must hold for every table of every dataset: `n > 0`; `null_stamps = 0`; `as_at_after_sourced = 0`;
`eff_not_as_at = 0` on a no-period table (mapping tables, `series`, `release`, QCEW titles) and `eff_not_day_1 = 0` on
every other table (the two columns are meaningless the other way round); `src_min >= T0` and `src_max <= now`;
`as_at_min >= 2014-01-01`; within one dataset's raw schema `src_min = src_max` unless a rerun was needed (then at most
one value per attempt).

Per dataset (counts are as of 2026-11-10; "at least" where the source grows with each release):

| Dataset | Tables | Row counts | Effective-date expectations |
|---|---|---|---|
| oews | raw: 26 (11 time.series + `oesm11all`..`oesm25all`); data: 8 | raw `series` and `data_1_alldata` 6,023,970 each; the 15 workbooks sum to 6,196,391; data `national_occupation` 20,149, `national_industry` 2,229,923, `national_ownership` 285,014, `state` 559,114, `metro` 2,175,496, `metro_division` 136,948, `nonmetro` 757,298, all holding `year` 2011..2025 (`metro_division` 2011..2017); data `series` 6,023,970, `year` 2025 only | `data_1_alldata`: all `2026-04-01`; `oesm<YY>all`: one value, April 1 of 20YY + 1; each data table: `select count(*) from ... where dd_effective_date <> make_date(year + 1, 4, 1)` = 0; `release`: one row, `May 2025` |
| ces | raw: 8; data: 2 | `data_0_allcesseries` at least 8,404,025; `series` at least 22,049; `monthly` at least 808,868; `annual` at least 33,152 | data table: `1939-02-01` .. the month after the latest reference month; `monthly`: `dd_effective_date <> "date" + interval 1 month` = 0; `annual`: `<> make_date(year + 1, 1, 1)` = 0; one distinct `dd_as_at_date` in `monthly` and `annual` together |
| sae | raw: 10 | `data_1_alldata` at least 9,943,746; `series` at least 22,927 | data table: `1939-02-01` .. the month after the latest reference month; `count(*) where period = 'M13' and dd_effective_date <> make_date(year + 1, 1, 1)` = 0 |
| qcew | raw: 7; data: 2 | `qtrly_singlefile` at least 405,363,915 in 37 `filename` partitions; `annual_singlefile` 100,008,232 in 36; titles 4,649 / 2,678 / 8 / 10 / 56 (area, industry, ownership, size, agglevel); `quarterly` about 395,899,607; `annual` 100,008,232 | raw quarterly: `1990-08-01` .. `2026-08-01`, and `select distinct qtr, month(dd_effective_date), year(dd_effective_date) - year` returns exactly `(1, 8, 0)`, `(2, 12, 0)`, `(3, 3, 1)`, `(4, 6, 1)`; raw and data annual: `<> make_date(year + 1, 6, 1)` = 0; per `filename`: one `dd_as_at_date` (`min = max`) |
| hmda | raw: 2 | `lar`: 16 partitions, snapshot 137,678,531 + dynamic at least 138,216,858; `ts`: 16 partitions, 39,262 + at least 39,551 | `2019-03-01` .. `2026-03-01`; `count(*) where dd_effective_date <> make_date(activity_year + 1, 3, 1)` = 0 (cast `activity_year` if it is text); per `filename`: `min = max` for each of the three stamps |

Partition count check (QCEW, HMDA):
`select filename, count(*), min(dd_as_at_date) = max(dd_as_at_date) from <table> group by all order by all`.

Cache check, per dataset: `ls .cache/raw/<source>/<dataset>/` shows one stamp directory per attempt, its name equal
to that attempt's `dd_sourced_at`, each file's suffix equal to its table's (or partition's) `dd_as_at_date`.

Final, once all five are done (one process): the row totals above in one report, and
`uv run dd-clean bls describe oe.area oe.series oe.data.1.AllData ce.series ce.data.0.AllCESSeries
qcew.qtrly_singlefile qcew.annual_singlefile qcew.area_titles qcew.industry_titles qcew.ownership_titles`,
which verifies the exact schema, lineage columns included, of the raw tables dd_clean reads (`describe` takes no
other name: not the year-bearing QCEW file names, `qcew.size_titles`, `qcew.agglevel_titles`, the SAE files or
the `oe.oesm<YY>all` workbooks; those tables are covered by the per-table lineage query above).

## Development

```sh
uv run --env-file .env pytest -q && uv run pyrefly check && uv run ruff check && uv run ruff format --check
```
