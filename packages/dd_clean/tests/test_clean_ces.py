"""``dd-clean bls build`` of the four CES tables over the seeded lake: each table written, each
measure in its own column, and a build its checks refuse leaving the table as it was."""

from collections.abc import Callable
from datetime import date
from typing import Final

import polars as pl
import pytest

from dd_clean import cli
from dd_clean._polars import verified
from dd_clean.bls import CES_MEASURES, CES_TABLES, CesTable
from duckdata import AS_AT_DATE, SOURCED_AT, open_lake

type Execute = Callable[[str], object]

ROWS: Final[dict[CesTable, int]] = {
    "ces.monthly": 18,
    "ces.annual": 2,
    "ces.diffusion": 2,
    "ces.collection_rates": 3,
}
MANUFACTURING: Final[dict[str, object]] = {
    "employment": 12_649_000,  # 01, x 1,000
    "women_employment": 3_631_000,  # 10
    "production_employment": 8_756_000,  # 06
    "avg_weekly_hours": 40.6,  # 02
    "avg_weekly_overtime_hours": 3.1,  # 04
    "avg_hourly_earnings": 36.93,  # 03
    "avg_hourly_earnings_excl_overtime": 35.57,  # 15
    "avg_weekly_earnings": 1499.36,  # 11
    "real_avg_hourly_earnings": 11.05,  # 13
    "real_avg_weekly_earnings": 448.73,  # 12
    "aggregate_weekly_hours": 513_549_000,  # 56
    "aggregate_weekly_overtime_hours": 39_212_000,  # 58
    "aggregate_weekly_payrolls": 18_965_365_000,  # 57
    "aggregate_weekly_hours_index_2007": 92.4,  # 16
    "aggregate_weekly_payrolls_index_2007": 158.8,  # 17
    "production_avg_weekly_hours": 41.8,  # 07
    "production_avg_weekly_overtime_hours": 4.1,  # 09
    "production_avg_hourly_earnings": 30.38,  # 08
    "production_avg_hourly_earnings_excl_overtime": 28.96,  # 33
    "production_avg_weekly_earnings": 1269.88,  # 30
    "production_real_avg_hourly_earnings": 9.28,  # 32
    "production_real_avg_weekly_earnings": 387.89,  # 31
    "production_aggregate_weekly_hours": 366_001_000,  # 81
    "production_aggregate_weekly_overtime_hours": 35_900_000,  # 83
    "production_aggregate_weekly_payrolls": 11_119_110_000,  # 82
    "production_aggregate_weekly_hours_index_2002": 84.0,  # 34
    "production_aggregate_weekly_payrolls_index_2002": 166.9,  # 35
}
"""Manufacturing, adjusted, August 2026: every measure, no two values equal, so two
``CES_MEASURES`` entries swapped move a value this sees."""


def test_build_reads_the_latest_upload_and_a_refused_build_keeps_the_previous_rows(
    lake: Execute, logs: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    raw: str = "lake.raw.bls.ces.data_0_allcesseries"
    lake(  # an older upload of the file, landed by a later run: never read
        f"insert into {raw} select * replace (value * 2 as value, "  # noqa: S608
        f"{AS_AT_DATE} - interval 1 day as {AS_AT_DATE}, "
        f"{SOURCED_AT} + interval 1 day as {SOURCED_AT}) from {raw}"
    )
    cli.app(["bls", "build", *ROWS], result_action="return_value")
    assert logs == []
    assert [line.split() for line in capsys.readouterr().out.splitlines()] == [
        [CES_TABLES[t].name, str(n), "rows"] for t, n in ROWS.items()
    ]
    with open_lake() as con:
        monthly: pl.DataFrame = pl.DataFrame(verified(con, CES_TABLES["ces.monthly"]))
    assert monthly.filter(
        industry_code="30000000", seasonally_adjusted=True, date=date(2026, 8, 1)
    ).select(*CES_MEASURES).to_dicts() == [MANUFACTURING]
    lake(  # a semiannual average, as other BLS databases publish: no month to date it by
        f"update {raw} set period = 'S01' "  # noqa: S608
        "where series_id = 'CES6562110001' and period = 'M08'"
    )
    with pytest.raises(SystemExit, match=r"^1 of 1 tables failed: ces\.monthly$"):
        cli.app(["bls", "build", "ces.monthly"])
    (failure,) = logs
    assert failure.startswith("ces.monthly: InvalidOperationError: ")
    assert "2026S01" in failure
    with open_lake() as con:
        assert pl.DataFrame(verified(con, CES_TABLES["ces.monthly"])).equals(monthly)
