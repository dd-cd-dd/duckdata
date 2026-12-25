"""The registry: what a path says of the lake, and that its lists of names agree."""

import pytest

from duckdata.registry import DATASETS, LAYERS, SOURCES, DuckdataLocator, table


def test_a_table_reads_back_as_the_names_it_was_spelled_from() -> None:
    assert {dataset.partition(".")[0] for dataset in DATASETS} == set(SOURCES)
    for layer in LAYERS:
        for dataset in DATASETS:
            path = table(layer, dataset, "t")
            source = dataset.partition(".")[0]
            assert DuckdataLocator.from_str(path) == (path, "lake", layer, source, dataset, "t")


@pytest.mark.parametrize(
    ("loc", "names"),
    [
        ("lake", (None, None, None, None)),
        ("lake.raw", ("raw", None, None, None)),
        ("lake.data.fred", ("data", "fred", None, None)),
        ("lake.data.fred.series", ("data", "fred", "fred.series", None)),
        # what the registry does not know, it reads past
        ("lake.raw.bls.cps.series", ("raw", "bls", None, "series")),
        ("lake.raw.ons.lfs.series", ("raw", None, None, "series")),
        ("lake.raw.bls.hmda.loans", ("raw", "bls", None, "loans")),  # a dataset of another source
        ("lake.main.scratch", (None, None, None, None)),
    ],
)
def test_a_prefix_or_an_unregistered_name_is_none(loc: str, names: tuple[str | None, ...]) -> None:
    assert DuckdataLocator.from_str(loc) == (loc, "lake", *names)


@pytest.mark.parametrize(
    "loc", ["", "raw.bls.ces.series", "lake.", "lake.raw..ces", "lake.raw.bls.ces.series.x"]
)
def test_what_is_not_a_path_of_the_lake_is_refused(loc: str) -> None:
    with pytest.raises(ValueError, match=r"is not lake\.<layer>"):
        DuckdataLocator.from_str(loc)
