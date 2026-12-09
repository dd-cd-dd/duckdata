"""OEWS (``oe``): the listing and the tables page, fetch of the ``time.series`` files
(``oe.occupation`` read quoted, everything else not; the ``oe.release`` guard on the reference
month), the shared ``time.series`` sink's failures, and the history workbooks (``oe.oesm<YY>all``):
tiny workbooks built here, zipped in memory, fetched and sunk as text.
"""

import gzip
import io
import zipfile
from collections.abc import Callable, Mapping
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Final

import duckdb
import polars as pl
import pytest
import xlsxwriter

from dd_scrape.bls import OE, FetchResult, OewsArgs, Run, oews, replace_raw_table
from dd_scrape.bls._common import LISTING_TZ
from duckdata import LINEAGE, SOURCED_AT

type Lake = Callable[[str], pl.DataFrame]
type Serve = Callable[[int, Mapping[str, str], bytes], list[tuple[str, str, dict[str, str]]]]

AT: Final = datetime(2026, 11, 7, 8, 0, 0, tzinfo=UTC)
LATER: Final = datetime(2026, 11, 8, 8, 0, 0, tzinfo=UTC)
LAST_MODIFIED: Final = "Wed, 14 Oct 2026 12:30:00 GMT"
MODIFIED: Final = datetime(2026, 10, 14, 12, 30, 0, tzinfo=UTC)
"""``LAST_MODIFIED`` parsed; its ``RUN_STAMP`` is ``20261014T123000Z``."""
URL: Final = "https://download.bls.gov/pub/time.series/oe/oe.occupation"
TABLE: Final = "lake.raw.bls.oews.occupation"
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
ROWS_2012: Final[list[Mapping[str, str | float]]] = [
    {  # padded text, numeric cells, both sentinels, a " " flag
        " Area": "99",
        "area_title": "U.S.  ",
        "group": "detail ",
        "OCC CODE ": "11-1011",
        "tot_emp": "**",
        "emp_prse": 0.064,
        "a_mean": 177800.0,
        "h_pct90": "#",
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
        "PCT_RPT": "~",
        "ANNUAL": "TRUE",
    }
]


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


@pytest.fixture(scope="module")
def lake_db(
    clone: Callable[[tuple[Path, str], Path], str],
    hatched: tuple[Path, str],
    tmp_path_factory: pytest.TempPathFactory,
) -> tuple[Path, str]:
    """One lake for the module: each test creates or replaces tables no other test here writes
    (``oe.occupation`` and ``oe.release``; ``oe.data.1.AllData``; ``oe.oesm12all`` and
    ``oe.oesm25all``; ``oe.oesm13all``) and counts snapshots from its own start."""
    root = tmp_path_factory.mktemp("oews_lake")
    return root, clone(hatched, root)


def started_run(tmp_path: Path, at: datetime) -> Run:
    """A run at ``at`` under ``tmp_path``, its ``bls.oews`` directory created."""
    run = Run(at, tmp_path)
    run.dir("bls.oews").mkdir(parents=True)
    return run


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


@pytest.mark.parametrize(
    "page",
    [
        pytest.param("<html>moved</html>", id="no-links"),
        pytest.param(TABLES_PAGE.replace("oesm12all", "oesm12nat"), id="lost-2012"),
    ],
)
def test_defaults_refuse_a_tables_page_that_lost_links(serve: Serve, page: str) -> None:
    """A page that lost its links, or some of them, must not shrink a bare fetch to time.series."""
    serve(200, {}, page.encode())
    with pytest.raises(ValueError, match=r"expected oe\.oesm11all on with no gap"):
        oews.defaults()


def test_fetch_reads_occupation_quoted_skips_follows_a_rollback_and_forces(
    serve: Serve, lake: Lake, tmp_path: Path
) -> None:
    body: bytes = OCCUPATION.encode()
    headers: dict[str, str] = {"Content-Length": str(len(body)), "Last-Modified": LAST_MODIFIED}
    stamps: str = f"select distinct {', '.join(LINEAGE)} from {TABLE}"  # noqa: S608

    sent = serve(200, headers, body)
    r = oews.fetch(started_run(tmp_path, AT), "oe.occupation", OewsArgs())
    assert r == FetchResult("oe.occupation", "downloaded", MODIFIED, r.bytes, 2, TABLE)
    assert [m for m, *_ in sent] == ["GET"]  # an empty lake holds nothing: no HEAD
    assert lake(
        f"select occupation_description, selectable, sort_sequence from {TABLE} "  # noqa: S608
        "order by sort_sequence desc"
    ).rows() == [
        ('Examine, evaluate, and investigate eligibility, "permits" and so on.', True, 62),
        ("", False, 0),  # an empty text field is "", not null
    ]
    assert lake(stamps).rows() == [(date(2026, 10, 14), MODIFIED, AT)]  # no period: when posted

    snapshots: int = lake("from lake.snapshots()").height
    sent = serve(200, headers, body)
    run = started_run(tmp_path, LATER)
    assert oews.fetch(run, "oe.occupation", OewsArgs()) == r._replace(
        status="unchanged", bytes=0, rows=0
    )
    assert [(m, u) for m, u, _ in sent] == [("HEAD", URL)]
    assert list(run.dir("bls.oews").iterdir()) == []
    assert lake("from lake.snapshots()").height == snapshots

    # equality, not "newer": an earlier Last-Modified (a BLS rollback) is re-sunk too
    rolled: datetime = datetime(2026, 5, 15, 14, 0, 0, tzinfo=UTC)
    sent = serve(200, {**headers, "Last-Modified": "Fri, 15 May 2026 14:00:00 GMT"}, body)
    run = started_run(tmp_path, LATER + timedelta(hours=1))
    r = oews.fetch(run, "oe.occupation", OewsArgs())
    assert (r.status, r.as_at, r.rows) == ("downloaded", rolled, 2)
    assert [(m, u) for m, u, _ in sent] == [("HEAD", URL), ("GET", URL)]
    assert lake(stamps).rows() == [(date(2026, 5, 15), rolled, run.sourced_at)]  # replaced

    sent = serve(200, headers, body)
    run = started_run(tmp_path, LATER + timedelta(hours=2))
    oews.fetch(run, "oe.occupation", OewsArgs(force=True))
    assert [m for m, *_ in sent] == ["GET"]  # force asks neither the lake nor the server
    assert lake(stamps).rows() == [(date(2026, 10, 14), MODIFIED, run.sourced_at)]  # and re-sinks

    release: bytes = b'release_date\tdescription\r\n2026-03-31\tMay 2025 "final" estimates\r\n'
    serve(200, {"Content-Length": str(len(release)), "Last-Modified": LAST_MODIFIED}, release)
    assert oews.fetch(run, "oe.release", OewsArgs()).rows == 1
    assert lake("select description from lake.raw.bls.oews.release").item() == (
        'May 2025 "final" estimates'  # a quote in an unquoted file is data
    )


def test_a_release_of_another_month_is_refused_before_its_sink(
    serve: Serve, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``effective_date`` holds "``A01`` is May" as a constant, so ``oe.release`` guards it: every
    description must start ``May ``. There is no lake here, so reaching the sink would be a
    ``duckdb.Error``."""
    monkeypatch.chdir(tmp_path)
    run = started_run(tmp_path, AT)
    for drifted in (b"November 2026", b"Nov 2026\r\n2026-03-31\tMay 2025"):
        release: bytes = b"release_date\tdescription\r\n2027-03-31\t" + drifted + b"\r\n"
        serve(200, {"Content-Length": str(len(release)), "Last-Modified": LAST_MODIFIED}, release)
        with pytest.raises(ValueError, match=r"oe\.release: .* do not start with 'May '"):
            oews.fetch(run, "oe.release", OewsArgs(force=True))
    release = b"release_date\tdescription\r\n2025A01\tMay 2025\r\n"  # today's file
    serve(200, {"Content-Length": str(len(release)), "Last-Modified": LAST_MODIFIED}, release)
    with pytest.raises(duckdb.Error):
        oews.fetch(run, "oe.release", OewsArgs(force=True))


def test_sink_failures_leave_the_previous_table_standing(lake: Lake, tmp_path: Path) -> None:
    """Strict casts (deep in a many-batch stream too), header drift and a count mismatch each raise
    and commit nothing."""

    def sink(name: str, text: str, modified: datetime = LATER, at: datetime = LATER) -> int:
        (src := tmp_path / name).write_text(text, newline="")
        return replace_raw_table(OE, name, src, quoted=False, as_at=modified, sourced_at=at)

    assert sink("oe.data.1.AllData", DATA, MODIFIED, AT) == 3
    snapshots: int = lake("from lake.snapshots()").height
    head: str = DATA.splitlines(keepends=True)[0]
    deep: list[str] = [f"OEUM{n:021d}\t2025\tA01\t{n:12d}\t\r\n" for n in range(200_000)]
    industry: str = (
        "industry_code\tindustry_name\tdisplay_level\tselectable\tsort_sequence\r\n"
        "000000\tCross-Industry\t0\tY\t0\r\n"  # T/F only
    )
    bad: list[tuple[str, str, str]] = [  # (file, text, what the strict cast error names)
        ("oe.data.1.AllData", DATA + "OEUM1\t2025\tA01\t      \t\r\n", "value"),  # blank != "-"
        ("oe.data.1.AllData", head + "".join(deep) + deep[-1].replace("2025", "20x5"), "year"),
        ("oe.industry", industry, "replace_strict"),
    ]
    for name, text, match in bad:
        with pytest.raises(duckdb.InvalidInputException, match=match):
            sink(name, text)
    with pytest.raises(ValueError, match="!= expected"):
        sink("oe.data.1.AllData", DATA.replace("period", "periods"))
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(pl, "len", lambda: pl.lit(4))  # the independent count disagrees
        with pytest.raises(ValueError, match=r"wrote \[\(3,\)\], counted 4"):
            sink("oe.data.1.AllData", DATA)
    april: date = date(2026, 4, 1)  # May 2025 (A01) is scheduled for April 2026, whenever posted
    assert lake("from lake.raw.bls.oews.data_1_alldata order by series_id").rows() == [
        ("OEUM001018000000000000001", 2025, "A01", 75070.0, None, april, MODIFIED, AT),
        ("OEUM001018000000000000002", 2025, "A01", 0.0, None, april, MODIFIED, AT),
        ("OEUM001018000000011903203", 2025, "A01", None, "4", april, MODIFIED, AT),  # "-" is null
    ]
    assert lake("from lake.snapshots()").height == snapshots


def test_history_fetch_sinks_text_skips_and_replaces(
    serve: Serve, lake: Lake, tmp_path: Path
) -> None:
    """One lake through a 2012-style and a 2025-style workbook: first GET, unchanged HEAD, a new
    upload replacing the table, and the cells exactly as text."""
    book: bytes = workbook(HEADER_2012, ROWS_2012)  # xlsxwriter stamps it: build it once
    body: bytes = zipped({"oesm12all/all_oes_data_2012.xlsx": book})
    headers: dict[str, str] = {"Content-Length": str(len(body)), "Last-Modified": LAST_MODIFIED}
    url: str = f"{SPECIAL_REQUESTS}/oesm12all.zip"
    table: str = "lake.raw.bls.oews.oesm12all"

    sent = serve(200, headers, body)
    run = started_run(tmp_path, AT)
    r = oews.fetch(run, "oe.oesm12all", OewsArgs())
    assert r == FetchResult("oe.oesm12all", "downloaded", MODIFIED, r.bytes, 2, table)
    assert [(m, u) for m, u, _ in sent] == [("GET", url)]  # an empty lake holds nothing: no HEAD
    (raw,) = run.dir("bls.oews").iterdir()  # the workbook itself, not the zip
    assert gzip.decompress(raw.read_bytes()) == book
    df: pl.DataFrame = lake(f"from {table} order by area desc")
    # 29 columns to 2016, then i_group (2017), prim_state (2020) and pct_rpt (2021) join
    assert [len(oews.file_schema(f"oe.oesm{yy}all")) for yy in (16, 17, 19, 20, 21)] == [
        29, 30, 30, 31, 32
    ]  # fmt: skip
    kept: list[str] = ["area", "area_title", "occ_code", "o_group", "tot_emp", "emp_prse"]
    assert df.select(kept).rows() == [  # stripped; sentinels and number spellings as published
        ("99", "U.S.", "11-1011", "detail", "**", "0.064"),
        ("01", None, "00-0000", None, "1830360", None),
    ]
    assert df.select("a_mean", "h_pct90", "annual", "hourly").rows() == [
        ("177800", "#", None, None),  # " " and "" are null, like a missing cell
        (None, None, "1", None),
    ]
    # May 2012, by the file name alone (the sheet has no year column): April 2013
    assert df.select(LINEAGE).unique().rows() == [(date(2013, 4, 1), MODIFIED, AT)]

    sent = serve(200, headers, body)
    run = started_run(tmp_path, LATER)
    assert oews.fetch(run, "oe.oesm12all", OewsArgs()) == r._replace(
        status="unchanged", bytes=0, rows=0
    )
    assert [(m, u, h["Accept-Encoding"]) for m, u, h in sent] == [("HEAD", url, "identity")]

    # BLS re-posts every zip at a release: a different Last-Modified replaces the table whole
    reposted: datetime = datetime(2027, 5, 14, 13, 8, 17, tzinfo=UTC)
    body = zipped({"all_oes_data_2012.xlsx": workbook(HEADER_2012, ROWS_2012[:1]), "x/": b""})
    sent = serve(
        200,
        {"Content-Length": str(len(body)), "Last-Modified": "Fri, 14 May 2027 13:08:17 GMT"},
        body,
    )
    run = started_run(tmp_path, LATER + timedelta(hours=1))
    assert oews.fetch(run, "oe.oesm12all", OewsArgs()).rows == 1
    assert [(m, u) for m, u, _ in sent] == [("HEAD", url), ("GET", url)]
    assert lake(f"select area, {', '.join(LINEAGE)} from {table}").rows() == [  # noqa: S608
        ("99", date(2013, 4, 1), reposted, run.sourced_at)  # a re-post moves only the as-at date
    ]

    body = zipped({"oesm25all/all_data_M_2025.xlsx": workbook(HEADER_2025, ROWS_2025)})
    serve(200, {"Content-Length": str(len(body)), "Last-Modified": LAST_MODIFIED}, body)
    assert oews.fetch(run, "oe.oesm25all", OewsArgs(force=True)).rows == 1
    df = lake("from lake.raw.bls.oews.oesm25all")
    assert df.select(
        "area", "prim_state", "i_group", "pct_rpt", "annual", "naics", *LINEAGE[:1]
    ).rows() == [("99", "US", "cross-industry", "~", "TRUE", None, date(2026, 4, 1))]


def test_history_failures_leave_the_previous_table_standing(
    serve: Serve, lake: Lake, tmp_path: Path
) -> None:
    """A name that is no history file, a missing zip (a 301 to BLS's home page), a body that is no
    zip, a zip without exactly one workbook and a header of another year or spelling each raise and
    commit nothing; a failed download keeps no raw file. 2013's workbook has 2012's 29 columns."""
    book: bytes = workbook(HEADER_2012, ROWS_2012)
    good: bytes = zipped({"all_oes_data_2012.xlsx": book})
    ok: dict[str, str] = {"Last-Modified": LAST_MODIFIED}
    serve(200, {**ok, "Content-Length": str(len(good))}, good)
    assert oews.fetch(started_run(tmp_path, AT), "oe.oesm13all", OewsArgs()).rows == 2
    snapshots: int = lake("from lake.snapshots()").height
    run = started_run(tmp_path, LATER)

    # followed, the 301 is a 200 page with a Last-Modified of its own
    sent = serve(301, {**ok, "Location": "/oes/home.htm", "Content-Length": "0"}, b"")
    # a typed name reaches a URL, a cache path and a table name only as two ASCII digits, whole
    for name in ("oe.oesm25all/../x", "oe.oesm\uff12\uff15all", "oe.oesm2025all"):
        with pytest.raises(ValueError, match="not a oe file"):
            oews.fetch(run, name, OewsArgs(force=True))
    with pytest.raises(ValueError, match="HEAD answered 301"):
        oews.fetch(run, "oe.oesm13all", OewsArgs())
    with pytest.raises(ValueError, match="HTTP 301"):
        oews.fetch(run, "oe.oesm10all", OewsArgs())  # never published: nothing held, so a GET
    assert [m for m, *_ in sent] == ["HEAD", "GET"]  # no redirect followed, no bad name requested
    html: bytes = b"<html><body>Occupational Employment and Wage Statistics</body></html>"
    serve(200, {**ok, "Content-Length": str(len(html))}, html)
    with pytest.raises(zipfile.BadZipFile):
        oews.fetch(run, "oe.oesm13all", OewsArgs(force=True))
    for members, count in [
        ({"a/all_oes_data_2012.xlsx": book, "a/field_descriptions.XLSX": book}, 2),
        ({"national_2012_dl.xls": book, "readme.txt": b"x"}, 0),
    ]:
        body: bytes = zipped(members)
        serve(200, {**ok, "Content-Length": str(len(body))}, body)
        with pytest.raises(ValueError, match=rf"{count} zip members named \*\.xlsx, expected 1"):
            oews.fetch(run, "oe.oesm13all", OewsArgs(force=True))
    assert list(run.dir("bls.oews").iterdir()) == []
    for name, header in [
        ("oe.oesm13all", [h.replace("tot_emp", "total_emp") for h in HEADER_2012]),
        ("oe.oesm13all", HEADER_2025),  # 2025's 32 columns in a 2013 file
    ]:
        (src := tmp_path / f"{name}.gz").write_bytes(gzip.compress(workbook(header, [{}])))
        with pytest.raises(ValueError, match="!= expected"):
            oews.replace_history_table(name, src, as_at=LATER, sourced_at=LATER)
    df: pl.DataFrame = lake("from lake.raw.bls.oews.oesm13all")
    assert (df.height, df[SOURCED_AT].unique().to_list()) == (2, [AT])
    assert lake("from lake.snapshots()").height == snapshots
