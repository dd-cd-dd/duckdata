"""The four CES tables: the lazy polars build over a seeded lake, its bands and snapshot, the
checks, the write and ``dd-clean bls build``."""

from collections.abc import Callable, Mapping, Sequence
from datetime import date
from typing import Literal

import duckdb
import polars as pl
import pytest

from dd_clean import cli
from dd_clean._polars import read, verified
from dd_clean.bls import (
    CES_MEASURES,
    CES_TABLES,
    CesTable,
    _ces,
    build_ces,
    write_ces,
)
from duckdata import AS_AT_DATE, LINEAGE, open_lake

type Execute = Callable[[str], None]

HEALTH: str = "Private education and health services"
TTU: str = "Trade, transportation, and utilities"
PBS: str = "Professional and business services"
MANUFACTURING_PARENT: tuple[str, str] = ("30000000", "Manufacturing")
MONTHLY: list[tuple[object, ...]] = [
    # year, date, industry_code, industry_name, display_level, supersector_industry_code,
    # supersector_industry_name, naics_code, naics_text, seasonally_adjusted, preliminary.
    # Levels 0-1 have no parent; a supersector is its own; BLS's - is a null naics_code but for
    # the multi-code sectors; 3-5 digits are padded to 6; a list or a part code is null.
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
     None, "3361,2,3", True, False),  # prefix 31, parent 30000000
    (2026, date(2026, 8, 1), "31336100", "Motor vehicle manufacturing", 5, *MANUFACTURING_PARENT,
     "336100", "3361", True, False),
    (2026, date(2026, 8, 1), "31336300", "Motor vehicle parts manufacturing", 5,
     *MANUFACTURING_PARENT, "336300", "3363", True, False),
    (2026, date(2026, 8, 1), "31336400", "Aerospace product and parts manufacturing", 5,
     *MANUFACTURING_PARENT, "336400", "3364", True, False),
    (2026, date(2026, 8, 1), "40000000", TTU, 2, "40000000", TTU, None, None, True, False),
    (2026, date(2026, 8, 1), "41423000", "Merchant wholesalers, durable goods", 4,
     "40000000", TTU, "423000", "423", True, False),  # prefix 41, parent 40000000
    (2026, date(2026, 8, 1), "42000000", "Retail trade", 3, "40000000", TTU, "44-45", None, True,
     False),  # retail trade, not 48-49
    (2026, date(2026, 8, 1), "60000000", PBS, 2, "60000000", PBS, None, None, True, False),
    (2026, date(2026, 8, 1), "60561320", "Temporary help services", 6, "60000000", PBS,
     "561320", "56132", True, False),
    # preliminary: the test footnotes this row's observations E,P, a comma list
    (2026, date(2026, 8, 1), "65621100", "Offices of physicians", 5, "65000000", HEALTH,
     "621100", "6211", True, True),
    (2026, date(2026, 10, 1), "00000000", "Total nonfarm", 0, None, None, None, None, False, True),
    (2026, date(2026, 10, 1), "00000000", "Total nonfarm", 0, None, None, None, None, True, True),
]  # fmt: skip
"""The ces.monthly rows without measures and lineage, in key order. No row for 2026-09, whose one
observation is a data type without a column."""
ANNUAL: list[tuple[object, ...]] = [
    # year, the seven industry columns, seasonally_adjusted, real_earnings_omit_october
    (2025, "05000000", "Total private", 1, None, None, None, None, False, True),
    (2025, "65621100", "Offices of physicians", 5, "65000000", HEALTH, "621100", "6211",
     False, False),
]  # fmt: skip
DIFFUSION: list[tuple[object, ...]] = [
    # year, date, industry_code, industry_name, the four spans, preliminary
    (2026, date(2026, 8, 1), "30000000", "Manufacturing", 68.8, 63.2, 52.1, 50.0, False),
    (2026, date(2026, 10, 1), "05000000", "Total private", 57.6, 60.4, 57.0, 51.8, True),
]
"""Each span pinned to its series (``CES..21``, ``22``, ``23``, ``CEU..24``)."""
COLLECTION: list[tuple[object, ...]] = [
    # year, date, C1, C2, C3, RR
    (2025, date(2025, 10, 1), None, 73.9, None, None),  # C1 lapsed (A); C2 footnoted E,F
    (2026, date(2026, 8, 1), 64.7, 90.6, 91.1, 42.8),
    (2026, date(2026, 10, 1), 59.7, None, None, None),  # the later closings still to come
]
"""No row for the 2025 M13 average of C1."""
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
"""Table -> its rows' non-null measures, row by row: every other is null."""
EXPECTED: Mapping[CesTable, list[tuple[object, ...]]] = {
    "ces.monthly": MONTHLY,
    "ces.annual": ANNUAL,
    "ces.diffusion": DIFFUSION,
    "ces.collection_rates": COLLECTION,
}
"""Table -> its rows without lineage, and without measures in the two tables of ``CELLS``."""


def _held(con: duckdb.DuckDBPyConnection, table: CesTable) -> pl.DataFrame:
    """Every row ``table`` holds in the lake, in key order."""
    name, schema, key = CES_TABLES[table]
    return pl.DataFrame(verified(con, name, schema)).sort(key)


def test_write_ces_writes_every_seeded_value_and_replaces_the_whole_table(lake: Execute) -> None:
    lake(  # a comma list, P after another code: the row is preliminary
        "update lake.raw.bls.ces.data_0_allcesseries set footnote_codes = 'E,P' "
        "where series_id like 'CES65621100%'"
    )
    for table, rows in EXPECTED.items():
        name: str = CES_TABLES[table].name
        with open_lake("write") as con:
            assert write_ces(con, table, build_ces(con, table)) == len(rows)
        lake(  # a year raw no longer holds: unlike OEWS it goes, a CES table being one vintage
            f"insert into {name} by name "  # noqa: S608
            f"select 2024::smallint as year, * exclude (year) from {name} limit 1"
        )
        with open_lake("write") as con:
            write_ces(con, table, build_ces(con, table))
            held: pl.DataFrame = _held(con, table)
        measures: tuple[str, ...] = tuple(CES_MEASURES) if table in CELLS else ()
        assert held.drop(*LINEAGE, *measures).rows() == rows
        if table in CELLS:
            assert held.select(*CES_MEASURES).to_dicts() == [
                {**dict.fromkeys(CES_MEASURES), **row} for row in CELLS[table]
            ]


def test_ces_monthly_bands_hold_each_year_once_and_values_reconcile_sees_a_year_none_reads(
    lake: Execute, monkeypatch: pytest.MonkeyPatch
) -> None:
    years: list[int] = [1939, 1989, 1990, 2005, 2006, 2015, 2016]  # each side of each band edge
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
        ).rows() == [(y, (1000 + y) * 1000) for y in years]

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


@pytest.mark.parametrize(
    ("table", "tamper", "check", "offending"),
    [
        pytest.param(  # an industry missing from ce.industry keeps its row, labels null
            "ces.monthly",
            "delete from lake.raw.bls.ces.industry where industry_code = '65621100'",
            "labels_found",
            (
                '"date":"2026-08-01","industry_code":"65621100","industry_name":null,'
                '"display_level":null,'
            ),
            id="industry-label-missing",
        ),
        pytest.param(  # a seasonal code that is neither S nor U
            "ces.monthly",
            (
                "update lake.raw.bls.ces.data_0_allcesseries set series_id = 'CEX' || "
                "substr(series_id, 4) where series_id like 'CES65621100%'"
            ),
            "labels_found",
            (
                '"industry_code":"65621100","industry_name":"Offices of physicians","display_level"'
                ':5,"seasonally_adjusted":null'
            ),
            id="seasonal-code-unknown",
        ),
        pytest.param(  # a row of other measures without employment: BLS has never published one
            "ces.monthly",
            "delete from lake.raw.bls.ces.data_0_allcesseries where series_id = 'CES6562110001'",
            "labels_found",
            '"seasonally_adjusted":true,"employment":null',
            id="employment-missing",
        ),
        pytest.param(  # a diffusion row without one of its spans
            "ces.diffusion",
            "delete from lake.raw.bls.ces.data_0_allcesseries where series_id = 'CES3000000022'",
            "labels_found",
            '"diffusion_index_1_month":68.8,"diffusion_index_3_month":null,',
            id="diffusion-span-missing",
        ),
        pytest.param(  # raw landed twice over, say: max would keep one of two observations
            "ces.monthly",
            (
                "insert into lake.raw.bls.ces.data_0_allcesseries select * replace "
                "(value + 1 as value) from lake.raw.bls.ces.data_0_allcesseries "
                "where series_id = 'CES6562110001'"
            ),
            "values_reconcile",
            '{"year":2026,"built":45,"published":46}',
            id="raw-landed-twice",
        ),
        pytest.param(  # DuckLake has no UNIQUE, so nothing stops a second Manufacturing row landing
            "ces.monthly",
            (
                "insert into lake.raw.bls.ces.industry "
                "from lake.raw.bls.ces.industry where industry_code = '30000000'"
            ),
            "unique_key",
            '"industry_code":"30000000","seasonally_adjusted":true,"rows":2}',
            id="industry-row-duplicated",
        ),
        pytest.param(
            # a fourth decimal of thousands: a fraction of a job, which a bigint would round away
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
            id="fractional-job",
        ),
        pytest.param(
            # one measure of a row from an earlier upload: the row's max lineage would hide it
            "ces.annual",
            (
                "update lake.raw.bls.ces.data_0_allcesseries set dd_as_at_date = "
                "dd_as_at_date - interval 1 month where series_id = 'CEU0500000002'"
            ),
            "one_vintage",
            '{"dd_as_at_date":"2026-04-15T14:00:00',
            id="measure-from-earlier-upload",
        ),
        pytest.param(
            # one measure stamped a month late: max would move its whole row off its release month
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
            id="measure-effective-month-late",
        ),
        pytest.param(  # an annual average in the right month, but not its first day
            "ces.annual",
            (
                "update lake.raw.bls.ces.data_0_allcesseries set dd_effective_date = "
                "dd_effective_date + 1 where series_id = 'CEU0500000002'"
            ),
            "effective_matches_period",
            '{"year":2025,"industry_code":"05000000","dd_effective_date":"2026-01-02"}',
            id="annual-effective-not-first-day",
        ),
        pytest.param(
            # an annual average only of the adjusted series: no second row for unique_key to see
            "ces.annual",
            (
                "update lake.raw.bls.ces.data_0_allcesseries set series_id = 'CES6562110001' "
                "where series_id = 'CEU6562110001' and period = 'M13'"
            ),
            "annual_unadjusted",
            '{"year":2025,"industry_code":"65621100","data_type_code":"01","seasonal":"S"}',
            id="annual-adjusted-only",
        ),
        pytest.param(  # a new level-2 row in ce.industry: a supersector the build does not know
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
            id="supersector-unknown",
        ),
        pytest.param(
            # a re-sorted ce.industry: the nearest level-2 row before an industry is another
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
            id="industry-resorted",
        ),
        pytest.param(  # two industries with one NAICS code: a join to OEWS on it would fan out
            "ces.monthly",
            (
                "update lake.raw.bls.ces.industry set naics_code = '3364' "
                "where industry_code = '31336100'"
            ),
            "naics_code_unique",
            '{"naics_code":"336400","industries":["31336100","31336400"]}',
            id="naics-code-shared",
        ),
        pytest.param(  # B on a monthly observation: not what real_earnings_omit_october describes
            "ces.annual",
            (
                "update lake.raw.bls.ces.data_0_allcesseries set footnote_codes = 'B' "
                "where series_id = 'CES0500000001' and period = 'M10'"
            ),
            "footnote_b_scoped",
            '{"year":2025,"industry_code":"05000000","problem":"B on CES0500000001 M10"}',
            id="footnote-b-on-monthly",
        ),
        pytest.param(  # B on one of a row's two real-earnings averages only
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
            id="footnote-b-on-one-real-earnings",
        ),
        pytest.param(  # P on one measure of a row: the row would silently read as preliminary
            "ces.monthly",
            (
                "update lake.raw.bls.ces.data_0_allcesseries set footnote_codes = 'P' "
                "where series_id = 'CES6562110010'"
            ),
            "preliminary_whole_row",
            '"industry_code":"65621100","seasonally_adjusted":true,"some":true,"every":false}',
            id="preliminary-on-one-measure",
        ),
        pytest.param(  # the same on a diffusion row, whose group has no seasonal column
            "ces.diffusion",
            (
                "update lake.raw.bls.ces.data_0_allcesseries set footnote_codes = null "
                "where series_id = 'CES0500000022'"
            ),
            "preliminary_whole_row",
            '"industry_code":"05000000","some":true,"every":false}',
            id="preliminary-on-one-diffusion-span",
        ),
        pytest.param(  # a data type BLS adds: no table would take it
            "ces.monthly",
            (
                "insert into lake.raw.bls.ces.data_0_allcesseries select * replace "
                "('CES6562110005' as series_id) from lake.raw.bls.ces.data_0_allcesseries "
                "where series_id = 'CES6562110001'"
            ),
            "known_data_types",
            '{"data_type_code":"05","observations":1,"series":["CES6562110005"]}',
            id="data-type-unknown",
        ),
        pytest.param(  # a 1-month diffusion index not seasonally adjusted: no column to hold it
            "ces.diffusion",
            (
                "insert into lake.raw.bls.ces.data_0_allcesseries select * replace "
                "('CEU3000000021' as series_id) from lake.raw.bls.ces.data_0_allcesseries "
                "where series_id = 'CES3000000021'"
            ),
            "fixed_adjustment",
            '{"series_id":"CEU3000000021","year":2026,"period":"M08"}',
            id="diffusion-index-unadjusted",
        ),
        pytest.param(  # a collection rate filed under another industry
            "ces.collection_rates",
            (
                "insert into lake.raw.bls.ces.data_0_allcesseries select * replace "
                "('CEU05000000C1' as series_id) from lake.raw.bls.ces.data_0_allcesseries "
                "where series_id = 'CEU00000000C1'"
            ),
            "fixed_adjustment",
            '{"series_id":"CEU05000000C1","year":2025,"period":"M10"}',
            id="collection-rate-misfiled",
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
