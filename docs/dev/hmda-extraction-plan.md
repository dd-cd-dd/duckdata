# HMDA extraction plan (`packages/dd_scrape`, `ffiec.hmda` module, raw layer only)

Decisions from the HMDA scouting notes (four probes, 2026-11-09; now `docs/sourcing/ffiec/` and
`docs/knowledge-base/ffiec/hmda/`), as built in
`packages/dd_scrape/src/dd_scrape/ffiec/hmda/` (`_schemas.py` columns and `SCHEMAS`; `_files.py` names, session,
`head`/`discover`/`download`; `_lake.py` `replace_file_partition`, `partition_as_at`, `fetch`),
`dd-scrape ffiec hmda` in the package's `__init__.py` (registered on the `ffiec` app of `dd_scrape/ffiec/__init__.py`, itself registered on the root app in `cli.py`), `incubator/V6__raw_ffiec_hmda.sql` and `packages/dd_scrape/tests/test_hmda.py`. The shape is
QCEW's (`qcew-extraction-plan.md` §6): discover -> HEAD compared with the lake's `dd_as_at_date` -> streamed
download, the member's deflate stream rewrapped as gzip in the run dir -> a line pass, then a polars scan -> one
DuckLake transaction replacing one `filename` partition. Lake access goes through `duckdata` (`open_lake`,
`transaction`; `duckdata-lake-tooling.md`). **No bls module, table or migration changes**; no `dd_clean`.

## 0. Premises

- **No account.** Every file is an anonymous HTTPS GET on `https://files.ffiec.cfpb.gov`. If that ever changes
  (401/403 on a file that was 200), `fetch` fails loudly; it never tries to log in.
- **No index to read.** There is no listing and no JSON of URLs (the SPA's hashed JS chunk and the GitHub
  `prod-config.json` are not dependencies we take). URLs are built from fixed patterns and their existence is
  established by HEAD.
- **Self-contained.** `dd_scrape.ffiec.hmda` owns its HTTP session, retry policy and sink. It imports nothing from
  `dd_scrape.bls` (the user asked for HMDA's http and download logic to live entirely in its package). The
  duplication (a niquests `Session`, a tenacity `retry`) is a few dozen lines, accepted. The run model (`Run`,
  `RawFile`, `FetchResult`, `CACHE_ROOT`, `RUN_STAMP`) and the lineage stamp are the shared `dd_scrape._run` and
  `dd_scrape._lineage`; the table paths come from `duckdata.table("raw", "ffiec.hmda", kind)`.
- **Libraries.** niquests for HTTP (HEAD semantics, `Last-Modified`, `Content-Length`, streamed body); stdlib
  `zipfile` (central directory) and `struct` (local header, gzip header and trailer) for the container; polars
  `scan_csv` for the read (it streams a `.gz`, see §4). polars and narwhals cannot open a remote zip, so they do not
  do the download; narwhals is not used (it would buy nothing over the polars expressions).

## 1. Scope

| In scope | Names | Table |
|---|---|---|
| Snapshot LAR 2018-2025 | `hmda.snapshot_<Y>_lar` | `lake.raw.ffiec.hmda.lar` |
| Snapshot TS 2018-2025 | `hmda.snapshot_<Y>_ts` | `lake.raw.ffiec.hmda.ts` |
| Dynamic LAR 2018-2025 | `hmda.dynamic_<Y>_lar` | `lake.raw.ffiec.hmda.lar` |
| Dynamic TS 2018-2025 | `hmda.dynamic_<Y>_ts` | `lake.raw.ffiec.hmda.ts` |

Name grammar (`HmdaFile.parse`): `hmda\.(snapshot|dynamic)_(20[0-9]{2})_(lar|ts)`, matched whole (the name is
rebuilt from its parts and compared), so no name escapes a URL or a cache path; padding, a trailing newline and
non-ASCII digits fail too. Years before `FIRST_YEAR` (2018) are refused: 2017 is another schema and its pipe zips are
404, so `hmda.snapshot_2017_lar` is a usage error rather than a request. The upper bound is the grammar's 2099
(`LAST_YEAR`). URLs (`HmdaFile.url`): snapshot
`https://files.ffiec.cfpb.gov/static-data/snapshot/{Y}/{Y}_public_{lar|ts}_pipe.zip`; dynamic
`https://files.ffiec.cfpb.gov/dynamic-data/{Y}/{Y}_{lar|ts}.zip`. Pipe, never `_csv` (dynamic is pipe-only, sizes
are within 0.1%, and pipe needs almost no quoting: only the 2018/2019 snapshot `""`, one 2021 TS name).

**Out of scope, deliberately** (each is one more pattern and schema later):
- One-year and three-year: near-identical rows to snapshot/dynamic, ~4x the download for little gain.
- 2017 (old schema, no header row, different columns; dynamic 2017 is an uncompressed 1.67 GB `.txt`) and the
  2007-2016 historic files on `files.consumerfinance.gov`: different schemas, different parsers.
- Panel (discontinued after 2023, 16 vs 15 columns, `-1`/`""` sentinels) and MSA/MD (~413 rows; 2018 lacks the
  `state` column; derivable). Leaving these out drops filer attributes (RSSD, assets, parent).
- The Data Browser API and Modified LAR: never for bulk.

**Products.** Both are fetched unless `--product` picks one. Snapshot is frozen, with a stable Last-Modified: the
dataset the CFPB "publishes" per year. Dynamic is rebuilt weekly for the last three years (2023-2025 on 2026-11-08)
and has slightly more rows; both land in the same tables, told apart by `filename`, so they can be compared.

## 2. Selection: everything by default, filtered on request

| Command | Files |
|---|---|
| `dd-scrape ffiec hmda discover [--product snapshot\|dynamic]...` | `discover`: per product, HEAD each year's TS then LAR from 2018 up to the first year with neither; prints name, size, Last-Modified to stdout as each is found. No GET |
| `dd-scrape ffiec hmda fetch` (no args) | **Everything `discover` finds**: both products, every published year (today 2018-2025: 32 zips, ~15.4 GB) |
| `dd-scrape ffiec hmda fetch --product dynamic` | Every published dynamic year (~7.7 GB) |
| `dd-scrape ffiec hmda fetch --year 2023 --year 2024` | Those years' TS + LAR, both products |
| `dd-scrape ffiec hmda fetch --product dynamic --year 2025` | That year's dynamic TS + LAR |
| `dd-scrape ffiec hmda fetch hmda.snapshot_2021_lar ...` | Exactly the named files (a name not matching the grammar is a usage error before any request) |
| `--force` | Download and sink even an `unchanged` file (§6) |
| `--cache DIR` | Where run directories go (default `.cache`) |

- **One path.** Without names the selection is `discover`'s output filtered by `--product` and `--year`, so the
  options cost discovery's HEADs (18 per product) and can only select what is published: `--year 2017` or a year
  not out yet selects nothing. Names are taken as given, with no discovery, each through the grammar gate before any
  run starts; they exclude `--product` and `--year` (a name carries both).
- **Order.** Product, then year, then TS before LAR (`KINDS`): small first, so a broken setup fails in a second, not
  after a gigabyte. It is the order `discover` yields in, so `fetch` does not sort.
- **An empty selection is an error** (`no HMDA files selected`, exit 1, no run directory): `discover` stops at the
  first unpublished year, so a withdrawn 2018 would otherwise be a silent exit 0.
- `hmda` is its own subcommand app under the `ffiec` source app (`dd-scrape ffiec hmda ...`), not a `--db` of `bls`; `just seed` does not fetch HMDA.

Discovery cost: per product, 18 HEADs (2018-2025's TS and LAR plus the two 404s of 2026), each after the session's 0.25 s polite
delay (`POLITE_DELAY_S`): a live `ffiec hmda discover` made 36 HEADs in 16.9 s.

## 3. Download (`download(name, run) -> RawFile`)

1. `GET` the URL with `stream=True` and `raise_for_status` (a 404 is an error here because the name was asked for).
   `Last-Modified` and `Content-Length` are both required (missing -> `ValueError`). The session sends
   `Accept-Encoding: identity`, so the spooled byte count is comparable with `Content-Length` by contract, not only
   because the server was never seen to encode.
2. Spool the body in 1 MiB chunks (`CHUNK_BYTES`) into `tempfile.TemporaryFile(dir=run.dir("ffiec.hmda"))` (≤1,517,953,624 B, the
   2021 snapshot; anonymous, removed on close). The spooled byte count must equal `Content-Length`, else `ValueError`
   (a truncated body is otherwise only found by `zipfile` as an obscure `BadZipFile`). urllib3 may refuse a short body
   itself first (a retried `ChunkedEncodingError`); this check is the backstop the tests exercise.
3. `zipfile.ZipFile(spool)` reads the central directory, so ZIP64 and data descriptors (flags `0x8`/`0x808`) need
   nothing special. The member is the one `ZipInfo` that is not a directory and not under `__MACOSX/`; 0 or 2+ such
   is a `ValueError` naming them. The member name is never derived (2020 `2020_lar_pipe.txt`, 2021
   `2021_public_lar_psv.txt`, ...). It must be deflated and unencrypted, else `ValueError`.
4. **Rewrap, no inflate.** A gzip file is a 10-byte header, a raw deflate stream and the CRC-32 and size mod 2**32; a
   deflated zip member is the same stream. So `run.dir("ffiec.hmda") / "<name>_<Last-Modified stamp>.gz"` is a gzip header (mtime =
   Last-Modified, so the same body always gives the same bytes), the member's `compress_size` bytes copied from after
   its local header (whose name and extra lengths are its own, not the central directory's: 2018/2019 carry a zip64
   extra, 2020/2021 none), and the central directory's CRC and size. 0.3 s instead of ~14 s per uncompressed GB with
   inflate + gzip -1 (a 1.13 GB member, reviewer bench), and the `.gz` is the zip minus its headers and central
   directory (2025 snapshot LAR: 224 B smaller). The partial `.gz` is deleted on any exception.
5. Return `RawFile(path, as_at)`.

Nothing in `download` checks the deflate stream or the CRC: a corrupt member fails the sink's line pass (§4), which
inflates the whole `.gz` and checks the CRC before the lake is opened, so it still writes nothing (the bad `.gz` stays
in the run directory as its record).

**Why spool rather than inflate on the wire.** Pure streaming inflate is verified to work (parse the 30-byte local
header, skip name + extra, `zlib.decompressobj(-15)`), but the CRC and sizes then have to be found by hand in the data
descriptor or the trailing central directory, and the junk-member rule needs the central directory anyway. The
spool costs one transient compressed copy (≤1.52 GB of disk, no RAM) and leaves the central directory to `zipfile`.
Not in memory: QCEW's `io.BytesIO` of the whole zip would be 0.6-1.5 GB of RSS here.

**Never:** inflate a member to disk un-gzipped (4.3-10.2 GB each); GET the 2017 dynamic `.txt` or a Data Browser
`nationwide/csv` (uncompressed, 4.6 GB); send `If-None-Match` expecting a 304 (ignored: the whole body comes back).

**Run directory:** `.cache/raw/ffiec/hmda/<YYYYmmddTHHMMSSZ>/` (`run.dir("ffiec.hmda")`, under `CACHE_ROOT` or `--cache`;
`Run`, `CACHE_ROOT` and `RUN_STAMP` are `dd_scrape._run`'s, shared with bls). The path mirrors the lake's
`raw.ffiec.hmda`; a file is `<name>_<as-at stamp>.gz`, e.g.
`.cache/raw/ffiec/hmda/20261111T180012Z/hmda.dynamic_2025_lar_20261108T120030Z.gz`. The `.gz` stays as the run's record, like bls. Two runs in one second refuse to share a directory
(`mkdir` without `exist_ok`). A run in which every file is `unchanged` still leaves its empty directory, as bls does.
The directory stamp is the run's `dd_sourced_at` and the file stamp the file's `dd_as_at_date`.

## 4. Read and sink (`replace_file_partition(name, src, *, as_at, sourced_at) -> int`)

```
lf = pl.scan_csv(src.gz, separator="|", quote_char='"', infer_schema=False, encoding="utf8",
                 empty_string_is_null=False, raise_if_empty=True)
  -> header check (+ the one 2018 rename)
line pass: pl.scan_csv(src.gz, separator="\x1f", quote_char=None, new_columns=["line"])
  -> rows, rows without len(columns) - 1 pipes, rows not starting "<year>|"  (either nonzero -> ValueError)
frame = stamp(lf.select(typed exprs + filename),          # dd_scrape._lineage; a naive stamp is a ValueError
              effective_date=pl.lit(date(file.year + 1, 3, 1), pl.Date), as_at=as_at, sourced_at=sourced_at)
with open_lake("write") as con:  set threads = 2; set partitioned_write_flush_threshold = 65536
  with transaction(con):
    con.register("hmda_src", frame.collect_batches(engine="streaming", lazy=True))
    delete from lake.raw.ffiec.hmda.<kind> where filename = ?
    insert into lake.raw.ffiec.hmda.<kind> by name from hmda_src
    rows written == line-pass rows ? commit : raise (rollback)
```

- **polars streams the `.gz`** (measured, polars 2.1.0, synthetic 99-column pipe file, 2.7 GB uncompressed /
  ~17 MB gz-1): `select(pl.len())` peaked at 75 MB RSS in 0.9 s; a streaming `sink_parquet` peaked at 0.80 GB in
  2.4 s, the same as at a third of the size (0.77 GB). So the 10 GB members do not need 10 GB of RAM; the real
  2025 LAR peaked at 4.33 GB (§8), most of it DuckDB's write buffers.
- `quote_char='"'` is required: the 2018 and 2019 snapshots' literal `""` in `discount_points` / `lender_credits`
  must read as the empty string, as in every other file (verified on polars 2.1.0 against a `.gz`: `2018|""|` reads as
  `{'b': '', 'c': ''}`, no nulls, with `empty_string_is_null=False`).
- **Header check:** `lf.collect_schema().names()` must equal the kind's `COLUMNS` (`LAR_COLUMNS`, the 99 names of
  `docs/knowledge-base/ffiec/hmda/hmda_lar_data_dictionary.md`, or `TS_COLUMNS`, 10). One exception, by exact match: `LAR_2018_COLUMNS`, the header with
  position 23 `loan_to_value_ratio` (the 2018 snapshot), is renamed to `combined_loan_to_value_ratio`. It is the same
  field (the 2018 dynamic and three-year files call it that), and one shared table needs one name. Any other drift ->
  `ValueError` before the lake is opened.
- **The line pass counts and checks, before the lake.** polars pads a row with fewer fields than the header with
  `""` (with `empty_string_is_null=False`), so a short LAR row would commit invented empty strings past NOT NULL, and
  a `pl.len()` from the same parser would agree with it. So the count is one scan of the `.gz` as whole physical lines
  (`separator="\x1f"`, no quoting, independent of the parser): `len()`, rows whose `|` count is not
  `len(columns) - 1`, and rows not starting `<year>|` (`activity_year` is the first column of both kinds). Either of
  the last two is a `ValueError`. A `|` inside a quoted field is refused the same way: none in any sampled file, nor
  in the whole 2025 snapshot. The pass reads the whole `.gz`, so it is also where a corrupt deflate stream or CRC
  surfaces (`OSError: corrupt gzip stream ...` / `corrupt deflate stream`).
- **The stream casts element-wise.** `activity_year` is a plain strict cast (the year itself was checked by the line
  pass), not `replace_strict`, which on the streaming engine is a whole-column node that buffered the file (about 2 GB
  per million rows).
- **DuckDB runs the insert with `threads = 2` and `partitioned_write_flush_threshold = 65536`.** At the defaults (16
  threads x 524,288 rows buffered per partition) the partitioned insert held about 6 GB per million rows (7.88 GB at
  1M synthetic rows); capped, 2.78 GB at 1M and 3.24 GB at 3M with the same wall time
  (`ducklake-streaming-sink.md`). The real years are 11-26M rows.
- **`filename`** is added in the sink as `pl.lit(name)`, not appended to every line on disk as QCEW does: the raw
  `.gz` stays the source's bytes, and a per-line Python loop over 53 GB is avoided.

### dtypes (raw = close to source; `TYPED` and `SCHEMAS` in `_schemas.py`)

| Column(s) | polars | lake | Why |
|---|---|---|---|
| LAR `activity_year`, TS `activity_year` | `Int16` (strict cast) | `smallint not null` | Always 4 digits; the line pass checks every row starts with the name's year |
| TS `lar_count` | `Int64` (strict cast) | `bigint not null` | A count; an integer on every row of all 16 snapshot and dynamic TS files 2018-2025 (verified whole) |
| **every other LAR and TS column** | `String` | `varchar not null` | Codes with leading zeros (FIPS, tract, zip, tax id), sentinels (`NA`, `Exempt`, `1111`, `8888`, `9999`), ranges (`20%-<30%`, `5-24`, `>74`), float noise (`36.2800000000000011`, `1.4E8`), product- and year-specific number formatting (`10.50000` vs `10.5`; 2020 snapshot `loan_amount` `275000.0`). TS `calendar_quarter` holds `1231` and `2022` in 2022. Typing these is `dd_clean`'s job |
| `filename` | `String` | `varchar not null` | Partition key |
| `dd_effective_date` | `Date` | `date not null` | Lineage: March 1 of the file's year + 1, one constant per file (below) |
| `dd_as_at_date`, `dd_sourced_at` | `Datetime("us", "UTC")` | `timestamptz not null` | Lineage: the zip's `Last-Modified`; the run start |

**No nulls.** Empty fields stay `""` (`empty_string_is_null=False`): empty is a real third state beside `NA` in
`discount_points`/`lender_credits`, and "unused slot" in the `_2`..`_5` columns. Every column is `not null`. Values
are not stripped or case-folded (no padding was seen; the 2025 snapshot's 4 `census_tract` values `na`/`Na` stay as
published).

## 5. Lake: `incubator/V6__raw_ffiec_hmda.sql`

```sql
create schema lake.raw.ffiec.hmda;  -- lake.raw and lake.raw.ffiec are V1__lake.sql's
create table lake.raw.ffiec.hmda.lar (activity_year smallint not null, lei varchar not null, ... 97 more varchar not null,
    filename varchar not null, dd_effective_date date not null, dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null);
create table lake.raw.ffiec.hmda.ts (activity_year smallint not null, calendar_quarter varchar not null, lei varchar not null,
    tax_id varchar not null, agency_code varchar not null, respondent_name varchar not null,
    respondent_state varchar not null, respondent_city varchar not null, respondent_zip_code varchar not null,
    lar_count bigint not null, filename varchar not null, dd_effective_date date not null,
    dd_as_at_date timestamptz not null, dd_sourced_at timestamptz not null);
-- last: sqlfluff's duckdb dialect cannot parse it (as V5)
alter table lake.raw.ffiec.hmda.lar set partitioned by (filename);
alter table lake.raw.ffiec.hmda.ts set partitioned by (filename);
```

103 and 14 columns. Column order and types equal `SCHEMAS[kind]` exactly, and a test pins it (as for QCEW); the sink
does not check its frame against `SCHEMAS` at run time, because the frame's schema depends only on code. The sink
never creates a table; an unmigrated lake fails with `duckdb.CatalogException`. A schema change ships as a later migration.
`filename` alone is the partition key: it already determines product and year, and a `(filename, activity_year)` key
would add nothing but a second level.

## 6. Deciding against the lake (`fetch(run, name, *, force=False) -> FetchResult`)

QCEW's §6 contract, with `force` a keyword rather than a `FetchArgs` group (HMDA has one dataset, so the bls
flag-group pattern buys nothing):

| Lake (`partition_as_at`: the partition's one `dd_as_at_date`, read-only attach; `None` if absent or min != max) | HEAD | Action | status |
|---|---|---|---|
| a stamp | same `Last-Modified` | nothing | `unchanged` |
| a stamp | any other instant | download + sink | `downloaded` |
| a stamp | 404 | `FileNotFoundError` | |
| `None` | not sent | download + sink | `downloaded` |
| any, `force` | not sent | download + sink | `downloaded` |

The lake is read first even under `force`, so a lake not migrated through V6 fails before any GET. Equality, not
"newer": a rolled-back upload is re-sunk too. Content-Length is not stored (no lineage column for it); Last-Modified
is enough and is the same header the sink stamped. Known false positive: a bulk re-upload (Nov 2025) re-downloads
unchanged data once. `dd_effective_date` and `dd_sourced_at` take no part: an `unchanged` file keeps the
`dd_sourced_at` of the run that downloaded it. ETag is not used (S3 multipart, not a content hash; `If-None-Match` ignored). The sink is one
transaction, so a run that died needs only rerunning.

## 7. Errors (handled, and no more)

| Failure | Handling |
|---|---|
| Connect errors, 408/429/5xx | niquests/urllib3 `Retry(total=5, backoff_factor=2, backoff_max=120, status_forcelist=(408, 429, 500, 502, 503, 504))` (honours `Retry-After`; none seen) |
| Body breaks mid-download (`ChunkedEncodingError`, `ContentDecodingError`, `ConnectionError`) | tenacity `RETRY`: up to 4 attempts of the whole request with jittered back-off (5-120 s). No Range resume: a file is ~1 min; resume adds `If-Range` logic and the server's 404-not-416 quirk for no real gain |
| 404 on a named file | `HTTPError`, the CLI logs it per file and carries on (exit 1) |
| 404 in discovery | That file is not published; a year with neither TS nor LAR ends the product's loop |
| 404 on the HEAD of a file the lake holds | `FileNotFoundError` (logged, the run goes on, exit 1) |
| Spool shorter than Content-Length / 0 or 2+ members / not plain deflate / not a zip | `ValueError` / `BadZipFile`; no `.gz` left |
| Bad CRC or deflate stream | `OSError` from the sink's line pass, before the lake is opened |
| Naive stamp, header drift, a row without exactly the kind's field count, a row of another year | `ValueError` before the lake is opened |
| Bad `lar_count`, count mismatch | raised inside the transaction (`duckdb.InvalidInputException` / `ValueError`) -> rollback; the previous partition stays |
| Lake not migrated through V6 | `duckdb.CatalogException` |

The CLI's per-file `_FAILURES` (`OSError`, `PolarsError`, `ValueError`, `duckdb.Error`, `BadZipFile`) covers all of
these. Not handled on purpose: content-type checks (they vary), If-None-Match, member-CRC change detection,
rate-limit logic beyond Retry (none observed), resume.

## 8. Rows, sizes and time

Expected LAR rows are the snapshot TS `sum(lar_count)` (every TS file downloaded and summed). **Measured
2026-11-09 on the 2025 snapshot: equal** (LAR 13,543,606 rows = TS `sum(lar_count)` 13,543,606); the 2024 one-year
TS sum also equals the Data Browser's 2024 count. The other years are still the TS expectation. The sink's count is
the truth; a mismatch with the TS sum is to be reported, not failed on (nothing checks it in code).

| Snapshot year | Zip | Member | Expected LAR rows (TS sum) | TS lines (incl. header) |
|---|---:|---:|---:|---:|
| 2018 | 823,082,071 | 5,856,369,323 | 15,120,213 | 5,684 |
| 2019 | 980,114,891 | 6,816,270,981 | 17,545,457 | 5,509 |
| 2020 | 1,460,438,304 | 10,029,803,062 | 25,551,868 | 4,476 |
| 2021 | 1,517,953,624 | 10,206,391,218 | 26,124,552 | 4,334 |
| 2022 | 877,720,977 | 6,058,473,013 | 16,080,210 | 4,461 |
| 2023 | 624,508,204 | 4,339,556,230 | 11,483,889 | 5,114 |
| 2024 | 664,202,848 | 4,625,405,352 | 12,229,298 | 4,909 |
| 2025 | 737,088,066 | 5,114,449,258 | 13,543,606 | 4,783 |
| **All** | **7.69 GB** | **53.0 GB** | **137,679,093** | |

**Measured 2026-11-09** (`/usr/bin/time -v`, 16 cores, 31 GB RAM, from the repo root; polars 2.1.0, threads = 2
and the 65,536-row flush of §4):

| Run | Wall | Peak RSS | Requests | Downloaded | `.gz` on disk | Rows written |
|---|---:|---:|---|---:|---:|---:|
| `ffiec hmda fetch hmda.snapshot_2025_ts` | 1.9 s | 235 MB | 1 GET | 191,539 B | 191,341 B | 4,782 (TS lines 4,783 incl. header) |
| `ffiec hmda fetch`, then the newest snapshot year only (2025 TS `unchanged`, 2025 LAR) | **1 min 27 s** | **4.33 GB** | 4 HEAD, 1 GET | 737,088,066 B | 737,087,842 B | **13,543,606** |
| the same again | 3.9 s | 183 MB | 5 HEAD, 0 GET | 0 | 0 | 0 (both `unchanged`) |

- Requests: measured when a bare `fetch` was the newest snapshot year, found with 3 HEADs (the LAR of 2027, 2026,
  2025); `--product snapshot --year 2025` now selects the same two files after discovery's 18. Then each file the
  lake holds gets one HEAD (the TS on the first `fetch`, TS and LAR on the rerun).
- LAR phases (5 s RSS samples): GET + spool + gzip rewrap ~22 s (~34 MB/s, RSS ~190 MB); line pass + streaming
  insert ~62 s at ~250% CPU, RSS 3.1-3.75 GB while inserting (4.33 GB peak). 184 s user + 34 s system CPU.
- The `.gz` is the zip minus its headers and central directory (224 B smaller): §3's rewrap.
- Lake: `lar/filename=hmda.snapshot_2025_lar` 29 parquet files, 678,090,664 B (0.92x the zip; 0.13x the 5.11 GB
  member); `ts` 1 file, 269,439 B.
- Lake checks (read-only `open_lake`, all < 1 s): one `filename` per table, `activity_year` 2025 only, one
  `dd_as_at_date` per partition (2026-06-23 13:29:40/50 UTC); 0 nulls in every column of both tables
  (`count(*) - count(COLUMNS(*))` summed, and `where not (COLUMNS(*) is not null)`); sentinels kept verbatim:
  `reverse_mortgage` 1/2/`1111` (316,317), `applicant_age` ranges + `8888` (1,825,649), `debt_to_income_ratio`
  ranges, `36`..`49`, `NA`, `Exempt`; `discount_points` `""` 2,999,586 / `NA` 7,137,810 / `Exempt` 320,003;
  `conforming_loan_limit` C/NC/U/NA; TS `calendar_quarter` `4` only. Source quirk kept: 4 `census_tract` values
  are `na`/`Na` rather than `NA`.
- Extrapolation from 2025 (13.5M rows in 87 s, peak 4.33 GB; RSS grew 2.78 -> 3.24 GB from 1M to 3M synthetic rows,
  so it is not linear in rows): the 26M-row 2020/2021 snapshots ~3 min each; every year (137.7M rows, 7.7 GB down)
  ~15-20 min per product, so a bare `fetch` ~30-40 min, unmeasured. The peak RSS of a 26M-row year is unmeasured.
- Disk headroom per file: the spool (≤1.52 GB) and its `.gz` coexist until the `.gz` is complete.

## 9. Tests (`test_hmda.py`: offline, `tmp_path` lake, in-memory zips served by a fake session)

- Names: parse to URL and table; anything outside the grammar (2017, 1999, `oneyear`, `panel`, a missing prefix,
  padding, `\n`, `/../`, five digits, fullwidth and Arabic-Indic digits) is a `ValueError` from every entry point,
  with no request and no write. `LAR_COLUMNS` and `LAR_2018_COLUMNS` reproduce both header md5s.
- Discovery: a lazy generator, each year's TS then LAR from 2018 up to the first year with neither, the 404 page's
  headers unread; a HEAD without its headers or failing is an error.
- Download: plain, ZIP64 + data descriptor (a fixture checked to carry GP bit 3 and a zip64 extra), and `__MACOSX/`
  junk each give a `.gz` that inflates to the member, stamped with Last-Modified, the same bytes on a second run, the
  spool gone; two members, only junk, not a zip, a stored member and a short body leave nothing and are not retried;
  a 404 or a missing header leaves nothing; a corrupt CRC or stream passes `download` and is refused by the sink's
  line pass with the lake untouched.
- Sink: V6's tables equal `SCHEMAS` (names, order, types), 0 nullable columns of 103 and 14, partitioned by
  `filename`; a LAR with sentinels, ranges, empty slots, negatives, float noise and leading zeros kept verbatim with
  no nulls; the TS typed and its text kept; the 2018 header renamed with `""` read as empty; header drift (renamed,
  dropped, comma-separated, other LTV drift, wrong kind) and a naive stamp refused before the lake; a row of another
  or a malformed year, a short or long row or a quoted pipe (line pass), a bad `lar_count` and a count mismatch
  (rollback) all leave the previous partition and the snapshot count as they were, and re-sinking replaces only its
  own partition (snapshot and dynamic of one year coexist); `partition_as_at` is the one stamp or `None`; `dd_effective_date` is
  March 1 of the file's year + 1, the same for the snapshot and the dynamic file of one year.
- `fetch`: unchanged (HEAD only, no GET), changed (GET + sink), never-sunk (no HEAD), `force`; a lake without V6 fails
  before any request, even forced.
- CLI: bare `fetch` is every published file of both products; `--product` and `--year` filter it, TS before LAR;
  names send no discovery HEAD; usage errors start no run and send nothing; an empty selection starts no run; a failed file is logged, the rest still run, exit 1; `discover` prints each file and
  exits 1 on a failed product; result lines are on stdout only, requests, the run directory and failures in the log only.

## 10. Verification

1. `just check` (pyrefly 0 errors, no `cast`/`Any`/`type: ignore`, ruff, sqlfluff) and `just test`: green.
2. `uv run incubate migrate` applied V6 (103 and 14 columns); live `ffiec hmda discover` listed 2018-2025 for each product
   and kind (32 files, 36 HEADs, no GET) with exactly the sizes in
   `docs/sourcing/ffiec/HMDA_home_mortgage_disclosure_act.md`.
3. `ffiec hmda fetch hmda.snapshot_2025_ts`, then the 2025 snapshot LAR, then the same again: done 2026-11-09, §8.
4. **Not yet run, and only with the user's go-ahead:** a bare `ffiec hmda fetch` (everything). Then, per table in one read-only query:
   `count(*)` by `filename`; `activity_year` equals the name's year; distinct sentinel report for the coded columns;
   TS `sum(lar_count)` vs LAR rows per file (report).

## Open items

- The Panel/MSA-MD omission is a decision for the user to confirm.
- Timings are measured for the 2025 snapshot only (§8); other years' rows rest on TS `lar_count`, and the
  2020/2021 (26M-row) peak RSS is unmeasured.
- Licence wording not found (`docs/sourcing/ffiec/HMDA_home_mortgage_disclosure_act.md`, Access).
