"""What every duckdata package shares that is not extraction, cleaning or analysis: the lake.

``LAKE`` is where the lake is, ``open_lake`` a connection with it attached as ``lake`` and
``transaction`` an explicit transaction on that connection. ``LINEAGE`` names the three lineage
columns every raw and data table ends with (``EFFECTIVE_DATE``, ``AS_AT_DATE``, ``SOURCED_AT``):
this module is the only place that spells those strings. Nothing else in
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

EFFECTIVE_DATE: Final = "dd_effective_date"
"""``date``, never null: the first day of the month the source schedules the row's first release
in (reference period + the dataset's documented lag); the UTC date of ``dd_as_at_date`` for a row
with no period. Nominal: a late release or a revision never moves it."""
AS_AT_DATE: Final = "dd_as_at_date"
"""``timestamptz``, never null: the server's ``Last-Modified`` of the file that delivered the row.
An upper bound on when the row last changed, not a per-row revision date: sources restamp files
whose content did not change (BLS re-posts every older OEWS workbook at each release, so 2011 data
reads as modified in 2026). A timestamp despite its name: change detection compares it for
equality, to the second, and a ``date`` would miss a same-day re-upload."""
SOURCED_AT: Final = "dd_sourced_at"
"""``timestamptz``, never null: the start of the run that downloaded the row, whole UTC seconds,
the stamp of that run's cache directory. A file skipped as unchanged keeps the stamp of the run
that did download it; a clean table carries it from its raw rows, never the build's own clock."""
LINEAGE: Final = (EFFECTIVE_DATE, AS_AT_DATE, SOURCED_AT)
"""The last three columns of every raw and data table, in this order."""


@contextmanager
def open_lake(
    mode: Literal["read", "write"] = "read", *, target: str = LAKE
) -> Generator[duckdb.DuckDBPyConnection]:
    """A fresh in-memory DuckDB connection with the lake attached as ``lake``, closed on exit.

    ``lake`` is fixed, not a parameter: ``incubator/egg.sql`` and every migration spell
    ``lake.<schema>.<table>`` too.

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
        con.execute(f"attach ? as lake (read_only {mode == 'read'})", [target])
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
