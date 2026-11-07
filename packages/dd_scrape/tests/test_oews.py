"""Converting synthetic OEWS files: exact schema, null tokens, strict casts, the quoted occupation
file.
"""

from datetime import UTC, datetime
from pathlib import Path
from typing import Final

import polars as pl
import pytest

from dd_scrape.bls import DATA_SCHEMA, EXTRACTED_AT, OE, SRC_MODIFIED_AT, convert_to_parquet

AT: Final = datetime(2026, 11, 7, 8, 0, 0, tzinfo=UTC)
MODIFIED: Final = datetime(2026, 10, 14, 12, 30, 0, tzinfo=UTC)
STAMP: Final = {EXTRACTED_AT: pl.Datetime("us", "UTC"), SRC_MODIFIED_AT: pl.Datetime("us", "UTC")}
"""The two lineage columns every parquet ends with, and what they are stamped with here."""

DATA: str = (
    "series_id                     \tyear\tperiod\t       value\tfootnote_codes\r\n"
    "OEUM001018000000000000001     \t2025\tA01\t       75070\t\r\n"
    "OEUM001018000000000000002     \t2025\tA01\t         0.0\t\r\n"
    "OEUM001018000000011903203     \t2025\tA01\t           -\t4\r\n"
)


def test_convert_data(tmp_path: Path) -> None:
    (tmp_path / "oe.data.1.AllData").write_text(DATA, newline="")
    assert (
        convert_to_parquet(
            OE,
            "oe.data.1.AllData",
            tmp_path / "oe.data.1.AllData",
            tmp_path / "raw",
            extracted_at=AT,
            src_modified_at=MODIFIED,
        )
        == 3
    )
    df: pl.DataFrame = pl.read_parquet(tmp_path / "raw" / "oe.data.1.AllData.parquet")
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
def test_convert_data_rejects_unexpected_token(tmp_path: Path, bad_row: str, match: str) -> None:
    src: Path = tmp_path / "oe.data.0.Current"
    src.write_text(DATA + bad_row, newline="")
    with pytest.raises(pl.exceptions.PolarsError, match=match):
        convert_to_parquet(
            OE,
            "oe.data.0.Current",
            src,
            tmp_path / "raw",
            extracted_at=AT,
            src_modified_at=MODIFIED,
        )
    assert not (tmp_path / "raw" / "oe.data.0.Current.parquet").exists()  # only its .part sibling


def test_convert_rejects_header_drift(tmp_path: Path) -> None:
    src: Path = tmp_path / "oe.data.1.AllData"
    src.write_text(DATA.replace("period", "periods"), newline="")
    with pytest.raises(ValueError, match=r"columns .* != expected"):
        convert_to_parquet(
            OE,
            "oe.data.1.AllData",
            src,
            tmp_path / "raw",
            extracted_at=AT,
            src_modified_at=MODIFIED,
        )


def test_convert_series_null_footnote_and_ints(tmp_path: Path) -> None:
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
        convert_to_parquet(
            OE, "oe.series", src, tmp_path / "raw", extracted_at=AT, src_modified_at=MODIFIED
        )
        == 2
    )
    df: pl.DataFrame = pl.read_parquet(tmp_path / "raw" / "oe.series.parquet")
    assert df.schema == pl.Schema({**OE.schemas["oe.series"], **STAMP})
    assert df["footnote_codes"].to_list() == ["1", None]
    assert df["sector_code"].to_list() == ["00--01", "00--01"]
    assert df["begin_year"].to_list() == [2025, 2025]


def test_convert_occupation_quoted_and_empty_description(tmp_path: Path) -> None:
    src: Path = tmp_path / "oe.occupation"
    src.write_text(
        "occupation_code\toccupation_name\toccupation_description\tdisplay_level\tselectable\tsort_sequence\r\n"
        "131041\tCompliance Officers\t"
        '"Examine, evaluate, and investigate eligibility, ""permits"" and so on."\t2\tT\t62\r\n'
        "000000\tAll Occupations\t\t0\tF\t0\r\n",
        newline="",
    )
    assert (
        convert_to_parquet(
            OE, "oe.occupation", src, tmp_path / "raw", extracted_at=AT, src_modified_at=MODIFIED
        )
        == 2
    )
    df: pl.DataFrame = pl.read_parquet(tmp_path / "raw" / "oe.occupation.parquet")
    assert df.schema == pl.Schema({**OE.schemas["oe.occupation"], **STAMP})
    assert df["occupation_description"].to_list() == [
        'Examine, evaluate, and investigate eligibility, "permits" and so on.',
        "",  # an empty text field is empty, not null: only NULL_TOKENS columns can be null
    ]
    assert df["selectable"].to_list() == [True, False]
    assert df["sort_sequence"].to_list() == [62, 0]


def test_convert_industry_rejects_unknown_boolean(tmp_path: Path) -> None:
    src: Path = tmp_path / "oe.industry"
    src.write_text(
        "industry_code\tindustry_name\tdisplay_level\tselectable\tsort_sequence\r\n000000\tCross-Industry\t0\tY\t0\r\n",
        newline="",
    )
    with pytest.raises(pl.exceptions.PolarsError):
        convert_to_parquet(
            OE, "oe.industry", src, tmp_path / "raw", extracted_at=AT, src_modified_at=MODIFIED
        )
