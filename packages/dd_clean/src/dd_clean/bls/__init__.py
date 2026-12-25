"""BLS in the lake: ``lake.raw.bls`` (landed by ``dd_scrape``) to ``lake.data.bls``.

One schema per dataset under each: ``oews``, ``ces``, ``qcew`` and ``sae``. Every table is built
in polars (``dd_clean._polars`` reads and writes the lake): ``_oews`` the seven OEWS workbook
tables, ``_oews_series`` ``series``, ``_ces`` the four CES tables, ``_sae`` the nine SAE tables and
``_qcew`` the twelve QCEW tables.

Every table of both ends with ``duckdata.LINEAGE``: a built row carries the ``dd_effective_date``,
``dd_as_at_date`` and ``dd_sourced_at`` of the raw fact rows it came from (their ``max`` where rows
merge); joined label tables contribute none.
"""

from dd_clean._lake import LakeFrame, Table, scan
from dd_clean.bls._ces import (
    CES_FILES,
    CES_MEASURES,
    CES_TABLES,
    CesFile,
    CesTable,
    write_ces,
)
from dd_clean.bls._oews import (
    DIVISIONS_THROUGH,
    OEWS_FILES,
    OEWS_TABLES,
    OewsFile,
    OewsYearTable,
    oews_years,
    write_oews,
)
from dd_clean.bls._oews_series import (
    OEWS_SERIES,
    OewsSeriesTable,
    write_oews_series,
)
from dd_clean.bls._qcew import (
    QCEW_FILES,
    QCEW_TABLES,
    QcewFile,
    QcewPeriod,
    QcewTable,
    qcew_periods,
    settle_qcew,
    write_qcew,
)
from dd_clean.bls._sae import SAE_FILES, SAE_TABLES, SaeFile, SaeTable, write_sae

__all__ = [
    "CES_FILES",
    "CES_MEASURES",
    "CES_TABLES",
    "DIVISIONS_THROUGH",
    "OEWS_FILES",
    "OEWS_SERIES",
    "OEWS_TABLES",
    "QCEW_FILES",
    "QCEW_TABLES",
    "SAE_FILES",
    "SAE_TABLES",
    "CesFile",
    "CesTable",
    "LakeFrame",
    "OewsFile",
    "OewsSeriesTable",
    "OewsYearTable",
    "QcewFile",
    "QcewPeriod",
    "QcewTable",
    "SaeFile",
    "SaeTable",
    "Table",
    "oews_years",
    "qcew_periods",
    "scan",
    "settle_qcew",
    "write_ces",
    "write_oews",
    "write_oews_series",
    "write_qcew",
    "write_sae",
]
