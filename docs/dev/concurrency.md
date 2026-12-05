# Concurrency

DuckLake and its Postgres catalog provide the atomicity of every write; the project adds no coordination of its own.

- **A load is one transaction.** A table replace, or a partition's delete and insert (a raw file's `filename`, a
  clean table's year or period), commits as one DuckLake snapshot inside `duckdata.transaction(con)` (see [lake-patterns.md](lake-patterns.md#transactions)).
  A reader sees the previous load or the new one, never half of one. The lineage columns (`dd_as_at_date`,
  `dd_sourced_at`) keep the loads apart inside a table.
- **Writers of different tables may run at once.** `duckdata.open_lake` sets `ducklake_max_retry_count = 100`
  (DuckLake's default is 10) on every connection, so a commit that conflicts on the catalog is retried. The datasets
  of a full rebuild can run in parallel shells (`just refresh oews` beside `just refresh hmda`).
- **Writers of one table conflict.** Even on different partitions, one fails with `Transaction conflict` and writes
  nothing. Rerun it; do not run the same dataset twice at once or split one dataset across processes.
- **`incubate` runs alone.** It holds `duckdata/incubator.duckdb` exclusively while it migrates.
