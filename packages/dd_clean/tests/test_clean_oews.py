"""The OEWS tables: V2, the lazy build over the seeded workbooks, the checks and the write."""

from collections.abc import Callable, Mapping
from datetime import date

import duckdb
import narwhals as nw
import polars as pl
import pytest
from polars.testing import assert_frame_equal

from dd_clean.bls import (
    OEWS_MEASURES,
    OEWS_TABLES,
    OewsTable,
    build_oews,
    collect,
    oews_checks,
    oews_years,
    scan,
    write_oews,
)
from dd_scrape.bls import oews
from duckdata import EFFECTIVE_DATE, LINEAGE, open_lake

type Execute = Callable[[str], None]

YEARS: list[int] = [2011, 2012, 2017, 2025]
"""The years the seeded lake holds a workbook for."""
NATIONAL: list[tuple[object, ...]] = [
    # 2011: a blank o_group is a detailed occupation, and the untitled 491100 gets its 2012 title
    (2011, "000000", "Cross-industry", 0, "00--01", "Cross-industry",
     "000000", "All Occupations", 0, False, False),
    (2011, "000000", "Cross-industry", 0, "00--01", "Cross-industry",
     "111011", "Chief Executives", 3, True, False),
    (2011, "48--50", "Transportation and Warehousing", 2, "48--50",
     "Transportation and Warehousing", "000000", "All Occupations", 0, False, False),
    (2011, "491100", "Postal Service (federal government)", 4, "48--50",
     "Transportation and Warehousing", "000000", "All Occupations", 0, False, False),
    # 2012: the ownership splits of 611, however their titles named the owner
    (2012, "000000", "Cross-industry", 0, "00--01", "Cross-industry",
     "000000", "All Occupations", 0, False, False),
    (2012, "61--62", "Educational Services", 2, "61--62", "Educational Services",
     "000000", "All Occupations", 0, False, False),
    (2012, "611000", "Educational Services (including private, state, and local)", 3, "61--62",
     "Educational Services", "000000", "All Occupations", 0, False, False),
    (2012, "611005", "Educational Services, Privately Owned", 4, "61--62",
     "Educational Services", "000000", "All Occupations", 0, False, False),
    (2012, "611405", "Business schools and computer and management training, Privately Owned", 5,
     "61--62", "Educational Services", "000000", "All Occupations", 0, False, False),
    (2012, "72--73", "Accommodation and Food Services", 2, "72--73",
     "Accommodation and Food Services", "000000", "All Occupations", 0, False, False),
    (2012, "722511", "Full-Service Restaurants", 5, "72--73",
     "Accommodation and Food Services", "000000", "All Occupations", 0, False, False),
    # 2017: each repeated row once, the broad-and-detailed occupation as detailed
    (2017, "000000", "Cross-industry", 0, "00--01", "Cross-industry",
     "000000", "All Occupations", 0, False, False),
    (2017, "000000", "Cross-industry", 0, "00--01", "Cross-industry",
     "131020", "Buyers and Purchasing Agents", 3, False, False),
    (2017, "31--34", "Manufacturing", 2, "31--34", "Manufacturing",
     "000000", "All Occupations", 0, False, False),
    (2017, "3250A1", "Chemical Manufacturing (3251, 3252, 3253, and 3259 only)", 4, "31--34",
     "Manufacturing", "000000", "All Occupations", 0, False, False),
    (2017, "327000", "Nonmetallic Mineral Product Manufacturing", 3, "31--34",
     "Manufacturing", "000000", "All Occupations", 0, False, False),
    (2025, "000000", "Cross-industry", 0, "00--01", "Cross-industry",
     "000000", "All Occupations", 0, False, False),
    (2025, "000000", "Cross-industry", 0, "00--01", "Cross-industry",
     "291211", "Anesthesiologists", 3, True, True),
    (2025, "22--23", "Utilities", 2, "22--23", "Utilities",
     "000000", "All Occupations", 0, False, False),
    (2025, "221111", "Hydroelectric Power Generation", 5, "22--23", "Utilities",
     "000000", "All Occupations", 0, False, False),
    (2025, "61--62", "Educational Services", 2, "61--62", "Educational Services",
     "000000", "All Occupations", 0, False, False),
    (2025, "611002", "Educational Services, State Government Owned", 4, "61--62",
     "Educational Services", "000000", "All Occupations", 0, False, False),
]  # fmt: skip
"""The seeded oews_national rows without measures and lineage, in key order."""
GEO: list[tuple[object, ...]] = [
    (2011, "national", "0000000", "U.S.", "000000", "All Occupations", 0, False, False),
    (2011, "national", "0000000", "U.S.", "111011", "Chief Executives", 3, True, False),
    (2012, "national", "0000000", "U.S.", "000000", "All Occupations", 0, False, False),
    (2012, "metro_division", "0035644",
     "New York-White Plains-Wayne, NY-NJ Metropolitan Division",
     "151134", "Web Developers", 3, False, False),
    (2017, "national", "0000000", "U.S.", "000000", "All Occupations", 0, False, False),
    (2017, "national", "0000000", "U.S.", "131020", "Buyers and Purchasing Agents", 3,
     False, False),
    (2025, "national", "0000000", "U.S.", "000000", "All Occupations", 0, False, False),
    (2025, "national", "0000000", "U.S.", "291211", "Anesthesiologists", 3, True, True),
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
    "employment": 155495730,  # tot_emp
    "employment_rse_pct": 0.0,  # emp_prse
    "hourly_mean_wage": 33.54,  # h_mean
    "annual_mean_wage": 69770.0,  # a_mean
    "mean_wage_rse_pct": 0.1,  # mean_prse
    "hourly_p10_wage": 15.0,  # h_pct10
    "hourly_p25_wage": 18.07,  # h_pct25
    "hourly_median_wage": 24.51,  # h_median
    "hourly_p75_wage": 38.71,  # h_pct75
    "hourly_p90_wage": 61.81,  # h_pct90
    "annual_p10_wage": 31200.0,  # a_pct10
    "annual_p25_wage": 37590.0,  # a_pct25
    "annual_median_wage": 50980.0,  # a_median
    "annual_p75_wage": 80520.0,  # a_pct75
    "annual_p90_wage": 128560.0,  # a_pct90
}
"""The nation's All Occupations of May 2025, every national measure, no two values equal: no
check can see two ``OEWS_MEASURES`` entries swapped, but this can."""
CELLS: list[tuple[OewsTable, int, dict[str, str], dict[str, object]]] = [
    ("oews_national", 2025, {"industry_code": "000000", "occupation_code": "000000"}, NATION),
    (  # the nation in oews_geo: never the area-relative measures
        "oews_geo",
        2025,
        {"geo_area": "0000000", "occupation_code": "000000"},
        NATION | {"employment_per_1000_jobs": None, "location_quotient": None},
    ),
    (  # the two area-relative measures
        "oews_geo",
        2025,
        {"geo_area": "0600000", "occupation_code": "000000"},
        {"employment": 18213700, "employment_per_1000_jobs": 1000.0, "location_quotient": 1.0},
    ),
    (  # ** in one cell (employment not available) leaves the row's other cells
        "oews_national",
        2025,
        {"industry_code": "221111", "occupation_code": "000000"},
        {"employment": 3520, "hourly_mean_wage": 52.66, "employment_rse_pct": None},
    ),
    (  # #: both medians top-coded, so null with their flags true
        "oews_national",
        2025,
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
    (  # * on the hourly wages of an annual-only occupation, # on its annual p90 alone
        "oews_geo",
        2025,
        {"geo_area": "0600000", "occupation_code": "251071"},
        {
            "hourly_mean_wage": None,
            "annual_mean_wage": 151240.0,
            "annual_p90_wage": None,
            "hourly_wages_top_coded": False,
            "annual_wages_top_coded": True,
        },
    ),
    (  # *: wages not released, so null with no flag
        "oews_geo",
        2025,
        {"geo_area": "0010180", "occupation_code": "151254"},
        {"employment": 60, "hourly_mean_wage": None, "hourly_wages_top_coded": False},
    ),
    (  # a division's area-relative measures, from the 29-column workbook
        "oews_geo",
        2012,
        {"geo_area": "0035644", "occupation_code": "151134"},
        {"employment": 6540, "employment_per_1000_jobs": 1.262, "location_quotient": 1.6},
    ),
    (  # two rows of one key: the number BLS published under either group
        "oews_national",
        2017,
        {"industry_code": "000000", "occupation_code": "131020"},
        {"employment": 419650, "hourly_mean_wage": 32.27},
    ),
]
"""(table, year, key, cells): measures and flags pinned to the seeded values."""


def test_v2_declares_oews_schemas_not_null_on_all_but_the_measures(lake: Execute) -> None:
    with open_lake() as con:
        assert con.sql(
            "select table_name from duckdb_tables() "
            "where database_name = 'lake' and schema_name = 'data' "
            "and table_name like 'oews%' order by table_name"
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
    # every measure is read from a column the oldest workbook already has
    assert set(OEWS_MEASURES.values()) <= set(oews.file_schema("oe.oesm11all"))


def test_oews_years_lists_the_workbooks_bls_raw_holds(lake: Execute) -> None:
    with open_lake() as con:
        assert oews_years(con) == YEARS
    for year in YEARS:
        lake(f"drop table lake.bls.raw.oe_oesm{year % 100}all")
    with open_lake() as con, pytest.raises(ValueError, match="nothing to build"):
        oews_years(con)


def test_build_oews_lazily_builds_every_seeded_key_and_value(
    lake: Execute, raw: Mapping[str, pl.DataFrame]
) -> None:
    built: dict[tuple[OewsTable, int], pl.DataFrame] = {}
    with open_lake() as con:
        for table in OEWS_TABLES:
            for year in YEARS:
                lf = build_oews(con, table, year)
                assert isinstance(lf.to_native(), duckdb.DuckDBPyRelation)
                built[table, year] = collect(lf)
    for (table, year), got in built.items():
        measures: list[str] = [c for c in got.columns if c in OEWS_MEASURES]
        assert got.drop(measures, *LINEAGE).rows() == [
            row for row in EXPECTED[table] if row[0] == year
        ]
        assert got.columns[-3:] == list(LINEAGE)
        # the workbook's own stamps, merged rows included: May of a year is due the next April
        assert (
            got.select(LINEAGE).unique().rows()
            == raw[f"oe.oesm{year % 100}all"].select(LINEAGE).unique().rows()
        )
        assert got[EFFECTIVE_DATE].unique().to_list() == [date(year + 1, 4, 1)]
    for table, year, key, expected in CELLS:
        cells: list[dict[str, object]] = (
            built[table, year].filter(**key).select(list(expected)).to_dicts()
        )
        assert cells == [expected], key


def test_oews_checks_pass_on_the_seeded_builds(lake: Execute) -> None:
    with open_lake() as con:
        for table in OEWS_TABLES:
            for year in YEARS:  # raises unless every one holds
                oews_checks(con, table, year, build_oews(con, table, year))


def test_write_oews_refuses_a_frame_of_the_wrong_schema(lake: Execute) -> None:
    with open_lake("write") as con:
        lf = build_oews(con, "oews_geo", 2025).with_columns(nw.col("employment").cast(nw.Float64()))
        with pytest.raises(ValueError, match=r"oews_geo_stage has drifted") as e:
            write_oews(con, "oews_geo", 2025, lf)
        assert "{'employment': Float64}" in str(e.value)
        assert collect(scan(con, *OEWS_TABLES["oews_geo"])).is_empty()


def test_write_oews_replaces_its_year_idempotently_and_keeps_the_others(lake: Execute) -> None:
    with open_lake("write") as con:
        for year in (2012, 2025, 2025):
            write_oews(con, "oews_geo", year, build_oews(con, "oews_geo", year))
    lake("drop table lake.bls.raw.oe_oesm12all")  # a year that is no longer in bls.raw
    with open_lake("write") as con:
        write_oews(con, "oews_geo", 2025, build_oews(con, "oews_geo", 2025))
        written: pl.DataFrame = collect(scan(con, *OEWS_TABLES["oews_geo"]))
        built: pl.DataFrame = collect(build_oews(con, "oews_geo", 2025))
        assert (
            con.sql("select * from duckdb_tables() where table_name like '%_stage'").fetchall()
            == []
        )
    assert written["year"].value_counts(sort=True).rows() == [(2025, 7), (2012, 2)]
    assert_frame_equal(written.filter(year=2025).sort(written.columns), built.sort(built.columns))


@pytest.mark.parametrize(
    ("table", "break_raw", "offending"),
    [
        (  # an industry BLS left untitled, outside the two the build knows of
            "oews_national",
            "update lake.bls.raw.oe_oesm25all set naics_title = null where naics = '221111'",
            '"industry_code":"221111","industry_name":null,"industry_level":5',
        ),
        (  # a sector with no row of its own to take a name from
            "oews_national",
            "delete from lake.bls.raw.oe_oesm25all where naics = '22'",
            '"industry_level":5,"sector_code":"22--23","sector_name":null',
        ),
        (  # an industry outside the 20 NAICS sectors
            "oews_national",
            "update lake.bls.raw.oe_oesm25all set naics = '921111' where naics = '221111'",
            (
                '"industry_code":"921111","industry_name":"Hydroelectric Power Generation",'
                '"industry_level":5,"sector_code":null,"sector_name":null'
            ),
        ),
        (  # an o_group the build does not know
            "oews_national",
            "update lake.bls.raw.oe_oesm25all set o_group = 'line' where occ_code = '29-1211'",
            '"occupation_name":"Anesthesiologists","occupation_level":null',
        ),
        (  # an area_type the build does not know: no type, and no rule for the area's code
            "oews_geo",
            "update lake.bls.raw.oe_oesm25all set area_type = '7' where area = '66'",
            '"geo_type":null,"geo_area":null,"geo_name":"Guam"',
        ),
    ],
)
def test_a_missing_label_fails_labels_found_and_keeps_the_previous_rows(
    lake: Execute, table: OewsTable, break_raw: str, offending: str
) -> None:
    with open_lake("write") as con:
        write_oews(con, table, 2025, build_oews(con, table, 2025))
        before: pl.DataFrame = collect(scan(con, *OEWS_TABLES[table]))
    lake(break_raw)
    with open_lake("write") as con:
        with pytest.raises(AssertionError, match=rf"{table} failed check labels_found") as e:
            write_oews(con, table, 2025, build_oews(con, table, 2025))
        assert offending in str(e.value)
        assert_frame_equal(collect(scan(con, *OEWS_TABLES[table])), before, check_row_order=False)


@pytest.mark.parametrize(
    ("table", "effective", "key"),
    [
        ("oews_national", "2026-05-01", '"industry_code":"000000","occupation_code":"000000"'),
        ("oews_geo", "2025-04-01", '"geo_area":"0000000","occupation_code":"000000"'),  # the year
        ("oews_geo", "2026-04-02", '"geo_area":"0000000","occupation_code":"000000"'),
    ],
)
def test_an_effective_date_that_is_not_the_next_april_fails_effective_matches_period(
    lake: Execute, table: OewsTable, effective: str, key: str
) -> None:
    lake(  # both from this module's literals
        f"update lake.bls.raw.oe_oesm25all set {EFFECTIVE_DATE} = date '{effective}'"  # noqa: S608
    )
    with open_lake("write") as con:
        with pytest.raises(
            AssertionError, match=rf"{table} failed check effective_matches_period"
        ) as e:
            write_oews(con, table, 2025, build_oews(con, table, 2025))
        assert f'{{"year":2025,{key},"{EFFECTIVE_DATE}":"{effective}"}}' in str(e.value)
        assert collect(scan(con, *OEWS_TABLES[table])).is_empty()


def test_v2_not_null_still_refuses_a_null_label(lake: Execute) -> None:
    with open_lake("write") as con:  # the backstop under labels_found, for any other writer
        write_oews(con, "oews_geo", 2025, build_oews(con, "oews_geo", 2025))
        with pytest.raises(duckdb.ConstraintException, match=r"NOT NULL .*oews_geo\.geo_name$"):
            con.execute(
                "insert into lake.bls.data.oews_geo by name "
                "select * replace (null as geo_name) from lake.bls.data.oews_geo"
            )
        assert len(collect(scan(con, *OEWS_TABLES["oews_geo"]))) == 7


@pytest.mark.parametrize(
    ("table", "tamper", "offending"),
    [
        (  # the two rows of one key publish different numbers: max would pick one
            "oews_national",
            "update lake.bls.raw.oe_oesm17all set tot_emp = '419000' where tot_emp = '**'",
            (
                '{"year":2017,"industry_code":"000000","occupation_code":"131020",'
                '"problem":"its rows in bls.raw differ"}'
            ),
        ),
        (  # ... or different names
            "oews_geo",
            "update lake.bls.raw.oe_oesm17all set occ_title = 'Buyers' where o_group = 'broad'",
            (
                '{"year":2017,"geo_area":"0000000","occupation_code":"131020",'
                '"problem":"its rows in bls.raw differ"}'
            ),
        ),
    ],
)
def test_rows_of_one_key_that_differ_fail_rows_reconcile(
    lake: Execute, table: OewsTable, tamper: str, offending: str
) -> None:
    lake(tamper)
    with open_lake("write") as con:
        with pytest.raises(AssertionError, match=rf"{table} failed check rows_reconcile") as e:
            write_oews(con, table, 2017, build_oews(con, table, 2017))
        assert str(e.value).endswith(f"\n{offending}\n")
        assert collect(scan(con, *OEWS_TABLES[table])).is_empty()


def test_rows_reconcile_refuses_a_frame_that_is_not_the_years_build(lake: Execute) -> None:
    with open_lake("write") as con:
        with pytest.raises(AssertionError, match="oews_geo failed check rows_reconcile") as e:
            write_oews(con, "oews_geo", 2012, build_oews(con, "oews_geo", 2011))
        assert str(e.value).endswith(
            '{"year":2011,"geo_area":"0000000","occupation_code":"000000",'
            '"problem":"built, not in bls.raw"}\n'
            '{"year":2011,"geo_area":"0000000","occupation_code":"111011",'
            '"problem":"built, not in bls.raw"}\n'
            '{"year":2012,"geo_area":"0000000","occupation_code":"000000",'
            '"problem":"in bls.raw, not built"}\n'
            '{"year":2012,"geo_area":"0035644","occupation_code":"151134",'
            '"problem":"in bls.raw, not built"}\n'
        )
        filtered = build_oews(con, "oews_geo", 2012).filter(nw.col("geo_type") == "national")
        with pytest.raises(AssertionError, match=r'"0035644".*"in bls\.raw, not built"'):
            write_oews(con, "oews_geo", 2012, filtered)
        assert collect(scan(con, *OEWS_TABLES["oews_geo"])).is_empty()


def test_a_sector_with_two_titles_fails_unique_key(lake: Execute) -> None:
    lake(  # a second Utilities row under another title: two names for every industry of sector 22
        "insert into lake.bls.raw.oe_oesm25all select * replace "
        "('Power' as naics_title, '11-0000' as occ_code) "
        "from lake.bls.raw.oe_oesm25all where naics = '22'"
    )
    with open_lake("write") as con:
        with pytest.raises(AssertionError, match="oews_national failed check unique_key") as e:
            write_oews(con, "oews_national", 2025, build_oews(con, "oews_national", 2025))
        assert '"industry_code":"221111","occupation_code":"000000","rows":2}' in str(e.value)
        assert collect(scan(con, *OEWS_TABLES["oews_national"])).is_empty()
        assert (
            con.sql("select * from duckdb_tables() where table_name like '%_stage'").fetchall()
            == []
        )


def test_a_cell_that_is_neither_a_number_nor_a_known_marker_fails_the_write(lake: Execute) -> None:
    lake("update lake.bls.raw.oe_oesm25all set h_mean = '***' where h_mean = '*'")
    with open_lake("write") as con:
        with pytest.raises(duckdb.ConversionException, match=r"\*\*\*"):
            write_oews(con, "oews_geo", 2025, build_oews(con, "oews_geo", 2025))
        assert collect(scan(con, *OEWS_TABLES["oews_geo"])).is_empty()
        # the transaction rolled back: the connection is still usable, and nothing is staged
        write_oews(con, "oews_national", 2025, build_oews(con, "oews_national", 2025))


def test_write_oews_refuses_an_empty_build(lake: Execute) -> None:
    lake("delete from lake.bls.raw.oe_oesm25all where area_type = '1'")  # no national row
    with open_lake("write") as con:
        with pytest.raises(ValueError, match="nothing to write"):
            write_oews(con, "oews_national", 2025, build_oews(con, "oews_national", 2025))
        assert collect(scan(con, *OEWS_TABLES["oews_national"])).is_empty()
