"""The twelve QCEW tables: V14 and the model, then the lazy polars build, the checks, the write and
the CLI over a lake seeded with a few hand-written yearly files."""

from collections.abc import Callable, Mapping
from datetime import UTC, date, datetime
from typing import Final, NamedTuple

import polars as pl
import polars.selectors as cs
import pytest
from polars.testing import assert_frame_equal

from dd_clean import cli
from dd_clean._polars import read, verified
from dd_clean.bls import (
    OEWS_SERIES,
    OEWS_TABLES,
    QCEW_FILES,
    QCEW_LEFT_OUT,
    QCEW_LEVELS,
    QCEW_MEASURES,
    QCEW_RATIOS,
    QCEW_SOURCES,
    QCEW_TABLES,
    SAE_TABLES,
    AggregationLevel,
    QcewFile,
    QcewGeography,
    QcewGrain,
    QcewPeriod,
    QcewTable,
    build_qcew,
    qcew_checks,
    qcew_periods,
    write_qcew,
)
from dd_scrape.bls import effective_date, stamp
from duckdata import AS_AT_DATE, EFFECTIVE_DATE, LINEAGE, SOURCED_AT, open_lake, tables

type Execute = Callable[[str], None]


class Cell(NamedTuple):
    """One seeded row of a yearly file: its key, its disclosure code and its level measures."""

    year: int
    qtr: str
    area_fips: str
    own_code: str
    industry_code: str
    agglvl_code: str
    disclosure_code: str | None
    measures: tuple[int, ...]
    """In ``QCEW_MEASURES`` order; BLS writes 0 for every one on an ``N`` or ``-`` row (but the
    establishments of an ``N`` row from 2004)."""


QUARTERLY: Final[tuple[Cell, ...]] = (
    # 2025 Q1: the nation (the real figures) and its private ownership total
    Cell(2025, "1", "US000", "0", "10", "10", None,
         (11963690, 153630223, 154221484, 154686369, 3191034562757, 1172217530288, 20257826744,
          1593)),
    Cell(2025, "1", "US000", "5", "10", "11", None,
         (11500000, 131000001, 131500002, 132000003, 2700000000004, 1000000000005, 19000000006,
          1580)),
    # an industry of an older NAICS vintage, titled "NAICS12 21111 ..."
    Cell(2025, "1", "US000", "5", "21111", "17", None,
         (100, 1000, 1001, 1002, 30000000, 10000000, 50000, 2300)),
    # the rollups, which no table holds: all government at US000 and by state, every MSA
    Cell(2025, "1", "US000", "8", "10", "95", None,
         (305860, 22000001, 22000002, 22000003, 400000000004, 90000000005, 300000006, 1400)),
    Cell(2025, "1", "56000", "8", "10", "96", "N", (1524, 0, 0, 0, 0, 0, 0, 0)),
    Cell(2025, "1", "USMSA", "0", "10", "91", None,
         (9730186, 132000001, 132000002, 132000003, 2900000000004, 1000000000005, 18000000006,
          1690)),
    # a state, and Puerto Rico, which US000 excludes
    Cell(2025, "1", "56000", "0", "10", "50", None,
         (31012, 270001, 271002, 273003, 4100000000, 1500000000, 26000000, 1162)),
    Cell(2025, "1", "72000", "0", "10", "50", None,
         (45000, 850001, 851002, 852003, 7000000000, 3000000000, 50000000, 632)),
    # the Virgin Islands, which US000 excludes too, and one of its counties
    Cell(2025, "1", "78000", "0", "10", "50", None,
         (3300, 37001, 37002, 37003, 600000000, 300000000, 4000000, 1247)),
    Cell(2025, "1", "78010", "0", "10", "70", None,
         (1500, 17001, 17002, 17003, 260000000, 130000000, 1800000, 1176)),
    # a county sector suppressed in Q1 (the establishment count survives) and published in Q2
    Cell(2025, "1", "56045", "5", "31-33", "74", "N", (12, 0, 0, 0, 0, 0, 0, 0)),
    Cell(2025, "2", "56045", "5", "31-33", "74", None,
         (12, 301, 305, 310, 5200000, 1700000, 31000, 1310)),
    # published, wages paid but no jobs: BLS's weekly wage of 0 is a division by zero
    Cell(2025, "1", "56045", "5", "236", "75", None, (1, 0, 0, 0, 5000, 5000, 90, 0)),
    # published, jobs in months 1 and 2 only: the quarter has jobs, so its weekly wage is real
    Cell(2025, "1", "56045", "5", "238", "75", None, (2, 5, 3, 0, 40000, 40000, 100, 385)),
    # a state's unknown-county remainder is a county row
    Cell(2025, "1", "56999", "0", "10", "70", None,
         (850, 4100, 4200, 4300, 61000000, 30000000, 400000, 1105)),
    # MSAs: a total, a Puerto Rico one, a filler without its dash in Q1, and the detail of Q2
    # (BLS publishes MSA detail through 2025 Q2 only) beside a "-" filler
    Cell(2025, "1", "C1018", "0", "10", "40", None,
         (4900, 70100, 70200, 70300, 900000000, 260000000, 3500000, 986)),
    Cell(2025, "1", "C4198", "0", "10", "40", None,
         (40000, 700001, 700002, 700003, 6000000000, 2500000000, 40000000, 659)),
    Cell(2025, "1", "C1018", "5", "10", "41", None, (0, 0, 0, 0, 0, 0, 0, 0)),
    Cell(2025, "2", "C1018", "5", "10", "41", None,
         (4400, 61000, 61500, 62000, 790000000, 230000000, 3100000, 989)),
    Cell(2025, "2", "C1018", "5", "31-33", "44", "-", (0, 0, 0, 0, 0, 0, 0, 0)),
    # a MicroSA, a CSA and a Puerto Rico CSA: totals only
    Cell(2025, "1", "C1010", "0", "10", "80", None,
         (1410, 20510, 20520, 20530, 140000000, 52000000, 700000, 525)),
    # a CBSA titled in the Virgin Islands (none exists yet; the rule names VI as it does PR)
    Cell(2025, "1", "C9990", "0", "10", "80", None,
         (900, 9001, 9002, 9003, 100000000, 40000000, 500000, 855)),
    Cell(2025, "1", "CS122", "0", "10", "30", None,
         (140200, 2460100, 2460200, 2460300, 26000000000, 5300000000, 78000000, 813)),
    Cell(2025, "1", "CS490", "0", "10", "30", None,
         (42000, 720001, 720002, 720003, 6100000000, 2600000000, 41000000, 652)),
    # 2026 Q1, the latest year: preliminary
    Cell(2026, "1", "US000", "0", "10", "10", None,
         (12381750, 154172010, 154387351, 154771941, 3320292610180, 1200000000000, 21000000000,
          1654)),
    Cell(2026, "1", "56045", "0", "10", "70", None,
         (420, 3300, 3310, 3320, 41000000, 20000000, 300000, 955)),
    # 2002, before ESTABLISHMENTS_DISCLOSED_FROM: a suppressed row's establishments are 0 too
    Cell(2002, "1", "56045", "5", "31-33", "74", "N", (0, 0, 0, 0, 0, 0, 0, 0)),
    Cell(2002, "1", "56045", "5", "10", "71", None,
         (180, 1500, 1510, 1520, 9800000, 6000000, 110000, 499)),
    # a suppressed MicroSA total: BLS suppressed Safford, AZ in 2001 Q1-2003 Q4 but 2003 Q1
    Cell(2002, "1", "C4094", "0", "10", "80", "N", (0, 0, 0, 0, 0, 0, 0, 0)),
)  # fmt: skip
"""``qcew.2002_qtrly_singlefile``, ``qcew.2025_qtrly_singlefile`` and
``qcew.2026_qtrly_singlefile``."""
ANNUAL: Final[tuple[Cell, ...]] = (
    # the nation and its private total (the real 2025 employment and establishments)
    Cell(2025, "A", "US000", "0", "10", "10", None,
         (12112925, 155732363, 12259226899972, 2200000000000, 36000000000, 1514, 78719)),
    Cell(2025, "A", "US000", "5", "10", "11", None,
         (11806967, 133160274, 10600000000000, 1900000000000, 33000000000, 1531, 79604)),
    Cell(2025, "A", "56000", "8", "10", "96", None,
         (9000, 70000, 4400000000, 1300000000, 1000000, 1209, 62857)),
    Cell(2025, "A", "56000", "0", "10", "50", None,
         (31500, 272000, 16500000000, 6000000000, 104000000, 1167, 60662)),
    # employment rounds to 0 but pay is real (BLS divides by the unrounded mean): kept as published
    Cell(2025, "A", "56045", "5", "10", "71", None, (1, 0, 30500, 30500, 400, 1173, 61000)),
    Cell(2025, "A", "56045", "5", "31-33", "74", "N", (12, 0, 0, 0, 0, 0, 0)),
    # published and all 0: a real annual cell (its means round to 0), with no wage per job
    Cell(2025, "A", "56045", "5", "236", "75", None, (0, 0, 0, 0, 0, 0, 0)),
    # a job but no pay: BLS's 0 wages per job are real here, not a division by zero
    Cell(2025, "A", "56045", "5", "238", "75", None, (1, 1, 0, 0, 0, 0, 0)),
    Cell(2025, "A", "C1018", "5", "10", "41", "-", (0, 0, 0, 0, 0, 0, 0)),
    Cell(2025, "A", "C1018", "0", "10", "40", None,
         (4950, 70500, 3600000000, 1050000000, 14000000, 982, 51064)),
    Cell(2025, "A", "C1010", "0", "10", "80", None,
         (1415, 20600, 560000000, 210000000, 2900000, 523, 27184)),
    Cell(2025, "A", "CS490", "0", "10", "30", None,
         (42100, 721000, 24500000000, 10400000000, 164000000, 653, 33981)),
    # 2024: MSA industry detail, which BLS publishes for years before 2025
    Cell(2024, "A", "C1018", "5", "31-33", "44", None,
         (90, 3100, 190000000, 70000000, 900000, 1179, 61290)),
    Cell(2024, "A", "56045", "5", "10", "71", None, (2, 1, 31000, 31000, 410, 596, 31000)),
    # either side of ESTABLISHMENTS_DISCLOSED_FROM. BLS zero-fills the count before it (every N
    # row of the 2001-2003 files), so the build nulls it there: a 0 kept would read as published
    Cell(2003, "A", "56045", "5", "31-33", "74", "N", (0, 0, 0, 0, 0, 0, 0)),
    Cell(2004, "A", "56045", "5", "31-33", "74", "N", (12, 0, 0, 0, 0, 0, 0)),
)  # fmt: skip
"""``qcew.<year>_annual_singlefile`` of 2003, 2004, 2024 and 2025: 2026 has no annual file yet."""
CELLS: Final[Mapping[QcewGrain, tuple[Cell, ...]]] = {"quarterly": QUARTERLY, "annual": ANNUAL}
TITLES: Final[Mapping[QcewFile, tuple[str, str, Mapping[str, str]]]] = {
    "qcew.area_titles": ("area_fips", "area_title", {
        "US000": "U.S. TOTAL",
        "USMSA": "U.S. Metropolitan Statistical Areas (combined)",
        "56000": "Wyoming -- Statewide",
        "72000": "Puerto Rico -- Statewide",
        "56045": "Weston County, Wyoming",
        "56999": "Unknown Or Undefined, Wyoming",
        "C1018": "Abilene, TX MSA",
        "C4198": "San Juan-Bayamon-Caguas, PR MSA",
        "C1010": "Aberdeen, SD MicroSA",
        "C9990": "Christiansted, VI MicroSA",
        "C4094": "Safford, AZ MicroSA",
        "78000": "Virgin Islands -- Statewide",
        "78010": "St. Croix, Virgin Islands",
        "CS122": "Atlanta--Athens-Clarke County--Sandy Springs, GA-AL Combined Statistical",
        "CS490": "San Juan-Bayamon, PR CSA",
    }),
    "qcew.ownership_titles": ("own_code", "own_title", {"0": "Total Covered", "5": "Private"}),
    "qcew.industry_titles": ("industry_code", "industry_title", {
        "10": "10 Total, all industries",
        "31-33": "NAICS 31-33 Manufacturing",
        "236": "NAICS 236 Construction of buildings",
        "238": "NAICS 238 Specialty trade contractors",
        "21111": "NAICS12 21111 Oil and gas extraction",
    }),
}  # fmt: skip
"""Each title table: its code column, its title column and its rows, titles as BLS writes them."""
VINTAGES: Final[Mapping[int, tuple[datetime, datetime]]] = {
    year: (datetime(year + 1, 6, 4, 14, tzinfo=UTC), datetime(2026, 11, 7, 16, 51, 5, tzinfo=UTC))
    for year in (2002, 2003, 2004, 2024, 2025, 2026)
}
"""Year -> ``(dd_as_at_date, dd_sourced_at)`` of its yearly files: a vintage per year."""
RAW: Final[Mapping[QcewFile, pl.DataFrame]] = {
    **{
        QCEW_SOURCES[grain]: pl.concat(
            [
                stamp(
                    pl.LazyFrame(
                        [
                            {
                                **cell._asdict(),
                                **dict(
                                    zip(QCEW_MEASURES[grain].values(), cell.measures, strict=True)
                                ),
                                "size_code": "0",
                                "filename": name,
                            }
                            for cell in cells
                            if cell.year == year
                        ],
                        # drops "measures"; lq_* and oty_* null
                        schema={
                            column: dtype
                            for column, dtype in QCEW_FILES[QCEW_SOURCES[grain]]
                            .schema.to_polars()
                            .items()
                            if column not in LINEAGE
                        },
                    ).with_columns(cs.numeric().fill_null(0)),  # dd_clean never reads lq_*, oty_*
                    effective_date=effective_date(name, VINTAGES[year][0]),
                    as_at=VINTAGES[year][0],
                    sourced_at=VINTAGES[year][1],
                )
                for year in sorted({cell.year for cell in cells})
                # the yearly file's own name: the year-less QcewFile is a table and has no rule
                for name in [f"qcew.{year}_{QCEW_SOURCES[grain].removeprefix('qcew.')}"]
            ]
        ).collect()
        for grain, cells in CELLS.items()
    },
    **{
        file: stamp(
            pl.LazyFrame(
                {code: list(titles), title: list(titles.values()), "filename": file},
                schema={
                    column: dtype
                    for column, dtype in QCEW_FILES[file].schema.to_polars().items()
                    if column not in LINEAGE
                },
            ),
            effective_date=effective_date(file, VINTAGES[2025][0]),
            as_at=VINTAGES[2025][0],
            sourced_at=VINTAGES[2025][1],
        ).collect()
        for file, (code, title, titles) in TITLES.items()
    },
}
"""Every raw QCEW table ``dd_clean`` reads, as ``dd_scrape`` lands it: each yearly file and title
file stamped by the sink's own ``stamp`` and ``effective_date``."""

Q: Final = QcewPeriod
TOTAL: Final = ("10", "Total, all industries")
ALL: Final = ("0", "all", *TOTAL, "total")
PRIVATE: Final = ("5", "private")
WYOMING: Final = ("56000", "Wyoming", "56", True)
WESTON: Final = ("56045", "Weston County, Wyoming", "56", True)
ABILENE: Final = ("C1018", "10180", "Abilene, TX", True)
NONE7: Final = (None,) * 7
EXPECTED: Final[Mapping[tuple[QcewTable, QcewPeriod], list[tuple[object, ...]]]] = {
    ("qcew.national_quarterly", Q(2025, "1")): [
        (2025, 1, date(2025, 1, 1), False, *ALL, "10",
         11963690, 153630223, 154221484, 154686369, 3191034562757, 1172217530288, 20257826744,
         1593),
        (2025, 1, date(2025, 1, 1), False, *PRIVATE, *TOTAL, "ownership_total", "11",
         11500000, 131000001, 131500002, 132000003, 2700000000004, 1000000000005, 19000000006,
         1580),
        (2025, 1, date(2025, 1, 1), False, *PRIVATE, "21111", "Oil and gas extraction", "naics5",
         "17", 100, 1000, 1001, 1002, 30000000, 10000000, 50000, 2300),
    ],
    ("qcew.national_quarterly", Q(2026, "1")): [
        (2026, 1, date(2026, 1, 1), True, *ALL, "10",
         12381750, 154172010, 154387351, 154771941, 3320292610180, 1200000000000, 21000000000,
         1654),
    ],
    ("qcew.state_quarterly", Q(2025, "1")): [
        (2025, 1, date(2025, 1, 1), False, *WYOMING, *ALL, "50",
         31012, 270001, 271002, 273003, 4100000000, 1500000000, 26000000, 1162),
        (2025, 1, date(2025, 1, 1), False, "72000", "Puerto Rico", "72", False, *ALL, "50",
         45000, 850001, 851002, 852003, 7000000000, 3000000000, 50000000, 632),
        (2025, 1, date(2025, 1, 1), False, "78000", "Virgin Islands", "78", False, *ALL, "50",
         3300, 37001, 37002, 37003, 600000000, 300000000, 4000000, 1247),
    ],
    ("qcew.county_quarterly", Q(2002, "1")): [
        (2002, 1, date(2002, 1, 1), False, *WESTON, *PRIVATE, *TOTAL, "ownership_total", "71",
         180, 1500, 1510, 1520, 9800000, 6000000, 110000, 499),
        (2002, 1, date(2002, 1, 1), False, *WESTON, *PRIVATE, "31-33", "Manufacturing", "sector",
         "74", None, *NONE7),
    ],
    ("qcew.county_quarterly", Q(2025, "1")): [
        (2025, 1, date(2025, 1, 1), False, *WESTON, *PRIVATE, "236", "Construction of buildings",
         "naics3", "75", 1, 0, 0, 0, 5000, 5000, 90, None),
        (2025, 1, date(2025, 1, 1), False, *WESTON, *PRIVATE, "238",
         "Specialty trade contractors", "naics3", "75", 2, 5, 3, 0, 40000, 40000, 100, 385),
        (2025, 1, date(2025, 1, 1), False, *WESTON, *PRIVATE, "31-33", "Manufacturing", "sector",
         "74", 12, *NONE7),
        (2025, 1, date(2025, 1, 1), False, "56999", "Unknown Or Undefined, Wyoming", "56", True,
         *ALL, "70", 850, 4100, 4200, 4300, 61000000, 30000000, 400000, 1105),
        (2025, 1, date(2025, 1, 1), False, "78010", "St. Croix, Virgin Islands", "78", False,
         *ALL, "70", 1500, 17001, 17002, 17003, 260000000, 130000000, 1800000, 1176),
    ],
    ("qcew.county_quarterly", Q(2025, "2")): [
        (2025, 2, date(2025, 4, 1), False, *WESTON, *PRIVATE, "31-33", "Manufacturing", "sector",
         "74", 12, 301, 305, 310, 5200000, 1700000, 31000, 1310),
    ],
    ("qcew.county_quarterly", Q(2026, "1")): [
        (2026, 1, date(2026, 1, 1), True, *WESTON, *ALL, "70",
         420, 3300, 3310, 3320, 41000000, 20000000, 300000, 955),
    ],
    ("qcew.msa_quarterly", Q(2025, "1")): [
        (2025, 1, date(2025, 1, 1), False, *ABILENE, *ALL, "40",
         4900, 70100, 70200, 70300, 900000000, 260000000, 3500000, 986),
        (2025, 1, date(2025, 1, 1), False, "C4198", "41980", "San Juan-Bayamon-Caguas, PR", False,
         *ALL, "40", 40000, 700001, 700002, 700003, 6000000000, 2500000000, 40000000, 659),
    ],
    ("qcew.msa_quarterly", Q(2025, "2")): [
        (2025, 2, date(2025, 4, 1), False, *ABILENE, *PRIVATE, *TOTAL, "ownership_total", "41",
         4400, 61000, 61500, 62000, 790000000, 230000000, 3100000, 989),
    ],
    ("qcew.microsa_quarterly", Q(2002, "1")): [
        (2002, 1, date(2002, 1, 1), False, "C4094", "Safford, AZ", True, None, *NONE7),
    ],
    ("qcew.microsa_quarterly", Q(2025, "1")): [
        (2025, 1, date(2025, 1, 1), False, "C1010", "Aberdeen, SD", True,
         1410, 20510, 20520, 20530, 140000000, 52000000, 700000, 525),
        (2025, 1, date(2025, 1, 1), False, "C9990", "Christiansted, VI", False,
         900, 9001, 9002, 9003, 100000000, 40000000, 500000, 855),
    ],
    ("qcew.csa_quarterly", Q(2025, "1")): [
        (2025, 1, date(2025, 1, 1), False, "CS122",
         "Atlanta--Athens-Clarke County--Sandy Springs, GA-AL", True,
         140200, 2460100, 2460200, 2460300, 26000000000, 5300000000, 78000000, 813),
        (2025, 1, date(2025, 1, 1), False, "CS490", "San Juan-Bayamon, PR", False,
         42000, 720001, 720002, 720003, 6100000000, 2600000000, 41000000, 652),
    ],
    ("qcew.national_annual", Q(2025, "A")): [
        (2025, False, *ALL, "10",
         12112925, 155732363, 12259226899972, 2200000000000, 36000000000, 1514, 78719),
        (2025, False, *PRIVATE, *TOTAL, "ownership_total", "11",
         11806967, 133160274, 10600000000000, 1900000000000, 33000000000, 1531, 79604),
    ],
    ("qcew.state_annual", Q(2025, "A")): [
        (2025, False, *WYOMING, *ALL, "50",
         31500, 272000, 16500000000, 6000000000, 104000000, 1167, 60662),
    ],
    ("qcew.county_annual", Q(2003, "A")): [
        (2003, False, *WESTON, *PRIVATE, "31-33", "Manufacturing", "sector", "74", *NONE7),
    ],
    ("qcew.county_annual", Q(2004, "A")): [
        (2004, False, *WESTON, *PRIVATE, "31-33", "Manufacturing", "sector", "74",
         12, None, None, None, None, None, None),
    ],
    ("qcew.county_annual", Q(2024, "A")): [
        (2024, False, *WESTON, *PRIVATE, *TOTAL, "ownership_total", "71",
         2, 1, 31000, 31000, 410, 596, 31000),
    ],
    ("qcew.county_annual", Q(2025, "A")): [
        (2025, False, *WESTON, *PRIVATE, *TOTAL, "ownership_total", "71",
         1, 0, 30500, 30500, 400, 1173, 61000),
        (2025, False, *WESTON, *PRIVATE, "236", "Construction of buildings", "naics3", "75",
         0, 0, 0, 0, 0, None, None),
        (2025, False, *WESTON, *PRIVATE, "238", "Specialty trade contractors", "naics3", "75",
         1, 1, 0, 0, 0, 0, 0),
        (2025, False, *WESTON, *PRIVATE, "31-33", "Manufacturing", "sector", "74",
         12, None, None, None, None, None, None),
    ],
    ("qcew.msa_annual", Q(2024, "A")): [
        (2024, False, *ABILENE, *PRIVATE, "31-33", "Manufacturing", "sector", "44",
         90, 3100, 190000000, 70000000, 900000, 1179, 61290),
    ],
    ("qcew.msa_annual", Q(2025, "A")): [
        (2025, False, *ABILENE, *ALL, "40",
         4950, 70500, 3600000000, 1050000000, 14000000, 982, 51064),
    ],
    ("qcew.microsa_annual", Q(2025, "A")): [
        (2025, False, "C1010", "Aberdeen, SD", True,
         1415, 20600, 560000000, 210000000, 2900000, 523, 27184),
    ],
    ("qcew.csa_annual", Q(2025, "A")): [
        (2025, False, "CS490", "San Juan-Bayamon, PR", False,
         42100, 721000, 24500000000, 10400000000, 164000000, 653, 33981),
    ],
}  # fmt: skip
"""(table, period) -> the rows its build must give, in key order, without the lineage columns:
written by hand from ``QUARTERLY``, ``ANNUAL`` and ``TITLES``. Every other seeded period of a
table builds no row."""
PERIODS: Final[Mapping[QcewGrain, list[QcewPeriod]]] = {
    "quarterly": [Q(2002, "1"), Q(2025, "1"), Q(2025, "2"), Q(2026, "1")],
    "annual": [Q(2003, "A"), Q(2004, "A"), Q(2024, "A"), Q(2025, "A")],
}
"""The periods the seeded raw tables hold."""
EFFECTIVE: Final[Mapping[QcewPeriod, date]] = {
    Q(2002, "1"): date(2002, 8, 1),
    Q(2025, "1"): date(2025, 8, 1),
    Q(2025, "2"): date(2025, 12, 1),
    Q(2026, "1"): date(2026, 8, 1),
    Q(2003, "A"): date(2004, 6, 1),
    Q(2004, "A"): date(2005, 6, 1),
    Q(2024, "A"): date(2025, 6, 1),
    Q(2025, "A"): date(2026, 6, 1),
}
"""period -> the ``dd_effective_date`` of its rows, written by hand: Q1 is August and Q2 December
of the year, an annual row June of the next."""


@pytest.fixture
def seeded(lake: Execute) -> Execute:
    """The ``lake`` fixture with ``RAW`` inserted into V5's (empty) raw QCEW tables."""
    with open_lake("write") as con:
        for file, df in RAW.items():
            con.register("src", df.lazy().collect_batches(lazy=True))
            con.execute(f"insert into {QCEW_FILES[file].name} by name from src")
            con.unregister("src")
    return lake


def _written(table: QcewTable) -> pl.DataFrame:
    """Every row ``table`` holds in the lake, in key order."""
    target = QCEW_TABLES[table]
    with open_lake() as con:
        return (
            read(con, target.name, target.schema, columns=target.schema.names())
            .sort(target.key)
            .collect()
        )


def test_v14_declares_the_twelve_schemas_not_null_on_all_but_the_measures(lake: Execute) -> None:
    with open_lake() as con:
        assert tables(con, "data", "bls.qcew") == sorted(
            t.removeprefix("qcew.") for t in QCEW_TABLES
        )
        for target in QCEW_TABLES.values():
            verified(con, target.name, target.schema)  # names, order and dtypes
            # describe, not duckdb_columns(): a leaf schema name is not unique in the hierarchy
            nullable: list[tuple[str, str]] = con.sql(  # the name is a constant, never input
                f'select column_name, "null" from (describe {target.name})'  # noqa: S608
            ).fetchall()
            assert nullable == [
                (
                    c,
                    "YES"
                    if c in QCEW_MEASURES[target.grain] and target.geography != "csa"
                    else "NO",
                )
                for c in target.schema
            ]


def test_qcew_files_are_the_raw_tables_v5_declares(lake: Execute) -> None:
    with open_lake() as con:
        for name in QCEW_FILES:
            verified(con, QCEW_FILES[name].name, QCEW_FILES[name].schema.to_polars())


def test_the_tables_have_the_columns_widths_and_keys_of_the_design() -> None:
    widths: Mapping[QcewGeography, tuple[int, int]] = {  # qcew_clean_data_dictionary.md
        "national": (21, 18),
        "state": (25, 22),
        "county": (25, 22),
        "msa": (25, 22),
        "microsa": (18, 15),
        "csa": (18, 15),
    }
    for name, target in QCEW_TABLES.items():
        assert name == f"qcew.{target.geography}_{target.grain}"
        assert target.name == f"lake.data.bls.qcew.{target.geography}_{target.grain}"
        assert len(target.schema) == widths[target.geography][target.grain == "annual"]
        measures = QCEW_MEASURES[target.grain]
        raw = QCEW_FILES[QCEW_SOURCES[target.grain]].schema.to_polars()
        assert [c for c in target.schema if c in measures] == list(measures)  # in schema order
        assert {target.schema[c] for c in measures} == {raw[c] for c in measures.values()}
        assert set(QCEW_RATIOS[target.grain]) < set(measures)
        assert target.schema.names()[-3:] == list(LINEAGE)
        assert target.key == (
            *(("year", "quarter") if target.grain == "quarterly" else ("year",)),
            *(() if target.geography == "national" else ("area_code",)),
            *(
                ()
                if target.geography in ("microsa", "csa")
                else ("ownership_code", "industry_code")
            ),
        )
    assert QCEW_TABLES["qcew.msa_quarterly"].schema.names()[4:8] == [
        "area_code",
        "metro_code",
        "area_name",
        "in_us_total",
    ]
    assert QCEW_TABLES["qcew.county_annual"].schema.names()[2:6] == [
        "area_code",
        "area_name",
        "state_fips",
        "in_us_total",
    ]


def test_qcew_levels_are_the_38_levels_the_tables_hold() -> None:
    # spelled out from BLS's aggregation level titles, not read back from QCEW_LEVELS
    levels: tuple[AggregationLevel, ...] = (
        "total", "ownership_total", "domain", "supersector", "sector",
        "naics3", "naics4", "naics5", "naics6",
    )  # fmt: skip
    geographies: Mapping[str, QcewGeography] = {
        "1": "national",
        "4": "msa",
        "5": "state",
        "7": "county",
    }
    assert dict(QCEW_LEVELS) == {
        **{
            f"{digit}{depth}": (geography, level)
            for digit, geography in geographies.items()
            for depth, level in enumerate(levels)
        },
        "30": ("csa", "total"),
        "80": ("microsa", "total"),
    }
    assert len(QCEW_LEVELS) == 38
    assert QCEW_LEFT_OUT == ("91", "92", "93", "94", "95", "96")
    assert QCEW_LEVELS["51"] == ("state", "ownership_total")
    assert QCEW_LEVELS["44"] == ("msa", "sector")


def test_qcew_periods_are_the_periods_of_each_single_file(seeded: Execute) -> None:
    with open_lake() as con:
        assert qcew_periods(con, "quarterly") == PERIODS["quarterly"]
        assert qcew_periods(con, "annual") == PERIODS["annual"]  # no annual file of 2026 yet


def test_qcew_periods_refuses_a_lake_qcew_was_never_fetched_into(lake: Execute) -> None:
    with (
        open_lake() as con,
        pytest.raises(ValueError, match=r"nothing to build, .*qcew\.annual_singlefile is empty"),
    ):
        qcew_periods(con, "annual")


def test_build_qcew_builds_every_seeded_row_and_value_and_passes_its_checks(
    seeded: Execute,
) -> None:
    with open_lake() as con:
        for table, target in QCEW_TABLES.items():
            for period in PERIODS[target.grain]:
                lf: pl.LazyFrame = build_qcew(con, table, period)
                assert lf.collect_schema() == target.schema
                got: pl.DataFrame = lf.collect()
                assert got.drop(LINEAGE).rows() == EXPECTED.get((table, period), []), (
                    table,
                    period,
                )
                if got.is_empty():
                    continue
                assert got[EFFECTIVE_DATE].unique().to_list() == [EFFECTIVE[period]]
                # the data file's vintage, never the titles' (stamped as the 2025 files are)
                assert got.select(AS_AT_DATE, SOURCED_AT).unique().rows() == [VINTAGES[period.year]]
                qcew_checks(con, table, period, got)  # raises unless every one holds


def test_every_seeded_cell_lands_in_one_table_or_is_a_rollup_or_a_filler(seeded: Execute) -> None:
    # the row rules, counted from the seed rather than from EXPECTED: the rollups 91-96 land in no
    # table, nor do "-" rows and the published all-zero quarterly row; every other cell, once
    landed: list[tuple[object, ...]] = []
    with open_lake() as con:
        for table, target in QCEW_TABLES.items():
            for period in PERIODS[target.grain]:
                got = build_qcew(con, table, period).collect()
                landed += [
                    (
                        period.year,
                        period.qtr,
                        row.get("area_code", "US000"),
                        row.get("ownership_code", "0"),
                        row.get("industry_code", "10"),
                    )
                    for row in got.iter_rows(named=True)
                ]
    kept: list[tuple[object, ...]] = [
        (c.year, c.qtr, c.area_fips, c.own_code, c.industry_code)
        for c in (*QUARTERLY, *ANNUAL)
        if c.agglvl_code not in QCEW_LEFT_OUT
        and c.disclosure_code != "-"
        and not (c.qtr != "A" and c.disclosure_code is None and set(c.measures) == {0})
    ]
    assert sorted(landed, key=str) == sorted(kept, key=str)
    assert len(QUARTERLY) + len(ANNUAL) - len(kept) == 3 + 1 + 2 + 1  # rollups, "-", all-zero


def test_preliminary_is_the_latest_year_of_the_quarterly_file(seeded: Execute) -> None:
    with open_lake() as con:
        assert (
            build_qcew(con, "qcew.county_quarterly", Q(2025, "1"))
            .collect()["preliminary"]
            .to_list()
            == [False] * 5
        )
        assert (
            build_qcew(con, "qcew.county_annual", Q(2025, "A")).collect()["preliminary"].to_list()
            == [False] * 4
        )
    # before the 2026 Q1 file lands, 2025 is the latest year: its quarters and its annual averages
    seeded("delete from lake.raw.bls.qcew.qtrly_singlefile where year = 2026")
    with open_lake() as con:
        assert (
            build_qcew(con, "qcew.county_quarterly", Q(2025, "1"))
            .collect()["preliminary"]
            .to_list()
            == [True] * 5
        )
        assert (
            build_qcew(con, "qcew.county_annual", Q(2025, "A")).collect()["preliminary"].to_list()
            == [True] * 4
        )
        assert build_qcew(con, "qcew.county_annual", Q(2024, "A")).collect()[
            "preliminary"
        ].to_list() == [False]


def test_build_qcew_refuses_a_period_of_the_other_grain(seeded: Execute) -> None:
    with open_lake() as con:
        with pytest.raises(ValueError, match=r"county_annual: .* is not a period of its annual"):
            build_qcew(con, "qcew.county_annual", Q(2025, "1"))
        with pytest.raises(ValueError, match=r"csa_quarterly: .* not a period of its quarterly"):
            build_qcew(con, "qcew.csa_quarterly", Q(2025, "A"))


def test_write_qcew_replaces_its_period_idempotently_and_keeps_the_others(
    seeded: Execute,
) -> None:
    table: QcewTable = "qcew.county_quarterly"
    with open_lake("write") as con:
        assert write_qcew(con, table, Q(2025, "2"), build_qcew(con, table, Q(2025, "2"))) == 1
    seeded(  # 2025 Q2 changes in raw after it was built: only a rebuild of that quarter shows it
        "update lake.raw.bls.qcew.qtrly_singlefile set qtrly_estabs = 13 "
        "where year = 2025 and qtr = '2' and area_fips = '56045'"
    )
    with open_lake("write") as con:
        for _ in range(2):
            assert write_qcew(con, table, Q(2025, "1"), build_qcew(con, table, Q(2025, "1"))) == 5
        built: pl.DataFrame = build_qcew(con, table, Q(2025, "1")).collect()
    written: pl.DataFrame = _written(table)
    assert written.filter(quarter=2).drop(LINEAGE).rows() == EXPECTED[table, Q(2025, "2")]
    assert_frame_equal(written.filter(quarter=1), built)
    assert len(written) == 6


def test_a_metro_code_builds_on_each_years_delineation_under_its_current_title(
    seeded: Execute,
) -> None:
    # C1906 is an MSA on the Dec 2003 (to 2012) and Feb 2013 (to 2023) delineations, with industry
    # detail, and a MicroSA on the Jul 2023 one (from 2024); area_titles holds one title per code,
    # BLS's current, whose suffix names the MicroSA for every year. The rows are Abilene's (C1018),
    # copied under C1906.
    seeded(
        "insert into lake.raw.bls.qcew.area_titles by name select * replace "
        "('C1906' as area_fips, 'Cumberland, MD-WV MicroSA' as area_title) "
        "from lake.raw.bls.qcew.area_titles where area_fips = 'C1018'"
    )
    seeded(
        "insert into lake.raw.bls.qcew.annual_singlefile by name select a.* replace (y as year, "
        "'C1906' as area_fips, l as agglvl_code, make_date(y + 1, 6, 1) as dd_effective_date, "
        "'qcew.' || y || '_annual_singlefile' as filename) "
        "from lake.raw.bls.qcew.annual_singlefile a join (values (1990, '40', 2025, '40'), "
        "(1990, '44', 2024, '44'), (2012, '40', 2025, '40'), (2013, '40', 2025, '40'), "
        "(2024, '80', 2025, '40')) v(y, l, from_year, from_level) "
        "on year = from_year and agglvl_code = from_level where area_fips = 'C1018'"
    )
    with open_lake("write") as con:
        for table, period in (
            *(("qcew.msa_annual", Q(year, "A")) for year in (1990, 2012, 2013)),
            ("qcew.microsa_annual", Q(2024, "A")),
        ):
            write_qcew(con, table, period, build_qcew(con, table, period))  # checks pass
    cumberland: tuple[object, ...] = ("C1906", "19060", "Cumberland, MD-WV", True)
    measures: tuple[int, ...] = (4950, 70500, 3600000000, 1050000000, 14000000, 982, 51064)
    assert _written("qcew.msa_annual").filter(area_code="C1906").drop(LINEAGE).rows() == [
        (1990, False, *cumberland, *ALL, "40", *measures),
        (1990, False, *cumberland, *PRIVATE, "31-33", "Manufacturing", "sector", "44",
         90, 3100, 190000000, 70000000, 900000, 1179, 61290),
        (2012, False, *cumberland, *ALL, "40", *measures),
        (2013, False, *cumberland, *ALL, "40", *measures),
    ]  # fmt: skip
    assert _written("qcew.microsa_annual").drop(LINEAGE).rows() == [
        (2024, False, "C1906", "Cumberland, MD-WV", True, *measures)
    ]


def test_write_qcew_refuses_a_drifted_frame_and_an_empty_build(seeded: Execute) -> None:
    with open_lake("write") as con:
        lf = build_qcew(con, "qcew.county_annual", Q(2025, "A")).with_columns(
            pl.col("avg_annual_pay").cast(pl.Float64)
        )
        with pytest.raises(ValueError, match=r"county_annual: the build has drifted") as e:
            write_qcew(con, "qcew.county_annual", Q(2025, "A"), lf)
        assert "'avg_annual_pay': Float64" in str(e.value)
        write_qcew(
            con, "qcew.csa_annual", Q(2025, "A"), build_qcew(con, "qcew.csa_annual", Q(2025, "A"))
        )
        with pytest.raises(ValueError, match=r"nothing to write, raw\.bls\.qcew holds no cell"):
            write_qcew(
                con,
                "qcew.csa_annual",
                Q(2024, "A"),
                build_qcew(con, "qcew.csa_annual", Q(2024, "A")),
            )
    assert _written("qcew.county_annual").is_empty()
    assert len(_written("qcew.csa_annual")) == 1


@pytest.mark.parametrize(
    ("table", "break_raw", "offending"),
    [
        (
            "qcew.msa_quarterly",
            ["delete from lake.raw.bls.qcew.area_titles where area_fips = 'C1018'"],
            '"area_code":"C1018","metro_code":"10180","area_name":null,"in_us_total":null',
        ),
        (
            "qcew.county_quarterly",
            ["delete from lake.raw.bls.qcew.industry_titles where industry_code = '236'"],
            '"industry_code":"236","industry_name":null,"aggregation_level":"naics3"',
        ),
        (  # a CBSA title whose state list does not parse: is it in the U.S. total?
            "qcew.msa_quarterly",
            [
                (
                    "update lake.raw.bls.qcew.area_titles set area_title = 'Abilene MSA' "
                    "where area_fips = 'C1018'"
                )
            ],
            '"area_code":"C1018","metro_code":"10180","area_name":"Abilene","in_us_total":null',
        ),
        (  # an MSA code that is not C + 4 digits carries no CBSA code
            "qcew.msa_quarterly",
            [
                (
                    "update lake.raw.bls.qcew.area_titles set area_fips = 'C101A' "
                    "where area_fips = 'C1018'"
                ),
                (
                    "update lake.raw.bls.qcew.qtrly_singlefile set area_fips = 'C101A' "
                    "where area_fips = 'C1018'"
                ),
            ],
            '"area_code":"C101A","metro_code":null,"area_name":"Abilene, TX"',
        ),
        (  # an own_code outside QcewOwnership
            "qcew.county_quarterly",
            [
                (
                    "update lake.raw.bls.qcew.qtrly_singlefile set own_code = '4' "
                    "where area_fips = '56999'"
                )
            ],
            '"ownership_code":"4","ownership":null',
        ),
        (  # a suppressed CSA total: never in 2001-2026, and its measures are not null
            "qcew.csa_quarterly",
            [
                (
                    "update lake.raw.bls.qcew.qtrly_singlefile set disclosure_code = 'N', "
                    "month1_emplvl = 0, month2_emplvl = 0, month3_emplvl = 0, "
                    "total_qtrly_wages = 0, "
                    "taxable_qtrly_wages = 0, qtrly_contributions = 0, avg_wkly_wage = 0 "
                    "where area_fips = 'CS122'"
                )
            ],
            (
                '"area_code":"CS122","area_name":"Atlanta--Athens-Clarke County--Sandy Springs, '
                'GA-AL","in_us_total":true,"establishments":140200,"employment_month1":null'
            ),
        ),
    ],
)
def test_a_missing_label_fails_labels_found_and_keeps_the_previous_rows(
    seeded: Execute, table: QcewTable, break_raw: list[str], offending: str
) -> None:
    period: QcewPeriod = Q(2025, "1")
    with open_lake("write") as con:
        write_qcew(con, table, period, build_qcew(con, table, period))
    for sql in break_raw:
        seeded(sql)
    with open_lake("write") as con:
        with pytest.raises(AssertionError, match=f"{table} failed check labels_found") as e:
            write_qcew(con, table, period, build_qcew(con, table, period))
        assert offending in str(e.value)
    assert _written(table).drop(LINEAGE).rows() == EXPECTED[table, period]


@pytest.mark.parametrize(
    ("table", "period", "duplicate", "offending"),
    [
        (  # DuckLake has no UNIQUE, so nothing stops a title landing twice
            "qcew.county_quarterly",
            Q(2025, "1"),
            (
                "insert into lake.raw.bls.qcew.industry_titles "
                "from lake.raw.bls.qcew.industry_titles where industry_code = '236'"
            ),
            (
                '{"year":2025,"quarter":1,"area_code":"56045","ownership_code":"5",'
                '"industry_code":"236","rows":2}\n'
            ),
        ),
        (  # nor a cell twice in its yearly file
            "qcew.national_annual",
            Q(2025, "A"),
            (
                "insert into lake.raw.bls.qcew.annual_singlefile "
                "from lake.raw.bls.qcew.annual_singlefile "
                "where area_fips = 'US000' and own_code = '0'"
            ),
            '{"year":2025,"ownership_code":"0","industry_code":"10","rows":2}\n',
        ),
    ],
)
def test_a_repeated_row_fails_unique_key(
    seeded: Execute, table: QcewTable, period: QcewPeriod, duplicate: str, offending: str
) -> None:
    seeded(duplicate)
    with open_lake("write") as con:
        with pytest.raises(AssertionError, match=f"{table} failed check unique_key") as e:
            write_qcew(con, table, period, build_qcew(con, table, period))
        assert str(e.value).endswith(f"(up to 5):\n{offending}")
    assert _written(table).is_empty()


def test_a_build_that_is_not_its_periods_cells_fails_rows_reconcile(seeded: Execute) -> None:
    table: QcewTable = "qcew.county_quarterly"
    with open_lake("write") as con:
        built: pl.DataFrame = build_qcew(con, table, Q(2025, "1")).collect()
        for wrong, offending in (
            (  # a row lost
                built.filter(pl.col("area_code") != "56999"),
                (
                    '{"year":2025,"quarter":1,"area_code":"56999","ownership_code":"0",'
                    '"industry_code":"10","problem":"in raw.bls.qcew, not built"}\n'
                ),
            ),
            (  # a row extra: a cell raw does not hold
                pl.concat([built, built.head(1).with_columns(area_code=pl.lit("56001"))]),
                (
                    '{"year":2025,"quarter":1,"area_code":"56001","ownership_code":"5",'
                    '"industry_code":"236","problem":"built, not in raw.bls.qcew"}\n'
                ),
            ),
            (  # a value BLS published, nulled
                built.with_columns(
                    employment_month2=pl.when(pl.col("area_code") != "56999").then(
                        pl.col("employment_month2")
                    )
                ),
                (
                    "employment values as raw.bls.qcew publishes there (a disclosed value "
                    'nulled). Offending rows (up to 5):\n{"built":11,"published":12}\n'
                ),
            ),
            (  # another period's build
                build_qcew(con, table, Q(2025, "2")).collect(),
                (
                    '{"year":2025,"quarter":1,"area_code":"56045","ownership_code":"5",'
                    '"industry_code":"236","problem":"in raw.bls.qcew, not built"}\n'
                ),
            ),
        ):
            with pytest.raises(AssertionError, match=f"{table} failed check rows_reconcile") as e:
                write_qcew(con, table, Q(2025, "1"), wrong.lazy())
            assert offending in str(e.value)
    assert _written(table).is_empty()


@pytest.mark.parametrize(
    ("table", "period", "restamp", "offending"),
    [
        (  # not the first of the month
            "qcew.state_quarterly",
            Q(2025, "1"),
            "dd_effective_date = date '2025-08-02' where year = 2025 and area_fips = '56000'",
            (
                '{"year":2025,"quarter":1,"area_code":"56000","ownership_code":"0",'
                '"industry_code":"10","dd_effective_date":"2025-08-02"}\n'
            ),
        ),
        (  # Q2 stamped as Q1 is
            "qcew.msa_quarterly",
            Q(2025, "2"),
            "dd_effective_date = date '2025-08-01' where year = 2025 and area_fips = 'C1018'",
            (
                '{"year":2025,"quarter":2,"area_code":"C1018","ownership_code":"5",'
                '"industry_code":"10","dd_effective_date":"2025-08-01"}\n'
            ),
        ),
        # Q3 and Q4 are released in the next year: March and June
        (
            "qcew.county_quarterly",
            Q(2002, "3"),
            "qtr = '3', dd_effective_date = date '2003-03-01' where year = 2002",
            None,
        ),
        (
            "qcew.county_quarterly",
            Q(2002, "4"),
            "qtr = '4', dd_effective_date = date '2003-06-01' where year = 2002",
            None,
        ),
        (
            "qcew.county_quarterly",
            Q(2002, "4"),
            "qtr = '4', dd_effective_date = date '2003-03-01' where year = 2002",
            (
                '{"year":2002,"quarter":4,"area_code":"56045","ownership_code":"5",'
                '"industry_code":"10","dd_effective_date":"2003-03-01"}\n'
                '{"year":2002,"quarter":4,"area_code":"56045","ownership_code":"5",'
                '"industry_code":"31-33","dd_effective_date":"2003-03-01"}\n'
            ),
        ),
        (  # the reference year's own June, not the next
            "qcew.national_annual",
            Q(2025, "A"),
            (
                "dd_effective_date = date '2025-06-01' where year = 2025 and area_fips = 'US000' "
                "and own_code = '0'"
            ),
            (
                '{"year":2025,"ownership_code":"0","industry_code":"10",'
                '"dd_effective_date":"2025-06-01"}\n'
            ),
        ),
    ],
)
def test_an_effective_date_off_its_release_month_fails_effective_matches_period(
    seeded: Execute, table: QcewTable, period: QcewPeriod, restamp: str, offending: str | None
) -> None:
    grain: QcewGrain = QCEW_TABLES[table].grain
    seeded(f"update {QCEW_FILES[QCEW_SOURCES[grain]].name} set {restamp}")  # noqa: S608
    with open_lake("write") as con:
        if offending is None:
            assert write_qcew(con, table, period, build_qcew(con, table, period)) == 2
        else:
            with pytest.raises(
                AssertionError, match=f"{table} failed check effective_matches_period"
            ) as e:
                write_qcew(con, table, period, build_qcew(con, table, period))
            assert str(e.value).endswith(f"(up to 5):\n{offending}")
            assert _written(table).is_empty()


@pytest.mark.parametrize(
    ("check", "break_raw", "offending"),
    [
        (  # a by-size level, which the single files never held: no table would take it
            "levels_known",
            (
                "insert into lake.raw.bls.qcew.qtrly_singlefile "
                "select * replace ('21' as agglvl_code) from lake.raw.bls.qcew.qtrly_singlefile "
                "where year = 2025 and qtr = '1' and agglvl_code = '10'"
            ),
            '{"agglvl_code":"21"}\n',
        ),
        (  # a disclosure marker the null rule would read as published
            "disclosure_domain",
            (
                "update lake.raw.bls.qcew.qtrly_singlefile set disclosure_code = 'X' "
                "where area_fips = '56999'"
            ),
            (
                '"area_fips":"56999","own_code":"0","industry_code":"10","agglvl_code":"70",'
                '"disclosure_code":"X"}\n'
            ),
        ),
        (  # a suppressed row carrying a value the null rule would discard
            "suppressed_zero",
            (
                "update lake.raw.bls.qcew.qtrly_singlefile set month2_emplvl = 7 "
                "where year = 2025 and qtr = '1' and disclosure_code = 'N' and area_fips = '56045'"
            ),
            (
                '"area_fips":"56045","own_code":"5","industry_code":"31-33","agglvl_code":"74",'
                '"month1_emplvl":0,"month2_emplvl":7,'
            ),
        ),
    ],
)
def test_an_assumption_about_raw_that_breaks_fails_its_check(
    seeded: Execute, check: str, break_raw: str, offending: str
) -> None:
    table: QcewTable = "qcew.county_quarterly"
    seeded(break_raw)
    with open_lake("write") as con:
        with pytest.raises(AssertionError, match=f"{table} failed check {check}") as e:
            write_qcew(con, table, Q(2025, "1"), build_qcew(con, table, Q(2025, "1")))
        assert offending in str(e.value)
    assert _written(table).is_empty()


def test_a_suppressed_row_with_establishments_before_2004_fails_suppressed_zero(
    seeded: Execute,
) -> None:
    # the build nulls an N row's establishments before 2004, so a count there would be lost
    table: QcewTable = "qcew.county_quarterly"
    seeded(
        "update lake.raw.bls.qcew.qtrly_singlefile set qtrly_estabs = 7 "
        "where year = 2002 and disclosure_code = 'N' and area_fips = '56045'"
    )
    with open_lake("write") as con:
        with pytest.raises(AssertionError, match=f"{table} failed check suppressed_zero") as e:
            write_qcew(con, table, Q(2002, "1"), build_qcew(con, table, Q(2002, "1")))
        assert '"industry_code":"31-33","agglvl_code":"74","qtrly_estabs":7,' in str(e.value)
    assert _written(table).is_empty()


def test_describe_accepts_the_raw_qcew_tables(
    seeded: Execute, logs: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    cli.app(["bls", "describe", *QCEW_FILES], result_action="return_value")
    out: list[str] = capsys.readouterr().out.splitlines()
    assert [line.split()[:3] for line in out] == [
        [QCEW_FILES[file].name, f"{len(RAW[file]):,}", "rows"] for file in QCEW_FILES
    ]
    assert logs == []


def test_build_writes_the_named_qcew_tables_period_by_period(
    seeded: Execute, logs: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    cli.app(
        ["bls", "build", "qcew.county_quarterly", "qcew.county_annual"],
        result_action="return_value",
    )
    assert logs == []
    assert [line.split() for line in capsys.readouterr().out.splitlines()] == [
        ["lake.data.bls.qcew.county_quarterly", "2002", "Q1", "2", "rows"],
        ["lake.data.bls.qcew.county_quarterly", "2025", "Q1", "5", "rows"],
        ["lake.data.bls.qcew.county_quarterly", "2025", "Q2", "1", "rows"],
        ["lake.data.bls.qcew.county_quarterly", "2026", "Q1", "1", "rows"],
        ["lake.data.bls.qcew.county_annual", "2003", "1", "rows"],
        ["lake.data.bls.qcew.county_annual", "2004", "1", "rows"],
        ["lake.data.bls.qcew.county_annual", "2024", "1", "rows"],
        ["lake.data.bls.qcew.county_annual", "2025", "4", "rows"],
    ]
    for table in ("qcew.county_quarterly", "qcew.county_annual"):
        target = QCEW_TABLES[table]
        written: pl.DataFrame = _written(table)
        assert written.drop(LINEAGE).rows() == [
            row for period in PERIODS[target.grain] for row in EXPECTED.get((table, period), [])
        ]


def test_build_with_year_builds_only_that_years_periods(
    seeded: Execute, logs: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    cli.app(
        ["bls", "build", "qcew.county_quarterly", "--year", "2025"], result_action="return_value"
    )
    assert logs == []
    assert [line.split()[1:3] for line in capsys.readouterr().out.splitlines()] == [
        ["2025", "Q1"],
        ["2025", "Q2"],
    ]


def _preliminary(table: QcewTable) -> list[tuple[object, ...]]:
    """``(year, preliminary, rows)`` of ``table`` in the lake."""
    return sorted(_written(table).group_by("year", "preliminary").len().rows())


def test_build_resets_a_stale_preliminary_whatever_year_and_tables_it_builds(
    seeded: Execute, logs: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    # built before the 2026 file lands, 2025 is the latest year: preliminary, quarterly and annual
    seeded("delete from lake.raw.bls.qcew.qtrly_singlefile where year = 2026")
    cli.app(
        ["bls", "build", "qcew.county_quarterly", "qcew.county_annual"],
        result_action="return_value",
    )
    assert _preliminary("qcew.county_quarterly") == [(2002, False, 2), (2025, True, 6)]
    assert _preliminary("qcew.county_annual")[-1] == (2025, True, 4)
    capsys.readouterr()
    with open_lake("write") as con:  # the 2026 file lands
        con.register(
            "src", RAW["qcew.qtrly_singlefile"].lazy().filter(year=2026).collect_batches(lazy=True)
        )
        con.execute("insert into lake.raw.bls.qcew.qtrly_singlefile by name from src")
        con.unregister("src")
    # one year of one table rebuilt: 2025 turns final there and in the annual table not named
    cli.app(
        ["bls", "build", "qcew.county_quarterly", "--year", "2026"], result_action="return_value"
    )
    assert logs == []
    assert [line.split() for line in capsys.readouterr().out.splitlines()] == [
        ["lake.data.bls.qcew.county_quarterly", "2026", "Q1", "1", "rows"],
        ["lake.data.bls.qcew.county_quarterly", "preliminary", "reset", "6", "rows"],
        ["lake.data.bls.qcew.county_annual", "preliminary", "reset", "4", "rows"],
    ]
    assert _preliminary("qcew.county_quarterly") == [
        (2002, False, 2),
        (2025, False, 6),
        (2026, True, 1),
    ]
    assert {p for _, p, _ in _preliminary("qcew.county_annual")} == {False}


def test_a_rebuild_deletes_a_period_raw_no_longer_holds(
    seeded: Execute, logs: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    cli.app(["bls", "build", "qcew.county_quarterly"], result_action="return_value")
    seeded("delete from lake.raw.bls.qcew.qtrly_singlefile where year = 2025 and qtr = '2'")
    capsys.readouterr()
    cli.app(["bls", "build", "qcew.county_quarterly"], result_action="return_value")
    assert logs == []
    assert [line.split()[1:] for line in capsys.readouterr().out.splitlines()] == [
        ["2002", "Q1", "2", "rows"],
        ["2025", "Q1", "5", "rows"],
        ["2026", "Q1", "1", "rows"],
        ["2025", "Q2", "deleted", "1", "rows"],
    ]
    assert sorted(_written("qcew.county_quarterly").select("year", "quarter").unique().rows()) == [
        (2002, 1),
        (2025, 1),
        (2026, 1),
    ]


def test_an_annual_build_without_the_quarterly_file_says_it_needs_it(
    seeded: Execute, logs: list[str]
) -> None:
    seeded("delete from lake.raw.bls.qcew.qtrly_singlefile")
    with pytest.raises(SystemExit, match=r"^1 of 1 tables failed: qcew\.csa_annual$"):
        cli.app(["bls", "build", "qcew.csa_annual"])
    assert logs[0] == (
        "qcew.csa_annual 2003: ValueError: lake.data.bls.qcew.csa_annual: preliminary is read "
        "from the quarterly single file, which every QCEW table needs, the annual ones too: qcew "
        "quarterly: nothing to build, lake.raw.bls.qcew.qtrly_singlefile is empty"
    )
    assert logs[-1].startswith(
        "qcew.csa_annual: ValueError: lake.data.bls.qcew.csa_annual: preliminary is read "
    )


def test_a_bare_build_leaves_qcew_alone(
    seeded: Execute, logs: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    cli.app(["bls", "build"], result_action="return_value")  # QCEW is opt-in, as its fetch is
    assert logs == []
    assert {line.split()[0] for line in capsys.readouterr().out.splitlines()} == {
        *(t.name for t in OEWS_TABLES.values()),
        OEWS_SERIES.name,
        "lake.data.bls.ces.monthly",
        "lake.data.bls.ces.annual",
        "lake.data.bls.ces.diffusion",
        "lake.data.bls.ces.collection_rates",
        *(t.name for t in SAE_TABLES.values()),
    }
    for table in QCEW_TABLES:
        assert _written(table).is_empty()


def test_build_logs_a_failed_period_builds_the_others_and_exits_1(
    seeded: Execute, logs: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    seeded("delete from lake.raw.bls.qcew.area_titles where area_fips = '56999'")  # 2025 Q1 only
    with pytest.raises(SystemExit, match=r"^1 of 2 tables failed: qcew\.county_quarterly$"):
        cli.app(["bls", "build", "qcew.county_quarterly", "qcew.county_annual"])
    period, year, table = logs  # the period that failed, its year, then its table
    assert period.startswith(
        "qcew.county_quarterly 2025 Q1: AssertionError: lake.data.bls.qcew.county_quarterly "
        "failed check labels_found: "
    )
    assert '"area_code":"56999","area_name":null' in period
    assert year == "qcew.county_quarterly 2025: ValueError: 2025 Q1 failed"
    assert table == "qcew.county_quarterly: ValueError: 1 of 3 years failed: 2025"
    assert [line.split()[:3] for line in capsys.readouterr().out.splitlines()] == [
        ["lake.data.bls.qcew.county_quarterly", "2002", "Q1"],
        ["lake.data.bls.qcew.county_quarterly", "2025", "Q2"],
        ["lake.data.bls.qcew.county_quarterly", "2026", "Q1"],
        *(["lake.data.bls.qcew.county_annual", str(y), "1"] for y in (2003, 2004, 2024)),
        ["lake.data.bls.qcew.county_annual", "2025", "4"],
    ]
    assert len(_written("qcew.county_quarterly")) == 4  # every period but 2025 Q1


def test_build_of_a_qcew_table_never_fetched_exits_1(lake: Execute, logs: list[str]) -> None:
    with pytest.raises(SystemExit, match=r"^1 of 1 tables failed: qcew\.csa_annual$"):
        cli.app(["bls", "build", "qcew.csa_annual"])
    (failure,) = logs
    assert failure.startswith("qcew.csa_annual: ValueError: qcew annual: nothing to build")
