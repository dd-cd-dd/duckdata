"""BLS flat files (``time.series`` OEWS, CES national and state; QCEW) into the lake's ``bls.raw``.

One data source of ``dd_scrape``. ``_common`` is the engine (HTTP, runs, sink); ``_schemas`` is
what every database shares (the ``BlsDatabase`` descriptor type, ``DATA_SCHEMA``, the null tokens);
each dataset's descriptor and schemas live in its own module: ``_oews`` (``OE``), ``_ces`` (``CE``
and ``SM``) and ``_qcew`` (``QCEW``). This module is the public surface.
"""

from dd_scrape.bls._ces import CE, SM
from dd_scrape.bls._common import (
    BLS_RAW,
    CACHE_ROOT,
    EXTRACTED_AT,
    LAKE,
    SRC_MODIFIED_AT,
    FetchResult,
    ListingEntry,
    RawFile,
    Run,
    bls_table,
    defaults,
    discover,
    download,
    fetch,
    file_schema,
    file_url,
    is_data_file,
    sink_bls_to_ducklake,
    start_run,
)
from dd_scrape.bls._oews import OE
from dd_scrape.bls._qcew import QCEW
from dd_scrape.bls._schemas import DATA_SCHEMA, BlsDatabase, Prefix

__all__ = [
    "BLS_RAW",
    "CACHE_ROOT",
    "CE",
    "DATA_SCHEMA",
    "EXTRACTED_AT",
    "LAKE",
    "OE",
    "QCEW",
    "SM",
    "SRC_MODIFIED_AT",
    "BlsDatabase",
    "FetchResult",
    "ListingEntry",
    "Prefix",
    "RawFile",
    "Run",
    "bls_table",
    "defaults",
    "discover",
    "download",
    "fetch",
    "file_schema",
    "file_url",
    "is_data_file",
    "sink_bls_to_ducklake",
    "start_run",
]
