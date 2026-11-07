"""BLS ``time.series`` flat files (OEWS ``oe``; CES ``ce`` and ``sm``) to raw parquet.

One data source of ``dd_scrape``.

``_common`` is the engine (HTTP, runs, scan, sink), ``_schemas`` holds every ``pl.Schema``, and
``_oews.OE``, ``_ces.CE`` and ``_ces.SM`` are the ``BlsDatabase`` descriptors the engine runs on.
This module is the public surface.
"""

from dd_scrape.bls._ces import CE, SM
from dd_scrape.bls._common import (
    CACHE_ROOT,
    CONTACT,
    EXTRACTED_AT,
    HOST,
    POLITE_DELAY_S,
    RAW,
    SRC_MODIFIED_AT,
    USER_AGENT,
    BlsDatabase,
    Download,
    FetchResult,
    FetchStatus,
    FileKind,
    ListingEntry,
    Prefix,
    Run,
    convert,
    discover,
    download,
    fetch,
    is_data_file,
    parse_listing,
    scan_table,
    schema_of,
)
from dd_scrape.bls._oews import OE
from dd_scrape.bls._schemas import DATA_SCHEMA, NULL_TOKENS

__all__ = [
    "CACHE_ROOT",
    "CE",
    "CONTACT",
    "DATA_SCHEMA",
    "EXTRACTED_AT",
    "HOST",
    "NULL_TOKENS",
    "OE",
    "POLITE_DELAY_S",
    "RAW",
    "SM",
    "SRC_MODIFIED_AT",
    "USER_AGENT",
    "BlsDatabase",
    "Download",
    "FetchResult",
    "FetchStatus",
    "FileKind",
    "ListingEntry",
    "Prefix",
    "Run",
    "convert",
    "discover",
    "download",
    "fetch",
    "is_data_file",
    "parse_listing",
    "scan_table",
    "schema_of",
]
