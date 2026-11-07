"""The friendly OEWS tables: V2, their schemas, the lazy build over the seeded lake, the write."""

from collections.abc import Callable, Mapping
from typing import get_args

import duckdb
import narwhals as nw
import polars as pl
import pytest
from polars.testing import assert_frame_equal

from dd_clean.bls import (
    OEWS_SCHEMAS,
    OEWS_TABLES,
    GeoType,
    OewsMeasure,
    OewsTable,
    build_oews,
    collect,
    open_lake,
    scan_data,
    write_oews,
)
from dd_scrape.bls import EXTRACTED_AT, SRC_MODIFIED_AT

type Execute = Callable[[str], None]

UTC_US = nw.Datetime("us", "UTC")
WAGES: list[tuple[str, nw.dtypes.DType, bool]] = [
    (f"{unit}_{stat}_wage", nw.Float64(), True)
    for unit in ("hourly", "annual")
    for stat in ("mean", "p10", "p25", "median", "p75", "p90")
]
TAIL: list[tuple[str, nw.dtypes.DType, bool]] = [
    ("mean_wage_rse_pct", nw.Float64(), True),
    ("hourly_wages_top_coded", nw.Boolean(), False),
    ("annual_wages_top_coded", nw.Boolean(), False),
    ("dd_extracted_at", UTC_US, False),
    ("dd_src_modified_at", UTC_US, False),
]
DESIGN: Mapping[OewsTable, list[tuple[str, nw.dtypes.DType, bool]]] = {
    "oews_national": [
        ("year", nw.Int16(), False),
        ("industry_code", nw.String(), False),
        ("industry_name", nw.String(), False),
        ("industry_level", nw.Int8(), False),
        ("sector_code", nw.String(), False),
        ("sector_name", nw.String(), False),
        ("occupation_code", nw.String(), False),
        ("occupation_name", nw.String(), False),
        ("occupation_level", nw.Int8(), False),
        ("employment", nw.Int64(), True),
        ("employment_rse_pct", nw.Float64(), True),
        *WAGES,
        *TAIL,
    ],
    "oews_geo": [
        ("year", nw.Int16(), False),
        ("geo_type", nw.String(), False),
        ("geo_area", nw.String(), False),
        ("geo_name", nw.String(), False),
        ("occupation_code", nw.String(), False),
        ("occupation_name", nw.String(), False),
        ("occupation_level", nw.Int8(), False),
        ("employment", nw.Int64(), True),
        ("employment_rse_pct", nw.Float64(), True),
        ("employment_per_1000_jobs", nw.Float64(), True),
        ("location_quotient", nw.Float64(), True),
        *WAGES,
        *TAIL,
    ],
}
"""Every column of docs/oews-clean-schema.md sections 2 and 3: name, dtype, nullable (in V2)."""
NATIONAL: list[tuple[object, ...]] = [
    (2025, "000000", "Cross-Industry, Private, Federal, State, and Local", 0, "00--01",
     "Cross-industry", "000000", "All Occupations", 0, False, False),
    (2025, "000000", "Cross-Industry, Private, Federal, State, and Local", 0, "00--01",
     "Cross-industry", "291211", "Anesthesiologists", 3, True, True),
    (2025, "221111", "Hydroelectric Power Generation", 5, "22",
     "Utilities", "000000", "All Occupations", 0, False, False),
]  # fmt: skip
"""The seeded oews_national rows without measures and lineage."""
GEO: list[tuple[object, ...]] = [
    (2025, "national", "0000000", "National", "000000", "All Occupations", 0, False, False),
    (2025, "national", "0000000", "National", "291211", "Anesthesiologists", 3, True, True),
    (2025, "metro", "0010180", "Abilene, TX", "151254", "Web Developers", 3, False, False),
    (2025, "nonmetro", "0100001", "Northwest Alabama nonmetropolitan area", "000000",
     "All Occupations", 0, False, False),
    (2025, "state", "0600000", "California", "000000", "All Occupations", 0, False, False),
    (2025, "state", "0600000", "California", "251071",
     "Health Specialties Teachers, Postsecondary", 3, False, True),
    (2025, "nonmetro", "3900002", "North Northeastern Ohio nonmetropolitan area (noncontiguous)",
     "000000", "All Occupations", 0, False, False),
    (2025, "state", "6600000", "Guam", "000000", "All Occupations", 0, False, False),
]  # fmt: skip
"""The seeded oews_geo rows without measures and lineage, in key order."""
EXPECTED: Mapping[OewsTable, list[tuple[object, ...]]] = {
    "oews_national": NATIONAL,
    "oews_geo": GEO,
}


def measures(table: OewsTable) -> list[str]:
    return [name for name, _, nullable in DESIGN[table] if nullable]


def test_oews_schemas_are_the_design() -> None:
    assert list(OEWS_SCHEMAS) == list(OEWS_TABLES) == ["oews_national", "oews_geo"]
    for table, columns in DESIGN.items():
        assert list(OEWS_SCHEMAS[table].items()) == [(name, dtype) for name, dtype, _ in columns]
    assert set(get_args(OewsMeasure.__value__)) == set(measures("oews_geo"))
    assert set(measures("oews_geo")) - set(measures("oews_national")) == {
        "employment_per_1000_jobs",
        "location_quotient",
    }
    assert get_args(GeoType.__value__) == ("national", "state", "metro", "nonmetro")


def test_v2_declares_bls_data_with_not_null_on_all_but_the_measures(lake: Execute) -> None:
    with open_lake() as con:
        assert con.sql(
            "select table_name from duckdb_tables() "
            "where database_name = 'lake' and schema_name = 'data' order by table_name"
        ).fetchall() == [("oews_geo",), ("oews_national",)]
        for table in OEWS_TABLES:
            empty = scan_data(con, table)  # names, order and dtypes == OEWS_SCHEMAS[table]
            assert collect(empty).is_empty()
            nullable: list[tuple[str, bool]] = con.execute(
                "select column_name, is_nullable from duckdb_columns() "
                "where database_name = 'lake' and schema_name = 'data' and table_name = ? "
                "order by column_index",
                [table],
            ).fetchall()
            assert nullable == [(name, null) for name, _, null in DESIGN[table]]


@pytest.mark.parametrize("table", OEWS_TABLES)
def test_build_oews_is_the_lazy_spine_of_the_seeded_rows(
    seeded: Mapping[str, pl.DataFrame], table: OewsTable
) -> None:
    lineage: tuple[object, object] = (
        seeded["oe.data.1.AllData"].select(EXTRACTED_AT, SRC_MODIFIED_AT).row(0)
    )
    with open_lake() as con:
        lf = build_oews(con, table)
        assert isinstance(lf.to_native(), duckdb.DuckDBPyRelation)
        assert lf.collect_schema() == OEWS_SCHEMAS[table]
        got: pl.DataFrame = collect(lf).to_native()
    assert got.schema == OEWS_SCHEMAS[table].to_polars()
    assert got.drop(measures(table), EXTRACTED_AT, SRC_MODIFIED_AT).rows() == EXPECTED[table]
    assert got.select(EXTRACTED_AT, SRC_MODIFIED_AT).unique().rows() == [lineage]
    assert got.select(measures(table)).null_count().row(0) == (len(got),) * len(measures(table))


def test_geo_type_agrees_with_the_area_names(seeded: Mapping[str, pl.DataFrame]) -> None:
    with open_lake() as con:
        geo: pl.DataFrame = collect(build_oews(con, "oews_geo")).to_native()
    m: pl.DataFrame = geo.filter(pl.col("geo_type").is_in(["metro", "nonmetro"]))
    assert m["geo_type"].eq("nonmetro").to_list() == (
        m["geo_name"].str.contains("nonmetropolitan area", literal=True).to_list()
    )
    assert m.filter(geo_type="metro")["geo_area"].str.slice(2).to_list() == ["10180"]  # CBSA


def test_national_geo_rows_are_the_cross_industry_national_rows(
    seeded: Mapping[str, pl.DataFrame],
) -> None:
    with open_lake() as con:
        national: pl.DataFrame = collect(build_oews(con, "oews_national")).to_native()
        geo: pl.DataFrame = collect(build_oews(con, "oews_geo")).to_native()
    shared: list[str] = [c for c in geo.columns if c in national.columns]
    assert_frame_equal(
        geo.filter(geo_type="national").select(shared),
        national.filter(industry_code="000000").select(shared),
    )


@pytest.mark.parametrize(
    ("change", "drift"),
    [
        (nw.col("employment").cast(nw.Float64()), "retyped: employment Float64 (expected Int64)"),
        (nw.lit(1).alias("extra"), "unexpected: extra"),
    ],
)
def test_write_oews_refuses_a_frame_of_the_wrong_schema(
    seeded: Mapping[str, pl.DataFrame], change: nw.Expr, drift: str
) -> None:
    with open_lake(mode="write") as con:
        lf = build_oews(con, "oews_geo").with_columns(change)
        with pytest.raises(ValueError, match=r"lake\.bls\.data\.oews_geo has drifted") as e:
            write_oews(con, "oews_geo", lf)
        assert drift in str(e.value)
        assert collect(scan_data(con, "oews_geo")).is_empty()


@pytest.mark.parametrize("table", OEWS_TABLES)
def test_write_oews_replaces_its_years_idempotently_and_keeps_the_others(
    seeded: Mapping[str, pl.DataFrame], lake: Execute, table: OewsTable
) -> None:
    with open_lake(mode="write") as con:
        assert write_oews(con, table, build_oews(con, table)) == len(EXPECTED[table])
    lake(  # a year that is no longer in bls.raw
        f"insert into lake.bls.data.{table} by name "  # noqa: S608
        f"select 2024::smallint as year, * exclude (year) from lake.bls.data.{table} limit 1"
    )
    with open_lake(mode="write") as con:
        for _ in range(2):
            assert write_oews(con, table, build_oews(con, table)) == len(EXPECTED[table])
        written: pl.DataFrame = collect(scan_data(con, table)).to_native()
        built: pl.DataFrame = collect(build_oews(con, table)).to_native()
        assert (
            con.sql("select * from duckdb_tables() where table_name = 'oews_stage'").fetchall()
            == []
        )
    assert written["year"].value_counts(sort=True).rows() == [
        (2025, len(EXPECTED[table])),
        (2024, 1),
    ]
    assert_frame_equal(written.filter(year=2025).sort(written.columns), built.sort(built.columns))


@pytest.mark.parametrize(
    ("table", "break_raw"),
    [
        ("oews_geo", "delete from lake.bls.raw.oe_occupation where occupation_code = '151254'"),
        ("oews_geo", "delete from lake.bls.raw.oe_area where area_code = '6600000'"),
        (  # the area exists, but under another areatype than its series
            "oews_geo",
            "update lake.bls.raw.oe_area set areatype_code = 'S' where area_code = '0010180'",
        ),
        (
            "oews_geo",
            "update lake.bls.raw.oe_series set areatype_code = 'X' where state_code = '66'",
        ),
        ("oews_national", "delete from lake.bls.raw.oe_sector where sector_code = '22'"),
        ("oews_national", "delete from lake.bls.raw.oe_industry where industry_code = '221111'"),
    ],
)
def test_a_missing_label_fails_the_insert_and_keeps_the_previous_rows(
    seeded: Mapping[str, pl.DataFrame], lake: Execute, table: OewsTable, break_raw: str
) -> None:
    with open_lake(mode="write") as con:
        write_oews(con, table, build_oews(con, table))
    lake(break_raw)
    with open_lake(mode="write") as con:
        with pytest.raises(duckdb.ConstraintException, match="NOT NULL"):
            write_oews(con, table, build_oews(con, table))
        assert len(collect(scan_data(con, table))) == len(EXPECTED[table])


@pytest.mark.parametrize("table", OEWS_TABLES)
def test_a_duplicate_mapping_key_fails_the_write_and_keeps_the_previous_rows(
    seeded: Mapping[str, pl.DataFrame], lake: Execute, table: OewsTable
) -> None:
    with open_lake(mode="write") as con:
        write_oews(con, table, build_oews(con, table))
    lake(  # DuckLake has no UNIQUE, so nothing stops a second All Occupations row landing
        "insert into lake.bls.raw.oe_occupation "
        "from lake.bls.raw.oe_occupation where occupation_code = '000000'"
    )
    with open_lake(mode="write") as con:
        with pytest.raises(ValueError, match="a mapping table has a duplicate key"):
            write_oews(con, table, build_oews(con, table))
        assert len(collect(scan_data(con, table))) == len(EXPECTED[table])
        assert (
            con.sql("select * from duckdb_tables() where table_name = 'oews_stage'").fetchall()
            == []
        )


def test_open_lake_for_writing_can_write(lake: Execute) -> None:
    with open_lake(mode="write") as con:
        con.execute("create table lake.bls.raw.scratch (a integer)")
        assert con.sql("select current_setting('TimeZone')").fetchall() == [("UTC",)]
