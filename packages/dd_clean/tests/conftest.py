"""Shared fixtures: no pyarrow, a log sink, and a real seeded lake.

``raw_lake`` is a clone of the session's migrated repo lake (the root conftest's ``hatched``) whose
raw tables are written once a session as ``dd_scrape`` writes them (at its ``bls_table`` path under
``lake.raw.bls.<dataset>``, stamped by its ``stamp`` with its ``effective_date``; FRED's into the
tables V16 declares, with the lineage its landing stamps), so ``dd_clean`` reads the real catalog,
dtypes and lineage; only the rows are small. A test that writes gets its own clone (``lake``); one
that only reads uses ``raw_lake`` itself (``read_lake``). ``session_built`` is ``raw_lake`` with
every default build run on it once a session: a test of what a build writes reads it
(``read_built``), one that breaks raw under written tables clones it (``built_lake``). A module
whose tests can share one writable lake, each resetting what it depends on, asks for
``shared_lake``.
"""

import contextlib
import importlib.abc
import io
import sys
from collections.abc import Callable, Iterator, Mapping, Sequence
from datetime import UTC, date, datetime
from importlib.machinery import ModuleSpec
from pathlib import Path
from types import ModuleType
from typing import Final, Literal, override

import polars as pl
import pytest
from loguru import logger

from dd_clean import cli
from dd_scrape.bls import CE, OE, SM, bls_table, effective_date, file_schema, oews, stamp
from dd_scrape.ffiec import hmda
from dd_scrape.fred import catalog, series
from duckdata import AS_AT_DATE, EFFECTIVE_DATE, SOURCED_AT, open_lake, table

type Execute = Callable[[str], None]
"""The ``lake`` fixture: ``lake(sql)`` runs one statement with the lake attached writable as
``lake``."""
SOURCED: Final = datetime(2026, 11, 7, 16, 51, 5, tzinfo=UTC)
"""Every seeded row's ``dd_sourced_at``: the start of the run that downloaded it."""
AS_AT: Final = datetime(2026, 5, 15, 14, 0, 0, tzinfo=UTC)
"""Every seeded row's ``dd_as_at_date``: the ``Last-Modified`` of the file that delivered it."""


TIME_SERIES: Final[tuple[tuple[str, str, str, str, str, float | None, str | None], ...]] = (
    # areatype, area, industry, occupation, datatype, value, footnote: May 2025, A01
    ("N", "0000000", "000000", "000000", "01", 155495730.0, None),
    ("N", "0000000", "000000", "291211", "13", None, "5"),  # top-coded
    ("N", "0000000", "11--12", "000000", "01", 418040.0, None),  # a one-sector range
    ("N", "0000000", "31--34", "151252", "08", 61.04, None),  # a three-sector range
    ("N", "0000000", "99-100", "000000", "01", 2181830.0, None),  # its end has three digits
    ("N", "0000000", "3250A1", "000000", "01", 556340.0, None),  # a NAICS aggregate
    ("N", "0000000", "999101", "000000", "01", 2775480.0, None),  # all industries, federal
    ("N", "0000000", "611002", "000000", "01", 2640550.0, None),  # 611, state-owned
    ("S", "0600000", "000000", "151252", "16", None, "8"),  # not released
    ("M", "0010180", "000000", "000000", "17", 1.0, None),  # a metro
    ("M", "3900002", "000000", "291211", "04", None, "4"),  # a nonmetro area; paid hourly only
)
"""The ``time.series`` release: one series of every kind the ``oews.series`` decode has a rule
for, with the value and footnote BLS published (4, 5 and 8 are why a value is null)."""
TIME_SERIES_LABELS: Final[Mapping[str, pl.DataFrame]] = {
    "oe.area": pl.DataFrame(
        [
            ("00", "0000000", "N", "National"), ("06", "0600000", "S", "California"),
            ("48", "0010180", "M", "Abilene, TX"), ("39", "3900002", "M", "Ohio nonmetro"),
        ],
        schema=file_schema(OE, "oe.area"),
        orient="row",
    ),
    "oe.industry": pl.DataFrame(
        [
            (code, name, 0, True, n)
            for n, (code, name) in enumerate(
                [
                    ("000000", "Cross-industry"), ("11--12", "Sector 11"),
                    ("31--34", "Sectors 31-33"), ("99-100", "Sector 99"), ("3250A1", "Chemicals"),
                    ("999101", "Federal"), ("611002", "Education, state"),
                ]
            )
        ],
        schema=file_schema(OE, "oe.industry"),
        orient="row",
    ),
    "oe.occupation": pl.DataFrame(
        [
            (code, name, "", 0, True, n)
            for n, (code, name) in enumerate(
                [
                    ("000000", "All Occupations"), ("151252", "Software Developers"),
                    ("291211", "Anesthesiologists"),
                ]
            )
        ],
        schema=file_schema(OE, "oe.occupation"),
        orient="row",
    ),
}  # fmt: skip
"""The label tables of ``TIME_SERIES``."""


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
            "oe.series": pl.DataFrame(
                [
                    # footnote 1 is the series' own, not its value's
                    (
                        f"OEU{a}{area}{i}{o}{d}",
                        "U",
                        a,
                        i,
                        o,
                        d,
                        area[:2],
                        area,
                        "00",
                        "a title",
                        "1",
                        2025,
                        "A01",
                        2025,
                        "A01",
                    )
                    for a, area, i, o, d, *_ in TIME_SERIES
                ],
                schema=file_schema(OE, "oe.series"),
                orient="row",
            ),
            "oe.data.1.AllData": pl.DataFrame(
                [
                    (f"OEU{a}{area}{i}{o}{d}", 2025, "A01", value, footnote)
                    for a, area, i, o, d, value, footnote in TIME_SERIES
                ],
                schema=file_schema(OE, "oe.data.1.AllData"),
                orient="row",
            ),
            **TIME_SERIES_LABELS,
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
        | {"ce.data.0.AllCESSeries": CES_DATA, "ce.industry": CES_INDUSTRY}
        | {name: pl.DataFrame(schema=file_schema(SM, name)) for name in SM.defaults}
        | {"sm.data.1.AllData": SAE_DATA, "sm.series": SAE_SERIES, **SAE_LABELS}
    ).items()
}
"""Every raw OEWS, CES and SAE table of the seeded lake, keyed by its real file name and stamped
as the sink stamps it (``dd_effective_date`` from the production ``effective_date`` of that name,
then ``AS_AT`` and ``SOURCED``): the ``time.series`` files (those nothing here fills are empty,
with their exact schema) and one all-data workbook per year of ``WORKBOOKS``."""


FRED_RUNS: Final = (SOURCED, datetime(2026, 12, 5, 12, 0, 0, tzinfo=UTC))
"""The ``dd_sourced_at`` of the two seeded FRED series runs."""
_FRED_LANDED: Final = (
    datetime(2026, 11, 7, 16, 51, 30, tzinfo=UTC),
    datetime(2026, 12, 5, 12, 0, 40, tzinfo=UTC),
)
"""FRED's ``Last-Modified`` of each run's responses about the series ALFRED holds: generated on
request, so after the run began."""
SP500_MODIFIED: Final = (
    datetime(2026, 11, 6, 21, 5, 0, tzinfo=UTC),
    datetime(2026, 12, 4, 23, 1, 33, tzinfo=UTC),
)
"""FRED's ``Last-Modified`` of each run's SP500 response: when the index last changed, before the
run."""


def _observation(
    series_id: str, vintage: str | None, day: str, value: str, run: int
) -> tuple[str, str | None, str, str, date, datetime, datetime]:
    """A row of ``raw.fred.series.observations`` as landed by seeded run ``run`` (0 or 1)."""
    landed: datetime = (SP500_MODIFIED if vintage is None else _FRED_LANDED)[run]
    return (series_id, vintage, day, value, date.fromisoformat(day), landed, FRED_RUNS[run])


def _version(
    series_id: str,
    vintages: tuple[str, str] | None,
    frequency: tuple[str, str],
    units: str,
    adjustment: tuple[str, str],
    *,
    notes: str | None = None,
) -> tuple[
    str, str | None, str | None, str, str, str, str, str, str, str, str, str, str, int, str | None,
    date, datetime, datetime,
]:  # fmt: skip
    """A row of ``raw.fred.series.series`` (one metadata version) as landed by the second run."""
    start, end = vintages or (None, None)
    return (
        series_id, start, end, f"{series_id}: a title", "1776-07-04", "2026-12-04",
        *frequency, units, units, *adjustment, "2026-12-04 07:48:03-06", 50, notes,
        _FRED_LANDED[1].date(), _FRED_LANDED[1], FRED_RUNS[1],
    )  # fmt: skip


def _release(
    series_id: str,
    vintages: tuple[str, str] | None,
    release: tuple[int, str],
    link: str | None,
    notes: str | None = None,
) -> tuple[
    str, int, str | None, str | None, str, bool, str | None, str | None, date, datetime, datetime
]:
    """A row of ``raw.fred.series.release`` (the series' release over ``vintages``) as landed by
    the second run."""
    start, end = vintages or (None, None)
    return (
        series_id, release[0], start, end, release[1], True, link, notes,
        _FRED_LANDED[1].date(), _FRED_LANDED[1], FRED_RUNS[1],
    )  # fmt: skip


def _tags(
    series_id: str, licence: str, frequency: str
) -> list[tuple[str, str, str, str | None, str, int, date, datetime, datetime]]:
    """The ``raw.fred.series.tags`` rows of a series as landed by the second run: its licence
    (``cc``) and its frequency."""
    return [
        (series_id, name, group, None, "2012-02-27 10:18:19-06", 90,
         _FRED_LANDED[1].date(), _FRED_LANDED[1], FRED_RUNS[1])
        for group, name in (("cc", licence), ("freq", frequency))
    ]  # fmt: skip


_H15: Final = (18, "H.15 Selected Interest Rates")
_PUBLIC: Final = "public domain: citation requested"


RAW_FRED: Final[Mapping[series.Table, pl.DataFrame]] = {
    "observations": pl.DataFrame(
        [
            _observation("DFEDTARU", "2008-12-17", "2008-12-16", "0.25", 0),  # before its version
            _observation("DFEDTARU", "2026-12-02", "2026-12-01", "4.00", 1),
            _observation("FYFSD", "2026-10-09", "2026-09-30", "-1775000", 1),  # fiscal year end
            _observation("GDP", "2026-07-30", "2026-04-01", "30000.1", 0),  # the first vintage
            _observation("GDP", "2026-10-30", "2026-07-01", "30500.2", 0),  # CDT
            _observation("GDP", "2026-11-25", "2026-07-01", "30510.3", 1),  # CST
            _observation("ICSA", "2026-12-03", "2026-11-28", "216000", 1),  # week ending Saturday
            _observation("IORB", "2026-12-02", "2026-12-03", "4.15", 1),  # set the day before
            _observation("PAYEMS", "2026-09-05", "2026-08-01", "159400", 0),
            _observation("PAYEMS", "2026-10-03", "2026-09-01", "159500", 0),
            _observation("PAYEMS", "2026-10-03", "2026-09-01", "159520", 1),  # same vintage
            _observation("PAYEMS", "2026-11-07", "2026-09-01", "159550", 1),  # revised
            _observation("PAYEMS", "2026-12-05", "2026-09-01", ".", 1),  # withdrawn
            _observation("REITMIQ027S", "2025-12-11", "2025-07-01", "41000", 1),  # "Quarterly"
            _observation("REITMIQ027S", "2026-03-12", "2025-10-01", "42000", 1),  # End of Period
            _observation("SP500", None, "2026-11-06", "6700.1", 0),  # no vintage: Last-Modified
            _observation("SP500", None, "2026-11-06", "6700.5", 1),
        ],
        schema=series.COLUMNS["observations"],
        orient="row",
    ),
    "series": pl.DataFrame(
        [
            _version("DFEDTARU", ("2012-01-01", series.LAST), ("Daily", "D"), "Percent",
                     ("Not Seasonally Adjusted", "NSA"), notes="The target.\n\nSee the FOMC."),
            _version("FYFSD", ("2026-01-01", series.LAST), ("Annual, Fiscal Year", "A"),
                     "Millions of Dollars", ("Not Seasonally Adjusted", "NSA")),
            _version("GDP", ("2026-01-01", series.LAST), ("Quarterly", "Q"), "Billions of Dollars",
                     ("Seasonally Adjusted Annual Rate", "SAAR")),
            _version("ICSA", ("2020-01-01", series.LAST), ("Weekly, Ending Saturday", "W"),
                     "Number", ("Seasonally Adjusted", "SA")),
            _version("IORB", ("2021-07-29", series.LAST), ("Daily, 7-Day", "D"), "Percent",
                     ("Not Seasonally Adjusted", "NSA")),
            _version("PAYEMS", ("2026-09-10", "2026-10-31"), ("Monthly", "M"),
                     "Thousands of Persons", ("Seasonally Adjusted", "SA"), notes="Payroll notes."),
            _version("PAYEMS", ("2026-11-01", series.LAST), ("Monthly", "M"),
                     "Thousands of Jobs", ("Seasonally Adjusted", "SA"), notes="Payroll notes."),
            _version("REITMIQ027S", ("2020-09-21", "2026-01-08"), ("Quarterly", "Q"),
                     "Millions of Dollars", ("Not Seasonally Adjusted", "NSA"), notes="Z.1 notes."),
            _version("REITMIQ027S", ("2026-01-09", series.LAST), ("Quarterly, End of Period", "Q"),
                     "Millions of Dollars", ("Not Seasonally Adjusted", "NSA"),
                     notes="Z.1 notes, relabelled."),
            _version("SP500", None, ("Daily, Close", "D"), "Index",
                     ("Not Seasonally Adjusted", "NSA"), notes="Copyright S&P."),
        ],
        schema=series.COLUMNS["series"],
        orient="row",
    ),
    "release": pl.DataFrame(
        [
            _release("DFEDTARU", ("2012-01-01", series.LAST), _H15, "http://fed.gov/h15/"),
            _release("FYFSD", ("2026-01-01", series.LAST), (86, "Monthly Treasury Statement"),
                     "http://treasury.gov/mts/"),
            # one release, renamed: two rows, contiguous
            _release("GDP", ("2026-01-01", "2026-06-30"), (53, "Gross Domestic Product"),
                     "http://bea.gov/gdp/", "GDP notes."),
            _release("GDP", ("2026-07-01", series.LAST), (53, "GDP and Personal Income"),
                     "http://bea.gov/gdp/", "GDP notes."),
            _release("ICSA", ("2020-01-01", series.LAST),
                     (180, "Unemployment Insurance Weekly Claims Report"), "http://dol.gov/ui/"),
            _release("IORB", ("2021-07-29", series.LAST), _H15, "http://fed.gov/h15/"),
            _release("PAYEMS", ("2026-09-10", series.LAST), (50, "Employment Situation"),
                     "http://bls.gov/ces/"),
            _release("REITMIQ027S", ("2020-09-21", series.LAST),
                     (52, "Z.1 Financial Accounts of the United States"), "http://fed.gov/z1/"),
            # no realtime, as its metadata; an empty notes, which reads null
            _release("SP500", None, (321, "S&P Market Indices"), "http://spglobal.com/", ""),
        ],
        schema=series.COLUMNS["release"],
        orient="row",
    ),
    "tags": pl.DataFrame(
        [
            *_tags("DFEDTARU", _PUBLIC, "daily"),
            *_tags("FYFSD", _PUBLIC, "annual"),
            *_tags("GDP", _PUBLIC, "quarterly"),
            *_tags("ICSA", _PUBLIC, "weekly"),
            *_tags("IORB", _PUBLIC, "daily"),
            *_tags("PAYEMS", _PUBLIC, "monthly"),
            *_tags("REITMIQ027S", _PUBLIC, "quarterly"),
            *_tags("SP500", "copyrighted: pre-approval required", "daily"),
        ],
        schema=series.COLUMNS["tags"],
        orient="row",
    ),
}  # fmt: skip
"""``raw.fred.series``'s observations and metadata versions, one real quirk each: PAYEMS' value
changed under one vintage between the two runs, revised, then withdrawn (``.``) and rebased
between its two versions (its first vintage is older than its first version); GDP's vintages
either side of the end of daylight saving time; a fiscal year dated its last day (FYFSD, September
30); a week dated its ending Saturday (ICSA); a series whose versions differ only in their
``frequency`` text, as FRED relabelled Z.1's on 2026-01-09 (REITMIQ027S); a rate
published the day before it applies (IORB); DFEDTARU's vintage older than its one version; and
SP500, which ALFRED does not hold, pulled twice with a changed value. Their releases and tags,
for the ``series._`` tables: PAYEMS' notes unchanged across its two versions, REITMIQ027S'
changed, SP500's release with no realtime and an empty notes, GDP's release renamed; one licence
and one frequency tag each."""
type _Cell = str | int | bool | date | datetime | None
_CATALOG_CRAWL: Final = datetime(2026, 12, 1, 19, 12, 0, tzinfo=UTC)
"""The ``dd_sourced_at`` of the seeded catalog crawl, before the second series run."""
_LISTED: Final[Mapping[str, _Cell]] = {
    "realtime_start": "2026-12-01", "realtime_end": "2026-12-01", "press_release": True,
    "observation_start": "1776-07-04", "observation_end": "2026-11-30", "frequency": "Monthly",
    "frequency_short": "M", "units": "Units", "units_short": "Units",
    "seasonal_adjustment": "Not Seasonally Adjusted", "seasonal_adjustment_short": "NSA",
    "last_updated": "2026-11-30 07:48:03-06", "popularity": 50, "group_popularity": 50,
    EFFECTIVE_DATE: _CATALOG_CRAWL.date(), AS_AT_DATE: _CATALOG_CRAWL, SOURCED_AT: _CATALOG_CRAWL,
}  # fmt: skip
"""A catalog item's fields the crawl lands that no FRED build reads: one value for all."""


def _catalog(name: catalog.Table, rows: Sequence[Mapping[str, _Cell]]) -> pl.DataFrame:
    """``rows`` of ``raw.fred.catalog.<name>`` as the crawl lands them: a field not given is
    ``_LISTED``'s, or null."""
    columns: pl.Schema = catalog.SWEEPS[name].columns
    return pl.DataFrame(
        [{c: row.get(c, _LISTED.get(c)) for c in columns} for row in rows], schema=columns
    )


_SERIES_RELEASES: Final[Mapping[str, int]] = {
    "DFEDTARU": 18, "FYFSD": 86, "GDP": 53, "ICSA": 180, "IORB": 18, "PAYEMS": 50,
    "REITMIQ027S": 52, "SP500": 321,
}  # fmt: skip
"""Each seeded series' current release."""
_SERIES_CATEGORIES: Final[Mapping[str, tuple[int, ...]]] = {
    "DFEDTARU": (22,), "FYFSD": (32992,), "GDP": (106, 32992), "ICSA": (10,), "IORB": (118,),
    "PAYEMS": (10,), "REITMIQ027S": (32992,), "SP500": (32255,),
}  # fmt: skip
"""The categories FRED files each seeded series in: GDP in two, IORB under a third level."""
RAW_FRED_CATALOG: Final[Mapping[catalog.Table, pl.DataFrame]] = {
    "releases": _catalog("releases", []),
    "sources": _catalog(
        "sources",
        [
            {"id": 1, "name": "Board of Governors of the Federal Reserve System (US)",
             "link": "http://www.federalreserve.gov/"},
            {"id": 18, "name": "U.S. Bureau of Economic Analysis", "link": "http://www.bea.gov/"},
            {"id": 19, "name": "U.S. Department of the Treasury. Fiscal Service",
             "link": "http://www.fiscal.treasury.gov/"},
            {"id": 21, "name": "U.S. Employment and Training Administration",
             "link": "http://www.doleta.gov/"},
            {"id": 22, "name": "U.S. Bureau of Labor Statistics", "link": "http://www.bls.gov/"},
            # a source FRED gives no link for
            {"id": 57, "name": "S&P Dow Jones Indices LLC", "notes": "Index data."},
        ],
    ),
    "source_releases": _catalog(
        "source_releases",
        [
            {"source_id": source, "id": release, "name": f"release {release}"}
            for source, release in ((1, 18), (1, 52), (18, 52), (18, 53), (19, 86), (21, 180),
                                    (22, 50), (57, 321))
        ],  # Z.1 (52) has two sources
    ),
    "release_series": _catalog(
        "release_series",
        [
            # a release's group popularity, not the series' own (50)
            {"release_id": release, "id": series_id, "title": f"{series_id}: a title",
             "group_popularity": 60 + n}
            for n, (series_id, release) in enumerate(_SERIES_RELEASES.items())
        ],
    ),
    "category_children": _catalog(
        "category_children",
        [
            {"category_id": parent, "id": category, "name": name, "parent_id": parent}
            for category, name, parent in (
                (32991, "Money, Banking, & Finance", 0), (22, "Interest Rates", 32991),
                (32255, "Stock Market Indexes", 32991),
                (10, "Population, Employment, & Labor Markets", 0),
                (32992, "National Accounts", 0), (106, "GDP/GNP", 32992),
                (118, "Policy Rates", 22),
            )
        ],
    ),
    "category_series": _catalog(
        "category_series",
        [
            {"category_id": category, "id": series_id, "title": f"{series_id}: a title"}
            for series_id, categories in _SERIES_CATEGORIES.items()
            for category in categories
        ],
    ),
}  # fmt: skip
"""``raw.fred.catalog`` as one crawl lands it, the rows the ``series._`` tables read: each seeded
series' release with its group popularity, the release's sources (one without a link), and the
categories the series are filed in under a tree three levels deep."""


_HMDA_LOADED: Final[Mapping[str, datetime]] = {
    "hmda.snapshot_2018_lar": datetime(2025, 11, 21, 18, 20, 4, tzinfo=UTC),
    "hmda.snapshot_2018_ts": datetime(2025, 11, 21, 18, 19, 58, tzinfo=UTC),
    "hmda.snapshot_2024_lar": datetime(2025, 8, 14, 15, 2, 11, tzinfo=UTC),
    "hmda.snapshot_2024_ts": datetime(2025, 8, 14, 15, 2, 7, tzinfo=UTC),
    "hmda.dynamic_2024_lar": datetime(2026, 11, 30, 6, 0, 0, tzinfo=UTC),
    "hmda.dynamic_2024_ts": datetime(2026, 11, 30, 6, 0, 0, tzinfo=UTC),
}
"""Each seeded HMDA file -> its ``dd_as_at_date``, the zip's ``Last-Modified``: one per file."""
LEI: Final = ("5493001KJTIIGC8Y1R12", "254900ZZTOP0000BANK1", "B4TYDEB6GKMZO031MB27")
"""The seeded filers: a large lender, a partially exempt bank, a filer of 2018 only."""
_APPLICANT_ALONE: Final[Mapping[str, str]] = {
    "applicant_ethnicity_1": "2", "applicant_ethnicity_observed": "2",
    "applicant_race_1": "5", "applicant_race_observed": "2",
    "applicant_sex": "1", "applicant_sex_observed": "2",
    "applicant_age": "35-44", "applicant_age_above_62": "No", "applicant_credit_score_type": "1",
    "co_applicant_ethnicity_1": "5", "co_applicant_ethnicity_observed": "4",
    "co_applicant_race_1": "8", "co_applicant_race_observed": "4",
    "co_applicant_sex": "5", "co_applicant_sex_observed": "4",
    "co_applicant_age": "9999", "co_applicant_age_above_62": "NA",
    "co_applicant_credit_score_type": "10",
}  # fmt: skip
"""One applicant, no co-applicant: the co-applicant fields all say there is none."""
_NOT_APPLICABLE_PEOPLE: Final[Mapping[str, str]] = {
    f"{p}_{f}": v
    for p in ("applicant", "co_applicant")
    for f, v in (
        ("ethnicity_1", "4"), ("ethnicity_observed", "3"), ("race_1", "7"),
        ("race_observed", "3"), ("sex", "4"), ("sex_observed", "3"), ("age", "8888"),
        ("age_above_62", "NA"), ("credit_score_type", "9"),
    )
}  # fmt: skip
"""A purchased loan's people: every field not applicable, the co-applicant's too."""
_ORIGINATION: Final[Mapping[str, str]] = {
    "lei": LEI[0], "derived_msa_md": "41860", "state_code": "CA", "county_code": "06001",
    "census_tract": "06001400100", "conforming_loan_limit": "C",
    "derived_loan_product_type": "Conventional:First Lien",
    "derived_dwelling_category": "Single Family (1-4 Units):Site-Built",
    "derived_ethnicity": "Not Hispanic or Latino", "derived_race": "White", "derived_sex": "Male",
    "action_taken": "1", "purchaser_type": "1", "preapproval": "2", "loan_type": "1",
    "loan_purpose": "1", "lien_status": "1", "reverse_mortgage": "2",
    "open_end_line_of_credit": "2", "business_or_commercial_purpose": "2",
    "loan_amount": "305000.0", "combined_loan_to_value_ratio": "80.0", "interest_rate": "6.875",
    "rate_spread": "0.412", "hoepa_status": "2", "total_loan_costs": "4500.5",
    "total_points_and_fees": "NA", "origination_charges": "1200.0", "discount_points": "",
    "lender_credits": "", "loan_term": "360", "prepayment_penalty_term": "NA",
    "intro_rate_period": "NA", "negative_amortization": "2", "interest_only_payment": "2",
    "balloon_payment": "2", "other_nonamortizing_features": "2", "property_value": "405000",
    "construction_method": "1", "occupancy_type": "1",
    "manufactured_home_secured_property_type": "3",
    "manufactured_home_land_property_interest": "5", "total_units": "1",
    "multifamily_affordable_units": "NA", "income": "120", "debt_to_income_ratio": "36",
    **_APPLICANT_ALONE,
    "submission_of_application": "1", "initially_payable_to_institution": "1",
    "aus_1": "1", "denial_reason_1": "10",
    "tract_population": "4512", "tract_minority_population_percent": "35.12345678901",
    "ffiec_msa_md_median_family_income": "149600", "tract_to_msa_income_percentage": "112",
    "tract_owner_occupied_units": "1200", "tract_one_to_four_family_homes": "1500",
    "tract_median_age_of_housing_units": "45",
}  # fmt: skip
"""A plain origination of 2024: one applicant, every number reported. Every slot not given is
``''``."""
_DENIAL: Final[Mapping[str, str]] = {
    "action_taken": "3", "purchaser_type": "0", "interest_rate": "NA", "rate_spread": "NA",
    "hoepa_status": "3", "total_loan_costs": "NA", "origination_charges": "NA",
    "discount_points": "NA", "lender_credits": "NA", "loan_term": "360",
    "denial_reason_1": "1", "denial_reason_2": "3", "denial_reason_3": "4",
}  # fmt: skip
"""What a denied application changes on ``_ORIGINATION``: no price, no fee, three reasons."""
_TRACT_FIELDS: Final = (
    "tract_population", "tract_minority_population_percent", "tract_to_msa_income_percentage",
    "tract_owner_occupied_units", "tract_one_to_four_family_homes",
    "tract_median_age_of_housing_units",
)  # fmt: skip
"""The six census values the CFPB appends to a record with a tract."""
_NEW_YORK: Final[Mapping[str, str]] = {
    "lei": LEI[2], "derived_msa_md": "35614", "state_code": "NY", "county_code": "36061",
    "ffiec_msa_md_median_family_income": "71300",
}  # fmt: skip
"""Where the 2018 filer lends: a Metropolitan Division, 2010 tracts."""
HMDA_LAR: Final[Mapping[str, tuple[tuple[str, Mapping[str, str]], ...]]] = {
    "hmda.snapshot_2024_lar": (
        ("plain", _ORIGINATION),
        ("duplicate", _ORIGINATION),  # an exact duplicate row is kept, with its own loan_id
        (
            "joint",  # two people, several selections each; numbers in every text form
            {
                **_ORIGINATION,
                "derived_ethnicity": "Joint",
                "derived_race": "Joint",
                "derived_sex": "Joint",
                "loan_amount": "1.45E5",
                "interest_rate": "0006.5",
                "rate_spread": "-1.0E-4",
                "combined_loan_to_value_ratio": "1.000000005E11",
                "lender_credits": "",
                "discount_points": "2000",
                "negative_amortization": "1",
                "aus_2": "2",
                "aus_3": "1",
                "applicant_race_1": "5",
                "applicant_race_2": "3",
                "co_applicant_ethnicity_1": "1",
                "co_applicant_ethnicity_2": "11",
                "co_applicant_ethnicity_observed": "1",
                "co_applicant_race_1": "22",
                "co_applicant_race_observed": "1",
                "co_applicant_sex": "2",
                "co_applicant_sex_observed": "1",
                "co_applicant_age": "25-34",
                "co_applicant_age_above_62": "No",
                "co_applicant_credit_score_type": "11",
                "census_tract": "06001400200",
                "tract_population": "3000",
                "tract_minority_population_percent": "50.0",
                "tract_to_msa_income_percentage": "98",
                "tract_owner_occupied_units": "0",
                "tract_one_to_four_family_homes": "800",
                "tract_median_age_of_housing_units": "6",
                "debt_to_income_ratio": "50%-60%",
            },
        ),
        (
            "purchased",  # sold on, so no fees reported; its people not applicable
            {
                **_ORIGINATION,
                **_NOT_APPLICABLE_PEOPLE,
                "action_taken": "6",
                "purchaser_type": "0",
                "derived_ethnicity": "Ethnicity Not Available",
                "derived_race": "Race Not Available",
                "derived_sex": "Sex Not Available",
                "rate_spread": "NA",
                "hoepa_status": "3",
                "total_loan_costs": "NA",
                "origination_charges": "NA",
                "discount_points": "NA",
                "lender_credits": "NA",
                "income": "NA",
                "debt_to_income_ratio": "NA",
                "combined_loan_to_value_ratio": "NA",
                "submission_of_application": "3",
                "initially_payable_to_institution": "3",
                "aus_1": "6",
                "other_nonamortizing_features": "1",
            },
        ),
        (
            "preapproval_denied",  # a preapproval request denied, three reasons, a gap in the slots
            {
                **_ORIGINATION,
                **_DENIAL,
                "denial_reason_2": "",
                "denial_reason_4": "3",
                "action_taken": "7",
                "preapproval": "1",
                "property_value": "NA",
                "combined_loan_to_value_ratio": "95.5",
                "debt_to_income_ratio": ">60%",
            },
        ),
        (
            "exempt",  # a partially exempt filer: every exemptable data point exempt
            {
                **_ORIGINATION,
                "lei": LEI[1],
                "purchaser_type": "3",
                "reverse_mortgage": "1111",
                "open_end_line_of_credit": "1111",
                "business_or_commercial_purpose": "1111",
                "combined_loan_to_value_ratio": "Exempt",
                "interest_rate": "Exempt",
                "rate_spread": "Exempt",
                "total_loan_costs": "Exempt",
                "total_points_and_fees": "Exempt",
                "origination_charges": "Exempt",
                "discount_points": "Exempt",
                "lender_credits": "Exempt",
                "loan_term": "Exempt",
                "prepayment_penalty_term": "Exempt",
                "intro_rate_period": "Exempt",
                "negative_amortization": "1111",
                "interest_only_payment": "1111",
                "balloon_payment": "1111",
                "other_nonamortizing_features": "1111",
                "property_value": "Exempt",
                "manufactured_home_secured_property_type": "1111",
                "manufactured_home_land_property_interest": "1111",
                "multifamily_affordable_units": "Exempt",
                "debt_to_income_ratio": "Exempt",
                "aus_1": "1111",
                "denial_reason_1": "1111",
                "applicant_credit_score_type": "1111",
                "co_applicant_credit_score_type": "1111",
                "submission_of_application": "1111",
                "initially_payable_to_institution": "1111",
            },
        ),
        (
            "co_applicant_disagrees",  # ethnicity and race say none, sex says a woman
            {
                **_ORIGINATION,
                "derived_sex": "Joint",
                "co_applicant_sex": "2",
                "co_applicant_sex_observed": "2",
                "co_applicant_credit_score_type": "12",
                # a typed sentinel kept as income, a whole-percent DTI, AUS code 7, a slot gap
                "income": "1111",
                "debt_to_income_ratio": "49",
                "aus_1": "7",
                "aus_3": "5",
                # a well-formed tract the publisher found no census record for
                "census_tract": "06001400900",
                "derived_msa_md": "99999",
                "ffiec_msa_md_median_family_income": "0",
                **dict.fromkeys(_TRACT_FIELDS, "0"),
            },
        ),
        (
            "strays",  # free-form-only selections, a stray co-applicant code, the units stray
            {
                **_ORIGINATION,
                "derived_ethnicity": "Free Form Text Only",
                "derived_race": "Free Form Text Only",
                "applicant_ethnicity_1": "",
                "applicant_race_1": "",
                "co_applicant_ethnicity_1": "8",
                "co_applicant_ethnicity_observed": "2",
                "total_units": "0",
                "derived_dwelling_category": "Single Family (1-4 Units):Site-Built",
                "income": "0",
                "interest_rate": "6.8754321",
                "prepayment_penalty_term": "0",  # filed, though the FIG asks for above 0
                # a Virgin Islands tract: every census field empty in the source
                "state_code": "VI",
                "county_code": "78010",
                "census_tract": "78010990000",
                "derived_msa_md": "99999",
                "ffiec_msa_md_median_family_income": "61300",
                **dict.fromkeys(_TRACT_FIELDS, "0"),
                "tract_median_age_of_housing_units": "-1",
            },
        ),
        (
            "overflow",  # a top-coded property value; every person code a different one
            {
                **_ORIGINATION,
                "property_value": "2147483647",
                **{
                    f"applicant_ethnicity_{i}": c
                    for i, c in enumerate(("1", "11", "12", "13", "14"), 1)
                },
                **{f"applicant_race_{i}": c for i, c in enumerate(("1", "2", "21", "23", "24"), 1)},
                "applicant_sex": "6",
                "applicant_age": "55-64",
                "applicant_age_above_62": "Yes",
                "applicant_credit_score_type": "2",
            },
        ),
        (
            "no_census_record",  # no location and no census record, as 2023-2025 file it
            {
                **_ORIGINATION,
                "state_code": "NA",
                "county_code": "na",
                "census_tract": "Na",
                "derived_msa_md": "99999",
                "ffiec_msa_md_median_family_income": "0",
                **dict.fromkeys(_TRACT_FIELDS, "0"),
            },
        ),
        (
            "island",  # a Guam tract: empty census fields zero-filled, outside any MSA
            {
                **_ORIGINATION,
                "state_code": "GU",
                "county_code": "66010",
                "census_tract": "66010950100",
                "derived_msa_md": "99999",
                "ffiec_msa_md_median_family_income": "61300",
                **dict.fromkeys(_TRACT_FIELDS, "0"),
                "tract_population": "1347",
                "tract_to_msa_income_percentage": "74",
                "tract_median_age_of_housing_units": "-1",
                # each fee in a state of its own
                "total_loan_costs": "0",
                "origination_charges": "NA",
                "discount_points": "Exempt",
                "lender_credits": "1.5E3",
                # an empty first slot before a selection; later race slots
                "applicant_ethnicity_1": "",
                "applicant_ethnicity_2": "2",
                **{
                    f"applicant_race_{i}": c for i, c in enumerate(("25", "26", "27", "4", "41"), 1)
                },
                "applicant_sex": "3",
                "applicant_age": ">74",
                "applicant_age_above_62": "Yes",
                "applicant_credit_score_type": "3",
            },
        ),
        (
            "multifamily",  # a business-purpose loan on 5-24 units, half affordable
            {
                **_ORIGINATION,
                "business_or_commercial_purpose": "1",
                "occupancy_type": "3",
                "total_units": "5-24",
                "multifamily_affordable_units": "50",
                "balloon_payment": "1",
                # a mainland tract without population
                "census_tract": "06001400400",
                **dict.fromkeys(_TRACT_FIELDS, "0"),
                "tract_to_msa_income_percentage": "87",
                "applicant_ethnicity_1": "3",
                "applicant_race_1": "6",
                "applicant_age": "<25",
                "applicant_credit_score_type": "4",
                "derived_dwelling_category": "Multifamily:Site-Built",
                "total_loan_costs": "NA",
                "origination_charges": "NA",
                "discount_points": "NA",
                "lender_credits": "NA",
                "debt_to_income_ratio": "NA",
                "income": "NA",
                "rate_spread": "NA",
                "loan_amount": "1205000",
                "property_value": "2505000",
            },
        ),
        (
            "line_of_credit",  # an open-end line: points-and-fees basis, a zero rate, an IO term
            {
                **_ORIGINATION,
                "open_end_line_of_credit": "1",
                "lien_status": "2",
                "derived_loan_product_type": "Conventional:Subordinate Lien",
                "purchaser_type": "0",
                "interest_rate": "0",
                "rate_spread": "NA",
                "total_loan_costs": "NA",
                "total_points_and_fees": "3500",
                "origination_charges": "NA",
                "discount_points": "NA",
                "lender_credits": "NA",
                "loan_term": "8888",
                "prepayment_penalty_term": "36",
                "intro_rate_period": "12",
                "interest_only_payment": "1",
                "aus_1": "6",
                "occupancy_type": "2",
                "total_units": "3",
                "census_tract": "06001400500",
                "tract_median_age_of_housing_units": "76",  # top coded only in 2011-2015
                **{f"applicant_race_{i}": c for i, c in enumerate(("42", "43", "44"), 1)},
                "applicant_age": "45-54",
                "applicant_credit_score_type": "5",
            },
        ),
        (
            "withdrawn",  # a withdrawn reverse mortgage with a negative income
            {
                **_ORIGINATION,
                **_DENIAL,
                "action_taken": "4",
                "reverse_mortgage": "1",
                "loan_type": "2",
                "derived_loan_product_type": "FHA:First Lien",
                "denial_reason_1": "10",
                "denial_reason_2": "",
                "denial_reason_3": "",
                "loan_term": "NA",
                "income": "-5",
                "manufactured_home_secured_property_type": "2",
                "manufactured_home_land_property_interest": "3",
                "construction_method": "2",
                "derived_dwelling_category": "Single Family (1-4 Units):Manufactured",
                # 2016-2020: a 0 age with population is built 1939 or earlier, or unavailable
                "census_tract": "06001400300",
                "tract_population": "2500",
                "tract_median_age_of_housing_units": "0",
                "applicant_age": "65-74",
                "applicant_age_above_62": "Yes",
                "applicant_credit_score_type": "6",
            },
        ),
    ),
    "hmda.snapshot_2018_lar": (
        (
            "strays_2018",  # the applicant strays of the early years
            {
                **_ORIGINATION,
                **_NEW_YORK,
                "applicant_ethnicity_1": "5",
                "applicant_race_1": "-1",
                "applicant_age": "9999",
                "applicant_age_above_62": "NA",
                "census_tract": "36061000100",
                "tract_median_age_of_housing_units": "76",
            },
        ),
        (
            "unavailable_2018",  # the 2011-2015 ACS's unavailable housing age
            {
                **_ORIGINATION,
                **_NEW_YORK,
                "census_tract": "36061000200",
                "tract_median_age_of_housing_units": "0",
                "tract_population": "2000",
                "loan_amount": "2147483647",  # the publisher's overflow, to 2020
            },
        ),
        (
            "no_tract_2018",  # no tract and no census record, as 2018 files it; an overflow
            {
                **_ORIGINATION,
                **_NEW_YORK,
                "census_tract": "",
                "derived_msa_md": "0",
                "ffiec_msa_md_median_family_income": "0",
                **dict.fromkeys(_TRACT_FIELDS, "0"),
                "loan_amount": "-1396245000",
            },
        ),
        (
            "young_tract_2018",  # 6 years is a reported age in the 2011-2015 ACS
            {
                **_ORIGINATION,
                **_NEW_YORK,
                "census_tract": "36061000300",
                "tract_median_age_of_housing_units": "6",
            },
        ),
    ),
    "hmda.dynamic_2024_lar": (("placeholder", {**_ORIGINATION, "lei": "", "action_taken": "-1"}),),
}
"""Each seeded LAR file -> its rows, named for the quirk each carries, in file (and so
``rowid``) order. Every LAR column a row does not give is ``''``."""
HMDA_TS: Final[Mapping[str, tuple[tuple[str, ...], ...]]] = {
    # lei, tax_id, agency_code, respondent_name, state, city, zip, lar_count
    "hmda.snapshot_2024_ts": (
        (LEI[0], "94-1234567", "9", "Big Mortgage Co", "CA", "San Francisco", "94105-1804", "12"),
        (LEI[1], "99-9999999", "3", "Small Town Bank", "IA", "Ames", "50010", "1"),
        # filers with no LAR row this year; an all-zero ZIP is no ZIP
        ("549300ABCDEFGHIJ0K99", "12-3456789", "5", "Credit Union", "ME", "Bangor", "04401", "3"),
        (
            "549300FEDMEMBERBANK2",
            "31-7654321",
            "2",
            "Member Bank",
            "WV",
            "Charles Town",
            "00000",
            "25",
        ),
    ),
    "hmda.snapshot_2018_ts": (
        # lowercase in raw; its ZIP lost the leading zeros
        (LEI[2].lower(), "13-1234567", "1", "Old Bank NA", "NJ", "Newark", "7102", "2"),
        # a Puerto Rico ZIP that lost two zeros
        (
            "549300PRHOUSING00007",
            "66-0123456",
            "7",
            "Banco Hipotecario",
            "PR",
            "San Juan",
            "601",
            "40",
        ),
    ),
    "hmda.dynamic_2024_ts": (
        (LEI[0], "94-1234567", "9", "Big Mortgage Co", "CA", "San Francisco", "94105", "13"),
    ),
}
"""Each seeded TS file -> its rows."""


def _hmda(filename: str) -> pl.DataFrame:
    """``filename``'s seeded rows as the HMDA sink lands them, stamped with its lineage."""
    kind: Literal["lar", "ts"] = "lar" if filename.endswith("_lar") else "ts"
    year: int = int(filename.split("_")[1])
    stamps: Mapping[str, object] = {
        "activity_year": year, "filename": filename, EFFECTIVE_DATE: date(year + 1, 3, 1),
        AS_AT_DATE: _HMDA_LOADED[filename], SOURCED_AT: SOURCED,
    }  # fmt: skip
    rows: list[Mapping[str, object]] = (
        [{**dict.fromkeys(hmda.LAR_COLUMNS, ""), **cells} for _, cells in HMDA_LAR[filename]]
        if kind == "lar"
        else [
            dict(zip(("lei", "tax_id", "agency_code", "respondent_name", "respondent_state",
                      "respondent_city", "respondent_zip_code", "lar_count"), row, strict=True))
            | {"calendar_quarter": "4", "lar_count": int(row[-1])}
            for row in HMDA_TS[filename]
        ]
    )  # fmt: skip
    return pl.DataFrame([{**r, **stamps} for r in rows], schema=hmda.SCHEMAS[kind])


RAW_HMDA: Final[Mapping[str, pl.DataFrame]] = {
    name: _hmda(name) for name in sorted((*HMDA_TS, *HMDA_LAR), key=lambda n: (n[-2:], n))
}
"""Every seeded HMDA file -> its rows of ``lake.raw.ffiec.hmda.lar`` or ``.ts``, in the order they
are landed, one insert per file (so each LAR file's ``rowid``\\s are one range, as in the lake)."""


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


def _no_pyarrow(m: pytest.MonkeyPatch) -> None:
    """Make pyarrow unimportable until ``m`` is undone."""
    for mod in [mod for mod in sys.modules if mod.partition(".")[0] == "pyarrow"]:
        m.delitem(sys.modules, mod)
    m.setattr(sys, "meta_path", [NoPyarrow(), *sys.meta_path])


@pytest.fixture(autouse=True)
def no_pyarrow(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every test runs without pyarrow, so reads are tested on the Arrow C stream path only."""
    _no_pyarrow(monkeypatch)


def _logged(lines: list[str]) -> int:
    """A loguru sink appending each message to ``lines``; returns its id, for ``logger.remove``."""
    return logger.add(lambda m: lines.append(str(m).rstrip("\n")), format="{message}")


@pytest.fixture
def logs() -> Iterator[list[str]]:
    """Every loguru message emitted during the test (the default sink is invisible to capsys)."""
    lines: list[str] = []
    sink: int = _logged(lines)
    yield lines
    logger.remove(sink)


def _execute(sql: str) -> None:
    """Run one statement on the lake ``PGDATABASE`` and the cwd name, attached writable."""
    with open_lake("write") as con:
        con.execute(sql)


def _enter(m: pytest.MonkeyPatch, lake: tuple[Path, str]) -> Execute:
    """chdir into the lake ``(root, database)`` and name its catalog in ``PGDATABASE``, so
    ``duckdata.LAKE`` resolves to it until ``m`` is undone; returns ``_execute``."""
    m.chdir(lake[0])
    m.setenv("PGDATABASE", lake[1])
    return _execute


@pytest.fixture(scope="session")
def raw_lake(
    clone: Callable[[tuple[Path, str], Path], str],
    hatched: tuple[Path, str],
    tmp_path_factory: pytest.TempPathFactory,
) -> tuple[Path, str]:
    """``hatched`` with ``RAW``, ``RAW_FRED``, ``RAW_FRED_CATALOG`` and ``RAW_HMDA`` written once a
    session, as ``(root, database)``; never written to afterwards (``lake`` clones it)."""
    root: Path = tmp_path_factory.mktemp("raw_lake")
    lake: tuple[Path, str] = (root, clone(hatched, root))
    with pytest.MonkeyPatch.context() as m:
        _enter(m, lake)
        with open_lake("write") as con:
            for raw_name, df in RAW.items():
                con.register("src", df.lazy().collect_batches(lazy=True))
                con.execute(f"create or replace table {bls_table(raw_name)} as from src")
                con.unregister("src")
            for target, df in (  # V15 and V16 declare these
                *((table("raw", "fred.series", n), df) for n, df in RAW_FRED.items()),
                *((table("raw", "fred.catalog", n), df) for n, df in RAW_FRED_CATALOG.items()),
            ):
                con.register("src", df.lazy().collect_batches(lazy=True))
                con.execute(f"insert into {target} by name from src")
                con.unregister("src")
            for file, df in RAW_HMDA.items():  # V6 declares these; one insert per file
                con.register("src", df.lazy().collect_batches(lazy=True))
                con.execute(
                    f"insert into {table('raw', 'ffiec.hmda', file[-3:].lstrip('_'))} "
                    "by name from src"
                )
                con.unregister("src")
    return lake


type Printed = Mapping[str, list[list[str]]]
"""``read_built``: each build's stdout by its command (``bls``, ``fred``, ``ffiec``), a line per
table (or year) it wrote, split on whitespace."""


@pytest.fixture(scope="session")
def session_built(
    clone: Callable[[tuple[Path, str], Path], str],
    raw_lake: tuple[Path, str],
    tmp_path_factory: pytest.TempPathFactory,
) -> tuple[tuple[Path, str], Printed]:
    """A clone of ``raw_lake`` that ``dd-clean bls build``, ``fred build`` and ``ffiec build`` ran
    on once a session (every table but QCEW's), and what each printed. Built as the tests of what
    a build writes would run it: without pyarrow, SAE a year per band, HMDA's 14 records of 2024 in
    four bands; each build passing and logging nothing. Never written to afterwards: read it
    (``read_built``) or clone it (``built_lake``)."""
    root: Path = tmp_path_factory.mktemp("built")
    lake: tuple[Path, str] = (root, clone(raw_lake, root))
    printed: dict[str, list[list[str]]] = {}
    logged: list[str] = []
    sink: int = _logged(logged)
    try:
        with pytest.MonkeyPatch.context() as m:
            _no_pyarrow(m)
            _enter(m, lake)
            m.setattr("dd_clean.bls._sae._BAND", 1)
            m.setattr("dd_clean.ffiec.hmda._write.BAND", 4)
            for command in ("bls", "fred", "ffiec"):
                out: io.StringIO = io.StringIO()
                with contextlib.redirect_stdout(out):
                    cli.app([command, "build"], result_action="return_value")
                printed[command] = [line.split() for line in out.getvalue().splitlines()]
    except SystemExit as e:
        pytest.fail(f"a build of the seeded lake failed: {e}: {logged}")
    finally:
        logger.remove(sink)
    assert logged == []
    return lake, printed


@pytest.fixture
def lake(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    clone: Callable[[tuple[Path, str], Path], str],
    raw_lake: tuple[Path, str],
) -> Execute:
    """A clone of ``raw_lake`` in ``tmp_path``, chdir'd into so ``duckdata.LAKE`` resolves to it.
    ``lake(sql)`` runs one statement on it through ``open_lake("write")`` (UTC session).
    """
    return _enter(monkeypatch, (tmp_path, clone(raw_lake, tmp_path)))


@pytest.fixture
def built_lake(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    clone: Callable[[tuple[Path, str], Path], str],
    session_built: tuple[tuple[Path, str], Printed],
) -> Execute:
    """``lake``, cloned from ``session_built``: for a test that breaks raw under data tables already
    written."""
    return _enter(monkeypatch, (tmp_path, clone(session_built[0], tmp_path)))


@pytest.fixture
def read_lake(monkeypatch: pytest.MonkeyPatch, raw_lake: tuple[Path, str]) -> None:
    """``raw_lake`` itself, not a clone, chdir'd into with ``PGDATABASE`` naming its catalog: for a
    test that reads it only through ``open_lake()``, whose ``read_only`` attach makes a write raise
    rather than reach every later test's clone. Such a test must not write files into its cwd, the
    session's shared directory.
    """
    _enter(monkeypatch, raw_lake)


@pytest.fixture
def read_built(
    monkeypatch: pytest.MonkeyPatch, session_built: tuple[tuple[Path, str], Printed]
) -> Printed:
    """``session_built`` itself, entered as ``read_lake`` enters ``raw_lake`` and on the same terms;
    returns what its builds printed."""
    _enter(monkeypatch, session_built[0])
    return session_built[1]


@pytest.fixture(scope="module")
def module_lake(
    clone: Callable[[tuple[Path, str], Path], str],
    raw_lake: tuple[Path, str],
    tmp_path_factory: pytest.TempPathFactory,
) -> tuple[Path, str]:
    """A clone of ``raw_lake`` that every test of one module which asks for ``shared_lake``
    writes: each must first reset whatever state of it its assertions depend on."""
    root: Path = tmp_path_factory.mktemp("module_lake")
    return root, clone(raw_lake, root)


@pytest.fixture
def shared_lake(monkeypatch: pytest.MonkeyPatch, module_lake: tuple[Path, str]) -> Execute:
    """``module_lake``, entered as ``lake`` enters its clone."""
    return _enter(monkeypatch, module_lake)


@pytest.fixture
def enter(monkeypatch: pytest.MonkeyPatch) -> Callable[[tuple[Path, str]], Execute]:
    """``enter((root, database))``: that lake entered for the test as ``lake`` enters its clone,
    for a module that makes lakes of its own."""
    return lambda lake: _enter(monkeypatch, lake)


@pytest.fixture
def raw() -> Mapping[str, pl.DataFrame]:
    """``RAW``: what each raw table of the ``lake`` fixture holds, the three lineage columns
    included."""
    return RAW


@pytest.fixture
def raw_hmda() -> Mapping[str, pl.DataFrame]:
    """``RAW_HMDA``: each seeded HMDA file's rows of ``lake.raw.ffiec.hmda``, by ``filename``."""
    return RAW_HMDA


@pytest.fixture
def hmda_seeds() -> Mapping[str, tuple[tuple[str, Mapping[str, str]], ...]]:
    """``HMDA_LAR``: each seeded LAR file's rows, named for their quirk, in ``rowid`` order."""
    return HMDA_LAR


@pytest.fixture
def raw_fred() -> Mapping[series.Table, pl.DataFrame]:
    """``RAW_FRED``: what each ``raw.fred.series`` table of the ``lake`` fixture holds, the three
    lineage columns included."""
    return RAW_FRED
