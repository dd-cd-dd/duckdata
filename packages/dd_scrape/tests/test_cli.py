"""The cyclopts wiring: routing names to databases, defaults, keep-going failure handling, exit status."""

from datetime import UTC, datetime
from pathlib import Path

import pytest

from dd_scrape import bls, cli
from dd_scrape.bls import Database, FetchResult, ListingEntry


def fake_fetch(errors: dict[str, Exception], calls: list[tuple[str, str, Path, bool]]) -> object:
    def fetch(db: Database, name: str, *, cache: Path, out: Path, force: bool) -> FetchResult:
        calls.append((db.prefix, name, cache, force))
        if name in errors:
            raise errors[name]
        return FetchResult(name, "downloaded", 10, 5, out / f"{name}.parquet")

    return fetch


def test_fetch_defaults_cover_every_database_in_order(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    calls: list[tuple[str, str, Path, bool]] = []
    monkeypatch.setattr(bls, "fetch", fake_fetch({}, calls))
    cli.app(["bls", "fetch"], result_action="return_value")
    assert [(p, n) for p, n, _, _ in calls] == [
        *(("oe", n) for n in bls.OE.defaults),
        *(("ce", n) for n in bls.CE.defaults),
        *(("sm", n) for n in bls.SM.defaults),
    ]
    assert {c for _, _, c, _ in calls} == {Path(".cache/bls/oe"), Path(".cache/bls/ce"), Path(".cache/bls/sm")}
    assert not any(force for *_, force in calls)
    out: str = capsys.readouterr().out
    assert out.count("downloaded") == len(calls)
    assert "raw/sm.data.1.AllData.parquet" in out


def test_fetch_db_flag_and_options(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[str, str, Path, bool]] = []
    monkeypatch.setattr(bls, "fetch", fake_fetch({}, calls))
    cli.app(
        ["bls", "fetch", "--db", "sm", "--db", "sm", "--cache", "c", "--out", "o", "--force"],
        result_action="return_value",
    )
    assert calls == [("sm", n, Path("c/sm"), True) for n in bls.SM.defaults]


def test_fetch_names_route_to_their_database(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[str, str, Path, bool]] = []
    monkeypatch.setattr(bls, "fetch", fake_fetch({}, calls))
    cli.app(
        ["bls", "fetch", "sm.data.49.VirginIslands", "ce.series", "oe.data.0.Current"], result_action="return_value"
    )
    assert [(p, n) for p, n, _, _ in calls] == [
        ("sm", "sm.data.49.VirginIslands"),
        ("ce", "ce.series"),
        ("oe", "oe.data.0.Current"),
    ]


def test_fetch_rejects_unknown_name(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    calls: list[tuple[str, str, Path, bool]] = []
    monkeypatch.setattr(bls, "fetch", fake_fetch({}, calls))
    with pytest.raises(SystemExit):
        cli.app(["bls", "fetch", "ce.series", "xx.series"])
    assert calls == []
    assert "not a BLS file" in capsys.readouterr().err


def test_fetch_keeps_going_and_exits_1(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    calls: list[tuple[str, str, Path, bool]] = []
    monkeypatch.setattr(bls, "fetch", fake_fetch({"ce.series": OSError("HTTP 404")}, calls))
    with pytest.raises(SystemExit, match=r"1 of 3 files failed: ce\.series"):
        cli.app(["bls", "fetch", "ce.footnote", "ce.series", "sm.area"])
    assert [n for _, n, _, _ in calls] == ["ce.footnote", "ce.series", "sm.area"]
    out: str = capsys.readouterr().out
    assert "ce.footnote" in out and "sm.area" in out and "ce.series" not in out


def test_discover_prints_each_database_and_exits_1_on_failure(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    calls: list[str] = []

    def discover(db: Database) -> list[ListingEntry]:
        calls.append(db.prefix)
        if db.prefix == "ce":
            raise OSError("HTTP 503")
        return [ListingEntry(f"{db.prefix}.series", 1, datetime(2026, 10, 20, tzinfo=UTC), "table")]

    monkeypatch.setattr(bls, "discover", discover)
    with pytest.raises(SystemExit, match="1 of 3 listings failed: ce"):
        cli.app(["bls", "discover"])
    assert calls == ["oe", "ce", "sm"]
    out: str = capsys.readouterr().out
    assert "oe.series" in out and "sm.series" in out


def test_help_renders() -> None:
    with pytest.raises(SystemExit):
        cli.app(["bls", "fetch", "--help"])
