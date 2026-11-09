"""OEWS (``oe``): the IIS directory listing, the offline defaults, the download, fetch (which reads
``oe.occupation`` quoted and everything else not, and skips a file the lake already holds from the
upload BLS serves), and sinking synthetic files into a real lake: exact schema, null tokens, strict
casts, replace not append, and a failed sink leaving the previous table standing.

The lake is expensive, so each lake test walks one lake through a sequence of steps.
"""

import gzip
from collections.abc import Callable, Mapping
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Final
from zoneinfo import ZoneInfo

import duckdb
import polars as pl
import pytest

from dd_scrape.bls import (
    DATA_SCHEMA,
    EXTRACTED_AT,
    OE,
    SRC_MODIFIED_AT,
    FetchResult,
    OewsArgs,
    RawFile,
    Run,
    is_data_file,
    oews,
    replace_raw_table,
    table_modified,
)
from dd_scrape.bls._common import LISTING_TZ

type Lake = Callable[[str], pl.DataFrame]
"""The ``lake`` fixture: ``lake(sql)`` queries the ``tmp_path`` lake, attached as ``lake``."""
type Serve = Callable[[int, Mapping[str, str], bytes], list[tuple[str, str, dict[str, str]]]]
"""The ``serve`` fixture: ``serve(status, headers, body)`` records every attempt as ``(method, url,
request headers)``.
"""

AT: Final = datetime(2026, 11, 7, 8, 0, 0, tzinfo=UTC)
LATER: Final = datetime(2026, 11, 8, 8, 0, 0, tzinfo=UTC)
LAST_MODIFIED: Final = "Wed, 14 Oct 2026 12:30:00 GMT"
MODIFIED: Final = datetime(2026, 10, 14, 12, 30, 0, tzinfo=UTC)
"""``LAST_MODIFIED`` parsed; its ``RUN_STAMP`` is ``20261014T123000Z``."""
STAMP: Final = {EXTRACTED_AT: pl.Datetime("us", "UTC"), SRC_MODIFIED_AT: pl.Datetime("us", "UTC")}
"""The two lineage columns every bls.raw table ends with."""
URL: Final = "https://download.bls.gov/pub/time.series/oe/oe.occupation"
TABLE: Final = "lake.bls.raw.oe_occupation"
OCCUPATION: Final = (
    "occupation_code\toccupation_name\toccupation_description\tdisplay_level\tselectable\tsort_sequence\r\n"
    "131041\tCompliance Officers\t"
    '"Examine, evaluate, and investigate eligibility, ""permits"" and so on."\t2\tT\t62\r\n'
    "000000\tAll Occupations\t\t0\tF\t0\r\n"
)
"""``oe.occupation``: the one OEWS file with RFC-4180 quoted fields (and an empty description)."""
DATA: Final = (
    "series_id                     \tyear\tperiod\t       value\tfootnote_codes\r\n"
    "OEUM001018000000000000001     \t2025\tA01\t       75070\t\r\n"
    "OEUM001018000000000000002     \t2025\tA01\t         0.0\t\r\n"
    "OEUM001018000000011903203     \t2025\tA01\t           -\t4\r\n"
)
RAW_TABLES: Final = (
    "select t.table_name from duckdb_tables() t "
    "join duckdb_schemas() s on t.schema_oid = s.oid "
    "where s.database_name = 'lake' and s.parent_schema = 'bls' and s.schema_name = 'raw' "
    "and not starts_with(t.table_name, 'qcew_') order by all"
)
"""Every table a sink has created in ``lake.bls.raw``: V4 declares QCEW's, which no sink here
creates."""
HTML: Final = """<html><body><H1>download.bls.gov - /pub/time.series/oe/</H1><hr><pre>
<A HREF="/pub/time.series/">[To Parent Directory]</A><br><br>
    10/20/2026  2:00 PM        24733 <A HREF="/pub/time.series/oe/oe.area">oe.area</A><br>
    10/20/2026  2:01 PM   1648863930 <A HREF="/pub/time.series/oe/oe.data.1.AllData">oe.data.1.AllData</A>
    10/20/2026  2:00 PM         1046 <A HREF="/pub/time.series/oe/oe.txt">oe.txt</A><br>
     5/15/2026  9:00 AM           12 <A HREF="/pub/time.series/oe/oe.new.thing">oe.new.thing</A><br>
</pre><hr></body></html>"""  # noqa: E501


def started_run(tmp_path: Path, at: datetime) -> Run:
    """A run at ``at`` under ``tmp_path``, its directory created."""
    run = Run(at, tmp_path)
    run.dir.mkdir()
    return run


def sink(
    tmp_path: Path, name: str, text: str, at: datetime = AT, modified: datetime = MODIFIED
) -> int:
    """Write ``text`` as ``name`` and sink it unquoted, stamped ``at`` from ``modified``."""
    (src := tmp_path / name).write_text(text, newline="")
    return replace_raw_table(OE, name, src, quoted=False, extracted_at=at, src_modified_at=modified)


def test_defaults_and_discover(serve: Serve) -> None:
    sent = serve(200, {"Content-Encoding": "gzip"}, gzip.compress(HTML.encode()))
    assert oews.defaults() == (*OE.schemas, "oe.data.1.AllData") == OE.defaults
    assert all(is_data_file(name, OE) for name in OE.all_data)
    assert sent == []  # defaults are offline
    entries = oews.discover()
    assert [url for _, url, _ in sent] == ["https://download.bls.gov/pub/time.series/oe/"]
    assert [(e.name, e.kind, e.size) for e in entries] == [
        ("oe.area", "table", 24733),
        ("oe.data.1.AllData", "data", 1648863930),
        ("oe.txt", "doc", 1046),
        ("oe.new.thing", "unknown", 12),
    ]
    assert entries[-1].modified == datetime(2026, 5, 15, 9, 0, tzinfo=LISTING_TZ)


def test_download_names_file_after_last_modified(serve: Serve, tmp_path: Path) -> None:
    body: bytes = OCCUPATION.encode()
    sent = serve(200, {"Content-Length": str(len(body)), "Last-Modified": LAST_MODIFIED}, body)
    run = started_run(tmp_path, AT)
    with pytest.raises(ValueError, match="not a oe file"):
        oews.download("ce.footnote", run)
    assert sent == []  # a file of another database is refused before any request
    got = oews.download("oe.occupation", run)
    assert got == RawFile(run.dir / "oe.occupation_20261014T123000Z.gz", MODIFIED)
    assert gzip.decompress(got.path.read_bytes()) == body
    assert [p.name for p in run.dir.iterdir()] == [got.path.name]
    assert [(m, u) for m, u, _ in sent] == [("GET", URL)]


def test_fetch_downloads_skips_follows_a_rollback_and_forces(
    serve: Serve, lake: Lake, tmp_path: Path
) -> None:
    """One lake through fetch's every branch: first GET, unchanged HEAD, rolled-back HEAD + GET,
    ``force`` GET, an unquoted file, then a lake without ``bls.raw``."""
    body: bytes = OCCUPATION.encode()
    headers: dict[str, str] = {"Content-Length": str(len(body)), "Last-Modified": LAST_MODIFIED}
    stamps: str = f"select distinct {EXTRACTED_AT}, {SRC_MODIFIED_AT} from {TABLE}"  # noqa: S608

    sent = serve(200, headers, body)
    r = oews.fetch(started_run(tmp_path, AT), "oe.occupation", OewsArgs())
    assert r == FetchResult("oe.occupation", "downloaded", MODIFIED, r.bytes, 2, TABLE)
    assert [m for m, *_ in sent] == ["GET"]  # an empty lake holds nothing: no HEAD
    df: pl.DataFrame = lake("from lake.bls.raw.oe_occupation order by sort_sequence desc")
    assert df.schema == pl.Schema({**OE.schemas["oe.occupation"], **STAMP})
    assert df.select("occupation_description", "selectable", "sort_sequence").rows() == [
        ('Examine, evaluate, and investigate eligibility, "permits" and so on.', True, 62),
        ("", False, 0),  # an empty text field is "", not null
    ]
    assert lake(stamps).rows() == [(AT, MODIFIED)]

    snapshots: int = lake("from lake.snapshots()").height
    sent = serve(200, headers, body)
    run = started_run(tmp_path, LATER)
    assert oews.fetch(run, "oe.occupation", OewsArgs()) == FetchResult(
        "oe.occupation", "unchanged", MODIFIED, 0, 0, TABLE
    )
    assert [(m, u) for m, u, _ in sent] == [("HEAD", URL)]
    assert list(run.dir.iterdir()) == []
    assert lake("from lake.snapshots()").height == snapshots

    # equality, not "newer": an earlier Last-Modified (a BLS rollback) is re-sunk too
    rolled: datetime = datetime(2026, 5, 15, 14, 0, 0, tzinfo=UTC)
    sent = serve(200, {**headers, "Last-Modified": "Fri, 15 May 2026 14:00:00 GMT"}, body)
    run = started_run(tmp_path, LATER + timedelta(hours=1))
    r = oews.fetch(run, "oe.occupation", OewsArgs())
    assert (r.status, r.src_modified_at, r.rows) == ("downloaded", rolled, 2)
    assert [(m, u) for m, u, _ in sent] == [("HEAD", URL), ("GET", URL)]
    assert [p.name for p in run.dir.iterdir()] == ["oe.occupation_20260515T140000Z.gz"]
    assert lake(stamps).rows() == [(run.extracted_at, rolled)]  # replaced, not appended
    assert lake("from lake.bls.raw.oe_occupation").height == 2
    assert table_modified(OE, "oe.occupation") == rolled

    sent = serve(200, headers, body)
    run = started_run(tmp_path, LATER + timedelta(hours=2))
    r = oews.fetch(run, "oe.occupation", OewsArgs(force=True))
    assert (r.status, r.src_modified_at) == ("downloaded", MODIFIED)
    assert [m for m, *_ in sent] == ["GET"]  # force asks neither the lake nor the server
    assert lake(stamps).rows() == [(run.extracted_at, MODIFIED)]

    release: bytes = b'release_date\tdescription\r\n2026-03-31\tMay 2025 "final" estimates\r\n'
    serve(200, {"Content-Length": str(len(release)), "Last-Modified": LAST_MODIFIED}, release)
    assert oews.fetch(run, "oe.release", OewsArgs()).rows == 1
    assert lake("select description from lake.bls.raw.oe_release")["description"].to_list() == [
        'May 2025 "final" estimates'  # a quote in an unquoted file is data
    ]

    # not migrated through V1: a catalog error before any request; with force, after the GET
    lake("drop schema lake.bls.raw cascade")
    sent = serve(200, headers, body)
    run = started_run(tmp_path, LATER + timedelta(hours=3))
    with pytest.raises(duckdb.CatalogException, match=r"no bls\.raw schema"):
        oews.fetch(run, "oe.occupation", OewsArgs())
    assert (sent, list(run.dir.iterdir())) == ([], [])
    with pytest.raises(duckdb.CatalogException):
        oews.fetch(run, "oe.occupation", OewsArgs(force=True))
    assert [m for m, *_ in sent] == ["GET"]


def test_sink_writes_exact_schema_in_utc_and_replaces(lake: Lake, tmp_path: Path) -> None:
    """With inlining off even 3 rows land as parquet from the Arrow stream; tz-aware stamps in any
    zone land as the same instant in UTC; a second sink replaces the table."""
    lake("call lake.set_option('data_inlining_row_limit', 0)")
    ny: ZoneInfo = ZoneInfo("America/New_York")
    assert (
        sink(tmp_path, "oe.data.1.AllData", DATA, AT.astimezone(ny), MODIFIED.astimezone(ny)) == 3
    )
    assert lake(
        "select count(*) as n from ducklake_list_files('lake', 'oe_data_1_alldata', "
        "schema => 'bls.raw') where data_file like '%.parquet'"
    )["n"].to_list() == [1]
    df: pl.DataFrame = lake("from lake.bls.raw.oe_data_1_alldata order by series_id")
    assert df.schema == pl.Schema({**DATA_SCHEMA, **STAMP})
    assert df.rows() == [  # "-" is a null value, an empty footnote a null footnote
        ("OEUM001018000000000000001", 2025, "A01", 75070.0, None, AT, MODIFIED),
        ("OEUM001018000000000000002", 2025, "A01", 0.0, None, AT, MODIFIED),
        ("OEUM001018000000011903203", 2025, "A01", None, "4", AT, MODIFIED),
    ]

    series: str = (
        "series_id                     \tseasonal\tareatype_code\tindustry_code\toccupation_code\t"
        "datatype_code\tstate_code\tarea_code\tsector_code\tseries_title\tfootnote_codes\t"
        "begin_year\tbegin_period\tend_year\tend_period\r\n"
        "OEUM001018000000000000001     \tU\tM\t000000\t000000\t01\t48\t0010180\t00--01\t"
        "Employment for All Occupations\t1\t2025\tA01\t2025\tA01\r\n"
        "OEUM001018000000000000002     \tU\tM\t000000\t000000\t02\t48\t0010180\t00--01\t"
        "Employment percent RSE\t\t2025\tA01\t2025\tA01\r\n"
    )
    assert sink(tmp_path, "oe.series", series) == 2
    df = lake("from lake.bls.raw.oe_series order by series_id")
    assert df.schema == pl.Schema({**OE.schemas["oe.series"], **STAMP})
    assert df.select("sector_code", "footnote_codes", "begin_year").rows() == [
        ("00--01", "1", 2025),
        ("00--01", None, 2025),
    ]

    head, _, row, _ = DATA.splitlines(keepends=True)
    assert sink(tmp_path, "oe.data.1.AllData", head + row, LATER, LATER) == 1
    assert lake("from lake.bls.raw.oe_data_1_alldata").rows() == [
        ("OEUM001018000000000000002", 2025, "A01", 0.0, None, LATER, LATER)
    ]
    assert lake(RAW_TABLES)["table_name"].to_list() == ["oe_data_1_alldata", "oe_series"]


def test_sink_failures_leave_the_previous_table_standing(lake: Lake, tmp_path: Path) -> None:
    """Strict casts, header drift, naive stamps, a bad token deep in a many-batch stream and a
    count mismatch each raise and commit nothing: no snapshot, no orphan parquet, no new table."""
    assert sink(tmp_path, "oe.data.1.AllData", DATA) == 3
    snapshots: int = lake("from lake.snapshots()").height
    parquet: set[Path] = set((tmp_path / "duckdata").rglob("*.parquet"))
    head: str = DATA.splitlines(keepends=True)[0]
    deep: list[str] = [f"OEUM{n:021d}\t2025\tA01\t{n:12d}\t\r\n" for n in range(200_000)]
    industry: str = (
        "industry_code\tindustry_name\tdisplay_level\tselectable\tsort_sequence\r\n"
        "000000\tCross-Industry\t0\tY\t0\r\n"  # T/F only
    )
    bad: list[tuple[str, str, str]] = [  # (file, text, what the strict cast error names)
        ("oe.data.1.AllData", DATA + "OEUM1\t2025\tA01\t  abcd\t\r\n", "value"),
        ("oe.data.1.AllData", DATA + "OEUM1\t20x5\tA01\t 75070\t\r\n", "year"),
        ("oe.data.1.AllData", DATA + "OEUM1\t2025\tA01\t      \t\r\n", "value"),  # blank != "-"
        ("oe.data.1.AllData", head + "".join(deep) + deep[-1].replace("2025", "20x5"), "year"),
        ("oe.industry", industry, "replace_strict"),
    ]
    for name, text, match in bad:
        with pytest.raises(duckdb.InvalidInputException, match=match):
            sink(tmp_path, name, text, LATER)
    with pytest.raises(ValueError, match="!= expected"):
        sink(tmp_path, "oe.data.1.AllData", DATA.replace("period", "periods"), LATER)
    with pytest.raises(ValueError, match="naive"):
        sink(tmp_path, "oe.data.1.AllData", DATA, LATER.replace(tzinfo=None))
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(pl, "len", lambda: pl.lit(4))  # the independent count disagrees
        with pytest.raises(ValueError, match=r"wrote \[\(3,\)\], counted 4"):
            sink(tmp_path, "oe.data.1.AllData", DATA, LATER)
    df: pl.DataFrame = lake("from lake.bls.raw.oe_data_1_alldata")
    assert (df.height, df[EXTRACTED_AT].unique().to_list()) == (3, [AT])
    assert lake("from lake.snapshots()").height == snapshots
    assert set((tmp_path / "duckdata").rglob("*.parquet")) == parquet
    assert lake(RAW_TABLES)["table_name"].to_list() == ["oe_data_1_alldata"]
