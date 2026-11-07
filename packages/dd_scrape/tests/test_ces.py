"""Sinking synthetic CES files (``ce`` and ``sm``) into a real lake: exact schema, null tokens,
LF-only padded mappings.
"""

from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Final

import polars as pl
import pytest

from dd_scrape.bls import (
    CE,
    DATA_SCHEMA,
    EXTRACTED_AT,
    SM,
    SRC_MODIFIED_AT,
    BlsDatabase,
    bls_table,
    sink_bls_to_ducklake,
)

type Lake = Callable[[str], pl.DataFrame]
"""The ``lake`` fixture: ``lake(sql)`` queries the ``tmp_path`` lake, attached as ``lake``."""

AT: Final = datetime(2026, 11, 7, 8, 0, 0, tzinfo=UTC)
MODIFIED: Final = datetime(2026, 10, 14, 12, 30, 0, tzinfo=UTC)
STAMP: Final = {EXTRACTED_AT: pl.Datetime("us", "UTC"), SRC_MODIFIED_AT: pl.Datetime("us", "UTC")}
"""The two lineage columns every bls.raw table ends with, and what they are stamped with here."""


@pytest.mark.parametrize(
    ("db", "name", "series_id"),
    [
        (CE, "ce.data.0.AllCESSeries", "CES0000000001    "),
        (SM, "sm.data.1.AllData", "SMU53451040000000001          "),
    ],
    ids=["ce", "sm"],
)
def test_sink_data(lake: Lake, tmp_path: Path, db: BlsDatabase, name: str, series_id: str) -> None:
    src: Path = tmp_path / name
    src.write_text(
        "series_id        \tyear\tperiod\t       value\tfootnote_codes\r\n"
        f"{series_id}\t1939\tM01\t       29923\t\r\n"
        f"{series_id}\t2025\tM10\t           -\tA\r\n"
        f"{series_id}\t2025\tM13\t      1234.5\tE,F\r\n",
        newline="",
    )
    assert sink_bls_to_ducklake(db, name, src, extracted_at=AT, src_modified_at=MODIFIED) == 3
    df: pl.DataFrame = lake(f"from {bls_table(name)} order by year, period")
    assert df.schema == pl.Schema({**DATA_SCHEMA, **STAMP})
    assert df[EXTRACTED_AT].to_list() == [AT] * 3
    assert df[SRC_MODIFIED_AT].to_list() == [MODIFIED] * 3
    assert df["series_id"].to_list() == [series_id.strip()] * 3
    assert df["value"].to_list() == [29923.0, None, 1234.5]
    assert df["footnote_codes"].to_list() == [None, "A", "E,F"]
    assert df["year"].to_list() == [1939, 2025, 2025]


@pytest.mark.parametrize("db", [CE, SM], ids=lambda db: db.prefix)
def test_sink_period_lf_only_and_padded(lake: Lake, tmp_path: Path, db: BlsDatabase) -> None:
    src: Path = tmp_path / f"{db.prefix}.period"
    src.write_text(
        "period\tmm\tmonth\nM01\tJAN  \tJanuary             \nM13\tAN13 \tAnnual Average      \n",
        newline="",
    )
    assert (
        sink_bls_to_ducklake(
            db,
            f"{db.prefix}.period",
            src,
            extracted_at=AT,
            src_modified_at=MODIFIED,
        )
        == 2
    )
    df: pl.DataFrame = lake(f"from lake.bls.raw.{db.prefix}_period order by period")
    assert df.schema == pl.Schema({**db.schemas[f"{db.prefix}.period"], **STAMP})
    assert df.drop(EXTRACTED_AT, SRC_MODIFIED_AT).to_dicts() == [
        {"period": "M01", "mm": "JAN", "month": "January"},
        {"period": "M13", "mm": "AN13", "month": "Annual Average"},
    ]


def test_sink_ce_industry_keeps_naics_sentinel(lake: Lake, tmp_path: Path) -> None:
    src: Path = tmp_path / "ce.industry"
    src.write_text(
        "industry_code\tnaics_code\tpublishing_status\tindustry_name\tdisplay_level\tselectable\tsort_sequence\r\n"
        "00000000\t-\tA\tTotal nonfarm\t0\tT\t1\r\n"
        "20236000\t236\tA\tConstruction of buildings\t3\tT\t60\r\n",
        newline="",
    )
    assert (
        sink_bls_to_ducklake(CE, "ce.industry", src, extracted_at=AT, src_modified_at=MODIFIED) == 2
    )
    df: pl.DataFrame = lake("from lake.bls.raw.ce_industry order by sort_sequence")
    assert df.schema == pl.Schema({**CE.schemas["ce.industry"], **STAMP})
    assert df["naics_code"].to_list() == ["-", "236"]  # not a null token here
    assert df["selectable"].to_list() == [True, True]


def test_sink_sm_series(lake: Lake, tmp_path: Path) -> None:
    src: Path = tmp_path / "sm.series"
    src.write_text(
        "series_id                     \tstate_code\tarea_code\tsupersector_code\tindustry_code\t"
        "data_type_code\tseasonal\tbenchmark_year\tfootnote_codes\tbegin_year\tbegin_period\t"
        "end_year\tend_period\r\n"
        "SMS00000000000000021          \t00\t00000\t00\t00000000\t21\tS\t2025\t\t1991\tM01\t"
        "2026\tM09\r\n",
        newline="",
    )
    assert (
        sink_bls_to_ducklake(SM, "sm.series", src, extracted_at=AT, src_modified_at=MODIFIED) == 1
    )
    df: pl.DataFrame = lake("from lake.bls.raw.sm_series")
    assert df.schema == pl.Schema({**SM.schemas["sm.series"], **STAMP})
    assert df.row(0) == (
        "SMS00000000000000021",
        "00",
        "00000",
        "00",
        "00000000",
        "21",
        "S",
        2025,
        None,
        1991,
        "M01",
        2026,
        "M09",
        AT,
        MODIFIED,
    )


def test_sink_rejects_file_of_other_database(lake: Lake, tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="not a ce file"):
        sink_bls_to_ducklake(
            CE,
            "sm.series",
            tmp_path / "sm.series",
            extracted_at=AT,
            src_modified_at=MODIFIED,
        )
    assert lake(
        "select count(*) as n from duckdb_tables() t "
        "join duckdb_schemas() s on t.schema_oid = s.oid "
        "where s.database_name = 'lake' and s.parent_schema = 'bls' and s.schema_name = 'raw'"
    )["n"].to_list() == [0]
