"""``lake.data.senate.disbursements``: the reports of the Secretary of the Senate.

``reports`` has a row per report and ``report_parts`` one per PDF, with what tells a report from a
second edition or a part of it. ``files`` and ``catalogue_fields`` are GPO's records of them in
full, ``senate_documents`` its list of all Senate documents. These five are replaced together.
``documents`` and ``pages`` (``dd_clean._documents``), and ``scanned_pages``, ``scanned_words`` and
``scanned_layout`` (``dd_clean.senate._disbursement_scans``) follow the files as they land, and so
do ``accounts``, ``lines``, ``salaries`` and the others of ``dd_clean.senate._disbursement_lines``,
read from the PDFs that are not scans. The columns: ``incubator/V91__data_senate_disbursements.sql``
to ``V93``; the rules: ``docs/knowledge-base/senate/disbursements/clean_tables.md``.
"""

import html
import re
from collections import Counter
from collections.abc import Iterator, Mapping, Sequence
from datetime import date, datetime, timedelta
from typing import Annotated, Final, Literal, NamedTuple, TypedDict
from xml.etree import ElementTree as ET

import duckdb
import narwhals as nw
import polars as pl

from dd_clean._documents import documents_table, write_documents
from dd_clean._lake import LakeFrame, Table, columns, landed
from dd_clean._polars import read, refuse, replace_together, snapshot, unique_key
from dd_clean.senate._disbursement_lines import write_lines
from dd_clean.senate._disbursement_scans import NAME, SCANNED_PAGES, write_scans
from dd_scrape._documents import COLUMNS
from duckdata.registry import table

CONTENT: Final = "https://www.govinfo.gov/content/pkg/"
DETAILS: Final = "https://www.govinfo.gov/app/details/"
MODS: Final = "{http://www.loc.gov/mods/v3}"
REPEATED_PAGES: Final = 25
"""At most, of title and contents, which most second parts have again: 16 to 21."""
KIND_NAMES: Final[Mapping[str, str]] = {
    "SDOC": "Senate Document",
    "SMDOC": "Senate Miscellaneous Document",
    "SEDOC": "Senate Executive Document",
    "SRPT": "Senate Report",
}


class Reports(TypedDict, closed=True):
    """The columns of ``lake.data.senate.disbursements.reports``."""

    report_id: nw.String
    citation: nw.String
    congress: nw.Int32
    session: nw.Int32
    document_kind_code: nw.String
    document_kind_name: nw.String
    document_no: nw.Int32
    title: nw.String
    report_kind: nw.String
    has_property: nw.Boolean
    period_start: nw.Date
    period_end: nw.Date
    period_basis: nw.String
    period_source: nw.String
    issue_date: nw.Date
    issue_date_basis: nw.String
    page_count: nw.Int32
    package_count: nw.Int32
    details_url: nw.String
    senate_period: nw.String
    senate_details_url: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class ReportParts(TypedDict, closed=True):
    """The columns of ``lake.data.senate.disbursements.report_parts``."""

    document_id: nw.String
    report_id: nw.String
    package_id: nw.String
    edition: nw.String
    part_no: nw.Int32
    is_counted: nw.Boolean
    is_landed: nw.Boolean
    page_count: nw.Int32
    scan_page_count: nw.Int32
    scan_pages_landed: nw.Int32
    text_status: nw.String
    url: nw.String
    bytes: nw.Int64
    sha256: nw.String
    serial_set_no: nw.String
    serial_set_title: nw.String
    package_title: nw.String
    package_issue_date: nw.Date
    senate_label: nw.String
    senate_file_size: nw.String
    cover_document_id: nw.String
    cover_text: nw.String
    catalogue_url: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class Files(TypedDict, closed=True):
    """The columns of ``lake.data.senate.disbursements.files``."""

    document_id: nw.String
    package_id: nw.String
    file_kind: nw.String
    page_no: nw.Int32
    volume_image_no: nw.Int32
    url: nw.String
    media_type: nw.String
    bytes: nw.Int64
    sha256: nw.String
    format_code: nw.String
    format_name: nw.String
    signer: nw.String
    gpo_object_id: nw.String
    is_landed: nw.Boolean
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class CatalogueFields(TypedDict, closed=True):
    """The columns of ``lake.data.senate.disbursements.catalogue_fields``."""

    package_id: nw.String
    field_no: nw.Int32
    field_path: nw.String
    field_position: nw.String
    attribute: nw.String
    value: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class SenateDocuments(TypedDict, closed=True):
    """The columns of ``lake.data.senate.disbursements.senate_documents``."""

    url: nw.String
    package_id: nw.String
    report_id: nw.String
    citation: nw.String
    part: nw.String
    title: nw.String
    serial_set_volume: nw.String
    congress: nw.Int32
    congress_start_year: nw.Int32
    congress_end_year: nw.Int32
    document_kind_code: nw.String
    document_kind_name: nw.String
    publish_date: nw.Date
    pdf_mib: nw.Float64
    browse_path: nw.String
    browse_row_no: nw.Int32
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


type ReportsRows = Annotated[pl.DataFrame, Reports]
type ReportPartsRows = Annotated[pl.DataFrame, ReportParts]
type FilesRows = Annotated[pl.DataFrame, Files]
type CatalogueFieldsRows = Annotated[pl.DataFrame, CatalogueFields]
type SenateDocumentsRows = Annotated[pl.DataFrame, SenateDocuments]

REPORTS: Final = Table[LakeFrame, ReportsRows](
    table("data", NAME, "reports"),
    columns(Reports),
    ("report_id",),
    frozenset(
        {"period_start", "period_end", "period_basis", "period_source", "page_count"}
        | {"senate_period", "senate_details_url"}
    ),
)
REPORT_PARTS: Final = Table[LakeFrame, ReportPartsRows](
    table("data", NAME, "report_parts"),
    columns(ReportParts),
    ("document_id",),
    frozenset(
        {"part_no", "page_count", "scan_page_count", "scan_pages_landed", "text_status"}
        | {"serial_set_no", "serial_set_title", "senate_label", "senate_file_size"}
        | {"cover_document_id", "cover_text"}
    ),
)
FILES: Final = Table[LakeFrame, FilesRows](
    table("data", NAME, "files"),
    columns(Files),
    ("document_id",),
    frozenset({"page_no", "volume_image_no", "signer"}),
)
CATALOGUE_FIELDS: Final = Table[LakeFrame, CatalogueFieldsRows](
    table("data", NAME, "catalogue_fields"),
    columns(CatalogueFields),
    ("package_id", "field_no"),
    frozenset({"attribute"}),
)
SENATE_DOCUMENTS: Final = Table[LakeFrame, SenateDocumentsRows](
    table("data", NAME, "senate_documents"),
    columns(SenateDocuments),
    ("url",),
    frozenset({"report_id", "citation", "part", "serial_set_volume"}),
)

_TEXT: Final = pl.String()
RAW_REPORT_FILES: Final[Table] = landed(
    table("raw", NAME, "report_files"),
    pl.Schema(
        dict.fromkeys(
            ("package_id", "period", "details_url", "file_label", "url", "file_size"), _TEXT
        )
    ),
)
RAW_SENATE_DOCUMENTS: Final[Table] = landed(
    table("raw", NAME, "senate_documents"),
    pl.Schema(
        {
            "browse_path": _TEXT,
            "row_no": pl.Int32(),
            **dict.fromkeys(
                ("package_id", "title", "document", "publish_date", "pdf_file", "pdf_size"), _TEXT
            ),
        }
    ),
)
RAW_PACKAGES: Final[Table] = landed(
    table("raw", NAME, "packages"),
    pl.Schema({"package_id": _TEXT, "url": _TEXT, "mods": _TEXT}),
)
RAW_PACKAGE_FILES: Final[Table] = landed(
    table("raw", NAME, "package_files"),
    pl.Schema(
        {
            **dict.fromkeys(("package_id", "file_name", "url", "media_type"), _TEXT),
            "bytes": pl.Int64(),
            **dict.fromkeys(("sha256", "format_key", "format_note", "signer", "object_id"), _TEXT),
        }
    ),
)
RAW_DOCUMENTS: Final[Table] = landed(table("raw", NAME, "documents"), COLUMNS)

type Built = (
    Table[LakeFrame, ReportsRows]
    | Table[LakeFrame, ReportPartsRows]
    | Table[LakeFrame, FilesRows]
    | Table[LakeFrame, CatalogueFieldsRows]
    | Table[LakeFrame, SenateDocumentsRows]
)
type Edition = Literal["signed report", "congressional series", "scan"]
type ReportKind = Literal[
    "receipts and expenditures", "contingent fund", "staff", "property", "index", "other"
]
type Basis = Literal["dates", "year ending", "year", "month", "day"]


class Period(NamedTuple):
    """The days a report covers."""

    start: date | None
    end: date | None
    basis: Basis
    """``year ending``: only the last day is stated, and the first is ours, a year before."""


class Stated(NamedTuple):
    """A period a person read in a report whose title has none, or a wrong one."""

    period: Period
    page_no: int
    quote: str
    """From the machine-read text of that page, as it is there; the build looks for it."""


class Package(NamedTuple):
    """What the tables take from the MODS record of a package."""

    id: str
    edition: Edition
    title: str
    citation: str
    congress: int
    session: int
    kind_code: str
    number: int
    part_no: int | None
    """Of a scan in two packages."""
    serial_set_no: str | None
    serial_set_title: str | None
    day_known: bool
    """Whether the record knows the day of issue, and not the year only."""
    record_url: str
    fields: list[tuple[str, str, str | None, str]]
    """Each value of it: path, numbered path, attribute, value."""
    issued: date
    as_at: datetime
    sourced_at: datetime


_MONTH: Final = (
    "(January|February|March|April|May|June|July|August|September|October|November|December)"
)
_ORDINALS: Final = ("first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth")


def _day(month: str, day: str, year: str) -> date:
    number: str = re.sub(r"(?:st|d|nd|rd|th)$", "", day)
    if day.lower() in _ORDINALS:
        number = str(_ORDINALS.index(day.lower()) + 1)
    return datetime.strptime(f"{month} {number} {year}", "%B %d %Y").date()  # noqa: DTZ007


def _year_to(end: date) -> Period:
    after: date = end + timedelta(days=1)
    return Period(after.replace(year=after.year - 1), end, "year ending")


def _on(day: date) -> Period:
    return Period(day, day, "day")


def _in(year: int) -> Period:
    return Period(date(year, 1, 1), date(year, 12, 31), "year")


def period(title: str, kind: ReportKind) -> Period | None:
    """The period the title of a report states; ``None`` if it states none.

    Of a list of property the day it is of, and not the day the Senate had it printed.
    """
    text: str = " ".join(title.split()).replace(" ,", ",")
    stated: Period | None = None
    spans: list[tuple[str, ...]] = re.findall(
        rf"(?i){_MONTH} (\d+)(?:, (\d{{4}}))?[.,]*(?: to | ?- ?){_MONTH} (\d+),? (\d{{4}})", text
    )
    if kind == "property":
        if on := re.search(
            r"(?i)possession(?:,| of| on| the| belonging to the United States)* "
            rf"(?:{_MONTH} (\d+)|(\w+) day of {_MONTH}),? (\d{{4}})",
            text,
        ):
            stated = _on(_day(on[1] or on[4], on[2] or on[3], on[5]))
    elif spans:  # one of 1881 has two, one after the other
        begin, *_ = spans
        *_, end = spans
        stated = Period(_day(begin[0], begin[1], begin[2] or begin[5]), _day(*end[3:]), "dates")
    elif ending := re.search(
        r"(?i)year (?:ending|ended)(?: the)? "
        rf"(?:{_MONTH} (\d+)|(\d+(?:st|d|nd|rd|th)) {_MONTH}), (\d{{4}})",
        text,
    ):
        stated = _year_to(_day(ending[1] or ending[4], ending[2] or ending[3], ending[5]))
    elif month := re.search(rf"(?i)month of {_MONTH},? (\d{{4}})", text):
        first: date = _day(month[1], "1", month[2])
        following: date = (first + timedelta(days=31)).replace(day=1)
        stated = Period(first, following - timedelta(days=1), "month")
    elif year := re.search(r"(?i)(?:during|for) the year (\d{4})", text):
        stated = _in(int(year[1]))
    return stated


def report_kind(title: str) -> tuple[ReportKind, bool]:
    """What a report is of, by its title, and whether that names a list of property."""
    text: str = title.lower()
    has_property: bool = re.search(r"\bproperty\b", text) is not None
    kind: ReportKind = "other"
    if text.startswith("general index"):
        kind = "index"
    elif "receipts and expenditures" in text or re.match(
        r"(r e p o r t|(senate document [\d-]+ )?report) of (the )?(secretary|sec\.) of (the )?"
        r"senate(?! (of|with)\b)[^a-z]*($|part|from|january|april|july|october|\[)"
        r"|annual report for (the )?fiscal year ended",
        text,
    ):
        kind = "receipts and expenditures"
    elif has_property:
        kind = "property"
    elif re.search(r"contin?gent fund", text) and "mileage" not in text:
        kind = "contingent fund"
    elif re.search(r"\b(persons employed|clerks and messengers|list of clerks|employes)\b", text):
        kind = "staff"
    return kind, has_property


STATED: Final[Mapping[str, Stated]] = {
    "SERIALSET-00203_00_00-003-0002-0000": Stated(_in(1830), 2, "for the year 1830"),
    "SERIALSET-00212_00_00-003-0002-0000": Stated(_in(1831), 2, "for the year 1831"),
    "SERIALSET-00230_00_00-003-0002-0000": Stated(_in(1832), 1, "the Senate, for the year 1832"),
    "SERIALSET-00279_00_00-013-0012-0000": Stated(_in(1835), 2, "the Senate for the year 1835"),
    "SERIALSET-00494_00_00-026-0028-0000": Stated(
        _year_to(date(1846, 12, 5)), 1, "during the year ending on the 5th December, 1846"
    ),
    "SERIALSET-00511_00_00-010-0009-0000": Stated(
        _year_to(date(1847, 12, 4)), 1, "during the year ending on the 4th December, 1847"
    ),
    "SERIALSET-00533_00_00-008-0007-0000": Stated(
        _year_to(date(1848, 12, 2)), 1, "year ending the 2d December, 1848"
    ),
    "SERIALSET-00670_00_00-013-0012-0000": Stated(
        Period(date(1832, 5, 1), date(1852, 12, 4), "dates"), 2, "from the 1st of May, 1832, to"
    ),
    "SERIALSET-01278_00_00-055-0054-0000": Stated(  # its title says 1865
        _year_to(date(1866, 12, 3)), 1, "for the year ending December 3, 1866"
    ),
    "SERIALSET-01630_00_00-074-0073-0000": Stated(
        _on(date(1874, 12, 7)), 1, "Washington, December 7, 1874"
    ),
    "SERIALSET-01891_00_00-028-0081-0000": Stated(
        Period(date(1879, 7, 1), date(1880, 5, 3), "dates"), 1, "on the 30th day of June, 1879"
    ),
    "SERIALSET-01891_00_00-048-0101-0000": Stated(
        Period(date(1879, 6, 1), date(1880, 6, 1), "dates"), 1, "from June 1, 1879, to June 1, 1880"
    ),
    "SERIALSET-01993_00_00-015-0005-0000": Stated(
        _on(date(1881, 12, 5)), 1, "Washington, December 5, 1881"
    ),
    "SERIALSET-02700_00_00-005-0167-0000": Stated(
        _year_to(date(1890, 3, 4)), 1, "during the year ending March 4, 1890"
    ),
    "SERIALSET-03281_00_00-009-0008-0000": Stated(
        Period(date(1893, 8, 7), date(1894, 6, 30), "dates"),
        1,
        "from August 7, 1893, to June",
    ),
    "SERIALSET-03347_00_00-002-0002-0000": Stated(
        _on(date(1895, 12, 2)), 1, "on the 2d day of December, 1895"
    ),
    "SERIALSET-03725_00_00-002-0002-0000": Stated(
        _on(date(1898, 12, 5)), 1, "possession on the 5th day of December, 1898"
    ),
    "SERIALSET-03844_00_00-003-0004-0000": Stated(
        _on(date(1899, 12, 4)), 1, "possession on the 4th day of December, 1899"
    ),
    "SERIALSET-03851_00_00-033-0134-0000": Stated(
        _on(date(1900, 1, 31)), 1, "possession on the 31st day of January, 1900"
    ),
    "SERIALSET-04029_00_00-002-0002-0000": Stated(
        _on(date(1900, 12, 3)), 1, "possession on the 3d day of December, 1900"
    ),
    "SERIALSET-04220_00_00-001-0002-0000": Stated(
        _on(date(1901, 12, 2)), 1, "possession on the 2d day of December, 1901"
    ),
    "SERIALSET-04417_00_00-001-0002-0000": Stated(
        _on(date(1902, 12, 1)), 1, "possession on the 1st day of December, 1902"
    ),
    "SERIALSET-08253_00_00-003-0004-0000": Stated(
        _on(date(1923, 12, 3)), 1, "possession on the 3d day of December, 1923"
    ),
    "SERIALSET-09784_00_00-002-0083-0000": Stated(  # its title ends at the second of two periods
        Period(date(1932, 7, 1), date(1933, 6, 30), "dates"), 1, "March 1, 1933, to June 30, 1933"
    ),
    "SERIALSET-11028_00_00-002-0184-0000": Stated(  # its title has the first of two accounts only
        Period(date(1944, 7, 1), date(1945, 6, 30), "dates"),
        3,
        "July 1, 1944, to June 30, 1945",
    ),
}
"""By ``package_id``."""


def _values(
    of: ET.Element, path: str = "", numbered: str = ""
) -> Iterator[tuple[str, str, str | None, str]]:
    """The values below ``of``, in order: path, numbered path, attribute, value."""
    seen: Counter[str] = Counter()
    for e in of:
        name: str = e.tag.rpartition("}")[2]
        seen[name] += 1
        at, position = f"{path}{name}", f"{numbered}{name}[{seen[name]}]"
        for attribute, value in e.attrib.items():
            yield at, position, attribute.rpartition("}")[2], value.strip()
        if text := (e.text or "").strip():
            yield at, position, None, text
        if any((child.tail or "").strip() for child in e):
            raise ValueError(f"{position}: text between the elements, which has no column")
        yield from _values(e, f"{at}/", f"{position}/")


def package(
    package_id: str, url: str, mods: str, *stamps: *tuple[date, datetime, datetime]
) -> Package:
    """What the record ``mods`` says; ``ValueError`` if it is none of a Senate document."""
    root: ET.Element = ET.fromstring(mods)
    title: ET.Element | None = root.find(f"{MODS}titleInfo")
    numbered: list[ET.Element] = [
        e for e in root.iterfind(f"{MODS}extension") if e.find(f"{MODS}docClass") is not None
    ]
    if title is None or len(numbered) != 1:
        raise ValueError(f"{package_id}: a record without one title and one document number")
    about: dict[str, str] = {
        e.tag.removeprefix(MODS): text for e in numbered[0] if (text := (e.text or "").strip())
    }
    volume: list[str] = about.get("browseSerial", "").split(";")
    citation: str | None = root.findtext(f"{MODS}identifier[@type='preferred citation']")
    if not citation:
        raise ValueError(f"{package_id}: a record without a citation")
    edition: Edition = "scan"
    if package_id.startswith("GPO-CDOC-"):
        edition = "signed report"
    elif package_id.startswith("CDOC-"):
        edition = "congressional series"
    part: str | None = about.get("documentPart")
    return Package(
        package_id,
        edition,
        " ".join("".join(title.itertext()).split()).replace(" :", ":"),
        citation,
        int(about["congress"]),
        int(about["session"]),
        about["docClass"],
        int(about.get("documentNumber") or about["number"]),
        int(part) if part else None,
        about.get("serialSetNumber"),
        volume[1].strip() if len(volume) > 1 else None,
        root.find(f"{MODS}extension/{MODS}dateIssued[@notSpecified]") is None,
        url,
        [*_values(root)],
        *stamps,
    )


def report_ids(packages: Sequence[Package]) -> dict[str, str]:
    """For each package the one its report is read in, which gives the report its id.

    A document of the congressional series which also has a signed report is the second edition of
    that. Scans of one document with a part each are one report, by its first part.
    """
    ids: set[str] = {p.id for p in packages}
    first: dict[str, str] = {}
    for p in sorted(packages, key=lambda p: (p.part_no or 0, p.id)):
        number: str = f"{p.congress}/{p.session}/{p.kind_code}/{p.number}"
        if p.edition == "congressional series" and f"GPO-{p.id}" in ids:
            first[p.id] = f"GPO-{p.id}"
        elif p.edition == "scan" and p.part_no:
            first[p.id] = first.setdefault(number, p.id)
        else:
            first[p.id] = p.id
    return {p.id: first[p.id] for p in packages}


def _shown(page: str) -> str:
    """The text of a cover page, without the spaces that set it out."""
    lines: list[str] = [
        " ".join(line.split()) for line in html.unescape(re.sub(r"<[^>]*>", "", page)).splitlines()
    ]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def senate_documents(listed: pl.LazyFrame) -> pl.LazyFrame:
    """GPO's list of Senate documents, without ``report_id``.

    ``CheckError`` for a row it cannot read, or whose ``document`` says more than its number, its
    part and the title, mostly cut at some 200 characters: only then is nothing of it left out.
    """
    number: str = r"^((?:[SH]\. [A-Z][A-Za-z. ]*|Senate Document )\d+-\d+)"
    volume: str = r";(U\.S\. Congressional Serial Set No\. .*)$"
    lf: pl.LazyFrame = (
        listed.with_columns(
            said=pl.col("browse_path").str.extract_groups(
                r"^(?<congress>\d+)\w\w Congress \((?<begins>\d{4})-(?<ends>\d{4})\)/(?<kind>\w+)/"
            ),
            size=pl.col("pdf_size").str.extract_groups(r"^D?(?<number>[\d.]+) (?<unit>[KMG]B)$"),
            citation=pl.col("document")
            .str.extract(number)
            .str.replace(r"^(?:Senate Document|S\. Doc) ", "S. Doc. "),
            part=pl.coalesce(
                pl.col("document").str.extract(rf"{number}, ((?:Volume|Part) [^-]+) - ", 2),
                pl.col("document").str.extract(r"^Senate Document .*, ((?:Volume|Part) [^,]+)$"),
            ),
            serial_set_volume=pl.col("title")
            .str.extract(volume)
            .str.strip_prefix("U.S. Congressional "),
            title=pl.col("title").str.replace(volume, "").str.replace(rf"{number}(?: -)? ", ""),
        )
        .unnest("said", "size")
        .with_columns(
            url=pl.lit(CONTENT) + pl.col("pdf_file"),
            congress=pl.col("congress").cast(pl.Int32),
            congress_start_year=pl.col("begins").cast(pl.Int32),
            congress_end_year=pl.col("ends").cast(pl.Int32),
            document_kind_code="kind",
            document_kind_name=pl.col("kind").replace_strict(KIND_NAMES, default=None),
            publish_date=pl.col("publish_date").str.to_date("%B %d, %Y", strict=False),
            pdf_mib=pl.col("number").cast(pl.Float64)
            * pl.col("unit").replace_strict(
                {"KB": 1 / 1024, "MB": 1.0, "GB": 1024.0}, default=None, return_dtype=pl.Float64
            ),
            browse_row_no="row_no",
        )
    )
    title, repeated = (
        said.str.replace_all(r"[\s:;]+", " ").str.strip_chars()
        for said in (
            pl.col("title"),
            pl.col("document")
            .str.replace(r"^(Senate Document .*), (?:Volume|Part) [^,]+$", "${1}")
            .str.replace(rf"{number}(?:, (?:Volume|Part) [^-]+ -|(?: -)?) ", "")
            .str.replace(rf"{number} ", "")  # a title that begins with it
            .str.strip_suffix("..."),
        )
    )
    refuse(
        SENATE_DOCUMENTS.name,
        "list_read",
        "each row has a Congress, kind, date and size, and its document repeats its title.",
        lf.filter(
            pl.any_horizontal(
                pl.col("congress", "document_kind_name", "publish_date", "pdf_mib").is_null()
            )
            | ~title.str.starts_with(repeated)
        ).select("browse_path", "row_no", "title", "document", "publish_date", "pdf_size"),
    )
    return lf.with_columns(title=pl.col("title").str.replace_all(r"\s*:+;\s*", ": "))


def build(con: duckdb.DuckDBPyConnection) -> dict[str, int]:
    """Bring the tables up to the files landed; the rows each then has.

    The documents' tables first, each in transactions of its own, then the five of the reports as
    one, and last, a report at a time, what is read in those that are typeset.
    """
    numbered: re.Pattern[str] = re.compile(r"-(\d{4})\.(?:xml|gif)$")
    counts: dict[str, int] = write_documents(con, NAME, workers=2)
    records: pl.LazyFrame = read(con, RAW_PACKAGE_FILES, columns=RAW_PACKAGE_FILES.schema.names())
    for needed in (RAW_PACKAGE_FILES, RAW_REPORT_FILES, RAW_PACKAGES):
        if read(con, needed, columns=["package_id"]).limit(1).collect().is_empty():
            raise ValueError(
                f"{needed.name} is empty: just scrape --from-scratch senate disbursements"
            )
    files: pl.LazyFrame = (
        records.rename(
            {"file_name": "document_id", "object_id": "gpo_object_id"}
            | {"format_key": "format_code", "format_note": "format_name"}
        )
        .with_columns(
            file_kind=pl.col("media_type").replace_strict(
                {
                    "application/pdf": "pdf",
                    "text/html": "cover page",
                    "text/xml": "page text",
                    "image/gif": "page thumbnail",
                },
                default=None,
            ),
            volume_image_no=pl.col("document_id").str.extract(numbered.pattern).cast(pl.Int32),
        )
        .with_columns(
            page_no=pl.when(pl.col("volume_image_no").is_not_null()).then(
                pl.col("volume_image_no").rank("dense").over("package_id", "file_kind")
            ).cast(pl.Int32)
        )
    )  # fmt: skip
    counts |= write_scans(con, files.filter(pl.col("file_kind") == "page text"))
    version: int = snapshot(con)
    links, listed, mods = (
        read(con, raw, columns=raw.schema.names(), version=version)
        for raw in (RAW_REPORT_FILES, RAW_SENATE_DOCUMENTS, RAW_PACKAGES)
    )
    documents: pl.LazyFrame = read(
        con,
        documents_table(NAME),
        columns=["document_id", "sha256", "page_count", "text_status"],
        version=version,
    )
    said: list[Package] = [package(*row) for row in mods.collect().iter_rows()]
    report_of: dict[str, str] = report_ids(said)
    by_id: dict[str, Package] = {p.id: p for p in said}
    packages: pl.LazyFrame = pl.LazyFrame(
        [(report_of[p.id], *p[: Package._fields.index("day_known")], p.record_url) for p in said],
        {
            **dict.fromkeys(("report_id", "package_id", "edition", "package_title"), pl.String()),
            "citation": pl.String(),
            **dict.fromkeys(("congress", "session"), pl.Int32()),
            "kind_code": pl.String(),
            **dict.fromkeys(("document_no", "scan_part_no"), pl.Int32()),
            **dict.fromkeys(("serial_set_no", "serial_set_title", "catalogue_url"), pl.String()),
        },
        orient="row",
    )
    files = files.join(
        documents.select("document_id", "sha256", is_landed=pl.lit(value=True)),
        on=["document_id", "sha256"],
        how="left",
    ).with_columns(pl.col("is_landed").fill_null(value=False))
    covers: pl.LazyFrame = (
        read(
            con,
            landed(RAW_DOCUMENTS.name, COLUMNS),
            columns=["document_id", "sha256", "content"],
            where="media_type = 'text/html'",
            version=version,
        )
        .select(
            "document_id",
            "sha256",
            cover_text=pl.col("content").map_elements(
                lambda sent: _shown(bytes(sent).decode()), pl.String()
            ),
        )
    )  # fmt: skip
    stem: pl.Expr = pl.col("document_id").str.replace(r"\.\w+$", "")
    read_pages: pl.LazyFrame = (
        read(con, SCANNED_PAGES, columns=["package_id"], version=version)
        .group_by("package_id")
        .agg(pages_read=pl.len().cast(pl.Int32))
    )
    report_parts: pl.DataFrame = (
        files.filter(pl.col("file_kind") == "pdf")
        .with_columns(stem=stem)
        .join(packages, on="package_id")
        .join(
            documents.select("document_id", "sha256", "page_count", "text_status"),
            on=["document_id", "sha256"],
            how="left",
        )
        .join(
            files.filter(pl.col("file_kind") == "page text")
            .group_by("package_id")
            .agg(scan_page_count=pl.len().cast(pl.Int32)),
            on="package_id",
            how="left",
        )
        .join(read_pages, on="package_id", how="left")
        .join(
            files.filter(pl.col("file_kind") == "cover page")
            .join(covers, on=["document_id", "sha256"], how="left")
            .select("cover_text", stem=stem, cover_document_id="document_id"),
            on="stem",
            how="left",
        )
        .join(
            links.select("url", senate_label="file_label", senate_file_size="file_size"),
            on="url",
            how="left",
        )
        .with_columns(
            package_issue_date="dd_effective_date",
            scan_pages_landed=pl.when(pl.col("scan_page_count").is_not_null()).then(
                pl.col("pages_read").fill_null(0)
            ),
            part_no=pl.coalesce(
                "scan_part_no",
                pl.col("stem").str.extract(r"sdoc\d+-(?:pt)?(\d+)$").cast(pl.Int32),
            ),
            is_counted=(pl.col("edition") == "scan")
            | (pl.col("edition") == "signed report") & (pl.col("stem") == pl.col("package_id"))
            | (pl.col("package_id") == pl.col("report_id"))
            & (pl.col("edition") == "congressional series"),
        )
        .select(REPORT_PARTS.schema.names())
        .sort("report_id", "package_id", "document_id")
        .collect()
    )
    told: list[tuple[object, ...]] = []
    for p in said:
        if report_of[p.id] != p.id:
            continue
        kind, has_property = report_kind(p.title)
        stated: Stated | None = STATED.get(p.id)
        covers_days: Period | None = stated.period if stated else period(p.title, kind)
        issue_basis: str = "day" if p.day_known else "year"
        if p.day_known and covers_days and covers_days.end == p.issued:
            issue_basis = "period end"
        siblings: list[Package] = [by_id[i] for i, report in report_of.items() if report == p.id]
        told.append(
            (
                p.id, p.citation, p.congress, p.session, p.kind_code, KIND_NAMES[p.kind_code],
                p.number, p.title, kind, has_property, *(covers_days or (None, None, None)),
                (f"page {stated.page_no}" if stated else "title") if covers_days else None,
                p.issued, issue_basis, len(siblings),
                DETAILS + p.id, p.issued, p.as_at, p.sourced_at,
            )
        )  # fmt: skip
    from_record: list[str] = [
        c
        for c in REPORTS.schema.names()
        if c not in {"page_count", "senate_period", "senate_details_url"}
    ]
    reports: pl.DataFrame = (
        pl.LazyFrame(told, {c: REPORTS.schema.to_polars()[c] for c in from_record}, orient="row")
        .join(
            report_parts.lazy()
            .filter("is_counted")
            .with_columns(pages=pl.coalesce("page_count", "scan_page_count"))
            .group_by("report_id")
            .agg(
                page_count=pl.when(pl.col("pages").is_not_null().all()).then(pl.col("pages").sum())
            ),
            on="report_id",
            how="left",
        )
        .join(
            links.select(
                report_id="package_id", senate_period="period", senate_details_url="details_url"
            ).unique(),
            on="report_id",
            how="left",
        )
        .select(REPORTS.schema.names())
        .sort("period_end", "report_id", nulls_last=True)
        .collect()
    )
    fields: pl.DataFrame = pl.DataFrame(
        [
            (p.id, n, *value, p.issued, p.as_at, p.sourced_at)
            for p in said
            for n, value in enumerate(p.fields, 1)
        ],
        CATALOGUE_FIELDS.schema.to_polars(),
        orient="row",
    )
    documents_listed: pl.DataFrame = (
        senate_documents(listed)
        .join(packages.select("package_id", "report_id"), on="package_id", how="left")
        .select(SENATE_DOCUMENTS.schema.names())
        .sort("congress", "url")
        .collect()
    )
    refuse(
        FILES.name,
        "known_packages",
        "every file is of a package whose record has landed.",
        files.join(packages, on="package_id", how="anti").select("document_id", "package_id"),
    )
    check(reports, report_parts, files, links, read(con, SCANNED_PAGES, version=version,
          columns=["package_id", "page_no", "page_text"]))  # fmt: skip
    built: list[tuple[Built, pl.DataFrame]] = [
        (REPORTS, reports),
        (REPORT_PARTS, report_parts),
        (FILES, files.select(FILES.schema.names()).sort("document_id").collect()),
        (CATALOGUE_FIELDS, fields),
        (SENATE_DOCUMENTS, documents_listed),
    ]
    for of, rows in built:
        unique_key(of.name, of.key, rows.lazy())
    replace_together(con, built)
    counts |= {of.name: rows.height for of, rows in built}
    periods: pl.DataFrame = reports.select("report_id", "period_start", "period_end")
    return counts | write_lines(con, report_parts.join(periods, on="report_id"))


def check(
    reports: pl.DataFrame,
    report_parts: pl.DataFrame,
    files: pl.LazyFrame,
    links: pl.LazyFrame,
    scanned_pages: pl.LazyFrame,
) -> None:
    """``CheckError`` unless the reports are as the files, the Senate and their own pages say."""
    parts: pl.LazyFrame = report_parts.lazy()
    refuse(
        FILES.name,
        "known_files",
        "every file is a PDF, or a cover page, page text or thumbnail of one.",
        files.filter(
            pl.col("file_kind").is_null()
            | pl.col("page_no").is_null()
            & pl.col("file_kind").is_in(["page text", "page thumbnail"])
        ).select("document_id", "media_type"),
    )
    refuse(
        REPORT_PARTS.name,
        "senate_links",
        "every file the Senate's page links to is one of the PDFs.",
        links.join(parts, on="url", how="anti").select("package_id", "url"),
    )
    refuse(
        REPORT_PARTS.name,
        "scan_pages",
        "a scan's PDF has a page for each page text.",
        parts.filter(pl.col("page_count") != pl.col("scan_page_count")),
    )
    refuse(
        REPORT_PARTS.name,
        "whole_is_its_parts",
        "the two parts of a report have the pages of the whole, and at most its first ones twice.",
        parts.filter((pl.col("edition") == "signed report") & pl.col("page_count").is_not_null())
        .group_by("package_id")
        .agg(
            whole=pl.col("page_count").filter(pl.col("part_no").is_null()).sum(),
            halves=pl.col("page_count").filter(pl.col("part_no").is_not_null()).sum(),
            files=pl.len(),
        )
        .filter(
            (pl.col("files") == 3)
            & ~(pl.col("halves") - pl.col("whole")).is_between(0, REPEATED_PAGES)
        ),
    )
    refuse(
        REPORTS.name,
        "counted_once",
        "each report has PDFs to count, and its parts are numbered apart.",
        reports.lazy()
        .join(
            parts.filter("is_counted")
            .group_by("report_id")
            .agg(counted=pl.len(), numbers=pl.col("part_no").n_unique()),
            on="report_id",
            how="left",
        )
        .filter(pl.col("counted").is_null() | (pl.col("counted") != pl.col("numbers")))
        .select("report_id", "counted", "numbers"),
    )
    refuse(
        REPORTS.name,
        "senate_periods",
        "the Senate's page gives a report the period its title has.",
        pl.LazyFrame(
            [
                (report_id, stated, start, end)
                for report_id, stated, start, end in reports.select(
                    "report_id", "senate_period", "period_start", "period_end"
                ).iter_rows()
                if stated
                and period(stated, "receipts and expenditures") != Period(start, end, "dates")
            ],
            ["report_id", "senate_period", "period_start", "period_end"],
            orient="row",
        ),
    )
    quoted: pl.LazyFrame = pl.LazyFrame(
        [(i, s.page_no, s.quote) for i, s in STATED.items()],
        {"package_id": pl.String(), "page_no": pl.Int32(), "quote": pl.String()},
        orient="row",
    )
    refuse(
        REPORTS.name,
        "periods_quoted",
        "a period that is not from the title is on the page it is said to be read on.",
        quoted.join(scanned_pages, on=["package_id", "page_no"]).filter(
            ~pl.col("page_text")
            .str.replace_all(r"-\n", "")
            .str.replace_all(r"\s+", " ")
            .str.contains(pl.col("quote"), literal=True)
        ),
    )
