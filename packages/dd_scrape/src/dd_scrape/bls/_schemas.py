"""Every BLS ``time.series`` database this package sinks into ``raw_bls``, as pure data.

The ``BlsDatabase`` descriptors ``OE``, ``CE`` and ``SM``, the exact output schemas they wrap, and
the null tokens. Imports only polars and typing, so ``_common`` (the engine that runs on a
``BlsDatabase``) imports from here without a cycle. The schema dicts name the *fixed* tables only
(mapping files and the series file): every ``<prefix>.data.*`` file shares ``DATA_SCHEMA`` and is
listed nowhere in code (``_common.discover`` finds them and ``_common.is_data_file`` recognises
them). See ``docs/oews-extraction-plan.md`` and ``docs/ces-extraction-plan.md`` for the reasoning
behind every column.
"""

from collections.abc import Mapping
from typing import Final, Literal, NamedTuple

import polars as pl

type Prefix = Literal["oe", "ce", "sm"]
"""The ``/pub/time.series/<prefix>/`` directory and the file-name prefix."""


class BlsDatabase(NamedTuple):
    """Everything that differs between two BLS ``time.series`` databases.

    Data files are not enumerated here: any ``<prefix>.data.*`` name is one
    (``_common.is_data_file``) and the listing (``_common.discover``) is their universe. (No field
    may be called ``index`` or ``count``: those are tuple methods.)
    """

    prefix: Prefix
    schemas: Mapping[str, pl.Schema]
    """Exact output schema of every fixed table, in fetch order. Codes stay String (leading zeros,
    ``11--12``)."""
    all_data: str
    """The one data file that is the union of every other: the only data file in ``defaults``."""
    quoted: frozenset[str] = frozenset()
    """Files with RFC-4180 quoted fields (read with ``quote_char='"'``); every other file has no
    quoting at all."""
    docs: frozenset[str] = frozenset()
    """Prose files: ``discover`` lists them, nothing sinks them."""

    @property
    def defaults(self) -> tuple[str, ...]:
        """What a bare ``fetch`` pulls: every fixed table and ``all_data``."""
        return (*self.schemas, self.all_data)


# Shared by every database

DATA_SCHEMA: Final = pl.Schema(
    {
        "series_id": pl.String,
        "year": pl.Int16,
        "period": pl.String,
        "value": pl.Float64,
        "footnote_codes": pl.String,
    }
)
"""Every ``<prefix>.data.*`` file in every database has exactly these five columns."""
NULL_TOKENS: Final[Mapping[str, str]] = {"value": "-", "footnote_codes": ""}
"""``{column: null token}``, by column name, in whatever file the column appears: a ``value`` of
``-`` is a suppressed observation (the footnote says why) and an empty ``footnote_codes`` (data and
series files) is no footnote. No other column may be null; ``ce.industry.naics_code`` keeps its
``-`` sentinel as text.
"""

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
    # oe.data.0.Current is a byte-identical subset: fetch it only by name
    all_data="oe.data.1.AllData",
    quoted=frozenset({"oe.occupation"}),  # 6 occupation descriptions are RFC-4180 quoted
    docs=frozenset({"oe.txt", "oe.contacts"}),
)
"""OEWS, ``/pub/time.series/oe/``: occupational employment and wages, annual (``A01``), 25-char
``series_id``."""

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
    # the union of the 50 per-supersector files plus 4 rate series found only here
    all_data="ce.data.0.AllCESSeries",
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
    # the union of the 61 per-state files; 0.Current is this from 2006 on
    all_data="sm.data.1.AllData",
    docs=frozenset({"sm.txt", "sm.contacts"}),
)
"""CES State and Metro Area, ``/pub/time.series/sm/``: 20-char ids, monthly, mostly from 1990.

The number in a state file name is an index, not the FIPS code (``40.PuertoRico`` is state ``72``).
"""
