"""Offline tests for the CES descriptors (ce national, sm state and metro): series_id, schemas, invariants."""

from datetime import UTC, datetime
from pathlib import Path
from typing import Final

import polars as pl
import pytest

from dd_scrape.bls import (
    DATA_NULLABLE,
    DATA_SCHEMA,
    CacheMeta,
    Database,
    DataFile,
    InvariantError,
    ListingEntry,
    Prefix,
    convert,
    data_file,
    fetch,
    is_data_file,
    is_table,
    parse_listing,
    schema_of,
)
from dd_scrape.ces import CE, SM, CeSeriesId, SmSeriesId, parse_series_id
from dd_scrape.cli import CesDb
from dd_scrape.schemas import SmTable

SM_VIRGIN_ISLANDS: Final[DataFile] = data_file("sm", "sm.data.49.VirginIslands")
CE_TOTAL_NONFARM: Final[DataFile] = data_file("ce", "ce.data.00a.TotalNonfarm.Employment")

META: Final = CacheMeta(
    url="https://download.bls.gov/pub/time.series/ce/test",
    last_modified="Wed, 14 Oct 2026 12:30:00 GMT",
    content_length=0,
    fetched_at="2026-11-03T00:00:00+00:00",
)
PAD_VALUE: Final = 12
PAD_ID: Final[dict[CesDb, int]] = {"ce": 17, "sm": 30}
"""BLS right-pads ``series_id`` (header and values) to 17 chars in ce and 30 in sm."""
type Row = tuple[str, str, str, str, str]
"""``(series_id, year, period, value, footnote_codes)``"""
_FAILURES: Final = (InvariantError, pl.exceptions.InvalidOperationError, pl.exceptions.ComputeError)


def write(tmp_path: Path, name: str, rows: list[list[str]], eol: str = "\r\n") -> Path:
    """Write a BLS-style file: tab-separated, header first, CRLF unless told otherwise."""
    path: Path = tmp_path / "cache" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes("".join("\t".join(r) + eol for r in rows).encode("ascii"))
    return path


def data_rows(prefix: CesDb, *rows: Row) -> list[list[str]]:
    """``<prefix>.data.*`` rows with BLS padding: series_id right-padded, value left-padded to 12."""
    pad: int = PAD_ID[prefix]
    return [["series_id".ljust(pad), "year", "period", "value".rjust(PAD_VALUE), "footnote_codes"]] + [
        [sid.ljust(pad), year, period, value.rjust(PAD_VALUE), fn] for sid, year, period, value, fn in rows
    ]


# --- series_id ---------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("sid", "expected"),
    [
        ("CES0000000001", CeSeriesId("CE", "S", "00000000", "01")),
        ("CEU00000000C1", CeSeriesId("CE", "U", "00000000", "C1")),
        ("CEU05000000RR", CeSeriesId("CE", "U", "05000000", "RR")),
        ("CES0000000001    ", CeSeriesId("CE", "S", "00000000", "01")),
        ("SMS01000000000000001", SmSeriesId("SM", "S", "01", "00000", "00000000", "01")),
        ("SMU19197802023800001", SmSeriesId("SM", "U", "19", "19780", "20238000", "01")),
        ("SMU19197802023800001          ", SmSeriesId("SM", "U", "19", "19780", "20238000", "01")),
    ],
)
def test_parse_series_id(sid: str, expected: CeSeriesId | SmSeriesId) -> None:
    assert parse_series_id(sid) == expected
    assert "".join(expected) == sid.strip()  # the parts concatenate back to the id


@pytest.mark.parametrize(
    "bad",
    [
        "",
        "CES000000001",  # 12 chars
        "CES00000000001",  # 14 chars
        "CUS0000000001",  # CPI prefix
        "OEUM001018000000000000001",
        "CEX0000000001",  # seasonal must be S or U
        "CES01000000000000001",  # a CE prefix on a 20-char (sm-shaped) id
        "SMS0000000001",  # an SM prefix on a 13-char id
        "CES00000000;1",
    ],
)
def test_parse_series_id_rejects(bad: str) -> None:
    with pytest.raises(ValueError, match="not a CES series_id"):
        parse_series_id(bad)


# --- descriptors -------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("prefix", "name"),
    [
        ("ce", "ce.data.0.AllCESSeries"),
        ("ce", "ce.data.00a.TotalNonfarm.Employment"),
        ("ce", "ce.data.Goog"),
        ("sm", "sm.data.1.AllData"),
        ("sm", "sm.data.59.PrivateSevcProviding.Current"),  # BLS's own spelling, verbatim
        ("sm", "sm.data.99.Atlantis"),  # not (yet) on the server: the pattern accepts it, fetch would 404
        ("oe", "oe.data.0.Current"),
    ],
)
def test_data_file_pattern(prefix: Prefix, name: str) -> None:
    assert is_data_file(name, prefix)
    assert data_file(prefix, name) == name
    assert not any(is_data_file(name, other) for other in ("oe", "ce", "sm") if other != prefix)  # wrong database


@pytest.mark.parametrize(
    "bad",
    [
        "ce.data.",  # nothing after the prefix
        "ce.data",
        "ce.series",  # a fixed table is not a data file
        "ce.datatype",
        "sm.data.1.AllData",  # another database's data file
        "ce.data.0.AllCESSeries ",  # padding
        "ce.data.0/../../etc",  # can never leave the database directory in a URL or cache path
        "ce.data.0.All CES",
        "Ce.data.0.AllCESSeries",
        "",
    ],
)
def test_data_file_rejects(bad: str) -> None:
    assert not is_data_file(bad, "ce")
    with pytest.raises(ValueError, match="not a ce data file"):
        data_file("ce", bad)


@pytest.mark.parametrize(("db", "all_data"), [(CE, "ce.data.0.AllCESSeries"), (SM, "sm.data.1.AllData")])
def test_defaults_are_all_star_series_and_mappings[T: str, F: str](db: Database[T, F], all_data: str) -> None:
    defaults: set[str] = set(db.defaults)
    assert db.all_data == all_data
    assert is_data_file(db.all_data, db.prefix) and db.all_data in defaults
    assert db.series in defaults
    assert {n for n in defaults if is_data_file(n, db.prefix)} == {all_data}  # every other data file is a subset
    assert defaults - {all_data} == set(db.schemas)  # every fixed table is fetched
    assert not any(is_data_file(n, db.prefix) for n in db.schemas)  # and no data file is listed as one
    assert schema_of(db, db.all_data) == (DATA_SCHEMA, DATA_NULLABLE)
    assert schema_of(db, db.series) == (db.schemas[db.series], {"footnote_codes": ""})


def test_schema_of_and_fetch_reject_other_database(tmp_path: Path) -> None:
    """A ``DataFile`` carries no prefix in its type, so handing ``sm.data.1.AllData`` to ``CE`` is well typed and must
    fail at run time before any request is sent."""
    with pytest.raises(ValueError, match="not a ce file"):
        schema_of(CE, SM.all_data)
    with pytest.raises(ValueError, match="not a ce file"):
        list(fetch(CE, [CE.series, SM.all_data], cache=tmp_path, out=tmp_path / "raw"))
    assert not list(tmp_path.iterdir())  # nothing was downloaded or converted, not even ce.series
    assert is_table("sm.data.1.AllData", SM) and not is_table("sm.data.1.AllData", CE)
    assert is_table("ce.series", CE) and not is_table("ce.series", SM)


SM_LISTING: Final = (
    '<pre><A HREF="/pub/time.series/">[To Parent Directory]</A><br><br>'
    ' 6/16/2026  2:05 PM        &lt;dir&gt; <A HREF="/pub/time.series/sm/arcsm/">arcsm</A><br>'
    '10/20/2026  9:00 AM        12644 <A HREF="/pub/time.series/sm/sm.area">sm.area</A><br>'
    '11/30/2017  2:29 PM          585 <A HREF="/pub/time.series/sm/sm.contacts">sm.contacts</A><br>'
    '10/20/2026  9:00 AM    546929070 <A HREF="/pub/time.series/sm/sm.data.1.AllData">sm.data.1.AllData</A><br>'
    '10/20/2026  9:00 AM      1356316 <A HREF="/pub/time.series/sm/sm.data.49.VirginIslands">'
    "sm.data.49.VirginIslands</A><br>"
    '10/20/2026  9:00 AM           12 <A HREF="/pub/time.series/sm/sm.data.99.Atlantis">sm.data.99.Atlantis</A><br>'
    "</pre>"
)


def test_parse_listing_skips_dir_and_finds_data_files() -> None:
    """The listing is the data-file universe: any ``sm.data.*`` row is ``data``, known or not, with no list in code."""
    entries: list[ListingEntry] = parse_listing(SM, SM_LISTING)
    assert [(e.name, e.size, e.kind) for e in entries] == [
        ("sm.area", 12644, "table"),
        ("sm.contacts", 585, "doc"),
        ("sm.data.1.AllData", 546929070, "data"),
        ("sm.data.49.VirginIslands", 1356316, "data"),
        ("sm.data.99.Atlantis", 12, "data"),
    ]
    assert entries[0].modified.astimezone(UTC) == datetime(2026, 10, 20, 14, 0, tzinfo=UTC)
    assert all(is_table(e.name, SM) for e in entries if e.kind in ("table", "data"))
    assert [e.kind for e in parse_listing(CE, SM_LISTING)] == ["unknown"] * 5  # sm names are not ce tables or data


# --- convert: data -----------------------------------------------------------------------------------------------


def test_convert_ce_data(tmp_path: Path) -> None:
    src: Path = write(
        tmp_path,
        "ce.data.0.AllCESSeries",
        data_rows(
            "ce",
            ("CES0000000001", "2026", "M09", "159526", "P"),
            ("CES0000000026", "2026", "M09", "-17", ""),  # 3-month average change can be negative
            ("CES0500000012", "2025", "M10", "-", "A"),  # 2025 lapse in appropriations
            ("CES0000000025", "2026", "M06", "1.2", ""),  # quarterly datatype on a quarter month
            ("CEU0000000001", "2025", "M13", "158000.5", "B"),  # annual average on a U series
            ("CEU00000000C2", "2025", "M10", "73.9", "E,F"),  # multi-code footnote list (real, vintage 2026-10-14)
            ("CES0500000013", "2025", "M10", "-", "A,E"),  # a suppression code anywhere in the list
        ),
    )
    out: Path = tmp_path / "raw"
    assert convert(CE, CE.all_data, src, out, META) == 7
    df: pl.DataFrame = pl.read_parquet(out / "ce.data.0.AllCESSeries.parquet")
    assert df.schema == DATA_SCHEMA
    assert df.get_column("series_id").str.len_chars().unique().to_list() == [13]
    assert df.get_column("value").to_list() == [159526.0, -17.0, None, 1.2, 158000.5, 73.9, None]
    assert df.get_column("footnote_codes").to_list() == ["P", None, "A", None, "B", "E,F", "A,E"]
    assert df.get_column("year").to_list() == [2026, 2026, 2025, 2026, 2025, 2025, 2025]
    assert not list(out.glob("*.part"))


def test_convert_sm_data(tmp_path: Path) -> None:
    src: Path = write(
        tmp_path,
        "sm.data.49.VirginIslands",
        data_rows(
            "sm",
            ("SMS78000000000000001", "2024", "M07", "37.5", "C"),
            ("SMS78000000000000026", "2026", "M09", "-0.2", "P"),
            ("SMU78000000000000001", "2025", "M13", "38.1", ""),
            ("SMU53451040000000001", "1982", "M01", "-", ""),  # the one unfootnoted gap series (Tacoma 1982-86)
            ("SMU53451040000000001", "1987", "M01", "80.1", ""),  # and its published values around the gap
        ),
    )
    out: Path = tmp_path / "raw"
    assert convert(SM, SM_VIRGIN_ISLANDS, src, out, META) == 5
    df: pl.DataFrame = pl.read_parquet(out / "sm.data.49.VirginIslands.parquet")
    assert df.schema == DATA_SCHEMA
    assert df.get_column("series_id").str.len_chars().unique().to_list() == [20]
    assert df.get_column("value").to_list() == [37.5, -0.2, 38.1, None, 80.1]
    assert df.null_count().get_column("footnote_codes").item() == 3


@pytest.mark.parametrize(
    ("prefix", "row", "match"),
    [
        ("ce", ("CES0000000001", "2025", "M10", "-", ""), "value null <> footnote"),  # suppressed without a reason
        ("ce", ("CES0000000001", "2025", "M10", "12", "A"), "value null <> footnote"),  # A must mean no value
        ("ce", ("CES0000000001", "2025", "M13", "12", ""), "M13 on a seasonal series"),
        ("ce", ("CES0000000001", "2025", "M14", "12", ""), "period not in"),
        ("ce", ("CES0000000001", "2025", "M01", "12", "Z"), "footnote not in"),
        ("ce", ("CES0000000001", "2025", "M01", "12", "E,Z"), "footnote not in"),  # every listed code is checked
        ("ce", ("CES0000000001", "2025", "M10", "12", "A,E"), "footnote with a value"),
        ("ce", ("CES0000000001", "2025", "M10", "-", "E,F"), "null without one"),
        ("ce", ("CES000000001", "2025", "M01", "12", ""), "series_id not 13 chars"),
        ("ce", ("SMS0000000001", "2025", "M01", "12", ""), "series_id not 13 chars starting CE"),
        ("ce", ("CES0000000025", "2025", "M05", "1.2", ""), "quarterly datatype"),
        ("ce", ("CES0000000001", "2025", "M01", "x", ""), "x"),  # unseen value token: strict cast raises
        ("sm", ("SMS01000000000000001", "2025", "M01", "-", ""), "value null <> footnote"),  # sm never suppresses
        ("sm", ("SMS01000000000000001", "2025", "M01", "-", "C"), "value null <> footnote"),
        ("sm", ("SMU53451040000000001", "1982", "M01", "-", "C"), "null without one"),  # the gap has no footnote
        ("sm", ("SMS01000000000000001", "2025", "M01", "1", "A"), "footnote not in"),  # A is a ce-only code
        ("sm", ("SMS01000000000000001", "2025", "M13", "1", ""), "M13 on a seasonal series"),
        ("sm", ("CES0000000001", "2025", "M01", "1", ""), "series_id not 20 chars"),
    ],
)
def test_convert_data_rejects(tmp_path: Path, prefix: CesDb, row: Row, match: str) -> None:
    out: Path = tmp_path / "raw"
    with pytest.raises(_FAILURES, match=match):
        match prefix:
            case "ce":
                src: Path = write(tmp_path, "ce", data_rows("ce", row))
                convert(CE, CE_TOTAL_NONFARM, src, out, META)
            case "sm":
                convert(SM, SM.all_data, write(tmp_path, "sm", data_rows("sm", row)), out, META)
    assert not list(out.glob("*"))  # neither the parquet nor its .part survives


# --- convert: series ---------------------------------------------------------------------------------------------

CE_SERIES_HEADER: Final = ["series_id".ljust(17), *CE.schemas["ce.series"].names()[1:]]
SM_SERIES_HEADER: Final = ["series_id".ljust(30), *SM.schemas["sm.series"].names()[1:]]


def ce_series_row(sid: str, *, supersector: str = "", fn: str = "", title: str = "All employees") -> list[str]:
    p: CeSeriesId | SmSeriesId = parse_series_id(sid)
    assert isinstance(p, CeSeriesId)
    return [
        sid.ljust(17),
        supersector or p.industry_code[:2],
        p.industry_code,
        p.data_type_code,
        p.seasonal,
        title,
        fn,
        "1939",
        "M01",
        "2026",
        "M09",
    ]


def sm_series_row(sid: str, *, fn: str = "") -> list[str]:
    p: CeSeriesId | SmSeriesId = parse_series_id(sid)
    assert isinstance(p, SmSeriesId)
    return [
        sid.ljust(30),
        p.state_code,
        p.area_code,
        p.industry_code[:2],
        p.industry_code,
        p.data_type_code,
        p.seasonal,
        "2025",
        fn,
        "1990",
        "M01",
        "2026",
        "M09",
    ]


def test_convert_ce_series(tmp_path: Path) -> None:
    rows: list[list[str]] = [
        CE_SERIES_HEADER,
        ce_series_row("CES0000000001", fn="I", title="All employees, thousands, total nonfarm, seasonally adjusted"),
        ce_series_row("CEU05000000RR"),
    ]
    out: Path = tmp_path / "raw"
    assert convert(CE, "ce.series", write(tmp_path, "ce.series", rows), out, META) == 2
    df: pl.DataFrame = pl.read_parquet(out / "ce.series.parquet")
    assert df.schema == CE.schemas["ce.series"]
    assert df.get_column("series_id").to_list() == ["CES0000000001", "CEU05000000RR"]
    assert df.get_column("footnote_codes").to_list() == ["I", None]
    assert df.get_column("data_type_code").to_list() == ["01", "RR"]
    assert df.get_column("begin_year").to_list() == [1939, 1939]


def test_convert_sm_series(tmp_path: Path) -> None:
    rows: list[list[str]] = [
        SM_SERIES_HEADER,
        sm_series_row("SMS01000000000000001"),
        sm_series_row("SMU19197802023800001"),
    ]
    out: Path = tmp_path / "raw"
    assert convert(SM, "sm.series", write(tmp_path, "sm.series", rows), out, META) == 2
    df: pl.DataFrame = pl.read_parquet(out / "sm.series.parquet")
    assert df.schema == SM.schemas["sm.series"]
    assert df.get_column("benchmark_year").to_list() == [2025, 2025]
    assert df.get_column("area_code").to_list() == ["00000", "19780"]
    assert df.get_column("footnote_codes").to_list() == [None, None]


def test_convert_ce_series_rejects_tampered_id(tmp_path: Path) -> None:
    row: list[str] = ce_series_row("CES0000000001")
    row[3] = "02"  # data_type_code no longer matches the id
    with pytest.raises(InvariantError, match="series_id <> CE"):
        convert(CE, "ce.series", write(tmp_path, "ce.series", [CE_SERIES_HEADER, row]), tmp_path / "raw", META)


def test_convert_ce_series_rejects_supersector(tmp_path: Path) -> None:
    row: list[str] = ce_series_row("CES0000000001", supersector="05")
    with pytest.raises(InvariantError, match=r"supersector <> industry\[:2\]"):
        convert(CE, "ce.series", write(tmp_path, "ce.series", [CE_SERIES_HEADER, row]), tmp_path / "raw", META)


@pytest.mark.parametrize(("db", "fn"), [("ce", "P"), ("sm", "I")])
def test_convert_series_rejects_unknown_footnote(tmp_path: Path, db: CesDb, fn: str) -> None:
    with pytest.raises(InvariantError, match="footnote_codes not in"):
        match db:
            case "ce":
                rows: list[list[str]] = [CE_SERIES_HEADER, ce_series_row("CES0000000001", fn=fn)]
                convert(CE, "ce.series", write(tmp_path, "ce.series", rows), tmp_path / "raw", META)
            case "sm":
                rows = [SM_SERIES_HEADER, sm_series_row("SMS01000000000000001", fn=fn)]
                convert(SM, "sm.series", write(tmp_path, "sm.series", rows), tmp_path / "raw", META)


# --- convert: mappings -------------------------------------------------------------------------------------------


def test_convert_ce_industry_keeps_naics_text(tmp_path: Path) -> None:
    rows: list[list[str]] = [
        list(CE.schemas["ce.industry"].names()),
        ["00000000", "-", "B", "Total nonfarm", "0", "T", "1"],
        ["20238000", "part 238", "A", "Specialty trade contractors", "4", "T", "60"],
        ["10212200", "21221,3,9", "A", "Metal ore mining", "5", "T", "850"],
    ]
    out: Path = tmp_path / "raw"
    assert convert(CE, "ce.industry", write(tmp_path, "ce.industry", rows), out, META) == 3
    df: pl.DataFrame = pl.read_parquet(out / "ce.industry.parquet")
    assert df.schema == CE.schemas["ce.industry"]
    assert df.get_column("naics_code").to_list() == ["-", "part 238", "21221,3,9"]  # "-" is a sentinel, not a null
    assert df.get_column("display_level").to_list() == [0, 4, 5]
    assert df.get_column("selectable").to_list() == [True, True, True]
    assert df.null_count().sum_horizontal().item() == 0


@pytest.mark.parametrize("db", ["ce", "sm"])
def test_convert_period_lf_only_and_padded(tmp_path: Path, db: CesDb) -> None:
    rows: list[list[str]] = [
        ["period", "mm", "month"],
        ["M01", "JAN  ", "January".ljust(20)],
        ["M13", "AN AV", "Annual Average".ljust(20)],
    ]
    out: Path = tmp_path / "raw"
    src: Path = write(tmp_path, f"{db}.period", rows, eol="\n")
    match db:
        case "ce":
            assert convert(CE, "ce.period", src, out, META) == 2
        case "sm":
            assert convert(SM, "sm.period", src, out, META) == 2
    df: pl.DataFrame = pl.read_parquet(out / f"{db}.period.parquet")
    assert df.rows() == [("M01", "JAN", "January"), ("M13", "AN AV", "Annual Average")]


@pytest.mark.parametrize(
    ("name", "rows"),
    [
        ("sm.state", [["state_code", "state_name"], ["00", "All States"], ["72", "Puerto Rico"]]),
        ("sm.area", [["area_code", "area_name"], ["00000", "Statewide"], ["19780", "Des Moines-West Des Moines, IA"]]),
        ("sm.data_type", [["data_type_code", "data_type_text"], ["01", "All Employees, In Thousands"]]),
        ("sm.footnote", [["footnote_code", "footnote_text"], ["C", "Correction"], ["P", "Preliminary"]]),
        ("sm.industry", [["industry_code", "industry_name"], ["00000000", "Total Nonfarm"]]),
    ],
)
def test_convert_sm_mappings(tmp_path: Path, name: SmTable, rows: list[list[str]]) -> None:
    out: Path = tmp_path / "raw"
    assert convert(SM, name, write(tmp_path, name, rows), out, META) == len(rows) - 1
    df: pl.DataFrame = pl.read_parquet(out / f"{name}.parquet")
    assert df.schema == SM.schemas[name]
    assert df.rows() == [tuple(r) for r in rows[1:]]  # codes keep their leading zeros


def test_convert_ce_datatype_rejects_header_drift(tmp_path: Path) -> None:
    # OEWS calls these datatype_code/datatype_name; CES uses data_type_code/data_type_text.
    src: Path = write(tmp_path, "ce.datatype", [["datatype_code", "datatype_name"], ["01", "ALL EMPLOYEES"]])
    with pytest.raises(InvariantError, match="header"):
        convert(CE, "ce.datatype", src, tmp_path / "raw", META)
