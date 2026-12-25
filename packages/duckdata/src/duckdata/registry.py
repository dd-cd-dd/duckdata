"""The names of the lake: its layers, its sources and their datasets, and the paths they make.

A table is at ``lake.<layer>.<source>.<dataset>.<table>``. ``table`` spells that path and
``DuckdataLocator.from_str`` reads it back, or the path of any schema above a table. The three
``Literal`` types are the only lists of the names: a new dataset is registered in
``KnownDatasetName``, and its source in ``SourceName``.

A path is a plain ``str`` wherever SQL or a query needs one, so a table that is not registered, of
an investigation or not yet wired up, can be read and written as it is: only what depends on
knowing the dataset asks the registry.
"""

from typing import Final, Literal, NamedTuple, Self, get_args

type LayerName = Literal["raw", "data"]
"""``raw`` holds each source file as published, ``data`` the friendly tables built from it."""
type SourceName = Literal["bls", "fanniemae", "ffiec", "fred", "orcl", "ukec"]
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


class DuckdataLocator(NamedTuple):
    """The path of a table, or of a schema above it, with the names the registry knows in it.

    A name is ``None`` where the path stops above it, and where the registry does not know it:
    ``fully_qualified_locator`` still says which.
    """

    fully_qualified_locator: str
    """The path as given: ``lake.raw.bls.oews.series``, ``lake.data.fred``."""
    lake: Literal["lake"]
    layer: LayerName | None
    source: SourceName | None
    dataset: KnownDatasetName | None
    """With its source: ``bls.oews``."""
    table: str | None
    """Any name: the registry lists no tables."""

    @classmethod
    def from_str(cls, loc: str) -> Self:
        """Read ``lake[.<layer>[.<source>[.<dataset>[.<table>]]]]``; else a ``ValueError``."""
        lake, *path = loc.split(".")
        if lake != "lake" or len(path) > 4 or not all(path):
            raise ValueError(f"{loc!r} is not lake.<layer>.<source>.<dataset>.<table>, or a prefix")
        return cls(
            loc,
            "lake",
            next((name for name in LAYERS if path[:1] == [name]), None),
            next((name for name in SOURCES if path[1:2] == [name]), None),
            next((name for name in DATASETS if ".".join(path[1:3]) == name), None),
            path[3] if len(path) == 4 else None,
        )
