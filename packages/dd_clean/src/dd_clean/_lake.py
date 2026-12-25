"""Lake tables as lazy narwhals frames over DuckDB: ``scan`` in, ``collect`` out.

Every narwhals operation on a ``LakeFrame`` compiles to SQL that DuckDB runs over the lake's
parquet files, so nothing reaches Python until ``collect``. The one module under the pyrefly
sub-config (``pyproject.toml``) that lets a DuckDB relation pass as a narwhals native frame.

``Table`` declares a lake table, raw or data: its name, its columns and its key. ``scan`` and
``Table.staged`` are the two gates from an untyped frame to a typed one, each a runtime comparison
with the schema.
"""

from collections.abc import Mapping
from typing import Final, Literal, NamedTuple, Protocol, TypedDict, TypeIs

import duckdb
import narwhals as nw
import polars as pl

from duckdata import current

type LakeFrame = nw.LazyFrame[duckdb.DuckDBPyRelation]
type Columns = Mapping[str, nw.dtypes.DType]
"""A table's columns in order, each with its narwhals dtype: any ``nw.Schema``, and any closed
``TypedDict`` of dtypes."""


class Lineage(TypedDict, closed=True):
    """The three columns every raw and data table ends with (``duckdata.LINEAGE``)."""

    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


LINEAGE_COLUMNS: Final[Lineage] = {
    "dd_effective_date": nw.Date(),
    "dd_as_at_date": nw.Datetime("us", "UTC"),
    "dd_sourced_at": nw.Datetime("us", "UTC"),
}
"""``Lineage`` as a schema ends with it: ``{..., **LINEAGE_COLUMNS}``."""


class Declared(Protocol):
    """A lake table by name with the columns it must have: what ``dd_clean._polars`` takes.

    ``Table`` is one, and so is any descriptor that adds fields of its own to those two.
    """

    @property
    def name(self) -> str: ...
    @property
    def schema(self) -> Columns: ...


class Table[
    S: Columns = nw.Schema,
    F: LakeFrame = LakeFrame,
    D: pl.DataFrame = pl.DataFrame,
](NamedTuple):
    """A lake table: ``S`` its columns, ``F`` a lazy frame of them, ``D`` their collected rows."""

    name: str
    """Qualified: ``lake.raw.bls.oews.series``, ``lake.data.bls.ces.monthly``."""
    schema: S
    """Exact, order included: what the migration declares and a build returns."""
    key: tuple[str, ...] = ()
    """Its unique key: a build merges and sorts by it and, DuckLake having no UNIQUE, the checks
    assert it. Empty for a raw table, which is only read."""

    def holds(self, lf: LakeFrame) -> TypeIs[F]:
        """Whether ``lf`` has exactly ``schema``, order included. Only the catalog is read."""
        return lf.collect_schema() == nw.Schema(self.schema)

    def staged(self, df: pl.DataFrame) -> TypeIs[D]:
        """Whether ``df`` has exactly ``schema`` in polars dtypes, order included."""
        return df.schema == nw.Schema(self.schema).to_polars()


def scan[S: Columns, F: LakeFrame, D: pl.DataFrame](
    con: duckdb.DuckDBPyConnection,
    table: Table[S, F, D],
    *,
    version: int | Literal["latest"] = "latest",
) -> F:
    """``table`` as a lazy frame of its columns; ``ValueError`` unless the lake's are its schema.

    Only the catalog is read. The frame has the rows of each unit's current landing
    (``duckdata.current``); every row where a table has no units (``duckdata.unit_key``).
    ``version`` is the lake snapshot (``dd_clean._polars.snapshot``) the frame reads ``table`` at,
    its latest unless given, so that several scans see one state of the lake whatever another
    process commits between them. ``con`` must come from ``duckdata.open_lake``: its UTC session is
    what makes ``timestamptz`` columns (the lineage stamps ``dd_as_at_date`` and
    ``dd_sourced_at``) read as ``Datetime("us", "UTC")`` on every machine.
    """
    at: str = "" if version == "latest" else f" at (version => {version:d})"
    lf: LakeFrame = nw.from_native(
        con.sql(f"from {table.name}{at} where {current(table.name, version=version)}")
    )
    if not table.holds(lf):
        got: nw.Schema = lf.collect_schema()
        schema: nw.Schema = nw.Schema(table.schema)
        unexpected: dict[str, nw.dtypes.DType] = {
            c: d for c, d in got.items() if schema.get(c) != d
        }
        missing: dict[str, nw.dtypes.DType] = {c: d for c, d in schema.items() if got.get(c) != d}
        raise ValueError(
            f"{table.name} has drifted from its expected schema: it has {unexpected} "
            f"where it should have {missing}, columns in order {got.names()}"
        )
    return lf


def collect(lf: LakeFrame) -> pl.DataFrame:
    """Run ``lf`` in DuckDB and return its rows, with the dtypes ``lf.collect_schema()`` promises.

    Reads the relation's Arrow C stream, because narwhals' own ``collect`` needs pyarrow. The cast
    is for DuckDB ``HUGEINT`` (any integer ``sum``), which crosses Arrow as ``Decimal(38, 0)``.
    """
    return pl.DataFrame(lf.to_native()).cast(lf.collect_schema().to_polars())
