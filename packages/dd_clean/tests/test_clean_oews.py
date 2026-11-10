"""The OEWS tables: V2, the lazy builds over the seeded lake, the checks and the write."""

from collections.abc import Callable, Mapping

import duckdb
import narwhals as nw
import polars as pl
import pytest
from polars.testing import assert_frame_equal

from dd_clean.bls import (
    OEWS_BUILDS,
    OEWS_MEASURES,
    OEWS_TABLES,
    OewsTable,
    build_oews_geo,
    build_oews_national,
    collect,
    oews_checks,
    scan,
    write_oews,
)
from dd_scrape.bls import EXTRACTED_AT, SRC_MODIFIED_AT
from duckdata import open_lake

type Execute = Callable[[str], None]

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
only counts, so it cannot see two ``OEWS_MEASURES`` entries swapped, but this can."""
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
            scan(con, *OEWS_TABLES[table])  # raises unless names, order and dtypes are its schema's
            nullable: list[tuple[str, bool]] = con.execute(
                "select column_name, is_nullable from duckdb_columns() "
                "where database_name = 'lake' and schema_name = 'data' and table_name = ? "
                "order by column_index",
                [table],
            ).fetchall()
            assert nullable == [(c, c in OEWS_MEASURES) for c in OEWS_TABLES[table].schema]
    assert sorted(OEWS_MEASURES.values()) == [f"{code:02}" for code in range(1, 18)]


def test_build_oews_lazily_builds_every_seeded_key_and_value(
    lake: Execute, raw: Mapping[str, pl.DataFrame]
) -> None:
    built: dict[OewsTable, pl.DataFrame] = {}
    with open_lake() as con:
        for table in OEWS_TABLES:
            lf = OEWS_BUILDS[table](con)
            assert isinstance(lf.to_native(), duckdb.DuckDBPyRelation)
            built[table] = collect(lf)
    lineage: list[tuple[object, ...]] = (
        raw["oe.data.1.AllData"].select(EXTRACTED_AT, SRC_MODIFIED_AT).unique().rows()
    )
    for table, got in built.items():
        measures: list[str] = [c for c in got.columns if c in OEWS_MEASURES]
        assert got.drop(measures, EXTRACTED_AT, SRC_MODIFIED_AT).rows() == EXPECTED[table]
        assert got.select(EXTRACTED_AT, SRC_MODIFIED_AT).unique().rows() == lineage
    for table, key, expected in CELLS:
        cells: list[dict[str, object]] = (
            built[table].filter(**key).select(list(expected)).to_dicts()
        )
        assert cells == [expected], key


def test_oews_checks_pass_on_the_seeded_builds_without_running_anything(lake: Execute) -> None:
    with open_lake() as con:
        for table in OEWS_TABLES:
            checks = oews_checks(con, table, OEWS_BUILDS[table](con))
            assert [c.name for c in checks] == ["unique_key", "labels_found", "values_reconcile"]
            for check in checks:
                assert isinstance(check.violations.to_native(), duckdb.DuckDBPyRelation)
                assert collect(check.violations).is_empty(), check.name


def test_write_oews_refuses_a_frame_of_the_wrong_schema(lake: Execute) -> None:
    with open_lake("write") as con:
        lf = build_oews_geo(con).with_columns(nw.col("employment").cast(nw.Float64()))
        with pytest.raises(ValueError, match=r"oews_geo_stage has drifted") as e:
            write_oews(con, "oews_geo", lf)
        assert "{'employment': Float64}" in str(e.value)
        assert collect(scan(con, *OEWS_TABLES["oews_geo"])).is_empty()


def test_write_oews_replaces_its_years_idempotently_and_keeps_the_others(lake: Execute) -> None:
    with open_lake("write") as con:
        write_oews(con, "oews_geo", build_oews_geo(con))
    lake(  # a year that is no longer in bls.raw
        "insert into lake.bls.data.oews_geo by name "
        "select 2024::smallint as year, * exclude (year) from lake.bls.data.oews_geo limit 1"
    )
    with open_lake("write") as con:
        for _ in range(2):
            write_oews(con, "oews_geo", build_oews_geo(con))
        written: pl.DataFrame = collect(scan(con, *OEWS_TABLES["oews_geo"]))
        built: pl.DataFrame = collect(build_oews_geo(con))
        assert (
            con.sql("select * from duckdb_tables() where table_name like '%_stage'").fetchall()
            == []
        )
    assert written["year"].value_counts(sort=True).rows() == [(2025, len(GEO)), (2024, 1)]
    assert_frame_equal(written.filter(year=2025).sort(written.columns), built.sort(built.columns))


@pytest.mark.parametrize(
    ("table", "break_raw", "offending"),
    [
        (
            "oews_national",
            "delete from lake.bls.raw.oe_industry where industry_code = '221111'",
            '"industry_code":"221111","industry_name":null,"industry_level":null',
        ),
        (  # cross-industry under a second sector in oe.series: no one sector to give it
            "oews_national",
            (
                "update lake.bls.raw.oe_series set sector_code = '22' where areatype_code = 'N' "
                "and industry_code = '000000' and occupation_code = '291211'"
            ),
            '"industry_level":0,"sector_code":null,"sector_name":null',
        ),
        (  # the area exists, but under another areatype than its series
            "oews_geo",
            "update lake.bls.raw.oe_area set areatype_code = 'S' where area_code = '0010180'",
            '"geo_type":"metro","geo_area":"0010180","geo_name":null',
        ),
        (  # an areatype the geo_type rule does not know, in the series_id and on the area alike
            "oews_geo",
            (
                "update lake.bls.raw.oe_data_1_alldata set series_id = 'OEUX' || "
                "substr(series_id, 5) where series_id like 'OEUS6600000%'; "
                "update lake.bls.raw.oe_area set areatype_code='X' where area_code='6600000'"
            ),
            '"geo_type":null,"geo_area":"6600000","geo_name":"Guam"',
        ),
    ],
)
def test_a_missing_label_fails_labels_found_and_keeps_the_previous_rows(
    lake: Execute, table: OewsTable, break_raw: str, offending: str
) -> None:
    with open_lake("write") as con:
        write_oews(con, table, OEWS_BUILDS[table](con))
    lake(break_raw)
    with open_lake("write") as con:
        with pytest.raises(ValueError, match=rf"{table} failed check labels_found") as e:
            write_oews(con, table, OEWS_BUILDS[table](con))
        assert offending in str(e.value)
        assert len(collect(scan(con, *OEWS_TABLES[table]))) == len(EXPECTED[table])


def test_v2_not_null_still_refuses_a_null_label(lake: Execute) -> None:
    with open_lake("write") as con:  # the backstop under labels_found, for any other writer
        write_oews(con, "oews_geo", build_oews_geo(con))
        with pytest.raises(duckdb.ConstraintException, match=r"NOT NULL .*oews_geo\.geo_name$"):
            con.execute(
                "insert into lake.bls.data.oews_geo by name "
                "select * replace (null as geo_name) from lake.bls.data.oews_geo"
            )
        assert len(collect(scan(con, *OEWS_TABLES["oews_geo"]))) == len(GEO)


@pytest.mark.parametrize(
    ("table", "tamper", "offending"),
    [
        (  # a second observation of one key and datatype in a year: max would keep only one
            "oews_national",
            (
                "insert into lake.bls.raw.oe_data_1_alldata select * replace ('A02' as period, "
                "value + 1 as value) from lake.bls.raw.oe_data_1_alldata where value = 3520"
            ),
            '{"year":2025,"built":19,"published":20}',
        ),
        (  # a datatype OEWS_MEASURES does not know: its values would be left behind
            "oews_geo",
            (
                "update lake.bls.raw.oe_data_1_alldata set series_id = "
                "'OEUM390000200000000000018' where series_id = 'OEUM390000200000000000001'"
            ),
            '{"year":2025,"built":24,"published":25}',
        ),
    ],
)
def test_a_pivot_that_loses_a_value_fails_values_reconcile(
    lake: Execute, table: OewsTable, tamper: str, offending: str
) -> None:
    lake(tamper)
    with open_lake("write") as con:
        with pytest.raises(ValueError, match=rf"{table} failed check values_reconcile") as e:
            write_oews(con, table, OEWS_BUILDS[table](con))
        assert offending in str(e.value)
        assert collect(scan(con, *OEWS_TABLES[table])).is_empty()


def test_values_reconcile_reports_a_year_only_one_side_holds(lake: Execute) -> None:
    with open_lake() as con:
        moved = build_oews_geo(con).with_columns(year=nw.col("year") + 1)
        (*_, reconcile) = oews_checks(con, "oews_geo", moved)
        assert collect(reconcile.violations.sort("year")).rows() == [(2025, 0, 25), (2026, 25, 0)]


def test_a_duplicate_mapping_key_fails_unique_key(lake: Execute) -> None:
    lake(  # DuckLake has no UNIQUE, so nothing stops a second All Occupations row landing
        "insert into lake.bls.raw.oe_occupation "
        "from lake.bls.raw.oe_occupation where occupation_code = '000000'"
    )
    with open_lake("write") as con:
        with pytest.raises(ValueError, match="oews_geo failed check unique_key") as e:
            write_oews(con, "oews_geo", build_oews_geo(con))
        assert '"occupation_code":"000000","rows":2}' in str(e.value)
        assert collect(scan(con, *OEWS_TABLES["oews_geo"])).is_empty()
        assert (
            con.sql("select * from duckdb_tables() where table_name like '%_stage'").fetchall()
            == []
        )


def test_write_oews_refuses_an_empty_build(lake: Execute) -> None:
    lake("delete from lake.bls.raw.oe_data_1_alldata")  # an aborted fetch, say
    with open_lake("write") as con:
        with pytest.raises(ValueError, match="nothing to write"):
            write_oews(con, "oews_national", build_oews_national(con))
        assert collect(scan(con, *OEWS_TABLES["oews_national"])).is_empty()


def test_a_year_bls_published_only_nulls_still_writes(lake: Execute) -> None:
    lake(  # every observation again for 2024, each value "-": the reconciliation counts 0 for both
        "insert into lake.bls.raw.oe_data_1_alldata select * replace "
        "(2024::smallint as year, null::double as value) from lake.bls.raw.oe_data_1_alldata"
    )
    with open_lake("write") as con:
        write_oews(con, "oews_national", build_oews_national(con))
        written: pl.DataFrame = collect(scan(con, *OEWS_TABLES["oews_national"]))
    assert written.group_by("year").len().sort("year", descending=True).rows() == [
        (2025, 3),
        (2024, 3),
    ]
