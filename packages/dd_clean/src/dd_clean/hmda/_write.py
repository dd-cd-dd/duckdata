r"""Building and writing ``lake.data.hmda.mortgages``: one table and activity year per transaction.

A year of a loan-grain table does not fit in memory the way the other builds work (collect the
year, check it, ``replace``: 15.6 GB for ``applicants`` of 2023, the smallest year). So the year's
partition is split into bands of ``BAND`` ``rowid``\\s, and a polars IO source yields one built
and checked band at a time, each read on a second, read-only connection with the band pushed into
the lake's scan. The write connection deletes the year and inserts it in one transaction, from
ONE ``insert ... by name`` fed by that stream: several inserts in one transaction kept 0.6-0.9 GB
per 2M-row band until the commit. A check failing inside a band raises through the stream and
rolls the year back. Measured on ``applicants`` 2021, the largest year (26,124,552 records,
38,246,487 rows): 4.3 GB peak RSS, 37 s at ``open_lake``'s defaults
(``docs/knowledge-base/ffiec/hmda/clean_tables.md#build``).

``census_tracts`` reads the same bands but keeps only each band's distinct tract rows (at most
84,136 a year), and ``filers`` (a few thousand TS rows a year) reads its partition whole: both
are checked whole and written with ``dd_clean._polars.replace``.
"""

import re
from collections.abc import Iterator
from typing import Final

import duckdb
import polars as pl
from polars.io.plugins import register_io_source

from dd_clean._polars import read, replace, snapshot, verified
from dd_clean.hmda._checks import band_checks, partition, raw_checks, written_checks
from dd_clean.hmda._tables import (
    LAR,
    LOAN_ID,
    TABLES,
    TS,
    HmdaTable,
    MortgagesTable,
    Source,
    rows,
    tract_rows,
)
from dd_scrape.ffiec.hmda import SCHEMAS
from duckdata import LINEAGE, open_lake, transaction

BAND: Final = 1_000_000
"""``rowid``\\s per band: 27 bands for 2021. Bands of 2M peaked at 5.0 GB on ``applicants`` 2021,
against 4.3 GB (both at ``open_lake``'s defaults)."""
_STREAM: Final = "dd_clean_hmda_rows"
"""The name the band stream is registered under on the write connection."""


def years(con: duckdb.DuckDBPyConnection, name: HmdaTable) -> list[int]:
    r"""The activity years ``name`` can be built for: those raw holds a snapshot file of, in order.

    The snapshot LAR's for a table built from it, the snapshot TS's for ``filers``. Only the
    distinct ``filename``\\s cross from DuckDB.
    """
    source: Source = TABLES[name].source
    found: list[int] = []
    for (filename,) in con.sql(
        f"select distinct filename from {LAR if source == 'lar' else TS} order by all"  # noqa: S608
    ).fetchall():
        if m := re.fullmatch(rf"hmda\.snapshot_([0-9]{{4}})_{source}", str(filename)):
            found.append(int(m.group(1)))
    return found


def _range(con: duckdb.DuckDBPyConnection, year: int, version: int) -> tuple[int, int] | None:
    """The first and last ``rowid`` of ``year``'s snapshot LAR at ``version``; ``None`` if empty."""
    match con.sql(
        f"select min(rowid), max(rowid) from {LAR} at (version => {version:d}) "  # noqa: S608
        f"where filename = '{partition('lar', year)}'"
    ).fetchall():
        case [(int() as first, int() as last)]:
            return first, last
        case _:
            return None


def _bands(
    con: duckdb.DuckDBPyConnection,
    name: HmdaTable,
    year: int,
    version: int,
    span: tuple[int, int],
) -> Iterator[pl.DataFrame]:
    r"""``name``'s raw columns of ``year``'s snapshot LAR, one band of ``BAND`` ``rowid``\\s a time.

    ``span`` is the partition's first and last ``rowid``. Each band is read when it is asked for,
    with the band and the projection pushed into the lake's scan.
    """
    target: MortgagesTable = TABLES[name]
    first, last = span
    for start in range(first, last + 1, BAND):
        yield read(
            con,
            LAR,
            SCHEMAS["lar"],
            columns=["activity_year", *target.reads, *LINEAGE],
            where=f"filename = '{partition('lar', year)}' "
            f"and {LOAN_ID} between {start:d} and {min(start + BAND - 1, last):d}",
            version=version,
            rowid=LOAN_ID,
        ).collect()


def write(con: duckdb.DuckDBPyConnection, name: HmdaTable, year: int) -> int:
    """Build, check and replace ``year`` of ``name`` from raw; return the rows written.

    Every read is pinned to the lake snapshot current when it starts. First ``raw_checks`` on the
    year's snapshot partition, then the build: a loan-grain table streams its bands into one
    ``insert`` inside the transaction that deletes the year, each band built and checked
    (``band_checks``) as it is read, then ``written_checks`` before the commit; ``census_tracts``
    and ``filers`` are built and checked whole, then replaced. One transaction either way: a
    failure keeps the year's previous rows, and other years are never touched.
    ``AssertionError`` is a failed check (from inside the stream too), ``ValueError`` a drifted
    schema, a year raw holds no snapshot of, or a count the lake disagrees with.
    """
    target: MortgagesTable = TABLES[name]
    verified(con, target.name, target.schema)  # the migration is applied and agrees: before work
    version: int = snapshot(con)
    if name == "mortgages.filers":
        ts: pl.DataFrame = read(
            con,
            TS,
            SCHEMAS["ts"],
            columns=["activity_year", *target.reads, *LINEAGE],
            where=f"filename = '{partition('ts', year)}'",
            version=version,
        ).collect()
        if ts.is_empty():
            raise ValueError(f"{target.name}: raw holds no {partition('ts', year)}")
        raw_checks(con, name, year, version)
        built: pl.DataFrame = rows(name, ts.lazy()).collect()
        band_checks(name, year, ts, built)
        written_checks(con, name, year, version, built.height)
        return replace(
            con, target.name, target.schema, built, where="activity_year = ?", parameters=[year]
        )
    span: tuple[int, int] | None = _range(con, year, version)
    if span is None:
        raise ValueError(f"{target.name}: raw holds no {partition('lar', year)}")
    raw_checks(con, name, year, version)
    if name == "mortgages.census_tracts":
        merged: pl.DataFrame = rows(
            name,
            tract_rows(
                pl.concat(
                    [tract_rows(b.lazy()).collect() for b in _bands(con, name, year, version, span)]
                ).lazy(),
                merge=True,
            ),
        ).collect()
        band_checks(name, year, None, merged)
        written_checks(con, name, year, version, merged.height)
        return replace(
            con, target.name, target.schema, merged, where="activity_year = ?", parameters=[year]
        )
    return _stream(con, name, year, version, span)


def _stream(
    con: duckdb.DuckDBPyConnection,
    name: HmdaTable,
    year: int,
    version: int,
    span: tuple[int, int],
) -> int:
    """Replace ``year`` of a loan-grain table from its bands, built as DuckDB reads them; its rows.

    One transaction: delete the year, ONE ``insert ... by name`` from a polars IO source over the
    bands (each read on a second, read-only connection, built, checked and sorted), the inserted
    count against the bands', ``written_checks``, commit. A check failing in a band arrives as a
    DuckDB error, which rolls the year back; the check's own ``AssertionError`` is raised.
    """
    target: MortgagesTable = TABLES[name]
    yielded: list[int] = []
    failed: list[Exception] = []
    with open_lake() as reader:

        def source(
            with_columns: list[str] | None,
            predicate: pl.Expr | None,
            n_rows: int | None,
            batch_size: int | None,  # noqa: ARG001 a band is the batch
        ) -> Iterator[pl.DataFrame]:
            """Each band of the year built, checked and sorted, as polars asks for it."""
            try:
                for raw in _bands(reader, name, year, version, span):
                    band: pl.DataFrame = rows(name, raw.lazy()).collect()
                    band_checks(name, year, raw, band)
                    if predicate is not None:
                        band = band.filter(predicate)
                    if with_columns is not None:
                        band = band.select(with_columns)
                    if n_rows is not None:
                        band = band.head(n_rows - sum(yielded))
                    yielded.append(band.height)
                    yield band
                    if n_rows is not None and sum(yielded) >= n_rows:
                        return
            except Exception as e:  # DuckDB re-raises it as its own: keep it to raise as is
                failed.append(e)
                raise

        con.register(
            _STREAM,
            register_io_source(
                source,
                schema=target.schema,
                validate_schema=True,
                explain_name=f"{partition('lar', year)} in bands of {BAND:,} rowids",
            ).collect_batches(engine="streaming", lazy=True),
        )
        try:
            with transaction(con):
                con.execute(f"delete from {target.name} where activity_year = ?", [year])  # noqa: S608
                wrote: list[tuple[object, ...]] = con.execute(
                    f"insert into {target.name} by name from {_STREAM}"
                ).fetchall()
                if wrote != [(sum(yielded),)]:
                    raise ValueError(
                        f"{target.name}: the lake wrote {wrote} rows of {year}, the bands held "
                        f"{sum(yielded)}"
                    )
                written_checks(con, name, year, version, sum(yielded))
        except duckdb.Error as e:
            if failed:
                raise failed[0] from e
            raise
        finally:
            con.unregister(_STREAM)
    return sum(yielded)
