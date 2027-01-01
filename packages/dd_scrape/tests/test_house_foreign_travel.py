"""Foreign travel: what the two publishers' lists hold, and what a run and the next one land."""

import gzip
import json
from collections.abc import Callable, Mapping
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Final

import niquests
import polars as pl
import pytest
from canned import Canned, Sent

from dd_scrape._run import Landed, RawFile, Run
from dd_scrape.house import foreign_travel
from dd_scrape.house.foreign_travel import (
    CLERK,
    DATASET,
    RECORD,
    RESULTS,
    SEARCH,
    SEARCHES,
    SECTIONS,
    TEXTS,
    chosen,
    read_page,
    read_sections,
)
from duckdata import current

type Lake = Callable[[str], pl.DataFrame]

PDFS: Final = "lake.raw.house.foreign_travel.documents"
NOON, LATER = "Fri, 01 Jan 2027 12:00:00 GMT", "Sat, 02 Jan 2027 12:00:00 GMT"
AS_AT: Final = datetime(2027, 1, 1, 12, tzinfo=UTC)
RUNS: Final = [Run(datetime(2027, 1, day, tzinfo=UTC), Path(".cache")) for day in (1, 2, 3)]
FEBRUARY: Final = ("February 10", "", "foreign-reports/1994q1feb10.txt")
MAY: Final = ("May 17", "foreign-reports/1994q2may17.pdf", "foreign-reports/1994q2may17.txt")
BOUND: Final = (
    "House of Representatives: February 13, 1979",
    "GPO-CRECB-1979-pt2",
    "GPO-CRECB-1979-pt2-8-1",
)
FORM: Final = '<option value="1994">1994</option>' + "".join(
    f'<option value="q{n}">{name} Quarter</option>\r\n'
    for n, name in enumerate(("First", "Second", "Third", "Fourth"), 1)
)


def page(*reports: tuple[str, str, str]) -> bytes:
    """The Clerk's answer that lists these, or says that there are none."""

    def cell(href: str, icon: str) -> str:
        link = f'<a target="_blank" rel="noreferrer" href="{href}"><i class="fa fa-{icon}"></i></a>'
        return f'<td class="table_link">\n{link if href else "Not available"}   </td>'

    rows = "".join(
        f'<tr role="row">\n<td class="table_description">\n   {day}\n   </td>\n'
        f"{cell(pdf, 'file-pdf-o')}\n{cell(txt, 'file-o')}\n</tr>\n"
        for day, pdf, txt in reports
    )
    none = (
        '<tr role="row">\n<td class="table_description" data-label="Description: " colspan="3">'
        "No reports meet your criteria.</td>\n</tr>\n"
    )
    said = "The following reports are available in text or pdf format:"
    return f"""<br />\n<p>{said}</p>\n<table class="table">
<caption class="sr-only">{said}</caption>
<thead>\n<tr role="row">\n<th>\n Date\n </th>\n<th>\n Pdf\n </th>\n<th>\n Text\n </th>\n</tr>\n
</thead>\n<tbody>\n{rows or none}</tbody>\n</table>""".replace("\n", "\r\n").encode()


def sections(*found: tuple[str, str, str], count: int = 0) -> bytes:
    """govinfo's answer: the title, package and granule of each section found."""
    results = [
        {
            "index": "1",
            "line1": "140 Cong. Rec. H1",
            "line2": "Congressional Record. Friday, May 20, 1994.",
            "fieldMap": {
                "title": title,
                "packageid": package,
                "granuleid": granule,
                "collectionCode": "CREC" if package.startswith("CREC") else "GPO;CRECB",
                "url": "https://x",
                "pdffile": f"pdf/{granule}.pdf",
                "pdfsize": "1 KB",
                "teaser": "...",
            }
            | ({"htmlfile": f"html/{granule}.htm"} if package.startswith("CREC") else {}),
        }
        for title, package, granule in found
    ]
    return json.dumps({"iTotalCount": count or len(found), "resultSet": results}).encode()


def site(
    monkeypatch: pytest.MonkeyPatch,
    quarters: Mapping[str, bytes],
    files: Mapping[str, tuple[str, bytes]],
) -> Sent:
    """Both publishers: the Clerk's answers by quarter, and each file's ``Last-Modified`` and body;
    govinfo finds a section in the daily Record of 1994 and one in the bound one of 1979.
    """
    sent: Sent = []
    found = {
        "daily/1994": sections(("ADJOURNMENT", "CREC-1994-05-20", "CREC-1994-05-20-pt1-PgH1")),
        "bound/1979": sections(BOUND),
    }
    types = {"txt": "text/plain", "htm": "text/html", "pdf": "application/pdf"}
    session = niquests.Session()
    session.adapters.clear()
    for url, answer in {
        f"{CLERK}/ForeignTravel/ViewReport": Canned(200, {"Date": NOON}, FORM.encode(), sent),
        SEARCH: Canned(200, {"Date": NOON}, sections(), sent),
        **{f"{SEARCH}/{of}": Canned(200, {"Date": NOON}, body, sent) for of, body in found.items()},
        **{
            f"{CLERK}/ForeignTravel/ViewSearchResult/1994q{n}": Canned(
                200, {"Date": NOON}, quarters.get(f"q{n}", page()), sent
            )
            for n in range(1, 5)
        },
        **{
            url: Canned(200, {"Last-Modified": at, "Content-Type": types[url[-3:]]}, body, sent)
            for url, (at, body) in files.items()
        },
    }.items():
        session.mount(url, answer)

    def ask(
        method: str,
        url: str,
        *,
        form: Mapping[str, str] | None = None,
        json: Mapping[str, object] | None = None,
    ) -> niquests.Response:
        criteria = f"/{''.join(form.values())}" if form else ""
        if json:
            query = f"{json['query']}"
            criteria = f"/{'bound' if 'CRECB' in query else 'daily'}/{query[-11:-7]}"
        return session.request(method, url + criteria).raise_for_status()

    monkeypatch.setattr(foreign_travel, "SESSION", session)
    monkeypatch.setattr(foreign_travel, "ask", ask)
    return sent


FILES: Final = {
    f"{CLERK}/foreign-reports/1994q1feb10.txt": (NOON, b"\xef\xbb\xbfREPORT\r\n"),
    f"{RECORD}/CREC-1994-05-20/html/CREC-1994-05-20-pt1-PgH1.htm": (NOON, b"<pre>REPORT</pre>"),
    f"{RECORD}/CREC-1994-05-20/pdf/CREC-1994-05-20-pt1-PgH1.pdf": (NOON, b"%PDF-"),
    f"{RECORD}/{BOUND[1]}/pdf/{BOUND[2]}.pdf": (NOON, b"%PDF-1"),
}


def test_a_page_of_the_clerk_is_read_as_sent_and_refused_where_cut_short(tmp_path: Path) -> None:
    file = RawFile(tmp_path / "page.gz", AS_AT)
    file.path.write_bytes(gzip.compress(page(MAY, ("June 21", "", MAY[2]))))
    search, reports = read_page("1994", "q2", "Second Quarter", file)
    assert search.select("message", "reports").row(0) == ("", 2)
    assert reports.select("row_no", "report_date", "pdf_href", "printed").rows() == [
        (1, "May 17", "foreign-reports/1994q2may17.pdf", date(1994, 5, 17)),
        (2, "June 21", None, date(1994, 6, 21)),
    ]
    file.path.write_bytes(gzip.compress(page()))
    search, reports = read_page("1994", "q4", "Fourth Quarter", file)
    assert search.select("message", "reports").row(0) == ("No reports meet your criteria.", 0)
    assert reports.is_empty()
    file.path.write_bytes(gzip.compress(page(MAY)[:-20]))
    with pytest.raises(ValueError, match="not a search result"):
        read_page("1994", "q2", "Second Quarter", file)


def test_a_section_is_dated_by_the_day_it_is_of_or_else_its_issue(tmp_path: Path) -> None:
    file = RawFile(tmp_path / "found.gz", AS_AT)
    file.path.write_bytes(gzip.compress(sections(BOUND, ("ADJOURNMENT", "CREC-1", "CREC-1-PgH1"))))
    rows = read_sections("bound", "1979", file)
    assert rows.select("granule_id", "html_file", "printed").rows() == [
        ("CREC-1-PgH1", "html/CREC-1-PgH1.htm", date(1994, 5, 20)),
        (BOUND[2], None, date(1979, 2, 13)),
    ]
    file.path.write_bytes(gzip.compress(sections(BOUND, count=2)))
    with pytest.raises(ValueError, match="not all of the 2 sections"):
        read_sections("bound", "1979", file)


def test_a_day_without_a_pdf_has_that_of_its_whole_issue() -> None:
    day = date(2005, 4, 6)
    results = pl.DataFrame({"printed": [day], "pdf_href": [""], "txt_href": ["a/2005q2apr06.txt"]})
    section = {"search": "daily", "title": "X", "package_id": "CREC-2005-04-06", "pdf_file": None}
    found = pl.DataFrame([section | {"printed": day, "html_file": "html/CREC-1.htm"}])
    assert [file.name for file in chosen(results, found, ())] == [
        *("CREC-1.htm", "CREC-2005-04-06.pdf", "2005q2apr06.txt"),
    ]


@pytest.mark.usefixtures("naps")
def test_a_file_the_clerk_serves_empty_is_not_there(monkeypatch: pytest.MonkeyPatch) -> None:
    url = f"{CLERK}/foreign-reports/2003q4nov10.pdf"
    empty = Canned(200, {"Date": NOON, "Content-Length": "0"}, b"", [])
    monkeypatch.setattr(foreign_travel.SESSION, "adapters", {url: empty})
    assert foreign_travel.ask("GET", url).status_code == 404


@pytest.mark.usefixtures("naps")
def test_the_next_run_lands_only_the_new_report_and_a_resumed_one_asks_for_nothing(
    lake: Lake, monkeypatch: pytest.MonkeyPatch
) -> None:
    [task] = DATASET.tasks(())
    for run in RUNS:
        run.dir("house.foreign_travel").mkdir(parents=True)
    sent = site(monkeypatch, {"q1": page(FEBRUARY)}, FILES)
    assert task.scrape(RUNS[0], "if-changed") == [
        Landed(SEARCHES, 4),
        Landed(RESULTS, 1),
        Landed(SECTIONS, 2),
        Landed(TEXTS, 1),
        Landed(PDFS, 1),
        Landed(TEXTS, 1),
        Landed(PDFS, 1),
    ]
    sent.clear()
    assert task.scrape(RUNS[0], "if-changed") == []
    assert sent == []

    # the Clerk lists one more
    new = {
        f"{CLERK}/{MAY[1]}": (LATER, b"%PDF-2"),
        f"{CLERK}/{MAY[2]}": (LATER, b"new \x97"),
    }
    quarters = {"q1": page(FEBRUARY), "q2": page(MAY)}
    site(monkeypatch, quarters, FILES | new)
    assert task.scrape(RUNS[1], "if-changed") == [
        Landed(SEARCHES, 4),
        Landed(RESULTS, 2),
        Landed(TEXTS, 1),
        Landed(PDFS, 1),
    ]
    texts = lake(f"select filename, encoding, content from {current(TEXTS)} order by all").rows()  # noqa: S608
    assert texts == [
        ("1994q1feb10.txt", "utf-8", "\ufeffREPORT\r\n"),
        ("1994q2may17.txt", "cp1252", "new \u2014"),
        ("CREC-1994-05-20-pt1-PgH1.htm", "utf-8", "<pre>REPORT</pre>"),
    ]


@pytest.mark.usefixtures("naps", "lake")
def test_a_file_replaced_at_the_source_lands_again_from_scratch(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    [task] = DATASET.tasks(())
    for run in RUNS:
        run.dir("house.foreign_travel").mkdir(parents=True)
    site(monkeypatch, {"q1": page(FEBRUARY)}, FILES)
    task.scrape(RUNS[0], "from-scratch")
    report = f"{CLERK}/foreign-reports/1994q1feb10.txt"
    sent = site(monkeypatch, {"q1": page(FEBRUARY)}, FILES | {report: (LATER, b"AMENDED")})
    assert task.scrape(RUNS[1], "from-scratch")[3:] == [Landed(TEXTS, 1)]
    assert [url for method, url, _ in sent if method == "GET" and url in FILES] == [report]
    [other] = DATASET.tasks(("1994",))
    with pytest.raises(ValueError, match="by: just scrape --from-scratch house foreign_travel -"):
        other.scrape(RUNS[1], "from-scratch")
