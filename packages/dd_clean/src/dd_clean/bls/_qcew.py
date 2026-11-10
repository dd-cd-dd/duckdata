"""The QCEW tables of ``lake.bls.data``: their schemas and the raw tables they are built from.

``qcew_quarterly`` is one row per year x quarter x area x ownership x industry, ``qcew_annual`` one
per year x area x ownership x industry: BLS's own annual averages, which the quarterly rows do not
reproduce where disclosure differs. Every area, ownership and industry level is in both, so rows
overlap: fix ``area_type``, ``industry_level`` and the ownership before summing. What each column
means: ``docs/knowledge-base/bls/qcew/qcew_clean_data_dictionary.md``; why the tables look this
way and the rules a build must follow: ``docs/dev/qcew-clean-schema.md``.
"""

from collections.abc import Mapping
from typing import Final, Literal

import narwhals as nw

from dd_clean.bls._oews import BLS_DATA, Table
from dd_scrape.bls import EXTRACTED_AT, SRC_MODIFIED_AT, bls_table, qcew

type QcewFile = Literal[
    "qcew.qtrly_singlefile",
    "qcew.annual_singlefile",
    "qcew.area_titles",
    "qcew.industry_titles",
    "qcew.ownership_titles",
]
"""A ``lake.bls.raw`` QCEW table ``dd_clean`` reads, named as its BLS file without the year: every
``qcew.<year>_qtrly_singlefile`` lands in the one table ``qcew.qtrly_singlefile`` names, a year's
rows being those whose ``filename`` is the yearly file. ``qcew.size_titles`` and
``qcew.agglevel_titles`` are not read: size is constant and ``QCEW_LEVELS`` spells the levels."""
type QcewTable = Literal["qcew_quarterly", "qcew_annual"]
"""A QCEW table of ``lake.bls.data``."""
type AreaType = Literal["national", "national_subtotal", "state", "county", "msa", "microsa", "csa"]
"""What kind of area a row is for. ``national`` is ``US000`` alone; ``national_subtotal`` the three
U.S. rollups by metropolitan status (``USMSA``, ``USCMS``, ``USNMS``); ``county`` includes each
state's ``SS999`` "unknown or undefined" row, which a state's counties need to add up to it."""
type IndustryLevel = Literal[
    "total", "domain", "supersector", "sector", "naics3", "naics4", "naics5", "naics6"
]
"""How deep in BLS's industry hierarchy a row is: all industries, the 2 domains, the supersectors,
the NAICS sectors, then 3- to 6-digit NAICS. Each level partitions the one above."""

QCEW_FILES: Final[Mapping[QcewFile, Table]] = {
    name: Table(
        bls_table(name),
        nw.Schema(
            {  # the file's dd_scrape schema, then the lineage columns
                **nw.Schema.from_polars(schema),
                EXTRACTED_AT: nw.Datetime("us", "UTC"),
                SRC_MODIFIED_AT: nw.Datetime("us", "UTC"),
            }
        ),
    )
    for name, schema in (
        ("qcew.qtrly_singlefile", qcew.QCEW_QTRLY_SCHEMA),
        ("qcew.annual_singlefile", qcew.QCEW_ANNUAL_SCHEMA),
        ("qcew.area_titles", qcew.QCEW_SCHEMAS["qcew.area_titles"]),
        ("qcew.industry_titles", qcew.QCEW_SCHEMAS["qcew.industry_titles"]),
        ("qcew.ownership_titles", qcew.QCEW_SCHEMAS["qcew.ownership_titles"]),
    )
}
"""Every ``QcewFile`` -> its ``lake.bls.raw`` table (``incubator/V4__bls_raw_qcew.sql``)."""
QCEW_SOURCES: Final[Mapping[QcewTable, QcewFile]] = {
    "qcew_quarterly": "qcew.qtrly_singlefile",
    "qcew_annual": "qcew.annual_singlefile",
}
"""Each table -> the raw table its rows come from, one yearly file (one ``filename``) at a time."""

QCEW_MEASURES: Final[Mapping[QcewTable, Mapping[str, str]]] = {
    "qcew_quarterly": {
        "establishments": "qtrly_estabs",
        "employment_month1": "month1_emplvl",
        "employment_month2": "month2_emplvl",
        "employment_month3": "month3_emplvl",
        "total_wages": "total_qtrly_wages",
        "ui_taxable_wages": "taxable_qtrly_wages",
        "ui_contributions": "qtrly_contributions",
        "avg_weekly_wage": "avg_wkly_wage",
    },
    "qcew_annual": {
        "avg_establishments": "annual_avg_estabs",
        "avg_employment": "annual_avg_emplvl",
        "total_wages": "total_annual_wages",
        "ui_taxable_wages": "taxable_annual_wages",
        "ui_contributions": "annual_contributions",
        "avg_weekly_wage": "annual_avg_wkly_wage",
        "avg_annual_pay": "avg_annual_pay",
    },
}
"""Each table's measure columns, in schema order -> the raw column each is read from. The only
nullable columns: a null is "BLS published no number", never a 0. All are whole numbers (Int64):
counts of establishments and jobs, whole U.S. dollars. BLS's ``lq_*`` and ``oty_*`` columns are
left in ``bls.raw``: each is recomputable from these."""
QCEW_RATIOS: Final[Mapping[QcewTable, tuple[str, ...]]] = {
    "qcew_quarterly": ("avg_weekly_wage",),
    "qcew_annual": ("avg_weekly_wage", "avg_annual_pay"),
}
"""The measures that are wages divided by employment. BLS writes 0 for a division by zero; these
are also null on a published row with no employment."""
ESTABLISHMENTS_DISCLOSED_FROM: Final = 2004
"""The first year BLS discloses the establishment count of a suppressed cell. Before it the count
is zero-filled with every other measure of the row (all 2,182,349 suppressed rows of the 2002
annual file), so it is null there; from it on, a suppressed row keeps its real count."""

_AREAS: Final[Mapping[str, AreaType]] = {
    "1": "national",
    "4": "msa",
    "5": "state",
    "7": "county",
}
"""First digit of an ``agglvl_code`` -> the area type of the levels that carry industry detail."""
_INDUSTRIES: Final[Mapping[str, IndustryLevel]] = {
    "0": "total",  # all ownerships together
    "1": "total",  # by ownership
    "2": "domain",
    "3": "supersector",
    "4": "sector",
    "5": "naics3",
    "6": "naics4",
    "7": "naics5",
    "8": "naics6",
}
"""Second digit of those ``agglvl_code``s -> the industry level."""
QCEW_LEVELS: Final[Mapping[str, tuple[AreaType, IndustryLevel]]] = {
    **{
        area + industry: (area_type, industry_level)
        for area, area_type in _AREAS.items()
        for industry, industry_level in _INDUSTRIES.items()
    },
    "30": ("csa", "total"),
    "80": ("microsa", "total"),
    "91": ("national_subtotal", "total"),  # USMSA: every MSA
    "92": ("national_subtotal", "total"),  # USCMS: every CSA
    "93": ("national_subtotal", "total"),  # USNMS: every county outside an MSA
    "94": ("national", "total"),  # ownership 9: all but federal
    "95": ("national", "total"),  # ownership 8: all government
    "96": ("state", "total"),  # ownership 8, by state
}
"""``agglvl_code`` -> ``(area_type, industry_level)``, all 44 codes of the single files, 1990 on.
``agglvl_code`` is the only column that states either level: an ``industry_code``'s length does
not (``10`` is the total and ``11`` a sector), and area codes of one shape hold two types (``C``
is an MSA or a MicroSA). A code not listed here (the by-size levels 21-28 and 61-64 are in other
BLS files) has no level, which a build must refuse rather than guess."""

_CELL: Final[Mapping[str, nw.String]] = {
    "area_type": nw.String(),
    "area_code": nw.String(),
    "area_name": nw.String(),
    "ownership_code": nw.String(),
    "ownership_name": nw.String(),
    "industry_code": nw.String(),
    "industry_name": nw.String(),
    "industry_level": nw.String(),
    "agglvl_code": nw.String(),
}
"""The columns that say which cell a row is, after its period and before its measures."""
QCEW_TABLES: Final[Mapping[QcewTable, Table]] = {
    "qcew_quarterly": Table(
        f"lake.{BLS_DATA}.qcew_quarterly",
        nw.Schema(
            {
                "year": nw.Int16(),
                "quarter": nw.Int8(),
                **_CELL,
                **dict.fromkeys(QCEW_MEASURES["qcew_quarterly"], nw.Int64()),
                EXTRACTED_AT: nw.Datetime("us", "UTC"),
                SRC_MODIFIED_AT: nw.Datetime("us", "UTC"),
            }
        ),
    ),
    "qcew_annual": Table(
        f"lake.{BLS_DATA}.qcew_annual",
        nw.Schema(
            {
                "year": nw.Int16(),
                **_CELL,
                **dict.fromkeys(QCEW_MEASURES["qcew_annual"], nw.Int64()),
                EXTRACTED_AT: nw.Datetime("us", "UTC"),
                SRC_MODIFIED_AT: nw.Datetime("us", "UTC"),
            }
        ),
    ),
}
"""Every ``QcewTable``, in build order -> its ``lake.bls.data`` table, which
``incubator/V7__bls_data_qcew.sql`` must also declare (NOT NULL on all but the measures)."""
_KEYS: Final[Mapping[QcewTable, tuple[str, ...]]] = {
    "qcew_quarterly": ("year", "area_code", "ownership_code", "industry_code", "quarter"),
    "qcew_annual": ("year", "area_code", "ownership_code", "industry_code"),
}
"""The unique key of each table, in the order its rows are sorted: a cell's quarters sit together,
which is both the smaller parquet and the order queries filter in. DuckLake has no UNIQUE, so a
build must assert it."""
