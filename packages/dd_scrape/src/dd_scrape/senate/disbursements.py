"""The Report of the Secretary of the Senate into ``lake.raw.senate.disbursements``.

The Senate's page names the reports since April 2011, packages of GPO's govinfo; the scans of
older ones are packages that no page lists (``SERIAL_SET``). A run reads that page and the two
records of every package, its catalogue entry (MODS) and the size and SHA-256 of its files
(PREMIS), and lands them together. Then it lands the files the lake lacks, those whose hash is not
the one recorded.
See ``docs/sourcing/senate/RSS_report_of_the_secretary_of_the_senate.md``.
"""

import gzip
import html
import importlib.metadata
import re
import time
from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta
from email.utils import parsedate_to_datetime
from functools import partial
from itertools import pairwise
from pathlib import Path
from threading import Lock
from typing import Final, NamedTuple
from xml.etree import ElementTree as ET

import niquests
import polars as pl
from loguru import logger
from tenacity import retry, retry_if_exception, stop_after_attempt, wait_exponential_jitter

from dd_flock.staging import transaction
from dd_scrape import _proxy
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
from dd_scrape.senate._serial_set import SERIAL_SET
from duckdata import AS_AT_DATE, EFFECTIVE_DATE, LINEAGE, claim, current, open_lake
from duckdata.registry import KnownDatasetName, table

NAME: Final[KnownDatasetName] = "senate.disbursements"
REPORT_FILES: Final = table("raw", NAME, "report_files")
PACKAGES: Final = table("raw", NAME, "packages")
PACKAGE_FILES: Final = table("raw", NAME, "package_files")

PAGE: Final = "https://www.senate.gov/legislative/common/generic/report_secsen.htm"
PAGE_ID: Final = "report_secsen.htm"
"""The page's ``document_id``; every other is the name of a file in ``package_files``."""
GOVINFO: Final = "https://www.govinfo.gov"
MODS: Final = "{http://www.loc.gov/mods/v3}"
PREMIS: Final = "{info:lc/xmlns/premis-v2}"
FILES: Final = pl.Schema(
    {
        "package_id": pl.String(),
        "file_name": pl.String(),
        "url": pl.String(),
        "media_type": pl.String(),
        "bytes": pl.Int64(),
        "sha256": pl.String(),
        "format_key": pl.String(),
        "format_note": pl.String(),
        "signer": pl.String(),
        "object_id": pl.String(),
    }
)
DATES: Final = pl.Schema({"effective": pl.Date(), "as_at": pl.Datetime("us", "UTC")})
"""What ``stamp`` makes a row's lineage of."""
KEPT: Final = ("application/pdf", "text/html")
"""The files landed as documents: not a scan's thumbnails, nor its OCR by page, which its PDF has
as text."""
_TURN: Final = Lock()


class Package(NamedTuple):
    """One package, its two records read and checked against each other."""

    id: str
    issued: date
    """``dd_effective_date`` of all its rows."""
    mods: str
    mods_as_at: datetime
    files: pl.DataFrame
    """``FILES``."""
    files_as_at: datetime


def _paced(_: niquests.PreparedRequest | niquests.Response) -> None:
    with _TURN:  # held while it sleeps: one request in three seconds, of whichever host
        time.sleep(3)


SESSION: Final = niquests.Session(
    headers={"User-Agent": f"dd-scrape/{importlib.metadata.version('dd-scrape')}"},
    timeout=120,
    hooks={"pre_request": [_paced]},
)
_proxy.mount(SESSION, "www.senate.gov")


@retry(
    stop=stop_after_attempt(4),
    wait=wait_exponential_jitter(multiplier=5, max=120),
    retry=retry_if_exception(
        lambda e: isinstance(e, niquests.exceptions.RequestException) and not refused(e)
    ),
    reraise=True,
)
def ask(url: str, since: datetime | None = None) -> tuple[bytes, datetime] | None:
    """What is served at ``url`` and when it was last modified; ``None`` if not after ``since``.

    ``FileNotFoundError`` where nothing is: govinfo sends such a request on to its error page, the
    Senate to its own, and both answer that with a 200.
    """
    headers = {"If-Modified-Since": f"{since:%a, %d %b %Y %H:%M:%S} GMT"} if since else {}
    resp: niquests.Response = SESSION.get(url, headers=headers, allow_redirects=False)
    resp.raise_for_status()
    if resp.status_code == 304:
        return None
    if resp.is_redirect:
        raise FileNotFoundError(f"{url}: sent on to {resp.headers.get('Location')}")
    if resp.status_code != 200 or not resp.content:
        raise ValueError(f"{url}: HTTP {resp.status_code}, {len(resp.content or b''):,} B")
    as_at = resp.headers.get("Last-Modified") or resp.headers["Date"]  # the page has no former
    return resp.content, parsedate_to_datetime(as_at).astimezone(UTC)


def kept(into: Path, stem: str, url: str, since: datetime | None = None) -> RawFile | None:
    """``ask``, the answer kept in ``into``: a run that is resumed, or replayed, has it from there.

    So for a package that is not there, a name without a stamp.
    """
    absent: Path = into / f"{stem}.absent"
    if held := sorted(into.glob(f"{stem}_*T*Z.gz")):
        stamped: str = held[0].name.removesuffix(".gz").rpartition("_")[2]
        return RawFile(held[0], datetime.strptime(stamped, RUN_STAMP).replace(tzinfo=UTC))
    if absent.exists():
        raise FileNotFoundError(f"{url}: not there when this run began")
    into.mkdir(parents=True, exist_ok=True)
    try:
        answer: tuple[bytes, datetime] | None = ask(url, since)
    except FileNotFoundError:
        absent.touch()
        raise
    if answer is None:
        return None
    body, as_at = answer
    part: Path = into / f"{stem}.part"
    part.write_bytes(gzip.compress(body, 6, mtime=as_at.timestamp()))
    return RawFile(part.replace(into / f"{stem}_{as_at:{RUN_STAMP}}.gz"), as_at)


def read_page(page: str) -> pl.DataFrame:
    """The PDFs the Senate's page lists, a row each, newest report first.

    A ``ValueError`` for a report not in the form all have, and for a half-year left out.
    """
    text: str = re.sub(r"(?s)<!--.*?-->", "", page)
    rows: list[tuple[str, str, str, str, str, str]] = []
    spans: list[tuple[date, date]] = []
    for details, period, files in re.findall(
        r'(?s)<p class="contentsubtitle">\s*<a href="([^"]+)">([^<]+)</a>\s*</p>\s*'
        r'<div style="margin-left: 20px;">(.*?)</div>',
        text,
    ):
        label: str = " ".join(html.unescape(period).split())
        begins, ends = (
            datetime.strptime(day, "%B %d, %Y").date()  # noqa: DTZ007
            for day in label.split(" to ")
        )
        spans.append((begins, ends))
        for url, package_id, name, size in re.findall(
            rf'<a href="({re.escape(GOVINFO)}/content/pkg/([\w-]+)/pdf/[\w-]+\.pdf)">'
            r"(Full Report|Part [IVX]+)</a>\s*\(([\d.]+ [KMG]B)\)",
            files,
        ):
            rows.append((package_id, label, html.unescape(details), name, url, size))
        if f"/{rows[-1][0]}/" not in details or rows[-1][1] != label:
            raise ValueError(f"{PAGE}: {label}: its links are not of the package in {details}")
    links: int = len(re.findall(r'href="[^"]*/content/pkg/', text))
    if not rows or links != len(rows) or len({*rows}) != len(rows):
        raise ValueError(f"{PAGE}: {links} links to PDFs, {len(rows)} of them in the form known")
    for (begins, _), (_, before) in pairwise(spans):
        if begins != before + timedelta(days=1):
            raise ValueError(f"{PAGE}: no report between {before} and {begins}")
    return pl.DataFrame(
        rows,
        pl.Schema(
            dict.fromkeys(
                ("package_id", "period", "details_url", "file_label", "url", "file_size"),
                pl.String(),
            )
        ),
        orient="row",
    )


def read_package(package_id: str, mods: RawFile, premis: RawFile) -> Package:
    """A package from its two records.

    A ``ValueError`` where either is not of the form known, or they name other files to read: GPO
    replaced the package between the two requests.
    """

    def text(element: ET.Element, *path: str) -> str:
        found: str = (element.findtext("/".join(f"{PREMIS}{p}" for p in path)) or "").strip()
        if not found:
            raise ValueError(f"{premis.path}: a file without {path[-1]}")
        return found

    def files() -> Iterator[tuple[str | int | None, ...]]:
        with gzip.open(premis.path) as f:
            for _, element in ET.iterparse(f):
                if element.tag == f"{PREMIS}event":  # the most of it: GPO's own handling
                    element.clear()
                if element.tag != f"{PREMIS}object":
                    continue
                if element.find(f"{PREMIS}originalName") is not None:  # else not a public file
                    of = "objectCharacteristics"
                    url: str = text(element, "storage", "contentLocation", "contentLocationValue")
                    name: str = text(element, "originalName")
                    if (
                        not re.fullmatch(
                            rf"Public Access Rendition {GOVINFO}/content/pkg/{package_id}/\w+/"
                            + re.escape(name),
                            url,
                        )
                        or text(element, of, "fixity", "messageDigestAlgorithm") != "SHA-256"
                    ):
                        raise ValueError(f"{premis.path}: {name} at {url!r}, not a file to read")
                    signer = f"{PREMIS}signatureInformation/{PREMIS}signature/{PREMIS}signer"
                    yield (
                        package_id,
                        name,
                        url.rpartition(" ")[2],
                        text(element, of, "format", "formatDesignation", "formatName"),
                        int(text(element, of, "size")),
                        text(element, of, "fixity", "messageDigest").lower(),
                        text(element, of, "format", "formatRegistry", "formatRegistryKey"),
                        text(element, of, "format", "formatNote"),
                        element.findtext(signer) or None,
                        text(element, "objectIdentifier", "objectIdentifierValue"),
                    )
                element.clear()

    sent: str = gzip.decompress(mods.path.read_bytes()).decode()
    try:
        root: ET.Element = ET.fromstring(sent)
        rows = pl.DataFrame([*files()], FILES, orient="row")
    except ET.ParseError as e:
        raise ValueError(f"{package_id}: {e}") from e
    named: str | None = root.findtext(f"{MODS}recordInfo/{MODS}recordIdentifier")
    issued: str | None = root.findtext(f"{MODS}originInfo/{MODS}dateIssued[@encoding='w3cdtf']")
    if named != package_id or issued is None:
        raise ValueError(f"{mods.path}: the record of {named}, issued {issued}")
    urls = {u.text for u in root.iter(f"{MODS}url") if u.get("access") == "raw object"}
    listed = {*rows.filter(pl.col("media_type").is_in(KEPT))["url"]}
    # the MODS of CDOC-118sdoc13 names none
    if (urls and urls != listed) or not listed or rows["file_name"].n_unique() != rows.height:
        raise ValueError(
            f"{package_id}: MODS and PREMIS name other files, {sorted(listed ^ {*map(str, urls)})}"
        )
    return Package(package_id, date.fromisoformat(issued), sent, mods.as_at, rows, premis.as_at)


def packages(into: Path, listed: frozenset[str], mode: Mode) -> Iterator[Package]:
    """Every package, read from govinfo; with ``if-changed`` those whose records have changed.

    Besides those the page lists, the ``CDOC-`` package of the same document where govinfo has
    one, and ``SERIAL_SET``.
    """

    def held(name: str) -> dict[str, datetime]:
        if mode == "from-scratch":
            return {}
        with open_lake() as con:
            dated = con.sql(f"select distinct package_id, {AS_AT_DATE} from {current(name)}")  # noqa: S608
            return dict(pl.DataFrame(dated).iter_rows())

    mods_held, files_held = held(PACKAGES), held(PACKAGE_FILES)
    twins = [package_id.removeprefix("GPO-") for package_id in sorted(listed, reverse=True)]
    ids = [*sorted(listed, reverse=True), *twins, *SERIAL_SET]
    for done, package_id in enumerate(ids):
        if done % 25 == 0:
            logger.info(f"{done} of {len(ids)} packages asked for")
        at: str = f"{GOVINFO}/metadata/pkg/{package_id}"
        mods_in, premis_in = into / "mods", into / "premis"
        try:
            mods = kept(mods_in, package_id, f"{at}/mods.xml", mods_held.get(package_id))
        except FileNotFoundError:
            if package_id not in twins:
                raise
            continue
        premis = kept(premis_in, package_id, f"{at}/premis.xml", files_held.get(package_id))
        if mods is None and premis is None:
            continue
        mods = mods or kept(mods_in, package_id, f"{at}/mods.xml")
        premis = premis or kept(premis_in, package_id, f"{at}/premis.xml")
        if mods is None or premis is None:
            raise ValueError(f"{package_id}: HTTP 304 without a date given")
        yield read_package(package_id, mods, premis)


def land_index(run: Run, page: RawFile, listed: pl.DataFrame, mode: Mode) -> list[Landed]:
    """The page's list and the records of the packages, in one transaction: all, or what is new.

    A ``ValueError``, nothing landed, where the page lists a file that its package does not have.
    """
    new: list[Package] = [*packages(run.dir(NAME), frozenset(listed["package_id"]), mode)]
    with open_lake() as con:
        was = pl.DataFrame(
            con.sql(f"select * exclude ({', '.join(LINEAGE)}) from {current(REPORT_FILES)}")  # noqa: S608
        )
        held = pl.DataFrame(
            con.sql(f"select package_id, url, {EFFECTIVE_DATE} from {current(PACKAGE_FILES)}")  # noqa: S608
        )
    records = pl.DataFrame(
        [
            (p.id, f"{GOVINFO}/metadata/pkg/{p.id}/mods.xml", p.mods, p.issued, p.mods_as_at)
            for p in new
        ],
        pl.Schema({c: pl.String() for c in ("package_id", "url", "mods")} | DATES),
        orient="row",
    )
    files = pl.concat(
        [
            pl.Schema(FILES | DATES).to_frame(),
            *(
                p.files.with_columns(effective=p.issued, as_at=p.files_as_at).cast(DATES)
                for p in new
            ),
        ]
    )
    known = pl.concat(
        [
            held.join(records, on="package_id", how="anti").rename({EFFECTIVE_DATE: "effective"}),
            files.select("package_id", "url", "effective"),
        ]
    )
    dated = listed.join(known, on=["package_id", "url"], how="left").with_columns(as_at=page.as_at)
    if strays := dated.filter(pl.col("effective").is_null())["url"].to_list():
        raise ValueError(f"{PAGE} lists {strays}, which govinfo's records do not")
    fresh: bool = mode == "from-scratch" or not listed.sort("url").equals(was.sort("url"))
    landings: list[tuple[str, pl.DataFrame, dict[str, tuple[str, ...]]]] = [
        *[(REPORT_FILES, dated.cast(DATES), dict[str, tuple[str, ...]]())] * fresh,
        *(
            (name, rows, {"package_id": tuple(p.id for p in new)})
            for name, rows in ((PACKAGES, records), (PACKAGE_FILES, files))
            if new
        ),
    ]
    if not landings:
        return []
    with open_lake("write") as con, transaction(con):
        for name, _, unit in landings:
            claim(con, name, run.sourced_at, **unit)
        return [
            insert(
                con,
                name,
                stamp(
                    rows.lazy(),
                    effective_date=pl.col("effective"),
                    as_at=pl.col("as_at"),
                    sourced_at=run.sourced_at,
                ).drop("effective", "as_at"),
                rows.height,
            )
            for name, rows, _ in landings
        ]


def scrape(asked: tuple[str, ...], run: Run, mode: Mode) -> list[Landed]:
    """Land what is published, then the files the lake lacks: of the packages ``asked``, or all."""
    into: Path = run.dir(NAME)
    # kept where, and named as, land_documents keeps a document: the page read is the page landed
    page: RawFile | None = kept(into / "documents", f"{PAGE_ID}.html", PAGE)
    if page is None:
        raise ValueError(f"{PAGE}: HTTP 304 without a date given")
    listed: pl.DataFrame = read_page(gzip.decompress(page.path.read_bytes()).decode())
    ids: set[str] = {*listed["package_id"], *SERIAL_SET}
    if unknown := {*asked} - ids - {i.removeprefix("GPO-") for i in listed["package_id"]}:
        raise ValueError(f"no such package: {', '.join(sorted(unknown))}")
    done: list[Landed] = []
    if not any(landed(name, run) for name in (REPORT_FILES, PACKAGES, PACKAGE_FILES)):
        done = land_index(run, page, listed, mode)
    with open_lake() as con:
        files = pl.DataFrame(
            con.sql(
                f"select package_id, file_name, url, bytes, sha256, {EFFECTIVE_DATE} "  # noqa: S608
                f"from {current(PACKAGE_FILES)} and media_type in {KEPT} "
                "order by package_id like 'SERIALSET-%', bytes, file_name"
            )
        )
    if asked:
        files = files.filter(pl.col("package_id").is_in(asked))
    held = held_documents(NAME)
    lacking: list[bool] = [
        (have := held.get(name)) is None or have.sha256 != sha256
        for name, sha256 in files.select("file_name", "sha256").iter_rows()
    ]
    todo = files.filter(pl.Series(lacking, dtype=pl.Boolean()))
    size: int = sum(todo["bytes"].to_list())
    logger.info(f"{todo.height} of {files.height} files to read, {size / 1e9:.1f} GB")
    before: int = len([*into.glob("documents/*.gz")])
    done += land_documents(
        run,
        NAME,
        [
            Document(PAGE_ID, PAGE, page.as_at.date()),
            *(
                Document(name, url, issued)
                for name, url, issued in todo.select("file_name", "url", EFFECTIVE_DATE).iter_rows()
            ),
        ],
        SESSION,
        media_types=KEPT,
    )
    held = held_documents(NAME)
    for name, sha256 in todo.select("file_name", "sha256").iter_rows():
        if name not in held or held[name].sha256 != sha256:
            logger.warning(
                f"{name} is not the file of GPO's record: replaced since this run read that. "
                "Scrape --if-changed for the record and file of now"
            )
    if len([*into.glob("documents/*.gz")]) > before:  # not for a run replayed from its cache
        now: tuple[bytes, datetime] | None = ask(PAGE)
        if now and not read_page(now[0].decode()).equals(listed):
            logger.warning(f"{PAGE} has changed since this run read it: scrape --if-changed")
    return done


def one(token: str) -> str:
    """``token``, else a ``ValueError`` where it cannot be the id of a package."""
    if not re.fullmatch(r"(GPO-)?CDOC-\d{3}sdoc\d+|SERIALSET-[\w-]+", token):
        raise ValueError(f"{token!r} is no package id")
    return token


def tasks(subset: tuple[str, ...]) -> list[Task]:
    """The one task: what is published, and the files of the packages named, or of all."""
    return [Task("", partial(scrape, tuple(map(one, subset))))]


DATASET: Final = Dataset(
    "the Report of the Secretary of the Senate, its receipts and expenditures: the records of "
    "every report on govinfo, and the files the lake lacks",
    tasks,
    Subset("ids of the govinfo packages whose files to read, GPO-CDOC-119sdoc8", one),
    clean=False,
    resumes=True,
    stops=True,
)
