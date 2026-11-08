"""BLS flat files (``time.series`` OEWS, CES national and state; QCEW) into the lake's ``bls.raw``.

One data source of ``dd_scrape``. Each dataset module owns how its database is pulled, with the
same four functions: ``discover`` (list the files), ``defaults`` (what a bare fetch pulls),
``download`` (one raw file into the run directory) and ``fetch`` (download, then sink): ``oews``
over ``OE``, ``ces`` over ``CE`` and ``SM`` (which it takes as an argument), ``qcew`` over
``QCEW``. ``_common`` holds the primitives they share (HTTP, runs, raw files, the typed read of
a file and the ``time.series`` sink ``replace_raw_table``, the ``FetchArgs`` the CLI's flags
populate); ``_schemas`` what every database shares (the ``BlsDatabase`` descriptor type,
``DATA_SCHEMA``, the null tokens). ``oews`` and ``ces`` give every file its own ``bls.raw`` table,
replaced whole; ``qcew`` lands each file in one table per schema, partitioned by ``filename``, and
replaces only that file's rows (``qcew.replace_file_partition``, ``qcew.qcew_table``). This module
is the public surface: the dataset modules under their public names, the descriptors, and the
primitives.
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
    TypedFile,
    bls_table,
    file_schema,
    file_url,
    is_data_file,
    polite,
    replace_raw_table,
    start_run,
    store_raw,
    typed_file,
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
    "TypedFile",
    "bls_table",
    "ces",
    "file_schema",
    "file_url",
    "is_data_file",
    "oews",
    "polite",
    "qcew",
    "replace_raw_table",
    "start_run",
    "store_raw",
    "typed_file",
]
