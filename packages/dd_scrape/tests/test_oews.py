"""Offline tests: series_id decomposition, listing parsing, schema and invariants on small inline fixtures."""

import http.client
from collections.abc import Generator, Mapping
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Final

import polars as pl
import pytest

from dd_scrape import bls
from dd_scrape.bls import (
    DATA_NULLABLE,
    DATA_SCHEMA,
    CacheMeta,
    InvariantError,
    ListingEntry,
    PermanentError,
    convert,
    data_file,
    download,
    parse_listing,
)
from dd_scrape.oews import (
    DEFAULT_TABLES,
    OE,
    SCHEMAS,
    SeriesId,
    parse_series_id,
)
from dd_scrape.schemas import OeTable

META: Final = CacheMeta(
    url="https://download.bls.gov/pub/time.series/oe/test",
    last_modified="Fri, 15 May 2026 14:00:00 GMT",
    content_length=0,
    fetched_at="2026-11-03T00:00:00+00:00",
)
PAD_ID: Final = 30
PAD_VALUE: Final = 12
CURLY: Final = "\N{RIGHT SINGLE QUOTATION MARK}"  # oe.occupation is UTF-8 with curly quotes


def write(tmp_path: Path, name: str, rows: list[list[str]]) -> Path:
    """Write a BLS-style file: tab-separated, CRLF, header first."""
    path: Path = tmp_path / "cache" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes("".join("\t".join(r) + "\r\n" for r in rows).encode("utf-8"))
    return path


def data_rows(*rows: tuple[str, str, str], period: str = "A01") -> list[list[str]]:
    """``oe.data`` rows with BLS padding: series_id right-padded to 30, value left-padded to 12."""
    return [["series_id".ljust(PAD_ID), "year", "period", "value".rjust(PAD_VALUE), "footnote_codes"]] + [
        [sid.ljust(PAD_ID), "2025", period, value.rjust(PAD_VALUE), fn] for sid, value, fn in rows
    ]


SERIES_HEADER: Final = ["series_id".ljust(PAD_ID), *list(SCHEMAS["oe.series"].names())[1:]]


def series_row(sid: str, *, state: str, sector: str, title: str, fn: str) -> list[str]:
    p: SeriesId = parse_series_id(sid)
    return [
        sid.ljust(PAD_ID),
        p.seasonal,
        p.areatype_code,
        p.industry_code,
        p.occupation_code,
        p.datatype_code,
        state,
        p.area_code,
        sector,
        title,
        fn,
        "2025",
        "A01",
        "2025",
        "A01",
    ]


# --- series_id ---------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("sid", "expected"),
    [
        ("OEUM001018000000000000001", SeriesId("OE", "U", "M", "0010180", "000000", "000000", "01")),
        ("OEUN000000011--1200000004", SeriesId("OE", "U", "N", "0000000", "11--12", "000000", "04")),
        ("OEUS060000000000015125217", SeriesId("OE", "U", "S", "0600000", "000000", "151252", "17")),
        ("OEUM001018000000000000001     ", SeriesId("OE", "U", "M", "0010180", "000000", "000000", "01")),
    ],
)
def test_parse_series_id(sid: str, expected: SeriesId) -> None:
    assert parse_series_id(sid) == expected
    assert "".join(expected) == sid.strip()  # the parts concatenate back to the id


@pytest.mark.parametrize(
    "bad",
    [
        "",
        "OEUM00101800000000000000",
        "CUUM001018000000000000001",
        "OEUX001018000000000000001",
        "OEUM0010180000000000000;1",
    ],
)
def test_parse_series_id_rejects(bad: str) -> None:
    with pytest.raises(ValueError, match="not an OEWS series_id"):
        parse_series_id(bad)


# --- listing -----------------------------------------------------------------------------------------------------

LISTING: Final = (
    '<pre><A HREF="/pub/time.series/">[To Parent Directory]</A><br><br>'
    ' 5/15/2026  9:00 AM        21915 <A HREF="/pub/time.series/oe/oe.area">oe.area</A><br>'
    ' 3/31/2021  9:00 AM         3154 <A HREF="/pub/time.series/oe/oe.contacts">oe.contacts</A><br>'
    '10/12/2018 12:21 PM           79 <A HREF="/pub/time.series/oe/oe.seasonal">oe.seasonal</A><br>'
    ' 5/15/2026  9:00 AM   1261438980 <A HREF="/pub/time.series/oe/oe.series">oe.series</A><br>'
    ' 5/15/2026  9:00 AM    331509758 <A HREF="/pub/time.series/oe/oe.data.0.Current">oe.data.0.Current</A><br>'
    ' 5/15/2026  9:00 AM           12 <A HREF="/pub/time.series/oe/oe.newthing">oe.newthing</A><br></pre>'
)


def test_parse_listing() -> None:
    entries: list[ListingEntry] = parse_listing(OE, LISTING)
    assert [(e.name, e.size, e.kind) for e in entries] == [
        ("oe.area", 21915, "table"),
        ("oe.contacts", 3154, "doc"),
        ("oe.seasonal", 79, "table"),
        ("oe.series", 1261438980, "table"),
        ("oe.data.0.Current", 331509758, "data"),
        ("oe.newthing", 12, "unknown"),
    ]
    # The listing is a fixed UTC-5 even in summer: these are the server's Last-Modified headers for the same files.
    assert entries[0].modified.astimezone(UTC) == datetime(2026, 5, 15, 14, 0, tzinfo=UTC)
    assert entries[2].modified.astimezone(UTC) == datetime(2018, 10, 12, 17, 21, tzinfo=UTC)


def test_default_tables_skip_current_duplicate() -> None:
    assert "oe.data.0.Current" not in DEFAULT_TABLES
    assert {"oe.data.1.AllData", "oe.series", "oe.release"} <= set(DEFAULT_TABLES)
    assert OE.all_data == "oe.data.1.AllData" and OE.all_data in DEFAULT_TABLES
    assert set(DEFAULT_TABLES) - {OE.all_data} == set(SCHEMAS)  # every fixed table, and no data file among them
    assert "oe.data.0.Current" not in SCHEMAS and "oe.data.1.AllData" not in SCHEMAS


# --- convert: oe.data --------------------------------------------------------------------------------------------


def test_convert_data(tmp_path: Path) -> None:
    src: Path = write(
        tmp_path,
        "oe.data.1.AllData",
        data_rows(
            ("OEUM001018000000000000001", "75070", ""),
            ("OEUM001018000000000000003", "36.09", ""),
            ("OEUM001018000000000000015", "-", "5"),
            ("OEUN000000000000000000017", "1.00", ""),
        ),
    )
    out: Path = tmp_path / "raw"
    assert convert(OE, OE.all_data, src, out, META) == 4
    df: pl.DataFrame = pl.read_parquet(out / "oe.data.1.AllData.parquet")
    assert df.schema == DATA_SCHEMA
    assert df.get_column("series_id").str.len_chars().unique().to_list() == [25]
    assert df.get_column("value").to_list() == [75070.0, 36.09, None, 1.0]
    assert df.get_column("footnote_codes").to_list() == [None, None, "5", None]
    assert set(df.null_count().row(0, named=True)) == set(DATA_SCHEMA.names())
    assert {c for c, n in df.null_count().row(0, named=True).items() if n} <= set(DATA_NULLABLE)
    assert pl.read_parquet_metadata(out / "oe.data.1.AllData.parquet")["source_url"] == META["url"]
    assert not list(out.glob("*.part"))


@pytest.mark.parametrize(
    ("value", "fn", "period", "match"),
    [
        ("x", "", "A01", "x"),  # unseen value token: strict cast raises, never silently nulled
        ("-", "", "A01", "value null <> footnote"),  # suppressed value without a reason
        ("12", "8", "A01", "value null <> footnote"),  # reason without a suppressed value
        ("12", "", "M05", "period not in"),  # a new period must not land in raw/ silently
    ],
)
def test_convert_data_rejects(tmp_path: Path, value: str, fn: str, period: str, match: str) -> None:
    src: Path = write(tmp_path, "oe.data.0.Current", data_rows(("OEUM001018000000000000001", value, fn), period=period))
    out: Path = tmp_path / "raw"
    with pytest.raises((InvariantError, pl.exceptions.InvalidOperationError, pl.exceptions.ComputeError), match=match):
        convert(OE, data_file("oe", "oe.data.0.Current"), src, out, META)
    assert not list(out.glob("*"))  # neither the parquet nor its .part survives


def test_convert_rejects_header_drift(tmp_path: Path) -> None:
    src: Path = write(tmp_path, "oe.areatype", [["areatype_code", "areatype_label"], ["M", "Metropolitan"]])
    with pytest.raises(InvariantError, match="header"):
        convert(OE, "oe.areatype", src, tmp_path / "raw", META)


def test_convert_rejects_short_row(tmp_path: Path) -> None:
    # polars pads a short row with "" (not null), so only the raw tab count can catch a truncated area_name.
    src: Path = write(tmp_path, "oe.area", [list(SCHEMAS["oe.area"].names()), ["01", "0100000", "S"]])
    with pytest.raises(InvariantError, match="ragged lines"):
        convert(OE, "oe.area", src, tmp_path / "raw", META)


def test_convert_rejects_blank_line(tmp_path: Path) -> None:
    # polars reads a blank line as a row of "" in an all-String table; the raw line scan must flag it.
    src: Path = tmp_path / "cache" / "oe.areatype"
    src.parent.mkdir(parents=True)
    src.write_bytes(b"areatype_code\tareatype_name\r\nM\tMetro\r\n\r\nN\tNational\r\n")
    with pytest.raises(InvariantError, match="ragged lines"):
        convert(OE, "oe.areatype", src, tmp_path / "raw", META)


# --- convert: oe.series ------------------------------------------------------------------------------------------


def test_convert_series(tmp_path: Path) -> None:
    rows: list[list[str]] = [
        SERIES_HEADER,
        series_row("OEUM001018000000000000001", state="01", sector="-", title="Employment for All Occupations", fn="1"),
        series_row("OEUN000000011--1200000004", state="00", sector="11", title='Annual mean wage, "Ag"', fn=""),
    ]
    out: Path = tmp_path / "raw"
    assert convert(OE, "oe.series", write(tmp_path, "oe.series", rows), out, META) == 2
    df: pl.DataFrame = pl.read_parquet(out / "oe.series.parquet")
    assert df.schema == SCHEMAS["oe.series"]
    assert df.get_column("footnote_codes").to_list() == ["1", None]
    assert df.get_column("industry_code").to_list() == ["000000", "11--12"]
    assert df.get_column("series_title").to_list()[1] == 'Annual mean wage, "Ag"'  # quote_char=None keeps quotes


def test_convert_series_rejects_tampered_id(tmp_path: Path) -> None:
    row: list[str] = series_row("OEUM001018000000000000001", state="01", sector="-", title="t", fn="")
    row[4] = "111111"  # occupation_code no longer matches the id
    with pytest.raises(InvariantError, match="series_id <> OE"):
        convert(OE, "oe.series", write(tmp_path, "oe.series", [SERIES_HEADER, row]), tmp_path / "raw", META)


def test_convert_series_rejects_unknown_footnote(tmp_path: Path) -> None:
    row: list[str] = series_row("OEUM001018000000000000001", state="01", sector="-", title="t", fn="9")
    with pytest.raises(InvariantError, match="footnote_codes not in"):
        convert(OE, "oe.series", write(tmp_path, "oe.series", [SERIES_HEADER, row]), tmp_path / "raw", META)


# --- download ----------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("sidecar", ["", '{"url": ', "[1, 2]"])
def test_download_ignores_malformed_sidecar(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, sidecar: str) -> None:
    sent: list[dict[str, str]] = []

    @contextmanager
    def refuse(name: str, headers: Mapping[str, str]) -> Generator[http.client.HTTPResponse]:
        sent.append(dict(headers))
        raise PermanentError(f"GET {name}: offline test")
        yield  # unreachable: makes this a generator

    (tmp_path / "oe.release").write_text("release_date\tdescription\r\n")
    (tmp_path / "oe.release.meta.json").write_text(sidecar)
    monkeypatch.setattr(bls, "_get", refuse)
    with pytest.raises(PermanentError, match="offline test"):  # not JSONDecodeError
        download(OE, "oe.release", tmp_path)
    assert sent == [{}]  # a bad sidecar means an unconditional GET


# --- convert: mappings -------------------------------------------------------------------------------------------


def test_convert_occupation_quoted_and_empty_description(tmp_path: Path) -> None:
    raw_text: str = (
        "occupation_code\toccupation_name\toccupation_description\tdisplay_level\tselectable\tsort_sequence\r\n"
        "000000\tAll Occupations\t\t0\tT\t1\r\n"
        f'111011\tChief Executives\t"Determine policy, see ""Board"" {CURLY}s"\t3\tT\t5\r\n'
    )
    src: Path = tmp_path / "cache" / "oe.occupation"
    src.parent.mkdir(parents=True)
    src.write_text(raw_text, encoding="utf-8", newline="")
    out: Path = tmp_path / "raw"
    assert convert(OE, "oe.occupation", src, out, META) == 2
    df: pl.DataFrame = pl.read_parquet(out / "oe.occupation.parquet")
    assert df.schema == SCHEMAS["oe.occupation"]
    assert df.get_column("occupation_description").to_list() == ["", f'Determine policy, see "Board" {CURLY}s']
    assert df.get_column("selectable").to_list() == [True, True]
    assert df.get_column("display_level").to_list() == [0, 3]


@pytest.mark.parametrize(
    ("name", "rows"),
    [
        ("oe.release", [["release_date", "description"], ["2025A01", "May 2025"]]),
        ("oe.seasonal", [["seasonal_code", "seasonal_text"], ["U", "Not Seasonally Adjusted"]]),
        ("oe.areatype", [["areatype_code", "areatype_name"], ["M", "Metropolitan"], ["N", "National"]]),
        (
            "oe.industry",
            [
                list(SCHEMAS["oe.industry"].names()),
                ["000000", "Cross-industry", "0", "T", "1"],
                ["11--12", "x", "1", "F", "2"],
            ],
        ),
    ],
)
def test_convert_mappings(tmp_path: Path, name: OeTable, rows: list[list[str]]) -> None:
    out: Path = tmp_path / "raw"
    assert convert(OE, name, write(tmp_path, name, rows), out, META) == len(rows) - 1
    df: pl.DataFrame = pl.read_parquet(out / f"{name}.parquet")
    assert df.schema == SCHEMAS[name]
    assert df.null_count().sum_horizontal().item() == 0
    assert df.row(0)[:2] == tuple(rows[1][:2])  # leading String columns pass through verbatim
