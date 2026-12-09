"""Postgres catalogs for the tests' lakes, on a throwaway Postgres that testcontainers starts.

``duckdata.LAKE`` takes its database from ``PGDATABASE``, so each test lake gets a database of its
own. Every one lives on a ``postgres:19`` container started once a session (Docker must be up), with
every ``PG*`` variable pointed at it for the session: the compose Postgres and its lake, which
``.env`` points libpq at, are never reached. Nothing is dropped: the databases go with the
container at session end.
"""

import os
import secrets
from collections.abc import Callable, Iterator

import duckdb
import pytest
from testcontainers.community.postgres import PostgresContainer


@pytest.fixture(scope="session", autouse=True)
def database() -> Iterator[Callable[[str], str]]:
    """``database(template)``: the name of a new database copied from ``template``.

    ``template`` is Postgres's empty ``template1``, or a database no connection is open on. Autouse,
    so the container is up and libpq points at it before any other fixture runs, and no test or
    session fixture can reach another Postgres: ``PGDATABASE`` names a database that does not exist,
    so ``duckdata.LAKE`` fails to attach unless the test asks for ``catalog``. Durability is off
    (fsync, full-page writes, synchronous commit) and the data directory is on tmpfs, as nothing on
    the container outlives the session.
    """
    with (
        PostgresContainer("postgres:19", password=secrets.token_hex(16), driver=None)
        .with_command("-c fsync=off -c full_page_writes=off -c synchronous_commit=off")
        .with_tmpfs_mount("/var/lib/postgresql") as postgres,
        pytest.MonkeyPatch.context() as m,
    ):
        for name in [name for name in os.environ if name.startswith("PG")]:
            m.delenv(name)
        for name, value in {
            "PGHOST": postgres.get_container_host_ip(),
            "PGPORT": str(postgres.get_exposed_port(5432)),
            "PGUSER": postgres.username,
            "PGPASSWORD": postgres.password,
            "PGDATABASE": "no_lake_here",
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
def template() -> str:
    """The database ``catalog`` copies: empty here, a package's hatched lake where overridden."""
    return "template1"


@pytest.fixture
def catalog(monkeypatch: pytest.MonkeyPatch, database: Callable[[str], str], template: str) -> str:
    """A database of the test's own, a copy of ``template``, with ``PGDATABASE`` naming it."""
    name: str = database(template)
    monkeypatch.setenv("PGDATABASE", name)
    return name
