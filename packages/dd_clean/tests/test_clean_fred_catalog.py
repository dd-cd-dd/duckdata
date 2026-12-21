"""``lake.data.fred.series._catalog``, ``_categories`` and ``_sources`` over a real seeded lake:
every series of FRED's catalog, ``scraped`` exactly where ``observations`` holds it, and a release
the crawl and the series pull disagree on refused until a recrawl."""

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Final

import polars as pl
import pytest

from dd_clean import fred
from dd_clean.fred._raw import RAW
from duckdata import AS_AT_DATE, SOURCED_AT, open_lake

type Execute = Callable[[str], None]

_CRAWL: Final = datetime(2026, 12, 1, 19, 12, 0, tzinfo=UTC)
"""The seeded catalog crawl (``conftest.FRED_CRAWL``): the lineage of every catalog row."""
_SCRAPED: Final = frozenset(
    {"DFEDTARU", "FYFSD", "GDP", "ICSA", "IORB", "PAYEMS", "REITMIQ027S", "SP500"}
)
"""The series of the seeded observations; the catalog lists UNRATE beside them."""
_TABLES: Final = (fred.SERIES_CATALOG.name, fred.CATEGORIES.name, fred.SOURCES.name)


def _held() -> dict[str, pl.DataFrame]:
    """Every row of each of ``_TABLES``, in key order."""
    with open_lake() as con:
        return {name: pl.DataFrame(con.sql(f"from {name} order by all")) for name in _TABLES}


@pytest.mark.usefixtures("lake")
def test_write_holds_every_catalog_series_and_flags_the_scraped() -> None:
    with open_lake("write") as con:
        fred.write_observations(con)
        # UNRATE is filed twice; Z.1 (REITMIQ027S) has two sources
        assert fred.write_series_catalog(con) == 9
        assert fred.write_categories(con) == 10
        assert fred.write_sources(con) == 10
    held: dict[str, pl.DataFrame] = _held()
    for name, rows in held.items():
        flags: pl.DataFrame = rows.group_by("series_id").agg(pl.col("scraped").unique())
        assert flags.filter(pl.col("scraped").list.len() > 1).is_empty(), name
        assert set(flags.filter(pl.col("scraped").list.first())["series_id"]) == _SCRAPED, name
        assert set(flags.filter(~pl.col("scraped").list.first())["series_id"]) == {"UNRATE"}, name
        # each row keeps its catalog rows' lineage, scraped or not: never the series pull's
        assert set(rows[AS_AT_DATE]) == set(rows[SOURCED_AT]) == {_CRAWL}, name
    catalog: pl.DataFrame = held[fred.SERIES_CATALOG.name]
    assert catalog.filter(series_id="UNRATE").select(
        "release_id", "release_name", "notes"
    ).rows() == [(50, "Release 50", None)]
    assert held[fred.SOURCES.name].filter(series_id="SP500").select(
        "source_id", "source_link"
    ).rows() == [(57, None)]  # FRED's empty link reads as null


def test_a_release_the_crawl_and_the_pull_disagree_on_fails_until_a_recrawl(
    lake: Execute,
) -> None:
    with open_lake("write") as con:
        fred.write_observations(con)
        fred.write_series_catalog(con)
        fred.write_sources(con)
    before: dict[str, pl.DataFrame] = _held()
    # FRED moved PAYEMS to release 53 after the crawl listed it on 50
    lake(f"update {RAW['release'].name} set id = 53 where series_id = 'PAYEMS'")  # noqa: S608
    with open_lake("write") as con:
        for write in (fred.write_series_catalog, fred.write_sources):
            with pytest.raises(
                AssertionError, match=r"failed check release_agrees: .*just refresh fred-catalog"
            ):
                write(con)
    after: dict[str, pl.DataFrame] = _held()
    for name in (fred.SERIES_CATALOG.name, fred.SOURCES.name):
        assert after[name].equals(before[name]), name
