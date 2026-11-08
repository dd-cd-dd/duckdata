"""CES: the ``BlsDatabase`` descriptors ``CE`` (national) and ``SM`` (state and metro area).

Both databases share mapping-file layouts (``FOOTNOTE_SCHEMA``, ``PERIOD_SCHEMA``,
``SEASONAL_SCHEMA``, ``SUPERSECTOR_SCHEMA``, ``DATA_TYPE_SCHEMA``) and the tail of their series
files, so they live in one module. Pure data over ``_schemas`` (``BlsDatabase``, ``DATA_SCHEMA``);
``_common`` runs on it. The ``ce.data.*`` and ``sm.data.*`` files are recognised by name pattern
and share ``DATA_SCHEMA``. See ``docs/ces-extraction-plan.md`` for the reasoning behind every
column.
"""

from collections.abc import Mapping
from typing import Final

import polars as pl

from dd_scrape.bls._schemas import DATA_SCHEMA, BlsDatabase

# Shared by both CES databases

_SERIES_COLUMNS_TAIL: Final = {
    "begin_year": pl.Int16,
    "begin_period": pl.String,
    "end_year": pl.Int16,
    "end_period": pl.String,
}
# Mapping files with the same layout in ``ce`` and ``sm`` (``ce.datatype`` and ``sm.data_type``
# share a schema).
FOOTNOTE_SCHEMA: Final = pl.Schema({"footnote_code": pl.String, "footnote_text": pl.String})
PERIOD_SCHEMA: Final = pl.Schema(
    {"period": pl.String, "mm": pl.String, "month": pl.String}
)  # LF-only, space-padded
SEASONAL_SCHEMA: Final = pl.Schema({"seasonal_code": pl.String, "seasonal_text": pl.String})
SUPERSECTOR_SCHEMA: Final = pl.Schema(
    {"supersector_code": pl.String, "supersector_name": pl.String}
)
DATA_TYPE_SCHEMA: Final = pl.Schema({"data_type_code": pl.String, "data_type_text": pl.String})

# ce: CES National

CE_SCHEMAS: Final[Mapping[str, pl.Schema]] = {
    "ce.datatype": DATA_TYPE_SCHEMA,
    "ce.footnote": FOOTNOTE_SCHEMA,
    "ce.industry": pl.Schema(
        {
            "industry_code": pl.String,
            # free text: 236, "part 238", "21221,3,9", and the sentinel "-" on aggregates
            "naics_code": pl.String,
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
"""Every fixed tabular file in ``/pub/time.series/ce/`` (the 55 ``ce.data.*`` files use
``DATA_SCHEMA``); key order is fetch order (mappings, then the series file).
"""
CE: Final = BlsDatabase(
    prefix="ce",
    schemas=CE_SCHEMAS,
    data={r"ce\.data\.[A-Za-z0-9.]+": DATA_SCHEMA},
    # the union of the 50 per-supersector files plus 4 rate series found only here
    all_data=("ce.data.0.AllCESSeries",),
    docs=frozenset({"ce.txt", "ce.contacts"}),
)
"""CES National, ``/pub/time.series/ce/``: 13-char ids, monthly from 1939."""

# sm: CES State and Metro Area

SM_SCHEMAS: Final[Mapping[str, pl.Schema]] = {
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
"""Every fixed tabular file in ``/pub/time.series/sm/`` (the 86 ``sm.data.*`` files use
``DATA_SCHEMA``); key order is fetch order (mappings, then the series file).
"""
SM: Final = BlsDatabase(
    prefix="sm",
    schemas=SM_SCHEMAS,
    data={r"sm\.data\.[A-Za-z0-9.]+": DATA_SCHEMA},
    # the union of the 61 per-state files; 0.Current is this from 2006 on
    all_data=("sm.data.1.AllData",),
    docs=frozenset({"sm.txt", "sm.contacts"}),
)
"""CES State and Metro Area, ``/pub/time.series/sm/``: 20-char ids, monthly, mostly from 1990.

The number in a state file name is an index, not the FIPS code (``40.PuertoRico`` is state ``72``).
"""
