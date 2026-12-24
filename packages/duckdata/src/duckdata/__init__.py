"""What every duckdata package shares that is not extraction, cleaning or analysis: the lake.

``LAKE`` is where the lake is, ``open_lake`` a connection with it attached as ``lake`` and
``transaction`` an explicit transaction on that connection. Every table lives at
``lake.<layer>.<source>.<dataset>.<table>`` (``Layer``, ``DataSet``): ``table`` spells that path
and ``tables`` lists one schema's tables, the only catalog query in the workspace's source but
``dd_flock``'s (which publishes the whole lake and compares it with the published copy).
``LINEAGE`` names the three lineage columns every raw and data table ends with
(``EFFECTIVE_DATE``, ``AS_AT_DATE``, ``SOURCED_AT``): this module is the only place that spells
those strings. A raw table can hold several uploads of one source file: ``file_key`` says which
columns tell its files apart and ``current`` is the one rule for reading the current upload of each;
``exclusive`` keeps two landings in one table from committing at once. Nothing else in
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


def file_key(name: str) -> tuple[str, ...] | None:
    """The columns that tell the source files apart in the lake table ``name``, if it has vintages.

    A raw table with vintages holds every upload of each of its files that a fetch landed: a sink
    inserts a file whose ``Last-Modified`` is new beside the copies already held, and skips one the
    lake holds an upload of, so nothing is deleted. Its rows of one file are those that agree on
    this key; a landing is that file's rows of one ``dd_sourced_at``. ``current`` reads one landing
    per file.

    - ``()``: one table per file, every BLS ``time.series`` file and OEWS workbook.
    - ``("filename", "year", "qtr")``: the QCEW single files, so that a quarter
      (``dd-scrape bls fetch --quarter``) can be landed on its own; ``year`` is the file's year on
      every row, there so that a read of one period can narrow ``current`` without naming the file.
    - ``("filename",)``: the QCEW title files, HMDA, Fannie Mae SFLP.
    - ``("id",)`` (``raw.fred.series.series``), ``("series_id",)`` (``release``, ``tags``): one
      file is what one pull fetched about one series.

    ``None``: every row is current. A data table; ``raw.fred.series.observations``, which keeps
    every value it was ever served under a rule of its own (``dd_scrape.fred.series.land``); and
    the raw tables a landing still replaces whole, ``raw.fred.catalog``, ``raw.ukec.pef`` and
    ``raw.orcl.rcl``, whose sources state no change date to skip an unchanged file by. A
    ``ValueError`` for any other name, so a raw table added later must be placed here.
    """
    match name.split("."):
        case ["lake", "raw", "bls", "oews" | "ces" | "sae", _]:
            return ()
        case ["lake", "raw", "bls", "qcew", "qtrly_singlefile" | "annual_singlefile"]:
            return ("filename", "year", "qtr")
        case (
            ["lake", "raw", "bls", "qcew", _]
            | ["lake", "raw", "ffiec", "hmda", _]
            | ["lake", "raw", "fanniemae", "sflp", _]
        ):
            return ("filename",)
        case ["lake", "raw", "fred", "series", "series"]:
            return ("id",)
        case ["lake", "raw", "fred", "series", "release" | "tags"]:
            return ("series_id",)
        case (
            ["lake", "data", _, _, _]
            | ["lake", "raw", "fred", "series", "observations"]
            | ["lake", "raw", "fred", "catalog", _]
            | ["lake", "raw", "ukec", "pef", _]
            | ["lake", "raw", "orcl", "rcl", _]
        ):
            return None
        case _:
            raise ValueError(f"{name}: not a lake table whose vintages are known")


def current(
    name: str, /, *, version: int | Literal["latest"] = "latest", **files: str | int
) -> str:
    """A DuckDB predicate on the lake table ``name``: its row is of a current landing.

    Of each file (``file_key``), the current landing is the one with the latest ``dd_as_at_date``,
    ties broken by the latest ``dd_sourced_at``: ``arg_max(dd_sourced_at, (dd_as_at_date,
    dd_sourced_at))`` over the file's landings, a landing's ``dd_as_at_date`` being the latest of
    its rows' (one value but where a file came in several responses). A tie is a ``--force``
    landing of an upload the lake held already. One landing per file, so no row of a file is read
    twice: a sink never lands one file twice in one run, nor beside another landing in the table
    committing at once (``exclusive``). ``"true"`` for a table without vintages.

    AND it into the ``where`` of a query of ``name`` alone (``from <name> at (version => n) where
    ...``): its columns are unqualified, so an alias is fine but a join is not. It reads ``name``
    again in a subquery, at ``version`` (the lake snapshot of the outer query, ``"latest"`` or a
    snapshot id), so it costs one scan of the key and lineage columns. ``files`` narrows both the
    rows and that scan to the files whose key columns equal the values given, written as SQL
    literals (``filename="hmda.snapshot_2024_lar"``; ``year=2025, qtr="1"``): only a key column
    narrows correctly, as any other filter could hide a later landing of the file, so another
    column is a ``ValueError``, as is any ``files`` for a table without vintages.
    """
    key: tuple[str, ...] | None = file_key(name)
    if key is None:
        if files:
            raise ValueError(f"{name} has no vintages: {sorted(files)} narrow nothing")
        return "true"
    if stray := sorted(set(files) - set(key)):
        raise ValueError(f"{name}: {stray} are not of its file key {key}")
    at: str = "" if version == "latest" else f" at (version => {version:d})"
    scope: str = (
        " and ".join(
            f"{column} = {value:d}"
            if isinstance(value, int)
            else f"{column} = '{value.replace("'", "''")}'"
            for column, value in files.items()
        )
        or "true"
    )
    keyed: str = "".join(f"{column}, " for column in key)
    return (  # name is a table file_key knows, the values quoted above
        f"({scope} and ({keyed}{SOURCED_AT}) in (select {keyed}"  # noqa: S608
        f"arg_max({SOURCED_AT}, ({AS_AT_DATE}, {SOURCED_AT})) from (select {keyed}{SOURCED_AT}, "
        f"max({AS_AT_DATE}) as {AS_AT_DATE} from {name}{at} where {scope} group by all) "
        "group by all))"
    )


def exclusive(con: duckdb.DuckDBPyConnection, name: str) -> None:
    """Make the transaction open on ``con`` fail its commit if another writes ``name`` meanwhile.

    DuckLake lets two transactions that only insert into one table both commit, whatever they
    read first, so two sinks that each found a file's upload missing in their own transaction
    would both land it: two landings of one upload, or, from two processes started in the same
    second, two that ``current`` reads as one. A ``delete`` makes DuckLake check, at commit, that
    nothing was inserted into the table since the transaction began, and one that deletes nothing
    does (``where false``): it writes no delete file and leaves no trace in the snapshot. So a
    sink that appends to a table with vintages calls this in the transaction of its landing,
    before looking up what the table holds: a landing that committed before the transaction
    began is in what it reads, and one that commits after it began fails this commit with a
    ``duckdb.TransactionException``, nothing written. Two such writers of one table, of one file
    or not, cannot both commit; rerun the one that failed. ``name`` must exist and is put into
    SQL as is: a table the caller names from constants.
    """
    con.execute(f"delete from {name} where false")  # noqa: S608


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

    A dataset's writer uses ``dd_flock.staging.transaction``: this, unless staging is on.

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
