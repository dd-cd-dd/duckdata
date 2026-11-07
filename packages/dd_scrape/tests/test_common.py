"""The engine: listing parsing, data-file names, run directories, the conditional download against
an explicit earlier copy and its retries.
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
    OE,
    SM,
    SRC_MODIFIED_AT,
    BlsDatabase,
    Download,
    Prefix,
    Run,
    discover,
    download,
    fetch,
    is_data_file,
    parse_listing,
    schema_of,
)
from dd_scrape.bls._common import LISTING_TZ, RUN_STAMP

type Serve = Callable[
    [int, Mapping[str, str], bytes | tuple[bytes, int]], list[tuple[str, dict[str, str]]]
]
"""The ``serve`` fixture: ``serve(status, headers, body)`` records every attempt as ``(url, request
headers)``.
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


def test_parse_listing_classifies_and_skips_directories() -> None:
    entries = parse_listing(SM, HTML)
    assert [(e.name, e.kind, e.size) for e in entries] == [
        ("sm.area", "table", 30133),
        ("sm.data.1.AllData", "data", 548863930),
        ("sm.data.49.VirginIslands", "data", 1363402),
        ("sm.contacts", "doc", 1046),
        ("sm.new.thing", "unknown", 12),
    ]
    assert entries[-1].modified == datetime(2026, 5, 15, 9, 0, tzinfo=LISTING_TZ)
    assert entries[-1].modified == parsedate_to_datetime("Fri, 15 May 2026 14:00:00 GMT")


@pytest.mark.parametrize(
    ("name", "prefix", "expected"),
    [
        ("ce.data.0.AllCESSeries", "ce", True),
        ("ce.data.00a.TotalNonfarm.Employment", "ce", True),
        ("sm.data.1.AllData", "sm", True),
        ("oe.data.0.Current", "oe", True),
        ("sm.data.1.AllData", "ce", False),  # another database
        ("ce.series", "ce", False),  # a fixed table
        ("ce.data.", "ce", False),
        ("ce.data.../etc", "ce", False),  # nothing that could leave the directory
        ("ce.data.x y", "ce", False),
    ],
)
def test_is_data_file(name: str, prefix: Prefix, expected: bool) -> None:
    assert is_data_file(name, prefix) is expected


@pytest.mark.parametrize("db", [OE, CE, SM], ids=lambda db: db.prefix)
def test_defaults_are_every_fixed_table_plus_all_data(db: BlsDatabase) -> None:
    assert db.defaults == (*db.schemas, db.all_data)
    assert is_data_file(db.all_data, db.prefix)
    assert all(name.startswith(f"{db.prefix}.") for name in db.defaults)


def test_schema_of_rejects_other_database() -> None:
    assert schema_of(CE, "ce.data.Goog").names() == [
        "series_id",
        "year",
        "period",
        "value",
        "footnote_codes",
    ]
    with pytest.raises(ValueError, match="not a ce file"):
        schema_of(CE, "sm.data.1.AllData")
    with pytest.raises(ValueError, match="not a sm file"):
        schema_of(SM, "ce.series")


def test_discover_requests_trailing_slash_and_parses(serve: Serve) -> None:
    sent = serve(200, {"Content-Encoding": "gzip"}, gzip.compress(HTML.encode()))
    assert [e.name for e in discover(SM) if e.kind == "data"] == [
        "sm.data.1.AllData",
        "sm.data.49.VirginIslands",
    ]
    assert [url for url, _ in sent] == ["https://download.bls.gov/pub/time.series/sm/"]


def run_in(tmp_path: Path) -> Run:
    """A run at ``AT`` under ``tmp_path``, its directory created."""
    run = Run(AT, tmp_path / f"bls_{AT:{RUN_STAMP}}")
    run.dir.mkdir()
    return run


def earlier_run(tmp_path: Path, *files: str) -> Path:
    """An earlier run directory ``tmp_path/bls_20261101T000000Z`` holding ``files``, each BODY."""
    earlier: Path = tmp_path / "bls_20261101T000000Z"
    earlier.mkdir()
    for name in files:
        (earlier / name).write_bytes(BODY)
    return earlier


def test_run_start_stamps_dir(tmp_path: Path) -> None:
    (tmp_path / "bls_20260301T120000Z").mkdir()  # other runs are nothing to a new one
    run = Run.start(tmp_path)
    assert run == Run(run.extracted_at, tmp_path / f"bls_{run.extracted_at:{RUN_STAMP}}")
    assert run.extracted_at.tzinfo is UTC
    assert run.extracted_at.microsecond == 0
    assert run.dir.is_dir()
    assert re.fullmatch(r"bls_\d{8}T\d{6}Z", run.dir.name)


def test_download_names_file_after_last_modified(
    serve: Serve, tmp_path: Path, naps: list[float]
) -> None:
    sent = serve(
        200, {"Content-Encoding": "gzip", "Last-Modified": LAST_MODIFIED}, gzip.compress(BODY)
    )
    run = run_in(tmp_path)
    got = download(CE, "ce.footnote", run)
    assert got == Download(run.dir / "ce.footnote_20261014T123000Z", "downloaded", MODIFIED)
    assert got.src_modified_at == parsedate_to_datetime(LAST_MODIFIED)
    assert got.src_modified_at.tzinfo is UTC
    assert got.path.read_bytes() == BODY  # gzip decoded by niquests
    assert [p.name for p in run.dir.iterdir()] == [
        "ce.footnote_20261014T123000Z"
    ]  # no .part left behind
    assert sent == [
        (
            "https://download.bls.gov/pub/time.series/ce/ce.footnote",
            {"User-Agent": sent[0][1]["User-Agent"]},
        )
    ]
    assert sent[0][1]["User-Agent"].startswith(
        "dd-scrape/"
    )  # and no If-Modified-Since: unconditional
    assert naps == [1.0]  # the polite delay, nothing retried


def test_download_not_modified_returns_from_existing_itself(serve: Serve, tmp_path: Path) -> None:
    existing: Path = (
        earlier_run(tmp_path, "ce.footnote_20261014T123000Z") / "ce.footnote_20261014T123000Z"
    )
    run = run_in(tmp_path)
    sent = serve(304, {"Last-Modified": LAST_MODIFIED}, b"")
    assert download(CE, "ce.footnote", run, from_existing=existing) == Download(
        existing, "not_modified", MODIFIED
    )
    assert (
        sent[0][1]["If-Modified-Since"] == LAST_MODIFIED
    )  # from the name, not the mtime (which is now)
    assert (
        list(run.dir.iterdir()) == []
    )  # nothing linked or copied: convert reads the existing file where it is
    assert existing.read_bytes() == BODY


def test_download_modified_since_from_existing_downloads_afresh(
    serve: Serve, tmp_path: Path
) -> None:
    existing: Path = (
        earlier_run(tmp_path, "ce.footnote_20261001T000000Z") / "ce.footnote_20261001T000000Z"
    )
    run = run_in(tmp_path)
    sent = serve(200, {"Content-Length": str(len(BODY)), "Last-Modified": LAST_MODIFIED}, BODY)
    got = download(CE, "ce.footnote", run, from_existing=existing)
    assert got == Download(run.dir / "ce.footnote_20261014T123000Z", "downloaded", MODIFIED)
    assert sent[0][1]["If-Modified-Since"] == "Thu, 01 Oct 2026 00:00:00 GMT"
    assert got.path.read_bytes() == BODY
    assert existing.read_bytes() == BODY


@pytest.mark.parametrize(
    "bad",
    [
        "ce.footnote",
        "ce.footnote_20261014T123000Z.part",
        "sm.area_20261014T123000Z",
        "ce.footnote_2026-10-14",
    ],
)
def test_download_rejects_from_existing_without_a_stamp_before_any_request(
    serve: Serve, tmp_path: Path, naps: list[float], bad: str
) -> None:
    existing: Path = earlier_run(tmp_path, bad) / bad
    sent = serve(304, {}, b"")
    with pytest.raises(
        ValueError, match=r"does not match format|unconverted data"
    ):  # strptime, before any GET
        download(CE, "ce.footnote", run_in(tmp_path), from_existing=existing)
    assert sent == []
    assert naps == []


def test_download_without_last_modified_is_an_error(
    serve: Serve, tmp_path: Path, naps: list[float]
) -> None:
    sent = serve(200, {"Content-Length": str(len(BODY))}, BODY)
    run = run_in(tmp_path)
    with pytest.raises(ValueError, match="without a Last-Modified"):
        download(CE, "ce.footnote", run)
    assert len(sent) == 1
    assert naps == [1.0]
    assert list(run.dir.iterdir()) == []


def test_download_304_without_a_baseline_is_an_error(serve: Serve, tmp_path: Path) -> None:
    serve(304, {}, b"")
    with pytest.raises(ValueError, match="304"):
        download(CE, "ce.footnote", run_in(tmp_path))


def test_fetch_from_run_uses_its_newest_copy_of_the_file(serve: Serve, tmp_path: Path) -> None:
    earlier: Path = earlier_run(
        tmp_path,
        "ce.footnote_20261001T000000Z",
        "ce.footnote_20261014T123000Z",
        "sm.area_20261101T000000Z",
    )
    (earlier / "ce.footnote_20261101T000000Z.part").write_bytes(
        BODY[:50]
    )  # a dead attempt: never a baseline
    run = run_in(tmp_path)
    sent = serve(304, {}, b"")
    r = fetch(CE, "ce.footnote", run=run, out=tmp_path / "raw", from_run=earlier)
    assert (r.status, r.src_modified_at, r.bytes, r.rows, r.parquet) == (
        "not_modified",
        MODIFIED,
        len(BODY),
        BODY.count(b"\r\n") - 1,  # every line but the first header is a row
        tmp_path / "raw" / "ce.footnote.parquet",
    )
    assert sent[0][1]["If-Modified-Since"] == LAST_MODIFIED
    df: pl.DataFrame = pl.read_parquet(r.parquet)
    assert df[EXTRACTED_AT].unique().to_list() == [AT]
    assert df[SRC_MODIFIED_AT].unique().to_list() == [MODIFIED]
    assert [p.name for p in (tmp_path / "raw").iterdir()] == [
        "ce.footnote.parquet"
    ]  # no .part left behind


def test_fetch_from_run_without_the_file_is_unconditional(serve: Serve, tmp_path: Path) -> None:
    earlier: Path = earlier_run(tmp_path, "sm.area_20261101T000000Z")
    run = run_in(tmp_path)
    sent = serve(200, {"Content-Length": str(len(BODY)), "Last-Modified": LAST_MODIFIED}, BODY)
    r = fetch(CE, "ce.footnote", run=run, out=tmp_path / "raw", from_run=earlier)
    assert (r.status, r.src_modified_at) == ("downloaded", MODIFIED)
    assert "If-Modified-Since" not in sent[0][1]
    assert (run.dir / "ce.footnote_20261014T123000Z").read_bytes() == BODY


def test_download_http_error_is_not_retried(
    serve: Serve, tmp_path: Path, naps: list[float]
) -> None:
    sent = serve(404, {"Content-Length": "0"}, b"")
    run = run_in(tmp_path)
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
    run = run_in(tmp_path)
    with pytest.raises(niquests.exceptions.RequestException):
        download(CE, "ce.footnote", run)
    assert len(sent) == 4  # every attempt
    assert len(naps) == 4 + 3  # a polite delay per attempt, a back-off between attempts
    assert [p.name for p in run.dir.iterdir()] == [
        "ce.footnote_20261014T123000Z.part"
    ]  # never a valid baseline
