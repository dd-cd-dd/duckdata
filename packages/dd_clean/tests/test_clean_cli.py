"""The cyclopts wiring of ``dd-clean bls describe`` and ``dd-clean bls build`` over a real seeded
lake."""

from collections.abc import Callable, Mapping
from pathlib import Path

import polars as pl
import pytest

from dd_clean import cli
from dd_clean.bls import CES_TABLES, OEWS_TABLES, collect, scan
from dd_scrape.bls import CE, OE, bls_table
from duckdata import open_lake

type Execute = Callable[[str], None]


def test_describe_prints_every_raw_oews_and_ces_table(
    lake: Execute,
    raw: Mapping[str, pl.DataFrame],
    logs: list[str],
    capsys: pytest.CaptureFixture[str],
) -> None:
    cli.app(["bls", "describe"], result_action="return_value")
    out: list[str] = capsys.readouterr().out.splitlines()
    assert [line.split()[:3] for line in out] == [
        [bls_table(name), f"{len(raw[name]):,}", "rows"] for name in (*OE.defaults, *CE.defaults)
    ]
    assert logs == []  # nothing failed: every line is a result, on stdout
    assert out[-1].endswith(
        "series_id String, year Int16, period String, value Float64, footnote_codes String, "
        "dd_extracted_at Datetime(time_unit='us', time_zone='UTC'), "
        "dd_src_modified_at Datetime(time_unit='us', time_zone='UTC')"
    )


def test_describe_runs_each_table_once_keeps_going_and_exits_1(
    lake: Execute, logs: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    lake("drop table lake.bls.raw.oe_area")
    lake(
        "create or replace table lake.bls.raw.oe_sector as "
        "select *, 1 as extra from lake.bls.raw.oe_sector"
    )
    with pytest.raises(SystemExit, match=r"^2 of 3 tables failed: oe\.area, oe\.sector$"):
        cli.app(["bls", "describe", "oe.area", "oe.sector", "oe.release", "oe.area"])
    assert len(logs) == 2  # the failures: the log, and only they
    assert logs[0].startswith("oe.area: CatalogException: ")
    assert logs[1].startswith("oe.sector: ValueError: ")
    assert "'extra'" in logs[1]
    (line,) = capsys.readouterr().out.splitlines()  # the table that passed: stdout, and only it
    assert line.startswith("lake.bls.raw.oe_release ")


def test_build_writes_every_table_and_prints_their_rows(
    lake: Execute, logs: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    cli.app(["bls", "build"], result_action="return_value")
    assert logs == []
    assert [line.split() for line in capsys.readouterr().out.splitlines()] == [
        ["lake.bls.data.oews_national", "2025", "3", "rows"],
        ["lake.bls.data.oews_geo", "2025", "metro", "1", "rows"],
        ["lake.bls.data.oews_geo", "2025", "national", "2", "rows"],
        ["lake.bls.data.oews_geo", "2025", "nonmetro", "1", "rows"],
        ["lake.bls.data.oews_geo", "2025", "state", "3", "rows"],
        ["lake.bls.data.ces_monthly", "2025", "1", "rows"],
        ["lake.bls.data.ces_monthly", "2026", "5", "rows"],
        ["lake.bls.data.ces_annual", "2025", "2", "rows"],
    ]
    with open_lake() as con:
        assert [len(collect(scan(con, *t))) for t in OEWS_TABLES.values()] == [3, 7]
        assert [len(collect(scan(con, *t))) for t in CES_TABLES.values()] == [6, 2]


def test_build_runs_each_table_once_keeps_going_and_exits_1(
    lake: Execute, logs: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    lake("drop table lake.bls.raw.oe_area")
    with pytest.raises(SystemExit, match=r"^1 of 2 tables failed: oews_geo$"):
        cli.app(["bls", "build", "oews_geo", "oews_national", "oews_geo"])
    (failure,) = logs  # the failure: the log, and only it
    assert failure.startswith("oews_geo: CatalogException: ")
    (line,) = capsys.readouterr().out.splitlines()  # the table that built: stdout, and only it
    assert line.startswith("lake.bls.data.oews_national 2025 ")


def test_build_logs_a_failed_check_and_exits_1(lake: Execute, logs: list[str]) -> None:
    lake("delete from lake.bls.raw.oe_occupation where occupation_code = '151254'")
    with pytest.raises(SystemExit, match=r"^1 of 1 tables failed: oews_geo$"):
        cli.app(["bls", "build", "oews_geo"])
    (failure,) = logs
    assert failure.startswith(
        "oews_geo: AssertionError: lake.bls.data.oews_geo failed check labels_found: "
    )
    assert '"occupation_code":"151254","occupation_name":null' in failure


@pytest.mark.parametrize("command", ["describe", "build"])
def test_without_a_lake_it_exits(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, command: str
) -> None:
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit, match=r"^cannot open the lake ducklake:sqlite:"):
        cli.app(["bls", command])


@pytest.mark.parametrize("argv", [["describe", "oe.data.0.Current"], ["build", "oews_county"]])
def test_an_unknown_name_is_a_usage_error(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, argv: list[str]
) -> None:
    monkeypatch.chdir(tmp_path)  # no lake: the name is refused before one is opened
    with pytest.raises(SystemExit) as e:
        cli.app(["bls", *argv])
    assert e.value.code == 2
