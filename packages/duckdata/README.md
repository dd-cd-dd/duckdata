# duckdata

What every duckdata package shares that is not extraction, cleaning or analysis: the lake, the paths
of its tables, the names of its lineage columns and the rule for its current rows.

- `LAKE`: the DuckDB `ATTACH` target, `ducklake:postgres:`. libpq reads the catalog's address from the service file that
  `PGSERVICEFILE` and `PGSERVICE` of `.env` name, which `infra` writes; the data path is relative to the working
  directory, so run from the repo root. `incubator.lake_database()` must return the same string.
- `open_lake(mode="read" | "write", *, target=LAKE)`: a context manager yielding a fresh in-memory DuckDB connection in
  UTC with the lake attached as `lake`, read-only unless `"write"`.
- `transaction(con)`: a context manager that commits when its block finishes and rolls back when it raises.
- `tables(con, layer, dataset)`: the sorted table names of one schema; `duckdb.CatalogException` if it does not exist
  (the lake is not migrated).
- `unit_key(name)`: the columns that tell a raw table's [units](../../docs/dev/ARCHITECTURE.md#landings) apart; `None`
  where every row counts, as in a data table, and a `ValueError` for a raw table with no place in the rules.
- `current(name, /, *, version="latest", **unit)`: what a query reads `from`, the table and the predicate that keeps each
  unit's current landing. `unit` (`filename="hmda.snapshot_2024_lar"`) narrows it, and the scan, to one unit.
- `claim(con, name, sourced_at, /, **unit)`: called first in a landing's transaction, for each table it inserts into.
  Another landing in the same table meanwhile fails this one's commit, and a run that has landed the unit already is a
  `ValueError`. It opens no file of another landing.
- `EFFECTIVE_DATE`, `AS_AT_DATE`, `SOURCED_AT` and `LINEAGE` (the three, in order): the names of the
  [lineage columns](../../docs/dev/ARCHITECTURE.md#lineage) every raw and data table ends with. Their polars dtypes and
  the function that stamps a frame are in `dd_scrape._lineage`: this package has no polars dependency.

## `duckdata.registry`

The names of the lake, each listed once, and the paths they make: `lake.<layer>.<source>.<dataset>.<table>`, DuckLake
schemas nested three deep.

- `LayerName`, `SourceName` and `KnownDatasetName` are the literals, `LAYERS`, `SOURCES` and `DATASETS` their members in
  order. A dataset is `<source>.<dataset>` (`"bls.oews"`), so an invalid pair cannot be spelled.
- `table(layer, dataset, name)` spells a path: `table("raw", "bls.oews", "series")` -> `lake.raw.bls.oews.series`. Always
  fully qualify. Only the `rdf` extension needs `use`, as its mapping names a table by one bare word
  ([GLEIF](../../docs/knowledge-base/gleif/golden_copy/rdf.md)).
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
