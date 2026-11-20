"""The seven OEWS workbook tables: V10, the lazy polars build over the seeded workbooks, the checks
and the write."""

from collections.abc import Callable, Mapping
from datetime import date

import polars as pl
import pytest
from polars.testing import assert_frame_equal

from dd_clean._polars import verified
from dd_clean.bls._oews import (
    OEWS_MEASURES,
    OEWS_TABLES,
    OewsYearTable,
    build_oews,
    oews_checks,
    oews_years,
    write_oews,
)
from dd_scrape.bls import oews
from duckdata import EFFECTIVE_DATE, LINEAGE, open_lake, tables

type Execute = Callable[[str], None]

YEARS: list[int] = [2011, 2012, 2017, 2025]
"""The years the seeded lake holds a workbook for."""
EDU: str = "Educational Services"
CA: tuple[str, str] = ("06", "California")
ALL: tuple[str, str, str] = ("00-0000", "All Occupations", "total")
NONMETRO: tuple[str, str, str] = (
    "3900002",
    "North Northeastern Ohio nonmetropolitan area (noncontiguous)",
    "39",
)
DIVISION: tuple[str, str] = ("35644", "New York-White Plains-Wayne, NY-NJ Metropolitan Division")
EXPECTED: Mapping[OewsYearTable, list[tuple[object, ...]]] = {
    # without measures and lineage, in key order: year, methodology_code, the table's dimensions,
    # occupation code / name / group, the two top-code flags
    "oews.national_occupation": [
        (2011, "D11", *ALL, False, False),
        # 2011: a blank o_group is a detailed occupation
        (2011, "D11", "11-1011", "Chief Executives", "detailed", True, False),
        (2012, "D12", *ALL, False, False),
        (2017, "D17", *ALL, False, False),
        # 2017: listed as broad and detailed, merged as detailed
        (2017, "D17", "13-1020", "Buyers and Purchasing Agents", "detailed", False, False),
        (2025, "M25", *ALL, False, False),
        (2025, "M25", "29-1211", "Anesthesiologists", "detailed", True, True),
    ],
    "oews.national_industry": [  # + naics_code, industry_name, industry_level, sector code, name
        (2011, "D11", "48-49", "Transportation and Warehousing", "sector",
         "48-49", "Transportation and Warehousing", *ALL, False, False),
        # untitled in its workbook: the 2012 title
        (2011, "D11", "491100", "Postal Service (federal government)", "naics4",
         "48-49", "Transportation and Warehousing", *ALL, False, False),
        (2012, "D12", "61", EDU, "sector", "61", EDU, *ALL, False, False),
        (2012, "D12", "611000", "Educational Services (including private, state, and local)",
         "naics3", "61", EDU, *ALL, False, False),
        (2012, "D12", "611400", "Business Schools and Computer and Management Training", "naics4",
         "61", EDU, *ALL, False, False),
        (2012, "D12", "72", "Accommodation and Food Services", "sector",
         "72", "Accommodation and Food Services", *ALL, False, False),
        (2012, "D12", "722511", "Full-Service Restaurants", "naics6",
         "72", "Accommodation and Food Services", *ALL, False, False),
        (2017, "D17", "31-33", "Manufacturing", "sector", "31-33", "Manufacturing",
         *ALL, False, False),
        # an OEWS group of 4-digit industries, and a 3-digit industry listed as 4-digit too
        (2017, "D17", "3250A1", "Chemical Manufacturing (3251, 3252, 3253, and 3259 only)",
         "naics4", "31-33", "Manufacturing", *ALL, False, False),
        (2017, "D17", "327000", "Nonmetallic Mineral Product Manufacturing", "naics3",
         "31-33", "Manufacturing", *ALL, False, False),
        (2025, "M25", "22", "Utilities", "sector", "22", "Utilities", *ALL, False, False),
        (2025, "M25", "221110", "Electric Power Generation", "naics5", "22", "Utilities",
         *ALL, False, False),
        (2025, "M25", "221111", "Hydroelectric Power Generation", "naics6", "22", "Utilities",
         *ALL, False, False),
        (2025, "M25", "61", EDU, "sector", "61", EDU, *ALL, False, False),
        (2025, "M25", "611000", EDU, "naics3", "61", EDU, *ALL, False, False),
        (2025, "M25", "62", "Health Care and Social Assistance", "sector",
         "62", "Health Care and Social Assistance", *ALL, False, False),
        (2025, "M25", "622000", "Hospitals", "naics3", "62", "Health Care and Social Assistance",
         *ALL, False, False),
    ],
    "oews.national_ownership": [  # + naics_code, the all-owner industry_name, ownership
        (2011, "D11", "000000", "Cross-industry", "state",
         "11-1011", "Chief Executives", "detailed", False, False),
        # own_code 5 on a split: its own title names the owner, the all-owner one does not
        (2012, "D12", "611000", "Educational Services (including private, state, and local)",
         "private", *ALL, False, False),
        (2012, "D12", "611400", "Business Schools and Computer and Management Training",
         "private", *ALL, False, False),
        (2017, "D17", "000000", "Cross-industry", "state", *ALL, False, False),
        *(
            (2025, "M25", "000000", "Cross-industry", owner, *ALL, False, False)
            for owner in ("federal", "government", "local", "private", "state")
        ),
        (2025, "M25", "611000", EDU, "state", *ALL, False, False),  # own_code 2
        (2025, "M25", "622000", "Hospitals", "local", *ALL, False, False),  # own_code 3
    ],
    "oews.state": [
        (2011, "D11", *CA, *ALL, False, False),
        (2012, "D12", *CA, *ALL, False, False),
        (2017, "D17", *CA, *ALL, False, False),
        (2025, "M25", *CA, *ALL, False, False),
        (2025, "M25", *CA, "25-1071", "Health Specialties Teachers, Postsecondary", "detailed",
         False, True),
        (2025, "M25", "66", "Guam", *ALL, False, False),  # a territory
    ],
    "oews.metro": [  # + area_vintage
        (2011, "D11", 2011, "44700", "Stockton, CA", *ALL, False, False),
        (2012, "D12", 2011, "44700", "Stockton, CA", *ALL, False, False),
        (2017, "D17", 2015, "44700", "Stockton-Lodi, CA", *ALL, False, False),
        (2025, "M25", 2024, "10180", "Abilene, TX", "15-1254", "Web Developers", "detailed",
         False, False),
    ],
    "oews.metro_division": [
        (2011, "D11", 2011, *DIVISION, *ALL, False, False),
        (2012, "D12", 2011, *DIVISION, "15-1134", "Web Developers", "detailed", False, False),
        (2017, "D17", 2015, *DIVISION, *ALL, False, False),
    ],
    "oews.nonmetro": [  # + its state's FIPS
        (year, code, vintage, *NONMETRO, *ALL, False, False)
        for year, code, vintage in (
            (2011, "D11", 2011),
            (2012, "D12", 2011),
            (2017, "D17", 2015),
            (2025, "M25", 2024),
        )
    ],
}  # fmt: skip
"""The seeded rows of each table without measures and lineage, in key order."""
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
CELLS: list[tuple[OewsYearTable, dict[str, object], dict[str, object]]] = [
    ("oews.national_occupation", {"year": 2025, "occupation_code": "00-0000"}, NATION),
    (  # the two area-relative measures
        "oews.state",
        {"year": 2025, "state_fips": "06", "occupation_code": "00-0000"},
        {"employment": 18213700, "employment_per_1000_jobs": 1000.0, "location_quotient": 1.0},
    ),
    (  # ** in one cell (employment not available) leaves the row's other cells; pct_total
        "oews.national_industry",
        {"year": 2025, "naics_code": "221111", "occupation_code": "00-0000"},
        {
            "employment": 3520,
            "hourly_mean_wage": 52.66,
            "employment_rse_pct": None,
            "pct_of_industry_employment": 100.0,
        },
    ),
    (  # #: both medians top-coded, so null with their flags true
        "oews.national_occupation",
        {"year": 2025, "occupation_code": "29-1211"},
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
        "oews.state",
        {"year": 2025, "state_fips": "06", "occupation_code": "25-1071"},
        {
            "hourly_mean_wage": None,
            "annual_mean_wage": 151240.0,
            "annual_p90_wage": None,
            "hourly_wages_top_coded": False,
            "annual_wages_top_coded": True,
        },
    ),
    (  # *: wages not released, so null with no flag
        "oews.metro",
        {"year": 2025, "metro_code": "10180", "occupation_code": "15-1254"},
        {"employment": 60, "hourly_mean_wage": None, "hourly_wages_top_coded": False},
    ),
    (  # mean_prse -100: a placeholder for "no relative standard error", null as * is
        "oews.metro",
        {"year": 2012, "metro_code": "44700"},
        {"employment": 191840, "hourly_mean_wage": 21.07, "mean_wage_rse_pct": None},
    ),
    (  # a division's area-relative measures, from the 29-column workbook
        "oews.metro_division",
        {"year": 2012, "division_code": "35644", "occupation_code": "15-1134"},
        {"employment": 6540, "employment_per_1000_jobs": 1.262, "location_quotient": 1.6},
    ),
    (  # two rows of one key: the number BLS published under either group
        "oews.national_occupation",
        {"year": 2017, "occupation_code": "13-1020"},
        {"employment": 419650, "hourly_mean_wage": 32.27},
    ),
    (  # a placeholder BLS published instead of a count: kept as published
        "oews.national_ownership",
        {"year": 2011, "ownership": "state", "occupation_code": "11-1011"},
        {"employment": 99999},
    ),
    *(  # private + government is every job, federal + state + local is government
        (
            "oews.national_ownership",
            {"year": 2025, "naics_code": "000000", "ownership": owner},
            {"employment": employment, "pct_of_industry_employment": None},
        )
        for owner, employment in (
            ("private", 132782040),
            ("government", 22713690),
            ("federal", 2775480),
            ("state", 4795000),
            ("local", 15143210),
        )
    ),
    (
        "oews.national_ownership",
        {"year": 2025, "naics_code": "611000", "ownership": "state"},
        {"employment": 2640550, "pct_of_industry_employment": 100.0},
    ),
]
"""(table, filter, cells): measures and flags pinned to the seeded values."""


def test_v10_declares_the_seven_schemas_not_null_on_all_but_the_measures(lake: Execute) -> None:
    with open_lake() as con:
        assert {t.rpartition(".")[2] for t in OEWS_TABLES} <= set(tables(con, "data", "bls.oews"))
        for target, schema, _ in OEWS_TABLES.values():
            verified(con, target, schema)  # raises unless names, order and dtypes are schema's
            nullable: list[tuple[str, bool]] = con.sql(  # the full path: oews is a schema twice
                f"select column_name, \"null\" = 'YES' from (describe {target})"  # noqa: S608
            ).fetchall()
            assert nullable == [(c, c in OEWS_MEASURES) for c in schema]
    # every measure is read from a column the oldest workbook already has
    assert set(OEWS_MEASURES.values()) <= set(oews.file_schema("oe.oesm11all"))


def test_oews_years_lists_the_workbooks_raw_bls_oews_holds(lake: Execute) -> None:
    with open_lake() as con:
        assert oews_years(con, "oews.state") == YEARS
        assert oews_years(con, "oews.metro_division") == [2011, 2012, 2017]
    for year in YEARS:
        lake(f"drop table lake.raw.bls.oews.oesm{year % 100}all")
    with open_lake() as con, pytest.raises(ValueError, match="nothing to build"):
        oews_years(con, "oews.state")


def test_build_oews_builds_every_seeded_key_label_and_value_and_passes_its_checks(
    lake: Execute, raw: Mapping[str, pl.DataFrame]
) -> None:
    built: dict[OewsYearTable, pl.DataFrame] = {}
    with open_lake() as con:
        for table in OEWS_TABLES:
            frames: list[pl.DataFrame] = []
            for year in oews_years(con, table):
                lf: pl.LazyFrame = build_oews(con, table, year)
                assert lf.collect_schema() == OEWS_TABLES[table].schema
                frames.append(lf.collect())
                oews_checks(con, table, year, frames[-1])  # raises unless every one holds
                assert (  # the workbook's own stamps: May of a year is due the next April
                    frames[-1].select(LINEAGE).unique().rows()
                    == raw[f"oe.oesm{year % 100}all"].select(LINEAGE).unique().rows()
                )
                assert frames[-1][EFFECTIVE_DATE].unique().to_list() == [date(year + 1, 4, 1)]
            built[table] = pl.concat(frames)
    for table, got in built.items():
        measures: list[str] = [c for c in got.columns if c in OEWS_MEASURES]
        assert got.drop(*measures, *LINEAGE).rows() == EXPECTED[table], table
    for table, where, expected in CELLS:
        assert built[table].filter(**where).select(list(expected)).to_dicts() == [expected], where


def test_write_oews_replaces_its_year_idempotently_and_keeps_the_others(lake: Execute) -> None:
    table: OewsYearTable = "oews.state"
    target, schema, _ = OEWS_TABLES[table]
    with open_lake("write") as con:
        assert [
            write_oews(con, table, y, build_oews(con, table, y)) for y in (2012, 2025, 2025)
        ] == [1, 3, 3]
    lake("drop table lake.raw.bls.oews.oesm12all")  # a year that is no longer in raw.bls.oews
    with open_lake("write") as con:
        write_oews(con, table, 2025, build_oews(con, table, 2025))
        written: pl.DataFrame = pl.DataFrame(verified(con, target, schema))
        built: pl.DataFrame = build_oews(con, table, 2025).collect()
    assert written["year"].value_counts(sort=True).rows() == [(2025, 3), (2012, 1)]
    assert_frame_equal(written.filter(year=2025).sort(OEWS_TABLES[table].key), built)


@pytest.mark.parametrize(
    ("built", "break_raw", "check", "offending"),
    [
        (  # an industry BLS left untitled, outside the two the build knows of
            ("oews.national_industry", 2025),
            "update lake.raw.bls.oews.oesm25all set naics_title = null where naics = '221111'",
            "labels_found",
            '"naics_code":"221111","industry_name":null,"industry_level":"naics6"',
        ),
        (  # a sector with no row of its own to take a name from
            ("oews.national_industry", 2025),
            "delete from lake.raw.bls.oews.oesm25all where naics = '22'",
            "labels_found",
            '"industry_level":"naics5","sector_code":null,"sector_name":null',
        ),
        (  # an o_group the build does not know
            ("oews.national_occupation", 2025),
            "update lake.raw.bls.oews.oesm25all set o_group = 'line' where occ_code = '29-1211'",
            "labels_found",
            '"occupation_name":"Anesthesiologists","occupation_group":null',
        ),
        (  # an industry split by an owner of a 611 / 622 industry with no all-owner row
            ("oews.national_ownership", 2025),
            "delete from lake.raw.bls.oews.oesm25all where naics = '622000' and own_code = '235'",
            "labels_found",
            '"naics_code":"622000","industry_name":null,"ownership":"local"',
        ),
        (  # an area code of another shape than its area_type's
            ("oews.state", 2025),
            "update lake.raw.bls.oews.oesm25all set area = '6' where area = '66'",
            "labels_found",
            '"state_fips":null,"state_name":"Guam"',
        ),
        (  # an area row that is not cross-industry: industry detail is national only
            ("oews.nonmetro", 2025),
            "update lake.raw.bls.oews.oesm25all set naics = '611000' where area_type = '6'",
            "labels_found",
            '"nonmetro_code":null,"nonmetro_name":"North Northeastern Ohio',
        ),
        (  # the two rows of one key publish different numbers: max would pick one
            ("oews.national_occupation", 2017),
            "update lake.raw.bls.oews.oesm17all set tot_emp = '419000' where tot_emp = '**'",
            "rows_reconcile",
            '{"year":2017,"occupation_code":"13-1020","problem":"its rows in raw.bls.oews differ"}',
        ),
        (  # ... or different names
            ("oews.national_occupation", 2017),
            "update lake.raw.bls.oews.oesm17all set occ_title = 'Buyers' where o_group = 'broad'",
            "rows_reconcile",
            '{"year":2017,"occupation_code":"13-1020","problem":"its rows in raw.bls.oews differ"}',
        ),
        (  # ... or one is top-coded where the other has a number
            ("oews.national_occupation", 2017),
            "update lake.raw.bls.oews.oesm17all set h_pct90 = '#' where o_group = 'broad'",
            "rows_reconcile",
            '{"year":2017,"occupation_code":"13-1020","problem":"its rows in raw.bls.oews differ"}',
        ),
        (  # a row of an area_type no table takes fails every table's year
            ("oews.national_industry", 2012),
            "update lake.raw.bls.oews.oesm12all set area_type = '7' where area_type = '5'",
            "rows_reconcile",
            (
                '"naics_code":"area 35644 of area_type 7","occupation_code":"15-1134",'
                '"problem":"in raw.bls.oews, of an area_type no table takes"'
            ),
        ),
        (  # divisions end with May 2017: one in a later workbook has no table
            ("oews.state", 2025),
            "update lake.raw.bls.oews.oesm25all set area_type = '5' where area = '10180'",
            "rows_reconcile",
            '"state_fips":"area 10180 of area_type 5"',
        ),
        (  # a workbook stamped under another year's name
            ("oews.metro", 2025),
            f"update lake.raw.bls.oews.oesm25all set {EFFECTIVE_DATE} = date '2025-04-01'",  # noqa: S608
            "effective_matches_period",
            (
                f'{{"year":2025,"metro_code":"10180","occupation_code":"15-1254",'
                f'"{EFFECTIVE_DATE}":"2025-04-01"}}'
            ),
        ),
    ],
)
def test_a_broken_invariant_fails_its_check_and_keeps_the_previous_rows(
    lake: Execute, built: tuple[OewsYearTable, int], break_raw: str, check: str, offending: str
) -> None:
    table, year = built
    target, schema, _ = OEWS_TABLES[table]
    with open_lake("write") as con:
        write_oews(con, table, year, build_oews(con, table, year))
        before: pl.DataFrame = pl.DataFrame(verified(con, target, schema))
    lake(break_raw)
    with open_lake("write") as con:
        with pytest.raises(AssertionError, match=rf"{table} failed check {check}") as e:
            write_oews(con, table, year, build_oews(con, table, year))
        assert offending in str(e.value)
        assert_frame_equal(pl.DataFrame(verified(con, target, schema)), before)


def test_a_year_past_the_last_verified_one_fails_labels_found(lake: Execute) -> None:
    lake("create table lake.raw.bls.oews.oesm26all as from lake.raw.bls.oews.oesm25all")
    with open_lake("write") as con:
        assert oews_years(con, "oews.metro") == [*YEARS, 2026]
        built: pl.DataFrame = build_oews(con, "oews.metro", 2026).collect()
        assert built.select("methodology_code", "area_vintage").unique().rows() == [(None, None)]
        with pytest.raises(AssertionError, match=r"oews\.metro failed check labels_found") as e:
            write_oews(con, "oews.metro", 2026, build_oews(con, "oews.metro", 2026))
        assert '{"year":2026,"methodology_code":null,"area_vintage":null' in str(e.value)


def test_rows_reconcile_refuses_a_frame_that_is_not_the_years_build(lake: Execute) -> None:
    with open_lake("write") as con:
        with pytest.raises(AssertionError, match=r"oews\.state failed check rows_reconcile") as e:
            write_oews(con, "oews.state", 2012, build_oews(con, "oews.state", 2011))
        assert str(e.value).endswith(
            '{"year":2011,"state_fips":"06","occupation_code":"00-0000",'
            '"problem":"built, not in raw.bls.oews"}\n'
            '{"year":2012,"state_fips":"06","occupation_code":"00-0000",'
            '"problem":"in raw.bls.oews, not built"}\n'
        )
        filtered = build_oews(con, "oews.state", 2025).filter(pl.col("state_fips") == "06")
        with pytest.raises(AssertionError, match=r'"66".*"in raw\.bls\.oews, not built"'):
            write_oews(con, "oews.state", 2025, filtered)
        target, schema, _ = OEWS_TABLES["oews.state"]
        assert pl.DataFrame(verified(con, target, schema)).is_empty()


def test_write_oews_refuses_a_drifted_frame_an_empty_build_and_a_cell_that_is_no_number(
    lake: Execute,
) -> None:
    target, schema, _ = OEWS_TABLES["oews.metro"]
    lake("update lake.raw.bls.oews.oesm25all set h_mean = '***' where h_mean = '*'")
    lake("delete from lake.raw.bls.oews.oesm17all where area_type = '4'")
    with open_lake("write") as con:
        drifted = build_oews(con, "oews.metro", 2012).with_columns(pl.col("employment") * 1.0)
        with pytest.raises(ValueError, match=r"oews\.metro: the build has drifted") as e:
            write_oews(con, "oews.metro", 2012, drifted)
        assert "'employment': Float64" in str(e.value)
        with pytest.raises(ValueError, match="nothing to write"):
            write_oews(con, "oews.metro", 2017, build_oews(con, "oews.metro", 2017))
        with pytest.raises(pl.exceptions.InvalidOperationError, match=r"\*\*\*"):
            write_oews(con, "oews.metro", 2025, build_oews(con, "oews.metro", 2025))
        assert pl.DataFrame(verified(con, target, schema)).is_empty()
        # nothing was left open: the connection still writes
        assert write_oews(con, "oews.metro", 2012, build_oews(con, "oews.metro", 2012)) == 1
