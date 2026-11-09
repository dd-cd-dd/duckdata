"""The cyclopts wiring: routing names to datasets, defaults, the shared flag group becoming each
dataset's args model, keep-going failure handling, exit status, help.
"""

import io
import re
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Final

import duckdb
import pytest
from rich.console import Console

from dd_scrape import cli
from dd_scrape.bls import (
    CE,
    SM,
    CesArgs,
    FetchResult,
    ListingEntry,
    OewsArgs,
    Prefix,
    QcewArgs,
    Qtr,
    Run,
    bls_table,
    ces,
    oews,
    qcew,
)

type Serve = Callable[[int, Mapping[str, str], bytes], list[tuple[str, str, dict[str, str]]]]
"""The ``serve`` fixture: ``serve(status, headers, body)`` records every attempt as ``(method, url,
request headers)``."""
type Calls = list[tuple[Prefix, str, Path, bool, Qtr | None]]
"""Every dataset ``fetch`` call the fake saw: ``(args.dataset, name, run.dir, args.force,
args.qtr)``, the last ``None`` for every dataset but qcew.

The prefix comes from the args model the CLI built, so it checks the routing end to end.
"""
MODIFIED: Final = datetime(2026, 10, 14, 12, 30, 0, tzinfo=UTC)
PREFIXES: Final[tuple[Prefix, ...]] = ("oe", "ce", "sm", "qcew")


def fake_datasets(errors: Mapping[str, Exception], calls: Calls) -> cli.Datasets:
    """``cli.DATASETS`` with every module's ``fetch`` one fake that records into ``calls`` and
    raises ``errors[name]``; args, discover and defaults stay real."""

    def fetch(run: Run, name: str, args: OewsArgs | CesArgs | QcewArgs) -> FetchResult:
        assert run.dir.is_dir()
        assert run.dir.name == f"bls_{run.extracted_at:%Y%m%dT%H%M%SZ}"
        assert run.extracted_at.tzinfo is UTC
        assert run.extracted_at.microsecond == 0  # whole seconds, as the stamp in the name
        calls.append(
            (
                args.dataset,
                name,
                run.dir,
                args.force,
                args.qtr if isinstance(args, QcewArgs) else None,
            )
        )
        if name in errors:
            raise errors[name]
        return FetchResult(name, "downloaded", MODIFIED, 10, 5, bls_table(name))

    return {
        "oe": cli.DATASETS["oe"]._replace(fetch=fetch),
        "ce": cli.DATASETS["ce"]._replace(fetch=fetch),
        "sm": cli.DATASETS["sm"]._replace(fetch=fetch),
        "qcew": cli.DATASETS["qcew"]._replace(fetch=fetch),
    }


@pytest.fixture
def calls(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Calls:
    """The faked ``fetch`` calls of a test run in an empty ``tmp_path`` with nothing failing."""
    recorded: Calls = []
    monkeypatch.setattr(cli, "DATASETS", fake_datasets({}, recorded))
    monkeypatch.chdir(tmp_path)
    return recorded


def test_datasets_bind_each_module_to_its_database() -> None:
    assert tuple(cli.DATASETS) == PREFIXES
    assert [cli.DATASETS[p].fetch for p in PREFIXES] == [
        oews.fetch,
        ces.fetch,
        ces.fetch,
        qcew.fetch,
    ]
    assert [cli.DATASETS[p].args for p in PREFIXES] == [
        OewsArgs(),
        CesArgs(dataset="ce"),
        CesArgs(dataset="sm"),
        QcewArgs(),
    ]
    assert cli.DATASETS["ce"].defaults() == ces.defaults(CE)
    assert cli.DATASETS["sm"].defaults() == ces.defaults(SM)


def test_fetch_defaults_cover_every_database_in_order(
    calls: Calls, logs: list[str], serve: Serve
) -> None:
    sent = serve(200, {"Content-Length": "0"}, b"")
    cli.app(["bls", "fetch"], result_action="return_value")
    assert sent == []  # qcew is opt-in: its page was never read
    assert [(p, n) for p, n, *_ in calls] == [
        *(("oe", n) for n in oews.defaults()),
        *(("ce", n) for n in ces.defaults(CE)),
        *(("sm", n) for n in ces.defaults(SM)),
    ]
    assert len({d for _, _, d, *_ in calls}) == 1  # one run directory for the whole invocation
    assert calls[0][2].parent == Path(".cache")
    assert re.fullmatch(r"bls_\d{8}T\d{6}Z", calls[0][2].name)
    assert not any(force for *_, force in calls)  # nothing is implied
    out: str = "\n".join(logs)
    assert out.count("downloaded") == out.count("2026-10-14T12:30:00Z") == len(calls)
    assert "rows -> lake.bls.raw.sm_data_1_alldata" in out


def test_fetch_db_flag_and_options(calls: Calls) -> None:
    cli.app(
        ["bls", "fetch", "--db", "sm", "--db", "sm", "--cache", "c"], result_action="return_value"
    )
    assert [(p, n, d.parent, force) for p, n, d, force, _ in calls] == [
        ("sm", n, Path("c"), False) for n in ces.defaults(SM)
    ]


def test_fetch_force_reaches_every_dataset(calls: Calls) -> None:
    """The shared flag reaches every args model, and every module's ``fetch`` reads it."""
    cli.app(
        ["bls", "fetch", "qcew.area_titles", "ce.footnote", "oe.release", "sm.area", "--force"],
        result_action="return_value",
    )
    assert [(p, n, force) for p, n, _, force, _ in calls] == [
        ("qcew", "qcew.area_titles", True),
        ("ce", "ce.footnote", True),
        ("oe", "oe.release", True),
        ("sm", "sm.area", True),
    ]


def test_fetch_names_route_to_their_dataset(calls: Calls) -> None:
    cli.app(
        [
            "bls",
            "fetch",
            "sm.data.49.VirginIslands",
            "ce.series",
            "oe.data.0.Current",
            "qcew.area_titles",
            "qcew.2025_annual_singlefile",
        ],
        result_action="return_value",
    )
    assert [(p, n) for p, n, *_ in calls] == [
        ("sm", "sm.data.49.VirginIslands"),
        ("ce", "ce.series"),
        ("oe", "oe.data.0.Current"),
        ("qcew", "qcew.area_titles"),
        ("qcew", "qcew.2025_annual_singlefile"),
    ]


@pytest.mark.parametrize(
    ("name", "match"),
    [
        ("xx.series", r"'xx\.series' is not a BLS file: 'xx' is not a database prefix"),
        ("series", r"'series' is not a BLS file"),
        ("oe.bogus", r"not a oe file .*'oe\.bogus'"),  # its own database's check, not every one's
        ("sm.data.1/../x", r"not a sm file .*'sm\.data\.1/\.\./x'"),
        ("qcew.2025_by_area", r"not a qcew file .*'qcew\.2025_by_area'"),
    ],
)
def test_fetch_rejects_unknown_name(calls: Calls, tmp_path: Path, name: str, match: str) -> None:
    with pytest.raises(SystemExit, match=match):
        cli.app(["bls", "fetch", "ce.series", name])
    assert calls == []
    assert not (tmp_path / ".cache").exists()  # a usage error starts no run


@pytest.mark.parametrize(
    "error",
    [
        OSError("HTTP 404"),
        duckdb.InvalidInputException("conversion from str to f64 failed in column 'value'"),
        duckdb.TransactionException("Failed to commit DuckLake transaction"),
    ],
)
def test_fetch_keeps_going_and_exits_1(
    calls: Calls, monkeypatch: pytest.MonkeyPatch, logs: list[str], error: Exception
) -> None:
    monkeypatch.setattr(cli, "DATASETS", fake_datasets({"ce.series": error}, calls))
    with pytest.raises(SystemExit, match=r"1 of 3 files failed: ce\.series"):
        cli.app(["bls", "fetch", "ce.footnote", "ce.series", "sm.area"])
    assert [n for _, n, *_ in calls] == ["ce.footnote", "ce.series", "sm.area"]
    assert [line.split()[0] for line in logs if "downloaded" in line] == ["ce.footnote", "sm.area"]
    assert f"ce.series: {error!r}" in logs


def test_discover_logs_each_database_and_exits_1_on_failure(
    monkeypatch: pytest.MonkeyPatch, logs: list[str]
) -> None:
    calls: list[str] = []

    def discover_of(prefix: Prefix) -> Callable[[], list[ListingEntry]]:
        def discover() -> list[ListingEntry]:
            calls.append(prefix)
            if prefix == "ce":
                raise OSError("HTTP 503")
            return [
                ListingEntry(f"{prefix}.series", 1, datetime(2026, 10, 20, tzinfo=UTC), "table")
            ]

        return discover

    monkeypatch.setattr(
        cli, "DATASETS", {p: cli.DATASETS[p]._replace(discover=discover_of(p)) for p in PREFIXES}
    )
    with pytest.raises(SystemExit, match="1 of 3 listings failed: ce"):
        cli.app(["bls", "discover"])
    assert calls == ["oe", "ce", "sm"]
    assert [line.split()[0] for line in logs] == ["oe.series", "ce", "sm.series"]


def test_fetch_help_lists_the_shared_flags_once_with_their_defaults() -> None:
    out = io.StringIO()
    with pytest.raises(SystemExit):
        cli.app(["bls", "fetch", "--help"], console=Console(file=out, width=200))
    text: str = re.sub(r"\s+", " ", out.getvalue())
    assert text.count("--cache PATH") == 1
    assert text.count("--force") == 2  # the flag, and the command help's mention of it
    assert "--no-force" not in text
    assert "[default: .cache]" in text  # the parameter default, not a hand-written one
    # FetchArgs' Attributes section is the flag help, and every dataset reads every flag
    assert "Download and sink every file even when the lake already holds" in text
    assert "[choices: oe, ce, sm, qcew]" in text
    assert "qcew is opt-in" in text
    assert "V4 the qcew tables" in text  # the sink writes into migrated tables, never creates
    assert "`" not in text
    assert "oe.data.*" in text


def test_fetch_db_qcew_uses_its_listed_defaults(
    calls: Calls, monkeypatch: pytest.MonkeyPatch
) -> None:
    listed: tuple[str, ...] = ("qcew.area_titles", "qcew.2026_qtrly_singlefile")
    monkeypatch.setattr(
        cli,
        "DATASETS",
        {**cli.DATASETS, "qcew": cli.DATASETS["qcew"]._replace(defaults=lambda: listed)},
    )
    cli.app(["bls", "fetch", "--db", "qcew"], result_action="return_value")
    assert [(p, n) for p, n, *_ in calls] == [("qcew", n) for n in listed]


def test_fetch_db_qcew_failing_listing_exits_with_the_message(
    calls: Calls, serve: Serve, tmp_path: Path
) -> None:
    sent = serve(404, {"Content-Length": "0"}, b"")  # the page qcew.defaults reads
    with pytest.raises(SystemExit, match=r"404 .*downloadable-data-files\.htm"):
        cli.app(["bls", "fetch", "--db", "qcew"])
    assert [(m, url) for m, url, _ in sent] == [("GET", qcew.INDEX_URL)]  # a 404 is not retried
    assert calls == []
    assert not (tmp_path / ".cache").exists()


PAGE: Final = """<a href="https://data.bls.gov/cew/data/files/2025/csv/2025_annual_singlefile.zip">a</a>
<a href="https://data.bls.gov/cew/data/files/2025/csv/2025_qtrly_singlefile.zip">q</a>
<a href="https://data.bls.gov/cew/data/files/2026/csv/2026_qtrly_singlefile.zip">q</a>"""
"""A QCEW download page: 2025 complete, 2026 quarterly only."""


def test_fetch_year_fetches_the_years_files_the_page_lists(calls: Calls, serve: Serve) -> None:
    """``--year`` reads the page once and takes that year's files, annual first; nothing else
    runs, not even --db's defaults."""
    sent = serve(200, {"Content-Length": str(len(PAGE))}, PAGE.encode())
    cli.app(
        ["bls", "fetch", "--year", "2026", "--year", "2025", "--year", "2026", "--force"],
        result_action="return_value",
    )
    assert [(m, url) for m, url, _ in sent] == [("GET", qcew.INDEX_URL)] * 2  # once per year
    assert [(p, n, force, q) for p, n, _, force, q in calls] == [
        ("qcew", "qcew.2026_qtrly_singlefile", True, None),
        ("qcew", "qcew.2025_annual_singlefile", True, None),
        ("qcew", "qcew.2025_qtrly_singlefile", True, None),
    ]


def test_fetch_quarter_fetches_its_years_file_with_the_quarter_set(
    calls: Calls, serve: Serve
) -> None:
    """``--quarter`` needs no page: the file is the year's quarterly one, and the qcew args carry
    the quarter; the shared --force still reaches it."""
    sent = serve(200, {"Content-Length": "0"}, b"")
    cli.app(
        ["bls", "fetch", "--quarter", "2026-Q2", "--quarter=2024-Q4", "--quarter", "2026-Q2"],
        result_action="return_value",
    )
    assert sent == []
    assert [(p, n, force, q) for p, n, _, force, q in calls] == [
        ("qcew", "qcew.2026_qtrly_singlefile", False, "2"),
        ("qcew", "qcew.2024_qtrly_singlefile", False, "4"),
    ]
    calls.clear()
    cli.app(  # its own cache: a second run in the same second cannot share the directory
        ["bls", "fetch", "--quarter", "2026-Q1", "--force", "--cache", "c"],
        result_action="return_value",
    )
    assert [(p, n, force, q) for p, n, _, force, q in calls] == [
        ("qcew", "qcew.2026_qtrly_singlefile", True, "1")
    ]


def test_fetch_year_and_quarter_together_and_with_names(calls: Calls, serve: Serve) -> None:
    serve(200, {"Content-Length": str(len(PAGE))}, PAGE.encode())
    cli.app(
        ["bls", "fetch", "--year", "2025", "--quarter", "2026-Q1"], result_action="return_value"
    )
    assert [(n, q) for _, n, _, _, q in calls] == [
        ("qcew.2025_annual_singlefile", None),
        ("qcew.2025_qtrly_singlefile", None),
        ("qcew.2026_qtrly_singlefile", "1"),
    ]
    calls.clear()
    with pytest.raises(SystemExit, match="not both"):
        cli.app(["bls", "fetch", "qcew.area_titles", "--quarter", "2026-Q1"])
    with pytest.raises(SystemExit, match="not both"):
        cli.app(["bls", "fetch", "ce.series", "--year", "2025"])
    assert calls == []


@pytest.mark.parametrize("bad", ["2026-Q5", "2026-Q0", "2026Q1", "26-Q1", "2026-q1", "Q1-2026"])
def test_fetch_rejects_a_malformed_quarter(
    calls: Calls, tmp_path: Path, capsys: pytest.CaptureFixture[str], bad: str
) -> None:
    with pytest.raises(SystemExit):
        cli.app(["bls", "fetch", "--quarter", bad])
    captured = capsys.readouterr()
    assert f"not a quarter (YYYY-Q1 .. YYYY-Q4): '{bad}'" in re.sub(
        r"\s+", " ", captured.out + captured.err
    )
    assert calls == []
    assert not (tmp_path / ".cache").exists()
