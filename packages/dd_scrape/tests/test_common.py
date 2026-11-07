"""The engine: directory listing, data-file names, run directories, the conditional download
against an explicit earlier copy, and its retries.
"""

import gzip
import re
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Final

import niquests
import polars as pl
import pytest

from dd_scrape.bls import (
    CE,
    EXTRACTED_AT,
    LAKE,
    OE,
    QCEW,
    SM,
    SRC_MODIFIED_AT,
    BlsDatabase,
    RawFile,
    Run,
    defaults,
    discover,
    download,
    fetch,
    file_schema,
    file_url,
    is_data_file,
    start_run,
)
from dd_scrape.bls._common import LISTING_TZ
from incubate import load_incubator

type Lake = Callable[[str], pl.DataFrame]
"""The ``lake`` fixture: ``lake(sql)`` queries the ``tmp_path`` lake, attached as ``lake``."""
type Serve = Callable[
    [int, Mapping[str, str], bytes | tuple[bytes, int]], list[tuple[str, str, dict[str, str]]]
]
"""The ``serve`` fixture: ``serve(status, headers, body)`` records every attempt as ``(method, url,
request headers)``.
"""
LAST_MODIFIED: Final = "Wed, 14 Oct 2026 12:30:00 GMT"
MODIFIED: Final = datetime(2026, 10, 14, 12, 30, 0, tzinfo=UTC)
"""``LAST_MODIFIED`` parsed; its ``RUN_STAMP`` is ``20261014T123000Z``."""
AT: Final = datetime(2026, 11, 7, 8, 0, 0, tzinfo=UTC)
BODY: Final = (
    b"footnote_code\tfootnote_text\r\n"
    b"A\tData unavailable due to the 2025 lapse in appropriations.\r\n" * 40
)
HTML: Final = """<html><body><H1>download.bls.gov - /pub/time.series/sm/</H1><hr><pre>
<A HREF="/pub/time.series/">[To Parent Directory]</A><br><br>
    10/20/2026  2:00 PM        <dir> <A HREF="/pub/time.series/sm/arcsm/">arcsm</A><br>
    10/20/2026  2:00 PM        30133 <A HREF="/pub/time.series/sm/sm.area">sm.area</A><br>
    10/20/2026  2:01 PM    548863930 <A HREF="/pub/time.series/sm/sm.data.1.AllData">sm.data.1.AllData</A>
    10/20/2026  2:01 PM      1363402 <A HREF="/pub/time.series/sm/sm.data.49.VirginIslands">sm.data.49.VirginIslands</A>
    10/20/2026  2:00 PM         1046 <A HREF="/pub/time.series/sm/sm.contacts">sm.contacts</A><br>
     5/15/2026  9:00 AM           12 <A HREF="/pub/time.series/sm/sm.new.thing">sm.new.thing</A><br>
</pre><hr></body></html>"""  # noqa: E501


def started_run(tmp_path: Path) -> Run:
    """A run at ``AT`` under ``tmp_path``, its directory created."""
    run = Run(AT, tmp_path)
    run.dir.mkdir()
    return run


def earlier_run(tmp_path: Path, *files: str) -> Path:
    """An earlier run directory ``tmp_path/bls_20261101T000000Z`` holding ``files``, each BODY
    gzipped."""
    earlier: Path = tmp_path / "bls_20261101T000000Z"
    earlier.mkdir()
    for name in files:
        (earlier / name).write_bytes(gzip.compress(BODY))
    return earlier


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


@pytest.mark.parametrize("db", [OE, CE, SM], ids=lambda db: db.prefix)
def test_defaults_are_every_fixed_table_plus_all_data(serve: Serve, db: BlsDatabase) -> None:
    sent = serve(500, {}, b"")
    assert defaults(db) == (*db.schemas, *db.all_data) == db.defaults
    assert len(db.all_data) == 1
    assert all(is_data_file(name, db) for name in db.all_data)
    assert all(name.startswith(f"{db.prefix}.") for name in defaults(db))
    assert sent == []  # offline: a superset needs no listing


def test_the_offline_defaults_property_refuses_qcew() -> None:
    """``BlsDatabase.defaults`` stays for ``dd_clean`` (``OE.defaults``) but cannot list qcew."""
    with pytest.raises(ValueError, match="qcew has no all_data superset"):
        _ = QCEW.defaults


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


def test_discover_requests_trailing_slash_and_classifies_every_file(serve: Serve) -> None:
    sent = serve(200, {"Content-Encoding": "gzip"}, gzip.compress(HTML.encode()))
    entries = discover(SM)
    assert [url for _, url, _ in sent] == ["https://download.bls.gov/pub/time.series/sm/"]
    assert [(e.name, e.kind, e.size) for e in entries] == [  # <dir> rows are skipped
        ("sm.area", "table", 30133),
        ("sm.data.1.AllData", "data", 548863930),
        ("sm.data.49.VirginIslands", "data", 1363402),
        ("sm.contacts", "doc", 1046),
        ("sm.new.thing", "unknown", 12),
    ]
    assert entries[-1].modified == datetime(2026, 5, 15, 9, 0, tzinfo=LISTING_TZ)
    assert entries[-1].modified == parsedate_to_datetime("Fri, 15 May 2026 14:00:00 GMT")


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


def test_download_names_file_after_last_modified(
    serve: Serve, tmp_path: Path, naps: list[float]
) -> None:
    sent = serve(
        200, {"Content-Encoding": "gzip", "Last-Modified": LAST_MODIFIED}, gzip.compress(BODY)
    )
    run = started_run(tmp_path)
    got = download(CE, "ce.footnote", run)
    assert got == RawFile(run.dir / "ce.footnote_20261014T123000Z.gz", "downloaded", MODIFIED)
    assert got.src_modified_at == parsedate_to_datetime(LAST_MODIFIED)
    assert got.src_modified_at.tzinfo is UTC
    assert gzip.decompress(got.path.read_bytes()) == BODY  # decoded by niquests, gzipped again
    assert got.path.read_bytes()[4:8] == int(MODIFIED.timestamp()).to_bytes(4, "little")  # mtime
    assert [p.name for p in run.dir.iterdir()] == ["ce.footnote_20261014T123000Z.gz"]  # no .part
    assert sent == [  # the User-Agent and nothing else: unconditional
        (
            "GET",
            "https://download.bls.gov/pub/time.series/ce/ce.footnote",
            {"User-Agent": sent[0][2]["User-Agent"]},
        )
    ]
    assert sent[0][2]["User-Agent"].startswith("dd-scrape/")
    assert naps == [1.0]  # the polite delay, nothing retried


def test_download_not_modified_returns_from_existing_itself(serve: Serve, tmp_path: Path) -> None:
    existing: Path = (
        earlier_run(tmp_path, "ce.footnote_20261014T123000Z.gz") / "ce.footnote_20261014T123000Z.gz"
    )
    run = started_run(tmp_path)
    sent = serve(304, {"Last-Modified": LAST_MODIFIED}, b"")
    assert download(CE, "ce.footnote", run, from_existing=existing) == RawFile(
        existing, "not_modified", MODIFIED
    )
    assert sent[0][2]["If-Modified-Since"] == LAST_MODIFIED  # from the name, not the mtime
    assert list(run.dir.iterdir()) == []  # nothing linked or copied: converted where it is
    assert gzip.decompress(existing.read_bytes()) == BODY


def test_download_modified_since_from_existing_downloads_afresh(
    serve: Serve, tmp_path: Path
) -> None:
    existing: Path = (
        earlier_run(tmp_path, "ce.footnote_20261001T000000Z.gz") / "ce.footnote_20261001T000000Z.gz"
    )
    run = started_run(tmp_path)
    sent = serve(200, {"Content-Length": str(len(BODY)), "Last-Modified": LAST_MODIFIED}, BODY)
    got = download(CE, "ce.footnote", run, from_existing=existing)
    assert got == RawFile(run.dir / "ce.footnote_20261014T123000Z.gz", "downloaded", MODIFIED)
    assert sent[0][2]["If-Modified-Since"] == "Thu, 01 Oct 2026 00:00:00 GMT"
    assert gzip.decompress(got.path.read_bytes()) == BODY
    assert gzip.decompress(existing.read_bytes()) == BODY  # earlier runs are never touched


@pytest.mark.parametrize(
    "bad",
    [
        "ce.footnote",
        "ce.footnote_20261014T123000Z",  # not gzipped
        "ce.footnote_20261014T123000Z.gz.part",
        "sm.area_20261014T123000Z.gz",
        "ce.footnote_2026-10-14",
    ],
)
def test_download_rejects_from_existing_without_a_stamp_before_any_request(
    serve: Serve, tmp_path: Path, naps: list[float], bad: str
) -> None:
    existing: Path = earlier_run(tmp_path, bad) / bad
    sent = serve(304, {}, b"")
    with pytest.raises(ValueError, match=r"does not match format|unconverted data"):  # strptime
        download(CE, "ce.footnote", started_run(tmp_path), from_existing=existing)
    assert sent == []
    assert naps == []


def test_download_rejects_file_of_other_database_before_any_request(
    serve: Serve, tmp_path: Path, naps: list[float]
) -> None:
    sent = serve(200, {"Content-Length": str(len(BODY)), "Last-Modified": LAST_MODIFIED}, BODY)
    run = started_run(tmp_path)
    with pytest.raises(ValueError, match="not a ce file"):
        download(CE, "sm.area", run)
    assert sent == []
    assert naps == []
    assert list(run.dir.iterdir()) == []


def test_download_without_last_modified_is_an_error(
    serve: Serve, tmp_path: Path, naps: list[float]
) -> None:
    sent = serve(200, {"Content-Length": str(len(BODY))}, BODY)
    run = started_run(tmp_path)
    with pytest.raises(ValueError, match="without a Last-Modified"):
        download(CE, "ce.footnote", run)
    assert len(sent) == 1  # not retried: the server will not grow a header
    assert naps == [1.0]
    assert list(run.dir.iterdir()) == []


def test_download_304_without_a_baseline_is_an_error(serve: Serve, tmp_path: Path) -> None:
    serve(304, {}, b"")
    with pytest.raises(ValueError, match="304"):
        download(CE, "ce.footnote", started_run(tmp_path))


def test_fetch_from_run_uses_its_newest_copy_of_the_file(
    serve: Serve, lake: Lake, tmp_path: Path
) -> None:
    earlier: Path = earlier_run(
        tmp_path,
        "ce.footnote_20261001T000000Z.gz",
        "ce.footnote_20261014T123000Z.gz",
        "sm.area_20261101T000000Z.gz",
    )
    (earlier / "ce.footnote_20261101T000000Z.gz.part").write_bytes(BODY[:50])  # never a baseline
    run = started_run(tmp_path)
    sent = serve(304, {}, b"")
    r = fetch(CE, "ce.footnote", run=run, from_run=earlier)
    assert (r.status, r.src_modified_at, r.bytes, r.rows, r.table) == (
        "not_modified",
        MODIFIED,
        (earlier / "ce.footnote_20261014T123000Z.gz").stat().st_size,
        BODY.count(b"\r\n") - 1,  # every line but the header is a row
        "lake.bls.raw.ce_footnote",
    )
    assert sent[0][2]["If-Modified-Since"] == LAST_MODIFIED
    df: pl.DataFrame = lake(f"from {r.table}")
    assert df.height == r.rows
    assert df[EXTRACTED_AT].unique().to_list() == [AT]
    assert df[SRC_MODIFIED_AT].unique().to_list() == [MODIFIED]


def test_fetch_from_run_without_the_file_is_unconditional(
    serve: Serve, lake: Lake, tmp_path: Path
) -> None:
    earlier: Path = earlier_run(tmp_path, "sm.area_20261101T000000Z.gz")
    run = started_run(tmp_path)
    sent = serve(200, {"Content-Length": str(len(BODY)), "Last-Modified": LAST_MODIFIED}, BODY)
    r = fetch(CE, "ce.footnote", run=run, from_run=earlier)
    assert (r.status, r.src_modified_at, r.table) == (
        "downloaded",
        MODIFIED,
        "lake.bls.raw.ce_footnote",
    )
    assert lake("select count(*) as n from lake.bls.raw.ce_footnote")["n"].to_list() == [r.rows]
    assert "If-Modified-Since" not in sent[0][2]
    assert gzip.decompress((run.dir / "ce.footnote_20261014T123000Z.gz").read_bytes()) == BODY


def test_download_http_error_is_not_retried(
    serve: Serve, tmp_path: Path, naps: list[float]
) -> None:
    sent = serve(404, {"Content-Length": "0"}, b"")
    run = started_run(tmp_path)
    with pytest.raises(niquests.exceptions.HTTPError, match="404"):
        download(CE, "ce.data.Nope", run)
    assert len(sent) == 1
    assert naps == [1.0]
    assert list(run.dir.iterdir()) == []


def test_download_truncated_body_is_retried_and_leaves_nothing(
    serve: Serve, tmp_path: Path, naps: list[float]
) -> None:
    sent = serve(
        200, {"Content-Length": str(len(BODY)), "Last-Modified": LAST_MODIFIED}, (BODY, 100)
    )
    run = started_run(tmp_path)
    with pytest.raises(niquests.exceptions.RequestException):
        download(CE, "ce.footnote", run)
    assert len(sent) == 4  # every attempt
    assert len(naps) == 4 + 3  # a polite delay per attempt, a back-off between attempts
    assert list(run.dir.iterdir()) == []  # each failed attempt deletes its .part
