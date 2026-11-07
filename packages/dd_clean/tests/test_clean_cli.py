"""The cyclopts wiring of ``dd-clean bls describe`` and ``dd-clean bls build`` over a real seeded
lake."""

from collections.abc import Callable, Mapping
from pathlib import Path

import polars as pl
import pytest

from dd_clean import cli
from dd_clean.bls import OEWS_TABLES, collect, open_lake, scan_data
from dd_scrape.bls import OE, bls_table

type Execute = Callable[[str], None]


def test_describe_logs_every_raw_oews_table(
    seeded: Mapping[str, pl.DataFrame], logs: list[str]
) -> None:
    cli.app(["bls", "describe"], result_action="return_value")
    assert [line.split()[:3] for line in logs] == [
        [bls_table(name), f"{len(seeded[name]):,}", "rows"] for name in OE.defaults
    ]
    assert logs[-1].endswith(
        "series_id String, year Int16, period String, value Float64, footnote_codes String, "
        "dd_extracted_at Datetime(time_unit='us', time_zone='UTC'), "
        "dd_src_modified_at Datetime(time_unit='us', time_zone='UTC')"
    )


def test_describe_named_tables_once_each(
    seeded: Mapping[str, pl.DataFrame], logs: list[str]
) -> None:
    cli.app(
        ["bls", "describe", "oe.industry", "oe.series", "oe.industry"],
        result_action="return_value",
    )
    assert [line.split()[:2] for line in logs] == [
        ["lake.bls.raw.oe_industry", "3"],
        ["lake.bls.raw.oe_series", "47"],
    ]


def test_describe_keeps_going_and_exits_1(
    seeded: Mapping[str, pl.DataFrame], lake: Execute, logs: list[str]
) -> None:
    lake("drop table lake.bls.raw.oe_area")
    lake(
        "create or replace table lake.bls.raw.oe_sector as "
        "select *, 1 as extra from lake.bls.raw.oe_sector"
    )
    with pytest.raises(SystemExit, match=r"^2 of 3 tables failed: oe\.area, oe\.sector$"):
        cli.app(["bls", "describe", "oe.area", "oe.sector", "oe.release"])
    assert len(logs) == 3
    assert logs[0].startswith("oe.area: CatalogException(")
    assert logs[1].startswith("oe.sector: ValueError(")
    assert "unexpected: extra" in logs[1]
    assert logs[2].startswith("lake.bls.raw.oe_release ")


def test_describe_without_a_lake_exits(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit, match=r"^cannot open the lake ducklake:sqlite:"):
        cli.app(["bls", "describe"])


def test_describe_rejects_an_unknown_file(seeded: Mapping[str, pl.DataFrame]) -> None:
    with pytest.raises(SystemExit):
        cli.app(["bls", "describe", "oe.data.0.Current"])


def test_help_says_it_keeps_going_and_exits_1(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit):
        cli.app(["bls", "describe", "--help"])
    assert "exit status is 1" in " ".join(capsys.readouterr().out.split())


def test_build_writes_both_tables_and_logs_their_rows(
    seeded: Mapping[str, pl.DataFrame], logs: list[str]
) -> None:
    cli.app(["bls", "build"], result_action="return_value")
    assert [line.split() for line in logs] == [
        ["lake.bls.data.oews_national", "3", "rows"],
        ["lake.bls.data.oews_geo", "8", "rows"],
        ["lake.bls.data.oews_geo", "2025", "metro", "1", "rows"],
        ["lake.bls.data.oews_geo", "2025", "national", "2", "rows"],
        ["lake.bls.data.oews_geo", "2025", "nonmetro", "2", "rows"],
        ["lake.bls.data.oews_geo", "2025", "state", "3", "rows"],
    ]
    with open_lake() as con:
        assert [len(collect(scan_data(con, t))) for t in OEWS_TABLES] == [3, 8]


def test_build_named_tables_once_each(seeded: Mapping[str, pl.DataFrame], logs: list[str]) -> None:
    cli.app(["bls", "build", "oews_geo", "oews_geo"], result_action="return_value")
    assert [line.split()[:3] for line in logs] == [
        ["lake.bls.data.oews_geo", "8", "rows"],
        *(
            ["lake.bls.data.oews_geo", "2025", geo_type]
            for geo_type in ("metro", "national", "nonmetro", "state")
        ),
    ]


def test_build_keeps_going_and_exits_1(
    seeded: Mapping[str, pl.DataFrame], lake: Execute, logs: list[str]
) -> None:
    lake("drop table lake.bls.raw.oe_area")
    with pytest.raises(SystemExit, match=r"^1 of 2 tables failed: oews_geo$"):
        cli.app(["bls", "build", "oews_geo", "oews_national"])
    assert len(logs) == 2
    assert logs[0].startswith("oews_geo: CatalogException(")
    assert logs[1].startswith("lake.bls.data.oews_national ")


def test_build_without_a_lake_exits(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit, match=r"^cannot open the lake ducklake:sqlite:"):
        cli.app(["bls", "build"])


def test_build_rejects_an_unknown_table(seeded: Mapping[str, pl.DataFrame]) -> None:
    with pytest.raises(SystemExit):
        cli.app(["bls", "build", "oews_county"])
