"""``dd-scrape bls``: one real fetch end to end through the root app, then the routing, defaults,
usage errors and keep-going over a faked ``fetch`` (each dataset module has its own tests).
"""

import re
import zipfile
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from functools import partial
from pathlib import Path
from typing import Final

import duckdb
import polars as pl
import pytest

from dd_scrape import bls, cli

type Lake = Callable[[str], pl.DataFrame]
type Serve = Callable[[int, Mapping[str, str], bytes], list[tuple[str, str, dict[str, str]]]]
type Calls = list[tuple[bls.Prefix, str, bool, bls.Qtr | None]]
"""Every faked ``fetch``: ``(args.dataset, name, args.force, args.qtr)``, read off the args model
the CLI built, so routing is checked end to end."""
type Args = bls.OewsArgs | bls.CesArgs | bls.QcewArgs
MODIFIED: Final = datetime(2026, 10, 14, 12, 30, tzinfo=UTC)
PREFIXES: Final[tuple[bls.Prefix, ...]] = ("oe", "ce", "sm", "qcew")
PAGE: Final = b"""<a href="https://data.bls.gov/cew/data/files/2025/csv/2025_annual_singlefile.zip">a</a>
<a href="https://data.bls.gov/cew/data/files/2025/csv/2025_qtrly_singlefile.zip">q</a>
<a href="https://data.bls.gov/cew/data/files/2026/csv/2026_qtrly_singlefile.zip">q</a>
<a href="/oes/special-requests/oesm11all.zip">All data</a>"""
"""A QCEW download page (2025 complete, 2026 quarterly only) that is also an OEWS tables page
linking one history workbook: the one body ``serve`` answers both ``defaults`` with."""


def fake_datasets(errors: Mapping[str, Exception], calls: Calls) -> bls.Datasets:
    """``bls.DATASETS`` with one recording ``fetch`` that raises ``errors[name]``."""

    def fetch(_run: bls.Run, name: str, args: Args) -> bls.FetchResult:
        calls.append(
            (args.dataset, name, args.force, args.qtr if isinstance(args, bls.QcewArgs) else None)
        )
        if name in errors:
            raise errors[name]
        return bls.FetchResult(name, "downloaded", MODIFIED, 10, 5, bls.bls_table(name))

    d: bls.Datasets = bls.DATASETS
    return {
        "oe": d["oe"]._replace(fetch=fetch),
        "ce": d["ce"]._replace(fetch=fetch),
        "sm": d["sm"]._replace(fetch=fetch),
        "qcew": d["qcew"]._replace(fetch=fetch),
    }


@pytest.fixture
def calls(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Calls:
    recorded: Calls = []
    monkeypatch.setattr(bls, "DATASETS", fake_datasets({}, recorded))
    monkeypatch.chdir(tmp_path)
    return recorded


def test_fetch_sinks_each_name_into_its_own_datasets_table_under_one_run(
    serve: Serve, lake: Lake, capsys: pytest.CaptureFixture[str]
) -> None:
    """Three databases' footnote files, one shape: each is asked of its own directory, sunk into
    its own schema and cached under its own dataset, all three under the run's one stamp."""
    body: bytes = b"footnote_code\tfootnote_text\r\n" + b"A\tData unavailable.\r\n" * 40
    lm: str = "Wed, 14 Oct 2026 12:30:00 GMT"
    sent = serve(200, {"Content-Length": str(len(body)), "Last-Modified": lm}, body)
    cli.app(
        ["bls", "fetch", "oe.footnote", "ce.footnote", "sm.footnote", "--cache", "c"],
        result_action="return_value",
    )
    url: str = "https://download.bls.gov/pub/time.series"
    assert [(m, u) for m, u, _ in sent] == [  # no table yet, so nothing to compare: no HEAD
        ("GET", f"{url}/{p}/{p}.footnote") for p in ("oe", "ce", "sm")
    ]
    schemas: list[str] = ["oews", "ces", "sae"]
    for schema in schemas:
        assert lake(f"select count(*) from lake.raw.bls.{schema}.footnote").item() == 40  # noqa: S608
    out: list[str] = capsys.readouterr().out.splitlines()
    assert [(line.split()[:3], line.split()[-1]) for line in out] == [
        ([f"{p}.footnote", "downloaded", "2026-10-14T12:30:00Z"], f"lake.raw.bls.{s}.footnote")
        for p, s in zip(("oe", "ce", "sm"), schemas, strict=True)
    ]
    raw: list[str] = sorted(p.as_posix() for p in Path("c").rglob("*.gz"))
    (stamp,) = {p.split("/")[4] for p in raw}
    assert re.fullmatch(r"\d{8}T\d{6}Z", stamp)
    assert raw == [
        f"c/raw/bls/{s}/{stamp}/{p}.footnote_20261014T123000Z.gz"
        for p, s in sorted(zip(("oe", "ce", "sm"), schemas, strict=True), key=lambda ps: ps[1])
    ]


@pytest.mark.parametrize(
    ("argv", "dbs"),
    [
        ([], ("oe", "ce", "sm")),  # qcew is opt-in; oe's defaults read its tables page
        (["--db", "sm", "--db", "sm"], ("sm",)),
        (["--db", "qcew"], ("qcew",)),  # its defaults read the download page
    ],
)
def test_a_bare_fetch_runs_each_chosen_databases_defaults(
    calls: Calls, serve: Serve, argv: list[str], dbs: tuple[bls.Prefix, ...]
) -> None:
    sent = serve(200, {"Content-Length": str(len(PAGE))}, PAGE)
    want: list[tuple[bls.Prefix, str]] = [(p, n) for p in dbs for n in bls.DATASETS[p].defaults()]
    sent.clear()
    cli.app(["bls", "fetch", *argv], result_action="return_value")
    assert [(p, n, f) for p, n, f, _ in calls] == [(p, n, False) for p, n in want]
    assert all(n.startswith(f"{p}.") for p, n in want)  # each database bound to its own defaults
    assert ("oe", "oe.oesm11all") in want or "oe" not in dbs  # the history workbooks are oe's
    assert len(sent) == ("oe" in dbs) + ("qcew" in dbs)  # each page read once
    # a run directory for each dataset fetched, and none for the rest
    assert sorted(p.name for p in Path(".cache/raw/bls").iterdir()) == sorted(
        bls.BLS_DATASETS[p].split(".")[1] for p in dbs
    )


def test_fetch_names_route_to_their_dataset_with_the_shared_flags(calls: Calls) -> None:
    names: list[str] = [
        "sm.data.49.VirginIslands",
        "ce.series",
        "oe.release",
        "oe.oesm11all",
        "qcew.area_titles",
    ]
    cli.app(["bls", "fetch", *names, "--force"], result_action="return_value")
    assert calls == [(n.split(".")[0], n, True, None) for n in names]


def test_fetch_year_and_quarter_pick_qcew_files(calls: Calls, serve: Serve) -> None:
    """Years first (deduplicated, one page read each, annual before quarterly), then quarters
    (deduplicated, no page read, the quarter set on the args); --force reaches them all."""
    sent = serve(200, {"Content-Length": str(len(PAGE))}, PAGE)
    years: list[str] = ["--year", "2026", "--year", "2025", "--year", "2026", "--force"]
    quarters: list[str] = ["--quarter", "2026-Q2", "--quarter=2024-Q4", "--quarter", "2026-Q2"]
    cli.app(["bls", "fetch", *years, *quarters], result_action="return_value")
    assert [(m, url) for m, url, _ in sent] == [("GET", bls.qcew.INDEX_URL)] * 2
    assert calls == [
        ("qcew", "qcew.2026_qtrly_singlefile", True, None),
        ("qcew", "qcew.2025_annual_singlefile", True, None),
        ("qcew", "qcew.2025_qtrly_singlefile", True, None),
        ("qcew", "qcew.2026_qtrly_singlefile", True, "2"),
        ("qcew", "qcew.2024_qtrly_singlefile", True, "4"),
    ]


@pytest.mark.parametrize(
    ("argv", "message"),
    [
        (["ce.footnote", "xx.series"], "'xx.series' is not a BLS file: 'xx' is not a database"),
        (["oe.oesm25nat"], "not a oe file"),  # only the all-data workbooks are history files
        (["ce.data.../etc"], "not a ce file"),  # the name becomes a URL and a cache path
        (["qcew.2025_by_area"], "not a qcew file"),
        (["--db", "qcew"], "404 Client Error"),  # its defaults' page read failed
        (["ce.series", "--year", "2025"], "not both"),
        (["qcew.area_titles", "--quarter", "2026-Q1"], "not both"),
        (["--quarter", "2026-Q5"], "not a quarter (YYYY-Q1 .. YYYY-Q4): '2026-Q5'"),
    ],
)
def test_fetch_usage_errors_start_no_run(
    calls: Calls, serve: Serve, capsys: pytest.CaptureFixture[str], argv: list[str], message: str
) -> None:
    serve(404, {"Content-Length": "0"}, b"")
    with pytest.raises(SystemExit) as exc:
        cli.app(["bls", "fetch", *argv])
    assert message in re.sub(r"\s+", " ", f"{exc.value.code} {capsys.readouterr()}")
    assert calls == []
    assert not Path(".cache").exists()


def test_fetch_keeps_going_past_each_kind_of_failure_and_exits_1(
    calls: Calls,
    monkeypatch: pytest.MonkeyPatch,
    logs: list[str],
    capsys: pytest.CaptureFixture[str],
) -> None:
    errors: dict[str, Exception] = {
        "ce.series": OSError("HTTP 404"),
        "ce.industry": ValueError("bad header"),
        "sm.area": duckdb.TransactionException("commit failed"),
        "sm.data.1.AllData": pl.exceptions.InvalidOperationError("M14 in replace_strict"),
        "qcew.area_titles": zipfile.BadZipFile("File is not a zip file"),
    }
    monkeypatch.setattr(bls, "DATASETS", fake_datasets(errors, calls))
    with pytest.raises(SystemExit, match=rf"^5 of 6 files failed: {re.escape(', '.join(errors))}$"):
        cli.app(["bls", "fetch", "ce.footnote", *errors])
    assert [n for _, n, *_ in calls] == ["ce.footnote", *errors]
    # the failures: the log; the files that landed: stdout, and nothing else
    assert [line for line in logs if not line.startswith("run directory")] == [
        f"{n}: {e!r}" for n, e in errors.items()
    ]
    assert [line.split()[0] for line in capsys.readouterr().out.splitlines()] == ["ce.footnote"]


def test_discover_prints_each_database_and_exits_1_on_failure(
    monkeypatch: pytest.MonkeyPatch, logs: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    def listing(prefix: bls.Prefix) -> list[bls.ListingEntry]:
        if prefix == "ce":
            raise OSError("HTTP 503")
        return [bls.ListingEntry(f"{prefix}.x", 1, MODIFIED, "table")]

    d: bls.Datasets = bls.DATASETS
    monkeypatch.setattr(
        bls, "DATASETS", {p: d[p]._replace(discover=partial(listing, p)) for p in PREFIXES}
    )
    with pytest.raises(SystemExit, match=r"^1 of 3 listings failed: ce$"):
        cli.app(["bls", "discover"])
    assert capsys.readouterr().out.splitlines() == [  # the listing: stdout, bare lines
        f"{f'{p}.x':<45} {'table':<8} {1:>15,} B  {MODIFIED:%Y-%m-%d %H:%M %z}"
        for p in ("oe", "sm")
    ]
    assert logs == ["ce listing: OSError('HTTP 503')"]  # the failure: the log, and only it
