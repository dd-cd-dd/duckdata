"""``effective_date``: the month BLS schedules each row's first release in, where no sink test
already pins it (the CES, OEWS and QCEW Q1 lags are asserted on the rows their sinks write).
"""

from datetime import UTC, date, datetime, timedelta, timezone
from typing import Final

import polars as pl
import pytest

from dd_scrape.bls import effective_date

MODIFIED: Final = datetime(2026, 10, 14, 12, 30, 0, tzinfo=UTC)


@pytest.mark.parametrize(
    ("name", "periods", "want"),
    [
        (  # August, December, March + 1, June + 1
            "qcew.2025_qtrly_singlefile",
            ["1", "2", "3", "4"],
            [date(2025, 8, 1), date(2025, 12, 1), date(2026, 3, 1), date(2026, 6, 1)],
        ),
        ("qcew.2025_annual_singlefile", ["A"], [date(2026, 6, 1)]),  # with Q4
    ],
)
def test_a_qcew_quarter_is_effective_in_its_scheduled_release_month(
    name: str, periods: list[str], want: list[date]
) -> None:
    frame = pl.LazyFrame(
        {"year": [2025] * len(periods), "qtr": periods}, schema={"year": pl.Int16, "qtr": pl.String}
    )
    assert frame.select(effective_date(name, MODIFIED)).collect().to_series().to_list() == want


@pytest.mark.parametrize(
    ("name", "column", "period"),
    [
        ("oe.data.1.AllData", "period", "M01"),  # OEWS has the one period, May
        ("ce.data.0.AllCESSeries", "period", "M14"),
        ("qcew.2025_qtrly_singlefile", "qtr", "A"),  # the annual file's code in a quarterly one
        ("qcew.2025_annual_singlefile", "qtr", "4"),
    ],
)
def test_a_period_with_no_release_month_fails_rather_than_guessing(
    name: str, column: str, period: str
) -> None:
    frame = pl.LazyFrame(
        {"year": [2025], column: [period]}, schema={"year": pl.Int16, column: pl.String}
    )
    with pytest.raises(pl.exceptions.InvalidOperationError, match="replace_strict"):
        frame.select(effective_date(name, MODIFIED)).collect()


@pytest.mark.parametrize("name", ["oe.series", "qcew.area_titles"])
def test_a_file_without_a_period_is_effective_on_the_utc_date_it_was_posted(name: str) -> None:
    """Tokyo's 16 May 08:00 is 15 May in UTC."""
    tokyo = datetime(2026, 5, 16, 8, 0, 0, tzinfo=timezone(timedelta(hours=9)))
    assert pl.select(effective_date(name, tokyo)).item() == date(2026, 5, 15)


@pytest.mark.parametrize("name", ["qcew.qtrly_singlefile", "qcew.2025_qtrly_singlefile.csv"])
def test_a_name_of_no_known_shape_has_no_effective_date_rule(name: str) -> None:
    """The year-less QCEW table, a stray suffix: nothing falls through to the as-at date."""
    with pytest.raises(ValueError, match="no effective date rule"):
        effective_date(name, MODIFIED)
