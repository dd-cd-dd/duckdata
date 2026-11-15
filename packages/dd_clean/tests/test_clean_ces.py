"""The four CES tables: V12, the measure maps, the lazy polars build over a seeded lake, the checks,
the write."""

from collections.abc import Callable, Mapping, Sequence
from datetime import date, timedelta
from typing import Literal

import duckdb
import polars as pl
import pytest
from polars.testing import assert_frame_equal

from dd_clean import cli
from dd_clean._polars import read, verified
from dd_clean.bls import (
    CES_COUNTS,
    CES_DIFFUSION,
    CES_FILES,
    CES_MEASURES,
    CES_NULLABLE,
    CES_RATES,
    CES_SUPERSECTORS,
    CES_TABLES,
    CesTable,
    _ces,
    build_ces,
    ces_checks,
    write_ces,
)
from dd_scrape.bls import CE, LINEAGE_SCHEMA
from duckdata import AS_AT_DATE, EFFECTIVE_DATE, LINEAGE, SOURCED_AT, open_lake, tables

type Execute = Callable[[str], None]

HEALTH: str = "Private education and health services"
TTU: str = "Trade, transportation, and utilities"
PBS: str = "Professional and business services"
MANUFACTURING_PARENT: tuple[str, str] = ("30000000", "Manufacturing")
MONTHLY: list[tuple[object, ...]] = [
    # year, date, industry_code, industry_name, display_level, supersector_industry_code,
    # supersector_industry_name, naics_code, naics_text, seasonally_adjusted, preliminary
    (2025, date(2025, 10, 1), "05000000", "Total private", 1, None, None, None, None, True, False),
    (2026, date(2026, 8, 1), "20000000", "Construction", 2, "20000000", "Construction",
     "23", "23", True, False),
    (2026, date(2026, 8, 1), "20236118", "Residential remodelers", 7, "20000000", "Construction",
     "236118", "236118", True, False),
    (2026, date(2026, 8, 1), "20238201", "Residential building equipment contractors", 5,
     "20000000", "Construction", None, "part 2382", False, False),
    (2026, date(2026, 8, 1), "30000000", "Manufacturing", 2, *MANUFACTURING_PARENT,
     "31-33", None, False, False),
    (2026, date(2026, 8, 1), "30000000", "Manufacturing", 2, *MANUFACTURING_PARENT,
     "31-33", None, True, False),
    (2026, date(2026, 8, 1), "31336001", "Motor vehicles and parts", 5, *MANUFACTURING_PARENT,
     None, "3361,2,3", True, False),
    (2026, date(2026, 8, 1), "31336100", "Motor vehicle manufacturing", 5, *MANUFACTURING_PARENT,
     "336100", "3361", True, False),
    (2026, date(2026, 8, 1), "31336300", "Motor vehicle parts manufacturing", 5,
     *MANUFACTURING_PARENT, "336300", "3363", True, False),
    (2026, date(2026, 8, 1), "31336400", "Aerospace product and parts manufacturing", 5,
     *MANUFACTURING_PARENT, "336400", "3364", True, False),
    (2026, date(2026, 8, 1), "40000000", TTU, 2, "40000000", TTU, None, None, True, False),
    (2026, date(2026, 8, 1), "41423000", "Merchant wholesalers, durable goods", 4,
     "40000000", TTU, "423000", "423", True, False),
    (2026, date(2026, 8, 1), "42000000", "Retail trade", 3, "40000000", TTU, "44-45", None, True,
     False),
    (2026, date(2026, 8, 1), "60000000", PBS, 2, "60000000", PBS, None, None, True, False),
    (2026, date(2026, 8, 1), "60561320", "Temporary help services", 6, "60000000", PBS,
     "561320", "56132", True, False),
    (2026, date(2026, 8, 1), "65621100", "Offices of physicians", 5, "65000000", HEALTH,
     "621100", "6211", True, False),
    (2026, date(2026, 10, 1), "00000000", "Total nonfarm", 0, None, None, None, None, False, True),
    (2026, date(2026, 10, 1), "00000000", "Total nonfarm", 0, None, None, None, None, True, True),
]  # fmt: skip
"""The seeded ces.monthly rows without measures and lineage, in key order. No row for 2026-09,
whose one observation is a data type without a column."""
ANNUAL: list[tuple[object, ...]] = [
    # year, the seven industry columns, seasonally_adjusted, real_earnings_omit_october
    (2025, "05000000", "Total private", 1, None, None, None, None, False, True),
    (2025, "65621100", "Offices of physicians", 5, "65000000", HEALTH, "621100", "6211",
     False, False),
]  # fmt: skip
"""The seeded ces.annual rows without measures and lineage, in key order."""
DIFFUSION: list[tuple[object, ...]] = [
    # year, date, industry_code, industry_name, the four spans, preliminary
    (2026, date(2026, 8, 1), "30000000", "Manufacturing", 68.8, 63.2, 52.1, 50.0, False),
    (2026, date(2026, 10, 1), "05000000", "Total private", 57.6, 60.4, 57.0, 51.8, True),
]
"""The seeded ces.diffusion rows without lineage, in key order: each span pinned to its series
(``CES..21``, ``22``, ``23``, ``CEU..24``)."""
COLLECTION: list[tuple[object, ...]] = [
    # year, date, C1, C2, C3, RR
    (2025, date(2025, 10, 1), None, 73.9, None, None),  # C1 lapsed (A); C2 footnoted E,F
    (2026, date(2026, 8, 1), 64.7, 90.6, 91.1, 42.8),
    (2026, date(2026, 10, 1), 59.7, None, None, None),  # the later closings still to come
]
"""The seeded ces.collection_rates rows without lineage, in key order. No row for the 2025 M13
average of C1."""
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
CELLS: Mapping[CesTable, list[dict[str, object]]] = {
    "ces.monthly": [
        {"employment": 135_018_000},  # its two real earnings are -, footnote A: null
        {"employment": 8_354_000},
        {"employment": 455_300},
        {"employment": 1_059_900},
        {"employment": 12_715_000, "production_employment": 8_799_000},
        MANUFACTURING,
        {"employment": 961_600},
        {"employment": 294_900},
        {"employment": 515_300},  # 515.3 thousand: 515_299.99999999994 before rounding
        {"employment": 596_700},
        {"employment": 28_767_000},
        {"employment": 3_419_200},
        {"employment": 15_482_600},
        {"employment": 22_526_000},
        {"employment": 2_513_000},
        {"employment": 3_058_800, "women_employment": 2_430_300},  # 3058.8 thousand
        {"employment": 160_277_000},
        {"employment": 159_293_000},
    ],
    "ces.annual": [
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
}
"""Table -> its seeded rows' non-null measures, row by row: every other is null."""
EXPECTED: Mapping[CesTable, list[tuple[object, ...]]] = {
    "ces.monthly": MONTHLY,
    "ces.annual": ANNUAL,
    "ces.diffusion": DIFFUSION,
    "ces.collection_rates": COLLECTION,
}
"""Table -> its seeded rows without lineage, and without measures in the two tables of
``CELLS``."""
EFFECTIVE: Mapping[CesTable, list[date]] = {
    "ces.monthly": [date(2025, 11, 1), *[date(2026, 9, 1)] * 15, *[date(2026, 11, 1)] * 2],
    "ces.annual": [date(2026, 1, 1), date(2026, 1, 1)],
    "ces.diffusion": [date(2026, 9, 1), date(2026, 11, 1)],
    "ces.collection_rates": [date(2025, 11, 1), date(2026, 9, 1), date(2026, 11, 1)],
}
"""Table -> the ``dd_effective_date`` of its seeded rows, row by row: the month after the row's
reference month, and January 2026 for an annual average of 2025."""


def _held(con: duckdb.DuckDBPyConnection, table: CesTable) -> pl.DataFrame:
    """Every row ``table`` holds in the lake, its schema verified."""
    return pl.DataFrame(verified(con, *CES_TABLES[table][:2]))


def _without_measures(table: CesTable, df: pl.DataFrame) -> list[tuple[object, ...]]:
    """``df``'s rows without lineage, and without measures in the two tables of ``CELLS``."""
    return df.drop(*LINEAGE, *(CES_MEASURES if table in CELLS else ())).rows()


def test_v12_declares_ces_schemas_not_null_on_all_but_ces_nullable(lake: Execute) -> None:
    with open_lake() as con:
        assert tables(con, "data", "bls.ces") == [
            "annual",
            "collection_rates",
            "diffusion",
            "monthly",
        ]
        for table, (name, schema, _) in CES_TABLES.items():
            verified(con, name, schema)  # raises unless names, order and dtypes are its schema's
            nullable: list[tuple[str, bool]] = [  # describe: name, type, null (YES or NO), ...
                (column, null == "YES")
                for column, _, null, *_ in con.execute(f"describe {name}").fetchall()
            ]
            assert nullable == [(c, c in CES_NULLABLE[table]) for c in schema]


def test_ces_measures_are_27_distinct_data_types_stored_whole_or_as_published() -> None:
    assert sorted(CES_MEASURES.values()) == [
        *("01", "02", "03", "04", "06", "07", "08", "09", "10", "11", "12", "13", "15", "16"),
        *("17", "30", "31", "32", "33", "34", "35", "56", "57", "58", "81", "82", "83"),
    ]
    assert set(CES_MEASURES) > CES_COUNTS
    for table in ("ces.monthly", "ces.annual"):  # employment is the one measure never missing
        assert set(CES_MEASURES) - CES_NULLABLE[table] == {"employment"}
    assert sorted(CES_MEASURES[c] for c in CES_COUNTS) == [
        *("01", "06", "10"),  # jobs
        *("56", "57", "58", "81", "82", "83"),  # aggregate hours and payrolls
    ]
    for table in ("ces.monthly", "ces.annual"):  # both: every measure, in CES_MEASURES order
        measures: dict[str, pl.DataType] = {
            c: d for c, d in CES_TABLES[table].schema.items() if c in CES_MEASURES
        }
        assert list(measures) == list(CES_MEASURES)
        assert {c for c, d in measures.items() if d == pl.Int64()} == CES_COUNTS
        assert {d for c, d in measures.items() if c not in CES_COUNTS} == {pl.Float64()}
    # the production block is the all-employee block, renamed: same twelve measures, same order
    names: list[str] = list(CES_MEASURES)
    assert [f"production_{c.replace('2007', '2002')}" for c in names[3:15]] == names[15:]
    # the other two tables: one series each, no data type twice
    assert [c for c, _ in CES_DIFFUSION.values()] == ["21", "22", "23", "24"]
    assert [s for _, s in CES_DIFFUSION.values()] == ["S", "S", "S", "U"]
    assert list(CES_RATES.values()) == [
        *("CEU00000000C1", "CEU00000000C2", "CEU00000000C3", "CEU05000000RR"),
    ]
    assert sorted(CES_SUPERSECTORS) == [f"{p}000000" for p in (10, 20, 30, 40, 50, 55, 60, 65)] + [
        f"{p}000000" for p in (70, 80, 90)
    ]


def test_ces_files_are_every_default_file_in_fetch_order() -> None:
    assert list(CES_FILES) == list(CE.defaults)
    assert [t.name for t in CES_FILES.values()][-2:] == [
        "lake.raw.bls.ces.series",
        "lake.raw.bls.ces.data_0_allcesseries",
    ]


def test_every_ces_schema_ends_with_the_lineage_columns() -> None:
    for table in CES_FILES.values():
        assert list(table.schema.to_polars().items())[-3:] == list(LINEAGE_SCHEMA.items())
    for data in CES_TABLES.values():
        assert list(data.schema.items())[-3:] == list(LINEAGE_SCHEMA.items())
        assert data.schema.names()[-3:] == list(LINEAGE)


def test_build_ces_lazily_builds_every_seeded_row_and_value(
    lake: Execute, raw: Mapping[str, pl.DataFrame]
) -> None:
    stamps: list[tuple[object, ...]] = (  # one upload, one run: the same on every observation
        raw["ce.data.0.AllCESSeries"].select(AS_AT_DATE, SOURCED_AT).unique().rows()
    )
    assert len(stamps) == 1
    with open_lake() as con:
        for table, rows in EXPECTED.items():
            lf: pl.LazyFrame = build_ces(con, table).rows
            assert lf.collect_schema() == CES_TABLES[table].schema
            got: pl.DataFrame = lf.collect()
            assert got.schema == CES_TABLES[table].schema
            assert _without_measures(table, got) == rows
            if table in CELLS:
                assert got.select(*CES_MEASURES).to_dicts() == [
                    {**dict.fromkeys(CES_MEASURES), **row} for row in CELLS[table]
                ]
            assert got[EFFECTIVE_DATE].to_list() == EFFECTIVE[table]
            assert got.select(AS_AT_DATE, SOURCED_AT).unique().rows() == stamps


def test_ces_monthly_is_read_band_by_band_and_holds_every_year_once(lake: Execute) -> None:
    years: tuple[int, ...] = (1939, 1989, 1990, 2005, 2006, 2015, 2016)  # each side of each edge
    lake(  # total nonfarm, adjusted, June of each year: employment 1000 + year thousand
        "insert into lake.raw.bls.ces.data_0_allcesseries by name "
        "select * exclude (y) replace (y::smallint as year, 'M06' as period, 1000.0 + y as value, "
        "null as footnote_codes, make_date(y, 7, 1) as dd_effective_date) "
        "from (select *, unnest([1939, 1989, 1990, 2005, 2006, 2015, 2016]) as y "
        "from lake.raw.bls.ces.data_0_allcesseries where series_id = 'CES0000000001')"
    )
    with open_lake("write") as con:  # a year in no band would be missing, in two duplicated
        assert write_ces(con, "ces.monthly", build_ces(con, "ces.monthly")) == len(MONTHLY) + 7
        assert _held(con, "ces.monthly").filter(pl.col("year") < 2025).select(
            "year", "employment"
        ).sort("year").rows() == [(y, (1000 + y) * 1000) for y in years]
    lake(  # a second observation of one cell in the first band: its checks are read too
        "insert into lake.raw.bls.ces.data_0_allcesseries select * replace (value + 1 as value) "
        "from lake.raw.bls.ces.data_0_allcesseries where year = 1939"
    )
    with open_lake("write") as con:
        with pytest.raises(AssertionError, match=r"failed check values_reconcile") as e:
            write_ces(con, "ces.monthly", build_ces(con, "ces.monthly"))
        assert '{"year":1939,"built":1,"published":2}' in str(e.value)


def test_values_reconcile_counts_raw_unbanded_so_a_year_no_band_reads_fails(
    lake: Execute, monkeypatch: pytest.MonkeyPatch
) -> None:
    lake(  # total nonfarm, adjusted, June 1990: the first year of the second band
        "insert into lake.raw.bls.ces.data_0_allcesseries by name "
        "select * replace (1990::smallint as year, 'M06' as period, 2990.0 as value, "
        "null as footnote_codes, make_date(1990, 7, 1) as dd_effective_date) "
        "from lake.raw.bls.ces.data_0_allcesseries where series_id = 'CES0000000001'"
    )

    def read_without_1990(
        con: duckdb.DuckDBPyConnection,
        table: str,
        schema: pl.Schema,
        *,
        columns: Sequence[str],
        where: str = "true",
        version: int | Literal["latest"] = "latest",
    ) -> pl.LazyFrame:  # a band edit that leaves 1990 out
        band: str = where.replace("year between 1990 and", "year between 1991 and")
        return read(con, table, schema, columns=columns, where=band, version=version)

    monkeypatch.setattr(_ces, "read", read_without_1990)
    with open_lake("write") as con:
        with pytest.raises(AssertionError, match=r"failed check values_reconcile") as e:
            write_ces(con, "ces.monthly", build_ces(con, "ces.monthly"))
        assert '{"year":1990,"built":0,"published":1}' in str(e.value)


def test_naics_code_and_supersector_parent_follow_their_rules_on_hand_rows(lake: Execute) -> None:
    with open_lake() as con:
        got: dict[str, tuple[str | None, str | None]] = {
            code: (naics, parent)
            for code, naics, parent in build_ces(con, "ces.monthly")
            .rows.select("industry_code", "naics_code", "supersector_industry_code")
            .unique()
            .collect()
            .rows()
        }
    assert got == {
        "00000000": (None, None),  # levels 0-1 have no parent
        "05000000": (None, None),
        "20000000": ("23", "20000000"),  # a 2-digit code as written; a supersector is its own
        "20236118": ("236118", "20000000"),  # 6 digits as written
        "20238201": (None, "20000000"),  # part 2382
        "30000000": ("31-33", "30000000"),  # BLS prints -: the multi-code sector
        "31336001": (None, "30000000"),  # 3361,2,3; prefix 31, parent 30000000
        "31336100": ("336100", "30000000"),  # 3361 padded
        "31336300": ("336300", "30000000"),
        "31336400": ("336400", "30000000"),  # 3364 padded
        "40000000": (None, "40000000"),  # -
        "41423000": ("423000", "40000000"),  # prefix 41, parent 40000000
        "42000000": ("44-45", "40000000"),  # BLS prints -: retail trade, not 48-49
        "60000000": (None, "60000000"),
        "60561320": ("561320", "60000000"),  # 56132 padded
        "65621100": ("621100", "65000000"),
    }


def test_ces_checks_pass_on_the_seeded_builds(lake: Execute) -> None:
    with open_lake() as con:
        for table in CES_TABLES:
            built: _ces.CesBuild = build_ces(con, table)
            ces_checks(con, table, built.rows.collect(), built.version)  # raises unless all hold


def test_one_vintage_refuses_built_rows_of_two_uploads(lake: Execute) -> None:
    with open_lake() as con:  # whatever raw holds when it is checked
        built: _ces.CesBuild = build_ces(con, "ces.monthly")
        rows: pl.DataFrame = built.rows.collect()
        with pytest.raises(AssertionError, match=r"monthly failed check one_vintage") as e:
            ces_checks(
                con,
                "ces.monthly",
                rows.with_columns(
                    pl.when(pl.int_range(pl.len()) == 0)
                    .then(pl.col(SOURCED_AT) + timedelta(days=30))
                    .otherwise(pl.col(SOURCED_AT))
                    .alias(SOURCED_AT)
                ),
                built.version,
            )
        assert '"dd_sourced_at":"2026-12-07' in str(e.value)


def test_a_fetch_committed_mid_build_does_not_reach_it(
    lake: Execute, raw: Mapping[str, pl.DataFrame], monkeypatch: pytest.MonkeyPatch
) -> None:
    as_at: object = raw["ce.data.0.AllCESSeries"][AS_AT_DATE][0]
    lake(  # a 1939 observation, so that the first band is not empty
        "insert into lake.raw.bls.ces.data_0_allcesseries by name "
        "select * replace (1939::smallint as year, 'M06' as period, 2939.0 as value, "
        "null as footnote_codes, make_date(1939, 7, 1) as dd_effective_date) "
        "from lake.raw.bls.ces.data_0_allcesseries where series_id = 'CES0000000001'"
    )
    reads: list[str] = []

    def fetch_after_the_first_band(
        con: duckdb.DuckDBPyConnection,
        table: str,
        schema: pl.Schema,
        *,
        columns: Sequence[str],
        where: str = "true",
        version: int | Literal["latest"] = "latest",
    ) -> pl.LazyFrame:
        observations: pl.LazyFrame = read(
            con, table, schema, columns=columns, where=where, version=version
        )
        reads.append(where)
        if len(reads) == 1:  # dd-scrape bls fetch, in another process, commits a new upload
            lake(
                "update lake.raw.bls.ces.data_0_allcesseries set value = value + 0.1, "
                "dd_as_at_date = dd_as_at_date + interval 30 day"
            )
        return observations

    monkeypatch.setattr(_ces, "read", fetch_after_the_first_band)
    with open_lake("write") as con:
        assert write_ces(con, "ces.monthly", build_ces(con, "ces.monthly")) == len(MONTHLY) + 1
        assert _held(con, "ces.monthly").filter(pl.col("industry_code") == "00000000").select(
            "year", "employment", AS_AT_DATE
        ).rows() == [  # every row of the upload the build started on
            (1939, 2_939_000, as_at),
            (2026, 160_277_000, as_at),
            (2026, 159_293_000, as_at),
        ]


def test_write_ces_refuses_a_frame_of_the_wrong_schema(lake: Execute) -> None:
    with open_lake("write") as con:
        built: _ces.CesBuild = build_ces(con, "ces.annual")
        with pytest.raises(ValueError, match=r"annual: the build has drifted") as e:
            write_ces(
                con,
                "ces.annual",
                built._replace(rows=built.rows.with_columns(pl.col("employment").cast(pl.Float64))),
            )
        assert "'employment': Float64" in str(e.value)
        assert _held(con, "ces.annual").is_empty()


@pytest.mark.parametrize("table", list(CES_TABLES))
def test_write_ces_replaces_the_whole_table_idempotently(lake: Execute, table: CesTable) -> None:
    with open_lake("write") as con:
        assert write_ces(con, table, build_ces(con, table)) == len(EXPECTED[table])
    lake(  # a year raw.bls.ces no longer holds: unlike OEWS it goes, a CES table being one vintage
        f"insert into {CES_TABLES[table].name} by name "  # noqa: S608
        f"select 2024::smallint as year, * exclude (year) from {CES_TABLES[table].name} limit 1"
    )
    with open_lake("write") as con:
        for _ in range(2):
            write_ces(con, table, build_ces(con, table))
        assert_frame_equal(
            _held(con, table), build_ces(con, table).rows.collect(), check_row_order=False
        )


@pytest.mark.parametrize(
    ("table", "break_raw", "offending"),
    [
        (
            "ces.monthly",
            "delete from lake.raw.bls.ces.industry where industry_code = '65621100'",
            (
                '"date":"2026-08-01","industry_code":"65621100","industry_name":null,'
                '"display_level":null,'
            ),
        ),
        (
            "ces.diffusion",
            "delete from lake.raw.bls.ces.industry where industry_code = '05000000'",
            '"date":"2026-10-01","industry_code":"05000000","industry_name":null',
        ),
        (  # a seasonal code that is neither S nor U
            "ces.monthly",
            (
                "update lake.raw.bls.ces.data_0_allcesseries set series_id = 'CEX' || "
                "substr(series_id, 4) where series_id like 'CES65621100%'"
            ),
            (
                '"industry_code":"65621100","industry_name":"Offices of physicians","display_level"'
                ':5,"seasonally_adjusted":null'
            ),
        ),
        (  # a row of other measures without employment: BLS has never published one
            "ces.monthly",
            "delete from lake.raw.bls.ces.data_0_allcesseries where series_id = 'CES6562110001'",
            '"seasonally_adjusted":true,"employment":null',
        ),
        (  # a diffusion row without one of its spans
            "ces.diffusion",
            "delete from lake.raw.bls.ces.data_0_allcesseries where series_id = 'CES3000000022'",
            '"diffusion_index_1_month":68.8,"diffusion_index_3_month":null,',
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
        assert len(_held(con, table)) == len(EXPECTED[table])


def test_v12_not_null_still_refuses_a_null_label(lake: Execute) -> None:
    with open_lake("write") as con:  # the backstop under labels_found, for any other writer
        write_ces(con, "ces.monthly", build_ces(con, "ces.monthly"))
        with pytest.raises(duckdb.ConstraintException, match=r"NOT NULL .*monthly\.industry_name$"):
            con.execute(
                "insert into lake.data.bls.ces.monthly by name "
                "select * replace (null as industry_name) from lake.data.bls.ces.monthly"
            )
        assert len(_held(con, "ces.monthly")) == len(MONTHLY)


@pytest.mark.parametrize(
    ("table", "tamper", "check", "offending"),
    [
        (  # raw landed twice over, say: max would keep one of two observations
            "ces.monthly",
            (
                "insert into lake.raw.bls.ces.data_0_allcesseries select * replace "
                "(value + 1 as value) from lake.raw.bls.ces.data_0_allcesseries "
                "where series_id = 'CES6562110001'"
            ),
            "values_reconcile",
            '{"year":2026,"built":45,"published":46}',
        ),
        (  # the same for a diffusion index
            "ces.diffusion",
            (
                "insert into lake.raw.bls.ces.data_0_allcesseries select * replace "
                "(value + 1 as value) from lake.raw.bls.ces.data_0_allcesseries "
                "where series_id = 'CES3000000021'"
            ),
            "values_reconcile",
            '{"year":2026,"built":8,"published":9}',
        ),
        (  # DuckLake has no UNIQUE, so nothing stops a second Manufacturing row landing
            "ces.monthly",
            (
                "insert into lake.raw.bls.ces.industry "
                "from lake.raw.bls.ces.industry where industry_code = '30000000'"
            ),
            "unique_key",
            '"industry_code":"30000000","seasonally_adjusted":true,"rows":2}',
        ),
        (  # an annual average of an adjusted series: a second row for its year and industry
            "ces.annual",
            (
                "insert into lake.raw.bls.ces.data_0_allcesseries select * replace "
                "('CES0500000001' as series_id) from lake.raw.bls.ces.data_0_allcesseries "
                "where series_id = 'CEU0500000001' and period = 'M13'"
            ),
            "unique_key",
            '{"year":2025,"industry_code":"05000000","rows":2}',
        ),
        (  # a fourth decimal of thousands: a fraction of a job, which a bigint would round away
            "ces.monthly",
            (
                "update lake.raw.bls.ces.data_0_allcesseries set value = 3058.8125 "
                "where series_id = 'CES6562110001'"
            ),
            "counts_whole",
            (
                '{"year":2026,"period":"M08","industry_code":"65621100","data_type_code":"01",'
                '"value":3058.8125}'
            ),
        ),
        (  # one measure of a row from an earlier upload: the row's max lineage would hide it
            "ces.annual",
            (
                "update lake.raw.bls.ces.data_0_allcesseries set dd_as_at_date = "
                "dd_as_at_date - interval 1 month where series_id = 'CEU0500000002'"
            ),
            "one_vintage",
            '{"dd_as_at_date":"2026-04-15T14:00:00',
        ),
        (  # the same for a collection rate
            "ces.collection_rates",
            (
                "update lake.raw.bls.ces.data_0_allcesseries set dd_as_at_date = "
                "dd_as_at_date - interval 1 month where series_id = 'CEU05000000RR'"
            ),
            "one_vintage",
            '{"dd_as_at_date":"2026-04-15T14:00:00',
        ),
        (  # one measure stamped a month late: max would move its whole row off its release month
            "ces.monthly",
            (
                "update lake.raw.bls.ces.data_0_allcesseries set dd_effective_date = "
                "(dd_effective_date + interval 1 month)::date where series_id = 'CES6562110010'"
            ),
            "effective_matches_period",
            (
                '{"date":"2026-08-01","industry_code":"65621100","seasonally_adjusted":true,'
                '"dd_effective_date":"2026-10-01"}'
            ),
        ),
        (  # the reference month itself, not its release month
            "ces.collection_rates",
            (
                "update lake.raw.bls.ces.data_0_allcesseries set dd_effective_date = "
                "make_date(year, period[2:3]::int, 1) where period <> 'M13'"
            ),
            "effective_matches_period",
            '{"date":"2025-10-01","dd_effective_date":"2025-10-01"}',
        ),
        (  # the right month, but not its first day
            "ces.annual",
            (
                "update lake.raw.bls.ces.data_0_allcesseries set dd_effective_date = "
                "dd_effective_date + 1 where series_id = 'CEU0500000002'"
            ),
            "effective_matches_period",
            '{"year":2025,"industry_code":"05000000","dd_effective_date":"2026-01-02"}',
        ),
        (  # a diffusion row dated with its reference month
            "ces.diffusion",
            (
                "update lake.raw.bls.ces.data_0_allcesseries set dd_effective_date = "
                "make_date(year, period[2:3]::int, 1) "
                "where series_id similar to 'CE.050000002[1-4]'"
            ),
            "effective_matches_period",
            '{"date":"2026-10-01","industry_code":"05000000","dd_effective_date":"2026-10-01"}',
        ),
        (  # an annual average only of the adjusted series: no second row for unique_key to see
            "ces.annual",
            (
                "update lake.raw.bls.ces.data_0_allcesseries set series_id = 'CES6562110001' "
                "where series_id = 'CEU6562110001' and period = 'M13'"
            ),
            "annual_unadjusted",
            '{"year":2025,"industry_code":"65621100","data_type_code":"01","seasonal":"S"}',
        ),
        (  # and of a seasonal code that is neither
            "ces.annual",
            (
                "update lake.raw.bls.ces.data_0_allcesseries set series_id = 'CEX6562110001' "
                "where series_id = 'CEU6562110001' and period = 'M13'"
            ),
            "labels_found",
            '"seasonally_adjusted":null',
        ),
        (  # a new level-2 row in ce.industry: a supersector the build does not know
            "ces.monthly",
            (
                "update lake.raw.bls.ces.industry set display_level = 2 "
                "where industry_code = '41423000'"
            ),
            "supersector_parent",
            (
                '"industry_code":"41423000","seasonally_adjusted":true,"display_level":2,'
                '"supersector_industry_code":"41423000"'
            ),
        ),
        (  # a re-sorted ce.industry: the nearest level-2 row before an industry is another
            # supersector's, still one of the 11 but not the parent its code prefix names
            "ces.annual",
            (
                "update lake.raw.bls.ces.industry set sort_sequence = 0 "
                "where industry_code = '65000000'; "
                "update lake.raw.bls.ces.industry set sort_sequence = 1000 "
                "where industry_code = '65621100'"
            ),
            "supersector_parent",
            '"industry_code":"65621100","display_level":5,"supersector_industry_code":"60000000"',
        ),
        (  # two industries with one NAICS code: a join to OEWS on it would fan out
            "ces.monthly",
            (
                "update lake.raw.bls.ces.industry set naics_code = '3364' "
                "where industry_code = '31336100'"
            ),
            "naics_code_unique",
            '{"naics_code":"336400","industries":["31336100","31336400"]}',
        ),
        (  # B on a monthly observation: not what real_earnings_omit_october describes
            "ces.annual",
            (
                "update lake.raw.bls.ces.data_0_allcesseries set footnote_codes = 'B' "
                "where series_id = 'CES0500000001' and period = 'M10'"
            ),
            "footnote_b_scoped",
            '{"year":2025,"industry_code":"05000000","problem":"B on CES0500000001 M10"}',
        ),
        (  # B on one of a row's two real-earnings averages only
            "ces.annual",
            (
                "update lake.raw.bls.ces.data_0_allcesseries set footnote_codes = null "
                "where series_id = 'CEU0500000013' and period = 'M13'"
            ),
            "footnote_b_scoped",
            (
                '{"year":2025,"industry_code":"05000000",'
                '"problem":"B on some of the row\'s real-earnings averages"}'
            ),
        ),
        (  # P on one measure of a row: the row would silently read as preliminary
            "ces.monthly",
            (
                "update lake.raw.bls.ces.data_0_allcesseries set footnote_codes = 'P' "
                "where series_id = 'CES6562110010'"
            ),
            "preliminary_whole_row",
            '"industry_code":"65621100","seasonally_adjusted":true,"some":true,"every":false}',
        ),
        (  # the same on a diffusion row
            "ces.diffusion",
            (
                "update lake.raw.bls.ces.data_0_allcesseries set footnote_codes = null "
                "where series_id = 'CES0500000022'"
            ),
            "preliminary_whole_row",
            '"industry_code":"05000000","some":true,"every":false}',
        ),
        (  # a data type BLS adds: no table would take it
            "ces.monthly",
            (
                "insert into lake.raw.bls.ces.data_0_allcesseries select * replace "
                "('CES6562110005' as series_id) from lake.raw.bls.ces.data_0_allcesseries "
                "where series_id = 'CES6562110001'"
            ),
            "known_data_types",
            '{"data_type_code":"05","observations":1,"series":["CES6562110005"]}',
        ),
        (  # a 1-month diffusion index not seasonally adjusted: no column to hold it
            "ces.diffusion",
            (
                "insert into lake.raw.bls.ces.data_0_allcesseries select * replace "
                "('CEU3000000021' as series_id) from lake.raw.bls.ces.data_0_allcesseries "
                "where series_id = 'CES3000000021'"
            ),
            "fixed_adjustment",
            '{"series_id":"CEU3000000021","year":2026,"period":"M08"}',
        ),
        (  # a collection rate filed under another industry
            "ces.collection_rates",
            (
                "insert into lake.raw.bls.ces.data_0_allcesseries select * replace "
                "('CEU05000000C1' as series_id) from lake.raw.bls.ces.data_0_allcesseries "
                "where series_id = 'CEU00000000C1'"
            ),
            "fixed_adjustment",
            '{"series_id":"CEU05000000C1","year":2025,"period":"M10"}',
        ),
    ],
)
def test_a_broken_invariant_fails_its_check_and_writes_nothing(
    lake: Execute, table: CesTable, tamper: str, check: str, offending: str
) -> None:
    for statement in tamper.split("; "):
        lake(statement)
    with open_lake("write") as con:
        with pytest.raises(AssertionError, match=rf"{table} failed check {check}") as e:
            write_ces(con, table, build_ces(con, table))
        assert offending in str(e.value)
        assert _held(con, table).is_empty()


def test_a_period_that_is_not_a_month_fails_the_build_and_writes_nothing(lake: Execute) -> None:
    lake(  # a semiannual average, as other BLS databases publish: not January
        "update lake.raw.bls.ces.data_0_allcesseries set period = 'S01' "
        "where series_id = 'CES6562110001' and period = 'M08'"
    )
    with open_lake("write") as con:
        with pytest.raises(pl.exceptions.InvalidOperationError, match="2026S01"):
            write_ces(con, "ces.monthly", build_ces(con, "ces.monthly"))
        assert _held(con, "ces.monthly").is_empty()


def test_preliminary_is_true_for_footnote_p_in_a_comma_list(lake: Execute) -> None:
    lake(
        "update lake.raw.bls.ces.data_0_allcesseries set footnote_codes = 'B,P' "
        "where series_id like 'CES65621100%'"
    )
    with open_lake() as con:
        assert build_ces(con, "ces.monthly").rows.select(
            "industry_code", "preliminary"
        ).collect().rows() == [(r[2], r[10] or r[2] == "65621100") for r in MONTHLY]


def test_write_ces_refuses_an_empty_build_and_keeps_the_previous_rows(lake: Execute) -> None:
    with open_lake("write") as con:
        write_ces(con, "ces.monthly", build_ces(con, "ces.monthly"))
    lake("delete from lake.raw.bls.ces.data_0_allcesseries")  # an aborted fetch, say
    with open_lake("write") as con:
        with pytest.raises(ValueError, match="nothing to write"):
            write_ces(con, "ces.monthly", build_ces(con, "ces.monthly"))
        assert len(_held(con, "ces.monthly")) == len(MONTHLY)


def test_build_logs_a_failed_ces_check_and_still_builds_the_other_tables(
    lake: Execute, logs: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    lake("delete from lake.raw.bls.ces.industry where industry_code = '30000000'")
    with pytest.raises(SystemExit, match=r"^2 of 4 tables failed: ces\.monthly, ces\.diffusion$"):
        cli.app(["bls", "build", *CES_TABLES, "ces.monthly"])
    first, second = logs  # the failures: the log, and only they
    assert first.startswith(
        "ces.monthly: AssertionError: lake.data.bls.ces.monthly failed check labels_found: "
    )
    assert '"industry_code":"30000000","industry_name":null' in first
    assert second.startswith("ces.diffusion: AssertionError: ")
    out: list[list[str]] = [line.split() for line in capsys.readouterr().out.splitlines()]
    assert out == [  # the tables that built: stdout, and only they
        ["lake.data.bls.ces.annual", "2", "rows"],
        ["lake.data.bls.ces.collection_rates", "3", "rows"],
    ]
