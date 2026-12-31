"""Gift travel: what a yearly file and a search page hold, and what a run and the next one land."""

import gzip
import io
import zipfile
from collections.abc import Callable, Mapping
from datetime import UTC, date, datetime
from html import escape
from pathlib import Path
from typing import Final

import niquests
import polars as pl
import pytest
from canned import Canned, Sent

from dd_scrape._run import Landed, RawFile, Run
from dd_scrape.house import gift_travel
from dd_scrape.house.gift_travel import (
    DATASET,
    FIELDS,
    INDEX,
    SEARCH,
    SITE,
    read_index,
    read_search,
)
from duckdata import current

type Lake = Callable[[str], pl.DataFrame]

PDFS: Final = "lake.raw.house.gift_travel.documents"
AS_AT: Final = datetime(2026, 12, 31, 8, 19, 36, tzinfo=UTC)
NIGHT, NEXT = "Thu, 31 Dec 2026 08:19:36 GMT", "Fri, 01 Jan 2027 08:19:36 GMT"
RUNS: Final = [Run(datetime(2027, 1, day, tzinfo=UTC), Path(".cache")) for day in (1, 2)]
OLD: Final = {
    "DocID": "500022692",
    "FilerName": "Ann Lee",
    "MemberName": "Bass, Karen",
    "State": "CA",
    "District": "37",
    "Year": "2020",
    "Destination": "Altoona, IA, Mason City, IA",
    "FilingType": "Amendment",
    "DepartureDate": "1/8/2020",
    "ReturnDate": "1/9/2020",
    "TravelSponsor": "Clean Fuels\nAlliance & Co",
}
NEW: Final = OLD | {"DocID": "600010195", "Year": "2026", "FilingType": "Original"}


def yearly(rows: list[dict[str, str]], year: str, *, txt: str = "") -> bytes:
    """A zip of these rows, its TXT ``txt`` where that is given."""
    cells = "".join(
        f"<Travel>{''.join(f'<{k}>{escape(v)}</{k}>' for k, v in row.items())}</Travel>"
        for row in rows
    )
    lines = ["\t".join(FIELDS), *("\t".join(row.values()) for row in rows), ""]
    body = io.BytesIO()
    with zipfile.ZipFile(body, "w") as z:
        z.writestr(f"{year}Travel.txt", "\ufeff" + (txt or "\r\n".join(lines)))
        z.writestr(f"{year}Travel.xml", f"<GiftTravel>{cells}</GiftTravel>")
    return body.getvalue()


def page(rows: list[dict[str, str]]) -> bytes:
    """The search page that lists these rows."""
    heads = "".join(
        f"<th>{h}</th>"
        for h in ("Member Name", "Filer Name", "Destination", "Travel Dates", "Sponsor")
    )
    cells = "".join(
        f"""<tr>
    <td data-label="Member Name">
        <a href="gtimages/ST/{row["Year"]}/{row["DocID"]}.pdf" target="_blank">
            {row["MemberName"]}
{"(Amendment)" * (row["FilingType"] == "Amendment")}                 </a>
    </td>
    <td data-label="Filter Name">{row["FilerName"]}</td>
    <td data-label="Destination">                       \nMason City, IA <br />\nAltoona, IA <br />
                        </td>
    <td data-label="Travel Dates" data-sort="2020/01/08">01/08/2020 - 01/09/2020</td>
    <td data-label="Sponsor">{escape(row["TravelSponsor"]).replace(chr(10), "&#xA;")}</td>
</tr>
"""
        for row in rows
    )
    return f"""<div class="dataTables_wrapper"><h2>Search Results</h2><table class="library-table">
<caption class="sr-only">Gift Travel Filings</caption><thead><tr>{heads}</tr></thead><tbody>
{cells}</tbody></table></div>""".replace("\n", "\r\n").encode()


def site(
    monkeypatch: pytest.MonkeyPatch, files: Mapping[str, tuple[str, list[dict[str, str]]]]
) -> tuple[dict[str, Canned], Sent]:
    """The Clerk's site: each year's rows with their ``Last-Modified``, the search and the PDFs."""
    sent: Sent = []
    rows: list[dict[str, str]] = [row for _, held in files.values() for row in held]
    links = "".join(f'<a href="/public_disc/gift-pdfs/{year}Travel.zip">' for year in files)
    answers: dict[str, Canned] = {
        "GiftTravelFilings/ViewReport": Canned(200, {"Date": NIGHT}, links.encode(), sent),
        "GiftTravelFilings/ViewSearchResult": Canned(200, {"Date": NIGHT}, page(rows), sent),
        **{
            f"public_disc/gift-pdfs/{year}Travel.zip": Canned(
                200, {"Last-Modified": modified}, yearly(held, year), sent
            )
            for year, (modified, held) in files.items()
        },
        **{
            f"gtimages/ST/{row['Year']}/{row['DocID']}.pdf": Canned(
                200, {"Last-Modified": NIGHT, "Content-Type": "application/pdf"}, b"%PDF-", sent
            )
            for row in rows
        },
    }
    session = niquests.Session()
    session.adapters.clear()
    for path, answer in answers.items():
        session.mount(f"{SITE}/{path}", answer)
    monkeypatch.setattr(gift_travel, "SESSION", session)
    return answers, sent


def test_a_yearly_file_is_read_as_sent_and_refused_where_its_two_copies_differ(
    tmp_path: Path,
) -> None:
    file = RawFile(tmp_path / "zip.gz", AS_AT)
    blank = dict.fromkeys(OLD, "") | {"DocID": "500019337", "Year": "2020"}
    file.path.write_bytes(gzip.compress(yearly([OLD, blank | {"FilingType": "Original"}], "2020")))
    rows = read_index("2020Travel.zip", file)
    assert rows["travel_sponsor"].to_list() == ["Clean Fuels\nAlliance & Co", ""]
    assert rows["due"].to_list() == [date(2020, 1, 24), AS_AT.date()]  # no return: the file's day
    file.path.write_bytes(gzip.compress(yearly([OLD], "2020", txt="\t".join(FIELDS) + "\r\n")))
    with pytest.raises(ValueError, match="its TXT and its XML differ"):
        read_index("2020Travel.zip", file)


def test_a_search_page_is_read_as_sent_and_refused_where_cut_short(tmp_path: Path) -> None:
    file = RawFile(tmp_path / "search.gz", AS_AT)
    file.path.write_bytes(gzip.compress(page([NEW, OLD])))
    rows = read_search(file)
    assert rows["is_amendment"].to_list() == [True, False]
    assert rows.row(0, named=True) == {
        "doc_id": "500022692",
        "pdf_path": "gtimages/ST/2020/500022692.pdf",
        "member_name": "Bass, Karen",
        "is_amendment": True,
        "filer_name": "Ann Lee",
        "destinations": ["Mason City, IA", "Altoona, IA"],
        "travel_dates": "01/08/2020 - 01/09/2020",
        "travel_dates_sort": "2020/01/08",
        "sponsor": "Clean Fuels\nAlliance & Co",
        "due": date(2020, 1, 24),
    }
    file.path.write_bytes(gzip.compress(page([OLD, NEW])[:-300]))
    with pytest.raises(ValueError, match="not a search result"):
        read_search(file)


@pytest.mark.usefixtures("naps")
def test_the_next_run_lands_only_what_changed_and_a_resumed_one_asks_for_nothing(
    lake: Lake, monkeypatch: pytest.MonkeyPatch
) -> None:
    [task] = DATASET.tasks(())
    for run in RUNS:
        run.dir("house.gift_travel").mkdir(parents=True)
    _, sent = site(monkeypatch, {"2020": (NIGHT, [OLD])})
    assert task.scrape(RUNS[0], "if-changed") == [
        Landed(INDEX, 1),
        Landed(SEARCH, 1),
        Landed(PDFS, 1),
    ]
    sent.clear()
    assert task.scrape(RUNS[0], "if-changed") == []
    assert sent == []

    # a night later 2020 is stamped anew with the same rows, and 2026 has its first
    _, sent = site(monkeypatch, {"2020": (NEXT, [OLD]), "2026": (NEXT, [NEW])})
    assert task.scrape(RUNS[1], "if-changed") == [
        Landed(INDEX, 1),
        Landed(SEARCH, 2),
        Landed(PDFS, 1),
    ]
    assert [url for _, url, _ in sent if url.endswith(".pdf")] == [
        f"{SITE}/gtimages/ST/2026/600010195.pdf"
    ]
    assert lake(f"select doc_id from {current(INDEX)} order by all")["doc_id"].to_list() == [  # noqa: S608
        "500022692",
        "600010195",
    ]


@pytest.mark.usefixtures("naps", "lake")
def test_files_rebuilt_while_the_search_is_read_are_taken_again_with_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run = RUNS[0]
    run.dir("house.gift_travel").mkdir(parents=True)
    answers, _ = site(monkeypatch, {"2020": (NIGHT, [OLD])})
    asked: list[str] = []

    def ask(method: str, path: str, *, since: datetime | None = None) -> niquests.Response:
        asked.append(method)
        if method == "POST":
            answers["public_disc/gift-pdfs/2020Travel.zip"].headers["Last-Modified"] = NEXT
        return gift_travel.SESSION.request(method, f"{SITE}/{path}")

    monkeypatch.setattr(gift_travel, "ask", ask)
    files, _ = gift_travel.fetched(run)
    assert files["2020Travel.zip"].as_at == datetime(2027, 1, 1, 8, 19, 36, tzinfo=UTC)
    assert asked == ["GET", "GET", "POST"] * 2 + ["GET", "GET"]


@pytest.mark.usefixtures("naps", "lake")
def test_a_search_without_a_years_filings_is_refused_unless_they_are_the_oldest(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    [task] = DATASET.tasks(())
    monkeypatch.setattr(gift_travel, "GAP", 0)
    middle = OLD | {"DocID": "500030000", "Year": "2023"}
    files = {"2020": (NIGHT, [OLD]), "2023": (NIGHT, [middle]), "2026": (NIGHT, [NEW])}
    for run, listed in zip(RUNS, ([OLD, NEW], [middle, NEW]), strict=True):
        run.dir("house.gift_travel").mkdir(parents=True)
        answers, _ = site(monkeypatch, files)
        answers["GiftTravelFilings/ViewSearchResult"].body = page(listed)
        if OLD in listed:
            with pytest.raises(ValueError, match=r"not in the search, {'2023': 1}"):
                task.scrape(run, "from-scratch")
        else:
            assert Landed(SEARCH, 2) in task.scrape(run, "from-scratch")


@pytest.mark.usefixtures("naps", "lake")
def test_a_run_is_resumed_only_as_it_was_begun(monkeypatch: pytest.MonkeyPatch) -> None:
    [task] = DATASET.tasks(())
    RUNS[0].dir("house.gift_travel").mkdir(parents=True)
    _, sent = site(monkeypatch, {"2020": (NIGHT, [OLD])})
    task.scrape(RUNS[0], "if-changed")
    sent.clear()
    with pytest.raises(ValueError, match="just scrape --if-changed house gift_travel --resume"):
        task.scrape(RUNS[0], "from-scratch")
    assert sent == []
