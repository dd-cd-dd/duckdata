"""The cyclopts wiring of ``dd-clean bls describe`` and ``dd-clean bls build`` over a real seeded
lake."""

import re
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Final

import polars as pl
import pytest

from dd_clean import cli
from dd_clean.bls import (
    CES_TABLES,
    DIVISIONS_THROUGH,
    OEWS_SERIES,
    OEWS_TABLES,
    SAE_TABLES,
    collect,
    scan,
)
from dd_scrape.bls import CE, OE, SM, bls_table
from duckdata import open_lake, tables

type Execute = Callable[[str], None]

SAE_ROWS: Final = ("28", "2", "14", "1", "13", "1", "13", "1", "4")
"""The rows of each seeded SAE table, in ``SAE_TABLES`` order."""
WORKBOOK: Final = re.compile(r"oesm[0-9]{2}all")
"""The name of a yearly all-data workbook's table in ``lake.raw.bls.oews``."""


def test_describe_prints_every_raw_oews_table(
    lake: Execute,
    raw: Mapping[str, pl.DataFrame],
    logs: list[str],
    capsys: pytest.CaptureFixture[str],
) -> None:
    cli.app(["bls", "describe"], result_action="return_value")
    out: list[str] = capsys.readouterr().out.splitlines()
    assert [line.split()[:3] for line in out] == [
        [bls_table(name), f"{len(raw[name]):,}", "rows"]
        for name in (*OE.defaults, *CE.defaults, *SM.defaults)
    ]
    assert logs == []  # nothing failed: every line is a result, on stdout
    assert out[-1].endswith(
        "series_id String, year Int16, period String, value Float64, footnote_codes String, "
        "dd_effective_date Date, "
        "dd_as_at_date Datetime(time_unit='us', time_zone='UTC'), "
        "dd_sourced_at Datetime(time_unit='us', time_zone='UTC')"
    )


def test_describe_runs_each_table_once_keeps_going_and_exits_1(
    lake: Execute, logs: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    lake("drop table lake.raw.bls.oews.area")
    lake(
        "create or replace table lake.raw.bls.oews.sector as "
        "select *, 1 as extra from lake.raw.bls.oews.sector"
    )
    with pytest.raises(SystemExit, match=r"^2 of 3 tables failed: oe\.area, oe\.sector$"):
        cli.app(["bls", "describe", "oe.area", "oe.sector", "oe.release", "oe.area"])
    assert len(logs) == 2  # the failures: the log, and only they
    assert logs[0].startswith("oe.area: CatalogException: ")
    assert logs[1].startswith("oe.sector: ValueError: ")
    assert "'extra'" in logs[1]
    (line,) = capsys.readouterr().out.splitlines()  # the table that passed: stdout, and only it
    assert line.startswith("lake.raw.bls.oews.release ")


def _workbook_years() -> list[int]:
    """The years of the all-data workbooks the seeded lake holds."""
    with open_lake() as con:
        return [2000 + int(n[4:6]) for n in tables(con, "raw", "bls.oews") if WORKBOOK.fullmatch(n)]


def _held(name: str) -> list[list[str]]:
    """``[name, year, rows]`` per year ``name`` holds, as ``build`` prints them, split."""
    with open_lake() as con:
        return [
            [name, str(year), f"{rows:,}", "rows"]
            for year, rows in con.sql(
                f"select year, count(*) from {name} group by year order by year"  # noqa: S608
            ).fetchall()
        ]


def test_build_writes_every_year_of_every_table_and_prints_its_rows(
    lake: Execute, logs: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    cli.app(["bls", "build"], result_action="return_value")
    assert logs == []
    out: list[list[str]] = [line.split() for line in capsys.readouterr().out.splitlines()]
    years: list[int] = _workbook_years()
    oews: list[list[str]] = [line for t in OEWS_TABLES.values() for line in _held(t.name)]
    with open_lake() as con:
        series: int = len(pl.DataFrame(con.table(OEWS_SERIES.name)))
    # the seven workbook tables year by year, each year it has a workbook of; series whole; CES
    assert out[: len(oews)] == oews
    assert [line[:2] for line in oews] == [
        [t.name, str(y)]
        for key, t in OEWS_TABLES.items()
        for y in years
        if key != "oews.metro_division" or y <= DIVISIONS_THROUGH
    ]
    assert out[len(oews)] == [OEWS_SERIES.name, f"{series:,}", "rows"]
    assert series > 0
    assert [line[:2] for line in out[len(oews) + 1 :]] == [
        ["lake.data.bls.ces.monthly", "2025"],
        ["lake.data.bls.ces.monthly", "2026"],
        ["lake.data.bls.ces.annual", "2025"],
        *([t.name, rows] for t, rows in zip(SAE_TABLES.values(), SAE_ROWS, strict=True)),
    ]
    with open_lake() as con:
        assert [len(collect(scan(con, *t))) for t in CES_TABLES.values()] == [6, 2]


def test_build_writes_only_the_years_asked_and_rewrites_them_in_place(
    lake: Execute, logs: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    first, *_, last = _workbook_years()
    argv: list[str] = ["bls", "build", "oews.state", "oews.metro_division", "oews.series"]
    cli.app([*argv, "--year", str(last), "--year", str(first)], result_action="return_value")
    once: list[list[str]] = [line.split() for line in capsys.readouterr().out.splitlines()]
    cli.app([*argv, "--year", str(last)], result_action="return_value")  # again: one year
    again: list[list[str]] = [line.split() for line in capsys.readouterr().out.splitlines()]
    assert logs == []
    state: str = OEWS_TABLES["oews.state"].name
    division: str = OEWS_TABLES["oews.metro_division"].name
    assert [line[:2] for line in once] == [
        [state, str(first)],
        [state, str(last)],
        [division, str(first)],  # the last year is after May 2017: skipped, not failed
        [OEWS_SERIES.name, once[-1][1]],  # whole, whatever the years
    ]
    assert [line[:2] for line in again] == [[state, str(last)], [OEWS_SERIES.name, once[-1][1]]]
    assert again[0] == once[1]  # rebuilding a year replaces it: the same rows, not twice as many
    assert _held(state) == once[:2]
    assert _held(division) == once[2:3]


def test_build_refuses_a_year_the_lake_holds_no_workbook_of(
    lake: Execute, logs: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit, match=r"^1 of 2 tables failed: oews\.state$"):
        cli.app(["bls", "build", "oews.state", "ces.annual", "--year", "1999"])
    (failure,) = logs
    assert failure.startswith("oews.state: ValueError: no raw rows of 1999 to build: ")
    assert [line.split()[0] for line in capsys.readouterr().out.splitlines()] == [
        "lake.data.bls.ces.annual"  # a whole table ignores --year
    ]
    assert _held(OEWS_TABLES["oews.state"].name) == []


def test_build_runs_each_table_once_keeps_going_and_exits_1(
    lake: Execute, logs: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    lake("drop table lake.raw.bls.ces.industry")
    with pytest.raises(SystemExit, match=r"^1 of 2 tables failed: ces\.monthly$"):
        cli.app(["bls", "build", "ces.monthly", "oews.national_occupation", "ces.monthly"])
    (failure,) = logs  # the failure: the log, and only it
    assert failure.startswith("ces.monthly: CatalogException: ")
    out: list[str] = capsys.readouterr().out.splitlines()  # the table that built: only it
    assert [line.split()[:2] for line in out] == [
        ["lake.data.bls.oews.national_occupation", str(year)] for year in _workbook_years()
    ]


def test_build_logs_a_failed_year_builds_the_others_and_exits_1(
    lake: Execute, logs: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    years: list[int] = _workbook_years()
    bad: int = years[1]
    lake(f"update lake.raw.bls.oews.oesm{bad % 100:02}all set area = 'XX' where area_type = '2'")  # noqa: S608
    with pytest.raises(SystemExit, match=r"^1 of 1 tables failed: oews\.state$"):
        cli.app(["bls", "build", "oews.state"])
    year, table = logs  # the year that failed, then its table: the log, and only they
    assert year.startswith(
        f"oews.state {bad}: AssertionError: lake.data.bls.oews.state failed check labels_found: "
    )
    assert table == f"oews.state: ValueError: 1 of {len(years)} years failed: {bad}"
    others: list[str] = [str(y) for y in years if y != bad]
    assert [line.split()[1] for line in capsys.readouterr().out.splitlines()] == others
    assert [line[1] for line in _held(OEWS_TABLES["oews.state"].name)] == others  # wrote nothing


def test_build_of_series_without_its_raw_table_exits_1(lake: Execute, logs: list[str]) -> None:
    lake("drop table lake.raw.bls.oews.data_1_alldata")
    with pytest.raises(SystemExit, match=r"^1 of 1 tables failed: oews\.series$"):
        cli.app(["bls", "build", "oews.series"])
    (failure,) = logs
    assert failure.startswith("oews.series: CatalogException: ")


def test_build_before_any_workbook_was_fetched_exits_1(lake: Execute, logs: list[str]) -> None:
    for year in _workbook_years():
        lake(f"drop table lake.raw.bls.oews.oesm{year % 100:02}all")
    with pytest.raises(SystemExit, match=r"^1 of 1 tables failed: oews\.national_occupation$"):
        cli.app(["bls", "build", "oews.national_occupation"])
    (failure,) = logs
    assert failure.startswith("oews.national_occupation: ValueError: nothing to build: ")


@pytest.mark.parametrize("command", ["describe", "build"])
def test_without_a_lake_it_exits(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, command: str
) -> None:
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit, match=r"^cannot open the lake ducklake:sqlite:"):
        cli.app(["bls", command])


@pytest.mark.parametrize(
    "argv",
    [
        ["describe", "oe.data.0.Current"],
        ["build", "oews.county"],
        ["build", "oews.geo"],  # V7's, dropped by V10
        ["build", "oews.state", "--year", "May"],
    ],
)
def test_an_unknown_name_is_a_usage_error(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, argv: list[str]
) -> None:
    monkeypatch.chdir(tmp_path)  # no lake: the name is refused before one is opened
    with pytest.raises(SystemExit) as e:
        cli.app(["bls", *argv])
    assert e.value.code == 2
