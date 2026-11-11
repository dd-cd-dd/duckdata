"""The CES tables: V6, the measure map, the lazy build over a seeded lake, the checks, the write."""

from collections.abc import Callable, Mapping
from datetime import date

import duckdb
import narwhals as nw
import polars as pl
import pytest
from polars.testing import assert_frame_equal

from dd_clean import cli
from dd_clean.bls import (
    CES_COUNTS,
    CES_FILES,
    CES_MEASURES,
    CES_NULLABLE,
    CES_TABLES,
    CesTable,
    build_ces,
    ces_checks,
    collect,
    scan,
    write_ces,
)
from dd_scrape.bls import CE, LINEAGE_SCHEMA
from duckdata import AS_AT_DATE, EFFECTIVE_DATE, LINEAGE, SOURCED_AT, open_lake

type Execute = Callable[[str], None]

HEALTH: str = "Private education and health services"
MONTHLY: list[tuple[object, ...]] = [
    (2025, date(2025, 10, 1), "05000000", "Total private", 1, "05", "Total private", None,
     True, False),
    (2026, date(2026, 8, 1), "30000000", "Manufacturing", 2, "30", "Manufacturing", None,
     False, False),
    (2026, date(2026, 8, 1), "30000000", "Manufacturing", 2, "30", "Manufacturing", None,
     True, False),
    (2026, date(2026, 8, 1), "65621100", "Offices of physicians", 5, "65", HEALTH, "6211",
     True, False),
    (2026, date(2026, 10, 1), "00000000", "Total nonfarm", 0, "00", "Total nonfarm", None,
     False, True),
    (2026, date(2026, 10, 1), "00000000", "Total nonfarm", 0, "00", "Total nonfarm", None,
     True, True),
]  # fmt: skip
"""The seeded ces_monthly rows without measures and lineage, in key order: the period, the six
industry columns, ``seasonally_adjusted``, ``preliminary``. No row for 2026-09, whose one
observation is a data type without a column."""
ANNUAL: list[tuple[object, ...]] = [
    (2025, "05000000", "Total private", 1, "05", "Total private", None),
    (2025, "65621100", "Offices of physicians", 5, "65", HEALTH, "6211"),
]
"""The seeded ces_annual rows without measures and lineage, in key order."""
MANUFACTURING: dict[str, object] = {
    "employment": 12_649_000,  # 01, x 1,000
    "women_employment": 3_631_000,  # 10
    "production_employment": 8_756_000,  # 06
    "avg_weekly_hours": 40.6,  # 02
    "avg_weekly_overtime_hours": 3.1,  # 04
    "avg_hourly_earnings": 36.93,  # 03
    "avg_hourly_earnings_excl_overtime": 35.57,  # 15
    "avg_weekly_earnings": 1499.36,  # 11
    "real_avg_hourly_earnings": 11.05,  # 13
    "real_avg_weekly_earnings": 448.73,  # 12
    "aggregate_weekly_hours": 513_549_000,  # 56
    "aggregate_weekly_overtime_hours": 39_212_000,  # 58
    "aggregate_weekly_payrolls": 18_965_365_000,  # 57
    "aggregate_weekly_hours_index_2007": 92.4,  # 16
    "aggregate_weekly_payrolls_index_2007": 158.8,  # 17
    "production_avg_weekly_hours": 41.8,  # 07
    "production_avg_weekly_overtime_hours": 4.1,  # 09
    "production_avg_hourly_earnings": 30.38,  # 08
    "production_avg_hourly_earnings_excl_overtime": 28.96,  # 33
    "production_avg_weekly_earnings": 1269.88,  # 30
    "production_real_avg_hourly_earnings": 9.28,  # 32
    "production_real_avg_weekly_earnings": 387.89,  # 31
    "production_aggregate_weekly_hours": 366_001_000,  # 81
    "production_aggregate_weekly_overtime_hours": 35_900_000,  # 83
    "production_aggregate_weekly_payrolls": 11_119_110_000,  # 82
    "production_aggregate_weekly_hours_index_2002": 84.0,  # 34
    "production_aggregate_weekly_payrolls_index_2002": 166.9,  # 35
}
"""Manufacturing, adjusted, August 2026: every measure, no two values equal. The reconciliation
only counts, so it cannot see two ``CES_MEASURES`` entries swapped, but this can."""
EXPECTED: Mapping[CesTable, tuple[list[tuple[object, ...]], list[dict[str, object]]]] = {
    "ces_monthly": (
        MONTHLY,
        [
            {"employment": 135_018_000},  # its two real earnings are -, footnote A: null
            {"employment": 12_715_000, "production_employment": 8_799_000},
            MANUFACTURING,
            {"employment": 3_058_800, "women_employment": 2_430_300},  # 3058.8 thousand
            {"employment": 160_277_000},
            {"employment": 159_293_000},
        ],
    ),
    "ces_annual": (
        ANNUAL,
        [
            {
                "employment": 134_948_000,
                "avg_weekly_hours": 34.3,
                "avg_hourly_earnings": 36.45,
                "avg_weekly_earnings": 1248.86,
                "real_avg_hourly_earnings": 11.31,
                "real_avg_weekly_earnings": 387.63,
                "aggregate_weekly_payrolls": 168_530_592_000,
            },
            {"employment": 3_008_800},
        ],
    ),
}
"""Table -> its seeded rows and, row by row, their non-null measures: every other is null."""
EFFECTIVE: Mapping[CesTable, list[date]] = {
    "ces_monthly": [
        date(2025, 11, 1),
        *[date(2026, 9, 1)] * 3,
        date(2026, 11, 1),
        date(2026, 11, 1),
    ],
    "ces_annual": [date(2026, 1, 1), date(2026, 1, 1)],
}
"""Table -> the ``dd_effective_date`` of its seeded rows, row by row: the month after the row's
reference month, and January 2026 for an annual average of 2025."""


def test_v6_declares_ces_schemas_not_null_on_all_but_ces_nullable(lake: Execute) -> None:
    with open_lake() as con:
        assert con.sql(
            "select table_name from duckdb_tables() where database_name = 'lake' "
            "and schema_name = 'data' and table_name like 'ces%' order by table_name"
        ).fetchall() == [("ces_annual",), ("ces_monthly",)]
        for table in CES_TABLES:
            scan(con, *CES_TABLES[table])  # raises unless names, order and dtypes are its schema's
            nullable: list[tuple[str, bool]] = con.execute(
                "select column_name, is_nullable from duckdb_columns() "
                "where database_name = 'lake' and schema_name = 'data' and table_name = ? "
                "order by column_index",
                [table],
            ).fetchall()
            assert nullable == [(c, c in CES_NULLABLE) for c in CES_TABLES[table].schema]


def test_ces_measures_are_27_distinct_data_types_stored_whole_or_as_published() -> None:
    assert sorted(CES_MEASURES.values()) == [
        *("01", "02", "03", "04", "06", "07", "08", "09", "10", "11", "12", "13", "15", "16"),
        *("17", "30", "31", "32", "33", "34", "35", "56", "57", "58", "81", "82", "83"),
    ]
    assert set(CES_MEASURES) > CES_COUNTS
    assert set(CES_MEASURES) - CES_NULLABLE == {"employment"}  # the one measure never missing
    assert sorted(CES_MEASURES[c] for c in CES_COUNTS) == [
        *("01", "06", "10"),  # jobs
        *("56", "57", "58", "81", "82", "83"),  # aggregate hours and payrolls
    ]
    for table in CES_TABLES.values():  # both tables: every measure, in CES_MEASURES order
        measures: dict[str, nw.dtypes.DType] = {
            c: d for c, d in table.schema.items() if c in CES_MEASURES
        }
        assert list(measures) == list(CES_MEASURES)
        assert {c for c, d in measures.items() if d == nw.Int64()} == CES_COUNTS
        assert {d for c, d in measures.items() if c not in CES_COUNTS} == {nw.Float64()}
    # the production block is the all-employee block, renamed: same twelve measures, same order
    names: list[str] = list(CES_MEASURES)
    assert [f"production_{c.replace('2007', '2002')}" for c in names[3:15]] == names[15:]


def test_ces_files_are_every_default_file_in_fetch_order() -> None:
    assert list(CES_FILES) == list(CE.defaults)
    assert [t.name for t in CES_FILES.values()][-2:] == [
        "lake.bls.raw.ce_series",
        "lake.bls.raw.ce_data_0_allcesseries",
    ]


def test_every_ces_schema_ends_with_the_lineage_columns() -> None:
    for table in [*CES_FILES.values(), *CES_TABLES.values()]:
        assert list(table.schema.to_polars().items())[-3:] == list(LINEAGE_SCHEMA.items())
        assert table.schema.names()[-3:] == list(LINEAGE)


def test_build_ces_lazily_builds_every_seeded_row_and_value(
    lake: Execute, raw: Mapping[str, pl.DataFrame]
) -> None:
    stamps: list[tuple[object, ...]] = (  # one upload, one run: the same on every observation
        raw["ce.data.0.AllCESSeries"].select(AS_AT_DATE, SOURCED_AT).unique().rows()
    )
    assert len(stamps) == 1
    with open_lake() as con:
        for table, (rows, cells) in EXPECTED.items():
            lf = build_ces(con, table)
            assert isinstance(lf.to_native(), duckdb.DuckDBPyRelation)
            got: pl.DataFrame = collect(lf)
            assert got.schema == CES_TABLES[table].schema.to_polars()
            assert got.columns[-3:] == list(LINEAGE)
            assert got.drop(*CES_MEASURES, *LINEAGE).rows() == rows
            assert got.select(*CES_MEASURES).to_dicts() == [
                {**dict.fromkeys(CES_MEASURES), **row} for row in cells
            ]
            assert got[EFFECTIVE_DATE].to_list() == EFFECTIVE[table]
            assert got.select(AS_AT_DATE, SOURCED_AT).unique().rows() == stamps


def test_ces_checks_pass_on_the_seeded_builds(lake: Execute) -> None:
    with open_lake() as con:
        for table in CES_TABLES:
            ces_checks(con, table, build_ces(con, table))  # raises unless every one holds


def test_write_ces_refuses_a_frame_of_the_wrong_schema(lake: Execute) -> None:
    with open_lake("write") as con:
        lf = build_ces(con, "ces_annual").with_columns(nw.col("employment").cast(nw.Float64()))
        with pytest.raises(ValueError, match=r"ces_annual_stage has drifted") as e:
            write_ces(con, "ces_annual", lf)
        assert "{'employment': Float64}" in str(e.value)
        assert collect(scan(con, *CES_TABLES["ces_annual"])).is_empty()


@pytest.mark.parametrize("table", ["ces_monthly", "ces_annual"])
def test_write_ces_replaces_the_whole_table_idempotently(lake: Execute, table: CesTable) -> None:
    with open_lake("write") as con:
        write_ces(con, table, build_ces(con, table))
    lake(  # a year bls.raw no longer holds: unlike OEWS it goes, a CES table being one vintage
        f"insert into lake.bls.data.{table} by name "  # noqa: S608
        f"select 2024::smallint as year, * exclude (year) from lake.bls.data.{table} limit 1"
    )
    with open_lake("write") as con:
        for _ in range(2):
            write_ces(con, table, build_ces(con, table))
        assert_frame_equal(
            collect(scan(con, *CES_TABLES[table])),
            collect(build_ces(con, table)),
            check_row_order=False,
        )
        assert (
            con.sql("select * from duckdb_tables() where table_name like '%_stage'").fetchall()
            == []
        )


@pytest.mark.parametrize(
    ("table", "break_raw", "offending"),
    [
        (
            "ces_monthly",
            "delete from lake.bls.raw.ce_industry where industry_code = '65621100'",
            (
                '"date":"2026-08-01","industry_code":"65621100","industry_name":null,'
                '"industry_level":null,"supersector_code":"65","supersector_name":"Private'
            ),
        ),
        (
            "ces_annual",
            "delete from lake.bls.raw.ce_supersector where supersector_code = '65'",
            '"industry_level":5,"supersector_code":"65","supersector_name":null',
        ),
        (  # a seasonal code that is neither S nor U
            "ces_monthly",
            (
                "update lake.bls.raw.ce_data_0_allcesseries set series_id = 'CEX' || "
                "substr(series_id, 4) where series_id like 'CES65621100%'"
            ),
            '"supersector_name":"Private education and health services","seasonally_adjusted":null',
        ),
        (  # a row of other measures without employment: BLS has never published one
            "ces_monthly",
            "delete from lake.bls.raw.ce_data_0_allcesseries where series_id = 'CES6562110001'",
            (
                '"date":"2026-08-01","industry_code":"65621100","industry_name":"Offices of '
                'physicians","industry_level":5,"supersector_code":"65","supersector_name":'
                f'"{HEALTH}","seasonally_adjusted":true,"employment":null'
            ),
        ),
    ],
)
def test_a_missing_label_fails_labels_found_and_keeps_the_previous_rows(
    lake: Execute, table: CesTable, break_raw: str, offending: str
) -> None:
    with open_lake("write") as con:
        write_ces(con, table, build_ces(con, table))
    lake(break_raw)
    with open_lake("write") as con:
        with pytest.raises(AssertionError, match=rf"{table} failed check labels_found") as e:
            write_ces(con, table, build_ces(con, table))
        assert offending in str(e.value)
        assert len(collect(scan(con, *CES_TABLES[table]))) == len(EXPECTED[table][0])


def test_v6_not_null_still_refuses_a_null_label(lake: Execute) -> None:
    with open_lake("write") as con:  # the backstop under labels_found, for any other writer
        write_ces(con, "ces_monthly", build_ces(con, "ces_monthly"))
        with pytest.raises(
            duckdb.ConstraintException, match=r"NOT NULL .*ces_monthly\.industry_name$"
        ):
            con.execute(
                "insert into lake.bls.data.ces_monthly by name "
                "select * replace (null as industry_name) from lake.bls.data.ces_monthly"
            )
        assert len(collect(scan(con, *CES_TABLES["ces_monthly"]))) == len(MONTHLY)


@pytest.mark.parametrize(
    ("table", "tamper", "check", "offending"),
    [
        (  # raw landed twice over, say: max would keep one of two observations
            "ces_monthly",
            (
                "insert into lake.bls.raw.ce_data_0_allcesseries select * replace "
                "(value + 1 as value) from lake.bls.raw.ce_data_0_allcesseries "
                "where series_id = 'CES6562110001'"
            ),
            "values_reconcile",
            '{"year":2026,"built":33,"published":34}',
        ),
        (  # DuckLake has no UNIQUE, so nothing stops a second Manufacturing row landing
            "ces_monthly",
            (
                "insert into lake.bls.raw.ce_industry "
                "from lake.bls.raw.ce_industry where industry_code = '30000000'"
            ),
            "unique_key",
            '"industry_code":"30000000","seasonally_adjusted":true,"rows":2}',
        ),
        (  # an annual average of an adjusted series: a second row for its year and industry
            "ces_annual",
            (
                "insert into lake.bls.raw.ce_data_0_allcesseries select * replace "
                "('CES0500000001' as series_id) from lake.bls.raw.ce_data_0_allcesseries "
                "where series_id = 'CEU0500000001' and period = 'M13'"
            ),
            "unique_key",
            '{"year":2025,"industry_code":"05000000","rows":2}',
        ),
        (  # a fourth decimal of thousands: a fraction of a job, which a bigint would round away
            "ces_monthly",
            (
                "update lake.bls.raw.ce_data_0_allcesseries set value = 3058.8125 "
                "where series_id = 'CES6562110001'"
            ),
            "counts_whole",
            (
                '{"year":2026,"period":"M08","industry_code":"65621100","data_type_code":"01",'
                '"value":3058.8125}'
            ),
        ),
        (  # one measure of a row from an earlier upload: the row's max lineage would hide it
            "ces_annual",
            (
                "update lake.bls.raw.ce_data_0_allcesseries set dd_as_at_date = "
                "dd_as_at_date - interval 1 month where series_id = 'CEU0500000002'"
            ),
            "one_vintage",
            '{"dd_as_at_date":"2026-04-15T14:00:00',
        ),
        (  # one measure stamped a month late: max would move its whole row off its release month
            "ces_monthly",
            (
                "update lake.bls.raw.ce_data_0_allcesseries set dd_effective_date = "
                "(dd_effective_date + interval 1 month)::date where series_id = 'CES6562110010'"
            ),
            "effective_matches_period",
            (
                '{"date":"2026-08-01","industry_code":"65621100","seasonally_adjusted":true,'
                '"dd_effective_date":"2026-10-01"}'
            ),
        ),
        (  # the reference month itself, not its release month
            "ces_monthly",
            (
                "update lake.bls.raw.ce_data_0_allcesseries set dd_effective_date = "
                "make_date(year, period[2:3]::int, 1) where period <> 'M13'"
            ),
            "effective_matches_period",
            (
                '{"date":"2025-10-01","industry_code":"05000000","seasonally_adjusted":true,'
                '"dd_effective_date":"2025-10-01"}'
            ),
        ),
        (  # the right month, but not its first day
            "ces_annual",
            (
                "update lake.bls.raw.ce_data_0_allcesseries set dd_effective_date = "
                "dd_effective_date + 1 where series_id = 'CEU0500000002'"
            ),
            "effective_matches_period",
            '{"year":2025,"industry_code":"05000000","dd_effective_date":"2026-01-02"}',
        ),
        (  # an annual average dated with December, the last month it summarises
            "ces_annual",
            (
                "update lake.bls.raw.ce_data_0_allcesseries set dd_effective_date = "
                "make_date(year, 12, 1) where period = 'M13'"
            ),
            "effective_matches_period",
            '{"year":2025,"industry_code":"05000000","dd_effective_date":"2025-12-01"}',
        ),
        (  # an annual average only of the adjusted series: no second row for unique_key to see
            "ces_annual",
            (
                "update lake.bls.raw.ce_data_0_allcesseries set series_id = 'CES6562110001' "
                "where series_id = 'CEU6562110001' and period = 'M13'"
            ),
            "annual_unadjusted",
            (
                '{"year":2025,"industry_code":"65621100","data_type_code":"01",'
                '"seasonally_adjusted":true}'
            ),
        ),
        (  # and of a seasonal code that is neither: ces_annual has no column to show the null in
            "ces_annual",
            (
                "update lake.bls.raw.ce_data_0_allcesseries set series_id = 'CEX6562110001' "
                "where series_id = 'CEU6562110001' and period = 'M13'"
            ),
            "annual_unadjusted",
            (
                '{"year":2025,"industry_code":"65621100","data_type_code":"01",'
                '"seasonally_adjusted":null}'
            ),
        ),
    ],
)
def test_a_broken_invariant_fails_its_check_and_writes_nothing(
    lake: Execute, table: CesTable, tamper: str, check: str, offending: str
) -> None:
    lake(tamper)
    with open_lake("write") as con:
        with pytest.raises(AssertionError, match=rf"{table} failed check {check}") as e:
            write_ces(con, table, build_ces(con, table))
        assert offending in str(e.value)
        assert collect(scan(con, *CES_TABLES[table])).is_empty()
        assert (
            con.sql("select * from duckdb_tables() where table_name like '%_stage'").fetchall()
            == []
        )


def test_a_period_that_is_not_a_month_fails_the_build_and_writes_nothing(lake: Execute) -> None:
    lake(  # a semiannual average, as other BLS databases publish: not January
        "update lake.bls.raw.ce_data_0_allcesseries set period = 'S01' "
        "where series_id = 'CES6562110001' and period = 'M08'"
    )
    with open_lake("write") as con:
        with pytest.raises(duckdb.Error, match="2026S01"):
            write_ces(con, "ces_monthly", build_ces(con, "ces_monthly"))
        assert collect(scan(con, *CES_TABLES["ces_monthly"])).is_empty()
        assert (
            con.sql("select * from duckdb_tables() where table_name like '%_stage'").fetchall()
            == []
        )


def test_preliminary_is_true_for_footnote_p_in_a_comma_list(lake: Execute) -> None:
    lake(
        "update lake.bls.raw.ce_data_0_allcesseries set footnote_codes = 'B,P' "
        "where series_id = 'CES6562110001'"
    )
    with open_lake() as con:
        assert collect(
            build_ces(con, "ces_monthly").select("industry_code", "preliminary")
        ).rows() == [(r[2], r[9] or r[2] == "65621100") for r in MONTHLY]


def test_write_ces_refuses_an_empty_build_and_keeps_the_previous_rows(lake: Execute) -> None:
    with open_lake("write") as con:
        write_ces(con, "ces_monthly", build_ces(con, "ces_monthly"))
    lake("delete from lake.bls.raw.ce_data_0_allcesseries")  # an aborted fetch, say
    with open_lake("write") as con:
        with pytest.raises(ValueError, match="nothing to write"):
            write_ces(con, "ces_monthly", build_ces(con, "ces_monthly"))
        assert len(collect(scan(con, *CES_TABLES["ces_monthly"]))) == len(MONTHLY)


def test_build_logs_a_failed_ces_check_and_still_builds_the_other_table(
    lake: Execute, logs: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    lake("delete from lake.bls.raw.ce_industry where industry_code = '30000000'")
    with pytest.raises(SystemExit, match=r"^1 of 2 tables failed: ces_monthly$"):
        cli.app(["bls", "build", "ces_monthly", "ces_annual", "ces_monthly"])
    (failure,) = logs  # the failure: the log, and only it
    assert failure.startswith(
        "ces_monthly: AssertionError: lake.bls.data.ces_monthly failed check labels_found: "
    )
    assert '"industry_code":"30000000","industry_name":null' in failure
    (line,) = capsys.readouterr().out.splitlines()  # the table that built: stdout, and only it
    assert line.split() == ["lake.bls.data.ces_annual", "2025", "2", "rows"]
