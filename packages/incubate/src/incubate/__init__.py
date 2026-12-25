"""Lean, data-agnostic, up-only, flyway-named SQL migrations into a DuckLake, and its CLI.

A migrations directory holds flyway-named files: ``V<version>__<description>.sql`` (versioned, run
once, in version order, a single version path) and ``R__<description>.sql`` (repeatable, re-run on
every ``migrate`` / ``repeatable``, in filename order), plus the special ``egg.sql`` that
``incubate init`` runs to create the lake before anything can be attached. The directory is the
one holding the *incubator* module, a python module exposing ``lake_database() -> str`` (the
``ATTACH`` target) and ``migration_storage() -> tuple[str, str]`` (DuckDB file, schema).

``load_incubator`` reads the incubator module; ``discover`` globs the directory, opens the storage
with the lake attached as ``lake`` and lines everything up in a ``MigrationState``;
``MigrationState.apply_next`` executes one file's SQL as-is (migration SQL writes
``lake.<schemas>.<table>``) and accumulates the result; ``record`` writes a result to the state
tables; ``run`` / ``init`` compose them. There is no transaction around a file: DuckDB cannot
write the lake and the storage in one transaction, so a failing file raises before its state row
is inserted while its earlier statements stay applied.

``app`` is the cyclopts CLI (``init`` | ``migrate`` | ``repeatable`` | ``step``) over ``run`` and
``init``, and the ``incubate`` console script. The library only logs (loguru, stderr: ``applying``
/ ``applied`` per file and the summaries); a command ``print``s what it returns, one filename per
line on stdout: the files ``migrate`` / ``repeatable`` applied, ``step``'s current migration.
"""

import contextlib
import importlib
import inspect
import itertools
import shutil
import subprocess
import sys
from collections import OrderedDict
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Final, Literal, NamedTuple, Protocol

import duckdb
from loguru import logger

from duckify import App

type Version = tuple[int, ...]
"""``V1`` -> ``(1,)``; ``V2_1`` -> ``(2, 1)``: one or more ints joined by ``_`` (no dots).
Compared as tuples: ``V1 < V2 < V2_1 < V3 < V10``. ``V1`` and ``V01`` are the same version."""
type Kind = Literal["versioned", "repeatable"]
"""The two sorts of migration; each is recorded in its own state table."""
type Status = Literal["pending", "applied"]
"""Where a migration stands in the current run. Repeatables always start pending."""

MODULE: Final = "incubator"
"""The default incubator module name."""
EGG: Final = "egg.sql"
"""The one file ``incubate init`` runs; it creates the lake and is never recorded."""
LAKE: Final = "lake"
"""The ``ATTACH`` alias of the lake: migration SQL writes ``lake.<schemas>.<table>``."""
STORAGE: Final = "storage"
"""The ``ATTACH`` alias of the storage file: state lives in ``storage.<schema>.<table>``."""


class IncubationDiscoveryError(Exception):
    """The incubator module could not be imported or does not describe the lake and the storage."""


class IncubatorModule(Protocol):
    """What the incubator module exposes; read-only so that any imported module can satisfy it."""

    @property
    def lake_database(self) -> Callable[[], str]:
        """The ``ATTACH`` target of the lake, e.g. ``ducklake:sqlite:duckdata/catalog.sqlite``."""
        ...

    @property
    def migration_storage(self) -> Callable[[], tuple[str, str]]:
        """The DuckDB file and schema where ``incubate`` keeps its state."""
        ...


class Versioned(NamedTuple):
    """A ``V<version>__<description>.sql`` file."""

    filename: str
    version: Version
    description: str


class Repeatable(NamedTuple):
    """An ``R__<description>.sql`` file; the description keeps any ``010_`` ordering hint."""

    filename: str
    description: str


class Incubator(NamedTuple):
    """What the incubator module provides.

    ``lake`` is the still-uncalled ``lake_database`` entrypoint, so ``init`` never evaluates it;
    ``open_storage`` calls it when it attaches the lake.
    """

    module: str
    directory: Path
    storage_file: Path
    schema: str
    lake: Callable[[], str]


class Storage(NamedTuple):
    """An open connection (storage attached as ``storage``) plus the quoted state table names."""

    connection: duckdb.DuckDBPyConnection
    migrations: str
    repeatables: str


class Applied(NamedTuple):
    """One application of a file: a state row, or a fresh result; ``applied_at`` is naive UTC."""

    kind: Kind
    filename: str
    applied_at: datetime
    git_commit: str


class MigrationState(NamedTuple):
    """A migrations directory lined up against its storage; ``apply_next`` mutates its containers.

    ``migrations`` holds every file in run order (versioned by version, then repeatables by
    filename) with its status: a versioned file is ``applied`` when the storage has a row for it,
    a repeatable always starts ``pending`` because it re-runs. ``results`` (empty from
    ``discover``) accumulates what this run applied; ``record`` writes each one to the storage.
    """

    directory: Path
    storage: Storage
    git_commit: str
    migrations: OrderedDict[Versioned | Repeatable, Status]
    results: list[Applied]

    def pending(self, kind: Kind) -> tuple[Versioned | Repeatable, ...]:
        """The files of ``kind`` still to run, in order."""
        cls: type[Versioned | Repeatable] = Versioned if kind == "versioned" else Repeatable
        return tuple(m for m, s in self.migrations.items() if s == "pending" and isinstance(m, cls))

    @property
    def version_path(self) -> tuple[Versioned, ...]:
        """Every applied versioned migration in order; ``[-1]`` is the current one."""
        return tuple(
            m for m, s in self.migrations.items() if isinstance(m, Versioned) and s == "applied"
        )

    def apply_next(self, kind: Kind) -> Applied:
        """Execute the first pending file of ``kind`` as-is, mark it applied, keep the result.

        Raises
        ------
        LookupError
            If nothing of that kind is pending.
        duckdb.Error
            From the file's SQL; the file stays pending and is not in ``results``, while its
            statements before the failing one stay applied.
        """
        todo: tuple[Versioned | Repeatable, ...] = self.pending(kind)
        if not todo:
            raise LookupError(f"no pending {kind} migration")
        entry: Versioned | Repeatable = todo[0]
        logger.info(f"applying {entry.filename}")
        self.storage.connection.execute(
            (self.directory / entry.filename).read_text(encoding="utf-8")
        )
        self.migrations[entry] = "applied"
        result = Applied(
            kind, entry.filename, datetime.now(UTC).replace(tzinfo=None), self.git_commit
        )
        self.results.append(result)
        logger.info(f"applied {entry.filename}")
        return result


def load_incubator(module: str = MODULE) -> Incubator:
    """Import the incubator module from the current working directory and read its entrypoints.

    Parameters
    ----------
    module
        The module name; the cwd is put at the front of ``sys.path`` so a plain repo-root package
        works from the console script.

    Returns
    -------
    Incubator
        The migrations directory (the module's own), the storage file and schema from
        ``migration_storage()``, and ``lake_database`` left uncalled.

    Raises
    ------
    IncubationDiscoveryError
        If the module cannot be imported, is not a file on disk, or ``migration_storage()`` fails
        or does not return two values; the cause is chained.
    """
    cwd: str = str(Path.cwd())
    if cwd not in sys.path:
        sys.path.insert(0, cwd)
    importlib.invalidate_caches()
    try:
        mod = importlib.import_module(module)
        inc: IncubatorModule = mod
        file, schema = inc.migration_storage()
        directory: Path = Path(inspect.getfile(mod)).parent
    except Exception as e:
        raise IncubationDiscoveryError(
            f"{module}: failed to find lake or migration-db details ({e})"
        ) from e
    return Incubator(module, directory, Path(file), schema, inc.lake_database)


def git_commit(directory: Path) -> str:
    """``git rev-parse HEAD`` run in ``directory``.

    Raises
    ------
    RuntimeError
        If git is not on PATH, ``directory`` is not inside a repository, or HEAD is unborn.
    """
    git: str | None = shutil.which("git")
    if git is None:
        raise RuntimeError("git is not on PATH")
    done: subprocess.CompletedProcess[str] = subprocess.run(  # noqa: S603
        [git, "rev-parse", "HEAD"], cwd=directory, capture_output=True, text=True, check=False
    )
    if done.returncode != 0:
        raise RuntimeError(f"git rev-parse HEAD failed in {directory}: {done.stderr.strip()}")
    return done.stdout.strip()


def open_storage(incubator: Incubator, *, attach_lake: bool) -> Storage:
    """Attach the storage file as ``storage``, ensure the state tables, optionally attach the lake.

    The connection is in-memory with the storage file attached under a fixed alias, so the state
    tables are always ``"storage"."<schema>".migrations`` / ``.repeatables`` whatever the file is
    called (a schema named like the file would otherwise be an ambiguous reference).

    Parameters
    ----------
    incubator
        Where the storage file is and what the lake is.
    attach_lake
        ``ATTACH IF NOT EXISTS lake_database() AS lake``; ``init`` passes ``False`` because the
        egg has not created the lake yet.

    Raises
    ------
    RuntimeError
        If the lake cannot be attached (run ``incubate init`` first).
    """
    incubator.storage_file.parent.mkdir(parents=True, exist_ok=True)
    con: duckdb.DuckDBPyConnection = duckdb.connect()
    con.execute(f"ATTACH ? AS {STORAGE}", [str(incubator.storage_file)])
    q: str = f'"{STORAGE}"."{incubator.schema.replace('"', '""')}"'
    con.execute(f"CREATE SCHEMA IF NOT EXISTS {q}")
    con.execute(
        f"CREATE TABLE IF NOT EXISTS {q}.migrations("
        "migration_filename VARCHAR, applied_at TIMESTAMP, applied_at_git_commit VARCHAR)"
    )
    con.execute(
        f"CREATE TABLE IF NOT EXISTS {q}.repeatables("
        "repeatable_filename VARCHAR, applied_at TIMESTAMP, applied_at_git_commit VARCHAR)"
    )
    if attach_lake:
        target: str = incubator.lake()
        try:
            con.execute(f"ATTACH IF NOT EXISTS ? AS {LAKE}", [target])
        except duckdb.Error as e:
            con.close()
            raise RuntimeError(
                f"cannot attach the lake {target}: run `incubate init` first ({e})"
            ) from e
    return Storage(con, f"{q}.migrations", f"{q}.repeatables")


def read_state(storage: Storage) -> tuple[Applied, ...]:
    """Every recorded application: versioned then repeatable, each oldest first.

    Raises
    ------
    ValueError
        For a row that is not ``(str, datetime, str)``.
    """
    sources: tuple[tuple[Kind, str, str], ...] = (
        ("versioned", storage.migrations, "migration_filename"),
        ("repeatable", storage.repeatables, "repeatable_filename"),
    )
    out: list[Applied] = []
    for kind, table, column in sources:
        for row in storage.connection.execute(
            f"SELECT {column}, applied_at, applied_at_git_commit FROM {table} "  # noqa: S608
            f"ORDER BY applied_at, {column}"
        ).fetchall():
            match row:
                case (str(filename), datetime() as at, str(commit)):
                    out.append(Applied(kind, filename, at, commit))
                case other:
                    raise ValueError(f"corrupt state row in {table}: {other!r}")
    return tuple(out)


def discover(incubator: Incubator) -> MigrationState:
    """Glob the migrations directory, open the storage with the lake attached, line everything up.

    ``V*.sql`` files are versioned (``V<int>[_<int>...]__<description>.sql``), ``R*.sql`` files
    are repeatable (``R__<description>.sql``); every other file is ignored. Versioned files are
    sorted by version, repeatables by byte-wise filename (zero-pad ordering hints: ``R__010`` <
    ``R__020``). The git commit is taken before the storage is opened.

    Raises
    ------
    FileNotFoundError
        If the directory does not exist.
    ValueError
        For a ``V*.sql`` whose version is not ints joined by ``_``, two files with the same
        version, an applied file that is no longer in the directory, or a first pending version
        below the highest applied one (a single version path).
    RuntimeError
        From ``git_commit`` or ``open_storage``.
    """
    directory: Path = incubator.directory
    if not directory.is_dir():
        raise FileNotFoundError(f"{directory}: not a migrations directory")
    versioned: list[Versioned] = []
    for path in sorted(directory.glob("V*.sql")):
        text, _, description = path.stem[1:].partition("__")
        try:
            version: Version = tuple(int(part) for part in text.split("_"))
        except ValueError as e:
            raise ValueError(f"{path.name}: not V<int>[_<int>...]__<description>.sql") from e
        versioned.append(Versioned(path.name, version, description))
    versioned.sort(key=lambda v: v.version)
    for a, b in itertools.pairwise(versioned):
        if a.version == b.version:
            raise ValueError(f"duplicate version {a.version}: {a.filename} and {b.filename}")
    repeatables: tuple[Repeatable, ...] = tuple(
        Repeatable(path.name, path.stem.partition("__")[2])
        for path in sorted(directory.glob("R*.sql"))
    )
    commit: str = git_commit(directory)
    storage: Storage = open_storage(incubator, attach_lake=True)
    with contextlib.ExitStack() as cleanup:  # close the storage if a check below raises
        cleanup.callback(storage.connection.close)
        done: set[str] = {a.filename for a in read_state(storage) if a.kind == "versioned"}
        present: dict[str, Version] = {v.filename: v.version for v in versioned}
        if missing := sorted(done - present.keys()):
            raise ValueError(f"applied but no longer in {directory}: {', '.join(missing)}")
        highest: Version = max((present[f] for f in done), default=())
        todo: list[Versioned] = [v for v in versioned if v.filename not in done]
        if todo and todo[0].version < highest:
            raise ValueError(
                f"{todo[0].filename} is out of order: version {todo[0].version} is below the "
                f"highest applied {highest}"
            )
        cleanup.pop_all()
    migrations: OrderedDict[Versioned | Repeatable, Status] = OrderedDict()
    for v in versioned:
        migrations[v] = "applied" if v.filename in done else "pending"
    for r in repeatables:
        migrations[r] = "pending"
    return MigrationState(directory, storage, commit, migrations, [])


def record(storage: Storage, applied: Applied) -> None:
    """Write one result to its state table (``migrations`` or ``repeatables`` by kind)."""
    table: str = storage.migrations if applied.kind == "versioned" else storage.repeatables
    storage.connection.execute(
        f"INSERT INTO {table} VALUES (?, ?, ?)",  # noqa: S608
        [applied.filename, applied.applied_at, applied.git_commit],
    )


def run(incubator: Incubator, *, limit: int | None, repeatables: bool) -> MigrationState:
    """Apply pending versioned migrations, then (if asked) every repeatable, recording each.

    ``limit`` caps the versioned ones (``None`` = all, ``0`` = none). Discovery, the git lookup
    and the version-path checks all happen before anything is applied; the storage connection is
    closed on the way out.

    Raises
    ------
    ValueError
        If the lake has schemas or tables and the storage no applied versioned migration: that
        lake's state is in another storage file, and ``V1`` run on it again would change it.
    """
    state: MigrationState = discover(incubator)
    with state.storage.connection:
        todo: tuple[Versioned | Repeatable, ...] = state.pending("versioned")[:limit]
        if not todo:
            logger.info("no pending versioned migration")
        elif (
            not state.version_path
            and state.storage.connection.execute(
                "SELECT 1 FROM duckdb_schemas() WHERE database_name = $1 AND NOT internal "
                "AND schema_name <> 'main' "
                "UNION ALL SELECT 1 FROM duckdb_tables() WHERE database_name = $1 LIMIT 1",
                [LAKE],
            ).fetchall()
        ):
            raise ValueError(
                f"the lake is not empty, but {incubator.storage_file} records no migration of it: "
                "migrate on the machine whose file does, or copy that file here"
            )
        for _ in todo:
            record(state.storage, state.apply_next("versioned"))
        if repeatables:
            if not state.pending("repeatable"):
                logger.info("no repeatable migration")
            for _ in state.pending("repeatable"):
                record(state.storage, state.apply_next("repeatable"))
    return state


def init(incubator: Incubator) -> None:
    """Run ``egg.sql`` on the storage connection, without ever calling ``lake_database()``.

    Ensures the storage schema and tables first. The egg is never recorded; it (and the storage
    DDL) must be ``IF NOT EXISTS`` so that ``init`` can be re-run.

    Raises
    ------
    FileNotFoundError
        If the migrations directory has no ``egg.sql``.
    """
    egg: Path = incubator.directory / EGG
    if not egg.is_file():
        raise FileNotFoundError(f"{egg}: incubate init needs {EGG}")
    storage: Storage = open_storage(incubator, attach_lake=False)
    with storage.connection:
        logger.info(f"applying {EGG}")
        storage.connection.execute(egg.read_text(encoding="utf-8"))
        logger.info(f"applied {EGG}")


app: Final = App(
    name="incubate",
    help="Apply flyway-style SQL migrations (V1__description.sql, R__description.sql) to the lake "
    "an incubator module describes; state lives in a DuckDB file.",
)


@app.command(name="init")
def _init(*, module: str = MODULE) -> None:
    """Create the lake: run egg.sql from the module's directory and ensure the state tables.

    Never calls lake_database(); safe to re-run.

    Parameters
    ----------
    module
        Python module (importable from the cwd) exposing lake_database() and migration_storage();
        its directory holds the SQL files.
    """
    init(load_incubator(module))


@app.command
def migrate(*, module: str = MODULE) -> None:
    """Apply every pending versioned migration in order, then every repeatable.

    Prints the filename of each file applied, one per line in run order, on stdout once all have
    run (nothing when a file fails: the error propagates); progress is logged (stderr).

    Parameters
    ----------
    module
        Python module (importable from the cwd) exposing lake_database() and migration_storage();
        its directory holds the SQL files.
    """
    state: MigrationState = run(load_incubator(module), limit=None, repeatables=True)
    logger.info(f"applied {len(state.results)} migration(s)")
    for applied in state.results:
        print(applied.filename)


@app.command
def repeatable(*, module: str = MODULE) -> None:
    """Apply only the repeatable migrations, in filename order.

    Prints the filename of each one applied, one per line, on stdout once all have run; progress is
    logged (stderr).

    Parameters
    ----------
    module
        Python module (importable from the cwd) exposing lake_database() and migration_storage();
        its directory holds the SQL files.
    """
    state: MigrationState = run(load_incubator(module), limit=0, repeatables=True)
    logger.info(f"applied {len(state.results)} repeatable(s)")
    for applied in state.results:
        print(applied.filename)


@app.command
def step(n: int, *, module: str = MODULE) -> None:
    """Apply the next N pending versioned migrations, then print the current migration.

    The current migration's filename is the one line on stdout; with none applied yet stdout is
    empty and that is logged. Progress is logged (stderr).

    Parameters
    ----------
    n
        How many to apply, at least 1 (fewer pending is fine).
    module
        Python module (importable from the cwd) exposing lake_database() and migration_storage();
        its directory holds the SQL files.
    """
    if n < 1:
        sys.exit(f"step N must be at least 1, got {n}")
    state: MigrationState = run(load_incubator(module), limit=n, repeatables=False)
    if state.version_path:
        print(state.version_path[-1].filename)
    else:
        logger.info("no versioned migration applied")
