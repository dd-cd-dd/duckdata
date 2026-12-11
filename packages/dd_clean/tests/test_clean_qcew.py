"""The twelve QCEW tables: the lazy polars build, the checks, the write and the CLI over a lake
seeded with a few hand-written yearly files."""

from collections.abc import Callable, Mapping
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Final, NamedTuple

import polars as pl
import polars.selectors as cs
import pytest

from dd_clean import cli
from dd_clean._polars import read
from dd_clean.bls import (
    QCEW_FILES,
    QCEW_MEASURES,
    QCEW_SOURCES,
    QCEW_TABLES,
    QcewFile,
    QcewGrain,
    QcewPeriod,
    QcewTable,
    build_qcew,
    write_qcew,
)
from dd_scrape.bls import effective_date, stamp
from duckdata import LINEAGE, open_lake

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


@pytest.fixture(scope="module")
def qcew_lake(
    clone: Callable[[tuple[Path, str], Path], str],
    raw_lake: tuple[Path, str],
    tmp_path_factory: pytest.TempPathFactory,
) -> tuple[Path, str]:
    """A clone of ``raw_lake`` with ``RAW`` inserted into V5's (empty) raw QCEW tables, once for
    the module; never written to afterwards (``seeded`` clones it)."""
    root: Path = tmp_path_factory.mktemp("qcew_lake")
    lake: tuple[Path, str] = (root, clone(raw_lake, root))
    with pytest.MonkeyPatch.context() as m:
        m.chdir(root)
        m.setenv("PGDATABASE", lake[1])
        with open_lake("write") as con:
            for file, df in RAW.items():
                con.register("src", df.lazy().collect_batches(lazy=True))
                con.execute(f"insert into {QCEW_FILES[file].name} by name from src")
                con.unregister("src")
    return lake


@pytest.fixture
def seeded(
    enter: Callable[[tuple[Path, str]], Execute],
    tmp_path: Path,
    clone: Callable[[tuple[Path, str], Path], str],
    qcew_lake: tuple[Path, str],
) -> Execute:
    """The ``lake`` fixture, cloned from ``qcew_lake``."""
    return enter((tmp_path, clone(qcew_lake, tmp_path)))


@pytest.fixture
def read_seeded(enter: Callable[[tuple[Path, str]], Execute], qcew_lake: tuple[Path, str]) -> None:
    """``qcew_lake`` itself, for a test that reads it only through ``open_lake()``: as
    ``read_lake``."""
    enter(qcew_lake)


def _written(table: QcewTable) -> pl.DataFrame:
    """Every row ``table`` holds in the lake, in key order."""
    target = QCEW_TABLES[table]
    with open_lake() as con:
        return (
            read(con, target.name, target.schema, columns=target.schema.names())
            .sort(target.key)
            .collect()
        )


def test_write_qcew_writes_every_seeded_row_of_the_twelve_tables(seeded: Execute) -> None:
    with open_lake("write") as con:
        for table, target in QCEW_TABLES.items():
            for period in PERIODS[target.grain]:
                lf: pl.LazyFrame = build_qcew(con, table, period)
                if (table, period) not in EXPECTED:  # e.g. no CSA cell in 2024
                    with pytest.raises(ValueError, match=r"nothing to write, raw\.bls\.qcew holds"):
                        write_qcew(con, table, period, lf)
                    continue
                # the write refuses a drifted schema and runs every check before it replaces
                assert write_qcew(con, table, period, lf) == len(EXPECTED[table, period])
    # each period's write kept the others, and every row carries the lineage of its data file's
    # vintage, never the titles' (stamped as the 2025 files are) nor the write's clock
    for table, target in QCEW_TABLES.items():
        assert _written(table).rows() == [
            (*row, EFFECTIVE[period], *VINTAGES[period.year])
            for period in PERIODS[target.grain]
            for row in EXPECTED.get((table, period), [])
        ], table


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


@pytest.mark.parametrize(
    ("table", "period", "check", "break_raw", "offending"),
    [
        (
            "qcew.county_quarterly",
            Q(2025, "1"),
            "labels_found",
            "delete from lake.raw.bls.qcew.industry_titles where industry_code = '236'",
            '"industry_code":"236","industry_name":null,"aggregation_level":"naics3"',
        ),
        (  # a CBSA title whose state list does not parse: is it in the U.S. total?
            "qcew.msa_quarterly",
            Q(2025, "1"),
            "labels_found",
            (
                "update lake.raw.bls.qcew.area_titles set area_title = 'Abilene MSA' "
                "where area_fips = 'C1018'"
            ),
            '"area_code":"C1018","metro_code":"10180","area_name":"Abilene","in_us_total":null',
        ),
        (  # an MSA code that is not C + 4 digits carries no CBSA code
            "qcew.msa_quarterly",
            Q(2025, "1"),
            "labels_found",
            (
                "update lake.raw.bls.qcew.area_titles set area_fips = 'C101A' "
                "where area_fips = 'C1018'; update lake.raw.bls.qcew.qtrly_singlefile "
                "set area_fips = 'C101A' where area_fips = 'C1018'"
            ),
            '"area_code":"C101A","metro_code":null,"area_name":"Abilene, TX"',
        ),
        (  # an own_code outside QcewOwnership
            "qcew.county_quarterly",
            Q(2025, "1"),
            "labels_found",
            (
                "update lake.raw.bls.qcew.qtrly_singlefile set own_code = '4' "
                "where area_fips = '56999'"
            ),
            '"ownership_code":"4","ownership":null',
        ),
        (  # a suppressed CSA total: never in 2001-2026, and its measures are not null
            "qcew.csa_quarterly",
            Q(2025, "1"),
            "labels_found",
            (
                "update lake.raw.bls.qcew.qtrly_singlefile set disclosure_code = 'N', "
                "month1_emplvl = 0, month2_emplvl = 0, month3_emplvl = 0, total_qtrly_wages = 0, "
                "taxable_qtrly_wages = 0, qtrly_contributions = 0, avg_wkly_wage = 0 "
                "where area_fips = 'CS122'"
            ),
            '"in_us_total":true,"establishments":140200,"employment_month1":null',
        ),
        (  # DuckLake has no UNIQUE, so nothing stops a title landing twice
            "qcew.county_quarterly",
            Q(2025, "1"),
            "unique_key",
            (
                "insert into lake.raw.bls.qcew.industry_titles "
                "from lake.raw.bls.qcew.industry_titles where industry_code = '236'"
            ),
            '"area_code":"56045","ownership_code":"5","industry_code":"236","rows":2}',
        ),
        (  # Q4 is released in June of the next year: March is Q3's
            "qcew.county_quarterly",
            Q(2002, "4"),
            "effective_matches_period",
            (
                "update lake.raw.bls.qcew.qtrly_singlefile "
                "set qtr = '4', dd_effective_date = date '2003-03-01' where year = 2002"
            ),
            '"industry_code":"31-33","dd_effective_date":"2003-03-01"}',
        ),
        (  # the reference year's own June, not the next
            "qcew.national_annual",
            Q(2025, "A"),
            "effective_matches_period",
            (
                "update lake.raw.bls.qcew.annual_singlefile "
                "set dd_effective_date = date '2025-06-01' where year = 2025 and own_code = '0'"
            ),
            '"ownership_code":"0","industry_code":"10","dd_effective_date":"2025-06-01"}',
        ),
        (  # a by-size level, which the single files never held: no table would take it
            "qcew.county_quarterly",
            Q(2025, "1"),
            "levels_known",
            (
                "insert into lake.raw.bls.qcew.qtrly_singlefile "
                "select * replace ('21' as agglvl_code) from lake.raw.bls.qcew.qtrly_singlefile "
                "where year = 2025 and qtr = '1' and agglvl_code = '10'"
            ),
            '{"agglvl_code":"21"}',
        ),
        (  # a disclosure marker the null rule would read as published
            "qcew.county_quarterly",
            Q(2025, "1"),
            "disclosure_domain",
            (
                "update lake.raw.bls.qcew.qtrly_singlefile set disclosure_code = 'X' "
                "where area_fips = '56999'"
            ),
            (
                '"area_fips":"56999","own_code":"0","industry_code":"10","agglvl_code":"70",'
                '"disclosure_code":"X"}'
            ),
        ),
        (  # a suppressed row carrying a value the null rule would discard
            "qcew.county_quarterly",
            Q(2025, "1"),
            "suppressed_zero",
            (
                "update lake.raw.bls.qcew.qtrly_singlefile set month2_emplvl = 7 "
                "where year = 2025 and qtr = '1' and disclosure_code = 'N' and area_fips = '56045'"
            ),
            '"industry_code":"31-33","agglvl_code":"74","month1_emplvl":0,"month2_emplvl":7,',
        ),
        (  # the build nulls an N row's establishments before 2004, so a count there would be lost
            "qcew.county_quarterly",
            Q(2002, "1"),
            "suppressed_zero",
            (
                "update lake.raw.bls.qcew.qtrly_singlefile set qtrly_estabs = 7 "
                "where year = 2002 and disclosure_code = 'N' and area_fips = '56045'"
            ),
            '"industry_code":"31-33","agglvl_code":"74","qtrly_estabs":7,',
        ),
    ],
)
def test_raw_that_breaks_a_rule_fails_its_check_and_keeps_the_previous_rows(
    seeded: Execute,
    *,
    table: QcewTable,
    period: QcewPeriod,
    check: str,
    break_raw: str,
    offending: str,
) -> None:
    previous: list[tuple[object, ...]] = EXPECTED.get((table, period), [])
    with open_lake("write") as con:
        if previous:
            write_qcew(con, table, period, build_qcew(con, table, period))
    seeded(break_raw)
    with open_lake("write") as con:
        with pytest.raises(AssertionError, match=f"{table} failed check {check}") as e:
            write_qcew(con, table, period, build_qcew(con, table, period))
        assert offending in str(e.value)
    assert _written(table).drop(LINEAGE).rows() == previous


def test_q3_and_q4_take_effect_in_march_and_june_of_the_next_year(seeded: Execute) -> None:
    table: QcewTable = "qcew.county_quarterly"
    for qtr, month in (("3", 3), ("4", 6)):
        seeded(
            f"update lake.raw.bls.qcew.qtrly_singlefile set qtr = '{qtr}', "  # noqa: S608
            f"dd_effective_date = date '2003-0{month}-01' where year = 2002"
        )
        with open_lake("write") as con:
            assert write_qcew(con, table, Q(2002, qtr), build_qcew(con, table, Q(2002, qtr))) == 2


@pytest.mark.usefixtures("read_seeded")
def test_a_build_that_is_not_its_periods_cells_fails_rows_reconcile() -> None:
    table: QcewTable = "qcew.county_quarterly"
    with open_lake() as con:  # write_qcew checks before it writes: read only, nothing can land
        built: pl.DataFrame = build_qcew(con, table, Q(2025, "1")).collect()
        for wrong, offending in (
            (  # a row lost
                built.filter(pl.col("area_code") != "56999"),
                (
                    '"area_code":"56999","ownership_code":"0","industry_code":"10",'
                    '"problem":"in raw.bls.qcew, not built"}'
                ),
            ),
            (  # a row extra: a cell raw does not hold
                pl.concat([built, built.head(1).with_columns(area_code=pl.lit("56001"))]),
                (
                    '"area_code":"56001","ownership_code":"5","industry_code":"236",'
                    '"problem":"built, not in raw.bls.qcew"}'
                ),
            ),
            (  # a value BLS published, nulled
                built.with_columns(
                    employment_month2=pl.when(pl.col("area_code") != "56999").then(
                        pl.col("employment_month2")
                    )
                ),
                'nulled). Offending rows (up to 5):\n{"built":11,"published":12}',
            ),
        ):
            with pytest.raises(AssertionError, match=f"{table} failed check rows_reconcile") as e:
                write_qcew(con, table, Q(2025, "1"), wrong.lazy())
            assert offending in str(e.value)
    assert _written(table).is_empty()


@pytest.mark.usefixtures("read_seeded")
def test_describe_accepts_the_raw_qcew_tables(
    logs: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    cli.app(["bls", "describe", *QCEW_FILES], result_action="return_value")
    assert logs == []
    assert [line.split()[:3] for line in capsys.readouterr().out.splitlines()] == [
        [QCEW_FILES[file].name, f"{len(RAW[file]):,}", "rows"] for file in QCEW_FILES
    ]


def test_build_resets_a_stale_preliminary_whatever_year_and_tables_it_builds(
    seeded: Execute, logs: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    # built before the 2026 file lands, 2025 is the latest year: preliminary, quarterly and annual
    seeded("delete from lake.raw.bls.qcew.qtrly_singlefile where year = 2026")
    cli.app(
        ["bls", "build", "qcew.county_quarterly", "qcew.county_annual"],
        result_action="return_value",
    )

    def preliminary(table: QcewTable) -> list[tuple[object, ...]]:
        """``(year, preliminary, rows)`` of ``table`` in the lake."""
        return sorted(_written(table).group_by("year", "preliminary").len().rows())

    assert preliminary("qcew.county_quarterly") == [(2002, False, 2), (2025, True, 6)]
    assert preliminary("qcew.county_annual")[-1] == (2025, True, 4)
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
    assert preliminary("qcew.county_quarterly") == [
        (2002, False, 2),
        (2025, False, 6),
        (2026, True, 1),
    ]
    assert {p for _, p, _ in preliminary("qcew.county_annual")} == {False}


def test_build_writes_the_named_tables_period_by_period_and_a_rebuild_replaces_each(
    seeded: Execute, logs: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    cli.app(
        ["bls", "build", "qcew.county_quarterly", "qcew.county_annual"],
        result_action="return_value",
    )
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
    # a period raw no longer holds is deleted on the rebuild, the rest replaced
    seeded("delete from lake.raw.bls.qcew.qtrly_singlefile where year = 2025 and qtr = '2'")
    cli.app(["bls", "build", "qcew.county_quarterly"], result_action="return_value")
    assert logs == []
    assert [line.split()[1:] for line in capsys.readouterr().out.splitlines()] == [
        ["2002", "Q1", "2", "rows"],
        ["2025", "Q1", "5", "rows"],
        ["2026", "Q1", "1", "rows"],
        ["2025", "Q2", "deleted", "1", "rows"],
    ]
    assert _written("qcew.county_quarterly").drop(LINEAGE).rows() == [
        row
        for period in (Q(2002, "1"), Q(2025, "1"), Q(2026, "1"))
        for row in EXPECTED["qcew.county_quarterly", period]
    ]


def test_a_build_merges_a_compacted_table_into_one_file_with_no_deleted_row(
    seeded: Execute, logs: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    def build() -> list[list[str]]:
        """Build 2026 of ``national_quarterly``; what it printed, less the table name."""
        cli.app(
            ["bls", "build", "qcew.national_quarterly", "--year", "2026"],
            result_action="return_value",
        )
        return [line.split()[1:3] for line in capsys.readouterr().out.splitlines()]

    # a seeded period is a few rows, which DuckLake would inline in the catalog rather than write
    # as a file (at most 10 rows by default): no real period is that small
    seeded(
        "call lake.set_option('data_inlining_row_limit', 0, schema => 'data.bls.qcew', "
        "table_name => 'national_quarterly')"
    )
    assert build() == [["2026", "Q1"]]  # one file: nothing to merge
    # a second period beside it, in a file of its own
    seeded(
        "insert into lake.data.bls.qcew.national_quarterly select * replace (2025 as year, "
        "2 as quarter, false as preliminary) from lake.data.bls.qcew.national_quarterly"
    )
    # the rebuild drops 2026's file whole and merges the new one with 2025's; the next deletes
    # 2026 out of that merged file, which is rewritten without it, then merged again
    for merged in ("2", "3"):
        assert build() == [["2026", "Q1"], ["compacted", merged]]
        with open_lake() as con:
            assert con.sql(
                "select count(*), count(delete_file) from "
                "ducklake_list_files('lake', 'national_quarterly', schema => 'data.bls.qcew')"
            ).fetchall() == [(1, 0)]
    assert logs == []
    assert sorted(_written("qcew.national_quarterly").drop(LINEAGE, "date").rows()) == sorted(
        (y, q, y == 2026, *row[4:])
        for y, q in ((2025, 2), (2026, 1))
        for row in EXPECTED["qcew.national_quarterly", Q(2026, "1")]
    )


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
