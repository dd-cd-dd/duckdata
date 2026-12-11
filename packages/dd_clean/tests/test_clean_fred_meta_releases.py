"""``lake.data.fred.series._releases`` over a real seeded lake: one row per release interval of each
cleaned series, with the lineage of the raw row it states, and each check refusing the input it
guards against."""

from collections.abc import Callable, Mapping
from datetime import UTC, date, datetime
from typing import Final, NamedTuple

import narwhals as nw
import polars as pl
import pytest
from polars.testing import assert_frame_equal

from dd_clean import fred
from dd_clean._lake import collect
from dd_clean._polars import snapshot
from dd_clean.fred._raw import RAW
from dd_scrape.fred import series
from duckdata import AS_AT_DATE, SOURCED_AT, open_lake

type Execute = Callable[[str], None]

_RUN: Final = datetime(2026, 12, 5, 12, 0, 0, tzinfo=UTC)
"""The second seeded run, which landed every seeded release row."""
_LANDED: Final = datetime(2026, 12, 5, 12, 0, 40, tzinfo=UTC)
"""FRED's ``Last-Modified`` of those responses, so their ``dd_as_at_date``."""
_LAST: Final = date.fromisoformat(series.LAST)


class Row(NamedTuple):
    """One release row of the seeded lake; every row has the lineage ``_RUN`` and ``_LANDED``
    (its UTC day, 2026-12-05, as ``dd_effective_date``)."""

    series_id: str
    realtime_start: str | None
    realtime_end: str | None
    current: bool
    release_id: int
    release_name: str
    release_link: str
    release_notes: str | None


_H15: Final = (18, "H.15 Selected Interest Rates")
EXPECTED: Final[tuple[Row, ...]] = (
    Row("DFEDTARU", "2012-01-01", series.LAST, True, *_H15, "http://fed.gov/h15/", None),
    Row("FYFSD", "2026-01-01", series.LAST, True, 86, "Monthly Treasury Statement",
        "http://treasury.gov/mts/", None),
    # one release, renamed: two contiguous rows, the second current; the notes carried on
    Row("GDP", "2026-01-01", "2026-06-30", False, 53, "Gross Domestic Product",
        "http://bea.gov/gdp/", "GDP notes."),
    Row("GDP", "2026-07-01", series.LAST, True, 53, "GDP and Personal Income",
        "http://bea.gov/gdp/", "GDP notes."),
    Row("ICSA", "2020-01-01", series.LAST, True, 180,
        "Unemployment Insurance Weekly Claims Report", "http://dol.gov/ui/", None),
    Row("IORB", "2021-07-29", series.LAST, True, *_H15, "http://fed.gov/h15/", None),
    Row("PAYEMS", "2026-09-10", series.LAST, True, 50, "Employment Situation",
        "http://bls.gov/ces/", None),
    Row("REITMIQ027S", "2020-09-21", series.LAST, True, 52,
        "Z.1 Financial Accounts of the United States", "http://fed.gov/z1/", None),
    # ALFRED holds no vintage: no realtime, still current; FRED's empty notes read as null
    Row("SP500", None, None, True, 321, "S&P Market Indices", "http://spglobal.com/", None),
)  # fmt: skip
"""Every row the seeded lake builds into, in key order (``conftest.RAW_FRED["release"]``)."""


def _date(day: str | None) -> date | None:
    return None if day is None else date.fromisoformat(day)


def _expected() -> pl.DataFrame:
    return pl.DataFrame(
        [
            (
                r.series_id, _date(r.realtime_start), _date(r.realtime_end), r.current,
                r.release_id, r.release_name, r.release_link, r.release_notes, _LANDED.date(),
                _LANDED, _RUN,
            )
            for r in EXPECTED
        ],
        schema=nw.Schema(fred.RELEASES.schema).to_polars(),
        orient="row",
    )  # fmt: skip


def _held() -> pl.DataFrame:
    with open_lake() as con:
        return pl.DataFrame(
            con.sql(f"from {fred.RELEASES.name} order by series_id, realtime_start")
        )


def test_write_holds_each_release_row_of_each_cleaned_series(
    read_built: Mapping[str, list[list[str]]],
) -> None:
    assert read_built["fred"][2] == [fred.RELEASES.name, str(len(EXPECTED)), "rows"]
    held: pl.DataFrame = _held()
    assert_frame_equal(held, _expected())
    # one current row for each of the series, dated or not
    assert held.filter("current")["series_id"].to_list() == list(
        dict.fromkeys(r.series_id for r in EXPECTED)
    )
    # the lineage of the raw rows: the release response and the run that pulled it
    assert set(held[SOURCED_AT]) == {_RUN}
    assert set(held[AS_AT_DATE]) == {_LANDED}


def test_text_that_fred_sends_empty_is_null(built_lake: Execute) -> None:
    release: str = RAW["release"].name
    built_lake(f"update {release} set link = '' where series_id = 'ICSA'")  # noqa: S608
    built_lake(f"update {release} set notes = '' where series_id = 'GDP'")  # noqa: S608
    with open_lake("write") as con:
        fred.write_releases(con)  # the reconcile reads '' as null too
    held: pl.DataFrame = _held()
    assert held.filter(series_id="ICSA")["release_link"].to_list() == [None]
    assert held.filter(series_id="GDP")["release_notes"].to_list() == [None, None]


def test_a_new_interval_is_a_new_row_and_the_one_before_stops_being_current(
    built_lake: Execute,
) -> None:
    release: str = RAW["release"].name
    built_lake(
        f"insert into {release} select series_id, id, '2027-01-01', realtime_end, name, "  # noqa: S608
        f"press_release, link, notes, dd_effective_date, dd_as_at_date, dd_sourced_at "
        f"from {release} where series_id = 'PAYEMS'"
    )
    built_lake(
        f"update {release} set realtime_end = '2026-12-31' where series_id = 'PAYEMS' and "  # noqa: S608
        "realtime_start = '2026-09-10'"
    )
    with open_lake("write") as con:
        fred.write_releases(con)
    payems: pl.DataFrame = _held().filter(series_id="PAYEMS")
    assert payems.select("realtime_start", "realtime_end", "current").rows() == [
        (date(2026, 9, 10), date(2026, 12, 31), False),
        (date(2027, 1, 1), _LAST, True),
    ]


@pytest.mark.parametrize(
    ("check", "broken"),
    [
        pytest.param(
            "series_found",  # a cleaned series whose release was never fetched
            "delete from {release} where series_id = 'ICSA'",
            id="release-missing",
        ),
        pytest.param(
            "series_found",  # no release fetched at all: not an empty observations
            "delete from {release}",
            id="releases-never-fetched",
        ),
        pytest.param(
            "unique_key",
            "insert into {release} select * from {release} where series_id = 'GDP' and "
            "realtime_end = '9999-12-31'",
            id="two-rows-one-interval",
        ),
        pytest.param(
            "unique_key",  # a second row of a series with no realtime
            "insert into {release} select * from {release} where series_id = 'SP500'",
            id="two-rows-without-realtime",
        ),
        pytest.param(
            "nulls_where_documented",  # a vintaged series with no interval
            "update {release} set realtime_start = null, realtime_end = null where series_id = "
            "'PAYEMS'",
            id="vintaged-series-without-realtime",
        ),
        pytest.param(
            "nulls_where_documented",  # a series ALFRED lacks, given an interval
            "update {release} set realtime_start = '2026-01-01', realtime_end = '9999-12-31' "
            "where series_id = 'SP500'",
            id="undated-series-with-realtime",
        ),
        pytest.param(
            "nulls_where_documented",
            "update {release} set realtime_end = null where series_id = 'ICSA'",
            id="start-without-end",
        ),
        pytest.param(
            "nulls_where_documented",
            "update {release} set name = '' where series_id = 'ICSA'",
            id="release-name-empty",
        ),
        pytest.param(
            "nulls_where_documented",  # starts after it ends
            "update {release} set realtime_start = '2026-02-01', realtime_end = '2026-01-15' "
            "where series_id = 'GDP' and realtime_start = '2026-01-01'",
            id="interval-backwards",
        ),
        pytest.param(
            "intervals_contiguous",  # a day of no release
            "update {release} set realtime_end = '2026-06-29' where series_id = 'GDP' and "
            "realtime_start = '2026-01-01'",
            id="interval-gap",
        ),
        pytest.param(
            "intervals_contiguous",  # an interval over two days
            "update {release} set realtime_end = '2026-07-01' where series_id = 'GDP' and "
            "realtime_start = '2026-01-01'",
            id="interval-overlap",
        ),
        pytest.param(
            "intervals_contiguous",  # the last interval ends before FRED's end of time
            "update {release} set realtime_end = '2026-12-31' where series_id = 'PAYEMS'",
            id="last-interval-ends",
        ),
        pytest.param(
            "effective_matches_period",  # the UTC day of dd_as_at_date, not another
            "update {release} set dd_effective_date = '2026-12-04' where series_id = 'ICSA'",
            id="effective-not-the-as-at-day",
        ),
    ],
)
def test_a_broken_input_fails_its_release_check(  # {release} is raw.fred.series.release
    built_lake: Execute, check: str, broken: str
) -> None:
    before: pl.DataFrame = _held()  # observations, series and _releases from the unbroken raw
    built_lake(broken.format(**{n: t.name for n, t in RAW.items()}))
    with open_lake("write") as con, pytest.raises(AssertionError, match=f"check {check}:"):
        fred.write_releases(con)
    assert_frame_equal(_held(), before)  # refused before any write


def test_the_series_check_names_the_fetch_that_fills_it(built_lake: Execute) -> None:
    built_lake(f"delete from {RAW['release'].name} where series_id = 'ICSA'")  # noqa: S608
    with open_lake("write") as con, pytest.raises(AssertionError, match=r"dd-scrape fred series"):
        fred.write_releases(con)


@pytest.mark.usefixtures("read_built")
def test_a_release_build_that_alters_a_value_fails_its_check() -> None:
    def only(series_id: str, column: str, value: pl.Expr, start: date | None = None) -> pl.Expr:
        """``column`` as ``value`` on the rows of ``series_id`` (from ``start``), else as built."""
        rows: pl.Expr = pl.col("series_id") == series_id
        if start is not None:
            rows &= pl.col("realtime_start") == start
        return pl.when(rows).then(value).otherwise(pl.col(column)).alias(column)

    with open_lake() as con:
        version: int = snapshot(con)
        built: pl.DataFrame = collect(fred.build_releases(con, version))
        assert fred.RELEASES.staged(built)
        fred.releases_checks(con, built, version)  # as built, it passes
        reordered: pl.DataFrame = built.reverse()
        assert fred.RELEASES.staged(reordered)
        fred.releases_checks(con, reordered, version)  # in any row order
        gdp: date = date(2026, 1, 1)
        for check, doctored in (
            ("series_found", built.filter(pl.col("series_id") != "ICSA")),
            ("unique_key", pl.concat([built, built.head(1)])),
            (
                "nulls_where_documented",
                built.with_columns(only("ICSA", "release_name", pl.lit(None, pl.String))),
            ),
            (
                "nulls_where_documented",
                built.with_columns(only("ICSA", "release_link", pl.lit(""))),
            ),
            (  # a date without its pair
                "nulls_where_documented",
                built.with_columns(only("SP500", "realtime_end", pl.lit(_LAST))),
            ),
            (  # a vintaged series with no interval at all
                "nulls_where_documented",
                built.with_columns(
                    only("PAYEMS", "realtime_start", pl.lit(None, pl.Date)),
                    only("PAYEMS", "realtime_end", pl.lit(None, pl.Date)),
                ),
            ),
            (  # an interval for a series ALFRED lacks
                "nulls_where_documented",
                built.with_columns(
                    only("SP500", "realtime_start", pl.lit(gdp)),
                    only("SP500", "realtime_end", pl.lit(_LAST)),
                ),
            ),
            (
                "nulls_where_documented",
                built.with_columns(
                    only("PAYEMS", "realtime_end", pl.col("realtime_start").dt.offset_by("-1d"))
                ),
            ),
            (
                "intervals_contiguous",
                built.with_columns(
                    only("GDP", "realtime_end", pl.lit(date(2026, 6, 29)), start=gdp)
                ),
            ),
            (  # the last interval ends before FRED's end of time (its row stays current)
                "intervals_contiguous",
                built.with_columns(only("ICSA", "realtime_end", pl.lit(date(2026, 12, 31)))),
            ),
            (  # no current row, or two
                "one_current",
                built.with_columns(only("DFEDTARU", "current", pl.lit(False))),
            ),
            ("one_current", built.with_columns(only("GDP", "current", pl.lit(True)))),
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
            (  # a row raw does not hold
                "rows_reconcile",
                built.filter(~((pl.col("series_id") == "GDP") & (pl.col("realtime_start") == gdp))),
            ),
            (
                "rows_reconcile",
                built.with_columns(only("PAYEMS", "release_id", pl.col("release_id") + 1)),
            ),
            (
                "rows_reconcile",
                built.with_columns(only("PAYEMS", "release_name", pl.lit("another"))),
            ),
            (  # notes raw leaves out
                "rows_reconcile",
                built.with_columns(only("ICSA", "release_notes", pl.lit("invented"))),
            ),
            (
                "rows_reconcile",
                built.with_columns(only("ICSA", "release_link", pl.lit(None, pl.String))),
            ),
            (
                "rows_reconcile",
                built.with_columns(
                    only("PAYEMS", "dd_sourced_at", pl.col("dd_sourced_at").dt.offset_by("1h"))
                ),
            ),
        ):
            assert fred.RELEASES.staged(doctored)
            with pytest.raises(AssertionError, match=f"check {check}:"):
                fred.releases_checks(con, doctored, version)
