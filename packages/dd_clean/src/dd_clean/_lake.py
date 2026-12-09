"""Lake tables as lazy narwhals frames over DuckDB: ``scan`` in, ``collect`` out.

Every narwhals operation on a ``LakeFrame`` compiles to SQL that DuckDB runs over the lake's
parquet files, so nothing reaches Python until ``collect``. The one module under the pyrefly
sub-config (``pyproject.toml``) that lets a DuckDB relation pass as a narwhals native frame.
"""

from typing import Literal

import duckdb
import narwhals as nw
import polars as pl

type LakeFrame = nw.LazyFrame[duckdb.DuckDBPyRelation]


def scan(
    con: duckdb.DuckDBPyConnection,
    table: str,
    schema: nw.Schema,
    *,
    version: int | Literal["latest"] = "latest",
) -> LakeFrame:
    """``table`` as a lazy frame; ``ValueError`` unless its schema, order included, is ``schema``.

    Only the catalog is read. ``version`` is the lake snapshot (``dd_clean._polars.snapshot``) the
    frame reads ``table`` at, its latest unless given, so that several scans see one state of the
    lake whatever another process commits between them. ``con`` must come from
    ``duckdata.open_lake``: its UTC session is what makes ``timestamptz`` columns (the lineage
    stamps ``dd_as_at_date`` and ``dd_sourced_at``) read as ``Datetime("us", "UTC")`` on every
    machine.
    """
    lf: LakeFrame = nw.from_native(
        con.table(table)
        if version == "latest"
        else con.sql(f"from {table} at (version => {version:d})")
    )
    got: nw.Schema = lf.collect_schema()
    if got != schema:
        unexpected: dict[str, nw.dtypes.DType] = {
            c: d for c, d in got.items() if schema.get(c) != d
        }
        missing: dict[str, nw.dtypes.DType] = {c: d for c, d in schema.items() if got.get(c) != d}
        raise ValueError(
            f"{table} has drifted from its expected schema: it has {unexpected} "
            f"where it should have {missing}, columns in order {got.names()}"
        )
    return lf


def collect(lf: LakeFrame) -> pl.DataFrame:
    """Run ``lf`` in DuckDB and return its rows, with the dtypes ``lf.collect_schema()`` promises.

    Reads the relation's Arrow C stream, because narwhals' own ``collect`` needs pyarrow. The cast
    is for DuckDB ``HUGEINT`` (any integer ``sum``), which crosses Arrow as ``Decimal(38, 0)``.
    """
    return pl.DataFrame(lf.to_native()).cast(lf.collect_schema().to_polars())
