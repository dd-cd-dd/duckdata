"""Documents: the PDFs, page images and other files a dataset's index lists, landed as sent.

A dataset has one table of them, ``lake.raw.<source>.<dataset>.documents`` (``DDL``). A document's
unit is its ``document_id``, so ``duckdata.current`` reads the version last landed of each, and a
run lands only those the lake lacks or whose bytes have changed, in either mode. Its content is cut
into parts, a row each, as no published file may pass 25 MiB and a row cannot span two.

A run lands its index first, in a transaction of its own, then the documents (``land_documents``),
many to a transaction. Both then have one ``dd_sourced_at``, but where the index had not changed and
only documents landed: join the two by id, never by run. A killed run is continued by
``--resume``, which finds both committed batches and downloads
(``<run>/documents/<document_id>.<type>_<as-at>.gz``).
"""

import gzip
import hashlib
import os
from collections import Counter
from collections.abc import Collection, Iterable, Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime
from email.utils import parsedate_to_datetime
from functools import partial
from pathlib import Path
from typing import Final, NamedTuple
from urllib.parse import quote, unquote

import niquests
import polars as pl
from loguru import logger
from polars.io.plugins import register_io_source
from tenacity import (
    retry,
    retry_if_exception,
    stop_after_attempt,
    wait_exception,
    wait_exponential_jitter,
)

from dd_flock import lakes
from dd_flock.staging import transaction
from dd_scrape._lineage import LINEAGE_SCHEMA, stamp
from dd_scrape._run import RUN_STAMP, Landed, Run, insert
from duckdata import AS_AT_DATE, SOURCED_AT, claim, current, open_lake
from duckdata.registry import KnownDatasetName, table

DDL: Final = """
call lake.set_option('parquet_compression', 'zstd', schema => 'raw.{dataset}');
create table lake.raw.{dataset}.documents (
    document_id varchar not null,
    url varchar not null,
    media_type varchar not null,
    bytes bigint not null,
    sha256 varchar not null,
    part_no integer not null,
    parts integer not null,
    content blob not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
call lake.set_option(
    'parquet_row_group_size_bytes', '4MB', schema => 'raw.{dataset}', table_name => 'documents'
);
"""
"""What a dataset's raw migration holds for its documents once it has created its schema,
``{dataset}`` its ``<source>.<dataset>``.

The last option keeps a file under the 25 MiB that Pages publishes: DuckLake ends a file at the
first row group past the table's target size, and without it a landing is one row group. That
target is the lake's 15 MB; ``V94`` makes it 17 MB for a table of more than a file or two, which
then takes fewer.
"""
COLUMNS: Final = pl.Schema(
    {
        "document_id": pl.String(),
        "url": pl.String(),
        "media_type": pl.String(),
        "bytes": pl.Int64(),
        "sha256": pl.String(),
        "part_no": pl.Int32(),
        "parts": pl.Int32(),
        "content": pl.Binary(),
    }
)
"""The table's, before its lineage: ``bytes`` and ``sha256`` are the whole document's, on every
part; ``content`` is the part's."""
PART_BYTES: Final = 4 << 20
"""Of every part but a document's last. Also the most content in one batch of rows given to DuckDB,
which cannot end a row group inside one."""
BATCH_BYTES: Final = 512 << 20
"""A transaction is committed once it holds this much, some 32 files of 16 MiB, ..."""
BATCH_DOCUMENTS: Final = 5_000
"""... or this many documents."""
MEDIA: Final = {
    "application/octet-stream": "bin",
    "application/pdf": "pdf",
    "application/zip": "zip",
    "binary/octet-stream": "binary",
    "image/gif": "gif",
    "image/jpeg": "jpg",
    "image/png": "png",
    "image/tiff": "tif",
    "text/html": "html",
    "text/plain": "txt",
    "text/xml": "xml",
}
"""The media types known, each with a suffix of its own in the cache, which is how a resumed run
tells it. ``binary/octet-stream`` is what S3 serves a file as that was put there without a type."""


class Document(NamedTuple):
    """One document an index lists."""

    id: str
    """The source's own, stable and unique in the dataset: it names the document for ever."""
    url: str
    """Where the source serves it: never the proxy's address."""
    effective_date: date
    """``dd_effective_date`` by the dataset's rule, usually the index row's."""


class Held(NamedTuple):
    """The current version of a document in the lake."""

    sha256: str
    as_at: datetime


class _Body(NamedTuple):
    """A document in the cache."""

    document: Document
    path: Path
    media_type: str
    as_at: datetime
    bytes: int
    sha256: str


def held_documents(dataset: KnownDatasetName) -> dict[str, Held]:
    """The documents the lake holds, by id: what a scraper leaves out of its next run.

    ``FileNotFoundError``, naming the ``just pull``, unless the table's files are on this machine.
    """
    name: str = table("raw", dataset, "documents")
    with open_lake() as con:
        lakes.require(con, name)
        rows = pl.DataFrame(
            con.sql(
                f"select document_id, sha256, {AS_AT_DATE} from {current(name)} and part_no = 1"  # noqa: S608
            )
        )
    return {document_id: Held(sha256, as_at) for document_id, sha256, as_at in rows.iter_rows()}


def _transient(e: BaseException) -> bool:
    """Worth asking for again: a cut body, a dropped connection, a 408, a 429 or a 5xx."""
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


def _after(e: BaseException) -> float:
    """The seconds a ``Retry-After`` asks for, 0 where there is none."""
    if isinstance(e, niquests.exceptions.HTTPError) and e.response is not None:
        after: str = e.response.headers.get("Retry-After") or ""
        return float(after) if after.isdigit() else 0.0
    return 0.0


@retry(
    stop=stop_after_attempt(4),
    wait=wait_exponential_jitter(multiplier=5, max=120) + wait_exception(_after),
    retry=retry_if_exception(_transient),
    before_sleep=lambda state: logger.warning(
        f"{state.outcome and state.outcome.exception()!r}; again in {state.upcoming_sleep:.0f} s"
    ),
    reraise=True,
)
def _download(
    session: niquests.Session, document: Document, into: Path, media_types: Collection[str]
) -> Path | None:
    """``document`` as a gzip in ``into``, streamed there; ``None`` on a 404 or a 410.

    A body of another type than ``media_types``, or empty, or a web page reached by a redirect, is
    a ``ValueError``: neither an error page answered with a 200 nor the home page of a session that
    has ended must land as the document.
    """
    with session.get(
        document.url, headers={"Accept-Encoding": "identity"}, stream=True
    ) as resp:  # identity: the hash is of the document's own bytes
        if resp.status_code in (404, 410):
            return None
        resp.raise_for_status()
        media_type: str = (resp.headers.get("Content-Type") or "").partition(";")[0].strip().lower()
        if resp.status_code != 200 or media_type not in media_types:
            raise ValueError(
                f"{document.url}: HTTP {resp.status_code}, {media_type!r}, not one of "
                f"{', '.join(media_types)}"
            )
        if resp.history and media_type == "text/html":
            raise ValueError(f"{document.url}: sent on to another page, {resp.url}")
        stamped: str = resp.headers.get("Last-Modified") or resp.headers.get("Date") or ""
        as_at: datetime = parsedate_to_datetime(stamped).astimezone(UTC)
        dest: Path = into / (
            f"{quote(document.id, safe='')}.{MEDIA[media_type]}_{as_at:{RUN_STAMP}}.gz"
        )
        part: Path = dest.with_name(f"{dest.name}.part")
        size: int = 0
        with part.open("wb") as raw:
            with gzip.GzipFile(
                filename="",
                mode="wb",
                compresslevel=1 if media_type.startswith("text/") else 0,
                fileobj=raw,
                mtime=as_at.timestamp(),
            ) as f:
                for chunk in resp.iter_content(1 << 20):
                    size += f.write(chunk)
            raw.flush()
            os.fsync(raw.fileno())  # or a power loss could leave a file --resume would keep
        length: str = resp.headers.get("Content-Length") or ""
        if length.isdigit() and int(length) != size and not resp.headers.get("Content-Encoding"):
            raise niquests.exceptions.ConnectionError(f"{document.url}: {size:,} B of {length}")
    if not size:
        raise ValueError(f"{document.url}: an empty body")
    part.replace(dest)
    return dest


_BATCH: Final = pl.Schema(COLUMNS | {"effective": pl.Date(), "as_at": LINEAGE_SCHEMA[AS_AT_DATE]})


def _rows(batch: Iterable[_Body], columns: list[str] | None, *_: object) -> Iterator[pl.DataFrame]:
    """The parts of ``batch``, in order, in frames of at most ``PART_BYTES`` of content.

    An IO source of polars, which asks for ``columns`` of it (``None``: all): so the lake pulls
    the frames one by one, and no more than a few are in memory.
    """

    def frame() -> pl.DataFrame:
        return pl.DataFrame(rows, _BATCH, orient="row").select(columns or [*_BATCH])

    rows: list[tuple[object, ...]] = []
    size: int = 0
    for (document_id, url, effective), path, media_type, as_at, total, sha256 in batch:
        parts: int = -(-total // PART_BYTES)
        with gzip.open(path) as f:
            for part_no in range(1, parts + 1):
                content: bytes = f.read(PART_BYTES)
                if size + len(content) > PART_BYTES:
                    yield frame()
                    rows.clear()
                    size = 0
                of: tuple[object, ...] = (document_id, url, media_type, total, sha256)
                rows.append((*of, part_no, parts, content, effective, as_at))
                size += len(content)
    yield frame()


def _batch(bodies: Iterator[_Body]) -> Iterator[_Body]:
    """The next of ``bodies``, up to ``BATCH_BYTES`` or ``BATCH_DOCUMENTS``: one transaction's."""
    size: int = 0
    for count, body in enumerate(bodies, 1):
        yield body
        size += body.bytes
        if size >= BATCH_BYTES or count == BATCH_DOCUMENTS:
            return


def land_documents(
    run: Run,
    dataset: KnownDatasetName,
    documents: Iterable[Document],
    session: niquests.Session,
    *,
    media_types: Collection[str] = ("application/pdf",),
    workers: int = 1,
) -> list[Landed]:
    """Download ``documents`` into ``run`` and land those that are new or whose bytes changed.

    Every document given is asked for, unless the run's cache has it: leave out those that
    ``held_documents`` shows are held and that the source has not changed since. A download of the
    same bytes as the lake holds lands nothing. ``session`` is the source's: its hooks set the pace,
    its adapters the route; ``workers`` share it, so a hook that only sleeps lets each of them send
    at that pace: hold a lock over the sleep. ``media_types`` are those of ``MEDIA`` that the source
    may serve.

    Documents land in batches of ``BATCH_BYTES``, one transaction each. A document that is not there
    (404, 410) is logged and left out, so the index lists one the table lacks. Anything else that
    fails, a web page reached by a redirect included, ends the run: what has landed stays, what was
    downloaded is in the cache, and ``--resume`` goes on from both. An id given twice is a
    ``ValueError``.
    """
    name: str = table("raw", dataset, "documents")
    into: Path = run.dir(dataset) / "documents"
    into.mkdir(parents=True, exist_ok=True)
    have: dict[str, Held] = held_documents(dataset)
    with open_lake() as con:  # by this run itself: a later one may have landed other bytes since
        ours: frozenset[tuple[object, ...]] = frozenset(
            con.execute(
                f"select document_id, sha256 from {name} where {SOURCED_AT} = ? and part_no = 1",  # noqa: S608
                [run.sourced_at],
            ).fetchall()
        )
    suffixes: dict[str, str] = {suffix: media for media, suffix in MEDIA.items()}
    cached: dict[str, Path] = {}
    for path in into.glob("*.gz"):
        document_id: str = unquote(path.name.rpartition("_")[0].rpartition(".")[0])
        if (other := cached.setdefault(document_id, path)) != path:
            raise ValueError(f"{into}: {other.name} and {path.name}, but a run has one version")
    tally: Counter[str] = Counter()

    def once() -> Iterator[Document]:
        seen: set[str] = set()
        for document in documents:
            if document.id in seen:
                raise ValueError(f"{name}: {document.id} is listed twice")
            seen.add(document.id)
            yield document

    def fetch(document: Document) -> _Body | Document:
        path: Path | None = cached.get(document.id) or _download(
            session, document, into, media_types
        )
        if path is None:
            return document
        stem, _, stamped = path.name.removesuffix(".gz").rpartition("_")
        with gzip.open(path) as f:
            sha256: str = hashlib.file_digest(f, "sha256").hexdigest()
            size: int = f.tell()
        as_at: datetime = datetime.strptime(stamped, RUN_STAMP).replace(tzinfo=UTC)
        return _Body(document, path, suffixes[stem.rpartition(".")[2]], as_at, size, sha256)

    def changed(fetched: Iterable[_Body | Document]) -> Iterator[_Body]:
        for body in fetched:
            if isinstance(body, Document):
                tally["not there"] += 1
                logger.warning(f"{body.url}: not there, though the index lists it")
            elif (body.document.id, body.sha256) in ours or (
                (held := have.get(body.document.id)) and held.sha256 == body.sha256
            ):
                tally["unchanged"] += 1
            else:
                yield body

    rows: int = 0
    with ThreadPoolExecutor(workers) as pool:
        todo: Iterator[_Body] = changed(pool.map(fetch, once(), buffersize=2 * workers))
        while batch := [*_batch(todo)]:
            frame: pl.LazyFrame = stamp(
                register_io_source(partial(_rows, batch), schema=_BATCH),
                effective_date=pl.col("effective"),
                as_at=pl.col("as_at"),
                sourced_at=run.sourced_at,
            ).drop("effective", "as_at")
            parts: int = sum(-(-body.bytes // PART_BYTES) for body in batch)
            with open_lake("write") as con, transaction(con):
                claim(con, name, run.sourced_at, document_id=tuple(b.document.id for b in batch))
                rows += insert(con, name, frame, parts).rows
            tally["landed"] += len(batch)
            logger.info(f"{name}: {', '.join(f'{n:,} {what}' for what, n in tally.items())}")
    return [Landed(name, rows)] if tally["landed"] else []
