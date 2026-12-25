"""``lake.data.fred.series.observations`` over a real seeded lake: every value version dated by its
own vintage and period."""

from collections.abc import Callable
from datetime import UTC, date, datetime
from typing import Final

import narwhals as nw
import polars as pl
import pytest
from polars.testing import assert_frame_equal

from dd_clean import fred
from dd_clean.fred._raw import RAW
from duckdata import AS_AT_DATE, SOURCED_AT, open_lake

type Execute = Callable[[str], object]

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
_SP500: Final = (  # FRED's Last-Modified of each SP500 response: the index has no vintage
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


@pytest.mark.usefixtures("lake")
def test_write_dates_each_value_by_its_vintage_and_its_period() -> None:
    with open_lake("write") as con:
        assert fred.write_observations(con) == len(EXPECTED)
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


def test_a_series_is_read_with_vintages_or_without_as_its_current_landing_states_it(
    lake: Execute,
) -> None:
    observations, metadata = RAW["observations"].name, RAW["series"].name

    def land(table: str, changed: str) -> None:
        """Land SP500's last rows of ``table`` again, an hour on, with ``changed`` in them."""
        lake(
            f"insert into {table} by name select * replace ({changed}, "  # noqa: S608
            f"{AS_AT_DATE} + interval 1 hour as {AS_AT_DATE}, "
            f"{SOURCED_AT} + interval 1 hour as {SOURCED_AT}) from {table} "
            f"where 'SP500' = {'id' if table == metadata else 'series_id'} "
            f"qualify {SOURCED_AT} = max({SOURCED_AT}) over ()"
        )

    def built() -> list[tuple[object, ...]]:
        """SP500's versions, once both tables that restate them have passed their checks."""
        with open_lake("write") as con:
            fred.write_observations(con)
            fred.write_series(con)
            return con.sql(
                f"select value, latest, as_at_basis from {fred.OBSERVATIONS.name} "  # noqa: S608
                f"where series_id = 'SP500' order by {AS_AT_DATE}"
            ).fetchall()

    basis = "last_modified"
    land(observations, "value as value")  # the same value: no version
    assert built() == [(6700.1, False, basis), (6700.5, True, basis)]
    land(observations, "'6701' as value")
    versions = [(6700.1, False, basis), (6700.5, False, basis), (6701.0, True, basis)]
    assert built() == versions
    # ALFRED takes the series up, then drops it
    land(metadata, "'1776-07-04' as realtime_start, '9999-12-31' as realtime_end")
    land(observations, "'2026-12-05' as realtime_start")
    assert built() == [(6701.0, True, "first_vintage")]
    land(metadata, "null as realtime_start, null as realtime_end")
    assert built() == versions
