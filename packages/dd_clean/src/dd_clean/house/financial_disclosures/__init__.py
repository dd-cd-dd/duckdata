"""The House's Financial Disclosure Reports into ``lake.data.house.financial_disclosures``.

``filings`` has a row per filing that any of the Clerk's three lists names (``_filings``),
``documents`` and ``pages`` the text of their PDFs (``dd_clean._documents``), ``asset_types`` the
key to the asset codes in them, ``ptr_reports`` and ``ptr_transactions`` the trades in the Periodic
Transaction Reports (``_ptrs``), ``schedule_reports`` and a table for each schedule what the annual,
candidate and like reports list (``_reports``). The columns: V43 to V45 in ``incubator/``.
"""

from typing import Final

import duckdb

from dd_clean._documents import documents_table, pages_table, write_documents
from dd_clean._polars import replace_together, snapshot
from dd_clean.house.financial_disclosures._filings import (
    ASSET_TYPES,
    DATASET,
    FILINGS,
    build_asset_types,
    build_filings,
)
from dd_clean.house.financial_disclosures._ptrs import PTR_REPORTS, PTR_TRANSACTIONS, write_ptrs
from dd_clean.house.financial_disclosures._reports import LINES, SCHEDULE_REPORTS, write_reports
from dd_flock.staging import transaction
from duckdata import EFFECTIVE_DATE

WORKERS: Final = 2
"""Processes that read PDFs: a scan can take one of them hundreds of MB."""


def build(con: duckdb.DuckDBPyConnection) -> dict[str, int]:
    """Read the PDFs not read yet, then build the filings anew; the rows each table then has.

    A crawl still running does no harm: a PDF it has yet to ask for is ``not_fetched`` in
    ``filings`` until a later build. ``filings`` knows best when an undated PDF became available, so
    the tables made from PDFs take their ``dd_effective_date`` from it, last.
    """
    rows: dict[str, int] = write_documents(con, DATASET, workers=WORKERS)
    version: int = snapshot(con)
    filings, asset_types = build_filings(con, version), build_asset_types(con, version)
    replace_together(con, [(FILINGS, filings), (ASSET_TYPES, asset_types)])
    version = snapshot(con)
    rows |= write_ptrs(con, version, WORKERS) | write_reports(con, version, WORKERS)
    differs: str = f"f.document_id = d.document_id and f.{EFFECTIVE_DATE} <> d.{EFFECTIVE_DATE}"
    for of in (
        documents_table(DATASET).name,
        pages_table(DATASET).name,
        PTR_REPORTS.name,
        PTR_TRANSACTIONS.name,
        SCHEDULE_REPORTS.name,
        *(of.name for of in LINES.values()),
    ):
        if con.sql(f"from {of} as d semi join {FILINGS.name} as f on {differs} limit 1").fetchall():
            with transaction(con):
                con.execute(
                    f"update {of} as d set {EFFECTIVE_DATE} = f.{EFFECTIVE_DATE} "  # noqa: S608
                    f"from {FILINGS.name} as f where {differs}"
                )
    return {FILINGS.name: filings.height, ASSET_TYPES.name: asset_types.height, **rows}
