"""HMDA (``dd_scrape.ffiec.hmda``): what its sink refuses, what each mode downloads and what a
subset selects."""

import gzip
import io
import zipfile
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, date, datetime
from email.utils import format_datetime
from pathlib import Path
from typing import Final, Literal

import duckdb
import polars as pl
import pytest

from dd_scrape._dataset import Flags, plan
from dd_scrape._run import Landed, Listed, RawFile, Run
from dd_scrape.bls import _common
from dd_scrape.ffiec.hmda import DATASET, _files
from dd_scrape.ffiec.hmda._schemas import LAR_COLUMNS, TS_COLUMNS
from duckdata import AS_AT_DATE, LINEAGE, SOURCED_AT

type Lake = Callable[[str], pl.DataFrame]
type Mode = Literal["if-changed", "from-scratch"]
type Serve = Callable[[int, Mapping[str, str], bytes], list[tuple[str, str, dict[str, str]]]]

AT, LATER, LATEST = (datetime(2026, 11, day, 8, 0, 0, tzinfo=UTC) for day in (9, 10, 11))
"""The starts of three runs."""
MODIFIED: Final = datetime(2026, 6, 23, 13, 29, 40, tzinfo=UTC)
LAR_2025: Final = "hmda.snapshot_2025_lar"
TS_2025: Final = "hmda.snapshot_2025_ts"
TS_TABLE: Final = "lake.raw.ffiec.hmda.ts"


def lar(*rows: dict[str, str]) -> str:
    """A pipe LAR: its header then one line per row, every unnamed cell ``1`` and the year 2025."""
    base: dict[str, str] = dict.fromkeys(LAR_COLUMNS, "1") | {"activity_year": "2025"}
    lines: list[str] = ["|".join((base | r)[c] for c in LAR_COLUMNS) for r in rows]
    return "\n".join(["|".join(LAR_COLUMNS), *lines]) + "\n"


TS: Final = (
    "|".join(TS_COLUMNS)
    + "\n2025|4|549300WN576XI5QFH005|75-2945170|7|Aspire Financial, Inc.|TX|Dallas|75244|570\n"
    + '2025|4|5493001PFX3DEW7WS117|36-4148587|9|"Home Financing Center, Inc."|FL|Coral Gables|'
    + "02842|2\n"
    + "2025|4|254900KXU3FHXTSV7Z07||9|A\\C Aibonite\u00f1a Cr\ufffddito|PR||66086-0219|0\n"
)
"""What parsing could mangle: a quoted name, a backslash, U+FFFD, empty fields, leading zeros."""


def test_the_sink_adds_to_its_partition_only_and_refuses_a_malformed_file(
    lake: Lake, tmp_path: Path
) -> None:
    """Snapshot and dynamic of one year coexist (same effective date, own upload). A row of another
    year or with a field too few or too many (polars alone would pad a short row with ``""``) is
    refused by the line pass, a failed cast rolls back the insert."""

    def sink(name: str, text: str, at: datetime = AT) -> int:
        raw = RawFile(Run(DATASET.facts.key, at, tmp_path), name, MODIFIED)
        raw.run.dir.mkdir(parents=True, exist_ok=True)
        raw.path.write_bytes(gzip.compress(text.encode()))
        [landed] = DATASET.land(raw)
        return landed.rows

    dynamic: str = "hmda.dynamic_2025_lar"
    assert sink(dynamic, lar({}, {}, {})) == 3
    assert sink(LAR_2025, lar({}, {})) == 2
    assert sink(TS_2025, TS) == 3
    held: pl.DataFrame = lake("from lake.raw.ffiec.hmda.lar order by filename")
    assert held.group_by("filename", *LINEAGE).len().sort("len").rows() == [
        (LAR_2025, date(2026, 3, 1), MODIFIED, AT, 2),
        (dynamic, date(2026, 3, 1), MODIFIED, AT, 3),
    ]
    assert lake(f"select respondent_name, tax_id, respondent_zip_code from {TS_TABLE}").rows() == [  # noqa: S608
        ("Aspire Financial, Inc.", "75-2945170", "75244"),
        ("Home Financing Center, Inc.", "36-4148587", "02842"),
        ("A\\C Aibonite\u00f1a Cr\ufffddito", "", "66086-0219"),
    ]
    # the 2018 snapshot's own name for one column
    old = lar({"activity_year": "2018"}).replace("combined_loan_to_value", "loan_to_value")
    assert sink("hmda.snapshot_2018_lar", old) == 1
    with pytest.raises(ValueError, match="columns"):
        sink("hmda.snapshot_2018_lar", old.replace("loan_to_value", "ltv"), LATER)
    snapshots: int = lake("from lake.snapshots()").height
    for year in ("2024", '"2025"'):
        with pytest.raises(ValueError, match=r"of 2 rows, 0 .* and 1 are not activity_year 2025"):
            sink(LAR_2025, lar({}, {"activity_year": year}), LATER)
    full: str = lar({}).splitlines()[1]
    for row in (
        full.rsplit("|", 1)[0],
        full + "|1",
        full.replace("|1|", '|"1|1"|', 1),  # a pipe inside quotes: not in any file seen
    ):
        with pytest.raises(ValueError, match=r"of 2 rows, 1 have not 99 fields and 0 are not"):
            sink(LAR_2025, lar({}) + row + "\n", LATER)
    with pytest.raises(duckdb.InvalidInputException):
        sink(TS_2025, TS.replace("|570\n", "|NA\n"), LATER)
    assert lake("from lake.snapshots()").height == snapshots


def test_each_mode_downloads_what_it_should(
    serve: Serve, lake: Lake, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The zip's member lands through ``download``; a ``Last-Modified`` of any upload held, the
    latest or an older one, is nothing new."""
    with zipfile.ZipFile(buf := io.BytesIO(), "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("2025_public_ts_pipe.txt", TS)
        zf.writestr("__MACOSX/._2025_public_ts_pipe.txt", "x")
    body = buf.getvalue()

    def scraped(
        at: datetime, mode: Mode, modified: datetime, status: int = 200
    ) -> tuple[Sequence[Landed], list[str]]:
        """What a scrape landed, and the methods of its requests, FFIEC serving that upload."""
        run = Run(DATASET.facts.key, at, tmp_path)
        run.dir.mkdir(parents=True, exist_ok=True)
        headers = {
            "Content-Length": str(len(body)),
            "Last-Modified": format_datetime(modified, usegmt=True),
        }
        sent = serve(status, headers, body)
        monkeypatch.setitem(
            _files.SESSION.adapters, "https://", _common.SESSION.adapters["https://"]
        )
        landing = plan(DATASET, DATASET.land, resumes=False).tasks(
            (TS_2025,), Flags(if_changed=mode == "if-changed")
        )[TS_2025]
        return landing(run), [method for method, *_ in sent]

    newer = datetime(2026, 7, 1, tzinfo=UTC)
    three = [Landed(TS_TABLE, 3)]
    assert scraped(AT, "if-changed", MODIFIED) == (three, ["GET"])  # nothing held: no HEAD
    assert scraped(LATER, "if-changed", MODIFIED) == ([], ["HEAD"])
    assert scraped(LATER, "if-changed", newer) == (three, ["HEAD", "GET"])
    assert scraped(LATEST, "if-changed", MODIFIED) == ([], ["HEAD"])
    assert scraped(LATEST, "from-scratch", newer) == (three, ["GET"])
    with pytest.raises(FileNotFoundError, match="404"):
        scraped(LATEST, "if-changed", newer, 404)
    assert lake(
        f"select {AS_AT_DATE}, {SOURCED_AT}, count(*) from {TS_TABLE} group by all order by all"  # noqa: S608
    ).rows() == [(MODIFIED, AT, 3), (newer, LATER, 3), (newer, LATEST, 3)]


def test_a_subset_is_file_names_years_and_products(monkeypatch: pytest.MonkeyPatch) -> None:
    """Years and products intersect, a file name adds that file; only a year or a product asks
    what is published."""
    asked: list[str] = []

    def head(file: _files.HmdaFile) -> Listed | None:
        asked.append(file.name)
        return Listed(file.name, 1, MODIFIED) if file.year <= 2019 else None

    monkeypatch.setattr(_files, "head", head)

    def names(*subset: str) -> list[str]:
        return [name.removeprefix("hmda.") for name in DATASET.parts(subset)]

    snapshot = [f"snapshot_{y}_{k}" for y in (2018, 2019) for k in ("ts", "lar")]
    dynamic = [name.replace("snapshot", "dynamic") for name in snapshot]
    assert names() == [*snapshot, *dynamic]
    assert names("2019") == [*snapshot[2:], *dynamic[2:]]
    asked.clear()
    assert names("2019", "snapshot") == snapshot[2:]
    assert not any("dynamic" in name for name in asked)
    assert names("dynamic", "hmda.snapshot_2018_ts") == ["snapshot_2018_ts", *dynamic]
    asked.clear()
    assert names("hmda.snapshot_2030_ts") == ["snapshot_2030_ts"]
    assert asked == []
    with pytest.raises(LookupError, match="2020"):
        names("2019", "2020")
    for token in ("2024", "snapshot", "dynamic", LAR_2025):
        DATASET.check(token)
    for token in ("lar", "ts", "snapshot_2024", "2017", "\u00b2", "hmda.snapshot_2025_lar\n"):
        with pytest.raises(ValueError, match="not an hmda file"):
            DATASET.check(token)
