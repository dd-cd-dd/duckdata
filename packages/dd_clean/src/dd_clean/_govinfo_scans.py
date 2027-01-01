"""What GPO has scanned of the printed reports of the House and the Senate, as tables.

``write_scans`` reads the text of the pages, for ``senate.disbursements`` too. ``build`` makes all
tables of a dataset of scans alone, the two of ``dd_scrape.house._govinfo``, which are alike but for
a few columns of ``volumes``, a row per package. ``files``, ``listing`` and
``catalogue_fields`` are GPO's records of the packages in full. ``documents`` and ``pages``
(``dd_clean._documents``), and ``scanned_pages``, ``scanned_words`` and ``scanned_layout`` out of
GPO's ALTO file for each page, follow the files as they land: they depend on the files alone, and a
build reads those landed since the last one. The rest is replaced as one.

GPO's volumes land over days, and the texts of some may never: a build takes what there is, and
``volumes`` says of each what that is.
The columns: ``incubator/V86__data_house_disbursement_scans.sql`` and ``V87``; the rules:
``docs/knowledge-base/house/disbursement_scans/clean_tables.md``.
"""

import re
from calendar import monthrange
from collections import Counter
from collections.abc import Iterator, Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from datetime import date, datetime, timedelta
from itertools import batched
from typing import Annotated, Final, Literal, NamedTuple, TypedDict
from xml.etree import ElementTree as ET

import duckdb
import narwhals as nw
import polars as pl
from loguru import logger

from dd_clean._documents import documents_table, pages_table, write_documents
from dd_clean._lake import LINEAGE_COLUMNS, LakeFrame, Table, columns, landed
from dd_clean._polars import read, refuse, replace_together, snapshot, unique_key
from dd_scrape._documents import COLUMNS
from duckdata import LINEAGE
from duckdata.registry import KnownDatasetName, table

CONTENT: Final = "https://www.govinfo.gov/content/pkg/"
DETAILS: Final = "https://www.govinfo.gov/app/details/"
MODS: Final = "{http://www.loc.gov/mods/v3}"
KIND_NAMES: Final[Mapping[str, str]] = {
    "HDOC": "House Document",
    "HMDOC": "House Miscellaneous Document",
    "HEDOC": "House Executive Document",
    "HPRT": "House Committee Print",
}
COMMIT_FILES: Final = 2_000
"""Page texts to a transaction, some 200 MB of files: what a killed build reads again."""
TASK_FILES: Final = 50
"""To a worker at a time."""
WORKERS: Final = 2
MARGINS: Final = ("TopMargin", "LeftMargin", "RightMargin", "BottomMargin")
BLOCK: Final = frozenset({"language", "LANG", "CS"})
"""ABBYY names the language ``LANG`` where the standard has ``language``."""
BOXES: Final[Mapping[str, frozenset[str]]] = {
    **dict.fromkeys((*MARGINS, "PrintSpace", "Illustration", "GraphicalElement"), frozenset()),
    "ComposedBlock": frozenset({"TYPE"}),
    "TextBlock": BLOCK,
    "TextLine": frozenset({"CS"}),
}
"""The elements with a place on the page, each a row of ``scanned_layout``, and what they say beside
it. ``ID`` is not carried: ``box_no`` and ``word_no`` stand for it."""
PLACE: Final = frozenset({"ID", "HPOS", "VPOS", "WIDTH", "HEIGHT"})
WORD: Final = PLACE | {"CONTENT", "WC", "STYLE", "SUBS_TYPE", "SUBS_CONTENT"}
PAGE: Final = frozenset({"ID", "PHYSICAL_IMG_NR", "WIDTH", "HEIGHT"})
HEAD: Final = frozenset(
    {
        *("MeasurementUnit", "sourceImageInformation", "fileName", "OCRProcessing"),
        *("ocrProcessingStep", "processingDateTime", "processingSoftware"),
        *("softwareCreator", "softwareName", "softwareVersion"),
    }
)
"""The elements of ``Description``. ``softwareCreator`` is in no column: it is the name's maker."""


class ScannedPages(TypedDict, closed=True):
    """The columns of ``scanned_pages``."""

    document_id: nw.String
    package_id: nw.String
    pdf_document_id: nw.String
    page_no: nw.Int32
    page_text: nw.String
    word_count: nw.Int32
    mean_confidence: nw.Float64
    width_px: nw.Int32
    height_px: nw.Int32
    ocr_software: nw.String
    ocr_date: nw.Date
    image_file: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class ScannedWords(TypedDict, closed=True):
    """The columns of ``scanned_words``."""

    document_id: nw.String
    package_id: nw.String
    page_no: nw.Int32
    word_no: nw.Int32
    line_box_no: nw.Int32
    word: nw.String
    left_px: nw.Int32
    top_px: nw.Int32
    width_px: nw.Int32
    height_px: nw.Int32
    confidence: nw.Float64
    style: nw.String
    hyphen_part: nw.Int32
    whole_word: nw.String
    has_hyphen: nw.Boolean
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class ScannedLayout(TypedDict, closed=True):
    """The columns of ``scanned_layout``."""

    document_id: nw.String
    package_id: nw.String
    page_no: nw.Int32
    box_no: nw.Int32
    parent_box_no: nw.Int32
    box_kind: nw.String
    block_type: nw.String
    language: nw.String
    is_corrected: nw.Boolean
    left_px: nw.Int32
    top_px: nw.Int32
    width_px: nw.Int32
    height_px: nw.Int32
    polygon: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class Files(TypedDict, closed=True):
    """The columns of ``files``."""

    document_id: nw.String
    package_id: nw.String
    file_kind: nw.String
    page_no: nw.Int32
    volume_image_no: nw.Int32
    url: nw.String
    media_type: nw.String
    bytes: nw.Int64
    sha256: nw.String
    is_landed: nw.Boolean
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class CatalogueFields(TypedDict, closed=True):
    """The columns of ``catalogue_fields``."""

    package_id: nw.String
    field_no: nw.Int32
    field_path: nw.String
    field_position: nw.String
    attribute: nw.String
    value: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class Listing(TypedDict, closed=True):
    """The columns of ``listing``."""

    package_id: nw.String
    title: nw.String
    browse_line1: nw.String
    browse_line2: nw.String
    publish_date: nw.Date
    pdf_url: nw.String
    pdf_mib: nw.Float64
    browse_path: nw.String
    browse_row_no: nw.Int32
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


type ScannedPagesRows = Annotated[pl.DataFrame, ScannedPages]
type ScannedWordsRows = Annotated[pl.DataFrame, ScannedWords]
type ScannedLayoutRows = Annotated[pl.DataFrame, ScannedLayout]
type FilesRows = Annotated[pl.DataFrame, Files]
type CatalogueFieldsRows = Annotated[pl.DataFrame, CatalogueFields]
type ListingRows = Annotated[pl.DataFrame, Listing]


class Scans(NamedTuple):
    """The tables of the page texts, which change as one: a file's rows are in all three or none."""

    pages: Table[LakeFrame, ScannedPagesRows]
    words: Table[LakeFrame, ScannedWordsRows]
    layout: Table[LakeFrame, ScannedLayoutRows]


def scans(dataset: KnownDatasetName) -> Scans:
    return Scans(
        Table(
            table("data", dataset, "scanned_pages"),
            columns(ScannedPages),
            ("document_id",),
            frozenset({"mean_confidence", "ocr_date", "image_file"}),
        ),
        Table(
            table("data", dataset, "scanned_words"),
            columns(ScannedWords),
            ("document_id", "word_no"),
            frozenset({"style", "hyphen_part", "whole_word"}),
        ),
        Table(
            table("data", dataset, "scanned_layout"),
            columns(ScannedLayout),
            ("document_id", "box_no"),
            frozenset({"parent_box_no", "block_type", "language", "polygon"}),
        ),
    )


class Word(NamedTuple):
    """A row of ``scanned_words`` without its page."""

    word_no: int
    line_box_no: int
    word: str
    left_px: int
    top_px: int
    width_px: int
    height_px: int
    confidence: float
    style: str | None
    hyphen_part: int | None
    whole_word: str | None
    has_hyphen: bool


class Box(NamedTuple):
    """A row of ``scanned_layout`` without its page."""

    box_no: int
    parent_box_no: int | None
    box_kind: str
    block_type: str | None
    language: str | None
    is_corrected: bool
    left_px: int
    top_px: int
    width_px: int
    height_px: int
    polygon: str | None


class Page(NamedTuple):
    """What one file says."""

    page_text: str
    word_count: int
    mean_confidence: float | None
    width_px: int
    height_px: int
    ocr_software: str
    ocr_date: date | None
    image_file: str | None
    words: list[Word]
    boxes: list[Box]
    unread: Counter[str]
    """Elements and attributes that no column has, by name."""


def read_alto(sent: bytes) -> Page:
    """One ALTO file. ``ValueError`` if it is none, or not measured in pixels.

    Elements are found whatever their namespace: a third of tesseract's files have them in none.
    """
    root: ET.Element = ET.fromstring(sent)
    page: ET.Element | None = root.find("{*}Layout/{*}Page")
    unit: str | None = root.findtext("{*}Description/{*}MeasurementUnit")
    if root.tag.rpartition("}")[2] != "alto" or page is None or unit != "pixel":
        raise ValueError(f"{root.tag} in {unit}, not a page in ALTO and pixels")
    words: list[Word] = []
    boxes: list[Box] = []
    unread: Counter[str] = Counter()
    blocks: list[list[str]] = []
    """The lines of each block of text."""

    def place(e: ET.Element) -> tuple[int, int, int, int]:
        left, top, width, height = (int(e.attrib[c]) for c in ("HPOS", "VPOS", "WIDTH", "HEIGHT"))
        return left, top, width, height

    def line(of: ET.Element, box_no: int) -> str:
        text: str = ""
        for e in of:
            kind: str = e.tag.rpartition("}")[2]
            if kind == "String":
                said: Mapping[str, str] = e.attrib
                unread.update(f"String@{a}" for a in said.keys() - WORD)
                unread.update(f"String/{c.tag.rpartition('}')[2]}" for c in e)
                half: str | None = said.get("SUBS_TYPE")
                words.append(
                    Word(
                        len(words) + 1,
                        box_no,
                        said["CONTENT"],
                        *place(e),
                        float(said["WC"]),
                        said.get("STYLE"),
                        int(half.removeprefix("HypPart")) if half else None,
                        said.get("SUBS_CONTENT"),
                        has_hyphen=False,
                    )
                )
                text += said["CONTENT"]
            elif kind == "HYP":
                words[-1] = words[-1]._replace(has_hyphen=True)
                text += "-"
            elif kind == "SP":  # the gap between two words, whose places tell it
                text += " "
            else:
                unread[f"TextLine/{kind}"] += 1
        return text

    def walk(of: ET.Element, parent: int | None) -> None:
        for e in of:
            kind: str = e.tag.rpartition("}")[2]
            if kind not in BOXES:
                unread[kind] += kind != "Shape"  # which is read with the box it is of
                continue
            unread.update(f"{kind}@{a}" for a in e.attrib.keys() - PLACE - BOXES[kind])
            polygon: ET.Element | None = e.find("{*}Shape/{*}Polygon")
            box_no: int = len(boxes) + 1
            boxes.append(
                Box(
                    box_no,
                    parent,
                    kind,
                    e.get("TYPE"),
                    e.get("language") or e.get("LANG"),
                    e.get("CS") in ("1", "true"),
                    *place(e),
                    None if polygon is None else polygon.attrib["POINTS"],
                )
            )
            if kind == "TextLine":
                blocks[-1].append(line(e, box_no))
            else:
                if kind == "TextBlock":
                    blocks.append([])
                walk(e, box_no)

    walk(page, None)
    about: dict[str, str] = {
        e.tag.rpartition("}")[2]: (e.text or "").strip() for e in root.iterfind("{*}Description//")
    }
    unread.update([*(about.keys() - HEAD), *(f"Page@{a}" for a in page.attrib.keys() - PAGE)])
    unread.update(
        kind
        for e in root
        if (kind := e.tag.rpartition("}")[2]) not in ("Description", "Layout")
        and (len(e) or e.attrib or (e.text or "").strip())  # ABBYY writes an empty ``Styles``
    )
    read_on: str | None = about.get("processingDateTime")
    return Page(
        "\n\n".join("\n".join(lines) for lines in blocks if any(lines)),
        len(words),
        sum(w.confidence for w in words) / len(words) if words else None,
        int(page.attrib["WIDTH"]),
        int(page.attrib["HEIGHT"]),
        f"{about['softwareName']} {about.get('softwareVersion', '')}".strip(),
        date.fromisoformat(read_on[:10]) if read_on else None,
        about.get("fileName") or None,
        words,
        boxes,
        unread,
    )


def _read(
    files: Sequence[tuple[str, bytes]],
) -> tuple[tuple[pl.DataFrame, pl.DataFrame, pl.DataFrame], Counter[str]]:
    """The rows of the three tables for ``files``, by ``document_id``, and what was left unread."""
    pages: list[tuple[object, ...]] = []
    words: list[tuple[object, ...]] = []
    boxes: list[tuple[object, ...]] = []
    unread: Counter[str] = Counter()
    about: int = Page._fields.index("words")
    for document_id, sent in files:
        try:
            page: Page = read_alto(sent)
        except (ValueError, KeyError, IndexError, ET.ParseError) as e:
            raise ValueError(f"{document_id}: {e!r}") from e
        pages.append((document_id, *page[:about]))
        words += [(document_id, *word) for word in page.words]
        boxes += [(document_id, *box) for box in page.boxes]
        unread += page.unread
    page_schema, word_schema, box_schema = (
        pl.Schema({c: of.to_polars()[c] for c in ("document_id", *fields)})
        for of, fields in (
            (columns(ScannedPages), Page._fields[:about]),
            (columns(ScannedWords), Word._fields),
            (columns(ScannedLayout), Box._fields),
        )
    )
    return (
        pl.DataFrame(pages, page_schema, orient="row"),
        pl.DataFrame(words, word_schema, orient="row"),
        pl.DataFrame(boxes, box_schema, orient="row"),
    ), unread


def _among(ids: Sequence[str]) -> str:
    """The predicate for ``ids``, names of GPO's files."""
    return f"document_id in ({', '.join(f"'{i}'" for i in ids)})"


def write_scans(
    con: duckdb.DuckDBPyConnection, dataset: KnownDatasetName, files: pl.LazyFrame
) -> dict[str, int]:
    """Bring ``scans(dataset)`` up to the page texts in the clean ``documents``; the rows each has.

    ``files`` has the ``document_id``, ``package_id``, ``page_no`` and ``sha256`` of each page text
    GPO now records. Read are those ``documents`` has and the three tables lack, or hold of another
    landing or as another page; those GPO has no more are deleted. Elements and attributes of a
    file that no column has are logged, with their number: they stay in raw.
    """
    raw: Table = landed(table("raw", dataset, "documents"), COLUMNS)
    staged: Scans = scans(dataset)
    version: int = snapshot(con)
    found: pl.DataFrame = (
        read(
            con,
            raw,
            columns=["document_id", "sha256", "parts", "part_no", *LINEAGE],
            where="media_type = 'text/xml'",
            version=version,
            rowid="row_id",
        )
        .join(files, on=["document_id", "sha256"])
        .join(
            read(
                con,
                documents_table(dataset),
                columns=["document_id", "sha256"],
                where="media_type = 'text/xml'",
                version=version,
            ),
            on=["document_id", "sha256"],
            how="semi",
        )
        .collect()
    )
    refuse(
        raw.name,
        "page_text_whole",
        "a page's text is one part of a file, and there once.",
        found.lazy().filter(
            (pl.col("parts") != 1)
            | (pl.col("part_no") != 1)
            | pl.col("document_id").is_duplicated()
        ),
    )
    key: list[str] = ["document_id", "package_id", "page_no", *LINEAGE]
    held: pl.LazyFrame = read(con, staged.pages, columns=key)
    gone: list[str] = (
        held.join(files, on="document_id", how="anti").collect()["document_id"].to_list()
    )
    for ids in batched(gone, COMMIT_FILES, strict=False):
        empty = [(of, of.schema.to_polars().to_frame()) for of in staged]
        replace_together(con, empty, where=_among(ids), may_be_empty=True)
    todo: pl.DataFrame = found.lazy().join(held, on=key, how="anti").sort("row_id").collect()
    unread: Counter[str] = Counter()
    with ProcessPoolExecutor(WORKERS) as pool:
        for lot in todo.iter_slices(COMMIT_FILES):
            # the text files among the rows from the first to the last, the PDFs between them not
            sent = con.sql(
                f"select rowid, document_id, content from {raw.name} "  # noqa: S608
                f"at (version => {version:d}) where media_type = 'text/xml' "
                f"and rowid between {lot['row_id'].min():d} and {lot['row_id'].max():d}"
            ).fetchall()
            wanted: set[int] = {*lot["row_id"]}
            bodies: list[tuple[str, bytes]] = [(i, body) for n, i, body in sent if n in wanted]
            if len(bodies) != lot.height:
                raise ValueError(f"{raw.name}: {len(bodies)} files read, {lot.height} looked for")
            parsed = [*pool.map(_read, batched(bodies, TASK_FILES, strict=False))]
            about: pl.DataFrame = lot.select(*key, pdf_document_id=pl.col("package_id") + ".pdf")
            replace_together(
                con,
                [
                    (
                        of,
                        pl.concat([frames[n] for frames, _ in parsed])
                        .join(about, on="document_id", how="left", maintain_order="left")
                        .select(of.schema.names()),
                    )
                    for n, of in enumerate(staged)
                ],
                where=_among([*lot["document_id"]]),
                may_be_empty=True,  # no page of the lot may have a word
            )
            unread += sum((left for _, left in parsed), Counter[str]())
            logger.info(f"{staged.pages.name}: {lot.height:,} of {todo.height:,} pages read")
    if unread:
        logger.warning(f"{staged.pages.name}: in no column, {dict(unread.most_common())}")
    return {
        of.name: con.sql(f"select count(*) from {of.name}").fetchall()[0][0]  # noqa: S608
        for of in staged
    }


type Basis = Literal["dates", "to_a_day", "year_ending", "fiscal_year", "year"]


class Period(NamedTuple):
    """The days a report covers, as its title states them."""

    start: date | None
    """Unknown where the title has the last day alone."""
    end: date
    basis: Basis


_MONTHS: Final = [f"{date(1, n, 1):%b}".lower() for n in range(1, 13)]
_MONTH: Final = (
    r"((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)"
    r"(?:uary|ruary|ch|il|e|y|ust|tember|ober|ember|t)?)(?![a-z])\.?"
)
_DAY: Final = rf"{_MONTH} (\d+)(?:,? (\d{{4}}))?"
_TAKEN_UP: Final = re.compile(
    rf"{_MONTH} (\d+), (\d{{4}})[.\]]* (?:-- )?(?i:read|referred|laid|ordered)\b"
)
"""The day in a title on which the House had the report read, referred, laid aside or printed."""


def _on(month: str, day: str, year: str) -> date:
    """The day; the last of the month for a day it has not, as ``June 31, 1989`` in one title."""
    number: int = _MONTHS.index(month[:3].lower()) + 1
    return date(int(year), number, min(int(day), monthrange(int(year), number)[1]))


def _year(first: int, last: int) -> Period:
    return Period(date(first, 1, 1), date(last, 12, 31), "year")


def period(stated: str) -> Period | None:
    """The period a title states, or ``None``; never the day the House had the report printed.

    Of several periods, one after the other, from the first day to the last.
    """
    text: str = re.sub(r"(?i)\ba\.d\. |\b(?:the|day of) ", "", " ".join(stated.split()))
    text = re.sub(r"(?i)\bfirst\b", "1st", text)
    text = re.sub(rf"(\d+)(?:st|d|nd|rd|th) (?:of )?{_MONTH}", r"\2 \1", text)
    text = re.sub(rf"\[?{_MONTH} \d+, \d{{4}}[.\]]* -- .*", "", text)
    spans: list[tuple[str, ...]] = [
        s for s in re.findall(rf"{_DAY}[.,]*(?: to,? | ?--? ?){_DAY}", text) if s[5]
    ]
    found: Period | None = None
    if spans:
        begin, end = spans[0], spans[-1]
        found = Period(_on(begin[0], begin[1], begin[2] or begin[5]), _on(*end[3:]), "dates")
    elif ending := re.search(rf"(?:year|months) (?:ending|ended) {_DAY}", text):
        last: date = _on(ending[1], ending[2], ending[3])
        after: date = last + timedelta(days=1)
        found = Period(after.replace(year=after.year - 1), last, "year_ending")
    elif fiscal := re.search(r"Fiscal year (\d{4})|(?i:report of clerk of house), (\d{4})$", text):
        year: int = int(fiscal[1] or fiscal[2])
        found = Period(date(year - 1, 7, 1), date(year, 6, 30), "fiscal_year")
    elif years := re.search(r"from (\d{4}) to (\d{4})", text):
        found = _year(int(years[1]), int(years[2]))
    elif until := re.search(rf"(?:office|up) to {_MONTH} (\d+), (\d{{4}})", text, re.IGNORECASE):
        found = Period(None, _on(until[1], until[2], until[3]), "to_a_day")
    elif one := re.search(
        r"(?:year|fund of|contingent fund|Reps\.) (\d{4})|(?<!\d), (1\d{3})(?:\.|$)",
        text,
        re.IGNORECASE,
    ):
        found = _year(*[int(one[1] or one[2])] * 2)
    return found


class Sent(NamedTuple):
    """A row of raw ``packages``."""

    package_id: str
    collection_code: str
    doc_class: str
    title: str
    date_issued: date
    page_extent: str
    date_ingested: date
    record_change_date: date
    mods: str
    dd_effective_date: date
    dd_as_at_date: datetime
    dd_sourced_at: datetime


type IssueBasis = Literal["day", "period_end", "period_start", "year"]


class Record(NamedTuple):
    """What ``volumes`` takes from the catalogue record of a package."""

    package_id: str
    collection_code: str
    title: str
    period_start: date | None
    period_end: date | None
    period_basis: Basis | None
    period_source: Literal["title", "catalogue"] | None
    congress: int
    session: int
    citation: str | None
    document_kind_code: str
    document_kind_name: str
    document_no: int | None
    jacket_no: str | None
    serial_set_no: str | None
    serial_set_title: str | None
    committee_name: str | None
    issue_date: date
    issue_date_basis: IssueBasis
    title_date: date | None
    page_count: int
    details_url: str
    ingested_date: date
    record_changed_date: date
    dd_effective_date: date
    dd_as_at_date: datetime
    dd_sourced_at: datetime


RECORD: Final = pl.Schema(
    {
        **dict.fromkeys(("package_id", "collection_code", "title"), pl.String()),
        **dict.fromkeys(("period_start", "period_end"), pl.Date()),
        **dict.fromkeys(("period_basis", "period_source"), pl.String()),
        **dict.fromkeys(("congress", "session"), pl.Int32()),
        **dict.fromkeys(("citation", "document_kind_code", "document_kind_name"), pl.String()),
        "document_no": pl.Int32(),
        **dict.fromkeys(("jacket_no", "serial_set_no", "serial_set_title"), pl.String()),
        "committee_name": pl.String(),
        "issue_date": pl.Date(),
        "issue_date_basis": pl.String(),
        "title_date": pl.Date(),
        "page_count": pl.Int32(),
        "details_url": pl.String(),
        **dict.fromkeys(("ingested_date", "record_changed_date"), pl.Date()),
        **nw.Schema(LINEAGE_COLUMNS).to_polars(),
    }
)


def record(sent: Sent, root: ET.Element) -> Record:
    """The row of a package; ``root`` is its ``mods``. ``ValueError`` for a kind or size unknown."""
    about: dict[str, str] = {
        e.tag.removeprefix(MODS): text
        for of in root.iterfind(f"{MODS}extension")
        if of.find(f"{MODS}docClass") is not None
        for e in of
        if (text := (e.text or "").strip())
    }
    pages: re.Match[str] | None = re.fullmatch(
        r"(\d+) (?:p\.|digital object pages)", sent.page_extent
    )
    if sent.doc_class not in KIND_NAMES or not pages:
        raise ValueError(
            f"{sent.package_id}: a {sent.doc_class!r} of {sent.page_extent!r} is no kind or size "
            "that is known"
        )
    serial_set_title, _, contents = about.get("browseSerial", "").partition(";")[2].partition(";")
    covers: Period | None = period(sent.title)
    source: Literal["title", "catalogue"] = "title"
    # the bound volume's contents, which are this report's own where they are a single document's
    if covers is None and re.match(r"(?:No\. |#)\d+:? [A-Z]", contents):
        covers, source = period(contents), "catalogue"
    taken_up: re.Match[str] | None = _TAKEN_UP.search(sent.title)
    title_date: date | None = _on(taken_up[1], taken_up[2], taken_up[3]) if taken_up else None
    basis: IssueBasis = "day"
    if title_date == sent.date_issued:
        pass  # also where that is the last day covered
    elif root.find(f"{MODS}extension/{MODS}dateIssued[@notSpecified]") is not None:
        basis = "year"
    elif covers and sent.date_issued == covers.start:
        basis = "period_start"
    elif covers and sent.date_issued == covers.end:
        basis = "period_end"
    number: str | None = about.get("documentNumber")
    return Record(
        package_id=sent.package_id,
        collection_code=sent.collection_code,
        title=" ".join(sent.title.split()),
        period_start=covers.start if covers else None,
        period_end=covers.end if covers else None,
        period_basis=covers.basis if covers else None,
        period_source=source if covers else None,
        congress=int(about["congress"]),
        session=int(about["session"]),
        citation=about.get("citation"),
        document_kind_code=sent.doc_class,
        document_kind_name=KIND_NAMES[sent.doc_class],
        document_no=int(number) if number else None,
        jacket_no=about.get("jacketId"),
        serial_set_no=about.get("serialSetNumber"),
        serial_set_title=serial_set_title or None,
        committee_name=root.findtext(
            f"{MODS}extension/{MODS}congCommittee/{MODS}name[@type='authority-standard']"
        ),
        issue_date=sent.date_issued,
        issue_date_basis=basis,
        title_date=title_date,
        page_count=int(pages[1]),
        details_url=DETAILS + sent.package_id,
        ingested_date=sent.date_ingested,
        record_changed_date=sent.record_change_date,
        dd_effective_date=sent.dd_effective_date,
        dd_as_at_date=sent.dd_as_at_date,
        dd_sourced_at=sent.dd_sourced_at,
    )


def values(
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
        yield from values(e, f"{at}/", f"{position}/")


QUALITY: Final = r"""
    select document_id,
           (count(*) filter (page_text <> '') / count(*))::double as text_page_share,
           sum(len(regexp_extract_all(page_text, '\S*[A-Za-z]{{2}}\S*')))::bigint as word_count,
           (sum(len(regexp_extract_all(
                page_text,
                '(?i)\S*(?:[bcdfghjklmnpqrstvwz]{{5}}|a{{3}}|e{{3}}|o{{3}}|u{{3}}|i{{4}})\S*'
            ))) / nullif(word_count, 0))::double as garbled_word_share
    from {pages} at (version => {version:d})
    group by all
"""
"""Of each PDF, what its own text is like. A word has two letters side by side; a garbled one five
consonants or the same vowel three times, as ``ccccsccecscccs`` read for a line of dots. ``x``
is no such consonant: the disclosures have account numbers struck out with it."""


def legibility(
    con: duckdb.DuckDBPyConnection, dataset: KnownDatasetName, files: pl.LazyFrame, version: int
) -> tuple[pl.LazyFrame, pl.LazyFrame]:
    """How well the scans read: by ``package_id`` in the page texts, by ``document_id`` in the PDFs.

    ``files`` has the ``document_id`` and ``is_landed`` of each file GPO now records.
    """
    scanned: pl.LazyFrame = (
        read(
            con,
            scans(dataset).pages,
            columns=["document_id", "package_id", "word_count", "mean_confidence"],
            version=version,
        )
        # a page text GPO has replaced is held until the new one lands, and is not counted
        .join(files.filter("is_landed"), on="document_id", how="semi")
        .group_by("package_id")
        .agg(
            page_texts_landed=pl.len().cast(pl.Int32),
            # of the words: a page without any has no mean, and weighs nothing
            mean_confidence=(pl.col("mean_confidence") * pl.col("word_count")).sum()
            / pl.col("word_count").sum(),
        )
        .with_columns(pl.col("mean_confidence").fill_nan(None))
    )
    return scanned, pl.DataFrame(
        con.sql(QUALITY.format(pages=pages_table(dataset).name, version=version))
    ).lazy()


def build[V: pl.DataFrame](
    con: duckdb.DuckDBPyConnection,
    dataset: KnownDatasetName,
    volumes: Table[LakeFrame, V],
    own: Mapping[str, pl.Expr],
) -> dict[str, int]:
    """Bring the tables of ``dataset`` up to the files landed; the rows each then has.

    ``own`` makes the columns of ``volumes`` that the other dataset has not, out of the rest. The
    documents' tables come first, in transactions of their own; the other four then change as one.
    """
    text: pl.DataType = pl.String()
    raw_listing, raw_packages, raw_files = (
        landed(table("raw", dataset, name), schema)
        for name, schema in (
            (
                "listing",
                pl.Schema(
                    {
                        "browse_path": text,
                        "row_no": pl.Int32(),
                        **dict.fromkeys(
                            ("package_id", "title", "browse_line1", "browse_line2"), text
                        ),
                        **dict.fromkeys(("publish_date", "pdf_file", "pdf_size"), text),
                    }
                ),
            ),
            (
                "packages",
                pl.Schema(
                    {
                        **dict.fromkeys(
                            ("package_id", "collection_code", "doc_class", "title"), text
                        ),
                        "date_issued": pl.Date(),
                        "page_extent": text,
                        **dict.fromkeys(("date_ingested", "record_change_date"), pl.Date()),
                        "mods": text,
                    }
                ),
            ),
            (
                "files",
                pl.Schema(
                    {
                        **dict.fromkeys(("package_id", "file_name", "media_type"), text),
                        "bytes": pl.Int64(),
                        **dict.fromkeys(("sha256", "url"), text),
                    }
                ),
            ),
        )
    )
    target: str = table("data", dataset, "files")
    counts: dict[str, int] = write_documents(con, dataset, workers=WORKERS)
    files: pl.LazyFrame = numbered(target, read(con, raw_files, columns=raw_files.schema.names()))
    if files.collect().is_empty():
        raise ValueError(
            f"{raw_files.name} is empty: just scrape {dataset.replace('.', ' ')} --from-scratch"
        )
    texts: pl.LazyFrame = files.filter(pl.col("file_kind") == "page_text")
    counts |= write_scans(con, dataset, texts)

    # from here on everything is as of one snapshot, whatever a crawl lands meanwhile
    version: int = snapshot(con)
    listed, records, sent_files = (
        read(con, raw, columns=raw.schema.names(), version=version)
        for raw in (raw_listing, raw_packages, raw_files)
    )
    documents: pl.LazyFrame = read(
        con, documents_table(dataset), columns=["document_id", "sha256", "page_count"],
        version=version,
    )  # fmt: skip
    files = (
        numbered(target, sent_files)
        .join(
            documents.select("document_id", "sha256", is_landed=pl.lit(value=True)),
            on=["document_id", "sha256"],
            how="left",
        )
        .with_columns(pl.col("is_landed").fill_null(value=False))
    )
    said: list[Record] = []
    fields: list[tuple[object, ...]] = []
    for row in records.collect().iter_rows():
        sent = Sent(*row)
        root: ET.Element = ET.fromstring(sent.mods)
        said.append(record(sent, root))
        fields += [
            (sent.package_id, n, *value, *sent[Sent._fields.index("dd_effective_date") :])
            for n, value in enumerate(values(root), 1)
        ]
    pdfs: pl.LazyFrame = (
        files.filter(pl.col("file_kind") == "pdf")
        .join(documents, on=["document_id", "sha256"], how="left")
        .select(
            "package_id", pdf_document_id="document_id", pdf_url="url", pdf_bytes="bytes",
            is_pdf_landed="is_landed", pdf_page_count="page_count",
        )
    )  # fmt: skip
    scanned, quality = legibility(con, dataset, files, version)
    known: pl.LazyFrame = (
        pl.LazyFrame(said, RECORD, orient="row")
        .join(
            listed.select("package_id", is_listed=pl.lit(value=True)), on="package_id", how="left"
        )
        .join(pdfs, on="package_id", how="left")
        .join(scanned, on="package_id", how="left")
        .join(quality, left_on="pdf_document_id", right_on="document_id", how="left")
        .with_columns(
            pl.col("is_listed").fill_null(value=False),
            pl.col("page_texts_landed").fill_null(0),
            # a PDF GPO has replaced is described by the new one's text or not at all
            *(pl.when("is_pdf_landed").then(c) for c in ("text_page_share", "garbled_word_share")),
        )
        .with_columns(are_page_texts_landed=pl.col("page_texts_landed") == pl.col("page_count"))
    )
    listing: pl.DataFrame = (
        listed.with_columns(
            pl.col("publish_date").str.to_date("%B %-d, %Y"),
            pdf_url=CONTENT + pl.col("pdf_file"),
            pdf_mib=pl.col("pdf_size").str.extract(r"^D?([\d.]+) [KMG]B$").cast(pl.Float64)
            * pl.col("pdf_size")
            .str.extract(r" ([KMG])B$")
            .replace_strict({"K": 1 / 1024, "M": 1.0, "G": 1024.0}, return_dtype=pl.Float64),
            browse_row_no="row_no",
        )
        .select(columns(Listing).names())
        .sort("package_id")
        .collect()
    )
    check(dataset, known, files, listed)
    built: list[
        tuple[
            Table[LakeFrame, V]
            | Table[LakeFrame, FilesRows]
            | Table[LakeFrame, ListingRows]
            | Table[LakeFrame, CatalogueFieldsRows],
            pl.DataFrame,
        ]
    ] = [
        (
            volumes,
            known.with_columns(**own)
            .select(volumes.schema.names())
            .sort("issue_date", "package_id")
            .collect(),
        ),
        (
            Table(
                target,
                columns(Files),
                ("document_id",),
                frozenset({"page_no", "volume_image_no"}),
            ),
            files.select(columns(Files).names()).sort("document_id").collect(),
        ),
        (Table(table("data", dataset, "listing"), columns(Listing), ("package_id",)), listing),
        (
            Table(
                table("data", dataset, "catalogue_fields"),
                columns(CatalogueFields),
                ("package_id", "field_no"),
                frozenset({"attribute"}),
            ),
            pl.DataFrame(fields, columns(CatalogueFields).to_polars(), orient="row"),
        ),
    ]
    for of, rows in built:
        unique_key(of.name, of.key, rows.lazy())
    replace_together(con, built)
    return counts | {of.name: rows.height for of, rows in built}


def numbered(target: str, sent: pl.LazyFrame) -> pl.LazyFrame:
    """Raw ``files`` with the kind of each and, of a page's, the page of the PDF it is of.

    ``CheckError``, as of ``target``, for a file that is no PDF, page's text or page's thumbnail.
    GPO numbers the images through the bound volume, some reports from 23 and some from 551 on,
    so the n-th of a package is page n.
    """
    image: pl.Expr = pl.col("file_name").str.extract(r"-(\d+)\.(?:xml|gif)$").cast(pl.Int32)
    files: pl.LazyFrame = (
        sent.with_columns(
            file_kind=pl.col("media_type").replace_strict(
                {
                    "application/pdf": "pdf",
                    "text/xml": "page_text",
                    "image/gif": "page_thumbnail",
                },
                default=None,
            ),
            volume_image_no=image,
        )
        .with_columns(
            page_no=pl.when(pl.col("volume_image_no").is_not_null()).then(
                pl.col("volume_image_no").rank("dense").over("package_id", "file_kind")
            ).cast(pl.Int32)
        )
        .rename({"file_name": "document_id"})
    )  # fmt: skip
    refuse(
        target,
        "known_files",
        "every file is a package's PDF, or the text or thumbnail of a numbered page.",
        files.filter(
            pl.col("file_kind").is_null()
            | (pl.col("page_no").is_null() & (pl.col("file_kind") != "pdf"))
            | (
                (pl.col("file_kind") == "pdf")
                & (pl.col("document_id") != pl.col("package_id") + ".pdf")
            )
        ).select("document_id", "media_type"),
    )
    return files


def check(
    dataset: KnownDatasetName, volumes: pl.LazyFrame, files: pl.LazyFrame, listed: pl.LazyFrame
) -> None:
    """``CheckError`` unless the list, the files and the catalogue have the same packages and pages.

    A file that has not landed is no fault. A PDF of another number of pages is logged.
    """
    refuse(
        table("data", dataset, "volumes"),
        "has_record",
        "each package listed, or with files, has a catalogue record.",
        pl.concat([listed.select("package_id"), files.select("package_id")])
        .unique()
        .join(volumes, on="package_id", how="anti"),
    )
    refuse(
        table("data", dataset, "volumes"),
        "one_pdf",
        "each package is one PDF.",
        volumes.filter(pl.col("pdf_document_id").is_null()).select("package_id"),
    )
    refuse(
        table("data", dataset, "volumes"),
        "page_texts",
        "each package has as many page texts as the catalogue gives it pages.",
        volumes.join(
            files.filter(pl.col("file_kind") == "page_text")
            .group_by("package_id")
            .agg(page_texts=pl.len()),
            on="package_id",
            how="left",
        )
        .filter(pl.col("page_texts").fill_null(0) != pl.col("page_count"))
        .select("package_id", "page_count", "page_texts"),
    )
    odd: list[str] = (
        volumes.filter(pl.col("pdf_page_count") != pl.col("page_count"))
        .collect()["package_id"]
        .to_list()
    )
    if odd:  # no reason to hold back the other reports: ``volumes`` has both numbers
        logger.warning(
            f"{dataset}: the PDF has other than the catalogue's pages, so page_no of pages may not "
            f"be that of scanned_pages: {', '.join(odd)}"
        )
