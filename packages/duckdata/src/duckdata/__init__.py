"""What every duckdata package shares that is not extraction, cleaning or analysis: the lake.

``LAKE`` is where the lake is, ``open_lake`` a connection with it attached as ``lake`` and
``transaction`` an explicit transaction on that connection. Every table lives at
``lake.<layer>.<source>.<dataset>.<table>`` (``Layer``, ``DataSet``): ``table`` spells that path
and ``tables`` lists one schema's tables, the only catalog query in the workspace's source but
``dd_flock``'s (which publishes the whole lake and compares it with the published copy).
``LINEAGE`` names the three lineage columns every raw and data table ends with
(``EFFECTIVE_DATE``, ``AS_AT_DATE``, ``SOURCED_AT``): this module is the only place that spells
those strings. Nothing else in
the workspace spells the target or calls ``attach`` on the lake itself, except ``incubate``: it is
data-agnostic and reads the target from the repo's ``incubator`` module, whose
``lake_database()`` must return exactly ``LAKE`` (``incubate`` does not depend on this package).

The ``data_path`` (``duckdata/``) that ``incubate init`` records in the target is relative to the
working directory, so run from the repo root; tests ``chdir`` into a temporary directory holding a
hatched ``duckdata/`` with ``PGDATABASE`` naming a database of their own, or pass their own
``target``.
"""

from collections.abc import Generator
from contextlib import contextmanager
from typing import Final, Literal

import duckdb

LAKE: Final = "ducklake:postgres:"
"""The DuckDB ``ATTACH`` target of the lake: a DuckLake over the Postgres catalog, its connection
details read by libpq from the service file that ``PGSERVICEFILE`` and ``PGSERVICE`` of ``.env``
name. ``incubator.lake_database()`` must return the same string."""

EFFECTIVE_DATE: Final = "dd_effective_date"
"""``date``, never null: the first day of the month the source schedules the row's first release
in (reference period + the dataset's documented lag); the UTC date of ``dd_as_at_date`` for a row
with no period; a FRED observation's own date, FRED's sources sharing no lag; in ``raw.ukec.pef``
the London date of the row's ``PublishedDate``, else of its report or reporting period's end, and a
registration's approval date. Nominal: a late release or a revision never moves it, except a
``PublishedDate`` the Electoral Commission restamps."""
AS_AT_DATE: Final = "dd_as_at_date"
"""``timestamptz``, never null: the server's ``Last-Modified`` of the file that delivered the row,
except in ``data.fred.series.observations``: the value's ALFRED vintage at 00:00 America/Chicago,
or FRED's ``Last-Modified`` where ALFRED holds none (``as_at_basis``); in
``data.fred.series.series`` the max of its series' observations; in ``data.fred.series._sources``
the later of the two files it joins, the catalog's ``release_series`` and ``source_releases``
pages; in ``raw.ukec.pef``, whose source sends no ``Last-Modified``, the response's ``Date``, the
time of the download.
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

type Layer = Literal["raw", "data"]
"""The first level of the lake: ``raw`` holds each source file as published, ``data`` the friendly
tables built from it."""
type DataSet = Literal[
    "bls.oews",
    "bls.ces",
    "bls.sae",
    "bls.qcew",
    "fanniemae.sflp",
    "ffiec.hmda",
    "fred.catalog",
    "fred.series",
    "ukec.pef",
    "orcl.rcl",
]
"""``<source>.<dataset>`` as one literal, so an invalid pair cannot be spelled."""


def table(layer: Layer, dataset: DataSet, name: str) -> str:
    """``lake.<layer>.<source>.<dataset>.<name>``: ``table("raw", "bls.oews", "series")``."""
    return f"lake.{layer}.{dataset}.{name}"


def tables(con: duckdb.DuckDBPyConnection, layer: Layer, dataset: DataSet) -> list[str]:
    """The table names in ``lake.<layer>.<dataset>``, sorted.

    DuckDB's catalog functions name only a schema's leaf and its immediate parent, so
    ``raw.bls.oews`` and ``data.bls.oews`` look alike there: the full path is rebuilt by walking
    ``parent_schema_oid`` from the lake's root schemas.

    Parameters
    ----------
    con
        A connection from ``open_lake``.
    layer, dataset
        The schema, as in ``table``.

    Returns
    -------
    list[str]
        The bare table names; empty for a schema holding no table.

    Raises
    ------
    duckdb.CatalogException
        The schema does not exist: the lake is not migrated.
    """
    path = f"{layer}.{dataset}"
    found: list[tuple[str | None]] = con.execute(
        """
        with recursive s(oid, path) as (
            select oid, schema_name from duckdb_schemas()
            where database_name = 'lake' and parent_schema_oid is null
            union all
            select c.oid, s.path || '.' || c.schema_name
            from duckdb_schemas() c join s on c.parent_schema_oid = s.oid
            where c.database_name = 'lake'
        )
        select t.table_name
        from s left join duckdb_tables() t on t.schema_oid = s.oid and t.database_name = 'lake'
        where s.path = ?
        order by all
        """,
        [path],
    ).fetchall()
    if not found:
        raise duckdb.CatalogException(
            f"no schema lake.{path}: the lake is not migrated, run `incubate migrate`"
        )
    return [name for (name,) in found if name is not None]


@contextmanager
def open_lake(
    mode: Literal["read", "write"] = "read", *, target: str = LAKE
) -> Generator[duckdb.DuckDBPyConnection]:
    """A fresh in-memory DuckDB connection with the lake attached as ``lake``, closed on exit.

    ``lake`` is fixed, not a parameter: ``incubator/egg.sql`` and every migration spell
    ``lake.<layer>.<source>.<dataset>.<table>`` too.

    The session time zone is ``UTC``, so ``timestamp with time zone`` columns read back as
    ``Datetime("us", "UTC")`` whatever the machine's zone. Closing the connection rolls back any
    transaction still open on it. A lake that was never hatched fails here with a ``duckdb.Error``.

    ``ducklake_max_retry_count`` is 100 on every connection, not DuckLake's 10: concurrent writers
    of different tables contend on the catalog, and on the SQLite catalog the lake first had, 10
    retries now and then lost a commit.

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
        The connection, the lake's tables at ``lake.<layer>.<source>.<dataset>.<table>``.
    """
    with duckdb.connect(config={"TimeZone": "UTC"}) as con:
        con.execute(f"attach ? as lake (read_only {mode == 'read'})", [target])
        con.execute("set ducklake_max_retry_count = 100")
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
