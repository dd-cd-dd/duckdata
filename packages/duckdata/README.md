# duckdata

The library of code every duckdata package wants that is not itself extraction, cleaning or
analysis. For now that is the lake, the paths of its tables and the names of its lineage columns:

- `LAKE`: the DuckDB `ATTACH` target, `ducklake:postgres:` (the catalog Postgres, from the service
  file `PGSERVICEFILE` and `PGSERVICE` of `.env` name, which `infra` writes; its data path is cwd-relative: run from the repo root). `incubator.lake_database()` must return the same string.
- `open_lake(mode="read" | "write", *, target=LAKE)`: a context manager yielding a fresh in-memory
  DuckDB connection, session `TimeZone` `UTC`, with the lake attached as `lake` (read-only unless
  `"write"`). It sets `ducklake_max_retry_count = 100` on every connection: concurrent writers of
  different tables contend on the catalog, and on the SQLite catalog the lake first had,
  DuckLake's default of 10 retries now and then lost a commit.
- `transaction(con)`: a context manager that `begin`s on `con`, commits when the block finishes and
  rolls back (re-raising) when it raises.
- `Layer` (`"raw" | "data"`) and `DataSet` (`"bls.oews" | "bls.ces" | "bls.sae" | "bls.qcew" |
  "fanniemae.sflp" | "ffiec.hmda" | "fred.catalog" | "fred.series" | "ukec.pef" | "orcl.rcl"`): every table lives at
  `lake.<layer>.<source>.<dataset>.<table>`, DuckLake schemas nested three deep, and
  `<source>.<dataset>` is one literal so an invalid pair cannot be spelled.
- `table(layer, dataset, name)`: that path, `table("raw", "bls.oews", "series")` ->
  `lake.raw.bls.oews.series`. Always fully qualify: `use lake.raw.bls.oews` is a parser error.
- `tables(con, layer, dataset)`: the sorted table names of one schema, `duckdb.CatalogException`
  if the schema does not exist (the lake is not migrated). It is the only catalog query in the
  workspace's source: `duckdb_schemas().parent_schema` names only the immediate parent and
  `duckdb_tables().schema_name` only the leaf, so `raw.bls.oews` and `data.bls.oews` look the same
  there, and leaf table names repeat (`series` six times, `industry` three times).
- `file_key(name)` and `current(name, /, *, version="latest", **files)`: which rows of a raw table
  are one source file's (`file_key`: `()` for a BLS `time.series` table, the whole table one file;
  `("filename", "year", "qtr")` for a QCEW singlefile; `("filename",)` for a QCEW title, HMDA and
  Fannie Mae; `("id",)` and `("series_id",)` for FRED's series metadata; `None` for a table without
  vintages: a data table, FRED observations, the FRED catalog, PEF and RCL), and the DuckDB
  predicate that keeps each file's current upload (`current`). Those sinks insert: a table keeps
  every upload it landed, one per `dd_sourced_at`, and the current one is the latest
  `dd_as_at_date`, ties to the latest `dd_sourced_at`. `current` is `(<key>, dd_sourced_at) in
  (<that upload per file>)`, to `and` into a `where` on the table at the same `version`; `files`
  (equalities on key columns, such as `filename="hmda.snapshot_2024_lar"`) narrows it to some
  files, which keeps the choice to their partitions' scan. A table without vintages is `"true"`.
  Every clean build reads raw through it (`dd_clean._polars.read`, `verified`, `_lake.scan`).
- `exclusive(con, name)`: called first in a landing's transaction, it fails that transaction's
  commit (`duckdb.TransactionException`, nothing written) if another landing in `name` commits
  while it is open. DuckLake commits two transactions that only insert into one table both, so
  without it two sinks that each found an upload missing would both land it. It is a `delete ...
  where false`: DuckLake checks a deleting transaction against the inserts since it began, and a
  delete of no rows leaves no delete file and no snapshot change.
- `EFFECTIVE_DATE`, `AS_AT_DATE`, `SOURCED_AT` and `LINEAGE` (the three, in order): the names of
  the last three columns of every raw and data table, all never null. Nothing else in the workspace
  spells the strings.

  | Constant | Column | Type | Meaning |
  |---|---|---|---|
  | `EFFECTIVE_DATE` | `dd_effective_date` | `date` | The first day of the month the source schedules the row's first release in (reference period + the dataset's documented lag); the UTC date of `dd_as_at_date` for a row with no period. Nominal: a late release or a revision never moves it. |
  | `AS_AT_DATE` | `dd_as_at_date` | `timestamptz` | The server's `Last-Modified` of the file that delivered the row: an upper bound on when the row last changed, since sources restamp unchanged files. |
  | `SOURCED_AT` | `dd_sourced_at` | `timestamptz` | The start of the run that downloaded the row, whole UTC seconds. |

  The polars dtypes (`LINEAGE_SCHEMA`) and the function that stamps a frame (`stamp`) live in
  `dd_scrape._lineage`: this package has no polars dependency.

```python
from duckdata import open_lake, table, transaction

with open_lake("write") as con, transaction(con):
    con.register("src", frame.collect_batches(engine="streaming", lazy=True))
    wrote = con.execute(
        f"insert into {table('raw', 'bls.qcew', 'area_titles')} by name from src"
    ).fetchall()
    if wrote != [(rows,)]:
        raise ValueError(f"the lake wrote {wrote}, counted {rows}")  # rolls back
```

See `docs/dev/lake-patterns.md`.
