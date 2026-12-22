"""Every append-only raw sink lands one upload of a file once, whoever else lands it meanwhile."""

import gzip
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from datetime import UTC, datetime
from functools import partial
from pathlib import Path
from types import ModuleType
from typing import Final, Literal, NamedTuple, Protocol

import duckdb
import polars as pl
import pytest
from test_qcew import NAME as QCEW
from test_qcew import TABLE as QCEW_TABLE
from test_qcew import singlefile

from dd_scrape.bls import SM, _common, qcew, sink_raw_table
from dd_scrape.fanniemae import sflp
from dd_scrape.fanniemae.sflp import _lake as sflp_lake
from dd_scrape.ffiec import hmda
from dd_scrape.ffiec.hmda import _lake as hmda_lake
from duckdata import AS_AT_DATE, SOURCED_AT, current

type Lake = Callable[[str], pl.DataFrame]
type Overlap = Callable[[ModuleType], None]
type Dataset = Literal["bls", "qcew", "hmda", "sflp"]

RUN: Final = [datetime(2026, 11, day, 8, 0, 0, tzinfo=UTC) for day in range(1, 5)]
"""Four runs, oldest first."""
OLDER: Final = datetime(2026, 5, 1, 12, 0, 0, tzinfo=UTC)
"""The ``Last-Modified`` of an upload landed before the race."""
MODIFIED: Final = datetime(2026, 10, 14, 12, 30, 0, tzinfo=UTC)
"""The ``Last-Modified`` of the upload both runs land."""


class Sink(Protocol):
    def __call__(
        self, name: str, src: Path, *, as_at: datetime, sourced_at: datetime, force: bool = False
    ) -> int: ...


class Landing(NamedTuple):
    """The module whose ``transaction`` a dataset's ``sink`` opens, its table, and two rows of the
    file ``name`` as ``download`` stores it."""

    module: ModuleType
    table: str
    sink: Sink
    name: str
    text: bytes


LANDINGS: Final[dict[Dataset, Landing]] = {
    "bls": Landing(
        _common, "lake.raw.bls.sae.footnote", partial(sink_raw_table, SM, quoted=False),
        "sm.footnote", b"footnote_code\tfootnote_text\r\n" + b"A\tData unavailable.\r\n" * 2,
    ),
    "qcew": Landing(qcew, QCEW_TABLE, qcew.sink_file, QCEW, singlefile("1", "2", named=True)),
    "hmda": Landing(
        hmda_lake, "lake.raw.ffiec.hmda.ts", hmda.sink_file, "hmda.snapshot_2025_ts",
        "\n".join(["|".join(hmda.TS_COLUMNS), *["2025" + "|1" * 9] * 2, ""]).encode(),
    ),
    "sflp": Landing(
        sflp_lake, sflp.TABLE, sflp.sink_file, "2020Q1",
        "".join(
            "|".join("032020" if c == "monthly_reporting_period" else "" for c in sflp.COLUMNS)
            + "\r\n"
            for _ in range(2)
        ).encode(),
    ),
}  # fmt: skip


@pytest.mark.parametrize("dataset", LANDINGS)
def test_a_sink_lands_one_upload_once_beside_the_uploads_held(
    dataset: Dataset, lake: Lake, tmp_path: Path, overlapping: Overlap
) -> None:
    """Two runs that each look the lake up and insert before either commits: DuckLake lets two
    inserts into one table both commit, so unless each sink makes its own conflict the lake ends
    with two landings of one upload. A run that comes after finds the upload held."""
    module, table, sink, name, text = LANDINGS[dataset]
    (src := tmp_path / "landed.gz").write_bytes(gzip.compress(text))

    def land(run: datetime, as_at: datetime, *, force: bool = False) -> int:
        return sink(name, src, as_at=as_at, sourced_at=run, force=force)

    def landings() -> list[tuple[object, ...]]:
        return lake(
            f"select {AS_AT_DATE}, count(*) from {table} group by {AS_AT_DATE}, {SOURCED_AT} "  # noqa: S608
            f"order by {SOURCED_AT}"
        ).rows()

    assert land(RUN[0], OLDER) == 2  # the table exists and holds another upload
    overlapping(module)
    with ThreadPoolExecutor(2) as pool:
        raced: list[Future[int]] = [pool.submit(land, run, MODIFIED) for run in RUN[1:3]]
    failed: list[BaseException] = [e for f in raced if (e := f.exception()) is not None]
    assert [type(e) for e in failed] == [duckdb.TransactionException], failed
    assert landings() == [(OLDER, 2), (MODIFIED, 2)]
    assert land(RUN[3], MODIFIED) == 0
    assert land(RUN[3], MODIFIED, force=True) == 2
    with pytest.raises(ValueError, match=r"landed (it already|quarter '1' from another upload)"):
        land(RUN[3], OLDER, force=True)  # one run lands one upload of a file
    assert landings() == [(OLDER, 2), (MODIFIED, 2), (MODIFIED, 2)]
    read: str = f"select distinct {SOURCED_AT} from {table} where {current(table)}"  # noqa: S608
    assert lake(read).rows() == [(RUN[3],)]
    if dataset == "sflp":
        assert sflp.partitions() == {name: {OLDER, MODIFIED}}


def test_a_qcew_file_holding_another_years_rows_lands_nothing(lake: Lake, tmp_path: Path) -> None:
    """The singlefile tables' file key holds ``year`` so that a period's read can narrow
    ``current`` without the file's name: a file with a row of another year would put that row in
    the other year's period beside its own file's, read twice."""
    (src := tmp_path / "other.gz").write_bytes(
        gzip.compress(singlefile("1", year="2023", named=True))
    )
    with pytest.raises(ValueError, match="2023"):
        qcew.sink_file(QCEW, src, as_at=MODIFIED, sourced_at=RUN[0])
    assert lake(f"select count(*) from {QCEW_TABLE}").item() == 0  # noqa: S608
