"""Lake tables as polars frames: ``read`` in, ``replace`` out, DuckDB as the IO between them.

DuckDB reads the lake (it applies DuckLake's snapshots, delete files, inlined rows and column
mapping, which ``pl.scan_parquet`` over the data files would not) and hands the rows over as an
Arrow C stream, which polars reads without pyarrow (``relation.pl()``, lazy or not, needs
pyarrow). ``read`` pushes the projection and the row filter into DuckDB's scan of the lake, so
only the cells a build uses cross; everything after is polars. A raw table is read at the current
landing of each of its units (``duckdata.current``), the same rule in every build.
``replace`` streams a frame back and swaps it for the rows it supersedes, in one transaction.

Memory, measured on the lake (2026-11-12, read-only): ``data_1_alldata``'s 6,023,970 rows x 7
columns read in 0.5 s into a 317 MB frame at a peak RSS of 0.96 GB, 2.0 GB with ``series``'s
6 columns beside it; a year of metro rows from a workbook (150,023 rows) peaks at 0.23 GB. The
rows are materialised, not batched: every build joins or groups them whole anyway.
"""

from collections.abc import Mapping, Sequence
from typing import Final, Literal

import duckdb
import polars as pl
from loguru import logger

from dd_clean._lake import Declared, verified
from dd_flock.staging import transaction
from duckdata import current


class CheckError(AssertionError):
    """A failed check: ``check`` is its name, the message what it found."""

    def __init__(self, check: str, message: str) -> None:
        super().__init__(message)
        self.check: Final = check


def refuse(
    target: str,
    check: str,
    invariant: str,
    offending: pl.LazyFrame,
    *,
    raises: type[CheckError] = CheckError,
) -> None:
    """``CheckError`` naming ``check`` and up to five ``offending`` rows, if there is any."""
    sample: pl.DataFrame = offending.head(5).collect()
    if not sample.is_empty():
        raise raises(
            check,
            f"{target} failed check {check}: {invariant} Offending rows (up to 5):\n"
            f"{sample.write_ndjson()}",
        )


def warn(target: str, check: str, expected: str, odd: pl.LazyFrame) -> None:
    """Log up to five ``odd`` rows, if there is any: what the source may do and the tables bear."""
    sample: pl.DataFrame = odd.head(5).collect()
    if not sample.is_empty():
        logger.warning(
            f"{target}, {check}: {expected} Not so, of the rows (up to 5):\n{sample.write_ndjson()}"
        )


def unique_key(
    target: str,
    key: Sequence[str],
    built: pl.LazyFrame,
    why: str = "",
    *,
    check: str = "unique_key",
) -> None:
    """``refuse`` keys that ``built`` has more than one row of; ``why`` ends the message."""
    refuse(
        target,
        check,
        f"one row per {key}{why}.",
        built.group_by(key).agg(rows=pl.len()).filter(pl.col("rows") > 1).sort(key),
    )


def read(
    con: duckdb.DuckDBPyConnection,
    table: Declared,
    *,
    columns: Sequence[str],
    where: str = "true",
    version: int | Literal["latest"] = "latest",
    files: Mapping[str, str] = frozendict(),
    rowid: str | None = None,
) -> pl.LazyFrame:
    """The ``columns`` of the current rows of ``table`` that pass ``where``, as a lazy polars frame.

    ``table``, ``version`` and ``files`` are as for ``verified``. ``files`` also narrows the scan
    that picks the landing, which a ``where`` cannot: ``{"filename": "hmda.snapshot_2024_lar"}``.
    ``where`` is a DuckDB SQL predicate over the table's columns: it, ``files`` and the projection
    run inside DuckDB's scan of the lake (its plan shows them on the ``Ducklake Scan``), so the
    rows are read once, here, and what is returned is lazy over them in memory. Write ``where``
    from literals only, never from input. ``rowid`` names a first ``Int64`` column holding each
    row's DuckLake ``rowid`` (the same for a stored row at every snapshot, new when the row is
    written again), which ``where`` may test under that name: a range on it is pushed into the scan
    too.
    ``ValueError`` for a column the table's schema does not hold, or a ``files`` key that is not
    of the table's unit key.
    """
    relation: duckdb.DuckDBPyRelation = verified(con, table, version=version, files=files)
    if unknown := [c for c in columns if c not in table.schema]:
        raise ValueError(f"{table.name} has no column {unknown}")
    if rowid is not None:  # a virtual column: only a select names it, `from` does not carry it
        relation = con.sql(
            f"select rowid as {rowid}, * from {current(table.name, version=version, **files)}"  # noqa: S608
        )
    return pl.DataFrame(
        relation.filter(where).select(
            *(duckdb.ColumnExpression(c) for c in ([rowid] if rowid else []) + list(columns))
        )
    ).lazy()


def snapshot(con: duckdb.DuckDBPyConnection) -> int:
    """The id of the lake's latest snapshot, for ``read(..., version=)`` to pin reads to."""
    match con.sql("select id from lake.current_snapshot()").fetchall():
        case [(int() as version,)]:
            return version
        case other:
            raise ValueError(f"lake.current_snapshot() returned {other}")


def replace(
    con: duckdb.DuckDBPyConnection,
    table: Declared,
    rows: pl.DataFrame,
    *,
    where: str = "true",
) -> int:
    """Delete the rows of ``table`` that pass ``where``, insert ``rows``; return their count.

    One transaction, so a failure keeps the previous rows: ``ValueError`` when ``table`` or
    ``rows`` does not have exactly the table's schema, when ``rows`` is empty (an aborted scrape
    must not empty a table), when DuckDB inserted another number of rows than ``rows`` holds (an
    Arrow stream is read once, so a short one would otherwise commit) or when, after the insert,
    ``table`` holds another number of rows passing ``where`` than ``rows`` holds (a row that does
    not pass ``where``, such as another year's, would otherwise land beside rows it never
    deleted); ``duckdb.ConstraintException`` for a null in a ``not null`` column. Write ``where``
    from literals and ints of our own, never from input.
    """
    replace_together(con, [(table, rows)], where=where)
    return len(rows)


def replace_together(
    con: duckdb.DuckDBPyConnection,
    staged: Sequence[tuple[Declared, pl.DataFrame]],
    *,
    where: str = "true",
    may_be_empty: bool = False,
) -> None:
    """``replace`` each table of ``staged`` by the rows beside it, all in one transaction or none.

    For tables that must change as one, as those of ``lake.data.orcl.rcl`` that share an id of our
    own making. What ``replace`` refuses of one table is refused of all, but a table
    with nothing to write only unless ``may_be_empty``.
    """
    for table, rows in staged:
        schema: pl.Schema = table.schema.to_polars()
        verified(con, table)
        if rows.schema != schema:
            unexpected: dict[str, pl.DataType] = {
                c: d for c, d in rows.schema.items() if schema.get(c) != d
            }
            raise ValueError(
                f"{table.name}: the rows to write have drifted from its schema: they have "
                f"{unexpected}, columns in order {rows.columns}"
            )
        if rows.is_empty() and not may_be_empty:
            raise ValueError(f"{table.name}: nothing to write")
    # registered before the transaction, as an aborted one cannot unregister; and as batches, not as
    # the frame: DuckDB reads a polars frame through pyarrow
    views: list[str] = [f"dd_clean_rows_{n}" for n in range(len(staged))]
    for view, (_, rows) in zip(views, staged, strict=True):
        con.register(view, rows.lazy().collect_batches(lazy=True))
    try:
        with transaction(con):
            for view, (table, rows) in zip(views, staged, strict=True):
                con.execute(f"delete from {table.name} where {where}")  # noqa: S608
                wrote: list[tuple[object, ...]] = con.execute(
                    f"insert into {table.name} by name from {view}"
                ).fetchall()
                if wrote != [(len(rows),)]:
                    raise ValueError(
                        f"{table.name}: the lake wrote {wrote}, the build holds {len(rows)} rows"
                    )
                held: list[tuple[object, ...]] = con.execute(
                    f"select count(*) from {table.name} where {where}"  # noqa: S608
                ).fetchall()
                if held != [(len(rows),)]:
                    raise ValueError(
                        f"{table.name}: after the write, {held} rows pass `{where}`, the "
                        f"build holds {len(rows)}: it holds rows that do not"
                    )
    finally:
        for view in views:
            con.unregister(view)
