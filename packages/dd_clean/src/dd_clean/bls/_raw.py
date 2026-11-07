"""The reading layer: the raw OEWS tables in ``lake.bls.raw`` as narwhals LazyFrames over DuckDB.

``dd_scrape`` lands every BLS file as one table of ``bls.raw`` with exactly the schema in
``dd_scrape.bls._schemas`` plus two lineage columns. Everything ``dd_clean`` builds starts from
those tables, so this module is the one place they are opened and the one place their shape is
trusted: ``scan_raw`` compares a table's schema with ``RAW_SCHEMAS`` before handing it out and
raises on any drift (a column added, dropped, retyped or reordered by a newer ``dd_scrape``, or a
table written by hand), so a transformation never runs on columns it was not written for.

It is also the one schema gate for everything else on the lake: ``scan`` (the only
``nw.from_native`` over it, which is why only this module needs the pyrefly sub-config) and
``check_schema`` back ``scan_data``, ``build_oews`` and ``write_oews`` too, and
``open_lake(mode="write")`` is the writable attach ``dd-clean bls build`` uses.

The engine is DuckDB, not polars. ``oe.series`` and ``oe.data.1.AllData`` are about six million
rows each, and narwhals compiles every expression on an ``nw.LazyFrame[duckdb.DuckDBPyRelation]``
into SQL over the DuckLake's parquet files: filters, joins and group-bys run inside DuckDB and
nothing reaches Python until ``collect``. The relation (``to_native()``) can be written back with a
``create ... as from`` on the same connection, so a whole pipeline stays inside one DuckDB process.

Two traps decide the shape of the code. First, DuckDB reports a ``timestamp with time zone`` in the
*session* time zone (``Etc/UTC`` or ``Europe/London`` depending on the machine), and narwhals'
``Datetime("us", "UTC")`` is not equal to ``Datetime("us", "Etc/UTC")``, so ``open_lake`` pins the
session to ``UTC`` and the lineage columns compare equal everywhere. Second, narwhals'
``LazyFrame.collect`` on DuckDB goes through pyarrow, whatever backend is asked for, and pyarrow is
not a dependency of this package (only the dev group drags it in), so ``collect`` reads the
relation's Arrow C stream straight into polars instead.

The lake is ``dd_scrape.bls.LAKE``, relative to the working directory like every other duckdata
tool, so run from the repo root.
"""

from collections.abc import Generator, Mapping
from contextlib import contextmanager
from typing import Final, Literal

import duckdb
import narwhals as nw
import polars as pl

from dd_scrape.bls import EXTRACTED_AT, LAKE, OE, SRC_MODIFIED_AT, bls_table, file_schema

type LakeFrame = nw.LazyFrame[duckdb.DuckDBPyRelation]
"""A lazy narwhals frame over a DuckDB relation on the lake: what ``scan`` returns and every
narwhals operation on it preserves. Spelled once here because pyrefly accepts the DuckDB relation
as a narwhals native frame only with strict callable subtyping off, which this module alone has."""
type OewsFile = Literal[
    "oe.area",
    "oe.areatype",
    "oe.datatype",
    "oe.footnote",
    "oe.industry",
    "oe.occupation",
    "oe.release",
    "oe.seasonal",
    "oe.sector",
    "oe.series",
    "oe.data.1.AllData",
]
"""A BLS OEWS file whose table ``dd_clean`` reads: every one ``dd-scrape bls fetch --db oe`` lands
by default (``OE.defaults``). ``oe.data.0.Current`` is left out: it is a subset of
``oe.data.1.AllData`` that is only ever fetched by name."""
OEWS_FILES: Final[tuple[OewsFile, ...]] = (
    "oe.area",
    "oe.areatype",
    "oe.datatype",
    "oe.footnote",
    "oe.industry",
    "oe.occupation",
    "oe.release",
    "oe.seasonal",
    "oe.sector",
    "oe.series",
    "oe.data.1.AllData",
)
"""Every ``OewsFile``, in ``OE.defaults`` (fetch) order: mappings, the series file, the data."""
LINEAGE_DTYPE: Final = nw.Datetime("us", "UTC")
"""The dtype of both lineage columns ``dd_scrape`` appends, ``EXTRACTED_AT`` then
``SRC_MODIFIED_AT``: DuckDB ``timestamp with time zone``, read in the UTC session ``open_lake``
sets, never null."""
RAW_SCHEMAS: Final[Mapping[OewsFile, nw.Schema]] = {
    name: nw.Schema(
        {
            **nw.Schema.from_polars(file_schema(OE, name)),
            EXTRACTED_AT: LINEAGE_DTYPE,
            SRC_MODIFIED_AT: LINEAGE_DTYPE,
        }
    )
    for name in OEWS_FILES
}
"""The exact schema, column order included, of the table ``bls_table(name)`` of every OEWS file:
the file's ``pl.Schema`` from ``dd_scrape`` as narwhals dtypes, then the two lineage columns.
``scan_raw`` refuses a table that differs."""


@contextmanager
def open_lake(*, mode: Literal["read", "write"] = "read") -> Generator[duckdb.DuckDBPyConnection]:
    """A fresh in-memory DuckDB connection with ``LAKE`` attached as ``lake``.

    The session time zone is ``UTC`` (see the module docstring), so ``timestamp with time zone``
    columns read as ``Datetime("us", "UTC")``. A lake that was never hatched fails here with a
    ``duckdb.Error``. The connection closes when the block exits, and every frame on it dies with
    it.

    Parameters
    ----------
    mode
        ``"read"`` attaches the lake ``read_only``, so nothing on the connection can write to it.
        ``"write"`` attaches it writable, for ``write_oews``: only ``dd-clean bls build`` asks for
        it.

    Yields
    ------
    duckdb.DuckDBPyConnection
        The connection, with the lake's tables at ``lake.bls.raw.<table>`` and
        ``lake.bls.data.<table>``.
    """
    with duckdb.connect() as con:
        con.execute("set timezone = 'UTC'")
        match mode:
            case "read":
                con.execute("attach ? as lake (read_only)", [LAKE])
            case "write":
                con.execute("attach ? as lake", [LAKE])
        yield con


def check_schema(lf: LakeFrame, expected: nw.Schema, what: str) -> LakeFrame:
    """``lf`` itself, once its schema (names, order and dtypes) is exactly ``expected``.

    Only the catalog is read. The one place a schema is compared, so every reader and writer of
    the lake reports drift the same way.

    Parameters
    ----------
    lf
        The frame to check.
    expected
        The schema it must have.
    what
        What ``lf`` is, for the message: a table name, or the frame a function built.

    Returns
    -------
    LakeFrame
        ``lf``, unchanged.

    Raises
    ------
    ValueError
        The schema differs: the message names every missing, unexpected and retyped column, or
        says only the order differs.
    """
    got: nw.Schema = lf.collect_schema()
    if got != expected:
        missing: list[str] = [c for c in expected if c not in got]
        unexpected: list[str] = [c for c in got if c not in expected]
        retyped: list[str] = [
            f"{c} {got[c]} (expected {expected[c]})"
            for c in expected
            if c in got and got[c] != expected[c]
        ]
        drift: str = (
            "; ".join(
                f"{label}: {', '.join(cols)}"
                for label, cols in (
                    ("missing", missing),
                    ("unexpected", unexpected),
                    ("retyped", retyped),
                )
                if cols
            )
            or f"columns out of order: {got.names()} (expected {expected.names()})"
        )
        raise ValueError(f"{what} has drifted from its expected schema: {drift}")
    return lf


def scan(con: duckdb.DuckDBPyConnection, table: str, expected: nw.Schema) -> LakeFrame:
    """The table ``table`` as a lazy narwhals frame over DuckDB, checked against ``expected``.

    The only ``nw.from_native`` over the lake: ``scan_raw`` and ``scan_data`` are this with their
    table's expected schema, and ``write_oews`` checks its staging table with it. Nothing is read
    but the catalog.

    Parameters
    ----------
    con
        A connection from ``open_lake``.
    table
        Any table name DuckDB resolves on ``con``: ``lake.bls.raw.oe_series``, a temp table.
    expected
        Its exact schema.

    Returns
    -------
    LakeFrame
        Exactly ``expected``.

    Raises
    ------
    ValueError
        The table's schema is not ``expected`` (see ``check_schema``).
    duckdb.CatalogException
        The table does not exist.
    """
    return check_schema(nw.from_native(con.table(table)), expected, table)


def scan_raw(con: duckdb.DuckDBPyConnection, name: OewsFile) -> LakeFrame:
    """The raw table of the OEWS file ``name`` as a lazy narwhals frame over DuckDB.

    Nothing is read but the catalog: the frame is a DuckDB relation over ``bls_table(name)``
    (``oe.data.1.AllData`` -> ``lake.bls.raw.oe_data_1_alldata``), and every narwhals operation on
    it compiles to SQL that runs only on ``collect`` (or when ``to_native()`` is written back).

    Parameters
    ----------
    con
        A connection from ``open_lake`` (any connection with the lake attached as ``lake`` in a
        UTC session will do).
    name
        The BLS file whose table to read.

    Returns
    -------
    LakeFrame
        Exactly ``RAW_SCHEMAS[name]``.

    Raises
    ------
    ValueError
        The table's schema is not ``RAW_SCHEMAS[name]``: the message names every missing,
        unexpected and retyped column, or says only the order differs.
    duckdb.CatalogException
        The table does not exist (``dd-scrape bls fetch`` never landed it).
    """
    return scan(con, bls_table(name), RAW_SCHEMAS[name])


def collect(lf: LakeFrame) -> nw.DataFrame[pl.DataFrame]:
    """Run ``lf`` in DuckDB and bring the result into Python as an eager narwhals frame on polars.

    ``lf.collect()`` would go through pyarrow, which this package does not depend on; polars reads
    the relation's Arrow C stream directly instead. That stream does not always carry the dtypes
    narwhals promised: DuckDB ``HUGEINT`` (what every integer ``sum`` returns) crosses Arrow as
    ``decimal128(38, 0)``, which polars reads as ``Decimal`` where ``collect_schema()`` says
    ``Int128``, so every column is cast back to its promised dtype and the lazy and eager sides of a
    check agree. Only ever collect something small (a count, a check, a sample): the point of the
    DuckDB backend is that six-million-row tables stay in it.

    Parameters
    ----------
    lf
        A frame from ``scan_raw``, or anything built from one.

    Returns
    -------
    nw.DataFrame[pl.DataFrame]
        The rows, with the dtypes ``lf.collect_schema()`` promised.
    """
    return nw.from_native(pl.DataFrame(lf.to_native())).select(
        nw.col(c).cast(d) for c, d in lf.collect_schema().items()
    )
