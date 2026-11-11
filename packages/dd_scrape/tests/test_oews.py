"""OEWS (``oe``): the IIS directory listing, the defaults, the download, fetch (which reads
``oe.occupation`` quoted and everything else not, and skips a file the lake already holds from the
upload BLS serves), and sinking synthetic files into a real lake: exact schema, null tokens, strict
casts, replace not append, and a failed sink leaving the previous table standing. Then the same for
the history workbooks (``oe.oesm<YY>all``): names, the tables page, and tiny workbooks built here,
zipped in memory and sunk as text. Every sunk row ends with the three lineage columns: the effective
date of its period (or of the workbook's file name, or of the file's as-at date), and the
``oe.release`` guard on the reference month that date rests on.

The lake is expensive, so each lake test walks one lake through a sequence of steps.
"""

import gzip
import io
import zipfile
from collections.abc import Callable, Mapping
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Final
from zoneinfo import ZoneInfo

import duckdb
import polars as pl
import pytest
import xlsxwriter

from dd_scrape.bls import (
    BLS_RAW,
    DATA_SCHEMA,
    LINEAGE_SCHEMA,
    OE,
    FetchResult,
    OewsArgs,
    RawFile,
    Run,
    bls_table,
    is_data_file,
    oews,
    replace_raw_table,
    table_as_at,
)
from dd_scrape.bls._common import LISTING_TZ
from duckdata import EFFECTIVE_DATE, LINEAGE, SOURCED_AT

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
POSTED: Final = date(2026, 10, 14)
"""``MODIFIED``'s UTC date: the effective date of a file with no period."""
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


SPECIAL_REQUESTS: Final = "https://www.bls.gov/oes/special-requests"
TABLES_PAGE: Final = """<ul>
<li><a href="/oes/special-requests/oesm25nat.zip">National</a> (XLS)</li>
<li><a href="/oes/special-requests/oesm13all.zip">All data</a> (XLS)</li>
<li><a href="/oes/special-requests/oesm13all.zip">All data</a> (XLS)</li>
<li><a href="/oes/special-requests/oesm12all.zip">All data</a> (XLS)</li>
<li><a href="/oes/special-requests/oesm11all.zip">All data</a> (XLS)</li>
<li><a href="/oes/special-requests/oesm10in4.zip">National industry-specific</a> (XLS)</li>
<li><a href="/oes/special-requests/oes97st.zip">State</a> (XLS)</li>
</ul>"""
"""The links of ``www.bls.gov/oes/tables.htm`` that matter: all-data zips (one linked twice), and
per-level zips, which are not history files."""
HEADER_2012: Final = [
    {"o_group": "group", "pct_total": "pct_tot", "occ_code": "OCC CODE ", "area": " Area"}.get(c, c)
    for c in oews.file_schema("oe.oesm12all").names()
]
"""The 29 columns of 2012 as BLS spelled them (``group``, ``pct_tot``), with the drift of other
years on two more: 2014's space (``occ code``) and 2011's upper case, and stray padding."""
HEADER_2025: Final = [c.upper() for c in oews.HISTORY_COLUMNS]
"""All 32 columns, upper case as from 2020."""


def workbook(header: list[str], rows: list[Mapping[str, str | float]]) -> bytes:
    """An ``.xlsx`` whose first sheet is ``header`` over ``rows``; a second sheet follows it.

    Each row gives cells by header name: a ``str`` is a text cell, a ``float`` a numeric one, a
    missing name an empty one.
    """
    buf = io.BytesIO()
    with xlsxwriter.Workbook(buf, {"in_memory": True}) as book:
        sheet = book.add_worksheet("All May data")
        sheet.write_row(0, 0, header)
        for r, cells in enumerate(rows, start=1):
            for c, name in enumerate(header):
                if name in cells:
                    sheet.write(r, c, cells[name])
        book.add_worksheet("Field Descriptions").write_row(0, 0, ["Field", "Field Description"])
    return buf.getvalue()


def zipped(members: Mapping[str, bytes]) -> bytes:
    """A deflated zip of ``members`` (inner path -> bytes), built in memory."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for path, body in members.items():
            zf.writestr(path, body)
    return buf.getvalue()


ROWS_2012: Final[list[Mapping[str, str | float]]] = [
    {  # padded text, a numeric cell, both sentinels, a " " flag
        " Area": "99",
        "area_title": "U.S.  ",
        "group": "detail ",
        "OCC CODE ": "11-1011",
        "tot_emp": "**",
        "emp_prse": 0.064,
        "h_mean": 85.5,
        "a_mean": 177800.0,
        "h_pct90": "#",
        "a_pct90": "*",
        "annual": " ",
        "hourly": "",
    },
    {" Area": "01", "OCC CODE ": "00-0000", "tot_emp": 1830360.0, "annual": 1.0},
]
ROWS_2025: Final[list[Mapping[str, str | float]]] = [
    {
        "AREA": "99",
        "PRIM_STATE": "US",
        "I_GROUP": "cross-industry",
        "O_GROUP": "detailed",
        "TOT_EMP": 204350.0,
        "PCT_RPT": "~",
        "ANNUAL": "TRUE",
    }
]


def started_run(tmp_path: Path, at: datetime) -> Run:
    """A run at ``at`` under ``tmp_path``, its directory created."""
    run = Run(at, tmp_path)
    run.dir.mkdir()
    return run


def sink(
    tmp_path: Path, name: str, text: str, at: datetime = AT, modified: datetime = MODIFIED
) -> int:
    """Write ``text`` as ``name`` and sink it unquoted, sourced ``at``, as at ``modified``."""
    (src := tmp_path / name).write_text(text, newline="")
    return replace_raw_table(OE, name, src, quoted=False, as_at=modified, sourced_at=at)


def test_defaults_and_discover(serve: Serve) -> None:
    """One body answers every request: the directory listing with the tables page appended."""
    body: bytes = gzip.compress((HTML + TABLES_PAGE).encode())
    sent = serve(
        200,
        {
            "Content-Encoding": "gzip",
            "Content-Length": str(len(body)),
            "Last-Modified": LAST_MODIFIED,
        },
        body,
    )
    assert (*OE.schemas, "oe.data.1.AllData") == OE.defaults
    assert all(is_data_file(name, OE) for name in OE.all_data)
    assert sent == []  # OE.defaults is offline: dd_clean reads it
    # the history files follow, oldest first, each once; the per-level zips are not history files
    assert oews.defaults() == (*OE.defaults, "oe.oesm11all", "oe.oesm12all", "oe.oesm13all")
    assert [(m, url) for m, url, _ in sent] == [("GET", oews.HISTORY_INDEX)]
    sent.clear()
    entries = oews.discover()
    assert [(m, url) for m, url, _ in sent] == [
        ("GET", "https://download.bls.gov/pub/time.series/oe/"),
        ("GET", oews.HISTORY_INDEX),
        *(("HEAD", f"{SPECIAL_REQUESTS}/oesm{yy}all.zip") for yy in (11, 12, 13)),
    ]
    assert [(e.name, e.kind, e.size) for e in entries] == [
        ("oe.area", "table", 24733),
        ("oe.data.1.AllData", "data", 1648863930),
        ("oe.txt", "doc", 1046),
        ("oe.new.thing", "unknown", 12),
        *((f"oe.oesm{yy}all", "data", len(body)) for yy in (11, 12, 13)),
    ]
    assert entries[3].modified == datetime(2026, 5, 15, 9, 0, tzinfo=LISTING_TZ)
    assert entries[-1].modified == MODIFIED
    # a page that lost its links, or some of them, must not shrink a bare fetch to time.series
    for page in ("<html>moved</html>", TABLES_PAGE.replace("oesm12all", "oesm12nat")):
        serve(200, {}, page.encode())
        with pytest.raises(ValueError, match=r"expected oe\.oesm11all on with no gap"):
            oews.defaults()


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
    stamps: str = f"select distinct {', '.join(LINEAGE)} from {TABLE}"  # noqa: S608

    sent = serve(200, headers, body)
    r = oews.fetch(started_run(tmp_path, AT), "oe.occupation", OewsArgs())
    assert r == FetchResult("oe.occupation", "downloaded", MODIFIED, r.bytes, 2, TABLE)
    assert [m for m, *_ in sent] == ["GET"]  # an empty lake holds nothing: no HEAD
    df: pl.DataFrame = lake("from lake.bls.raw.oe_occupation order by sort_sequence desc")
    assert df.schema == pl.Schema({**OE.schemas["oe.occupation"], **LINEAGE_SCHEMA})
    assert df.select("occupation_description", "selectable", "sort_sequence").rows() == [
        ('Examine, evaluate, and investigate eligibility, "permits" and so on.', True, 62),
        ("", False, 0),  # an empty text field is "", not null
    ]
    assert lake(stamps).rows() == [(POSTED, MODIFIED, AT)]  # no period: effective when posted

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
    assert (r.status, r.as_at, r.rows) == ("downloaded", rolled, 2)
    assert [(m, u) for m, u, _ in sent] == [("HEAD", URL), ("GET", URL)]
    assert [p.name for p in run.dir.iterdir()] == ["oe.occupation_20260515T140000Z.gz"]
    # replaced, not appended; the effective date of a file with no period follows its as-at date
    assert lake(stamps).rows() == [(date(2026, 5, 15), rolled, run.sourced_at)]
    assert lake("from lake.bls.raw.oe_occupation").height == 2
    assert table_as_at(OE, "oe.occupation") == rolled

    sent = serve(200, headers, body)
    run = started_run(tmp_path, LATER + timedelta(hours=2))
    r = oews.fetch(run, "oe.occupation", OewsArgs(force=True))
    assert (r.status, r.as_at) == ("downloaded", MODIFIED)
    assert [m for m, *_ in sent] == ["GET"]  # force asks neither the lake nor the server
    assert lake(stamps).rows() == [(POSTED, MODIFIED, run.sourced_at)]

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


def test_a_release_of_another_month_is_refused_before_its_sink(
    serve: Serve, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``effective_date`` holds "``A01`` is May" as a constant, so ``oe.release`` guards it: every
    description must start ``May ``. There is no lake here, so reaching the sink would be a
    ``duckdb.Error``."""
    monkeypatch.chdir(tmp_path)
    run = started_run(tmp_path, AT)
    for drifted in (b"November 2026", b"Nov 2026\r\n2026-03-31\tMay 2025", b"May2025", b"may 2025"):
        release: bytes = b"release_date\tdescription\r\n2027-03-31\t" + drifted + b"\r\n"
        serve(200, {"Content-Length": str(len(release)), "Last-Modified": LAST_MODIFIED}, release)
        with pytest.raises(ValueError, match=r"oe\.release: .* do not start with 'May '"):
            oews.fetch(run, "oe.release", OewsArgs(force=True))
    assert not (tmp_path / "duckdata").exists()
    release = b"release_date\tdescription\r\n2025A01\tMay 2025\r\n"  # today's file
    serve(200, {"Content-Length": str(len(release)), "Last-Modified": LAST_MODIFIED}, release)
    with pytest.raises(duckdb.Error):
        oews.fetch(run, "oe.release", OewsArgs(force=True))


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
    assert df.schema == pl.Schema({**DATA_SCHEMA, **LINEAGE_SCHEMA})
    april: date = date(2026, 4, 1)  # May 2025 (A01) is scheduled for April 2026, whenever posted
    assert df.rows() == [  # "-" is a null value, an empty footnote a null footnote
        ("OEUM001018000000000000001", 2025, "A01", 75070.0, None, april, MODIFIED, AT),
        ("OEUM001018000000000000002", 2025, "A01", 0.0, None, april, MODIFIED, AT),
        ("OEUM001018000000011903203", 2025, "A01", None, "4", april, MODIFIED, AT),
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
    assert df.schema == pl.Schema({**OE.schemas["oe.series"], **LINEAGE_SCHEMA})
    assert df.select("sector_code", "footnote_codes", "begin_year").rows() == [
        ("00--01", "1", 2025),
        ("00--01", None, 2025),
    ]
    # a series catalogue row is not a datapoint: effective when posted, not from its end_period
    assert df.select(LINEAGE).unique().rows() == [(POSTED, MODIFIED, AT)]

    head, _, row, _ = DATA.splitlines(keepends=True)
    assert sink(tmp_path, "oe.data.1.AllData", head + row, LATER, LATER) == 1
    assert lake("from lake.bls.raw.oe_data_1_alldata").rows() == [  # a re-upload never moves it
        ("OEUM001018000000000000002", 2025, "A01", 0.0, None, april, LATER, LATER)
    ]
    assert lake(
        "select distinct is_nullable from duckdb_columns() "  # noqa: S608
        f"where database_name = 'lake' and column_name in {LINEAGE}"
    ).rows() == [(False,)]
    assert lake(RAW_TABLES)["table_name"].to_list() == ["oe_data_1_alldata", "oe_series"]


def test_sink_failures_leave_the_previous_table_standing(lake: Lake, tmp_path: Path) -> None:
    """Strict casts, header drift, naive stamps, a bad token deep in a many-batch stream, a period
    with no effective date and a count mismatch each raise and commit nothing: no snapshot, no
    orphan parquet, no new table."""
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
        # OEWS has the one period: any other has no scheduled release month
        ("oe.data.1.AllData", DATA.replace("A01", "S01", 1), "replace_strict"),
        ("oe.data.0.Current", DATA.replace("A01", "M13"), "replace_strict"),
    ]
    for name, text, match in bad:
        with pytest.raises(duckdb.InvalidInputException, match=match):
            sink(tmp_path, name, text, LATER)
    with pytest.raises(ValueError, match="!= expected"):
        sink(tmp_path, "oe.data.1.AllData", DATA.replace("period", "periods"), LATER)
    with pytest.raises(ValueError, match="naive"):
        sink(tmp_path, "oe.data.1.AllData", DATA, LATER.replace(tzinfo=None))
    with pytest.raises(ValueError, match="naive"):
        sink(tmp_path, "oe.data.1.AllData", DATA, LATER, LATER.replace(tzinfo=None))
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(pl, "len", lambda: pl.lit(4))  # the independent count disagrees
        with pytest.raises(ValueError, match=r"wrote \[\(3,\)\], counted 4"):
            sink(tmp_path, "oe.data.1.AllData", DATA, LATER)
    df: pl.DataFrame = lake("from lake.bls.raw.oe_data_1_alldata")
    assert (df.height, df[SOURCED_AT].unique().to_list()) == (3, [AT])
    assert lake("from lake.snapshots()").height == snapshots
    assert set((tmp_path / "duckdata").rglob("*.parquet")) == parquet
    assert lake(RAW_TABLES)["table_name"].to_list() == ["oe_data_1_alldata"]


def test_history_names_schemas_and_urls(serve: Serve, tmp_path: Path) -> None:
    sent = serve(200, {}, b"")
    assert oews.is_history_file("oe.oesm25all")
    assert oews.file_url("oe.oesm25all") == f"{SPECIAL_REQUESTS}/oesm25all.zip"
    assert bls_table("oe.oesm25all") == f"lake.{BLS_RAW}.oe_oesm25all"
    assert oews.file_url("oe.series") == "https://download.bls.gov/pub/time.series/oe/oe.series"
    assert oews.file_schema("oe.series") is OE.schemas["oe.series"]
    assert oews.file_schema("oe.data.0.Current") is DATA_SCHEMA
    run = started_run(tmp_path, AT)
    for name in [
        "oe.oesm5all",
        "oe.oesm25nat",
        "oe.oesm25all.zip",
        "oe.oesm2025all",
        "oe.oesm\uff12\uff15all",  # fullwidth digits
        "oe.oesm25all/../x",
        "ce.footnote",
    ]:
        assert not oews.is_history_file(name)
        for refuses in (oews.file_schema, oews.file_url, oews.history_head):
            with pytest.raises(ValueError, match="not a oe"):
                refuses(name)
        with pytest.raises(ValueError, match="not a oe file"):
            oews.fetch(run, name, OewsArgs(force=True))
    with pytest.raises(ValueError, match="not a oe history file"):
        oews.history_head("oe.series")
    with pytest.raises(ValueError, match="not a oe history file"):
        oews.replace_history_table("oe.series", tmp_path, as_at=AT, sourced_at=AT)
    assert sent == []  # every name is refused before any request
    missing: dict[int, set[str]] = {
        2011: {"prim_state", "i_group", "pct_rpt"},
        2016: {"prim_state", "i_group", "pct_rpt"},
        2017: {"prim_state", "pct_rpt"},
        2019: {"prim_state", "pct_rpt"},
        2020: {"pct_rpt"},
        2021: set(),
        2026: set(),  # a year BLS has not published yet is expected to keep the full header
    }
    for year, lacks in missing.items():
        assert oews.file_schema(f"oe.oesm{year % 100}all") == pl.Schema(
            {c: pl.String for c in oews.HISTORY_COLUMNS if c not in lacks}
        )


def test_history_fetch_sinks_text_skips_and_replaces(
    serve: Serve, lake: Lake, tmp_path: Path
) -> None:
    """One lake through a 2012-style and a 2025-style workbook: first GET, unchanged HEAD, a new
    upload replacing the table, and the cells exactly as text."""
    book: bytes = workbook(HEADER_2012, ROWS_2012)  # xlsxwriter stamps it: build it once
    body: bytes = zipped({"oesm12all/all_oes_data_2012.xlsx": book})
    headers: dict[str, str] = {"Content-Length": str(len(body)), "Last-Modified": LAST_MODIFIED}
    url: str = f"{SPECIAL_REQUESTS}/oesm12all.zip"
    table: str = "lake.bls.raw.oe_oesm12all"

    sent = serve(200, headers, body)
    run = started_run(tmp_path, AT)
    r = oews.fetch(run, "oe.oesm12all", OewsArgs())
    assert r == FetchResult("oe.oesm12all", "downloaded", MODIFIED, r.bytes, 2, table)
    assert [(m, u) for m, u, _ in sent] == [("GET", url)]  # an empty lake holds nothing: no HEAD
    (raw,) = run.dir.iterdir()  # the workbook itself, not the zip
    assert (raw.name, raw.stat().st_size) == ("oe.oesm12all_20261014T123000Z.gz", r.bytes)
    assert gzip.decompress(raw.read_bytes()) == book
    df: pl.DataFrame = lake(f"from {table} order by area desc")
    assert df.schema == pl.Schema({**oews.file_schema("oe.oesm12all"), **LINEAGE_SCHEMA})
    assert len(df.columns) == 29 + 3
    kept: list[str] = ["area", "area_title", "occ_code", "o_group", "tot_emp", "emp_prse"]
    assert df.select(kept).rows() == [  # stripped; sentinels and number spellings as published
        ("99", "U.S.", "11-1011", "detail", "**", "0.064"),
        ("01", None, "00-0000", None, "1830360", None),
    ]
    assert df.select("h_mean", "a_mean", "h_pct90", "a_pct90", "annual", "hourly").rows() == [
        ("85.5", "177800", "#", "*", None, None),  # " " and "" are null, like a missing cell
        (None, None, None, None, "1", None),
    ]
    # May 2012, by the file name alone (the sheet has no year column): April 2013
    assert df.select(LINEAGE).unique().rows() == [(date(2013, 4, 1), MODIFIED, AT)]

    snapshots: int = lake("from lake.snapshots()").height
    sent = serve(200, headers, body)
    run = started_run(tmp_path, LATER)
    assert oews.fetch(run, "oe.oesm12all", OewsArgs()) == FetchResult(
        "oe.oesm12all", "unchanged", MODIFIED, 0, 0, table
    )
    assert [(m, u) for m, u, _ in sent] == [("HEAD", url)]
    assert sent[0][2]["Accept-Encoding"] == "identity"
    assert list(run.dir.iterdir()) == []
    assert lake("from lake.snapshots()").height == snapshots

    # BLS re-posts every zip at a release: a different Last-Modified replaces the table whole
    reposted: datetime = datetime(2027, 5, 14, 13, 8, 17, tzinfo=UTC)
    body = zipped(
        {"all_oes_data_2012.xlsx": workbook(HEADER_2012, ROWS_2012[:1]), "oesm12all/": b""}
    )
    sent = serve(
        200,
        {"Content-Length": str(len(body)), "Last-Modified": "Fri, 14 May 2027 13:08:17 GMT"},
        body,
    )
    run = started_run(tmp_path, LATER + timedelta(hours=1))
    r = oews.fetch(run, "oe.oesm12all", OewsArgs())
    assert (r.status, r.as_at, r.rows) == ("downloaded", reposted, 1)
    assert [(m, u) for m, u, _ in sent] == [("HEAD", url), ("GET", url)]
    assert lake(f"select area, {', '.join(LINEAGE)} from {table}").rows() == [  # noqa: S608
        ("99", date(2013, 4, 1), reposted, run.sourced_at)  # a re-post moves only the as-at date
    ]

    body = zipped({"oesm25all/all_data_M_2025.xlsx": workbook(HEADER_2025, ROWS_2025)})
    sent = serve(200, {"Content-Length": str(len(body)), "Last-Modified": LAST_MODIFIED}, body)
    r = oews.fetch(run, "oe.oesm25all", OewsArgs(force=True))
    assert (r.rows, r.table) == (1, "lake.bls.raw.oe_oesm25all")
    assert [(m, u) for m, u, _ in sent] == [("GET", f"{SPECIAL_REQUESTS}/oesm25all.zip")]
    df = lake("from lake.bls.raw.oe_oesm25all")
    assert df.schema == pl.Schema(
        {**dict.fromkeys(oews.HISTORY_COLUMNS, pl.String), **LINEAGE_SCHEMA}
    )
    assert df[EFFECTIVE_DATE].to_list() == [date(2026, 4, 1)]
    assert lake(
        "select distinct is_nullable from duckdb_columns() where database_name = 'lake' "  # noqa: S608
        f"and table_name = 'oe_oesm25all' and column_name in {LINEAGE}"
    ).rows() == [(False,)]
    assert df.select("area", "prim_state", "i_group", "o_group", "tot_emp", "pct_rpt").rows() == [
        ("99", "US", "cross-industry", "detailed", "204350", "~")
    ]
    assert df.select("annual", "hourly", "naics").rows() == [("TRUE", None, None)]
    assert lake(RAW_TABLES)["table_name"].to_list() == ["oe_oesm12all", "oe_oesm25all"]


def test_history_failures_leave_the_previous_table_standing(
    serve: Serve, lake: Lake, tmp_path: Path
) -> None:
    """A missing zip (301), a body that is no zip, a zip without exactly one workbook, a drifted
    header, the wrong year's header, a naive stamp and a count mismatch each raise and commit
    nothing: no snapshot, no raw file kept by a failed download, no new table."""
    book: bytes = workbook(HEADER_2012, ROWS_2012)
    good: bytes = zipped({"all_oes_data_2012.xlsx": book})
    ok: dict[str, str] = {"Last-Modified": LAST_MODIFIED}
    serve(200, {**ok, "Content-Length": str(len(good))}, good)
    assert oews.fetch(started_run(tmp_path, AT), "oe.oesm12all", OewsArgs()).rows == 2
    snapshots: int = lake("from lake.snapshots()").height
    run = started_run(tmp_path, LATER)

    # BLS answers a zip it does not have with a 301 to its home page, which carries both headers
    moved: dict[str, str] = {**ok, "Location": "/oes/home.htm", "Content-Length": "0"}
    sent = serve(301, moved, b"")
    with pytest.raises(ValueError, match="HEAD answered 301"):
        oews.fetch(run, "oe.oesm12all", OewsArgs())
    with pytest.raises(ValueError, match="HTTP 301"):
        oews.fetch(run, "oe.oesm12all", OewsArgs(force=True))
    with pytest.raises(ValueError, match="HTTP 301"):
        oews.fetch(run, "oe.oesm10all", OewsArgs())  # never published: nothing held, so a GET
    assert [m for m, *_ in sent] == ["HEAD", "GET", "GET"]  # no redirect followed
    html: bytes = b"<html><body>Occupational Employment and Wage Statistics</body></html>"
    serve(200, {**ok, "Content-Length": str(len(html))}, html)
    with pytest.raises(zipfile.BadZipFile):
        oews.fetch(run, "oe.oesm12all", OewsArgs(force=True))
    serve(200, ok, b"")
    with pytest.raises(ValueError, match="Content-Length None"):
        oews.history_head("oe.oesm12all")
    for members, count in [
        ({"a/all_oes_data_2012.xlsx": book, "a/field_descriptions.XLSX": book}, 2),
        ({"national_2012_dl.xls": book, "readme.txt": b"x"}, 0),
    ]:
        body: bytes = zipped(members)
        serve(200, {**ok, "Content-Length": str(len(body))}, body)
        with pytest.raises(ValueError, match=rf"{count} zip members named \*\.xlsx, expected 1"):
            oews.fetch(run, "oe.oesm12all", OewsArgs(force=True))
    assert list(run.dir.iterdir()) == []  # a failed download keeps nothing

    def sink(name: str, header: list[str], at: datetime = LATER) -> int:
        (src := tmp_path / f"{name}.gz").write_bytes(gzip.compress(workbook(header, [{}])))
        return oews.replace_history_table(name, src, as_at=LATER, sourced_at=at)

    with pytest.raises(ValueError, match="!= expected"):  # an unknown spelling
        sink("oe.oesm12all", [h.replace("tot_emp", "total_emp") for h in HEADER_2012])
    with pytest.raises(ValueError, match="!= expected"):  # the right columns out of order
        sink("oe.oesm12all", [HEADER_2012[1], HEADER_2012[0], *HEADER_2012[2:]])
    with pytest.raises(ValueError, match="!= expected"):  # 2025's 32 columns in a 2012 file
        sink("oe.oesm12all", HEADER_2025)
    with pytest.raises(ValueError, match="!= expected"):  # and 2012's 29 in a 2025 file
        sink("oe.oesm25all", HEADER_2012)
    with pytest.raises(ValueError, match="naive"):
        sink("oe.oesm12all", HEADER_2012, LATER.replace(tzinfo=None))
    df: pl.DataFrame = lake("from lake.bls.raw.oe_oesm12all")
    assert (df.height, df[SOURCED_AT].unique().to_list()) == (2, [AT])
    assert lake("from lake.snapshots()").height == snapshots
    assert lake(RAW_TABLES)["table_name"].to_list() == ["oe_oesm12all"]
