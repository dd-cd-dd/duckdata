"""Fannie Mae SFLP: a quarter's upload lands beside the ones its partition holds, once per run."""

import gzip
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Final

import polars as pl
import pytest

from dd_scrape.fanniemae import sflp
from duckdata import current

type Lake = Callable[[str], pl.DataFrame]

AT: Final = datetime(2026, 12, 1, 8, 0, 0, tzinfo=UTC)
LATER: Final = datetime(2026, 12, 2, 8, 0, 0, tzinfo=UTC)
FIRST: Final = datetime(2026, 9, 20, 4, 0, 0, tzinfo=UTC)
SECOND: Final = datetime(2026, 11, 20, 4, 0, 0, tzinfo=UTC)
THIRD: Final = datetime(2026, 12, 1, 20, 0, 0, tzinfo=UTC)


def test_sink_lands_beside_the_uploads_held(lake: Lake, tmp_path: Path) -> None:
    """Two uploads of 2020Q1 both held, the later current. An upload held lands nothing again; a
    second upload in one run is refused."""

    def sink(at: datetime, as_at: datetime, *loans: str) -> int:
        def row(loan: str) -> str:
            cells: dict[str, str] = {"loan_identifier": loan, "monthly_reporting_period": "032020"}
            return "|".join(cells.get(c, "") for c in sflp.COLUMNS)

        (src := tmp_path / f"2020Q1_{at:%d}.gz").write_bytes(
            gzip.compress("".join(f"{row(loan)}\r\n" for loan in loans).encode())
        )
        return sflp.sink_file("2020Q1", src, as_at=as_at, sourced_at=at)

    assert sink(AT, FIRST, "a", "b") == 2
    assert sink(LATER, SECOND, "a") == 1
    assert sink(LATER, SECOND, "c") == 0
    with pytest.raises(ValueError, match="landed it already"):
        sink(LATER, THIRD, "c")
    assert sflp.partitions() == {"2020Q1": {FIRST, SECOND}}
    table: str = sflp.TABLE
    assert lake(f"select loan_identifier from {table} order by all").to_series().to_list() == [  # noqa: S608
        "a",
        "a",
        "b",
    ]
    assert lake(
        f"select loan_identifier, dd_sourced_at from {table} where {current(table)}"  # noqa: S608
    ).rows() == [("a", LATER)]
