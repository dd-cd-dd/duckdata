"""Sinking synthetic OEWS files into a real lake: exact schema, null tokens, strict casts, the
quoted occupation file, replace not append.
"""

from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Final

import polars as pl
import pytest

from dd_scrape.bls import DATA_SCHEMA, EXTRACTED_AT, OE, SRC_MODIFIED_AT, sink_bls_to_ducklake

type Lake = Callable[[str], pl.DataFrame]
"""The ``lake`` fixture: ``lake(sql)`` queries the ``tmp_path`` lake, attached as ``lake``."""

AT: Final = datetime(2026, 11, 7, 8, 0, 0, tzinfo=UTC)
MODIFIED: Final = datetime(2026, 10, 14, 12, 30, 0, tzinfo=UTC)
LATER: Final = datetime(2026, 11, 8, 8, 0, 0, tzinfo=UTC)
STAMP: Final = {EXTRACTED_AT: pl.Datetime("us", "UTC"), SRC_MODIFIED_AT: pl.Datetime("us", "UTC")}
"""The two lineage columns every raw_bls table ends with, and what they are stamped with here."""

DATA: str = (
    "series_id                     \tyear\tperiod\t       value\tfootnote_codes\r\n"
    "OEUM001018000000000000001     \t2025\tA01\t       75070\t\r\n"
    "OEUM001018000000000000002     \t2025\tA01\t         0.0\t\r\n"
    "OEUM001018000000011903203     \t2025\tA01\t           -\t4\r\n"
)


def test_sink_data(lake: Lake, tmp_path: Path) -> None:
    (tmp_path / "oe.data.1.AllData").write_text(DATA, newline="")
    assert (
        sink_bls_to_ducklake(
            OE,
            "oe.data.1.AllData",
            tmp_path / "oe.data.1.AllData",
            extracted_at=AT,
            src_modified_at=MODIFIED,
        )
        == 3
    )
    df: pl.DataFrame = lake("from lake.raw_bls.oe_data_1_alldata")
    assert df.schema == pl.Schema({**DATA_SCHEMA, **STAMP})
    assert df[EXTRACTED_AT].to_list() == [AT] * 3
    assert df[SRC_MODIFIED_AT].to_list() == [MODIFIED] * 3
    assert df.drop(EXTRACTED_AT, SRC_MODIFIED_AT).to_dicts() == [
        {
            "series_id": "OEUM001018000000000000001",
            "year": 2025,
            "period": "A01",
            "value": 75070.0,
            "footnote_codes": None,
        },
        {
            "series_id": "OEUM001018000000000000002",
            "year": 2025,
            "period": "A01",
            "value": 0.0,
            "footnote_codes": None,
        },
        {
            "series_id": "OEUM001018000000011903203",
            "year": 2025,
            "period": "A01",
            "value": None,
            "footnote_codes": "4",
        },
    ]


@pytest.mark.parametrize(
    ("bad_row", "match"),
    [
        ("OEUM001018000000000000001     \t2025\tA01\t        abcd\t\r\n", "value"),
        ("OEUM001018000000000000001     \t20x5\tA01\t       75070\t\r\n", "year"),
        (
            "OEUM001018000000000000001     \t2025\tA01\t            \t\r\n",
            "value",
        ),  # blank is not the null token
    ],
)
def test_sink_data_rejects_unexpected_token(
    lake: Lake, tmp_path: Path, bad_row: str, match: str
) -> None:
    src: Path = tmp_path / "oe.data.0.Current"
    src.write_text(DATA, newline="")
    assert (
        sink_bls_to_ducklake(
            OE, "oe.data.0.Current", src, extracted_at=AT, src_modified_at=MODIFIED
        )
        == 3
    )
    src.write_text(DATA + bad_row, newline="")
    with pytest.raises(pl.exceptions.PolarsError, match=match):
        sink_bls_to_ducklake(
            OE, "oe.data.0.Current", src, extracted_at=LATER, src_modified_at=MODIFIED
        )
    df: pl.DataFrame = lake("from lake.raw_bls.oe_data_0_current")
    assert (df.height, df[EXTRACTED_AT].unique().to_list()) == (3, [AT])  # the earlier sink stands


def test_sink_replaces_the_table(lake: Lake, tmp_path: Path) -> None:
    src: Path = tmp_path / "oe.data.1.AllData"
    src.write_text(DATA, newline="")
    assert (
        sink_bls_to_ducklake(
            OE, "oe.data.1.AllData", src, extracted_at=AT, src_modified_at=MODIFIED
        )
        == 3
    )
    src.write_text(
        DATA.splitlines(keepends=True)[0] + DATA.splitlines(keepends=True)[2], newline=""
    )
    assert (
        sink_bls_to_ducklake(
            OE, "oe.data.1.AllData", src, extracted_at=LATER, src_modified_at=LATER
        )
        == 1
    )
    df: pl.DataFrame = lake("from lake.raw_bls.oe_data_1_alldata")
    assert df.schema == pl.Schema({**DATA_SCHEMA, **STAMP})
    assert df.rows() == [("OEUM001018000000000000002", 2025, "A01", 0.0, None, LATER, LATER)]
    assert lake(
        "select table_name from duckdb_tables() "
        "where database_name = 'lake' and schema_name = 'raw_bls'"
    )["table_name"].to_list() == ["oe_data_1_alldata"]


def test_sink_rejects_header_drift(lake: Lake, tmp_path: Path) -> None:
    src: Path = tmp_path / "oe.data.1.AllData"
    src.write_text(DATA.replace("period", "periods"), newline="")
    with pytest.raises(ValueError, match=r"columns .* != expected"):
        sink_bls_to_ducklake(
            OE,
            "oe.data.1.AllData",
            src,
            extracted_at=AT,
            src_modified_at=MODIFIED,
        )
    assert lake(
        "select count(*) as n from duckdb_tables() "
        "where database_name = 'lake' and schema_name = 'raw_bls'"
    )["n"].to_list() == [0]


def test_sink_series_null_footnote_and_ints(lake: Lake, tmp_path: Path) -> None:
    src: Path = tmp_path / "oe.series"
    src.write_text(
        "series_id                     \tseasonal\tareatype_code\tindustry_code\toccupation_code\t"
        "datatype_code\tstate_code\tarea_code\tsector_code\tseries_title\tfootnote_codes\t"
        "begin_year\tbegin_period\tend_year\tend_period\r\n"
        "OEUM001018000000000000001     \tU\tM\t000000\t000000\t01\t48\t0010180\t00--01\t"
        "Employment for All Occupations\t1\t2025\tA01\t2025\tA01\r\n"
        "OEUM001018000000000000002     \tU\tM\t000000\t000000\t02\t48\t0010180\t00--01\t"
        "Employment percent RSE\t\t2025\tA01\t2025\tA01\r\n",
        newline="",
    )
    assert (
        sink_bls_to_ducklake(OE, "oe.series", src, extracted_at=AT, src_modified_at=MODIFIED) == 2
    )
    df: pl.DataFrame = lake("from lake.raw_bls.oe_series")
    assert df.schema == pl.Schema({**OE.schemas["oe.series"], **STAMP})
    assert df["footnote_codes"].to_list() == ["1", None]
    assert df["sector_code"].to_list() == ["00--01", "00--01"]
    assert df["begin_year"].to_list() == [2025, 2025]


def test_sink_occupation_quoted_and_empty_description(lake: Lake, tmp_path: Path) -> None:
    src: Path = tmp_path / "oe.occupation"
    src.write_text(
        "occupation_code\toccupation_name\toccupation_description\tdisplay_level\tselectable\tsort_sequence\r\n"
        "131041\tCompliance Officers\t"
        '"Examine, evaluate, and investigate eligibility, ""permits"" and so on."\t2\tT\t62\r\n'
        "000000\tAll Occupations\t\t0\tF\t0\r\n",
        newline="",
    )
    assert (
        sink_bls_to_ducklake(OE, "oe.occupation", src, extracted_at=AT, src_modified_at=MODIFIED)
        == 2
    )
    df: pl.DataFrame = lake("from lake.raw_bls.oe_occupation")
    assert df.schema == pl.Schema({**OE.schemas["oe.occupation"], **STAMP})
    assert df["occupation_description"].to_list() == [
        'Examine, evaluate, and investigate eligibility, "permits" and so on.',
        "",  # an empty text field is empty, not null: only NULL_TOKENS columns can be null
    ]
    assert df["selectable"].to_list() == [True, False]
    assert df["sort_sequence"].to_list() == [62, 0]


def test_sink_industry_rejects_unknown_boolean(lake: Lake, tmp_path: Path) -> None:
    src: Path = tmp_path / "oe.industry"
    src.write_text(
        "industry_code\tindustry_name\tdisplay_level\tselectable\tsort_sequence\r\n000000\tCross-Industry\t0\tY\t0\r\n",
        newline="",
    )
    with pytest.raises(pl.exceptions.PolarsError):
        sink_bls_to_ducklake(OE, "oe.industry", src, extracted_at=AT, src_modified_at=MODIFIED)
    assert lake(
        "select count(*) as n from duckdb_tables() "
        "where database_name = 'lake' and schema_name = 'raw_bls'"
    )["n"].to_list() == [0]
