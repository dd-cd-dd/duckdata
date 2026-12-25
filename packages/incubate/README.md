# incubate

Lean, data-agnostic, up-only SQL migrations into a DuckLake, flyway-named, with state in a DuckDB file.

## The incubator module

`incubate` imports a python module (default `incubator`, `--module` to change it; the current working directory
is put on `sys.path` first) that exposes two entrypoints:

```python
def lake_database() -> str: ...            # the ATTACH target, e.g. "ducklake:sqlite:duckdata/catalog.sqlite"
def migration_storage() -> tuple[str, str]: ...  # (duckdb file, schema) where state is kept
```

If the module cannot be imported or does not provide both entrypoints, `incubate` raises `IncubationDiscoveryError`
with the cause chained. `lake_database()` is only called when the lake is attached, so `init` works before it exists.

The directory holding that module is the migrations directory. Three globs are looked at; any other file is ignored:

| file | meaning |
|---|---|
| `egg.sql` | run by `incubate init` only; creates the lake (`ATTACH ... AS lake (DATA_PATH ...)`); never recorded |
| `V*.sql` | versioned, `V<int>[_<int>...]__<description>.sql`: run once, in version order (`V1`, `V2`, `V2_1`, `V10`; ints joined by `_`, no dots, compared as a tuple) |
| `R*.sql` | repeatable, `R__<description>.sql`: re-run on every `migrate` / `repeatable`, in filename order (zero-pad an ordering hint: `R__010_views.sql`) |

A single version path: a `V*.sql` whose version is not ints, a duplicate version, a pending version below the highest
applied one, or an applied file that is no longer in the directory is an error. So is a lake that is not empty beside a
storage file that records no versioned migration: its state is in the file of another machine, and running `V1` on it
again would change it.

Migration SQL is executed as-is on an in-memory connection with the storage file attached as `storage` and the lake
attached as `lake`: write
`CREATE TABLE lake.main.t ...`, `CREATE OR REPLACE VIEW lake.v ...`. No transaction wraps a file (DuckDB cannot write
two attached databases in one transaction): a failing statement raises, the file is not recorded, and its earlier
statements stay applied.

State, in the storage file under `<schema>`: `migrations(migration_filename, applied_at, applied_at_git_commit)` and
`repeatables(repeatable_filename, applied_at, applied_at_git_commit)` (one row per application; repeatables append).
`applied_at` is naive UTC; the commit is `git rev-parse HEAD` in the migrations directory.

As a library: `discover(load_incubator())` returns a `MigrationState` (every file in run order with its `pending` /
`applied` status, the git commit, the open storage); `state.apply_next("versioned" | "repeatable")` executes the first
pending file of that kind and accumulates an `Applied` result in `state.results`; `record(state.storage, result)`
writes it to the state table. `run` and `init` compose these, which is all the CLI does.

## CLI (run from the repo root: paths are cwd-relative)

```sh
uv run incubate init          # run egg.sql; ensure the state tables; never calls lake_database(); re-runnable
uv run incubate migrate       # every pending versioned migration in order, then every repeatable
uv run incubate repeatable    # only the repeatables
uv run incubate step 2        # the next two pending versioned migrations, then print the current one
uv run incubate migrate --module other_incubator
```

Progress (`applying <file>` / `applied <file>`, `applied N migration(s)`, `no pending versioned migration`) is
logged with [loguru](https://loguru.readthedocs.io/) to stderr. What a command returns is printed to stdout, one
bare filename per line: `migrate` and `repeatable` print the files they applied, in run order, once all have run
(nothing if one fails); `step` prints the current migration (nothing, and a log line, when none is applied yet);
`init` prints nothing. So `incubate migrate 2>/dev/null | wc -l` counts what ran. Usage errors exit 2 and `step` with
N below 1 exits 1, each with a one-line message; any other error propagates as a traceback.
