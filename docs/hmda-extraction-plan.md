# HMDA extraction plan (`packages/dd_scrape`, new `hmda` module, raw layer only)

Decisions from `hmda-program.md` and `hmda-bulk-lar-files.md` (four probes, 2026-11-09). The shape is QCEW's
(`qcew-extraction-plan.md` §6): discover -> HEAD compared with the lake's `dd_src_modified_at` -> streamed download,
gzipped into the run dir -> polars scan -> one DuckLake transaction replacing one `filename` partition. Lake access
goes through `duckdata` (`open_lake`, `transaction`; `duckdata-lake-tooling.md`). **No bls module, table or
migration changes**; no `dd_clean`.

## 0. Premises

- **No account.** Every file is an anonymous HTTPS GET on `https://files.ffiec.cfpb.gov`. If that ever changes
  (401/403 on a file that was 200), `fetch` fails loudly; it never tries to log in.
- **No index to read.** There is no listing and no JSON of URLs (the SPA's hashed JS chunk and the GitHub
  `prod-config.json` are not dependencies we take). URLs are built from fixed patterns and their existence is
  established by HEAD.
- **Self-contained.** `dd_scrape.hmda` owns its HTTP session, retry policy, run directory and sink. It imports
  nothing from `dd_scrape.bls` (the user asked for HMDA's http and download logic to live entirely in its package).
  The duplication (a niquests `Session`, a tenacity `retry`, a gzip writer) is a few dozen lines, accepted.
- **Libraries.** niquests for HTTP (HEAD semantics, `Last-Modified`, `Content-Length`, streamed body); stdlib
  `zipfile` + `gzip` for the container; polars `scan_csv` for the read (it streams a `.gz`, see §4). polars and
  narwhals cannot open a remote zip, so they do not do the download.

## 1. Scope

| In scope (round 2) | Names | Table |
|---|---|---|
| Snapshot LAR 2018-2025 | `hmda.snapshot_<Y>_lar` | `lake.hmda.raw.lar` |
| Snapshot TS 2018-2025 | `hmda.snapshot_<Y>_ts` | `lake.hmda.raw.ts` |
| Dynamic LAR 2018-2025 (`--product dynamic` or by name) | `hmda.dynamic_<Y>_lar` | `lake.hmda.raw.lar` |
| Dynamic TS 2018-2025 | `hmda.dynamic_<Y>_ts` | `lake.hmda.raw.ts` |

Name grammar: `hmda\.(snapshot|dynamic)_(20[0-9]{2})_(lar|ts)`, full-match, so no name escapes a URL or a cache path.
URLs: snapshot `https://files.ffiec.cfpb.gov/static-data/snapshot/{Y}/{Y}_public_{lar|ts}_pipe.zip`; dynamic
`https://files.ffiec.cfpb.gov/dynamic-data/{Y}/{Y}_{lar|ts}.zip`. Pipe, never `_csv` (dynamic is pipe-only, sizes
are within 0.1%, and pipe needs almost no quoting: only the 2018/2019 snapshot `""`, one 2021 TS name).

**Out of scope, deliberately** (each is one more pattern and schema later):
- One-year and three-year: near-identical rows to snapshot/dynamic, ~4x the download for little gain.
- 2017 (old schema, no header row, different columns; dynamic 2017 is an uncompressed 1.67 GB `.txt`) and the
  2007-2016 historic files on `files.consumerfinance.gov`: different schemas, different parsers.
- Panel (discontinued after 2023, 16 vs 15 columns, `-1`/`""` sentinels) and MSA/MD (~413 rows; 2018 lacks the
  `state` column; derivable). Note:
  leaving these out drops filer attributes (RSSD, assets, parent); revisit in round 3.
- The Data Browser API and Modified LAR: never for bulk.

**Product choice.** Snapshot is the default: frozen, stable Last-Modified, the dataset the CFPB "publishes" per year.
Dynamic is opt-in because it is rebuilt weekly for the last three years (2023-2025 on 2026-11-08) and has slightly
more rows; both land in the same tables, told apart by `filename`, so they can be compared.

## 2. Selection: nothing big by default

| Command | Files |
|---|---|
| `dd-scrape hmda discover [--product snapshot\|dynamic]...` | HEAD every pattern URL from 2018 up to the first 404 per product and kind; prints name, size, Last-Modified. No GET |
| `dd-scrape hmda fetch` (no args) | **The newest published snapshot year only**: `hmda.snapshot_<latest>_ts` and `_lar` (today 2025: one 737 MB zip) |
| `dd-scrape hmda fetch --year 2023 --year 2024` | Those years' snapshot TS + LAR |
| `dd-scrape hmda fetch --product dynamic --year 2025` | That year's dynamic TS + LAR |
| `dd-scrape hmda fetch --all-years [--product ...]` | Every discovered year: **the only way to pull 2018-2025** (7.7 GB per product) |
| `dd-scrape hmda fetch hmda.snapshot_2021_lar ...` | Exactly the named files (a name not matching the grammar is a usage error before any request) |
| `--force` | Skip the lake comparison and re-download |

`--year` and `--all-years` are mutually exclusive; names exclude both. TS is fetched before LAR of the same year
(small first, so a broken setup fails in a second, not after a gigabyte). `hmda` is its own subcommand app
(`dd-scrape hmda ...`), not a `--db` of `bls`; `just seed` does not fetch HMDA.

Discovery cost: per product and kind, 9 HEADs (2018-2025 plus the first 404) at ~0.25 s each.

## 3. Download (`download(name, run) -> RawFile`)

1. `GET` the URL with `stream=True` (`raise_for_status`; 404 is an error here because the name was asked for).
   Read `Last-Modified` (missing -> `ValueError`) and `Content-Length`.
2. Spool the body in 1 MiB chunks into `tempfile.TemporaryFile(dir=run.dir)` (≤1,517,953,624 B, the 2021 snapshot;
   removed on close). After the loop the spooled byte count must equal `Content-Length`, else `ValueError` (a
   truncated body is otherwise only found by `zipfile` as an obscure `BadZipFile`).
3. `zipfile.ZipFile(tmp)`: members = `[m for m in infolist() if not m.is_dir() and not m.filename.startswith("__MACOSX/")]`;
   `match members: case [member]:` else `ValueError` naming them. Never derive the member name (2020
   `2020_lar_pipe.txt`, 2021 `2021_public_lar_psv.txt`, ...). `zipfile` reads the central directory, so ZIP64 and
   data descriptors (flags `0x8`/`0x808`) need nothing special.
4. Stream `zf.open(member)` in 1 MiB chunks into the store: `run.dir/<name>_<Last-Modified stamp>.gz`, gzip level 1,
   header mtime = Last-Modified (deterministic bytes), deleted on any exception. `zipfile` checks the CRC32 at the
   end of the member -> `BadZipFile`, and the partial `.gz` is deleted.
5. Return `RawFile(path, src_modified_at)`.

**Why spool rather than inflate on the wire.** Pure streaming inflate is verified to work (parse the 30-byte local
header, skip name + extra, `zlib.decompressobj(-15)`), but the CRC and sizes then have to be found by hand in the data
descriptor or the trailing central directory, and the junk-member rule needs the central directory anyway. The
spool costs one transient compressed copy (≤1.52 GB of disk, no RAM) and keeps the code to stdlib calls. Not in
memory: QCEW's `io.BytesIO` of the whole zip would be 0.6-1.5 GB of RSS here.

**Never:** inflate a member to disk un-gzipped (4.3-10.2 GB each); GET the 2017 dynamic `.txt` or a Data Browser
`nationwide/csv` (uncompressed, 4.6 GB); send `If-None-Match` expecting a 304 (ignored: the whole body comes back).

**Run directory:** `.cache/hmda_<YYYYmmddTHHMMSSZ>/` (its own `Run`, same stamp format as bls). The `.gz` stays as
the run's record, like bls. Expected size: the gzip-1 copy is larger than the zip (deflate at gzip level 1 vs the
source's default level); estimate 1.2-1.6x the zip, **unmeasured**.

## 4. Read and sink (`replace_file_partition(name, src, *, extracted_at, src_modified_at) -> int`)

```
pl.scan_csv(src.gz, separator="|", quote_char='"', infer_schema=False, encoding="utf8",
            empty_string_is_null=False, raise_if_empty=True)
  -> header check (+ the one 2018 rename) -> select typed exprs + filename + two stamps
  -> with open_lake("write") as con, transaction(con):
       con.register("hmda_src", frame.collect_batches(engine="streaming", lazy=True))
       delete from lake.hmda.raw.<kind> where filename = ?
       insert into lake.hmda.raw.<kind> by name from hmda_src
       rows written == lf.select(pl.len()) ? commit : raise (rollback)
```

- **polars streams the `.gz`** (measured here, polars 2.1.0, synthetic 99-column pipe file, 2.7 GB uncompressed /
  ~17 MB gz-1): `select(pl.len())` peaked at 75 MB RSS in 0.9 s; a streaming `sink_parquet` peaked at 0.80 GB in
  2.4 s, the same as at a third of the size (0.77 GB). So the 10 GB members do not need 10 GB of RAM. The
  DuckLake insert's own buffers (`ducklake-streaming-sink.md`: ~1.5 GB at 16 threads) come on top.
- `quote_char='"'` is required: the 2018 and 2019 snapshots' literal `""` in `discount_points` / `lender_credits`
  must read as the empty string, as in every other file (verified on polars 2.1.0 against a `.gz`: `2018|""|` reads as
  `{'b': '', 'c': ''}`, no nulls, with `empty_string_is_null=False`).
- **Header check:** `lf.collect_schema().names()` must equal `LAR_COLUMNS` (the 99 names of
  `hmda-bulk-lar-files.md`) or `TS_COLUMNS` (10). One exception, by exact match: if the header is `LAR_COLUMNS`
  with position 23 `loan_to_value_ratio` (the 2018 snapshot), that column is renamed to
  `combined_loan_to_value_ratio`. It is the same field (the 2018 dynamic and three-year files call it that), and
  one shared table needs one name. Any other drift -> `ValueError` before the lake is opened.
- **`filename`** is added in the sink as `pl.lit(name)`, not appended to every line on disk as QCEW does: the raw
  `.gz` stays the source's bytes, and a per-line Python loop over 53 GB is avoided.

### dtypes (raw = close to source)

| Column(s) | polars | lake | Why |
|---|---|---|---|
| LAR `activity_year`, TS `activity_year` | `Int16` (strict cast) | `smallint not null` | Always 4 digits in every sample (all 16 TS files whole; LAR heads only); the cast doubles as a check that the file is the year it claims (also assert `== Y` of the name, in the count query) |
| TS `lar_count` | `Int64` (strict cast) | `bigint not null` | A count; an integer on every row of all 16 snapshot and dynamic TS files 2018-2025 (verified whole) |
| **every other LAR and TS column** | `String` | `varchar not null` | Codes with leading zeros (FIPS, tract, zip, tax id), sentinels (`NA`, `Exempt`, `1111`, `8888`, `9999`), ranges (`20%-<30%`, `5-24`, `>74`), float noise (`36.2800000000000011`, `1.4E8`), product- and year-specific number formatting (`10.50000` vs `10.5`; 2020 snapshot `loan_amount` `275000.0`). TS `calendar_quarter` holds `1231` and `2022` in 2022. Typing these is `dd_clean`'s job |
| `filename` | `String` | `varchar not null` | Partition key |
| `dd_extracted_at`, `dd_src_modified_at` | `Datetime("us", "UTC")` | `timestamptz not null` | Lineage, as bls |

**No nulls.** Empty fields stay `""` (`empty_string_is_null=False`): empty is a real third state beside `NA` in
`discount_points`/`lender_credits`, and "unused slot" in the `_2`..`_5` columns. Every column is `not null`. Values
are not stripped (no padding was seen in any sample; unverified across whole files).

## 5. Lake: `incubator/V5__hmda_raw.sql`

```sql
create schema if not exists lake.hmda;
create schema if not exists lake.hmda.raw;
create table lake.hmda.raw.lar (activity_year smallint not null, lei varchar not null, ... 97 more varchar not null,
    filename varchar not null, dd_extracted_at timestamptz not null, dd_src_modified_at timestamptz not null);
create table lake.hmda.raw.ts (activity_year smallint not null, calendar_quarter varchar not null, lei varchar not null,
    tax_id varchar not null, agency_code varchar not null, respondent_name varchar not null,
    respondent_state varchar not null, respondent_city varchar not null, respondent_zip_code varchar not null,
    lar_count bigint not null, filename varchar not null, dd_extracted_at timestamptz not null,
    dd_src_modified_at timestamptz not null);
-- last: sqlfluff's duckdb dialect cannot parse it (as V4)
alter table lake.hmda.raw.lar set partitioned by (filename);
alter table lake.hmda.raw.ts set partitioned by (filename);
```

Column order and types must equal the sink's frame exactly (a test pins it, as for QCEW). The sink never creates a
table; an unmigrated lake fails with `duckdb.CatalogException`. A schema change ships as a V6+. `filename` alone is
the partition key: it already determines product and year, and a `(filename, activity_year)` key would add nothing
but a second level.

## 6. Deciding against the lake (`fetch(run, name, args) -> FetchResult`)

Exactly QCEW's §6 contract:

| Lake `max(dd_src_modified_at) where filename = name` (read-only attach; `None` if min != max) | HEAD | Action | status |
|---|---|---|---|
| a stamp | same `Last-Modified` | nothing | `unchanged` |
| a stamp | any other instant | download + sink | `downloaded` |
| none | not sent | download + sink | `downloaded` |
| any, `--force` | not sent | download + sink | `downloaded` |

Equality, not "newer". Content-Length is not stored (no lineage column for it); Last-Modified is enough and is
the same header the sink stamped. Known false positive: a bulk re-upload (Nov 2025) re-downloads unchanged data
once. ETag is not used (S3 multipart, not a content hash; `If-None-Match` ignored).

## 7. Errors (handled, and no more)

| Failure | Handling |
|---|---|
| Connect errors, 408/429/5xx | niquests/urllib3 `Retry(total=5, backoff_factor=2, status_forcelist=...)` (honours `Retry-After`; none seen) |
| Body breaks mid-download (`ChunkedEncodingError`, `ConnectionError`) | tenacity: up to 4 attempts of the whole download with jittered back-off. No Range resume: a file is ~1 min; resume adds `If-Range` logic and the server's 404-not-416 quirk for no real gain |
| 404 on a named file | `HTTPError`, the CLI logs it per file and carries on (non-zero exit) |
| 404 in discovery | The year is not published: stop that product/kind's loop |
| Spool shorter than Content-Length / 0 or 2+ members / not plain deflate | `ValueError` / `BadZipFile`; partial `.gz` deleted |
| Bad CRC or deflate stream | `OSError` from the sink's line pass, before the lake is opened (round 3) |
| Header drift, a row without exactly the kind's field count, a row of another year | `ValueError` before any write |
| Bad `lar_count`, count mismatch | raised inside the transaction -> rollback; the previous partition stays |
| Lake not migrated through V5 | `duckdb.CatalogException` |

Not handled on purpose: content-type checks (they vary), If-None-Match, member-CRC change detection, rate-limit
logic beyond Retry (none observed), resume.

## 8. Expected rows, sizes and time

Expected LAR rows are the snapshot TS `sum(lar_count)` (every TS file downloaded and summed). **Measured
2026-11-09 on the 2025 snapshot: equal** (LAR 13,543,606 rows = TS `sum(lar_count)` 13,543,606); the 2024 one-year
TS sum also equals the Data Browser's 2024 count. The other years are still the TS expectation. The sink's count is
the truth; report (don't fail on) a mismatch with the TS sum.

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
and the 65,536-row flush of round 3):

| Run | Wall | Peak RSS | Requests | Downloaded | `.gz` on disk | Rows written |
|---|---:|---:|---|---:|---:|---:|
| `hmda fetch hmda.snapshot_2025_ts` | 1.9 s | 235 MB | 1 GET | 191,539 B | 191,341 B | 4,782 (TS lines 4,783 incl. header) |
| `hmda fetch` (2025 TS `unchanged`, 2025 LAR) | **1 min 27 s** | **4.33 GB** | 4 HEAD, 1 GET | 737,088,066 B | 737,087,842 B | **13,543,606** |
| `hmda fetch` again | 3.9 s | 183 MB | 5 HEAD, 0 GET | 0 | 0 | 0 (both `unchanged`) |

- LAR phases (5 s RSS samples): GET + spool + gzip rewrap ~22 s (~34 MB/s, RSS ~190 MB); line pass + streaming
  insert ~62 s at ~250% CPU, RSS 3.1-3.75 GB while inserting (4.33 GB peak). 184 s user + 34 s system CPU.
- The `.gz` is the zip minus its headers and central directory (224 B smaller): round 3's rewrap, not the 1.2-1.6x
  of §3's gzip-1 estimate.
- Lake: `lar/filename=hmda.snapshot_2025_lar` 29 parquet files, 678,090,664 B (0.92x the zip; 0.13x the 5.11 GB
  member); `ts` 1 file, 269,439 B.
- Lake checks (read-only `open_lake`, all < 1 s): one `filename` per table, `activity_year` 2025 only, one
  `dd_src_modified_at` per partition (2026-06-23 13:29:40/50 UTC); 0 nulls in every column of both tables
  (`count(*) - count(COLUMNS(*))` summed, and `where not (COLUMNS(*) is not null)`); sentinels kept verbatim:
  `reverse_mortgage` 1/2/`1111` (316,317), `applicant_age` ranges + `8888` (1,825,649), `debt_to_income_ratio`
  ranges, `36`..`49`, `NA`, `Exempt`; `discount_points` `""` 2,999,586 / `NA` 7,137,810 / `Exempt` 320,003;
  `conforming_loan_limit` C/NC/U/NA; TS `calendar_quarter` `4` only. Source quirk kept: 4 `census_tract` values
  are `na`/`Na` rather than `NA`.
- Extrapolation from 2025 (13.5M rows in 87 s, peak 4.33 GB; RSS grew 2.78 -> 3.24 GB from 1M to 3M synthetic rows,
  so it is not linear in rows): the 26M-row 2020/2021 snapshots ~3 min each; `--all-years` (137.7M rows, 7.7 GB down)
  ~15-20 min per product, unmeasured. The peak RSS of a 26M-row year is unmeasured.
- Disk headroom per file: the spool (≤1.52 GB) and its `.gz` coexist briefly.

## 9. Tests (offline, `tmp_path` lake, in-memory zips served by a fake session)

- Download: a zip with one member -> `.gz` equals the member; a zip with a `__MACOSX/` dir and `._` entry -> the
  real member is picked; two real members -> `ValueError`; corrupted CRC -> `BadZipFile`; short body vs
  Content-Length -> `ValueError`; none leave a `.gz`. A ZIP64 member (force `zipfile` `force_zip64=True`).
- Sink: a 99-column LAR with `NA`, `Exempt`, `1111`, empty slots, `20%-<30%`, `-12252`, `36.2800000000000011`,
  leading-zero FIPS -> all kept verbatim, no nulls; the 2018 header with `loan_to_value_ratio` and `""` values ->
  renamed column and empty strings; any other header drift -> `ValueError`; a non-numeric `activity_year` -> rollback
  leaving the previous partition; re-sinking a file replaces only its partition (snapshot and dynamic of one year
  coexist).
- Migration: the frame's schema equals `lake.hmda.raw.lar`/`ts` columns exactly.
- `fetch`: unchanged (HEAD only, no GET), changed (GET + sink), never-sunk (no HEAD), `--force`.
- `discover`: canned HEAD responses 2018..2025 then a 404 -> 8 entries; the 404 page's Last-Modified is not read.
- CLI: bare `fetch` touches only the newest snapshot year; `--all-years` is required for more; a bad name is a usage
  error before any request.

## 10. Verification

1. `just check` (pyrefly 0 errors, no `cast`/`Any`/`type: ignore`), `uv run pytest`.
2. `uv run incubate migrate` applies V5; `hmda discover` lists 8 years per product and kind with the sizes above.
3. `hmda fetch hmda.snapshot_2025_ts` (seconds), then `hmda fetch` (2025 LAR). Record wall time, peak RSS, the row
   count (expect 13,543,606, the 2025 TS sum), `.gz` size. Rerun: both `unchanged`, no GET.
4. Then, only with the user's go-ahead, `--all-years`. Checks per table in one read-only query: `count(*)` by
   `filename`; `activity_year` equals the name's year; distinct sentinel report for the coded columns; TS
   `sum(lar_count)` vs LAR rows per file (report).

## Implementation notes (round 2, 2026-11-09)

Built as above in `packages/dd_scrape/src/dd_scrape/hmda/` (`_schemas.py` columns and `SCHEMAS`, `_files.py` names,
session, `head`/`discover`/`defaults`/`download`, `_lake.py` sink, `partition_modified`, `fetch`), `dd-scrape hmda`
in `cli.py`, `incubator/V5__hmda_raw.sql` (generated from `SCHEMAS`), tests in `packages/dd_scrape/tests/test_hmda.py`.
`LAR_COLUMNS` reproduces both header md5s of `hmda-bulk-lar-files.md` (a test pins them). Where the code differs
from the text above, and why:

- **Name grammar refuses years before 2018** (`FIRST_YEAR`): 2017 is another schema and its pipe zips are 404, so
  `hmda.snapshot_2017_lar` is a usage error rather than a request. The upper bound is the grammar's 2099.
- **`defaults` walks down, and takes products.** It HEADs the product's LAR from next year (UTC) downwards to the
  first 200 (2 HEADs today) instead of discovering upwards from 2018 (9). `--product dynamic` with no `--year` /
  `--all-years` therefore means the newest dynamic year (the plan only defined the bare, snapshot case).
- **Names exclude `--product` too**, not only `--year` / `--all-years`: a name carries its product. `--year`-built
  names pass the same grammar gate as typed ones (so `--year 2017` is a usage error before any request). With
  several products the order is product, year, then TS before LAR.
- **`Content-Length` is required on the GET** (missing -> `ValueError`, like `Last-Modified`), and the session sends
  `Accept-Encoding: identity`, so the spooled byte count is comparable with it by contract, not by observation.
- **A held file whose HEAD is now 404** is a `FileNotFoundError` (logged, the run goes on, exit 1); the plan's table
  had no row for it.
- **Polite delay 0.25 s** before each request (bls uses 1 s): live `hmda discover` made 36 HEADs in 16.9 s.
- **Short body.** urllib3 may itself refuse a body shorter than `Content-Length` (a retried `ChunkedEncodingError`)
  before `download`'s own check; that check is the backstop and is what the tests exercise (their fake site does not
  enforce the length).

Verified: `just check` and `just test` green; `uv run incubate migrate` applied V5 to the local lake; live
`uv run dd-scrape hmda discover` listed 2018-2025 for each product and kind (32 files) with exactly the sizes in
`hmda-bulk-lar-files.md` and no GET. Not yet run: §10 steps 3-4 (any GET of a real file).

## Implementation notes (round 3, 2026-11-09)

After five reviews. Where the code now differs from the text above (and from round 2), and why:

- **The count is a line pass that also checks field counts and the year, before the lake.** polars pads a row with
  fewer fields than the header with `""` (with `empty_string_is_null=False`), so a short LAR row would commit
  invented empty strings past NOT NULL and a `pl.len()` from the same parser. The count is now one scan of the
  `.gz` as whole lines (`separator="\x1f"`, no quoting): `len()`, rows whose `|` count is not `len(columns) - 1`,
  and rows not starting `<year>|` (`activity_year` is the first column of both kinds). Any of the last two is a
  `ValueError` before the lake is opened. A `|` inside a quoted field is refused the same way: none in any sampled
  file. This is the plan's original "year in the count query", not round 2's `replace_strict`, which on the
  streaming engine is a whole-column node that buffered the file (about 2 GB per million rows); the stream now
  casts `activity_year` with a plain strict cast.
- **DuckDB runs the insert with `threads = 2` and `partitioned_write_flush_threshold = 65536`.** At the defaults the
  partitioned insert held about 6 GB per million rows (7.88 GB at 1M synthetic rows); now 2.78 GB at 1M and
  3.24 GB at 3M with the same wall time (`ducklake-streaming-sink.md`). The real years are 11-26M rows.
- **No inflate, no gzip-1 (§3 step 4).** A deflated zip member is a raw deflate stream and a gzip file is that
  stream between a 10-byte header and the CRC/size trailer, so `download` copies the member's `compress_size` bytes
  from after its local header (its own name and extra lengths, which differ from the central directory's) between
  a header stamped with `Last-Modified` and the central directory's CRC and size: 0.3 s instead of 14 s for a
  1.13 GB member (reviewer bench), and the `.gz` is the zip's size, not larger. A stored or encrypted member is a
  `ValueError`. `download` no longer checks the CRC; polars checks the stream and the CRC in the sink's line pass
  (`OSError: corrupt gzip stream ...` / `corrupt deflate stream`), which reads the whole `.gz` before the lake is
  opened, so a corrupt member still writes nothing (the bad `.gz` stays in the run directory as its record).
- **`fetch(run, name, *, force=False)`**, not a `FetchArgs` group: HMDA has one dataset, so the bls flag-group
  pattern bought nothing. `fetch` reads the lake's partition stamp even under `force`, so a lake without V5 fails
  before any GET. `HmdaFile.table` replaces `hmda_table`/`HMDA_RAW`, and `HmdaFile.parse(name).url` replaces
  `file_url`. The frame-vs-`SCHEMAS` check is gone: the frame's schema depends only on code, and the V5 test pins it.
- **An empty selection is an error** (`no HMDA files selected`, exit 1, no run directory): `discover` stops at a
  2018 404, so a withdrawn first year would otherwise mean a silent exit 0. `DEFAULT_PRODUCTS` is the one snapshot
  default for `defaults` and the CLI.

## Open items

- Product default (snapshot) and the Panel/MSA-MD omission are decisions for the user to confirm in round 3.
- Timings are measured for the 2025 snapshot only (§8); other years' rows rest on TS `lar_count`, and the
  2020/2021 (26M-row) peak RSS is unmeasured.
- Licence wording not found (`hmda-program.md`).
