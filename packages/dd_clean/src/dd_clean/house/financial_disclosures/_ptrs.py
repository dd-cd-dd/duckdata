"""``ptr_reports`` and ``ptr_transactions``: the trades of the PTRs whose PDFs are held.

A PDF gives the same rows each time, so like ``documents`` these are not replaced whole: a build
reads the PDFs that are new, and all of them once ``PARSER_VERSION`` has gone up. There is a report
for every PTR held, whatever came of reading it.
"""

import hashlib
from collections.abc import Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from typing import Annotated, Final, Literal, NamedTuple, TypedDict

import duckdb
import narwhals as nw
import polars as pl
from loguru import logger

from dd_clean._documents import documents_table
from dd_clean._lake import LakeFrame, Table, columns
from dd_clean._polars import read, replace_together, unique_key
from dd_clean.house.financial_disclosures._filings import ASSET_TYPES, DATASET
from dd_clean.house.financial_disclosures._forms import read_form
from dd_clean.house.financial_disclosures._trades import OWNERS, TRANSACTION_TYPES, Report, parse
from duckdata import LINEAGE, SOURCED_AT, current
from duckdata.registry import table

type ParseStatus = Literal[
    "parsed", "parsed_with_gaps", "unparsed_scan", "unparsed_layout", "unparsed_file"
]
"""All of it understood; some of it not, which ``parse_problems`` names; no text to read; text, but
no such report of the e-filing system; a file that pypdf cannot open."""

PARSER_VERSION: Final = 1
"""Goes up with any change of ``_forms`` or ``_trades`` that reads a PDF otherwise."""
PER_COMMIT: Final = 500
"""PDFs read in one transaction: what a killed build reads again."""


class PtrReports(TypedDict, closed=True):
    """The columns of ``lake.data.house.financial_disclosures.ptr_reports``."""

    document_id: nw.String
    parse_status: nw.String
    parse_problems: nw.String
    transaction_count: nw.Int64
    is_amendment: nw.Boolean
    filer_name: nw.String
    filer_status: nw.String
    state_district: nw.String
    signed_by: nw.String
    signed_date: nw.Date
    initial_public_offering: nw.Boolean
    comments: nw.String
    sha256: nw.String
    parser_version: nw.Int64
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class PtrTransactions(TypedDict, closed=True):
    """The columns of ``lake.data.house.financial_disclosures.ptr_transactions``."""

    document_id: nw.String
    transaction_no: nw.Int64
    page_no: nw.Int64
    filer_name: nw.String
    filer_status: nw.String
    state_district: nw.String
    transaction_id: nw.String
    filing_status: nw.String
    owner_code: nw.String
    owner_name: nw.String
    asset: nw.String
    asset_type_code: nw.String
    asset_type_name: nw.String
    ticker: nw.String
    transaction_type_code: nw.String
    transaction_type_name: nw.String
    transaction_date: nw.Date
    notification_date: nw.Date
    amount: nw.String
    amount_low: nw.Float64
    amount_high: nw.Float64
    capital_gain_over_200: nw.Boolean
    subholding_of: nw.String
    description: nw.String
    location: nw.String
    comments: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


type PtrReportsRows = Annotated[pl.DataFrame, PtrReports]
type PtrTransactionsRows = Annotated[pl.DataFrame, PtrTransactions]

PTR_REPORTS: Final = Table[LakeFrame, PtrReportsRows](
    table("data", DATASET, "ptr_reports"),
    columns(PtrReports),
    ("document_id",),
    nullable=frozenset(
        {
            "parse_problems",
            "is_amendment",
            "filer_name",
            "filer_status",
            "state_district",
            "signed_by",
            "signed_date",
            "initial_public_offering",
            "comments",
        }
    ),
)
PTR_TRANSACTIONS: Final = Table[LakeFrame, PtrTransactionsRows](
    table("data", DATASET, "ptr_transactions"),
    columns(PtrTransactions),
    ("document_id", "transaction_no"),
    nullable=frozenset(PtrTransactions.__annotations__)
    - {"document_id", "transaction_no", "page_no", *LINEAGE},
)


class _Read(NamedTuple):
    status: ParseStatus
    report: Report


def _nothing(*problems: str) -> Report:
    """The report of a PDF that was not parsed."""
    return Report(None, None, None, None, None, None, None, (), problems)


def _read(document_id: str, sha256: str, parts: Sequence[bytes]) -> _Read:
    """What a PDF says, in a process of its own; ``ValueError`` if it is not the one asked for."""
    pdf: bytes = b"".join(parts)
    if hashlib.sha256(pdf).hexdigest() != sha256:
        raise ValueError(f"{document_id} is not the PDF of {sha256=}: has it landed again?")
    try:
        report: Report = parse(read_form(pdf), document_id.rpartition("/")[2])
    except Exception as e:  # noqa: BLE001 - pypdf can raise anything of a bad file
        return _Read("unparsed_layout", _nothing(f"{type(e).__name__}: {e}"))
    return _Read("parsed_with_gaps" if report.problems else "parsed", report)


def _frame(rows: Sequence[Mapping[str, object]], schema: pl.Schema) -> pl.LazyFrame:
    """``rows`` with those of the columns of ``schema`` that reading a PDF gives."""
    given: set[str] = {*rows[0]} if rows else {*schema}
    return pl.LazyFrame(rows, {c: d for c, d in schema.items() if c in given}, strict=True)


def write_ptrs(con: duckdb.DuckDBPyConnection, version: int, workers: int) -> dict[str, int]:
    """Read the PTRs in ``documents`` not read yet, by this parser; the rows each table then has.

    ``version`` is the lake's snapshot to take ``documents`` and the PDFs of it from.
    """
    held: pl.LazyFrame = read(
        con, PTR_REPORTS, columns=["document_id", "sha256", "parser_version", SOURCED_AT]
    )
    due: pl.DataFrame = (
        read(
            con,
            documents_table(DATASET),
            columns=[
                "document_id",
                "sha256",
                "page_count",
                "text_page_count",
                "text_status",
                *LINEAGE,
            ],
            where="starts_with(document_id, 'ptr-pdfs/')",
            version=version,
        )
        .with_columns(parser_version=pl.lit(PARSER_VERSION, pl.Int64()))
        .join(held, on=["document_id", "sha256", "parser_version", SOURCED_AT], how="anti")
        .sort("document_id")
        .collect()
    )
    kinds: pl.DataFrame = read(
        con, ASSET_TYPES, columns=["asset_type_code", "asset_type_name"], version=version
    ).collect()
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
            came_of: dict[str, _Read] = dict(
                zip(
                    pdfs,
                    pool.map(_read, pdfs, with_text["sha256"], pdfs.values(), chunksize=8),
                    strict=True,
                )
            )
            said: list[dict[str, object]] = []
            trades: list[dict[str, object]] = []
            for document_id, text_status, pages, text_pages in some.select(
                "document_id", "text_status", "page_count", "text_page_count"
            ).iter_rows():
                status, report = came_of.get(
                    document_id,
                    _Read(
                        "unparsed_scan" if text_status == "none" else "unparsed_file", _nothing()
                    ),
                )
                problems: list[str] = [*report.problems]
                if text_status == "partial":
                    problems.append(f"{pages - text_pages} of its {pages} pages have no text")
                    status = "parsed_with_gaps" if status == "parsed" else status
                statuses: set[str | None] = {trade.filing_status for trade in report.trades}
                said.append(
                    {
                        **report._asdict(),
                        "document_id": document_id,
                        "parse_status": status,
                        "parse_problems": "\n".join(problems) or None,
                        "transaction_count": len(report.trades),
                        "is_amendment": True
                        if statuses & {"Amended", "Deleted"}
                        else None
                        if None in statuses or not status.startswith("parsed")
                        else False,
                    }
                )
                trades += [
                    {**trade._asdict(), "document_id": document_id, "transaction_no": no}
                    for no, trade in enumerate(report.trades, 1)
                ]
            lineage: pl.LazyFrame = some.lazy().select(
                "document_id", "sha256", "parser_version", *LINEAGE
            )
            reports: pl.DataFrame = (
                _frame(said, PTR_REPORTS.schema.to_polars())
                .join(lineage, on="document_id")
                .select(PTR_REPORTS.schema.names())
                .collect()
            )
            transactions: pl.DataFrame = (
                _frame(trades, PTR_TRANSACTIONS.schema.to_polars())
                .join(lineage, on="document_id")
                .join(
                    reports.lazy().select(
                        "document_id", "filer_name", "filer_status", "state_district"
                    ),
                    on="document_id",
                )
                .join(kinds.lazy(), on="asset_type_code", how="left")
                .with_columns(
                    owner_name=pl.col("owner_code").replace_strict(OWNERS, default=None),
                    transaction_type_name=pl.col("transaction_type_code").replace_strict(
                        TRANSACTION_TYPES, default=None
                    ),
                )
                .select(PTR_TRANSACTIONS.schema.names())
                .sort(PTR_TRANSACTIONS.key)
                .collect()
            )
            unique_key(PTR_TRANSACTIONS.name, PTR_TRANSACTIONS.key, transactions.lazy())
            ids: str = ", ".join(f"'{i}'" for i in some["document_id"])
            replace_together(
                con,
                [(PTR_REPORTS, reports), (PTR_TRANSACTIONS, transactions)],
                where=f"document_id in ({ids})",
                may_be_empty=True,
            )
            logger.info(
                f"{PTR_TRANSACTIONS.name}: {transactions.height:,} trades of {some.height:,} PTRs, "
                f"{dict(reports['parse_status'].value_counts().sort('parse_status').iter_rows())}"
            )
    return {
        of.name: con.sql(f"select count(*) from {of.name}").fetchall()[0][0]  # noqa: S608
        for of in (PTR_REPORTS, PTR_TRANSACTIONS)
    }
