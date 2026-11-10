"""The CES (national) tables of ``lake.bls.data``: their names, schemas, measures and keys.

``ces_monthly`` is one row per month x industry x seasonal adjustment, ``ces_annual`` one per
year x industry: BLS's own annual averages, which the monthly rows cannot reproduce. What each
column means: ``docs/knowledge-base/bls/ces/ces_clean_data_dictionary.md``; why the tables look
this way: ``docs/dev/ces-clean-schema.md``.
"""

from collections.abc import Mapping
from typing import Final, Literal

import narwhals as nw

from dd_clean.bls._oews import BLS_DATA, Table
from dd_scrape.bls import CE, EXTRACTED_AT, SRC_MODIFIED_AT, bls_table, file_schema

type CesFile = Literal[
    "ce.datatype",
    "ce.footnote",
    "ce.industry",
    "ce.period",
    "ce.seasonal",
    "ce.supersector",
    "ce.series",
    "ce.data.0.AllCESSeries",
]
"""A BLS CES national file ``dd-scrape bls fetch`` lands by default, one ``lake.bls.raw`` table
each. The other 54 ``ce.data.*`` files are not: each is a subset of ``ce.data.0.AllCESSeries``."""
type CesTable = Literal["ces_monthly", "ces_annual"]
"""A CES table of ``lake.bls.data``."""
CES_MEASURES: Final[Mapping[str, str]] = {
    # jobs
    "employment": "01",
    "women_employment": "10",
    "production_employment": "06",
    # all employees: hours and earnings (private sector, from 2006)
    "avg_weekly_hours": "02",
    "avg_weekly_overtime_hours": "04",
    "avg_hourly_earnings": "03",
    "avg_hourly_earnings_excl_overtime": "15",
    "avg_weekly_earnings": "11",
    "real_avg_hourly_earnings": "13",
    "real_avg_weekly_earnings": "12",
    "aggregate_weekly_hours": "56",
    "aggregate_weekly_overtime_hours": "58",
    "aggregate_weekly_payrolls": "57",
    "aggregate_weekly_hours_index_2007": "16",
    "aggregate_weekly_payrolls_index_2007": "17",
    # production and nonsupervisory employees: the same twelve
    "production_avg_weekly_hours": "07",
    "production_avg_weekly_overtime_hours": "09",
    "production_avg_hourly_earnings": "08",
    "production_avg_hourly_earnings_excl_overtime": "33",
    "production_avg_weekly_earnings": "30",
    "production_real_avg_hourly_earnings": "32",
    "production_real_avg_weekly_earnings": "31",
    "production_aggregate_weekly_hours": "81",
    "production_aggregate_weekly_overtime_hours": "83",
    "production_aggregate_weekly_payrolls": "82",
    "production_aggregate_weekly_hours_index_2002": "34",
    "production_aggregate_weekly_payrolls_index_2002": "35",
}
"""Measure column -> its CES ``data_type_code``, in column order: the 27 data types that are a
monthly measure of one industry, in both tables. Null is "BLS published none". The other 14 stay
in ``bls.raw``: quarterly averages (19, 20, 25, 36, 37), the 3-month average change (26),
diffusion indexes (21-24) and survey rates (C1-C3, RR)."""
CES_COUNTS: Final[frozenset[str]] = frozenset(
    {
        "employment",
        "women_employment",
        "production_employment",
        "aggregate_weekly_hours",
        "aggregate_weekly_overtime_hours",
        "aggregate_weekly_payrolls",
        "production_aggregate_weekly_hours",
        "production_aggregate_weekly_overtime_hours",
        "production_aggregate_weekly_payrolls",
    }
)
"""The ``CES_MEASURES`` BLS publishes in thousands (of jobs, hours, dollars). They are stored
whole, ``round(value * 1000)`` as ``Int64``, which is exact: no value has more than one decimal.
Every other measure is ``Float64`` as published."""
CES_NULLABLE: Final[frozenset[str]] = frozenset({*CES_MEASURES, "naics_code"})
"""The only nullable columns of either table: a measure BLS did not publish, and the NAICS code of
an industry that has none (BLS prints ``-`` for 37 aggregates and government-by-ownership codes)."""
CES_FILES: Final[Mapping[CesFile, Table]] = {
    name: Table(
        bls_table(name),
        nw.Schema(
            {  # the file's dd_scrape schema, then the lineage columns
                **nw.Schema.from_polars(file_schema(CE, name)),
                EXTRACTED_AT: nw.Datetime("us", "UTC"),
                SRC_MODIFIED_AT: nw.Datetime("us", "UTC"),
            }
        ),
    )
    for name in (
        "ce.datatype",
        "ce.footnote",
        "ce.industry",
        "ce.period",
        "ce.seasonal",
        "ce.supersector",
        "ce.series",
        "ce.data.0.AllCESSeries",
    )
}
"""Every ``CesFile``, in fetch order -> its ``lake.bls.raw`` table."""
_INDUSTRY: Final[Mapping[str, nw.dtypes.DType]] = {
    "industry_code": nw.String(),
    "industry_name": nw.String(),
    "industry_level": nw.Int8(),
    "supersector_code": nw.String(),
    "supersector_name": nw.String(),
    "naics_code": nw.String(),
}
"""The industry columns both tables hold, after their period."""
_MEASURES: Final[Mapping[str, nw.dtypes.DType]] = {
    measure: nw.Int64() if measure in CES_COUNTS else nw.Float64() for measure in CES_MEASURES
}
"""Every ``CES_MEASURES`` column with its dtype, in column order."""
CES_TABLES: Final[Mapping[CesTable, Table]] = {
    "ces_monthly": Table(
        f"lake.{BLS_DATA}.ces_monthly",
        nw.Schema(
            {
                "year": nw.Int16(),
                "date": nw.Date(),
                **_INDUSTRY,
                "seasonally_adjusted": nw.Boolean(),
                **_MEASURES,
                "preliminary": nw.Boolean(),
                EXTRACTED_AT: nw.Datetime("us", "UTC"),
                SRC_MODIFIED_AT: nw.Datetime("us", "UTC"),
            }
        ),
    ),
    "ces_annual": Table(
        f"lake.{BLS_DATA}.ces_annual",
        nw.Schema(
            {
                "year": nw.Int16(),
                **_INDUSTRY,
                **_MEASURES,
                EXTRACTED_AT: nw.Datetime("us", "UTC"),
                SRC_MODIFIED_AT: nw.Datetime("us", "UTC"),
            }
        ),
    ),
}
"""Every ``CesTable``, in build order -> its ``lake.bls.data`` table, which
``incubator/V6__bls_data_ces.sql`` must also declare (NOT NULL on all but ``CES_NULLABLE``)."""
_KEYS: Final[Mapping[CesTable, tuple[str, ...]]] = {
    "ces_monthly": ("date", "industry_code", "seasonally_adjusted"),
    "ces_annual": ("year", "industry_code"),
}
"""The unique key of each table, which is also its sort order. DuckLake has no UNIQUE, so the
build has to assert it."""
