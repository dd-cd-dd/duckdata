# Concurrency

DuckLake and its Postgres catalog provide the atomicity of every write; the project adds no coordination of its own
to the lake's. Two publishes at once are settled after the deploy ([publishing](ARCHITECTURE.md#publishing)).

- **A write is one transaction.** A [landing](ARCHITECTURE.md#landings), a clean table's replace, or a period's delete
  and insert commits as one DuckLake snapshot inside `dd_flock.staging.transaction(con)`, which is
  `duckdata.transaction(con)` unless staging is on ([lake-patterns.md](lake-patterns.md#transactions)). A reader sees
  the table before it or after it, never half of it.
- **Writers of different tables may run at once.** `duckdata.open_lake` sets `ducklake_max_retry_count = 100`
  (DuckLake's default is 10) on every connection, so a commit that conflicts on the catalog is retried. Different
  datasets can be scraped and built in parallel shells.
- **Writers of one table conflict.** Even on different partitions, one fails with `Transaction conflict` and writes
  nothing: when two machines land different files of one table at once, run the one that failed again. So one process at
  a time scrapes or builds a dataset. DuckLake raises the conflict only for a transaction that deleted from or altered
  the table: two that only insert into it both commit, whatever each read first (DuckDB 2.0.1, scratch DuckLake on
  Postgres, 2026-12-21). A landing therefore begins with `duckdata.claim` for each table, before it reads or inserts:
  first `duckdata.exclusive`, a `delete ... where false` that deletes nothing and leaves no trace in the snapshot, then
  a look for rows of this very run. Without it two runs started in the same second, as a second host can or a `--resume`
  beside the run it continues, would be one landing to `duckdata.current`, read twice. A clean build's write deletes the
  rows it replaces, so it conflicts by itself.
- **A staged write is open for longer.** With `DD_FLOCK_STAGE_PROJECT` set (`just staged`) a transaction also spans its
  upload ([publishing](ARCHITECTURE.md#publishing)), so a writer of the same table is likelier to conflict. Never
  `create or replace` a table others insert into: both commit, and the inserted rows are gone (scratch DuckLake,
  2026-12-24).
- **An error inside a transaction ends it.** Never catch a DuckDB error in the block and carry on: the commit then
  reports success and keeps nothing.
- **`incubate` runs alone.** It holds `duckdata/incubator.duckdb` exclusively while it migrates.
