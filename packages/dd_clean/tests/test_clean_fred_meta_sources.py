"""``lake.data.fred.series._sources`` over a real seeded lake: one row per source of the release
each cleaned series is on today, with the source's name and link and the later lineage of the two
fact rows it joins, and each check refusing the input it guards against."""

from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from typing import Final, NamedTuple

import narwhals as nw
import polars as pl
import pytest
from polars.testing import assert_frame_equal

from dd_clean import fred
from dd_clean._lake import collect
from dd_clean._polars import snapshot
from dd_clean.fred._raw import CATALOG, RAW
from duckdata import AS_AT_DATE, SOURCED_AT, open_lake

type Execute = Callable[[str], None]

_RUN: Final = datetime(2026, 12, 5, 12, 0, 0, tzinfo=UTC)
"""The second seeded run, which landed every seeded release row: later than the catalog crawl
(2026-12-01 19:12Z), so each seeded row's ``dd_sourced_at``."""
_LANDED: Final = datetime(2026, 12, 5, 12, 0, 40, tzinfo=UTC)
"""FRED's ``Last-Modified`` of those responses, later than the crawl's pages: each seeded row's
``dd_as_at_date``, with its UTC day (2026-12-05) as ``dd_effective_date``."""
_CRAWL: Final = datetime(2026, 12, 1, 19, 12, 0, tzinfo=UTC)
"""The seeded catalog crawl, the ``dd_as_at_date`` and ``dd_sourced_at`` of every
``source_releases`` row: the earlier of the two fact rows a seeded row joins."""


class Row(NamedTuple):
    """One source of one series' current release in the seeded lake."""

    series_id: str
    source_id: int
    source_name: str
    source_link: str | None


_FED: Final = (
    1,
    "Board of Governors of the Federal Reserve System (US)",
    "http://www.federalreserve.gov/",
)
_BEA: Final = (18, "U.S. Bureau of Economic Analysis", "http://www.bea.gov/")
EXPECTED: Final[tuple[Row, ...]] = (
    Row("DFEDTARU", *_FED),
    Row("FYFSD", 19, "U.S. Department of the Treasury. Fiscal Service", "http://www.fiscal.treasury.gov/"),
    # GDP's release was renamed (two rows of _releases) but is one release: one source
    Row("GDP", *_BEA),
    Row("ICSA", 21, "U.S. Employment and Training Administration", "http://www.doleta.gov/"),
    Row("IORB", *_FED),
    Row("PAYEMS", 22, "U.S. Bureau of Labor Statistics", "http://www.bls.gov/"),
    # Z.1 has two sources
    Row("REITMIQ027S", *_FED),
    Row("REITMIQ027S", *_BEA),
    # a source FRED gives no link for
    Row("SP500", 57, "S&P Dow Jones Indices LLC", None),
)  # fmt: skip
"""Every row the seeded lake builds into, in key order (``conftest.RAW_FRED_CATALOG``)."""


def _expected() -> pl.DataFrame:
    return pl.DataFrame(
        [(*r, _LANDED.date(), _LANDED, _RUN) for r in EXPECTED],
        schema=nw.Schema(fred.SOURCES.schema).to_polars(),
        orient="row",
    )


def _held() -> pl.DataFrame:
    with open_lake() as con:
        return pl.DataFrame(con.sql(f"from {fred.SOURCES.name} order by series_id, source_id"))


def test_write_holds_each_source_of_each_series_current_release(
    read_built: Mapping[str, list[list[str]]],
) -> None:
    assert read_built["fred"][4] == [fred.SOURCES.name, str(len(EXPECTED)), "rows"]
    held: pl.DataFrame = _held()
    assert_frame_equal(held, _expected())
    # the later of the release pull (2026-12-05) and the catalog crawl (2026-12-01)
    assert set(held[SOURCED_AT]) == {_RUN}
    assert set(held[AS_AT_DATE]) == {_LANDED}


def test_a_catalog_row_stamped_later_than_the_release_row_sets_the_lineage(
    built_lake: Execute,
) -> None:
    later: datetime = datetime(2026, 12, 8, 9, 30, 15, tzinfo=UTC)
    built_lake(
        f"update {CATALOG['source_releases'].name} "  # noqa: S608
        f"set dd_as_at_date = '{later:%Y-%m-%d %H:%M:%S%z}', "
        f"dd_effective_date = '{later:%Y-%m-%d}', dd_sourced_at = '{later:%Y-%m-%d %H:%M:%S%z}' "
        "where source_id = 22 and id = 50"
    )
    with open_lake("write") as con:
        fred.write_sources(con)  # the reconcile takes the later of the two as well
    held: pl.DataFrame = _held()
    assert held.filter(series_id="PAYEMS").select(
        "dd_effective_date", AS_AT_DATE, SOURCED_AT
    ).rows() == [(later.date(), later, later)]
    # no other row moves
    assert_frame_equal(held.filter(series_id="ICSA"), _expected().filter(series_id="ICSA"))


def test_only_the_current_release_gives_sources(built_lake: Execute) -> None:
    # GDP's earlier release row (to 2026-06-30) is another release in a source of its own
    release: str = RAW["release"].name
    built_lake(
        f"update {release} set id = 18 where series_id = 'GDP' and realtime_end = '2026-06-30'"  # noqa: S608
    )
    with open_lake("write") as con:
        fred.write_sources(con)
    assert _held().filter(series_id="GDP")["source_id"].to_list() == [18]


def test_a_link_that_fred_sends_empty_is_null(built_lake: Execute) -> None:
    built_lake(f"update {CATALOG['sources'].name} set link = '' where id = 19")  # noqa: S608
    with open_lake("write") as con:
        fred.write_sources(con)  # the reconcile reads '' as null too
    assert _held().filter(series_id="FYFSD")["source_link"].to_list() == [None]


@pytest.mark.parametrize(
    ("check", "broken"),
    [
        pytest.param(
            "series_found",  # a cleaned series whose release no source is listed for
            "delete from {source_releases} where id = 180",
            id="release-without-source",
        ),
        pytest.param(
            "series_found",  # a cleaned series whose release was never fetched
            "delete from {release} where series_id = 'ICSA'",
            id="release-missing",
        ),
        pytest.param(
            "series_found",  # a first run, the catalog never crawled: not an empty observations
            "delete from {source_releases}",
            id="catalog-never-crawled",
        ),
        pytest.param(
            "one_current",  # two current releases, whose sources would pass for co-sources
            "update {release} set realtime_end = '9999-12-31', id = 50 where series_id = 'GDP' "
            "and realtime_end = '2026-06-30'",
            id="two-current-releases",
        ),
        pytest.param(
            "unique_key",  # a source listed twice for a release
            "insert into {source_releases} select * from {source_releases} where id = 180",
            id="source-listed-twice",
        ),
        pytest.param(
            "unique_key",  # a source named twice fans its rows out
            "insert into {sources} select * from {sources} where id = 21",
            id="source-named-twice",
        ),
        pytest.param(
            "nulls_where_documented",  # a source the catalog lists but never names
            "delete from {sources} where id = 21",
            id="source-unnamed",
        ),
        pytest.param(
            "nulls_where_documented",  # an empty name is no name
            "update {sources} set name = '' where id = 21",
            id="name-empty",
        ),
        pytest.param(
            "effective_matches_period",  # the UTC day of dd_as_at_date, not another
            "update {release} set dd_effective_date = '2026-12-04' where series_id = 'ICSA'",
            id="release-effective-not-the-as-at-day",
        ),
        pytest.param(
            "effective_matches_period",
            "update {source_releases} set dd_as_at_date = '2026-12-07 01:00:00+00', "
            "dd_effective_date = '2026-12-06' where id = 180",
            id="listing-effective-not-the-as-at-day",
        ),
    ],
)
def test_a_broken_input_fails_its_source_check(  # {source_releases}: raw.fred.catalog's
    built_lake: Execute, check: str, broken: str
) -> None:
    before: pl.DataFrame = _held()  # observations, series and _sources from the unbroken raw
    built_lake(
        broken.format(release=RAW["release"].name, **{n: t.name for n, t in CATALOG.items()})
    )
    with open_lake("write") as con, pytest.raises(AssertionError, match=f"check {check}:"):
        fred.write_sources(con)
    assert_frame_equal(_held(), before)  # refused before any write


def test_the_series_check_names_the_crawl_that_fills_it(built_lake: Execute) -> None:
    built_lake(f"delete from {CATALOG['source_releases'].name} where id = 180")  # noqa: S608
    with (
        open_lake("write") as con,
        pytest.raises(AssertionError, match=r"dd-scrape fred catalog fetch"),
    ):
        fred.write_sources(con)


@pytest.mark.usefixtures("read_built")
def test_a_source_build_that_alters_a_value_fails_its_check() -> None:
    def only(series_id: str, column: str, value: pl.Expr, source: int | None = None) -> pl.Expr:
        """``column`` as ``value`` on the rows of ``series_id`` (of ``source``), else as built."""
        rows: pl.Expr = pl.col("series_id") == series_id
        if source is not None:
            rows &= pl.col("source_id") == source
        return pl.when(rows).then(value).otherwise(pl.col(column)).alias(column)

    with open_lake() as con:
        version: int = snapshot(con)
        built: pl.DataFrame = collect(fred.build_sources(con, version))
        assert fred.SOURCES.staged(built)
        fred.sources_checks(con, built, version)  # as built, it passes
        for check, doctored in (
            ("series_found", built.filter(pl.col("series_id") != "ICSA")),
            ("unique_key", pl.concat([built, built.head(1)])),
            (
                "nulls_where_documented",
                built.with_columns(only("ICSA", "source_name", pl.lit(None, pl.String))),
            ),
            ("nulls_where_documented", built.with_columns(only("ICSA", "source_name", pl.lit("")))),
            (
                "nulls_where_documented",
                built.with_columns(only("SP500", "source_link", pl.lit(""))),
            ),
            (
                "nulls_where_documented",
                built.with_columns(
                    only("ICSA", "dd_sourced_at", pl.lit(None, pl.Datetime("us", "UTC")))
                ),
            ),
            (
                "effective_matches_period",
                built.with_columns(
                    only(
                        "PAYEMS",
                        "dd_effective_date",
                        pl.col("dd_effective_date").dt.offset_by("1d"),
                    )
                ),
            ),
            (  # a co-source raw does not list
                "rows_reconcile",
                built.filter(
                    ~((pl.col("series_id") == "REITMIQ027S") & (pl.col("source_id") == 18))
                ),
            ),
            (  # a source of another release
                "rows_reconcile",
                built.with_columns(only("IORB", "source_id", pl.lit(18, pl.Int64))),
            ),
            (
                "rows_reconcile",
                built.with_columns(only("PAYEMS", "source_name", pl.lit("another"))),
            ),
            (  # a link raw leaves out
                "rows_reconcile",
                built.with_columns(only("SP500", "source_link", pl.lit("http://spglobal.com/"))),
            ),
            (
                "rows_reconcile",
                built.with_columns(only("ICSA", "source_link", pl.lit(None, pl.String))),
            ),
            (  # the lineage of the earlier of the two fact rows, not the later
                "rows_reconcile",
                built.with_columns(
                    only("PAYEMS", "dd_effective_date", pl.lit(_CRAWL.date())),
                    only("PAYEMS", "dd_as_at_date", pl.lit(_CRAWL)),
                    only("PAYEMS", "dd_sourced_at", pl.lit(_CRAWL)),
                ),
            ),
            (
                "rows_reconcile",
                built.with_columns(
                    only("PAYEMS", "dd_sourced_at", pl.col("dd_sourced_at").dt.offset_by("1h"))
                ),
            ),
        ):
            assert fred.SOURCES.staged(doctored)
            with pytest.raises(AssertionError, match=f"check {check}:"):
                fred.sources_checks(con, doctored, version)
