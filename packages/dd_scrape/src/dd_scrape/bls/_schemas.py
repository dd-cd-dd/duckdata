"""Exact output schemas and null tokens of every BLS ``time.series`` file this package converts: pure data.

Imports only polars and typing, so ``_common``, ``_oews`` and ``_ces`` can all import from here without a cycle. The
schema dicts name the *fixed* tables only (mapping files and the series file): every ``<prefix>.data.*`` file shares
``DATA_SCHEMA`` and is recognised by name pattern in ``_common`` rather than listed here. See
``docs/oews-extraction-plan.md`` and ``docs/ces-extraction-plan.md`` for the reasoning behind every column.
"""

from typing import Final

import polars as pl

# --------------------------------------------------------------------------------------------------------------------
# Shared by every database
# --------------------------------------------------------------------------------------------------------------------

DATA_SCHEMA: Final = pl.Schema(
    {"series_id": pl.String, "year": pl.Int16, "period": pl.String, "value": pl.Float64, "footnote_codes": pl.String}
)
"""Every ``<prefix>.data.*`` file in every database has exactly these five columns."""
NULL_TOKENS: Final[dict[str, str]] = {"value": "-", "footnote_codes": ""}
"""``{column: null token}``, by column name, in whatever file the column appears: a ``value`` of ``-`` is a suppressed
observation (the footnote says why) and an empty ``footnote_codes`` (data and series files) is no footnote. No other
column may be null; ``ce.industry.naics_code`` keeps its ``-`` sentinel as text."""

# --------------------------------------------------------------------------------------------------------------------
# oe: OEWS
# --------------------------------------------------------------------------------------------------------------------

OE_SCHEMAS: Final[dict[str, pl.Schema]] = {
    "oe.area": pl.Schema(
        {"state_code": pl.String, "area_code": pl.String, "areatype_code": pl.String, "area_name": pl.String}
    ),
    "oe.areatype": pl.Schema({"areatype_code": pl.String, "areatype_name": pl.String}),
    "oe.datatype": pl.Schema({"datatype_code": pl.String, "datatype_name": pl.String}),
    "oe.footnote": pl.Schema({"footnote_code": pl.String, "footnote_text": pl.String}),
    "oe.industry": pl.Schema(
        {
            "industry_code": pl.String,
            "industry_name": pl.String,
            "display_level": pl.Int8,
            "selectable": pl.Boolean,
            "sort_sequence": pl.Int16,
        }
    ),
    "oe.occupation": pl.Schema(
        {
            "occupation_code": pl.String,
            "occupation_name": pl.String,
            "occupation_description": pl.String,
            "display_level": pl.Int8,
            "selectable": pl.Boolean,
            "sort_sequence": pl.Int16,
        }
    ),
    "oe.release": pl.Schema({"release_date": pl.String, "description": pl.String}),
    "oe.seasonal": pl.Schema({"seasonal_code": pl.String, "seasonal_text": pl.String}),
    "oe.sector": pl.Schema({"sector_code": pl.String, "sector_name": pl.String}),
    "oe.series": pl.Schema(
        {
            "series_id": pl.String,
            "seasonal": pl.String,
            "areatype_code": pl.String,
            "industry_code": pl.String,
            "occupation_code": pl.String,
            "datatype_code": pl.String,
            "state_code": pl.String,
            "area_code": pl.String,
            "sector_code": pl.String,
            "series_title": pl.String,
            "footnote_codes": pl.String,
            "begin_year": pl.Int16,
            "begin_period": pl.String,
            "end_year": pl.Int16,
            "end_period": pl.String,
        }
    ),
}
"""Every fixed tabular file in ``/pub/time.series/oe/`` (the data files ``oe.data.0.Current`` and
``oe.data.1.AllData`` use ``DATA_SCHEMA``); key order is fetch order. Codes stay String (leading zeros, ``11--12``);
nothing uses ``pl.Enum``."""

# --------------------------------------------------------------------------------------------------------------------
# Shared by both CES databases
# --------------------------------------------------------------------------------------------------------------------

_SERIES_COLUMNS_TAIL: Final = {
    "begin_year": pl.Int16,
    "begin_period": pl.String,
    "end_year": pl.Int16,
    "end_period": pl.String,
}
# Mapping files with the same layout in ``ce`` and ``sm`` (``ce.datatype`` and ``sm.data_type`` share a schema).
FOOTNOTE_SCHEMA: Final = pl.Schema({"footnote_code": pl.String, "footnote_text": pl.String})
PERIOD_SCHEMA: Final = pl.Schema({"period": pl.String, "mm": pl.String, "month": pl.String})  # LF-only, space-padded
SEASONAL_SCHEMA: Final = pl.Schema({"seasonal_code": pl.String, "seasonal_text": pl.String})
SUPERSECTOR_SCHEMA: Final = pl.Schema({"supersector_code": pl.String, "supersector_name": pl.String})
DATA_TYPE_SCHEMA: Final = pl.Schema({"data_type_code": pl.String, "data_type_text": pl.String})

# --------------------------------------------------------------------------------------------------------------------
# ce: CES National
# --------------------------------------------------------------------------------------------------------------------

CE_SCHEMAS: Final[dict[str, pl.Schema]] = {
    "ce.datatype": DATA_TYPE_SCHEMA,
    "ce.footnote": FOOTNOTE_SCHEMA,
    "ce.industry": pl.Schema(
        {
            "industry_code": pl.String,
            "naics_code": pl.String,  # free text: 236, "part 238", "21221,3,9", and the sentinel "-" on aggregates
            "publishing_status": pl.String,
            "industry_name": pl.String,
            "display_level": pl.Int8,
            "selectable": pl.Boolean,
            "sort_sequence": pl.Int16,
        }
    ),
    "ce.period": PERIOD_SCHEMA,
    "ce.seasonal": SEASONAL_SCHEMA,
    "ce.supersector": SUPERSECTOR_SCHEMA,
    "ce.series": pl.Schema(
        {
            "series_id": pl.String,
            "supersector_code": pl.String,
            "industry_code": pl.String,
            "data_type_code": pl.String,
            "seasonal": pl.String,
            "series_title": pl.String,
            "footnote_codes": pl.String,
        }
        | _SERIES_COLUMNS_TAIL
    ),
}
"""Every fixed tabular file in ``/pub/time.series/ce/`` (the 55 ``ce.data.*`` files use ``DATA_SCHEMA``); key order is
fetch order (mappings, then the series file)."""

# --------------------------------------------------------------------------------------------------------------------
# sm: CES State and Metro Area
# --------------------------------------------------------------------------------------------------------------------

SM_SCHEMAS: Final[dict[str, pl.Schema]] = {
    "sm.area": pl.Schema({"area_code": pl.String, "area_name": pl.String}),
    "sm.data_type": DATA_TYPE_SCHEMA,
    "sm.footnote": FOOTNOTE_SCHEMA,
    "sm.industry": pl.Schema({"industry_code": pl.String, "industry_name": pl.String}),
    "sm.period": PERIOD_SCHEMA,
    "sm.seasonal": SEASONAL_SCHEMA,
    "sm.state": pl.Schema({"state_code": pl.String, "state_name": pl.String}),
    "sm.supersector": SUPERSECTOR_SCHEMA,
    "sm.series": pl.Schema(
        {
            "series_id": pl.String,
            "state_code": pl.String,
            "area_code": pl.String,
            "supersector_code": pl.String,
            "industry_code": pl.String,
            "data_type_code": pl.String,
            "seasonal": pl.String,
            "benchmark_year": pl.Int16,
            "footnote_codes": pl.String,
        }
        | _SERIES_COLUMNS_TAIL
    ),
}
"""Every fixed tabular file in ``/pub/time.series/sm/`` (the 86 ``sm.data.*`` files use ``DATA_SCHEMA``); key order is
fetch order (mappings, then the series file)."""
