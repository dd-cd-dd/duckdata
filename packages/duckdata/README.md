# duckdata

The library of code every duckdata package wants that is not itself extraction, cleaning or
analysis. For now that is the lake and the names of its lineage columns:

- `LAKE`: the DuckDB `ATTACH` target, `ducklake:sqlite:duckdata/catalog.sqlite` (cwd-relative: run
  from the repo root). `incubator.lake_database()` must return the same string.
- `open_lake(mode="read" | "write", *, target=LAKE)`: a context manager yielding a fresh in-memory
  DuckDB connection, session `TimeZone` `UTC`, with the lake attached as `lake` (read-only unless
  `"write"`).
- `transaction(con)`: a context manager that `begin`s on `con`, commits when the block finishes and
  rolls back (re-raising) when it raises.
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
from duckdata import open_lake, transaction

with open_lake("write") as con, transaction(con):
    con.register("src", frame.collect_batches(engine="streaming", lazy=True))
    wrote = con.execute("insert into lake.bls.raw.t by name from src").fetchall()
    if wrote != [(rows,)]:
        raise ValueError(f"the lake wrote {wrote}, counted {rows}")  # rolls back
```

See `docs/dev/duckdata-lake-tooling.md`.
