"""CES (``ce`` and ``sm``): what each mode asks BLS for and lands, against a real lake."""

import gzip
import pickle
from collections.abc import Callable, Mapping
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Final

import polars as pl
import pytest

from dd_scrape import cli
from dd_scrape._run import Landed, Run
from dd_scrape.bls import CE, OE, SM, bls_table, ces, oews
from duckdata import LINEAGE, SOURCED_AT, current

type Lake = Callable[[str], pl.DataFrame]
type Serve = Callable[[int, Mapping[str, str], bytes], list[tuple[str, str, dict[str, str]]]]

FIRST, SECOND, THIRD = (datetime(2026, 11, day, 8, 0, 0, tzinfo=UTC) for day in (7, 8, 9))
"""The starts of three runs."""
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


def started(at: datetime, cache: Path) -> Run:
    run = Run(at, cache)
    for dataset in ("bls.ces", "bls.sae"):  # one run, one stamp, a directory per dataset
        run.dir(dataset).mkdir(parents=True)
    return run


def test_each_mode_asks_for_and_lands_what_it_should(
    serve: Serve, lake: Lake, tmp_path: Path, logs: list[str]
) -> None:
    """``sm.footnote`` through its life, then a ``ce`` data file."""
    one, two, three = (started(at, tmp_path) for at in (FIRST, SECOND, THIRD))
    table, url = bls_table("sm.footnote"), f"{URL}/sm/sm.footnote"
    size = {"Content-Length": str(len(BODY))}
    # the lake has no such table: no HEAD, the landing creates it, its lineage never null
    sent = serve(200, size | LM, BODY)
    assert ces.scrape(SM, "sm.footnote", one, "if-changed") == [Landed(table, 40)]
    assert [(m, u) for m, u, _ in sent] == [("GET", url)]
    assert lake(f"describe {table}").select("column_name", "null").rows() == [
        ("footnote_code", "YES"), ("footnote_text", "YES"), *((c, "NO") for c in LINEAGE)
    ]  # fmt: skip
    # the lake holds the upload BLS serves: one HEAD, nothing downloaded or written
    snapshots: pl.DataFrame = lake("from lake.snapshots()")
    sent = serve(200, size | LM, BODY)
    assert ces.scrape(SM, "sm.footnote", two, "if-changed") == []
    assert lake("from lake.snapshots()").equals(snapshots)
    # from scratch asks only for the file, and lands the same upload beside itself
    assert ces.scrape(SM, "sm.footnote", two, "from-scratch") == [Landed(table, 40)]
    assert [(m, u) for m, u, _ in sent] == [("HEAD", url), ("GET", url)]
    assert {h["User-Agent"].split("/")[0] for *_, h in sent} == {"dd-scrape"}  # Akamai 403s others
    assert [line for line in logs if url in line] == [f"GET {url}", f"HEAD {url}", f"GET {url}"]
    assert lake(f"from {table}").group_by(LINEAGE).len().sort(LINEAGE).rows() == [
        (POSTED, MODIFIED, FIRST, 40),
        (POSTED, MODIFIED, SECOND, 40),
    ]
    # BLS re-uploaded it, one row long: HEAD, GET, and readers take that row alone
    short: bytes = BODY[: BODY.index(b"\r\n", 40) + 2]
    newer = {
        "Content-Length": str(len(short)),
        "Last-Modified": "Fri, 06 Nov 2026 13:30:00 GMT",
    }
    sent = serve(200, newer, short)
    assert ces.scrape(SM, "sm.footnote", three, "if-changed") == [Landed(table, 1)]
    assert [m for m, *_ in sent] == ["HEAD", "GET"]
    read: str = f"select {SOURCED_AT} from {current(table)}"  # noqa: S608
    assert lake(read).rows() == [(THIRD,)]
    # BLS rolls back to an upload the lake holds: nothing new, the newer still current
    sent = serve(200, size | LM, BODY)
    assert ces.scrape(SM, "sm.footnote", three, "if-changed") == []
    assert [m for m, *_ in sent] == ["HEAD"]
    # the check says the same without landing: held, and never landed
    assert [t.fresh() for t in ces.STATE.tasks(("sm.footnote", "sm.series"))] == [False, True]
    # refused, it raises what DBOS can record
    serve(403, {}, b"")
    with pytest.raises(cli.ScrapeError, match="403") as e:
        cli.fresh("sae")
    assert "403" in str(pickle.loads(pickle.dumps(e.value)))  # noqa: S301
    assert lake(read).rows() == [(THIRD,)]
    # a data file, gzip on the wire; effective the month after 2026 M09, whenever it was posted
    name = "ce.data.00a.TotalNonfarm.Employment"
    serve(200, {"Content-Encoding": "gzip"} | LM, gzip.compress(DATA))
    data = "lake.raw.bls.ces.data_00a_totalnonfarm_employment"
    assert ces.scrape(CE, name, two, "from-scratch") == [Landed(data, 1)]
    assert lake(f"select {', '.join(LINEAGE)} from {data}").rows() == [  # noqa: S608
        (date(2026, 10, 1), MODIFIED, SECOND)
    ]
    # each file in its own dataset's directory of the one run, named and stamped by its upload
    raw: list[Path] = sorted(tmp_path.rglob("*.gz"))
    assert [p.relative_to(tmp_path).as_posix() for p in raw] == [
        f"raw/bls/ces/20261108T080000Z/{name}_20261014T123000Z.gz",
        "raw/bls/sae/20261107T080000Z/sm.footnote_20261014T123000Z.gz",
        "raw/bls/sae/20261108T080000Z/sm.footnote_20261014T123000Z.gz",
        "raw/bls/sae/20261109T080000Z/sm.footnote_20261106T133000Z.gz",
    ]
    assert gzip.decompress(raw[0].read_bytes()) == DATA
    assert raw[0].read_bytes()[4:8] == int(MODIFIED.timestamp()).to_bytes(4, "little")  # mtime
    # a file whose columns are not its table's lands nothing
    lake(f"alter table {data} add column other varchar")
    with pytest.raises(ValueError, match=f"{data} holds"):
        ces.scrape(CE, name, three, "from-scratch")


def test_a_scrape_without_a_subset_takes_the_supersets_and_a_subset_the_files_named(
    serve: Serve,
) -> None:
    """The OEWS workbooks are those BLS's page links, which must be every year from 2011."""
    assert [t.name for t in ces.NATIONAL.tasks(())] == [*CE.schemas, "ce.data.0.AllCESSeries"]
    assert [t.name for t in ces.STATE.tasks(("sm.series",) * 2)] == ["sm.series"]

    def links(*years: int) -> None:
        zips = "".join(f'<a href="/oes/special-requests/oesm{y}all.zip">' for y in years)
        serve(200, {}, f'{zips}<a href="/oes/special-requests/oesm13nat.zip">'.encode())

    links(12, 11)
    assert [t.name for t in oews.DATASET.tasks(())] == [
        *OE.schemas, "oe.data.1.AllData", "oe.oesm11all", "oe.oesm12all"
    ]  # fmt: skip
    links(11, 13)
    with pytest.raises(ValueError, match="with no gap"):
        oews.DATASET.tasks(())
    assert [t.name for t in oews.DATASET.tasks(("oe.oesm24all",))] == ["oe.oesm24all"]
    for dataset, stray in (
        (ces.NATIONAL, "sm.series"),
        (ces.STATE, "sm.data.1/../x"),
        (oews.DATASET, "oe.oesm25nat"),
    ):
        assert dataset.subset is not None
        with pytest.raises(ValueError, match=r"not a (ce|sm|oe) file"):
            dataset.subset.check(stray)


def test_a_listing_prints_utc_minus_5_and_is_read_as_utc(serve: Serve) -> None:
    """``discover`` prints ``modified`` with a ``Z``: BLS's 9:00 AM is ``Last-Modified: 14:00 GMT``,
    in summer too. A directory is not a file."""
    href = '<A HREF="/pub/time.series/ce/'
    page = (
        f' 5/15/2026  9:00 AM         2193 {href}ce.series">ce.series</A><br>'
        f' 1/16/2026 10:30 PM        &lt;dir&gt; {href}old/">old</A><br>'
        f' 1/16/2026 10:30 PM           12 {href}ce.txt">ce.txt</A><br>'
    )
    sent = serve(200, {}, page.encode())
    assert [(f.name, f.size, f.modified.isoformat(), f.note) for f in CE.discover()] == [
        ("ce.series", 2193, "2026-05-15T14:00:00+00:00", "table"),
        ("ce.txt", 12, "2026-01-17T03:30:00+00:00", "doc"),
    ]
    assert [(m, u) for m, u, _ in sent] == [("GET", f"{URL}/ce/")]
