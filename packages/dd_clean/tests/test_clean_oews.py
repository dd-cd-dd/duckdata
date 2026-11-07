"""The friendly OEWS tables: V2, the lazy build over the seeded lake, the write and its checks."""

from collections.abc import Callable, Mapping
from typing import Final, get_args

import duckdb
import narwhals as nw
import polars as pl
import pytest
from polars.testing import assert_frame_equal

from dd_clean.bls import (
    OEWS_SCHEMAS,
    OEWS_TABLES,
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

MEASURES: Final[tuple[str, ...]] = get_args(OewsMeasure.__value__)
"""Every measure column: the only nullable columns of ``bls.data``."""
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
NATION: dict[str, object] = {
    "employment": 155495730,  # 01
    "employment_rse_pct": 0.0,  # 02
    "hourly_mean_wage": 33.54,  # 03
    "annual_mean_wage": 69770.0,  # 04
    "mean_wage_rse_pct": 0.1,  # 05
    "hourly_p10_wage": 15.0,  # 06
    "hourly_p25_wage": 18.07,  # 07
    "hourly_median_wage": 24.51,  # 08
    "hourly_p75_wage": 38.71,  # 09
    "hourly_p90_wage": 61.81,  # 10
    "annual_p10_wage": 31200.0,  # 11
    "annual_p25_wage": 37590.0,  # 12
    "annual_median_wage": 50980.0,  # 13
    "annual_p75_wage": 80520.0,  # 14
    "annual_p90_wage": 128560.0,  # 15
}
"""The nation's All Occupations, every national datatype, no two values equal: the reconciliation
only counts, so it cannot see two ``_MEASURES`` entries swapped, but this can."""
CELLS: list[tuple[OewsTable, dict[str, str], dict[str, object]]] = [
    ("oews_national", {"industry_code": "000000", "occupation_code": "000000"}, NATION),
    (  # the nation in oews_geo: never the area-relative measures
        "oews_geo",
        {"geo_area": "0000000", "occupation_code": "000000"},
        NATION | {"employment_per_1000_jobs": None, "location_quotient": None},
    ),
    (  # 16 and 17
        "oews_geo",
        {"geo_area": "0600000", "occupation_code": "000000"},
        {"employment": 18213700, "employment_per_1000_jobs": 1000.0, "location_quotient": 1.0},
    ),
    (  # a detailed industry
        "oews_national",
        {"industry_code": "221111", "occupation_code": "000000"},
        {"employment": 3520, "hourly_mean_wage": 52.66, "employment_rse_pct": None},
    ),
    (  # footnote 5: both medians top-coded, so null with their flags true
        "oews_national",
        {"industry_code": "000000", "occupation_code": "291211"},
        {
            "employment": 31220,
            "hourly_mean_wage": 161.85,
            "hourly_median_wage": None,
            "annual_median_wage": None,
            "hourly_wages_top_coded": True,
            "annual_wages_top_coded": True,
        },
    ),
    (  # footnote 4 (hourly not published) and 5 on annual p90 alone
        "oews_geo",
        {"geo_area": "0600000", "occupation_code": "251071"},
        {
            "hourly_mean_wage": None,
            "annual_mean_wage": 151240.0,
            "annual_p90_wage": None,
            "hourly_wages_top_coded": False,
            "annual_wages_top_coded": True,
        },
    ),
    (  # footnote 8: wages not released, so null with no flag
        "oews_geo",
        {"geo_area": "0010180", "occupation_code": "151254"},
        {"employment": 60, "hourly_mean_wage": None, "hourly_wages_top_coded": False},
    ),
]
"""(table, key, cells): measures and flags pinned to the seeded values."""


def test_v2_declares_oews_schemas_not_null_on_all_but_the_measures(lake: Execute) -> None:
    with open_lake() as con:
        assert con.sql(
            "select table_name from duckdb_tables() "
            "where database_name = 'lake' and schema_name = 'data' order by table_name"
        ).fetchall() == [("oews_geo",), ("oews_national",)]
        for table in OEWS_TABLES:
            scan_data(con, table)  # raises unless names, order and dtypes == OEWS_SCHEMAS[table]
            nullable: list[tuple[str, bool]] = con.execute(
                "select column_name, is_nullable from duckdb_columns() "
                "where database_name = 'lake' and schema_name = 'data' and table_name = ? "
                "order by column_index",
                [table],
            ).fetchall()
            assert nullable == [(c, c in MEASURES) for c in OEWS_SCHEMAS[table]]


def test_build_oews_lazily_builds_every_seeded_key_and_value(
    lake: Execute, raw: Mapping[str, pl.DataFrame]
) -> None:
    built: dict[OewsTable, pl.DataFrame] = {}
    with open_lake() as con:
        for table in OEWS_TABLES:
            lf = build_oews(con, table)
            assert isinstance(lf.to_native(), duckdb.DuckDBPyRelation)
            built[table] = collect(lf).to_native()
    lineage: list[tuple[object, ...]] = (
        raw["oe.data.1.AllData"].select(EXTRACTED_AT, SRC_MODIFIED_AT).unique().rows()
    )
    for table, got in built.items():
        measures: list[str] = [c for c in got.columns if c in MEASURES]
        assert got.drop(measures, EXTRACTED_AT, SRC_MODIFIED_AT).rows() == EXPECTED[table]
        assert got.select(EXTRACTED_AT, SRC_MODIFIED_AT).unique().rows() == lineage
    for table, key, expected in CELLS:
        cells: list[dict[str, object]] = (
            built[table].filter(**key).select(list(expected)).to_dicts()
        )
        assert cells == [expected], key


def test_write_oews_refuses_a_frame_of_the_wrong_schema(lake: Execute) -> None:
    with open_lake(mode="write") as con:
        lf = build_oews(con, "oews_geo").with_columns(nw.col("employment").cast(nw.Float64()))
        with pytest.raises(ValueError, match=r"lake\.bls\.data\.oews_geo has drifted") as e:
            write_oews(con, "oews_geo", lf)
        assert "{'employment': Float64}" in str(e.value)
        assert collect(scan_data(con, "oews_geo")).is_empty()


def test_write_oews_replaces_its_years_idempotently_and_keeps_the_others(lake: Execute) -> None:
    with open_lake(mode="write") as con:
        write_oews(con, "oews_geo", build_oews(con, "oews_geo"))
    lake(  # a year that is no longer in bls.raw
        "insert into lake.bls.data.oews_geo by name "
        "select 2024::smallint as year, * exclude (year) from lake.bls.data.oews_geo limit 1"
    )
    with open_lake(mode="write") as con:
        for _ in range(2):
            write_oews(con, "oews_geo", build_oews(con, "oews_geo"))
        written: pl.DataFrame = collect(scan_data(con, "oews_geo")).to_native()
        built: pl.DataFrame = collect(build_oews(con, "oews_geo")).to_native()
        assert (
            con.sql("select * from duckdb_tables() where table_name = 'oews_stage'").fetchall()
            == []
        )
    assert written["year"].value_counts(sort=True).rows() == [(2025, len(GEO)), (2024, 1)]
    assert_frame_equal(written.filter(year=2025).sort(written.columns), built.sort(built.columns))


@pytest.mark.parametrize(
    ("table", "break_raw", "column"),
    [
        (
            "oews_national",
            "delete from lake.bls.raw.oe_industry where industry_code = '221111'",
            "industry_(name|level)",
        ),
        (  # the area exists, but under another areatype than its series
            "oews_geo",
            "update lake.bls.raw.oe_area set areatype_code = 'S' where area_code = '0010180'",
            "geo_name",
        ),
        (  # an areatype the geo_type rule does not know, in the series_id and on the area alike
            "oews_geo",
            (
                "update lake.bls.raw.oe_data_1_alldata set series_id = 'OEUX' || "
                "substr(series_id, 5) where series_id like 'OEUS6600000%'; "
                "update lake.bls.raw.oe_area set areatype_code='X' where area_code='6600000'"
            ),
            "geo_type",
        ),
    ],
)
def test_a_null_label_fails_the_insert_and_rolls_back_the_delete(
    lake: Execute, table: OewsTable, break_raw: str, column: str
) -> None:
    with open_lake(mode="write") as con:
        write_oews(con, table, build_oews(con, table))
    lake(break_raw)
    with open_lake(mode="write") as con:
        with pytest.raises(duckdb.ConstraintException, match=rf"NOT NULL .*{table}\.{column}$"):
            write_oews(con, table, build_oews(con, table))
        assert len(collect(scan_data(con, table))) == len(EXPECTED[table])


@pytest.mark.parametrize(
    ("table", "tamper", "counts"),
    [
        (  # a second observation of one key and datatype in a year: max would keep only one
            "oews_national",
            (
                "insert into lake.bls.raw.oe_data_1_alldata select * replace ('A02' as period, "
                "value + 1 as value) from lake.bls.raw.oe_data_1_alldata where value = 3520"
            ),
            (19, 20),
        ),
        (  # a datatype _MEASURES does not know: its values would be left behind
            "oews_geo",
            (
                "update lake.bls.raw.oe_data_1_alldata set series_id = "
                "'OEUM390000200000000000018' where series_id = 'OEUM390000200000000000001'"
            ),
            (24, 25),
        ),
    ],
)
def test_a_pivot_that_loses_a_value_fails_the_write(
    lake: Execute, table: OewsTable, tamper: str, counts: tuple[int, int]
) -> None:
    staged, published = counts  # (year, values) on each side of the reconciliation
    lake(tamper)
    with open_lake(mode="write") as con:
        with pytest.raises(ValueError, match="the pivot lost values") as e:
            write_oews(con, table, build_oews(con, table))
        assert f"(year, measure values) [(2025, {staged})]" in str(e.value)
        assert f"published (year, values) [(2025, {published})]" in str(e.value)
        assert collect(scan_data(con, table)).is_empty()


@pytest.mark.parametrize(
    ("table", "tamper"),
    [
        (  # DuckLake has no UNIQUE, so nothing stops a second All Occupations row landing
            "oews_geo",
            (
                "insert into lake.bls.raw.oe_occupation "
                "from lake.bls.raw.oe_occupation where occupation_code = '000000'"
            ),
        ),
        (  # cross-industry under a second sector: the distinct industry -> sector map fans out
            "oews_national",
            (
                "update lake.bls.raw.oe_series set sector_code = '22' where areatype_code = 'N' "
                "and industry_code = '000000' and occupation_code = '291211'"
            ),
        ),
    ],
)
def test_a_duplicate_mapping_key_fails_the_write(
    lake: Execute, table: OewsTable, tamper: str
) -> None:
    lake(tamper)
    with open_lake(mode="write") as con:
        with pytest.raises(ValueError, match="a mapping table has a duplicate key") as e:
            write_oews(con, table, build_oews(con, table))
        assert "'000000'" in str(e.value)
        assert collect(scan_data(con, table)).is_empty()
        assert (
            con.sql("select * from duckdb_tables() where table_name = 'oews_stage'").fetchall()
            == []
        )


def test_write_oews_refuses_an_empty_build(lake: Execute) -> None:
    lake("delete from lake.bls.raw.oe_data_1_alldata")  # an aborted fetch, say
    with open_lake(mode="write") as con:
        with pytest.raises(ValueError, match="holds no observations"):
            write_oews(con, "oews_national", build_oews(con, "oews_national"))
        assert collect(scan_data(con, "oews_national")).is_empty()


def test_a_year_bls_published_only_nulls_still_writes(lake: Execute) -> None:
    lake(  # every observation again for 2024, each value "-": the reconciliation counts 0 for both
        "insert into lake.bls.raw.oe_data_1_alldata select * replace "
        "(2024::smallint as year, null::double as value) from lake.bls.raw.oe_data_1_alldata"
    )
    with open_lake(mode="write") as con:
        write_oews(con, "oews_national", build_oews(con, "oews_national"))
        written: pl.DataFrame = collect(scan_data(con, "oews_national")).to_native()
    assert written.group_by("year").len().sort("year", descending=True).rows() == [
        (2025, 3),
        (2024, 3),
    ]
