"""Printed House volumes that GPO has scanned, for the datasets made of them.

GPO lists the House's documents and committee prints in the tree its browse pages open
(``/wssearch/rb``), and serves of every package a MODS record, a PREMIS record with the size and
SHA-256 of each file, and a zip of all its files, which it builds when asked. A run walks the tree
(``listed``), reads the two records of each package whose title is of the dataset's series, lands
the index whole (``land_index``), and then takes the PDF and the page texts from the zips, each
file checked against GPO's own hash (``land_scans``).
See ``docs/sourcing/house/``.
"""

import gzip
import hashlib
import importlib.metadata
import json
import os
import re
import time
import xml.etree.ElementTree as ET
import zipfile
from collections import defaultdict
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
AHEAD: Final = 4
"""Zips asked for at a time: GPO takes 5 to 20 minutes and more to build one, several at once."""
AGAIN: Final = 60.0
"""Seconds between two rounds of asking whether a zip is ready."""
PATIENCE: Final = 2 * 3600.0
"""Seconds to wait for a zip before its files are asked for one by one, some 1,800 to a volume."""
MODS: Final = "{http://www.loc.gov/mods/v3}"
PREMIS: Final = "{info:lc/xmlns/premis-v2}"
LANDS: Final = ("application/pdf", "text/xml")
"""The formats landed as documents; the other, ``image/gif``, is a thumbnail of each page."""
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
        "date_issued": pl.Date(),
    }
)


class Shelf(NamedTuple):
    """A part of GPO's browse tree."""

    collection: str
    """``cdoc``, Congressional Documents, the Serial Set's included; ``cprt``, Committee Prints."""
    opens: re.Pattern[str]
    """Matches whole the path of each branch to open, at any depth below the collection."""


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


def read_premis(package_id: str, file: RawFile, issued: date) -> list[tuple[object, ...]]:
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
                rows.append((package_id, name, media_type, size, sha256, url, file.as_at, issued))
            if e.tag in (f"{PREMIS}object", f"{PREMIS}event"):
                e.clear()
    names: list[object] = [row[1] for row in rows]
    pdfs: int = sum(row[2] == "application/pdf" for row in rows)
    if pdfs != 1 or len({*names}) != len(names):
        raise ValueError(f"{package_id}: its PREMIS lists {pdfs} PDFs and {len(names)} files")
    return rows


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
        record: tuple[object, ...] = read_mods(package_id, mods)
        match record[4]:
            case date() as issued:
                hashes += read_premis(package_id, premis, issued)
        records.append(record)
    frames: dict[str, tuple[pl.DataFrame, pl.Expr]] = {
        packages: (pl.DataFrame(records, PACKAGE_ROWS, orient="row"), pl.col("date_issued")),
        files: (pl.DataFrame(hashes, FILE_ROWS, orient="row"), pl.col("date_issued")),
    }
    if not same:
        frames[listing] = found, pl.col("publish_date").str.to_date("%B %-d, %Y")
    frames = {name: (rows, effective) for name, (rows, effective) in frames.items() if len(rows)}
    if not frames:
        return found, []
    done: list[Landed] = []
    with open_lake("write") as con, transaction(con):
        for name, (rows, effective) in frames.items():
            units: dict[str, tuple[str, ...]] = (
                {} if name == listing else {"package_id": tuple(rows["package_id"].unique())}
            )
            claim(con, name, run.sourced_at, **units)
            landing: pl.LazyFrame = stamp(
                rows.lazy(),
                effective_date=effective,
                as_at=pl.col("as_at"),
                sourced_at=run.sourced_at,
            ).drop("as_at", *(["date_issued"] if name == files else []))
            done.append(insert(con, name, landing, len(rows)))
    return found, done


@_RETRY
def _built(package_id: str) -> bool:
    """Whether GPO has the zip of a package ready; asking for it is what starts GPO building it."""
    with SESSION.get(
        f"{GPO}/content/pkg/{package_id}.zip", headers={"Range": "bytes=0-0"}, stream=True
    ) as resp:
        if resp.status_code == 503:
            return False
        resp.raise_for_status()
        return True


@_RETRY
def _downloaded(into: Path, name: str, url: str, media_types: Sequence[str]) -> Path:
    """The file at ``url``, whole, as ``name`` in ``into``.

    A download that was cut goes on where it stopped, as long as the file is the one it began with:
    GPO builds a zip anew now and then, and its ``Last-Modified``, kept as the part's own time, is
    when.
    """
    dest: Path = into / name
    if dest.exists():
        return dest
    part: Path = into / f"{name}.part"
    have: int = part.stat().st_size if part.exists() else 0
    asked: dict[str, str] = {"Accept-Encoding": "identity"}
    if have:
        made: datetime = datetime.fromtimestamp(int(part.stat().st_mtime), UTC)
        asked |= {"Range": f"bytes={have}-", "If-Range": format_datetime(made, usegmt=True)}
    with SESSION.get(url, headers=asked, stream=True, allow_redirects=False) as resp:
        if resp.status_code == 416:
            part.unlink()
            raise niquests.exceptions.ConnectionError(f"{name}: {have:,} B held are no part of it")
        resp.raise_for_status()
        served: str = (resp.headers.get("Content-Type") or "").partition(";")[0]
        if resp.status_code not in (200, 206) or served not in media_types:
            raise ValueError(f"{url}: HTTP {resp.status_code}, {served!r}")
        if resp.status_code == 200:
            have = 0
        size: int = have + int(resp.headers["Content-Length"] or "")
        began: float = time.monotonic()
        try:
            with part.open("ab" if have else "wb") as f:
                for chunk in resp.iter_content(1 << 20):
                    f.write(chunk)
        finally:
            at: float = parsedate_to_datetime(resp.headers["Last-Modified"] or "").timestamp()
            os.utime(part, (at, at))
    if (got := part.stat().st_size) != size:
        raise niquests.exceptions.ConnectionError(f"{name}: {got:,} B of {size:,}")
    took: float = time.monotonic() - began
    logger.info(f"{name}: {got:,} B, {(got - have) / 1e6 / took:.2f} MB/s for {took:.0f} s")
    return part.replace(dest)


def _checked(body: IO[bytes], dest: Path, as_at: datetime, size: int, sha256: str) -> None:
    """Keep ``body`` as the gzip ``dest``, if it has the size and the hash that GPO states.

    One that has not is of another version of the package than its records: a ``ValueError``.
    """
    part: Path = dest.with_name(f"{dest.name}.part")
    sha = hashlib.sha256()
    got: int = 0
    level: int = 0 if ".pdf_" in dest.name else 1  # a scan does not compress
    with part.open("wb") as raw, gzip.GzipFile("", "wb", level, raw, as_at.timestamp()) as f:
        while chunk := body.read(1 << 20):
            sha.update(chunk)
            got += len(chunk)
            f.write(chunk)
    if (got, sha.hexdigest()) != (size, sha256):
        part.unlink()
        raise ValueError(
            f"{dest.name}: {got:,} B, not the {size:,} of sha256 {sha256} its PREMIS record "
            "states. If GPO has replaced the package, start a new run"
        )
    part.replace(dest)


def _fetch(
    into: Path,
    package_id: str,
    todo: Sequence[tuple[str, str, Path, datetime, int, str]],
    *,
    whole: bool,
) -> None:
    """Download the files ``todo`` of a package, name, url, destination, date, size and hash.

    In its zip if ``whole``, else one by one. ``into`` holds what is not checked yet.
    """
    if todo and whole:
        zipped: Path = _downloaded(
            into, f"{package_id}.zip", f"{GPO}/content/pkg/{package_id}.zip", ["application/zip"]
        )
        try:
            with zipfile.ZipFile(zipped) as z:
                members: dict[str, str] = {Path(path).name: path for path in z.namelist()}
                for name, _, dest, as_at, size, sha256 in todo:
                    with z.open(members[name]) as body:
                        _checked(body, dest, as_at, size, sha256)
        finally:
            zipped.unlink()
    elif todo:
        logger.warning(f"{package_id}: GPO has built no zip of it: its files are taken one by one")
        for name, url, dest, as_at, size, sha256 in todo:
            alone: Path = _downloaded(into, name, url, SERVED)
            try:
                with alone.open("rb") as body:
                    _checked(body, dest, as_at, size, sha256)
            finally:
                alone.unlink()


def land_scans(run: Run, series: Series, wanted: Sequence[str]) -> list[Landed]:
    """Land the PDF and the page texts of ``wanted`` that the lake lacks or GPO has replaced.

    Whether it has is told by the hash in ``files``, so an unchanged package costs no request. The
    small come first. The zips are asked for a few ahead, as GPO is slow to build them, and
    downloaded one at a time; each package lands on its own. The files of a zip that GPO has not
    built after ``PATIENCE`` are asked for one by one.
    """
    into: Path = run.dir(series.dataset)
    held: Path = into / "documents"
    for path in (held, into / "zips"):
        path.mkdir(parents=True, exist_ok=True)
    have: Mapping[str, str] = {k: v.sha256 for k, v in held_documents(series.dataset).items()}
    with open_lake() as con:
        rows = pl.DataFrame(con.sql(f"from {current(table('raw', series.dataset, 'files'))}"))
    lacks: pl.DataFrame = rows.filter(
        pl.col("package_id").is_in([*wanted]),
        pl.col("media_type").is_in([*LANDS]),
        pl.col("sha256") != pl.col("file_name").replace_strict(have, default=""),
    )
    kept: frozenset[str] = frozenset(path.name for path in held.glob("*.gz"))
    todo: defaultdict[str, list[tuple[str, str, Path, datetime, int, str]]] = defaultdict(list)
    for package_id, name, url, media_type, as_at, size, sha256 in lacks.select(
        "package_id", "file_name", "url", "media_type", AS_AT_DATE, "bytes", "sha256"
    ).iter_rows():
        dest: str = f"{quote(name, safe='')}.{MEDIA[media_type]}_{as_at:{RUN_STAMP}}.gz"
        if dest not in kept:
            todo[package_id].append((name, url, held / dest, as_at, size, sha256))
    sizes: pl.DataFrame = lacks.group_by("package_id").agg(pl.col("bytes").sum())
    waiting: list[str] = sizes.sort("bytes", "package_id")["package_id"].to_list()
    logger.info(f"{series.dataset}: {len(waiting)} packages to take, {lacks['bytes'].sum():,} B")
    done: list[Landed] = []
    asked: dict[str, float] = {}
    while waiting:
        taken: str = ""
        whole: bool = True
        for package_id in waiting[:AHEAD]:
            # each is asked for, whether one is ready or not, so that GPO builds on meanwhile
            first: float = asked.setdefault(package_id, time.monotonic())
            ready: bool = (
                not todo[package_id]
                or (into / "zips" / f"{package_id}.zip").exists()
                or _built(package_id)
            )
            if not taken and (ready or time.monotonic() - first > PATIENCE):
                taken, whole = package_id, ready
        if not taken:
            time.sleep(AGAIN)
            continue
        _fetch(into / "zips", taken, todo[taken], whole=whole)
        documents: list[Document] = [
            Document(*of)
            for of in lacks.filter(package_id=taken)
            .sort("file_name")
            .select("file_name", "url", EFFECTIVE_DATE)
            .iter_rows()
        ]
        done += land_documents(run, series.dataset, documents, SESSION, media_types=[*LANDS])
        waiting.remove(taken)
        logger.info(f"{taken}: landed, {len(waiting)} packages left")
    return done


def dataset(series: Series) -> Dataset:
    """What ``dd_scrape.cli.DATASETS`` holds of ``series``."""

    def scrape(wanted: tuple[str, ...], run: Run, mode: Mode) -> list[Landed]:
        found, done = land_index(run, mode, series)
        ids: list[str] = found["package_id"].to_list()
        if strays := {*wanted} - {*ids}:
            raise ValueError(f"GPO lists no {', '.join(sorted(strays))} of this series")
        return done + land_scans(run, series, wanted or ids)

    def tasks(wanted: tuple[str, ...]) -> Sequence[Task]:
        return [Task("", partial(scrape, wanted))]

    def package(token: str) -> None:
        if not re.fullmatch(r"(SERIALSET|CPRT)-[\w-]+", token):
            raise ValueError(token)

    return Dataset(
        series.about,
        tasks,
        subset=Subset("the packages to take the files of, by GPO's id", package),
        clean=False,
        resumes=True,
        stops=True,
    )
