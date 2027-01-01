"""The Report of the Secretary of the Senate into ``lake.raw.senate.disbursements``.

Two lists name the reports, all of them packages of GPO's govinfo: the Senate's page those since
April 2011, and GPO's browse pages the scans of older ones, among all Senate documents of the
Congressional Serial Set (``reports``). A run reads both and the two records of every report, its
catalogue entry (MODS) and the size and SHA-256 of its files (PREMIS), and lands all that together.
Then it lands the files the lake lacks, those whose hash is not the one recorded.
See ``docs/sourcing/senate/RSS_report_of_the_secretary_of_the_senate.md``.
"""

import gzip
import html
import re
from collections.abc import Iterable, Iterator
from datetime import date, datetime, timedelta
from functools import partial
from itertools import pairwise
from pathlib import Path
from typing import Final, NamedTuple
from urllib.parse import quote
from xml.etree import ElementTree as ET

import polars as pl
from loguru import logger

from dd_flock.staging import transaction
from dd_scrape._documents import MEDIA, Document, held_documents, land_documents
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
from dd_scrape.senate._govinfo import (
    GOVINFO,
    LISTED,
    SESSION,
    File,
    ask,
    kept,
    senate_documents,
    taken,
)
from duckdata import AS_AT_DATE, EFFECTIVE_DATE, LINEAGE, claim, current, open_lake
from duckdata.registry import KnownDatasetName, table

NAME: Final[KnownDatasetName] = "senate.disbursements"
REPORT_FILES: Final = table("raw", NAME, "report_files")
PACKAGES: Final = table("raw", NAME, "packages")
PACKAGE_FILES: Final = table("raw", NAME, "package_files")
SENATE_DOCUMENTS: Final = table("raw", NAME, "senate_documents")
INDEX: Final = (REPORT_FILES, PACKAGES, PACKAGE_FILES, SENATE_DOCUMENTS)
"""The tables that land together."""

PAGE: Final = "https://www.senate.gov/legislative/common/generic/report_secsen.htm"
PAGE_ID: Final = "report_secsen.htm"
"""The page's ``document_id``; every other is the name of a file in ``package_files``."""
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
KEPT: Final = ("application/pdf", "text/html", "text/xml")
"""The files landed as documents, the last the OCR of a scan's page: not its thumbnail."""
LOT: Final = 256 << 20
"""Bytes of documents to a transaction, five minutes' worth."""


_HIS: Final = (
    r"(?:(?:secretar(?:y|ies)|sec\.),?(?: of)?(?: the)?(?: united states)? senate"
    r"|(?:financial clerk|disbursing agent) of the senate)"
)
REPORT: Final = re.compile(
    r"(?is)(?!sale of condemned|.*(?:submitted|reported) the following)"  # others' reports
    rf"(?:.*{_HIS}.*(?:receipts and expenditures|contin?gent fund|sums? (?:paid|received)"
    r"|amount paid|payment of|expenditures for|persons employed|employes|list of clerks"
    r"|propert(?:y|ies))"
    rf"|.*(?:receipts and expenditures|property).*{_HIS}"
    rf"|report of (?:the )?{_HIS}[,.]? (?:from )?(?:january|april|july|october) 1"
    r"|annual report for (?:the )?fiscal year ended june 30, 190[34];)"
)
"""Matches the title in ``senate_documents`` of each scanned report and no other: the Secretary's
statements of receipts, payments, staff and, until 1927, property."""
UNLISTED: Final = ("SERIALSET-00145_00_00-002-0002-0000",)
"""The report for 1826, which GPO lists with the committees' reports it is bound with."""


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
    listed = {*rows.filter(pl.col("media_type").is_in(KEPT[:2]))["url"]}
    # the MODS of CDOC-118sdoc13 names none
    if (urls and urls != listed) or not listed or rows["file_name"].n_unique() != rows.height:
        raise ValueError(
            f"{package_id}: MODS and PREMIS name other files, {sorted(listed ^ {*map(str, urls)})}"
        )
    return Package(package_id, date.fromisoformat(issued), sent, mods.as_at, rows, premis.as_at)


def reports(documents: pl.DataFrame) -> set[str]:
    """The packages among GPO's Senate documents that are a report of the Secretary's, by title.

    Those of this century, ``CDOC-``, say no more in it than whose report it is.
    """
    return {
        package_id
        for package_id, title in documents.select("package_id", "title").iter_rows()
        if REPORT.match(title)
        or (package_id.startswith("CDOC-") and re.search(_HIS, title, re.IGNORECASE))
    }


def packages(into: Path, ids: Iterable[str], mode: Mode) -> Iterator[Package]:
    """The packages ``ids``, read from govinfo; with ``if-changed`` those whose records differ."""
    was: dict[str, tuple[str, datetime, datetime]] = {}
    had: dict[str, pl.DataFrame] = {}
    if mode == "if-changed":
        with open_lake() as con:
            for package_id, mods, *read in con.sql(
                f"select p.package_id, mods, p.{AS_AT_DATE}, max(f.{AS_AT_DATE}) "  # noqa: S608
                f"from (from {current(PACKAGES)}) p join (from {current(PACKAGE_FILES)}) f "
                "using (package_id) group by all"
            ).fetchall():
                match package_id, mods, read:
                    case str(), str(), [datetime() as mods_as_at, datetime() as files_as_at]:
                        was[package_id] = mods, mods_as_at, files_as_at
            files = pl.DataFrame(con.sql(f"from {current(PACKAGE_FILES)}")).select(FILES.names())
        had = {rows["package_id"][0]: rows for rows in files.partition_by("package_id")}
    asked: list[str] = [*ids]
    for done, package_id in enumerate(asked):
        if done % 25 == 0:
            logger.info(f"{done} of {len(asked)} packages asked for")
        _, *dates = was.get(package_id, ("", None, None))
        records: list[RawFile | None] = []
        for name, since in zip(("mods", "premis"), dates, strict=True):
            url: str = f"{GOVINFO}/metadata/pkg/{package_id}/{name}.xml"
            records.append(kept(into / name, package_id, url, "application/xml", since))
        if records == [None, None]:
            continue
        for n, name in enumerate(("mods", "premis")):  # one has changed: both are wanted
            url = f"{GOVINFO}/metadata/pkg/{package_id}/{name}.xml"
            (into / name / f"{package_id}.unchanged").unlink(missing_ok=True)
            records[n] = kept(into / name, package_id, url, "application/xml")
        match records:
            case [RawFile() as mods_file, RawFile() as premis_file]:
                package: Package = read_package(package_id, mods_file, premis_file)
            case _:
                raise ValueError(f"{package_id}: HTTP 304 without a date given")
        same: bool = package_id in was and was[package_id][0] == package.mods
        if same and had[package_id].sort("url").equals(package.files.sort("url")):
            continue  # GPO has dated anew what it had
        yield package


def land_index(run: Run, page: RawFile, listed: pl.DataFrame, mode: Mode) -> list[Landed]:
    """The two lists and the records of the packages, in one transaction: all, or what is new.

    A ``ValueError``, nothing landed, where the page lists a file that its package does not have.
    """
    into: Path = run.dir(NAME)

    def had(name: str) -> pl.DataFrame:
        """What the lake has in the table ``name``, without the lineage it has there."""
        with open_lake() as con:
            return pl.DataFrame(
                con.sql(f"select * exclude ({', '.join(LINEAGE)}) from {current(name)}")  # noqa: S608
            )

    old: pl.DataFrame = LISTED.to_frame()
    if mode == "if-changed":
        with open_lake() as con:
            rows = pl.DataFrame(con.sql(f"from {current(SENATE_DOCUMENTS)}"))
        old = rows.select(
            pl.col(AS_AT_DATE).alias(c) if c == "as_at" else pl.col(c) for c in LISTED
        ).cast(LISTED)
    documents: pl.DataFrame = senate_documents(into / "listing", old)
    ids: list[str] = [*sorted({*listed["package_id"]}), *UNLISTED, *sorted(reports(documents))]
    new: list[Package] = [*packages(into, ids, mode)]
    with open_lake() as con:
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
    whole: bool = mode == "from-scratch"
    everything: dict[str, tuple[str, ...]] = {}
    unit = {"package_id": tuple(p.id for p in new)}
    landings: list[tuple[str, pl.DataFrame, dict[str, tuple[str, ...]]]] = []
    if whole or not listed.sort("url").equals(had(REPORT_FILES).sort("url")):
        landings.append((REPORT_FILES, dated.cast(DATES), everything))
    if whole or not documents.sort("pdf_file").equals(old.sort("pdf_file")):
        issued: pl.Expr = pl.col("publish_date").str.to_date("%B %-d, %Y")
        landings.append((SENATE_DOCUMENTS, documents.with_columns(effective=issued), everything))
    if new:
        landings += [(PACKAGES, records, unit), (PACKAGE_FILES, files, unit)]
    if not landings:
        return []
    with open_lake("write") as con, transaction(con):
        for name, _, of in landings:
            claim(con, name, run.sourced_at, **of)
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
    began: Path = into / "if-changed"  # the mode a run began in is its own, resumed or replayed
    if mode == "if-changed" and not (into / "documents").exists():
        began.touch()
    mode = "if-changed" if began.exists() else "from-scratch"
    # kept where, and named as, land_documents keeps a document: the page read is the page landed
    page: RawFile | None = kept(into / "documents", f"{PAGE_ID}.html", PAGE, "text/html")
    if page is None:
        raise ValueError(f"{PAGE}: HTTP 304 without a date given")
    listed: pl.DataFrame = read_page(gzip.decompress(page.path.read_bytes()).decode())
    done: list[Landed] = []
    if not any(landed(name, run) for name in INDEX):
        done = land_index(run, page, listed, mode)
    with open_lake() as con:
        files = pl.DataFrame(
            con.sql(
                f"select * from {current(PACKAGE_FILES)} and media_type in {KEPT} "  # noqa: S608
                "order by package_id like 'SERIALSET-%', "
                f"{EFFECTIVE_DATE} desc, package_id, file_name"
            )
        )
    if asked:
        files = files.filter(pl.col("package_id").is_in(asked))
        if unknown := {*asked} - {*files["package_id"]}:
            raise ValueError(f"no report is in {', '.join(sorted(unknown))}")
    have: dict[str, str] = {name: held.sha256 for name, held in held_documents(NAME).items()}
    wanted: dict[str, Document] = {}
    todo: list[File] = []
    for package_id, name, url, media_type, size, sha256, issued, as_at in files.select(
        *FILES.names()[:6], EFFECTIVE_DATE, AS_AT_DATE
    ).iter_rows():
        if have.get(name) != sha256:
            suffix: str = f"{MEDIA[media_type]}_{as_at:{RUN_STAMP}}.gz"
            dest: Path = into / "documents" / f"{quote(name, safe='')}.{suffix}"
            todo.append(File(package_id, name, url, media_type, size, sha256, dest, as_at))
            wanted[name] = Document(name, url, issued)
    size: int = sum(file.bytes for file in todo)
    logger.info(f"{len(todo):,} of {files.height:,} files to read, {size / 1e9:.1f} GB")

    def land(documents: list[Document]) -> list[Landed]:
        return land_documents(run, NAME, documents, SESSION, media_types=KEPT)

    done += land([Document(PAGE_ID, PAGE, page.as_at.date())])
    before: int = len([*into.glob("documents/*.gz")])
    lot: list[File] = []
    try:
        for files_taken in taken(into / "parts", todo):
            lot += files_taken
            if sum(file.bytes for file in lot) >= LOT:
                done += land([wanted[file.name] for file in lot])
                lot.clear()
    finally:  # also what came before the failure
        done += land([wanted[file.name] for file in lot])
    if len([*into.glob("documents/*.gz")]) > before:  # not for a run replayed from its cache
        now: tuple[bytes, datetime] | None = ask(PAGE, "text/html")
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
