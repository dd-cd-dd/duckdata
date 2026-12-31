"""The House's gift travel filings into ``lake.raw.house.gift_travel``: the index and the PDFs.

The Clerk publishes an index file a year, rebuilt every night, a search page that lists the same
filings and alone says where each one's PDF is, and the PDFs. The files and the search are read as
one snapshot (``fetched``) and land together; then the PDFs, oldest first, since the Clerk takes a
filing down six years after it was received.
See ``docs/sourcing/house/GTF_gift_travel_filings.md``.
"""

import gzip
import importlib.metadata
import io
import os
import re
import time
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter
from collections.abc import Iterator, Mapping
from datetime import UTC, datetime
from email.utils import format_datetime, parsedate_to_datetime
from functools import partial
from html import unescape
from pathlib import Path
from threading import Lock
from typing import Final, Literal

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

from dd_flock.staging import transaction
from dd_scrape._documents import Document, held_documents, land_documents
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
from duckdata import LINEAGE, claim, current, open_lake
from duckdata.registry import table

SITE: Final = "https://disclosures-clerk.house.gov"
INDEX: Final = table("raw", "house.gift_travel", "yearly_index")
SEARCH: Final = table("raw", "house.gift_travel", "search_results")
CONTACT: Final = os.environ.get("DD_SCRAPE_CONTACT", "")
"""Appended to the User-Agent when set; no default address."""
PAUSE: Final = 2.5
"""Seconds from the start of one request to the next. The Clerk states no limit; this is a share of
the request a second it is known to bear, as other datasets are scraped from the same site."""
WORKERS: Final = 2
"""Threads that download PDFs, so that a slow one does not hold up the pace, which they share."""
PASSES: Final = 3
"""At most this many rounds over the yearly files until none has moved."""
GAP: Final = 20
"""At most this many filings of one year may be in the yearly files and not in the search, or the
other way round (``land_index`` says of which years). On 2026-12-31 it was 1 in each of three."""

FIELDS: Final[Mapping[str, str]] = {
    "DocID": "doc_id",
    "FilerName": "filer_name",
    "MemberName": "member_name",
    "State": "state",
    "District": "district",
    "Year": "year",
    "Destination": "destination",
    "FilingType": "filing_type",
    "DepartureDate": "departure_date",
    "ReturnDate": "return_date",
    "TravelSponsor": "travel_sponsor",
}
"""The raw column of each field of a yearly file, in its order: a file with others is refused."""
INDEX_ROWS: Final = pl.Schema(
    {
        "filename": pl.String(),
        "row_no": pl.Int32(),
        **dict.fromkeys(FIELDS.values(), pl.String()),
    }
)
SEARCH_ROWS: Final = pl.Schema(
    {
        "doc_id": pl.String(),
        "pdf_path": pl.String(),
        "member_name": pl.String(),
        "is_amendment": pl.Boolean(),
        "filer_name": pl.String(),
        "destinations": pl.List(pl.String()),
        "travel_dates": pl.String(),
        "travel_dates_sort": pl.String(),
        "sponsor": pl.String(),
    }
)

_PAGE: Final = re.compile(
    r'<div class="dataTables_wrapper[^>]*>\s*<h2>\s*Search Results\s*</h2>\s*<table[^>]*>\s*'
    r'<caption class="sr-only">Gift Travel Filings</caption>\s*<thead>\s*<tr>\s*'
    r"<th>Member Name</th>\s*<th>Filer Name</th>\s*<th>Destination</th>\s*<th>Travel Dates</th>\s*"
    r"<th>Sponsor</th>\s*</tr>\s*</thead>\s*<tbody>(.*)</tbody>\s*</table>\s*</div>\s*",
    re.DOTALL,
)
"""The whole search result: one cut short does not match."""
_ROW: Final = re.compile(
    r'\s*<tr>\s*<td data-label="Member Name">\s*'
    r'<a href="(?P<path>gtimages/(?:ST|MT)/\d{4}/(?P<id>\d{9})\.pdf)" target="_blank">\s*'
    r"(?P<member>[^<\n]+)\n(?P<amendment>\(Amendment\))?\s*</a>\s*</td>\s*"
    r'<td data-label="Filter Name">(?P<filer>[^<]*)</td>\s*'
    r'<td data-label="Destination"> *\n(?P<destinations>(?:[^<]* <br />\n)*) *</td>\s*'
    r'<td data-label="Travel Dates" data-sort="(?P<sort>\d{4}/\d\d/\d\d)">'
    r"(?P<dates>\d\d/\d\d/\d{4} - \d\d/\d\d/\d{4})</td>\s*"
    r'<td data-label="Sponsor">(?P<sponsor>[^<]*)</td>\s*</tr>\s*'
)
_TURN: Final = Lock()
_LAST: Final[list[float]] = []
"""When the last request began, by ``time.monotonic``; empty before the first."""


def _paced(_: niquests.PreparedRequest | niquests.Response) -> None:
    """Wait until ``PAUSE`` after the last request began, whichever thread sent it."""
    with _TURN:
        if _LAST:
            time.sleep(max(0.0, _LAST[0] + PAUSE - time.monotonic()))
        _LAST[:] = [time.monotonic()]


SESSION: Final = niquests.Session(
    headers={
        "User-Agent": f"dd-scrape/{importlib.metadata.version('dd-scrape')}"
        + (f" ({CONTACT})" if CONTACT else "")
    },
    timeout=180.0,  # the search takes over half a minute to begin its answer
    hooks={"pre_request": [_paced, lambda req: logger.info(f"{req.method} {req.url}")]},
)
"""Without ``retries``, which would not wait their turn: ``ask`` and ``land_documents`` repeat."""


def _transient(e: BaseException) -> bool:
    """Worth asking for again: a cut or dropped connection, a 408, a 429 or a 5xx."""
    if isinstance(e, niquests.exceptions.HTTPError) and e.response is not None:
        status: int = e.response.status_code or 0
        return status in (408, 429) or status >= 500
    return isinstance(
        e,
        (
            niquests.exceptions.ChunkedEncodingError,
            niquests.exceptions.ConnectionError,
            niquests.exceptions.Timeout,
        ),
    )


def _after(e: BaseException) -> float:
    """The seconds a ``Retry-After`` asks for, 0 where there is none."""
    if isinstance(e, niquests.exceptions.HTTPError) and e.response is not None:
        after: str = e.response.headers.get("Retry-After") or ""
        return float(after) if after.isdigit() else 0.0
    return 0.0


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
    method: Literal["GET", "HEAD", "POST"], path: str, *, since: datetime | None = None
) -> niquests.Response:
    """The answer to ``path`` of the site, read whole; ``since`` lets it be a 304.

    A 404 or a 410 is for the caller to judge; any other status that is no success raises, as does
    a redirect, which leads to no file of the Clerk's.
    """
    resp: niquests.Response = SESSION.request(
        method,
        f"{SITE}/{path}",
        headers={"If-Modified-Since": format_datetime(since, usegmt=True)} if since else {},
        data=b"" if method == "POST" else None,  # a POST of no length is a 411
        allow_redirects=False,
    )
    if resp.status_code in (404, 410):
        return resp
    resp.raise_for_status()
    if resp.status_code != 200 and not (since and resp.status_code == 304):
        raise ValueError(f"{resp.url}: HTTP {resp.status_code}")
    return resp


def fetched(run: Run) -> tuple[dict[str, RawFile], RawFile]:
    """The yearly files, by name, and the search result, all of one state of the site.

    The Clerk rebuilds the files once a night, while the search is read live. So after the search
    the list of years is read again and each file asked for if modified since: where any has moved
    it is taken anew and the search with it, until a round finds nothing new. ``snapshot.txt`` then
    names the files of that state, and a resumed run reads them and asks for nothing.
    """
    into: Path = run.dir("house.gift_travel")
    settled: Path = into / "snapshot.txt"

    def held(name: str) -> RawFile:
        stamped: str = name.partition(".")[0].rpartition("_")[2]
        return RawFile(into / name, datetime.strptime(stamped, RUN_STAMP).replace(tzinfo=UTC))

    def keep(resp: niquests.Response, stem: str, header: Literal["Date", "Last-Modified"]) -> str:
        if resp.status_code != 200 or not resp.content:
            raise ValueError(f"{resp.url}: HTTP {resp.status_code}, {len(resp.content or b'')} B")
        as_at: datetime = parsedate_to_datetime(resp.headers[header]).astimezone(UTC)
        name: str = f"{stem}_{as_at:{RUN_STAMP}}.gz"
        part: Path = into / f"{name}.part"
        part.write_bytes(gzip.compress(resp.content, 1, mtime=int(as_at.timestamp())))
        part.replace(into / name)
        return name

    if not settled.exists():
        years: dict[str, str] = {}
        search: str = ""
        for _ in range(PASSES):
            page: niquests.Response = ask("GET", "GiftTravelFilings/ViewReport")
            keep(page, "years", "Date")
            links: list[str] = re.findall(r'href="/public_disc/gift-pdfs/([^"]*)"', page.text or "")
            if not links or not all(re.fullmatch(r"\d{4}Travel\.zip", link) for link in links):
                raise ValueError(f"{page.url} links {links}, not a file a year")
            before: dict[str, str] = years
            years = {}
            for link in sorted(set(links)):
                since: datetime | None = held(before[link]).as_at if link in before else None
                resp: niquests.Response = ask("GET", f"public_disc/gift-pdfs/{link}", since=since)
                years[link] = (
                    before[link]
                    if resp.status_code == 304
                    else keep(resp, link.removesuffix(".zip"), "Last-Modified")
                )
            if search and years == before:
                break
            search = keep(ask("POST", "GiftTravelFilings/ViewSearchResult"), "search", "Date")
        else:
            raise ValueError(f"{SITE}: the yearly files moved in each of {PASSES} rounds")
        part: Path = into / "snapshot.part"
        part.write_text("\n".join([*years.values(), search]))
        part.replace(settled)
    *files, search = settled.read_text().splitlines()
    return {f"{name.partition('_')[0]}.zip": held(name) for name in files}, held(search)


def _due(returned: str, as_at: datetime) -> pl.Expr:
    """``dd_effective_date``: the day a filing is due, 15 days after the trip ended (Rule XXV).

    ``returned`` names a column of ``M/D/YYYY``. A withdrawn filing has none left: the day of the
    file.
    """
    return (
        pl.when(pl.col(returned) != "")
        .then(pl.col(returned))
        .str.to_date("%m/%d/%Y")
        .dt.offset_by("15d")
        .fill_null(pl.lit(as_at.date()))
    )


def read_index(filename: str, file: RawFile) -> pl.DataFrame:
    """The rows of one yearly zip, every field as sent, and ``due``.

    They are the XML's. The TXT holds the same, so a zip whose two files differ is refused, and
    so is any element, field or date other than those known.
    """
    stem: str = filename.removesuffix(".zip")
    with gzip.open(file.path) as sent, zipfile.ZipFile(io.BytesIO(sent.read())) as unzipped:
        if sorted(unzipped.namelist()) != [f"{stem}.txt", f"{stem}.xml"]:
            raise ValueError(f"{filename} holds {unzipped.namelist()}")
        root: ET.Element = ET.fromstring(unzipped.read(f"{stem}.xml"))
        text: str = unzipped.read(f"{stem}.txt").decode("utf-8-sig")
    if (
        root.tag != "GiftTravel"
        or {row.tag for row in root} != {"Travel"}
        or {tuple(cell.tag for cell in row) for row in root} != {tuple(FIELDS)}
        or any(cell.attrib or len(cell) for row in root for cell in row)
    ):
        raise ValueError(f"{filename}: its XML is not rows of {', '.join(FIELDS)}")
    cells: list[list[str]] = [[cell.text or "" for cell in row] for row in root]
    # a sponsor may hold a line feed of its own: only CR LF ends a line
    if [line.split("\t") for line in text.split("\r\n")] != [[*FIELDS], *cells, [""]]:
        raise ValueError(f"{filename}: its TXT and its XML differ")
    rows = pl.DataFrame(
        [(filename, row_no, *row) for row_no, row in enumerate(cells, 1)], INDEX_ROWS, orient="row"
    )
    if strays := rows.filter(
        ~pl.col("doc_id").str.contains(r"^\d{9}$")
        | ~pl.col("year").str.contains(r"^\d{4}$")
        | ~pl.col("filing_type").is_in(["Original", "Amendment"])
    ).rows():
        raise ValueError(f"{filename}: rows not as known, {strays[:3]}")
    return rows.with_columns(due=_due("return_date", file.as_at))


def read_search(file: RawFile) -> pl.DataFrame:
    """The rows of the search result, every text as sent, and ``due``.

    They are sorted by ``doc_id``, since the page gives the same rows in another order each time.
    The page is read whole, from its headings to its end: markup of any other shape, so a page cut
    short or a mark beside a name other than ``(Amendment)``, is a ``ValueError``.
    """
    with gzip.open(file.path) as sent:
        page: str = sent.read().decode().replace("\r\n", "\n")
    if not (table_of := _PAGE.fullmatch(page.strip())):
        raise ValueError(f"{file.path.name}: not a search result of the five columns known")
    body: str = table_of[1].rstrip()
    rows: list[tuple[str, str, str, bool, str, list[str], str, str, str]] = []
    at: int = 0
    while at < len(body):
        if not (row := _ROW.match(body, at)):
            raise ValueError(f"{file.path.name}: row {len(rows) + 1} is {body[at : at + 900]!r}")
        rows.append(
            (
                row["id"],
                row["path"],
                unescape(row["member"]),
                row["amendment"] is not None,
                unescape(row["filer"]),
                [unescape(place) for place in row["destinations"].split(" <br />\n")[:-1]],
                row["dates"],
                row["sort"],
                unescape(row["sponsor"]),
            )
        )
        at = row.end()
    frame = pl.DataFrame(sorted(rows), SEARCH_ROWS, orient="row")
    if frame.is_empty() or frame["doc_id"].n_unique() != frame.height:
        raise ValueError(f"{file.path.name}: {frame.height} rows, a filing each but for repeats")
    return (
        frame.with_columns(returned=pl.col("travel_dates").str.tail(10))
        .with_columns(due=_due("returned", file.as_at))
        .drop("returned")
    )


def land_index(run: Run, mode: Mode, wanted: tuple[str, ...]) -> tuple[pl.DataFrame, list[Landed]]:
    """The search result, and the landings of it and of the yearly files, in one transaction.

    ``if-changed`` leaves out each file, and the search, whose rows are those the lake has as
    current: most files are rebuilt every night with the same rows. PDFs may then land under a
    ``dd_sourced_at`` that no search has: the search landed last is the one this run read.

    Nothing states how many filings there are, so the two are checked against each other, a year at
    a time, withdrawn filings aside. ``ValueError``, nothing landed, where a year's differ by more
    than ``GAP``, or the search lacks one of ``wanted``. Two differences may be of any size, and
    are only logged: the search may lack filings of its oldest year and before, which the Clerk is
    taking down, and may be ahead of the files in the newest, since it is live.
    """
    files, result = fetched(run)
    index: dict[str, pl.DataFrame] = {name: read_index(name, file) for name, file in files.items()}
    search: pl.DataFrame = read_search(result)
    listed: dict[str, str] = {
        doc_id: path.split("/")[2]
        for doc_id, path in search.select("doc_id", "pdf_path").iter_rows()
    }
    indexed: dict[str, str] = {}
    withdrawn: set[str] = set()
    for rows in index.values():
        for doc_id, year, returned in rows.select("doc_id", "year", "return_date").iter_rows():
            indexed[doc_id] = year
            if not returned:
                withdrawn.add(doc_id)
    logger.info(
        f"{len(indexed):,} filings in {len(index)} yearly files, {len(withdrawn):,} of them "
        f"withdrawn; {len(listed):,} in the search"
    )
    oldest, newest = min(listed.values()), max(indexed.values())
    for what, lacks, before in (
        ("search", {i: indexed[i] for i in indexed.keys() - listed.keys() - withdrawn}, "9999"),
        ("yearly files", {i: listed[i] for i in listed.keys() - indexed.keys()}, newest),
    ):
        if not lacks:
            continue
        logger.warning(f"not in the {what}: {', '.join(sorted(lacks))}")
        if wide := {
            year: count
            for year, count in sorted(Counter(lacks.values()).items())
            if count > GAP and oldest < year < before
        }:
            raise ValueError(f"filings by year not in the {what}, {wide}: cut short, or cleared")
    if strays := {*wanted} - listed.keys() - {*listed.values()}:
        raise ValueError(f"the search lists no filing of {', '.join(sorted(strays))}")
    if landed(SEARCH, run) or landed(INDEX, run):
        return search, []
    same: bool = False
    if mode == "if-changed":
        with open_lake() as con:
            kept: dict[str, pl.DataFrame] = {
                name: pl.DataFrame(
                    con.sql(f"select * exclude ({', '.join(LINEAGE)}) from {now}")  # noqa: S608
                )
                for name, now in [
                    *((n, f"{current(INDEX, filename=n)} order by row_no") for n in index),
                    (SEARCH, f"{current(SEARCH)} order by doc_id"),
                ]
            }
            had = {name for (name,) in con.sql(f"select distinct filename from {INDEX}").fetchall()}  # noqa: S608
        if dropped := had - files.keys():
            logger.warning(f"no longer offered, and still current: {', '.join(sorted(dropped))}")
        index = {name: r for name, r in index.items() if not kept[name].equals(r.drop("due"))}
        same = kept[SEARCH].equals(search.drop("due"))
        if same and not index:
            return search, []
    done: list[Landed] = []
    with open_lake("write") as con, transaction(con):
        if index:
            claim(con, INDEX, run.sourced_at)
            landing: pl.LazyFrame = pl.concat(
                stamp(
                    rows.lazy(),
                    effective_date=pl.col("due"),
                    as_at=files[name].as_at,
                    sourced_at=run.sourced_at,
                ).drop("due")
                for name, rows in index.items()
            )
            done.append(insert(con, INDEX, landing, sum(map(len, index.values()))))
        if not same:
            claim(con, SEARCH, run.sourced_at)
            landing = stamp(
                search.lazy(),
                effective_date=pl.col("due"),
                as_at=result.as_at,
                sourced_at=run.sourced_at,
            ).drop("due")
            done.append(insert(con, SEARCH, landing, len(search)))
    return search, done


def scrape(wanted: tuple[str, ...], run: Run, mode: Mode) -> list[Landed]:
    """Land the index, then the PDFs of the filings the search lists: those ``wanted``, or all.

    A PDF the lake lacks is downloaded. One it holds is left alone by ``if-changed``; else its
    ``Last-Modified`` is asked for, and it is downloaded where that is not the one held.
    ``unchanged.txt`` keeps the answers that led to no download, for a resumed run. ``run.txt``
    keeps the arguments the run began with: resumed with others it would ask the Clerk for what it
    had left out and land it under its old ``dd_sourced_at``, so that is a ``ValueError``.
    """
    into: Path = run.dir("house.gift_travel")
    began: Path = into / "run.txt"
    asked: str = " ".join([f"--{mode}", "house", "gift_travel", *sorted({*wanted})])
    part: Path = into / "run.part"
    if not began.exists():
        part.write_text(asked)
        part.replace(began)
    if (was := began.read_text()) != asked:
        raise ValueError(f"{into} was begun, and is resumed only, by: just scrape {was} --resume")
    search, done = land_index(run, mode, wanted)
    held = held_documents("house.gift_travel")
    unchanged: Path = into / "unchanged.txt"
    known: frozenset[str] = frozenset(unchanged.read_text().split() if unchanged.exists() else ())
    # a file of its own to append to: a replay's cache is made of hard links to the run's
    part.write_text("".join(f"{doc_id}\n" for doc_id in sorted(known)))
    part.replace(unchanged)
    cached: frozenset[str] = frozenset(
        path.name.partition(".")[0] for path in (into / "documents").glob("*.gz")
    )

    def documents() -> Iterator[Document]:
        filings = sorted(
            (path.split("/")[2], doc_id, path, due)
            for doc_id, path, due in search.select("doc_id", "pdf_path", "due").iter_rows()
        )
        with unchanged.open("a") as kept:
            for year, doc_id, path, due in filings:
                if wanted and year not in wanted and doc_id not in wanted:
                    continue
                if doc_id in held and doc_id not in cached:
                    if mode == "if-changed" or doc_id in known:
                        continue
                    resp: niquests.Response = ask("HEAD", path)
                    if resp.status_code != 200:
                        logger.warning(f"{resp.url}: gone; the lake keeps what it holds")
                    if (
                        resp.status_code != 200
                        or parsedate_to_datetime(resp.headers["Last-Modified"])
                        == held[doc_id].as_at
                    ):
                        print(doc_id, file=kept, flush=True)
                        continue
                yield Document(doc_id, f"{SITE}/{path}", due)

    return done + land_documents(run, "house.gift_travel", documents(), SESSION, workers=WORKERS)


def _checked(token: str) -> str:
    """A filing year or a DocID, else a ``ValueError``."""
    if not re.fullmatch(r"\d{4}|\d{9}", token):
        raise ValueError(f"{token!r} is neither a year nor a DocID")
    return token


def tasks(subset: tuple[str, ...]) -> list[Task]:
    """One: the index and the PDFs chosen are one run."""
    return [Task("", partial(scrape, subset))]


DATASET: Final = Dataset(
    "privately paid travel of Members and staff: the yearly index files, the search result and "
    "each filing's PDF, new ones only with --if-changed (about 10,000 PDFs of 39 GB in all, 7 h; "
    "--from-scratch asks of each PDF held whether it changed, as long again)",
    tasks,
    Subset("filing years (2020) or DocIDs (500022692), whose PDFs to land", _checked),
    resumes=True,
    stops=True,
    clean=False,
)
