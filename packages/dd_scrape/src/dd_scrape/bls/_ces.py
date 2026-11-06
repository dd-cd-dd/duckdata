"""The two BLS CES ``time.series`` databases as ``_common.Database`` descriptors: pure data.

``ce`` is CES National (``/pub/time.series/ce/``, 13-char ids, back to 1939) and ``sm`` is CES State and Metro Area
(``/pub/time.series/sm/``, 20-char ids). Both are monthly (``M01``..``M12``) with annual averages (``M13``, on not
seasonally adjusted series only). Schemas live in ``dd_scrape.bls._schemas``; the data files (55 ``ce.data.*``, 86
``sm.data.*``) are not listed anywhere in code: ``discover`` finds them and ``_common.is_data_file`` recognises them.
See ``docs/ces-extraction-plan.md`` for the reasoning behind every constant here.
"""

from typing import Final, Literal, NamedTuple, Never

import polars as pl

from dd_scrape.bls._common import Database, DataFile, data_file
from dd_scrape.bls._schemas import CE_NULLABLE, CE_SCHEMAS, SM_NULLABLE, SM_SCHEMAS, CeTable, SmTable

# --------------------------------------------------------------------------------------------------------------------
# Codes shared by both databases
# --------------------------------------------------------------------------------------------------------------------

type Seasonal = Literal["S", "U"]
"""Seasonally adjusted / not seasonally adjusted: ``series_id[2]``."""
type CesPeriod = Literal["M01", "M02", "M03", "M04", "M05", "M06", "M07", "M08", "M09", "M10", "M11", "M12", "M13"]
"""Calendar months plus ``M13`` (annual average, published for ``U`` series only)."""

PERIODS: Final[tuple[CesPeriod, ...]] = (
    "M01", "M02", "M03", "M04", "M05", "M06", "M07", "M08", "M09", "M10", "M11", "M12", "M13",
)  # fmt: skip
_SUPERSECTOR: Final = (
    (pl.col("supersector_code") != pl.col("industry_code").str.slice(0, 2)).sum().alias("supersector <> industry[:2]")
)

# --------------------------------------------------------------------------------------------------------------------
# ce: CES National
# --------------------------------------------------------------------------------------------------------------------

type CeDoc = Literal["ce.txt", "ce.contacts"]
type CeSeriesIdField = Literal["survey", "seasonal", "industry_code", "data_type_code"]
type CeDataFootnote = Literal["A", "B", "D", "E", "F", "P"]
"""One code of a comma-separated ``footnote_codes`` (``E,F`` occurs). A data unavailable (2025 lapse in
appropriations), B/D 2025 annual average omits Oct / one month, E impacted by
the lapse, F initial release of Oct 2025 data, P preliminary."""
type CeSeriesFootnote = Literal["I"]
"""Independently seasonally adjusted."""

CE_ALL_DATA: Final[DataFile] = data_file("ce", "ce.data.0.AllCESSeries")
"""The union of every other ``ce.data.*`` file: the 50 per-supersector files plus 4 rate series found only here."""
CE_SERIES_ID_LAYOUT: Final[dict[CeSeriesIdField, tuple[int, int]]] = {
    "survey": (0, 2),
    "seasonal": (2, 3),
    "industry_code": (3, 11),  # the first two digits are supersector_code
    "data_type_code": (11, 13),  # digits, or C1 C2 C3 RR (collection and response rates)
}
CE_SERIES_ID_LEN: Final = 13
CE_DATA_FOOTNOTES: Final[tuple[CeDataFootnote, ...]] = ("A", "B", "D", "E", "F", "P")
CE_SERIES_FOOTNOTES: Final[tuple[CeSeriesFootnote, ...]] = ("I",)
CE_SUPPRESSED: Final[tuple[CeDataFootnote, ...]] = ("A",)
"""The only ``-`` values are 2025 M10 real earnings, all footnoted A (data unavailable)."""
CE_DOCS: Final[tuple[CeDoc, ...]] = ("ce.txt", "ce.contacts")
CE_QUARTERLY_TYPES: Final = ("19", "20", "25", "36", "37")
"""Quarterly-average datatypes: observed only at ``M03 M06 M09 M12``."""
CE_DEFAULTS: Final[tuple[CeTable | DataFile, ...]] = (*CE_SCHEMAS, CE_ALL_DATA)
"""Every fixed table (mappings, then ``ce.series``) and the superset data file; every other ``ce.data.*`` file is a
subset of ``ce.data.0.AllCESSeries``: fetch those by name only."""


class CeSeriesId(NamedTuple):
    survey: Literal["CE"]
    seasonal: Seasonal
    industry_code: str
    data_type_code: str


CE: Final[Database[CeTable, CeSeriesIdField]] = Database(
    prefix="ce",
    survey="CE",
    schemas=CE_SCHEMAS,
    all_data=CE_ALL_DATA,
    defaults=CE_DEFAULTS,
    series="ce.series",
    docs=frozenset(CE_DOCS),
    nullable=CE_NULLABLE,
    quoted=frozenset(),
    layout=CE_SERIES_ID_LAYOUT,
    id_len=CE_SERIES_ID_LEN,
    periods=PERIODS,
    data_footnotes=CE_DATA_FOOTNOTES,
    suppressed=CE_SUPPRESSED,
    unfootnoted_gaps=(),
    series_footnotes=CE_SERIES_FOOTNOTES,
    checks={"ce.series": (_SUPERSECTOR,)},
    data_checks=(
        (
            pl.col("series_id").str.slice(11, 2).is_in(CE_QUARTERLY_TYPES)
            & ~pl.col("period").is_in(("M03", "M06", "M09", "M12"))
        )
        .sum()
        .alias(f"quarterly datatype {CE_QUARTERLY_TYPES} off M03/M06/M09/M12"),
    ),
    lookups={
        "seasonal": ("ce.seasonal", "seasonal_code", "seasonal_text"),
        "industry_code": ("ce.industry", "industry_code", "industry_name"),
        "data_type_code": ("ce.datatype", "data_type_code", "data_type_text"),
    },
)
"""CES National: 13-char ids, 22,049 series, monthly from 1939."""

# --------------------------------------------------------------------------------------------------------------------
# sm: CES State and Metro Area
# --------------------------------------------------------------------------------------------------------------------

type SmDoc = Literal["sm.txt", "sm.contacts"]
type SmSeriesIdField = Literal["survey", "seasonal", "state_code", "area_code", "industry_code", "data_type_code"]
type SmDataFootnote = Literal["C", "P"]
"""C correction, P preliminary. Neither explains a missing value: sm has never published a ``-``."""
type SmSeriesFootnote = Never
"""``sm.series.footnote_codes`` is empty on every row: no code is valid there."""

SM_ALL_DATA: Final[DataFile] = data_file("sm", "sm.data.1.AllData")
"""The union of the 61 per-state ``sm.data.*`` files plus the 8 state 00/99 diffusion series; ``0.Current`` is this
from 2006 on and ``54``..``76`` are supersector cuts. The number in a state file name is an index, not the FIPS code
(``40.PuertoRico`` is state ``72``)."""
SM_SERIES_ID_LAYOUT: Final[dict[SmSeriesIdField, tuple[int, int]]] = {
    "survey": (0, 2),
    "seasonal": (2, 3),
    "state_code": (3, 5),
    "area_code": (5, 10),  # 00000 = statewide
    "industry_code": (10, 18),  # the first two digits are supersector_code
    "data_type_code": (18, 20),
}
SM_SERIES_ID_LEN: Final = 20
SM_DATA_FOOTNOTES: Final[tuple[SmDataFootnote, ...]] = ("C", "P")
SM_SUPPRESSED: Final[tuple[SmDataFootnote, ...]] = ()
"""No footnote explains a ``-``: one passes only on a series in ``SM_UNFOOTNOTED_GAPS``, any other fails loudly."""
SM_UNFOOTNOTED_GAPS: Final[tuple[str, ...]] = ("SMU53451040000000001",)
"""Tacoma-Lakewood, WA total nonfarm (NSA) is ``-`` with no footnote for all 65 periods of 1982-1986 (vintage
2026-10-20). It is the only unfootnoted ``-`` in ``sm.data.1.AllData``."""
SM_SERIES_FOOTNOTES: Final[tuple[SmSeriesFootnote, ...]] = ()
SM_DOCS: Final[tuple[SmDoc, ...]] = ("sm.txt", "sm.contacts")
SM_DEFAULTS: Final[tuple[SmTable | DataFile, ...]] = (*SM_SCHEMAS, SM_ALL_DATA)
"""Every fixed table (mappings, then ``sm.series``) and the superset data file; every other ``sm.data.*`` file is a
subset of ``sm.data.1.AllData``: fetch those by name only."""


class SmSeriesId(NamedTuple):
    survey: Literal["SM"]
    seasonal: Seasonal
    state_code: str
    area_code: str
    industry_code: str
    data_type_code: str


SM: Final[Database[SmTable, SmSeriesIdField]] = Database(
    prefix="sm",
    survey="SM",
    schemas=SM_SCHEMAS,
    all_data=SM_ALL_DATA,
    defaults=SM_DEFAULTS,
    series="sm.series",
    docs=frozenset(SM_DOCS),
    nullable=SM_NULLABLE,
    quoted=frozenset(),
    layout=SM_SERIES_ID_LAYOUT,
    id_len=SM_SERIES_ID_LEN,
    periods=PERIODS,
    data_footnotes=SM_DATA_FOOTNOTES,
    suppressed=SM_SUPPRESSED,
    unfootnoted_gaps=SM_UNFOOTNOTED_GAPS,
    series_footnotes=SM_SERIES_FOOTNOTES,
    checks={"sm.series": (_SUPERSECTOR,)},
    data_checks=(),
    lookups={
        "seasonal": ("sm.seasonal", "seasonal_code", "seasonal_text"),
        "state_code": ("sm.state", "state_code", "state_name"),
        "area_code": ("sm.area", "area_code", "area_name"),
        "industry_code": ("sm.industry", "industry_code", "industry_name"),
        "data_type_code": ("sm.data_type", "data_type_code", "data_type_text"),
    },
)
"""CES State and Metro Area: 20-char ids, 22,927 series, mostly from 1990."""


def parse_series_id(series_id: str) -> CeSeriesId | SmSeriesId:
    """Decompose a CES ``series_id`` (13-char ``CE`` or 20-char ``SM``, surrounding padding tolerated)."""
    s: str = series_id.strip()
    ce: dict[CeSeriesIdField, str] = {f: s[start:stop] for f, (start, stop) in CE_SERIES_ID_LAYOUT.items()}
    sm: dict[SmSeriesIdField, str] = {f: s[start:stop] for f, (start, stop) in SM_SERIES_ID_LAYOUT.items()}
    match len(s), s[:2], s[2:3], s.isascii() and s.isalnum():
        case (13, "CE", ("S" | "U") as seasonal, True):
            return CeSeriesId("CE", seasonal, ce["industry_code"], ce["data_type_code"])
        case (20, "SM", ("S" | "U") as seasonal, True):
            return SmSeriesId(
                "SM", seasonal, sm["state_code"], sm["area_code"], sm["industry_code"], sm["data_type_code"]
            )
    raise ValueError(
        f"not a CES series_id (CE + S/U + 10 codes = {CE_SERIES_ID_LEN} chars, "
        f"or SM + S/U + 17 codes = {SM_SERIES_ID_LEN} chars): {series_id!r}"
    )
