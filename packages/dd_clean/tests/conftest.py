"""Shared fixtures: no pyarrow, a log sink, and a real lake in ``tmp_path`` with raw OEWS rows.

The lake is hatched exactly as ``incubate`` would (the repo's ``egg.sql`` then every ``V*.sql``
migration in order) and the raw tables are written the way ``dd_scrape`` writes them: a polars
frame with the file's exact schema plus the two lineage columns, streamed into a DuckDB ``create
or replace table``. Everything ``dd_clean`` reads is therefore the real catalog, the real DuckLake
and the real dtypes; only the rows are small.
"""

import importlib.abc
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

from dd_scrape.bls import EXTRACTED_AT, LAKE, OE, SRC_MODIFIED_AT, bls_table, file_schema

type Seed = Callable[[str, pl.DataFrame], pl.DataFrame]
"""The ``seed`` fixture: ``seed(name, df)`` replaces the raw table of the BLS file ``name`` with
``df`` (the file's columns only) plus the lineage columns, and returns exactly what it wrote."""
type Execute = Callable[[str], None]
"""The ``lake`` fixture: ``lake(sql)`` runs one statement with the lake attached writable as
``lake``."""
INCUBATOR: Final = Path(__file__).resolve().parents[3] / "incubator"
"""The repo's real egg and migrations: the test lake is hatched exactly as ``incubate`` would."""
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
numbers, every one of the 15 national datatypes, no two equal, so a swapped ``_MEASURES`` entry
moves a value the tests see."""
CALIFORNIA_ALL: Final[Mapping[str, float]] = {
    "01": 18213700.0, "02": 0.0, "03": 38.79, "04": 80690.0, "05": 0.2, "06": 17.28, "07": 20.0,
    "08": 28.0, "09": 47.06, "10": 76.48, "11": 35950.0, "12": 41600.0, "13": 58240.0,
    "14": 97880.0, "15": 159080.0, "16": 1000.0, "17": 1.0,
}  # fmt: skip
"""The same for California's All Occupations: all 17 datatypes (16 and 17, the area-relative
measures, exist only below the nation)."""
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
    # a state: All Occupations with every datatype ...
    *(
        Obs("S", "0600000", "06", "000000", "00--01", "000000", datatype, value, None)
        for datatype, value in CALIFORNIA_ALL.items()
    ),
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
    # a regular nonmetro, and the one whose name does not end in "nonmetropolitan area"
    Obs("M", "0100001", "01", "000000", "00--01", "000000", "01", 92520.0, None),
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
            "footnote_codes": {"01": "1", "02": "3", "05": "3"}.get(
                o.datatype, "2" if o.datatype in {"04", "11", "12", "13", "14", "15"} else None
            ),
            "begin_year": 2025,
            "begin_period": "A01",
            "end_year": 2025,
            "end_period": "A01",
        }
        for o in OBSERVATIONS
    ],
    schema=file_schema(OE, "oe.series"),
)
"""One ``oe.series`` row per observation, its ``series_id`` built as BLS builds it."""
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
        "industry_code": ["000000", "000001", "221111"],
        "industry_name": [
            "Cross-Industry, Private, Federal, State, and Local",
            "Cross-industry, Private Ownership only",
            "Hydroelectric Power Generation",
        ],
        "display_level": [0, 1, 5],
        "selectable": [True, True, True],
        "sort_sequence": [0, 1, 52],
    },
    schema=file_schema(OE, "oe.industry"),
)
"""Real ``oe.industry`` rows."""
SECTOR: Final = pl.DataFrame(
    {"sector_code": ["00--01", "22"], "sector_name": ["Cross-industry", "Utilities"]},
    schema=file_schema(OE, "oe.sector"),
)
"""Real-looking ``oe.sector`` rows."""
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
"""Real-looking ``oe.occupation`` rows: the total and three detailed occupations."""
AREA: Final = pl.DataFrame(
    {
        "state_code": ["00", "06", "66", "48", "01", "39"],
        "area_code": ["0000000", "0600000", "6600000", "0010180", "0100001", "3900002"],
        "areatype_code": ["N", "S", "S", "M", "M", "M"],
        "area_name": [
            "National",
            "California",
            "Guam",
            "Abilene, TX",
            "Northwest Alabama nonmetropolitan area",
            "North Northeastern Ohio nonmetropolitan area (noncontiguous)",
        ],
    },
    schema=file_schema(OE, "oe.area"),
)
"""Real ``oe.area`` rows: the nation, a state, a territory, a metro and two nonmetros."""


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
    """Every test runs without pyarrow, so reads are only ever tested on the Arrow C stream path
    production uses: narwhals' own DuckDB ``collect()`` (pyarrow) fails here, not in production.
    """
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


@pytest.fixture
def lake(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Execute:
    """Hatch the real lake (``egg.sql`` then every ``V<n>__*.sql`` in version order) in
    ``tmp_path`` and chdir there, so ``LAKE`` resolves to it. ``bls.raw`` exists but is empty.
    """
    monkeypatch.chdir(tmp_path)
    (tmp_path / "duckdata").mkdir()
    migrations: list[Path] = sorted(
        INCUBATOR.glob("V*__*.sql"), key=lambda p: int(p.name[1:].partition("__")[0])
    )
    with duckdb.connect() as con:
        for migration in [INCUBATOR / "egg.sql", *migrations]:
            con.execute(migration.read_text(encoding="utf-8"))

    def _execute(sql: str) -> None:
        with duckdb.connect() as con:
            con.execute("set timezone = 'UTC'")
            con.execute("attach ? as lake", [LAKE])
            con.execute(sql)

    return _execute


@pytest.fixture
def seed(lake: Execute) -> Seed:
    """``seed(name, df)``: write ``df`` plus both lineage columns to ``bls_table(name)`` as
    ``dd_scrape`` does (through the Arrow C stream of ``collect_batches``, so no pyarrow) and
    return the stamped frame.
    """

    def _seed(name: str, df: pl.DataFrame) -> pl.DataFrame:
        stamped: pl.DataFrame = df.with_columns(
            pl.lit(EXTRACTED, pl.Datetime("us", "UTC")).alias(EXTRACTED_AT),
            pl.lit(SRC_MODIFIED, pl.Datetime("us", "UTC")).alias(SRC_MODIFIED_AT),
        )
        with duckdb.connect() as con:
            con.execute("attach ? as lake", [LAKE])
            con.register("src", stamped.lazy().collect_batches(lazy=True))
            con.execute(f"create or replace table {bls_table(name)} as from src")
        return stamped

    return _seed


@pytest.fixture
def seeded(seed: Seed) -> Mapping[str, pl.DataFrame]:
    """Every raw OEWS table: real-looking rows in ``oe.series``, ``oe.data.1.AllData`` and the
    mapping tables ``bls.data`` joins (industry, sector, occupation, area), the rest empty but with
    their exact schema. Returns what each table holds, lineage columns included.
    """
    frames: dict[str, pl.DataFrame] = {
        name: pl.DataFrame(schema=file_schema(OE, name)) for name in OE.defaults
    } | {
        "oe.series": SERIES,
        "oe.data.1.AllData": DATA,
        "oe.industry": INDUSTRY,
        "oe.sector": SECTOR,
        "oe.occupation": OCCUPATION,
        "oe.area": AREA,
    }
    return {name: seed(name, df) for name, df in frames.items()}
