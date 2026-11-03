"""dd_scrape: enumerate and pull BLS time.series databases (OEWS, CES) as raw parquet. Knows nothing about ducklake.

``bls`` is the engine, ``oews.OE``, ``ces.CE`` and ``ces.SM`` are the database descriptors it runs on.
"""

from dd_scrape import bls, ces, oews, schemas
from dd_scrape.bls import (
    CACHE_ROOT,
    RAW,
    CacheMeta,
    Database,
    DataFile,
    Download,
    FetchResult,
    InvariantError,
    ListingEntry,
    PermanentError,
    TransientError,
    check_invariants,
    convert,
    data_file,
    discover,
    download,
    fetch,
    is_data_file,
    is_table,
    parse_listing,
    scan_table,
    schema_of,
)
from dd_scrape.ces import CE, SM, CeSeriesId, SmSeriesId
from dd_scrape.cli import app
from dd_scrape.oews import DEFAULT_TABLES, NULLABLE, OE, SCHEMAS, SERIES_ID_LAYOUT, SeriesId, parse_series_id
from dd_scrape.schemas import DATA_NULLABLE, DATA_SCHEMA, CeTable, OeTable, SmTable

__all__ = [
    "CACHE_ROOT",
    "CE",
    "DATA_NULLABLE",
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
    "DataFile",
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
    "data_file",
    "discover",
    "download",
    "fetch",
    "is_data_file",
    "is_table",
    "main",
    "oews",
    "parse_listing",
    "parse_series_id",
    "scan_table",
    "schema_of",
    "schemas",
]


def main() -> None:
    app.meta()
