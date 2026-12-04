"""Postgres catalogs for the tests' lakes.

``duckdata.LAKE`` takes its database from ``PGDATABASE``, so each test lake gets a database of its
own on the compose Postgres, which must be up with ``.env`` loaded (``just test``, or
``uv run --env-file .env pytest``).
"""

import secrets
from collections.abc import Callable, Generator, Iterator
from contextlib import AbstractContextManager, contextmanager

import duckdb
import pytest


@pytest.fixture(scope="session")
def database() -> Callable[[str], AbstractContextManager[str]]:
    """``with database(template) as name``: a new database copied from ``template``, then dropped.

    ``template`` is Postgres's empty ``template1``, or a database no connection is open on.
    """

    @contextmanager
    def _database(template: str) -> Generator[str]:
        name = f"test_{secrets.token_hex(8)}"
        with duckdb.connect() as con:
            con.execute("attach 'dbname=postgres' as pg (type postgres)")
            con.execute(
                "call postgres_execute('pg', ?, use_transaction=false)",
                [f"create database {name} template {template}"],
            )
            try:
                yield name
            finally:
                con.execute(
                    "call postgres_execute('pg', ?, use_transaction=false)",
                    [f"drop database {name} with (force)"],
                )

    return _database


@pytest.fixture(scope="session")
def template() -> str:
    """The database ``catalog`` copies: empty here, a package's hatched lake where overridden."""
    return "template1"


@pytest.fixture(autouse=True)
def no_lake(monkeypatch: pytest.MonkeyPatch) -> None:
    """No test reaches the developer's lake: ``PGDATABASE`` names a database that does not exist.

    ``duckdata.LAKE`` therefore fails to attach unless the test asks for ``catalog``.
    """
    monkeypatch.setenv("PGDATABASE", "no_lake_here")


@pytest.fixture
def catalog(
    monkeypatch: pytest.MonkeyPatch,
    database: Callable[[str], AbstractContextManager[str]],
    template: str,
) -> Iterator[str]:
    """A database of the test's own, a copy of ``template``, with ``PGDATABASE`` naming it."""
    with database(template) as name:
        monkeypatch.setenv("PGDATABASE", name)
        yield name
