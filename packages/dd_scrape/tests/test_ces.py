"""CES (``ce`` and ``sm``): the IIS directory listing, the offline defaults, the download and its
retries, fetch against what the lake already holds, and sinking synthetic files into a real lake
(exact schema, null tokens, LF-only padded mappings).
"""

import gzip
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Final, Literal

import duckdb
import niquests
import polars as pl
import pytest

from dd_scrape.bls import (
    CE,
    DATA_SCHEMA,
    EXTRACTED_AT,
    SM,
    SRC_MODIFIED_AT,
    BlsDatabase,
    CesArgs,
    FetchResult,
    RawFile,
    Run,
    bls_table,
    ces,
    is_data_file,
    replace_raw_table,
    table_modified,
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
STAMP: Final = {EXTRACTED_AT: pl.Datetime("us", "UTC"), SRC_MODIFIED_AT: pl.Datetime("us", "UTC")}
"""The two lineage columns every bls.raw table ends with, and what they are stamped with here."""
BODY: Final = (
    b"footnote_code\tfootnote_text\r\n"
    b"A\tData unavailable due to the 2025 lapse in appropriations.\r\n" * 40
)
HTML: Final = """<html><body><H1>download.bls.gov - /pub/time.series/sm/</H1><hr><pre>
<A HREF="/pub/time.series/">[To Parent Directory]</A><br><br>
    10/20/2026  2:00 PM        <dir> <A HREF="/pub/time.series/sm/arcsm/">arcsm</A><br>
    10/20/2026  2:00 PM        30133 <A HREF="/pub/time.series/sm/sm.area">sm.area</A><br>
    10/20/2026  2:01 PM    548863930 <A HREF="/pub/time.series/sm/sm.data.1.AllData">sm.data.1.AllData</A>
    10/20/2026  2:01 PM      1363402 <A HREF="/pub/time.series/sm/sm.data.49.VirginIslands">sm.data.49.VirginIslands</A>
    10/20/2026  2:00 PM         1046 <A HREF="/pub/time.series/sm/sm.contacts">sm.contacts</A><br>
     5/15/2026  9:00 AM           12 <A HREF="/pub/time.series/sm/sm.new.thing">sm.new.thing</A><br>
</pre><hr></body></html>"""  # noqa: E501


def started_run(tmp_path: Path) -> Run:
    """A run at ``AT`` under ``tmp_path``, its directory created."""
    run = Run(AT, tmp_path)
    run.dir.mkdir()
    return run


@pytest.mark.parametrize("db", [CE, SM], ids=lambda db: db.prefix)
def test_defaults_are_every_fixed_table_plus_all_data(serve: Serve, db: BlsDatabase) -> None:
    sent = serve(500, {}, b"")
    assert ces.defaults(db) == (*db.schemas, *db.all_data) == db.defaults
    assert len(db.all_data) == 1
    assert all(is_data_file(name, db) for name in db.all_data)
    assert all(name.startswith(f"{db.prefix}.") for name in ces.defaults(db))
    assert sent == []  # offline: a superset needs no listing


def test_discover_requests_trailing_slash_and_classifies_every_file(serve: Serve) -> None:
    sent = serve(200, {"Content-Encoding": "gzip"}, gzip.compress(HTML.encode()))
    entries = ces.discover(SM)
    assert [url for _, url, _ in sent] == ["https://download.bls.gov/pub/time.series/sm/"]
    assert [(e.name, e.kind, e.size) for e in entries] == [  # <dir> rows are skipped
        ("sm.area", "table", 30133),
        ("sm.data.1.AllData", "data", 548863930),
        ("sm.data.49.VirginIslands", "data", 1363402),
        ("sm.contacts", "doc", 1046),
        ("sm.new.thing", "unknown", 12),
    ]
    assert entries[-1].modified == datetime(2026, 5, 15, 9, 0, tzinfo=LISTING_TZ)
    assert entries[-1].modified == parsedate_to_datetime("Fri, 15 May 2026 14:00:00 GMT")


def test_discover_ce_lists_its_own_directory(serve: Serve) -> None:
    sent = serve(200, {"Content-Length": str(len(HTML))}, HTML.encode())
    assert [e.kind for e in ces.discover(CE)] == ["unknown"] * 5  # sm.* names are nothing to ce
    assert [url for _, url, _ in sent] == ["https://download.bls.gov/pub/time.series/ce/"]


@pytest.mark.parametrize(
    ("db", "name", "series_id"),
    [
        (CE, "ce.data.0.AllCESSeries", "CES0000000001    "),
        (SM, "sm.data.1.AllData", "SMU53451040000000001          "),
    ],
    ids=["ce", "sm"],
)
def test_sink_data(lake: Lake, tmp_path: Path, db: BlsDatabase, name: str, series_id: str) -> None:
    src: Path = tmp_path / name
    src.write_text(
        "series_id        \tyear\tperiod\t       value\tfootnote_codes\r\n"
        f"{series_id}\t1939\tM01\t       29923\t\r\n"
        f"{series_id}\t2025\tM10\t           -\tA\r\n"
        f"{series_id}\t2025\tM13\t      1234.5\tE,F\r\n",
        newline="",
    )
    assert (
        replace_raw_table(
            db,
            name,
            src,
            quoted=False,
            extracted_at=AT,
            src_modified_at=MODIFIED,
        )
        == 3
    )
    df: pl.DataFrame = lake(f"from {bls_table(name)} order by year, period")
    assert df.schema == pl.Schema({**DATA_SCHEMA, **STAMP})
    assert df[EXTRACTED_AT].to_list() == [AT] * 3
    assert df[SRC_MODIFIED_AT].to_list() == [MODIFIED] * 3
    assert df["series_id"].to_list() == [series_id.strip()] * 3
    assert df["value"].to_list() == [29923.0, None, 1234.5]
    assert df["footnote_codes"].to_list() == [None, "A", "E,F"]
    assert df["year"].to_list() == [1939, 2025, 2025]


@pytest.mark.parametrize("db", [CE, SM], ids=lambda db: db.prefix)
def test_sink_period_lf_only_and_padded(lake: Lake, tmp_path: Path, db: BlsDatabase) -> None:
    src: Path = tmp_path / f"{db.prefix}.period"
    src.write_text(
        "period\tmm\tmonth\nM01\tJAN  \tJanuary             \nM13\tAN13 \tAnnual Average      \n",
        newline="",
    )
    assert (
        replace_raw_table(
            db,
            f"{db.prefix}.period",
            src,
            quoted=False,
            extracted_at=AT,
            src_modified_at=MODIFIED,
        )
        == 2
    )
    df: pl.DataFrame = lake(f"from lake.bls.raw.{db.prefix}_period order by period")
    assert df.schema == pl.Schema({**db.schemas[f"{db.prefix}.period"], **STAMP})
    assert df.drop(EXTRACTED_AT, SRC_MODIFIED_AT).to_dicts() == [
        {"period": "M01", "mm": "JAN", "month": "January"},
        {"period": "M13", "mm": "AN13", "month": "Annual Average"},
    ]


def test_sink_ce_industry_keeps_naics_sentinel(lake: Lake, tmp_path: Path) -> None:
    src: Path = tmp_path / "ce.industry"
    src.write_text(
        "industry_code\tnaics_code\tpublishing_status\tindustry_name\tdisplay_level\tselectable\tsort_sequence\r\n"
        "00000000\t-\tA\tTotal nonfarm\t0\tT\t1\r\n"
        "20236000\t236\tA\tConstruction of buildings\t3\tT\t60\r\n",
        newline="",
    )
    assert (
        replace_raw_table(
            CE,
            "ce.industry",
            src,
            quoted=False,
            extracted_at=AT,
            src_modified_at=MODIFIED,
        )
        == 2
    )
    df: pl.DataFrame = lake("from lake.bls.raw.ce_industry order by sort_sequence")
    assert df.schema == pl.Schema({**CE.schemas["ce.industry"], **STAMP})
    assert df["naics_code"].to_list() == ["-", "236"]  # not a null token here
    assert df["selectable"].to_list() == [True, True]


def test_sink_sm_series(lake: Lake, tmp_path: Path) -> None:
    src: Path = tmp_path / "sm.series"
    src.write_text(
        "series_id                     \tstate_code\tarea_code\tsupersector_code\tindustry_code\t"
        "data_type_code\tseasonal\tbenchmark_year\tfootnote_codes\tbegin_year\tbegin_period\t"
        "end_year\tend_period\r\n"
        "SMS00000000000000021          \t00\t00000\t00\t00000000\t21\tS\t2025\t\t1991\tM01\t"
        "2026\tM09\r\n",
        newline="",
    )
    assert (
        replace_raw_table(
            SM,
            "sm.series",
            src,
            quoted=False,
            extracted_at=AT,
            src_modified_at=MODIFIED,
        )
        == 1
    )
    df: pl.DataFrame = lake("from lake.bls.raw.sm_series")
    assert df.schema == pl.Schema({**SM.schemas["sm.series"], **STAMP})
    assert df.row(0) == (
        "SMS00000000000000021",
        "00",
        "00000",
        "00",
        "00000000",
        "21",
        "S",
        2025,
        None,
        1991,
        "M01",
        2026,
        "M09",
        AT,
        MODIFIED,
    )


def test_sink_rejects_file_of_other_database(lake: Lake, tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="not a ce file"):
        replace_raw_table(
            CE,
            "sm.series",
            tmp_path / "sm.series",
            quoted=False,
            extracted_at=AT,
            src_modified_at=MODIFIED,
        )
    assert lake(
        "select count(*) as n from duckdb_tables() t "
        "join duckdb_schemas() s on t.schema_oid = s.oid "
        "where s.database_name = 'lake' and s.parent_schema = 'bls' and s.schema_name = 'raw' "
        "and not starts_with(t.table_name, 'qcew_')"  # V4 declares QCEW's; no sink creates them
    )["n"].to_list() == [0]


def test_download_names_file_after_last_modified(
    serve: Serve, tmp_path: Path, naps: list[float]
) -> None:
    sent = serve(
        200, {"Content-Encoding": "gzip", "Last-Modified": LAST_MODIFIED}, gzip.compress(BODY)
    )
    run = started_run(tmp_path)
    got = ces.download(CE, "ce.footnote", run)
    assert got == RawFile(run.dir / "ce.footnote_20261014T123000Z.gz", MODIFIED)
    assert got.src_modified_at == parsedate_to_datetime(LAST_MODIFIED)
    assert got.src_modified_at.tzinfo is UTC
    assert gzip.decompress(got.path.read_bytes()) == BODY  # decoded by niquests, gzipped again
    assert got.path.read_bytes()[4:8] == int(MODIFIED.timestamp()).to_bytes(4, "little")  # mtime
    assert [p.name for p in run.dir.iterdir()] == ["ce.footnote_20261014T123000Z.gz"]  # no .part
    assert sent == [  # the User-Agent and nothing else: unconditional
        (
            "GET",
            "https://download.bls.gov/pub/time.series/ce/ce.footnote",
            {"User-Agent": sent[0][2]["User-Agent"]},
        )
    ]
    assert sent[0][2]["User-Agent"].startswith("dd-scrape/")
    assert naps == [1.0]  # the polite delay, nothing retried


def test_download_rejects_file_of_other_database_before_any_request(
    serve: Serve, tmp_path: Path, naps: list[float]
) -> None:
    sent = serve(200, {"Content-Length": str(len(BODY)), "Last-Modified": LAST_MODIFIED}, BODY)
    run = started_run(tmp_path)
    with pytest.raises(ValueError, match="not a ce file"):
        ces.download(CE, "sm.area", run)
    assert sent == []
    assert naps == []
    assert list(run.dir.iterdir()) == []


def test_download_without_last_modified_is_an_error(
    serve: Serve, tmp_path: Path, naps: list[float]
) -> None:
    sent = serve(200, {"Content-Length": str(len(BODY))}, BODY)
    run = started_run(tmp_path)
    with pytest.raises(ValueError, match="without a Last-Modified"):
        ces.download(CE, "ce.footnote", run)
    assert len(sent) == 1  # not retried: the server will not grow a header
    assert naps == [1.0]
    assert list(run.dir.iterdir()) == []


def test_download_http_error_is_not_retried(
    serve: Serve, tmp_path: Path, naps: list[float]
) -> None:
    sent = serve(404, {"Content-Length": "0"}, b"")
    run = started_run(tmp_path)
    with pytest.raises(niquests.exceptions.HTTPError, match="404"):
        ces.download(CE, "ce.data.Nope", run)
    assert len(sent) == 1
    assert naps == [1.0]
    assert list(run.dir.iterdir()) == []


def test_download_truncated_body_is_retried_and_leaves_nothing(
    serve: Serve, tmp_path: Path, naps: list[float]
) -> None:
    sent = serve(
        200, {"Content-Length": str(len(BODY)), "Last-Modified": LAST_MODIFIED}, (BODY, 100)
    )
    run = started_run(tmp_path)
    with pytest.raises(niquests.exceptions.RequestException):
        ces.download(CE, "ce.footnote", run)
    assert len(sent) == 4  # every attempt
    assert len(naps) == 4 + 3  # a polite delay per attempt, a back-off between attempts
    assert list(run.dir.iterdir()) == []  # each failed attempt deletes its .part


LATER: Final = datetime(2026, 11, 8, 8, 0, 0, tzinfo=UTC)
DATA: Final = (
    b"series_id        \tyear\tperiod\t       value\tfootnote_codes\r\n"
    b"CES0000000001    \t2026\tM09\t      159626\t\r\n"
)


def sunk(db: BlsDatabase, name: str, tmp_path: Path, body: bytes) -> int:
    """Sink ``body`` as ``name`` straight into the lake, at ``AT`` from the ``MODIFIED`` upload: the
    table an earlier run left."""
    (tmp_path / name).write_bytes(body)
    return replace_raw_table(
        db, name, tmp_path / name, quoted=False, extracted_at=AT, src_modified_at=MODIFIED
    )


def later_run(tmp_path: Path) -> Run:
    """A run after the ``AT`` one whose sink the lake holds, its directory created."""
    run = Run(LATER, tmp_path)
    run.dir.mkdir()
    return run


@pytest.mark.parametrize("dataset", ["ce", "sm"])
def test_fetch_unchanged_file_is_neither_downloaded_nor_sunk(
    serve: Serve, lake: Lake, tmp_path: Path, dataset: Literal["ce", "sm"]
) -> None:
    """The lake holds the footnotes from the very upload BLS still serves: one HEAD, no GET."""
    db: BlsDatabase = ces.DATABASES[dataset]
    name: str = f"{dataset}.footnote"
    assert sunk(db, name, tmp_path, BODY) == BODY.count(b"\r\n") - 1
    before: pl.DataFrame = lake(f"from {bls_table(name)}")
    snapshots: int = lake("select count(*) as n from lake.snapshots()")["n"].item()
    sent = serve(200, {"Content-Length": str(len(BODY)), "Last-Modified": LAST_MODIFIED}, BODY)
    run = later_run(tmp_path)
    r = ces.fetch(run, name, CesArgs(dataset=dataset))
    assert r == FetchResult(name, "unchanged", MODIFIED, 0, 0, bls_table(name))
    assert [(m, u) for m, u, _ in sent] == [
        ("HEAD", f"https://download.bls.gov/pub/time.series/{dataset}/{name}")
    ]
    assert list(run.dir.iterdir()) == []
    assert lake(f"from {bls_table(name)}").equals(before)
    assert lake("select count(*) as n from lake.snapshots()")["n"].item() == snapshots


def test_fetch_changed_file_is_downloaded_and_replaces_the_table(
    serve: Serve, lake: Lake, tmp_path: Path
) -> None:
    """BLS re-uploaded ``sm.footnote`` since the lake's sink: HEAD, then GET, table replaced."""
    assert sunk(SM, "sm.footnote", tmp_path, BODY[: BODY.index(b"\r\n", 30) + 2]) == 1
    served: datetime = datetime(2026, 11, 6, 13, 30, 0, tzinfo=UTC)
    sent = serve(
        200,
        {"Content-Length": str(len(BODY)), "Last-Modified": "Fri, 06 Nov 2026 13:30:00 GMT"},
        BODY,
    )
    run = later_run(tmp_path)
    r = ces.fetch(run, "sm.footnote", CesArgs(dataset="sm"))
    assert (r.status, r.src_modified_at, r.rows) == ("downloaded", served, BODY.count(b"\r\n") - 1)
    assert [m for m, *_ in sent] == ["HEAD", "GET"]
    assert [p.name for p in run.dir.iterdir()] == ["sm.footnote_20261106T133000Z.gz"]
    df: pl.DataFrame = lake("from lake.bls.raw.sm_footnote")
    assert df.height == r.rows  # replaced, not appended
    assert df.select(EXTRACTED_AT, SRC_MODIFIED_AT).unique().rows() == [(LATER, served)]
    assert table_modified(SM, "sm.footnote") == served


def test_fetch_a_data_file_without_a_table_is_downloaded_without_a_head(
    serve: Serve, lake: Lake, tmp_path: Path
) -> None:
    """Other tables are in the lake but not this data file's (never fetched by name): one GET."""
    assert sunk(CE, "ce.footnote", tmp_path, BODY) > 0
    name: str = "ce.data.00a.TotalNonfarm.Employment"
    sent = serve(200, {"Content-Length": str(len(DATA)), "Last-Modified": LAST_MODIFIED}, DATA)
    r = ces.fetch(later_run(tmp_path), name, CesArgs(dataset="ce"))
    assert (r.status, r.rows, r.table) == ("downloaded", 1, bls_table(name))
    assert [(m, u) for m, u, _ in sent] == [
        ("GET", f"https://download.bls.gov/pub/time.series/ce/{name}")
    ]
    assert lake(f"from {r.table}")["value"].to_list() == [159626.0]


def test_fetch_force_downloads_and_resinks_an_unchanged_file(
    serve: Serve, lake: Lake, tmp_path: Path
) -> None:
    """``force`` asks neither the lake nor the server: straight to the GET, then the sink."""
    assert sunk(CE, "ce.data.0.AllCESSeries", tmp_path, DATA) == 1
    sent = serve(200, {"Content-Length": str(len(DATA)), "Last-Modified": LAST_MODIFIED}, DATA)
    run = later_run(tmp_path)
    r = ces.fetch(run, "ce.data.0.AllCESSeries", CesArgs(dataset="ce", force=True))
    assert (r.status, r.src_modified_at, r.rows) == ("downloaded", MODIFIED, 1)
    assert [m for m, *_ in sent] == ["GET"]
    assert [p.name for p in run.dir.iterdir()] == ["ce.data.0.AllCESSeries_20261014T123000Z.gz"]
    df: pl.DataFrame = lake("from lake.bls.raw.ce_data_0_allcesseries")
    assert df.select(EXTRACTED_AT, SRC_MODIFIED_AT).unique().rows() == [(LATER, MODIFIED)]


def test_fetch_on_a_lake_without_bls_raw_fails_before_any_request(
    serve: Serve, lake: Lake, tmp_path: Path
) -> None:
    lake("drop schema lake.bls.raw cascade")  # as if V1 had never run
    sent = serve(200, {"Content-Length": str(len(BODY)), "Last-Modified": LAST_MODIFIED}, BODY)
    run = later_run(tmp_path)
    with pytest.raises(duckdb.CatalogException, match=r"no bls\.raw schema"):
        ces.fetch(run, "sm.footnote", CesArgs(dataset="sm"))
    assert sent == []
    assert list(run.dir.iterdir()) == []
