"""``dd-clean bls describe``, ``dd-clean bls build`` and ``dd-clean fred build`` end to end over a
real seeded lake: what each prints, what it writes, and how it fails."""

import re
from collections.abc import Callable, Mapping
from pathlib import Path

import polars as pl
import pytest

from dd_clean import cli, fred
from dd_clean.bls import CES_TABLES, DIVISIONS_THROUGH, OEWS_SERIES, OEWS_TABLES, SAE_TABLES
from dd_scrape.bls import CE, OE, SM, bls_table
from duckdata import open_lake, table, tables

type Execute = Callable[[str], None]


def _workbook_years() -> list[int]:
    """The years of the all-data workbooks the seeded lake holds."""
    with open_lake() as con:
        return [
            2000 + int(n[4:6])
            for n in tables(con, "raw", "bls.oews")
            if re.fullmatch(r"oesm[0-9]{2}all", n)
        ]


def _held(name: str, *, yearly: bool = True) -> list[list[str]]:
    """What ``name`` holds as ``build`` prints it, split: ``[name, year, rows, "rows"]`` per year,
    or ``[name, rows, "rows"]`` for a whole table."""
    sql: str = (
        f"select year::varchar, count(*) from {name} group by year order by year"  # noqa: S608
        if yearly
        else f"select count(*) from {name}"  # noqa: S608
    )
    with open_lake() as con:
        held: list[tuple[object, ...]] = con.sql(sql).fetchall()
    return [[name, *map(str, key), f"{rows:,}", "rows"] for *key, rows in held]


@pytest.mark.usefixtures("read_lake")
def test_describe_prints_every_raw_table(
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
    assert logs == []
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
    area, sector = logs  # the failures: the log, and only they
    assert area.startswith("oe.area: CatalogException: ")
    assert sector.startswith("oe.sector: ValueError: ")
    assert "'extra'" in sector
    (line,) = capsys.readouterr().out.splitlines()  # the table that passed: stdout, and only it
    assert line.startswith("lake.raw.bls.oews.release ")


def test_build_writes_every_year_of_every_table_and_prints_its_rows(
    lake: Execute, logs: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    cli.app(["bls", "build"], result_action="return_value")
    assert logs == []
    oews: list[list[str]] = [line for t in OEWS_TABLES.values() for line in _held(t.name)]
    # each workbook table every year it has a workbook of (metro divisions to May 2017) ...
    assert [line[:2] for line in oews] == [
        [t.name, str(y)]
        for key, t in OEWS_TABLES.items()
        for y in _workbook_years()
        if key != "oews.metro_division" or y <= DIVISIONS_THROUGH
    ]
    # ... then the whole tables, each line the rows its table now holds
    assert [line.split() for line in capsys.readouterr().out.splitlines()] == [
        *oews,
        *(
            line
            for name in (
                OEWS_SERIES.name,
                *(t.name for t in CES_TABLES.values()),
                *(t.name for t in SAE_TABLES.values()),
            )
            for line in _held(name, yearly=False)
        ),
    ]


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


def test_build_logs_each_failed_table_once_builds_the_rest_and_exits_1(
    lake: Execute, logs: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    lake("drop table lake.raw.bls.ces.industry")
    names: list[str] = ["ces.monthly", "oews.state", "oews.series", "ces.monthly"]
    with pytest.raises(SystemExit, match=r"^2 of 3 tables failed: ces\.monthly, oews\.state$"):
        cli.app(["bls", "build", *names, "--year", "1999"])
    monthly, state = logs  # the failures: the log, and only they
    assert monthly.startswith("ces.monthly: CatalogException: ")
    assert state.startswith("oews.state: ValueError: no raw rows of 1999 to build: ")
    # the table that built, whole whatever --year: stdout, and only it
    assert [line.split() for line in capsys.readouterr().out.splitlines()] == _held(
        OEWS_SERIES.name, yearly=False
    )
    assert _held(OEWS_TABLES["oews.state"].name) == []  # refused before any year was written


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


def test_build_before_any_workbook_was_fetched_exits_1(lake: Execute, logs: list[str]) -> None:
    for year in _workbook_years():
        lake(f"drop table lake.raw.bls.oews.oesm{year % 100:02}all")
    with pytest.raises(SystemExit, match=r"^1 of 1 tables failed: oews\.national_occupation$"):
        cli.app(["bls", "build", "oews.national_occupation"])
    (failure,) = logs
    assert failure.startswith("oews.national_occupation: ValueError: nothing to build: ")


def test_fred_build_writes_the_observations_then_the_meta_and_prints_their_rows(
    lake: Execute, logs: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    cli.app(["fred", "build"], result_action="return_value")
    assert logs == []
    # a line per table, observations first, the rows each now holds: one per value version
    # seeded (conftest.RAW_FRED, two of PAYEMS' collapsing), then one per series
    out: list[list[str]] = [line.split() for line in capsys.readouterr().out.splitlines()]
    assert (
        out
        == [*_held(fred.OBSERVATIONS.name, yearly=False), *_held(fred.META.name, yearly=False)]
        == [[fred.OBSERVATIONS.name, "16", "rows"], [fred.META.name, "8", "rows"]]
    )


def test_fred_build_without_a_series_in_the_catalog_writes_the_observations_and_exits_1(
    lake: Execute, logs: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    release_series: str = table("raw", "fred.catalog", "release_series")
    lake(f"delete from {release_series} where id = 'ICSA'")  # noqa: S608
    with pytest.raises(SystemExit, match=r"^1 of 2 tables failed: series\.meta$"):
        cli.app(["fred", "build"])
    (failure,) = logs
    assert failure.startswith(
        "series.meta: AssertionError: lake.data.fred.series.meta failed check catalog_found: "
    )
    assert "dd-scrape fred catalog fetch" in failure
    out: list[list[str]] = [line.split() for line in capsys.readouterr().out.splitlines()]
    assert out == [[fred.OBSERVATIONS.name, "16", "rows"]]
    assert _held(fred.META.name, yearly=False) == [[fred.META.name, "0", "rows"]]


def test_fred_build_on_a_broken_raw_logs_the_check_keeps_the_table_and_exits_1(
    lake: Execute, logs: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    obs: str = table("raw", "fred.series", "observations")
    lake(f"update {obs} set value = '1,234.5' where series_id = 'PAYEMS'")  # noqa: S608
    with pytest.raises(SystemExit, match=r"^1 of 1 tables failed: series\.observations$"):
        cli.app(["fred", "build", "series.observations"])
    (failure,) = logs
    assert failure.startswith(
        "series.observations: AssertionError: lake.data.fred.series.observations failed check "
        "values_numeric: "
    )
    assert capsys.readouterr().out == ""
    assert _held(fred.OBSERVATIONS.name, yearly=False) == [
        [fred.OBSERVATIONS.name, "0", "rows"]
    ]  # refused before any write


def test_without_a_lake_it_exits(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit, match=r"^cannot open the lake ducklake:postgres:"):
        cli.app(["bls", "build"])
