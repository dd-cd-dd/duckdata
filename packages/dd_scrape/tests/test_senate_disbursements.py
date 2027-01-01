"""``dd_scrape.senate.disbursements``: GPO's records land together, a file when its hash is new."""

from collections.abc import Callable
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from typing import Final

import niquests
import polars as pl
import pytest
from canned import Canned, Sent

from dd_scrape._run import Run
from dd_scrape.senate import disbursements
from dd_scrape.senate.disbursements import GOVINFO, PAGE, read_page, scrape

type Lake = Callable[[str], pl.DataFrame]
type Site = Callable[..., Sent]

RAW: Final = "lake.raw.senate.disbursements"
NEW: Final = "GPO-CDOC-119sdoc8"
SCAN: Final = "SERIALSET-00089_00_00-005-0004-0000"
SPRING: Final = ("April 1, 2026 to September 30, 2026", NEW)
WINTER: Final = ("October 1, 2025 to March 31, 2026", "GPO-CDOC-119sdoc6")


def pdf(package_id: str) -> str:
    """Where govinfo serves the one file of a package."""
    return f"{GOVINFO}/content/pkg/{package_id}/pdf/{package_id}.pdf"


def listing(*reports: tuple[str, str]) -> str:
    """The Senate's page, each report with its one PDF."""
    return "".join(
        f'<p class="contentsubtitle"><a href="{GOVINFO}/app/details/{package_id}/context">'
        f'{period}</a></p>\n<div style="margin-left: 20px;">'
        f'<a href="{pdf(package_id)}">Full Report</a> (12 MB)</div>'
        for period, package_id in reports
    )


def records(package_id: str, body: bytes) -> tuple[bytes, bytes]:
    """The MODS and the PREMIS of a package of one PDF."""
    mods = (
        '<mods xmlns="http://www.loc.gov/mods/v3"><originInfo>'
        '<dateIssued encoding="w3cdtf">2026-11-20</dateIssued></originInfo>'
        f'<location><url access="raw object">{pdf(package_id)}</url></location>'
        f"<recordInfo><recordIdentifier>{package_id}</recordIdentifier></recordInfo></mods>"
    )
    premis = (
        '<premis xmlns="info:lc/xmlns/premis-v2"><object><objectIdentifier>'
        "<objectIdentifierValue>id-1</objectIdentifierValue></objectIdentifier>"
        "<objectCharacteristics><fixity><messageDigestAlgorithm>SHA-256</messageDigestAlgorithm>"
        f"<messageDigest>{sha256(body).hexdigest()}</messageDigest></fixity>"
        f"<size>{len(body)}</size><format><formatDesignation><formatName>application/pdf"
        "</formatName></formatDesignation><formatRegistry><formatRegistryKey>fmt/276"
        "</formatRegistryKey></formatRegistry><formatNote>PDF</formatNote></format>"
        f"</objectCharacteristics><originalName>{package_id}.pdf</originalName><storage>"
        "<contentLocation><contentLocationValue>Public Access Rendition "
        f"{pdf(package_id)}</contentLocationValue></contentLocation></storage></object></premis>"
    )
    return mods.encode(), premis.encode()


@pytest.fixture
def site(monkeypatch: pytest.MonkeyPatch, naps: list[float]) -> Site:
    """``site({package_id: pdf})``: what the two hosts answer from now on, none a 304."""
    monkeypatch.setattr(disbursements, "SERIAL_SET", (SCAN,))

    def serve(files: dict[str, bytes], page: str = listing(SPRING)) -> Sent:
        sent: Sent = []
        modified = {"Last-Modified": "Tue, 24 Nov 2026 15:16:47 GMT"}
        session = niquests.Session()
        session.mount(f"{GOVINFO}/", Canned(302, {"Location": f"{GOVINFO}/error"}, b"", sent))
        kind = {"Date": "Fri, 01 Jan 2027 01:00:00 GMT", "Content-Type": "text/html"}
        session.mount(PAGE, Canned(200, kind, page.encode(), sent))
        for package_id, body in files.items():
            at = f"{GOVINFO}/metadata/pkg/{package_id}"
            for name, record in zip(
                ("mods.xml", "premis.xml"), records(package_id, body), strict=True
            ):
                session.mount(f"{at}/{name}", Canned(200, modified, record, sent))
            session.mount(
                pdf(package_id),
                Canned(200, modified | {"Content-Type": "application/pdf"}, body, sent),
            )
        monkeypatch.setattr(disbursements, "SESSION", session)
        return sent

    return serve


def run(day: int) -> Run:
    """The run of a day of January 2027, its directory made."""
    made = Run(datetime(2027, 1, day, tzinfo=UTC), Path("cache"))
    made.dir("senate.disbursements").mkdir(parents=True, exist_ok=True)
    return made


def test_the_records_land_with_every_file_they_name(lake: Lake, site: Site) -> None:
    site({NEW: b"%PDF new", SCAN: b"%PDF scan"})
    scrape((), run(1), "from-scratch")
    assert lake(f"from {RAW}.report_files")["package_id"].to_list() == [NEW]
    assert {*lake(f"from {RAW}.packages")["package_id"]} == {NEW, SCAN}
    joined = f"""
        select package_id, content from {RAW}.package_files f
        join {RAW}.documents d on d.document_id = f.file_name and d.sha256 = f.sha256
        order by all
    """  # noqa: S608
    assert lake(joined).rows() == [(NEW, b"%PDF new"), (SCAN, b"%PDF scan")]


def test_a_run_goes_on_from_its_cache(lake: Lake, site: Site) -> None:
    files = {NEW: b"%PDF new", SCAN: b"%PDF scan"}
    site(files)
    scrape((NEW,), run(1), "from-scratch")
    sent = site(files)
    scrape((), run(1), "from-scratch")
    assert [url for _, url, _ in sent if url != PAGE] == [pdf(SCAN)]
    assert lake(f"select distinct dd_sourced_at from {RAW}.documents").height == 1  # noqa: S608
    assert lake(f"from {RAW}.packages").height == 2


def test_a_file_gpo_replaces_is_read_again(lake: Lake, site: Site) -> None:
    site({NEW: b"%PDF new", SCAN: b"%PDF scan"})
    scrape((), run(1), "from-scratch")
    sent = site({NEW: b"%PDF again", SCAN: b"%PDF scan"})
    scrape((), run(8), "if-changed")
    assert [url for _, url, _ in sent if "/content/" in url] == [pdf(NEW)]
    contents = lake(
        f"select content from {RAW}.documents where document_id = '{NEW}.pdf' "  # noqa: S608
        "order by dd_sourced_at"
    )
    assert contents.rows() == [(b"%PDF new",), (b"%PDF again",)]


def test_a_report_govinfo_does_not_have_stops_the_run(lake: Lake, site: Site) -> None:
    site({SCAN: b"%PDF scan"})
    with pytest.raises(FileNotFoundError, match=NEW):
        scrape((), run(1), "from-scratch")
    assert lake(f"from {RAW}.report_files").is_empty()


def test_a_half_year_left_out_of_the_page_is_refused() -> None:
    assert read_page(listing(SPRING, WINTER)).height == 2
    with pytest.raises(ValueError, match="no report between 2026-03-31 and 2026-10-01"):
        read_page(listing(("October 1, 2026 to March 31, 2027", "GPO-CDOC-120sdoc1"), WINTER))
