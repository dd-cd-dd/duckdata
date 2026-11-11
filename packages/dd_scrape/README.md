# dd-scrape

Pulls BLS `time.series` databases from `https://download.bls.gov/pub/time.series/` and the QCEW CSV files from
`https://data.bls.gov/cew/data/files/` into the lake's `bls.raw` schema. A `time.series` file is one table named
after the file in lowercase with `_` for `.` (`lake.bls.raw.oe_series`, `lake.bls.raw.ce_data_0_allcesseries`,
`lake.bls.raw.sm_series`, ...), and every sink replaces the whole table (a polars lazy scan, streamed
through `collect_batches()` into one DuckDB `create or replace table` inside one DuckLake transaction). A QCEW file
lands in the one table of its schema, named without the year (every `qcew.<y>_qtrly_singlefile` in
`lake.bls.raw.qcew_qtrly_singlefile`, every annual one in `lake.bls.raw.qcew_annual_singlefile`, each title in its own,
e.g. `lake.bls.raw.qcew_area_titles`), partitioned by its `filename` column, and a fetch replaces only that file's rows
(one DuckLake transaction: `delete ... where filename = <name>`, a whole-partition drop, then `insert`). The `bls.raw`
schema comes from the `incubator/V1__bls_raw_schema.sql` migration and the seven QCEW tables, typed and partitioned by
`filename`, from `incubator/V4__bls_raw_qcew.sql` (the time.series tables are created by their sink), so hatch and
migrate the lake first: `uv run incubate init && uv run incubate migrate`. Run it from the repo root: the lake is
`duckdata.LAKE` (`ducklake:sqlite:duckdata/catalog.sqlite`, the same as `incubator.lake_database()`) and its data path `duckdata/`, both relative to the working directory, so there
is no option to point it elsewhere. `series_id` is a column, not a table name. See `docs/dev/oews-extraction-plan.md`,
`docs/dev/ces-extraction-plan.md` and `docs/dev/qcew-extraction-plan.md` for why. HMDA has its own section below.

OEWS also has a second source, because its `time.series` directory only ever holds the current release: the yearly
all-data workbooks at `https://www.bls.gov/oes/special-requests/oesm<YY>all.zip` (May 2011 on), each its own all-text
table (`oe.oesm19all` -> `lake.bls.raw.oe_oesm19all`). See "OEWS history" below.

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
uv run dd-scrape bls fetch ce.series sm.data.49.VirginIslands oe.release   # any files by name; each goes to its own database
uv run dd-scrape bls fetch oe.oesm11all oe.oesm19all   # OEWS history: the May 2011 and May 2019 all-data workbooks, one table each
uv run dd-scrape bls fetch --cache .cache         # downloads land in .cache/bls_<timestamp>/
uv run dd-scrape bls fetch --help                 # the flags above with their defaults; --force is FetchArgs' field
```

What a command returns goes to stdout, one record per line with no log prefix, so it pipes
(`dd-scrape bls discover | sort`, `... > files.txt`, `... 2>/dev/null`); progress (the run directory, each
`GET`/`HEAD`) and failures go to stderr through [loguru](https://loguru.readthedocs.io/). `dd-scrape hmda` does
the same.

`discover` prints one line per file (`name  kind  bytes  last-modified`). `fetch` prints one line per file as it
lands (`name  downloaded|unchanged  last-modified  bytes  rows -> lake.bls.raw.table`): `downloaded` is a fresh raw
file, sunk; `unchanged` a file whose rows in the lake already came from the upload BLS serves now, neither downloaded
nor sunk (0 B, 0 rows). It logs a failed file (including a lake that refuses the write or the lookup, e.g. one not
yet migrated) and carries on, and exits 1 at the end if any file failed.

## Python

```python
from datetime import UTC, datetime

from dd_scrape.bls import CACHE_ROOT, CE, CesArgs, OewsArgs, QcewArgs, Run, ces, effective_date, oews, qcew, table_as_at

[e.name for e in ces.discover(CE) if e.kind == "data"]  # ['ce.data.0.AllCESSeries', 'ce.data.00a...', ...]
run = Run(datetime.now(UTC).replace(microsecond=0), CACHE_ROOT)  # run.sourced_at is the dd_sourced_at of everything it writes
run.dir.mkdir(parents=True)  # .cache/bls_<timestamp>/, where its raw files land
for name in oews.defaults():  # the 10 fixed tables, oe.data.1.AllData, then the history workbooks (one GET of tables.htm; OE.defaults is the offline part)
    print(oews.fetch(run, name, OewsArgs()))  # FetchResult(name, status, as_at, bytes, rows, table)
ces.fetch(run, "ce.footnote", CesArgs(dataset="ce"))  # "unchanged" when lake.bls.raw.ce_footnote came from the upload served now
ces.fetch(run, "ce.footnote", CesArgs(dataset="ce", force=True))  # downloaded and sunk whatever the lake holds
table_as_at(CE, "ce.footnote")  # the dd_as_at_date of lake.bls.raw.ce_footnote (None: no such table yet)
oews.fetch(run, "oe.oesm19all", OewsArgs())  # zip -> its .xlsx, gzipped -> lake.bls.raw.oe_oesm19all, every cell text, or "unchanged"
qcew.fetch(run, "qcew.2026_qtrly_singlefile", QcewArgs())  # zip -> .gz (+ filename column) -> its rows of lake.bls.raw.qcew_qtrly_singlefile, or "unchanged"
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
`_common.py` holds what they share.

## Behaviour

- **Polite.** Sequential requests over one kept-alive [niquests](https://niquests.readthedocs.io/) session, 1 s before each
  request, `User-Agent: dd-scrape/<version> (<contact>)` (Akamai 403s generic agents). The contact defaults to the
  author; set `DD_SCRAPE_CONTACT=you@example.com` when you run it yourself. Progress (each request, the run directory)
  is logged with [loguru](https://loguru.readthedocs.io/) to stderr; results are printed to stdout.
- **One directory per run, for lineage.** Every `fetch` invocation is a run: its raw downloads land in a fresh
  `.cache/bls_<timestamp>/` (ISO 8601 basic UTC, e.g. `bls_20261107T081500Z`), each file named
  `<name>_<timestamp>.gz` after the server's `Last-Modified` (`ce.series_20261014T123000Z.gz`), gzipped at level 1
  (about 10x smaller; level 6 saves only another fifth at 4x the CPU). polars reads the `.gz` directly, and the gzip
  header carries `Last-Modified` rather than the download time, so the same body always gives the same bytes. Every
  table ends with three lineage columns, never null (`docs/dev/ARCHITECTURE.md`, "Lineage"): `dd_effective_date`
  (`date`), the first day of the month BLS schedules the row's first release in; `dd_as_at_date` (`timestamp with
  time zone`), the `Last-Modified` of the bytes it came from; and `dd_sourced_at` (`timestamp with time zone`), the
  run's start. The last two are a raw file's name and its run directory's, so any row can be traced to the exact raw
  file. Every file a run
  downloads is sunk, replacing the table (for qcew, the file's rows of it), so `bls.raw` always holds the upload BLS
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
  never created by the sink: `V4__bls_raw_qcew.sql` declares all seven (columns exactly the typed frame's, NOT NULL
  but the three `*disclosure_code`, partitioned by `filename`), so a lake not migrated through V4 fails the sink with
  `duckdb.CatalogException`. A token that fails its cast surfaces as
  `duckdb.InvalidInputException` (a `duckdb.Error`, as is a lake that refuses the write). Each sink opens its own
  short-lived connection (`duckdata.open_lake("write")`) and writes in one `duckdata.transaction`; the lake's SQLite catalog takes one writer at a time, so files are sunk sequentially.
  Replaced tables' parquet files stay under `duckdata/` until `ducklake_expire_snapshots` /
  `ducklake_cleanup_old_files` clears them.
- **The lake is the baseline.** What a download is compared against is what the lake already holds, never an earlier
  run directory: every row carries the `Last-Modified` of the upload it came from (`dd_as_at_date`), and one sink
  writes a table (for qcew, a file's `filename` partition) whole, so that stamp is one per file. Before downloading a
  file, `fetch` reads it on a read-only attach: `max(dd_as_at_date)` of the file's table for oe, ce and sm
  (`table_as_at`; a table that does not exist yet, which the sink would create, holds nothing) and of its partition
  for qcew (`qcew.partition_as_at`). When there is one, a HEAD gets the `Last-Modified` BLS serves now, and if the
  two are the same instant the file is `unchanged` (no GET, no sink, 0 B, 0 rows). A different stamp, earlier or
  later, or nothing held (no HEAD then) is downloaded and sunk: the lake follows the server, rollbacks included. That
  is why it is a HEAD and an equality test rather than an `If-Modified-Since` GET: `download.bls.gov` answers `304` to
  any date at or after the file's, so a conditional GET would keep the newer rows of a file BLS rolled back. The HEAD
  costs one request per file the lake holds, the same as a `304` for a file that has not changed, and one extra only
  for a file that has. `--force` skips the lookup and the HEAD and downloads and sinks every file. A sink cut short
  rolls back whole, so the lake always holds a file's previous upload, its new one, or none: a run that died is resumed
  by running it again (the one file whose download completed but whose sink did not is downloaded again). A lake
  without the `bls.raw` schema, or for qcew not migrated through V4, fails the lookup before any request (with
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
  `lake.bls.raw.oe_oesm<YY>all`. The per-level zips (`oesm25nat`, ...) and 1997 to 2010 (which have no all-data
  file) are not history files. No migration: like every `oe_*` table, the sink creates it.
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

See `docs/dev/oews-extraction-plan.md` section 8 and the "History" section of
`docs/sourcing/bls/OEWS_occupational_employment_and_wage_statistics.md`.

## HMDA (`dd-scrape hmda`, `dd_scrape.hmda`)

The national loan-level HMDA files from `https://files.ffiec.cfpb.gov` (anonymous HTTPS, no account) into the
lake's `hmda.raw` schema: the 2018+ public LAR (99 columns, one row per loan or application) and its transmittal
sheet (TS, 10 columns, one row per filer), for the frozen yearly `snapshot` product and the weekly rebuilt `dynamic`
one. Files are named `hmda.<snapshot|dynamic>_<year>_<lar|ts>`, a grammar every name passes, matched whole, before
any request or write. There is no listing: URLs are built from fixed patterns and discovery HEADs each product's TS
and LAR year by year from 2018 up to the first year with neither. Every LAR file lands in `lake.hmda.raw.lar`, every TS in `lake.hmda.raw.ts`
(both declared by `incubator/V5__hmda_raw.sql`), one `filename` partition per file, so snapshot and dynamic rows of
one year sit side by side. The module is self-contained (own session, retry, run directory `.cache/hmda_<stamp>/`
and sink; nothing from `dd_scrape.bls`). See `docs/dev/hmda-extraction-plan.md` and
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
- **Everything by default.** A bare `hmda fetch` is every published file: both products, 2018-2025 today, 32 zips and
  ~15.4 GB (~7.7 GB per product). `--product` and `--year` filter what discovery finds (so they cost its HEADs, and
  an unpublished year selects nothing); names are taken as given, with no discovery, and exclude both options. Per
  product, year by year, TS before LAR. A selection that comes out empty is an error.
- **Polite, retried, logged** as bls, with its own niquests session: 0.25 s before each request (no rate limit was
  seen), the same urllib3 `Retry` and tenacity layers. A failed file is logged and the run goes on, exit 1 at the end.
  Stdout carries only the results, as bls: `discover` one line per file as its HEAD answers (`name  bytes
  last-modified`), `fetch` one per file as it lands (`name  downloaded|unchanged  last-modified  bytes  rows ->
  lake.hmda.raw.table`); requests, the run directory and failures are on stderr.

```sh
uv run dd-scrape hmda discover                                  # HEAD every snapshot and dynamic TS/LAR zip, 2018 up to the first unpublished year (36 HEADs, no GET)
uv run dd-scrape hmda discover --product dynamic                # one product
uv run dd-scrape hmda fetch hmda.snapshot_2025_ts               # exactly the named files
uv run dd-scrape hmda fetch                                     # EVERYTHING: both products, every published year, ~15.4 GB of zips
uv run dd-scrape hmda fetch --product snapshot                  # every published snapshot year: ~7.7 GB of zips
uv run dd-scrape hmda fetch --year 2023 --year 2024             # those years' TS + LAR, both products
uv run dd-scrape hmda fetch --product dynamic --year 2025       # that year's dynamic TS + LAR
uv run dd-scrape hmda fetch --force hmda.snapshot_2025_ts       # whatever the lake holds
```

```python
from datetime import UTC, datetime

from dd_scrape import hmda

next(hmda.discover(("snapshot",)))  # ListingEntry(name='hmda.snapshot_2018_ts', size=228057, modified=...): a generator
run = hmda.Run(datetime.now(UTC).replace(microsecond=0), hmda.CACHE_ROOT)
run.dir.mkdir(parents=True)  # .cache/hmda_<timestamp>/
hmda.fetch(run, "hmda.snapshot_2025_ts")  # FetchResult(name, status, as_at, bytes, rows, table)
hmda.partition_as_at("hmda.snapshot_2025_ts")  # the dd_as_at_date the partition holds (None: never sunk)
```

## Development

```sh
uv run pytest -q && uv run pyrefly check && uv run ruff check && uv run ruff format --check
```
