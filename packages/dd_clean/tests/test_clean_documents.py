"""The clean documents tables: every document has a status, and a PDF its pages."""

import hashlib
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from typing import Final

import polars as pl
from pdfs import pdf

from dd_clean import _documents
from dd_clean._documents import write_documents
from dd_scrape import _documents as raw
from duckdata import open_lake

type Execute = Callable[[str], object]
type Built = tuple[dict[str, tuple[object, ...]], list[tuple[object, ...]]]
"""Each document's status and page counts, and the pages."""

FILES: Final[Mapping[str, bytes]] = {
    "all": pdf(["one"], ["two"]),
    "cut": pdf(["one"])[:200],
    "image": b"GIF89a",
    "it's half": pdf(["o\0ne"], ["\0"]),  # a glyph its font names no letter for
    "scan": pdf([], []),
}


def _landed(files: Mapping[str, bytes], day: int) -> pl.DataFrame:
    """``files`` as a run of ``day`` lands them, each in two parts."""
    run = datetime(2026, 12, day, tzinfo=UTC)
    return pl.DataFrame(
        [
            (
                i,
                f"https://x.test/{i}",
                "application/pdf",
                len(body),
                hashlib.sha256(body).hexdigest(),
                no,
                2,
                part,
                run.date(),
                run,
                run,
            )
            for i, body in files.items()
            for no, part in enumerate((body[:5], body[5:]), 1)
        ],
        [*raw.COLUMNS, "dd_effective_date", "dd_as_at_date", "dd_sourced_at"],
        orient="row",
    )


def test_every_document_has_a_status_and_a_new_version_replaces_its_pages(lake: Execute) -> None:
    for ddl in (raw.DDL, _documents.DDL):
        lake(ddl.format(dataset="orcl.rcl"))

    def build(files: Mapping[str, bytes], day: int) -> Built:
        """What the clean tables say once a run has landed ``files``."""
        with open_lake("write") as con:
            con.register("src", _landed(files, day).lazy().collect_batches(lazy=True))
            con.execute("insert into lake.raw.orcl.rcl.documents by name from src")
            write_documents(con, "orcl.rcl", workers=1)
            documents = con.sql(
                "select document_id, text_status, page_count, text_page_count "
                "from lake.data.orcl.rcl.documents"
            ).fetchall()
            pages = con.sql(
                "select document_id, page_no, page_text from lake.data.orcl.rcl.pages order by all"
            ).fetchall()
        return {str(i): tuple(said) for i, *said in documents}, pages

    documents, pages = build(FILES, 1)
    assert documents == {
        "all": ("text", 2, 2),
        "cut": ("unreadable", None, None),
        "image": ("not_pdf", None, None),
        "it's half": ("partial", 2, 1),
        "scan": ("none", 2, 0),
    }
    rest = [("it's half", 1, "one"), ("it's half", 2, ""), ("scan", 1, ""), ("scan", 2, "")]
    assert pages == [("all", 1, "one"), ("all", 2, "two"), *rest]
    documents, pages = build({"all": pdf(["three"])}, 2)
    assert documents["all"] == ("text", 1, 1)
    assert pages == [("all", 1, "three"), *rest]
