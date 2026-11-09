"""The cyclopts wiring of ``dd-clean bls describe`` and ``dd-clean bls build`` over a real seeded
lake."""

from collections.abc import Callable, Mapping
from pathlib import Path

import polars as pl
import pytest

from dd_clean import cli
from dd_clean.bls import OEWS_TABLES, collect, scan_data
from dd_scrape.bls import OE, bls_table
from duckdata import open_lake

type Execute = Callable[[str], None]


def test_describe_logs_every_raw_oews_table(
    lake: Execute, raw: Mapping[str, pl.DataFrame], logs: list[str]
) -> None:
    cli.app(["bls", "describe"], result_action="return_value")
    assert [line.split()[:3] for line in logs] == [
        [bls_table(name), f"{len(raw[name]):,}", "rows"] for name in OE.defaults
    ]
    assert logs[-1].endswith(
        "series_id String, year Int16, period String, value Float64, footnote_codes String, "
        "dd_extracted_at Datetime(time_unit='us', time_zone='UTC'), "
        "dd_src_modified_at Datetime(time_unit='us', time_zone='UTC')"
    )


def test_describe_runs_each_table_once_keeps_going_and_exits_1(
    lake: Execute, logs: list[str]
) -> None:
    lake("drop table lake.bls.raw.oe_area")
    lake(
        "create or replace table lake.bls.raw.oe_sector as "
        "select *, 1 as extra from lake.bls.raw.oe_sector"
    )
    with pytest.raises(SystemExit, match=r"^2 of 3 tables failed: oe\.area, oe\.sector$"):
        cli.app(["bls", "describe", "oe.area", "oe.sector", "oe.release", "oe.area"])
    assert len(logs) == 3
    assert logs[0].startswith("oe.area: CatalogException: ")
    assert logs[1].startswith("oe.sector: ValueError: ")
    assert "'extra'" in logs[1]
    assert logs[2].startswith("lake.bls.raw.oe_release ")


def test_build_writes_both_tables_and_logs_their_rows(lake: Execute, logs: list[str]) -> None:
    cli.app(["bls", "build"], result_action="return_value")
    assert [line.split() for line in logs] == [
        ["lake.bls.data.oews_national", "2025", "3", "rows"],
        ["lake.bls.data.oews_geo", "2025", "metro", "1", "rows"],
        ["lake.bls.data.oews_geo", "2025", "national", "2", "rows"],
        ["lake.bls.data.oews_geo", "2025", "nonmetro", "1", "rows"],
        ["lake.bls.data.oews_geo", "2025", "state", "3", "rows"],
    ]
    with open_lake() as con:
        assert [len(collect(scan_data(con, t))) for t in OEWS_TABLES] == [3, 7]


def test_build_runs_each_table_once_keeps_going_and_exits_1(lake: Execute, logs: list[str]) -> None:
    lake("drop table lake.bls.raw.oe_area")
    with pytest.raises(SystemExit, match=r"^1 of 2 tables failed: oews_geo$"):
        cli.app(["bls", "build", "oews_geo", "oews_national", "oews_geo"])
    assert len(logs) == 2
    assert logs[0].startswith("oews_geo: CatalogException: ")
    assert logs[1].startswith("lake.bls.data.oews_national 2025 ")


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
