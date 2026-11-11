# `incubate`: plan

Lean, data-agnostic, up-only, flyway-named SQL migrations into the DuckLake attached as `lake`,
with state in a DuckDB file. One engine module, one cyclopts CLI, one repo-root `incubator/`
module that describes the lake. Everything below marked (v) was verified empirically by the
design round (section 9).

## 1. Layout

```
packages/incubate/
  pyproject.toml                 name "incubate"; deps cyclopts>=5.3.3, duckdb>=2.0.0, loguru>=0.7.3;
                                 [project.scripts] incubate = "incubate.cli:main"; uv_build (copy dd_scrape)
  README.md
  src/incubate/__init__.py       docstring + re-exports (the library surface)
  src/incubate/_engine.py        discovery, incubator loading, storage, state, apply, run, init
  src/incubate/cli.py            cyclopts app: init | migrate | repeatable | step
  tests/conftest.py              sandbox + logs fixtures
  tests/test_incubate_discover.py
  tests/test_incubate_engine.py
  tests/test_incubate_cli.py
  tests/test_incubate_end_to_end.py
incubator/__init__.py            lake_database(), migration_storage()
incubator/egg.sql                creates the ducklake (sqlite catalog, duckdata/ data path)
```

Root `pyproject.toml`: `[tool.uv.workspace].members += "packages/incubate"`;
`[tool.uv.sources] incubate = { workspace = true }`; `[project].dependencies += "incubate"`;
`testpaths += "packages/incubate/tests"`; `known-first-party = ["dd_scrape", "incubate"]`;
tests `per-file-ignores += "S603", "S607"` (conftest shells out to git). `.gitignore += duckdata/`.
Test basenames are `test_incubate_*.py` because a second `tests/test_cli.py` aborts pytest
collection at the repo root (v); no import-mode change needed.

## 2. Engine types (`_engine.py`)

NamedTuples, `Literal`, PEP 695 aliases; no dataclasses, no Optional fields.

```python
type Version = tuple[int, ...]
"""V2_1 -> (2, 1); V2024.01.01 -> (2024, 1, 1). Compared as tuples: V2 < V2_1 < V3 < V10.
V1 and V01 are the same version (duplicate); V2 and V2.0 are different versions ((2,) < (2, 0))."""
type Kind = Literal["migrations", "repeatables"]
"""Which state table an application is recorded in."""

MODULE: Final = "incubator"
EGG: Final = "egg.sql"
LAKE: Final = "lake"                       # the ATTACH alias; migration SQL writes lake.<schema path>.<table>
VERSIONED_RE: Final = re.compile(r"V(?P<version>\d+(?:[._]\d+)*)__(?P<description>.+)\.sql")
REPEATABLE_RE: Final = re.compile(r"R__(?P<description>.+)\.sql")

class Versioned(NamedTuple):  filename: str; version: Version; description: str
class Repeatable(NamedTuple): filename: str; description: str      # keeps the "010_" ordering hint
class Migrations(NamedTuple):
    """One directory, validated: versioned in version order, repeatables in filename order."""
    directory: Path; versioned: tuple[Versioned, ...]; repeatables: tuple[Repeatable, ...]
class Incubator(NamedTuple):
    """What the incubator module provides. ``lake`` is the still-uncalled entrypoint so ``init``
    never evaluates it; the other commands call ``incubator.lake()``."""
    module: str; directory: Path; storage_file: Path; schema: str; lake: Callable[[], str]
class Storage(NamedTuple):
    """An open connection plus the fully qualified, quoted state table names."""
    connection: duckdb.DuckDBPyConnection; migrations: str; repeatables: str
class Applied(NamedTuple):    filename: str; applied_at: datetime; git_commit: str   # naive UTC
class State(NamedTuple):      migrations: tuple[Applied, ...]; repeatables: tuple[Applied, ...]
class Outcome(NamedTuple):
    """What a run applied, and the whole applied version path afterwards (``versioned[-1]`` is
    the current migration; empty means none applied yet)."""
    applied: tuple[str, ...]; versioned: tuple[Versioned, ...]
```

Errors are builtins (no exception class to maintain): `TypeError` for entrypoint shape (ruff
TRY004 demands it), `ValueError` for names/versions/state, `FileNotFoundError` for a missing
directory or egg, `RuntimeError` for git and for a lake that is not initialised, `duckdb.Error`
and `ImportError` propagate as they are.

## 3. Engine functions

```python
def discover(directory: Path) -> Migrations
```
`directory.is_dir()` else `FileNotFoundError`. For `sorted(directory.glob("*.sql"))` (only `.sql`
files are considered; `__init__.py`, `__pycache__`, `.txt` are ignored): skip `EGG`;
`VERSIONED_RE.fullmatch` -> `Versioned` with `version = tuple(int(p) for p in re.split(r"[._]", v))`;
`REPEATABLE_RE.fullmatch` -> `Repeatable`; anything else -> `ValueError("<path>: not
V<version>__<description>.sql, R__<description>.sql or egg.sql")` (covers `v1__a.sql`, `V1__.sql`,
`R__.sql`, `V1_a.sql`, `stray.sql`). Sort versioned by version (stable); `itertools.pairwise`
(RUF007) finds equal versions -> `ValueError` naming both files. Repeatables stay in byte-wise
filename order, so ordering hints must be zero-padded (`R__010` < `R__020`; `R__10` < `R__9`).

```python
def load_incubator(module: str = MODULE) -> Incubator
```
`cwd = str(Path.cwd())`; `if cwd not in sys.path: sys.path.insert(0, cwd)`;
`importlib.invalidate_caches()`; `mod = importlib.import_module(module)` (`ImportError`
propagates). `file: str | None = mod.__file__`; `None` -> `ImportError("<module> has no
__file__")`. `lake: object = getattr(mod, "lake_database", None)`; `storage: object =
getattr(mod, "migration_storage", None)`; `not callable(...)` -> `TypeError`. `match storage():
case (str(path), str(schema)) if schema:` ... `case other: raise TypeError("migration_storage()
returned ..., not (str, str)")`. Closure `def lake_target() -> str: match lake(): case str(t):
return t; case other: raise TypeError(...)`. Return
`Incubator(module, Path(file).parent, Path(path), schema, lake_target)`. No `Any`/`cast`: getattr
results are bound to `object` and narrowed with `callable()`/`match` (v: 0 pyrefly errors).

```python
def git_commit(directory: Path) -> str
```
`git = shutil.which("git")`; `None` -> `RuntimeError("git is not on PATH")`.
`subprocess.run([git, "rev-parse", "HEAD"], cwd=directory, capture_output=True, text=True,
check=False)  # noqa: S603` -> `CompletedProcess[str]`; non-zero -> `RuntimeError(f"git rev-parse
HEAD failed in {directory}: {stderr.strip()}")` (not a repo, unborn HEAD). Returns the 40-hex sha;
a subdirectory of a repo works (v).

```python
def open_storage(incubator: Incubator, *, attach_lake: bool) -> Storage
```
`incubator.storage_file.parent.mkdir(parents=True, exist_ok=True)` (duckdb does not create
parents (v); with the seed layout this is what makes `duckdata/` exist for the egg's sqlite
catalog). `con = duckdb.connect(str(incubator.storage_file))`. Catalog name: `match
con.execute("SELECT current_database()").fetchall(): case [(str(catalog),)]` else `ValueError`.
`q = f'"{catalog}"."{schema}"'` with `"` doubled in both. Run the three IF NOT EXISTS statements
(section 4). If `attach_lake`: `try: con.execute(f"ATTACH IF NOT EXISTS ? AS {LAKE}",
[incubator.lake()]) except duckdb.Error as e: raise RuntimeError(f"cannot attach the lake
{target}: run `incubate init` first ({e})") from e`. `incubator.lake()` is called here and nowhere
else. Return `Storage(con, f"{q}.migrations", f"{q}.repeatables")`.

Three-part names are mandatory: `duckdata/incubator.duckdb` makes the catalog `incubator` (the
file name up to the first dot) and the seed schema is also `incubator`, so `incubator.migrations`
is `Binder Error: Ambiguous reference to catalog or schema "incubator"` (v). The catalog is read
from DuckDB, never derived from the stem.

```python
def read_state(storage: Storage) -> State
```
`SELECT` the three columns of each table (section 4); narrow every row with `match row: case
(str(f), datetime() as at, str(c)): Applied(f, at, c)` else `ValueError("corrupt state row")`.

```python
def pending(migrations: Migrations, state: State) -> tuple[Versioned, ...]
```
Pure. `done = {a.filename for a in state.migrations}`; names in `done` with no file ->
`ValueError("applied but no longer in <dir>: V1__a.sql, ...")`; `highest = max((version of each
done file), default=())`; `todo = tuple(m for m in migrations.versioned if m.filename not in
done)`; `todo and todo[0].version < highest` -> `ValueError("<file> is out of order: version (1,)
is below the highest applied (2, 1)")`. Returns `todo`.

```python
def apply_file(storage: Storage, directory: Path, entry: Versioned | Repeatable, *, commit: str) -> None
```
`logger.info(f"applying {entry.filename}")`; `storage.connection.execute((directory /
entry.filename).read_text(encoding="utf-8"))` as-is, no parameters, result ignored (it is `None`
for an empty or comment-only file (v)); then, as its own statement, `INSERT INTO <table> VALUES
(?, ?, ?)` with `[entry.filename, datetime.now(UTC).replace(tzinfo=None), commit]` where the
table is `storage.migrations` for `Versioned` and `storage.repeatables` for `Repeatable`;
`logger.info(f"applied {entry.filename}")`. No transaction: DuckDB refuses one transaction that
writes both `lake` and the storage (v), and a multi-statement string autocommits per statement,
so a failing file raises `duckdb.Error` before the INSERT (never recorded) while its earlier
statements stay applied (v, documented in the README).

```python
def run(incubator: Incubator, *, limit: int | None, repeatables: bool) -> Outcome
```
The one composition the CLI commands share (`limit=None` = every pending versioned, `n` = at most
n, `0` = none). Order: `migrations = discover(incubator.directory)` -> `commit =
git_commit(incubator.directory)` -> `storage = open_storage(incubator, attach_lake=True)` ->
`with storage.connection:` -> `todo = pending(migrations, read_state(storage))` (the missing /
out-of-order checks run on every command) -> `chosen = todo if limit is None else todo[:limit]`
-> apply each -> if `repeatables`, apply every `migrations.repeatables` in order (append-only
log, re-run every time) -> `done = {a.filename for a in read_state(storage).migrations}` ->
`Outcome(applied=(names of chosen + repeatables applied), versioned=tuple(m for m in
migrations.versioned if m.filename in done))`. Logs "no pending versioned migration" / "no
repeatable migration" when a loop is empty.

```python
def init(incubator: Incubator) -> None
```
`egg = incubator.directory / EGG`; not a file -> `FileNotFoundError(f"{egg}: incubate init needs
egg.sql")`. `storage = open_storage(incubator, attach_lake=False)` (mkdir, schema, tables; the
lake entrypoint is never called); `with storage.connection: logger.info("applying egg.sql");
execute(egg.read_text(encoding="utf-8")); logger.info("applied egg.sql")`. The egg is never
recorded. Re-runnable because the egg and the state DDL are all IF NOT EXISTS (v).

`__init__.py` re-exports: `EGG, LAKE, MODULE, Applied, Incubator, Kind, Migrations, Outcome,
Repeatable, State, Storage, Version, Versioned, apply_file, discover, git_commit, init,
load_incubator, open_storage, pending, read_state, run`, plus `app, main` from `cli`.

## 4. SQL

Storage, every `open_storage` (`"<c>"."<s>"` = quoted catalog and schema):

```sql
CREATE SCHEMA IF NOT EXISTS "<c>"."<s>";
CREATE TABLE IF NOT EXISTS "<c>"."<s>".migrations(
    migration_filename VARCHAR, applied_at TIMESTAMP, applied_at_git_commit VARCHAR);
CREATE TABLE IF NOT EXISTS "<c>"."<s>".repeatables(
    repeatable_filename VARCHAR, applied_at TIMESTAMP, applied_at_git_commit VARCHAR);
ATTACH IF NOT EXISTS ? AS lake;        -- migrate / repeatable / step only; parameter = lake_database()
```

State:

```sql
SELECT migration_filename, applied_at, applied_at_git_commit
  FROM "<c>"."<s>".migrations ORDER BY applied_at, migration_filename;
SELECT repeatable_filename, applied_at, applied_at_git_commit
  FROM "<c>"."<s>".repeatables ORDER BY applied_at, repeatable_filename;
INSERT INTO "<c>"."<s>".migrations  VALUES (?, ?, ?);   -- [filename, naive UTC datetime, sha]
INSERT INTO "<c>"."<s>".repeatables VALUES (?, ?, ?);
```

The f-strings that carry the table name get `# noqa: S608` (identifiers are quoted and come
from the incubator module, not user input). `applied_at` is written as naive UTC because an aware
datetime bound to TIMESTAMP is converted to the session TimeZone and `now()` is local (v).

Seed `incubator/__init__.py` (numpy docstrings, it is type-checked):

```python
def lake_database() -> str: return "ducklake:sqlite:duckdata/catalog.sqlite"
def migration_storage() -> tuple[str, str]: return ("duckdata/incubator.duckdb", "incubator")
```

Seed `incubator/egg.sql`:

```sql
-- Hatches the duckdata lake. `incubate init` runs this on the storage connection before the lake
-- exists and never records it; everything is IF NOT EXISTS so it is safe to re-run. duckdata/
-- exists by now because incubate creates it for duckdata/incubator.duckdb. Never change the
-- DATA_PATH string: DuckLake refuses to re-attach with a different one.
INSTALL ducklake;
INSTALL sqlite;
LOAD ducklake;
LOAD sqlite;
ATTACH IF NOT EXISTS 'ducklake:sqlite:duckdata/catalog.sqlite' AS lake (DATA_PATH 'duckdata/');
```

The library issues no INSTALL/LOAD: `ATTACH 'ducklake:sqlite:...'` autoinstalls and autoloads
`ducklake` and `sqlite_scanner` (v). The egg keeps them explicit; first use needs the network.

## 5. CLI (`cli.py`, mirrors `dd_scrape.cli`)

```python
app: Final = App(name="incubate", help="Apply flyway-style SQL migrations (V<version>__<desc>.sql, "
    "R__<desc>.sql) to the lake an incubator module describes; state lives in a DuckDB file.")
type Module = Annotated[str, Parameter(help="Python module (importable from the cwd) exposing "
    "lake_database() and migration_storage(); its directory holds the SQL files.")]
_FAILURES: Final = (ValueError, TypeError, OSError, ImportError, RuntimeError, duckdb.Error)

@app.meta.default
def _launcher(*tokens: Annotated[str, Parameter(show=False, allow_leading_hyphen=True)],
              verbose: bool = False) -> None:
    logger.remove(); logger.add(sys.stderr, level=..., format="{time:HH:mm:ss} {level} {message}")
    try: app(tokens)
    except _FAILURES as e: logger.error(f"{e}"); sys.exit(1)

@app.command
def init(*, module: Module = MODULE) -> None            # incubate.init(load_incubator(module))
@app.command
def migrate(*, module: Module = MODULE) -> None         # run(limit=None, repeatables=True); logs "applied N migration(s)", prints each applied filename
@app.command
def repeatable(*, module: Module = MODULE) -> None      # run(limit=0, repeatables=True)
@app.command
def step(n: Annotated[int, Parameter(validator=validators.Number(gte=1))], *, module: Module = MODULE) -> None:
    out = run(load_incubator(module), limit=n, repeatables=False)
    logger.info(f"current migration: {out.versioned[-1].filename}" if out.versioned
                else "no versioned migration applied")
def main() -> None: app.meta()
```

`--module` is a keyword option on each command (not the meta launcher) so tests drive
`cli.app([...])` like dd_scrape's; a PEP 695 alias of `Annotated[...]` works as a cyclopts
annotation (v). Errors are caught once, in the launcher: cyclopts lets command exceptions
propagate raw (v); usage errors (`step 0`, `step x`, missing n) already exit 2 with a boxed
message (v). The launcher yields exit 1 with the message and no traceback; `app.meta` on success
ends with `SystemExit(0)` (v).

Command flows (failures happen before any side effect they can):

- `init`: load module -> egg exists? -> mkdir, connect, ensure schema/tables -> execute egg ->
  close. `lake_database()` is never called.
- `migrate`: load -> discover (strict names, duplicates) -> git sha -> connect+ensure -> ATTACH
  lake (fails with "run `incubate init` first" when the catalog is missing) -> read state ->
  pending (missing / out-of-order) -> apply each pending versioned, logging each -> apply each
  repeatable, logging each -> close.
- `repeatable`: same with `limit=0`: no versioned applied, every repeatable applied.
- `step n`: same as migrate with `todo[:n]` and no repeatables, then prints the current migration's filename to stdout.
  Fewer than n pending is fine (applies what is there).

Every command opens its own connection and closes it: the storage file is exclusively locked
across processes (v) and `ATTACH` does not survive a reconnect (v).

## 6. Error cases (exit 1 with the message; cyclopts usage errors exit 2)

| situation | raised by | type |
|---|---|---|
| module not importable / no `__file__` | load_incubator | ImportError |
| entrypoint missing or not callable; `migration_storage()` not `(str, str)` or empty schema; `lake_database()` not a str (lazy: init still works, migrate fails) | load_incubator | TypeError |
| migrations directory missing | discover | FileNotFoundError |
| stray or misnamed `.sql` (`v1__a`, `V1__`, `R__`, `V1_a`, `stray`) | discover | ValueError |
| two files with the same version tuple (`V1`/`V01`, `V2_1`/`V2.1`) | discover | ValueError |
| egg.sql missing on init | init | FileNotFoundError |
| git missing / not a repo / no commits | git_commit | RuntimeError |
| lake not initialised (missing catalog: DuckLake says "data_path is not set"; missing dir) | open_storage | RuntimeError (from duckdb.Error) |
| applied file no longer in the directory | pending | ValueError |
| first pending version below the highest applied | pending | ValueError |
| malformed state row | read_state | ValueError |
| SQL error inside a file | apply_file | duckdb.Error; earlier statements of that file stay applied, the file is not recorded |
| storage file locked by another process | duckdb.connect | duckdb.Error |

## 7. Tests (`packages/incubate/tests`)

`conftest.py`
- `sandbox(tmp_path, monkeypatch) -> Path`: unique module name `inc_<hex>` (sys.modules caches
  the first package of a name (v); never `incubator`, so the repo seed is never imported);
  writes `tmp_path/<name>/__init__.py` returning `("duckdata/incubator.duckdb", "incubator")`
  (schema == catalog stem, the ambiguity regression on every test) and `"duckdata/lake.duckdb"`
  (a plain DuckDB lake: fast, no extensions), `egg.sql` = `ATTACH IF NOT EXISTS
  'duckdata/lake.duckdb' AS lake;`; `git init` + `git -c user.name=t -c user.email=t@t commit
  --allow-empty`; `monkeypatch.chdir(tmp_path)`; `monkeypatch.syspath_prepend(str(tmp_path))`.
  Returns the package dir (`.name` is the module). Tests write SQL files into it; the e2e test
  overwrites `__init__.py`/`egg.sql` with the ducklake variants before the first import.
- `logs() -> Iterator[list[str]]`: `logger.add(lambda m: lines.append(str(m).rstrip("\n")),
  format="{message}")`, removed on teardown (loguru's default sink is invisible to capsys (v)).

`test_incubate_discover.py`
1. orders versioned numerically (V1, V2, V2_1, V10, V2024.01.01) and repeatables by filename
   (R__010 before R__020); description keeps the hint; egg.sql skipped; `notes.txt`,
   `__init__.py` ignored; empty dir -> empty tuples; missing dir -> FileNotFoundError.
2. parametrized bad names -> ValueError: `v1__a.sql`, `V1__.sql`, `R__.sql`, `V1_a.sql`, `stray.sql`.
3. duplicate versions -> ValueError naming both: `V1`/`V01`, `V2_1`/`V2.1`.
4. `pending`: none applied; some applied; all applied; applied-but-missing; out-of-order
   (V2 applied, V1 pending) -> messages name the file and the versions.

`test_incubate_engine.py`
5. `load_incubator`: directory/storage/schema values; `lake` not called during load; missing
   module -> ImportError; no `migration_storage` / not callable / returns a str / empty schema ->
   TypeError; `lake_database()` returning an int -> TypeError only when `inc.lake()` is called.
6. `git_commit`: 40-hex sha equal to `git rev-parse HEAD`; from a subdirectory; outside a repo
   -> RuntimeError; `git init` without commits -> RuntimeError.
7. `open_storage`: creates `duckdata/`, schema and both tables with the exact column names and
   types (`duckdb_columns()`); idempotent; works with schema == catalog stem.
8. `init`: storage + lake file created; `lake_database` replaced by a raising function proves it
   is never called; re-run is a no-op; missing egg -> FileNotFoundError and nothing created.
9. `run(limit=None, repeatables=True)`: V1, V2 then R__010, R__020 in order; rows carry
   filename, naive `datetime` within seconds of `datetime.now(UTC)`, the sandbox sha; the table
   V1 created exists in `lake`; `Outcome.applied` order and `Outcome.versioned`.
10. second run: no versioned applied, one more row per repeatable (append-only), migrations
    table unchanged.
11. `run(limit=0, repeatables=True)`: pending versioned untouched, repeatables applied; the
    out-of-order check still raises.
12. step semantics: 3 pending, `limit=1` applies V1 and `versioned[-1]` is V1; `limit=5`
    applies the other two; `limit=1` again applies nothing; fresh storage -> `versioned == ()`.
13. applied file deleted -> ValueError, no rows added.
14. failing file `CREATE TABLE lake.a(x INT); SELECT * FROM nope;` -> duckdb.Error, not
    recorded, `lake.a` exists (documents autocommit), earlier V1 recorded; fixing the file and
    re-running applies it.
15. storage ready but `lake_database()` pointing at a missing ducklake catalog -> RuntimeError
    mentioning `incubate init` (ATTACH wrapped).

`test_incubate_cli.py` (via `cli.app([...], result_action="return_value")` + `logs`)
16. `migrate --module <name>` logs `applying V1__a.sql`, `applied V1__a.sql`, ... then the repeatables,
    and prints the applied filenames to stdout (`capsys`), one per line, none of them in the log as bare lines.
17. `step 1 --module <name>` prints `V1__a.sql` to stdout; with no versioned migration applied it prints nothing
    and logs `no versioned migration applied`.
18. `step 0` and `step x` -> SystemExit code 2, nothing applied.
19. launcher error path: `app.meta(["migrate", "--module", name])` on an out-of-order dir ->
    SystemExit code 1 and the message in `logs`; success path -> SystemExit code 0.
20. `--help` renders for the app and each command.

`test_incubate_end_to_end.py`
21. real ducklake: `lake_database()` = `ducklake:sqlite:duckdata/catalog.sqlite`, egg = the
    shipped egg; `migrate` before `init` fails with RuntimeError mentioning `incubate init`
    (DuckLake: "data_path is not set"); `init` twice; `V1__t.sql` = `CREATE TABLE lake.t AS
    SELECT range AS x FROM range(10);`, `R__010_v.sql` = `CREATE OR REPLACE VIEW lake.v AS SELECT
    count(*) AS n FROM lake.t;`; `migrate`; then a fresh connection attaching the catalog shows
    `duckdb_databases()` type `ducklake`, `lake.v` = 10, `ducklake_metadata.data_path =
    'duckdata/'`, 1 migrations row + 1 repeatables row with the sandbox sha. Do not assert on
    parquet files: tiny tables are inlined into the catalog (v).

## 8. Seeding and checks

From the repo root: `uv sync`, `uv run incubate init` (creates `duckdata/incubator.duckdb` and
`duckdata/catalog.sqlite`), `uv run incubate migrate` (attaches, zero versioned, zero
repeatables). Then `uv run pyrefly check`, `uv run ruff check`, `uv run ruff format --check`,
`uv run pytest`. README gets a short section: what `packages/incubate` is, the naming scheme,
the two entrypoints `incubator/` must export, `lake.` qualification in migration SQL, the
no-transaction caveat, run from the repo root (paths are cwd-relative), `duckdata/` is generated.
No commit.

## 9. Verified facts

- Toolchain: Python 3.15.2, duckdb 2.0.0 (ducklake 1.1), cyclopts 5.3.3, pyrefly 1.4.0, ruff 0.17.3.
- `duckdb.connect('duckdata/incubator.duckdb')` fails when `duckdata/` is missing; after mkdir
  `current_database()` is `incubator` (name up to the first dot: `foo.bar.duckdb` -> `foo`).
- Catalog `incubator` + schema `incubator`: two-part `incubator.migrations` is a Binder
  ambiguity error for CREATE/INSERT/SELECT; quoted three-part names work and are case-insensitive.
- `ATTACH 'ducklake:sqlite:...'` with no INSTALL/LOAD autoinstalls+autoloads `ducklake` and
  `sqlite_scanner`, even from an empty extension directory. `ATTACH IF NOT EXISTS ? AS lake`
  accepts a prepared parameter; re-running with the same alias is a no-op (also with a different
  target); plain `ATTACH` twice errors; the alias is gone after close/reconnect.
- ATTACH of a new/missing catalog without DATA_PATH -> `InvalidInputException: Attempting to
  create a new ducklake instance but data_path is not set`; catalog in a missing directory ->
  "Failed to probe DuckLake metadata ... unable to open database file". Nothing useful is created
  (an empty sqlite file may be left; a later init with DATA_PATH adopts it).
- DATA_PATH is stored verbatim (`duckdata/`), data files are stored relative, the lake reads
  after a move; re-attaching with a different DATA_PATH string is refused; with none or the same
  string it is fine. Tiny tables are inlined (no parquet); large writes land in `duckdata/<schema>/<table>/` (a nested schema gets a UUID directory instead: the tree does not mirror `lake.raw.bls.oews`).
- `con.execute("A; B; C")` autocommits per statement; a mid-string failure keeps earlier
  statements; the return is positioned on the last statement, and is `None` for an empty or
  comment-only string; prepared parameters are only allowed for a single statement.
- `BEGIN; CREATE TABLE lake.t ...; INSERT INTO <storage>.migrations ...; COMMIT` ->
  TransactionException "a single transaction can only write to a single attached database".
- An aware datetime bound to TIMESTAMP is converted to the session TimeZone; naive is stored
  verbatim; `now()` is local. `datetime.now(UTC).replace(tzinfo=None)` reads back as naive UTC.
- The storage file is exclusively locked across processes; repeated connects in one process are fine.
- `git rev-parse HEAD` via subprocess returns the sha from a subdirectory; returncode 128 outside
  a repo and on an unborn HEAD. ruff: `[shutil.which("git"), ...]` trips S603 only, literal
  `"git"` trips S607 only, an unused noqa trips RUF100; S608 fires on f-string SELECT/INSERT
  (not CREATE SCHEMA/ATTACH); TRY004 wants TypeError on callable()/shape checks; RUF007 wants
  `itertools.pairwise`.
- pyrefly strict: 0 errors for getattr -> `object` + `callable()`, `match` on `fetchall()` rows
  (`case [(str(c),)]`, `case (str(f), datetime() as at, str(c))`), `module.__file__: str | None`,
  `CompletedProcess[str]`, a module-level `type Module = Annotated[str, Parameter(...)]`, and
  `validators.Number(gte=1)`.
- cyclopts: `step 0` -> `Invalid value "0" for N. Must be >= 1.` exit 2; `step x` exit 2; a
  command exception propagates raw out of `app([...])` and `app.meta([...])`; `app.meta` ends a
  success with SystemExit(0); `app([...], result_action="return_value")` returns None.
- pytest: two `tests/test_cli.py` under different packages abort collection at the repo root
  (with or without `__init__.py`); unique basenames fix it. loguru's default sink is invisible
  to capsys/capfd; a list sink fixture works. `importlib.import_module` returns the cached first
  package of a name until it is removed from `sys.modules`.
- uv workspace: adding the member, root dependency, source, testpaths and known-first-party
  installs `.venv/bin/incubate`; `uv run incubate --help` works; pyrefly stays at 0 errors.
