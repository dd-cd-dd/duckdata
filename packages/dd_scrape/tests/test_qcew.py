"""QCEW (``qcew``): names, ``with_filename``, the zip download, the download page; synthetic CSVs
sunk into a real lake (a file's or a quarter's partition replaced in one transaction, every row
stamped with its lineage: the release month of its quarter, the upload, the run); and fetch
against it (never sunk, unchanged, changed, forced, not migrated)."""

import gzip
import io
import zipfile
from collections.abc import Callable, Mapping
from datetime import UTC, date, datetime, timedelta, timezone
from pathlib import Path
from typing import Final

import duckdb
import polars as pl
import pytest

from dd_scrape.bls import (
    LINEAGE_SCHEMA,
    FetchResult,
    QcewArgs,
    Qtr,
    RawFile,
    Run,
    qcew,
)
from dd_scrape.bls._qcew import (
    FILENAME,
    INDEX_URL,
    QCEW_ANNUAL_SCHEMA,
    QCEW_QTRLY_SCHEMA,
    QCEW_SCHEMAS,
)
from duckdata import (
    AS_AT_DATE,
    EFFECTIVE_DATE,
    LINEAGE,
    SOURCED_AT,
    open_lake,
    table,
    tables,
)

type Lake = Callable[[str], pl.DataFrame]
type Sent = list[tuple[str, str, dict[str, str]]]
type Serve = Callable[[int, Mapping[str, str], bytes], Sent]

AT: Final = datetime(2026, 11, 7, 8, 0, 0, tzinfo=UTC)
LATER: Final = datetime(2026, 11, 8, 8, 0, 0, tzinfo=UTC)
LATEST: Final = datetime(2026, 11, 9, 8, 0, 0, tzinfo=UTC)
LAST_MODIFIED: Final = "Fri, 21 Aug 2026 13:05:09 GMT"
MODIFIED: Final = datetime(2026, 8, 21, 13, 5, 9, tzinfo=UTC)
Q1_2026: Final = date(2026, 8, 1)
"""``dd_effective_date`` of a 2026 Q1 row: QCEW's first quarter is scheduled for August."""
DISCLOSURE: Final = ("disclosure_code", "lq_disclosure_code", "oty_disclosure_code")
"""The only columns of a qcew data file that may be null (``""`` = disclosed, no flag)."""
STAMPED: Final = {"Last-Modified": LAST_MODIFIED}
TABLE: Final = "lake.raw.bls.qcew.qtrly_singlefile"
Q2026: Final = "qcew.2026_qtrly_singlefile"
ZIP_2026: Final = "https://data.bls.gov/cew/data/files/2026/csv/2026_qtrly_singlefile.zip"


def header(schema: pl.Schema) -> str:
    """The quoted CRLF header BLS sends: ``schema`` without the ``filename`` ``download`` adds."""
    return ",".join(f'"{c}"' for c in schema.names()[:-1]) + "\r\n"


QTRLY: Final = (
    header(QCEW_QTRLY_SCHEMA)
    + '"01000","5","31-33","55","0","2026","1","",1234,100,101,102,5000000,2000000,30000,950,'
    '"",1.05,1.00,1.00,1.00,1.10,0.90,0.80,1.12,'
    '"",-12,-2.4,3,0.1,4,0.2,5,0.3,-100000,-2.0,20000,1.0,300,1.0,10,1.1\r\n'
    '"C1018","5","10","45","0","2026","1","N",10,0,0,0,0,0,0,0,'
    '"N",0.00,0.00,0.00,0.00,0.00,0.00,0.00,0.00,'
    '"N",0,0.0,0,0.0,0,0.0,0,0.0,0,0.0,0,0.0,0,0.0,0,0.0\r\n'
    '"01001","1","10","71","0","1990","1","-",0,0,0,0,0,0,0,0,'
    '"",0.00,0.00,0.00,0.00,0.00,0.00,0.00,0.00,'
    '"",0,0.0,0,0.0,0,0.0,0,0.0,0,0.0,0,0.0,0,0.0,0,0.0\r\n'
)
"""A 2026 quarterly singlefile, all Q1: every code quoted, measures bare, CRLF (the header's
order is pinned apart from ``file_schema`` by V5, whose columns the V5 test checks). A disclosed row
(empty flags, a negative change), a suppressed one (``N`` and zeros) and a 1990-style ``-``."""
ANNUAL: Final = (
    header(QCEW_ANNUAL_SCHEMA)
    + '"US000","0","10","10","0","2025","A","",11950000,157600000,12553000000000,4800000000000,'
    "61000000000,1532,79650,"
    '"",1.00,1.00,1.00,1.00,1.00,1.00,1.00,'
    '"",101000,0.9,1800000,1.2,520000000000,4.3,-9982526190,-100.0,-143901271,-100.0,57,3.9,'
    "2964,3.9\r\n"
)
"""A 2025 annual singlefile row: ``qtr = "A"``, wages far past 2^31."""
HTML: Final = """<html><body><table>
<tr><td><a href="https://data.bls.gov/cew/data/files/2026/csv/2026_qtrly_singlefile.zip">2026</a></td>
<td><a href="https://data.bls.gov/cew/data/files/2025/csv/2025_annual_singlefile.zip">2025</a></td>
<td><a href="https://data.bls.gov/cew/data/files/2026/csv/2026_qtrly_singlefile.zip">again</a></td>
<td><a href="https://data.bls.gov/cew/data/files/2025/csv/2025_qtrly_by_area.zip">by area</a></td>
<td><a href="https://data.bls.gov/cew/data/files/2000/sic/csv/sic_2000_qtrly_singlefile.zip">SIC</a></td>
<td><a href="/cew/data/files/2024/csv/2024_qtrly_singlefile.zip">relative</a></td>
<td><a href="https://www.bls.gov/cew/classifications/areas/area-titles-csv.csv">areas</a></td>
</tr></table></body></html>"""
"""The download page: two singlefiles (one linked twice), and links that are not data files (a
by-area zip, the SIC tree, a relative href ``file_url`` would not produce, a title)."""


def started(tmp_path: Path, at: datetime = AT) -> Run:
    run = Run(at, tmp_path)
    run.dir("bls.qcew").mkdir(parents=True)
    return run


def tagged(name: str, body: str) -> bytes:
    """``body`` as ``download`` would write it for ``name``: through ``with_filename``."""
    return b"".join(qcew.with_filename(name, [body.encode()]))


def zipped(*members: tuple[str, bytes]) -> bytes:
    """A stored zip of ``members``, so a member's bytes appear verbatim."""
    buf: io.BytesIO = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as zf:
        for name, data in members:
            zf.writestr(name, data)
    return buf.getvalue()


ZIPPED: Final = zipped(("2026.q1-q1.singlefile.csv", QTRLY.encode()))
"""``QTRLY`` as BLS zips it."""


def sink(tmp_path: Path, name: str, body: str, at: datetime = AT, *, qtr: Qtr | None = None) -> int:
    """Write ``body`` tagged as ``name`` and sink it (or its quarter), sourced ``at`` and as at
    ``MODIFIED`` if that is ``AT``, else ``at``: a later run's rows are a later upload's."""
    (src := tmp_path / name).write_bytes(tagged(name, body))
    upload: datetime = MODIFIED if at == AT else at
    return qcew.replace_file_partition(name, src, as_at=upload, sourced_at=at, qtr=qtr)


def snapshots(lake: Lake) -> int:
    return lake("select count(*) as n from lake.snapshots()")["n"].item()


def test_a_qcew_file_has_a_schema_a_url_and_its_kinds_table() -> None:
    assert qcew.file_url(Q2026) == ZIP_2026
    assert qcew.file_url("qcew.1990_annual_singlefile") == ZIP_2026.replace("2026", "1990").replace(
        "qtrly", "annual"
    )
    assert qcew.file_url("qcew.agglevel_titles") == (
        "https://www.bls.gov/cew/classifications/aggregation/agg-level-titles-csv.csv"
    )
    for name, schema, lands in (
        (Q2026, QCEW_QTRLY_SCHEMA, TABLE),
        ("qcew.2025_annual_singlefile", QCEW_ANNUAL_SCHEMA, "lake.raw.bls.qcew.annual_singlefile"),
        ("qcew.area_titles", QCEW_SCHEMAS["qcew.area_titles"], "lake.raw.bls.qcew.area_titles"),
    ):
        assert (qcew.file_schema(name), qcew.qcew_table(name)) == (schema, lands)
        assert qcew.is_data_file(name) is (name not in QCEW_SCHEMAS)
        assert schema.names()[-1] == FILENAME


@pytest.mark.parametrize(
    "name",
    [
        "qcew.2025_q1_by_size",  # out of scope: no schema
        "qcew.20251_qtrly_singlefile",
        "qcew.2025_qtrly_singlefile/../x",
        "qcew.\uff12\uff10\uff12\uff15_qtrly_singlefile",  # fullwidth digits
        "qcew.\u0662\u0660\u0662\u0665_annual_singlefile",  # Arabic-Indic digits
        "ce.footnote",
    ],
)
def test_a_name_that_is_not_a_qcew_file_gets_no_url_table_or_fetch(
    serve: Serve, tmp_path: Path, name: str
) -> None:
    sent: Sent = serve(200, STAMPED, b"")
    assert not qcew.is_data_file(name)
    for call in (qcew.file_url, qcew.qcew_table, qcew.partition_as_at):
        with pytest.raises(ValueError, match="not a qcew file"):
            call(name)
    with pytest.raises(ValueError, match="not a qcew file"):
        qcew.fetch(started(tmp_path), name, QcewArgs(force=True))
    assert sent == []


def test_quarters() -> None:
    """``--quarter`` parses to the year's qtrly file, and a quarter of anything else is refused
    before the lake or the network."""
    assert qcew.Quarter.parse("1990-Q4") == qcew.Quarter(1990, "4")
    assert qcew.Quarter(1990, "4").name == "qcew.1990_qtrly_singlefile"
    for text in ("2026-Q5", "2026Q1", "2026-q1", "26-Q1", ""):
        with pytest.raises(ValueError, match="not a quarter"):
            qcew.Quarter.parse(text)
    assert qcew.file_rows(Q2026, "3") == ("filename = ? and qtr = ?", [Q2026, "3"])
    for name in ("qcew.2025_annual_singlefile", "qcew.area_titles"):
        with pytest.raises(ValueError, match=r"a quarter \(2\) is only of a qcew\.<year>_qtrly"):
            qcew.file_rows(name, "2")


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        (b"a,b\r\n1,x\r\n", b'a,b,"filename"\r\n1,x,"qcew.size_titles"\r\n'),
        (b"a,b\n1,x\n2,y\n", b'a,b,"filename"\n1,x,"qcew.size_titles"\n2,y,"qcew.size_titles"\n'),
        (b"a,b\r\n1,x", b'a,b,"filename"\r\n1,x,"qcew.size_titles"'),
        # blank lines anywhere (CRLF, LF, a lone CR) are dropped: polars reads one as a null row
        (b"a,b\n\n1,x\r\n\r\n\n\r", b'a,b,"filename"\n1,x,"qcew.size_titles"\r\n'),
        (b"", b""),
    ],
    ids=["crlf", "lf", "no-final-newline", "blank-lines", "empty"],
)
def test_with_filename_tags_every_line_before_its_terminator(body: bytes, expected: bytes) -> None:
    assert b"".join(qcew.with_filename("qcew.size_titles", [body])) == expected


def test_with_filename_is_the_same_whatever_the_chunking() -> None:
    """Boundaries inside fields, before ``\\n``, between ``\\r`` and ``\\n``, and empty chunks."""
    body: bytes = QTRLY.encode()
    whole: bytes = tagged(Q2026, QTRLY)
    for size in (1, 2, 3, 7, 64, len(body)):
        chunks: list[bytes] = [body[i : i + size] for i in range(0, len(body), size)]
        assert b"".join(qcew.with_filename(Q2026, [b"", *chunks, b""])) == whole, size


def test_download_unzips_tags_and_gzips(serve: Serve, tmp_path: Path) -> None:
    run: Run = started(tmp_path)
    title: bytes = b"own_code,own_title\r\n5,Private\r\n"
    for name, body, written in (
        (Q2026, ZIPPED, tagged(Q2026, QTRLY)),
        ("qcew.ownership_titles", title, tagged("qcew.ownership_titles", title.decode())),
    ):
        sent: Sent = serve(200, STAMPED, body)
        got: RawFile = qcew.download(name, run)
        assert got == RawFile(run.dir("bls.qcew") / f"{name}_20260821T130509Z.gz", MODIFIED)
        assert [(m, u) for m, u, _ in sent] == [("GET", qcew.file_url(name))]
        assert gzip.decompress(got.path.read_bytes()) == written
    assert len(list(run.dir("bls.qcew").iterdir())) == 2


@pytest.mark.parametrize(
    ("headers", "body", "match"),
    [
        (STAMPED, zipped(("a.csv", b"x\r\n"), ("b.csv", b"y\r\n")), "2 zip members"),
        (STAMPED, zipped(("a.csv", b"intact\r\n")).replace(b"intact", b"broken"), "CRC"),
        ({}, b"a,b", "HTTP 200 without a Last-Modified"),
    ],
    ids=["two-members", "bad-crc", "no-last-modified"],
)
def test_download_failure_leaves_no_file_and_is_not_retried(
    serve: Serve, tmp_path: Path, headers: Mapping[str, str], body: bytes, match: str
) -> None:
    sent: Sent = serve(200, headers, body)
    run: Run = started(tmp_path)
    with pytest.raises((ValueError, zipfile.BadZipFile), match=match):
        qcew.download("qcew.2025_annual_singlefile", run)
    assert len(sent) == 1
    assert list(run.dir("bls.qcew").iterdir()) == []


def test_defaults_and_year_files_are_the_pages_data_files_from_one_get(serve: Serve) -> None:
    """No HEAD: fetch HEADs only the files the lake holds (``discover``, which HEADs them all,
    refuses a HEAD without a ``Last-Modified``)."""
    sent: Sent = serve(200, {}, HTML.encode())
    data: tuple[str, str] = ("qcew.2025_annual_singlefile", Q2026)
    assert qcew.defaults() == (*QCEW_SCHEMAS, *data)
    assert [(m, url) for m, url, _ in sent] == [("GET", INDEX_URL)]
    assert qcew.year_files(2025) == ("qcew.2025_annual_singlefile",)
    with pytest.raises(ValueError, match=f"no qcew data file for 2024 on {INDEX_URL}"):
        qcew.year_files(2024)  # linked relatively, which is not a data file
    with pytest.raises(ValueError, match=r"qcew\.area_titles: HEAD without"):
        qcew.discover()


@pytest.mark.parametrize("sized", [True, False], ids=["head-sized", "get-counted"])
def test_discover_heads_every_default(serve: Serve, sized: bool) -> None:
    """One GET of the page, then an identity HEAD per file (never a GET of a zip), plus an identity
    GET to count the body when the HEAD withholds its size (www.bls.gov's agg-level titles)."""
    headers: dict[str, str] = {"Last-Modified": LAST_MODIFIED}
    if sized:
        headers["Content-Length"] = str(len(HTML))
    sent: Sent = serve(200, headers, HTML.encode())
    entries = qcew.discover()
    assert [(e.name, e.kind) for e in entries] == [
        *((name, "table") for name in QCEW_SCHEMAS),
        ("qcew.2025_annual_singlefile", "data"),
        (Q2026, "data"),
    ]
    assert {(e.size, e.modified) for e in entries} == {(len(HTML), MODIFIED)}
    per_file: list[str] = ["HEAD"] if sized else ["HEAD", "GET"]
    assert [m for m, *_ in sent] == ["GET", *per_file * len(entries)]
    assert sent[-1][1] == ZIP_2026
    assert sent[0][2].get("Accept-Encoding") != "identity"  # the page is gzip-friendly
    assert {h.get("Accept-Encoding") for *_, h in sent[1:]} == {"identity"}


@pytest.mark.parametrize(
    "src",
    [
        tagged(Q2026, QTRLY.replace(",", "\t")),
        tagged(Q2026, QTRLY.replace('"avg_wkly_wage"', '"avg_weekly_wage"')),
        QTRLY.encode(),  # as served, without the filename column
    ],
    ids=["separator", "header", "untagged"],
)
def test_sink_rejects_drift_before_the_lake(tmp_path: Path, src: bytes) -> None:
    """No lake here: the header is checked before the sink attaches one."""
    (tmp_path / Q2026).write_bytes(src)
    with pytest.raises(ValueError, match=r"columns .* != expected"):
        qcew.replace_file_partition(Q2026, tmp_path / Q2026, as_at=MODIFIED, sourced_at=AT)
    (tmp_path / Q2026).write_bytes(tagged(Q2026, QTRLY))
    for as_at, sourced_at in (
        (MODIFIED.replace(tzinfo=None), AT),
        (MODIFIED, AT.replace(tzinfo=None)),
    ):
        with pytest.raises(ValueError, match="naive"):
            qcew.replace_file_partition(Q2026, tmp_path / Q2026, as_at=as_at, sourced_at=sourced_at)


def test_v5_declares_each_table_as_the_sink_writes_it(lake: Lake) -> None:
    """Every ``raw.bls.qcew`` table has the sink's columns in file order then the three lineage
    columns, NOT NULL but for the disclosure codes, and is partitioned by ``filename``.
    (``test_sink_types_every_kind`` reads the types back: ``insert ... by name`` would cast
    silently.)"""
    expected: dict[str, list[tuple[str, str]]] = {
        qcew.qcew_table(n).removeprefix("lake.raw.bls.qcew."): [
            (c, "YES" if c in DISCLOSURE else "NO") for c in [*qcew.file_schema(n), *LINEAGE_SCHEMA]
        ]
        for n in ("qcew.1990_qtrly_singlefile", "qcew.2026_annual_singlefile", *QCEW_SCHEMAS)
    }
    with open_lake("read") as con:
        declared: list[str] = tables(con, "raw", "bls.qcew")
    assert declared == sorted(expected)
    assert {
        t: lake(f"describe {table('raw', 'bls.qcew', t)}").select("column_name", "null").rows()
        for t in declared
    } == expected
    # the leaf names are QCEW's alone: no other dataset has a table called any of them
    names: str = ", ".join(f"'{t}'" for t in declared)
    assert sorted(
        lake(
            "select t.table_name, c.column_name, pc.transform "  # noqa: S608
            "from __ducklake_metadata_lake.ducklake_partition_column pc "
            "join __ducklake_metadata_lake.ducklake_partition_info pi using (partition_id) "
            "join __ducklake_metadata_lake.ducklake_table t on t.table_id = pc.table_id "
            "join __ducklake_metadata_lake.ducklake_column c "
            "on c.table_id = pc.table_id and c.column_id = pc.column_id "
            "where pi.end_snapshot is null and t.end_snapshot is null "
            f"and t.table_name in ({names})"  # V6's hmda tables are partitioned too
        ).rows()
    ) == [(t, FILENAME, "identity") for t in declared]


def test_sink_types_every_kind(lake: Lake, tmp_path: Path) -> None:
    """Codes keep their zeros and hyphens, ``-`` and ``N`` stay text, an empty flag is the only
    null, wages pass 2^31, and quoting may be mixed (a title's comma inside its quotes)."""
    assert sink(tmp_path, Q2026, QTRLY) == 3
    assert sink(tmp_path, "qcew.2025_annual_singlefile", ANNUAL) == 1
    titles: str = 'area_fips,area_title\r\n01001,"Autauga County, Alabama"\r\n"US000",U.S. TOTAL'
    assert sink(tmp_path, "qcew.area_titles", titles) == 2
    q: pl.DataFrame = lake(f"from {TABLE} order by area_fips")
    assert q.schema == pl.Schema({**QCEW_QTRLY_SCHEMA, **LINEAGE_SCHEMA})
    assert q.select("area_fips", "industry_code", "year", *DISCLOSURE, "qtrly_estabs").rows() == [
        ("01000", "31-33", 2026, None, None, None, 1234),
        ("01001", "10", 1990, "-", None, None, 0),
        ("C1018", "10", 2026, "N", "N", "N", 10),
    ]
    assert q.select("lq_qtrly_estabs", "oty_qtrly_estabs_chg", "oty_qtrly_estabs_pct_chg").rows()[
        0
    ] == (1.05, -12, -2.4)
    assert q.select(FILENAME, *LINEAGE).rows() == [
        (Q2026, Q1_2026, MODIFIED, AT),
        (Q2026, date(1990, 8, 1), MODIFIED, AT),  # by the row's own year, not the file's
        (Q2026, Q1_2026, MODIFIED, AT),
    ]
    assert q.drop(*DISCLOSURE).null_count().sum_horizontal().item() == 0
    a: pl.DataFrame = lake("from lake.raw.bls.qcew.annual_singlefile")
    assert a.schema == pl.Schema({**QCEW_ANNUAL_SCHEMA, **LINEAGE_SCHEMA})
    wages: tuple[str, ...] = ("total_annual_wages", "oty_taxable_annual_wages_chg")
    assert a.select("qtr", *wages, *DISCLOSURE).rows() == [
        ("A", 12_553_000_000_000, -9_982_526_190, None, None, None)
    ]
    t: pl.DataFrame = lake("from lake.raw.bls.qcew.area_titles order by area_fips")
    assert t.schema == pl.Schema({**QCEW_SCHEMAS["qcew.area_titles"], **LINEAGE_SCHEMA})
    assert t.drop(*LINEAGE).rows() == [
        ("01001", "Autauga County, Alabama", "qcew.area_titles"),
        ("US000", "U.S. TOTAL", "qcew.area_titles"),
    ]


def test_sink_replaces_only_its_partition_and_rolls_back_whole(
    lake: Lake, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Two years share the table, each its own ``filename=`` parquet directory. A re-sink drops
    its year's file whole (no delete file) and leaves the other's untouched; a cast failure or a
    count mismatch commits nothing."""
    lake("call lake.set_option('data_inlining_row_limit', 0)")  # even 3 rows go to parquet
    y2025: str = "qcew.2025_qtrly_singlefile"
    assert sink(tmp_path, y2025, QTRLY.replace('"2026"', '"2025"')) == 3
    assert sink(tmp_path, Q2026, QTRLY) == 3
    files: str = "from ducklake_list_files('lake', 'qtrly_singlefile', schema => 'raw.bls.qcew')"
    before: list[str] = sorted(lake(files)["data_file"].to_list())
    assert [f.rsplit("/", 2)[1] for f in before] == [f"{FILENAME}={y2025}", f"{FILENAME}={Q2026}"]
    held: pl.DataFrame = lake(f"from {TABLE} where {FILENAME} = '{y2025}' order by area_fips")
    count: int = snapshots(lake)
    for token in ("", "(D)"):  # a blank measure is not a null
        with pytest.raises(duckdb.InvalidInputException, match="qtrly_estabs"):
            sink(tmp_path, Q2026, QTRLY.replace('"",1234,', f'"",{token},'), LATER)
    with monkeypatch.context() as mp:
        mp.setattr(pl, "len", lambda: pl.lit(4))  # the independent count disagrees
        with pytest.raises(ValueError, match=r"wrote \[\(3,\)\], counted 4"):
            sink(tmp_path, Q2026, QTRLY, LATER)
    assert snapshots(lake) == count
    # BLS revises 2026: its disclosed row is suppressed and the 1990-style row is gone
    revised: str = QTRLY.rsplit('"01001"', 1)[0].replace('"",1234,', '"N",0,')
    assert sink(tmp_path, Q2026, revised, LATER) == 2
    after: list[str] = sorted(lake(files)["data_file"].to_list())
    assert after[0] == before[0]  # 2025's parquet file untouched
    assert after[1] != before[1]  # 2026's dropped whole, a new one written
    assert lake(
        "select delete_file_count from ducklake_table_info('lake') "
        "where table_name = 'qtrly_singlefile'"
    )["delete_file_count"].to_list() == [0]
    rows: pl.DataFrame = lake(f"from {TABLE} order by {FILENAME}, area_fips")
    assert rows.filter(pl.col(FILENAME) == y2025).equals(held)
    assert rows.filter(pl.col(FILENAME) == Q2026).select(
        "area_fips", "disclosure_code", "qtrly_estabs", *LINEAGE
    ).rows() == [
        # a revision moves the as-at date (and a refetch the sourced-at), never the effective date
        ("01000", "N", 0, Q1_2026, LATER, LATER),
        ("C1018", "N", 10, Q1_2026, LATER, LATER),
    ]


def test_sink_stamps_each_row_with_its_quarters_release_month(lake: Lake, tmp_path: Path) -> None:
    """Q1 is August, Q2 December, Q3 March and Q4 June of the next year; an annual row June of the
    next year, with Q4; all by the row's own ``year`` and ``qtr``, on the first of the month. A
    title has no period: the UTC date of its upload, whatever zone the stamp arrived in."""
    row: str = QTRLY.split("\r\n")[1]
    quarters: str = header(QCEW_QTRLY_SCHEMA) + "".join(
        row.replace('"2026","1"', f'"{year}","{qtr}"') + "\r\n"
        for year in (1990, 2025)
        for qtr in "1234"
    )
    assert sink(tmp_path, "qcew.2025_qtrly_singlefile", quarters) == 8
    assert lake(
        f"select year, qtr, {EFFECTIVE_DATE} from {TABLE} order by all"  # noqa: S608
    ).rows() == [
        (1990, "1", date(1990, 8, 1)),
        (1990, "2", date(1990, 12, 1)),
        (1990, "3", date(1991, 3, 1)),
        (1990, "4", date(1991, 6, 1)),
        (2025, "1", date(2025, 8, 1)),
        (2025, "2", date(2025, 12, 1)),
        (2025, "3", date(2026, 3, 1)),
        (2025, "4", date(2026, 6, 1)),
    ]
    annual: str = ANNUAL + ANNUAL.split("\r\n")[1].replace('"2025","A"', '"1990","A"') + "\r\n"
    assert sink(tmp_path, "qcew.2025_annual_singlefile", annual) == 2
    assert lake(
        f"select year, {EFFECTIVE_DATE} from lake.raw.bls.qcew.annual_singlefile order by all"  # noqa: S608
    ).rows() == [(1990, date(1991, 6, 1)), (2025, date(2026, 6, 1))]
    # 2026-09-02 08:30 in Tokyo is still 2026-09-01 in UTC
    tokyo: datetime = datetime(2026, 9, 2, 8, 30, tzinfo=timezone(timedelta(hours=9)))
    (src := tmp_path / "qcew.size_titles").write_bytes(
        tagged("qcew.size_titles", "size_code,size_title\r\n0,All sizes\r\n1,Fewer than 5\r\n")
    )
    assert qcew.replace_file_partition("qcew.size_titles", src, as_at=tokyo, sourced_at=AT) == 2
    assert lake("from lake.raw.bls.qcew.size_titles").select(LINEAGE).unique().rows() == [
        (date(2026, 9, 1), tokyo.astimezone(UTC), AT)
    ]
    assert qcew.partition_as_at("qcew.size_titles") == tokyo


@pytest.mark.parametrize(
    ("name", "body"),
    [
        (Q2026, QTRLY.replace('"2026","1"', '"2026","A"')),
        (Q2026, QTRLY.replace('"2026","1"', '"2026","5"')),
        ("qcew.2025_annual_singlefile", ANNUAL.replace('"2025","A"', '"2025","4"')),
    ],
    ids=["annual-in-qtrly", "fifth-quarter", "quarter-in-annual"],
)
def test_sink_refuses_a_quarter_its_kind_has_no_release_month_for(
    lake: Lake, tmp_path: Path, name: str, body: str
) -> None:
    """The period map is strict: a ``qtr`` with no scheduled month raises when the lake pulls the
    stream, never a null or a guessed date, and nothing is committed."""
    count: int = snapshots(lake)
    with pytest.raises(duckdb.InvalidInputException, match="replace_strict"):
        sink(tmp_path, name, body)
    assert snapshots(lake) == count
    assert lake(f"select count(*) as n from {qcew.qcew_table(name)}")["n"].item() == 0  # noqa: S608


def test_sink_a_quarter_replaces_only_that_quarters_rows(lake: Lake, tmp_path: Path) -> None:
    """Q1 is in the lake from upload ``MODIFIED``; sinking Q2 of upload ``LATER`` (whose Q1 is
    revised) leaves the held Q1, and the partition no longer has one stamp until a whole sink.
    Each quarter's rows carry that quarter's release month and their own sink's two stamps."""
    q2: str = QTRLY.split("\r\n")[1].replace('"1","",1234', '"2","",77') + "\r\n"
    assert sink(tmp_path, Q2026, QTRLY) == 3
    assert qcew.partition_as_at(Q2026) == qcew.partition_as_at(Q2026, "1") == MODIFIED
    assert qcew.partition_as_at(Q2026, "2") is None
    with pytest.raises(ValueError, match=f"{Q2026}: no rows of quarter 3"):
        sink(tmp_path, Q2026, QTRLY, LATER, qtr="3")
    revised: str = QTRLY.replace('"",1234,', '"N",0,') + q2  # B revises Q1 too
    assert sink(tmp_path, Q2026, revised, LATER, qtr="2") == 1
    rows: pl.DataFrame = lake(f"from {TABLE} order by qtr, area_fips")
    assert rows.select("qtr", "area_fips", "qtrly_estabs", *LINEAGE).rows() == [
        ("1", "01000", 1234, Q1_2026, MODIFIED, AT),  # the held Q1, not the revised one
        ("1", "01001", 0, date(1990, 8, 1), MODIFIED, AT),
        ("1", "C1018", 10, Q1_2026, MODIFIED, AT),
        ("2", "01000", 77, date(2026, 12, 1), LATER, LATER),
    ]
    assert qcew.partition_as_at(Q2026, "2") == LATER
    assert qcew.partition_as_at(Q2026) is None  # two uploads: no one stamp
    assert sink(tmp_path, Q2026, QTRLY + q2, LATER) == 4  # a whole sink: one upload again
    assert qcew.partition_as_at(Q2026) == LATER
    whole: pl.DataFrame = lake(f"from {TABLE}")
    assert whole.select(AS_AT_DATE, SOURCED_AT).unique().rows() == [(LATER, LATER)]
    assert whole.group_by("qtr", EFFECTIVE_DATE).len().sort("qtr", EFFECTIVE_DATE).rows() == [
        ("1", date(1990, 8, 1), 1),  # the same dates as before the re-sink
        ("1", Q1_2026, 2),
        ("2", date(2026, 12, 1), 1),
    ]


def test_sink_a_quarter_adds_the_quarters_the_partition_lacks(
    serve: Serve, lake: Lake, tmp_path: Path
) -> None:
    """A partition whose rows carry one upload's stamp is that upload whole, whatever sank it. A
    quarter sunk into an empty partition brings the file's other quarter with it, so the whole
    fetch that follows is rightly ``unchanged``; a quarter re-sunk from a newer upload adds that
    upload's new quarter but leaves the held one, and the partition has two stamps until the held
    quarter is re-sunk too."""
    q1: str = QTRLY.split("\r\n")[1] + "\r\n"
    q2, q3 = (q1.replace('"1","",1234', f'"{q}","",77') for q in "23")
    sent: Sent = serve(200, STAMPED, zipped(("2026.q1-q2.singlefile.csv", (QTRLY + q2).encode())))
    r: FetchResult = qcew.fetch(started(tmp_path, AT), Q2026, QcewArgs(qtr="2"))
    assert (r.status, r.as_at, r.rows) == ("downloaded", MODIFIED, 4)  # Q2's row and Q1's three
    assert qcew.partition_as_at(Q2026) == MODIFIED
    sent.clear()
    assert qcew.fetch(started(tmp_path, LATER), Q2026, QcewArgs()).status == "unchanged"
    assert [m for m, *_ in sent] == ["HEAD"]
    stamps: str = (
        f"select qtr, count(*) as n, min({AS_AT_DATE}) as first, max({AS_AT_DATE}) as last "  # noqa: S608
        f"from {TABLE} group by all order by all"
    )
    assert lake(stamps).rows() == [("1", 3, MODIFIED, MODIFIED), ("2", 1, MODIFIED, MODIFIED)]

    later: str = header(QCEW_QTRLY_SCHEMA) + q1 + q2.replace(",77,", ",78,") + q3
    assert sink(tmp_path, Q2026, later, LATER, qtr="2") == 2  # Q2 replaced, the new Q3 added
    assert lake(stamps).rows() == [
        ("1", 3, MODIFIED, MODIFIED),  # held: not this sink's quarter, so not replaced
        ("2", 1, LATER, LATER),
        ("3", 1, LATER, LATER),
    ]
    assert qcew.partition_as_at(Q2026) is None
    assert sink(tmp_path, Q2026, later, LATER, qtr="1") == 1  # the upload's one Q1 row
    assert lake(stamps).rows() == [(q, 1, LATER, LATER) for q in "123"]
    assert qcew.partition_as_at(Q2026) == LATER


def test_fetch_downloads_only_when_the_served_upload_differs(
    serve: Serve, lake: Lake, tmp_path: Path
) -> None:
    """Another year's partition is not this file's (GET, no HEAD); the same upload again is one
    HEAD and no write; a rolled-back upload (equality, not "newer") is HEAD then GET, replacing only
    2026; ``force`` skips the HEAD. Only ``dd_as_at_date`` is compared: an unchanged file keeps the
    ``dd_sourced_at`` of the run that downloaded it, and its effective dates never move."""
    y2025: str = "qcew.2025_qtrly_singlefile"
    assert sink(tmp_path, y2025, QTRLY.replace('"2026"', '"2025"')) == 3
    sent: Sent = serve(200, STAMPED, ZIPPED)
    r: FetchResult = qcew.fetch(first := started(tmp_path, AT), Q2026, QcewArgs())
    gz: Path = first.dir("bls.qcew") / f"{Q2026}_20260821T130509Z.gz"
    assert r == FetchResult(Q2026, "downloaded", MODIFIED, gz.stat().st_size, 3, TABLE)
    assert [m for m, *_ in sent] == ["GET"]

    count: int = snapshots(lake)
    sent = serve(200, STAMPED, ZIPPED)
    run: Run = started(tmp_path, LATER)
    assert qcew.fetch(run, Q2026, QcewArgs()) == r._replace(status="unchanged", bytes=0, rows=0)
    assert [(m, u, h.get("Accept-Encoding")) for m, u, h in sent] == [
        ("HEAD", ZIP_2026, "identity")
    ]
    assert (list(run.dir("bls.qcew").iterdir()), snapshots(lake)) == ([], count)
    held: pl.DataFrame = lake(f"from {TABLE} where {FILENAME} = '{Q2026}'")
    assert held.select(AS_AT_DATE, SOURCED_AT).unique().rows() == [(MODIFIED, AT)]

    rolled_back: datetime = datetime(2026, 5, 21, 13, 5, 9, tzinfo=UTC)
    sent = serve(200, {"Last-Modified": "Thu, 21 May 2026 13:05:09 GMT"}, ZIPPED)
    r = qcew.fetch(run, Q2026, QcewArgs())
    assert (r.status, r.as_at, r.rows) == ("downloaded", rolled_back, 3)
    assert [(m, url) for m, url, _ in sent] == [("HEAD", ZIP_2026), ("GET", ZIP_2026)]
    assert qcew.partition_as_at(Q2026) == rolled_back

    sent.clear()
    assert qcew.fetch(started(tmp_path, LATEST), Q2026, QcewArgs(force=True)).rows == 3
    assert [m for m, *_ in sent] == ["GET"]
    rows: pl.DataFrame = lake(f"from {TABLE}")
    assert rows.group_by(FILENAME, AS_AT_DATE, SOURCED_AT).len().sort(FILENAME).rows() == [
        (y2025, MODIFIED, AT, 3),
        (Q2026, rolled_back, LATEST, 3),  # forced: the same upload again, sourced by the last run
    ]
    assert sorted(rows[EFFECTIVE_DATE].unique().to_list()) == [
        date(1990, 8, 1),
        date(2025, 8, 1),
        Q1_2026,
    ]


def test_fetch_on_a_lake_without_the_table_fails_before_any_request(
    serve: Serve, lake: Lake, tmp_path: Path
) -> None:
    """Not migrated through V5: the lookup is a catalog error before the HEAD or the GET; with
    ``force`` it is the sink that refuses, and it never creates the table."""
    lake(f"drop table {TABLE}")
    sent: Sent = serve(200, STAMPED, ZIPPED)
    run: Run = started(tmp_path)
    with pytest.raises(duckdb.CatalogException, match="qtrly_singlefile"):
        qcew.fetch(run, Q2026, QcewArgs())
    assert sent == []
    with pytest.raises(duckdb.CatalogException, match="qtrly_singlefile"):
        qcew.fetch(run, Q2026, QcewArgs(force=True))
    assert [m for m, *_ in sent] == ["GET"]
    with pytest.raises(duckdb.CatalogException):
        lake(f"from {TABLE}")
