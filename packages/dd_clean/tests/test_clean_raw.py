"""The reading layer: expected schemas, lazy DuckDB frames over the real lake, drift, read-only."""

import time
from collections.abc import Callable, Mapping
from pathlib import Path

import duckdb
import narwhals as nw
import polars as pl
import pytest
from polars.testing import assert_frame_equal

from dd_clean.bls import LINEAGE_DTYPE, OEWS_FILES, RAW_SCHEMAS, collect, open_lake, scan_raw
from dd_scrape.bls import EXTRACTED_AT, OE, SRC_MODIFIED_AT, file_schema

type Execute = Callable[[str], None]


def test_raw_schemas_are_every_default_oews_file_plus_lineage() -> None:
    assert list(RAW_SCHEMAS) == list(OEWS_FILES) == list(OE.defaults)
    for name, schema in RAW_SCHEMAS.items():
        assert list(schema.items()) == [
            *nw.Schema.from_polars(file_schema(OE, name)).items(),
            (EXTRACTED_AT, nw.Datetime("us", "UTC")),
            (SRC_MODIFIED_AT, nw.Datetime("us", "UTC")),
        ]
    assert nw.Datetime("us", "UTC") == LINEAGE_DTYPE


def test_scan_raw_is_a_lazy_duckdb_frame_with_the_seeded_rows(
    seeded: Mapping[str, pl.DataFrame],
) -> None:
    with open_lake() as con:
        for name in OEWS_FILES:
            lf = scan_raw(con, name)
            assert isinstance(lf.to_native(), duckdb.DuckDBPyRelation)
            assert lf.collect_schema() == RAW_SCHEMAS[name]
            got: pl.DataFrame = collect(lf).to_native()
            assert got.schema == RAW_SCHEMAS[name].to_polars()
            assert_frame_equal(got, seeded[name])


def test_wrangling_runs_in_duckdb_until_collect(seeded: Mapping[str, pl.DataFrame]) -> None:
    with open_lake() as con:
        suppressed = (
            scan_raw(con, "oe.data.1.AllData")
            .filter(nw.col("value").is_null())
            .select("series_id", "footnote_codes")
            .sort("series_id")
        )
        assert isinstance(suppressed.to_native(), duckdb.DuckDBPyRelation)
        assert collect(suppressed).rows() == [
            ("OEUM001018000000015125403", "8"),
            ("OEUN000000000000029121108", "5"),
            ("OEUN000000000000029121113", "5"),
            ("OEUS060000000000025107103", "4"),
            ("OEUS060000000000025107115", "5"),
        ]


def test_lineage_reads_as_utc_whatever_the_machine_time_zone(
    seeded: Mapping[str, pl.DataFrame], monkeypatch: pytest.MonkeyPatch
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
                assert scan_raw(con, "oe.series").collect_schema() == RAW_SCHEMAS["oe.series"]
    finally:  # TZ is restored by now, but the C library keeps its zone until told to reread it
        time.tzset()


def test_collect_keeps_the_promised_dtype_of_an_integer_sum(
    seeded: Mapping[str, pl.DataFrame],
) -> None:
    with open_lake() as con:  # HUGEINT crosses Arrow as decimal128(38, 0); collect casts it back
        summed = scan_raw(con, "oe.industry").select(nw.col("display_level").sum())
        assert summed.collect_schema() == nw.Schema({"display_level": nw.Int128()})
        assert collect(summed).schema == nw.Schema({"display_level": nw.Int128()})


@pytest.mark.parametrize(
    ("select", "drift"),
    [
        (
            "* replace (display_level::integer as display_level)",
            "retyped: display_level Int32 (expected Int8)",
        ),
        ("* exclude (sort_sequence)", "missing: sort_sequence"),
        ("*, 1 as extra", "unexpected: extra"),
        (
            "* exclude (selectable), 'T' as selectable",
            "retyped: selectable String (expected Boolean)",
        ),
        ("* replace (dd_extracted_at::timestamp as dd_extracted_at)", "retyped: dd_extracted_at"),
        ("industry_name, * exclude (industry_name)", "columns out of order"),
    ],
)
def test_scan_raw_refuses_a_drifted_table(
    seeded: Mapping[str, pl.DataFrame], lake: Execute, select: str, drift: str
) -> None:
    lake(
        "create or replace table lake.bls.raw.oe_industry as "  # noqa: S608
        f"select {select} from lake.bls.raw.oe_industry"
    )
    with open_lake() as con, pytest.raises(ValueError, match=r"oe_industry has drifted") as e:
        scan_raw(con, "oe.industry")
    assert drift in str(e.value)


def test_scan_raw_of_a_table_never_landed_is_a_catalog_error(lake: Execute) -> None:
    with open_lake() as con, pytest.raises(duckdb.CatalogException, match="oe_series"):
        scan_raw(con, "oe.series")


def test_open_lake_is_read_only(seeded: Mapping[str, pl.DataFrame]) -> None:
    with open_lake() as con, pytest.raises(duckdb.Error, match="read-only"):
        con.execute("create table lake.bls.raw.scratch (a integer)")


def test_open_lake_without_a_hatched_lake_fails(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.chdir(tmp_path)
    with pytest.raises(duckdb.Error), open_lake():
        pass
