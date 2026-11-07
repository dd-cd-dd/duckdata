"""BLS ``time.series`` flat files (OEWS ``oe``; CES ``ce`` and ``sm``) to raw parquet.

One data source of ``dd_scrape``. ``_common`` is the engine (HTTP, runs, convert), ``_schemas``
holds every ``pl.Schema``, and ``_oews.OE``, ``_ces.CE`` and ``_ces.SM`` are the ``BlsDatabase``
descriptors the engine runs on. This module is the public surface.
"""

from dd_scrape.bls._ces import CE, SM
from dd_scrape.bls._common import (
    CACHE_ROOT,
    EXTRACTED_AT,
    RAW,
    SRC_MODIFIED_AT,
    BlsDatabase,
    DownloadStatus,
    FetchResult,
    FileKind,
    ListingEntry,
    Prefix,
    RawFile,
    Run,
    convert_to_parquet,
    discover,
    download,
    fetch,
    file_schema,
    is_data_file,
    start_run,
)
from dd_scrape.bls._oews import OE
from dd_scrape.bls._schemas import DATA_SCHEMA

__all__ = [
    "CACHE_ROOT",
    "CE",
    "DATA_SCHEMA",
    "EXTRACTED_AT",
    "OE",
    "RAW",
    "SM",
    "SRC_MODIFIED_AT",
    "BlsDatabase",
    "DownloadStatus",
    "FetchResult",
    "FileKind",
    "ListingEntry",
    "Prefix",
    "RawFile",
    "Run",
    "convert_to_parquet",
    "discover",
    "download",
    "fetch",
    "file_schema",
    "is_data_file",
    "start_run",
]
