"""CES (``ce`` and ``sm``): fetch against what a real lake holds, sinking what it downloads."""

import gzip
from collections.abc import Callable, Mapping
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Final

import duckdb
import polars as pl
import pytest

from dd_scrape.bls import (
    SM,
    CesArgs,
    FetchResult,
    Run,
    bls_table,
    ces,
    sink_raw_table,
)
from duckdata import LINEAGE, current

type Lake = Callable[[str], pl.DataFrame]
type Serve = Callable[[int, Mapping[str, str], bytes], list[tuple[str, str, dict[str, str]]]]

AT: Final = datetime(2026, 11, 7, 8, 0, 0, tzinfo=UTC)
LATER: Final = datetime(2026, 11, 8, 8, 0, 0, tzinfo=UTC)
LATEST: Final = datetime(2026, 11, 9, 8, 0, 0, tzinfo=UTC)
LM: Final = {"Last-Modified": "Wed, 14 Oct 2026 12:30:00 GMT"}
MODIFIED: Final = datetime(2026, 10, 14, 12, 30, 0, tzinfo=UTC)
"""``LM`` parsed; its ``RUN_STAMP`` is ``20261014T123000Z``."""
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


def test_fetch_compares_the_lake_with_the_upload_bls_serves(
    serve: Serve, lake: Lake, tmp_path: Path, logs: list[str]
) -> None:
    """``sm.footnote`` through its life, then a ``ce`` data file with no table yet, then a lake
    without ``lake.raw.bls.sae``: each makes only the requests it needs, and nothing is deleted.
    """
    (src := tmp_path / "sm.footnote").write_bytes(BODY)
    assert sink_raw_table(SM, src.name, src, quoted=False, as_at=MODIFIED, sourced_at=AT) == 40
    run = started_run(tmp_path, LATER)
    table, url = bls_table("sm.footnote"), f"{URL}/sm/sm.footnote"
    snapshots: pl.DataFrame = lake("from lake.snapshots()")
    sent = serve(200, {"Content-Length": str(len(BODY))} | LM, BODY)
    # the lake holds the upload BLS serves: one HEAD, nothing downloaded or written
    unchanged = ces.fetch(run, "sm.footnote", CesArgs(dataset="sm"))
    assert unchanged == FetchResult("sm.footnote", "unchanged", MODIFIED, 0, 0, table)
    assert lake("from lake.snapshots()").equals(snapshots)
    # force asks neither the lake nor the server, and lands a second copy beside the first
    forced = ces.fetch(run, "sm.footnote", CesArgs(dataset="sm", force=True))
    assert (forced.status, forced.as_at, forced.rows) == ("downloaded", MODIFIED, 40)
    assert [(m, u) for m, u, _ in sent] == [("HEAD", url), ("GET", url)]
    assert {h["User-Agent"].split("/")[0] for *_, h in sent} == {"dd-scrape"}  # Akamai 403s others
    assert [f"HEAD {url}", f"GET {url}"] == [line for line in logs if url in line]
    assert lake(f"from {table}").group_by(LINEAGE).len().sort(LINEAGE).rows() == [
        (POSTED, MODIFIED, AT, 40),
        (POSTED, MODIFIED, LATER, 40),
    ]
    # one run lands a file once: a second forced landing writes nothing
    snapshots = lake("from lake.snapshots()")
    with pytest.raises(ValueError, match="landed it already"):
        ces.fetch(run, "sm.footnote", CesArgs(dataset="sm", force=True))
    assert lake("from lake.snapshots()").equals(snapshots)
    # BLS re-uploaded it: HEAD, GET, the new upload landed beside the two held
    latest = started_run(tmp_path, LATEST)
    served = datetime(2026, 11, 6, 13, 30, 0, tzinfo=UTC)
    short: bytes = BODY[: BODY.index(b"\r\n", 40) + 2]
    sent = serve(200, {"Content-Length": str(len(short)), "Last-Modified": "Fri, 06 Nov 2026 13:30:00 GMT"}, short)  # fmt: skip  # noqa: E501
    changed = ces.fetch(latest, "sm.footnote", CesArgs(dataset="sm"))
    assert (changed.status, changed.as_at, changed.rows) == ("downloaded", served, 1)
    assert [m for m, *_ in sent] == ["HEAD", "GET"]
    assert lake(f"from {table}").height == 81
    current_rows: pl.DataFrame = lake(f"from {table} where {current(table)}")
    assert current_rows.group_by(LINEAGE).len().rows() == [  # effective when re-posted
        (date(2026, 11, 6), served, LATEST, 1)
    ]
    # BLS rolls back to an upload the lake holds: one HEAD, unchanged, the newer still current
    sent = serve(200, {"Content-Length": str(len(BODY))} | LM, BODY)
    rolled = ces.fetch(latest, "sm.footnote", CesArgs(dataset="sm"))
    assert rolled == FetchResult("sm.footnote", "unchanged", MODIFIED, 0, 0, table)
    assert [m for m, *_ in sent] == ["HEAD"]
    # a data file never sunk has no table to compare: straight to the GET, gzip decoded
    name = "ce.data.00a.TotalNonfarm.Employment"
    sent = serve(200, {"Content-Encoding": "gzip"} | LM, gzip.compress(DATA))
    data = ces.fetch(run, name, CesArgs(dataset="ce"))
    assert (data.rows, data.table) == (1, "lake.raw.bls.ces.data_00a_totalnonfarm_employment")
    assert lake(f"select {', '.join(LINEAGE)} from {data.table}").rows() == [  # noqa: S608
        (date(2026, 10, 1), MODIFIED, LATER)  # 2026 M09: the month after, whenever it was posted
    ]
    assert [(m, u) for m, u, _ in sent] == [("GET", f"{URL}/ce/{name}")]
    # each file in its own dataset's directory of the one run, named and stamped by its upload
    raw: list[Path] = sorted(tmp_path.rglob("*.gz"))
    assert [p.relative_to(tmp_path).as_posix() for p in raw] == [
        f"raw/bls/ces/20261108T080000Z/{name}_20261014T123000Z.gz",
        "raw/bls/sae/20261108T080000Z/sm.footnote_20261014T123000Z.gz",
        "raw/bls/sae/20261109T080000Z/sm.footnote_20261106T133000Z.gz",
    ]
    assert gzip.decompress(raw[0].read_bytes()) == DATA
    assert raw[0].read_bytes()[4:8] == int(MODIFIED.timestamp()).to_bytes(4, "little")  # mtime
    # as if V4 had never run: the lookup fails before any request
    lake("drop schema lake.raw.bls.sae cascade")
    sent = serve(200, {"Content-Length": str(len(BODY))} | LM, BODY)
    with pytest.raises(duckdb.CatalogException, match=r"no schema lake\.raw\.bls\.sae"):
        ces.fetch(run, "sm.footnote", CesArgs(dataset="sm"))
    assert sent == []
