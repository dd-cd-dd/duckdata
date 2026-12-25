"""The registry: what a path says of the lake, and that its lists of names agree."""

import pytest

from duckdata.registry import DATASETS, LAYERS, SOURCES, UNSET, DuckdataLocator, table


def test_a_table_reads_back_as_the_names_it_was_spelled_from() -> None:
    assert {dataset.partition(".")[0] for dataset in DATASETS} == set(SOURCES)
    for layer in LAYERS:
        for dataset in DATASETS:
            path = table(layer, dataset, "t")
            source = dataset.partition(".")[0]
            loc = DuckdataLocator(path)
            assert loc == path
            assert (loc.lake, loc.layer, loc.source, loc.dataset, loc.table) == (
                "lake",
                layer,
                source,
                dataset,
                "t",
            )


@pytest.mark.parametrize(
    ("loc", "names"),
    [
        ("lake", (UNSET, UNSET, UNSET, UNSET)),
        ("lake.raw", ("raw", UNSET, UNSET, UNSET)),
        ("lake.data.fred", ("data", "fred", UNSET, UNSET)),
        ("lake.data.fred.series", ("data", "fred", "fred.series", UNSET)),
        # what the registry does not know, it reads past
        ("lake.raw.bls.cps.series", ("raw", "bls", None, "series")),
        ("lake.raw.ons.lfs.series", ("raw", None, None, "series")),
        ("lake.raw.bls.hmda.loans", ("raw", "bls", None, "loans")),  # a dataset of another source
        ("lake.main.scratch", (None, None, UNSET, UNSET)),
    ],
)
def test_a_prefix_is_unset_and_an_unregistered_name_none(
    loc: str, names: tuple[str | UNSET | None, ...]
) -> None:
    read = DuckdataLocator(loc)
    assert read == loc
    assert (read.layer, read.source, read.dataset, read.table) == names


@pytest.mark.parametrize(
    "loc", ["", "raw.bls.ces.series", "lake.", "lake.raw..ces", "lake.raw.bls.ces.series.x"]
)
def test_what_is_not_a_path_of_the_lake_is_refused(loc: str) -> None:
    with pytest.raises(ValueError, match=r"is not lake\.<layer>"):
        DuckdataLocator(loc)
