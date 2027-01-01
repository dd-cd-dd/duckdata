"""The House's reports of official foreign travel into ``lake.raw.house.foreign_travel``.

The Congressional Record prints them, every few weeks. The Clerk offers each day's reports as a
text and a PDF behind a form of years and quarters (``read_page``), from 1994, with days missing and
some texts cut short. govinfo has the Record itself, whose sections are found by search
(``read_sections``): the daily edition from 1994, and the scanned bound one for the years before,
back to 1959. So a run takes both lists, then every file either of them names.
See ``docs/sourcing/house/FTR_foreign_travel_reports.md``.
"""

import gzip
import hashlib
import importlib.metadata
import io
import re
import time
from collections.abc import Iterator, Mapping
from datetime import UTC, date, datetime
from email.utils import parsedate_to_datetime
from functools import partial
from html import unescape
from itertools import batched, groupby
from pathlib import Path
from threading import Lock
from typing import Final, Literal, NamedTuple, TypedDict
from urllib.parse import urlsplit

import niquests
import polars as pl
from loguru import logger
from tenacity import (
    retry,
    retry_if_exception,
    stop_after_attempt,
    wait_exception,
    wait_exponential_jitter,
)

from dd_flock import lakes
from dd_flock.staging import transaction
from dd_scrape._documents import Document, Held, held_documents, land_documents
from dd_scrape._lineage import stamp
from dd_scrape._run import (
    RUN_STAMP,
    Dataset,
    Landed,
    Mode,
    RawFile,
    Run,
    Subset,
    Task,
    insert,
    landed,
)
from duckdata import AS_AT_DATE, LINEAGE, SOURCED_AT, claim, current, open_lake
from duckdata.registry import table

CLERK: Final = "https://disclosures-clerk.house.gov"
RECORD: Final = "https://www.govinfo.gov/content/pkg"
"""Where the files of the Congressional Record are; they need no key."""
SEARCH: Final = "https://www.govinfo.gov/wssearch/search"
"""The search of govinfo's own pages, which needs no key. Its documented twin, api.govinfo.gov,
finds the same sections, but without a key answers ten searches a day."""
PAUSES: Final[Mapping[str, float]] = {"disclosures-clerk.house.gov": 8.0}
"""Seconds from the start of one request to a host to the next, 1 where it is not named. The Clerk
states no limit; this is a share of the request a second the site is known to bear, as other
datasets are scraped from it at the same time."""
PATIENCE: Final = 600.0
"""Seconds: a longer ``Retry-After`` is a refusal."""
PASSES: Final = 3
"""At most this many times the newest quarters are asked for again until none has moved."""
TEXTS_TOGETHER: Final = 100
"""Texts to a transaction."""

type Search = Literal["daily", "bound"]
QUERIES: Final[Mapping[Search, str]] = {
    "daily": 'collection:CREC AND (title:"EXPENDITURE REPORTS CONCERNING OFFICIAL FOREIGN TRAVEL" '
    'OR ("Official Foreign Travel" AND ("expended between" OR "foreign currencies")))',
    "bound": 'collection:CRECB AND ("Official Foreign Travel" OR '
    '"foreign currencies and appropriated funds" OR ("expended between" AND '
    '("foreign currencies" OR "foreign currency")))',
}
"""What is asked of govinfo of each year. ``daily``: by content too, as the reports of 1994 and 1995
stand under another heading. ``bound``: the heading since 1977, and the words of those before. It is
asked loosely, as a scan's words are often misread: a few of the days found have no report."""
BOUND_YEARS: Final = range(1959, 1996)
"""Of the bound edition: from the first reports printed to the last year in which the daily one,
which begins in 1994, lacks a day or its PDF."""

SEARCHES: Final = table("raw", "house.foreign_travel", "searches")
RESULTS: Final = table("raw", "house.foreign_travel", "search_results")
SECTIONS: Final = table("raw", "house.foreign_travel", "record_sections")
TEXTS: Final = table("raw", "house.foreign_travel", "report_texts")

_FOUND: Final = pl.Schema(
    {
        "title": pl.String(),
        "packageid": pl.String(),
        "granuleid": pl.String(),
        "collectionCode": pl.String(),
        "line1": pl.String(),
        "line2": pl.String(),
        "url": pl.String(),
        "pdffile": pl.String(),
        "pdfsize": pl.String(),
        "htmlfile": pl.String(),
        "htmlsize": pl.String(),
        "index": pl.String(),
        "teaser": pl.String(),
    }
)
"""The fields of a section found; one with any other is refused. ``index``, its rank in the answer,
and ``teaser``, an excerpt that differs each time it is asked for, are not landed."""
_SECTION_ROWS: Final = pl.Schema(
    {
        "search": pl.String(),
        "year": pl.String(),
        "title": pl.String(),
        "package_id": pl.String(),
        "granule_id": pl.String(),
        "collection_code": pl.String(),
        "line1": pl.String(),
        "line2": pl.String(),
        "url": pl.String(),
        "pdf_file": pl.String(),
        "pdf_size": pl.String(),
        "html_file": pl.String(),
        "html_size": pl.String(),
        "printed": pl.Date(),
        "as_at": pl.Datetime("us", "UTC"),
    }
)

_SEARCH_ROWS: Final = pl.Schema(
    {
        "year": pl.String(),
        "quarter": pl.String(),
        "quarter_name": pl.String(),
        "message": pl.String(),
        "reports": pl.Int32(),
        "printed": pl.Date(),
        "as_at": pl.Datetime("us", "UTC"),
    }
)
_RESULT_ROWS: Final = pl.Schema(
    {
        "year": pl.String(),
        "quarter": pl.String(),
        "row_no": pl.Int32(),
        "report_date": pl.String(),
        "pdf_href": pl.String(),
        "txt_href": pl.String(),
        "printed": pl.Date(),
        "as_at": pl.Datetime("us", "UTC"),
    }
)
_TEXT_ROWS: Final = pl.Schema(
    {
        "filename": pl.String(),
        "url": pl.String(),
        "media_type": pl.String(),
        "encoding": pl.String(),
        "bytes": pl.Int64(),
        "sha256": pl.String(),
        "content": pl.String(),
        "printed": pl.Date(),
        "as_at": pl.Datetime("us", "UTC"),
    }
)

_PAGE: Final = re.compile(
    r"<br /> <p>(The following reports are available in text or pdf format:)</p> "
    r'<table class="table"> <caption class="sr-only">\1</caption> <thead> <tr role="row"> '
    r"<th> Date </th> <th> Pdf </th> <th> Text </th> </tr> </thead> <tbody>(.*) </tbody> </table>"
)
"""A whole search result, each run of white space a blank: one cut short does not match."""
_NONE: Final = re.compile(
    r' <tr role="row"> <td class="table_description" data-label="Description: " colspan="3">'
    r"([^<]+)</td> </tr>"
)
_ROW: Final = re.compile(
    r' <tr role="row"> <td class="table_description"> (?P<date>[A-Z][a-z]+ \d\d) </td>'
    + "".join(
        r' <td class="table_link"> (?:<a target="_blank" rel="noreferrer" '
        rf'href="(?P<{kind}>(?:foreign-reports/[\w-]+\.{kind})?)">'
        rf'<i class="fa fa-{icon}"></i></a>|Not available) </td>'
        for kind, icon in (("pdf", "file-pdf-o"), ("txt", "file-o"))
    )
    + " </tr>"
)
_MEDIA: Final[Mapping[str, str]] = {"txt": "text/plain", "htm": "text/html"}
_TURN: Final = Lock()
_LAST: Final[dict[str, float]] = {}
"""When the last request to each host began, by ``time.monotonic``."""


class File(NamedTuple):
    """A file of a day's reports, at the Clerk's or in the Record."""

    printed: date
    """The day of the Record, and its ``dd_effective_date``."""
    name: str
    """``report_texts.filename`` or ``documents.document_id``."""
    url: str


class Lists(TypedDict):
    """The rows of the tables of the same names, and ``printed`` and ``as_at`` for their lineage."""

    searches: pl.DataFrame
    search_results: pl.DataFrame
    record_sections: pl.DataFrame


def _paced(req: niquests.PreparedRequest | niquests.Response) -> None:
    """Wait until the host's pause after the last request to it began, whichever thread sent it.

    The first waits a whole pause: a run just killed may have asked a moment ago.
    """
    host: str = urlsplit(req.url or "").hostname or ""
    with _TURN:
        last: float = _LAST.setdefault(host, time.monotonic())
        time.sleep(max(0.0, last + PAUSES.get(host, 1.0) - time.monotonic()))
        _LAST[host] = time.monotonic()


def _nothing_there(resp: niquests.PreparedRequest | niquests.Response) -> None:
    """Make a 404 of a 200 without a byte, as the Clerk answers for 2003q4nov10.pdf.

    So ``land_documents`` names it and goes on, and the next run asks again.
    """
    if isinstance(resp, niquests.Response) and resp.headers.get("Content-Length") == "0":
        resp.status_code = 404 if resp.status_code == 200 else resp.status_code


SESSION: Final = niquests.Session(
    headers={"User-Agent": f"dd-scrape/{importlib.metadata.version('dd-scrape')}"},
    timeout=120.0,
    hooks={
        "pre_request": [_paced, lambda req: logger.info(f"{req.method} {req.url}")],
        "response": [_nothing_there],
    },
)
"""Without ``retries``, which would not wait their turn: ``ask`` and ``land_documents`` repeat."""


def _after(e: BaseException) -> float:
    """The seconds a ``Retry-After`` asks for, 0 where there is none."""
    if isinstance(e, niquests.exceptions.HTTPError) and e.response is not None:
        after: str = e.response.headers.get("Retry-After") or ""
        return float(after) if after.isdigit() else 0.0
    return 0.0


def _transient(e: BaseException) -> bool:
    """Worth asking for again soon: a cut or dropped connection, a 408, a 429 or a 5xx."""
    if isinstance(e, niquests.exceptions.HTTPError) and e.response is not None:
        status: int = e.response.status_code or 0
        return (status in (408, 429) or status >= 500) and _after(e) <= PATIENCE
    return isinstance(
        e,
        (
            niquests.exceptions.ChunkedEncodingError,
            niquests.exceptions.ConnectionError,
            niquests.exceptions.Timeout,
        ),
    )


@retry(
    stop=stop_after_attempt(4),
    wait=wait_exponential_jitter(multiplier=10, max=120) + wait_exception(_after),
    retry=retry_if_exception(_transient),
    before_sleep=lambda state: logger.warning(
        f"{state.outcome and state.outcome.exception()!r}; again in {state.upcoming_sleep:.0f} s"
    ),
    reraise=True,
)
def ask(
    method: Literal["GET", "HEAD", "POST"],
    url: str,
    *,
    form: Mapping[str, str] | None = None,
    json: Mapping[str, object] | None = None,
) -> niquests.Response:
    """The answer, read whole.

    A 404 or a 410 is for the caller to judge; any other status that is no success raises, as does
    a redirect, by which govinfo says that it lacks a file.
    """
    resp: niquests.Response = SESSION.request(
        method,
        url,
        data=form,
        json=json,
        allow_redirects=False,
    )
    if resp.status_code in (404, 410):
        return resp
    resp.raise_for_status()
    if resp.status_code != 200:
        raise ValueError(f"{url}: HTTP {resp.status_code}, {resp.headers.get('Location')}")
    return resp


def _keep(resp: niquests.Response, into: Path, stem: str) -> RawFile:
    """The body as sent, in ``into``, stamped ``Last-Modified`` or else ``Date``."""
    if resp.status_code != 200 or not resp.content:
        raise ValueError(f"{resp.url}: HTTP {resp.status_code}, {len(resp.content or b'')} B")
    stamped: str = resp.headers.get("Last-Modified") or resp.headers["Date"]
    as_at: datetime = parsedate_to_datetime(stamped).astimezone(UTC)
    dest: Path = into / f"{stem}_{as_at:{RUN_STAMP}}.gz"
    part: Path = dest.with_name(f"{dest.name}.part")
    part.write_bytes(gzip.compress(resp.content, 1, mtime=int(as_at.timestamp())))
    return RawFile(part.replace(dest), as_at)


def _kept(into: Path, stem: str) -> list[RawFile]:
    """The copies of ``stem`` in ``into``, oldest first."""
    found: list[Path] = sorted(into.glob(f"{stem}_????????T??????Z.gz"))
    stamps: list[str] = [p.name.removesuffix(".gz").rpartition("_")[2] for p in found]
    return [
        RawFile(path, datetime.strptime(stamped, RUN_STAMP).replace(tzinfo=UTC))
        for path, stamped in zip(found, stamps, strict=True)
    ]


def read_form(file: RawFile) -> dict[tuple[str, str], str]:
    """The years and quarters the Clerk's form offers, oldest first, and each quarter's name."""
    page: str = gzip.decompress(file.path.read_bytes()).decode()
    years: list[str] = sorted(re.findall(r'<option value="(\d{4})">\1</option>', page))
    quarters: list[tuple[str, str]] = re.findall(
        r'<option value="(q\d)">(\w+ Quarter)</option>', page
    )
    if (
        page.count("<option ") != len(years) + len(quarters)
        or [q for q, _ in quarters] != ["q1", "q2", "q3", "q4"]
        or not years
        or years != [f"{year}" for year in range(1994, int(years[-1]) + 1)]
    ):
        raise ValueError(f"{file.path.name} offers {years} and {quarters}, not as known")
    return {(year, quarter): name for year in years for quarter, name in quarters}


def read_page(
    year: str, quarter: str, name: str, file: RawFile
) -> tuple[pl.DataFrame, pl.DataFrame]:
    """One search of the Clerk's: its row of ``searches`` and the reports it lists.

    The page is read whole: markup of any other shape, so one cut short, is a ``ValueError``.
    """
    page: str = " ".join(gzip.decompress(file.path.read_bytes()).decode().split())
    if not (found := _PAGE.fullmatch(page)):
        raise ValueError(f"{file.path.name}: not a search result as known")
    body: str = found[2]
    message: str = ""
    rows: list[tuple[str, str, int, str, str | None, str | None, date, datetime]] = []
    if none := _NONE.fullmatch(body):
        message, body = unescape(none[1]), ""
    at: int = 0
    while at < len(body):
        if not (row := _ROW.match(body, at)):
            raise ValueError(f"{file.path.name}: row {len(rows) + 1} is {body[at : at + 600]!r}")
        printed: date = datetime.strptime(f"{year} {row['date']} +0000", "%Y %B %d %z").date()
        if (printed.month + 2) // 3 != int(quarter[1]):
            raise ValueError(f"{file.path.name} lists {row['date']}, of another quarter")
        of: tuple[str, str, int] = (year, quarter, len(rows) + 1)
        rows.append((*of, row["date"], row["pdf"], row["txt"], printed, file.as_at))
        at = row.end()
    search: tuple[str, str, str, str, int, date, datetime] = (
        *(year, quarter, name, message, len(rows)),
        *(file.as_at.date(), file.as_at),
    )
    return (
        pl.DataFrame([search], _SEARCH_ROWS, orient="row"),
        pl.DataFrame(rows, _RESULT_ROWS, orient="row"),
    )


def read_sections(search: Search, year: str, file: RawFile) -> pl.DataFrame:
    """The sections that one search of govinfo found in the Record of ``year``, maybe none.

    ``ValueError`` unless they are as many as it counts, each once, with the fields known and no
    others. ``printed`` is the day a section's title names, as those of the bound edition do, which
    are otherwise dated by their volume's last day; else the day of issue, in ``line2``.
    """
    page: pl.DataFrame = pl.read_json(
        io.BytesIO(gzip.decompress(file.path.read_bytes())), infer_schema_length=None
    )
    count: int = page["iTotalCount"].item()
    if page["resultSet"].list.len().item() != count:
        raise ValueError(f"{file.path.name}: not all of the {count} sections it counts")
    if not count:
        return _SECTION_ROWS.to_frame()
    found: pl.DataFrame = (
        page.select(pl.col("resultSet").explode())
        .unnest("resultSet")
        .unnest("fieldMap")
        .match_to_schema(_FOUND, missing_columns="insert")
    )
    day: pl.Expr = pl.coalesce(
        pl.col("title").str.extract(r"(?:^|: )([A-Z][a-z]+ \d{1,2}, \d{4})$"),
        pl.col("line2").str.extract(r"\. \w+day, ([A-Z][a-z]+ \d{1,2}, \d{4})\.$"),
    )
    rows: pl.DataFrame = found.select(
        pl.lit(search).alias("search"),
        pl.lit(year).alias("year"),
        "title",
        pl.col("packageid").alias("package_id"),
        pl.col("granuleid").alias("granule_id"),
        pl.col("collectionCode").alias("collection_code"),
        *("line1", "line2", "url"),
        pl.col("pdffile").alias("pdf_file"),
        pl.col("pdfsize").alias("pdf_size"),
        pl.col("htmlfile").alias("html_file"),
        pl.col("htmlsize").alias("html_size"),
        day.str.to_date("%B %d, %Y").alias("printed"),
        pl.lit(file.as_at, pl.Datetime("us", "UTC")).alias("as_at"),
    )
    if rows["printed"].has_nulls() or rows.select("package_id", "granule_id").is_duplicated().any():
        raise ValueError(f"{file.path.name}: a section without a day, or one found twice")
    return rows.match_to_schema(_SECTION_ROWS).sort("package_id", "granule_id")


def fetched(run: Run) -> Lists:
    """Both publishers' lists, each of one state of its site.

    The Clerk's pages are read oldest quarter first, which takes a while at ``PAUSES``, and reports
    join the newest. So the form and the quarters of its two newest years are then asked for again,
    until they read as they did; govinfo's searches, a year each, follow. ``listed.txt`` names the
    copies that count in the end, and a resumed run reads them and asks for nothing.
    """
    into: Path = run.dir("house.foreign_travel")
    settled: Path = into / "listed.txt"

    years: dict[Search, range] = {
        "daily": range(1994, run.sourced_at.year + 1),
        "bound": BOUND_YEARS,
    }

    def form() -> RawFile:
        return _keep(ask("GET", f"{CLERK}/ForeignTravel/ViewReport"), into, "form")

    def search(year: str, quarter: str) -> RawFile:
        criteria: dict[str, str] = {"Year": year, "Quarter": quarter}
        resp: niquests.Response = ask(
            "POST", f"{CLERK}/ForeignTravel/ViewSearchResult", form=criteria
        )
        return _keep(resp, into, f"search_{year}{quarter}")

    def sections(search: Search, year: int) -> RawFile:
        asked: dict[str, object] = {
            "query": f"{QUERIES[search]} AND publishdate:range({year}-01-01,{year}-12-31)",
            "offset": 0,
            "pageSize": "100",
            "sortBy": "2",
            "historical": True,
        }
        return _keep(ask("POST", SEARCH, json=asked), into, f"record_{search}_{year}")

    def reports(year: str, quarter: str, file: RawFile) -> pl.DataFrame:
        return read_page(year, quarter, "", file)[1].drop("as_at")

    if not settled.exists():
        last: RawFile = (_kept(into, "form") or [form()])[-1]
        pages: dict[tuple[str, str], RawFile] = {
            key: (_kept(into, f"search_{''.join(key)}") or [search(*key)])[-1]
            for key in read_form(last)
        }
        for _ in range(PASSES):
            last = form()
            newest: list[tuple[str, str]] = [*read_form(last)][-8:]
            again: dict[tuple[str, str], RawFile] = {key: search(*key) for key in newest}
            moved: list[str] = [
                "".join(key)
                for key, file in again.items()
                if key not in pages or not reports(*key, file).equals(reports(*key, pages[key]))
            ]
            pages |= again
            if not moved:
                break
            logger.warning(f"moved while the others were read: {', '.join(moved)}")
        else:
            raise ValueError(f"{CLERK}: the newest quarters moved in each of {PASSES} rounds")
        record: list[RawFile] = [
            (_kept(into, f"record_{of}_{year}") or [sections(of, year)])[-1]
            for of in QUERIES
            for year in years[of]
        ]
        part: Path = into / "listed.part"
        part.write_text("\n".join(f.path.name for f in (last, *pages.values(), *record)))
        part.replace(settled)

    listed: dict[str, RawFile] = {}
    for name in settled.read_text().splitlines():
        stem, _, stamped = name.removesuffix(".gz").rpartition("_")
        as_at: datetime = datetime.strptime(stamped, RUN_STAMP).replace(tzinfo=UTC)
        listed[stem] = RawFile(into / name, as_at)
    offered: dict[tuple[str, str], str] = read_form(listed["form"])
    read: list[tuple[pl.DataFrame, pl.DataFrame]] = [
        read_page(*key, name, listed[f"search_{''.join(key)}"]) for key, name in offered.items()
    ]
    searches: pl.DataFrame = pl.concat(row for row, _ in read)
    results: pl.DataFrame = pl.concat(rows for _, rows in read)
    empty: set[str] = {year for year, _ in offered} - {*results["year"]}
    if empty - {max(offered)[0]}:
        raise ValueError(f"{CLERK} lists no report in {sorted(empty)}; only its newest year may")
    hrefs: list[str] = [h for c in ("pdf_href", "txt_href") for h in results[c] if h]
    if len({*hrefs}) != len(hrefs):
        raise ValueError(f"{CLERK} links one file from two reports")
    return {
        "searches": searches,
        "search_results": results,
        "record_sections": pl.concat(
            read_sections(of, f"{year}", listed[f"record_{of}_{year}"])
            for of in QUERIES
            for year in years[of]
        ),
    }


def land_lists(run: Run, mode: Mode) -> tuple[pl.DataFrame, pl.DataFrame, list[Landed]]:
    """The reports the Clerk lists, the Record's sections, and the landings of the three tables.

    They land in one transaction. ``if-changed`` leaves out a table whose rows are those the lake
    has as current; a file may then land under a ``dd_sourced_at`` that no list has. The two
    publishers are compared day by day, and the days only one has are logged, not refused: the
    Clerk has never listed them all.
    """
    lists: Lists = fetched(run)
    results: pl.DataFrame = lists["search_results"]
    sections: pl.DataFrame = lists["record_sections"]
    now: dict[str, pl.DataFrame] = {
        SEARCHES: lists["searches"],
        RESULTS: results,
        SECTIONS: sections,
    }
    if mode == "if-changed":
        with open_lake() as con:
            for name, rows in [*now.items()]:
                sent: pl.DataFrame = rows.drop("printed", "as_at")
                was = pl.DataFrame(
                    con.sql(f"select * exclude ({', '.join(LINEAGE)}) from {current(name)}")  # noqa: S608
                )
                if was.sort(was.columns).equals(sent.sort(sent.columns)):
                    del now[name]
    daily: pl.DataFrame = sections.filter(search="daily")
    clerk, record = {*results["printed"]}, {*daily["printed"]}
    logger.info(
        f"the Clerk lists reports of {len(clerk):,} days, the daily Record has "
        f"{len(daily):,} sections of {len(record):,}; only the Clerk: "
        f"{', '.join(map(str, sorted(clerk - record)))}; only the Record: "
        f"{', '.join(map(str, sorted(record - clerk)))}"
    )
    done: list[Landed] = []
    if not now or any(landed(name, run) for name in now):
        return results, sections, done
    with open_lake("write") as con, transaction(con):
        for name, rows in now.items():
            claim(con, name, run.sourced_at)
            landing: pl.LazyFrame = stamp(
                rows.lazy(),
                effective_date=pl.col("printed"),
                as_at=pl.col("as_at"),
                sourced_at=run.sourced_at,
            ).drop("printed", "as_at")
            done.append(insert(con, name, landing, len(rows)))
    return results, sections, done


def chosen(results: pl.DataFrame, sections: pl.DataFrame, wanted: tuple[str, ...]) -> list[File]:
    """Every file of the days ``wanted``, or of all, so that a run that stops has the most used.

    The daily Record's come first, then the Clerk's, each with its texts before its PDFs, then the
    bound Record's, of which a file is a whole day of the House, some 30 MB, in which the reports
    are a few pages. The newest day is the first of each. A day of the daily Record of which no
    file is a PDF has that of its whole issue.
    """
    files: set[File] = set()
    for day, *hrefs in results.select("printed", "pdf_href", "txt_href").iter_rows():
        files |= {File(day, href.rpartition("/")[2], f"{CLERK}/{href}") for href in hrefs if href}
    for day, package, *names in (
        sections.filter(
            (pl.col("search") == "daily")
            | pl.col("title").str.starts_with("House of Representatives: ")
        )
        .select("printed", "package_id", "html_file", "pdf_file")
        .iter_rows()
    ):
        files |= {
            File(day, name.rpartition("/")[2], f"{RECORD}/{package}/{name}")
            for name in names
            if name
        }
    pictured: set[date] = {f.printed for f in files if f.name.endswith(".pdf")}
    for day, package in sections.filter(search="daily").select("printed", "package_id").iter_rows():
        if day not in pictured:  # the issue is the only PDF that has the reports
            files.add(File(day, f"{package}.pdf", f"{RECORD}/{package}/pdf/{package}.pdf"))
    days: set[str] = {f"{f.printed}"[:size] for f in files for size in (4, 10)}
    if strays := {*wanted} - days:
        raise ValueError(f"neither publisher's list has a report of {', '.join(sorted(strays))}")
    return sorted(
        (f for f in files if not wanted or {f"{f.printed}", f"{f.printed.year}"} & {*wanted}),
        key=lambda f: (_group(f), -f.printed.toordinal(), f.name),
    )


def _group(file: File) -> tuple[int, bool]:
    """Its publisher's place in the order of ``chosen``, and whether it is a PDF."""
    place: int = 0 if file.name.startswith("CREC-") else 2 if file.name.startswith("GPO-") else 1
    return place, file.name.endswith(".pdf")


def due(
    run: Run, mode: Mode, files: list[File], held: Mapping[str, Held], cached: frozenset[str]
) -> Iterator[File]:
    """Those of ``files`` to read: what the run has ``cached``, the lake lacks or the source moved.

    ``if-changed`` leaves alone a file the lake holds; else its ``Last-Modified`` is asked for, and
    it is due where that is not the one held. ``unchanged.txt`` keeps the answers by which a file
    is not, so that a resumed run does not ask again.
    """
    notes: Path = run.dir("house.foreign_travel") / "unchanged.txt"
    known: frozenset[str] = frozenset(notes.read_text().split() if notes.exists() else ())
    # a file of its own to append to: a replay's cache is made of hard links to the run's
    part: Path = notes.with_suffix(".part")
    part.write_text("".join(f"{name}\n" for name in sorted(known)))
    part.replace(notes)
    with notes.open("a") as kept:
        for file in files:
            if file.name in held and file.name not in cached:
                if mode == "if-changed" or file.name in known:
                    continue
                resp: niquests.Response = ask("HEAD", file.url)
                if resp.status_code != 200:
                    logger.warning(f"{file.url}: gone; the lake keeps what it holds")
                if (
                    resp.status_code != 200
                    or parsedate_to_datetime(resp.headers["Last-Modified"]) == held[file.name].as_at
                ):
                    print(file.name, file=kept, flush=True)
                    continue
            yield file


def land_texts(run: Run, mode: Mode, texts: list[File]) -> list[Landed]:
    """Download the texts that are due and land those whose bytes are new, ``TEXTS_TOGETHER``."""
    into: Path = run.dir("house.foreign_travel") / "texts"
    into.mkdir(exist_ok=True)
    columns: str = f"select filename, sha256, {AS_AT_DATE}, {SOURCED_AT} from"
    with open_lake() as con:
        have: dict[str, Held] = {
            name: Held(sha256, as_at)
            for name, sha256, as_at, _ in pl.DataFrame(
                con.sql(f"{columns} {current(TEXTS)}")
            ).iter_rows()
        }
        ours: frozenset[str] = frozenset(  # a later run may have landed other bytes since
            name
            for name, _, _, sourced_at in pl.DataFrame(con.sql(f"{columns} {TEXTS}")).iter_rows()
            if sourced_at == run.sourced_at
        )
    cached: frozenset[str] = frozenset(p.name.rpartition("_")[0] for p in into.glob("*.gz"))

    def changed() -> Iterator[tuple[str, str, str, str, int, str, str, date, datetime]]:
        for file in due(run, mode, texts, have, cached):
            media_type: str = _MEDIA[file.name.rpartition(".")[2]]
            if not (copies := _kept(into, file.name)):
                resp: niquests.Response = ask("GET", file.url)
                if resp.status_code != 200:
                    logger.warning(f"{file.url}: not there, though it is listed")
                    continue
                sent: str = (resp.headers.get("Content-Type") or "").partition(";")[0]
                if sent != media_type:
                    raise ValueError(f"{file.url}: {sent!r}, not the {media_type} of a report")
                copies = [_keep(resp, into, file.name)]
            body: bytes = gzip.decompress(copies[-1].path.read_bytes())
            sha256: str = hashlib.sha256(body).hexdigest()
            if file.name in ours or ((held := have.get(file.name)) and held.sha256 == sha256):
                continue
            try:
                encoding, content = "utf-8", body.decode()
            except UnicodeDecodeError:
                encoding, content = "cp1252", body.decode("cp1252")
            of: tuple[str, str, str, str, int, str] = (
                *(file.name, file.url, media_type),
                *(encoding, len(body), sha256),
            )
            yield (*of, content, file.printed, copies[-1].as_at)

    done: int = 0
    for rows in batched(changed(), TEXTS_TOGETHER, strict=False):
        frame: pl.LazyFrame = stamp(
            pl.LazyFrame(rows, _TEXT_ROWS, orient="row"),
            effective_date=pl.col("printed"),
            as_at=pl.col("as_at"),
            sourced_at=run.sourced_at,
        ).drop("printed", "as_at")
        with open_lake("write") as con, transaction(con):
            claim(con, TEXTS, run.sourced_at, filename=tuple(name for name, *_ in rows))
            done += insert(con, TEXTS, frame, len(rows)).rows
        logger.info(f"{TEXTS}: {done:,} landed")
    return [Landed(TEXTS, done)] if done else []


def scrape(wanted: tuple[str, ...], run: Run, mode: Mode) -> list[Landed]:
    """Land the lists, then the files they name in the order of ``chosen``: of ``wanted``, or all.

    ``run.txt`` keeps the arguments the run began with: resumed with others it would ask for what it
    had left out and land it under its old ``dd_sourced_at``, so that is a ``ValueError``.
    """
    into: Path = run.dir("house.foreign_travel")
    began: Path = into / "run.txt"
    arguments: str = " ".join([f"--{mode}", "house", "foreign_travel", *sorted({*wanted})])
    if not began.exists():
        part: Path = into / "run.part"
        part.write_text(arguments)
        part.replace(began)
    if (was := began.read_text()) != arguments:
        raise ValueError(f"{into} was begun, and is resumed only, by: just scrape {was} --resume")
    with open_lake() as con:
        lakes.require(con, "lake.raw.house.foreign_travel")
    results, sections, done = land_lists(run, mode)
    for (_, is_pdf), group in groupby(chosen(results, sections, wanted), _group):
        files: list[File] = [*group]
        if not is_pdf:
            done += land_texts(run, mode, files)
            continue
        held: dict[str, Held] = held_documents("house.foreign_travel")
        cached: frozenset[str] = frozenset(
            path.name.rpartition("_")[0].removesuffix(".pdf")
            for path in (into / "documents").glob("*.gz")
        )
        documents: Iterator[Document] = (
            Document(file.name, file.url, file.printed)
            for file in due(run, mode, files, held, cached)
        )
        done += land_documents(run, "house.foreign_travel", documents, SESSION)
    return done


def _checked(token: str) -> date:
    """The day, or the first of the year, that ``token`` names, else a ``ValueError``."""
    if re.fullmatch(r"\d{4}", token):
        return date(int(token), 1, 1)
    if re.fullmatch(r"\d{4}-\d\d-\d\d", token):
        return date.fromisoformat(token)
    raise ValueError(f"{token!r} is neither a year nor a day")


def tasks(subset: tuple[str, ...]) -> list[Task]:
    """One: the lists and the files chosen are one run."""
    return [Task("", partial(scrape, subset))]


DATASET: Final = Dataset(
    "official foreign travel of the House as the Congressional Record prints it: the Clerk's list "
    "and files from 1994 and the Record's own from 1959, new ones only with --if-changed (about "
    "1,900 files and 270 scans of 30 MB, 6 h; --from-scratch asks of each file held whether it "
    "changed, 3 h)",
    tasks,
    Subset(
        "years (2025) or days (2025-01-15) of the Record, whose files to land; those before 1994 "
        "are scans of whole days",
        _checked,
    ),
    resumes=True,
    stops=True,
    clean=True,
)
