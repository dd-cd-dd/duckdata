"""Reading the lake: lazy DuckDB frames with verified schemas, the UTC session, ``collect``."""

import time
from collections.abc import Callable, Mapping
from datetime import UTC, date, datetime

import duckdb
import narwhals as nw
import polars as pl
import pytest
from polars.testing import assert_frame_equal

from dd_clean.bls import OEWS_FILES, collect, scan
from dd_scrape.bls import CE, OE, bls_table
from duckdata import AS_AT_DATE, EFFECTIVE_DATE, LINEAGE, SOURCED_AT, open_lake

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


def test_every_seeded_raw_table_ends_with_the_lineage_the_sink_stamps(
    lake: Execute, raw: Mapping[str, pl.DataFrame]
) -> None:
    with open_lake() as con:
        for name, df in raw.items():
            held: pl.DataFrame = pl.DataFrame(con.table(bls_table(name)))
            assert tuple(held.columns[-3:]) == LINEAGE, name
            assert held.select(LINEAGE).null_count().row(0) == (0, 0, 0), name
            assert_frame_equal(held.select(LINEAGE), df.select(LINEAGE))
            assert df.select(AS_AT_DATE, SOURCED_AT).unique().rows() in (
                [],  # a file nothing fills
                [
                    (
                        datetime(2026, 5, 15, 14, tzinfo=UTC),
                        datetime(2026, 11, 7, 16, 51, 5, tzinfo=UTC),
                    )
                ],
            ), name
    # the effective date is the production rule of each file name: per row where it has a period...
    assert set(
        raw["ce.data.0.AllCESSeries"].select("year", "period", EFFECTIVE_DATE).unique().rows()
    ) == {
        (2025, "M10", date(2025, 11, 1)),
        (2025, "M13", date(2026, 1, 1)),
        (2026, "M08", date(2026, 9, 1)),
        (2026, "M09", date(2026, 10, 1)),
        (2026, "M10", date(2026, 11, 1)),
    }
    assert raw["oe.data.1.AllData"][EFFECTIVE_DATE].unique().to_list() == [date(2026, 4, 1)]
    # ...a constant from the name for a workbook, the as-at date for a file with no period
    assert {
        name: raw[name][EFFECTIVE_DATE].unique().to_list()
        for name in ("oe.oesm11all", "oe.oesm25all", "oe.series", "ce.industry")
    } == {
        "oe.oesm11all": [date(2012, 4, 1)],
        "oe.oesm25all": [date(2026, 4, 1)],
        "oe.series": [date(2026, 5, 15)],
        "ce.industry": [date(2026, 5, 15)],
    }
    assert set(raw) >= {*OE.defaults, *CE.defaults}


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
        "create or replace table lake.raw.bls.oews.industry as "  # noqa: S608
        f"select {select} from lake.raw.bls.oews.industry"
    )
    with (
        open_lake() as con,
        pytest.raises(ValueError, match=r"^lake\.raw\.bls\.oews\.industry has drifted") as e,
    ):
        scan(con, *OEWS_FILES["oe.industry"])
    assert drift in str(e.value)
