"""``lake.data.fred.series.meta`` over a real seeded lake: one row per cleaned series, its lineage
the max of its observations', its recent releases banded, and each check refusing the input it
guards against."""

from collections.abc import Callable, Mapping
from datetime import UTC, date, datetime, timedelta
from typing import Final

import polars as pl
import pytest
from polars.testing import assert_frame_equal

from dd_clean import fred
from dd_clean._polars import snapshot
from dd_clean.fred._series import RAW
from dd_scrape.fred import catalog, series
from duckdata import SOURCED_AT, open_lake, table

type Execute = Callable[[str], None]

_RUN: Final = datetime(2026, 12, 5, 12, 0, 0, tzinfo=UTC)
"""The second seeded run: the last to download a value of every seeded series."""
_SP500: Final = datetime(2026, 12, 4, 23, 1, 33, tzinfo=UTC)
"""FRED's Last-Modified of the second SP500 pull: the index has no vintage."""
_LAST: Final = date(9999, 12, 31)
_NSA: Final = ("Not Seasonally Adjusted", "NSA")
_SA: Final = ("Seasonally Adjusted", "SA")
_PUBLIC: Final = "public domain: citation requested"
_H15: Final = (18, "H.15 Selected Interest Rates")


def _at(day: str, hour: int) -> datetime:
    """``day`` at ``hour`` UTC: a vintage's midnight in Chicago (5 under daylight saving time)."""
    return datetime.fromisoformat(day).replace(hour=hour, tzinfo=UTC)


def _days(*days: str) -> list[date]:
    return [date.fromisoformat(d) for d in days]


type Row = tuple[
    str,
    tuple[str, str, str, tuple[str, str]],
    int,
    str,
    tuple[int, str],
    tuple[str, str, int],
    tuple[int, list[date], fred.ReleasePeriodicity],
    fred.AsAtBasis,
    str,
    datetime,
]
"""series_id, (units, frequency, frequency_short, (seasonal_adjustment, _short)),
group_popularity, licence, (release_id, release_name), (first_date, last_date, latest_values),
(releases, recent_releases, release_periodicity), as_at_basis, dd_effective_date, dd_as_at_date.
Every seeded series has the title ``<id>: a title``, ``units_short`` its ``units``, popularity 50,
FRED's own ``observation_*`` 1776-07-04 to 2026-12-04, and ``dd_sourced_at`` ``_RUN``."""
EXPECTED: Final[tuple[Row, ...]] = (
    # its first vintage is no release: the one release leaves no gap
    ("DFEDTARU", ("Percent", "Daily", "D", _NSA), 60, _PUBLIC, _H15,
     ("2008-12-16", "2026-12-01", 2), (1, _days("2026-12-02"), "none"), "vintage", "2026-12-01",
     _at("2026-12-02", 6)),
    ("FYFSD", ("Millions of Dollars", "Annual, Fiscal Year", "A", _NSA), 61, _PUBLIC,
     (86, "Monthly Treasury Statement"), ("2026-09-30", "2026-09-30", 1), (0, [], "none"),
     "first_vintage", "2026-09-30", _at("2026-10-09", 5)),
    # the release as renamed; one gap of 26 days
    ("GDP", ("Billions of Dollars", "Quarterly", "Q",
             ("Seasonally Adjusted Annual Rate", "SAAR")), 62, _PUBLIC,
     (53, "GDP and Personal Income"), ("2026-04-01", "2026-07-01", 2),
     (2, _days("2026-10-30", "2026-11-25"), "monthly"), "vintage", "2026-07-01",
     _at("2026-11-25", 6)),
    ("ICSA", ("Number", "Weekly, Ending Saturday", "W", _SA), 63, _PUBLIC,
     (180, "Unemployment Insurance Weekly Claims Report"), ("2026-11-28", "2026-11-28", 1),
     (0, [], "none"), "first_vintage", "2026-11-28", _at("2026-12-03", 6)),
    ("IORB", ("Percent", "Daily, 7-Day", "D", _NSA), 64, _PUBLIC, _H15,
     ("2026-12-03", "2026-12-03", 1), (0, [], "none"), "first_vintage", "2026-12-03",
     _at("2026-12-02", 6)),
    # its last value withdrawn: the period it covers ends before the last it dates; gaps 35, 28
    ("PAYEMS", ("Thousands of Jobs", "Monthly", "M", _SA), 65, _PUBLIC,
     (50, "Employment Situation"), ("2026-08-01", "2026-08-01", 1),
     (3, _days("2026-10-03", "2026-11-07", "2026-12-05"), "monthly"), "vintage", "2026-09-01",
     _at("2026-12-05", 6)),
    ("REITMIQ027S", ("Millions of Dollars", "Quarterly, End of Period", "Q", _NSA), 66, _PUBLIC,
     (52, "Z.1 Financial Accounts of the United States"), ("2025-07-01", "2025-10-01", 2),
     (1, _days("2026-03-12"), "none"), "vintage", "2025-10-01", _at("2026-03-12", 5)),
    ("SP500", ("Index", "Daily, Close", "D", _NSA), 67, "copyrighted: pre-approval required",
     (321, "S&P Market Indices"), ("2026-11-06", "2026-11-06", 1), (0, [], "none"),
     "last_modified", "2026-11-06", _SP500),
)  # fmt: skip
"""Every row the seeded lake builds into, in key order (``conftest.RAW_FRED``,
``RAW_FRED_CATALOG``)."""
_SCALARS: Final = [
    c for c, d in fred.META.schema.items() if not isinstance(d, pl.List) or c == "recent_releases"
]
"""The columns ``EXPECTED`` states: all but the nested lists of structs and ``tags``."""


def _held() -> pl.DataFrame:
    with open_lake() as con:
        return pl.DataFrame(con.sql(f"from {fred.META.name} order by series_id"))


def _cell(held: pl.DataFrame, series_id: str, column: str) -> list[dict[str, object]]:
    """The list of structs ``column`` holds for ``series_id``, as dicts."""
    (cell,) = held.filter(series_id=series_id)[column].to_list()
    return cell


def test_write_describes_each_cleaned_series_once(lake: Execute) -> None:
    with open_lake("write") as con:
        fred.write_observations(con)
        assert fred.write_meta(con) == len(EXPECTED)
        inlined: list[tuple[object, ...]] = con.sql(
            "select t.table_name, count(i.table_id) from __ducklake_metadata_lake.ducklake_table "
            "t left join __ducklake_metadata_lake.ducklake_inlined_data_tables i using "
            "(table_id) where t.end_snapshot is null and t.schema_id = (select schema_id from "
            "__ducklake_metadata_lake.ducklake_table where table_name = 'meta' and end_snapshot "
            "is null) group by all order by all"
        ).fetchall()
    # V19 turned inlining off for the schema before the create: no inlined table for meta, whose
    # nested columns dd_flock could not publish from one; observations, older, keeps its own
    assert inlined == [("meta", 0), ("observations", 1)]
    held: pl.DataFrame = _held()
    assert_frame_equal(
        held.select(_SCALARS),
        pl.DataFrame(
            [
                (
                    s, f"{s}: a title", units, units, frequency, frequency_short, *adjustment,
                    datetime(2026, 12, 4, 13, 48, 3, tzinfo=UTC), 50, group_popularity, licence,
                    *release, *_days(first, last), values, date(1776, 7, 4), date(2026, 12, 4),
                    *recent, basis, date.fromisoformat(effective), as_at, _RUN,
                )
                for s, (units, frequency, frequency_short, adjustment), group_popularity, licence,
                release, (first, last, values), recent, basis, effective, as_at in EXPECTED
            ],
            schema={c: fred.META.schema[c] for c in _SCALARS},
            orient="row",
        ),
    )  # fmt: skip
    # the run that downloaded the values, never the build's clock nor the metadata's pull
    assert set(held[SOURCED_AT]) == {_RUN}
    assert held["tags"].to_list() == [[]] * len(EXPECTED)
    # PAYEMS' units changed and its notes did not: two versions, one interval of notes
    assert _cell(held, "PAYEMS", "versions") == [
        {"realtime_start": date(2026, 9, 10), "realtime_end": date(2026, 10, 31),
         "title": "PAYEMS: a title", "units": "Thousands of Persons",
         "units_short": "Thousands of Persons", "frequency": "Monthly",
         "seasonal_adjustment": "Seasonally Adjusted", "seasonal_adjustment_short": "SA"},
        {"realtime_start": date(2026, 11, 1), "realtime_end": _LAST,
         "title": "PAYEMS: a title", "units": "Thousands of Jobs",
         "units_short": "Thousands of Jobs", "frequency": "Monthly",
         "seasonal_adjustment": "Seasonally Adjusted", "seasonal_adjustment_short": "SA"},
    ]  # fmt: skip
    assert _cell(held, "PAYEMS", "notes") == [
        {"realtime_start": date(2026, 9, 10), "realtime_end": _LAST, "text": "Payroll notes."}
    ]
    assert _cell(held, "REITMIQ027S", "notes") == [
        {"realtime_start": date(2020, 9, 21), "realtime_end": date(2026, 1, 8),
         "text": "Z.1 notes."},
        {"realtime_start": date(2026, 1, 9), "realtime_end": _LAST,
         "text": "Z.1 notes, relabelled."},
    ]  # fmt: skip
    assert _cell(held, "DFEDTARU", "notes")[0]["text"] == "The target.\n\nSee the FOMC."
    assert _cell(held, "ICSA", "notes") == []  # no notes in any version
    assert [(r["realtime_start"], r["realtime_end"], r["name"]) for r in
            _cell(held, "GDP", "release_history")] == [
        (date(2026, 1, 1), date(2026, 6, 30), "Gross Domestic Product"),
        (date(2026, 7, 1), _LAST, "GDP and Personal Income"),
    ]  # fmt: skip
    # SP500: ALFRED holds no interval, and FRED's empty release notes read as null
    assert _cell(held, "SP500", "release_history") == [
        {"realtime_start": None, "realtime_end": None, "id": 321, "name": "S&P Market Indices",
         "press_release": True, "link": "http://spglobal.com/", "notes": None}
    ]  # fmt: skip
    assert _cell(held, "SP500", "notes") == [
        {"realtime_start": None, "realtime_end": None, "text": "Copyright S&P."}
    ]
    assert _cell(held, "SP500", "sources") == [
        {"id": 57, "name": "S&P Dow Jones Indices LLC", "link": None, "notes": "Index data."}
    ]
    assert [s["id"] for s in _cell(held, "REITMIQ027S", "sources")] == [1, 18]
    assert _cell(held, "GDP", "categories") == [
        {"id": 106, "path": ["National Accounts", "GDP/GNP"]},
        {"id": 32992, "path": ["National Accounts"]},
    ]
    assert _cell(held, "IORB", "categories") == [
        {"id": 22, "path": ["Money, Banking, & Finance", "Interest Rates"]}
    ]
    assert _cell(held, "SP500", "fred_tags") == [
        {"group_id": "cc", "name": "copyrighted: pre-approval required"},
        {"group_id": "freq", "name": "daily"},
    ]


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
def test_recent_releases_are_the_last_13_and_the_periodicity_their_lower_median(
    lake: Execute, gaps: tuple[int, ...], expected: fred.ReleasePeriodicity
) -> None:
    # IORB published at 16 vintages ending 2026-12-01, each dating its own day: the first is its
    # first_vintage, no release, so 15 releases, whose last 13 are recent (12 gaps)
    vintages: list[date] = [date(2026, 12, 1)]
    for gap in reversed(gaps):
        vintages.insert(0, vintages[0] - timedelta(days=gap))
    observations: str = table("raw", "fred.series", "observations")
    lake(f"delete from {observations} where series_id = 'IORB'")  # noqa: S608
    lake(
        f"insert into {observations} values "  # noqa: S608
        + ", ".join(
            f"('IORB', '{v}', '{v}', '4.15', '{v}', '{_RUN.isoformat()}', '{_RUN.isoformat()}')"
            for v in vintages
        )
    )
    with open_lake("write") as con:
        fred.write_observations(con)
        fred.write_meta(con)
    iorb: dict[str, object] = _held().filter(series_id="IORB").row(0, named=True)
    assert (iorb["releases"], iorb["recent_releases"], iorb["release_periodicity"]) == (
        15,
        vintages[-13:],
        expected,
    )


_TABLES: Final[Mapping[series.Table | catalog.Table, str]] = {
    **RAW,
    **{n: table("raw", "fred.catalog", n) for n in catalog.SWEEPS},
}
"""The raw tables a break names: ``{release}`` in a break is ``_TABLES["release"]``."""


@pytest.mark.parametrize(
    ("check", "broken"),
    [
        pytest.param(
            "catalog_found",
            "delete from {category_series} where id = 'GDP'",
            id="category-series-missing",
        ),
        pytest.param(
            "catalog_found",
            "delete from {release_series} where id = 'ICSA'",
            id="release-series-missing",
        ),
        pytest.param(
            "catalog_found",
            "delete from {source_releases} where id = 50",
            id="source-release-missing",
        ),  # PAYEMS' release
        # Interest Rates' parent is not in the tree
        pytest.param(
            "catalog_found",
            "update {category_children} set parent_id = 999999 where id = 22",
            id="category-parent-orphaned",
        ),
        pytest.param(
            "one_licence",
            (
                "insert into {tags} select * replace ('another' as name) from {tags} "
                "where series_id = 'GDP' and group_id = 'cc'"
            ),
            id="second-licence",
        ),
        pytest.param(
            "unique_key",  # two current releases
            (
                "insert into {release} select * from {release} "
                "where series_id = 'GDP' and realtime_end = '9999-12-31'"
            ),
            id="two-current-releases",
        ),
        pytest.param(
            "nulls_where_documented",
            "delete from {release} where series_id = 'ICSA'",
            id="release-missing",
        ),
        pytest.param(
            "nulls_where_documented",  # a vintaged series' release with no realtime
            (
                "update {release} set realtime_start = null, realtime_end = null "
                "where series_id = 'GDP' and realtime_end = '9999-12-31'"
            ),
            id="vintaged-release-without-realtime",
        ),
        # series notes are not read '' as null: an empty text
        pytest.param(
            "nulls_where_documented",
            "update {series} set notes = '' where id = 'PAYEMS'",
            id="notes-empty-text",
        ),
        pytest.param(
            "intervals_contiguous",
            (
                "update {release} set realtime_end = '2026-06-29' "
                "where series_id = 'GDP' and realtime_start = '2026-01-01'"
            ),
            id="release-intervals-gap",
        ),
        pytest.param(  # a new PAYEMS vintage lands after observations was built
            "lineage_reconcile",
            (
                "insert into {observations} values ('PAYEMS', '2026-12-06', '2026-10-01', "
                "'159700', '2026-10-01', '2026-12-05T12:00:00+00:00', '2026-12-05T12:00:00+00:00')"
            ),
            id="observations-stale",
        ),
    ],
)
def test_a_broken_input_fails_its_meta_check(lake: Execute, check: str, broken: str) -> None:
    with open_lake("write") as con:
        fred.write_observations(con)
    lake(broken.format(**_TABLES))
    with open_lake("write") as con, pytest.raises(AssertionError, match=f"check {check}:"):
        fred.write_meta(con)
    assert _held().is_empty()  # refused before any write


def test_a_series_fred_gives_no_licence_has_licence_unstated(lake: Execute) -> None:
    # FRED tags 24 Z.1 series with no cc
    lake(f"delete from {RAW['tags']} where series_id = 'ICSA' and group_id = 'cc'")  # noqa: S608
    with open_lake("write") as con:
        fred.write_observations(con)
        fred.write_meta(con)
    held: pl.DataFrame = _held()
    assert held.filter(series_id="ICSA")["licence"].to_list() == ["unstated"]
    assert "unstated" not in held.filter(pl.col("series_id") != "ICSA")["licence"]


def test_a_meta_build_that_alters_a_value_fails_its_reconcile(lake: Execute) -> None:
    with open_lake("write") as con:
        fred.write_observations(con)
    payems: pl.Expr = pl.col("series_id") == "PAYEMS"
    with open_lake() as con:
        version: int = snapshot(con)
        built: pl.DataFrame = fred.build_meta(con, version).collect()
        fred.meta_checks(con, built, version)  # as built, it passes
        for check, doctored in (
            ("lineage_reconcile", built.slice(1)),
            (
                "coverage_reconcile",
                built.with_columns(
                    last_date=pl.when(payems)
                    .then(pl.col("last_date").dt.offset_by("1d"))
                    .otherwise(pl.col("last_date"))
                ),
            ),
            (
                "releases_reconcile",
                built.with_columns(
                    recent_releases=pl.when(payems)
                    .then(pl.col("recent_releases").list.slice(1))
                    .otherwise(pl.col("recent_releases"))
                ),
            ),
            (
                "releases_reconcile",
                built.with_columns(
                    release_periodicity=pl.when(payems)
                    .then(pl.lit("weekly"))
                    .otherwise(pl.col("release_periodicity"))
                ),
            ),
            (
                "labels_reconcile",
                built.with_columns(
                    title=pl.when(payems).then(pl.lit("another")).otherwise(pl.col("title"))
                ),
            ),
            (
                "effective_matches_period",
                built.with_columns(
                    dd_effective_date=pl.when(payems)
                    .then(pl.col("last_date").dt.offset_by("-1d"))
                    .otherwise(pl.col("dd_effective_date"))
                ),
            ),
            (
                "nulls_where_documented",
                built.with_columns(
                    notes=pl.when(payems)
                    .then(
                        pl.col("notes").list.eval(
                            pl.element().struct.with_fields(text=pl.lit(None, pl.String()))
                        )
                    )
                    .otherwise(pl.col("notes"))
                ),
            ),
        ):
            with pytest.raises(AssertionError, match=f"check {check}:"):
                fred.meta_checks(con, doctored, version)
