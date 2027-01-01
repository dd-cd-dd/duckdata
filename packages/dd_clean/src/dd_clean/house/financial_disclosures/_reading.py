"""``newly_read``: the PDFs of reports that the lake holds and no build has read yet.

A PDF gives the same rows each time, so like ``documents`` the tables made from them are not
replaced whole: a build reads the PDFs that are new, and all of them once the version of a parser
has gone up. Each parser has a table with a row per PDF, which says what has been read.
"""

import hashlib
from collections.abc import Callable, Iterator, Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from itertools import repeat
from typing import Final, Literal, NamedTuple, Protocol

import duckdb
import polars as pl

from dd_clean._documents import documents_table
from dd_clean._lake import Declared
from dd_clean._polars import read
from dd_clean.house.financial_disclosures._filings import DATASET
from dd_clean.house.financial_disclosures._forms import Form, read_form
from duckdata import LINEAGE, SOURCED_AT, current
from duckdata.registry import table

type ParseStatus = Literal[
    "parsed", "parsed_with_gaps", "unparsed_scan", "unparsed_layout", "unparsed_file"
]
"""All of it understood; some of it not, which ``parse_problems`` names; no text to read; text, but
no such report of the e-filing system; a file that pypdf cannot open."""

PER_COMMIT: Final = 500
"""PDFs read in one transaction: what a killed build reads again."""


class Parsed(Protocol):
    """A report as a parser returns it, with what it did not understand."""

    @property
    def problems(self) -> tuple[str, ...]: ...


class Read[R: Parsed](NamedTuple):
    """What came of reading a PDF; ``report`` is the parser's empty one if it is unparsed."""

    status: ParseStatus
    problems: tuple[str, ...]
    report: R


def _read[R: Parsed](
    document_id: str, sha256: str, parts: Sequence[bytes], parse: Callable[[Form, str], R], empty: R
) -> Read[R]:
    """What a PDF says, in a process of its own; ``ValueError`` if it is not the one asked for."""
    pdf: bytes = b"".join(parts)
    if hashlib.sha256(pdf).hexdigest() != sha256:
        raise ValueError(f"{document_id} is not the PDF of {sha256=}: has it landed again?")
    try:
        report: R = parse(read_form(pdf), document_id.rpartition("/")[2])
    except Exception as e:  # noqa: BLE001 - pypdf can raise anything of a bad file
        return Read("unparsed_layout", (f"{type(e).__name__}: {e}",), empty)
    return Read("parsed_with_gaps" if report.problems else "parsed", report.problems, report)


def newly_read[R: Parsed](
    con: duckdb.DuckDBPyConnection,
    reports: Declared,
    parse: Callable[[Form, str], R],
    *,
    empty: R,
    where: str,
    parser_version: int,
    version: int,
    workers: int,
) -> Iterator[tuple[pl.DataFrame, Mapping[str, Read[R]]]]:
    """The PDFs that pass ``where`` in ``documents`` and that ``reports`` does not have as they are.

    They come ``PER_COMMIT`` at a time: a frame of ``document_id``, ``sha256``, ``parser_version``
    and the lineage, and what each says by ``document_id``. ``version`` is the snapshot of the lake
    to take them from.
    """
    held: pl.LazyFrame = read(
        con, reports, columns=["document_id", "sha256", "parser_version", SOURCED_AT]
    )
    about: list[str] = ["document_id", "sha256", "page_count", "text_page_count", "text_status"]
    due: pl.DataFrame = (
        read(
            con,
            documents_table(DATASET),
            columns=[*about, *LINEAGE],
            where=where,
            version=version,
        )
        .with_columns(parser_version=pl.lit(parser_version, pl.Int64()))
        .join(held, on=["document_id", "sha256", "parser_version", SOURCED_AT], how="anti")
        .sort("document_id")
        .collect()
    )
    raw: str = table("raw", DATASET, "documents")
    with ProcessPoolExecutor(workers) as pool:
        for some in due.iter_slices(PER_COMMIT):
            with_text: pl.DataFrame = some.filter(pl.col("text_status").is_in(["text", "partial"]))
            pdfs: dict[str, list[bytes]] = {i: [] for i in with_text["document_id"]}
            if pdfs:
                of: str = current(raw, version=version, document_id=(*pdfs,))
                relation = con.sql(
                    f"select document_id, content from {of} order by document_id, part_no"  # noqa: S608
                )
                for document_id, content in pl.DataFrame(relation).iter_rows():
                    pdfs[document_id].append(content)
            came_of: dict[str, Read[R]] = dict(
                zip(
                    pdfs,
                    pool.map(
                        _read,
                        pdfs,
                        with_text["sha256"],
                        pdfs.values(),
                        repeat(parse),
                        repeat(empty),
                        chunksize=8,
                    ),
                    strict=True,
                )
            )
            for document_id, _, pages, text_pages, text_status in some.select(about).iter_rows():
                if text_status == "partial":
                    status, problems, report = came_of[document_id]
                    came_of[document_id] = Read(
                        "parsed_with_gaps" if status == "parsed" else status,
                        (*problems, f"{pages - text_pages} of its {pages} pages have no text"),
                        report,
                    )
                elif document_id not in came_of:
                    came_of[document_id] = Read(
                        "unparsed_scan" if text_status == "none" else "unparsed_file", (), empty
                    )
            yield some.select("document_id", "sha256", "parser_version", *LINEAGE), came_of


def frame(rows: Sequence[Mapping[str, object]], schema: pl.Schema) -> pl.LazyFrame:
    """``rows`` with those of the columns of ``schema`` that reading a PDF gives."""
    given: set[str] = {*rows[0]} if rows else {*schema}
    return pl.LazyFrame(rows, {c: d for c, d in schema.items() if c in given}, strict=True)
