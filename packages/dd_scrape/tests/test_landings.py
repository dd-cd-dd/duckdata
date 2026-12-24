"""Every file sink lands a unit whole or not at all, and needs no file that the lake holds."""

import gzip
from collections.abc import Callable, Generator
from concurrent.futures import Future, ThreadPoolExecutor
from contextlib import contextmanager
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

from dd_scrape._run import Landed, insert
from dd_scrape.bls import SM, _common, qcew, sink_raw_table
from dd_scrape.fanniemae.sflp import _lake as sflp
from dd_scrape.ffiec.hmda import _lake as hmda
from dd_scrape.ffiec.hmda._schemas import TS_COLUMNS
from duckdata import AS_AT_DATE, SOURCED_AT, current

type Lake = Callable[[str], pl.DataFrame]
type Overlap = Callable[[ModuleType], None]
type Kind = Literal["bls", "qcew", "hmda", "sflp"]

RUN: Final = [datetime(2026, 11, day, 8, 0, 0, tzinfo=UTC) for day in range(1, 5)]
"""Four runs, oldest first."""
OLDER: Final = datetime(2026, 5, 1, 12, 0, 0, tzinfo=UTC)
MODIFIED: Final = datetime(2026, 10, 14, 12, 30, 0, tzinfo=UTC)
"""The ``Last-Modified`` of two uploads."""


class Sink(Protocol):
    def __call__(
        self, name: str, src: Path, *, as_at: datetime, sourced_at: datetime
    ) -> Landed: ...


class File(NamedTuple):
    """The module whose ``transaction`` and ``insert`` a ``sink`` calls, its table, and the file
    ``name`` as ``download`` stores it: its header, then two rows of ``row``."""

    module: ModuleType
    table: str
    sink: Sink
    name: str
    header: bytes
    rows: bytes

    def land(self, src: Path, run: datetime, as_at: datetime = MODIFIED) -> Landed:
        """Land the two rows from ``src``, where they are written first."""
        src.write_bytes(gzip.compress(self.header + self.rows))
        return self.sink(self.name, src, as_at=as_at, sourced_at=run)


FILES: Final[dict[Kind, File]] = {
    "bls": File(
        _common, "lake.raw.bls.sae.footnote", partial(sink_raw_table, SM, quoted=False),
        "sm.footnote", b"footnote_code\tfootnote_text\r\n", b"A\tData unavailable.\r\n" * 2,
    ),
    "qcew": File(
        qcew, QCEW_TABLE, qcew.sink_file, QCEW, singlefile(named=True),
        singlefile("1", "2", named=True).removeprefix(singlefile(named=True)),
    ),
    "hmda": File(
        hmda, "lake.raw.ffiec.hmda.ts", hmda.sink_file, "hmda.snapshot_2025_ts",
        "|".join(TS_COLUMNS).encode() + b"\n", (b"2025" + b"|1" * 9 + b"\n") * 2,
    ),
    "sflp": File(
        sflp, sflp.TABLE, sflp.sink_file, "2020Q1", b"",
        "|".join("032020" if c == "monthly_reporting_period" else "" for c in sflp.COLUMNS)
        .encode() + b"\r\n" + b"||032020" + b"|" * 111 + b"\r\n",
    ),
}  # fmt: skip


@contextmanager
def absent() -> Generator[None]:
    """Every parquet file of the lake in the working directory is off this machine meanwhile."""
    away: list[Path] = [
        p.rename(p.with_suffix(".away")) for p in Path("duckdata").rglob("*.parquet")
    ]
    assert away
    yield
    for p in away:
        p.rename(p.with_suffix(".parquet"))


@pytest.mark.parametrize("kind", FILES)
def test_a_file_lands_whole_without_the_files_held(
    kind: Kind, lake: Lake, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    file = FILES[kind]
    src = tmp_path / "landed.gz"

    def landings() -> list[tuple[object, ...]]:
        return lake(
            f"select {AS_AT_DATE}, {SOURCED_AT}, count(*) from {file.table} "  # noqa: S608
            f"group by all order by {SOURCED_AT}"
        ).rows()

    def read() -> list[tuple[object, ...]]:
        where = f"where {current(file.table)}"
        return lake(f"select {AS_AT_DATE}, {SOURCED_AT} from {file.table} {where}").rows()  # noqa: S608

    assert file.land(src, RUN[0]) == Landed(file.table, 2)
    with absent():
        # the same upload again, then one older than it
        assert file.land(src, RUN[1]) == Landed(file.table, 2)
        assert file.land(src, RUN[2], OLDER) == Landed(file.table, 2)
    held = [(MODIFIED, RUN[0], 2), (MODIFIED, RUN[1], 2), (OLDER, RUN[2], 2)]
    assert landings() == held
    assert read() == [(MODIFIED, RUN[1])] * 2  # the latest upload's latest landing, alone
    # nothing is added by a run that landed the file already, whatever upload it holds since
    with pytest.raises(ValueError, match="has landed already"):
        file.land(src, RUN[1], OLDER)
    # nor by a file of no rows
    src.write_bytes(gzip.compress(file.header))
    with pytest.raises((ValueError, pl.exceptions.NoDataError)):
        file.sink(file.name, src, as_at=MODIFIED, sourced_at=RUN[3])

    # nor when the lake writes another number of rows than the file's

    def miscounted(
        con: duckdb.DuckDBPyConnection, name: str, frame: pl.LazyFrame, rows: int
    ) -> Landed:
        return insert(con, name, frame, rows + 1)

    with monkeypatch.context() as m:
        m.setattr(file.module, "insert", miscounted)
        with pytest.raises(ValueError, match=r"the lake wrote \[\(2,\)\], the source holds 3"):
            file.land(src, RUN[3])
    assert landings() == held


@pytest.mark.parametrize("kind", FILES)
def test_of_two_landings_at_once_one_commits(
    kind: Kind, lake: Lake, tmp_path: Path, overlapping: Overlap
) -> None:
    """Two runs that each check the lake and insert before either commits: DuckLake lets two
    inserts into one table both commit, unless the sink makes its own conflict."""
    file = FILES[kind]
    file.land(tmp_path / "first.gz", RUN[0], OLDER)  # the table exists
    overlapping(file.module)
    with ThreadPoolExecutor(2) as pool:
        raced: dict[datetime, Future[Landed]] = {
            run: pool.submit(file.land, tmp_path / f"{run:%d}.gz", run) for run in RUN[1:3]
        }
    failed: dict[datetime, BaseException] = {
        run: e for run, landing in raced.items() if (e := landing.exception()) is not None
    }
    assert [type(e) for e in failed.values()] == [duckdb.TransactionException], failed
    assert lake(f"from {file.table}").height == 4
    for run in failed:  # run again, it lands
        assert file.land(tmp_path / "again.gz", run) == Landed(file.table, 2)
