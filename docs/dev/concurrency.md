# Concurrency

DuckLake and its Postgres catalog provide the atomicity of every write; the project adds no coordination of its own
to the lake's. Two publishes at once are settled after the deploy ([publishing](ARCHITECTURE.md#publishing)).

- **A load is one transaction.** A raw file's insert, a table replace, or a partition's delete and insert (a clean
  table's year or period), commits as one DuckLake snapshot inside `dd_flock.staging.transaction(con)`, which is
  `duckdata.transaction(con)` unless staging is on (see [lake-patterns.md](lake-patterns.md#transactions)).
  A reader sees the previous load or the new one, never half of one. The lineage columns (`dd_as_at_date`,
  `dd_sourced_at`) keep the loads apart inside a table.
- **Writers of different tables may run at once.** `duckdata.open_lake` sets `ducklake_max_retry_count = 100`
  (DuckLake's default is 10) on every connection, so a commit that conflicts on the catalog is retried. The datasets
  of a full rebuild can run in parallel shells (`just refresh oews` beside `just refresh hmda`).
- **Writers of one table conflict.** Even on different partitions, one fails with `Transaction conflict` and writes
  nothing. Rerun it; do not run the same dataset twice at once or split one dataset across processes. DuckLake
  raises the conflict only for a transaction that deleted from or altered the table: two that only insert into it
  both commit, whatever each read first (DuckDB 2.0.1, scratch DuckLake on Postgres, 2026-12-21). So an append-only
  raw sink first calls `duckdata.exclusive` in its transaction, a `delete ... where false` that deletes nothing and
  leaves no trace in the snapshot, then looks up the uploads the table holds: a landing that committed before the
  transaction began is in what it reads, and one that commits while it is open fails one of the two commits. Without
  it, two runs landing one upload at once would both commit, and two started in the same second (the same
  `dd_sourced_at`, as a second host or a `--resume` beside the run it continues can be) would be one landing to
  `duckdata.current`, read twice. A clean build's write deletes the rows it replaces, so it conflicts by itself.
- **A staged write is open for longer.** With `DD_FLOCK_STAGE_PROJECT` set a transaction also spans its upload
  ([publishing](ARCHITECTURE.md#publishing)), so a writer of the same table is likelier to conflict. Never
  `create or replace` a table others insert into: both commit, and the inserted rows are gone (scratch DuckLake,
  2026-12-24). No writer here does.
- **`incubate` runs alone.** It holds `duckdata/incubator.duckdb` exclusively while it migrates.
