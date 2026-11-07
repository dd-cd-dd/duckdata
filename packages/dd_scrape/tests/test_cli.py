"""The cyclopts wiring: routing names to databases, defaults, keep-going failure handling, exit
status.
"""

import re
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Final, Protocol

import pytest

from dd_scrape import bls, cli
from dd_scrape.bls import BlsDatabase, FetchResult, ListingEntry, Run

type Calls = list[tuple[str, str, Path, Path | None]]
"""Every ``bls.fetch`` call the fake saw: ``(prefix, name, run.dir, from_run)``."""
MODIFIED: Final = datetime(2026, 10, 14, 12, 30, 0, tzinfo=UTC)


class Fetch(Protocol):
    """The shape of ``bls.fetch`` that the CLI calls."""

    def __call__(
        self, db: BlsDatabase, name: str, *, run: Run, out: Path, from_run: Path | None
    ) -> FetchResult: ...


def fake_fetch(errors: Mapping[str, Exception], calls: Calls) -> Fetch:
    def fetch(
        db: BlsDatabase, name: str, *, run: Run, out: Path, from_run: Path | None
    ) -> FetchResult:
        assert run.dir.is_dir()
        assert run.dir.name == f"bls_{run.extracted_at:%Y%m%dT%H%M%SZ}"
        calls.append((db.prefix, name, run.dir, from_run))
        if name in errors:
            raise errors[name]
        return FetchResult(name, "downloaded", MODIFIED, 10, 5, out / f"{name}.parquet")

    return fetch


def test_fetch_defaults_cover_every_database_in_order(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    calls: Calls = []
    monkeypatch.setattr(bls, "fetch", fake_fetch({}, calls))
    monkeypatch.chdir(tmp_path)
    cli.app(["bls", "fetch"], result_action="return_value")
    assert [(p, n) for p, n, _, _ in calls] == [
        *(("oe", n) for n in bls.OE.defaults),
        *(("ce", n) for n in bls.CE.defaults),
        *(("sm", n) for n in bls.SM.defaults),
    ]
    assert len({d for _, _, d, _ in calls}) == 1  # one run directory for the whole invocation
    assert calls[0][2].parent == Path(".cache")
    assert re.fullmatch(r"bls_\d{8}T\d{6}Z", calls[0][2].name)
    assert all(from_run is None for *_, from_run in calls)  # no --from-existing: nothing is implied
    out: str = capsys.readouterr().out
    assert out.count("downloaded") == out.count("2026-10-14T12:30:00Z") == len(calls)
    assert "raw/sm.data.1.AllData.parquet" in out


def test_fetch_db_flag_and_options(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    calls: Calls = []
    monkeypatch.setattr(bls, "fetch", fake_fetch({}, calls))
    monkeypatch.chdir(tmp_path)
    cli.app(
        ["bls", "fetch", "--db", "sm", "--db", "sm", "--cache", "c", "--out", "o"],
        result_action="return_value",
    )
    assert [(p, n, d.parent, f) for p, n, d, f in calls] == [
        ("sm", n, Path("c"), None) for n in bls.SM.defaults
    ]


def test_fetch_from_existing_passes_the_run_directory(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    calls: Calls = []
    monkeypatch.setattr(bls, "fetch", fake_fetch({}, calls))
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
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    calls: Calls = []
    monkeypatch.setattr(bls, "fetch", fake_fetch({}, calls))
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit):
        cli.app(["bls", "fetch", "ce.footnote", "--from-existing", ".cache/bls_20261014T123000Z"])
    assert calls == []
    assert not (tmp_path / ".cache").exists()
    assert "from-existing" in capsys.readouterr().err


def test_fetch_names_route_to_their_database(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    calls: Calls = []
    monkeypatch.setattr(bls, "fetch", fake_fetch({}, calls))
    monkeypatch.chdir(tmp_path)
    cli.app(
        ["bls", "fetch", "sm.data.49.VirginIslands", "ce.series", "oe.data.0.Current"],
        result_action="return_value",
    )
    assert [(p, n) for p, n, _, _ in calls] == [
        ("sm", "sm.data.49.VirginIslands"),
        ("ce", "ce.series"),
        ("oe", "oe.data.0.Current"),
    ]


def test_fetch_rejects_unknown_name(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    calls: Calls = []
    monkeypatch.setattr(bls, "fetch", fake_fetch({}, calls))
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit):
        cli.app(["bls", "fetch", "ce.series", "xx.series"])
    assert calls == []
    assert "not a BLS file" in capsys.readouterr().err
    assert not (tmp_path / ".cache").exists()  # a usage error starts no run


def test_fetch_keeps_going_and_exits_1(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    calls: Calls = []
    monkeypatch.setattr(bls, "fetch", fake_fetch({"ce.series": OSError("HTTP 404")}, calls))
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit, match=r"1 of 3 files failed: ce\.series"):
        cli.app(["bls", "fetch", "ce.footnote", "ce.series", "sm.area"])
    assert [n for _, n, _, _ in calls] == ["ce.footnote", "ce.series", "sm.area"]
    out: str = capsys.readouterr().out
    assert "ce.footnote" in out
    assert "sm.area" in out
    assert "ce.series" not in out


def test_discover_prints_each_database_and_exits_1_on_failure(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    calls: list[str] = []

    def discover(db: BlsDatabase) -> list[ListingEntry]:
        calls.append(db.prefix)
        if db.prefix == "ce":
            raise OSError("HTTP 503")
        return [ListingEntry(f"{db.prefix}.series", 1, datetime(2026, 10, 20, tzinfo=UTC), "table")]

    monkeypatch.setattr(bls, "discover", discover)
    with pytest.raises(SystemExit, match="1 of 3 listings failed: ce"):
        cli.app(["bls", "discover"])
    assert calls == ["oe", "ce", "sm"]
    out: str = capsys.readouterr().out
    assert "oe.series" in out
    assert "sm.series" in out


def test_help_renders() -> None:
    with pytest.raises(SystemExit):
        cli.app(["bls", "fetch", "--help"])
