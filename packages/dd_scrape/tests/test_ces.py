"""CES (``ce`` and ``sm``): what each mode asks BLS for and lands, against a real lake."""

import gzip
import pickle
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, date, datetime, timedelta, tzinfo
from pathlib import Path
from typing import Final, Self, override

import polars as pl
import pytest

from dd_scrape import _dataset, bls, cli
from dd_scrape._dataset import ScrapeError
from dd_scrape._run import Landed, RawFile, Run
from dd_scrape.bls import CE, SM, bls_table, oews
from dd_scrape.bls._common import lacks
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


def test_each_mode_asks_for_and_lands_what_it_should(
    serve: Serve, lake: Lake, tmp_path: Path, logs: list[str]
) -> None:
    """``sm.footnote`` through its life, then a ``ce`` data file."""

    def scraped(name: str, at: datetime, *, if_changed: bool) -> Sequence[Landed]:
        """What the run of ``at`` landed of one file; a directory per dataset, one stamp."""
        d = bls.DATASETS["sae" if name.startswith("sm.") else "ces"]
        run = Run(d.key, at, tmp_path, (name,), if_changed)
        run.dir.mkdir(parents=True, exist_ok=True)
        return [*d.scrape(run)]

    table, url = bls_table("bls.sae", "sm.footnote"), f"{URL}/sm/sm.footnote"
    size = {"Content-Length": str(len(BODY))}
    # the lake has no such table: no HEAD, the landing creates it, its lineage never null
    sent = serve(200, size | LM, BODY)
    assert scraped("sm.footnote", FIRST, if_changed=True) == [Landed(table, 40)]
    assert [(m, u) for m, u, _ in sent] == [("GET", url)]
    assert lake(f"describe {table}").select("column_name", "null").rows() == [
        ("footnote_code", "YES"), ("footnote_text", "YES"), *((c, "NO") for c in LINEAGE)
    ]  # fmt: skip
    # the lake holds the upload BLS serves: one HEAD, nothing downloaded or written
    snapshots: pl.DataFrame = lake("from lake.snapshots()")
    sent = serve(200, size | LM, BODY)
    assert scraped("sm.footnote", SECOND, if_changed=True) == []
    assert lake("from lake.snapshots()").equals(snapshots)
    # from scratch asks only for the file, and lands the same upload beside itself
    assert scraped("sm.footnote", SECOND, if_changed=False) == [Landed(table, 40)]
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
    assert scraped("sm.footnote", THIRD, if_changed=True) == [Landed(table, 1)]
    assert [m for m, *_ in sent] == ["HEAD", "GET"]
    read: str = f"select {SOURCED_AT} from {current(table)}"  # noqa: S608
    assert lake(read).rows() == [(THIRD,)]
    # BLS rolls back to an upload the lake holds: nothing new, the newer still current
    sent = serve(200, size | LM, BODY)
    assert scraped("sm.footnote", THIRD, if_changed=True) == []
    assert [m for m, *_ in sent] == ["HEAD"]
    # the check says the same without landing: held, and never landed
    assert [lacks("bls.sae", name, SM.url(name)) for name in ("sm.footnote", "sm.series")] == [
        False,
        True,
    ]
    # refused, it raises what DBOS can record
    serve(403, {}, b"")
    with pytest.raises(ScrapeError, match="403") as e:
        bls.fresh("sae")
    assert "403" in str(pickle.loads(pickle.dumps(e.value)))  # noqa: S301
    assert lake(read).rows() == [(THIRD,)]
    # a data file, gzip on the wire; effective the month after 2026 M09, whenever it was posted
    name = "ce.data.00a.TotalNonfarm.Employment"
    serve(200, {"Content-Encoding": "gzip"} | LM, gzip.compress(DATA))
    data = "lake.raw.bls.ces.data_00a_totalnonfarm_employment"
    assert scraped(name, SECOND, if_changed=False) == [Landed(data, 1)]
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
        scraped(name, THIRD, if_changed=False)


def test_a_scrape_without_a_subset_takes_the_supersets_and_a_subset_the_files_named(
    serve: Serve,
) -> None:
    """The OEWS workbooks are those BLS's page links, which must be every year from 2011."""

    def parts(dataset: bls.Name, *subset: str) -> list[str]:
        d = bls.DATASETS[dataset]
        return [name for part in d.parts(Run(d.key, FIRST, subset=subset)) for name in part.subset]

    assert parts("ces") == [*CE.schemas, "ce.data.0.AllCESSeries"]
    assert parts("sae", "sm.series", "sm.series") == ["sm.series"]

    def links(*years: int) -> None:
        zips = "".join(f'<a href="/oes/special-requests/oesm{y}all.zip">' for y in years)
        serve(200, {}, f'{zips}<a href="/oes/special-requests/oesm13nat.zip">'.encode())

    links(12, 11)
    assert parts("oews") == [
        *oews.OE.schemas, "oe.data.1.AllData", "oe.oesm11all", "oe.oesm12all"
    ]  # fmt: skip
    links(11, 13)
    with pytest.raises(ValueError, match="with no gap"):
        parts("oews")
    assert parts("oews", "oe.oesm24all") == ["oe.oesm24all"]
    for dataset, stray in (
        (bls.DATASETS["ces"], "sm.series"),
        (bls.DATASETS["sae"], "sm.data.1/../x"),
        (bls.DATASETS["oews"], "oe.oesm25nat"),
    ):
        with pytest.raises(ValueError, match=r"not a (ce|sm|oe) file"):
            dataset.check(stray)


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
    assert [
        (f.name, f.size, f.modified.isoformat(), f.note) for f in CE.discover(Run("bls.ces", FIRST))
    ] == [
        ("ce.series", 2193, "2026-05-15T14:00:00+00:00", "table"),
        ("ce.txt", 12, "2026-01-17T03:30:00+00:00", "doc"),
    ]
    assert [(m, u) for m, u, _ in sent] == [("GET", f"{URL}/ce/")]


def test_what_download_prints_is_what_land_takes(
    lake: Lake,
    serve: Serve,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    logs: list[str],
) -> None:
    """One file through the two commands, as one ``scrape`` would have landed it."""
    runs: list[datetime] = []

    class Ticking(datetime):
        """A second later at each run, as two runs of one second would share a directory."""

        @classmethod
        @override
        def now(cls, tz: tzinfo | None = None) -> Self:
            runs.append(THIRD + timedelta(seconds=len(runs)))
            return cls.fromtimestamp(runs[-1].timestamp(), tz)

    monkeypatch.setattr(_dataset, "datetime", Ticking)
    tables = "select table_name from duckdb_tables() where schema_name = 'raw.bls.sae'"

    def status(argv: str) -> object:
        with pytest.raises(SystemExit) as e:
            cli.main(*argv.split())
        return e.value.code

    body = b"footnote_code\tfootnote_text\r\nA\tNo data.\r\n"
    serve(200, {"Last-Modified": "Wed, 14 Oct 2026 12:30:00 GMT"}, body)
    assert status("bls sae download --from-scratch sm.footnote") == 0
    path = capsys.readouterr().out.removesuffix("\n")
    raw = RawFile.read(path)
    assert (raw.name, raw.as_at, str(raw), raw.path.is_file()) == (
        "sm.footnote", MODIFIED, path, True
    )  # fmt: skip
    assert "footnote" not in {name for (name,) in lake(tables).rows()}
    assert status(f"bls sae land {path}") == 0
    assert capsys.readouterr().out == "            1 rows -> lake.raw.bls.sae.footnote\n"
    assert lake(f"select {', '.join(LINEAGE)} from lake.raw.bls.sae.footnote").rows() == [  # noqa: S608
        (MODIFIED.date(), MODIFIED, raw.run.sourced_at)
    ]
    # nothing new prints nothing for land to take, and says so on stderr
    assert status("bls sae download --if-changed sm.footnote") == 0
    assert capsys.readouterr().out == ""
    assert "sm.footnote: nothing new" in logs
    serve(404, {}, b"")
    assert status("bls sae download --from-scratch sm.footnote") == 1
    assert capsys.readouterr() == (
        "",
        "failed; what is left:\n  just download --from-scratch bls sae sm.footnote\n",
    )
    assert "404" in logs[-1]
