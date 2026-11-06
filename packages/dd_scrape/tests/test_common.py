"""The engine: listing parsing, data-file names, the mtime-based conditional download and its retries."""

import gzip
import os
from collections.abc import Callable, Mapping
from datetime import datetime
from email.utils import formatdate, parsedate_to_datetime
from pathlib import Path
from typing import Final

import niquests
import pytest

from dd_scrape.bls import CE, OE, SM, Database, Prefix, discover, download, is_data_file, parse_listing, schema_of
from dd_scrape.bls._common import LISTING_TZ

type Serve = Callable[[int, Mapping[str, str], bytes | tuple[bytes, int]], list[tuple[str, dict[str, str]]]]
"""The ``serve`` fixture: ``serve(status, headers, body)`` records every attempt as ``(url, request headers)``."""
LAST_MODIFIED: Final = "Wed, 14 Oct 2026 12:30:00 GMT"
BODY: Final = b"footnote_code\tfootnote_text\r\nA\tData unavailable due to the 2025 lapse in appropriations.\r\n" * 40
HTML: Final = """<html><body><H1>download.bls.gov - /pub/time.series/sm/</H1><hr><pre>
<A HREF="/pub/time.series/">[To Parent Directory]</A><br><br>
    10/20/2026  2:00 PM        <dir> <A HREF="/pub/time.series/sm/arcsm/">arcsm</A><br>
    10/20/2026  2:00 PM        30133 <A HREF="/pub/time.series/sm/sm.area">sm.area</A><br>
    10/20/2026  2:01 PM    548863930 <A HREF="/pub/time.series/sm/sm.data.1.AllData">sm.data.1.AllData</A><br>
    10/20/2026  2:01 PM      1363402 <A HREF="/pub/time.series/sm/sm.data.49.VirginIslands">sm.data.49.VirginIslands</A>
    10/20/2026  2:00 PM         1046 <A HREF="/pub/time.series/sm/sm.contacts">sm.contacts</A><br>
     5/15/2026  9:00 AM           12 <A HREF="/pub/time.series/sm/sm.new.thing">sm.new.thing</A><br>
</pre><hr></body></html>"""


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
def test_defaults_are_every_fixed_table_plus_all_data(db: Database) -> None:
    assert db.defaults == (*db.schemas, db.all_data)
    assert is_data_file(db.all_data, db.prefix)
    assert all(name.startswith(f"{db.prefix}.") for name in db.defaults)


def test_schema_of_rejects_other_database() -> None:
    assert schema_of(CE, "ce.data.Goog").names() == ["series_id", "year", "period", "value", "footnote_codes"]
    with pytest.raises(ValueError, match="not a ce file"):
        schema_of(CE, "sm.data.1.AllData")
    with pytest.raises(ValueError, match="not a sm file"):
        schema_of(SM, "ce.series")


def test_discover_requests_trailing_slash_and_parses(serve: Serve) -> None:
    sent = serve(200, {"Content-Encoding": "gzip"}, gzip.compress(HTML.encode()))
    assert [e.name for e in discover(SM) if e.kind == "data"] == ["sm.data.1.AllData", "sm.data.49.VirginIslands"]
    assert [url for url, _ in sent] == ["https://download.bls.gov/pub/time.series/sm/"]


def test_download_sets_mtime_from_last_modified(serve: Serve, tmp_path: Path, naps: list[float]) -> None:
    sent = serve(200, {"Content-Encoding": "gzip", "Last-Modified": LAST_MODIFIED}, gzip.compress(BODY))
    path, status = download(CE, "ce.footnote", tmp_path)
    assert (path, status) == (tmp_path / "ce.footnote", "downloaded")
    assert path.read_bytes() == BODY  # gzip decoded by niquests
    assert formatdate(path.stat().st_mtime, usegmt=True) == LAST_MODIFIED
    assert sent == [
        ("https://download.bls.gov/pub/time.series/ce/ce.footnote", {"User-Agent": sent[0][1]["User-Agent"]})
    ]
    assert sent[0][1]["User-Agent"].startswith("dd-scrape/")
    assert naps == [1.0]  # the polite delay, nothing retried


def test_download_not_modified_keeps_cached_file(serve: Serve, tmp_path: Path) -> None:
    dest: Path = tmp_path / "ce.footnote"
    dest.write_bytes(BODY)
    stamp: float = parsedate_to_datetime(LAST_MODIFIED).timestamp()
    os.utime(dest, (stamp, stamp))
    sent = serve(304, {"Last-Modified": LAST_MODIFIED}, b"")
    assert download(CE, "ce.footnote", tmp_path) == (dest, "not_modified")
    assert sent[0][1]["If-Modified-Since"] == LAST_MODIFIED
    assert dest.read_bytes() == BODY


def test_download_force_is_unconditional(serve: Serve, tmp_path: Path) -> None:
    (tmp_path / "ce.footnote").write_bytes(b"old")
    sent = serve(200, {"Content-Length": str(len(BODY))}, BODY)
    assert download(CE, "ce.footnote", tmp_path, force=True)[1] == "downloaded"
    assert "If-Modified-Since" not in sent[0][1]
    assert (tmp_path / "ce.footnote").read_bytes() == BODY


def test_download_http_error_is_not_retried(serve: Serve, tmp_path: Path, naps: list[float]) -> None:
    sent = serve(404, {"Content-Length": "0"}, b"")
    with pytest.raises(niquests.exceptions.HTTPError, match="404"):
        download(CE, "ce.data.Nope", tmp_path)
    assert len(sent) == 1
    assert naps == [1.0]
    assert not (tmp_path / "ce.data.Nope").exists()


def test_download_truncated_body_is_retried_and_leaves_nothing(serve: Serve, tmp_path: Path, naps: list[float]) -> None:
    sent = serve(200, {"Content-Length": str(len(BODY)), "Last-Modified": LAST_MODIFIED}, (BODY, 100))
    with pytest.raises(niquests.exceptions.RequestException):
        download(CE, "ce.footnote", tmp_path)
    assert len(sent) == 4  # every attempt
    assert len(naps) == 4 + 3  # a polite delay per attempt, a back-off between attempts
    assert not (tmp_path / "ce.footnote").exists()  # never mistaken for a cached file next run
