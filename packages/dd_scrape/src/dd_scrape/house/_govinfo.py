"""Printed House volumes that GPO has scanned, for the datasets made of them.

GPO lists the House's documents and committee prints in the tree its browse pages open
(``/wssearch/rb``), and serves of every package a MODS record, a PREMIS record with the size and
SHA-256 of each file, and a zip of all its files, which it builds when asked. A run walks the tree
(``listed``), reads the two records of each package whose title is of the dataset's series, lands
the index whole (``land_index``), and then takes the PDFs piece by piece and the page texts out of
the zips that are ready, each file checked against GPO's own hash (``land_scans``). It waits for no
zip: the texts GPO has not zipped are left for a later run.
See ``docs/sourcing/house/``.
"""

import gzip
import hashlib
import importlib.metadata
import json
import math
import os
import re
import time
import xml.etree.ElementTree as ET
import zipfile
import zlib
from collections.abc import Mapping, Sequence
from datetime import UTC, date, datetime
from email.utils import format_datetime, parsedate_to_datetime
from functools import partial
from glob import escape
from pathlib import Path
from threading import Lock
from typing import IO, Final, NamedTuple
from urllib.parse import quote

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
from dd_scrape._documents import MEDIA, Document, held_documents, land_documents
from dd_scrape._lineage import LINEAGE_SCHEMA, stamp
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
from duckdata import AS_AT_DATE, EFFECTIVE_DATE, LINEAGE, claim, current, open_lake
from duckdata.registry import KnownDatasetName, table

GPO: Final = "https://www.govinfo.gov"
CONTACT: Final = os.environ.get("DD_SCRAPE_CONTACT", "")
"""Appended to the User-Agent when set; no default address."""
PAUSE: Final = 3.0
"""Seconds from the start of one request to the next: GPO states no limit, and other datasets are
scraped from the same host."""
PASSES: Final = 3
"""At most this many walks of the browse tree until its counts hold still."""
PIECE: Final = 50 << 20
"""Bytes of a PDF to a request, a minute's worth: GPO sends 0.83 MB/s and has cut a response after
eight minutes."""
TAIL: Final = 4 << 20
"""Bytes from the end of a zip that hold its directory, 134 to a file."""
AGAIN: Final = 600.0
"""Seconds until a zip that was not ready is asked for again while PDFs are taken, twice as many
after each ask: GPO takes minutes, hours or for ever to build one, and keeps some for 25 minutes,
others for over six hours."""
ROUNDS: Final = 4
"""This often are the zips still wanted asked for once the PDFs are landed: many build meanwhile."""
SOON: Final = 60.0
"""Seconds a zip is left alone after any ask; GPO's ``Retry-After`` says 30."""
FEW: Final = 20
"""At most this many texts of a package are asked for one by one without being told to."""
MODS: Final = "{http://www.loc.gov/mods/v3}"
PREMIS: Final = "{info:lc/xmlns/premis-v2}"
LANDS: Final = {"application/pdf": "pdf", "text/xml": "alto"}
"""The formats landed as documents, each with GPO's folder of them, which a subset may name; the
other, ``image/gif``, is a thumbnail of each page."""
SERVED: Final = ("application/pdf", "application/xml")
"""As the web server names the same two."""

LISTING_ROWS: Final = pl.Schema(
    {
        "browse_path": pl.String(),
        "row_no": pl.Int32(),
        "package_id": pl.String(),
        "title": pl.String(),
        "browse_line1": pl.String(),
        "browse_line2": pl.String(),
        "publish_date": pl.String(),
        "pdf_file": pl.String(),
        "pdf_size": pl.String(),
        "as_at": LINEAGE_SCHEMA[AS_AT_DATE],
    }
)
PACKAGE_ROWS: Final = pl.Schema(
    {
        "package_id": pl.String(),
        "collection_code": pl.String(),
        "doc_class": pl.String(),
        "title": pl.String(),
        "date_issued": pl.Date(),
        "page_extent": pl.String(),
        "date_ingested": pl.Date(),
        "record_change_date": pl.Date(),
        "mods": pl.String(),
        "as_at": LINEAGE_SCHEMA[AS_AT_DATE],
    }
)
FILE_ROWS: Final = pl.Schema(
    {
        "package_id": pl.String(),
        "file_name": pl.String(),
        "media_type": pl.String(),
        "bytes": pl.Int64(),
        "sha256": pl.String(),
        "url": pl.String(),
        "as_at": LINEAGE_SCHEMA[AS_AT_DATE],
    }
)


class Shelf(NamedTuple):
    """A part of GPO's browse tree."""

    collection: str
    """``cdoc``, Congressional Documents, the Serial Set's included; ``cprt``, Committee Prints."""
    opens: re.Pattern[str]
    """Matches whole the path of each branch to open, at any depth below the collection."""


class Scan(NamedTuple):
    """A file to take, as the PREMIS record states it."""

    document: Document
    dest: Path
    """Where ``land_documents`` looks for it."""
    as_at: datetime
    bytes: int
    sha256: str


class Series(NamedTuple):
    """The volumes that make a dataset."""

    dataset: KnownDatasetName
    shelves: tuple[Shelf, ...]
    title: re.Pattern[str]
    """Found in the title of each package of the series, and of no other on the shelves."""
    about: str


_TURN: Final = Lock()
_LAST: Final[list[float]] = []
"""When the last request began, by ``time.monotonic``; empty before the first."""


def _paced(_: niquests.PreparedRequest | niquests.Response) -> None:
    """Wait until ``PAUSE`` after the last request began."""
    with _TURN:
        if _LAST:
            time.sleep(max(0.0, _LAST[0] + PAUSE - time.monotonic()))
        _LAST[:] = [time.monotonic()]


SESSION: Final = niquests.Session(
    headers={
        "User-Agent": f"dd-scrape/{importlib.metadata.version('dd-scrape')}"
        + (f" ({CONTACT})" if CONTACT else "")
    },
    timeout=180.0,
    hooks={"pre_request": [_paced, lambda req: logger.info(f"{req.method} {req.url}")]},
)
"""Without ``retries``, which would not wait their turn."""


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
        after: str = (e.response.headers.get("Retry-After") or "").partition(",")[0]
        return float(after) if after.isdigit() else 0.0
    return 0.0


_RETRY: Final = retry(
    stop=stop_after_attempt(8),
    wait=wait_exponential_jitter(multiplier=10, max=180) + wait_exception(_after),
    retry=retry_if_exception(_transient),
    before_sleep=lambda state: logger.warning(
        f"{state.outcome and state.outcome.exception()!r}; again in {state.upcoming_sleep:.0f} s"
    ),
    reraise=True,
)


@_RETRY
def _kept(
    into: Path, name: str, url: str, media_type: str, *, since: datetime | None = None
) -> RawFile | None:
    """``url`` as a gzip in ``into``, asked for once a run; ``None`` if not modified ``since``.

    A package GPO does not have is answered with a 200 and a web page, hence ``media_type``.
    """
    if held := sorted(into.glob(f"{escape(name)}_????????T??????Z.gz")):
        stamped: str = held[-1].name.removesuffix(".gz").rpartition("_")[2]
        return RawFile(held[-1], datetime.strptime(stamped, RUN_STAMP).replace(tzinfo=UTC))
    same: Path = into / f"{name}.unchanged"
    if same.exists():
        return None
    into.mkdir(parents=True, exist_ok=True)
    asked: dict[str, str] = (
        {"If-Modified-Since": format_datetime(since.astimezone(UTC), usegmt=True)} if since else {}
    )
    with SESSION.get(url, headers=asked, stream=True, allow_redirects=False) as resp:
        if since and resp.status_code == 304:
            same.touch()
            return None
        resp.raise_for_status()
        served: str = (resp.headers.get("Content-Type") or "").partition(";")[0]
        if resp.status_code != 200 or served != media_type:
            raise ValueError(f"{url}: HTTP {resp.status_code}, {served!r}, not {media_type}")
        modified: str = resp.headers.get("Last-Modified") or resp.headers.get("Date") or ""
        as_at: datetime = parsedate_to_datetime(modified).astimezone(UTC)
        dest: Path = into / f"{name}_{as_at:{RUN_STAMP}}.gz"
        part: Path = into / f"{name}.part"
        with gzip.open(part, "wb", compresslevel=3) as f:
            for chunk in resp.iter_content(1 << 20):
                f.write(chunk)
    part.replace(dest)
    return RawFile(dest, as_at)


def _nodes(file: RawFile) -> list[dict[str, object]]:
    """What a browse page holds below the branch it opens: branches, or packages."""
    with gzip.open(file.path) as sent:
        match json.load(sent):
            case {"childNodes": [*nodes]}:
                pass
            case _:
                raise ValueError(f"{file.path.name}: not a page of the browse tree")
    found: list[dict[str, object]] = []
    for node in nodes:
        match node:
            case {"nodeValue": {**value}, "childNodes": [], "books": []}:
                found.append({str(k): v for k, v in value.items()})
            case _:
                raise ValueError(f"{file.path.name}: {str(node)[:300]} is no node known")
    return found


def _branches(file: RawFile) -> list[tuple[str, int]]:
    """The path and the count of packages of each branch a browse page holds."""
    found: list[tuple[str, int]] = []
    for node in _nodes(file):
        match node:
            case {"browsePathAlias": str(path), "docCount": int(count)}:
                found.append((path, count))
            case _:
                raise ValueError(f"{file.path.name}: {str(node)[:300]} is no branch")
    return found


def _page(into: Path, path: str, name: str) -> RawFile:
    """The browse page of ``path``, a collection or a branch of it, kept as ``name``."""
    top: bool = "/" not in path
    url: str = f"{GPO}/wssearch/rb/{quote(path)}?fetchChildrenOnly={int(not top)}"
    if (file := _kept(into, quote(name, safe=""), url, "application/json")) is None:
        raise ValueError(f"{name}: no answer held")
    return file


def _text(value: object) -> str:
    """A browse line without its one ``span``."""
    return re.sub(r"^<span class=\"[\w -]+\">|</span>$", "", str(value or "")).strip()


def _packages(
    path: str, file: RawFile, nodes: Sequence[Mapping[str, object]], wanted: re.Pattern[str]
) -> list[tuple[object, ...]]:
    """Rows of ``LISTING_ROWS``: the packages among ``nodes`` with a title that is ``wanted``."""
    rows: list[tuple[object, ...]] = []
    for row_no, node in enumerate(nodes, 1):
        match node:
            case {"packageid": str(package_id), "title": str(title)}:
                pass
            case _:
                raise ValueError(f"{file.path.name}: {str(node)[:300]} is no package")
        if wanted.search(title):
            lines = (_text(node.get("browseline1")), _text(node.get("browseline2")))
            pdf = (node.get("pdffile", ""), node.get("pdfsize", ""))
            what = (package_id, title, *lines, node.get("publishdate", ""), *pdf)
            rows.append((path, row_no, *what, file.as_at))
    return rows


def listed(run: Run, series: Series) -> pl.DataFrame:
    """The packages of ``series``, as the browse pages list them, in the order of their ids.

    The tree is read branch by branch, for the better part of an hour, while GPO adds volumes. A
    page is kept under the count its branch had, and after the walk the top of the tree is read
    again: where a count has moved the walk is repeated, asking only for the branches whose counts
    differ, until one finds the tree as it was. A branch whose packages are not as many as its
    count is a ``ValueError``.
    """
    into: Path = run.dir(series.dataset) / "listing"
    rows: list[tuple[object, ...]] = []
    for collection, opens in series.shelves:
        top: RawFile = _page(into, collection, f"{collection}#0")
        for walk in range(1, PASSES + 1):
            found: list[tuple[object, ...]] = []
            seen: int = 0
            todo: list[tuple[str, int]] = [b for b in _branches(top) if opens.fullmatch(b[0])]
            while todo:
                path, count = todo.pop()
                file: RawFile = _page(into, f"{collection}/{path}", f"{collection}/{path}#{count}")
                nodes: list[dict[str, object]] = _nodes(file)
                if not any("packageid" in node for node in nodes):
                    below: list[tuple[str, int]] = _branches(file)
                    if (reached := sum(n for _, n in below)) != count:
                        logger.info(
                            f"{collection}/{path}: {reached:,} of {count:,} are in branches"
                        )
                    todo += [b for b in below if opens.fullmatch(b[0])]
                    continue
                if len(nodes) != count:
                    raise ValueError(f"{collection}/{path}: {len(nodes)} packages, not {count}")
                seen += count
                found += _packages(f"{collection}/{path}", file, nodes, series.title)
            again: RawFile = _page(into, collection, f"{collection}#{walk}")
            if _branches(again) == _branches(top):
                break
            logger.warning(f"{collection}: GPO's counts moved during walk {walk}")
            top = again
        else:
            raise ValueError(f"{collection}: GPO's counts moved in each of {PASSES} walks")
        logger.info(f"{collection}: {len(found)} of {seen:,} packages are of {series.dataset}")
        if not found:
            raise ValueError(f"{collection} lists nothing of {series.dataset}")
        rows += found
    frame = pl.DataFrame(rows, LISTING_ROWS, orient="row").sort("package_id", "browse_path")
    if twice := frame.filter(pl.col("package_id").is_duplicated())["package_id"].to_list():
        raise ValueError(f"listed twice: {', '.join(twice)}")
    return frame


def read_mods(package_id: str, file: RawFile) -> tuple[object, ...]:
    """A row of ``PACKAGE_ROWS``: what every record states, and the record itself as sent."""
    with gzip.open(file.path) as sent:
        body: bytes = sent.read()
    root: ET.Element = ET.fromstring(body)

    def first(path: str) -> str:
        """The first that is not empty, since GPO joins two records, its own and a library's."""
        for e in root.iterfind("/".join(f"{MODS}{step}" for step in path.split("/"))):
            if text := (e.text or "").strip():
                return text
        raise ValueError(f"{package_id}: its MODS has no {path}")

    if first("extension/accessId") != package_id:
        raise ValueError(f"{package_id}: its MODS is that of {first('extension/accessId')}")
    return (
        package_id,
        first("extension/collectionCode"),
        first("extension/docClass"),
        first("titleInfo/title"),
        date.fromisoformat(first("originInfo/dateIssued")),
        first("physicalDescription/extent"),
        date.fromisoformat(first("extension/dateIngested")),
        date.fromisoformat(first("recordInfo/recordChangeDate")),
        body.decode("utf-8-sig"),
        file.as_at,
    )


def read_premis(package_id: str, file: RawFile) -> list[tuple[object, ...]]:
    """Rows of ``FILE_ROWS``: each file GPO serves of the package, with its size and SHA-256.

    The record also lists the files of its archive, which it gives no name and does not serve, and
    what was done to each: those are left out. It can be of 70 MB, so it is read as a stream.
    """
    served: str = f"Public Access Rendition {GPO}/content/pkg/{package_id}/"
    rows: list[tuple[object, ...]] = []
    with gzip.open(file.path) as sent:
        for _, e in ET.iterparse(sent):
            if e.tag == f"{PREMIS}object" and (name := e.findtext(f".//{PREMIS}originalName")):
                traits: str = f"{PREMIS}objectCharacteristics/{PREMIS}"
                by: str = e.findtext(f"{traits}fixity/{PREMIS}messageDigestAlgorithm") or ""
                sha256: str = e.findtext(f"{traits}fixity/{PREMIS}messageDigest") or ""
                media_type: str = e.findtext(f".//{PREMIS}formatName") or ""
                at: str = e.findtext(f".//{PREMIS}contentLocationValue") or ""
                if (
                    by != "SHA-256"
                    or not re.fullmatch(r"[0-9a-f]{64}", sha256)
                    or media_type not in (*LANDS, "image/gif")
                    or not at.startswith(served)
                    or not at.endswith(f"/{name}")
                ):
                    raise ValueError(
                        f"{package_id}: its PREMIS has {name}, {media_type}, {by} {sha256}, {at}"
                    )
                size = int(e.findtext(f"{traits}size") or "")
                url: str = at.removeprefix("Public Access Rendition ")
                rows.append((package_id, name, media_type, size, sha256, url, file.as_at))
            if e.tag in (f"{PREMIS}object", f"{PREMIS}event"):
                e.clear()
    names: list[object] = [row[1] for row in rows]
    pdfs: int = sum(row[2] == "application/pdf" for row in rows)
    if pdfs != 1 or len({*names}) != len(names):
        raise ValueError(f"{package_id}: its PREMIS lists {pdfs} PDFs and {len(names)} files")
    return rows


def effective(issued: pl.Expr) -> pl.Expr:
    """``dd_effective_date``, by a package's ``package_id`` and ``title``: when it was issued.

    GPO dates a committee print by the first day of the period in its title, months before there
    was a report: that is the day after the period. It ends a fiscal year, in June, or a half year.
    """
    title: pl.Expr = pl.col("title")
    last: pl.Expr = pl.coalesce(
        title.str.extract(r"to (\w+ \d+, \d{4})"),
        "June 30, " + title.str.extract(r"Fiscal year (\d{4})"),
    )
    return (
        pl.when(pl.col("package_id").str.starts_with("CPRT-"))
        .then(last.str.to_date("%B %-d, %Y", strict=False) + pl.duration(days=1))
        .otherwise(issued)
    )


def land_index(run: Run, mode: Mode, series: Series) -> tuple[pl.DataFrame, list[Landed]]:
    """The listing, and the landings of it, of the packages' records and of their files' hashes.

    One transaction. ``if-changed`` leaves out the listing where its rows are those the lake has,
    and asks for a package's records only if modified since those held; if either of the two was,
    both are read again and land.
    """
    packages, files, listing = (
        table("raw", series.dataset, name) for name in ("packages", "files", "listing")
    )
    found: pl.DataFrame = listed(run, series)
    if any(landed(name, run) for name in (listing, packages)):
        return found, []
    held: dict[str, tuple[datetime, datetime]] = {}
    same: bool = False
    if mode == "if-changed":
        with open_lake() as con:
            had = pl.DataFrame(
                con.sql(f"select * exclude ({', '.join(LINEAGE)}) from {current(listing)}")  # noqa: S608
            )
            for package_id, *stamps in con.sql(
                f"select p.package_id, p.{AS_AT_DATE}, max(f.{AS_AT_DATE}) "  # noqa: S608
                f"from (from {current(packages)}) as p "
                f"join (from {current(files)}) as f using (package_id) group by all"
            ).fetchall():
                match package_id, stamps:
                    case str(), [datetime() as mods, datetime() as premis]:
                        held[package_id] = mods, premis
        same = had.sort("package_id").equals(found.drop("as_at"))
        if gone := sorted({*had["package_id"]} - {*found["package_id"]}):
            logger.warning(f"no longer listed, and still held: {', '.join(gone)}")
    into: Path = run.dir(series.dataset)
    records: list[tuple[object, ...]] = []
    hashes: list[tuple[object, ...]] = []
    for package_id in found["package_id"].to_list():
        url: str = f"{GPO}/metadata/pkg/{package_id}"
        ask_mods = partial(_kept, into / "mods", package_id, f"{url}/mods.xml", "application/xml")
        ask_premis = partial(
            _kept, into / "premis", package_id, f"{url}/premis.xml", "application/xml"
        )
        since: tuple[datetime, datetime] | None = held.get(package_id)
        mods: RawFile | None = ask_mods(since=since and since[0])
        premis: RawFile | None = ask_premis(since=since and since[1])
        if mods is None and premis is None:
            continue
        # one of the two has moved: the other is wanted too, as it is
        (into / "mods" / f"{package_id}.unchanged").unlink(missing_ok=True)
        (into / "premis" / f"{package_id}.unchanged").unlink(missing_ok=True)
        mods, premis = ask_mods(), ask_premis()
        if mods is None or premis is None:
            raise ValueError(f"{package_id}: no record held")
        records.append(read_mods(package_id, mods))
        hashes += read_premis(package_id, premis)
    dated: pl.DataFrame = pl.DataFrame(records, PACKAGE_ROWS, orient="row").with_columns(
        effective(pl.col("date_issued")).alias("effective")
    )
    served: pl.DataFrame = pl.DataFrame(hashes, FILE_ROWS, orient="row").join(
        dated.select("package_id", "effective"), on="package_id", maintain_order="left"
    )
    issued: pl.Expr = pl.col("publish_date").str.to_date("%B %-d, %Y")
    frames: dict[str, pl.DataFrame] = {packages: dated, files: served}
    if not same:
        frames[listing] = found.with_columns(effective(issued).alias("effective"))
    frames = {name: rows for name, rows in frames.items() if len(rows)}
    for name, rows in frames.items():
        if undated := rows.filter(pl.col("effective").is_null())["package_id"].unique().to_list():
            raise ValueError(f"{name}: no period in the title of {', '.join(undated)}")
    if not frames:
        return found, []
    done: list[Landed] = []
    with open_lake("write") as con, transaction(con):
        for name, rows in frames.items():
            units: dict[str, tuple[str, ...]] = (
                {} if name == listing else {"package_id": tuple(rows["package_id"].unique())}
            )
            claim(con, name, run.sourced_at, **units)
            landing: pl.LazyFrame = stamp(
                rows.lazy(),
                effective_date=pl.col("effective"),
                as_at=pl.col("as_at"),
                sourced_at=run.sourced_at,
            ).drop("as_at", "effective")
            done.append(insert(con, name, landing, len(rows)))
    return found, done


@_RETRY
def _piece(into: Path, scan: Scan) -> Path | None:
    """The next ``PIECE`` of a file, added to what ``into`` has of it; its path once it is whole."""
    part: Path = into / f"{scan.document.id}.part"
    if (have := part.stat().st_size if part.exists() else 0) >= scan.bytes:
        return part  # whole when the run was killed
    asked: dict[str, str] = {
        "Accept-Encoding": "identity",
        "Range": f"bytes={have}-{have + PIECE - 1}",
    }
    with SESSION.get(scan.document.url, headers=asked, stream=True, allow_redirects=False) as resp:
        if resp.status_code not in (404, 410):  # those are of this file, the others of the site
            resp.raise_for_status()
        served: str = (resp.headers.get("Content-Type") or "").partition(";")[0]
        if resp.status_code not in (200, 206) or served not in SERVED:
            raise ValueError(f"{scan.document.url}: HTTP {resp.status_code}, {served!r}")
        ranged: str = resp.headers.get("Content-Range") or resp.headers.get("Content-Length") or ""
        if ranged.rpartition("/")[2] != f"{scan.bytes}":
            raise ValueError(
                f"{scan.document.url}: {ranged}, not the {scan.bytes:,} B of its PREMIS record"
            )
        with part.open("ab" if resp.status_code == 206 else "wb") as f:
            for chunk in resp.iter_content(1 << 20):
                f.write(chunk)
    return part if part.stat().st_size >= scan.bytes else None


def _span(url: str, dest: Path, span: str) -> str:
    """Write the bytes ``span`` of the zip at ``url`` to ``dest``, each in its place.

    When GPO built the zip.
    """
    asked: dict[str, str] = {"Accept-Encoding": "identity", "Range": f"bytes={span}"}
    with SESSION.get(url, headers=asked, stream=True, allow_redirects=False) as resp:
        resp.raise_for_status()
        served: str = (resp.headers.get("Content-Type") or "").partition(";")[0]
        whole: str = f"bytes 0-/{resp.headers.get('Content-Length')}"
        placed: str = (
            (resp.headers.get("Content-Range") or "") if resp.status_code == 206 else whole
        )
        place: re.Match[str] | None = re.fullmatch(r"bytes (\d+)-\d*/(\d+)", placed)
        if served != "application/zip" or not place:
            raise ValueError(f"{url}: HTTP {resp.status_code}, {served!r}, {placed!r}")
        with dest.open("r+b" if dest.exists() else "wb") as f:
            f.truncate(int(place[2]))
            f.seek(int(place[1]))
            sent: int = sum(f.write(chunk) for chunk in resp.iter_content(1 << 20))
        if f"{sent}" != resp.headers.get("Content-Length"):
            raise niquests.exceptions.ConnectionError(f"{url}: {sent:,} B, a part of {span}")
        return resp.headers["Last-Modified"] or ""


def _checked(body: IO[bytes], scan: Scan) -> None:
    """Keep ``body`` as the gzip ``scan.dest``, if it has the size and the hash that GPO states.

    One that has not is of another version of the package than its records: a ``ValueError``.
    """
    part: Path = scan.dest.with_name(f"{scan.dest.name}.part")
    sha = hashlib.sha256()
    got: int = 0
    level: int = 0 if scan.document.id.endswith(".pdf") else 1  # a scan does not compress
    with part.open("wb") as raw:
        with gzip.GzipFile("", "wb", level, raw, scan.as_at.timestamp()) as f:
            while chunk := body.read(1 << 20):
                sha.update(chunk)
                got += len(chunk)
                f.write(chunk)
        raw.flush()
        os.fsync(raw.fileno())
    if (got, sha.hexdigest()) != (scan.bytes, scan.sha256):
        part.unlink()
        raise ValueError(
            f"{scan.document.id}: {got:,} B, not the {scan.bytes:,} of sha256 {scan.sha256} of its "
            "PREMIS record"
        )
    part.replace(scan.dest)


def _taken(into: Path, scan: Scan) -> bool:
    """Take the next piece of a file; whether that was the last, and the file is kept."""
    if (part := _piece(into, scan)) is None:
        return False
    try:
        with part.open("rb") as body:
            _checked(body, scan)
    finally:
        part.unlink()
    return True


def _unzipped(into: Path, package_id: str, texts: Sequence[Scan]) -> float | None:
    """Take the texts of a package from its zip, and of the zip only those.

    ``None`` once that is done, else the seconds to leave the zip alone. Asked for one it has not,
    GPO says 503 and builds it; asked for a range of one, it does not, so the first request is for
    the whole and is left unread. Anything that goes wrong with a zip is logged and not tried again
    here, so that no PDF waits for it: a later ask may find it mended. Only a refusal is raised.
    """
    zipped: Path = into / f"{package_id}.zip"
    url: str = f"{GPO}/content/pkg/{package_id}.zip"
    try:
        with SESSION.get(url, stream=True, allow_redirects=False) as resp:
            resp.raise_for_status()
        built: str = _span(url, zipped, f"-{TAIL}")
        with zipfile.ZipFile(zipped) as z:
            members: dict[str, zipfile.ZipInfo] = {Path(i.filename).name: i for i in z.infolist()}
            starts: list[int] = sorted(members[scan.document.id].header_offset for scan in texts)
            ends: list[int] = [i.header_offset for i in members.values()] + [z.start_dir]
        end: int = min(at for at in ends if at > starts[-1])
        if _span(url, zipped, f"{starts[0]}-{end - 1}") != built:
            logger.info(f"{package_id}: GPO built its zip anew while it was read")
            return SOON
        with zipfile.ZipFile(zipped) as z:
            for scan in texts:
                with z.open(members[scan.document.id]) as body:
                    _checked(body, scan)
    except (
        EOFError,
        KeyError,
        ValueError,
        niquests.exceptions.RequestException,
        zipfile.BadZipFile,
        zlib.error,
    ) as e:
        if refused(e):
            raise
        logger.info(f"{package_id}: no texts from its zip this time: {e!r}")
        return max(SOON, _after(e))
    finally:
        zipped.unlink(missing_ok=True)
    logger.info(f"{package_id}: {len(texts):,} texts from {end - starts[0]:,} B of its zip")
    return None


def lacking(
    series: Series, wanted: Sequence[str], held: Path
) -> tuple[dict[str, Scan], dict[str, list[Scan]]]:
    """The PDF and the page texts of each package of ``wanted`` that the lake lacks, newest first.

    ``wanted`` are package ids, each of both, or with the folder of one of ``LANDS`` after it, of
    that alone: ``{id}/pdf``, ``{id}/alto``. Whether the lake has a file is told by the hash in
    ``files``. ``held`` is where the run keeps them.
    """
    have: Mapping[str, str] = {k: v.sha256 for k, v in held_documents(series.dataset).items()}
    with open_lake() as con:
        rows = pl.DataFrame(con.sql(f"from {current(table('raw', series.dataset, 'files'))}"))
    folder: pl.Expr = pl.col("media_type").replace_strict(LANDS, default="")
    pdfs: dict[str, Scan] = {}
    texts: dict[str, list[Scan]] = {}
    for package_id, media_type, name, url, issued, as_at, size, sha256 in (
        rows.filter(
            pl.col("package_id").is_in([*wanted])
            | (pl.col("package_id") + "/" + folder).is_in([*wanted]),
            pl.col("media_type").is_in([*LANDS]),
            pl.col("sha256") != pl.col("file_name").replace_strict(have, default=""),
        )
        .sort(EFFECTIVE_DATE, "package_id", "file_name", descending=[True, False, False])
        .select("package_id", "media_type", "file_name", "url", *LINEAGE[:2], "bytes", "sha256")
        .iter_rows()
    ):
        dest: Path = held / f"{quote(name, safe='')}.{MEDIA[media_type]}_{as_at:{RUN_STAMP}}.gz"
        scan = Scan(Document(name, url, issued), dest, as_at, size, sha256)
        if media_type == "application/pdf":
            pdfs[package_id] = scan
        else:
            texts.setdefault(package_id, []).append(scan)
    return pdfs, texts


def land_scans(run: Run, series: Series, wanted: Sequence[str]) -> list[Landed]:
    """Land the files of ``wanted``, read as by ``lacking``, that the lake lacks or GPO replaced.

    What the run's cache holds lands first. Then come the PDFs, the newest reports' first, and after
    each piece of one a zip is asked for: if it is ready the texts of its package land, all or none.
    Then come the texts taken one by one, those of ``{id}/alto`` and the last few of a package, then
    ``ROUNDS`` rounds of the zips still wanted, and the run ends. Texts it lacks are in ``files``
    and not in ``documents``: the run resumed, or the next, asks for them.

    A file that is not as its record says is left out, and is a ``ValueError`` once the others have
    landed.
    """
    into: Path = run.dir(series.dataset) / "unchecked"
    held: Path = run.dir(series.dataset) / "documents"
    for path in (held, into):
        path.mkdir(parents=True, exist_ok=True)
    pdfs, texts = lacking(series, wanted, held)
    logger.info(
        f"{series.dataset}: {len(pdfs)} PDFs and the texts of {len(texts)} packages to take, "
        f"{sum(s.bytes for t in ([*pdfs.values()], *texts.values()) for s in t):,} B"
    )
    done: list[Landed] = []
    wrong: list[str] = []
    asked: dict[str, tuple[int, float, float]] = {}

    def land(scans: Sequence[Scan]) -> None:
        done.extend(
            land_documents(
                run, series.dataset, [s.document for s in scans], SESSION, media_types=[*LANDS]
            )
        )

    def took(scan: Scan) -> bool:
        """Take the next piece of a file; whether that was the last, or the file is wrong."""
        try:
            return _taken(into, scan)
        except ValueError as e:
            logger.error(f"{scan.document.id} is left out: {e}")
            wrong.append(scan.document.id)
            return True

    missing: dict[str, int] = {p: sum(not s.dest.exists() for s in t) for p, t in texts.items()}
    for package_id in [p for p, n in missing.items() if not n]:
        land(texts.pop(package_id))
    singly: list[str] = [p for p in texts if missing[p] <= FEW or f"{p}/alto" in wanted]
    zipped: dict[str, list[Scan]] = {p: t for p, t in texts.items() if p not in singly}

    def due(spacing: float) -> list[str]:
        """Those whose zip may be asked for, if asks are first ``spacing`` apart and then doubly.

        The one asked for the longest ago is first, and those not asked for yet are last.
        """
        now: float = time.monotonic()
        return sorted(
            (
                p
                for p in zipped
                if p not in asked
                or now - asked[p][1] >= max(asked[p][2], spacing * 2 ** (asked[p][0] - 1))
            ),
            key=lambda p: asked[p][1] if p in asked else math.inf,
        )

    def ask(package_id: str) -> None:
        """Land the texts of a package, if its zip is ready."""
        todo: list[Scan] = [scan for scan in zipped[package_id] if not scan.dest.exists()]
        wait: float | None = _unzipped(into, package_id, todo)
        if wait is not None:
            asked[package_id] = (
                asked.get(package_id, (0, 0.0, 0.0))[0] + 1,
                time.monotonic(),
                wait,
            )
            return
        land(zipped.pop(package_id))
        logger.info(f"{package_id}: its texts are landed, those of {len(zipped)} are left")

    cached_first = sorted(pdfs.items(), key=lambda item: not item[1].dest.exists())
    for left, (package_id, pdf) in zip(range(len(pdfs) - 1, -1, -1), cached_first, strict=True):
        whole: bool = pdf.dest.exists()
        while not whole:
            whole = took(pdf)
            for turn in due(AGAIN)[:1]:
                ask(turn)
        if pdf.dest.exists():
            land([pdf])
            logger.info(f"{package_id}: its PDF is landed, {left} are left")
    for package_id in singly:
        for scan in texts[package_id]:
            while not (scan.dest.exists() or took(scan)):
                pass
        if all(scan.dest.exists() for scan in texts[package_id]):
            land(texts[package_id])
            logger.info(f"{package_id}: its texts are landed, taken one by one")
    for _ in range(ROUNDS):
        for package_id in due(0.0):
            ask(package_id)
    if zipped:
        logger.warning(
            f"{series.dataset}: {sum(map(len, zipped.values())):,} page texts of {len(zipped)} "
            "packages are left, as GPO has no zip of them ready. Repeat with --resume in half an "
            "hour; for a zip GPO never builds, name the package with /alto after it, and its texts "
            f"are taken one by one: {', '.join(zipped)}"
        )
    if wrong:
        raise ValueError(
            f"not as the PREMIS records of this run say, so left out: {', '.join(wrong)}. If GPO "
            "has replaced the packages, a new run takes them"
        )
    return done


def dataset(series: Series) -> Dataset:
    """What ``dd_scrape.cli.DATASETS`` holds of ``series``."""

    def scrape(wanted: tuple[str, ...], run: Run, mode: Mode) -> list[Landed]:
        found, done = land_index(run, mode, series)
        ids: list[str] = found["package_id"].to_list()
        if strays := {token.partition("/")[0] for token in wanted} - {*ids}:
            raise ValueError(f"GPO lists no {', '.join(sorted(strays))} of this series")
        return done + land_scans(run, series, wanted or ids)

    def tasks(wanted: tuple[str, ...]) -> Sequence[Task]:
        return [Task("", partial(scrape, wanted))]

    def package(token: str) -> None:
        if not re.fullmatch(r"(SERIALSET|CPRT)-[\w-]+(/(pdf|alto))?", token):
            raise ValueError(token)

    return Dataset(
        series.about,
        tasks,
        subset=Subset(
            "packages by GPO's id; id/pdf is the PDF alone, id/alto the page texts one by one",
            package,
        ),
        clean=False,
        resumes=True,
        stops=True,
    )
