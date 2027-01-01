"""``dd_scrape.senate.gift_travel``: the index lands whole when it has changed, a PDF once."""

import io
import zipfile
from collections.abc import Callable
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Final

import niquests
import polars as pl
import pytest
from canned import Canned, Sent

from dd_scrape._run import Run
from dd_scrape.senate import gift_travel
from dd_scrape.senate.gift_travel import INDEX, MEDIA, read, scrape

type Lake = Callable[[str], pl.DataFrame]
type Site = Callable[..., Sent]
"""The Senate's index of these filings, by token and transaction date, and their PDFs."""

FILINGS: Final = "lake.raw.senate.gift_travel.filings"
DOCUMENTS: Final = "lake.raw.senate.gift_travel.documents"


def xml(**filings: str) -> str:
    """The index: one traveller's filings, by token, received 2023-01-02 and posted as given."""
    documents = "".join(
        f'<dbo.Document ReportingYear="2023" BeginTravelDate="12/01/2022" '
        f'EndTravelDate="12/04/2022" DateReceived="01/02/2023" TransactionDate="{posted}" '
        f'Pages="15"><dbo.Reports ReportTitle="Employee Reimbursed Travel" '
        f'DocURL="{MEDIA}/2023/{token}.pdf" /></dbo.Document>'
        for token, posted in filings.items()
    )
    return (
        '\ufeff<?xml version="1.0" encoding="utf-8"?>\n<GiftRule>\n'
        '  <dbo.filer LastName="DOE" FirstName="JO"><dbo.Office OfficeName="ROE, SAM">'
        f"{documents}</dbo.Office></dbo.filer>\n</GiftRule>"
    )


def zipped(text: str) -> bytes:
    """``text`` as the ZIP the Senate serves."""
    body = io.BytesIO()
    with zipfile.ZipFile(body, "w") as z:
        z.writestr("giftrule.xml", text)
    return body.getvalue()


@pytest.fixture
def site(monkeypatch: pytest.MonkeyPatch, naps: list[float]) -> Site:
    """``site(day, status, a="01/06/2023")``: what the host answers from now on."""

    def serve(day: int, status: int = 200, /, **filings: str) -> Sent:
        sent: Sent = []
        session = niquests.Session()
        modified = f"Fri, {day:02} Jan 2027 00:01:06 GMT"
        session.mount(INDEX, Canned(200, {"Last-Modified": modified}, zipped(xml(**filings)), sent))
        for token, posted in filings.items():
            up = f"Fri, {posted[3:5]} Jan 2023 20:01:02 GMT"
            headers = {"Last-Modified": up, "Content-Type": "application/pdf"}
            session.mount(
                f"{MEDIA}/2023/{token}.pdf", Canned(status, headers, posted.encode(), sent)
            )
        monkeypatch.setattr(gift_travel, "SESSION", session)
        return sent

    return serve


def run(day: int) -> Run:
    """The run of a day of January 2027, its directory made."""
    made = Run(datetime(2027, 1, day, tzinfo=UTC), Path("cache"))
    made.dir("senate.gift_travel").mkdir(parents=True, exist_ok=True)
    return made


def test_an_unchanged_index_and_its_pdfs_land_once(lake: Lake, site: Site) -> None:
    site(1, a="01/06/2023")
    scrape((), run(1), "from-scratch")
    assert lake(f"from {FILINGS}").rows() == [
        (
            "2023/a",
            "DOE",
            "JO",
            "ROE, SAM",
            2023,
            date(2022, 12, 1),
            date(2022, 12, 4),
            date(2023, 1, 2),
            date(2023, 1, 6),
            15,
            "Employee Reimbursed Travel",
            f"{MEDIA}/2023/a.pdf",
            date(2023, 1, 2),
            datetime(2027, 1, 1, 0, 1, 6, tzinfo=UTC),
            run(1).sourced_at,
        )
    ]
    sent = site(8, a="01/06/2023")
    assert scrape((), run(8), "if-changed") == []
    assert [url for _, url, _ in sent] == [INDEX]


def test_a_filing_the_senate_drops_stays_in_the_landings_before(lake: Lake, site: Site) -> None:
    site(1, a="01/06/2023", b="01/06/2023")
    scrape((), run(1), "from-scratch")
    site(8, b="01/06/2023")
    scrape((), run(8), "if-changed")
    landings = f"select day(dd_sourced_at), document_id from {FILINGS} order by all"  # noqa: S608
    assert lake(landings).rows() == [(1, "2023/a"), (1, "2023/b"), (8, "2023/b")]
    assert lake(f"select document_id from {DOCUMENTS} order by all").height == 2  # noqa: S608


def test_a_filing_dated_again_has_its_pdf_read_again(lake: Lake, site: Site) -> None:
    site(1, a="01/06/2023")
    scrape((), run(1), "from-scratch")
    site(8, a="01/09/2023")
    scrape((), run(8), "if-changed")
    contents = lake(f"select content from {DOCUMENTS} order by dd_sourced_at")  # noqa: S608
    assert contents.rows() == [(b"01/06/2023",), (b"01/09/2023",)]


def test_a_pdf_replaced_under_its_old_date_is_read_again_from_scratch(
    lake: Lake, site: Site
) -> None:
    site(1, a="01/06/2023")
    scrape((), run(1), "from-scratch")
    sent = site(8, a="01/06/2023")
    gift_travel.SESSION.mount(
        f"{MEDIA}/2023/a.pdf",
        Canned(
            200,
            {"Last-Modified": "Fri, 27 Jan 2023 20:01:02 GMT", "Content-Type": "application/pdf"},
            b"revised",
            sent,
        ),
    )
    assert scrape((), run(8), "if-changed") == []
    scrape((), run(9), "from-scratch")
    contents = lake(f"select content from {DOCUMENTS} order by dd_sourced_at")  # noqa: S608
    assert contents.rows() == [(b"01/06/2023",), (b"revised",)]


def test_a_held_pdf_that_is_gone_stops_nothing(lake: Lake, site: Site) -> None:
    site(1, a="01/06/2023")
    scrape((), run(1), "from-scratch")
    sent = site(8, 404, a="01/06/2023", b="01/06/2023")
    scrape((), run(8), "from-scratch")
    assert [method for method, url, _ in sent if url.endswith("/a.pdf")] == ["HEAD"]
    assert lake(f"from {FILINGS} where day(dd_sourced_at) = 8").height == 2
    assert lake(f"select document_id from {DOCUMENTS}").rows() == [("2023/a",)]  # noqa: S608


def test_an_index_lands_once_though_a_pdf_stays_missing(lake: Lake, site: Site) -> None:
    site(1, 404, a="01/06/2023")
    scrape((), run(1), "from-scratch")
    assert scrape((), run(8), "if-changed") == []
    site(9, a="01/06/2023")
    assert [table for table, _ in scrape((), run(9), "if-changed")] == [FILINGS, DOCUMENTS]


def test_a_filing_dated_after_its_file_is_read_once(lake: Lake, site: Site) -> None:
    site(1, a="01/06/2023")
    scrape((), run(1), "from-scratch")
    sent = site(8, a="01/09/2023")
    gift_travel.SESSION.mount(
        f"{MEDIA}/2023/a.pdf",
        Canned(200, {"Last-Modified": "Fri, 06 Jan 2023 20:01:02 GMT"}, b"", sent),
    )
    assert [table for table, _ in scrape((), run(8), "if-changed")] == [FILINGS]
    assert scrape((), run(9), "if-changed") == []


def test_a_run_refused_its_pdfs_goes_on_from_its_own_index(lake: Lake, site: Site) -> None:
    site(1, 403, a="01/06/2023")
    with pytest.raises(niquests.exceptions.HTTPError):
        scrape((), run(1), "from-scratch")
    sent = site(8, a="01/06/2023", b="01/06/2023")
    assert [table for table, _ in scrape((), run(1), "from-scratch")] == [DOCUMENTS]
    assert sent[0][1] == f"{MEDIA}/2023/a.pdf"
    for name in (FILINGS, DOCUMENTS):
        stamps = lake(f"select distinct dd_sourced_at from {name}")  # noqa: S608
        assert stamps.rows() == [(run(1).sourced_at,)]


@pytest.mark.parametrize(
    ("sent", "instead"),
    [
        ('Pages="15"', 'Pages="15" Sponsor="X"'),
        ('Pages="15"', 'Pages="many"'),
        ('DateReceived="01/02/2023"', 'DateReceived="2023-01-02"'),
        ("/a.pdf", "/b.pdf"),
        ("/media/2023/", "/elsewhere/"),
        ("</GiftRule>", ""),
    ],
)
def test_an_index_of_another_shape_is_refused(tmp_path: Path, sent: str, instead: str) -> None:
    path = tmp_path / "giftruledata.zip"
    path.write_bytes(zipped(xml(a="01/06/2023", b="01/06/2023").replace(sent, instead, 1)))
    with pytest.raises(ValueError, match="giftruledata"):
        read(path)
