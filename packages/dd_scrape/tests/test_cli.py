"""The ``bls`` cyclopts wiring (``dd_scrape.bls.app``, driven through the root ``cli.app``): routing
names to datasets, defaults, shared flags reaching each dataset's args, keep-going failures, usage
errors, help. ``fetch`` is faked; the modules have their own tests.
"""

import io
import re
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from functools import partial
from pathlib import Path
from typing import Final

import duckdb
import pytest
from rich.console import Console

from dd_scrape import bls, cli
from duckdata import LINEAGE

type Serve = Callable[[int, Mapping[str, str], bytes], list[tuple[str, str, dict[str, str]]]]
type Calls = list[tuple[bls.Prefix, str, Path, bool, bls.Qtr | None]]
"""Every faked ``fetch``: ``(args.dataset, name, run.dir(<the name's dataset>), args.force,
args.qtr)``; the prefix comes from the args model the CLI built, so routing is checked end to
end."""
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

    def fetch(run: bls.Run, name: str, args: Args) -> bls.FetchResult:
        qtr: bls.Qtr | None = args.qtr if isinstance(args, bls.QcewArgs) else None
        calls.append((args.dataset, name, run.dir(bls.bls_dataset(name)), args.force, qtr))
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


def test_datasets_bind_each_module_to_its_database() -> None:
    assert tuple(bls.DATASETS) == PREFIXES
    assert [(p, bls.DATASETS[p].fetch, bls.DATASETS[p].args) for p in PREFIXES] == [
        ("oe", bls.oews.fetch, bls.OewsArgs()),
        ("ce", bls.ces.fetch, bls.CesArgs(dataset="ce")),
        ("sm", bls.ces.fetch, bls.CesArgs(dataset="sm")),
        ("qcew", bls.qcew.fetch, bls.QcewArgs()),
    ]
    assert bls.DATASETS["ce"].defaults() == bls.ces.defaults(bls.CE)
    assert bls.DATASETS["sm"].defaults() == bls.ces.defaults(bls.SM)


@pytest.mark.parametrize(
    ("argv", "dbs"),
    [
        ([], ("oe", "ce", "sm")),  # qcew is opt-in; oe's defaults read its tables page
        (["--db", "sm", "--db", "sm", "--cache", "c"], ("sm",)),
        (["--db", "qcew"], ("qcew",)),  # its defaults read the download page
    ],
)
def test_fetch_defaults(
    calls: Calls,
    serve: Serve,
    capsys: pytest.CaptureFixture[str],
    argv: list[str],
    dbs: tuple[bls.Prefix, ...],
) -> None:
    sent = serve(200, {"Content-Length": str(len(PAGE))}, PAGE)
    want: list[tuple[bls.Prefix, str]] = [(p, n) for p in dbs for n in bls.DATASETS[p].defaults()]
    cli.app(["bls", "fetch", *argv], result_action="return_value")
    assert [(p, n) for p, n, *_ in calls] == want
    assert ("oe", "oe.oesm11all") in want or "oe" not in dbs
    # each page once for want, once for the run
    assert len(sent) == 2 * (("oe" in dbs) + ("qcew" in dbs))
    # one run directory per dataset, created up front, all under the invocation's one stamp
    run_dirs: list[Path] = list(dict.fromkeys(d for _, _, d, *_ in calls))
    (stamp,) = {d.name for d in run_dirs}
    assert re.fullmatch(r"\d{8}T\d{6}Z", stamp)
    assert run_dirs == [
        Path("c" if "--cache" in argv else ".cache", "raw", *bls.BLS_DATASETS[p].split("."), stamp)
        for p in dbs
    ]
    assert all(d.is_dir() and list(d.iterdir()) == [] for d in run_dirs)
    assert sorted(Path(run_dirs[0].parent.parent).iterdir()) == sorted(
        d.parent for d in run_dirs
    )  # and no directory for a dataset the run does not fetch
    assert not any(force for *_, force, _ in calls)
    out: list[str] = capsys.readouterr().out.splitlines()
    assert [line.split()[:3] for line in out] == [  # stdout: one line per file and nothing else
        [n, "downloaded", "2026-10-14T12:30:00Z"] for _, n in want
    ]
    assert out[-1].startswith(f"{calls[-1][1]:<45} downloaded 2026-10-14T12:30:00Z ")


def test_fetch_names_route_to_their_dataset_with_the_shared_flags(calls: Calls) -> None:
    names: list[str] = [
        "sm.data.49.VirginIslands",
        "ce.series",
        "oe.release",
        "oe.oesm11all",
        "qcew.area_titles",
    ]
    cli.app(["bls", "fetch", *names, "--force"], result_action="return_value")
    assert [(p, n, f) for p, n, _, f, _ in calls] == [(n.split(".")[0], n, True) for n in names]


def test_fetch_year_and_quarter_pick_qcew_files(calls: Calls, serve: Serve) -> None:
    """Years first (deduplicated, one page read each, annual before quarterly), then quarters
    (deduplicated, no page read, the quarter set on the args); --force reaches them all."""
    sent = serve(200, {"Content-Length": str(len(PAGE))}, PAGE)
    years: list[str] = ["--year", "2026", "--year", "2025", "--year", "2026", "--force"]
    quarters: list[str] = ["--quarter", "2026-Q2", "--quarter=2024-Q4", "--quarter", "2026-Q2"]
    cli.app(["bls", "fetch", *years, *quarters], result_action="return_value")
    assert [(m, url) for m, url, _ in sent] == [("GET", bls.qcew.INDEX_URL)] * 2
    assert [(p, n, f, q) for p, n, _, f, q in calls] == [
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
        (["ce.footnote", "series"], "'series' is not a BLS file"),
        (["ce.footnote", "oe.bogus"], "not a oe file"),  # its own database's check
        (["oe.oesm25nat"], "not a oe file"),  # only the all-data workbooks are history files
        (["--db", "oe"], "404 Client Error"),  # its defaults' page read failed
        (["qcew.2025_by_area"], "not a qcew file"),
        (["qcew.area_titles", "--quarter", "2026-Q1"], "not both"),
        (["ce.series", "--year", "2025"], "not both"),
        (["--db", "qcew"], "404 Client Error"),  # its defaults' page read failed
        (["--quarter", "2026-Q5"], "not a quarter (YYYY-Q1 .. YYYY-Q4): '2026-Q5'"),  # converter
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


@pytest.mark.parametrize(
    "error",
    [OSError("HTTP 404"), ValueError("bad header"), duckdb.TransactionException("commit failed")],
)
def test_fetch_keeps_going_and_exits_1(
    calls: Calls,
    monkeypatch: pytest.MonkeyPatch,
    logs: list[str],
    capsys: pytest.CaptureFixture[str],
    error: Exception,
) -> None:
    monkeypatch.setattr(bls, "DATASETS", fake_datasets({"ce.series": error}, calls))
    with pytest.raises(SystemExit, match=r"^1 of 3 files failed: ce\.series$"):
        cli.app(["bls", "fetch", "ce.footnote", "ce.series", "sm.area"])
    assert [n for _, n, *_ in calls] == ["ce.footnote", "ce.series", "sm.area"]
    # progress and the failure: the log, and nothing else in it; the files that landed: stdout
    # ce.footnote and ce.series share bls/ces; sm.area has its own, under the same stamp
    ces_dir = re.fullmatch(r"run directory (\.cache/raw/bls/ces/(\d{8}T\d{6}Z))", logs[0])
    assert ces_dir is not None
    assert logs[1:] == [
        f"run directory .cache/raw/bls/sae/{ces_dir[2]}",
        f"ce.series: {error!r}",
    ]
    assert sorted(p.as_posix() for p in Path(".cache/raw/bls").glob("*/*")) == [
        ces_dir[1],
        f".cache/raw/bls/sae/{ces_dir[2]}",
    ]
    out: str = capsys.readouterr().out
    assert [line.split()[0] for line in out.splitlines()] == ["ce.footnote", "sm.area"]
    assert "run directory" not in out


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


def test_fetch_help_lists_the_shared_flags_once_with_their_defaults() -> None:
    out = io.StringIO()
    with pytest.raises(SystemExit):
        cli.app(["bls", "fetch", "--help"], console=Console(file=out, width=200))
    text: str = re.sub(r"\s+", " ", out.getvalue())
    assert text.count("--cache PATH") == 1
    assert "[default: .cache]" in text
    assert text.count("--force") == 2  # the flag, and the command help's mention of it
    assert "--no-force" not in text
    assert "Download and sink every file even when the lake already holds" in text  # FetchArgs'
    for column in LINEAGE:  # the three lineage columns, by name
        assert column in text
    assert "[choices: oe, ce, sm, qcew]" in text
    assert "CACHE/raw/bls/DATASET/TIMESTAMP/" in text
    for path in (
        "lake.raw.bls.oews.data_1_alldata",
        "lake.raw.bls.ces",
        "lake.raw.bls.sae",
        "lake.raw.bls.qcew.qtrly_singlefile",
    ):
        assert path in text
    assert "`" not in text


def test_root_help_names_both_sources_and_their_raw_schemas() -> None:
    out = io.StringIO()
    with pytest.raises(SystemExit):
        cli.app(["--help"], console=Console(file=out, width=200))
    text: str = re.sub(r"\s+", " ", out.getvalue())
    assert "lake.raw.bls.*" in text
    assert "lake.raw.ffiec.hmda" in text
    assert re.search(r"\bbls\b.*\bffiec\b", text) is not None  # the two sub-apps, registered
