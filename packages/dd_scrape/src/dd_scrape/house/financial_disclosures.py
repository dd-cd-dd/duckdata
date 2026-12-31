"""The House's Financial Disclosure Reports into ``lake.raw.house.financial_disclosures``.

The Clerk lists the filings three times, and no list holds all of them: an index file per year, a
search for Members and one for candidates. A run reads the three as one listing, lands it in one
transaction, then downloads the PDF of every filing that any of them names.
See ``docs/sourcing/house/FD_financial_disclosure_reports.md``.
"""

import gzip
import html
import importlib.metadata
import os
import re
import shutil
import time
import zipfile
from collections import Counter
from collections.abc import Callable, Mapping
from datetime import UTC, date, datetime, timedelta
from email.utils import parsedate_to_datetime
from functools import partial
from itertools import groupby
from pathlib import Path
from threading import Lock
from typing import Final, Literal, NamedTuple
from urllib.parse import quote, unquote
from xml.etree import ElementTree as ET

import niquests
import polars as pl
from loguru import logger
from tenacity import retry, retry_if_exception, stop_after_attempt, wait_exponential_jitter

from dd_flock import lakes
from dd_flock.staging import transaction
from dd_scrape._documents import Document, held_documents, land_documents
from dd_scrape._lineage import LINEAGE_SCHEMA, stamp
from dd_scrape._run import RUN_STAMP, Dataset, Landed, Mode, Run, Subset, Task, insert, landed
from duckdata import AS_AT_DATE, EFFECTIVE_DATE, LINEAGE, SOURCED_AT, claim, current, open_lake
from duckdata.registry import KnownDatasetName, table

type Listed = Literal["yearly_index", "member_search", "candidate_search", "asset_type_codes"]
"""A table of the listing."""

NAME: Final[KnownDatasetName] = "house.financial_disclosures"
SITE: Final = "https://disclosures-clerk.house.gov"
ASSET_CODES: Final = "https://fd.house.gov/reference/asset-type-codes.aspx"
MISSING: Final = table("raw", NAME, "documents_missing")
PAUSE: Final = 1.5
"""Seconds between two requests, whichever thread sends them."""
FIRST_YEAR: Final = 2008
READINGS: Final = 3
"""How often a listing is read before the run gives up on a source that keeps moving."""
FIELDS: Final[Mapping[str, str]] = {
    "Prefix": "prefix",
    "Last": "last",
    "First": "first",
    "Suffix": "suffix",
    "FilingType": "filing_type",
    "StateDst": "state_dst",
    "Year": "year",
    "FilingDate": "filing_date",
    "DocID": "doc_id",
}
"""The raw column of each field of the index, in order: a file with others is refused."""
FILING_TYPES: Final = frozenset("ABCDEGHOPRTWX")
"""``P`` decides the folder of the PDF, so another type may have a folder of its own: refused."""
SEARCHES: Final[Mapping[Literal["member_search", "candidate_search"], tuple[str, str]]] = {
    "member_search": ("ViewMemberSearchResult", "Filing Year"),
    "candidate_search": ("ViewCandidateSearchResult", "Election Year"),
}
"""The action of each search, and the heading of the one column in which their results differ."""
CONTACT: Final = os.environ.get("DD_SCRAPE_CONTACT", "")
_TURN: Final = Lock()


def _paced(req: niquests.PreparedRequest | niquests.Response) -> None:
    with _TURN:  # held while it sleeps, so that threads share one pace
        time.sleep(PAUSE)
    logger.info(f"{req.url}")


def _session(missing: Path) -> niquests.Session:
    """A session that notes in ``missing`` each PDF that is not there.

    ``<document_id>.<status>_<when asked>``: a resumed run neither asks for it again nor forgets it.
    """

    def note(resp: niquests.PreparedRequest | niquests.Response) -> None:
        if (
            isinstance(resp, niquests.Response)
            and resp.status_code in (404, 410)
            and (of := re.fullmatch(rf"{SITE}/public_disc/(.+)\.pdf", resp.url or ""))
        ):
            asked: datetime = parsedate_to_datetime(resp.headers["Date"]).astimezone(UTC)
            missing.mkdir(exist_ok=True)
            (missing / f"{quote(of[1], safe='')}.{resp.status_code}_{asked:{RUN_STAMP}}").touch()

    return niquests.Session(
        headers={
            "User-Agent": f"dd-scrape/{importlib.metadata.version('dd-scrape')}"
            + (f" ({CONTACT})" if CONTACT else "")
        },
        timeout=120.0,
        hooks={"pre_request": [_paced], "response": [note]},
    )


def _transient(e: BaseException) -> bool:
    if isinstance(e, niquests.exceptions.HTTPError) and e.response is not None:
        return (e.response.status_code or 0) in (408, 429, 500, 502, 503, 504)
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
    wait=wait_exponential_jitter(multiplier=5, max=120),
    retry=retry_if_exception(_transient),
    reraise=True,
)
def _asked(send: Callable[[], niquests.Response]) -> tuple[bytes, datetime]:
    """The body of what ``send`` is answered, and its ``Last-Modified``, else its ``Date``."""
    resp: niquests.Response = send().raise_for_status()
    stamped: str = resp.headers.get("Last-Modified") or resp.headers["Date"]
    return resp.content or b"", parsedate_to_datetime(stamped).astimezone(UTC)


class Listing(NamedTuple):
    """What the Clerk lists, read whole."""

    tables: Mapping[Listed, pl.DataFrame]
    """Each table's rows with their effective and as-at dates."""
    documents: pl.DataFrame
    """The ``document_id`` of every PDF named and its effective date, the newest folder first."""


def _index(year: int, path: Path, as_at: datetime) -> pl.DataFrame:
    """The rows of a year's zip, which holds them as text and as XML: refused unless they agree."""
    with zipfile.ZipFile(path) as z:
        if {*z.namelist()} != {f"{year}FD.txt", f"{year}FD.xml"}:
            raise ValueError(f"{path.name} holds {z.namelist()}")
        text: list[str] = z.read(f"{year}FD.txt").decode().split("\r\n")
        members = [*ET.fromstring(z.read(f"{year}FD.xml"))]
    header, *rows = [tuple(line.split("\t")) for line in text[:-1]]
    if header != tuple(FIELDS) or text[-1]:
        raise ValueError(f"{path.name}: the header {header}, the last line {text[-1]!r}")
    if any(tuple(field.tag for field in member) != tuple(FIELDS) for member in members):
        raise ValueError(f"{path.name}: the XML has other fields than {tuple(FIELDS)}")
    if rows != [tuple(field.text or "" for field in member) for member in members]:
        raise ValueError(f"{path.name}: the text and the XML differ")
    frame: pl.DataFrame = pl.DataFrame(
        rows, schema=dict.fromkeys(FIELDS.values(), pl.String()), orient="row"
    )
    strays: pl.DataFrame = frame.filter(
        (pl.col("year") != str(year))
        | ~pl.col("filing_type").is_in([*FILING_TYPES])
        | ~pl.col("doc_id").str.contains(r"^\d+$")
    )
    if strays.height:
        raise ValueError(f"{path.name}: a filing of another year, type or number: {strays.row(0)}")
    filed: pl.Expr = (
        pl.when(pl.col("filing_date") != "").then("filing_date").str.to_date("%m/%d/%Y")
    )
    return frame.select(
        pl.lit(f"{year}FD.txt").alias("filename"),
        pl.int_range(1, pl.len() + 1, dtype=pl.Int64()).alias("row_no"),
        pl.all(),
        # where no day is stated, or one to come: the last of the year whose folder it is in
        pl.when(filed <= as_at.date())
        .then(filed)
        .otherwise(pl.lit(min(date(year, 12, 31), as_at.date())))
        .alias(EFFECTIVE_DATE),
        pl.lit(as_at, LINEAGE_SCHEMA[AS_AT_DATE]).alias(AS_AT_DATE),
    )


def _search(
    name: Literal["member_search", "candidate_search"], body: bytes, as_at: datetime
) -> pl.DataFrame:
    """The rows of a search's result, a page that must be the one table known, to the last byte."""
    year: str = SEARCHES[name][1]
    cells: tuple[str, ...] = ("Office", year, "Filing")
    head, *rows, tail = body.decode().split("</tr>")
    headings: list[str] = re.findall(r'<th scope="col">(.*?)</th>', head)
    row: re.Pattern[str] = re.compile(
        r'(?:\s*</thead>\s*<tbody>)?\s*<tr role="row">\s*<td data-label="Name" class="memberName">'
        r'\s*<a href="(public_disc/(?:financial|ptr)-pdfs/\d{4}/\d+\.pdf)" target="_blank">'
        r"([^<]*)</a>\s*</td>"
        + "".join(rf'\s*<td data-label="{cell}">([^<]*)</td>' for cell in cells)
        + r"\s*"
    )
    found: list[re.Match[str] | None] = [row.fullmatch(sent) for sent in rows]
    if (
        headings != ["Name", *cells]
        or not rows
        or None in found
        or not re.fullmatch(r"\s*</tbody>\s*</table>\s*</div>\s*", tail)
    ):
        at: int = found.index(None) if None in found else -1
        raise ValueError(
            f"{name}: {len(rows)} rows under {headings}, then {tail[-200:]!r}; "
            f"the first not as known: {rows[at] if at >= 0 else None!r}"
        )
    return pl.DataFrame(
        [[html.unescape(cell or "") for cell in match.groups()] for match in found if match],
        schema=dict.fromkeys(
            ("href", "name", "office", year.lower().replace(" ", "_"), "filing"), pl.String()
        ),
        orient="row",
    ).select(
        pl.int_range(1, pl.len() + 1, dtype=pl.Int64()).alias("row_no"),
        pl.all(),
        pl.lit(as_at.date()).alias(EFFECTIVE_DATE),
        pl.lit(as_at, LINEAGE_SCHEMA[AS_AT_DATE]).alias(AS_AT_DATE),
    )


def _codes(body: bytes, as_at: datetime) -> pl.DataFrame:
    """The asset codes, refused unless every row of the page's table is a code and its name."""
    page: str = body.decode()
    rows: list[tuple[str, str]] = re.findall(
        r'<tr class="(?:default|alt)Row">\s*<td align="left" width="10%">\s*([0-9A-Z]{2})\s*</td>'
        r'\s*<td align="left" width="70%">\s*([^<]*?)\s*</td>',
        page,
    )
    if not rows or len(rows) != page.count("<tr") - 1 or len(dict(rows)) != len(rows):
        raise ValueError(f"{ASSET_CODES}: {len(rows)} codes in {page.count('<tr')} rows")
    return pl.DataFrame(
        [(code, html.unescape(name)) for code, name in rows],
        schema={"asset_code": pl.String(), "asset_name": pl.String()},
        orient="row",
    ).select(
        pl.int_range(1, pl.len() + 1, dtype=pl.Int64()).alias("row_no"),
        pl.all(),
        pl.lit(as_at.date()).alias(EFFECTIVE_DATE),
        pl.lit(as_at, LINEAGE_SCHEMA[AS_AT_DATE]).alias(AS_AT_DATE),
    )


def _read(kept: Path) -> Listing:
    """The listing whose files are in ``kept``, or a ``ValueError`` where any is not as known."""

    def only(name: str) -> tuple[Path, datetime]:
        [path] = kept.glob(f"{name}_*")
        stamped: str = path.name.rpartition("_")[2].partition(".")[0]
        return path, datetime.strptime(stamped, RUN_STAMP).replace(tzinfo=UTC)

    def page(name: str) -> tuple[bytes, datetime]:
        path, as_at = only(name)
        return gzip.decompress(path.read_bytes()), as_at

    years: list[int] = sorted(int(path.name[:4]) for path in kept.glob("*FD_*.zip"))
    if years != [*range(FIRST_YEAR, FIRST_YEAR + len(years))] or not years:
        raise ValueError(f"{SITE} links the index files of {years}")
    files: list[pl.DataFrame] = [_index(year, *only(f"{year}FD")) for year in years]
    # a new year's file may be there before its first filing
    if empty := [year for year, f in zip(years[:-1], files, strict=False) if f.is_empty()]:
        raise ValueError(f"no filing in the index files of {empty}")
    index: pl.DataFrame = pl.concat(files)
    members: pl.DataFrame = _search("member_search", *page("member_search"))
    candidates: pl.DataFrame = _search("candidate_search", *page("candidate_search"))
    listed: date = members[EFFECTIVE_DATE][0]
    indexed: pl.DataFrame = index.select(
        pl.format(
            "{}/{}/{}",
            pl.when(pl.col("filing_type") == "P")
            .then(pl.lit("ptr-pdfs"))
            .otherwise(pl.lit("financial-pdfs")),
            "year",
            "doc_id",
        ).alias("document_id"),
        EFFECTIVE_DATE,
    )
    searched: pl.DataFrame = pl.concat([members.select("href"), candidates.select("href")]).select(
        pl.col("href").str.extract(r"^public_disc/(.+)\.pdf$").alias("document_id")
    )
    logger.info(
        f"{index.height:,} rows in {len(years)} index files, {members.height:,} of Members and "
        f"{candidates.height:,} of candidates in the searches; PDFs only in the index: "
        f"{indexed.join(searched, 'document_id', 'anti')['document_id'].n_unique():,}, only in a "
        f"search: {searched.join(indexed, 'document_id', 'anti')['document_id'].n_unique():,}"
    )
    documents: pl.DataFrame = (
        pl.concat([indexed, searched.with_columns(pl.lit(None, pl.Date()).alias(EFFECTIVE_DATE))])
        .group_by("document_id")
        .agg(pl.col(EFFECTIVE_DATE).min())
        .with_columns(
            pl.col(EFFECTIVE_DATE).fill_null(
                pl.min_horizontal(
                    pl.date(
                        pl.col("document_id").str.extract(r"/(\d{4})/").cast(pl.Int32()), 12, 31
                    ),
                    pl.lit(listed),
                )
            )
        )
        .sort(
            pl.col("document_id").str.extract(r"/(\d{4})/"),
            pl.col("document_id").str.extract(r"^(\w+)"),  # of a year, the PTRs first
            "document_id",
            descending=[True, True, False],
        )
    )
    return Listing(
        {
            "yearly_index": index,
            "member_search": members,
            "candidate_search": candidates,
            "asset_type_codes": _codes(*page("asset_type_codes")),
        },
        documents,
    )


def _list(run: Run, session: niquests.Session) -> Listing:
    """The listing of ``run``: from its cache, else asked for and kept there once it is coherent.

    The index files are rebuilt together, once a day, and the searches answer from the live
    database. So a reading counts only if the index files are of one build, still the same after
    the searches, and if the search for Members answers the same after that for candidates as
    before it. Each request for an index file has an address of its own (``?v=``): the servers of
    the Clerk's CDN keep a file for up to 12 hours and differ in whose build they hold.
    """
    kept: Path = run.dir(NAME) / "listing"
    if kept.exists():
        return _read(kept)
    part: Path = kept.with_suffix(".part")

    def keep(name: str, body: bytes, as_at: datetime, suffix: str = "gz") -> None:
        (part / f"{name}_{as_at:{RUN_STAMP}}.{suffix}").write_bytes(
            body if suffix == "zip" else gzip.compress(body, 1, mtime=int(as_at.timestamp()))
        )

    def built(year: int, method: Literal["GET", "HEAD"] = "GET") -> tuple[bytes, datetime]:
        return _asked(
            lambda: session.request(
                method,
                f"{SITE}/public_disc/financial-pdfs/{year}FD.zip"
                f"?v={datetime.now(UTC):%Y%m%dT%H%M%S%f}",
                headers={"Accept-Encoding": "identity"},
            )
        )

    def searched(name: Literal["member_search", "candidate_search"]) -> tuple[bytes, datetime]:
        action, year = SEARCHES[name]
        form = dict.fromkeys(["LastName", year.replace(" ", ""), "State", "District"], "")
        return _asked(lambda: session.post(f"{SITE}/FinancialDisclosure/{action}", data=form))

    for reading in range(READINGS):
        if reading:
            time.sleep(120)  # longer than a build, which writes the files within ten seconds
        shutil.rmtree(part, ignore_errors=True)
        part.mkdir(parents=True)
        overview, as_at = _asked(partial(session.get, f"{SITE}/FinancialDisclosure/ViewReport"))
        keep("overview", overview, as_at)
        years: list[int] = [
            int(year)
            for year in re.findall(
                r'"/public_disc/financial-pdfs/(\d{4})FD\.zip"', overview.decode()
            )
        ]
        if not years:
            raise ValueError(f"{SITE}/FinancialDisclosure/ViewReport links no index file")
        builds: dict[int, datetime] = {}
        for year in sorted(set(years), reverse=True):
            body, builds[year] = built(year)
            keep(f"{year}FD", body, builds[year], "zip")
        members, as_at = searched("member_search")
        keep("member_search", members, as_at)
        keep("candidate_search", *searched("candidate_search"))
        keep("asset_type_codes", *_asked(partial(session.get, ASSET_CODES)))
        moved: list[str] = [
            what
            for what, whether in {
                "the index files are of several builds": max(builds.values()) - min(builds.values())
                > timedelta(minutes=10),
                "the index was built again": built(max(builds), "HEAD")[1] != builds[max(builds)],
                "a filing was added": searched("member_search")[0] != members,
            }.items()
            if whether
        ]
        if not moved:
            listing: Listing = _read(part)
            part.rename(kept)
            return listing
        logger.warning(f"{SITE} moved while it was read: {', '.join(moved)}")
    raise ValueError(f"{SITE} moved during each of {READINGS} readings")


def _land(run: Run, mode: Mode, listing: Listing) -> list[Landed]:
    """The listing's units, together: with ``if-changed``, those whose rows are not the current."""
    targets: dict[Listed, str] = {name: table("raw", NAME, name) for name in listing.tables}
    if any(landed(target, run) for target in targets.values()):
        return []  # a resumed run
    todo: dict[Listed, pl.DataFrame] = dict(listing.tables)
    if mode == "if-changed":
        with open_lake() as con:
            for name, rows in listing.tables.items():
                held = pl.DataFrame(
                    con.sql(
                        f"select * exclude ({', '.join(LINEAGE)}) from {current(targets[name])}"  # noqa: S608
                    )
                )
                new: list[pl.DataFrame] = []
                for part in (
                    rows.partition_by("filename", maintain_order=True)
                    if name == "yearly_index"
                    else [rows]
                ):
                    before = (
                        held.filter(pl.col("filename") == part["filename"][0])
                        if name == "yearly_index"
                        else held
                    )
                    told = part.select(pl.exclude("row_no", *LINEAGE))
                    if not told.sort(pl.all()).equals(before.drop("row_no").sort(pl.all())):
                        new.append(part)  # else the same rows, whatever their order
                if new:
                    todo[name] = pl.concat(new)
                else:
                    del todo[name]
    if not todo:
        return []
    with open_lake("write") as con, transaction(con):
        done: list[Landed] = []
        for name, rows in todo.items():
            if name == "yearly_index":
                claim(con, targets[name], run.sourced_at, filename=tuple(rows["filename"].unique()))
            else:
                claim(con, targets[name], run.sourced_at)
            landing: pl.LazyFrame = stamp(
                rows.lazy(),
                effective_date=pl.col(EFFECTIVE_DATE),
                as_at=pl.col(AS_AT_DATE),
                sourced_at=run.sourced_at,
            )
            done.append(insert(con, targets[name], landing, rows.height))
    return done


def _land_missing(run: Run, noted: pl.DataFrame) -> list[Landed]:
    """The PDFs ``noted`` as not there, but for those the lake says are missing already."""
    documents: str = table("raw", NAME, "documents")
    with open_lake() as con:
        known = pl.DataFrame(
            con.sql(
                f"""select document_id from {MISSING} as m left join (
                    select document_id, max({SOURCED_AT}) as served from {documents} group by all
                ) using (document_id) group by all
                having max(m.{SOURCED_AT}) > coalesce(max(served), '-infinity')
                or bool_or(m.{SOURCED_AT} = ?)""",  # noqa: S608
                params=[run.sourced_at],
            )
        )
    if (rows := noted.join(known, "document_id", "anti")).is_empty():
        return []
    with open_lake("write") as con, transaction(con):
        claim(con, MISSING, run.sourced_at, document_id=tuple(rows["document_id"]))
        landing: pl.LazyFrame = stamp(
            rows.lazy(),
            effective_date=pl.col(EFFECTIVE_DATE),
            as_at=pl.col(AS_AT_DATE),
            sourced_at=run.sourced_at,
        )
        return [insert(con, MISSING, landing, rows.height)]


def scrape(chosen: tuple[str, ...], run: Run, mode: Mode) -> list[Landed]:
    """Land the listing, then the PDFs whose ids begin with one of ``chosen``, or all for none.

    ``if-changed`` leaves out the PDFs the lake holds, so it does not see that the Clerk has
    replaced one; ``from-scratch`` asks for them again, and lands those whose bytes have changed.
    Those found missing before are asked for in either. With ``chosen``, which is how to ask again
    a year at a time, the listing lands only where it has changed, whatever the mode.

    A year of a folder is committed before the next is begun, and the newest year comes first.
    """
    if chosen:
        with open_lake() as con:  # from-scratch has not made sure of what _land compares
            lakes.require(con, f"lake.raw.{NAME}")
    gone: Path = run.dir(NAME) / "missing"
    session: niquests.Session = _session(gone)
    listing: Listing = _list(run, session)
    done: list[Landed] = _land(run, "if-changed" if chosen else mode, listing)
    wanted: list[tuple[str, date]] = [
        (document_id, effective)
        for document_id, effective in listing.documents.iter_rows()
        if not chosen or any(f"{document_id}/".startswith(f"{token}/") for token in chosen)
    ]

    def noted() -> pl.DataFrame:
        """What this run has asked for and not found."""
        found = [
            re.fullmatch(r"(.+)\.(\d{3})_(\w+)", unquote(path.name)) for path in gone.glob("*")
        ]
        return pl.DataFrame(
            [
                (
                    of[1],
                    f"{SITE}/public_disc/{of[1]}.pdf",
                    int(of[2]),
                    datetime.strptime(of[3], RUN_STAMP).replace(tzinfo=UTC),
                )
                for of in found
                if of
            ],
            schema={
                "document_id": pl.String(),
                "url": pl.String(),
                "status": pl.Int32(),
                AS_AT_DATE: LINEAGE_SCHEMA[AS_AT_DATE],
            },
            orient="row",
        ).join(listing.documents, "document_id")

    leave: set[str] = {*noted()["document_id"]}
    if mode == "if-changed":
        leave |= held_documents(NAME).keys()

    done += _land_missing(run, noted())  # by the part of this run that was stopped
    for _, year in groupby(wanted, key=lambda listed: listed[0].rpartition("/")[0]):
        if documents := [
            Document(document_id, f"{SITE}/public_disc/{document_id}.pdf", effective)
            for document_id, effective in year
            if document_id not in leave
        ]:
            done += land_documents(run, NAME, documents, session, workers=2)
            done += _land_missing(run, noted())
    rows: Counter[str] = Counter()
    for target, added in done:
        rows[target] += added
    return [Landed(target, added) for target, added in rows.items()]


def _token(token: str) -> str:
    """``token`` if it is a folder, a year of one or a PDF of that, else a ``ValueError``."""
    if not re.fullmatch(r"(financial|ptr)-pdfs(/\d{4}(/\d+)?)?", token):
        raise ValueError(f"{token!r} is no PDF, nor a folder of them")
    return token


def tasks(subset: tuple[str, ...]) -> list[Task]:
    """The one task, of the PDFs ``subset`` names."""
    return [Task("", partial(scrape, subset))]


DATASET: Final = Dataset(
    "the House's Financial Disclosure Reports: every filing listed since 2008 and its PDF (about "
    "43,300 PDFs, 6 GB, 18 h; a daily --if-changed some minutes). --if-changed does not ask again "
    "for a PDF the lake holds, and the Clerk may replace one years after it was filed: "
    "--from-scratch with a folder's year asks for that year's again and lands those that changed",
    tasks,
    Subset(
        "PDFs, by folder, year or number (ptr-pdfs, financial-pdfs/2013, "
        "ptr-pdfs/2024/20024612); the lists of filings are read whole, and land if changed",
        _token,
    ),
    clean=False,
    resumes=True,
    stops=True,
)
