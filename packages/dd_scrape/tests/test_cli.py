"""Offline tests for the CLI's failure handling: listing and fetch failures, host-level refusals, ``inspect``."""

from collections.abc import Iterator, Sequence
from datetime import UTC, datetime
from pathlib import Path

import pytest

from dd_scrape import cli
from dd_scrape.bls import Database, FetchResult, ListingEntry, PermanentError, TransientError
from dd_scrape.ces import CE


def fake_discover(errors: dict[str, Exception], calls: list[str]) -> object:
    def discover(db: Database[str, str]) -> list[ListingEntry]:
        calls.append(db.prefix)
        if db.prefix in errors:
            raise errors[db.prefix]
        return [ListingEntry(f"{db.prefix}.series", 1, datetime(2026, 10, 20, tzinfo=UTC), "table")]

    return discover


def fake_fetch(errors: dict[str, Exception], calls: list[str]) -> object:
    def fetch(
        db: Database[str, str], names: Sequence[str], *, cache: Path, out: Path, force: bool
    ) -> Iterator[FetchResult[str]]:
        for name in names:
            calls.append(name)
            if name in errors:
                raise errors[name]
            yield FetchResult(name, "downloaded", 1, 1, out / f"{name}.parquet")

    return fetch


def test_ces_discover_keeps_going_after_one_failure(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    calls: list[str] = []
    monkeypatch.setattr(cli, "discover", fake_discover({"ce": PermanentError("HTTP 404", status=404)}, calls))
    with pytest.raises(SystemExit, match="1 of 2 listings failed: ce"):
        cli.app(["ces", "discover"])
    out, err = capsys.readouterr()
    assert calls == ["ce", "sm"]
    assert "sm.series" in out
    assert "ce" in err and "FAILED        PermanentError: HTTP 404" in err


@pytest.mark.parametrize(
    "error", [PermanentError("HTTP 403", status=403), TransientError("HTTP 429", status=429)], ids=["403", "429"]
)
def test_ces_discover_stops_on_host_refusal(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], error: Exception
) -> None:
    calls: list[str] = []
    monkeypatch.setattr(cli, "discover", fake_discover({"ce": error}, calls))
    with pytest.raises(SystemExit, match=r"stopped: .* 1 remaining request\(s\) not sent: sm listing"):
        cli.app(["ces", "discover"])
    assert calls == ["ce"]  # the sm listing would be refused too: never requested
    assert "name" in capsys.readouterr().out  # the (empty) table still prints


def test_ces_discover_rejects_empty_db() -> None:
    with pytest.raises(SystemExit) as e:
        cli.app(["ces", "discover", "--empty-db"])
    assert e.value.code != 0


def test_print_listing_empty(capsys: pytest.CaptureFixture[str]) -> None:
    cli._print_listing([])
    out: str = capsys.readouterr().out
    assert all(c in out for c in ("name", "size", "modified", "kind"))


def test_ces_fetch_keeps_going_after_one_failure(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    calls: list[str] = []
    monkeypatch.setattr(cli, "fetch", fake_fetch({"ce.datatype": PermanentError("HTTP 404", status=404)}, calls))
    with pytest.raises(SystemExit, match=r"1 of 3 files failed: ce\.datatype"):
        cli.app(["ces", "fetch", "ce.datatype", "ce.footnote", "sm.area", "--out", str(tmp_path)])
    assert calls == ["ce.datatype", "ce.footnote", "sm.area"]


@pytest.mark.parametrize(
    ("error", "hint"),
    [
        (PermanentError("HTTP 403", status=403), "Check DD_SCRAPE_CONTACT"),
        (TransientError("HTTP 503", status=503), "Wait"),
    ],
    ids=["403", "503"],
)
def test_ces_fetch_stops_on_host_refusal_across_databases(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, error: Exception, hint: str
) -> None:
    calls: list[str] = []
    monkeypatch.setattr(cli, "fetch", fake_fetch({"ce.datatype": error}, calls))
    with pytest.raises(SystemExit, match=rf"2 remaining request\(s\) not sent: ce.footnote, sm.area. {hint}"):
        cli.app(["ces", "fetch", "ce.datatype", "ce.footnote", "sm.area", "--out", str(tmp_path)])
    assert calls == ["ce.datatype"]


@pytest.mark.parametrize(
    ("argv", "accepted"),
    [
        (
            ["ces", "fetch", "ce.series", "sm.data.49.VirginIslands", "ce.data.Goog"],
            ["ce.series", "ce.data.Goog", "sm.data.49.VirginIslands"],
        ),
        (["ces", "fetch", "sm.data.99.Atlantis"], ["sm.data.99.Atlantis"]),  # pattern only: a 404 at fetch time
        (["oews", "fetch", "oe.data.0.Current", "oe.release"], ["oe.data.0.Current", "oe.release"]),
        (["fetch", "oe.data.0.Current"], ["oe.data.0.Current"]),
    ],
)
def test_fetch_accepts_fixed_tables_and_data_files(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, argv: list[str], accepted: list[str]
) -> None:
    calls: list[str] = []
    monkeypatch.setattr(cli, "fetch", fake_fetch({}, calls))
    with pytest.raises(SystemExit) as e:  # cyclopts exits 0 once the command returns
        cli.app([*argv, "--out", str(tmp_path)])
    assert e.value.code == 0
    assert calls == accepted  # ce files first, then sm, in the order given


@pytest.mark.parametrize(
    "argv",
    [
        ["ces", "fetch", "oe.series"],  # another database's fixed table
        ["ces", "fetch", "oe.data.1.AllData"],  # another database's data file
        ["ces", "fetch", "ce.data."],  # the pattern needs a name after the prefix
        ["ces", "fetch", "ce.series", "ce.data.0/../x"],
        ["oews", "fetch", "ce.series"],
        ["oews", "fetch", "oe.data.0.Current", "sm.data.1.AllData"],
        ["fetch", "oe.dat.1.AllData"],  # a typo in the fixed part is caught; one in the rest would 404
    ],
)
def test_fetch_rejects_unknown_names(monkeypatch: pytest.MonkeyPatch, argv: list[str]) -> None:
    calls: list[str] = []
    monkeypatch.setattr(cli, "fetch", fake_fetch({}, calls))
    with pytest.raises(SystemExit) as e:
        cli.app(argv)
    assert e.value.code == 2  # a usage error, before anything is fetched
    assert calls == []


def test_inspect_slices_by_layout(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    cli._inspect(CE, " CEU05000000RR ", tmp_path)  # nothing fetched: just the decoded parts
    out: str = capsys.readouterr().out
    assert all(code in out for code in ("survey", "CE", "05000000", "RR"))
