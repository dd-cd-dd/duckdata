"""What ``house.members`` and ``senate.members`` share.

A file is read once a run, its XML becomes rows, and the tables that hold it land together.
"""

import gzip
import importlib.metadata
import time
from collections.abc import Collection, Iterable, Iterator, Mapping
from datetime import UTC, date, datetime
from email.utils import parsedate_to_datetime
from pathlib import Path
from threading import Lock
from typing import Final, NamedTuple
from urllib.parse import quote
from xml.etree.ElementTree import Element

import niquests
import polars as pl
from loguru import logger
from tenacity import retry, retry_if_exception, stop_after_attempt, wait_exponential_jitter

from dd_flock.staging import transaction
from dd_scrape import _proxy
from dd_scrape._documents import Document, Held, held_documents
from dd_scrape._lineage import stamp
from dd_scrape._run import RUN_STAMP, Landed, Run, insert
from duckdata import LINEAGE, SOURCED_AT, claim, current, open_lake
from duckdata.registry import KnownDatasetName, table

PAUSE: Final = 1.0
"""Seconds before each request: the Clerk, the Senate and GPO state no limit."""
_TURN: Final = Lock()


def _paced(req: niquests.PreparedRequest | niquests.Response) -> None:
    with _TURN:  # held while it sleeps, so that threads share the pace
        time.sleep(PAUSE)
    logger.info(f"asking {req.url}")


SESSION: Final = niquests.Session(
    headers={"User-Agent": f"dd-scrape/{importlib.metadata.version('dd-scrape')}"},
    timeout=120.0,
    hooks={"pre_request": [_paced]},
)
_proxy.mount(SESSION, "www.senate.gov")


class Page(NamedTuple):
    """A response's body and when the source last changed it."""

    body: bytes
    as_at: datetime
    """Its ``Last-Modified``, else its ``Date``."""


def _transient(e: BaseException) -> bool:
    """Worth asking for again: a dropped connection, a cut body, a 408, a 429 or a 5xx."""
    if isinstance(e, niquests.exceptions.HTTPError):
        status: int = (e.response.status_code or 0) if e.response is not None else 0
        return status in (408, 429) or status >= 500
    return isinstance(
        e,
        (
            niquests.exceptions.ChunkedEncodingError,
            niquests.exceptions.ConnectionError,
            niquests.exceptions.Timeout,
        ),
    )


RETRY: Final = retry(
    stop=stop_after_attempt(4),
    wait=wait_exponential_jitter(multiplier=5, max=120),
    retry=retry_if_exception(_transient),
    reraise=True,
)


@RETRY
def modified(url: str) -> datetime | None:
    """The ``Last-Modified`` of ``url``, by a ``HEAD``; ``None`` where it sends none, or is gone."""
    resp: niquests.Response = SESSION.head(url, allow_redirects=False)
    if resp.status_code in (404, 410):
        return None  # a document's own request says so in the log; a list's fails
    resp.raise_for_status()
    if resp.status_code != 200:
        raise ValueError(f"{url}: HTTP {resp.status_code}")
    stamped: str = resp.headers.get("Last-Modified") or ""
    return parsedate_to_datetime(stamped).astimezone(UTC) if stamped else None


@RETRY
def fetch(url: str, into: Path) -> Page:
    """``url``'s body, from ``into`` where the run holds it already, else asked for and kept there.

    ``ValueError`` for an answer that is not the file: a redirect, which is how the Senate says that
    there is none, or an empty body. Kept as sent, before anything reads it.
    """
    name: str = quote(url.removeprefix("https://"), safe="")
    for held in into.glob(f"{name}_????????T??????Z.gz"):
        at: datetime = datetime.strptime(held.name[-19:-3], RUN_STAMP).replace(tzinfo=UTC)
        return Page(gzip.decompress(held.read_bytes()), at)
    resp: niquests.Response = SESSION.get(url, allow_redirects=False).raise_for_status()
    if resp.status_code != 200 or not (body := resp.content or b""):
        raise ValueError(f"{url}: HTTP {resp.status_code}, to {resp.headers.get('Location')}")
    stamped: str = resp.headers.get("Last-Modified") or resp.headers.get("Date") or ""
    as_at: datetime = parsedate_to_datetime(stamped).astimezone(UTC)
    into.mkdir(parents=True, exist_ok=True)
    part: Path = into / "download.part"
    part.write_bytes(gzip.compress(body, 6, mtime=int(as_at.timestamp())))
    part.replace(into / f"{name}_{as_at:{RUN_STAMP}}.gz")
    return Page(body, as_at)


def flat(e: Element, *, skip: Collection[str] = (), by: Mapping[str, str] = {}) -> dict[str, str]:
    """Every text and attribute under ``e``, as sent, by its path: ``state@postal-code``.

    Without namespaces. The elements at the paths of ``skip`` are left out. A tag of ``by`` is told
    from its namesakes by that attribute: ``identifier[uri]``. ``ValueError`` where two values have
    one path, or where text stands beside elements, so nothing is dropped unseen.
    """
    values: dict[str, str] = {}

    def add(path: str, value: str) -> None:
        if path in values:
            raise ValueError(f"<{e.tag}> has more than one {path or 'text'}")
        values[path] = value

    def walk(at: Element, path: str) -> None:
        told: str = by.get(at.tag.rpartition("}")[2], "")
        for name, value in at.attrib.items():
            if name != told:
                add(f"{path}@{name.rpartition('}')[2]}", value)
        if not len(at):
            add(path, at.text or "")
        elif (at.text or "").strip() or any((child.tail or "").strip() for child in at):
            raise ValueError(f"<{e.tag}> has text beside the elements of {path or 'itself'}")
        for child in at:
            tag: str = child.tag.rpartition("}")[2]
            step: str = f"{tag}[{child.get(by[tag])}]" if tag in by else tag
            if (below := f"{path}/{step}".lstrip("/")) not in skip:
                walk(child, below)

    walk(e, "")
    return values


def row(
    values: Mapping[str, str], columns: Mapping[str, str], *, optional: Collection[str] = ()
) -> dict[str, str | None]:
    """``values`` by column; null for a column of ``optional`` whose path was not sent.

    ``ValueError`` for a path that ``columns`` does not know, or one it knows that is missing.
    """
    if strange := sorted(values.keys() - columns.keys()):
        raise ValueError(f"sent but not known: {', '.join(strange)}")
    if missing := sorted(p for p, c in columns.items() if p not in values and c not in optional):
        raise ValueError(f"known but not sent: {', '.join(missing)}")
    return {column: values.get(path) for path, column in columns.items()}


def frame(
    rows: Iterable[Mapping[str, str | None]],
    columns: Iterable[str],
    page: Page,
    effective: date,
    **same: str,
) -> pl.DataFrame:
    """``rows`` of one file, numbered, with the columns of ``same``, ``effective`` and ``as_at``."""
    numbered: list[dict[str, object]] = [
        {**same, "row_no": n, **values, "effective": effective, "as_at": page.as_at}
        for n, values in enumerate(rows, 1)
    ]
    return pl.DataFrame(
        numbered,
        {
            **dict.fromkeys(same, pl.String()),
            "row_no": pl.Int64(),
            **dict.fromkeys(columns, pl.String()),
            "effective": pl.Date(),
            "as_at": pl.Datetime("us", "UTC"),
        },
    )


def changed(
    dataset: KnownDatasetName,
    frames: Mapping[str, pl.DataFrame],
    unit: str = "",
    *,
    ignore: Collection[str] = (),
) -> dict[str, pl.DataFrame]:
    """``frames`` without the units whose rows, in every table, are those the lake holds as current.

    The first of ``frames`` heads a landing: it has a row of every unit, and a unit's rows in the
    others are those of the header's current run, none where that run landed none. ``unit`` is the
    key column, or empty where a landing is the whole of the tables. Columns of ``ignore`` do not
    count.
    """
    header: str = table("raw", dataset, next(iter(frames)))
    units: set[str] = {*frames[next(iter(frames))][unit]} if unit else {""}
    fresh: set[str] = set()
    key: str = f"{unit}, " if unit else ""
    with open_lake() as con:
        for name, whole in frames.items():
            held = pl.DataFrame(
                con.sql(
                    f"select * exclude ({', '.join(LINEAGE)}) "  # noqa: S608
                    f"from {table('raw', dataset, name)} where ({key}{SOURCED_AT}) in "
                    f"(select ({key}{SOURCED_AT}) from {current(header)})"
                )
            )
            sent = whole.drop("effective", "as_at", *(c for c in ignore if c in whole.columns))
            held = held.select(sent.columns)
            order: list[str] = [*([unit] if unit else []), *(["row_no"] * ("row_no" in held))]
            for one in units - fresh:
                mine, theirs = (
                    (f.filter(pl.col(unit) == one) if unit else f).sort(order) if order else f
                    for f in (sent, held)
                )
                if not mine.equals(theirs):
                    fresh.add(one)
    if not unit:
        return dict(frames) if fresh else {}
    return {n: f.filter(pl.col(unit).is_in([*fresh])) for n, f in frames.items()} if fresh else {}


def land(
    run: Run, dataset: KnownDatasetName, frames: Mapping[str, pl.DataFrame], unit: str = ""
) -> list[Landed]:
    """Add ``frames``, by table name, to the raw tables of ``dataset`` in one transaction.

    ``unit`` as in ``changed``. A table without rows is claimed all the same and lands nothing.
    """
    if not frames:
        return []
    done: list[Landed] = []
    units: dict[str, tuple[str, ...]] = (
        {unit: tuple(frames[next(iter(frames))][unit].unique(maintain_order=True))} if unit else {}
    )
    with open_lake("write") as con, transaction(con):
        for name, rows in frames.items():
            target: str = table("raw", dataset, name)
            claim(con, target, run.sourced_at, **units)
            if len(rows):
                landing: pl.LazyFrame = stamp(
                    rows.lazy(),
                    effective_date=pl.col("effective"),
                    as_at=pl.col("as_at"),
                    sourced_at=run.sourced_at,
                ).drop("effective", "as_at")
                done.append(insert(con, target, landing, len(rows)))
    return done


class Listed(NamedTuple):
    """A document that a source serves."""

    url: str
    effective: date | None = None
    """When it was issued, where the source says; else the day it was last modified stands in."""


_LISTED: Final = pl.Schema(
    {
        "id": pl.String(),
        "url": pl.String(),
        "effective": pl.Date(),
        "modified": pl.Datetime("us"),
    }
)


def documents(
    run: Run, dataset: KnownDatasetName, listed: Mapping[str, Listed]
) -> Iterator[Document]:
    """Those of ``listed``, by their ID, that the lake does not hold as they were last modified.

    A page that is not told when it was modified is always among them. The source is asked once a
    run and its answers kept in the run's directory, which a resumed run reads instead.
    """
    kept: Path = run.dir(dataset) / "documents.ndjson"
    if not kept.exists():
        told = [
            (i, url, effective, at.replace(tzinfo=None) if (at := modified(url)) else None)
            for i, (url, effective) in listed.items()
        ]
        part: Path = kept.with_suffix(".part")
        pl.DataFrame(told, _LISTED, orient="row").write_ndjson(part)
        part.replace(kept)
    held: dict[str, Held] = held_documents(dataset)
    for i, url, effective, at in pl.read_ndjson(kept, schema=_LISTED).iter_rows():
        if at is None or i not in held or held[i].as_at != at.replace(tzinfo=UTC):
            yield Document(i, url, effective or (at or run.sourced_at).date())
