"""``ptr_reports`` and ``ptr_transactions``: the trades of the PTRs whose PDFs are held.

A build reads the PDFs that are new (``_reading``). There is a report for every PTR held, whatever
came of reading it.
"""

from typing import Annotated, Final, TypedDict

import duckdb
import narwhals as nw
import polars as pl
from loguru import logger

from dd_clean._financial_disclosures import HOUSE_OWNERS, HOUSE_TRANSACTION_TYPES
from dd_clean._lake import LakeFrame, Table, columns
from dd_clean._polars import replace_together, unique_key
from dd_clean.house.financial_disclosures._filings import DATASET
from dd_clean.house.financial_disclosures._reading import frame, newly_read
from dd_clean.house.financial_disclosures._reports import LINES, kinds_of_asset, line_rows
from dd_clean.house.financial_disclosures._trades import Report, parse
from duckdata import LINEAGE
from duckdata.registry import table

TYPES: Final = ("P",)
"""The letter of ``filings`` whose reports these are."""
PARSER_VERSION: Final = 4
"""Goes up with any change of ``_forms`` or ``_trades`` that reads a PDF otherwise."""


class PtrReports(TypedDict, closed=True):
    """The columns of ``lake.data.house.financial_disclosures.ptr_reports``."""

    document_id: nw.String
    parse_status: nw.String
    parse_problems: nw.String
    transaction_count: nw.Int64
    is_amendment: nw.Boolean
    printed_name: nw.String
    filer_status: nw.String
    state_district: nw.String
    signed_by: nw.String
    signed_date: nw.Date
    initial_public_offering: nw.Boolean
    filer_comments: nw.String
    sha256: nw.String
    parser_version: nw.Int64
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class PtrTransactions(TypedDict, closed=True):
    """The columns of ``lake.data.house.financial_disclosures.ptr_transactions``."""

    document_id: nw.String
    line_no: nw.Int64
    page_no: nw.Int64
    printed_name: nw.String
    filer_status: nw.String
    state_district: nw.String
    transaction_id: nw.String
    filing_status: nw.String
    owner: nw.String
    owner_as_published: nw.String
    asset_name: nw.String
    asset_type: nw.String
    asset_type_as_published: nw.String
    asset_type_name: nw.String
    ticker: nw.String
    transaction_type: nw.String
    transaction_type_as_published: nw.String
    transaction_date: nw.Date
    notification_date: nw.Date
    amount: nw.String
    amount_low: nw.Float64
    amount_high: nw.Float64
    capital_gain_over_200: nw.Boolean
    subholding_of: nw.String
    description: nw.String
    location: nw.String
    comment: nw.String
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
            "printed_name",
            "filer_status",
            "state_district",
            "signed_by",
            "signed_date",
            "initial_public_offering",
            "filer_comments",
        }
    ),
)
PTR_TRANSACTIONS: Final = Table[LakeFrame, PtrTransactionsRows](
    table("data", DATASET, "ptr_transactions"),
    columns(PtrTransactions),
    ("document_id", "line_no"),
    nullable=frozenset(PtrTransactions.__annotations__)
    - {"document_id", "line_no", "page_no", *LINEAGE},
)


def write_ptrs(con: duckdb.DuckDBPyConnection, version: int, workers: int) -> dict[str, int]:
    """Read the PTRs in ``documents`` not read yet, by this parser; the rows each table then has.

    ``version`` is the lake's snapshot to take ``documents`` and the PDFs of it from.
    """
    kinds: pl.DataFrame = kinds_of_asset(con, version)
    for some, came_of in newly_read(
        con,
        PTR_REPORTS,
        parse,
        empty=Report(None, None, None, None, None, None, None, (), (), ()),
        types=TYPES,
        parser_version=PARSER_VERSION,
        version=version,
        workers=workers,
    ):
        said: list[dict[str, object]] = []
        trades: list[dict[str, object]] = []
        for document_id, (status, problems, report) in came_of.items():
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
                {**trade._asdict(), "document_id": document_id, "line_no": no}
                for no, trade in enumerate(report.trades, 1)
            ]
        reports: pl.DataFrame = (
            frame(said, PTR_REPORTS.schema.to_polars())
            .join(some.lazy(), on="document_id")
            .select(PTR_REPORTS.schema.names())
            .collect()
        )
        transactions: pl.DataFrame = (
            frame(trades, PTR_TRANSACTIONS.schema.to_polars())
            .join(some.lazy(), on="document_id")
            .join(
                reports.lazy().select(
                    "document_id", "printed_name", "filer_status", "state_district"
                ),
                on="document_id",
            )
            .join(kinds.lazy(), on="asset_type_as_published", how="left")
            .with_columns(
                owner=pl.col("owner_as_published").replace_strict(HOUSE_OWNERS, default=None),
                transaction_type=pl.col("transaction_type_as_published").replace_strict(
                    HOUSE_TRANSACTION_TYPES, default=None
                ),
            )
            .select(PTR_TRANSACTIONS.schema.names())
            .sort(PTR_TRANSACTIONS.key)
            .collect()
        )
        unique_key(PTR_TRANSACTIONS.name, PTR_TRANSACTIONS.key, transactions.lazy())
        vehicles: pl.DataFrame = line_rows(
            LINES["vehicles"],
            {document_id: report.vehicles for document_id, (_, _, report) in came_of.items()},
            reports,
            kinds,
        )
        ids: str = ", ".join(f"'{i}'" for i in some["document_id"])
        replace_together(
            con,
            [
                (PTR_REPORTS, reports),
                (PTR_TRANSACTIONS, transactions),
                (LINES["vehicles"], vehicles),
            ],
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
