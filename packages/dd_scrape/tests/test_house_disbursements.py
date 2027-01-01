"""``dd_scrape.house.disbursements``: a quarter's files land as sent, and only once changed."""

from collections.abc import Callable
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Final

import polars as pl
import pytest
from canned import Canned, Sent

from dd_scrape._run import Landed, Mode, Run
from dd_scrape.house import disbursements
from dd_scrape.house.disbursements import CURRENT, DATASET, HOST, links
from duckdata import current
from duckdata.registry import table

type Lake = Callable[[str], pl.DataFrame]
type Site = dict[str, tuple[int, str]]
"""What the House serves at a path: when it was changed, a Unix time, and the text."""

GRIDS: Final = "/sites/default/files/2026-11/grids/JULY-SEPT-2026-SOD-"
BOOK: Final = "/sites/default/files/2026-11/books/2026q3_singlevolume_signed.pdf"
VOLUME: Final = "/sites/default/files/2026-11/books/2026q3_vol1_signed.pdf"
DETAIL: Final = f"{GRIDS}DETAIL-GRID-FINAL.csv"
SUMMARY: Final = f"{GRIDS}SUMMARY-GRID-FINAL.csv"
PAGE: Final = (
    f'<h2>Single Volume</h2><p><a href="{BOOK}"><strong>All in one</strong></a>&nbsp;(10MB PDF)<br>'
    f'Bookmarked.</p><ul><li><a href="{DETAIL}">SOD DETAIL</a> (24MB CSV)</li>'
    f'<li><a href="{SUMMARY}">SOD SUMMARY</a> (622KB CSV)</li></ul></div>'
)
SPLIT: Final = (  # as in 2022 Q3: a comma split the payee, so this row's amount is in no column
    "ORGANIZATION,PROGRAM,SORT SUBTOTAL DESCRIPTION,SORT SEQUENCE,TRANSACTION DATE,DATA SOURCE,"
    "DOCUMENT,VENDOR NAME,PERFORM START DT,PERFORM END DT,DESCRIPTION,AMOUNT   ,\r\n"
    '"HON. ""A"" B",MEMBERS,TRAVEL,DETAIL,8-Aug-26,AP,1,JOS\u00c9, ,,TAXI,5.5,\r\n'
    '"HON. ""A"" B",MEMBERS,TRAVEL,DETAIL,8-Aug-26,AP,2,CITI,GOOGLE,1-Jul-26,1-Jul-26,TAXI,-3\r\n'
    '"HON. ""A"" B",MEMBERS,TRAVEL,SUBTOTAL,,,,,,,TRAVEL TOTALS:,2.5,\r\n'
    '"HON. ""A"" B",MEMBERS,,SUBTOTAL,,,,,,,MEMBERS TOTALS:,2.5,\r\n'
    '"HON. ""A"" B",MEMBERS,,GRAND TOTAL FOR ORGANIZATION,,,,,,,OFFICE TOTALS:,2.5,\r\n'
)
TOTALS: Final = (
    "ORGANIZATION,PROGRAM,DESCRIPTION,YTD AMOUNT,QTD AMOUNT  \r\n"
    '"HON. ""A"" B",MEMBERS,TRAVEL,9,2.5\r\n'
    '"HON. ""A"" B",MEMBERS,MEMBERS TOTALS:,9,2.5\r\n'
    '"HON. ""A"" B",MEMBERS,OFFICE TOTALS:,9,2.5\r\n'
)


@pytest.fixture
def site(lake: Lake, naps: list[float], monkeypatch: pytest.MonkeyPatch) -> Site:
    """One quarter, of which the archive has nothing yet; a test changes what is served."""
    for first in ("FIRST_BOOK", "FIRST_CSV"):
        monkeypatch.setattr(disbursements, first, "2026Q3")
    monkeypatch.setattr(disbursements, "UNLINKED", {("2026Q3", "volume_1"): f"{HOST}{VOLUME}"})
    return {
        CURRENT.removeprefix(HOST): (1, PAGE),
        f"{CURRENT.removeprefix(HOST)}/archive": (1, "<p>None</p>"),
        BOOK: (1795447847, "%PDF-1.4"),
        VOLUME: (1795447847, "%PDF-1.5"),
        DETAIL: (1795447871, SPLIT),
        SUMMARY: (1795447871, TOTALS),
    }


def scrape(site: Site, day: int, mode: Mode) -> tuple[list[Landed], list[str]]:
    """What the run of that day of January 2027 lands, and what it asks for by GET."""
    sent: Sent = []
    disbursements.SESSION.adapters.clear()
    for path, (changed, text) in site.items():
        body: bytes = text.encode("cp1252")
        kind = "text/csv" if path.endswith("csv") else "application/pdf"
        headers = {
            "Content-Type": kind,
            "ETag": f'"{len(body):x}-{changed * 10**6:x}:dtagent1"',
            "Last-Modified": f"{datetime.fromtimestamp(changed, UTC):%a, %d %b %Y %H:%M:%S GMT}",
        }
        disbursements.SESSION.mount(f"{HOST}{path}", Canned(200, headers, body, sent))
    run = Run(datetime(2027, 1, day, tzinfo=UTC), Path(".cache"))
    run.dir("house.disbursements").mkdir(parents=True, exist_ok=True)
    [task] = DATASET.tasks(())
    landed = task.scrape(run, mode)
    return landed, [url.removeprefix(HOST) for method, url, _ in sent if method == "GET"]


def test_a_quarter_lands_as_sent(lake: Lake, site: Site) -> None:
    landed, _ = scrape(site, 1, "from-scratch")
    assert [(name.rpartition(".")[2], rows) for name, rows in landed] == [
        ("files", 4),
        ("detail", 5),
        ("summary", 3),
        ("documents", 2),
    ]
    detail = lake("from lake.raw.house.disbursements.detail where row_no < 3 order by row_no")
    cells = detail.select("vendor_id", "vendor_name", "perform_start_dt", "amount", "unnamed")
    assert cells.rows() == [
        (None, "JOS\u00c9", " ", "5.5", ""),
        (None, "CITI", "GOOGLE", "TAXI", "-3"),
    ]
    dates = detail.select("quarter", "organization", "dd_effective_date", "dd_as_at_date")
    changed = datetime(2026, 11, 23, 15, 31, 11, tzinfo=UTC)
    assert dates.row(0) == ("2026Q3", 'HON. "A" B', date(2026, 11, 29), changed)
    assert lake(
        "select document_id, page, title, note from lake.raw.house.disbursements.documents "
        "join lake.raw.house.disbursements.files using (url) order by all"
    ).rows() == [
        ("2026Q3/single_volume", "current", "All in one", "(10MB PDF)\nBookmarked."),
        ("2026Q3/volume_1", "unlinked", "", ""),
    ]


def test_a_run_reads_only_what_changed_and_goes_on_from_its_cache(lake: Lake, site: Site) -> None:
    scrape(site, 1, "from-scratch")
    pages = [f"{CURRENT.removeprefix(HOST)}{page}" for page in ("", "/archive")]
    assert scrape(site, 1, "from-scratch") == ([], [])  # resumed, though all of it had landed
    assert scrape(site, 2, "if-changed") == ([], pages)
    # revised under another name: it stands in for the file before it
    revised = SUMMARY.replace("FINAL", "REVISED")
    site[revised] = (1800000000, TOTALS.replace(",9,", ",8,"))
    site[pages[0]] = (2, PAGE.replace(SUMMARY, revised))
    landed, asked = scrape(site, 3, "if-changed")
    assert [name.rpartition(".")[2] for name, _ in landed] == ["files", "summary"]
    assert asked == [*pages, DETAIL, revised]  # the detail file, to check the other against
    held = lake(f"select distinct ytd_amount from {current(table('raw', 'house.disbursements', 'summary'))}")  # noqa: E501, S608 # fmt: skip
    assert held.rows() == [("8",)]


def test_a_book_lands_only_as_its_own_run_listed_it(
    lake: Lake, site: Site, monkeypatch: pytest.MonkeyPatch
) -> None:
    def cut(*_: object) -> None:
        raise ConnectionError

    with monkeypatch.context() as patched:
        patched.setattr(disbursements, "land_documents", cut)
        with pytest.raises(ConnectionError):
            scrape(site, 1, "from-scratch")
    was = site[BOOK]
    site[BOOK] = (1796000000, "%PDF-1.9")  # no longer or shorter
    with pytest.raises(ValueError, match="changed meanwhile"):
        scrape(site, 1, "from-scratch")
    assert lake("from lake.raw.house.disbursements.documents").is_empty()
    site[BOOK] = was
    landed, _ = scrape(site, 2, "if-changed")  # not resumed: the listing is as the last one
    assert [name.rpartition(".")[2] for name, _ in landed] == ["files", "documents"]


@pytest.mark.parametrize(
    ("path", "change", "says"),
    [
        (DETAIL, ("VENDOR NAME", "PAYEE"), "no detail file has the columns"),
        (DETAIL, ("TAXI,5.5,", "TAXI,5.5"), "cells"),
        (DETAIL, ("TAXI,5.5,", "TAXI,6.5,"), "1 of 1 offices do not add up"),
        (DETAIL, ("Aug", "May"), "of the detail file's dates, 0.0 are in the quarter"),
        (SUMMARY, ("2.5", "2.6"), "1 of 1 offices differ"),
        (CURRENT.removeprefix(HOST), ("DETAIL-GRID-FINAL.csv", "KEY.xlsx"), "links .*KEY.xlsx"),
        (CURRENT.removeprefix(HOST), ("SUMMARY-GRID", "DETAIL-GRID"), "one of each file a quarter"),
    ],
)
def test_files_not_as_known_or_that_do_not_add_up_are_refused(
    lake: Lake, site: Site, path: str, change: tuple[str, str], says: str
) -> None:
    changed, text = site[path]
    site[path] = changed, text.replace(*change)
    with pytest.raises(ValueError, match=says):
        scrape(site, 1, "from-scratch")
    assert lake("from lake.raw.house.disbursements.detail").is_empty()


def test_a_csv_is_of_the_book_it_is_listed_under() -> None:
    page = (
        '<li><a href="/files/2020q1_singlevolume.pdf">to March 31, 202</a><strong>0</strong> (11MB)'
        '<ul><li><a href="/files/JAN-MAR%202020%20SUMM%20GRID.CSV">SUMMARY</a>&nbsp;(1KB)</li></ul>'
        '<li><a href="/files/2009Q4_singlevolume.pdf">2009</a></li></div>'
    )
    assert [link[:4] for link in links("archive", page)] == [
        ("2020Q1", "single_volume", "to March 31, 202", "0 (11MB)"),
        ("2020Q1", "summary", "SUMMARY", "(1KB)"),
        ("2009Q4", "single_volume", "2009", ""),
    ]
    with pytest.raises(ValueError, match="APR-JUN"):
        [*links("archive", page.replace("JAN-MAR", "APR-JUN"))]
