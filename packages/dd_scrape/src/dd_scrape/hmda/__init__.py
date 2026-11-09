"""The public surface of HMDA's national loan-level files into ``hmda.raw``.

The 2018+ LAR and TS of the snapshot and dynamic products.

Self-contained: its own session, retry, run directory and sink; nothing from ``dd_scrape.bls``.
See ``docs/hmda-extraction-plan.md``.
"""

from dd_scrape.hmda._files import (
    BASE,
    CACHE_ROOT,
    DEFAULT_PRODUCTS,
    FIRST_YEAR,
    KINDS,
    PRODUCTS,
    SESSION,
    HmdaFile,
    ListingEntry,
    RawFile,
    Run,
    defaults,
    discover,
    download,
    head,
)
from dd_scrape.hmda._lake import (
    FetchResult,
    fetch,
    partition_modified,
    replace_file_partition,
)
from dd_scrape.hmda._schemas import (
    COLUMNS,
    EXTRACTED_AT,
    FILENAME,
    LAR_2018_COLUMNS,
    LAR_COLUMNS,
    SCHEMAS,
    SRC_MODIFIED_AT,
    TS_COLUMNS,
    Kind,
    Product,
)

__all__ = [
    "BASE",
    "CACHE_ROOT",
    "COLUMNS",
    "DEFAULT_PRODUCTS",
    "EXTRACTED_AT",
    "FILENAME",
    "FIRST_YEAR",
    "KINDS",
    "LAR_2018_COLUMNS",
    "LAR_COLUMNS",
    "PRODUCTS",
    "SCHEMAS",
    "SESSION",
    "SRC_MODIFIED_AT",
    "TS_COLUMNS",
    "FetchResult",
    "HmdaFile",
    "Kind",
    "ListingEntry",
    "Product",
    "RawFile",
    "Run",
    "defaults",
    "discover",
    "download",
    "fetch",
    "head",
    "partition_modified",
    "replace_file_partition",
]
