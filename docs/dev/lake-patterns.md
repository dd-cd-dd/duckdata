# Lake patterns: DuckLake through `packages/duckdata`

How the workspace talks to the lake, what DuckLake does and does not do for us, and what was measured. One row per
pattern: **Used** is in the code today, **Rejected** was investigated and dropped, **Not done** is known and
deliberately left. Measured with duckdb 2.0 (ducklake 1.1) and polars 2.1 on 16 threads and 31 GB.

`duckdata` holds the lake and nothing else: `LAKE` (the `ATTACH` target), `open_lake(mode)`, `transaction(con)`,
`table(layer, dataset, name)`, `tables(con, layer, dataset)`, the `Layer` and `DataSet` literals and the lineage
column names. Its docstrings are the API reference; the layout and lineage model are in
[ARCHITECTURE.md](ARCHITECTURE.md).

## Connections and names

| Pattern | Status | Why, and what was observed |
|---|---|---|
| A fresh in-memory connection per unit of work, the lake attached as `lake`, read-only unless asked | Used | A read-only attach refuses every write with `duckdb.Error`. `ATTACH` autoloads `ducklake` and `postgres_scanner` |
| Session `TimeZone` set to `UTC` by `open_lake` | Used | `timestamptz` then reads as `Datetime("us", "UTC")` on every machine; `Etc/UTC` does not compare equal to it. A bare `::date` uses the session zone: write `at time zone 'UTC'` |
| The alias `lake` spelled literally, not exported as a constant | Used | The migrations and `egg.sql` spell it in SQL anyway |
| The lake's target in three places that must agree (`duckdata.LAKE`, `incubator.lake_database()`, the `attach` in `incubator/egg.sql`), with a test | Used | `incubate` is data-agnostic and cannot depend on `duckdata`. Its `data_path` is cwd-relative: every tool runs from the repo root |
| Schemas nested three deep, always fully qualified, paths built by `table()` | Used | `use duckdata.raw.bls.oews` is a parser error at this depth. On disk a nested schema is a UUID directory: the tree does not mirror the hierarchy |
| One catalog query, `tables()`, walking `duckdb_schemas()` by oid | Used | `dd_flock.verify` walks two whole lakes the same way, and `dd_flock.build` reads DuckLake's own metadata tables ([Publishing](#publishing)). `duckdb_tables().schema_name` names only the leaf, so `raw.bls.oews` and `data.bls.oews` look the same there |
| `<source>.<dataset>` as one `Literal` | Used | An invalid pair cannot be spelled |
| `comment on column` / `table`, fully qualified, in migrations of their own (V20 columns, V21 tables), or after the creates in a later dataset's own migration (V22) | Used | Why each column exists (one line, at most 80 characters) and why to use each table (laid out as a git commit message: a summary of at most 60, a blank line, then up to 5 lines). duckdb 2.0.1 accepts both on a nested-schema table. DuckLake keeps them in `ducklake_tag` and `ducklake_column_tag`, which `dd_flock.build` copies with the rest of the metadata. They survive a delete and insert; `create or replace table` drops them, so a table its sink replaces whole (raw OEWS, CES, SAE) has none. Field-by-field semantics stay in the data dictionaries |

## Transactions

| Pattern | Status | Why, and what was observed |
|---|---|---|
| Every write inside `duckdata.transaction(con)`: one DuckLake snapshot or nothing | Used | Raising inside the block is the rollback. A cast failing 99.5% of the way through a 9.9M-row stream left the row count, the snapshot count and the parquet files unchanged; the partial file was deleted |
| Commit outside the `except` that rolls back | Used | A failed DuckLake commit has already ended the transaction; `rollback()` then raises `no transaction is active` and hides the real error |
| Check before commit, inside the block | Used | A count mismatch or a failed assertion undoes the delete or replace that preceded it |
| Staging in a `temp` table inside the lake transaction | Used by no build now (CES until V12, QCEW until V14) | One transaction can write to only one attached database, and `temp` does not count. Every build (OEWS, CES, SAE, QCEW) checks a collected polars frame instead and stages nothing |
| Writing the lake and another attached database (a migration log) in one transaction | Rejected | `TransactionException: a single transaction can only write to a single attached database` |
| Session settings (`threads`, flush thresholds) set before the transaction | Used | They are per connection, and each sink opens its own |
| Nested transactions, savepoints | Not done | DuckDB has none |

Concurrent writers and the commit retry count: [concurrency.md](concurrency.md).

## Constraints and schema

| Pattern | Status | Why, and what was observed |
|---|---|---|
| Tables declared in a migration with `not null` on every column that must have a value | Used | DuckLake enforces it; a null fails the write and rolls it back |
| `alter table ... set not null` straight after a CTAS, in the same transaction, on every sink | Used | CTAS declares no constraints and the constraint does not survive the next replace |
| PRIMARY KEY, UNIQUE, CHECK | Rejected | DuckLake raises NotImplemented. Uniqueness is an assertion before the write ([clean-table-patterns.md](clean-table-patterns.md#checks)) |
| One migration file per dataset and layer (`V<n>__<layer>_<source>_<dataset>.sql`); a schema change is a new file | Used | A nested schema needs its parent first, so `V1` makes the layers and sources. No empty schema for a layer a dataset does not have yet |
| A parity test between a migration's DDL and the schema the code expects (names, order, dtypes, nullability) | Used | Two sources of truth, kept in step by a test rather than by generating one from the other |
| Partitioning a raw table by `filename` | Used | Where several source files share a table: a sink replaces one file's rows |
| Partitioning a clean table by `year` | Rejected | A year written by its own insert already lands in its own files: replacing it dropped whole files either way (0 delete files), and partitioning made the insert 3.8x slower (5.4 s against 1.4 s for 14.5M rows) |
| Data inlining switched off per schema, before the create, for a table with nested columns (`call lake.set_option('data_inlining_row_limit', 0, schema => 'data.fred.series')` in V19, for `series.dd_tags`, a `varchar[]`; `data.ffiec.hmda` in V22) | Used | A table's inlined-data table is made with the table: every live table has one (`observations`, table 131, has `ducklake_inlined_data_131_137`), and a table-level option set after the create still left `ducklake_inlined_data_3_3` on a scratch DuckLake. `dd_flock` rebuilds inlined tables from `INLINED_TYPES`, which has no LIST or STRUCT (and keys `kinds` by column name, child columns included), so it would raise `KeyError: 'list'`. Set on the schema before the create, the new table gets none. Follow-up: teach `dd_flock` nested types |

## Reading the lake into polars

| Pattern | Status | Why, and what was observed |
|---|---|---|
| `pl.DataFrame(relation)` on a relation with the projection and the row filter applied (`dd_clean._polars.read`) | Used | DuckDB applies DuckLake's snapshots, delete files, inlined rows and column mapping, and hands the rows over as an Arrow C stream without pyarrow; its plan shows the projection and filter on the `Ducklake Scan`. `data_1_alldata`'s 6,023,970 rows x 7 columns: 0.5 s, 317 MB, 0.96 GB peak RSS |
| `relation.pl()` | Rejected | Needs pyarrow, lazy or not |
| `pl.scan_parquet` over the lake's data files | Rejected | It would see neither DuckLake's snapshots nor its delete files, inlined rows or column mapping |
| A row's DuckLake `rowid` as its identity (`read(..., rowid="loan_id")`) | Used for HMDA | DuckLake assigns it when the row is written and returns it for that stored row on every read, at any snapshot: measured on a scratch DuckLake, it survives `ducklake_merge_adjacent_files` and an `update`, a deleted and re-inserted partition gets new ids above every earlier one, a read `at (version => n)` returns that snapshot's ids. Each live HMDA partition is one contiguous range, and a range filter on it is pushed into the DuckLake scan (2M rows of 11 columns in 0.3 s). A virtual column: `from <table>` does not carry it, so `read` selects `rowid as <name>, *`. Not exercised: `ducklake_rewrite_data_files`, expire and cleanup, the published DuckDB-file copy |

## Streaming a polars frame in

`lf.collect_batches(engine="streaming", lazy=True)` is an Arrow C stream; `con.register(name, stream)` hands it to
DuckDB, which pulls it batch by batch into one `create or replace table ... as` or `insert ... by name`.

| Pattern | Status | Why, and what was observed |
|---|---|---|
| polars lazy frame -> `collect_batches(lazy=True)` -> registered Arrow C stream -> one DuckLake write | Used | No frame is collected whole and no pyarrow is needed. Against collect-then-write: 8.0 GB -> 3.9 GB and 5.2 s -> 2.8 s on a 1.26 GB file, and the peak grows far more slowly than the file |
| A collected frame registered as `rows.lazy().collect_batches(lazy=True)` (`dd_clean._polars.replace`) | Used | Where the frame must be whole anyway, to be checked before the write. DuckDB reads a registered `pl.DataFrame` through pyarrow, which is not a dependency |
| A polars IO source (`polars.io.plugins.register_io_source`, a Python generator) yielding frames built from reads on a second, read-only lake connection, registered as `collect_batches(engine="streaming", lazy=True)` and consumed by one `insert` | Used for HMDA | Memory is bounded by a band, not the year (above). polars 2.2 marks the API unstable; the measured fallback is a commit per band. An exception in the generator reaches the caller as a `duckdb` error, so the generator keeps it to re-raise as is. The `insert` pushes no filter, projection or limit into the source (measured: one call with all three `None`); the source raises if one ever arrives, since it would write part of a year |
| Several `insert`s of one table in one transaction | Rejected for large writes | RSS grew 0.6-0.9 GB per 2M-row insert until the commit, against a DuckLake and a plain DuckDB file alike, reading on the same or a second connection; not diagnosed, avoided by one insert fed by a stream |
| Collecting the frame and writing it through ADBC (`write_database`) | Rejected | Peak memory grows in step with the file: 19.6 GB for 3.8 GB of input |
| narwhals' own polars-to-DuckDB hand-off | Rejected | There is no lazy path: `lazy(backend="duckdb")` exists only on a collected frame and builds on DuckDB's default connection, not the one with the lake attached |
| polars `sink_parquet` to a temporary file, then a `read_parquet` CTAS | Rejected | Peaks lower (2.3 GB), but adds a second copy on disk, cleanup after a failure and a temp path that must never land under the lake |
| Capping DuckDB's write buffers for a partitioned insert: `threads = 2`, `partitioned_write_flush_threshold = 65536` | Used | At the defaults each thread buffers 524,288 rows per partition: 7.9 GB per million 99-column rows, growing linearly. Capped: 2.8 GB at 1M rows, 3.2 GB at 3M, the same wall time. Applied in the HMDA sink only; the QCEW sink writes a partitioned table at the defaults |
| `memory_limit` alone for the same problem | Rejected | `OutOfMemoryException` at 2 GB, 5 to 9x the wall time at 4 GB |
| `POLARS_MAX_THREADS` and DuckDB `threads` as deployment knobs | Not done | Most of a sink's peak is per-thread buffers (polars' CSV reader about 120 MB a thread, DuckLake's parquet writer about 1.5 GB at 16). At 4 threads a 1.4 GB input peaks at 0.85 GB instead of 2.8 GB, same wall time. polars reads the variable only before import. `chunk_size`, `maintain_order` and `preserve_insertion_order` change nothing |

Traps, each of which cost a debugging session:

1. **A registered stream can be read once.** A second read returns 0 rows with no error, so a stray `count()` before
   the write would replace a table with an empty one. Hence `rows_reconcile`, which compares the rows written with
   raw's (count, min, max and sum of the key) before commit.
2. **`collect_batches(lazy=True)`.** The default starts the query at once; an abandoned eager stream kept running
   (1.8 GB, 1.3 s of CPU).
3. **Register the stream by name.** A replacement scan of a Python variable looks unused to ruff (`F841`), and
   `--fix` deletes the assignment.
4. **Errors arrive as DuckDB's.** A polars cast failure inside the stream is a `duckdb.InvalidInputException` with
   the polars message inside and no `__cause__`; a lake that refuses the write raises other `duckdb.Error`s.
5. **Row order is not preserved.** DuckDB scans the stream and writes on several threads; a sorted insert comes
   back as runs. Read back with `order by`. Only `threads = 1` keeps order, at twice the wall time. Files still hold
   near-disjoint key ranges, so a sort is worth it for pruning.
6. **`fetchall` on `timestamptz` needs pytz**, which `duckdata` depends on, and returns UTC `datetime`s. Reading with
   `pl.DataFrame(con.sql(...))` or `epoch_us()` avoids it, but that read makes nanobind print "leaked N instances"
   at exit, harmlessly.
7. **Lineage timestamps must be tz-aware.** polars reads a naive value as UTC without complaint;
   `dd_scrape._lineage.stamp` rejects one and converts any other zone.
8. **DuckDB results are `tuple[Any, ...]`.** Annotate them `list[tuple[object, ...]]` and narrow with `isinstance`
   or `match`, so no `Any` reaches typed code.

## Storage

| Pattern | Status | Why, and what was observed |
|---|---|---|
| Replacing a table, a partition or a year in one transaction | Used | The replaced files stay on disk for time travel, so each rebuild adds a full copy (10.1 GB on disk for 3.1 GB live after rebuilding 20 years) |
| `ducklake_expire_snapshots` + `ducklake_cleanup_old_files` | Not done | They work (187 MB of dead copies removed, every row left), but they act on the whole lake and end time travel for every table: a policy to decide, not a step of a build |
| DuckLake snapshots as the record of when a table was written | Used | Hence no `dd_built_at` or `dd_cleaned_at` column |
| `target_file_size` 15 MB (`V11`; `V1` set 20 MB) | Used | DuckLake rolls to a new file only once a write has passed the target, so a file overshoots it by up to one row group: at 20 MB, 67 HMDA files were 25.0 to 26.3 MiB, over the Pages limit of 25 MiB. At 15 MB the largest live file is 22.6 MiB |
| `parquet_row_group_size` 20,000 rows on `raw.fred.catalog` (`V17`) | Used | The overshoot is one row group, and a default one (122,880 rows) of `category_series` is up to 16.6 MB of `notes`: one file landed at 29.3 MiB. At 20,000 rows the largest row group is 3.2 MB and the largest file 16.3 MiB. Set per schema: no other table has a file over the limit |
| Rewriting a table written before `V11`: per `filename` partition, one transaction of `delete ... where filename = ?` then `insert ... by name select * from <table> at (version => n) where filename = ?`, `(count(*), sum(hash(row)::hugeint))` compared before commit | Used once (`raw.ffiec.hmda.lar`, 2026-11-13: 16 partitions, 21 min at 4 threads, 3.7 GB peak) | Exact and resumable, no download. 629 files became files of at most 21.3 MiB; the old ones stay on disk, ended, until expire and cleanup. `ducklake_rewrite_data_files` and `ducklake_merge_adjacent_files` never split a file |
| Snappy parquet at the lake's `target_file_size` | Used | zstd would be about 28% smaller (114 MB against 158 MB for one 14.5M-row year); not adopted |
| A build-time `memory_limit` | Not done | `open_lake` sets none, so DuckDB takes up to 80% of RAM and spills to `.tmp/` in the cwd beyond it. A 14.5M-row year builds in 6.9 s at 7.8 GB unlimited, 9.2 s under 4 GB, 20.3 s under 1 GB |

## Publishing

`dd_flock` (`build`, `verify`) and `scripts/publish-lake.sh` put the lake on Cloudflare Pages at
`https://lake.mallard.fish`, read with `attach 'ducklake:https://lake.mallard.fish/catalog.duckdb' as duckdata (read_only)`.
The lake was first served from the apex, `https://mallard.fish`, in one Pages project with the console, under zone
rules keyed to its paths (`/duckdata/*` and `/catalog.duckdb`); the measurements below that are not dated were taken
there.

| Pattern | Status | Why, and what was observed |
|---|---|---|
| The lake on a host and a Pages project of its own (`duckdata-lake`, `lake.mallard.fish`); the landing page, the console, the notebook site and the docs on four others, each an instance of `infra/modules/pages_site` | Used | A deployment is a project's full manifest, so one site's publish never restages or replaces another's, and the console is published without the lake or Postgres. The host serves nothing but the lake, so the zone rules below name the host and no path. The console and the notebook site read it cross-origin, which the CORS rows below cover |
| A DuckDB-file copy of the catalog, its `data_path` the lake's URL (`https://lake.mallard.fish/duckdata/`) | Used | DuckDB reads a SQLite file over HTTP 4 KB a request: one filtered HMDA query took 1,386 catalog requests and 61 s from a local server, against 17 and 0.66 s for a DuckDB file. 12.6 MB on 2026-12-10 |
| Publishing the SQLite catalog, attached with `override_data_path` | Rejected | As slow as above, and the option is attach-time only: the published catalog would never name its URL |
| The copy made from a fresh DuckDB-file DuckLake's own DDL, every `ducklake_*` table filled from the local one, then `data_path` updated | Used | DuckLake has no catalog migration. The inlined-data tables are rebuilt with native column types (SQLite held them as `VARCHAR` and `BIGINT`, Postgres holds a string as `BLOB` and a date or timestamp as `VARCHAR`, and DuckLake checks the type on read: `expected SMALLINT ... but read BIGINT`); deletes of inlined rows live in `ducklake_inlined_delete_<table_id>`, which no metadata table lists |
| The copy expired to its latest snapshot | Used | It then names only live files, so the ended, oversized ones are never staged. No time travel on the published lake; the local lake keeps its history |
| Live data and delete files hardlinked into `lake-site/duckdata/` at their paths under `duckdata/` | Used | No extra disk, and the deploy directory is exactly the catalog's live set. Symlinking the data directories would take ended files too |
| wrangler's content-hash dedup | Used | Every deployment is a full manifest, so the whole lake is staged each time, but only files Cloudflare lacks are uploaded: a publish with no lake change sent 1 file (the rebuilt catalog) of 959. On 2026-12-10 the staged lake is 3,741 data files, 45.7 GB |
| The whole lake uploaded by one `wrangler pages deploy` (4.154.0) | Rejected | It cannot finish a large upload, and keeps nothing of one it does not finish. Its upload token lasts 30 minutes (`exp - iat` = 1800); the uploads in flight when it expires fail with `Expired JWT` after another has renewed it, and each is counted against five retries that every upload shares and nothing resets, so the run dies at about the third expiry. Uploaded files are registered (`upsert-hashes`) only once all are up, so the next run's `check-missing` reports every file missing. On 2026-12-11 the first upload to `duckdata-lake` stopped 94 minutes in with 1,688 of 3,743 files and 31.4 GB up (5.8 MB/s), and the rerun began at 0 of 3,743 |
| Upload in batches of at most 2 GiB with `wrangler pages project upload`, then deploy (`scripts/publish-lake.sh`) | Used | That command is the upload half of a deploy (absent from wrangler's help): it sends the files of a directory that Cloudflare lacks and registers them, with no deployment, under a token passed in `CF_PAGES_UPLOAD_JWT` (from the project's `upload-token` endpoint). Each batch is a directory of hardlinks with a token of its own, so a batch that is up stays up and a rerun resumes at the first that is not; the command cannot renew its token, hence a timeout under the token's 30 minutes. On 2026-12-11 the 45.7 GB went up in 22 batches of about 8 minutes each (176 minutes, 4.3 MB/s) with no retry, and the deploy that followed hashed the lake for 3 min 45 s and sent 0 of 3,743 files. A publish with nothing new pays that hashing twice |
| A zone Cache Rule (`infra/main.tf`): everything on `lake.mallard.fish` cache-eligible, edge and browser TTL respecting the origin | Used | Cloudflare serves Range only from the zone cache, and `.parquet` and `.duckdb` are not cacheable by default (`cf-cache-status: DYNAMIC`): Pages answered a ranged GET with 200 and the whole body, and a HEAD with no `Content-Length`, without which DuckDB never tries a range. With the rule the first (MISS) request gets 206; an attach plus a query of `ces.annual` is 19 ranged GETs and 5.8 MB, where it used to download the 10 MB catalog and every file touched whole. `_headers` keeps the TTLs: the catalog (`no-cache`) is revalidated on every request and still served ranged, so a publish shows at once with no purge. DuckDB sends one range per request, so Cloudflare's multi-range limit never applies; `SET force_download = true` goes back to whole files. A Pages 404 is `no-store` and came back `cf-cache-status: BYPASS`, so naming the whole host caches no missing file's 404. The rule is a zone rule, so the project's `pages.dev` name is outside it: there a ranged GET of the catalog still returned 200 and all 12,595,200 bytes (2026-12-11), so the lake is read at `lake.mallard.fish` only |
| That rule with the default browser TTL, or an edge TTL override | Rejected | `cache: true` alone rewrites the catalog's `no-cache` to `max-age=14400` for browsers, and an edge TTL override serves a stale catalog after a publish |
| `_headers` or request headers alone | Rejected | About 20 variants (`Cache-Control`, `CDN-Cache-Control`, `Accept-Ranges`, query strings): every one stayed `DYNAMIC` and 200 |
| Lake files renamed to a default-cacheable extension (`.bin`) | Rejected | Range works with no rule, but every DuckLake path changes and the attach needs `(TYPE duckdb)` |
| A Pages Function slicing `env.ASSETS.fetch` | Rejected | Range works, on `pages.dev` too, but every read is a Function invocation (100k a day on the free plan), `ASSETS.fetch` gives no `Content-Length` so every publish must regenerate a list of sizes, and a read at offset N streams N bytes |
| Serving the lake from R2, which holds larger files | Not done | Pages serves Range through the rule above; R2 would only lift the 25 MiB file limit |
| CORS headers on everything `lake.mallard.fish` serves, from a zone Response Header Transform Rule (`infra/main.tf`): `Access-Control-Allow-Origin: *`, `Access-Control-Expose-Headers: Content-Range, Accept-Ranges`, `Cross-Origin-Resource-Policy: cross-origin`, `Timing-Allow-Origin: *` | Used | For pages on another origin: the console (`console.mallard.fish`) and [the notebook site](notebook-patterns.md). Pages alone sends only `Allow-Origin: *`, so a script could read no header but `content-length`, `content-type` and `cache-control`. A zone rule needs no lake redeploy; measured on 200, 206, 304, 404 and 416, with `Allow-Origin` exactly once. `*` because the lake is public, read-only and takes no credentials |
| Exposing `ETag` | Rejected | duckdb-wasm's httpfs sends `If-Match` as soon as it can read an ETag (malformed, duckdb-wasm#2306), `If-Match` needs a preflight, and with no 2xx preflight `ATTACH` fails with a misleading `HTTP 404 Not Found`. Unexposed, duckdb-wasm attaches cross-origin with no `If-Match` and no preflight (the console's e2e suite against production's headers: 0 `OPTIONS`). The console's republish check cannot then rest on response headers (Pages sends no `Last-Modified`, and the catalog's `Content-Length` usually repeats), so it hashes the catalog's first 12,288 bytes instead (`apps/dd-console/README.md`, "A lake on another origin") |
| CORS preflights: a request-transform rule rewrites every `OPTIONS` on `lake.mallard.fish`, and nothing else, to `/cors-preflight`, routed (`lake.mallard.fish/cors-preflight*`) to a Worker (`infra/cors-preflight.js`) that answers 204 | Used | Pages answers every `OPTIONS` with 405, which failed a suffix range or `If-None-Match` in Chromium 151 and Firefox 153, and every Python `requests` call in Firefox (it preflights the script-set `User-Agent`); all succeed now. GET and HEAD never reach the Worker. A Workers route is matched after the rewrite (measured on the apex; the docs do not say), and the trailing `*` keeps a query string (`catalog.duckdb?v=1`). `Max-Age` 86400 and `Allow-Headers: *`: one `OPTIONS` served five requests in a notebook session. If the account's Worker requests run out the route fails closed: preflights fail as before, reads are unaffected |
| A Worker route or a Pages Function on the lake paths themselves | Rejected | Routes and `_routes.json` cannot match on method, so every read would spend the Free plan's 100,000 Worker requests a day (an attach alone is about 24) |
| `_headers` on the lake project for CORS | Rejected | It applies to the 405 but cannot change its status, and a change needs a lake redeploy |
| Snippets or a WAF custom response answering `OPTIONS` | Rejected | Not on the Free plan: Snippets are unavailable and custom responses are Pro and up, 400-499 only |
| `lake-site/404.html`, and a `404.html` in every other deploy directory | Used | Without one Pages answers a missing path with `index.html` and a 200 (measured when the console's page shared the lake's project). DuckDB probes `catalog.duckdb.wal` at attach and must get a 404 |
| `verify`: per table, columns, `count(*)` and `sum(hash(row)::hugeint)` on both sides | Used | Order-independent with no overflow; `bit_xor` was rejected because duplicate rows cancel. Snapshots are not compared |
| `verify` hashing a table with a `filename` column one filename at a time | Used | One scan of `raw.ffiec.hmda.lar` over HTTPS ran out of a 4 GB `memory_limit`. The filter must be a plain `filename = ?` (`is not distinct from` defeats pruning). The whole-table `count(*)`, answered from metadata with no request, catches remote rows under any other filename. Measured while Pages served whole files; not re-measured with Range |
