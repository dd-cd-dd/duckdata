"""The primitives: data-file names and URLs, run directories, the gzipped raw file, the lake."""

import gzip
import re
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Final

import pytest

from dd_scrape.bls import (
    CE,
    LAKE,
    OE,
    QCEW,
    SM,
    BlsDatabase,
    Run,
    file_schema,
    file_url,
    is_data_file,
    start_run,
    store_raw,
)
from incubate import load_incubator

MODIFIED: Final = datetime(2026, 10, 14, 12, 30, 0, tzinfo=UTC)
"""Its ``RUN_STAMP`` is ``20261014T123000Z``."""
AT: Final = datetime(2026, 11, 7, 8, 0, 0, tzinfo=UTC)
BODY: Final = b"footnote_code\tfootnote_text\r\nA\tData unavailable.\r\n" * 40


@pytest.mark.parametrize(
    ("name", "db", "expected"),
    [
        ("ce.data.0.AllCESSeries", CE, True),
        ("ce.data.00a.TotalNonfarm.Employment", CE, True),
        ("sm.data.1.AllData", SM, True),
        ("oe.data.0.Current", OE, True),
        ("qcew.1990_annual_singlefile", QCEW, True),
        ("qcew.2026_qtrly_singlefile", QCEW, True),
        ("sm.data.1.AllData", CE, False),  # another database
        ("ce.series", CE, False),  # a fixed table
        ("ce.data.", CE, False),
        ("ce.data.../etc", CE, False),  # nothing that could leave the directory
        ("ce.data.x y", CE, False),
        ("qcew.2025_q1_by_size", QCEW, False),  # out of scope: no schema
        ("qcew.20251_qtrly_singlefile", QCEW, False),
        ("qcew.2025_qtrly_singlefile/../x", QCEW, False),
        ("qcew.2025_qtrly_singlefile", CE, False),
        ("ce.data.0.AllCESSeries", QCEW, False),
        ("qcew.area_titles", QCEW, False),  # a fixed table
        ("qcew.\uff12\uff10\uff12\uff15_qtrly_singlefile", QCEW, False),  # fullwidth digits
        ("qcew.\u0662\u0660\u0662\u0665_annual_singlefile", QCEW, False),  # Arabic-Indic digits
    ],
)
def test_is_data_file(name: str, db: BlsDatabase, expected: bool) -> None:
    assert is_data_file(name, db) is expected


@pytest.mark.parametrize(
    ("db", "name", "url"),
    [
        (OE, "oe.series", "https://download.bls.gov/pub/time.series/oe/oe.series"),
        (
            CE,
            "ce.data.0.AllCESSeries",
            "https://download.bls.gov/pub/time.series/ce/ce.data.0.AllCESSeries",
        ),
        (
            QCEW,
            "qcew.2025_qtrly_singlefile",
            "https://data.bls.gov/cew/data/files/2025/csv/2025_qtrly_singlefile.zip",
        ),
        (
            QCEW,
            "qcew.1990_annual_singlefile",
            "https://data.bls.gov/cew/data/files/1990/csv/1990_annual_singlefile.zip",
        ),
        (
            QCEW,
            "qcew.area_titles",
            "https://www.bls.gov/cew/classifications/areas/area-titles-csv.csv",
        ),
        (
            QCEW,
            "qcew.agglevel_titles",
            "https://www.bls.gov/cew/classifications/aggregation/agg-level-titles-csv.csv",
        ),
    ],
)
def test_file_url(db: BlsDatabase, name: str, url: str) -> None:
    assert file_url(db, name) == url


def test_file_url_rejects_a_name_that_is_not_a_file_of_the_database() -> None:
    with pytest.raises(ValueError, match="not a qcew file"):
        file_url(QCEW, "qcew.2025_q1_by_size")
    with pytest.raises(ValueError, match="not a ce file"):
        file_url(CE, "qcew.area_titles")


def test_file_schema_is_data_schema_for_any_data_file_and_rejects_other_databases() -> None:
    assert file_schema(CE, "ce.data.Goog").names() == [
        "series_id",
        "year",
        "period",
        "value",
        "footnote_codes",
    ]
    assert file_schema(SM, "sm.area") is SM.schemas["sm.area"]
    with pytest.raises(ValueError, match="not a ce file"):
        file_schema(CE, "sm.data.1.AllData")
    with pytest.raises(ValueError, match="not a sm file"):
        file_schema(SM, "ce.series")


def test_lake_is_the_incubators(monkeypatch: pytest.MonkeyPatch) -> None:
    """``LAKE`` copies ``incubator.lake_database()``: a change to either must fail here."""
    repo: Path = Path(__file__).resolve().parents[3]
    monkeypatch.syspath_prepend(repo)
    monkeypatch.chdir(repo)
    assert load_incubator().lake() == LAKE


def test_start_run_creates_the_stamped_directory(tmp_path: Path) -> None:
    (tmp_path / "bls_20260301T120000Z").mkdir()  # other runs are nothing to a new one
    run = start_run(tmp_path)
    assert run.cache == tmp_path
    assert run.extracted_at.tzinfo is UTC
    assert run.extracted_at.microsecond == 0
    assert run.dir == tmp_path / f"bls_{run.extracted_at:%Y%m%dT%H%M%SZ}"
    assert run.dir.is_dir()
    assert re.fullmatch(r"bls_\d{8}T\d{6}Z", run.dir.name)


def test_store_raw_gzips_chunks_onto_the_stamped_name(tmp_path: Path) -> None:
    run = Run(AT, tmp_path)
    run.dir.mkdir()
    dest: Path = store_raw(run, "ce.footnote", MODIFIED, [BODY[:100], BODY[100:]])
    assert dest == run.dir / "ce.footnote_20261014T123000Z.gz"
    assert gzip.decompress(dest.read_bytes()) == BODY
    assert dest.read_bytes()[4:8] == int(MODIFIED.timestamp()).to_bytes(4, "little")  # mtime
    assert [p.name for p in run.dir.iterdir()] == [dest.name]  # no .part


def test_store_raw_failing_chunks_leave_nothing(tmp_path: Path) -> None:
    run = Run(AT, tmp_path)
    run.dir.mkdir()

    def chunks() -> Iterator[bytes]:
        yield BODY[:100]
        raise OSError("connection reset")

    with pytest.raises(OSError, match="connection reset"):
        store_raw(run, "ce.footnote", MODIFIED, chunks())
    assert list(run.dir.iterdir()) == []  # neither the stamped .gz nor its .part
