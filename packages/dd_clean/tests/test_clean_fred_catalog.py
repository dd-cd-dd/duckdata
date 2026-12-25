"""``lake.data.fred.series._catalog``, ``_categories`` and ``_sources`` over a real seeded lake:
every series of FRED's catalog, ``scraped`` exactly where ``observations`` holds it, and a release
the crawl and the series scrape disagree on refused until a recrawl."""

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Final

import polars as pl
import pytest

from dd_clean import fred
from dd_clean.fred._raw import RAW
from duckdata import AS_AT_DATE, SOURCED_AT, open_lake, tables
from duckdata.registry import table

type Execute = Callable[[str], object]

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


def test_write_flags_the_scraped_and_refuses_a_release_the_two_scrapes_disagree_on(
    lake: Execute,
) -> None:
    with open_lake("write") as con:
        fred.WRITERS["series.observations"](con)
        # UNRATE is filed twice; Z.1 (REITMIQ027S) has two sources
        assert fred.WRITERS["series._catalog"](con) == 9
        assert fred.WRITERS["series._categories"](con) == 10
        assert fred.WRITERS["series._sources"](con) == 10
    held: dict[str, pl.DataFrame] = _held()
    for name, rows in held.items():
        flags: pl.DataFrame = rows.group_by("series_id").agg(pl.col("scraped").unique())
        assert flags.filter(pl.col("scraped").list.len() > 1).is_empty(), name
        assert set(flags.filter(pl.col("scraped").list.first())["series_id"]) == _SCRAPED, name
        assert set(flags.filter(~pl.col("scraped").list.first())["series_id"]) == {"UNRATE"}, name
        # each row keeps its catalog rows' lineage, scraped or not: never the series scrape's
        assert set(rows[AS_AT_DATE]) == set(rows[SOURCED_AT]) == {_CRAWL}, name
    catalog: pl.DataFrame = held[fred.SERIES_CATALOG.name]
    assert catalog.filter(series_id="UNRATE").select(
        "release_id", "release_name", "notes"
    ).rows() == [(50, "Release 50", None)]
    assert held[fred.SOURCES.name].filter(series_id="SP500").select(
        "source_id", "source_link"
    ).rows() == [(57, None)]  # FRED's empty link reads as null
    # FRED moved PAYEMS to release 53 after the crawl listed it on 50
    lake(f"update {RAW.release.name} set id = 53 where series_id = 'PAYEMS'")  # noqa: S608
    with open_lake("write") as con:
        for refused in ("series._catalog", "series._sources"):
            with pytest.raises(
                AssertionError,
                match=r"failed check release_agrees: .*\(just scrape --from-scratch fred catalog\)",
            ):
                fred.WRITERS[refused](con)
    after: dict[str, pl.DataFrame] = _held()
    assert all(after[name].equals(rows) for name, rows in held.items())


def test_a_series_that_a_later_crawl_lacks_is_in_no_catalog_table(lake: Execute) -> None:
    def build() -> dict[str, pl.DataFrame]:
        with open_lake("write") as con:
            for built in ("series._catalog", "series._categories", "series._sources"):
                fred.WRITERS[built](con)
        return {n: rows.drop(SOURCED_AT) for n, rows in _held().items()}

    with open_lake("write") as con:
        fred.WRITERS["series.observations"](con)
        names: list[str] = tables(con, "raw", "fred.catalog")
    before: dict[str, pl.DataFrame] = build()
    for name in names:
        raw: str = table("raw", "fred.catalog", name)
        lake(
            f"insert into {raw} by name select * replace "  # noqa: S608
            f"({SOURCED_AT} + interval 1 day as {SOURCED_AT}) from {raw}"
            + (" where id <> 'UNRATE'" if name.endswith("_series") else "")
        )
    after: dict[str, pl.DataFrame] = build()
    for name, rows in before.items():
        assert not rows.filter(series_id="UNRATE").is_empty(), name
        assert after[name].equals(rows.filter(pl.col("series_id") != "UNRATE")), name
