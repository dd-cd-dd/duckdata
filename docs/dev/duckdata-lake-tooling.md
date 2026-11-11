# `duckdata`: the shared lake tooling

`packages/duckdata` is the library of code every duckdata package wants that is not itself
extraction (`dd_scrape`), cleaning (`dd_clean`) or analysis. Today it holds the lake: where it
is, a connection to it, a transaction on that connection, the paths of its tables and the names of
its lineage columns. It depends on `duckdb` alone.

## API

| name | signature | meaning |
|---|---|---|
| `LAKE` | `Final[str]` = `"ducklake:sqlite:duckdata/catalog.sqlite"` | The DuckDB `ATTACH` target of the lake. |
| `open_lake` | `(mode: Literal["read", "write"] = "read", *, target: str = LAKE) -> ContextManager[duckdb.DuckDBPyConnection]` | A fresh in-memory connection, session `TimeZone` `UTC`, with `target` attached as `lake`, `read_only` unless `"write"`; closed on exit. |
| `transaction` | `(con: duckdb.DuckDBPyConnection) -> ContextManager[duckdb.DuckDBPyConnection]` | `begin` on `con`; `commit` when the block finishes, `rollback` and re-raise when it raises. Yields `con`. |
| `Layer` | `Literal["raw", "data"]` | The first level of a table path: source files as published, or the tables built from them. |
| `DataSet` | `Literal["bls.oews", "bls.ces", "bls.sae", "bls.qcew", "ffiec.hmda"]` | `<source>.<dataset>` as one literal, so an invalid pair cannot be spelled. |
| `table` | `(layer: Layer, dataset: DataSet, name: str) -> str` | `lake.<layer>.<source>.<dataset>.<name>`: `table("raw", "bls.oews", "series")` is `lake.raw.bls.oews.series`. |
| `tables` | `(con: duckdb.DuckDBPyConnection, layer: Layer, dataset: DataSet) -> list[str]` | The table names in `lake.<layer>.<dataset>`, sorted; `duckdb.CatalogException` if the schema does not exist (the lake is not migrated). |
| `EFFECTIVE_DATE`, `AS_AT_DATE`, `SOURCED_AT`, `LINEAGE` | `Final[str]` x 3, and the tuple of them in order | The names of the last three columns of every raw and data table ([ARCHITECTURE.md](ARCHITECTURE.md#lineage)). |

The alias `lake` is not exported or configurable: `incubator/egg.sql`, every migration and every
pipeline query spell `lake.` literally (the migrations in full, `lake.raw.bls.qcew.area_titles`; the
pipelines through `table`), so a constant for it would only be one more place to keep in step.

```python
from duckdata import open_lake, table, transaction

with open_lake("write") as con, transaction(con):
    con.register("src", frame.collect_batches(engine="streaming", lazy=True))
    wrote = con.execute(
        f"insert into {table('raw', 'bls.qcew', 'area_titles')} by name from src"
    ).fetchall()
    if wrote != [(rows,)]:  # rows: an independent count, see below
        raise ValueError(f"the lake wrote {wrote}, counted {rows}")  # rolls back
```

- **Nested schemas, one catalog query.** Every table lives at
  `lake.<layer>.<source>.<dataset>.<table>`, DuckLake schemas nested three deep, and leaf names
  repeat (`series` three times, `annual` twice). `duckdb_schemas().parent_schema` names only the
  immediate parent and `duckdb_tables().schema_name` only the leaf, so `raw.bls.oews` and
  `data.bls.oews` look the same there: `tables` walks `duckdb_schemas()` by `parent_schema_oid` with
  a recursive CTE and is the only catalog query in the workspace's source. No row means no such
  schema (the `CatalogException`), one null row an empty schema (`[]`). Always fully qualify: `use
  lake.raw.bls.oews` and `comment on table` at this depth are parser errors.
- **More commit retries.** `open_lake` runs `set ducklake_max_retry_count = 100` on every
  connection. Concurrent writers of different tables contend for the SQLite catalog's write lock,
  and at DuckLake's default of 10 retries five such processes lost 1 to 4 of 140 commits to
  `Failed to commit DuckLake transaction ... database is locked`; at 100 they lost none. Writers of
  the same table still conflict, whatever the setting: one writer process per table.
- **`"read"` really refuses writes.** Any `insert`, `delete` or `create` on a read-only attach raises
  `duckdb.Error` (`... attached in read-only mode`).
- **UTC session.** `timestamp with time zone` columns read back as `Datetime("us", "UTC")` on every
  machine (`Etc/UTC` or `Europe/London` otherwise, which narwhals does not consider equal to `UTC`).
- **An unhatched lake fails at `open_lake`** with a `duckdb.Error`: run `uv run incubate init` (and
  `migrate`) first.

## Transactions and Arrow streams

`transaction` is the explicit form of what `docs/dev/ducklake-streaming-sink.md` describes: one
DuckLake snapshot per sink, all or nothing.

- **The body's exception propagates unchanged.** A cast failing deep in a registered Arrow stream
  arrives as `duckdb.InvalidInputException`; a count check raises whatever the caller raises. Either
  way `rollback` runs first, and the delete or replace before it is undone. The connection stays
  usable, so a caller can go on reading on it.
- **The commit is outside the rollback.** A DuckLake commit that fails (another writer won,
  `TransactionException: Failed to commit DuckLake transaction`) has already ended the
  transaction, and `rollback()` would then raise `no transaction is active` and hide it (trap 6 of
  the streaming-sink doc). So `transaction` only rolls back an exception from the body.
- **A registered stream can be read once.** A second read returns 0 rows with no error, so count
  the rows independently (`lf.select(pl.len())` in the bls sinks; a pass over the physical lines in
  `ffiec.hmda.replace_file_partition`, which also catches the short rows polars would pad) and compare that
  with what the write returned, inside the block, before it commits.
- **Session settings go before the transaction.** `ffiec.hmda.replace_file_partition` runs `set threads = 2`
  and `set partitioned_write_flush_threshold = 65536` on the `open_lake("write")` connection before
  `transaction(con)`: they are per connection, and each sink opens its own.
- **No nesting.** `con` must have no transaction open; DuckDB has no savepoints.

## Where the lake is: two places that must agree

`incubate` is data-agnostic and does not depend on `duckdata`: it reads the target from the repo's
`incubator` module (`incubator/__init__.py`, `lake_database()`), and `incubator/egg.sql` hatches
the lake at that same string with `data_path 'duckdata/'`. So in code the target is spelled in
exactly three places, which must agree (CLI help text, READMEs and docs repeat it as prose):

1. `duckdata.LAKE`, which every pipeline package uses;
2. `incubator.lake_database()`, which `incubate` uses;
3. the `attach` in `incubator/egg.sql` (and `just ducklake-harlequin`).

No other package spells it in code; `dd_scrape`'s `test_common.py` asserts 1 and 2 agree. The target and its `data_path` are relative to the working directory,
so every tool runs from the repo root; tests `chdir` into a temporary directory holding a hatched
`duckdata/`, or pass their own `target`.

The repo root's `./duckdata/` (the lake's data, git-ignored as `/duckdata/`) shares the import name
of this package. That is harmless: it has no `__init__.py`, and an installed regular package always
beats a namespace directory, so `import duckdata` from the repo root resolves to
`packages/duckdata/src/duckdata`.
