"""OEWS (``oe``): the IIS directory listing, the offline defaults, the conditional download, fetch
(which reads ``oe.occupation`` quoted and everything else not), and sinking synthetic files into a
real lake: exact schema, null tokens, strict casts, the quoted occupation file, replace not append.
"""

import gzip
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Final
from zoneinfo import ZoneInfo

import duckdb
import narwhals as nw
import polars as pl
import pytest

from dd_scrape.bls import (
    DATA_SCHEMA,
    EXTRACTED_AT,
    OE,
    SRC_MODIFIED_AT,
    FetchArgs,
    RawFile,
    Run,
    is_data_file,
    oews,
    sink_bls_to_ducklake,
)
from dd_scrape.bls._common import LISTING_TZ

type Lake = Callable[[str], pl.DataFrame]
"""The ``lake`` fixture: ``lake(sql)`` queries the ``tmp_path`` lake, attached as ``lake``."""
type Serve = Callable[
    [int, Mapping[str, str], bytes | tuple[bytes, int]], list[tuple[str, str, dict[str, str]]]
]
"""The ``serve`` fixture: ``serve(status, headers, body)`` records every attempt as ``(method, url,
request headers)``.
"""

AT: Final = datetime(2026, 11, 7, 8, 0, 0, tzinfo=UTC)
LAST_MODIFIED: Final = "Wed, 14 Oct 2026 12:30:00 GMT"
MODIFIED: Final = datetime(2026, 10, 14, 12, 30, 0, tzinfo=UTC)
"""``LAST_MODIFIED`` parsed; its ``RUN_STAMP`` is ``20261014T123000Z``."""
LATER: Final = datetime(2026, 11, 8, 8, 0, 0, tzinfo=UTC)
STAMP: Final = {EXTRACTED_AT: pl.Datetime("us", "UTC"), SRC_MODIFIED_AT: pl.Datetime("us", "UTC")}
"""The two lineage columns every bls.raw table ends with, and what they are stamped with here."""
OCCUPATION: Final = (
    "occupation_code\toccupation_name\toccupation_description\tdisplay_level\tselectable\tsort_sequence\r\n"
    "131041\tCompliance Officers\t"
    '"Examine, evaluate, and investigate eligibility, ""permits"" and so on."\t2\tT\t62\r\n'
    "000000\tAll Occupations\t\t0\tF\t0\r\n"
)
"""``oe.occupation``: the one OEWS file with RFC-4180 quoted fields (and an empty description)."""
HTML: Final = """<html><body><H1>download.bls.gov - /pub/time.series/oe/</H1><hr><pre>
<A HREF="/pub/time.series/">[To Parent Directory]</A><br><br>
    10/20/2026  2:00 PM        24733 <A HREF="/pub/time.series/oe/oe.area">oe.area</A><br>
    10/20/2026  2:01 PM   1648863930 <A HREF="/pub/time.series/oe/oe.data.1.AllData">oe.data.1.AllData</A>
    10/20/2026  2:01 PM    648863930 <A HREF="/pub/time.series/oe/oe.data.0.Current">oe.data.0.Current</A>
    10/20/2026  2:00 PM         1046 <A HREF="/pub/time.series/oe/oe.txt">oe.txt</A><br>
     5/15/2026  9:00 AM           12 <A HREF="/pub/time.series/oe/oe.new.thing">oe.new.thing</A><br>
</pre><hr></body></html>"""  # noqa: E501


def started_run(tmp_path: Path) -> Run:
    """A run at ``AT`` under ``tmp_path``, its directory created."""
    run = Run(AT, tmp_path)
    run.dir.mkdir()
    return run


def test_defaults_are_every_fixed_table_plus_all_data(serve: Serve) -> None:
    sent = serve(500, {}, b"")
    assert oews.defaults() == (*OE.schemas, "oe.data.1.AllData") == OE.defaults
    assert all(is_data_file(name, OE) for name in OE.all_data)
    assert all(name.startswith("oe.") for name in oews.defaults())
    assert sent == []  # offline: a superset needs no listing


def test_discover_requests_trailing_slash_and_classifies_every_file(serve: Serve) -> None:
    sent = serve(200, {"Content-Encoding": "gzip"}, gzip.compress(HTML.encode()))
    entries = oews.discover()
    assert [url for _, url, _ in sent] == ["https://download.bls.gov/pub/time.series/oe/"]
    assert [(e.name, e.kind, e.size) for e in entries] == [
        ("oe.area", "table", 24733),
        ("oe.data.1.AllData", "data", 1648863930),
        ("oe.data.0.Current", "data", 648863930),
        ("oe.txt", "doc", 1046),
        ("oe.new.thing", "unknown", 12),
    ]
    assert entries[-1].modified == datetime(2026, 5, 15, 9, 0, tzinfo=LISTING_TZ)


def test_download_names_file_after_last_modified(
    serve: Serve, tmp_path: Path, naps: list[float]
) -> None:
    body: bytes = OCCUPATION.encode()
    sent = serve(200, {"Content-Length": str(len(body)), "Last-Modified": LAST_MODIFIED}, body)
    run = started_run(tmp_path)
    got = oews.download("oe.occupation", run)
    assert got == RawFile(run.dir / "oe.occupation_20261014T123000Z.gz", "downloaded", MODIFIED)
    assert gzip.decompress(got.path.read_bytes()) == body
    assert [p.name for p in run.dir.iterdir()] == ["oe.occupation_20261014T123000Z.gz"]
    assert [(m, u) for m, u, _ in sent] == [
        ("GET", "https://download.bls.gov/pub/time.series/oe/oe.occupation")
    ]
    assert "If-Modified-Since" not in sent[0][2]  # unconditional
    assert naps == [1.0]  # the polite delay, nothing retried


def test_download_not_modified_returns_from_existing_itself(serve: Serve, tmp_path: Path) -> None:
    earlier: Path = tmp_path / "bls_20261101T000000Z"
    earlier.mkdir()
    existing: Path = earlier / "oe.release_20261014T123000Z.gz"
    existing.write_bytes(gzip.compress(b"release_date\tdescription\r\n"))
    run = started_run(tmp_path)
    sent = serve(304, {}, b"")
    assert oews.download("oe.release", run, from_existing=existing) == RawFile(
        existing, "not_modified", MODIFIED
    )
    assert sent[0][2]["If-Modified-Since"] == LAST_MODIFIED  # from the name, not the mtime
    assert list(run.dir.iterdir()) == []  # nothing linked or copied


def test_download_rejects_file_of_other_database_before_any_request(
    serve: Serve, tmp_path: Path, naps: list[float]
) -> None:
    sent = serve(200, {"Content-Length": "0", "Last-Modified": LAST_MODIFIED}, b"")
    with pytest.raises(ValueError, match="not a oe file"):
        oews.download("ce.footnote", started_run(tmp_path))
    assert sent == []
    assert naps == []


def test_fetch_reads_occupation_quoted(serve: Serve, lake: Lake, tmp_path: Path) -> None:
    body: bytes = OCCUPATION.encode()
    serve(200, {"Content-Length": str(len(body)), "Last-Modified": LAST_MODIFIED}, body)
    run = started_run(tmp_path)
    r = oews.fetch(run, "oe.occupation", FetchArgs())
    assert (r.status, r.src_modified_at, r.rows, r.table) == (
        "downloaded",
        MODIFIED,
        2,
        "lake.bls.raw.oe_occupation",
    )
    df: pl.DataFrame = lake("from lake.bls.raw.oe_occupation order by sort_sequence desc")
    assert df["occupation_description"].to_list() == [
        'Examine, evaluate, and investigate eligibility, "permits" and so on.',
        "",
    ]
    assert df[EXTRACTED_AT].unique().to_list() == [AT]
    assert df[SRC_MODIFIED_AT].unique().to_list() == [MODIFIED]


def test_fetch_reads_every_other_file_unquoted(serve: Serve, lake: Lake, tmp_path: Path) -> None:
    body: bytes = b'release_date\tdescription\r\n2026-03-31\tMay 2025 "final" estimates\r\n'
    serve(200, {"Content-Length": str(len(body)), "Last-Modified": LAST_MODIFIED}, body)
    r = oews.fetch(started_run(tmp_path), "oe.release", FetchArgs())
    assert (r.rows, r.table) == (1, "lake.bls.raw.oe_release")
    assert lake("from lake.bls.raw.oe_release")["description"].to_list() == [
        'May 2025 "final" estimates'  # a quote in an unquoted file is data
    ]


def test_fetch_from_existing_uses_its_newest_copy(serve: Serve, lake: Lake, tmp_path: Path) -> None:
    earlier: Path = tmp_path / "bls_20261101T000000Z"
    earlier.mkdir()
    for stamp in ("20261001T000000Z", "20261014T123000Z"):
        (earlier / f"oe.occupation_{stamp}.gz").write_bytes(gzip.compress(OCCUPATION.encode()))
    run = started_run(tmp_path)
    sent = serve(304, {}, b"")
    r = oews.fetch(run, "oe.occupation", FetchArgs(from_existing=earlier))
    assert (r.status, r.src_modified_at, r.rows) == ("not_modified", MODIFIED, 2)
    assert sent[0][2]["If-Modified-Since"] == LAST_MODIFIED
    assert list(run.dir.iterdir()) == []
    assert lake("from lake.bls.raw.oe_occupation order by sort_sequence desc")[
        "selectable"
    ].to_list() == [True, False]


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
            separator="\t",
            quote_char=None,
            extracted_at=AT,
            src_modified_at=MODIFIED,
        )
        == 3
    )
    df: pl.DataFrame = lake("from lake.bls.raw.oe_data_1_alldata order by series_id")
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
            OE,
            "oe.data.0.Current",
            src,
            separator="\t",
            quote_char=None,
            extracted_at=AT,
            src_modified_at=MODIFIED,
        )
        == 3
    )
    src.write_text(DATA + bad_row, newline="")
    with pytest.raises(duckdb.InvalidInputException, match=match):
        sink_bls_to_ducklake(
            OE,
            "oe.data.0.Current",
            src,
            separator="\t",
            quote_char=None,
            extracted_at=LATER,
            src_modified_at=MODIFIED,
        )
    df: pl.DataFrame = lake("from lake.bls.raw.oe_data_0_current")
    assert (df.height, df[EXTRACTED_AT].unique().to_list()) == (3, [AT])  # the earlier sink stands


def test_sink_replaces_the_table(lake: Lake, tmp_path: Path) -> None:
    src: Path = tmp_path / "oe.data.1.AllData"
    src.write_text(DATA, newline="")
    assert (
        sink_bls_to_ducklake(
            OE,
            "oe.data.1.AllData",
            src,
            separator="\t",
            quote_char=None,
            extracted_at=AT,
            src_modified_at=MODIFIED,
        )
        == 3
    )
    src.write_text(
        DATA.splitlines(keepends=True)[0] + DATA.splitlines(keepends=True)[2], newline=""
    )
    assert (
        sink_bls_to_ducklake(
            OE,
            "oe.data.1.AllData",
            src,
            separator="\t",
            quote_char=None,
            extracted_at=LATER,
            src_modified_at=LATER,
        )
        == 1
    )
    df: pl.DataFrame = lake("from lake.bls.raw.oe_data_1_alldata")
    assert df.schema == pl.Schema({**DATA_SCHEMA, **STAMP})
    assert df.rows() == [("OEUM001018000000000000002", 2025, "A01", 0.0, None, LATER, LATER)]
    assert lake(
        "select t.table_name from duckdb_tables() t "
        "join duckdb_schemas() s on t.schema_oid = s.oid "
        "where s.database_name = 'lake' and s.parent_schema = 'bls' and s.schema_name = 'raw'"
    )["table_name"].to_list() == ["oe_data_1_alldata"]


def test_sink_rejects_header_drift(lake: Lake, tmp_path: Path) -> None:
    src: Path = tmp_path / "oe.data.1.AllData"
    src.write_text(DATA.replace("period", "periods"), newline="")
    with pytest.raises(ValueError, match=r"columns .* != expected"):
        sink_bls_to_ducklake(
            OE,
            "oe.data.1.AllData",
            src,
            separator="\t",
            quote_char=None,
            extracted_at=AT,
            src_modified_at=MODIFIED,
        )
    assert lake(
        "select count(*) as n from duckdb_tables() t "
        "join duckdb_schemas() s on t.schema_oid = s.oid "
        "where s.database_name = 'lake' and s.parent_schema = 'bls' and s.schema_name = 'raw'"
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
        sink_bls_to_ducklake(
            OE,
            "oe.series",
            src,
            separator="\t",
            quote_char=None,
            extracted_at=AT,
            src_modified_at=MODIFIED,
        )
        == 2
    )
    df: pl.DataFrame = lake("from lake.bls.raw.oe_series order by series_id")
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
        sink_bls_to_ducklake(
            OE,
            "oe.occupation",
            src,
            separator="\t",
            quote_char='"',
            extracted_at=AT,
            src_modified_at=MODIFIED,
        )
        == 2
    )
    df: pl.DataFrame = lake("from lake.bls.raw.oe_occupation order by sort_sequence desc")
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
    with pytest.raises(duckdb.InvalidInputException, match="replace_strict"):
        sink_bls_to_ducklake(
            OE,
            "oe.industry",
            src,
            separator="\t",
            quote_char=None,
            extracted_at=AT,
            src_modified_at=MODIFIED,
        )
    assert lake(
        "select count(*) as n from duckdb_tables() t "
        "join duckdb_schemas() s on t.schema_oid = s.oid "
        "where s.database_name = 'lake' and s.parent_schema = 'bls' and s.schema_name = 'raw'"
    )["n"].to_list() == [0]


def test_sink_bad_token_deep_in_the_stream_keeps_the_previous_table(
    lake: Lake, tmp_path: Path
) -> None:
    src: Path = tmp_path / "oe.data.1.AllData"
    src.write_text(DATA, newline="")
    assert (
        sink_bls_to_ducklake(
            OE,
            "oe.data.1.AllData",
            src,
            separator="\t",
            quote_char=None,
            extracted_at=AT,
            src_modified_at=MODIFIED,
        )
        == 3
    )
    snapshots: int = lake("from lake.snapshots()").height
    rows: list[str] = [
        f"OEUM{n:021d}\t2025\tA01\t{n:12d}\t\r\n" for n in range(200_000)
    ]  # many batches, so the lake has started writing before the last one fails
    src.write_text(
        DATA.splitlines(keepends=True)[0] + "".join(rows) + rows[-1].replace("2025", "20x5"),
        newline="",
    )
    with pytest.raises(duckdb.InvalidInputException, match="year"):
        sink_bls_to_ducklake(
            OE,
            "oe.data.1.AllData",
            src,
            separator="\t",
            quote_char=None,
            extracted_at=LATER,
            src_modified_at=LATER,
        )
    df: pl.DataFrame = lake("from lake.bls.raw.oe_data_1_alldata")
    assert (df.height, df[EXTRACTED_AT].unique().to_list()) == (3, [AT])
    assert lake("from lake.snapshots()").height == snapshots  # the failed sink committed nothing
    assert not list((tmp_path / "duckdata").rglob("*.parquet"))  # the rollback left no orphans


def test_sink_count_mismatch_rolls_back(
    lake: Lake, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    src: Path = tmp_path / "oe.data.1.AllData"
    src.write_text(DATA, newline="")
    assert (
        sink_bls_to_ducklake(
            OE,
            "oe.data.1.AllData",
            src,
            separator="\t",
            quote_char=None,
            extracted_at=AT,
            src_modified_at=MODIFIED,
        )
        == 3
    )
    monkeypatch.setattr(nw, "len", lambda: nw.lit(4))  # the independent count disagrees
    with pytest.raises(ValueError, match="wrote 3 rows, counted 4"):
        sink_bls_to_ducklake(
            OE,
            "oe.data.1.AllData",
            src,
            separator="\t",
            quote_char=None,
            extracted_at=LATER,
            src_modified_at=LATER,
        )
    df: pl.DataFrame = lake("from lake.bls.raw.oe_data_1_alldata")
    assert (df.height, df[EXTRACTED_AT].unique().to_list()) == (3, [AT])


def test_sink_to_parquet_keeps_dtypes_and_stamps_in_utc(lake: Lake, tmp_path: Path) -> None:
    """With inlining off, even 3 rows are written as parquet from the Arrow stream rather than
    into the catalog, and tz-aware stamps in any zone land as the same instant in UTC.
    """
    lake("call lake.set_option('data_inlining_row_limit', 0)")
    src: Path = tmp_path / "oe.data.1.AllData"
    src.write_text(DATA, newline="")
    new_york: ZoneInfo = ZoneInfo("America/New_York")
    assert (
        sink_bls_to_ducklake(
            OE,
            "oe.data.1.AllData",
            src,
            separator="\t",
            quote_char=None,
            extracted_at=AT.astimezone(new_york),
            src_modified_at=MODIFIED.astimezone(new_york),
        )
        == 3
    )
    assert lake(
        "select count(*) as n from ducklake_list_files('lake', 'oe_data_1_alldata', "
        "schema => 'bls.raw') where data_file like '%.parquet'"
    )["n"].to_list() == [1]
    df: pl.DataFrame = lake("from lake.bls.raw.oe_data_1_alldata order by series_id")
    assert df.schema == pl.Schema({**DATA_SCHEMA, **STAMP})
    assert df.rows() == [
        ("OEUM001018000000000000001", 2025, "A01", 75070.0, None, AT, MODIFIED),
        ("OEUM001018000000000000002", 2025, "A01", 0.0, None, AT, MODIFIED),
        ("OEUM001018000000011903203", 2025, "A01", None, "4", AT, MODIFIED),
    ]


def test_sink_rejects_naive_stamp(lake: Lake, tmp_path: Path) -> None:
    src: Path = tmp_path / "oe.data.1.AllData"
    src.write_text(DATA, newline="")
    with pytest.raises(ValueError, match="naive"):
        sink_bls_to_ducklake(
            OE,
            "oe.data.1.AllData",
            src,
            separator="\t",
            quote_char=None,
            extracted_at=AT,
            src_modified_at=MODIFIED.replace(tzinfo=None),
        )
    assert lake(
        "select count(*) as n from duckdb_tables() t "
        "join duckdb_schemas() s on t.schema_oid = s.oid "
        "where s.database_name = 'lake' and s.parent_schema = 'bls' and s.schema_name = 'raw'"
    )["n"].to_list() == [0]
