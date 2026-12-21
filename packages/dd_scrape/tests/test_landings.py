"""Every append-only raw sink lands one upload of a file once, whoever else lands it meanwhile.

Two runs land the same upload of one file: at once (two threads whose transactions overlap,
``overlapping``), in the same second or not, and one after the other where the second looked the
lake up before the first committed. Raw must end with one landing of the upload, so that
``duckdata.current`` reads each source row once.
"""

import gzip
import secrets
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from types import ModuleType
from typing import Final, Literal, Protocol

import duckdb
import polars as pl
import pytest

from dd_scrape.bls import SM, _common, qcew, sink_raw_table
from dd_scrape.fanniemae import sflp
from dd_scrape.fanniemae.sflp import _lake as sflp_lake
from dd_scrape.ffiec import hmda
from dd_scrape.ffiec.hmda import _lake as hmda_lake
from duckdata import AS_AT_DATE, SOURCED_AT, current

type Lake = Callable[[str], pl.DataFrame]
type Overlap = Callable[[ModuleType], None]
type Dataset = Literal["bls", "qcew", "hmda", "sflp"]

EARLY: Final = datetime(2026, 11, 1, 8, 0, 0, tzinfo=UTC)
AT: Final = datetime(2026, 11, 9, 8, 0, 0, tzinfo=UTC)
LATER: Final = datetime(2026, 11, 10, 8, 0, 0, tzinfo=UTC)
OLDER: Final = datetime(2026, 5, 1, 12, 0, 0, tzinfo=UTC)
"""The ``Last-Modified`` of an upload landed before the race."""
MODIFIED: Final = datetime(2026, 10, 14, 12, 30, 0, tzinfo=UTC)
"""The ``Last-Modified`` of the upload both runs land."""
QCEW: Final = "qcew.2024_qtrly_singlefile"


class Sink(Protocol):
    def __call__(self, sourced_at: datetime, as_at: datetime, *, force: bool = False) -> int:
        """One landing of the dataset's file from the run ``sourced_at``; the rows written."""
        ...


def qcew_csv(year: str = "2024") -> str:
    """Two rows of ``QCEW``, quarters 1 and 2 of ``year``, as ``download`` stores it."""
    cols: list[tuple[str, pl.DataType]] = list(qcew.QCEW_QTRLY_SCHEMA.items())

    def cell(c: str, t: pl.DataType, q: str) -> str:
        match c, t:
            case ("qtr", _):
                return f'"{q}"'
            case ("year", _):
                return year
            case (qcew.FILENAME, _):
                return f'"{QCEW}"'
            case (_, pl.String):
                return '""' if c.endswith("disclosure_code") else '"x"'
            case (_, pl.Float64):
                return "1.5"
            case _:
                return "1"

    header: str = ",".join(f'"{c}"' for c, _ in cols)
    return "\r\n".join([header, *(",".join(cell(c, t, q) for c, t in cols) for q in "12")]) + "\r\n"


def landing(dataset: Dataset, tmp_path: Path) -> tuple[ModuleType, str, Sink]:
    """The module whose ``transaction`` a sink of ``dataset`` opens, its table and the sink."""

    def gz(text: str) -> Path:
        (src := tmp_path / f"{secrets.token_hex(8)}.gz").write_bytes(gzip.compress(text.encode()))
        return src

    match dataset:
        case "bls":

            def bls(sourced_at: datetime, as_at: datetime, *, force: bool = False) -> int:
                (src := tmp_path / secrets.token_hex(8)).write_bytes(
                    b"footnote_code\tfootnote_text\r\n" + b"A\tData unavailable.\r\n" * 3
                )
                return sink_raw_table(
                    SM, "sm.footnote", src, quoted=False, as_at=as_at, sourced_at=sourced_at,
                    force=force,
                )  # fmt: skip

            return _common, "lake.raw.bls.sae.footnote", bls
        case "qcew":

            def qcew_sink(sourced_at: datetime, as_at: datetime, *, force: bool = False) -> int:
                return qcew.sink_file(
                    QCEW, gz(qcew_csv()), as_at=as_at, sourced_at=sourced_at, force=force
                )

            return qcew, "lake.raw.bls.qcew.qtrly_singlefile", qcew_sink
        case "hmda":
            ts: str = (
                "|".join(hmda.TS_COLUMNS)
                + "\n2025|4|549300WN576XI5QFH005|75-2945170|7|Aspire|TX|Dallas|75244|570\n"
                + "2025|4|5493001PFX3DEW7WS117|36-4148587|9|Home|FL|Coral Gables|02842|2\n"
            )

            def hmda_sink(sourced_at: datetime, as_at: datetime, *, force: bool = False) -> int:
                return hmda.sink_file(
                    "hmda.snapshot_2025_ts", gz(ts), as_at=as_at, sourced_at=sourced_at,
                    force=force,
                )  # fmt: skip

            return hmda_lake, "lake.raw.ffiec.hmda.ts", hmda_sink
        case "sflp":

            def row(loan: str) -> str:
                cells: dict[str, str] = {
                    "loan_identifier": loan,
                    "monthly_reporting_period": "032020",
                }
                return "|".join(cells.get(c, "") for c in sflp.COLUMNS) + "\r\n"

            def sflp_sink(sourced_at: datetime, as_at: datetime, *, force: bool = False) -> int:
                return sflp.sink_file(
                    "2020Q1", gz(row("a") + row("b")), as_at=as_at, sourced_at=sourced_at,
                    force=force,
                )  # fmt: skip

            return sflp_lake, sflp.TABLE, sflp_sink


def landings(lake: Lake, table: str) -> list[tuple[object, ...]]:
    """``(dd_as_at_date, dd_sourced_at, rows)`` of each landing ``table`` holds, oldest first."""
    return (
        lake(
            f"select {AS_AT_DATE}, {SOURCED_AT}, count(*) as n from {table} group by all"  # noqa: S608
        )
        .sort(SOURCED_AT, AS_AT_DATE)
        .rows()
    )


@pytest.mark.parametrize("dataset", ["bls", "qcew", "hmda", "sflp"])
@pytest.mark.parametrize("runs", [(AT, LATER), (AT, AT)], ids=["two runs", "one second"])
def test_two_landings_of_one_upload_at_once_commit_once(
    dataset: Dataset,
    runs: tuple[datetime, datetime],
    lake: Lake,
    tmp_path: Path,
    overlapping: Overlap,
) -> None:
    """Both look the lake up and insert before either commits. DuckLake lets two inserts into one
    table both commit, so unless each sink makes its own conflict, the lake ends with two landings
    of one upload (two runs), or two that ``current`` cannot tell apart and reads both of (two
    processes started in one second, as two hosts of one schedule can be)."""
    module, table, sink = landing(dataset, tmp_path)
    old: int = sink(EARLY, OLDER)  # the table exists and holds another upload
    overlapping(module)
    with ThreadPoolExecutor(2) as pool:
        raced: list[Future[int]] = [pool.submit(sink, run, MODIFIED) for run in runs]
    failed: list[BaseException] = [e for f in raced if (e := f.exception()) is not None]
    assert len(failed) == 1, failed
    assert isinstance(failed[0], duckdb.TransactionException), failed
    (won,) = [f.result() for f in raced if f.exception() is None]
    assert won > 0
    assert len(landings(lake, table)) == 2
    assert [(r[0], r[2]) for r in landings(lake, table)] == [(OLDER, old), (MODIFIED, won)]
    assert lake(f"select count(*) from {table} where {current(table)}").item() == won  # noqa: S608


@pytest.mark.parametrize("dataset", ["bls", "qcew", "hmda", "sflp"])
def test_a_landing_of_an_upload_the_lake_took_meanwhile_writes_nothing_unless_forced(
    dataset: Dataset, lake: Lake, tmp_path: Path
) -> None:
    """A run that found the upload missing, then downloaded it while another run landed it, lands
    nothing: the sink looks the lake up again in its own transaction. ``force`` lands the copy."""
    _, table, sink = landing(dataset, tmp_path)
    rows: int = sink(AT, MODIFIED)
    assert sink(LATER, MODIFIED) == 0
    assert landings(lake, table) == [(MODIFIED, AT, rows)]
    assert sink(LATER, MODIFIED, force=True) == rows
    assert landings(lake, table) == [(MODIFIED, AT, rows), (MODIFIED, LATER, rows)]
    assert lake(f"select distinct {SOURCED_AT} from {table} where {current(table)}").rows() == [  # noqa: S608
        (LATER,)
    ]


def test_a_qcew_file_holding_another_years_rows_lands_nothing(lake: Lake, tmp_path: Path) -> None:
    """The singlefile tables' file key holds ``year`` so that a period's read can narrow
    ``current`` without the file's name: a file with a row of another year would put that row in
    the other year's period beside its own file's, read twice."""
    (src := tmp_path / "other.gz").write_bytes(gzip.compress(qcew_csv("2023").encode()))
    with pytest.raises(ValueError, match="2023"):
        qcew.sink_file(QCEW, src, as_at=MODIFIED, sourced_at=AT)
    assert lake("select count(*) from lake.raw.bls.qcew.qtrly_singlefile").item() == 0
