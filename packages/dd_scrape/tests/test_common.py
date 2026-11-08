"""The primitives: data-file names and URLs, run directories, the gzipped raw file, the HEAD of a
served file, and the lake's record of what it holds."""

import gzip
import re
from collections.abc import Callable, Iterator, Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Final

import duckdb
import polars as pl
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
    replace_raw_table,
    served_modified,
    start_run,
    store_raw,
    table_modified,
)
from incubate import load_incubator

MODIFIED: Final = datetime(2026, 10, 14, 12, 30, 0, tzinfo=UTC)
"""Its ``RUN_STAMP`` is ``20261014T123000Z``."""
AT: Final = datetime(2026, 11, 7, 8, 0, 0, tzinfo=UTC)
BODY: Final = b"footnote_code\tfootnote_text\r\nA\tData unavailable.\r\n" * 40
LAST_MODIFIED: Final = "Wed, 14 Oct 2026 12:30:00 GMT"
"""``MODIFIED`` as an HTTP date."""
type Lake = Callable[[str], pl.DataFrame]
"""The ``lake`` fixture: ``lake(sql)`` queries the ``tmp_path`` lake, attached as ``lake``."""
type Serve = Callable[
    [int, Mapping[str, str], bytes | tuple[bytes, int]], list[tuple[str, str, dict[str, str]]]
]
"""The ``serve`` fixture: ``serve(status, headers, body)`` records every attempt as ``(method, url,
request headers)``."""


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


def test_served_modified_is_one_head_of_the_file(serve: Serve, naps: list[float]) -> None:
    sent = serve(200, {"Content-Length": str(len(BODY)), "Last-Modified": LAST_MODIFIED}, BODY)
    served: datetime = served_modified(SM, "sm.footnote")
    assert served == MODIFIED
    assert served.tzinfo is UTC
    assert [(m, u) for m, u, _ in sent] == [
        ("HEAD", "https://download.bls.gov/pub/time.series/sm/sm.footnote")
    ]
    assert naps == [1.0]


def test_served_modified_without_last_modified_or_of_another_database_is_an_error(
    serve: Serve,
) -> None:
    sent = serve(200, {"Content-Length": "0"}, b"")
    with pytest.raises(ValueError, match="not a oe file"):
        served_modified(OE, "ce.footnote")
    assert sent == []  # checked before any request
    with pytest.raises(ValueError, match=r"oe\.release: HEAD without a Last-Modified"):
        served_modified(OE, "oe.release")
    assert len(sent) == 1  # not retried: the server will not grow a header


def test_table_modified_is_none_until_the_sink_creates_the_table(
    lake: Lake, tmp_path: Path
) -> None:
    assert table_modified(CE, "ce.footnote") is None  # the time.series sink creates its tables
    (tmp_path / "ce.footnote").write_bytes(BODY)
    assert (
        replace_raw_table(
            CE,
            "ce.footnote",
            tmp_path / "ce.footnote",
            quoted=False,
            extracted_at=AT,
            src_modified_at=MODIFIED,
        )
        == BODY.count(b"\r\n") - 1  # BODY repeats its header: those lines are rows too
    )
    snapshots: int = lake("select count(*) as n from lake.snapshots()")["n"].item()
    assert table_modified(CE, "ce.footnote") == MODIFIED  # the upload, not the run's start
    assert table_modified(SM, "sm.footnote") is None  # another file's table is not this one's
    # attached read only: the lookup commits nothing, not even an empty snapshot
    assert lake("select count(*) as n from lake.snapshots()")["n"].item() == snapshots


def test_table_modified_of_an_empty_table_is_none(lake: Lake, tmp_path: Path) -> None:
    (tmp_path / "ce.footnote").write_bytes(BODY.splitlines(keepends=True)[0])  # the header alone
    assert (
        replace_raw_table(
            CE,
            "ce.footnote",
            tmp_path / "ce.footnote",
            quoted=False,
            extracted_at=AT,
            src_modified_at=MODIFIED,
        )
        == 0
    )
    assert table_modified(CE, "ce.footnote") is None


def test_table_modified_without_the_bls_raw_schema_is_a_catalog_error(lake: Lake) -> None:
    lake("drop schema lake.bls.raw cascade")  # as if V1 had never run
    with pytest.raises(duckdb.CatalogException, match=r"ce\.footnote: the lake has no bls\.raw"):
        table_modified(CE, "ce.footnote")


def test_table_modified_rejects_a_name_of_another_database_before_opening_the_lake(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.chdir(tmp_path)  # no lake here: attaching one would be a duckdb.Error
    with pytest.raises(ValueError, match="not a ce file"):
        table_modified(CE, "sm.footnote")
    with pytest.raises(ValueError, match="not a oe file"):
        table_modified(OE, "oe.series; drop table x")
    assert list(tmp_path.iterdir()) == []
