"""The BLS OEWS ``time.series`` database (``/pub/time.series/oe/``) as a ``bls.Database`` descriptor: pure data.

See ``docs/oews-extraction-plan.md`` for the reasoning behind every constant in this module.
"""

from typing import Final, Literal, NamedTuple

import polars as pl

from dd_scrape.bls import DATA_NULLABLE, DATA_SCHEMA, Database

type OeTable = Literal[
    "oe.area",
    "oe.areatype",
    "oe.datatype",
    "oe.footnote",
    "oe.industry",
    "oe.occupation",
    "oe.release",
    "oe.seasonal",
    "oe.sector",
    "oe.data.0.Current",
    "oe.data.1.AllData",
    "oe.series",
]
"""Every tabular file in ``/pub/time.series/oe/``; each has an exact schema in ``SCHEMAS``."""
type OeDoc = Literal["oe.txt", "oe.contacts"]
"""Prose files in the directory: listed by ``discover``, never converted."""
type Period = Literal["A01"]
"""The only period OEWS publishes: annual, May reference month."""
type AreaType = Literal["N", "S", "M"]
"""National, state, metro/nonmetro."""
type DataFootnote = Literal["4", "5", "8"]
"""Why ``oe.data.*.value`` is null: 4 hourly/annual only, 5 top-coded, 8 not released."""
type SeriesFootnote = Literal["1", "2", "3"]
"""Series-level notes in ``oe.series.footnote_codes``: a different code set from ``DataFootnote``."""
type SeriesIdField = Literal[
    "survey", "seasonal", "areatype_code", "area_code", "industry_code", "occupation_code", "datatype_code"
]

DATA_FOOTNOTES: Final[tuple[DataFootnote, ...]] = ("4", "5", "8")
SERIES_FOOTNOTES: Final[tuple[SeriesFootnote, ...]] = ("1", "2", "3")
PERIODS: Final[tuple[Period, ...]] = ("A01",)

SERIES_ID_LAYOUT: Final[dict[SeriesIdField, tuple[int, int]]] = {
    "survey": (0, 2),
    "seasonal": (2, 3),
    "areatype_code": (3, 4),
    "area_code": (4, 11),
    "industry_code": (11, 17),
    "occupation_code": (17, 23),
    "datatype_code": (23, 25),
}
"""0-based ``[start, stop)`` slices of the 25-char ``series_id``; keys after ``survey`` are ``oe.series`` columns."""
SERIES_ID_LEN: Final = 25

SCHEMAS: Final[dict[OeTable, pl.Schema]] = {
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
    "oe.data.0.Current": DATA_SCHEMA,
    "oe.data.1.AllData": DATA_SCHEMA,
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
"""Exact output schema per file. Codes stay String (leading zeros, ``11--12``); nothing uses ``pl.Enum``."""
NULLABLE: Final[dict[OeTable, dict[str, str]]] = {
    "oe.data.0.Current": DATA_NULLABLE,
    "oe.data.1.AllData": DATA_NULLABLE,
    "oe.series": {"footnote_codes": ""},
}
"""``{column: null token}``: the only columns allowed to hold nulls. Every other column is asserted null-free."""
DEFAULT_TABLES: Final[tuple[OeTable, ...]] = tuple(t for t in SCHEMAS if t != "oe.data.0.Current")
"""``oe.data.0.Current`` is a byte-identical subset of ``oe.data.1.AllData``; fetch it only by name."""
DOCS: Final[tuple[OeDoc, ...]] = ("oe.txt", "oe.contacts")


class SeriesId(NamedTuple):
    survey: Literal["OE"]
    seasonal: str
    areatype_code: AreaType
    area_code: str
    industry_code: str
    occupation_code: str
    datatype_code: str


OE: Final[Database[OeTable, SeriesIdField]] = Database(
    prefix="oe",
    survey="OE",
    schemas=SCHEMAS,
    defaults=DEFAULT_TABLES,
    data=frozenset({"oe.data.0.Current", "oe.data.1.AllData"}),
    series="oe.series",
    docs=frozenset(DOCS),
    nullable=NULLABLE,
    quoted=frozenset({"oe.occupation"}),  # 6 occupation descriptions are RFC-4180 quoted
    layout=SERIES_ID_LAYOUT,
    id_len=SERIES_ID_LEN,
    periods=PERIODS,
    data_footnotes=DATA_FOOTNOTES,
    suppressed=DATA_FOOTNOTES,  # every OE data footnote explains a suppressed value, and every suppression has one
    unfootnoted_gaps=(),
    series_footnotes=SERIES_FOOTNOTES,
    checks={},
    lookups={
        "seasonal": ("oe.seasonal", "seasonal_code", "seasonal_text"),
        "areatype_code": ("oe.areatype", "areatype_code", "areatype_name"),
        "area_code": ("oe.area", "area_code", "area_name"),
        "industry_code": ("oe.industry", "industry_code", "industry_name"),
        "occupation_code": ("oe.occupation", "occupation_code", "occupation_name"),
        "datatype_code": ("oe.datatype", "datatype_code", "datatype_name"),
    },
)
"""The OEWS database: 25-char ids, annual ``A01`` only, ``-`` values explained by footnotes 4/5/8."""


def parse_series_id(series_id: str) -> SeriesId:
    """Decompose an OEWS ``series_id`` (``SERIES_ID_LEN`` chars, surrounding padding tolerated) into its coded parts."""
    s: str = series_id.strip()
    p: dict[SeriesIdField, str] = {field: s[start:stop] for field, (start, stop) in SERIES_ID_LAYOUT.items()}
    match (len(s) == SERIES_ID_LEN, p["survey"], p["areatype_code"], s.isascii() and s.replace("-", "").isalnum()):
        case (True, "OE", ("N" | "S" | "M") as areatype, True):
            return SeriesId(
                "OE",
                p["seasonal"],
                areatype,
                p["area_code"],
                p["industry_code"],
                p["occupation_code"],
                p["datatype_code"],
            )
    raise ValueError(f"not an OEWS series_id ({SERIES_ID_LEN} chars, 'OE' + seasonal + N/S/M + codes): {series_id!r}")
