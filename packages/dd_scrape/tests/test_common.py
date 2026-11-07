"""The engine: listing parsing, data-file names, run directories, the conditional download against the previous run
and its retries."""

import gzip
import os
import re
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from email.utils import formatdate, parsedate_to_datetime
from pathlib import Path
from typing import Final

import niquests
import pytest

from dd_scrape.bls import CE, OE, SM, Database, Prefix, Run, discover, download, is_data_file, parse_listing, schema_of
from dd_scrape.bls._common import LISTING_TZ, RUN_STAMP

type Serve = Callable[[int, Mapping[str, str], bytes | tuple[bytes, int]], list[tuple[str, dict[str, str]]]]
"""The ``serve`` fixture: ``serve(status, headers, body)`` records every attempt as ``(url, request headers)``."""
LAST_MODIFIED: Final = "Wed, 14 Oct 2026 12:30:00 GMT"
AT: Final = datetime(2026, 11, 7, 8, 0, 0, tzinfo=UTC)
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


def run_in(tmp_path: Path, *earlier: str) -> Run:
    """A run at ``AT`` under ``tmp_path`` whose earlier run directories (newest first) are created as named."""
    for d in earlier:
        (tmp_path / d).mkdir(exist_ok=True)
    run = Run(AT, tmp_path / f"bls_{AT:{RUN_STAMP}}", tuple(tmp_path / d for d in earlier))
    run.dir.mkdir()
    return run


def test_run_start_stamps_dir_and_lists_earlier_runs_newest_first(tmp_path: Path) -> None:
    for name in ("bls_20260101T000000Z", "bls_20260301T120000Z", "other_20260401T000000Z"):
        (tmp_path / name).mkdir()
    (tmp_path / "bls_notadir").write_text("")
    run = Run.start(tmp_path)
    assert run.extracted_at.tzinfo is UTC and run.extracted_at.microsecond == 0
    assert run.dir == tmp_path / f"bls_{run.extracted_at:{RUN_STAMP}}" and run.dir.is_dir()
    assert re.fullmatch(r"bls_\d{8}T\d{6}Z", run.dir.name)
    assert run.earlier == (tmp_path / "bls_20260301T120000Z", tmp_path / "bls_20260101T000000Z")


def test_download_sets_mtime_from_last_modified(serve: Serve, tmp_path: Path, naps: list[float]) -> None:
    sent = serve(200, {"Content-Encoding": "gzip", "Last-Modified": LAST_MODIFIED}, gzip.compress(BODY))
    run = run_in(tmp_path)
    path, status = download(CE, "ce.footnote", run)
    assert (path, status) == (run.dir / "ce.footnote", "downloaded")
    assert path.read_bytes() == BODY  # gzip decoded by niquests
    assert formatdate(path.stat().st_mtime, usegmt=True) == LAST_MODIFIED
    assert sent == [
        ("https://download.bls.gov/pub/time.series/ce/ce.footnote", {"User-Agent": sent[0][1]["User-Agent"]})
    ]
    assert sent[0][1]["User-Agent"].startswith("dd-scrape/")
    assert naps == [1.0]  # the polite delay, nothing retried


def test_download_not_modified_links_newest_earlier_copy(serve: Serve, tmp_path: Path) -> None:
    run = run_in(tmp_path, "bls_20261101T000000Z", "bls_20261001T000000Z")
    prior: Path = run.earlier[0] / "ce.footnote"
    prior.write_bytes(BODY)
    stamp: float = parsedate_to_datetime(LAST_MODIFIED).timestamp()
    os.utime(prior, (stamp, stamp))
    (run.earlier[1] / "ce.footnote").write_bytes(b"older")  # not the newest copy: ignored
    sent = serve(304, {"Last-Modified": LAST_MODIFIED}, b"")
    assert download(CE, "ce.footnote", run) == (run.dir / "ce.footnote", "not_modified")
    assert sent[0][1]["If-Modified-Since"] == LAST_MODIFIED
    assert (run.dir / "ce.footnote").read_bytes() == BODY
    assert (run.dir / "ce.footnote").samefile(prior)  # a hard link: this run is complete at no extra disk


def test_download_falls_back_to_an_older_run_that_has_the_file(serve: Serve, tmp_path: Path) -> None:
    run = run_in(tmp_path, "bls_20261101T000000Z", "bls_20261001T000000Z")
    (run.earlier[1] / "ce.footnote").write_bytes(BODY)
    sent = serve(304, {}, b"")
    assert download(CE, "ce.footnote", run)[1] == "not_modified"
    assert sent[0][1]["If-Modified-Since"] == formatdate((run.earlier[1] / "ce.footnote").stat().st_mtime, usegmt=True)


def test_download_force_is_unconditional(serve: Serve, tmp_path: Path) -> None:
    run = run_in(tmp_path, "bls_20261101T000000Z")
    (run.earlier[0] / "ce.footnote").write_bytes(b"old")
    sent = serve(200, {"Content-Length": str(len(BODY))}, BODY)
    assert download(CE, "ce.footnote", run, force=True)[1] == "downloaded"
    assert "If-Modified-Since" not in sent[0][1]
    assert (run.dir / "ce.footnote").read_bytes() == BODY
    assert (run.earlier[0] / "ce.footnote").read_bytes() == b"old"  # earlier runs are never touched


def test_download_first_run_is_unconditional(serve: Serve, tmp_path: Path) -> None:
    run = run_in(tmp_path)
    sent = serve(200, {"Content-Length": str(len(BODY))}, BODY)
    assert download(CE, "ce.footnote", run)[1] == "downloaded"
    assert "If-Modified-Since" not in sent[0][1]


def test_download_http_error_is_not_retried(serve: Serve, tmp_path: Path, naps: list[float]) -> None:
    sent = serve(404, {"Content-Length": "0"}, b"")
    run = run_in(tmp_path)
    with pytest.raises(niquests.exceptions.HTTPError, match="404"):
        download(CE, "ce.data.Nope", run)
    assert len(sent) == 1
    assert naps == [1.0]
    assert not (run.dir / "ce.data.Nope").exists()


def test_download_truncated_body_is_retried_and_leaves_nothing(serve: Serve, tmp_path: Path, naps: list[float]) -> None:
    sent = serve(200, {"Content-Length": str(len(BODY)), "Last-Modified": LAST_MODIFIED}, (BODY, 100))
    run = run_in(tmp_path)
    with pytest.raises(niquests.exceptions.RequestException):
        download(CE, "ce.footnote", run)
    assert len(sent) == 4  # every attempt
    assert len(naps) == 4 + 3  # a polite delay per attempt, a back-off between attempts
    assert not (run.dir / "ce.footnote").exists()  # never the copy a later run compares against
