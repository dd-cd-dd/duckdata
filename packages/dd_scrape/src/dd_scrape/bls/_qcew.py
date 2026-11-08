"""QCEW (``qcew``): the ``BlsDatabase`` descriptor and the schemas of its CSV files.

Not a ``time.series`` database: the program's zipped CSVs on ``data.bls.gov`` and the title CSVs
of ``www.bls.gov/cew/classifications/``. Pure data over ``_schemas`` (``BlsDatabase``); ``_common``
runs on it. The yearly ``qcew.<year>_{qtrly,annual}_singlefile`` data files are recognised by name
pattern and typed by ``QCEW_QTRLY_SCHEMA`` / ``QCEW_ANNUAL_SCHEMA``. See
``docs/qcew-extraction-plan.md`` for the reasoning behind every column.
"""

from collections.abc import Mapping
from typing import Final, Literal

import polars as pl

from dd_scrape.bls._schemas import BlsDatabase

# qcew: Quarterly Census of Employment and Wages

type QcewKind = Literal["qtrly", "annual"]
"""The two QCEW data-file kinds: ``<year>_qtrly_singlefile`` and ``<year>_annual_singlefile``."""

QCEW_KEYS: Final[Mapping[str, type[pl.DataType]]] = {
    "area_fips": pl.String,
    "own_code": pl.String,
    "industry_code": pl.String,
    "agglvl_code": pl.String,
    "size_code": pl.String,
    "year": pl.Int16,
    "qtr": pl.String,
    "disclosure_code": pl.String,
}
"""The first 8 columns of both data kinds: the 7-column key (``qtr`` is ``1``..``4`` or ``A``) and
the disclosure flag. Codes stay String (``01000``, ``C1018``, ``31-33``)."""
QCEW_MEASURES: Final[Mapping[QcewKind, tuple[str, ...]]] = {
    "qtrly": (
        "qtrly_estabs",
        "month1_emplvl",
        "month2_emplvl",
        "month3_emplvl",
        "total_qtrly_wages",
        "taxable_qtrly_wages",
        "qtrly_contributions",
        "avg_wkly_wage",
    ),
    "annual": (
        "annual_avg_estabs",
        "annual_avg_emplvl",
        "total_annual_wages",
        "taxable_annual_wages",
        "annual_contributions",
        "annual_avg_wkly_wage",
        "avg_annual_pay",
    ),
}
"""The level measures of each data kind, in file column order; the ``lq_`` and ``oty_`` blocks
repeat them."""
_QCEW_SCHEMAS_BY_KIND: Final[Mapping[QcewKind, pl.Schema]] = {
    kind: pl.Schema(
        {**QCEW_KEYS, **dict.fromkeys(measures, pl.Int64)}
        | {"lq_disclosure_code": pl.String}
        | {f"lq_{m}": pl.Float64 for m in measures}
        | {"oty_disclosure_code": pl.String}
        | {
            col: dtype
            for m in measures
            for col, dtype in ((f"oty_{m}_chg", pl.Int64), (f"oty_{m}_pct_chg", pl.Float64))
        }
    )
    for kind, measures in QCEW_MEASURES.items()
}
QCEW_QTRLY_SCHEMA: Final = _QCEW_SCHEMAS_BY_KIND["qtrly"]
"""Every ``qcew.<year>_qtrly_singlefile`` (42 columns, header identical 1990-2026): the keys, the 8
quarterly measures (Int64: wages reach ~3e12), ``lq_disclosure_code`` and 8 location quotients
(Float64), ``oty_disclosure_code`` and each measure's over-the-year ``_chg`` (Int64) and
``_pct_chg`` (Float64), interleaved."""
QCEW_ANNUAL_SCHEMA: Final = _QCEW_SCHEMAS_BY_KIND["annual"]
"""Every ``qcew.<year>_annual_singlefile`` (38 columns, ``qtr = "A"``): the same layout over the 7
annual measures."""
QCEW_SCHEMAS: Final[Mapping[str, pl.Schema]] = {
    "qcew.area_titles": pl.Schema({"area_fips": pl.String, "area_title": pl.String}),
    "qcew.industry_titles": pl.Schema({"industry_code": pl.String, "industry_title": pl.String}),
    "qcew.ownership_titles": pl.Schema({"own_code": pl.String, "own_title": pl.String}),
    "qcew.size_titles": pl.Schema({"size_code": pl.String, "size_title": pl.String}),
    "qcew.agglevel_titles": pl.Schema({"agglvl_code": pl.String, "agglvl_title": pl.String}),
}
"""The 5 title CSVs the ``www.bls.gov/cew/classifications/`` pages link (current vintage, so
historic codes in the data may be orphans); key order is fetch order."""
_CLASSIFICATIONS: Final = "https://www.bls.gov/cew/classifications"
QCEW: Final = BlsDatabase(
    prefix="qcew",
    schemas=QCEW_SCHEMAS,
    data={
        r"qcew\.[0-9]{4}_qtrly_singlefile": QCEW_QTRLY_SCHEMA,
        r"qcew\.[0-9]{4}_annual_singlefile": QCEW_ANNUAL_SCHEMA,
    },
    # no superset across years: every listed yearly file is a default
    all_data=(),
    dialect="csv",
    listing="links",
    index_url="https://www.bls.gov/cew/downloadable-data-files.htm",
    urls={
        r"qcew\.(?P<y>[0-9]{4})_(?P<k>qtrly|annual)_singlefile": (
            r"https://data.bls.gov/cew/data/files/\g<y>/csv/\g<y>_\g<k>_singlefile.zip"
        ),
        r"qcew\.area_titles": f"{_CLASSIFICATIONS}/areas/area-titles-csv.csv",
        r"qcew\.industry_titles": f"{_CLASSIFICATIONS}/industry/industry-titles.csv",
        r"qcew\.ownership_titles": f"{_CLASSIFICATIONS}/ownerships/ownership-titles-csv.csv",
        r"qcew\.size_titles": f"{_CLASSIFICATIONS}/size/size-titles-csv.csv",
        r"qcew\.agglevel_titles": f"{_CLASSIFICATIONS}/aggregation/agg-level-titles-csv.csv",
    },
)
"""QCEW: the quarterly census of UI-covered establishments, employment and wages by area x
ownership x NAICS industry, 1990 on. There is no ``time.series`` ``en`` database any more (404):
the data are the program's zipped CSVs on ``data.bls.gov``, one ``<year>_qtrly_singlefile`` and one
``<year>_annual_singlefile`` per year, each the superset of that year's other products, each its
own table. The universe is the links of ``index_url``. Suppression is ``disclosure_code = "N"`` with
every measure written as ``0``, kept as published. Opt-in: not in the CLI's default ``--db``.
"""
