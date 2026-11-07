"""The BLS tables of the lake: from ``bls.raw`` (landed by ``dd_scrape``) to ``bls.data``.

One data source of ``dd_clean``. ``_raw`` is the reading layer: it opens the lake read-only and
hands out each raw OEWS table as a narwhals LazyFrame over DuckDB, checked against its expected
schema. This module is the public surface.
"""

from dd_clean.bls._raw import (
    LINEAGE_DTYPE,
    OEWS_FILES,
    RAW_SCHEMAS,
    LakeFrame,
    OewsFile,
    collect,
    open_lake,
    scan_raw,
)

__all__ = [
    "LINEAGE_DTYPE",
    "OEWS_FILES",
    "RAW_SCHEMAS",
    "LakeFrame",
    "OewsFile",
    "collect",
    "open_lake",
    "scan_raw",
]
