"""Reading the lake: lazy DuckDB frames with verified schemas, the UTC session, ``collect``."""

import time
from collections.abc import Callable, Mapping

import duckdb
import narwhals as nw
import polars as pl
import pytest
from polars.testing import assert_frame_equal

from dd_clean.bls import OEWS_FILES, collect, scan
from dd_scrape.bls import OE
from duckdata import open_lake

type Execute = Callable[[str], None]


def test_scan_reads_every_default_file_lazily(
    lake: Execute, raw: Mapping[str, pl.DataFrame]
) -> None:
    assert list(OEWS_FILES) == list(OE.defaults)
    with open_lake() as con:
        for name, table in OEWS_FILES.items():
            lf = scan(con, *table)
            assert isinstance(lf.to_native(), duckdb.DuckDBPyRelation)
            assert_frame_equal(collect(lf), raw[name])
        with pytest.raises(ModuleNotFoundError, match="pyarrow"):  # why collect exists
            scan(con, *OEWS_FILES["oe.area"]).collect()


def test_lineage_reads_as_utc_whatever_the_machine_time_zone(
    lake: Execute, monkeypatch: pytest.MonkeyPatch
) -> None:
    try:
        with monkeypatch.context() as m:
            m.setenv("TZ", "America/New_York")
            time.tzset()
            with duckdb.connect() as con:  # a plain session reports the machine's zone...
                match con.sql("select current_setting('TimeZone')").fetchall():
                    case [(zone,)]:
                        assert zone == "America/New_York"
                    case other:
                        pytest.fail(f"no time zone setting: {other}")
            with open_lake() as con:  # ...open_lake's is pinned to UTC, so the schema still matches
                assert (
                    scan(con, *OEWS_FILES["oe.series"]).collect_schema()
                    == OEWS_FILES["oe.series"].schema
                )
    finally:  # TZ is restored by now, but the C library keeps its zone until told to reread it
        time.tzset()


def test_collect_keeps_the_promised_dtype_of_an_integer_sum(lake: Execute) -> None:
    with open_lake() as con:  # HUGEINT crosses Arrow as decimal128(38, 0); collect casts it back
        summed = scan(con, *OEWS_FILES["oe.industry"]).select(nw.col("display_level").sum())
        assert summed.collect_schema() == nw.Schema({"display_level": nw.Int128()})
        assert collect(summed).schema == pl.Schema({"display_level": pl.Int128()})


@pytest.mark.parametrize(
    ("select", "drift"),
    [
        ("* replace (display_level::integer as display_level)", "{'display_level': Int32}"),
        ("* exclude (sort_sequence)", "should have {'sort_sequence': Int16}"),
        ("*, 1 as extra", "it has {'extra': Int32}"),
        ("industry_name, * exclude (industry_name)", "columns in order ['industry_name'"),
    ],
)
def test_scan_refuses_a_drifted_table(lake: Execute, select: str, drift: str) -> None:
    lake(
        "create or replace table lake.bls.raw.oe_industry as "  # noqa: S608
        f"select {select} from lake.bls.raw.oe_industry"
    )
    with open_lake() as con, pytest.raises(ValueError, match=r"oe_industry has drifted") as e:
        scan(con, *OEWS_FILES["oe.industry"])
    assert drift in str(e.value)
