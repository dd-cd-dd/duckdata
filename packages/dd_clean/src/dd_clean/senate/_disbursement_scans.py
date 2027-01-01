"""The machine-read pages of the scanned reports: their text, each word and each box.

GPO has one ALTO file for each page of a scan: ``scanned_pages`` has a row per file, and
``scanned_words`` and ``scanned_layout`` what is in it. They depend on the files alone and there are
57,000, so like the documents (``dd_clean._documents``) they are not replaced whole: a build reads
the files landed since the last one. The columns: ``incubator/V91__data_senate_disbursements.sql``;
the rules: ``docs/knowledge-base/senate/disbursements/clean_tables.md``.
"""

from collections import Counter
from collections.abc import Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from itertools import batched
from typing import Annotated, Final, NamedTuple, TypedDict
from xml.etree import ElementTree as ET

import duckdb
import narwhals as nw
import polars as pl
from loguru import logger

from dd_clean._documents import documents_table
from dd_clean._lake import LakeFrame, Table, columns, landed
from dd_clean._polars import read, refuse, replace_together, snapshot
from dd_scrape._documents import COLUMNS
from duckdata import LINEAGE
from duckdata.registry import KnownDatasetName, table

NAME: Final[KnownDatasetName] = "senate.disbursements"
ALTO: Final = (
    "http://www.loc.gov/standards/alto/ns-v2#",
    "http://www.loc.gov/standards/alto/ns-v3#",
)
"""The two versions GPO has, of two programs: ABBYY's and tesseract's."""
COMMIT_FILES: Final = 2_000
"""To a transaction, some 200 MB of files: what a killed build reads again."""
TASK_FILES: Final = 50
"""To a worker at a time."""
MARGINS: Final = ("TopMargin", "LeftMargin", "RightMargin", "BottomMargin")
BOXES: Final[Mapping[str, frozenset[str]]] = {
    **dict.fromkeys((*MARGINS, "PrintSpace", "Illustration", "GraphicalElement"), frozenset()),
    "ComposedBlock": frozenset({"TYPE"}),
    "TextBlock": frozenset({"language"}),
    "TextLine": frozenset(),
}
"""The elements with a place on the page, each a row of ``scanned_layout``, and what they say beside
it. ``ID`` is not carried: ``box_no`` and ``word_no`` stand for it."""
PLACE: Final = frozenset({"ID", "HPOS", "VPOS", "WIDTH", "HEIGHT"})
WORD: Final = PLACE | {"CONTENT", "WC", "STYLE", "SUBS_TYPE", "SUBS_CONTENT"}


class ScannedPages(TypedDict, closed=True):
    """The columns of ``lake.data.senate.disbursements.scanned_pages``."""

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
    """The columns of ``lake.data.senate.disbursements.scanned_words``."""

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
    """The columns of ``lake.data.senate.disbursements.scanned_layout``."""

    document_id: nw.String
    package_id: nw.String
    page_no: nw.Int32
    box_no: nw.Int32
    parent_box_no: nw.Int32
    box_kind: nw.String
    block_type: nw.String
    language: nw.String
    left_px: nw.Int32
    top_px: nw.Int32
    width_px: nw.Int32
    height_px: nw.Int32
    polygon: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


type ScannedPagesRows = Annotated[pl.DataFrame, ScannedPages]
type ScannedWordsRows = Annotated[pl.DataFrame, ScannedWords]
type ScannedLayoutRows = Annotated[pl.DataFrame, ScannedLayout]

SCANNED_PAGES: Final = Table[LakeFrame, ScannedPagesRows](
    table("data", NAME, "scanned_pages"),
    columns(ScannedPages),
    ("document_id",),
    frozenset({"mean_confidence", "ocr_date", "image_file"}),
)
SCANNED_WORDS: Final = Table[LakeFrame, ScannedWordsRows](
    table("data", NAME, "scanned_words"),
    columns(ScannedWords),
    ("document_id", "word_no"),
    frozenset({"style", "hyphen_part", "whole_word"}),
)
SCANNED_LAYOUT: Final = Table[LakeFrame, ScannedLayoutRows](
    table("data", NAME, "scanned_layout"),
    columns(ScannedLayout),
    ("document_id", "box_no"),
    frozenset({"parent_box_no", "block_type", "language", "polygon"}),
)
SCANS: Final = (SCANNED_PAGES, SCANNED_WORDS, SCANNED_LAYOUT)
"""Changed together: a file's rows are in all three, or in none."""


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
    """One ALTO file. ``ValueError`` if it is none, or not measured in pixels."""
    root: ET.Element = ET.fromstring(sent)
    space: str = root.tag.removesuffix("}alto").removeprefix("{")
    page: ET.Element | None = root.find(f"{{{space}}}Layout/{{{space}}}Page")
    unit: str | None = root.findtext(f"{{{space}}}Description/{{{space}}}MeasurementUnit")
    if space not in ALTO or page is None or unit != "pixel":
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
            polygon: ET.Element | None = e.find(f"{{{space}}}Shape/{{{space}}}Polygon")
            box_no: int = len(boxes) + 1
            boxes.append(
                Box(
                    box_no,
                    parent,
                    kind,
                    e.get("TYPE"),
                    e.get("language"),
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
        e.tag.rpartition("}")[2]: (e.text or "").strip()
        for e in root.iterfind(f"{{{space}}}Description//")
    }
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
    for document_id, sent in files:
        try:
            page: Page = read_alto(sent)
        except (ValueError, KeyError, IndexError, ET.ParseError) as e:
            raise ValueError(f"{document_id}: {e!r}") from e
        pages.append((document_id, *page[: Page._fields.index("words")]))
        words += [(document_id, *word) for word in page.words]
        boxes += [(document_id, *box) for box in page.boxes]
        unread += page.unread
    page_schema, word_schema, box_schema = (
        pl.Schema({c: of.schema.to_polars()[c] for c in ("document_id", *fields)})
        for of, fields in zip(
            SCANS,
            (Page._fields[: Page._fields.index("words")], Word._fields, Box._fields),
            strict=True,
        )
    )
    return (
        pl.DataFrame(pages, page_schema, orient="row"),
        pl.DataFrame(words, word_schema, orient="row"),
        pl.DataFrame(boxes, box_schema, orient="row"),
    ), unread


def write_scans(
    con: duckdb.DuckDBPyConnection, files: pl.LazyFrame, *, workers: int = 2
) -> dict[str, int]:
    """Bring ``SCANS`` up to the page texts that have landed; the rows each then has.

    ``files`` has the ``document_id``, ``package_id``, ``page_no`` and ``sha256`` of each page text
    GPO now records. Read are those whose file is in ``documents`` and which the tables lack, or
    hold of another landing or as another page; those GPO has no more are deleted. Elements and
    attributes of a file that no column has are logged, with their number: they stay in raw.
    """
    raw: Table = landed(table("raw", NAME, "documents"), COLUMNS)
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
                documents_table(NAME),
                columns=["document_id", "sha256", "dd_sourced_at"],
                version=version,
            ),
            on=["document_id", "sha256", "dd_sourced_at"],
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
    held: pl.LazyFrame = read(con, SCANNED_PAGES, columns=key)
    gone: list[str] = (
        held.join(files, on="document_id", how="anti").collect()["document_id"].to_list()
    )
    for ids in batched(gone, COMMIT_FILES, strict=False):
        empty = [(of, of.schema.to_polars().to_frame()) for of in SCANS]
        replace_together(con, empty, where=_among(ids), may_be_empty=True)
    todo: pl.DataFrame = found.lazy().join(held, on=key, how="anti").sort("row_id").collect()
    unread: Counter[str] = Counter()
    with ProcessPoolExecutor(workers) as pool:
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
                    for n, of in enumerate(SCANS)
                ],
                where=_among([*lot["document_id"]]),
                may_be_empty=True,  # no page of the lot may have a word
            )
            unread += sum((left for _, left in parsed), Counter[str]())
            logger.info(f"{SCANNED_PAGES.name}: {lot.height:,} of {todo.height:,} pages read")
    if unread:
        logger.warning(f"{SCANNED_PAGES.name}: in no column, {dict(unread.most_common())}")
    return {
        of.name: con.sql(f"select count(*) from {of.name}").fetchall()[0][0]  # noqa: S608
        for of in SCANS
    }


def _among(ids: Sequence[str]) -> str:
    """The predicate for ``ids``, names of GPO's files."""
    return f"document_id in ({', '.join(f"'{i}'" for i in ids)})"
