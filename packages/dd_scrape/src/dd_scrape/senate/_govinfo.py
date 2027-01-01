"""What ``dd_scrape.senate.disbursements`` asks of govinfo, and of the Senate's own page.

One request at a time, three seconds from the start of one to the next. All that is asked for is
kept in the run's cache, a 304 and a package that is not there included, so a run that is resumed
or replayed asks for nothing twice.
"""

import gzip
import hashlib
import importlib.metadata
import json
import math
import os
import re
import time
import zipfile
from collections.abc import Iterator, Sequence
from datetime import UTC, datetime
from email.utils import format_datetime, parsedate_to_datetime
from pathlib import Path
from threading import Lock
from typing import IO, Final, Literal, NamedTuple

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

from dd_scrape import _proxy
from dd_scrape._run import RUN_STAMP, RawFile

GOVINFO: Final = "https://www.govinfo.gov"
PAUSE: Final = 3.0
"""Seconds from the start of a request to that of the next: other datasets ask the same host."""
WALKS: Final = 3
"""At most this many walks of the Serial Set, until its counts hold still."""
PIECE: Final = 50 << 20
"""Bytes of a file to a request, a minute's worth: GPO sends 0.8 MB a second and has cut a response
after eight minutes."""
TAIL: Final = 4 << 20
"""Bytes at the end of a zip that hold its directory, some 130 for each file."""
AHEAD: Final = 6
"""Zips asked for at a time: GPO takes 1 to 40 minutes to build one, several at once."""
AGAIN: Final = 120.0
"""Seconds until a zip that was not ready is asked for again."""
PATIENCE: Final = 2 * 3600.0
"""Seconds to wait for a zip before its texts are read one by one, which takes up to two hours."""
FEW: Final = 10
"""At most this many texts are read one by one at once. Also the packages that may have other files
than GPO's records say before a run ends: GPO replaces one now and then, not all."""
LISTED: Final = pl.Schema(
    {
        "browse_path": pl.String(),
        "row_no": pl.Int32(),
        "package_id": pl.String(),
        "title": pl.String(),
        "document": pl.String(),
        "publish_date": pl.String(),
        "pdf_size": pl.String(),
        "as_at": pl.Datetime("us", "UTC"),
    }
)
"""A row of ``serial_set``."""


class File(NamedTuple):
    """A file of a package, as its PREMIS record states it."""

    package_id: str
    name: str
    url: str
    media_type: str
    bytes: int
    sha256: str
    dest: Path
    """Its gzip in the cache, where ``land_documents`` looks for it."""
    as_at: datetime


_TURN: Final = Lock()
_LAST: Final[list[float]] = [-PAUSE]
"""When the last request began, by ``time.monotonic``."""


def _paced(_: niquests.PreparedRequest | niquests.Response) -> None:
    with _TURN:
        time.sleep(max(0.0, _LAST[0] + PAUSE - time.monotonic()))
        _LAST[0] = time.monotonic()


SESSION: Final = niquests.Session(
    headers={"User-Agent": f"dd-scrape/{importlib.metadata.version('dd-scrape')}"},
    timeout=180,
    hooks={"pre_request": [_paced]},
)
_proxy.mount(SESSION, "www.senate.gov")


def _transient(e: BaseException) -> bool:
    """Worth asking for again: a cut or dropped connection, a 408, a 429 or a 5xx.

    And a 403 of the Senate's, which answers one request with it and the next, a minute later, not.
    """
    if isinstance(e, niquests.exceptions.HTTPError) and e.response is not None:
        status: int = e.response.status_code or 0
        lone: bool = status == 403 and (e.response.url or "").startswith("https://www.senate.gov/")
        return lone or status in (408, 429) or status >= 500
    return isinstance(
        e,
        (
            niquests.exceptions.ChunkedEncodingError,
            niquests.exceptions.ConnectionError,
            niquests.exceptions.Timeout,
        ),
    )


def _after(e: BaseException) -> float:
    """The seconds a ``Retry-After`` asks for, 0 where there is none; GPO sends ``30, 15``."""
    if isinstance(e, niquests.exceptions.HTTPError) and e.response is not None:
        after: str = (e.response.headers.get("Retry-After") or "").partition(",")[0]
        return float(after) if after.isdigit() else 0.0
    return 0.0


PATIENTLY: Final = retry(
    stop=stop_after_attempt(8),
    wait=wait_exponential_jitter(multiplier=10, max=300) + wait_exception(_after),
    retry=retry_if_exception(_transient),
    before_sleep=lambda state: logger.warning(
        f"{state.outcome and state.outcome.exception()!r}; again in {state.upcoming_sleep:.0f} s"
    ),
    reraise=True,
)


@PATIENTLY
def ask(url: str, media_type: str, since: datetime | None = None) -> tuple[bytes, datetime] | None:
    """What is served at ``url`` and when it was last modified; ``None`` if not after ``since``.

    ``FileNotFoundError`` where nothing is: govinfo sends such a request on to its error page, the
    Senate to its own, and both answer that with a 200.
    """
    headers = (
        {"If-Modified-Since": format_datetime(since.astimezone(UTC), usegmt=True)} if since else {}
    )
    resp: niquests.Response = SESSION.get(url, headers=headers, allow_redirects=False)
    resp.raise_for_status()
    if resp.status_code == 304:
        return None
    if resp.is_redirect:
        raise FileNotFoundError(f"{url}: sent on to {resp.headers.get('Location')}")
    served: str = (resp.headers.get("Content-Type") or "").partition(";")[0]
    if resp.status_code != 200 or served != media_type or not resp.content:
        raise ValueError(
            f"{url}: HTTP {resp.status_code}, {len(resp.content or b''):,} B of {served!r}, "
            f"not {media_type}"
        )
    as_at = resp.headers.get("Last-Modified") or resp.headers["Date"]  # a page has no former
    return resp.content, parsedate_to_datetime(as_at).astimezone(UTC)


def kept(
    into: Path, stem: str, url: str, media_type: str, since: datetime | None = None
) -> RawFile | None:
    """``ask``, the answer kept in ``into``: a run that is resumed, or replayed, has it from there.

    So for a 304 and for a package that is not there, files without a stamp in their names.
    """
    absent, unchanged = into / f"{stem}.absent", into / f"{stem}.unchanged"
    if held := sorted(into.glob(f"{stem}_*T*Z.gz")):
        stamped: str = held[0].name.removesuffix(".gz").rpartition("_")[2]
        return RawFile(held[0], datetime.strptime(stamped, RUN_STAMP).replace(tzinfo=UTC))
    if unchanged.exists():
        return None
    if absent.exists():
        raise FileNotFoundError(f"{url}: not there when this run began")
    into.mkdir(parents=True, exist_ok=True)
    try:
        answer: tuple[bytes, datetime] | None = ask(url, media_type, since)
    except FileNotFoundError:
        absent.touch()
        raise
    if answer is None:
        unchanged.touch()
        return None
    body, as_at = answer
    part: Path = into / f"{stem}.part"
    part.write_bytes(gzip.compress(body, 6, mtime=as_at.timestamp()))
    return RawFile(part.replace(into / f"{stem}_{as_at:{RUN_STAMP}}.gz"), as_at)


def _nodes(into: Path, path: str, stem: str) -> tuple[list[dict[str, object]], datetime]:
    """What GPO's browse pages have below ``path``, and when that was sent."""
    url: str = f"{GOVINFO}/wssearch/rb/{path}"
    if (file := kept(into, stem, url, "application/json")) is None:
        raise ValueError(f"{url}: HTTP 304 without a date given")
    found: list[dict[str, object]] = []
    match json.loads(gzip.decompress(file.path.read_bytes())):
        case {"childNodes": [*nodes]}:
            for node in nodes:
                match node:
                    case {"nodeValue": {**value}}:
                        found.append({str(k): v for k, v in value.items()})
                    case _:
                        raise ValueError(f"{url}: a node {str(node)[:300]}")
        case _:
            raise ValueError(f"{url}: no page of the browse tree")
    return found, file.as_at


def serial_set(into: Path, had: pl.DataFrame) -> pl.DataFrame:
    """The packages in the Serial Set's volumes of Senate documents, rows of ``LISTED``.

    GPO's browse pages list the Congresses, the volumes of each with the number of their packages,
    and the packages. That is some 2,300 requests, two hours, in which GPO may add scans: the
    Congresses are read again at the end, and where a count has moved so is what is below it. Of
    ``had``, an earlier such list, the rows of a volume that still has as many are taken over, and
    the volume is not asked for.
    """

    def branches(nodes: list[dict[str, object]]) -> list[tuple[str, str, int]]:
        """The address, the path and the number of packages of each."""
        found: list[tuple[str, str, int]] = []
        for node in nodes:
            match node:
                case {"browsePathAlias": str(at), "browsePath": str(path), "docCount": int(count)}:
                    found.append((at, path, count))
                case _:
                    raise ValueError(f"{str(node)[:300]}: no branch of the browse tree")
        return found

    held: dict[str, pl.DataFrame] = {
        rows["browse_path"][0]: rows for rows in had.partition_by("browse_path")
    }
    top: list[tuple[str, str, int]] = branches(
        _nodes(into, "serialset?fetchChildrenOnly=0", "top0")[0]
    )
    for walk in range(1, WALKS + 1):
        frames: list[pl.DataFrame] = []
        moved: list[str] = []
        for congress, of, count in top:
            number: str = of.partition(";")[0]
            volumes = branches(
                _nodes(into, f"serialset/{congress}?fetchChildrenOnly=1", f"{number}-{count}")[0]
            )
            if sum(n for *_, n in volumes) != count:
                moved.append(of)
            for at, path, size in volumes:
                if not re.search(r"Serial No\. \S+ - [^;]*Senate (Miscellaneous )?Documents", path):
                    continue
                if (rows := held.get(path)) is not None and rows.height == size:
                    frames.append(rows)
                    continue
                digest: str = hashlib.sha256(at.encode()).hexdigest()[:12]
                nodes, as_at = _nodes(
                    into, f"serialset/{at}?fetchChildrenOnly=1", f"{number}-{digest}-{size}"
                )
                if len(nodes) != size:
                    moved.append(path)
                found: list[tuple[object, ...]] = []
                for row_no, node in enumerate(nodes, 1):
                    match node:
                        case {
                            "packageid": str(package_id),
                            "title": str(title),
                            "browseline1": str(line),
                            "publishdate": str(published),
                            "pdfsize": str(pdf_size),
                        }:
                            document: str = re.sub(r"<[^>]+>", "", line).strip()
                            what = (package_id, title, document, published, pdf_size)
                            found.append((path, row_no, *what, as_at))
                        case _:
                            raise ValueError(f"{path}: a package {str(node)[:300]}")
                frames.append(pl.DataFrame(found, LISTED, orient="row"))
            logger.info(f"Serial Set, Congress {number}: {len(frames):,} volumes so far")
        again = branches(_nodes(into, "serialset?fetchChildrenOnly=0", f"top{walk}")[0])
        if again == top and not moved:
            return pl.concat([LISTED.to_frame(), *frames])
        logger.warning(f"the Serial Set has moved during walk {walk}: {moved or 'its counts'}")
        top = again
    raise ValueError(f"the Serial Set has moved in each of {WALKS} walks: start a new run")


@PATIENTLY
def _piece(file: File, part: Path) -> Literal["more", "whole", "other"]:
    """Add the next ``PIECE`` of ``file`` to ``part``; ``other`` if GPO has another there, or none.

    So a killed run goes on inside a file, and no response is long enough to be cut.
    """
    have: int = part.stat().st_size if part.exists() else 0
    if have == file.bytes:
        return "whole"
    asked: dict[str, str] = {
        "Accept-Encoding": "identity",
        "Range": f"bytes={have}-{have + PIECE - 1}",
    }
    with SESSION.get(file.url, headers=asked, stream=True, allow_redirects=False) as resp:
        if resp.is_redirect or resp.status_code in (404, 410, 416):
            return "other"
        resp.raise_for_status()
        whole: str = resp.headers.get("Content-Range") or resp.headers.get("Content-Length") or ""
        if whole.rpartition("/")[2] != f"{file.bytes}":
            return "other"
        with part.open("ab" if resp.status_code == 206 else "wb") as f:
            for chunk in resp.iter_content(1 << 20):
                f.write(chunk)
    return "whole" if part.stat().st_size == file.bytes else "more"


def _checked(body: IO[bytes], file: File) -> bool:
    """Keep ``body`` as ``file.dest`` if it has the size and the hash of GPO's record."""
    part: Path = file.dest.with_name(f"{file.dest.name}.part")
    sha256 = hashlib.sha256()
    size: int = 0
    level: int = 0 if file.media_type == "application/pdf" else 1  # a scan does not compress
    with part.open("wb") as raw:
        with gzip.GzipFile("", "wb", level, raw, file.as_at.timestamp()) as f:
            while chunk := body.read(1 << 20):
                sha256.update(chunk)
                size += f.write(chunk)
        raw.flush()
        os.fsync(raw.fileno())  # or a power loss could leave a file --resume would keep
    if (size, sha256.hexdigest()) != (file.bytes, file.sha256):
        part.unlink()
        return False
    part.replace(file.dest)
    return True


@PATIENTLY
def _zipped(package_id: str, dest: Path, span: str = "") -> str:
    """When GPO built the zip of a package, or nothing where it is not ready: asking starts that.

    With ``span``, the bytes it names go to ``dest``, each in its place. Without, nothing is read:
    asking for a part of a zip does not get it built.
    """
    url: str = f"{GOVINFO}/content/pkg/{package_id}.zip"
    asked: dict[str, str] = {"Accept-Encoding": "identity"}
    if span:
        asked["Range"] = f"bytes={span}"
    with SESSION.get(url, headers=asked, stream=True, allow_redirects=False) as resp:
        if resp.status_code == 503:
            return ""
        resp.raise_for_status()
        served: str = (resp.headers.get("Content-Type") or "").partition(";")[0]
        size: int = int(resp.headers.get("Content-Length") or 0)
        whole: str = f"bytes 0-{size - 1}/{size}"  # of one smaller than the span asked for
        placed: str = resp.headers.get("Content-Range") or whole
        place = re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)", placed)
        if served != "application/zip" or not place:
            raise ValueError(f"{url}: HTTP {resp.status_code}, {served!r}, {placed!r}")
        if span:
            first, last, size = (int(n) for n in place.groups())
            with dest.open("r+b" if dest.exists() else "wb") as f:
                f.truncate(size)
                f.seek(first)
                got: int = sum(f.write(chunk) for chunk in resp.iter_content(1 << 20))
            if got != last - first + 1:
                raise niquests.exceptions.ConnectionError(f"{url}: {got:,} B of {span}")
        return resp.headers.get("Last-Modified") or ""


def _texts(into: Path, files: Sequence[File]) -> list[File] | None:
    """Take ``files``, all of one package, from its zip; those GPO has others of, or ``None``.

    ``None`` is a zip that is not ready. Of the zip only its directory and the span of ``files``
    are read: most of it is the PDF.
    """
    package_id: str = files[0].package_id
    dest: Path = into / f"{package_id}.zip"
    dest.unlink(missing_ok=True)
    if not _zipped(package_id, dest) or not (built := _zipped(package_id, dest, f"-{TAIL}")):
        return None
    with zipfile.ZipFile(dest) as z:
        places: dict[str, zipfile.ZipInfo] = {Path(i.filename).name: i for i in z.infolist()}
        starts: list[int] = [*sorted(i.header_offset for i in places.values()), z.start_dir]
    there: list[File] = [file for file in files if file.name in places]
    if there:
        at: list[int] = [places[file.name].header_offset for file in there]
        end: int = next(start for start in starts if start > max(at))
        if _zipped(package_id, dest, f"{min(at)}-{end - 1}") != built:
            return None  # built anew between the two
    others: list[File] = [file for file in files if file.name not in places]
    with zipfile.ZipFile(dest) as z:
        for file in there:
            with z.open(places[file.name]) as body:
                if not _checked(body, file):
                    others.append(file)
    dest.unlink()
    return others


def taken(into: Path, files: Sequence[File]) -> Iterator[list[File]]:
    """Bring ``files`` into the cache, in their order, and yield them in lots to land.

    One request after the other: a piece of a PDF, then a round of asking for the zips of the next
    ``AHEAD`` scans, whose texts are many and small. A zip that GPO does not build is given up
    after the last PDF, and its texts are read one by one. Only a file with the hash of GPO's record
    is kept: of one that GPO has replaced since, the run lands nothing, and ends with a
    ``ValueError`` once it has all others.
    """
    into.mkdir(parents=True, exist_ok=True)
    others: list[File] = []

    def alone(file: File) -> list[File]:
        """``file`` once it is whole and checked."""
        part: Path = into / f"{file.name}.part"
        if (state := _piece(file, part)) == "more":
            return []
        if state == "whole":
            with part.open("rb") as body:
                good: bool = _checked(body, file)
        else:
            good = False
        part.unlink(missing_ok=True)
        if not good:
            others.append(file)
        return [file]

    yield [file for file in files if file.dest.exists()]
    singles: list[File] = []
    texts: dict[str, list[File]] = {}
    for file in files:
        if not file.dest.exists():
            scan: bool = file.media_type == "text/xml"
            (texts.setdefault(file.package_id, []) if scan else singles).append(file)
    asked: dict[str, tuple[float, float]] = {}
    while singles or texts:
        if singles and (done := alone(singles[0])):
            singles.pop(0)
            yield [file for file in done if file.dest.exists()]
        now: float = time.monotonic()
        late: list[str] = [p for p in texts if p in asked and now - asked[p][0] > PATIENCE]
        turn: list[str] = [p for p in texts if p not in late][:AHEAD]
        for package_id in turn + ([] if singles else late[:1]):
            first, last = asked.get(package_id, (now, -math.inf))
            if len(texts[package_id]) <= FEW or package_id in late:
                for file in texts[package_id]:
                    while not alone(file):
                        pass
                    if file in others:
                        break  # the package is another by now
            elif time.monotonic() - last < AGAIN:
                continue
            elif (strays := _texts(into, texts[package_id])) is None:
                asked[package_id] = first, time.monotonic()
                continue
            else:
                others += strays
            yield [file for file in texts.pop(package_id) if file.dest.exists()]
            logger.info(f"{len(singles)} files to read, and the texts of {len(texts)} scans")
        if len({file.package_id for file in others}) > FEW:
            break
        if texts and not singles:
            time.sleep(PAUSE)
    if others:
        raise ValueError(
            "GPO has replaced packages since this run read their records: scrape --if-changed for "
            + ", ".join(sorted({file.package_id for file in others}))
        )
