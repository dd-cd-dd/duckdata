"""dd_scrape: enumerate and pull BLS time.series databases (OEWS, CES) as raw parquet. Knows nothing about ducklake.

``bls`` is the engine, ``oews.OE``, ``ces.CE`` and ``ces.SM`` are the database descriptors it runs on.
"""

from dd_scrape import bls, ces, oews
from dd_scrape.bls import (
    CACHE_ROOT,
    DATA_SCHEMA,
    RAW,
    CacheMeta,
    Database,
    Download,
    FetchResult,
    InvariantError,
    ListingEntry,
    PermanentError,
    TransientError,
    check_invariants,
    convert,
    discover,
    download,
    fetch,
    is_table,
    parse_listing,
    scan_table,
)
from dd_scrape.ces import CE, SM, CeSeriesId, CeTable, SmSeriesId, SmTable
from dd_scrape.cli import app
from dd_scrape.oews import DEFAULT_TABLES, NULLABLE, OE, SCHEMAS, SERIES_ID_LAYOUT, OeTable, SeriesId, parse_series_id

__all__ = [
    "CACHE_ROOT",
    "CE",
    "DATA_SCHEMA",
    "DEFAULT_TABLES",
    "NULLABLE",
    "OE",
    "RAW",
    "SCHEMAS",
    "SERIES_ID_LAYOUT",
    "SM",
    "CacheMeta",
    "CeSeriesId",
    "CeTable",
    "Database",
    "Download",
    "FetchResult",
    "InvariantError",
    "ListingEntry",
    "OeTable",
    "PermanentError",
    "SeriesId",
    "SmSeriesId",
    "SmTable",
    "TransientError",
    "app",
    "bls",
    "ces",
    "check_invariants",
    "convert",
    "discover",
    "download",
    "fetch",
    "is_table",
    "main",
    "oews",
    "parse_listing",
    "parse_series_id",
    "scan_table",
]


def main() -> None:
    app.meta()
