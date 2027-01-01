"""The House's reports of official foreign travel into ``lake.raw.house.foreign_travel``.

The Congressional Record prints them, every few weeks. The Clerk offers each day's reports as a
text and a PDF behind a form of years and quarters (``read_page``), from 1994, with days missing and
some texts cut short. govinfo has the Record itself, whose sections are found by search
(``read_sections``). So a run takes both lists, then every file either of them names.
See ``docs/sourcing/house/FTR_foreign_travel_reports.md``.
"""

import gzip
import hashlib
import importlib.metadata
import io
import os
import re
import time
from collections.abc import Iterator, Mapping
from datetime import UTC, date, datetime
from email.utils import parsedate_to_datetime
from functools import partial
from html import unescape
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
from duckdata import AS_AT_DATE, EFFECTIVE_DATE, LINEAGE, SOURCED_AT, claim, current, open_lake
from duckdata.registry import table

CLERK: Final = "https://disclosures-clerk.house.gov"
RECORD: Final = "https://www.govinfo.gov/content/pkg"
"""Where the files of the Congressional Record are; they need no key."""
SEARCH_API: Final = "https://api.govinfo.gov/search"
PAUSES: Final[Mapping[str, float]] = {"disclosures-clerk.house.gov": 8.0}
"""Seconds from the start of one request to a host to the next, 1 where it is not named. The Clerk
states no limit; this is a share of the request a second the site is known to bear, as other
datasets are scraped from it at the same time."""
PATIENCE: Final = 600.0
"""Seconds: a longer ``Retry-After`` is a refusal. govinfo's is hours once a day's quota is used."""
PASSES: Final = 3
"""At most this many times the newest quarters are asked for again until none has moved."""
PAGE_SIZE: Final = 1000
"""Sections a page of a govinfo search, its most."""

type Search = Literal["title", "text", "bound"]
QUERIES: Final[Mapping[Search, str]] = {
    "title": 'collection:CREC AND title:"EXPENDITURE REPORTS CONCERNING OFFICIAL FOREIGN TRAVEL"',
    "text": 'collection:CREC AND "Official Foreign Travel" AND ("expended between" OR '
    '"foreign currencies")',
    "bound": '(collection:CREC OR collection:CRECB) AND "Official Foreign Travel" AND '
    '"foreign currencies" AND publishdate:range(,1995-12-31)',
}
"""What is asked of govinfo. ``text`` finds the reports printed under another heading, such as those
of 1994 and 1995, and misses one that ``title`` finds; ``bound`` is for the years before 1994, which
only the bound edition has."""

SEARCHES: Final = table("raw", "house.foreign_travel", "searches")
RESULTS: Final = table("raw", "house.foreign_travel", "search_results")
SECTIONS: Final = table("raw", "house.foreign_travel", "record_sections")
TEXTS: Final = table("raw", "house.foreign_travel", "report_texts")

_FIELDS: Final[Mapping[str, str]] = {
    "title": "title",
    "packageId": "package_id",
    "granuleId": "granule_id",
    "collectionCode": "collection_code",
    "governmentAuthor": "government_author",
    "dateIssued": "date_issued",
    "dateIngested": "date_ingested",
    "lastModified": "last_modified",
    "txtLink": "txt_link",
    "pdfLink": "pdf_link",
    "modsLink": "mods_link",
    "premisLink": "premis_link",
    "zipLink": "zip_link",
    "resultLink": "result_link",
    "relatedLink": "related_link",
}
"""The raw column of each field of a section found, those inside its ``download`` included. The last
is dropped: it has always been null, and a section where it is not is refused."""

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
    record_sections: pl.DataFrame | None
    """``None`` where govinfo would answer no more today: the lake's are then the current ones."""


def _paced(req: niquests.PreparedRequest | niquests.Response) -> None:
    """Wait until the host's pause after the last request to it began, whichever thread sent it.

    The first waits a whole pause: a run just killed may have asked a moment ago.
    """
    host: str = urlsplit(req.url or "").hostname or ""
    with _TURN:
        last: float = _LAST.setdefault(host, time.monotonic())
        time.sleep(max(0.0, last + PAUSES.get(host, 1.0) - time.monotonic()))
        _LAST[host] = time.monotonic()


SESSION: Final = niquests.Session(
    headers={"User-Agent": f"dd-scrape/{importlib.metadata.version('dd-scrape')}"},
    timeout=120.0,
    hooks={"pre_request": [_paced, lambda req: logger.info(f"{req.method} {req.url}")]},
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
        headers={"X-Api-Key": os.environ.get("GOVINFO_API_KEY", "DEMO_KEY")} if json else {},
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


def read_sections(search: Search, files: list[RawFile]) -> pl.DataFrame:
    """The sections one search of govinfo found, over all its pages.

    ``ValueError`` unless every page states the same count, the sections are as many, and each has
    the fields known and no others. ``printed`` is the day a section's title names, as those of the
    bound edition do, which are otherwise dated by their volume's last day; else the day of issue.
    """
    pages: list[pl.DataFrame] = []
    counts: set[int] = set()
    for file in files:
        page: pl.DataFrame = pl.read_json(
            io.BytesIO(gzip.decompress(file.path.read_bytes())), infer_schema_length=None
        )
        if sorted(page.columns) != ["count", "offsetMark", "results"]:
            raise ValueError(f"{file.path.name} holds {page.columns}")
        counts.add(page["count"].item())
        pages.append(
            page.select(pl.col("results").explode())
            .unnest("results")
            .unnest("download")
            .with_columns(as_at=pl.lit(file.as_at, pl.Datetime("us", "UTC")))
        )
    found: pl.DataFrame = pl.concat(pages, how="vertical_relaxed")
    if counts != {len(found)} or {*found.columns} - {"as_at"} != {*_FIELDS}:
        raise ValueError(f"{search}: {len(found)} sections of {counts}, {found.columns}")
    found = (
        found.rename(_FIELDS)
        .with_columns(
            pl.col("date_issued", "date_ingested").str.to_date("%Y-%m-%d"),
            pl.col("last_modified")
            .str.to_datetime("%Y-%m-%dT%H:%M:%SZ", time_unit="us")
            .dt.replace_time_zone("UTC"),
            search=pl.lit(search),
        )
        .with_columns(
            printed=pl.col("title")
            .str.extract(r"(?:^|: )([A-Z][a-z]+ \d{1,2}, \d{4})$")
            .str.to_date("%B %d, %Y", strict=False)
            .fill_null(pl.col("date_issued"))
        )
    )
    if not found["related_link"].is_null().all() or not found["package_id"].len():
        raise ValueError(f"{search}: no section, or one with a related link")
    return found.select(
        "search",
        *(c for c in _FIELDS.values() if c != "related_link"),
        "printed",
        "as_at",
    ).sort("search", "date_issued", "package_id", "granule_id", nulls_last=False)


def searched(into: Path) -> list[RawFile]:
    """Every page of every search of govinfo, from ``into`` or else asked for."""
    files: list[RawFile] = []
    for search, query in QUERIES.items():
        mark, held, count = "*", 0, 1
        while held < count:
            stem: str = f"record_{search}_{held // PAGE_SIZE + 1}"
            asked: dict[str, object] = {
                "query": query,
                "pageSize": f"{PAGE_SIZE}",
                "offsetMark": mark,
                "sorts": [{"field": "publishdate", "sortOrder": "ASC"}],
                "historical": True,
                "resultLevel": "default",
            }
            files.append(
                (_kept(into, stem) or [_keep(ask("POST", SEARCH_API, json=asked), into, stem)])[-1]
            )
            page: pl.DataFrame = pl.read_json(
                io.BytesIO(gzip.decompress(files[-1].path.read_bytes())), infer_schema_length=None
            )
            mark, count = page["offsetMark"].item(), page["count"].item()
            if not (here := page["results"].list.len().item()):
                raise ValueError(f"{stem}: no section, where the search counts {count}")
            held += here
    return files


def fetched(run: Run) -> Lists:
    """Both publishers' lists, each of one state of its site.

    The Clerk's pages are read oldest quarter first, which takes a while at ``PAUSES``, and reports
    join the newest. So the form and the quarters of its two newest years are then asked for again,
    until they read as they did. ``listed.txt`` names the copies that count in the end, and a
    resumed run reads them and asks for nothing.

    Where govinfo will search no more today, the lake's sections stand, if it holds any.
    """
    into: Path = run.dir("house.foreign_travel")
    settled: Path = into / "listed.txt"

    def form() -> RawFile:
        return _keep(ask("GET", f"{CLERK}/ForeignTravel/ViewReport"), into, "form")

    def search(year: str, quarter: str) -> RawFile:
        criteria: dict[str, str] = {"Year": year, "Quarter": quarter}
        resp: niquests.Response = ask(
            "POST", f"{CLERK}/ForeignTravel/ViewSearchResult", form=criteria
        )
        return _keep(resp, into, f"search_{year}{quarter}")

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
        try:
            record: list[RawFile] = searched(into)
        except niquests.exceptions.HTTPError as e:
            with open_lake() as con:
                held: bool = bool(con.execute(f"from {SECTIONS} limit 1").fetchall())
            if not held or e.response is None or e.response.status_code != 429:
                raise
            logger.warning(f"{e}: the sections are those the lake holds; GOVINFO_API_KEY has more")
            record = []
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
    found: dict[Search, list[RawFile]] = {
        search: [f for stem, f in listed.items() if stem.startswith(f"record_{search}_")]
        for search in QUERIES
    }
    return {
        "searches": searches,
        "search_results": results,
        "record_sections": pl.concat(read_sections(*of) for of in found.items())
        if all(found.values())
        else None,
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
    sections: pl.DataFrame | None = lists["record_sections"]
    now: dict[str, pl.DataFrame] = {SEARCHES: lists["searches"], RESULTS: results}
    columns: str = f"* exclude ({', '.join(LINEAGE)})"
    with open_lake() as con:
        if sections is None:
            sections = pl.DataFrame(
                con.sql(f"select {columns}, {EFFECTIVE_DATE} as printed from {current(SECTIONS)}")  # noqa: S608
            )
        else:
            now[SECTIONS] = sections
        if mode == "if-changed":
            for name, rows in [*now.items()]:
                sent: pl.DataFrame = rows.drop("printed", "as_at")
                was = pl.DataFrame(con.sql(f"select {columns} from {current(name)}"))  # noqa: S608
                if was.sort(was.columns).equals(sent.sort(sent.columns)):
                    del now[name]
    daily: pl.DataFrame = sections.filter(collection_code="CREC")
    clerk, record = {*results["printed"]}, {*daily["printed"]}
    logger.info(
        f"the Clerk lists reports of {len(clerk):,} days, the daily Record has "
        f"{daily['granule_id'].n_unique():,} sections of {len(record):,}; only the Clerk: "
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


def chosen(
    results: pl.DataFrame, sections: pl.DataFrame, wanted: tuple[str, ...]
) -> tuple[list[File], list[File]]:
    """The texts and the PDFs of the days ``wanted``, or of all, by day.

    A section of the bound Record is a day of the House, a scan of some 30 MB in which the reports
    are a few pages: it is taken only for a year or a day asked for by name.
    """
    texts: set[File] = set()
    pdfs: set[File] = set()
    for day, pdf, txt in results.select("printed", "pdf_href", "txt_href").iter_rows():
        if txt:
            texts.add(File(day, txt.rpartition("/")[2], f"{CLERK}/{txt}"))
        if pdf:
            pdfs.add(File(day, pdf.rpartition("/")[2], f"{CLERK}/{pdf}"))
    for day, package, granule, txt, pdf in (
        sections.filter(
            (pl.col("collection_code") == "CREC")
            | (pl.lit(bool(wanted)) & pl.col("title").str.starts_with("House of Representatives: "))
        )
        .select("printed", "package_id", "granule_id", "txt_link", "pdf_link")
        .iter_rows()
    ):
        if txt:
            texts.add(File(day, f"{granule}.htm", f"{RECORD}/{package}/html/{granule}.htm"))
        if pdf:
            pdfs.add(File(day, f"{granule}.pdf", f"{RECORD}/{package}/pdf/{granule}.pdf"))
    days: set[str] = {f"{f.printed}"[:size] for f in texts | pdfs for size in (4, 10)}
    if strays := {*wanted} - days:
        raise ValueError(f"no report was printed in {', '.join(sorted(strays))}")

    def of(files: set[File]) -> list[File]:
        return sorted(
            f for f in files if not wanted or {f"{f.printed}", f"{f.printed.year}"} & {*wanted}
        )

    return of(texts), of(pdfs)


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
    """Download the texts that are due, then land those whose bytes are new, in one transaction."""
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
    rows: list[tuple[str, str, str, str, int, str, str, date, datetime]] = []
    cached: frozenset[str] = frozenset(p.name.rpartition("_")[0] for p in into.glob("*.gz"))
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
        rows.append((*of, content, file.printed, copies[-1].as_at))
    if not rows:
        return []
    frame: pl.LazyFrame = stamp(
        pl.LazyFrame(rows, _TEXT_ROWS, orient="row"),
        effective_date=pl.col("printed"),
        as_at=pl.col("as_at"),
        sourced_at=run.sourced_at,
    ).drop("printed", "as_at")
    with open_lake("write") as con, transaction(con):
        claim(con, TEXTS, run.sourced_at, filename=tuple(name for name, *_ in rows))
        return [insert(con, TEXTS, frame, len(rows))]


def scrape(wanted: tuple[str, ...], run: Run, mode: Mode) -> list[Landed]:
    """Land the lists, then the texts and then the PDFs they name: of the days ``wanted``, or all.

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
    texts, pdfs = chosen(results, sections, wanted)
    done += land_texts(run, mode, texts)
    held: dict[str, Held] = held_documents("house.foreign_travel")
    cached: frozenset[str] = frozenset(
        p.name.rpartition("_")[0].removesuffix(".pdf") for p in (into / "documents").glob("*.gz")
    )
    documents: Iterator[Document] = (
        Document(file.name, file.url, file.printed) for file in due(run, mode, pdfs, held, cached)
    )
    return done + land_documents(run, "house.foreign_travel", documents, SESSION)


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
    "and files from 1994 and the Record's own, new ones only with --if-changed (about 1,900 files, "
    "3 h; --from-scratch asks of each file held whether it changed, as long again)",
    tasks,
    Subset(
        "years (2025) or days (2025-01-15) of the Record, whose files to land; those before 1994 "
        "are scans of whole days, 5 GB in all, landed only when named",
        _checked,
    ),
    resumes=True,
    stops=True,
    clean=False,
)
