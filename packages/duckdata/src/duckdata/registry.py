"""The names of the lake: its layers, its sources and their datasets, and the paths they make.

A table is at ``lake.<layer>.<source>.<dataset>.<table>``. ``table`` spells that path and
``DuckdataLocator`` reads it back, or the path of any schema above a table. The three
``Literal`` types are the only lists of the names: a new dataset is registered in
``KnownDatasetName``, and its source in ``SourceName``.

A path is a plain ``str`` wherever SQL or a query needs one, so a table that is not registered, of
an investigation or not yet wired up, can be read and written as it is: only what depends on
knowing the dataset asks the registry.
"""

from typing import Final, Literal, Self, get_args

type LayerName = Literal["raw", "data"]
"""``raw`` holds each source file as published, ``data`` the friendly tables built from it."""
type SourceName = Literal[
    "bls",
    "fanniemae",
    "ffiec",
    "fred",
    "gleif",
    "house",
    "senate",
    "orcl",
    "ukec",
]
"""Who publishes a dataset."""
type KnownDatasetName = Literal[
    "bls.oews",
    "bls.ces",
    "bls.sae",
    "bls.qcew",
    "fanniemae.sflp",
    "ffiec.hmda",
    "fred.catalog",
    "fred.series",
    "gleif.golden_copy",
    "gleif.code_lists",
    "house.financial_disclosures",
    "senate.financial_disclosures",
    "house.gift_travel",
    "senate.gift_travel",
    "house.lobbying_disclosures",
    "house.disbursements",
    "house.members",
    "senate.members",
    "house.post_employment",
    "senate.post_employment",
    "house.foreign_travel",
    "senate.lobbying_disclosures",
    "house.disbursement_scans",
    "house.printed_financial_disclosures",
    "senate.disbursements",
    "orcl.rcl",
    "ukec.pef",
]
"""``<source>.<dataset>`` as one literal, so an invalid pair cannot be spelled."""

LAYERS: Final[tuple[LayerName, ...]] = get_args(LayerName.__value__)
SOURCES: Final[tuple[SourceName, ...]] = get_args(SourceName.__value__)
DATASETS: Final[tuple[KnownDatasetName, ...]] = get_args(KnownDatasetName.__value__)


def table(layer: LayerName, dataset: KnownDatasetName, name: str) -> str:
    """``lake.<layer>.<source>.<dataset>.<name>``: ``table("raw", "bls.oews", "series")``."""
    return f"lake.{layer}.{dataset}.{name}"


UNSET = sentinel("UNSET")
"""Where a path stops short, so that ``None`` can mean a name the registry does not know."""


class DuckdataLocator(str):
    """The path of a table, or of a schema above it, with the names the registry knows in it.

    It is the path as given, so it goes wherever a path does. A name is ``UNSET`` where the path
    stops above it and ``None`` where the registry does not know it. Both are to be tested with
    ``is``: ``UNSET`` is truthy.
    """

    __slots__ = ("dataset", "lake", "layer", "source", "table")

    lake: Literal["lake"]
    layer: LayerName | UNSET | None
    source: SourceName | UNSET | None
    dataset: KnownDatasetName | UNSET | None
    """With its source: ``bls.oews``."""
    table: str | UNSET
    """Any name: the registry lists no tables."""

    def __new__(cls, loc: str) -> Self:
        """Read ``lake[.<layer>[.<source>[.<dataset>[.<table>]]]]``; else a ``ValueError``."""
        lake, *path = loc.split(".")
        if lake != "lake" or len(path) > 4 or not all(path):
            raise ValueError(f"{loc!r} is not lake.<layer>.<source>.<dataset>.<table>, or a prefix")
        depth, pair = len(path), ".".join(path[1:3])
        self = super().__new__(cls, loc)
        self.lake = "lake"
        self.layer = next((n for n in LAYERS if n == path[0]), None) if depth > 0 else UNSET
        self.source = next((n for n in SOURCES if n == path[1]), None) if depth > 1 else UNSET
        self.dataset = next((n for n in DATASETS if n == pair), None) if depth > 2 else UNSET
        self.table = path[3] if depth > 3 else UNSET
        return self
