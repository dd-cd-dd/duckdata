"""The BLS tables of the lake: from ``bls.raw`` (landed by ``dd_scrape``) to ``bls.data``.

One data source of ``dd_clean``. ``_raw`` opens the lake and holds the one schema check: each raw
OEWS table as a narwhals LazyFrame over DuckDB, checked against its expected schema.
``_oews`` is the friendly layer: the schemas of ``bls.data.oews_national`` and
``bls.data.oews_geo``, the lazy pipeline that builds them and the transaction that writes them.
This module is the public surface.
"""

from dd_clean.bls._oews import (
    BLS_DATA,
    OEWS_SCHEMAS,
    OEWS_TABLES,
    GeoType,
    OewsMeasure,
    OewsTable,
    build_oews,
    scan_data,
    write_oews,
)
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
    "BLS_DATA",
    "LINEAGE_DTYPE",
    "OEWS_FILES",
    "OEWS_SCHEMAS",
    "OEWS_TABLES",
    "RAW_SCHEMAS",
    "GeoType",
    "LakeFrame",
    "OewsFile",
    "OewsMeasure",
    "OewsTable",
    "build_oews",
    "collect",
    "open_lake",
    "scan_data",
    "scan_raw",
    "write_oews",
]
