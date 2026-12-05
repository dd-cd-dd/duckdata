"""QCEW (``qcew``): ``with_filename``, the download page, synthetic CSVs sunk into a real lake (a
file's or a quarter's partition replaced in one transaction), and fetch against it."""

import io
import zipfile
from collections.abc import Callable, Mapping
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Final

import duckdb
import polars as pl
import pytest

from dd_scrape.bls import FetchResult, QcewArgs, Qtr, Run, qcew
from dd_scrape.bls._qcew import (
    FILENAME,
    INDEX_URL,
    QCEW_ANNUAL_SCHEMA,
    QCEW_QTRLY_SCHEMA,
    QCEW_SCHEMAS,
)
from duckdata import AS_AT_DATE, LINEAGE, SOURCED_AT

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
"""A 2026 quarterly singlefile, all Q1: every code quoted, measures bare, CRLF. A disclosed row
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
    run.dir("bls.qcew").mkdir(parents=True, exist_ok=True)
    return run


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
    """Write ``body`` as ``download`` would for ``name`` and sink it (or its quarter), sourced
    ``at`` and as at ``MODIFIED`` if that is ``AT``, else ``at``: a later run's rows are a later
    upload's."""
    (src := tmp_path / name).write_bytes(b"".join(qcew.with_filename(name, [body.encode()])))
    upload: datetime = MODIFIED if at == AT else at
    return qcew.replace_file_partition(name, src, as_at=upload, sourced_at=at, qtr=qtr)


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        (b"a,b\n1,x\n2,y\n", b'a,b,"filename"\n1,x,"qcew.size_titles"\n2,y,"qcew.size_titles"\n'),
        (b"a,b\r\n1,x", b'a,b,"filename"\r\n1,x,"qcew.size_titles"'),
        # blank lines anywhere (CRLF, LF, a lone CR) are dropped: polars reads one as a null row
        (b"a,b\n\n1,x\r\n\r\n\n\r", b'a,b,"filename"\n1,x,"qcew.size_titles"\r\n'),
    ],
    ids=["lf", "no-final-newline", "blank-lines"],
)
def test_with_filename_tags_every_line_before_its_terminator_however_chunked(
    body: bytes, expected: bytes
) -> None:
    """Boundaries inside fields, between ``\\r`` and ``\\n``, and empty chunks."""
    for size in (1, 2, 3, len(body) or 1):
        chunks: list[bytes] = [b"", *(body[i : i + size] for i in range(0, len(body), size)), b""]
        assert b"".join(qcew.with_filename("qcew.size_titles", chunks)) == expected, size


def test_defaults_and_year_files_are_the_pages_data_files_from_one_get(serve: Serve) -> None:
    sent: Sent = serve(200, {}, HTML.encode())
    data: tuple[str, str] = ("qcew.2025_annual_singlefile", Q2026)
    assert qcew.defaults() == (*QCEW_SCHEMAS, *data)
    assert [(m, url) for m, url, _ in sent] == [("GET", INDEX_URL)]
    assert qcew.year_files(2025) == ("qcew.2025_annual_singlefile",)
    with pytest.raises(ValueError, match=f"no qcew data file for 2024 on {INDEX_URL}"):
        qcew.year_files(2024)  # linked relatively, which is not a data file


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
    assert {h.get("Accept-Encoding") for *_, h in sent[1:]} == {"identity"}


def test_a_corrupt_zip_leaves_no_file_and_is_not_retried(serve: Serve, tmp_path: Path) -> None:
    """The member's CRC is checked as it streams out, at its end: inside ``store_raw``."""
    sent: Sent = serve(200, STAMPED, zipped(("a.csv", b"intact\r\n")).replace(b"intact", b"broken"))
    run: Run = started(tmp_path)
    with pytest.raises(zipfile.BadZipFile, match="CRC"):
        qcew.download("qcew.2025_annual_singlefile", run)
    assert len(sent) == 1
    assert list(run.dir("bls.qcew").iterdir()) == []


def test_sink_refuses_a_column_bls_adds(tmp_path: Path) -> None:
    """Columns are selected by name, so a new one would be dropped silently: the header must match
    whole. No lake here: it is checked before the sink attaches one."""
    with pytest.raises(ValueError, match=r"columns .* != expected"):
        sink(tmp_path, Q2026, QTRLY.replace('"avg_wkly_wage"', '"avg_wkly_wage","new_wage"'))


def test_sink_types_every_kind(serve: Serve, lake: Lake, tmp_path: Path) -> None:
    """Codes keep their zeros and hyphens, ``-`` and ``N`` stay text, an empty flag is the only
    null, wages pass 2^31, and a title CSV (fetched, not zipped) may mix its quoting."""
    assert sink(tmp_path, Q2026, QTRLY) == 3
    assert sink(tmp_path, "qcew.2025_annual_singlefile", ANNUAL) == 1
    q: pl.DataFrame = lake(f"from {TABLE} order by area_fips")
    assert q.select("area_fips", "industry_code", "year", *DISCLOSURE, "qtrly_estabs").rows() == [
        ("01000", "31-33", 2026, None, None, None, 1234),
        ("01001", "10", 1990, "-", None, None, 0),
        ("C1018", "10", 2026, "N", "N", "N", 10),
    ]
    assert q.select("lq_qtrly_estabs", "oty_qtrly_estabs_chg", "oty_qtrly_estabs_pct_chg").row(
        0
    ) == (1.05, -12, -2.4)
    assert q.select(FILENAME, *LINEAGE).rows() == [
        (Q2026, Q1_2026, MODIFIED, AT),
        (Q2026, date(1990, 8, 1), MODIFIED, AT),  # by the row's own year, not the file's
        (Q2026, Q1_2026, MODIFIED, AT),
    ]
    assert lake(
        "select qtr, total_annual_wages, oty_taxable_annual_wages_chg, disclosure_code "
        "from lake.raw.bls.qcew.annual_singlefile"
    ).rows() == [("A", 12_553_000_000_000, -9_982_526_190, None)]
    titles: bytes = b'area_fips,area_title\r\n01001,"Autauga County, Alabama"\r\n"US000",U.S. TOTAL'
    sent: Sent = serve(200, STAMPED, titles)
    assert qcew.fetch(started(tmp_path), "qcew.area_titles", QcewArgs()).rows == 2
    assert [u for _, u, _ in sent] == [qcew.TITLE_URLS["qcew.area_titles"]]
    assert lake("from lake.raw.bls.qcew.area_titles order by area_fips").rows() == [
        ("01001", "Autauga County, Alabama", "qcew.area_titles", date(2026, 8, 21), MODIFIED, AT),
        ("US000", "U.S. TOTAL", "qcew.area_titles", date(2026, 8, 21), MODIFIED, AT),
    ]


def test_sink_replaces_only_its_partition_and_rolls_back_whole(
    lake: Lake, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Two years share the table; a re-sink replaces its year's rows and leaves the other's; a cast
    failure or a count mismatch commits nothing."""
    y2025: str = "qcew.2025_qtrly_singlefile"
    assert sink(tmp_path, y2025, QTRLY.replace('"2026"', '"2025"')) == 3
    assert sink(tmp_path, Q2026, QTRLY) == 3
    held: pl.DataFrame = lake(f"from {TABLE} order by {FILENAME}, area_fips")
    count: int = lake("from lake.snapshots()").height
    for token in ("", "(D)"):  # a blank measure is not a null
        with pytest.raises(duckdb.InvalidInputException, match="qtrly_estabs"):
            sink(tmp_path, Q2026, QTRLY.replace('"",1234,', f'"",{token},'), LATER)
    with monkeypatch.context() as mp:
        mp.setattr(pl, "len", lambda: pl.lit(4))  # the independent count disagrees
        with pytest.raises(ValueError, match=r"wrote \[\(3,\)\], counted 4"):
            sink(tmp_path, Q2026, QTRLY, LATER)
    assert lake("from lake.snapshots()").height == count
    assert lake(f"from {TABLE} order by {FILENAME}, area_fips").equals(held)
    # BLS revises 2026: its disclosed row is suppressed and the 1990-style row is gone
    revised: str = QTRLY.rsplit('"01001"', 1)[0].replace('"",1234,', '"N",0,')
    assert sink(tmp_path, Q2026, revised, LATER) == 2
    rows: pl.DataFrame = lake(f"from {TABLE} order by {FILENAME}, area_fips")
    assert rows.filter(pl.col(FILENAME) == y2025).equals(held.filter(pl.col(FILENAME) == y2025))
    assert rows.filter(pl.col(FILENAME) == Q2026).select(
        "area_fips", "disclosure_code", "qtrly_estabs", *LINEAGE
    ).rows() == [
        # a revision moves the as-at date (and a refetch the sourced-at), never the effective date
        ("01000", "N", 0, Q1_2026, LATER, LATER),
        ("C1018", "N", 10, Q1_2026, LATER, LATER),
    ]


def test_a_quarter_replaces_its_rows_and_adds_the_quarters_the_partition_lacks(
    serve: Serve, lake: Lake, tmp_path: Path
) -> None:
    """A partition whose rows carry one upload's stamp is that upload whole, whatever sank it. A
    quarter fetched into an empty partition brings the file's other quarter with it, so the whole
    fetch that follows is rightly ``unchanged``; a quarter re-sunk from a newer upload replaces
    only its own rows and adds the upload's new quarter, leaving the held one (not revised) and
    the partition with two stamps until the held quarter is re-sunk too."""
    q1: str = QTRLY.split("\r\n")[1] + "\r\n"
    q2, q3 = (q1.replace('"1","",1234', f'"{q}","",77') for q in "23")
    sent: Sent = serve(200, STAMPED, zipped(("2026.q1-q2.singlefile.csv", (QTRLY + q2).encode())))
    r: FetchResult = qcew.fetch(started(tmp_path, AT), Q2026, QcewArgs(qtr="2"))
    assert (r.status, r.as_at, r.rows) == ("downloaded", MODIFIED, 4)  # Q2's row and Q1's three
    sent.clear()
    assert qcew.fetch(started(tmp_path, LATER), Q2026, QcewArgs()).status == "unchanged"
    assert [m for m, *_ in sent] == ["HEAD"]
    with pytest.raises(ValueError, match=f"{Q2026}: no rows of quarter 3"):
        sink(tmp_path, Q2026, QTRLY, LATER, qtr="3")

    stamps: str = (
        f"select qtr, count(*), min({AS_AT_DATE}), max({AS_AT_DATE}), sum(qtrly_estabs) "  # noqa: S608
        f"from {TABLE} group by all order by all"
    )
    later: str = (
        header(QCEW_QTRLY_SCHEMA) + q1.replace(",1234,", ",9,") + q2.replace(",77,", ",78,") + q3
    )
    assert sink(tmp_path, Q2026, later, LATER, qtr="2") == 2  # Q2 replaced, the new Q3 added
    assert lake(stamps).rows() == [
        ("1", 3, MODIFIED, MODIFIED, 1244),  # held: not this sink's quarter, so not revised
        ("2", 1, LATER, LATER, 78),
        ("3", 1, LATER, LATER, 77),
    ]
    assert (qcew.partition_as_at(Q2026), qcew.partition_as_at(Q2026, "2")) == (None, LATER)
    assert sink(tmp_path, Q2026, later, LATER, qtr="1") == 1  # the upload's one Q1 row
    assert lake(stamps).rows() == [
        ("1", 1, LATER, LATER, 9),
        ("2", 1, LATER, LATER, 78),
        ("3", 1, LATER, LATER, 77),
    ]
    assert qcew.partition_as_at(Q2026) == LATER


def test_fetch_downloads_only_when_the_served_upload_differs(
    serve: Serve, lake: Lake, tmp_path: Path
) -> None:
    """Another year's partition is not this file's (GET, no HEAD); the same upload again is one
    HEAD and no write; a rolled-back upload (equality, not "newer") is HEAD then GET; ``force``
    skips the HEAD. An unchanged file keeps the ``dd_sourced_at`` of the run that downloaded it."""
    y2025: str = "qcew.2025_qtrly_singlefile"
    assert sink(tmp_path, y2025, QTRLY.replace('"2026"', '"2025"')) == 3
    sent: Sent = serve(200, STAMPED, ZIPPED)
    r: FetchResult = qcew.fetch(first := started(tmp_path, AT), Q2026, QcewArgs())
    gz: Path = first.dir("bls.qcew") / f"{Q2026}_20260821T130509Z.gz"
    assert r == FetchResult(Q2026, "downloaded", MODIFIED, gz.stat().st_size, 3, TABLE)
    assert [(m, u) for m, u, _ in sent] == [("GET", ZIP_2026)]

    count: int = lake("from lake.snapshots()").height
    sent = serve(200, STAMPED, ZIPPED)
    run: Run = started(tmp_path, LATER)
    assert qcew.fetch(run, Q2026, QcewArgs()) == r._replace(status="unchanged", bytes=0, rows=0)
    assert [(m, u, h.get("Accept-Encoding")) for m, u, h in sent] == [
        ("HEAD", ZIP_2026, "identity")
    ]
    assert list(run.dir("bls.qcew").iterdir()) == []
    assert lake("from lake.snapshots()").height == count

    rolled_back: datetime = datetime(2026, 5, 21, 13, 5, 9, tzinfo=UTC)
    sent = serve(200, {"Last-Modified": "Thu, 21 May 2026 13:05:09 GMT"}, ZIPPED)
    r = qcew.fetch(run, Q2026, QcewArgs())
    assert (r.status, r.as_at, r.rows) == ("downloaded", rolled_back, 3)
    assert [m for m, *_ in sent] == ["HEAD", "GET"]

    sent.clear()
    assert qcew.fetch(started(tmp_path, LATEST), Q2026, QcewArgs(force=True)).rows == 3
    assert [m for m, *_ in sent] == ["GET"]
    assert lake(f"from {TABLE}").group_by(FILENAME, AS_AT_DATE, SOURCED_AT).len().sort(
        FILENAME
    ).rows() == [
        (y2025, MODIFIED, AT, 3),
        (Q2026, rolled_back, LATEST, 3),  # forced: the same upload again, sourced by the last run
    ]
