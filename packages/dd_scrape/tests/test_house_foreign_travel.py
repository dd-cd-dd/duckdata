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
    SEARCH_API,
    SEARCHES,
    SECTIONS,
    TEXTS,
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
            "title": title,
            "packageId": package,
            "granuleId": granule,
            "lastModified": "2026-10-30T05:33:26Z",
            "governmentAuthor": ["Congress"],
            "dateIssued": "1994-05-20",
            "collectionCode": "CREC" if package.startswith("CREC") else "GPO;CRECB",
            "dateIngested": "2010-08-25",
            "download": dict.fromkeys(
                ("premisLink", "txtLink", "zipLink", "modsLink", "pdfLink"), "https://x"
            ),
            "relatedLink": None,
            "resultLink": "https://x",
        }
        for title, package, granule in found
    ]
    answer = {"count": count or len(found), "offsetMark": "AoJ", "results": results}
    return json.dumps(answer).encode()


def site(
    monkeypatch: pytest.MonkeyPatch,
    quarters: Mapping[str, bytes],
    files: Mapping[str, tuple[str, bytes]],
    *,
    searched: int = 200,
) -> Sent:
    """Both publishers: the Clerk's answers by quarter, and each file's ``Last-Modified`` and body;
    a govinfo search finds one section, or answers with the status ``searched``.
    """
    sent: Sent = []
    found = sections(("ADJOURNMENT", "CREC-1994-05-20", "CREC-1994-05-20-pt1-PgH1"))
    types = {"txt": "text/plain", "htm": "text/html", "pdf": "application/pdf"}
    session = niquests.Session()
    session.adapters.clear()
    for url, answer in {
        f"{CLERK}/ForeignTravel/ViewReport": Canned(200, {"Date": NOON}, FORM.encode(), sent),
        SEARCH_API: Canned(searched, {"Date": NOON, "Retry-After": "77799"}, found, sent),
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
        method: str, url: str, *, form: Mapping[str, str] | None = None, json: object = None
    ) -> niquests.Response:
        criteria = f"/{''.join(form.values())}" if form else ""
        return session.request(method, url + criteria).raise_for_status()

    monkeypatch.setattr(foreign_travel, "SESSION", session)
    monkeypatch.setattr(foreign_travel, "ask", ask)
    return sent


FILES: Final = {
    f"{CLERK}/foreign-reports/1994q1feb10.txt": (NOON, b"\xef\xbb\xbfREPORT\r\n"),
    f"{RECORD}/CREC-1994-05-20/html/CREC-1994-05-20-pt1-PgH1.htm": (NOON, b"<pre>REPORT</pre>"),
    f"{RECORD}/CREC-1994-05-20/pdf/CREC-1994-05-20-pt1-PgH1.pdf": (NOON, b"%PDF-"),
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


def test_a_bound_section_is_dated_by_the_day_it_is_of(tmp_path: Path) -> None:
    file = RawFile(tmp_path / "found.gz", AS_AT)
    day = ("House of Representatives: February 13, 1979", "GPO-CRECB-1979-pt2", "GPO-CRECB-8-1")
    file.path.write_bytes(gzip.compress(sections(day, ("ADJOURNMENT", "CREC-1", "CREC-1-PgH1"))))
    rows = read_sections("bound", [file])
    assert dict(rows.select("granule_id", "printed").iter_rows()) == {
        "GPO-CRECB-8-1": date(1979, 2, 13),
        "CREC-1-PgH1": date(1994, 5, 20),
    }
    file.path.write_bytes(gzip.compress(sections(day, count=2)))
    with pytest.raises(ValueError, match="bound: 1 sections"):
        read_sections("bound", [file])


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
        Landed(SECTIONS, 3),
        Landed(TEXTS, 2),
        Landed(PDFS, 1),
    ]
    sent.clear()
    assert task.scrape(RUNS[0], "if-changed") == []
    assert sent == []

    # the Clerk lists one more, and govinfo will search no more that day
    new = {
        f"{CLERK}/{MAY[1]}": (LATER, b"%PDF-2"),
        f"{CLERK}/{MAY[2]}": (LATER, b"new \x97"),
    }
    quarters = {"q1": page(FEBRUARY), "q2": page(MAY)}
    site(monkeypatch, quarters, FILES | new, searched=429)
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
