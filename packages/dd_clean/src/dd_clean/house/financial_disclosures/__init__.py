"""The House's Financial Disclosure Reports into ``lake.data.house.financial_disclosures``.

``filings`` has a row per filing that any of the Clerk's three lists names (``_filings``),
``documents`` and ``pages`` the text of their PDFs (``dd_clean._documents``), ``asset_types`` the
key to the asset codes in them, ``ptr_reports`` and ``ptr_transactions`` the trades in the Periodic
Transaction Reports (``_ptrs``), ``schedule_reports`` and a table for each schedule what the annual,
candidate and like reports list (``_reports``), ``notices`` what the letters say, such as a new due
date (``_notices``). The columns: V43 to V45 in ``incubator/``.
"""

from collections.abc import Mapping, Sequence
from typing import Final

import duckdb
from loguru import logger

from dd_clean._documents import documents_table, pages_table, write_documents
from dd_clean._polars import replace_together, snapshot
from dd_clean.house.financial_disclosures import _notices, _ptrs, _reports
from dd_clean.house.financial_disclosures._filings import (
    ASSET_TYPES,
    DATASET,
    FILINGS,
    build_asset_types,
    build_filings,
)
from dd_flock.staging import transaction
from duckdata import EFFECTIVE_DATE

WORKERS: Final = 2
"""Processes that read PDFs: a scan can take one of them hundreds of MB."""


def build(con: duckdb.DuckDBPyConnection) -> dict[str, int]:
    """Read the PDFs not read yet, then build the filings anew; the rows each table then has.

    A crawl still running does no harm: a PDF it has yet to ask for is ``not_fetched`` in
    ``filings`` until a later build. ``filings`` knows best when an undated PDF became available, so
    the tables made from PDFs take their ``dd_effective_date`` from it, last. A filing that no list
    names any longer, or that has become one of another type, leaves the tables of what is in it;
    ``documents`` and ``pages`` have whatever raw holds.
    """
    rows: dict[str, int] = write_documents(con, DATASET, workers=WORKERS)
    version: int = snapshot(con)
    filings, asset_types = build_filings(con, version), build_asset_types(con, version)
    replace_together(con, [(FILINGS, filings), (ASSET_TYPES, asset_types)])
    version = snapshot(con)
    rows |= _ptrs.write_ptrs(con, version, WORKERS)
    rows |= _reports.write_reports(con, version, WORKERS)
    rows |= _notices.write_notices(con, version, WORKERS)
    vehicles: str = _reports.LINES["vehicles"].name
    differs: str = f"f.document_id = d.document_id and f.{EFFECTIVE_DATE} <> d.{EFFECTIVE_DATE}"
    of_types: Mapping[str, Sequence[str]] = {
        documents_table(DATASET).name: (),
        pages_table(DATASET).name: (),
        _ptrs.PTR_REPORTS.name: _ptrs.TYPES,
        _ptrs.PTR_TRANSACTIONS.name: _ptrs.TYPES,
        _reports.SCHEDULE_REPORTS.name: _reports.TYPES,
        **{of.name: _reports.TYPES for of in _reports.LINES.values()},
        vehicles: (*_ptrs.TYPES, *_reports.TYPES),
        _notices.NOTICES.name: _notices.TYPES,
    }
    for of, types in of_types.items():
        if con.sql(f"from {of} as d semi join {FILINGS.name} as f on {differs} limit 1").fetchall():
            with transaction(con):
                con.execute(
                    f"update {of} as d set {EFFECTIVE_DATE} = f.{EFFECTIVE_DATE} "  # noqa: S608
                    f"from {FILINGS.name} as f where {differs}"
                )
        if not types:
            continue
        listed: str = (
            f"select document_id from {FILINGS.name} "  # noqa: S608
            f"where filing_type_code in ({', '.join(f"'{letter}'" for letter in types)})"
        )
        gone: str = f"document_id not in ({listed})"
        if left := con.sql(f"select distinct document_id from {of} where {gone}").fetchall():  # noqa: S608
            logger.warning(f"{of}: the rows of {len(left):,} filings no list names so now are out")
            with transaction(con):
                con.execute(f"delete from {of} where {gone}")  # noqa: S608
            rows[of] = con.sql(f"select count(*) from {of}").fetchall()[0][0]  # noqa: S608
    return {FILINGS.name: filings.height, ASSET_TYPES.name: asset_types.height, **rows}
