"""CES (``ce`` and ``sm``): the IIS directory listing, the offline defaults, the download and its
failures, sinking each file layout into a real lake, and fetch against what the lake holds.
"""

import gzip
from collections.abc import Callable, Mapping
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Final

import duckdb
import niquests
import polars as pl
import pytest

from dd_scrape.bls import (
    CE,
    LINEAGE_SCHEMA,
    SM,
    BlsDatabase,
    CesArgs,
    FetchResult,
    RawFile,
    Run,
    bls_table,
    ces,
    file_schema,
    is_data_file,
    replace_raw_table,
)
from duckdata import LINEAGE

type Lake = Callable[[str], pl.DataFrame]
type Serve = Callable[[int, Mapping[str, str], bytes], list[tuple[str, str, dict[str, str]]]]

AT: Final = datetime(2026, 11, 7, 8, 0, 0, tzinfo=UTC)
LATER: Final = datetime(2026, 11, 8, 8, 0, 0, tzinfo=UTC)
LAST_MODIFIED: Final = "Wed, 14 Oct 2026 12:30:00 GMT"
MODIFIED: Final = datetime(2026, 10, 14, 12, 30, 0, tzinfo=UTC)
"""``LAST_MODIFIED`` parsed; its ``RUN_STAMP`` is ``20261014T123000Z``."""
LM: Final = {"Last-Modified": LAST_MODIFIED}
POSTED: Final = date(2026, 10, 14)
"""``MODIFIED``'s UTC date: the effective date of a file with no period."""
URL: Final = "https://download.bls.gov/pub/time.series"
BODY: Final = b"footnote_code\tfootnote_text\r\n" + b"A\tData unavailable.\r\n" * 40
DATA: Final = (
    b"series_id        \tyear\tperiod\t       value\tfootnote_codes\r\n"
    b"CES0000000001    \t2026\tM09\t      159626\t\r\n"
)
HTML: Final = """<html><body><H1>download.bls.gov - /pub/time.series/sm/</H1><hr><pre>
<A HREF="/pub/time.series/">[To Parent Directory]</A><br><br>
    10/20/2026  2:00 PM        <dir> <A HREF="/pub/time.series/sm/arcsm/">arcsm</A><br>
    10/20/2026  2:00 PM        30133 <A HREF="/pub/time.series/sm/sm.area">sm.area</A><br>
    10/20/2026  2:01 PM    548863930 <A HREF="/pub/time.series/sm/sm.data.1.AllData">sm.data.1.AllData</A>
    10/20/2026  2:00 PM         1046 <A HREF="/pub/time.series/sm/sm.contacts">sm.contacts</A><br>
     5/15/2026  9:00 AM           12 <A HREF="/pub/time.series/sm/sm.new.thing">sm.new.thing</A><br>
</pre><hr></body></html>"""  # noqa: E501


def started_run(tmp_path: Path, at: datetime = AT) -> Run:
    run = Run(at, tmp_path)
    for dataset in ("bls.ces", "bls.sae"):  # one run, one stamp, a directory per dataset
        run.dir(dataset).mkdir(parents=True)
    return run


@pytest.mark.parametrize("db", [CE, SM], ids=lambda db: db.prefix)
def test_defaults_are_every_fixed_table_then_one_all_data_file(
    serve: Serve, db: BlsDatabase
) -> None:
    sent = serve(500, {}, b"")
    assert ces.defaults(db) == (*db.schemas, *db.all_data)
    assert [is_data_file(name, db) for name in db.all_data] == [True]
    assert sent == []  # offline


def test_discover_lists_the_prefix_directory_and_classifies_every_file(serve: Serve) -> None:
    sent = serve(200, {"Content-Encoding": "gzip"}, gzip.compress(HTML.encode()))
    entries = ces.discover(SM)
    assert [(e.name, e.kind, e.size) for e in entries] == [  # the <dir> row is skipped
        ("sm.area", "table", 30133),
        ("sm.data.1.AllData", "data", 548863930),
        ("sm.contacts", "doc", 1046),
        ("sm.new.thing", "unknown", 12),
    ]
    assert entries[-1].modified == datetime(2026, 5, 15, 14, 0, tzinfo=UTC)  # UTC-5, no DST
    assert {e.kind for e in ces.discover(CE)} == {"unknown"}  # sm.* names are nothing to ce
    assert [url for _, url, _ in sent] == [f"{URL}/sm/", f"{URL}/ce/"]  # trailing slash


def test_download_stores_the_body_under_its_last_modified(serve: Serve, tmp_path: Path) -> None:
    sent = serve(200, {"Content-Encoding": "gzip"} | LM, gzip.compress(BODY))
    run = started_run(tmp_path)
    got = ces.download(CE, "ce.footnote", run)
    assert got == RawFile(run.dir("bls.ces") / "ce.footnote_20261014T123000Z.gz", MODIFIED)
    assert got.as_at.tzinfo is UTC
    assert gzip.decompress(got.path.read_bytes()) == BODY  # decoded by niquests, gzipped again
    assert list(run.dir("bls.ces").iterdir()) == [got.path]
    assert list(run.dir("bls.sae").iterdir()) == []
    ((method, url, headers),) = sent
    assert (method, url) == ("GET", f"{URL}/ce/ce.footnote")
    assert list(headers) == ["User-Agent"]  # unconditional: no If-Modified-Since
    assert headers["User-Agent"].startswith("dd-scrape/")


@pytest.mark.parametrize(
    ("name", "status", "headers", "body", "error", "match", "attempts"),
    [
        ("sm.area", 200, LM, BODY, ValueError, "not a ce file", 0),
        ("ce.footnote", 200, {}, BODY, ValueError, "without a Last-Modified", 1),
        ("ce.data.Nope", 404, LM, b"", niquests.exceptions.HTTPError, "404", 1),
        # Content-Length promises more than the body sends: every attempt is made
        ("ce.footnote", 200, LM | {"Content-Length": str(len(BODY))}, BODY[:100],
         niquests.exceptions.RequestException, None, 4),
    ],
    ids=["other-database", "no-last-modified", "http-404", "truncated"],
)  # fmt: skip
def test_download_failure_leaves_nothing(
    serve: Serve,
    naps: list[float],
    tmp_path: Path,
    *,
    name: str,
    status: int,
    headers: Mapping[str, str],
    body: bytes,
    error: type[Exception],
    match: str | None,
    attempts: int,
) -> None:
    sent = serve(status, {"Content-Length": str(len(body)), **headers}, body)
    run = started_run(tmp_path)
    with pytest.raises(error, match=match):
        ces.download(CE, name, run)
    assert len(sent) == attempts
    assert len(naps) == attempts + max(attempts - 1, 0)  # a polite delay each, back-off between
    assert [p for p in tmp_path.rglob("*") if p.is_file()] == []


def test_sink_strips_casts_and_nulls_each_layout_onto_its_exact_schema(
    lake: Lake, tmp_path: Path
) -> None:
    """Each row's last source column here is its expected ``dd_effective_date``: the month after a
    data row's reference month (``M13`` with ``M12``), the day the file was posted for the rest.
    """
    cases: list[tuple[BlsDatabase, str, str, list[tuple[object, ...]]]] = [
        (CE, "ce.data.0.AllCESSeries",  # "-" and "" are null tokens of value and footnote_codes
         ("series_id        \tyear\tperiod\t       value\tfootnote_codes\r\n"
          "CES0000000001    \t1939\tM01\t       29923\t\r\n"
          "CES0000000001    \t2025\tM10\t           -\tA\r\n"
          "CES0000000001    \t2025\tM12\t      159626\t\r\n"
          "CES0000000001    \t2025\tM13\t      1234.5\tE,F\r\n"),
         [("CES0000000001", 1939, "M01", 29923.0, None, date(1939, 2, 1)),
          ("CES0000000001", 2025, "M10", None, "A", date(2025, 11, 1)),
          ("CES0000000001", 2025, "M12", 159626.0, None, date(2026, 1, 1)),
          ("CES0000000001", 2025, "M13", 1234.5, "E,F", date(2026, 1, 1))]),
        (SM, "sm.data.1.AllData",
         ("series_id                     \tyear\tperiod\t       value\tfootnote_codes\r\n"
          "SMS01000000000000001          \t2025\tM12\t      2187.5\t\r\n"
          "SMS01000000000000001          \t2025\tM13\t      2170.1\t\r\n"
          "SMS01000000000000001          \t2026\tM09\t      2201.3\tP\r\n"),
         [("SMS01000000000000001", 2025, "M12", 2187.5, None, date(2026, 1, 1)),
          ("SMS01000000000000001", 2025, "M13", 2170.1, None, date(2026, 1, 1)),
          ("SMS01000000000000001", 2026, "M09", 2201.3, "P", date(2026, 10, 1))]),
        (SM, "sm.period",  # LF-only, space-padded; its period column is a code list, not a period
         "period\tmm\tmonth\nM01\tJAN  \tJanuary             \nM13\tAN13 \tAnnual Average      \n",
         [("M01", "JAN", "January", POSTED), ("M13", "AN13", "Annual Average", POSTED)]),
        (CE, "ce.industry",  # naics_code's "-" is data, not a null token
         ("industry_code\tnaics_code\tpublishing_status\tindustry_name\tdisplay_level\tselectable\t"
          "sort_sequence\r\n00000000\t-\tA\tTotal nonfarm\t0\tT\t1\r\n"
          "20236000\t236\tA\tConstruction of buildings\t3\tF\t60\r\n"),
         [("00000000", "-", "A", "Total nonfarm", 0, True, 1, POSTED),
          ("20236000", "236", "A", "Construction of buildings", 3, False, 60, POSTED)]),
        (SM, "sm.series",  # a catalogue row is not a datapoint: not from its end_period
         ("series_id                     \tstate_code\tarea_code\tsupersector_code\tindustry_code\t"
          "data_type_code\tseasonal\tbenchmark_year\tfootnote_codes\tbegin_year\tbegin_period\t"
          "end_year\tend_period\r\nSMS00000000000000021          \t00\t00000\t00\t00000000\t21\t"
          "S\t2025\t\t1991\tM01\t2026\tM09\r\n"),
         [("SMS00000000000000021", "00", "00000", "00", "00000000", "21", "S", 2025, None, 1991,
           "M01", 2026, "M09", POSTED)]),
    ]  # fmt: skip
    for db, name, text, rows in cases:
        (src := tmp_path / name).write_text(text, newline="")
        assert replace_raw_table(
            db, name, src, quoted=False, as_at=MODIFIED, sourced_at=AT
        ) == len(rows)  # fmt: skip
        df: pl.DataFrame = lake(f"from {bls_table(name)} order by all")
        assert df.schema == pl.Schema({**file_schema(db, name), **LINEAGE_SCHEMA})
        assert df.rows() == [(*row, MODIFIED, AT) for row in rows]
        assert lake(  # describe names the full path: a leaf schema name is not unique
            f'select distinct "null" from (describe {bls_table(name)}) '  # noqa: S608
            f"where column_name in {LINEAGE}"
        ).rows() == [("NO",)]
    # a period BLS never published has no release month: the sink fails, the table stands
    (src := tmp_path / "ce.data.0.AllCESSeries").write_text(
        cases[0][2].replace("M13", "M14"), newline=""
    )
    with pytest.raises(duckdb.InvalidInputException, match="replace_strict"):
        replace_raw_table(CE, src.name, src, quoted=False, as_at=LATER, sourced_at=LATER)
    assert lake(f"from {bls_table(src.name)}").height == 4


def test_fetch_compares_the_lake_with_the_upload_bls_serves(
    serve: Serve, lake: Lake, tmp_path: Path
) -> None:
    """``sm.footnote`` through its life, then a ``ce`` data file with no table yet, then a lake
    without ``lake.raw.bls.sae``: each makes only the requests it needs.
    """
    (src := tmp_path / "sm.footnote").write_bytes(BODY)
    assert replace_raw_table(
        SM, "sm.footnote", src, quoted=False, as_at=MODIFIED, sourced_at=AT
    ) == 40  # fmt: skip
    run = started_run(tmp_path, LATER)
    table, url = bls_table("sm.footnote"), f"{URL}/sm/sm.footnote"
    snapshots: pl.DataFrame = lake("from lake.snapshots()")
    sent = serve(200, {"Content-Length": str(len(BODY))} | LM, BODY)
    # the lake holds the upload BLS serves: one HEAD, nothing downloaded or written
    unchanged = ces.fetch(run, "sm.footnote", CesArgs(dataset="sm"))
    assert unchanged == FetchResult("sm.footnote", "unchanged", MODIFIED, 0, 0, table)
    assert lake("from lake.snapshots()").equals(snapshots)
    # force asks neither the lake nor the server
    forced = ces.fetch(run, "sm.footnote", CesArgs(dataset="sm", force=True))
    assert (forced.status, forced.as_at, forced.rows) == ("downloaded", MODIFIED, 40)
    assert [(m, u) for m, u, _ in sent] == [("HEAD", url), ("GET", url)]
    # BLS re-uploaded it: HEAD, GET, the table replaced (not appended)
    served = datetime(2026, 11, 6, 13, 30, 0, tzinfo=UTC)
    short: bytes = BODY[: BODY.index(b"\r\n", 40) + 2]
    sent = serve(200, {"Content-Length": str(len(short)), "Last-Modified": "Fri, 06 Nov 2026 13:30:00 GMT"}, short)  # fmt: skip  # noqa: E501
    changed = ces.fetch(run, "sm.footnote", CesArgs(dataset="sm"))
    assert (changed.status, changed.as_at, changed.rows) == ("downloaded", served, 1)
    assert [m for m, *_ in sent] == ["HEAD", "GET"]
    stamps: pl.DataFrame = lake(f"from {table}").group_by(LINEAGE).len()
    assert stamps.rows() == [(date(2026, 11, 6), served, LATER, 1)]  # effective when re-posted
    # a data file never sunk has no table to compare: straight to the GET
    name = "ce.data.00a.TotalNonfarm.Employment"
    sent = serve(200, {"Content-Length": str(len(DATA))} | LM, DATA)
    data = ces.fetch(run, name, CesArgs(dataset="ce"))
    assert (data.status, data.rows, data.table) == ("downloaded", 1, bls_table(name))
    assert lake(f"select {', '.join(LINEAGE)} from {data.table}").rows() == [  # noqa: S608
        (date(2026, 10, 1), MODIFIED, LATER)  # 2026 M09: the month after, whenever it was posted
    ]
    assert [(m, u) for m, u, _ in sent] == [("GET", f"{URL}/ce/{name}")]
    assert (table, data.table) == (
        "lake.raw.bls.sae.footnote",
        "lake.raw.bls.ces.data_00a_totalnonfarm_employment",
    )
    # each file in its own dataset's directory of the one run
    assert sorted(p.relative_to(tmp_path).as_posix() for p in tmp_path.rglob("*.gz")) == [
        f"raw/bls/ces/20261108T080000Z/{name}_20261014T123000Z.gz",
        "raw/bls/sae/20261108T080000Z/sm.footnote_20261014T123000Z.gz",
        "raw/bls/sae/20261108T080000Z/sm.footnote_20261106T133000Z.gz",
    ]
    # as if V4 had never run: the lookup fails before any request
    lake("drop schema lake.raw.bls.sae cascade")
    sent = serve(200, {"Content-Length": str(len(BODY))} | LM, BODY)
    with pytest.raises(duckdb.CatalogException, match=r"no schema lake\.raw\.bls\.sae"):
        ces.fetch(run, "sm.footnote", CesArgs(dataset="sm"))
    assert sent == []
