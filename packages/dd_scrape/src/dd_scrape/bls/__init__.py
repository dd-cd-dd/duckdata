"""BLS flat files (``time.series`` OEWS, CES national and state; QCEW) into the lake's ``bls.raw``.

One data source of ``dd_scrape``. Each dataset module owns how its database is pulled, with the
same four functions: ``discover`` (list the files), ``defaults`` (what a bare fetch pulls),
``download`` (one raw file into the run directory) and ``fetch`` (download, then sink): ``oews``
over ``OE``, ``ces`` over ``CE`` and ``SM`` (which it takes as an argument), ``qcew`` over
``QCEW``. ``_common`` holds the primitives they share and ``_schemas`` the types and schemas
every database shares (``BlsDatabase``, ``Prefix``, ``DATA_SCHEMA``). This module is the public
surface: the dataset modules under their public names, the descriptors, and the primitives the
CLI, the tests and ``dd_clean`` use.
"""

from dd_scrape.bls import _ces as ces
from dd_scrape.bls import _oews as oews
from dd_scrape.bls import _qcew as qcew
from dd_scrape.bls._ces import CE, SM
from dd_scrape.bls._common import (
    BLS_RAW,
    CACHE_ROOT,
    EXTRACTED_AT,
    LAKE,
    SRC_MODIFIED_AT,
    CesArgs,
    FetchArgs,
    FetchResult,
    ListingEntry,
    OewsArgs,
    QcewArgs,
    RawFile,
    Run,
    bls_table,
    file_schema,
    file_url,
    is_data_file,
    replace_raw_table,
    served_modified,
    start_run,
    store_raw,
    table_modified,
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
    "CesArgs",
    "FetchArgs",
    "FetchResult",
    "ListingEntry",
    "OewsArgs",
    "Prefix",
    "QcewArgs",
    "RawFile",
    "Run",
    "bls_table",
    "ces",
    "file_schema",
    "file_url",
    "is_data_file",
    "oews",
    "qcew",
    "replace_raw_table",
    "served_modified",
    "start_run",
    "store_raw",
    "table_modified",
]
