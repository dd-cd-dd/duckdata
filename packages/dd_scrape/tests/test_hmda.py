"""HMDA (``dd_scrape.ffiec.hmda``): the streaming sink into a real ``tmp_path`` lake (V6), which
adds one upload to one file's partition whole or not at all, and ``fetch``'s skip."""

import gzip
from collections.abc import Callable
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Final

import duckdb
import polars as pl
import pytest

from dd_scrape._run import RawFile, Run
from dd_scrape.ffiec import hmda
from dd_scrape.ffiec.hmda import _lake
from duckdata import LINEAGE, current

type Lake = Callable[[str], pl.DataFrame]

AT: Final = datetime(2026, 11, 9, 8, 0, 0, tzinfo=UTC)
LATER: Final = datetime(2026, 11, 10, 8, 0, 0, tzinfo=UTC)
MODIFIED: Final = datetime(2026, 6, 23, 13, 29, 40, tzinfo=UTC)
LAR_2025: Final = "hmda.snapshot_2025_lar"
TS_2025: Final = "hmda.snapshot_2025_ts"


def lar(*rows: dict[str, str]) -> str:
    """A pipe LAR: its header then one line per row, every unnamed cell ``1`` and the year 2025."""
    base: dict[str, str] = dict.fromkeys(hmda.LAR_COLUMNS, "1") | {"activity_year": "2025"}
    lines: list[str] = ["|".join((base | r)[c] for c in hmda.LAR_COLUMNS) for r in rows]
    return "\n".join(["|".join(hmda.LAR_COLUMNS), *lines]) + "\n"


TS: Final = (
    "|".join(hmda.TS_COLUMNS)
    + "\n2025|4|549300WN576XI5QFH005|75-2945170|7|Aspire Financial, Inc.|TX|Dallas|75244|570\n"
    + '2025|4|5493001PFX3DEW7WS117|36-4148587|9|"Home Financing Center, Inc."|FL|Coral Gables|'
    + "02842|2\n"
    + "2025|4|254900KXU3FHXTSV7Z07||9|A\\C Aibonite\u00f1a Cr\ufffddito|PR||66086-0219|0\n"
)
"""A transmittal sheet: an RFC-quoted name (2021 has one), a backslash and U+FFFD in a name, empty
tax id and city, and zips with leading zeros and ZIP+4."""


def sink(tmp_path: Path, name: str, text: str, at: datetime = AT) -> int:
    """Gzip ``text`` and sink it as ``name``, sourced ``at`` from upload ``MODIFIED`` (or ``at``
    when later, so a later run's rows are a later upload's)."""
    (src := tmp_path / f"{name}.gz").write_bytes(gzip.compress(text.encode()))
    return hmda.sink_file(name, src, as_at=MODIFIED if at == AT else at, sourced_at=at)


def test_sink_adds_to_its_partition_only_and_rolls_back_whole(
    lake: Lake, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Snapshot and dynamic of one year coexist (same effective date, own upload). A row of another
    year or with a field too few or too many (polars alone would pad a short row with ``""``) is
    refused by the line pass; a failed cast or a count mismatch rolls back the insert: the
    partitions and the snapshot count stay as they were. A new upload lands beside the old, which
    stays; readers take the new; an upload held lands nothing again, and one run cannot land a
    file twice."""
    dynamic: str = "hmda.dynamic_2025_lar"
    assert sink(tmp_path, dynamic, lar({}, {}, {})) == 3
    assert sink(tmp_path, LAR_2025, lar({}, {})) == 2
    held: pl.DataFrame = lake("from lake.raw.ffiec.hmda.lar order by filename")
    assert sink(tmp_path, TS_2025, TS) == 3
    count: int = lake("from lake.snapshots()").height
    for year in ("2024", '"2025"'):
        with pytest.raises(ValueError, match=r"of 2 rows, 0 .* and 1 are not activity_year 2025"):
            sink(tmp_path, LAR_2025, lar({}, {"activity_year": year}), LATER)
    full: str = lar({}).splitlines()[1]
    for row in (
        full.rsplit("|", 1)[0],
        full + "|1",
        full.replace("|1|", '|"1|1"|', 1),  # a pipe inside quotes: not in any file seen
    ):
        with pytest.raises(ValueError, match=r"of 2 rows, 1 have not 99 fields and 0 are not"):
            sink(tmp_path, LAR_2025, lar({}) + row + "\n", LATER)
    with pytest.raises(duckdb.InvalidInputException):
        sink(tmp_path, TS_2025, TS.replace("|570\n", "|NA\n"), LATER)
    with monkeypatch.context() as mp:
        mp.setattr(pl, "len", lambda: pl.lit(5))  # the independent count disagrees
        with pytest.raises(ValueError, match=r"wrote \[\(1,\)\], counted 5"):
            sink(tmp_path, LAR_2025, lar({}), LATER)
    assert lake("from lake.snapshots()").height == count
    assert lake("from lake.raw.ffiec.hmda.lar order by filename").equals(held)
    assert hmda.held_uploads(TS_2025) == {MODIFIED}
    assert sink(tmp_path, LAR_2025, lar({"lei": "new"}), LATER) == 1
    assert sink(tmp_path, LAR_2025, lar({"lei": "again"}), LATER) == 0  # that upload is held
    (src := tmp_path / "again.gz").write_bytes(gzip.compress(lar({"lei": "again"}).encode()))
    with pytest.raises(ValueError, match="landed it already"):  # another upload, the same run
        hmda.sink_file(LAR_2025, src, as_at=datetime(2026, 11, 10, 9, tzinfo=UTC), sourced_at=LATER)
    assert hmda.held_uploads(LAR_2025) == {MODIFIED, LATER}
    assert lake(
        f"select filename, lei, {', '.join(LINEAGE)}, count(*) "  # noqa: S608
        "from lake.raw.ffiec.hmda.lar group by all order by all"
    ).rows() == [
        (dynamic, "1", date(2026, 3, 1), MODIFIED, AT, 3),
        (LAR_2025, "1", date(2026, 3, 1), MODIFIED, AT, 2),
        (LAR_2025, "new", date(2026, 3, 1), LATER, LATER, 1),
    ]
    table: str = "lake.raw.ffiec.hmda.lar"
    assert lake(
        f"select filename, lei from {table} where {current(table)} order by all"  # noqa: S608
    ).rows() == [(dynamic, "1"), (dynamic, "1"), (dynamic, "1"), (LAR_2025, "new")]


def test_fetch_skips_an_upload_the_partition_holds(
    lake: Lake, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Served the Last-Modified of any upload held, the latest or an older one: one HEAD, nothing
    written. Another: downloaded and landed beside. ``force``: a second copy, no HEAD."""
    served: list[datetime] = []
    heads: list[str] = []

    def head(name: str) -> hmda.ListingEntry:
        heads.append(name)
        return hmda.ListingEntry(name, 1, served[-1])

    def download(name: str, run: Run) -> RawFile:
        (src := tmp_path / f"{name}_{run.sourced_at:%d}.gz").write_bytes(gzip.compress(TS.encode()))
        return RawFile(src, served[-1])

    monkeypatch.setattr(_lake, "head", head)
    monkeypatch.setattr(_lake, "download", download)
    table: str = "lake.raw.ffiec.hmda.ts"

    def fetch(at: datetime, modified: datetime, *, force: bool = False) -> hmda.FetchResult:
        served.append(modified)
        return hmda.fetch(Run(at, tmp_path), TS_2025, force=force)

    assert fetch(AT, MODIFIED).rows == 3
    assert heads == []  # nothing held: no HEAD
    assert fetch(LATER, MODIFIED) == hmda.FetchResult(TS_2025, "unchanged", MODIFIED, 0, 0, table)
    newer = datetime(2026, 7, 1, tzinfo=UTC)
    third = datetime(2026, 11, 11, 8, 0, 0, tzinfo=UTC)
    assert fetch(LATER, newer).rows == 3
    assert fetch(third, MODIFIED).status == "unchanged"  # a rollback to an upload held
    assert fetch(third, newer, force=True).rows == 3
    assert heads == [TS_2025] * 3
    assert lake(
        f"select {', '.join(LINEAGE[1:])}, count(*) from {table} group by all order by all"  # noqa: S608
    ).rows() == [(MODIFIED, AT, 3), (newer, LATER, 3), (newer, third, 3)]
    assert lake(f"select distinct dd_sourced_at from {table} where {current(table)}").rows() == [  # noqa: S608
        (third,)
    ]
