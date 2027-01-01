"""``dd_scrape.house.financial_disclosures``: three lists land as one, then every PDF they name."""

import io
import re
import zipfile
from collections.abc import Callable
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Final

import niquests
import polars as pl
import pytest
from canned import Canned, Sent
from niquests.adapters import HTTPAdapter
from niquests.models import PreparedRequest

from dd_scrape._run import Mode, Run
from dd_scrape.house import financial_disclosures
from duckdata import current, open_lake, tables

type Lake = Callable[[str], pl.DataFrame]
type Site = dict[str, tuple[int, bytes]]
"""What the Clerk answers to a path without its query."""

RAW: Final = "lake.raw.house.financial_disclosures"
FD: Final = "/public_disc/financial-pdfs"
PTR: Final = "/public_disc/ptr-pdfs"
INDEX: Final = f"{FD}/2008FD.zip"
MEMBERS: Final = "/FinancialDisclosure/ViewMemberSearchResult"
CANDIDATES: Final = "/FinancialDisclosure/ViewCandidateSearchResult"


def index(year: int, *rows: str, xml: str = "") -> bytes:
    """A year's zip, of filings whose fields are parted by ``|``."""
    fields = [*financial_disclosures.FIELDS]
    sent = [row.split("|") for row in rows]
    body = io.BytesIO()
    with zipfile.ZipFile(body, "w") as z:
        z.writestr(f"{year}FD.txt", "".join("\t".join(row) + "\r\n" for row in [fields, *sent]))
        members = "".join(
            f"<Member>{''.join(f'<{k}>{v}</{k}>' for k, v in zip(fields, row, strict=True))}"
            "</Member>"
            for row in sent
        )
        z.writestr(f"{year}FD.xml", xml or f"<FinancialDisclosure>{members}</FinancialDisclosure>")
    return body.getvalue()


def result(year: str, *rows: tuple[str, str, str, str, str]) -> bytes:
    """A search's page: the address, name, office, year and label of each filing."""
    heads = "".join(f'<th scope="col">{h}</th>\n' for h in ("Name", "Office", year, "Filing"))
    body = "".join(
        '<tr role="row"> <td data-label="Name" class="memberName">'
        f'<a href="{href[1:]}" target="_blank">{name}</a> </td> <td data-label="Office">{office}'
        f'</td> <td data-label="{year}">{of}</td> <td data-label="Filing">{label}</td> </tr>\n'
        for href, name, office, of, label in rows
    )
    return f"<div><tr>{heads}</tr></thead><tbody>\n{body}</tbody></table></div>\n".encode()


@pytest.fixture
def site(naps: list[float]) -> Site:
    """Two years, two searches and the PDFs they name but one; a test changes what is answered."""
    pdf: bytes = b"%PDF-1.4 "
    return {
        "/FinancialDisclosure/ViewReport": (
            200,
            "".join(f'<a href="{FD}/{year}FD.zip">' for year in (2008, 2009)).encode(),
        ),
        f"{FD}/2008FD.zip": (200, index(2008, "HON|DOE|JO||O|AL01|2008|5/15/2008|8135597")),
        f"{FD}/2009FD.zip": (
            200,
            index(2009, "|Roe|Al||P|AK00|2009|6/1/2009|20000001", "|Poe|Ed||W||2009||8000"),
        ),
        MEMBERS: (
            200,
            result(
                "Filing Year",
                (f"{FD}/2008/8135597.pdf", "DOE, HON. JO &#x27;J&#x27; ", "AL01  ", "2007", "FD"),
                (f"{PTR}/2008/8200001.pdf", "Doe, Jo ", "AL01", "2008", "PTR Original"),
            ),
        ),
        CANDIDATES: (
            200,
            result("Election Year", (f"{PTR}/2009/20000001.pdf", "Roe, Al ", "", "0", "PTR")),
        ),
        "/reference/asset-type-codes.aspx": (
            200,
            (
                b'<tr><th></tr><tr class="defaultRow"> <td align="left" width="10%"> ST </td>'
                b'<td align="left" width="70%"> Stocks (including ADRs) </td></tr>'
            ),
        ),
        f"{FD}/2008/8135597.pdf": (200, pdf + b"annual"),
        f"{PTR}/2008/8200001.pdf": (200, pdf + b"only a search lists it"),
        f"{PTR}/2009/20000001.pdf": (200, pdf + b"ptr"),
        f"{FD}/2009/8000.pdf": (404, b"<p>not there"),
    }


@pytest.fixture
def sent(monkeypatch: pytest.MonkeyPatch, site: Site) -> Sent:
    """What ``site`` was asked, by every session."""
    asked: Sent = []

    def send(_: HTTPAdapter, request: PreparedRequest, **kwargs: object) -> niquests.Response:
        path: str = re.sub(r"https://[^/]+|\?.*", "", request.url or "")
        status, body = site[path]
        kind = "application/pdf" if status == 200 and path.endswith(".pdf") else "text/html"
        headers = {"Content-Type": kind, "Date": "Thu, 31 Dec 2026 22:24:09 GMT"}
        if path.endswith((".zip", ".pdf")) and status == 200:
            headers["Last-Modified"] = "Thu, 31 Dec 2026 14:00:07 GMT"
        return Canned(status, headers, body, asked).send(request)

    monkeypatch.setattr(HTTPAdapter, "send", send)
    return asked


def scraped(day: int, mode: Mode, *chosen: str) -> dict[str, int]:
    """The rows that the run of a day of January 2027 landed, by table."""
    run = Run(datetime(2027, 1, day, tzinfo=UTC), Path("cache"))
    return {
        landed.table.rpartition(".")[2]: landed.rows
        for landed in financial_disclosures.scrape(chosen, run, mode)
    }


def test_the_three_lists_land_and_every_pdf_that_any_of_them_names(lake: Lake, sent: Sent) -> None:
    listed = {"yearly_index": 3, "member_search": 2, "candidate_search": 1, "asset_type_codes": 1}
    assert scraped(1, "from-scratch") == listed | {"documents": 3, "documents_missing": 1}
    assert lake(
        f"select filename, last, filing_type, state_dst, filing_date, dd_effective_date "  # noqa: S608
        f"from {RAW}.yearly_index order by all"
    ).rows() == [
        ("2008FD.txt", "DOE", "O", "AL01", "5/15/2008", date(2008, 5, 15)),
        ("2009FD.txt", "Poe", "W", "", "", date(2009, 12, 31)),
        ("2009FD.txt", "Roe", "P", "AK00", "6/1/2009", date(2009, 6, 1)),
    ]
    assert lake(f"select name, office from {RAW}.member_search where row_no = 1").rows() == [  # noqa: S608
        ("DOE, HON. JO 'J' ", "AL01  ")
    ]
    assert lake(
        f"select document_id, content, dd_effective_date from {RAW}.documents order by 1"  # noqa: S608
    ).rows() == [
        ("financial-pdfs/2008/8135597", b"%PDF-1.4 annual", date(2008, 5, 15)),
        ("ptr-pdfs/2008/8200001", b"%PDF-1.4 only a search lists it", date(2008, 12, 31)),
        ("ptr-pdfs/2009/20000001", b"%PDF-1.4 ptr", date(2009, 6, 1)),
    ]
    assert lake(
        f"select document_id, url, status, dd_as_at_date from {RAW}.documents_missing"  # noqa: S608
    ).rows() == [
        (
            "financial-pdfs/2009/8000",
            f"https://disclosures-clerk.house.gov{FD}/2009/8000.pdf",
            404,
            datetime(2026, 12, 31, 22, 24, 9, tzinfo=UTC),
        )
    ]


def test_a_later_run_lands_what_changed_alone(lake: Lake, site: Site, sent: Sent) -> None:
    scraped(1, "if-changed")
    sent.clear()
    assert scraped(2, "if-changed") == {}
    assert [url for _, url, _ in sent if url.endswith(".pdf")] == [
        f"https://disclosures-clerk.house.gov{FD}/2009/8000.pdf"  # still missing
    ]
    site[f"{FD}/2009/8000.pdf"] = (200, b"%PDF-1.4 late")
    site[f"{PTR}/2009/20000001.pdf"] = (200, b"%PDF-1.4 replaced")
    site[f"{FD}/2008FD.zip"] = (200, index(2008, "HON|DOE|JOE||O|AL01|2008|5/15/2008|8135597"))
    assert scraped(3, "if-changed") == {"yearly_index": 1, "documents": 1}
    assert lake(f"select last, first from {current(f'{RAW}.yearly_index')} order by 1").rows() == [  # noqa: S608
        ("DOE", "JOE"),
        ("Poe", "Ed"),
        ("Roe", "Al"),
    ]
    # a PDF that is held is asked for again only from scratch; the listing has not changed
    site[f"{PTR}/2009/20000001.pdf"] = (200, b"%PDF-1.4 replaced again")
    assert scraped(4, "if-changed") == {}
    assert scraped(5, "from-scratch", "ptr-pdfs/2009") == {"documents": 1}


def test_a_stopped_run_goes_on_from_the_listing_and_the_pdfs_it_has(
    lake: Lake, site: Site, sent: Sent
) -> None:
    held = site[f"{FD}/2008/8135597.pdf"]  # the last asked for
    site[f"{FD}/2008/8135597.pdf"] = (403, b"")
    with pytest.raises(niquests.exceptions.HTTPError):
        scraped(1, "from-scratch")
    sent.clear()
    site[f"{FD}/2008/8135597.pdf"] = held
    assert scraped(1, "from-scratch") == {"documents": 1}  # the other years had landed
    assert [url for _, url, _ in sent] == [
        f"https://disclosures-clerk.house.gov{FD}/2008/8135597.pdf"
    ]
    assert lake(f"select count(distinct dd_sourced_at) from {RAW}.documents").item() == 1  # noqa: S608

    # and lands in another lake without a request
    with open_lake() as con:
        names = tables(con, "raw", "house.financial_disclosures")
    for name in names:
        lake(f"delete from {RAW}.{name}")  # noqa: S608
    sent.clear()
    assert sorted(scraped(1, "if-changed")) == names
    assert sent == []


@pytest.mark.parametrize(
    ("answer", "says"),
    [
        ((INDEX, index(2008, "|DOE|JO||Z|AL01|2008||8135597")), "type or number"),
        ((INDEX, index(2008)), "no filing in the index files of"),
        (
            (INDEX, index(2008, "|DOE|JO||O|AL01|2008||8135597", xml="<Financial/>")),
            "the text and the XML differ",
        ),
        ((MEMBERS, result("Year", (f"{FD}/2008/1.pdf", "", "", "", ""))), "'Year'"),
        ((MEMBERS, result("Filing Year")), "0 rows"),
        ((CANDIDATES, result("Election Year", ("/other/1.pdf", "", "", "", ""))), "other/1.pdf"),
    ],
)
def test_a_list_not_as_known_does_not_land(
    lake: Lake, site: Site, sent: Sent, answer: tuple[str, bytes], says: str
) -> None:
    path, body = answer
    site[path] = (200, body)
    with pytest.raises(ValueError, match=says):
        scraped(1, "from-scratch")
    assert lake(f"from {RAW}.yearly_index").is_empty()


def test_a_source_that_keeps_moving_does_not_land(
    lake: Lake, site: Site, sent: Sent, monkeypatch: pytest.MonkeyPatch
) -> None:
    pages = iter(range(100))
    asked = HTTPAdapter.send

    def moving(a: HTTPAdapter, request: PreparedRequest, **kwargs: object) -> niquests.Response:
        row = (f"{FD}/2008/{next(pages)}.pdf", "Doe", "AL01", "2008", "FD Original")
        site[MEMBERS] = (200, result("Filing Year", row))
        return asked(a, request)

    monkeypatch.setattr(HTTPAdapter, "send", moving)
    with pytest.raises(ValueError, match="moved during each of 3 readings"):
        scraped(1, "from-scratch")
    assert lake(f"from {RAW}.member_search").is_empty()
