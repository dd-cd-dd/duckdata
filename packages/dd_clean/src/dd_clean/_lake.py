"""Lake tables as lazy narwhals frames over DuckDB: ``scan`` in, ``collect`` out.

Every narwhals operation on a ``LakeFrame`` compiles to SQL that DuckDB runs over the lake's
parquet files, so nothing reaches Python until ``collect``. The one module under the pyrefly
sub-config (``pyproject.toml``) that lets a DuckDB relation pass as a narwhals native frame.

``Table`` declares a lake table, raw or data: its name, its columns, its key and which columns
may be null. ``verified`` is the gate every read of one goes through, a runtime comparison of the
lake's columns with the declared ones: ``scan`` builds on it, and ``Table.staged`` is the same for
a build's rows.
"""

import annotationlib
from collections.abc import Mapping
from typing import Final, Literal, NamedTuple, Protocol, TypeIs

import duckdb
import narwhals as nw
import polars as pl

from duckdata import current
from duckdata.registry import DuckdataLocator

type LakeFrame = nw.LazyFrame[duckdb.DuckDBPyRelation]
type Columns = Mapping[str, nw.dtypes.DType]
"""A ``Mapping``, so that a closed ``TypedDict`` of dtypes is one too."""

LINEAGE_COLUMNS: Final[Columns] = {
    "dd_effective_date": nw.Date(),
    "dd_as_at_date": nw.Datetime("us", "UTC"),
    "dd_sourced_at": nw.Datetime("us", "UTC"),
}
"""Ends every raw and data table. ``columns`` takes the zone from it: a class cannot say UTC."""


def columns(declared: type[Columns], **exact: nw.dtypes.DType) -> nw.Schema:
    """The columns of the closed ``TypedDict`` ``declared``, in its order, as a table's schema.

    ``exact`` has the dtypes a class cannot say: what is in a list, the zone of a time.
    """
    dtypes: dict[str, nw.dtypes.DType] = {}
    for name, dtype in annotationlib.get_annotations(declared).items():
        if not (isinstance(dtype, type) and issubclass(dtype, nw.dtypes.DType)):
            raise TypeError(f"{declared.__name__}.{name} is no narwhals dtype")
        dtypes[name] = exact.get(name) or LINEAGE_COLUMNS.get(name) or dtype()
    return nw.Schema(dtypes)


class Declared(Protocol):
    """A lake table by name with the columns it must have.

    What ``verified`` and ``dd_clean._polars`` take: ``Table`` is one, and so is any descriptor
    that adds fields of its own to those two.
    """

    @property
    def name(self) -> str: ...
    @property
    def schema(self) -> nw.Schema: ...


class Table[F: LakeFrame = LakeFrame, D: pl.DataFrame = pl.DataFrame](NamedTuple):
    """A lake table: ``F`` is a lazy frame of its columns, ``D`` their collected rows."""

    name: str
    """Qualified: ``lake.raw.bls.oews.series``, ``lake.data.bls.ces.monthly``."""
    schema: nw.Schema
    """Exact, order included: what the migration declares and a build returns."""
    key: tuple[str, ...] = ()
    """Its unique key: a build merges and sorts by it and, DuckLake having no UNIQUE, the checks
    assert it. Empty for a raw table, which is only read."""
    nullable: frozenset[str] = frozenset()
    """The columns that may be null. Empty is no claim for a raw or BLS table: the checks of a BLS
    table derive theirs."""

    def holds(self, lf: LakeFrame) -> TypeIs[F]:
        """Whether ``lf`` has exactly ``schema``, order included. Only the catalog is read."""
        return lf.collect_schema() == self.schema

    def staged(self, df: pl.DataFrame) -> TypeIs[D]:
        """Whether ``df`` has exactly ``schema`` in polars dtypes, order included."""
        return df.schema == self.schema.to_polars()


def landed(name: str, schema: pl.Schema) -> Table:
    """The raw table ``name`` as ``dd_scrape`` lands it: ``schema``, then the lineage columns."""
    return Table(name, nw.Schema({**nw.Schema.from_polars(schema), **LINEAGE_COLUMNS}))


def verified(
    con: duckdb.DuckDBPyConnection,
    table: Declared,
    *,
    version: int | Literal["latest"] = "latest",
    files: Mapping[str, str] = frozendict(),
) -> duckdb.DuckDBPyRelation:
    """``table``'s current rows as a relation; ``ValueError`` unless its schema is the table's.

    The schema's column order counts too. Only the catalog is read. ``version`` is the lake
    snapshot (``dd_clean._polars.snapshot``) to read ``table`` at, its latest unless given, so that
    several reads see one state of the lake whatever another process commits between them. The rows
    are those of each unit's current landing (``duckdata.current``), of the unit ``files`` names if
    it names one; every row where a table has no units (``duckdata.unit_key``). ``con`` must come
    from ``duckdata.open_lake``: its UTC session is what makes ``timestamptz`` columns (the lineage
    stamps) read as ``Datetime("us", "UTC")``. A BLS file's raw table exists once the file has
    landed: until then it is a ``ValueError`` that names the scrape, and any other table that does
    not exist is ``duckdb.CatalogException``.
    """
    schema: pl.Schema = table.schema.to_polars()
    try:
        relation: duckdb.DuckDBPyRelation = con.sql(
            f"from {current(table.name, version=version, **files)}"
        )
    except duckdb.CatalogException as e:
        loc = DuckdataLocator(table.name)
        if loc.layer == "raw" and loc.source == "bls" and isinstance(loc.dataset, str):
            scrape: str = f"just scrape --from-scratch {loc.dataset.replace('.', ' ')}"
            raise ValueError(f"the lake has no {table.name}: {scrape}") from e
        raise
    got: pl.Schema = pl.DataFrame(relation.limit(0)).schema
    if got != schema:
        unexpected: dict[str, pl.DataType] = {c: d for c, d in got.items() if schema.get(c) != d}
        missing: dict[str, pl.DataType] = {c: d for c, d in schema.items() if got.get(c) != d}
        raise ValueError(
            f"{table.name} has drifted from its expected schema: it has {unexpected} "
            f"where it should have {missing}, columns in order {got.names()}"
        )
    return relation


def scan[F: LakeFrame, D: pl.DataFrame](
    con: duckdb.DuckDBPyConnection,
    table: Table[F, D],
    *,
    version: int | Literal["latest"] = "latest",
) -> F:
    """``verified``, as a lazy frame typed by the table's columns."""
    lf: LakeFrame = nw.from_native(verified(con, table, version=version))
    if not table.holds(lf):  # verified refuses a drifted table first: this only narrows the type
        raise ValueError(f"{table.name} has drifted from its schema: {lf.collect_schema()}")
    return lf


def collect(lf: LakeFrame) -> pl.DataFrame:
    """Run ``lf`` in DuckDB and return its rows, with the dtypes ``lf.collect_schema()`` promises.

    Reads the relation's Arrow C stream, because narwhals' own ``collect`` needs pyarrow. The cast
    is for DuckDB ``HUGEINT`` (any integer ``sum``), which crosses Arrow as ``Decimal(38, 0)``.
    """
    return pl.DataFrame(lf.to_native()).cast(lf.collect_schema().to_polars())
