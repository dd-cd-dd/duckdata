# duckdata

What every duckdata package shares that is not extraction, cleaning or analysis: the lake, the paths
of its tables, the names of its lineage columns and the rule for its current rows.

- `LAKE`: the DuckDB `ATTACH` target, `ducklake:postgres:` (the catalog Postgres, from the service
  file `PGSERVICEFILE` and `PGSERVICE` of `.env` name, which `infra` writes; its data path is cwd-relative: run from the repo root). `incubator.lake_database()` must return the same string.
- `open_lake(mode="read" | "write", *, target=LAKE)`: a context manager yielding a fresh in-memory
  DuckDB connection, session `TimeZone` `UTC`, with the lake attached as `lake` (read-only unless
  `"write"`). It sets `ducklake_max_retry_count = 100` on every connection, not DuckLake's 10:
  concurrent writers of different tables contend on the catalog, and a commit that runs out of
  retries is lost.
- `transaction(con)`: a context manager that `begin`s on `con`, commits when the block finishes and
  rolls back (re-raising) when it raises.
- `tables(con, layer, dataset)`: the sorted table names of one schema, `duckdb.CatalogException`
  if the schema does not exist (the lake is not migrated). `duckdb_schemas().parent_schema` names
  only the immediate parent and `duckdb_tables().schema_name` only the leaf, so `raw.bls.oews` and
  `data.bls.oews` look the same there: it walks the schemas from the root.
- `unit_key(name)`: the columns that tell the units of a raw table apart. A *unit* is what one
  landing holds whole, a *landing* a unit's rows of one `dd_sourced_at`. Raw tables only gain rows,
  so a unit has as many landings as runs that landed it.

  | Raw tables | `unit_key` | The unit |
  |---|---|---|
  | `bls.oews`, `bls.ces`, `bls.sae` | `()` | the table: one file each |
  | `bls.qcew`, `ffiec.hmda`, `fanniemae.sflp` | `("filename",)` | a file |
  | `fred.catalog`, `orcl.rcl`, `ukec.pef` | `()` | the table: one crawl |
  | `fred.series.series` | `("id",)` | a series |
  | `fred.series.release`, `fred.series.tags` | `("series_id",)` | a series |
  | `fred.series.observations` | `None` | every row counts: read the last `dd_sourced_at` per (`series_id`, `date`, `realtime_start`) |

  `None` for a data table too, and a `ValueError` for a raw table with no place in the list.
- `current(name, /, *, version="latest", **unit)`: the DuckDB predicate that keeps each unit's
  current landing, whole. For a file that is the landing with the latest `dd_as_at_date`, ties to
  the latest `dd_sourced_at`; for a crawl (`fred`, `orcl`, `ukec`), the latest `dd_sourced_at`. AND
  it into the `where` of a query of that table alone, at the same `version`. `unit`
  (`filename="hmda.snapshot_2024_lar"`) narrows it, and the scan, to one unit. Every clean build
  reads raw through it.
- `claim(con, name, sourced_at, /, **unit)`: called first in a landing's transaction, for each table
  it inserts into. It calls `exclusive`, then raises `ValueError` if the lake holds rows of this run
  for the unit. It opens no file of another landing, so none need be on this machine.
- `exclusive(con, name)`: fails the open transaction's commit (`duckdb.TransactionException`,
  nothing written) if another landing in `name` commits meanwhile; DuckLake would commit both. It is
  a `delete ... where false`, which leaves no delete file and no snapshot.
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

## `duckdata.registry`

The names of the lake, each listed once, and the paths they make: `lake.<layer>.<source>.<dataset>.<table>`, DuckLake
schemas nested three deep.

- `LayerName`, `SourceName` and `KnownDatasetName` are the literals, `LAYERS`, `SOURCES` and `DATASETS` their members in
  order. A dataset is `<source>.<dataset>` (`"bls.oews"`), so an invalid pair cannot be spelled.
- `table(layer, dataset, name)` spells a path: `table("raw", "bls.oews", "series")` -> `lake.raw.bls.oews.series`. Always
  fully qualify: `use lake.raw.bls.oews` is a parser error.
- `DuckdataLocator(path)` reads a path back, or that of a schema above a table. It is a `str`, the path as given, with
  `layer`, `source`, `dataset` and `table`. Each is `UNSET` where the path stops above it, and `None` where the registry
  does not know the name (test with `is`: `UNSET` is truthy). Only what is no path of the lake is a `ValueError`.

A table need not be registered to be read or written: what takes a path takes a `str`. What needs its
dataset registered is `unit_key`, and so `current` and `claim`, of a raw table.

## Example

```python
from duckdata import claim, open_lake, transaction
from duckdata.registry import table

name = table("raw", "bls.qcew", "area_titles")
with open_lake("write") as con, transaction(con):
    claim(con, name, sourced_at, filename="qcew.area_titles")
    con.register("src", frame.collect_batches(engine="streaming", lazy=True))
    wrote = con.execute(f"insert into {name} by name from src").fetchall()
    if wrote != [(rows,)]:
        raise ValueError(f"the lake wrote {wrote}, counted {rows}")  # rolls back
```

See `docs/dev/lake-patterns.md`.
