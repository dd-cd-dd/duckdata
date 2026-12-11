"""Lake tables as polars frames: ``read`` in, ``replace`` out, DuckDB as the IO between them.

DuckDB reads the lake (it applies DuckLake's snapshots, delete files, inlined rows and column
mapping, which ``pl.scan_parquet`` over the data files would not) and hands the rows over as an
Arrow C stream, which polars reads without pyarrow (``relation.pl()``, lazy or not, needs
pyarrow). ``read`` pushes the projection and the row filter into DuckDB's scan of the lake, so
only the cells a build uses cross; everything after is polars. ``replace`` streams a frame back
and swaps it for the rows it supersedes, in one transaction; ``compact`` then merges the small
files of a table whose layout (``incubator/V24``) wants one file across periods.

Memory, measured on the lake (2026-11-12, read-only): ``data_1_alldata``'s 6,023,970 rows x 7
columns read in 0.5 s into a 317 MB frame at a peak RSS of 0.96 GB, 2.0 GB with ``series``'s
6 columns beside it; a year of metro rows from a workbook (150,023 rows) peaks at 0.23 GB. The
rows are materialised, not batched: every build joins or groups them whole anyway.
"""

from collections.abc import Sequence
from typing import Literal, NamedTuple

import duckdb
import polars as pl

from duckdata import transaction


class DataTable(NamedTuple):
    """A table of ``lake.data`` as the polars builds write it."""

    name: str
    """Qualified: ``lake.data.bls.oews.state``."""
    schema: pl.Schema
    """Exact, order included: what the migration declares and a build returns."""
    key: tuple[str, ...]
    """Its unique key: a build merges and sorts by it and, DuckLake having no UNIQUE, the checks
    assert it."""


def refuse(target: str, check: str, invariant: str, offending: pl.LazyFrame) -> None:
    """``AssertionError`` naming ``check`` and up to five ``offending`` rows, if there is any."""
    sample: pl.DataFrame = offending.head(5).collect()
    assert sample.is_empty(), (  # noqa: S101
        f"{target} failed check {check}: {invariant} Offending rows (up to 5):\n"
        f"{sample.write_ndjson()}"
    )


def verified(
    con: duckdb.DuckDBPyConnection,
    table: str,
    schema: pl.Schema,
    *,
    version: int | Literal["latest"] = "latest",
) -> duckdb.DuckDBPyRelation:
    """``table`` as a relation; ``ValueError`` unless its schema, order included, is ``schema``.

    Only the catalog is read. ``version`` is the lake snapshot (``snapshot``) the relation reads
    ``table`` at, its latest unless given. ``con`` must come from ``duckdata.open_lake``: its UTC
    session is what makes ``timestamptz`` columns (the lineage stamps) read as
    ``Datetime("us", "UTC")``. ``duckdb.CatalogException`` for a table that does not exist.
    """
    relation: duckdb.DuckDBPyRelation = (
        con.table(table)
        if version == "latest"
        else con.sql(f"from {table} at (version => {version:d})")
    )
    got: pl.Schema = pl.DataFrame(relation.limit(0)).schema
    if got != schema:
        unexpected: dict[str, pl.DataType] = {c: d for c, d in got.items() if schema.get(c) != d}
        missing: dict[str, pl.DataType] = {c: d for c, d in schema.items() if got.get(c) != d}
        raise ValueError(
            f"{table} has drifted from its expected schema: it has {unexpected} "
            f"where it should have {missing}, columns in order {got.names()}"
        )
    return relation


def read(
    con: duckdb.DuckDBPyConnection,
    table: str,
    schema: pl.Schema,
    *,
    columns: Sequence[str],
    where: str = "true",
    version: int | Literal["latest"] = "latest",
    rowid: str | None = None,
) -> pl.LazyFrame:
    """The ``columns`` of the rows of ``table`` that pass ``where``, as a lazy polars frame.

    ``table`` must have exactly ``schema`` (``verified``), and the frame has its dtypes, in the
    order of ``columns``. ``where`` is a DuckDB SQL predicate over the table's columns: it and
    the projection run inside DuckDB's scan of the lake (its plan shows both on the ``Ducklake
    Scan``), so the rows are read once, here, and what is returned is lazy over them in memory.
    Write ``where`` from literals only, never from input. ``version`` reads ``table`` at that lake
    snapshot (``snapshot``), so that several reads see one state of the lake whatever another
    process commits between them. ``rowid`` names a first ``Int64`` column holding each row's
    DuckLake ``rowid`` (the same for a stored row at every snapshot, new when the row is written
    again), which ``where`` may test under that name: a range on it is pushed into the scan too.
    ``ValueError`` for a column ``schema`` does not hold.
    """
    relation: duckdb.DuckDBPyRelation = verified(con, table, schema, version=version)
    if unknown := [c for c in columns if c not in schema]:
        raise ValueError(f"{table} has no column {unknown}")
    if rowid is not None:  # a virtual column: only a select names it, `from` does not carry it
        at: str = "" if version == "latest" else f" at (version => {version:d})"
        relation = con.sql(f"select rowid as {rowid}, * from {table}{at}")  # noqa: S608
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
    table: str,
    schema: pl.Schema,
    rows: pl.DataFrame,
    *,
    where: str = "true",
    parameters: Sequence[int] = (),
) -> int:
    """Delete the rows of ``table`` that pass ``where``, insert ``rows``; return their count.

    One transaction, so a failure keeps the previous rows: ``ValueError`` when ``table`` or
    ``rows`` does not have exactly ``schema``, when ``rows`` is empty (an aborted fetch must not
    empty a table), when DuckDB inserted another number of rows than ``rows`` holds (an Arrow
    stream is read once, so a short one would otherwise commit) or when, after the insert,
    ``table`` holds another number of rows passing ``where`` than ``rows`` holds (a row that
    does not pass ``where``, such as another year's, would otherwise land beside rows it never
    deleted); ``duckdb.ConstraintException`` for a null in a ``not null`` column. ``where`` takes
    ``parameters`` for its ``?``; write it from literals only, never from input.
    """
    verified(con, table, schema)
    if rows.schema != schema:
        unexpected: dict[str, pl.DataType] = {
            c: d for c, d in rows.schema.items() if schema.get(c) != d
        }
        raise ValueError(
            f"{table}: the rows to write have drifted from its schema: they have {unexpected}, "
            f"columns in order {rows.columns}"
        )
    if rows.is_empty():
        raise ValueError(f"{table}: nothing to write")
    # registered as batches, not as the frame: DuckDB reads a polars frame through pyarrow
    con.register("dd_clean_rows", rows.lazy().collect_batches(lazy=True))
    try:
        with transaction(con):
            con.execute(f"delete from {table} where {where}", list(parameters))  # noqa: S608
            wrote: list[tuple[object, ...]] = con.execute(
                f"insert into {table} by name from dd_clean_rows"
            ).fetchall()
            if wrote != [(len(rows),)]:
                raise ValueError(
                    f"{table}: the lake wrote {wrote}, the build holds {len(rows)} rows"
                )
            held: list[tuple[object, ...]] = con.execute(
                f"select count(*) from {table} where {where}",  # noqa: S608
                list(parameters),
            ).fetchall()
            if held != [(len(rows),)]:
                raise ValueError(
                    f"{table}: after the write, {held} rows pass `{where}` with "
                    f"{list(parameters)}, the build holds {len(rows)}: it holds rows that do not"
                )
    finally:
        con.unregister("dd_clean_rows")
    return len(rows)


def compact(con: duckdb.DuckDBPyConnection, table: str) -> int:
    """Merge ``table``'s files into as few as fit its ``target_file_size``; return files replaced.

    For a table each build writes as small files per period (and per partition value) that read
    better merged: ``incubator/V24`` names them. ``ducklake_rewrite_data_files`` first rewrites
    every file with a deleted row (a period rebuilt out of a merged file, an ``update`` of
    ``preliminary``), as ``ducklake_merge_adjacent_files`` skips such files; then merges until a
    pass merges nothing. A merged file is sorted by the table's ``sorted by``, so one written as
    interleaved runs by a many-threaded partitioned insert comes out as one run. Each call commits
    on its own, and the rows never change: a failure leaves the table as it was or partly merged.
    ``ValueError`` for a name not under ``lake.`` or a merge that does not settle in 10 passes.
    """
    match table.split("."):
        case ["lake", *schema, leaf] if schema:
            at: list[str] = [leaf, ".".join(schema)]
        case _:
            raise ValueError(f"{table} is not a qualified lake table")
    replaced: int = 0
    calls: list[str] = [
        "call ducklake_rewrite_data_files('lake', ?, schema => ?, delete_threshold => 0)",
        *["call ducklake_merge_adjacent_files('lake', ?, schema => ?)"] * 10,
    ]
    for n, call in enumerate(calls):
        done: list[tuple[object, ...]] = con.execute(call, at).fetchall()
        if n and not done:
            return replaced
        for row in done:  # (schema, table, files processed, files created) per partition value
            match row:
                case (_, _, int() as processed, int()):
                    replaced += processed
                case other:
                    raise ValueError(f"{table}: {call} returned {other}")
    raise ValueError(f"{table}: ducklake_merge_adjacent_files still merged after 10 passes")
