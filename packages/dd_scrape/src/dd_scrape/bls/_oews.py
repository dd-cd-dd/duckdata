"""OEWS (``oe``): the ``BlsDatabase`` descriptor and the schemas of its fixed tables.

Pure data over ``_schemas`` (``BlsDatabase``, ``DATA_SCHEMA``); ``_common`` runs on it. The data
files ``oe.data.0.Current`` and ``oe.data.1.AllData`` are recognised by name pattern and share
``DATA_SCHEMA``. See ``docs/oews-extraction-plan.md`` for the reasoning behind every column.
"""

from collections.abc import Mapping
from typing import Final

import polars as pl

from dd_scrape.bls._schemas import DATA_SCHEMA, BlsDatabase

OE_SCHEMAS: Final[Mapping[str, pl.Schema]] = {
    "oe.area": pl.Schema(
        {
            "state_code": pl.String,
            "area_code": pl.String,
            "areatype_code": pl.String,
            "area_name": pl.String,
        }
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
``oe.data.1.AllData`` use ``DATA_SCHEMA``); key order is fetch order. Codes stay String (leading
zeros, ``11--12``); nothing uses ``pl.Enum``.
"""
OE: Final = BlsDatabase(
    prefix="oe",
    schemas=OE_SCHEMAS,
    data={r"oe\.data\.[A-Za-z0-9.]+": DATA_SCHEMA},
    # oe.data.0.Current is a byte-identical subset: fetch it only by name
    all_data=("oe.data.1.AllData",),
    quoted=frozenset({"oe.occupation"}),  # 6 occupation descriptions are RFC-4180 quoted
    docs=frozenset({"oe.txt", "oe.contacts"}),
)
"""OEWS, ``/pub/time.series/oe/``: occupational employment and wages, annual (``A01``), 25-char
``series_id``."""
