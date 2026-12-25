"""Test lakes: catalogs on a throwaway Postgres, and the repo's lake migrated once a session.

``duckdata.LAKE`` takes its database from ``PGDATABASE``, so each test lake gets a database of its
own. Every one lives on a ``postgres:19`` container started once a session (Docker must be up), with
every ``PG*`` variable pointed at it for the session: the catalog Postgres and its lake, which
``.env`` points libpq at (``PGSERVICEFILE``, ``PGSERVICE``), are never reached. Nothing is
dropped: the databases go with the container at session end.

The repo's own lake (``hatched``) is hatched and migrated once a session for every package to read
or clone. A lake is a pair: a directory holding ``duckdata/`` (the egg's data path is the relative
``duckdata/``, resolved against the cwd at ``ATTACH``) and a catalog database. Copying the one and
``CREATE DATABASE ... TEMPLATE`` of the other (``clone``) makes an independent lake. Shared lakes
are passed as ``(root, database)``: whoever holds the name has had the lake built.
"""

import os
import secrets
import shutil
import sys
from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from itertools import groupby
from pathlib import Path
from typing import Final

import duckdb
import pytest
from loguru import logger
from testcontainers.community.postgres import PostgresContainer

from duckdata import transaction
from incubate import Applied, MigrationState, discover, init, load_incubator, record

REPO: Final = Path(__file__).resolve().parent
"""The repo root: ``incubator/`` (the egg and the migrations) is importable from here."""


@pytest.fixture(scope="session", autouse=True)
def database() -> Iterator[Callable[[str], str]]:
    """``database(template)``: the name of a new database copied from ``template``.

    ``template`` is Postgres's empty ``template1``, or a database no connection is open on. Autouse,
    so the container is up and libpq points at it before any other fixture runs, and no test or
    session fixture can reach another Postgres: ``PGDATABASE`` names a database that does not exist,
    so ``duckdata.LAKE`` fails to attach unless the test asks for a lake, and
    ``DBOS_SYSTEM_DATABASE_URL``, which ``duckflow`` reads, names the same missing database.
    Durability is off (fsync, full-page writes, synchronous commit) and the data directory is on
    tmpfs, as nothing on the container outlives the session.
    """
    with (
        PostgresContainer("postgres:19", password=secrets.token_hex(16), driver=None)
        .with_command("-c fsync=off -c full_page_writes=off -c synchronous_commit=off")
        .with_tmpfs_mount("/var/lib/postgresql") as postgres,
        pytest.MonkeyPatch.context() as m,
    ):
        for name in [name for name in os.environ if name.startswith("PG")]:
            m.delenv(name)
        m.delenv("DD_FLOCK_STAGE_PROJECT", raising=False)  # no test's write is staged on Cloudflare
        for name, value in {
            "PGHOST": postgres.get_container_host_ip(),
            "PGPORT": str(postgres.get_exposed_port(5432)),
            "PGUSER": postgres.username,
            "PGPASSWORD": postgres.password,
            "PGDATABASE": "no_lake_here",
            "DBOS_SYSTEM_DATABASE_URL": "postgresql:///no_lake_here",
        }.items():
            m.setenv(name, value)
        with duckdb.connect() as con:
            con.execute("attach 'dbname=postgres' as pg (type postgres)")

            def _database(template: str) -> str:
                name: str = f"test_{secrets.token_hex(8)}"
                con.execute(
                    "call postgres_execute('pg', ?, use_transaction=false)",
                    [f"create database {name} template {template}"],
                )
                return name

            yield _database


@pytest.fixture(scope="session")
def clone(database: Callable[[str], str]) -> Callable[[tuple[Path, str], Path], str]:
    """``clone((root, name), into)``: a copy of the lake ``(root, name)`` in ``into``.

    ``root/duckdata`` is copied to ``into/duckdata`` and a new database from ``name``, on which no
    connection may be open; returns the new database's name. Neither chdirs nor sets
    ``PGDATABASE``: the caller does, so the copy is the lake it attaches.
    """

    def _clone(lake: tuple[Path, str], into: Path) -> str:
        root, name = lake
        shutil.copytree(root / "duckdata", into / "duckdata")
        return database(name)

    return _clone


@pytest.fixture(scope="session")
def egg(
    database: Callable[[str], str], tmp_path_factory: pytest.TempPathFactory
) -> tuple[Path, str]:
    """The repo's egg alone, hatched by ``incubate init`` into an empty database.

    A bare DuckLake with no schema but ``main``, never written to afterwards: clone it.
    """
    root: Path = tmp_path_factory.mktemp("egg")
    name: str = database("template1")
    with pytest.MonkeyPatch.context() as m:
        m.chdir(root)
        m.setenv("PGDATABASE", name)
        m.syspath_prepend(str(REPO))  # first: the restore then drops the cwd load_incubator adds
        init(load_incubator("incubator"))
    return root, name


@pytest.fixture(scope="session")
def hatched(
    clone: Callable[[tuple[Path, str], Path], str],
    egg: tuple[Path, str],
    tmp_path_factory: pytest.TempPathFactory,
) -> tuple[Path, str]:
    """The repo's lake migrated once a session: the one place the real migrations run.

    A clone of ``egg`` taken through every ``incubator/V*.sql``, recorded as ``incubate`` does but
    committed in batches: each commit to a schema makes DuckLake reload the whole catalog, over a
    minute in all at ``incubate``'s one per statement. A ``call`` gets a transaction apart, as
    ``set_option`` refuses a schema not yet committed. Never written to afterwards: read it with
    ``open_lake()`` (``read_only``) or clone it. The one exception, ``incubate``'s end-to-end test,
    runs ``run`` again with nothing pending and asserts it wrote no snapshot.
    """
    root: Path = tmp_path_factory.mktemp("hatched")
    name: str = clone(egg, root)
    with pytest.MonkeyPatch.context() as m:
        m.chdir(root)
        m.setenv("PGDATABASE", name)
        m.syspath_prepend(str(REPO))
        state: MigrationState = discover(load_incubator("incubator"))
        with state.storage.connection as con:
            for file in (entry.filename for entry in state.pending("versioned")):
                sql: str = (state.directory / file).read_text(encoding="utf-8")
                for _, batch in groupby(
                    con.extract_statements(sql), lambda s: s.type is duckdb.StatementType.CALL
                ):
                    with transaction(con):
                        for statement in batch:
                            con.execute(statement)
                at: datetime = datetime.now(UTC).replace(tzinfo=None)
                record(state.storage, Applied("versioned", file, at, state.git_commit))
    return root, name


@pytest.fixture(autouse=True)
def no_pyarrow(monkeypatch: pytest.MonkeyPatch) -> None:
    """``import pyarrow`` fails, as on a production install: only the dev group drags it in.

    So every read and sink is tested on the Arrow C stream path production uses.
    """
    monkeypatch.setitem(sys.modules, "pyarrow", None)


@pytest.fixture
def logs() -> Iterator[list[str]]:
    """Every loguru message emitted during the test (the default sink is invisible to capsys)."""
    lines: list[str] = []
    sink: int = logger.add(lambda m: lines.append(str(m).rstrip("\n")), format="{message}")
    yield lines
    logger.remove(sink)
