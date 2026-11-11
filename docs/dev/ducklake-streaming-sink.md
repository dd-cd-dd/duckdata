# Streaming BLS files into DuckLake: narwhals, `to_native()`, Arrow C stream

> **2026-11-09: the pipeline is now plain polars.** narwhals was dropped from dd_scrape: it took a
> `pl.LazyFrame` in and handed one back, and it needed a pyrefly `strict-callable-subtyping`
> exception for `_common.py`. The polars expressions are the ones narwhals compiled to, so every
> measurement below still holds. The independent count is `lf.select(pl.len()).collect().item()`,
> narrowed to `int` with `isinstance`. Each sink owns its read: `_common.replace_raw_table`
> (tab-separated `time.series`) and `_qcew.replace_file_partition` (comma-separated QCEW); there is
> no shared `typed_file` any more. The narwhals sections below are kept as the record of why.

Checked on 2026-11-07 with narwhals 2.28.0, polars 2.1.0, duckdb 2.0.0, pyrefly 1.4.0, against the
raw files of the BLS run of 2026-11-07T08:08:28Z and throwaway lakes hatched from `egg.sql` and the schema migration of the day. Replaces
the collect-then-`write_database` sink of commit 188ebf0.

## Bottom line

**narwhals writes the pipeline and `to_native()` hands back the `pl.LazyFrame`. That frame's
`collect_batches(lazy=True)` is an Arrow C stream, which DuckDB pulls batch by batch into a single
`create or replace table` inside an explicit DuckLake transaction.** No frame is ever collected
whole, no pyarrow is needed, and peak memory roughly halves and grows far more slowly than the
file (mostly per-thread buffers, see below). The lake gets the same dtypes and contents as before, and a failure anywhere in the file leaves the
previous table untouched.

```
pl.scan_csv ─ pl exprs (strip, null token, T/F, strict cast, lineage)
  ─ .collect_batches(engine="streaming", lazy=True) ─ con.register("bls_src", …)
  ─ with duckdata.open_lake("write") as con, duckdata.transaction(con):
      create or replace table lake.raw.bls.<dataset>.<t> as from bls_src ─ rows == independent count, lineage set not null ? commit : raise (= rollback)
```

## Why this route, and not narwhals' own DuckDB hand-off

- **narwhals has no lazy path from polars to DuckDB.** `nw.LazyFrame.lazy()` takes no backend
  and returns itself. `lazy(backend="duckdb")` exists only on the eager `DataFrame`, which is
  already collected (the collect we are removing), and it builds `duckdb.table("_df")` on DuckDB's
  *default* connection, not the one with the lake attached. `LazyFrame.collect(backend=…)` always
  runs polars' `.collect()` first.
- **The streaming bridge is polars, not narwhals.** `collect_batches()` returns `_CollectBatches`,
  which has `__arrow_c_stream__`. DuckDB 2.0 reads that through `register`/`from_arrow` without
  pyarrow, and it was verified with `sys.modules["pyarrow"] = None`. Handing DuckDB a
  `pl.LazyFrame` or `pl.DataFrame` directly needs pyarrow. narwhals still earns its place by
  writing the transform, and `to_native()` is the hand-back that the streaming write needs.
- **Running narwhals on a DuckDB `read_csv` relation was rejected.** It is lighter (oe.series
  2.4 GB) but 2x slower, and it weakens every strictness rule:
  - DuckDB's CAST accepts `'1.5'`→2, `'1e2'`, `'0x10'`, `'1_000'` and `' 1'`. A year of `1939.5`
    was silently written as 1940.
  - On DuckDB, `replace_strict` needs a `default`, so the T/F mapping can't be strict, and DuckDB
    reads `yes`/`1` as true.
  - `nw.Datetime("us", "UTC")` raises unless the session time zone is exactly `UTC` (this machine
    uses `Etc/UTC`).
  - `read_csv(strict_mode=True)` returned 0 rows with no error.
- **Running polars `sink_parquet` to a temp file, then `read_parquet` CTAS, was rejected.** It peaks
  lower (2.3 GB on oe.series) but adds a second copy on disk, cleanup of a partial file after a
  failure, and a temp path that must never land under `./duckdata/`.

## Peak RSS (`/usr/bin/time -v`, default 16 threads)

| file | rows | before: collect + ADBC | after: stream | wall before → after |
|---|---|---|---|---|
| oe.series (1.26 GB, quoted text) | 6,023,970 | 8.01 GB | 3.93 GB | 5.2 s → 2.8 s |
| oe.data.1.AllData (330 MB) | | 2.46 GB | 1.58 GB | 1.9 s → 1.4 s |
| ce.data.0.AllCESSeries (350 MB) | 8,403,729 | 2.60 GB | 1.59 GB | 2.1 s → 1.4 s |
| sm.data.1.AllData (550 MB) | 9,943,746 | 2.94 GB | 1.75 GB | 2.5 s → 1.5 s |
| ce.data ×4 (1.41 GB) | 33,614,916 | ~7.5 GB | 2.76 GB | 7.3 s → 2.9 s |
| oe.series ×3 (3.8 GB) | 18,071,910 | 19.6 GB | 4.66 GB | |

- **The baseline grows in step with the file. The stream grows far more slowly, but it still
  grows.** Most of the peak is per-thread buffers: polars' streaming CSV reader holds about 120 MB
  per thread (1.8 GB at 16 threads, 360 MB at 2) and DuckLake's parquet writer adds about 1.5 GB at
  16 threads. On top of that the DuckDB/DuckLake write adds about 0.45 GB of anonymous memory per
  doubling of the input: ce.data goes from 1.59 GB to 2.76 GB at 4x the rows (+77%), and oe.series
  from 3.93 GB to 4.66 GB at 3x. Max RSS also counts the source file's mapped pages (about one file
  size of `RssFile`) from the `select(pl.len())` count pass, so the oe.series figure mixes about
  1.2 GB of mapped file with about 4 GB of anonymous memory. Cap DuckDB with `set memory_limit` /
  `threads` if a hard bound matters. With `POLARS_MAX_THREADS=4` and
  DuckDB `threads=4`, ce.data peaks at 0.72 GB and the ×4 copy at 0.85 GB, with the same wall
  time. polars reads that variable only before import, so it is a deployment knob, not code.
  `chunk_size`, `maintain_order` and `preserve_insertion_order` change nothing.
- **A partitioned table needs DuckDB's write buffers capped (HMDA, 2026-11-09).** At the defaults
  (16 threads, `partitioned_write_flush_threshold` 524,288 rows per thread) an insert into a table
  partitioned by `filename` buffers rows until a thread's partition reaches the threshold: about
  5-6 GB of RSS per million 99-column rows, growing linearly (reviewer probes: 3.9 GB at 0.5M,
  7.1 GB at 1M, 12.2 GB at 2M), so an 11-26M-row HMDA LAR year would need tens of GB or spill into
  `.tmp` under the cwd. `memory_limit` alone either fails (`OutOfMemoryException` at 2 GB) or
  crawls (4 GB: 5-9x the wall time). `ffiec.hmda.replace_file_partition` sets `threads = 2` and
  `partitioned_write_flush_threshold = 65536` on its connection. Measured on a synthetic 99-column
  pipe LAR (~500 B/row, gzip -1), whole sink including the count pass:

  | rows | DuckDB defaults | threads 2, flush 65,536 |
  |---:|---:|---:|
  | 1,000,000 (162 MB .gz) | 7.88 GB, 9.7 s | 2.78 GB, 9.9 s |
  | 3,000,000 (486 MB .gz) | | 3.24 GB, 30.3 s |

  The real 2025 snapshot LAR (13,543,606 rows, 5.11 GB uncompressed) peaked at 4.33 GB for the whole `fetch`,
  3.1-3.75 GB while inserting, in 1 min 27 s (`hmda-extraction-plan.md` §8). The HMDA count is not
  `select(pl.len())` but a pass over the `.gz`'s physical lines that also checks each row's field count, because
  polars pads a short row with `""`. The reviewer's probes: threads 4 levels off at about 4.2 GB by 4M rows, threads 1 is about 0.4 GB
  lower and 25% slower, and the parquet layout (9-12 files of 13-38 MB per 2M rows) is unchanged.
  `replace_strict` on the stream is a whole-column node that buffers every other column until it
  has the column (2 GB per million rows); element-wise casts stream. The QCEW sink also writes a
  partitioned table at the defaults: not yet capped.
- **The independent row count is close to free.** `select(pl.len())` on the same scan takes
  0.04 s on oe.series and 0.03 s on sm.data, because polars counts lines without parsing.

## Atomicity

- **A bad token 99.5% of the way through leaves the old table untouched.** The test was a copy of
  sm.data.1.AllData with `abcd` in `value` at line 9,894,029 of 9,943,747. It fails with
  `duckdb.InvalidInputException: … reading the stream registered as 'bls_src' failed: conversion
  from str to f64 failed in column 'value' … ["abcd"]`. Afterwards the row count, the
  `dd_sourced_at` stamp, the snapshot count, the catalog's data files and the parquet files on
  disk are all unchanged. A directory watcher saw DuckLake write 21 MB of the new parquet file
  before the error, and the rollback deleted it.
- **Raising inside the transaction is the rollback.** The sink opens the lake with
  `duckdata.open_lake("write")`, registers the stream, and inside `duckdata.transaction(con)` runs
  the CTAS and checks the count, so the block commits only on a match. Any exception, from the CTAS
  or the count check, makes `transaction` roll back and re-raise it unchanged (and closing the
  connection on leaving `open_lake` would roll back an open transaction anyway). Both cases were
  checked on the same lake:
  - Cast failure deep in the stream: nothing changed.
  - A stream cut to 2,000,000 rows: `ValueError: the lake wrote [(2000000,)], counted 9943746`, and
    nothing changed, no orphan files.

  A good sink afterwards adds exactly one snapshot and one file.
- **Other failures:**
  - A `Y` in a boolean column fails with `incomplete mapping specified for replace_strict` and
    creates no table.
  - An empty file raises polars `NoDataError` before DuckDB is touched.
  - Two processes replacing the same table: one commits, the other gets `TransactionException:
    Failed to commit DuckLake transaction`, and no files are orphaned.

## Dtypes and contents

- **The lake types are unchanged.** `describe` gives the same result for both writes: `VARCHAR`,
  `SMALLINT` (year, begin/end year, sort_sequence), `TINYINT` (display_level), `DOUBLE` (value),
  `BOOLEAN` (selectable), and `TIMESTAMP WITH TIME ZONE` for the two lineage timestamps
  (`dd_as_at_date`, `dd_sourced_at`). `dd_effective_date`, added since, is a `pl.date(...)`
  expression that streams through `collect_batches` into the CTAS as `DATE`.
- **The contents are unchanged.** An order-independent hash over every non-lineage column, plus
  the sum of `epoch_us` of each lineage timestamp, is identical between the old and new writes for
  oe.series, oe.occupation (quoted), oe.industry and ce.series.
- **Nulls appear only in the `NULL_TOKENS` columns** (`value`, `footnote_codes`). The schema
  doesn't enforce this: neither write declares any column `NOT NULL`, so it rests on the strict
  casts.

## Typing

*Historical: the narwhals bullets below describe the pipeline before 2026-11-09. dd_scrape no longer
uses narwhals and has no pyrefly sub-config; dd_clean's `_lake.py` keeps its own.*

- **Under the repo's strict preset, `nw.from_native(pl.LazyFrame)` doesn't type-check.** pyrefly
  reports `no-matching-overload`, and annotating `nw.LazyFrame[pl.LazyFrame]` gives
  `bad-specialization`. The cause is that the strict preset turns on `strict-callable-subtyping`.
  narwhals' `NativeLazyFrame` protocol declares methods as `(*args: Any, **kwargs: Any) -> Any`,
  and the typing spec says such a signature accepts any callable, but this flag refuses that.
- **The fix is one line under `[tool.pyrefly]`: `strict-callable-subtyping = false`.** That
  restores the spec behaviour. With it, `from_native` gives `nw.LazyFrame[pl.LazyFrame]` and
  `.to_native()` gives `pl.LazyFrame`, with no cast, `Any` or ignore in the code. The whole repo
  stays at 0 errors. The flag is scoped to `bls/_common.py` with a `[[tool.pyrefly.sub-config]]`
  (pyrefly reads the key there: an unknown key in the same block warns, this one doesn't), so every
  other file keeps strict callable subtyping.
- **The alternative was rejected.** It used `nw.scan_csv(..., backend="polars")` and narrowed
  `.to_native()` with `match … case pl.LazyFrame()`. That needs no config change, but it is typed
  `LazyFrame[Any]`, so `Any` flows through the whole pipeline. The `with_column_names` lambda also
  goes through `**kwargs: Any` and trips `implicit-any-lambda`.
- **DuckDB results are `tuple[Any, ...]`.** Never assign them to an `int`. The sinks annotate the
  insert's result `list[tuple[object, ...]]` and compare it with `[(rows,)]`, where `rows` is the
  polars count narrowed by `isinstance`.

## Traps

1. **The batch stream can be read only once.** A second read of the registered view returns
   **0 rows with no error**. A stray `count()` or probe before the CTAS would replace the table
   with an empty one. This is why the CTAS count is checked against an independent
   `select(pl.len())` before commit.
2. **Use `collect_batches(lazy=True)`.** The default starts the query at once. An abandoned eager
   stream kept running and used 1.8 GB and 1.3 s of CPU, where the lazy one stayed at 69 MB.
3. **Register the stream by name.** Use `con.register("bls_src", …)`. Don't rely on a replacement
   scan of a Python variable: ruff flags it as `F841`, and `just check` (`--fix`,
   `unsafe-fixes = true`) deletes the assignment, which breaks the CTAS.
4. **The error type changes.** A cast failure now arrives as `duckdb.InvalidInputException` with
   the polars message inside and `__cause__` set to `None`, not as `pl.exceptions.PolarsError`. A
   lake that refuses the write raises `duckdb.Error` subclasses (`CatalogException`,
   `TransactionException`). The CLI's `_FAILURES` and the tests must catch these.
5. **Row order is not preserved, and never was.** DuckDB scans the Arrow stream on several
   threads, so even a 2-row file can land as `['236', '-']`. The ADBC write didn't keep file order
   either: 20,001 of 22,049 ce.series rows were out of place, and 5.79M of 6.02M for oe.series.
   Tests must read back with `order by`. Only `threads = 1` keeps order, and it doubles the wall
   time.
6. **Don't call `rollback()` around the commit.** After a failed DuckLake commit the transaction is
   already gone, so `rollback()` raises `cannot rollback - no transaction is active` and hides the
   real error. `duckdata.transaction` therefore rolls back only an exception from its body and
   commits outside that `except`; use it rather than calling `begin`/`commit`/`rollback` by hand.
7. **Reading TIMESTAMPTZ into Python fails without pytz.** DuckDB's `fetchone`/`fetchall` raise
   on those columns. Read back with `pl.DataFrame(con.sql(…))`, which goes through the Arrow C
   stream with no pyarrow and gives `Datetime("us", "UTC")` in a UTC session (as `open_lake` sets), or use
   `epoch_us()`. That polars read makes nanobind print "leaked N instances" at interpreter exit.
   The message is harmless and the exit code stays 0.
8. **Lineage timestamps must be tz-aware.** `pl.lit(…, pl.Datetime("us", "UTC"))` pins the type
   on the polars backend, but polars then raises `TypeError` for a value in any other zone and
   silently reads a naive value as UTC. `dd_scrape._lineage.stamp`, which every sink calls, rejects a
   naive `as_at` or `sourced_at` with `ValueError` and passes `.astimezone(UTC)` of an aware one, so
   any zone lands as the same instant.
9. **`not null` on a CTAS table is set after the fact, every time.** `create or replace table ... as`
   declares no constraints, so the sink runs `alter table ... alter column ... set not null` for
   each of the three lineage columns in the same transaction, straight after the CTAS. The
   constraint does not survive the next replace, so it is applied on every sink; a null fails it
   with `CatalogException ... the column has NULL values` and rolls the sink back.
