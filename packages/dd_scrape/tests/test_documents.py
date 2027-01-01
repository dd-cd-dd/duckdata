"""Documents land in parts, each once, and a run stopped goes on from the lake and the cache."""

import hashlib
import shutil
from collections.abc import Callable, Mapping
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Final

import niquests
import polars as pl
import pytest
from canned import Canned, Sent

from dd_scrape import _documents
from dd_scrape._documents import DDL, Document, held_documents, land_documents
from dd_scrape._run import Landed, Run
from duckdata import current

type Lake = Callable[[str], pl.DataFrame]

NAME: Final = "lake.raw.orcl.rcl.documents"
"""In a dataset that has none of its own."""
RUNS: Final = [Run(datetime(2026, 12, day, tzinfo=UTC), Path(".cache")) for day in (1, 2)]
A, B, C = (Document(f"2026/{i}", f"https://x.test/{i}.pdf", date(2026, 5, 15)) for i in "abc")
OLD: Final = "Fri, 01 May 2026 12:00:00 GMT"
NEW: Final = "Wed, 14 Oct 2026 12:30:00 GMT"


@pytest.fixture(autouse=True)
def small(lake: Lake, monkeypatch: pytest.MonkeyPatch) -> None:
    """Parts of ten bytes, and a transaction for each document."""
    monkeypatch.setattr(_documents, "PART_BYTES", 10)
    monkeypatch.setattr(_documents, "BATCH_DOCUMENTS", 1)
    lake(DDL.format(dataset="orcl.rcl"))


def serving(
    answers: Mapping[Document, tuple[int, str, bytes]],
) -> tuple[niquests.Session, Sent]:
    """A session that answers these documents alone, and what it was asked."""
    session = niquests.Session()
    sent: Sent = []
    session.adapters.clear()
    for document, (status, modified, body) in answers.items():
        headers = {"Content-Type": "application/pdf", "Last-Modified": modified}
        session.mount(document.url, Canned(status, headers, body, sent))
    return session, sent


def read(lake: Lake) -> dict[str, bytes]:
    """Each current document put together again, once its hash and its length are checked."""
    whole: dict[str, bytes] = {}
    for document_id, sha256, size, content in lake(
        f"select document_id, sha256, bytes, content from {current(NAME)} order by part_no"  # noqa: S608
    ).iter_rows():
        whole[document_id] = whole.get(document_id, b"") + content
        if len(whole[document_id]) == size:
            assert hashlib.sha256(whole[document_id]).hexdigest() == sha256
    return whole


def test_a_stopped_run_goes_on_and_the_next_lands_only_what_changed(lake: Lake) -> None:
    first = (200, NEW, b"%PDF-1.4 in three parts")
    session, _ = serving({A: first, B: (404, "", b""), C: (403, "", b"")})
    with pytest.raises(niquests.exceptions.HTTPError):
        land_documents(RUNS[0], "orcl.rcl", [A, B, C], session)
    assert read(lake) == {A.id: first[2]}

    session, sent = serving({B: (404, "", b""), C: (200, NEW, b"%PDF-1.4 c")})
    assert land_documents(RUNS[0], "orcl.rcl", [A, B, C], session) == [Landed(NAME, 1)]
    assert [url for _, url, _ in sent] == [B.url, C.url]  # A is in the cache

    # the next run is served the same C, and an A that went back to an older file
    session, _ = serving({A: (200, OLD, b"%PDF-1.4 older"), C: (200, NEW, b"%PDF-1.4 c")})
    assert land_documents(RUNS[1], "orcl.rcl", [A, C], session) == [Landed(NAME, 2)]
    assert read(lake) == {A.id: b"%PDF-1.4 older", C.id: b"%PDF-1.4 c"}
    assert held_documents("orcl.rcl")[A.id].as_at == datetime(2026, 5, 1, 12, tzinfo=UTC)
    # the first run again: a later one has replaced its A, which is no reason to land it twice
    assert land_documents(RUNS[0], "orcl.rcl", [A, C], serving({})[0]) == []
    assert lake(f"select count(*) as n from {NAME}").item() == 6  # noqa: S608

    first_files, second_files = (run.dir("orcl.rcl") / "documents" for run in RUNS)
    shutil.copytree(first_files, second_files, dirs_exist_ok=True)
    with pytest.raises(ValueError, match="a run has one version"):
        land_documents(RUNS[1], "orcl.rcl", [A, C], serving({})[0])


def test_a_cached_run_lands_in_another_lake_without_a_request(lake: Lake) -> None:
    session, _ = serving({A: (200, NEW, b"%PDF-1.4 a"), C: (200, NEW, b"%PDF-1.4 c")})
    landed = land_documents(RUNS[0], "orcl.rcl", [A, C], session)
    rows = lake(f"from {NAME} order by document_id")
    lake(f"delete from {NAME}")  # noqa: S608
    session, sent = serving({})
    assert land_documents(RUNS[0], "orcl.rcl", [A, C], session) == landed
    assert lake(f"from {NAME} order by document_id").equals(rows)
    assert sent == []


def test_a_type_is_kept_as_served_through_the_cache(lake: Lake) -> None:
    types = ["application/octet-stream", "binary/octet-stream"]
    session = niquests.Session()
    for document, served in zip((A, B), types, strict=True):
        headers = {"Content-Type": served, "Last-Modified": NEW}
        session.mount(document.url, Canned(200, headers, b"%PDF-1.4", []))
    session.mount(C.url, Canned(200, {"Content-Type": "application/xml"}, b"<Error/>", []))
    with pytest.raises(ValueError, match="'application/xml', not one of"):
        land_documents(RUNS[0], "orcl.rcl", [A, B, C], session, media_types=types)
    lake(f"delete from {NAME}")  # noqa: S608
    land_documents(RUNS[0], "orcl.rcl", [A, B], serving({})[0], media_types=types)
    landed = lake(f"select media_type from {NAME} order by document_id")  # noqa: S608
    assert landed.to_series().to_list() == types


def test_what_is_not_the_document_does_not_land(lake: Lake) -> None:
    page = niquests.Session()
    page.mount("https://", Canned(200, {"Content-Type": "text/html"}, b"<p>Sorry", []))
    with pytest.raises(ValueError, match="'text/html', not one of application/pdf"):
        land_documents(RUNS[0], "orcl.rcl", [A], page)
    page.mount(A.url, Canned(302, {"Location": "/home/"}, b"", []))
    with pytest.raises(ValueError, match="sent on to another page"):
        land_documents(RUNS[0], "orcl.rcl", [A], page, media_types=["text/html"])
    session, _ = serving({A: (200, NEW, b"%PDF-1.4 a")})
    with pytest.raises(ValueError, match="2026/a is listed twice"):
        land_documents(RUNS[0], "orcl.rcl", [A, A], session)
    land_documents(RUNS[0], "orcl.rcl", [A], session)
    # one run has one version of a document, whatever the source serves once its cache is gone
    shutil.rmtree(".cache")
    session, _ = serving({A: (200, NEW, b"%PDF-1.4 other")})
    with pytest.raises(ValueError, match="has landed already"):
        land_documents(RUNS[0], "orcl.rcl", [A], session)
    assert read(lake) == {A.id: b"%PDF-1.4 a"}
