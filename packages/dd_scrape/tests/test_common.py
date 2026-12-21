"""``effective_date``: the month BLS schedules each row's first release in (the CES lag is asserted
on the rows its fetch writes)."""

from datetime import UTC, date, datetime, timedelta, timezone
from typing import Final

import polars as pl
import pytest

from dd_scrape.bls import effective_date

MODIFIED: Final = datetime(2026, 10, 14, 12, 30, 0, tzinfo=UTC)


def test_a_row_is_effective_when_bls_schedules_its_release_and_never_on_a_guess() -> None:
    quarters = pl.LazyFrame(
        {"year": [2025] * 4, "qtr": ["1", "2", "3", "4"]},
        schema={"year": pl.Int16, "qtr": pl.String},
    )  # August, December, March + 1, June + 1
    assert quarters.select(
        effective_date("qcew.2025_qtrly_singlefile", MODIFIED)
    ).collect().to_series().to_list() == [
        date(2025, 8, 1),
        date(2025, 12, 1),
        date(2026, 3, 1),
        date(2026, 6, 1),
    ]
    # a file with no period is effective on the UTC date it was posted: Tokyo's 16 May is 15 May
    tokyo = datetime(2026, 5, 16, 8, 0, 0, tzinfo=timezone(timedelta(hours=9)))
    assert pl.select(effective_date("oe.series", tokyo)).item() == date(2026, 5, 15)
    # a period with no release month, or a name of no known shape, fails rather than guessing
    unknown = pl.LazyFrame(
        {"year": [2025], "period": ["M14"]}, schema={"year": pl.Int16, "period": pl.String}
    )
    with pytest.raises(pl.exceptions.InvalidOperationError, match="replace_strict"):
        unknown.select(effective_date("ce.data.0.AllCESSeries", MODIFIED)).collect()
    with pytest.raises(ValueError, match="no effective date rule"):
        effective_date("qcew.qtrly_singlefile", MODIFIED)
