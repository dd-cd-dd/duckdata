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
from typing import Final, override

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
SERIES: Final = pl.DataFrame(
    {
        "series_id": ["OEUN000000000000000000001", "OEUN000000000000000000004"],
        "seasonal": ["U", "U"],
        "areatype_code": ["N", "N"],
        "industry_code": ["000000", "000000"],
        "occupation_code": ["000000", "000000"],
        "datatype_code": ["01", "04"],
        "state_code": ["00", "00"],
        "area_code": ["0000000", "0000000"],
        "sector_code": ["00--01", "00--01"],
        "series_title": [
            "Employment for All Occupations in All Industries in the United States",
            "Annual mean wage for All Occupations in All Industries in the United States",
        ],
        "footnote_codes": ["1", "2"],
        "begin_year": [2025, 2025],
        "begin_period": ["A01", "A01"],
        "end_year": [2025, 2025],
        "end_period": ["A01", "A01"],
    },
    schema=file_schema(OE, "oe.series"),
)
"""Two real ``oe.series`` rows: national employment and annual mean wage, all industries."""
DATA: Final = pl.DataFrame(
    {
        "series_id": [
            "OEUN000000000000000000001",
            "OEUN000000000000000000004",
            "OEUM001018000000015125403",
        ],
        "year": [2025, 2025, 2025],
        "period": ["A01", "A01", "A01"],
        "value": [155495730.0, 69770.0, None],
        "footnote_codes": [None, None, "8"],
    },
    schema=file_schema(OE, "oe.data.1.AllData"),
)
"""Three real ``oe.data.1.AllData`` rows, the last suppressed (``value`` null, footnote 8)."""
INDUSTRY: Final = pl.DataFrame(
    {
        "industry_code": ["000000", "000001"],
        "industry_name": [
            "Cross-Industry, Private, Federal, State, and Local",
            "Cross-industry, Private Ownership only",
        ],
        "display_level": [0, 1],
        "selectable": [True, True],
        "sort_sequence": [0, 1],
    },
    schema=file_schema(OE, "oe.industry"),
)
"""Two real ``oe.industry`` rows."""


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
    """Every raw OEWS table: real rows in ``oe.series``, ``oe.data.1.AllData`` and
    ``oe.industry``, the rest empty but with their exact schema. Returns what each table holds,
    lineage columns included.
    """
    frames: dict[str, pl.DataFrame] = {
        name: pl.DataFrame(schema=file_schema(OE, name)) for name in OE.defaults
    } | {"oe.series": SERIES, "oe.data.1.AllData": DATA, "oe.industry": INDUSTRY}
    return {name: seed(name, df) for name, df in frames.items()}
