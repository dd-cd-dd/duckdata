"""Shared fixtures: no pyarrow, a log sink, and a real seeded lake in ``tmp_path``.

The lake is hatched once per session as ``incubate`` would (``egg.sql``, then every migration) and
its raw tables are written as ``dd_scrape`` writes them (at its ``bls_table`` path under
``lake.raw.bls.<dataset>``, stamped by its ``stamp`` with its ``effective_date``), so ``dd_clean``
reads the real catalog, dtypes and lineage; only the rows are small. Each test gets its own copy:
DuckLake's ``data_path`` is relative, so a copied directory is an independent lake.
"""

import importlib.abc
import shutil
import sys
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import AbstractContextManager
from datetime import UTC, datetime
from importlib.machinery import ModuleSpec
from pathlib import Path
from types import ModuleType
from typing import Final, NamedTuple, override

import duckdb
import polars as pl
import pytest
from loguru import logger

from dd_scrape.bls import CE, OE, SM, bls_table, effective_date, file_schema, oews, stamp
from duckdata import open_lake

type Execute = Callable[[str], None]
"""The ``lake`` fixture: ``lake(sql)`` runs one statement with the lake attached writable as
``lake``."""
INCUBATOR: Final = Path(__file__).resolve().parents[3] / "incubator"
"""The repo's real egg and migrations."""
SOURCED: Final = datetime(2026, 11, 7, 16, 51, 5, tzinfo=UTC)
"""Every seeded row's ``dd_sourced_at``: the start of the run that downloaded it."""
AS_AT: Final = datetime(2026, 5, 15, 14, 0, 0, tzinfo=UTC)
"""Every seeded row's ``dd_as_at_date``: the ``Last-Modified`` of the file that delivered it."""


class Obs(NamedTuple):
    """One seeded observation: its ``oe.series`` key and datatype, then its ``oe.data`` row."""

    areatype: str
    area: str
    state: str
    industry: str
    sector: str
    occupation: str
    datatype: str
    value: float | None
    footnote: str | None


NATION_ALL: Final[Mapping[str, float]] = {
    "01": 155495730.0, "02": 0.0, "03": 33.54, "04": 69770.0, "05": 0.1, "06": 15.0, "07": 18.07,
    "08": 24.51, "09": 38.71, "10": 61.81, "11": 31200.0, "12": 37590.0, "13": 50980.0,
    "14": 80520.0, "15": 128560.0,
}  # fmt: skip
"""``datatype_code`` -> value of the nation's All Occupations, all industries, May 2025: the real
numbers, every one of the 15 national datatypes."""
OBSERVATIONS: Final[tuple[Obs, ...]] = (
    # national, all industries: All Occupations with every national datatype ...
    *(
        Obs("N", "0000000", "00", "000000", "00--01", "000000", datatype, value, None)
        for datatype, value in NATION_ALL.items()
    ),
    # ... and Anesthesiologists with both medians top-coded
    Obs("N", "0000000", "00", "000000", "00--01", "291211", "01", 31220.0, None),
    Obs("N", "0000000", "00", "000000", "00--01", "291211", "03", 161.85, None),
    Obs("N", "0000000", "00", "000000", "00--01", "291211", "08", None, "5"),
    Obs("N", "0000000", "00", "000000", "00--01", "291211", "13", None, "5"),
    # national, one detailed (6-digit) industry
    Obs("N", "0000000", "00", "221111", "22", "000000", "01", 3520.0, None),
    Obs("N", "0000000", "00", "221111", "22", "000000", "03", 52.66, None),
    # national: a sector as time.series codes it, and the two kinds of ownership slice
    Obs("N", "0000000", "00", "31--34", "31--34", "000000", "01", 12567860.0, None),
    Obs("N", "0000000", "00", "000001", "00--01", "000000", "01", 132782040.0, None),
    Obs("N", "0000000", "00", "611002", "61--62", "000000", "01", 2640550.0, None),
    # a state: All Occupations with the area-relative 16 and 17, which never exist nationally
    # (01-15 are pinned by the nation, in both tables) ...
    Obs("S", "0600000", "06", "000000", "00--01", "000000", "01", 18213700.0, None),
    Obs("S", "0600000", "06", "000000", "00--01", "000000", "16", 1000.0, None),
    Obs("S", "0600000", "06", "000000", "00--01", "000000", "17", 1.0, None),
    # ... and an annual-only occupation (hourly fn 4) whose annual p90 alone is top-coded
    Obs("S", "0600000", "06", "000000", "00--01", "251071", "01", 22030.0, None),
    Obs("S", "0600000", "06", "000000", "00--01", "251071", "03", None, "4"),
    Obs("S", "0600000", "06", "000000", "00--01", "251071", "04", 151240.0, None),
    Obs("S", "0600000", "06", "000000", "00--01", "251071", "15", None, "5"),
    # a territory
    Obs("S", "6600000", "66", "000000", "00--01", "000000", "01", 64460.0, None),
    # a metro, its wages not released (fn 8)
    Obs("M", "0010180", "48", "000000", "00--01", "151254", "01", 60.0, None),
    Obs("M", "0010180", "48", "000000", "00--01", "151254", "03", None, "8"),
    # the nonmetro whose name does not end in "nonmetropolitan area"
    Obs("M", "3900002", "39", "000000", "00--01", "000000", "01", 126170.0, None),
)
"""Real-looking ``time.series`` observations (May 2025, ``A01``) with the footnotes 4, 5 and 8:
what ``SERIES`` and ``DATA`` are generated from. ``describe``, the ``scan`` tests and the
``oews.series`` build read these tables; the other OEWS builds read ``WORKBOOKS``."""
SERIES: Final = pl.DataFrame(
    [
        {
            "series_id": f"OEU{o.areatype}{o.area}{o.industry}{o.occupation}{o.datatype}",
            "seasonal": "U",
            "areatype_code": o.areatype,
            "industry_code": o.industry,
            "occupation_code": o.occupation,
            "datatype_code": o.datatype,
            "state_code": o.state,
            "area_code": o.area,
            "sector_code": o.sector,
            "series_title": f"Datatype {o.datatype} for {o.occupation} in {o.industry} in {o.area}",
            "footnote_codes": None,
            "begin_year": 2025,
            "begin_period": "A01",
            "end_year": 2025,
            "end_period": "A01",
        }
        for o in OBSERVATIONS
    ],
    schema=file_schema(OE, "oe.series"),
)
DATA: Final = pl.DataFrame(
    {
        "series_id": SERIES["series_id"],
        "year": [2025] * len(OBSERVATIONS),
        "period": ["A01"] * len(OBSERVATIONS),
        "value": [o.value for o in OBSERVATIONS],
        "footnote_codes": [o.footnote for o in OBSERVATIONS],
    },
    schema=file_schema(OE, "oe.data.1.AllData"),
)
"""The ``oe.data.1.AllData`` row of every observation; ``value`` is null where BLS printed ``-``."""
INDUSTRY: Final = pl.DataFrame(
    {
        "industry_code": ["000000", "000001", "221111", "31--34", "611002"],
        "industry_name": [
            "Cross-Industry, Private, Federal, State, and Local",
            "Cross-industry, Private Ownership only",
            "Hydroelectric Power Generation",
            "Sectors 31, 32, and 33 - Manufacturing",
            "Educational Services, State Government Owned",
        ],
        "display_level": [0, 1, 5, 2, 4],
        "selectable": [True, True, True, True, True],
        "sort_sequence": [0, 1, 52, 60, 300],
    },
    schema=file_schema(OE, "oe.industry"),
)
SECTOR: Final = pl.DataFrame(
    {"sector_code": ["00--01", "22"], "sector_name": ["Cross-industry", "Utilities"]},
    schema=file_schema(OE, "oe.sector"),
)
OCCUPATION: Final = pl.DataFrame(
    {
        "occupation_code": ["000000", "151254", "251071", "291211"],
        "occupation_name": [
            "All Occupations",
            "Web Developers",
            "Health Specialties Teachers, Postsecondary",
            "Anesthesiologists",
        ],
        "occupation_description": [
            "All Occupations",
            "Develop and design websites and web applications or sites.",
            "Teach courses in health specialties.",
            "Physicians who administer anesthetics and analgesics.",
        ],
        "display_level": [0, 3, 3, 3],
        "selectable": [True, True, True, True],
        "sort_sequence": [1, 120, 520, 620],
    },
    schema=file_schema(OE, "oe.occupation"),
)
AREA: Final = pl.DataFrame(
    {
        "state_code": ["00", "06", "66", "48", "39"],
        "area_code": ["0000000", "0600000", "6600000", "0010180", "3900002"],
        "areatype_code": ["N", "S", "S", "M", "M"],
        "area_name": [
            "National",
            "California",
            "Guam",
            "Abilene, TX",
            "North Northeastern Ohio nonmetropolitan area (noncontiguous)",
        ],
    },
    schema=file_schema(OE, "oe.area"),
)


def _row(
    area: tuple[str, str, str],
    industry: tuple[str, str | None, str],
    occupation: tuple[str, str, str | None],
    **cells: str,
) -> dict[str, str | None]:
    """One all-data workbook row as ``dd_scrape`` lands it: ``area`` is ``(area, area_title,
    area_type)``, ``industry`` ``(naics, naics_title, own_code)``, ``occupation`` ``(occ_code,
    occ_title, o_group)``; ``cells`` are any other columns, a column not given being an empty
    cell (null)."""
    return {
        **dict(zip(("area", "area_title", "area_type"), area, strict=True)),
        **dict(zip(("naics", "naics_title", "own_code"), industry, strict=True)),
        **dict(zip(("occ_code", "occ_title", "o_group"), occupation, strict=True)),
        **cells,
    }


US: Final = ("99", "U.S.", "1")
CALIFORNIA: Final = ("06", "California", "2")
DIVISION: Final = ("35644", "New York-White Plains-Wayne, NY-NJ Metropolitan Division", "5")
NONMETRO: Final = ("3900002", "North Northeastern Ohio nonmetropolitan area (noncontiguous)", "6")
CROSS: Final = ("000000", "Cross-industry", "1235")
ALL: Final = ("00-0000", "All Occupations", "total")
NATION: Final[Mapping[str, str]] = {
    "tot_emp": "155495730", "emp_prse": "0", "h_mean": "33.54", "a_mean": "69770",
    "mean_prse": "0.1", "h_pct10": "15", "h_pct25": "18.07", "h_median": "24.51",
    "h_pct75": "38.71", "h_pct90": "61.81", "a_pct10": "31200", "a_pct25": "37590",
    "a_median": "50980", "a_pct75": "80520", "a_pct90": "128560",
}  # fmt: skip
"""Workbook column -> cell of the nation's All Occupations, all industries, May 2025: the real
numbers, every national measure, no two equal, so a swapped ``OEWS_MEASURES`` entry moves a value
the tests see."""
WORKBOOKS: Final[Mapping[int, list[dict[str, str | None]]]] = {
    # the oldest workbook: only total and major rows say their o_group, one industry has no title
    2011: [
        _row(US, CROSS, ALL, tot_emp="128278550", h_mean="21.74"),
        _row(US, CROSS, ("11-1011", "Chief Executives", None), tot_emp="267370", h_pct90="#"),
        _row(US, ("48-49", "Transportation and Warehousing", "59"), ALL, tot_emp="5539690"),
        _row(US, ("491100", None, "1"), ALL, tot_emp="634110"),
        _row(  # a placeholder BLS published instead of a count
            US,
            ("999201", "State government, including schools and hospitals", "2"),
            ("11-1011", "Chief Executives", None),
            tot_emp="99999",
        ),
        _row(CALIFORNIA, CROSS, ALL, tot_emp="14038650"),
        _row(("44700", "Stockton, CA", "4"), CROSS, ALL, tot_emp="189130"),
        _row(DIVISION, CROSS, ALL, tot_emp="5070450"),
        _row(NONMETRO, CROSS, ALL, tot_emp="110890"),
    ],
    # 29 columns, as 2011: "detail", own_code 5 on the cross-industry rows, a split that names its
    # owner in its title, an untitled industry, and a metropolitan division
    2012: [
        _row(US, ("000000", "Cross-industry", "5"), ALL, tot_emp="130287700"),
        _row(US, ("61", "Educational Services", "235"), ALL, tot_emp="12536190"),
        _row(
            US,
            ("611000", "Educational Services (including private, state, and local)", "235"),
            ALL,
            tot_emp="12536190",
        ),
        _row(US, ("611000", "Educational Services, Privately owned", "5"), ALL, tot_emp="2885140"),
        _row(
            US,
            ("611400", "Business Schools and Computer and Management Training", "235"),
            ALL,
            tot_emp="73230",
        ),
        _row(
            US,
            (
                "611400",
                "Business schools and computer and management training - Privately owned",
                "5",
            ),
            ALL,
            tot_emp="73230",
        ),
        _row(US, ("72", "Accommodation and Food Services", "5"), ALL, tot_emp="11738380"),
        _row(US, ("722511", None, "5"), ALL, tot_emp="4563920"),
        _row(
            DIVISION,
            ("000000", "Cross-industry", "5"),
            ("15-1134", "Web Developers", "detail"),
            tot_emp="6540",
            jobs_1000="1.262",
            loc_quotient="1.6",
        ),
        _row(CALIFORNIA, ("000000", "Cross-industry", "5"), ALL, tot_emp="14298670"),
        _row(  # a placeholder BLS printed instead of * for "no relative standard error"
            ("44700", "Stockton, CA", "4"),
            ("000000", "Cross-industry", "5"),
            ALL,
            tot_emp="191840",
            h_mean="21.07",
            mean_prse="-100",
        ),
        _row(NONMETRO, ("000000", "Cross-industry", "5"), ALL, tot_emp="112030"),
    ],
    # 30 columns: i_group, and a row repeated under each group it belongs to
    2017: [
        _row(US, CROSS, ALL, i_group="cross-industry", tot_emp="142549250"),
        _row(US, ("31-33", "Manufacturing", "5"), ALL, i_group="sector", tot_emp="12356120"),
        *(  # an industry that is its only 4-digit industry too
            _row(
                US,
                ("327000", "Nonmetallic Mineral Product Manufacturing", "5"),
                ALL,
                i_group=group,
                tot_emp="406810",
            )
            for group in ("3-digit", "4-digit")
        ),
        _row(
            US,
            ("3250A1", "Chemical Manufacturing (3251, 3252, 3253, and 3259 only)", "5"),
            ALL,
            i_group="4-digit",
            tot_emp="349900",
        ),
        *(  # an occupation that is a broad group and its only detailed one: BLS left the
            # employment of one of the two unpublished
            _row(
                US,
                CROSS,
                ("13-1020", "Buyers and Purchasing Agents", group),
                i_group="cross-industry",
                tot_emp=employment,
                h_mean="32.27",
            )
            for group, employment in (("broad", "419650"), ("detailed", "**"))
        ),
        _row(
            US,
            ("999201", "State government, including schools and hospitals", "2"),
            ALL,
            i_group="cross-industry, ownership",
            tot_emp="4672100",
        ),
        _row(CALIFORNIA, CROSS, ALL, i_group="cross-industry", tot_emp="16683020"),
        _row(  # the area definitions of 2015: one code, a new name
            ("44700", "Stockton-Lodi, CA", "4"),
            CROSS,
            ALL,
            i_group="cross-industry",
            tot_emp="237450",
        ),
        _row(DIVISION, CROSS, ALL, i_group="cross-industry", tot_emp="6706660"),
        _row(NONMETRO, CROSS, ALL, i_group="cross-industry", tot_emp="321680"),
    ],
    # all 32 columns: every kind of area, an ownership split, and each way a cell holds no number
    2025: [
        _row(US, CROSS, ALL, i_group="cross-industry", prim_state="US", **NATION),
        _row(  # both medians top-coded
            US,
            CROSS,
            ("29-1211", "Anesthesiologists", "detailed"),
            i_group="cross-industry",
            tot_emp="31220",
            h_mean="161.85",
            h_median="#",
            a_median="#",
        ),
        _row(US, ("22", "Utilities", "5"), ALL, i_group="sector", tot_emp="587060"),
        _row(
            US,
            ("221111", "Hydroelectric Power Generation", "5"),
            ALL,
            i_group="6-digit",
            tot_emp="3520",
            emp_prse="**",
            h_mean="52.66",
            pct_total="100",
        ),
        _row(  # a 5-digit industry: a 6-digit code ending in 0
            US,
            ("221110", "Electric Power Generation", "5"),
            ALL,
            i_group="5-digit",
            tot_emp="125060",
        ),
        _row(US, ("61", "Educational Services", "235"), ALL, i_group="sector", tot_emp="13834010"),
        _row(
            US,
            ("611000", "Educational Services", "235"),
            ALL,
            i_group="3-digit",
            tot_emp="13834010",
        ),
        _row(
            US,
            ("611000", "Educational Services", "2"),
            ALL,
            i_group="3-digit, ownership",
            tot_emp="2640550",
            pct_total="100",
        ),
        _row(
            US,
            ("62", "Health Care and Social Assistance", "58"),
            ALL,
            i_group="sector",
            tot_emp="22283410",
        ),
        *(  # hospitals for all owners, and owned by local governments
            _row(US, ("622000", "Hospitals", own_code), ALL, i_group=group, tot_emp=employment)
            for own_code, group, employment in (
                ("235", "3-digit", "5701930"),
                ("3", "3-digit, ownership", "1005390"),
            )
        ),
        *(  # the five ownership slices of all industries: the real numbers
            _row(
                US,
                (naics, title, own_code),
                ALL,
                i_group="cross-industry, ownership",
                tot_emp=employment,
            )
            for naics, title, own_code, employment in (
                ("000001", "Cross-industry, Private Ownership only", "5", "132782040"),
                ("999001", "Federal, State, and Local Government", "123", "22713690"),
                ("999101", "Federal Government, including the U.S. Postal Service", "1", "2775480"),
                ("999201", "State Government, including Schools and Hospitals", "2", "4795000"),
                ("999301", "Local Government, including Schools and Hospitals", "3", "15143210"),
            )
        ),
        # a state: the two measures that are relative to an area ...
        _row(
            CALIFORNIA,
            CROSS,
            ALL,
            i_group="cross-industry",
            tot_emp="18213700",
            jobs_1000="1000",
            loc_quotient="1",
        ),
        _row(  # ... and an annual-only occupation whose annual p90 alone is top-coded
            CALIFORNIA,
            CROSS,
            ("25-1071", "Health Specialties Teachers, Postsecondary", "detailed"),
            i_group="cross-industry",
            tot_emp="22030",
            h_mean="*",
            h_pct90="*",
            a_mean="151240",
            a_pct90="#",
            annual="TRUE",
        ),
        _row(("66", "Guam", "3"), CROSS, ALL, i_group="cross-industry", tot_emp="64460"),
        _row(  # a metro, its wages not released
            ("10180", "Abilene, TX", "4"),
            CROSS,
            ("15-1254", "Web Developers", "detailed"),
            i_group="cross-industry",
            tot_emp="60",
            h_mean="*",
            a_mean="*",
            mean_prse="*",
        ),
        _row(NONMETRO, CROSS, ALL, i_group="cross-industry", tot_emp="126170"),
    ],
}
"""year -> the rows of its all-data workbook, as ``dd_scrape`` lands them (all text, the year's own
columns): every kind of row ``lake.data.bls.oews`` has and every drift the build translates, with
real-looking values."""
CES_MANUFACTURING: Final[Mapping[str, float]] = {
    "01": 12649.0, "02": 40.6, "03": 36.93, "04": 3.1, "06": 8756.0, "07": 41.8, "08": 30.38,
    "09": 4.1, "10": 3631.0, "11": 1499.36, "12": 448.73, "13": 11.05, "15": 35.57, "16": 92.4,
    "17": 158.8, "30": 1269.88, "31": 387.89, "32": 9.28, "33": 28.96, "34": 84.0, "35": 166.9,
    "56": 513549.0, "57": 18965365.0, "58": 39212.0, "81": 366001.0, "82": 11119110.0,
    "83": 35900.0,
}  # fmt: skip
"""``data_type_code`` -> value of manufacturing, seasonally adjusted, August 2026: the real
numbers, every one of the 27 ``CES_MEASURES`` data types, no two equal, so a swapped entry moves a
value the tests see."""
CES_DATA: Final = pl.DataFrame(
    [
        # total private, October 2025: no CPI, so BLS printed - for real earnings (footnote A)
        ("CES0500000001", 2025, "M10", 135018.0, None),
        ("CES0500000012", 2025, "M10", None, "A"),
        ("CES0500000013", 2025, "M10", None, "A"),
        # manufacturing, August 2026: every measure adjusted, two unadjusted ...
        *((f"CES30000000{code}", 2026, "M08", v, None) for code, v in CES_MANUFACTURING.items()),
        ("CEU3000000001", 2026, "M08", 12715.0, None),
        ("CEU3000000006", 2026, "M08", 8799.0, None),
        # ... and its four diffusion indexes: 1, 3 and 6 months adjusted, 12 months not
        ("CES3000000021", 2026, "M08", 68.8, None),
        ("CES3000000022", 2026, "M08", 63.2, None),
        ("CES3000000023", 2026, "M08", 52.1, None),
        ("CEU3000000024", 2026, "M08", 50.0, None),
        # a detailed industry with a NAICS code, published to 100 jobs
        ("CES6562110001", 2026, "M08", 3058.8, None),
        ("CES6562110010", 2026, "M08", 2430.3, None),
        # employment only, for the NAICS and supersector rules of CES_INDUSTRY: a 2-digit code,
        # 3-, 4-, 5- and 6-digit ones, a list, a part code, a multi-code sector; level-2 rows and
        # their children. 515.3 * 1000 is 515299.99999999994 in float: cast without round, 1 low
        ("CES2000000001", 2026, "M08", 8354.0, None),
        ("CES2023611801", 2026, "M08", 455.3, None),
        ("CEU2023820101", 2026, "M08", 1059.9, None),
        ("CES3133600101", 2026, "M08", 961.6, None),
        ("CES3133610001", 2026, "M08", 294.9, None),
        ("CES3133630001", 2026, "M08", 515.3, None),
        ("CES3133640001", 2026, "M08", 596.7, None),
        ("CES4000000001", 2026, "M08", 28767.0, None),
        ("CES4142300001", 2026, "M08", 3419.2, None),
        ("CES4200000001", 2026, "M08", 15482.6, None),
        ("CES6000000001", 2026, "M08", 22526.0, None),
        ("CES6056132001", 2026, "M08", 2513.0, None),
        # collection rates: every rate of August 2026; October 2025's first closing lapsed
        # (footnote A) and its second was footnoted E,F; October 2026 has its first closing only;
        # an annual average (M13), which no table takes
        ("CEU00000000C1", 2026, "M08", 64.7, None),
        ("CEU00000000C2", 2026, "M08", 90.6, None),
        ("CEU00000000C3", 2026, "M08", 91.1, None),
        ("CEU05000000RR", 2026, "M08", 42.8, None),
        ("CEU00000000C1", 2025, "M10", None, "A"),
        ("CEU00000000C2", 2025, "M10", 73.9, "E,F"),
        ("CEU00000000C1", 2026, "M10", 59.7, None),
        ("CEU00000000C1", 2025, "M13", 65.2, "D"),
        # total nonfarm: a 3-month average change (no column) alone in its month, so no row ...
        ("CES0000000026", 2026, "M09", 119.0, "P"),
        # ... and the latest month, preliminary
        ("CES0000000001", 2026, "M10", 159293.0, "P"),
        ("CES0000000026", 2026, "M10", 137.0, "P"),
        ("CEU0000000001", 2026, "M10", 160277.0, "P"),
        # total private's diffusion indexes, preliminary
        ("CES0500000021", 2026, "M10", 57.6, "P"),
        ("CES0500000022", 2026, "M10", 60.4, "P"),
        ("CES0500000023", 2026, "M10", 57.0, "P"),
        ("CEU0500000024", 2026, "M10", 51.8, "P"),
        # annual averages of 2025 (M13, unadjusted only); real earnings of 11 months (footnote B)
        ("CEU0500000001", 2025, "M13", 134948.0, None),
        ("CEU0500000002", 2025, "M13", 34.3, None),
        ("CEU0500000003", 2025, "M13", 36.45, None),
        ("CEU0500000011", 2025, "M13", 1248.86, None),
        ("CEU0500000012", 2025, "M13", 387.63, "B"),
        ("CEU0500000013", 2025, "M13", 11.31, "B"),
        ("CEU0500000057", 2025, "M13", 168530592.0, None),
        ("CEU6562110001", 2025, "M13", 3008.8, None),
    ],
    schema=file_schema(CE, "ce.data.0.AllCESSeries"),
    orient="row",
)
"""Real CES observations (all but the lone ``26``): every kind of row the four
``lake.data.bls.ces`` tables have, both adjustments, the footnotes A, B, D, E, F and P, and a
data type (26) and a period (the rates' M13) no table takes. ``ce.series`` stays empty: the build
never reads it."""
CES_INDUSTRY: Final = pl.DataFrame(
    [
        ("00000000", "-", "B", "Total nonfarm", 0, True, 1),
        ("05000000", "-", "A", "Total private", 1, True, 2),
        ("20000000", "23", "A", "Construction", 2, True, 28),
        ("20236118", "236118", "A", "Residential remodelers", 7, True, 34),
        ("20238201", "part 2382", "C", "Residential building equipment contractors", 5, True, 61),
        ("30000000", "-", "AO", "Manufacturing", 2, True, 80),
        ("31336001", "3361,2,3", "AO", "Motor vehicles and parts", 5, True, 174),
        ("31336100", "3361", "AO", "Motor vehicle manufacturing", 5, True, 175),
        ("31336300", "3363", "AO", "Motor vehicle parts manufacturing", 5, True, 177),
        ("31336400", "3364", "AO", "Aerospace product and parts manufacturing", 5, True, 183),
        ("40000000", "-", "A", "Trade, transportation, and utilities", 2, True, 286),
        ("41423000", "423", "A", "Merchant wholesalers, durable goods", 4, True, 288),
        ("42000000", "-", "A", "Retail trade", 3, True, 351),
        ("60000000", "-", "A", "Professional and business services", 2, True, 563),
        ("60561320", "56132", "A", "Temporary help services", 6, True, 625),
        ("65000000", "-", "A", "Private education and health services", 2, True, 665),
        ("65621100", "6211", "A", "Offices of physicians", 5, True, 686),
    ],
    schema=file_schema(CE, "ce.industry"),
    orient="row",
)
"""Real ``ce.industry`` rows: the level-0 and -1 aggregates, five supersectors (level 2) and
industries below them whose code prefix is not their supersector's (31, 41), with every shape of
BLS NAICS text the build translates."""
CES_SUPERSECTOR: Final = pl.DataFrame(
    {
        "supersector_code": ["00", "05", "30", "65"],
        "supersector_name": [
            "Total nonfarm",
            "Total private",
            "Manufacturing",
            "Private education and health services",
        ],
    },
    schema=file_schema(CE, "ce.supersector"),
)
SAE_CALIFORNIA: Final[Mapping[str, float]] = {
    "U01": 15542.3, "S01": 15398.7, "U06": 12441.6, "U02": 34.6, "U03": 42.58, "U11": 1473.27,
    "U07": 33.9, "U08": 35.12, "U30": 1190.57,
}  # fmt: skip
"""Seasonal code and data type -> value of California total private, September 2026
(preliminary): every measure an SAE area table has, no two equal, so a swapped ``SAE_MEASURES``
entry moves a value the tests see."""
SAE_DATA: Final = pl.DataFrame(
    [
        # California total private, 2026-09: every measure, footnote P, and a type 26 beside them
        *(
            (f"SM{code[0]}060000005000000{code[1:]}", 2026, "M09", v, "P")
            for code, v in SAE_CALIFORNIA.items()
        ),
        ("SMS06000000500000026", 2026, "M09", 31.7, "P"),
        # ... its 2025: twelve months and the annual average of employment and hourly earnings
        *(("SMU06000000500000001", 2025, f"M{m:02}", 15200.0 + m, None) for m in range(1, 13)),
        ("SMU06000000500000001", 2025, "M13", 15255.5, None),
        *(("SMU06000000500000003", 2025, f"M{m:02}", 41.0 + m / 100, None) for m in range(1, 13)),
        ("SMU06000000500000003", 2025, "M13", 41.32, None),
        # Puerto Rico total private, 2013: hours from April only, so its M13 averages 9 months
        *(("SMU72000000500000001", 2013, f"M{m:02}", 690.0 + m, None) for m in range(1, 13)),
        ("SMU72000000500000001", 2013, "M13", 696.5, None),
        *(("SMU72000000500000002", 2013, f"M{m:02}", 40.0 + m / 10, None) for m in range(4, 13)),
        ("SMU72000000500000002", 2013, "M13", 40.8, None),
        # ... and hourly earnings from February: an 11-month M13, also null
        *(("SMU72000000500000003", 2013, f"M{m:02}", 11.0 + m / 100, None) for m in range(2, 13)),
        ("SMU72000000500000003", 2013, "M13", 11.07, None),
        # California total nonfarm: a 3-month average change alone in its month, so no row
        ("SMS06000000000000026", 2026, "M07", 15.3, None),
        # an industry under a supersector of its own, a NAICS 5/6-digit one, government ownership
        ("SMU06000003100000001", 2026, "M09", 799.4, "P"),
        ("SMU06000007072251101", 2026, "M09", 803.6, "P"),
        ("SMU11000009094000001", 2026, "M09", 34.9, "P"),
        # Dallas-Fort Worth-Arlington total nonfarm, both adjustments
        ("SMU48191000000000001", 2026, "M09", 4352.1, "P"),
        ("SMS48191000000000001", 2026, "M09", 4321.0, "P"),
        # ... and a month whose thousands x 1000 truncate a job short (4191899.9999...)
        ("SMU48191000000000001", 2023, "M07", 4191.9, None),
        # a metropolitan division, and Tacoma's filler: a null with no other value that month
        ("SMU36356140000000001", 2026, "M09", 6390.3, "P"),
        ("SMU53451040000000001", 1982, "M01", None, None),
        # New York City
        ("SMU36935610000000001", 2026, "M09", 4801.9, "P"),
        # 2025 of the metro, the division and New York City: twelve months and their average
        *(
            row
            for series_id, base in (
                ("SMU48191000000000001", 4300.0),
                ("SMU36356140000000001", 6300.0),
                ("SMU36935610000000001", 4750.0),
            )
            for row in (
                *((series_id, 2025, f"M{m:02}", base + m, None) for m in range(1, 13)),
                (series_id, 2025, "M13", base + 6.5, None),
            )
        ),
        # diffusion indexes: states and MSAs, 1- and 12-month spans
        ("SMS00000000000000021", 2026, "M09", 49.0, "P"),
        ("SMS00000000000000024", 2026, "M09", 79.4, "P"),
        ("SMS99999990000000021", 2026, "M09", 41.9, "P"),
        ("SMS99999990000000024", 2026, "M08", 60.5, None),
    ],
    schema=file_schema(SM, "sm.data.1.AllData"),
    orient="row",
)
"""Real-looking SAE observations: every kind of row ``lake.data.bls.sae`` has and every row rule
its build applies (a type ``26``, a null filler, a partial-year ``M13``, footnote ``P``)."""
SAE_SERIES: Final = pl.DataFrame(
    [
        {
            "series_id": sid,
            "state_code": sid[3:5],
            "area_code": sid[5:10],
            "supersector_code": sid[10:12],
            "industry_code": sid[10:18],
            "data_type_code": sid[18:20],
            "seasonal": sid[2],
            "benchmark_year": 2025,
            "footnote_codes": None,
            "begin_year": 1939,
            "begin_period": "M01",
            "end_year": 2026,
            "end_period": "M09",
        }
        for sid in SAE_DATA["series_id"].unique(maintain_order=True)
    ],
    schema=file_schema(SM, "sm.series"),
)
"""One ``sm.series`` row per seeded series: what the ``routed`` check reads."""
SAE_LABELS: Final[Mapping[str, pl.DataFrame]] = {
    "sm.state": pl.DataFrame(
        [
            ("00", "All States"), ("06", "California"), ("11", "District of Columbia"),
            ("36", "New York"), ("48", "Texas"), ("53", "Washington"), ("72", "Puerto Rico"),
            ("99", "All Metropolitan Statistical Areas"),
        ],
        schema=file_schema(SM, "sm.state"),
        orient="row",
    ),
    "sm.area": pl.DataFrame(
        [
            ("00000", "Statewide"), ("19100", "Dallas-Fort Worth-Arlington, TX"),
            ("35614", "New York-Jersey City-White Plains, NY-NJ"), ("45104", "Tacoma-Lakewood, WA"),
            ("93561", "New York City, NY"), ("99999", "All Metropolitan Statistical Areas"),
        ],
        schema=file_schema(SM, "sm.area"),
        orient="row",
    ),
    "sm.industry": pl.DataFrame(
        [
            ("00000000", "Total Nonfarm"), ("05000000", "Total Private"),
            ("31000000", "Durable Goods"), ("70722511", "Full-Service Restaurants"),
            ("90940000", "Total State and Local Government"),
        ],
        schema=file_schema(SM, "sm.industry"),
        orient="row",
    ),
    "sm.supersector": pl.DataFrame(
        [
            ("00", "Total Nonfarm"), ("05", "Total Private"), ("30", "Manufacturing"),
            ("70", "Leisure and Hospitality"), ("90", "Government"),
        ],
        schema=file_schema(SM, "sm.supersector"),
        orient="row",
    ),
}  # fmt: skip
"""The SAE label tables the build joins, with the real names of the seeded codes."""
RAW: Final[Mapping[str, pl.DataFrame]] = {
    name: stamp(
        df.lazy(), effective_date=effective_date(name, AS_AT), as_at=AS_AT, sourced_at=SOURCED
    ).collect()
    for name, df in (
        {name: pl.DataFrame(schema=file_schema(OE, name)) for name in OE.defaults}
        | {
            "oe.series": SERIES,
            "oe.data.1.AllData": DATA,
            "oe.industry": INDUSTRY,
            "oe.sector": SECTOR,
            "oe.occupation": OCCUPATION,
            "oe.area": AREA,
        }
        | {
            name: pl.DataFrame(
                [dict.fromkeys(oews.file_schema(name).names()) | row for row in rows],
                schema=oews.file_schema(name),
            )
            for year, rows in WORKBOOKS.items()
            for name in [f"oe.oesm{year % 100}all"]
        }
        | {name: pl.DataFrame(schema=file_schema(CE, name)) for name in CE.defaults}
        | {
            "ce.data.0.AllCESSeries": CES_DATA,
            "ce.industry": CES_INDUSTRY,
            "ce.supersector": CES_SUPERSECTOR,
        }
        | {name: pl.DataFrame(schema=file_schema(SM, name)) for name in SM.defaults}
        | {"sm.data.1.AllData": SAE_DATA, "sm.series": SAE_SERIES, **SAE_LABELS}
    ).items()
}
"""Every raw OEWS, CES and SAE table of the seeded lake, keyed by its real file name and stamped
as the sink stamps it (``dd_effective_date`` from the production ``effective_date`` of that name,
then ``AS_AT`` and ``SOURCED``): the ``time.series`` files (those nothing here fills are empty,
with their exact schema) and one all-data workbook per year of ``WORKBOOKS``."""


class NoPyarrow(importlib.abc.MetaPathFinder):
    """Makes ``import pyarrow`` fail, as on a production install (dd-clean doesn't depend on it;
    the dev group drags it in through harlequin).
    """

    @override
    def find_spec(
        self, fullname: str, path: Sequence[str] | None, target: ModuleType | None = None
    ) -> ModuleSpec | None:
        if fullname.partition(".")[0] == "pyarrow":
            raise ModuleNotFoundError(f"No module named {fullname!r} (blocked in tests)")
        return None


@pytest.fixture(autouse=True)
def no_pyarrow(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every test runs without pyarrow, so reads are tested on the Arrow C stream path only."""
    for mod in [m for m in sys.modules if m.partition(".")[0] == "pyarrow"]:
        monkeypatch.delitem(sys.modules, mod)
    monkeypatch.setattr(sys, "meta_path", [NoPyarrow(), *sys.meta_path])


@pytest.fixture
def logs() -> Iterator[list[str]]:
    """Every loguru message emitted during the test (the default sink is invisible to capsys)."""
    lines: list[str] = []
    sink: int = logger.add(lambda m: lines.append(str(m).rstrip("\n")), format="{message}")
    yield lines
    logger.remove(sink)


@pytest.fixture(scope="session")
def template(database: Callable[[str], AbstractContextManager[str]]) -> Iterator[str]:
    """The database holding ``hatched``'s catalog, which each test's ``catalog`` copies."""
    with database("template1") as name:
        yield name


@pytest.fixture(scope="session")
def hatched(tmp_path_factory: pytest.TempPathFactory, template: str) -> Path:
    """The seeded lake's ``duckdata`` directory, hatched and filled from ``RAW`` once a session."""
    root: Path = tmp_path_factory.mktemp("hatched")
    (root / "duckdata").mkdir()
    migrations: list[Path] = sorted(
        INCUBATOR.glob("V*__*.sql"), key=lambda p: int(p.name[1:].partition("__")[0])
    )
    with pytest.MonkeyPatch.context() as m:
        m.chdir(root)
        m.setenv("PGDATABASE", template)
        with duckdb.connect() as con:
            for migration in [INCUBATOR / "egg.sql", *migrations]:
                con.execute(migration.read_text(encoding="utf-8"))
            for name, df in RAW.items():
                con.register("src", df.lazy().collect_batches(lazy=True))
                con.execute(f"create or replace table {bls_table(name)} as from src")
                con.unregister("src")
    return root / "duckdata"


@pytest.fixture
def lake(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, hatched: Path, catalog: str) -> Execute:
    """A copy of the seeded lake in ``tmp_path``, chdir'd into so ``duckdata.LAKE`` resolves to
    it. ``lake(sql)`` runs one statement on it through ``open_lake("write")`` (UTC session).
    """
    shutil.copytree(hatched, tmp_path / "duckdata")
    monkeypatch.chdir(tmp_path)

    def _execute(sql: str) -> None:
        with open_lake("write") as con:
            con.execute(sql)

    return _execute


@pytest.fixture
def raw() -> Mapping[str, pl.DataFrame]:
    """``RAW``: what each raw table of the ``lake`` fixture holds, the three lineage columns
    included."""
    return RAW
