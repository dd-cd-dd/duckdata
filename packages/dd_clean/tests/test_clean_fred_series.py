"""``lake.data.fred.series.observations`` over a real seeded lake: every value version dated by its
own vintage and period, and each check refusing the raw quirk it guards against."""

from collections.abc import Callable, Mapping
from datetime import UTC, date, datetime
from typing import Final

import narwhals as nw
import polars as pl
import pytest
from polars.testing import assert_frame_equal

from dd_clean import fred
from dd_clean._polars import snapshot
from dd_clean.fred._raw import CATALOG, RAW
from dd_scrape.fred import catalog, series
from duckdata import SOURCED_AT, open_lake, table

type Execute = Callable[[str], None]

_RUN: Final = (
    datetime(2026, 11, 7, 16, 51, 5, tzinfo=UTC),
    datetime(2026, 12, 5, 12, 0, 0, tzinfo=UTC),
)
"""The ``dd_sourced_at`` of the two seeded runs."""
_CDT: Final = 5  # the UTC hour of midnight in Chicago under daylight saving time
_CST: Final = 6


def _at(day: str, hour: int) -> datetime:
    """``day`` at ``hour`` UTC: a vintage's midnight in Chicago."""
    return datetime.fromisoformat(day).replace(hour=hour, tzinfo=UTC)


_PERSONS: Final = ("Thousands of Persons", "SA")
_JOBS: Final = ("Thousands of Jobs", "SA")
_GDP: Final = ("Billions of Dollars", "SAAR")
_RATE: Final = ("Percent", "NSA")
_REIT: Final = ("Millions of Dollars", "NSA")
_INDEX: Final = ("Index", "NSA")
_SP500: Final = (  # FRED's Last-Modified of each SP500 pull: the index has no vintage
    datetime(2026, 11, 6, 21, 5, 0, tzinfo=UTC),
    datetime(2026, 12, 4, 23, 1, 33, tzinfo=UTC),
)
type Row = tuple[str, str, tuple[str, str], float | None, bool, str, datetime, datetime]
"""series_id, date, (units, seasonal_adjustment_short), value, latest, as_at_basis, dd_as_at_date,
dd_sourced_at: the row's ``dd_effective_date`` is its ``date``."""
EXPECTED: Final[tuple[Row, ...]] = (
    ("DFEDTARU", "2008-12-16", _RATE, 0.25, True, "first_vintage", _at("2008-12-17", _CST),
     _RUN[0]),
    ("DFEDTARU", "2026-12-01", _RATE, 4.0, True, "vintage", _at("2026-12-02", _CST), _RUN[1]),
    # a fiscal year is dated at its end, not on day 1
    ("FYFSD", "2026-09-30", ("Millions of Dollars", "NSA"), -1775000.0, True, "first_vintage",
     _at("2026-10-09", _CDT), _RUN[1]),
    ("GDP", "2026-04-01", _GDP, 30000.1, True, "first_vintage", _at("2026-07-30", _CDT), _RUN[0]),
    ("GDP", "2026-07-01", _GDP, 30500.2, False, "vintage", _at("2026-10-30", _CDT), _RUN[0]),
    ("GDP", "2026-07-01", _GDP, 30510.3, True, "vintage", _at("2026-11-25", _CST), _RUN[1]),
    ("ICSA", "2026-11-28", ("Number", "SA"), 216000.0, True, "first_vintage",
     _at("2026-12-03", _CST), _RUN[1]),
    ("IORB", "2026-12-03", _RATE, 4.15, True, "first_vintage", _at("2026-12-02", _CST), _RUN[1]),
    ("PAYEMS", "2026-08-01", _PERSONS, 159400.0, True, "first_vintage",
     _at("2026-09-05", _CDT), _RUN[0]),
    # the second run's row of one vintage wins; each version carries its own units
    ("PAYEMS", "2026-09-01", _PERSONS, 159520.0, False, "vintage", _at("2026-10-03", _CDT),
     _RUN[1]),
    ("PAYEMS", "2026-09-01", _JOBS, 159550.0, False, "vintage", _at("2026-11-07", _CST), _RUN[1]),
    ("PAYEMS", "2026-09-01", _JOBS, None, True, "vintage", _at("2026-12-05", _CST), _RUN[1]),
    # its versions differ only in frequency ("Quarterly", "Quarterly, End of Period"): one period
    ("REITMIQ027S", "2025-07-01", _REIT, 41000.0, True, "first_vintage", _at("2025-12-11", _CST),
     _RUN[1]),
    ("REITMIQ027S", "2025-10-01", _REIT, 42000.0, True, "vintage", _at("2026-03-12", _CDT),
     _RUN[1]),
    ("SP500", "2026-11-06", _INDEX, 6700.1, False, "last_modified", _SP500[0], _RUN[0]),
    ("SP500", "2026-11-06", _INDEX, 6700.5, True, "last_modified", _SP500[1], _RUN[1]),
)  # fmt: skip
"""Every row the seeded raw builds into, in key order."""


def test_write_dates_each_value_by_its_vintage_and_its_period(
    read_built: Mapping[str, list[list[str]]], raw_fred: Mapping[series.Table, pl.DataFrame]
) -> None:
    assert read_built["fred"][0] == [fred.OBSERVATIONS.name, str(len(EXPECTED)), "rows"]
    with open_lake() as con:
        held: pl.DataFrame = pl.DataFrame(
            con.sql(f"from {fred.OBSERVATIONS.name} order by series_id, date, dd_as_at_date")
        )
    assert_frame_equal(
        held,
        pl.DataFrame(
            [
                (
                    s,
                    date.fromisoformat(d),
                    *labels,
                    v,
                    latest,
                    basis,
                    date.fromisoformat(d),
                    at,
                    src,
                )
                for s, d, labels, v, latest, basis, at, src in EXPECTED
            ],
            schema=nw.Schema(fred.OBSERVATIONS.schema).to_polars(),
            orient="row",
        ),
    )
    # the run that downloaded each value, never the build's clock
    assert set(held[SOURCED_AT]) == set(raw_fred["observations"][SOURCED_AT]) == set(_RUN)


@pytest.mark.parametrize(
    ("check", "broken"),
    [
        pytest.param(
            "unique_key",
            "insert into {o} select * replace ('0' as value) from {o} where series_id = 'ICSA'",
            id="duplicate-key",
        ),
        pytest.param(
            "values_numeric",
            "update {o} set value = '1,234.5' where series_id = 'PAYEMS'",
            id="value-not-numeric",
        ),
        pytest.param(
            "effective_matches_period",  # a month dated mid-month
            (
                "update {o} set date = '2026-09-15', dd_effective_date = '2026-09-15' "
                "where series_id = 'PAYEMS' and date = '2026-09-01'"
            ),
            id="month-dated-mid-month",
        ),
        pytest.param(
            "effective_matches_period",  # a quarter starting in August
            (
                "update {o} set date = '2026-08-01', dd_effective_date = '2026-08-01' "
                "where series_id = 'GDP'"
            ),
            id="quarter-starting-in-august",
        ),
        pytest.param(
            "effective_matches_period",  # a fiscal year dated by its first day, not its last
            (
                "update {o} set date = '2025-10-01', dd_effective_date = '2025-10-01' "
                "where series_id = 'FYFSD'"
            ),
            id="fiscal-year-dated-by-first-day",
        ),
        pytest.param(
            "effective_matches_period",
            "update {o} set dd_effective_date = '2026-09-02' where series_id = 'PAYEMS'",
            id="effective-date-off-date",
        ),
        pytest.param(
            "effective_matches_period",
            "update {s} set frequency_short = 'NA' where id = 'GDP'",
            id="frequency-unknown",
        ),
        pytest.param(
            "effective_matches_period",  # a series whose versions differ in frequency_short
            (
                "update {s} set frequency_short = 'M' "
                "where id = 'REITMIQ027S' and realtime_end = '9999-12-31'"
            ),
            id="versions-disagree-on-frequency",
        ),
        pytest.param(
            "labels_found", "delete from {s} where id = 'ICSA'", id="series-metadata-missing"
        ),
        pytest.param(
            "vintages_or_none",  # the latest vintage only
            (
                "update {o} set realtime_start = null "
                "where series_id = 'PAYEMS' and realtime_start = '2026-12-05'"
            ),
            id="only-the-latest-vintage",
        ),
        pytest.param(
            "as_at_not_after_snapshot",  # a vintage after the lake held it
            "update {o} set realtime_start = '2099-01-01' where series_id = 'IORB'",
            id="vintage-after-snapshot",
        ),
        pytest.param(
            "as_at_not_after_snapshot",
            "update {o} set dd_as_at_date = now() + interval 1 day where series_id = 'SP500'",
            id="as-at-after-snapshot",
        ),
        pytest.param(
            "versions_contiguous",
            (
                "update {s} set realtime_end = '2026-01-01' "
                "where id = 'PAYEMS' and realtime_end = '9999-12-31'"
            ),
            id="versions-not-contiguous",
        ),
    ],
)
def test_a_broken_series_fails_its_check(lake: Execute, check: str, broken: str) -> None:
    lake(
        broken.format(
            o=table("raw", "fred.series", "observations"), s=table("raw", "fred.series", "series")
        )
    )
    with open_lake("write") as con, pytest.raises(AssertionError, match=f"check {check}:"):
        fred.write_observations(con)


def test_a_value_published_after_its_run_began_builds(lake: Execute) -> None:
    # A fetch started on 2026-11-30 and resumed days later keeps that start as dd_sourced_at for
    # IORB's 2026-12-02 vintage and SP500's 2026-12-04 Last-Modified: raw never restamps them.
    started: Final = datetime(2026, 11, 30, 22, 37, tzinfo=UTC)
    lake(
        f"update {table('raw', 'fred.series', 'observations')} "  # noqa: S608 constants
        f"set dd_sourced_at = '{started.isoformat()}' where series_id in ('IORB', 'SP500')"
    )
    with open_lake("write") as con:
        fred.write_observations(con)
        late: pl.DataFrame = pl.DataFrame(
            con.sql(
                f"select series_id, as_at_basis from {fred.OBSERVATIONS.name} "  # noqa: S608
                "where dd_as_at_date > dd_sourced_at order by all"
            )
        )
    assert late.rows() == [("IORB", "first_vintage"), ("SP500", "last_modified")]


def test_the_raw_tables_are_declared_as_dd_scrape_lands_them() -> None:
    # dd_clean.fred._raw spells each raw schema out for pyrefly to follow: held to dd_scrape's here
    assert {n: (t.name, nw.Schema(t.schema).to_polars()) for n, t in RAW.items()} == {
        n: (table("raw", "fred.series", n), columns) for n, columns in series.COLUMNS.items()
    }
    assert {n: (t.name, nw.Schema(t.schema).to_polars()) for n, t in CATALOG.items()} == {
        n: (table("raw", "fred.catalog", n), sweep.columns) for n, sweep in catalog.SWEEPS.items()
    }


@pytest.mark.usefixtures("read_lake")
def test_a_build_that_drops_or_alters_a_row_fails_its_reconcile() -> None:
    with open_lake() as con:
        version: int = snapshot(con)
        built: pl.DataFrame = fred.build_observations(con, version).collect()
        assert fred.OBSERVATIONS.staged(built)
        fred.observations_checks(con, built, version)  # as built, it passes
        with pytest.raises(AssertionError, match="check rows_reconcile:"):
            fred.observations_checks(con, built.slice(1), version)
        altered: pl.Expr = pl.col("latest") & (pl.col("series_id") == "GDP")
        doctored: pl.DataFrame = built.with_columns(
            value=pl.when(altered).then(pl.col("value") + 1).otherwise(pl.col("value"))
        )
        assert fred.OBSERVATIONS.staged(doctored)
        with pytest.raises(AssertionError, match="check values_reconcile:"):
            fred.observations_checks(con, doctored, version)
