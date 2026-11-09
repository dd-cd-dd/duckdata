"""What every duckdata package shares that is not extraction, cleaning or analysis: the lake.

``LAKE`` is where the lake is, ``ALIAS`` the name it is attached under, ``open_lake`` a connection
with it attached and ``transaction`` an explicit transaction on that connection. Nothing else in
the workspace spells the target or calls ``attach`` on the lake itself, except ``incubate``: it is
data-agnostic and reads the target from the repo's ``incubator`` module, whose
``lake_database()`` must return exactly ``LAKE`` (``incubate`` does not depend on this package).

The target is relative to the working directory, as is the ``data_path`` (``duckdata/``) that
``incubate init`` records in it, so run from the repo root; tests ``chdir`` into a temporary
directory holding a hatched ``duckdata/``, or pass their own ``target``.
"""

from collections.abc import Generator
from contextlib import contextmanager
from typing import Final, Literal

import duckdb

LAKE: Final = "ducklake:sqlite:duckdata/catalog.sqlite"
"""The DuckDB ``ATTACH`` target of the lake: a DuckLake over a SQLite catalog in ``./duckdata/``.
``incubator.lake_database()`` must return the same string."""
ALIAS: Final = "lake"
"""The name ``open_lake`` attaches the lake under: its tables are ``lake.<schema>.<table>``, as in
the migrations ``incubate`` runs."""


@contextmanager
def open_lake(
    mode: Literal["read", "write"] = "read", *, target: str = LAKE
) -> Generator[duckdb.DuckDBPyConnection]:
    """A fresh in-memory DuckDB connection with the lake attached as ``lake``, closed on exit.

    The session time zone is ``UTC``, so ``timestamp with time zone`` columns read back as
    ``Datetime("us", "UTC")`` whatever the machine's zone. Closing the connection rolls back any
    transaction still open on it. A lake that was never hatched fails here with a ``duckdb.Error``.

    Parameters
    ----------
    mode
        ``"read"`` attaches the lake ``read_only``, so any write on the connection raises
        ``duckdb.Error``; ``"write"`` attaches it writable.
    target
        The ``ATTACH`` target, ``LAKE`` unless a caller (a test) points elsewhere.

    Yields
    ------
    duckdb.DuckDBPyConnection
        The connection, the lake's tables at ``lake.<schema>.<table>``.
    """
    with duckdb.connect(config={"TimeZone": "UTC"}) as con:
        con.execute(f"attach ? as {ALIAS} (read_only {mode == 'read'})", [target])
        yield con


@contextmanager
def transaction(con: duckdb.DuckDBPyConnection) -> Generator[duckdb.DuckDBPyConnection]:
    """``begin`` on ``con``, ``commit`` when the block finishes, ``rollback`` when it raises.

    Every statement in the block lands in the lake as one snapshot, or not at all: raise inside the
    block (a row count that does not match, a cast that fails deep in a registered Arrow stream)
    and nothing it wrote is kept, the exception propagating unchanged. The commit runs outside the
    rollback: a DuckLake commit that fails (another writer won) has already ended the transaction,
    so its ``duckdb.TransactionException`` propagates as is, nothing written.

    Parameters
    ----------
    con
        A connection from ``open_lake("write")`` with no transaction open.

    Yields
    ------
    duckdb.DuckDBPyConnection
        ``con`` itself, inside the transaction.
    """
    con.begin()
    try:
        yield con
    except BaseException:
        con.rollback()
        raise
    con.commit()
