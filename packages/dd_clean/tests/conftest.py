"""Shared fixtures: no pyarrow, a log sink, and a real seeded lake in ``tmp_path``.

The lake is hatched once per session as ``incubate`` would (``egg.sql``, then every migration) and
its raw tables are written as ``dd_scrape`` writes them, so ``dd_clean`` reads the real catalog and
dtypes; only the rows are small. Each test gets its own copy: DuckLake's ``data_path`` is relative,
so a copied directory is an independent lake.
"""

import importlib.abc
import shutil
import sys
from collections.abc import Callable, Iterator, Mapping, Sequence
from datetime import UTC, datetime
from importlib.machinery import ModuleSpec
from pathlib import Path
from types import ModuleType
from typing import Final, NamedTuple, override

import duckdb
import polars as pl
import pytest
from loguru import logger

from dd_scrape.bls import CE, EXTRACTED_AT, OE, SRC_MODIFIED_AT, bls_table, file_schema
from duckdata import open_lake

type Execute = Callable[[str], None]
"""The ``lake`` fixture: ``lake(sql)`` runs one statement with the lake attached writable as
``lake``."""
INCUBATOR: Final = Path(__file__).resolve().parents[3] / "incubator"
"""The repo's real egg and migrations."""
EXTRACTED: Final = datetime(2026, 11, 7, 16, 51, 5, tzinfo=UTC)
SRC_MODIFIED: Final = datetime(2026, 5, 15, 14, 0, 0, tzinfo=UTC)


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
numbers, every one of the 15 national datatypes, no two equal, so a swapped ``OEWS_MEASURES`` entry
moves a value the tests see."""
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
"""Real-looking OEWS observations (May 2025, ``A01``): every kind of key ``bls.data`` has, and the
footnotes 4, 5 and 8. Both ``SERIES`` and ``DATA`` are generated from them."""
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
            "footnote_codes": None,  # dd_clean never reads oe.series footnotes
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
        "industry_code": ["000000", "221111"],
        "industry_name": [
            "Cross-Industry, Private, Federal, State, and Local",
            "Hydroelectric Power Generation",
        ],
        "display_level": [0, 5],
        "selectable": [True, True],
        "sort_sequence": [0, 52],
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
        # ... and its diffusion index, a data type with no column
        ("CES3000000021", 2026, "M08", 68.8, None),
        # a detailed industry with a NAICS code, published to 100 jobs
        ("CES6562110001", 2026, "M08", 3058.8, None),
        ("CES6562110010", 2026, "M08", 2430.3, None),
        # total nonfarm: a 3-month average change (no column) alone in its month, so no row ...
        ("CES0000000026", 2026, "M09", 119.0, "P"),
        # ... and the latest month, preliminary
        ("CES0000000001", 2026, "M10", 159293.0, "P"),
        ("CES0000000026", 2026, "M10", 137.0, "P"),
        ("CEU0000000001", 2026, "M10", 160277.0, "P"),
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
"""Real CES observations (all but the lone ``26``): every kind of row ``bls.data`` has, both
adjustments, the footnotes A, B and P, and two data types ``CES_MEASURES`` leaves in ``bls.raw``.
``ce.series`` stays empty: the build never reads it."""
CES_INDUSTRY: Final = pl.DataFrame(
    {
        "industry_code": ["00000000", "05000000", "30000000", "65621100"],
        "naics_code": ["-", "-", "-", "6211"],
        "publishing_status": ["B", "A", "AO", "A"],
        "industry_name": [
            "Total nonfarm",
            "Total private",
            "Manufacturing",
            "Offices of physicians",
        ],
        "display_level": [0, 1, 2, 5],
        "selectable": [True, True, True, True],
        "sort_sequence": [1, 2, 80, 686],
    },
    schema=file_schema(CE, "ce.industry"),
)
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
RAW: Final[Mapping[str, pl.DataFrame]] = {
    name: df.with_columns(
        pl.lit(EXTRACTED, pl.Datetime("us", "UTC")).alias(EXTRACTED_AT),
        pl.lit(SRC_MODIFIED, pl.Datetime("us", "UTC")).alias(SRC_MODIFIED_AT),
    )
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
        | {name: pl.DataFrame(schema=file_schema(CE, name)) for name in CE.defaults}
        | {
            "ce.data.0.AllCESSeries": CES_DATA,
            "ce.industry": CES_INDUSTRY,
            "ce.supersector": CES_SUPERSECTOR,
        }
    ).items()
}
"""Every raw OEWS and CES table of the seeded lake, lineage columns included; the files
``bls.data`` is not built from are empty, with their exact schema."""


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
def hatched(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The seeded lake's ``duckdata`` directory, hatched and filled from ``RAW`` once a session."""
    root: Path = tmp_path_factory.mktemp("hatched")
    (root / "duckdata").mkdir()
    migrations: list[Path] = sorted(
        INCUBATOR.glob("V*__*.sql"), key=lambda p: int(p.name[1:].partition("__")[0])
    )
    with pytest.MonkeyPatch.context() as m:
        m.chdir(root)
        with duckdb.connect() as con:
            for migration in [INCUBATOR / "egg.sql", *migrations]:
                con.execute(migration.read_text(encoding="utf-8"))
            for name, df in RAW.items():
                con.register("src", df.lazy().collect_batches(lazy=True))
                con.execute(f"create or replace table {bls_table(name)} as from src")
                con.unregister("src")
    return root / "duckdata"


@pytest.fixture
def lake(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, hatched: Path) -> Execute:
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
    """``RAW``: what each raw table of the ``lake`` fixture holds, lineage columns included."""
    return RAW
