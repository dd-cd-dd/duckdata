# duckdata

The library of code every duckdata package wants that is not itself extraction, cleaning or
analysis. For now that is only the lake:

- `LAKE`: the DuckDB `ATTACH` target, `ducklake:sqlite:duckdata/catalog.sqlite` (cwd-relative: run
  from the repo root). `incubator.lake_database()` must return the same string.
- `ALIAS`: `"lake"`, the name it is attached under (`lake.<schema>.<table>`).
- `open_lake(mode="read" | "write", *, target=LAKE)`: a context manager yielding a fresh in-memory
  DuckDB connection, session `TimeZone` `UTC`, with the lake attached as `lake` (read-only unless
  `"write"`).
- `transaction(con)`: a context manager that `begin`s on `con`, commits when the block finishes and
  rolls back (re-raising) when it raises.

```python
from duckdata import open_lake, transaction

with open_lake("write") as con, transaction(con):
    con.register("src", frame.collect_batches(engine="streaming", lazy=True))
    wrote = con.execute("insert into lake.bls.raw.t by name from src").fetchall()
    if wrote != [(rows,)]:
        raise ValueError(f"the lake wrote {wrote}, counted {rows}")  # rolls back
```

See `docs/duckdata-lake-tooling.md`.
