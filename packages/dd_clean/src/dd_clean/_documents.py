"""The clean side of a dataset's documents: what each one is, and the text of its pages.

``lake.data.<source>.<dataset>.documents`` has a row per current document of the raw table of that
name (``dd_scrape._documents``), ``pages`` a row per page of each PDF. The bytes stay in raw.

Reading the text is slow (about 15 ms a page) and depends on the bytes alone, so unlike other clean
tables these are not replaced whole: a build reads the documents landed since the last one. There is
no OCR: ``text_status`` says of every document whether it has text.
"""

import hashlib
import logging
import signal
from collections.abc import Iterable, Iterator
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Annotated, Final, Literal, NamedTuple, Never, TypedDict

import duckdb
import narwhals as nw
import polars as pl
import pypdf
from loguru import logger

from dd_clean._lake import LakeFrame, Table, columns, landed
from dd_clean._polars import read, refuse, replace_together, snapshot
from dd_scrape._documents import COLUMNS
from duckdata import LINEAGE, SOURCED_AT
from duckdata.registry import KnownDatasetName, table

DDL: Final = """
call lake.set_option('parquet_compression', 'zstd', schema => 'data.{dataset}');
create table lake.data.{dataset}.documents (
    document_id varchar not null,
    url varchar not null,
    media_type varchar not null,
    bytes bigint not null,
    sha256 varchar not null,
    page_count integer,
    text_page_count integer,
    text_status varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
create table lake.data.{dataset}.pages (
    document_id varchar not null,
    page_no integer not null,
    page_text varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
call lake.set_option(
    'parquet_row_group_size_bytes', '16MB', schema => 'data.{dataset}', table_name => 'pages'
);
alter table lake.data.{dataset}.documents set sorted by (document_id);
alter table lake.data.{dataset}.pages set sorted by (document_id, page_no);
"""
"""What a dataset's clean migration holds for its documents once it has created its schema,
``{dataset}`` its ``<source>.<dataset>``. The last option keeps a file of long pages under the
25 MiB that Pages publishes: a default row group is 122,880 rows."""
type TextStatus = Literal["text", "partial", "none", "unreadable", "not_pdf"]
"""Every page has text; some have; none has (a scan); pypdf cannot read the file; an image, a web
page or anything else that is no PDF."""
type ParseStatus = Literal[
    "parsed",
    "parsed_with_gaps",
    "checks_failed",
    "unparsed_scan",
    "unparsed_layout",
    "unparsed_file",
]
"""``parse_status``, in every dataset that reads facts out of documents or pages: all that is asked
for was read; some of it was not, and another column says what; all was read, but a sum, count or
numbering that the document itself gives disagrees; no text to read, only images; text, but not laid
out in a way we know; the file cannot be opened. A dataset adds only states that no other has."""
WINDOW_BYTES: Final = 64 << 20
"""Of documents read from the lake at a time: what is in memory at once."""
COMMIT_BYTES: Final = 1 << 30
"""Of documents read, and ..."""
COMMIT_CHARS: Final = 128_000_000
"""... of text, either of which a transaction is committed at: what a killed build reads again."""
PAGE_S: Final = 60
"""What one page may take: a file can send pypdf round for hours."""


class Documents(TypedDict, closed=True):
    """The columns of ``lake.data.<source>.<dataset>.documents``."""

    document_id: nw.String
    url: nw.String
    media_type: nw.String
    bytes: nw.Int64
    sha256: nw.String
    page_count: nw.Int32
    text_page_count: nw.Int32
    text_status: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class Pages(TypedDict, closed=True):
    """The columns of ``lake.data.<source>.<dataset>.pages``."""

    document_id: nw.String
    page_no: nw.Int32
    page_text: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


type DocumentsRows = Annotated[pl.DataFrame, Documents]
type PagesRows = Annotated[pl.DataFrame, Pages]


def documents_table(dataset: KnownDatasetName) -> Table[LakeFrame, DocumentsRows]:
    """``lake.data.<dataset>.documents``; the counts are null where the pages were not read."""
    return Table(
        table("data", dataset, "documents"),
        columns(Documents),
        ("document_id",),
        frozenset({"page_count", "text_page_count"}),
    )


def pages_table(dataset: KnownDatasetName) -> Table[LakeFrame, PagesRows]:
    """``lake.data.<dataset>.pages``: a page without text has the empty string."""
    return Table(table("data", dataset, "pages"), columns(Pages), ("document_id", "page_no"))


class _Text(NamedTuple):
    status: TextStatus
    pages: tuple[str, ...]
    """Empty where the status is ``unreadable`` or ``not_pdf``."""


def _slow(*_: object) -> Never:
    raise TimeoutError(f"a page took more than {PAGE_S} s")


def _text(file: Path, sha256: str) -> _Text:
    """The text of each page of ``file``, a document put together again, in a process of its own.

    ``ValueError`` if it is not the bytes that were hashed. A page pypdf fails on, or takes over
    ``PAGE_S`` for, has no text; the file is ``unreadable`` if none of the others has any either.
    Never pypdf's ``layout`` mode: it leaves out, without a word, text that is turned or in a form.
    """
    logging.getLogger("pypdf").setLevel(logging.CRITICAL)
    signal.signal(signal.SIGALRM, _slow)
    texts: list[str] = []
    failed: list[Exception] = []
    with file.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != sha256:
            raise ValueError(f"a document of {sha256=} has been put together wrong")
        f.seek(0)
        if b"%PDF-" not in f.read(1024):
            return _Text("not_pdf", ())
        try:
            signal.setitimer(signal.ITIMER_REAL, PAGE_S, PAGE_S)
            reader = pypdf.PdfReader(f)
            for page_no, page in enumerate(reader.pages, 1):
                signal.setitimer(signal.ITIMER_REAL, PAGE_S, PAGE_S)
                try:
                    # a font that names no letter for a glyph gives a NUL
                    text: str = page.extract_text().replace("\0", "")
                except Exception as e:  # noqa: BLE001 - a bad file can raise anything
                    failed.append(e)
                    text = ""
                # a lone surrogate is no UTF-8, and spaces are no text
                texts.append(text.encode(errors="replace").decode() if text.strip() else "")
                if page_no % 32 == 0:  # it keeps every object it has read, a scan's images too
                    reader.resolved_objects.clear()
        except Exception as e:  # noqa: BLE001
            failed.append(e)
            texts.clear()
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
    if any(texts):
        return _Text("text" if all(texts) else "partial", tuple(texts))
    return _Text("unreadable", ()) if failed or not texts else _Text("none", tuple(texts))


def _windows(parts: Iterable[tuple[int, int]]) -> Iterator[tuple[int, int]]:
    """``(row id, bytes)`` in order as runs of consecutive ids, each of about ``WINDOW_BYTES``."""
    first, last, size = -1, -1, 0
    for row_id, held in parts:
        if first >= 0 and (row_id != last + 1 or size + held > WINDOW_BYTES):
            yield first, last
            first, size = -1, 0
        first, last, size = (row_id if first < 0 else first), row_id, size + held
    if first >= 0:
        yield first, last


def write_documents(
    con: duckdb.DuckDBPyConnection,
    dataset: KnownDatasetName,
    *,
    workers: int = 4,
    afresh: bool = False,
) -> dict[str, int]:
    """Bring ``documents`` and ``pages`` of ``dataset`` up to raw; the rows each then has.

    Reads the current documents, at one snapshot, that the clean tables lack or hold of an earlier
    landing, all of them where ``afresh`` (a new pypdf). The two tables change
    together, a transaction per ``COMMIT_BYTES``, and a build killed goes on where it stopped. Each
    document is put together in a file under ``.tmp/`` and checked against its hash, then read in
    one of ``workers`` processes: so a script that calls this needs ``if __name__ == "__main__"``.
    """
    raw: Table = landed(table("raw", dataset, "documents"), COLUMNS)
    clean, pages = documents_table(dataset), pages_table(dataset)
    version: int = snapshot(con)
    parts: pl.DataFrame = read(
        con,
        raw,
        columns=[*(c for c in COLUMNS if c != "content"), *LINEAGE],
        version=version,
        rowid="row_id",
    ).collect()
    refuse(
        raw.name,
        "parts_whole",
        "every part of a document once.",
        parts.lazy()
        .group_by("document_id")
        .agg(pl.col("part_no").sort(), pl.col("parts").first())
        .filter(pl.col("part_no") != pl.int_ranges(1, pl.col("parts") + 1, dtype=pl.Int32)),
    )
    if not afresh:
        held: pl.LazyFrame = read(con, clean, columns=["document_id", "sha256", SOURCED_AT])
        parts = (
            parts.lazy().join(held, on=["document_id", "sha256", SOURCED_AT], how="anti").collect()
        )
    parts = parts.sort("row_id")
    about: pl.DataFrame = parts.filter(pl.col("part_no") == 1).drop("row_id", "part_no")
    left: dict[str, int] = dict(about.select("document_id", "parts").iter_rows())
    sha: dict[str, str] = dict(about.select("document_id", "sha256").iter_rows())
    size: dict[str, int] = dict(about.select("document_id", "bytes").iter_rows())
    texts: dict[str, _Text] = {}

    def commit() -> None:
        found = pl.DataFrame(
            [(document_id, *text) for document_id, text in texts.items()],
            {
                "document_id": pl.String(),
                "text_status": pl.String(),
                "page_text": pl.List(pl.String()),
            },
            orient="row",
        )
        count: pl.Expr = pl.col("page_text").list.len().cast(pl.Int32)
        rows: pl.DataFrame = about.join(found, on="document_id").with_columns(
            page_count=pl.when(count > 0).then(count),
            text_page_count=pl.when(count > 0).then(
                pl.col("page_text").list.eval(pl.element() != "").list.sum().cast(pl.Int32)
            ),
            page_no=pl.int_ranges(1, count + 1, dtype=pl.Int32),
        )
        ids: str = ", ".join(f"'{i.replace("'", "''")}'" for i in texts)
        replace_together(
            con,
            [
                (clean, rows.select(clean.schema.names())),
                (
                    pages,
                    rows.filter(count > 0)
                    .explode("page_no", "page_text")
                    .select(pages.schema.names()),
                ),
            ],
            where=f"document_id in ({ids})",
            may_be_empty=True,
        )
        logger.info(f"{clean.name}: {len(texts):,} documents read")
        texts.clear()

    Path(".tmp").mkdir(exist_ok=True)
    with (
        TemporaryDirectory(dir=".tmp", prefix="documents-") as aside,
        ProcessPoolExecutor(workers) as pool,
    ):
        files: dict[str, Path] = {i: Path(aside, str(n)) for n, i in enumerate(left)}
        spans = _windows(parts.select("row_id", pl.col("bytes") // pl.col("parts")).iter_rows())
        for first, last in spans:
            # the ids are those of the current parts at this snapshot, so nothing picks them again
            window = pl.DataFrame(
                con.sql(
                    f"select document_id, part_no, parts, content from {raw.name} "  # noqa: S608
                    f"at (version => {version:d}) where rowid between {first:d} and {last:d}"
                )
            )
            for i, part_no, of, content in window.iter_rows():
                with files[i].open("r+b" if files[i].exists() else "wb") as f:
                    f.seek(
                        size[i] - len(content) if part_no == of else (part_no - 1) * len(content)
                    )
                    f.write(content)
                left[i] -= 1
            whole: list[str] = [i for i in window["document_id"].unique() if left[i] == 0]
            read_now = pool.map(_text, [files[i] for i in whole], [sha[i] for i in whole])
            for i, text in zip(whole, read_now, strict=True):
                texts[i] = text
                files[i].unlink()
            chars: int = sum(len(page) for text in texts.values() for page in text.pages)
            if sum(size[i] for i in texts) >= COMMIT_BYTES or chars >= COMMIT_CHARS:
                commit()
        if texts:
            commit()
    return {
        t.name: con.sql(f"select count(*) from {t.name}").fetchall()[0][0]  # noqa: S608
        for t in (clean, pages)
    }
