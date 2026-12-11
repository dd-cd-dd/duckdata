"""``lake.data.fred.series.series`` over a real seeded lake: one row per cleaned series, its
lineage the max of its observations', its publications banded, and each check refusing the input it
guards against."""

from collections.abc import Callable, Mapping
from datetime import UTC, date, datetime, timedelta
from typing import Final, NamedTuple

import narwhals as nw
import polars as pl
import pytest
from polars.testing import assert_frame_equal

from dd_clean import fred
from dd_clean._lake import collect
from dd_clean._polars import snapshot
from dd_clean.fred._raw import CATALOG, RAW
from duckdata import SOURCED_AT, open_lake, table

type Execute = Callable[[str], None]

_RUN: Final = datetime(2026, 12, 5, 12, 0, 0, tzinfo=UTC)
"""The second seeded run: the last to download a value of every seeded series."""
_SP500: Final = datetime(2026, 12, 4, 23, 1, 33, tzinfo=UTC)
"""FRED's Last-Modified of the second SP500 pull: the index has no vintage."""
_NSA: Final = ("Not Seasonally Adjusted", "NSA")
_SA: Final = ("Seasonally Adjusted", "SA")


def _at(day: str, hour: int) -> datetime:
    """``day`` at ``hour`` UTC: a vintage's midnight in Chicago (5 under daylight saving time)."""
    return datetime.fromisoformat(day).replace(hour=hour, tzinfo=UTC)


class Row(NamedTuple):
    """What the seeded lake builds one series into; the rest of its row is the same for all: the
    title ``<id>: a title``, ``units_short`` its ``units``, popularity 50, FRED's own
    ``observation_*`` 1776-07-04 to 2026-12-04, ``last_updated`` 2026-12-04 07:48:03 Chicago, no
    ``dd_tags`` and ``dd_sourced_at`` ``_RUN``."""

    series_id: str
    units: str
    frequency: str
    frequency_short: str
    adjustment: tuple[str, str]
    group_popularity: int
    notes: str | None
    first_date: str
    last_date: str
    latest_values: int
    publications: int
    last_publication: str | None
    publication_periodicity: fred.PublicationPeriodicity
    as_at_basis: fred.AsAtBasis
    dd_effective_date: str
    dd_as_at_date: datetime


EXPECTED: Final[tuple[Row, ...]] = (
    # its first vintage is no publication: the one publication leaves no gap
    Row("DFEDTARU", "Percent", "Daily", "D", _NSA, 60, "The target.\n\nSee the FOMC.",
        "2008-12-16", "2026-12-01", 2, 1, "2026-12-02", "none", "vintage", "2026-12-01",
        _at("2026-12-02", 6)),
    Row("FYFSD", "Millions of Dollars", "Annual, Fiscal Year", "A", _NSA, 61, None,
        "2026-09-30", "2026-09-30", 1, 0, None, "none", "first_vintage", "2026-09-30",
        _at("2026-10-09", 5)),
    # two publications 26 days apart; the metadata of its first version is the old name's
    Row("GDP", "Billions of Dollars", "Quarterly", "Q",
        ("Seasonally Adjusted Annual Rate", "SAAR"), 62, None, "2026-04-01", "2026-07-01", 2, 2,
        "2026-11-25", "monthly", "vintage", "2026-07-01", _at("2026-11-25", 6)),
    Row("ICSA", "Number", "Weekly, Ending Saturday", "W", _SA, 63, None, "2026-11-28",
        "2026-11-28", 1, 0, None, "none", "first_vintage", "2026-11-28", _at("2026-12-03", 6)),
    Row("IORB", "Percent", "Daily, 7-Day", "D", _NSA, 64, None, "2026-12-03", "2026-12-03", 1, 0,
        None, "none", "first_vintage", "2026-12-03", _at("2026-12-02", 6)),
    # its last value withdrawn: the period it covers ends before the last it dates; gaps 35, 28
    Row("PAYEMS", "Thousands of Jobs", "Monthly", "M", _SA, 65, "Payroll notes.", "2026-08-01",
        "2026-08-01", 1, 3, "2026-12-05", "monthly", "vintage", "2026-09-01", _at("2026-12-05", 6)),
    # the notes of its current version, not the first's
    Row("REITMIQ027S", "Millions of Dollars", "Quarterly, End of Period", "Q", _NSA, 66,
        "Z.1 notes, relabelled.", "2025-07-01", "2025-10-01", 2, 1, "2026-03-12", "none",
        "vintage", "2025-10-01", _at("2026-03-12", 5)),
    # ALFRED holds no vintage: one pull's Last-Modified, and no realtime to pick a version by
    Row("SP500", "Index", "Daily, Close", "D", _NSA, 67, "Copyright S&P.", "2026-11-06",
        "2026-11-06", 1, 0, None, "none", "last_modified", "2026-11-06", _SP500),
)  # fmt: skip
"""Every row the seeded lake builds into, in key order (``conftest.RAW_FRED``,
``RAW_FRED_CATALOG``)."""


def _expected() -> pl.DataFrame:
    return pl.DataFrame(
        [
            (
                r.series_id, f"{r.series_id}: a title", r.units, r.units, r.frequency,
                r.frequency_short, *r.adjustment, date(1776, 7, 4), date(2026, 12, 4),
                date.fromisoformat(r.first_date), date.fromisoformat(r.last_date),
                r.latest_values, r.publications,
                None if r.last_publication is None else date.fromisoformat(r.last_publication),
                r.publication_periodicity, datetime(2026, 12, 4, 13, 48, 3, tzinfo=UTC), 50,
                r.group_popularity, r.notes, [], r.as_at_basis,
                date.fromisoformat(r.dd_effective_date), r.dd_as_at_date, _RUN,
            )
            for r in EXPECTED
        ],
        schema=nw.Schema(fred.SERIES.schema).to_polars(),
        orient="row",
    )  # fmt: skip


def _held() -> pl.DataFrame:
    with open_lake() as con:
        return pl.DataFrame(con.sql(f"from {fred.SERIES.name} order by series_id"))


def test_write_describes_each_cleaned_series_once(
    read_built: Mapping[str, list[list[str]]],
) -> None:
    assert read_built["fred"][1] == [fred.SERIES.name, str(len(EXPECTED)), "rows"]
    held: pl.DataFrame = _held()
    assert_frame_equal(held, _expected())
    # the run that downloaded the values, never the build's clock nor the metadata's pull
    assert set(held[SOURCED_AT]) == {_RUN}


_UNIFORM: Final = {
    1: "daily", 7: "weekly", 14: "biweekly", 30: "monthly", 91: "quarterly", 182: "semiannual",
    365: "annual", 730: "multiyear",
}  # fmt: skip


@pytest.mark.parametrize(
    ("gaps", "expected"),
    [
        *(
            pytest.param((gap,) * 15, band, id=f"every-{gap}-days")
            for gap, band in _UNIFORM.items()
        ),
        # the oldest gaps are not recent, and two outliers among the recent move no median
        pytest.param(
            (2000, 2000, 2000, *(30,) * 10, 5, 400), "monthly", id="outliers-move-no-median"
        ),
    ],
)
def test_publications_are_counted_and_the_periodicity_is_the_lower_median_of_the_last_13(
    shared_lake: Execute, gaps: tuple[int, ...], expected: fred.PublicationPeriodicity
) -> None:
    # IORB published at 16 vintages ending 2026-12-01, each dating its own day: the first is its
    # first_vintage, no publication, so 15 publications, whose last 13 are recent (12 gaps).
    # Every case replaces IORB's raw rows and both tables whole, so they share one lake
    vintages: list[date] = [date(2026, 12, 1)]
    for gap in reversed(gaps):
        vintages.insert(0, vintages[0] - timedelta(days=gap))
    observations: str = table("raw", "fred.series", "observations")
    shared_lake(f"delete from {observations} where series_id = 'IORB'")  # noqa: S608
    shared_lake(
        f"insert into {observations} values "  # noqa: S608
        + ", ".join(
            f"('IORB', '{v}', '{v}', '4.15', '{v}', '{_RUN.isoformat()}', '{_RUN.isoformat()}')"
            for v in vintages
        )
    )
    with open_lake("write") as con:
        fred.write_observations(con)
        fred.write_series(con)
    iorb: dict[str, object] = _held().filter(series_id="IORB").row(0, named=True)
    assert (iorb["publications"], iorb["last_publication"], iorb["publication_periodicity"]) == (
        15,
        vintages[-1],
        expected,
    )


_TABLES: Final[Mapping[str, str]] = {n: t.name for n, t in {**RAW, **CATALOG}.items()}
"""The raw tables a break names: ``{release_series}`` in a break is ``_TABLES["release_series"]``;
the data table ``{clean}`` is observations."""


@pytest.mark.parametrize(
    ("check", "broken"),
    [
        pytest.param(
            "catalog_found",
            "delete from {release_series} where id = 'ICSA'",
            id="no-release-series",
        ),
        pytest.param(
            "catalog_found",
            "insert into {release_series} select * from {release_series} where id = 'ICSA'",
            id="two-release-series",
        ),
        pytest.param(
            "unique_key",  # two current metadata versions
            "insert into {series} select * from {series} where id = 'GDP' and realtime_end = "
            "'9999-12-31'",
            id="two-current-versions",
        ),
        pytest.param(
            "nulls_where_documented",  # a series with no metadata has no label
            "delete from {series} where id = 'ICSA'",
            id="metadata-missing",
        ),
        pytest.param(
            "nulls_where_documented",
            "update {series} set title = '' where id = 'PAYEMS' and realtime_end = '9999-12-31'",
            id="title-empty-text",
        ),
        pytest.param(
            "effective_matches_period",  # clean observations dated before their own latest value
            "update {clean} set dd_effective_date = '2026-01-01' where series_id = 'ICSA'",
            id="effective-before-last-date",
        ),
        pytest.param(  # a new PAYEMS vintage lands after observations was built
            "lineage_reconcile",
            "insert into {observations} values ('PAYEMS', '2026-12-06', '2026-10-01', "
            "'159700', '2026-10-01', '2026-12-05T12:00:00+00:00', '2026-12-05T12:00:00+00:00')",
            id="observations-stale",
        ),
    ],
)
def test_a_broken_input_fails_its_series_check(
    built_lake: Execute, check: str, broken: str
) -> None:
    before: pl.DataFrame = _held()  # observations and series built from the unbroken raw
    built_lake(
        broken.format(**_TABLES, clean=fred.OBSERVATIONS.name),
    )
    with open_lake("write") as con, pytest.raises(AssertionError, match=f"check {check}:"):
        fred.write_series(con)
    assert_frame_equal(_held(), before)  # refused before any write


def test_the_catalog_check_names_the_fetch_that_fills_it(built_lake: Execute) -> None:
    built_lake(f"delete from {CATALOG['release_series'].name} where id = 'ICSA'")  # noqa: S608
    with open_lake("write") as con, pytest.raises(AssertionError, match=r"dd-scrape fred catalog"):
        fred.write_series(con)


def test_notes_that_fred_sends_empty_are_null(built_lake: Execute) -> None:
    built_lake(f"update {RAW['series'].name} set notes = '' where id in ('PAYEMS', 'ICSA')")  # noqa: S608
    with open_lake("write") as con:
        fred.write_series(con)  # the reconcile reads '' as null too
    held: pl.DataFrame = _held()
    assert held.filter(pl.col("series_id").is_in(["PAYEMS", "ICSA"]))["notes"].to_list() == [
        None,
        None,
    ]
    assert held["notes"].null_count() == len(EXPECTED) - 3  # DFEDTARU, REITMIQ027S, SP500 keep


@pytest.mark.usefixtures("read_built")
def test_a_series_build_that_alters_a_value_fails_its_check() -> None:
    payems: pl.Expr = pl.col("series_id") == "PAYEMS"

    def only(column: str, value: pl.Expr) -> pl.Expr:
        return pl.when(payems).then(value).otherwise(pl.col(column)).alias(column)

    with open_lake() as con:
        version: int = snapshot(con)
        built: pl.DataFrame = collect(fred.build_series(con, version))
        assert fred.SERIES.staged(built)
        fred.series_checks(con, built, version)  # as built, it passes
        for check, doctored in (
            ("unique_key", pl.concat([built, built.head(1)])),
            ("nulls_where_documented", built.with_columns(only("title", pl.lit(None, pl.String)))),
            ("nulls_where_documented", built.with_columns(only("notes", pl.lit("")))),
            (  # a publication without its date
                "nulls_where_documented",
                built.with_columns(only("last_publication", pl.lit(None, pl.Date))),
            ),
            (  # a date without a publication
                "nulls_where_documented",
                built.with_columns(
                    pl.when(pl.col("series_id") == "ICSA")
                    .then(pl.lit(date(2026, 1, 1)))
                    .otherwise(pl.col("last_publication"))
                    .alias("last_publication")
                ),
            ),
            ("nulls_where_documented", built.with_columns(only("as_at_basis", pl.lit("bogus")))),
            (
                "nulls_where_documented",
                built.with_columns(only("publication_periodicity", pl.lit("hourly"))),
            ),
            (
                "effective_matches_period",
                built.with_columns(
                    only("dd_effective_date", pl.col("last_date").dt.offset_by("-1d"))
                ),
            ),
            ("lineage_reconcile", built.slice(1)),
            (
                "lineage_reconcile",
                built.with_columns(only("as_at_basis", pl.lit("first_vintage"))),
            ),
            (
                "coverage_reconcile",
                built.with_columns(only("last_date", pl.col("last_date").dt.offset_by("1d"))),
            ),
            (
                "coverage_reconcile",
                built.with_columns(only("latest_values", pl.col("latest_values") + 1)),
            ),
            (
                "publications_reconcile",
                built.with_columns(only("publications", pl.col("publications") + 1)),
            ),
            (
                "publications_reconcile",
                built.with_columns(
                    only("last_publication", pl.col("last_publication").dt.offset_by("-1d"))
                ),
            ),
            (
                "publications_reconcile",
                built.with_columns(only("publication_periodicity", pl.lit("weekly"))),
            ),
            ("labels_reconcile", built.with_columns(only("title", pl.lit("another")))),
            ("labels_reconcile", built.with_columns(only("notes", pl.lit("another")))),
            (
                "labels_reconcile",
                built.with_columns(only("group_popularity", pl.col("group_popularity") + 1)),
            ),
            (
                "labels_reconcile",
                built.with_columns(only("last_updated", pl.col("last_updated").dt.offset_by("1h"))),
            ),
        ):
            assert fred.SERIES.staged(doctored)
            with pytest.raises(AssertionError, match=f"check {check}:"):
                fred.series_checks(con, doctored, version)
