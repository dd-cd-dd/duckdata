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
    OE,
    QCEW,
    SM,
    CesArgs,
    FetchResult,
    ListingEntry,
    OewsArgs,
    Prefix,
    QcewArgs,
    Run,
    bls_table,
    ces,
    oews,
    qcew,
)

type Calls = list[tuple[Prefix, str, Path, Path | None]]
"""Every dataset ``fetch`` call the fake saw: ``(args.dataset, name, run.dir, args.from_existing)``.

The prefix comes from the args model the CLI built, so it checks the routing end to end.
"""
type Fetch = Callable[[Run, str, OewsArgs | CesArgs | QcewArgs], FetchResult]
"""One fake standing in for every module's ``fetch``: it accepts any dataset's args model."""
MODIFIED: Final = datetime(2026, 10, 14, 12, 30, 0, tzinfo=UTC)


def fake_fetch(errors: Mapping[str, Exception], calls: Calls) -> Fetch:
    def fetch(run: Run, name: str, args: OewsArgs | CesArgs | QcewArgs) -> FetchResult:
        assert run.dir.is_dir()
        assert run.dir.name == f"bls_{run.extracted_at:%Y%m%dT%H%M%SZ}"
        assert run.dir.parent == args.cache  # the run was started where --cache said
        calls.append((args.dataset, name, run.dir, args.from_existing))
        if name in errors:
            raise errors[name]
        return FetchResult(name, "downloaded", MODIFIED, 10, 5, bls_table(name))

    return fetch


def fake_datasets(errors: Mapping[str, Exception], calls: Calls) -> Mapping[Prefix, cli.AnyDataset]:
    """``cli.DATASETS`` with every module's ``fetch`` faked; args, discover, defaults stay real."""
    return {p: d._replace(fetch=fake_fetch(errors, calls)) for p, d in cli.DATASETS.items()}


def test_datasets_bind_each_module_to_its_database() -> None:
    assert list(cli.DATASETS) == ["oe", "ce", "sm", "qcew"]
    assert [d.db for d in cli.DATASETS.values()] == [OE, CE, SM, QCEW]
    assert [d.fetch for d in cli.DATASETS.values()] == [
        oews.fetch,
        ces.fetch,
        ces.fetch,
        qcew.fetch,
    ]
    assert [d.args for d in cli.DATASETS.values()] == [
        OewsArgs(),
        CesArgs(dataset="ce"),
        CesArgs(dataset="sm"),
        QcewArgs(),
    ]
    assert cli.DATASETS["ce"].defaults() == ces.defaults(CE)
    assert cli.DATASETS["sm"].defaults() == ces.defaults(SM)
    assert cli.dataset_of_file("sm.data.49.VirginIslands") is cli.DATASETS["sm"]
    assert cli.dataset_of_file("qcew.2025_annual_singlefile") is cli.DATASETS["qcew"]


def test_fetch_defaults_cover_every_database_in_order(
    monkeypatch: pytest.MonkeyPatch, logs: list[str], tmp_path: Path
) -> None:
    calls: Calls = []
    monkeypatch.setattr(cli, "DATASETS", fake_datasets({}, calls))
    monkeypatch.chdir(tmp_path)
    cli.app(["bls", "fetch"], result_action="return_value")
    assert [(p, n) for p, n, *_ in calls] == [
        *(("oe", n) for n in oews.defaults()),
        *(("ce", n) for n in ces.defaults(CE)),
        *(("sm", n) for n in ces.defaults(SM)),
    ]
    assert len({d for _, _, d, *_ in calls}) == 1  # one run directory for the whole invocation
    assert calls[0][2].parent == Path(".cache")
    assert re.fullmatch(r"bls_\d{8}T\d{6}Z", calls[0][2].name)
    assert all(from_run is None for *_, from_run in calls)  # no --from-existing: nothing is implied
    out: str = "\n".join(logs)
    assert out.count("downloaded") == out.count("2026-10-14T12:30:00Z") == len(calls)
    assert "rows -> lake.bls.raw.sm_data_1_alldata" in out


def test_fetch_db_flag_and_options(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    calls: Calls = []
    monkeypatch.setattr(cli, "DATASETS", fake_datasets({}, calls))
    monkeypatch.chdir(tmp_path)
    cli.app(
        [
            "bls",
            "fetch",
            "--db",
            "sm",
            "--db",
            "sm",
            "--cache",
            "c",
        ],
        result_action="return_value",
    )
    assert [(p, n, d.parent, f) for p, n, d, f in calls] == [
        ("sm", n, Path("c"), None) for n in ces.defaults(SM)
    ]


def test_fetch_from_existing_passes_the_run_directory(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    calls: Calls = []
    monkeypatch.setattr(cli, "DATASETS", fake_datasets({}, calls))
    monkeypatch.chdir(tmp_path)
    earlier: Path = Path(".cache") / "bls_20261014T123000Z"
    earlier.mkdir(parents=True)
    cli.app(
        ["bls", "fetch", "ce.footnote", "--from-existing", str(earlier)],
        result_action="return_value",
    )
    assert [(n, f) for _, n, _, f in calls] == [("ce.footnote", earlier)]
    assert calls[0][2] != earlier  # a new run directory, the earlier one is only read


def test_fetch_from_existing_must_be_a_directory(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    calls: Calls = []
    monkeypatch.setattr(cli, "DATASETS", fake_datasets({}, calls))
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit, match=r"--from-existing .*: not a directory"):
        cli.app(["bls", "fetch", "ce.footnote", "--from-existing", ".cache/bls_20261014T123000Z"])
    assert calls == []
    assert not (tmp_path / ".cache").exists()


def test_fetch_names_route_to_their_dataset(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    calls: Calls = []
    monkeypatch.setattr(cli, "DATASETS", fake_datasets({}, calls))
    monkeypatch.chdir(tmp_path)
    cli.app(
        ["bls", "fetch", "sm.data.49.VirginIslands", "ce.series", "oe.data.0.Current"],
        result_action="return_value",
    )
    assert [(p, n) for p, n, *_ in calls] == [
        ("sm", "sm.data.49.VirginIslands"),
        ("ce", "ce.series"),
        ("oe", "oe.data.0.Current"),
    ]


def test_fetch_rejects_unknown_name(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    calls: Calls = []
    monkeypatch.setattr(cli, "DATASETS", fake_datasets({}, calls))
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit, match=r"'xx\.series' is not a BLS file"):
        cli.app(["bls", "fetch", "ce.series", "xx.series"])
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
    monkeypatch: pytest.MonkeyPatch, logs: list[str], tmp_path: Path, error: Exception
) -> None:
    calls: Calls = []
    monkeypatch.setattr(cli, "DATASETS", fake_datasets({"ce.series": error}, calls))
    monkeypatch.chdir(tmp_path)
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
        cli, "DATASETS", {p: d._replace(discover=discover_of(p)) for p, d in cli.DATASETS.items()}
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
    assert text.count("--cache PATH") == text.count("--from-existing PATH") == 1
    assert "[default: .cache]" in text  # the attrs field default, not a hand-written one
    assert "An earlier run directory" in text  # FetchArgs' Attributes section is the flag help
    assert "[choices: oe, ce, sm, qcew]" in text
    assert "qcew is opt-in" in text
    assert "--empty-db" not in text
    assert "`" not in text
    assert "oe.data.*" in text


def test_fetch_without_db_never_lists_or_fetches_qcew(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    calls: Calls = []
    monkeypatch.setattr(cli, "DATASETS", fake_datasets({}, calls))

    def discover() -> list[ListingEntry]:
        raise AssertionError("listed qcew: the default databases are offline")

    monkeypatch.setattr(qcew, "discover", discover)  # what qcew.defaults calls
    monkeypatch.chdir(tmp_path)
    cli.app(["bls", "fetch"], result_action="return_value")
    assert {p for p, *_ in calls} == {"oe", "ce", "sm"}  # qcew is opt-in


def test_fetch_qcew_names_route_to_qcew(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    calls: Calls = []
    monkeypatch.setattr(cli, "DATASETS", fake_datasets({}, calls))
    monkeypatch.chdir(tmp_path)
    cli.app(
        ["bls", "fetch", "qcew.area_titles", "qcew.2025_annual_singlefile", "ce.footnote"],
        result_action="return_value",
    )
    assert [(p, n) for p, n, *_ in calls] == [
        ("qcew", "qcew.area_titles"),
        ("qcew", "qcew.2025_annual_singlefile"),
        ("ce", "ce.footnote"),
    ]


def test_fetch_rejects_an_out_of_scope_qcew_file(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    calls: Calls = []
    monkeypatch.setattr(cli, "DATASETS", fake_datasets({}, calls))
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit, match=r"'qcew\.2025_by_area' is not a BLS file"):
        cli.app(["bls", "fetch", "qcew.area_titles", "qcew.2025_by_area"])
    assert calls == []
    assert not (tmp_path / ".cache").exists()  # a usage error starts no run


def test_fetch_db_qcew_uses_its_listed_defaults(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    calls: Calls = []
    listed: tuple[str, ...] = ("qcew.area_titles", "qcew.2026_qtrly_singlefile")
    datasets: Mapping[Prefix, cli.AnyDataset] = fake_datasets({}, calls)
    monkeypatch.setattr(
        cli, "DATASETS", {**datasets, "qcew": datasets["qcew"]._replace(defaults=lambda: listed)}
    )
    monkeypatch.chdir(tmp_path)
    cli.app(["bls", "fetch", "--db", "qcew"], result_action="return_value")
    assert [(p, n) for p, n, *_ in calls] == [("qcew", n) for n in listed]


def test_fetch_db_qcew_failing_listing_exits_with_the_message(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    calls: Calls = []
    monkeypatch.setattr(cli, "DATASETS", fake_datasets({}, calls))

    def discover() -> list[ListingEntry]:
        raise OSError("HTTP 503 listing qcew")

    monkeypatch.setattr(qcew, "discover", discover)  # what qcew.defaults calls
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit, match="HTTP 503 listing qcew"):
        cli.app(["bls", "fetch", "--db", "qcew"])
    assert calls == []
    assert not (tmp_path / ".cache").exists()
