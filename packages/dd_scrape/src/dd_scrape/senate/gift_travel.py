"""Travel that others paid for, as the Senate discloses it, into ``lake.raw.senate.gift_travel``.

The index of the Gift Rule / Outside Paid Travel Database lands whole in ``filings``, then the PDF
of each filing in ``documents``. The Senate rebuilds the index nightly and drops a filing four years
after it was received, so the PDFs are asked for in the order of receipt, oldest first.
See ``docs/sourcing/senate/GRT_gift_rule_travel_filings.md``.
"""

import importlib.metadata
import re
import time
import zipfile
from collections.abc import Iterator, Mapping
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from functools import partial
from pathlib import Path
from threading import Lock
from typing import Final, Literal
from xml.etree import ElementTree as ET

import niquests
import polars as pl
from loguru import logger
from tenacity import retry, retry_if_exception, stop_after_attempt, wait_exponential_jitter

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
    refused,
)
from duckdata import LINEAGE, SOURCED_AT, claim, open_lake
from duckdata.registry import table

MEDIA: Final = "https://giftrule-disclosure.senate.gov/media"
INDEX: Final = f"{MEDIA}/giftruledownloads/giftruledata.zip"
MEMBER: Final = "giftrule.xml"
"""The one file in the ZIP."""
FILINGS: Final = table("raw", "senate.gift_travel", "filings")
DOCUMENTS: Final = table("raw", "senate.gift_travel", "documents")
LEVELS: Final[tuple[tuple[str, Mapping[str, str]], ...]] = (
    ("GiftRule", {}),
    ("dbo.filer", {"LastName": "last_name", "FirstName": "first_name"}),
    ("dbo.Office", {"OfficeName": "office_name"}),
    (
        "dbo.Document",
        {
            "ReportingYear": "reporting_year",
            "BeginTravelDate": "begin_travel_date",
            "EndTravelDate": "end_travel_date",
            "DateReceived": "date_received",
            "TransactionDate": "transaction_date",
            "Pages": "pages",
        },
    ),
    ("dbo.Reports", {"ReportTitle": "report_title", "DocURL": "doc_url"}),
)
"""The elements of the XML, each inside the one before, and the raw column of each attribute."""
DOCUMENT_ID: Final = r"\d{4}/[A-Za-z0-9_-]+"
WORKERS: Final = 2
_TURN: Final = Lock()


def _paced(_: niquests.PreparedRequest | niquests.Response) -> None:
    with _TURN:  # held while it sleeps, so the workers together start one request a second
        time.sleep(1)


SESSION: Final = niquests.Session(
    headers={"User-Agent": f"dd-scrape/{importlib.metadata.version('dd-scrape')}"},
    timeout=120,
    hooks={"pre_request": [_paced]},
)


def missing(e: BaseException) -> bool:
    """The host has no such file (any more)."""
    return (
        isinstance(e, niquests.exceptions.HTTPError)
        and e.response is not None
        and e.response.status_code in (404, 410)
    )


@retry(
    stop=stop_after_attempt(4),
    wait=wait_exponential_jitter(multiplier=5, max=120),
    retry=retry_if_exception(
        lambda e: (
            isinstance(e, niquests.exceptions.RequestException)
            and not refused(e)
            and not missing(e)
        )
    ),
    reraise=True,
)
def ask(method: Literal["GET", "HEAD"], url: str) -> tuple[bytes, datetime]:
    """What the host serves at ``url``, nothing of it for a ``HEAD``, and its ``Last-Modified``."""
    resp: niquests.Response = SESSION.request(method, url).raise_for_status()
    return resp.content or b"", parsedate_to_datetime(resp.headers["Last-Modified"]).astimezone(UTC)


def download(into: Path) -> RawFile:
    """The index as it is served now, a ZIP, kept in ``into`` as sent."""
    body, as_at = ask("GET", INDEX)
    part: Path = into / "index.part"
    part.write_bytes(body)
    return RawFile(part.replace(into / f"giftruledata_{as_at:{RUN_STAMP}}.zip"), as_at)


def dated(into: Path, urls: Mapping[str, str]) -> dict[str, datetime]:
    """When the source last modified each PDF of ``urls``, id to address; a missing one is left out.

    A request each, its answer kept in ``into`` as it comes: a resumed run asks for the others only.
    """
    path: Path = into / "last_modified.tsv"
    dates: dict[str, datetime] = {
        document_id: datetime.strptime(stamped, RUN_STAMP).replace(tzinfo=UTC)
        for document_id, stamped in map(
            str.split, path.read_text().splitlines() if path.exists() else ()
        )
    }
    for document_id, url in urls.items():
        if document_id in dates:
            continue
        try:
            _, dates[document_id] = ask("HEAD", url)
        except niquests.exceptions.HTTPError as e:
            if not missing(e):
                raise
            logger.warning(f"{url}: not there, though the index lists it")
        else:
            with path.open("a") as f:
                f.write(f"{document_id}\t{dates[document_id]:{RUN_STAMP}}\n")
    return dates


def read(path: Path) -> pl.DataFrame:
    """The filings the index lists, a row each, in the order of receipt.

    A ``ValueError`` for an element, an attribute or a text not expected or one missing, a value
    that is no such date or number, an address that is no PDF of the host, one listed twice, or no
    filing at all.
    """

    def rows(element: ET.Element, depth: int, above: list[str]) -> Iterator[list[str]]:
        name, columns = LEVELS[depth]
        leaf: bool = depth + 1 == len(LEVELS)
        stray: str = f"{element.text or ''}{element.tail or ''}".strip()
        if (
            element.tag != name
            or {*element.attrib} != {*columns}
            or stray
            or leaf == (len(element) > 0)  # elements in the last, or none in another
        ):
            raise ValueError(
                f"{path}: <{element.tag}> with {[*element.attrib]}, {len(element)} elements and "
                f"the text {stray!r}, where <{name}> has {[*columns]}"
            )
        own: list[str] = [*above, *(element.attrib[attribute] for attribute in columns)]
        if leaf:
            yield own
        for child in element:
            yield from rows(child, depth + 1, own)

    with zipfile.ZipFile(path) as z:
        if z.namelist() != [MEMBER]:
            raise ValueError(f"{path} holds {z.namelist()}, not {MEMBER} alone")
        try:
            root: ET.Element = ET.fromstring(z.read(MEMBER))
        except ET.ParseError as e:
            raise ValueError(f"{path}: {e}") from e
    sent = pl.DataFrame(
        [*rows(root, 0, [])],
        pl.Schema({column: pl.String() for _, columns in LEVELS for column in columns.values()}),
        orient="row",
    )
    try:
        filings: pl.DataFrame = sent.select(
            pl.col("doc_url")
            .str.extract(rf"^{re.escape(MEDIA)}/({DOCUMENT_ID})\.pdf$")
            .alias("document_id"),
            pl.col("last_name", "first_name", "office_name"),
            pl.col("reporting_year").cast(pl.Int32()),
            pl.col(
                "begin_travel_date", "end_travel_date", "date_received", "transaction_date"
            ).str.to_date("%m/%d/%Y"),
            pl.col("pages").cast(pl.Int32()),
            pl.col("report_title", "doc_url"),
        ).sort("date_received", "document_id")
    except pl.exceptions.PolarsError as e:
        raise ValueError(f"{path}: {e}") from e
    if strays := filings.filter(pl.col("document_id").is_null())["doc_url"].to_list():
        raise ValueError(f"{path}: {strays[:3]} are not PDFs of {MEDIA}")
    if filings.is_empty() or filings["document_id"].n_unique() != filings.height:
        raise ValueError(f"{path}: {filings.height} filings, some twice or none")
    return filings


def scrape(asked: tuple[str, ...], run: Run, mode: Mode) -> list[Landed]:
    """Land the index, then the PDFs the lake lacks: those ``asked`` for by id, or all.

    ``if-changed`` leaves the index out where its rows are those of the landing before this run,
    unless there is a PDF to read. The host is asked for the date of a PDF held, which is read again
    if that has moved, where its filing has changed or has a ``transaction_date`` after the file
    held: the Senate puts a file up on that day. ``from-scratch`` asks for the date of every PDF
    held: the few files changed later than their ``transaction_date`` show only there.
    """
    into: Path = run.dir("senate.gift_travel")
    if cached := sorted(into.glob("giftruledata_*.zip")):  # the index this run is of
        stamped: str = cached[0].stem.rpartition("_")[2]
        index = RawFile(cached[0], datetime.strptime(stamped, RUN_STAMP).replace(tzinfo=UTC))
    else:
        index = download(into)
    filings: pl.DataFrame = read(index.path)
    if unknown := {*asked} - {*filings["document_id"]}:
        raise ValueError(f"the index lists no {', '.join(sorted(unknown))}")
    held = held_documents("senate.gift_travel")
    with open_lake() as con:
        was = pl.DataFrame(
            con.sql(
                f"select * exclude ({', '.join(LINEAGE)}) from {FILINGS} where {SOURCED_AT} = "  # noqa: S608
                f"(select max({SOURCED_AT}) from {FILINGS} where {SOURCED_AT} < ?)",
                params=[run.sourced_at],
            )
        )
        ours: frozenset[tuple[object, ...]] = frozenset(  # landed by this run before it was resumed
            con.execute(
                f"select distinct document_id from {DOCUMENTS} where {SOURCED_AT} = ?",  # noqa: S608
                [run.sourced_at],
            ).fetchall()
        )
    new = filings.join(was, on=filings.columns, how="anti")
    gone = was.join(filings, on="document_id", how="anti")
    logger.info(f"{FILINGS}: {new.height:,} filings new or changed, {gone.height:,} gone")

    def land() -> list[Landed]:
        if landed(FILINGS, run):  # a resumed run may have landed its index already
            return []
        frame: pl.LazyFrame = stamp(
            filings.lazy(),
            effective_date=pl.col("date_received"),
            as_at=index.as_at,
            sourced_at=run.sourced_at,
        )
        with open_lake("write") as con, transaction(con):
            claim(con, FILINGS, run.sourced_at)
            return [insert(con, FILINGS, frame, filings.height)]

    news: bool = mode == "from-scratch" or not (new.is_empty() and gone.is_empty())
    done: list[Landed] = land() if news else []
    wanted: pl.DataFrame = filings.filter(pl.col("document_id").is_in(asked)) if asked else filings
    changed: frozenset[str] = frozenset(new["document_id"])
    dates: dict[str, datetime] = dated(
        into,
        {
            document_id: url
            for document_id, url, posted in wanted.select(
                "document_id", "doc_url", "transaction_date"
            ).iter_rows()
            if (have := held.get(document_id)) is not None
            and (document_id,) not in ours
            and (mode == "from-scratch" or document_id in changed or have.as_at.date() < posted)
        },
    )
    todo: list[Document] = [
        Document(document_id, url, received)
        for document_id, url, received in wanted.select(
            "document_id", "doc_url", "date_received"
        ).iter_rows()
        if (have := held.get(document_id)) is None
        or dates.get(document_id, have.as_at) != have.as_at
    ]
    if not news:  # the index lands again only for a PDF that is there: one may stay missing
        if not any(d.id in dates or dated(into, {d.id: d.url}).get(d.id) for d in todo):
            return []
        done = land()
    logger.info(f"{len(todo):,} of {filings.height:,} PDFs to read, {len(held):,} held")
    before: int = len([*into.glob("documents/*.gz")])
    done += land_documents(run, "senate.gift_travel", todo, SESSION, workers=WORKERS)
    if len([*into.glob("documents/*.gz")]) > before:  # not for a run replayed from its cache
        _, moved = ask("HEAD", INDEX)
        if moved != index.as_at:
            logger.warning(
                f"the index was rebuilt at {moved:%Y-%m-%dT%H:%M:%SZ} while its PDFs were read. "
                f"This run is of that of {index.as_at:%Y-%m-%dT%H:%M:%SZ}: scrape --if-changed "
                "for the later one"
            )
    return done


def one(token: str) -> str:
    """``token``, else a ``ValueError`` where it cannot be the id of a document."""
    if not re.fullmatch(DOCUMENT_ID, token):
        raise ValueError(f"{token!r} is no document id")
    return token


def tasks(subset: tuple[str, ...]) -> list[Task]:
    """The one task: the whole index, and the PDFs named, or all."""
    return [Task("", partial(scrape, tuple(map(one, subset))))]


DATASET: Final = Dataset(
    "travel of Senators and Senate staff that others paid for: the index of filings, and the PDF "
    "of each that the lake lacks (about 2,000, 91 GB)",
    tasks,
    Subset("ids of the documents to read, YEAR/TOKEN as in their address", one),
    clean=False,
    resumes=True,
    stops=True,
)
