"""The nine SAE tables: V13, the lazy polars build over the seeded observations, the checks and
the write."""

from collections.abc import Callable, Mapping
from datetime import UTC, date, datetime

import polars as pl
import pytest

from dd_clean._polars import verified
from dd_clean.bls._sae import (
    SAE_MEASURES,
    SAE_NULLABLE,
    SAE_TABLES,
    SaeTable,
    build_sae,
    industry_level,
    write_sae,
)
from duckdata import AS_AT_DATE, EFFECTIVE_DATE, SOURCED_AT, open_lake, tables

type Execute = Callable[[str], None]

AS_AT: datetime = datetime(2026, 5, 15, 14, 0, 0, tzinfo=UTC)
"""The seeded rows' ``dd_as_at_date`` (conftest's)."""
SOURCED: datetime = datetime(2026, 11, 7, 16, 51, 5, tzinfo=UTC)
"""The seeded rows' ``dd_sourced_at`` (conftest's)."""
CALIFORNIA: dict[str, object] = {
    "employment_not_seasonally_adjusted": 15542300,  # SMU..01 15,542.3 thousand
    "employment_seasonally_adjusted": 15398700,  # SMS..01 15,398.7
    "production_employment": 12441600,  # SMU..06 12,441.6
    "avg_weekly_hours": 34.6,  # 02
    "avg_hourly_earnings": 42.58,  # 03
    "avg_weekly_earnings": 1473.27,  # 11
    "production_avg_weekly_hours": 33.9,  # 07
    "production_avg_hourly_earnings": 35.12,  # 08
    "production_avg_weekly_earnings": 1190.57,  # 30
}
"""California total private, 2026-09, as seeded: every measure, no two values equal, so a
swapped ``SAE_MEASURES`` entry moves a value the tests see."""

TP: tuple[str, str, str, str, str] = (
    "05000000",
    "Total Private",
    "aggregate",
    "05",
    "Total Private",
)
"""Total private's industry columns: code, name, level, supersector code and name."""
TNF: tuple[str, str, str, str, str] = (
    "00000000",
    "Total Nonfarm",
    "total",
    "00",
    "Total Nonfarm",
)
CA: tuple[str, str] = ("06", "California")
DALLAS: tuple[str, str] = ("19100", "Dallas-Fort Worth-Arlington, TX")
DIVISION: tuple[str, str] = ("35614", "New York-Jersey City-White Plains, NY-NJ")
SEP: date = date(2026, 9, 1)
EXPECTED: Mapping[SaeTable, list[tuple[object, ...]]] = {
    # without measures and lineage, in key order: year, date (monthly), the area's code and name,
    # the five industry columns, preliminary (monthly)
    "sae.state_monthly": [
        *((2013, date(2013, m, 1), "72", "Puerto Rico", *TP, False) for m in range(1, 13)),
        *((2025, date(2025, m, 1), *CA, *TP, False) for m in range(1, 13)),
        (2026, SEP, *CA, *TP, True),
        (2026, SEP, *CA, "31000000", "Durable Goods", "supersector_part", "30", "Manufacturing",
         True),
        (2026, SEP, *CA, "70722511", "Full-Service Restaurants", "naics5_6", "70",
         "Leisure and Hospitality", True),
        (2026, SEP, "11", "District of Columbia", "90940000", "Total State and Local Government",
         "government_ownership", "90", "Government", True),
    ],
    "sae.state_annual": [(2013, "72", "Puerto Rico", *TP), (2025, *CA, *TP)],
    "sae.metro_monthly": [
        *((2025, date(2025, m, 1), *DALLAS, *TNF, False) for m in range(1, 13)),
        (2026, SEP, *DALLAS, *TNF, True),
    ],
    "sae.metro_annual": [(2025, *DALLAS, *TNF)],
    # Tacoma's 1982 filler is no row
    "sae.metro_division_monthly": [
        *((2025, date(2025, m, 1), *DIVISION, *TNF, False) for m in range(1, 13)),
        (2026, SEP, *DIVISION, *TNF, True),
    ],
    "sae.metro_division_annual": [(2025, *DIVISION, *TNF)],
    "sae.new_york_city_monthly": [
        *((2025, date(2025, m, 1), *TNF, False) for m in range(1, 13)),
        (2026, SEP, *TNF, True),
    ],
    "sae.new_york_city_annual": [(2025, *TNF)],
    "sae.diffusion_index": [  # + universe, span_months, preliminary
        (2026, date(2026, 8, 1), "msas", 12, False),
        (2026, SEP, "msas", 1, True),
        (2026, SEP, "states", 1, True),
        (2026, SEP, "states", 12, True),
    ],
}  # fmt: skip
"""The seeded rows of each table without measures and lineage, in key order."""
CELLS: list[tuple[SaeTable, dict[str, object], dict[str, object]]] = [
    (  # every measure, each from its own seasonal code and data type; a type 26 beside them
        "sae.state_monthly",
        {"date": SEP, "state_fips": "06", "industry_code": "05000000"},
        CALIFORNIA,
    ),
    (  # a month of two published measures: the others null
        "sae.state_monthly",
        {"date": date(2025, 3, 1), "state_fips": "06", "industry_code": "05000000"},
        {
            "employment_not_seasonally_adjusted": 15203000,
            "employment_seasonally_adjusted": None,
            "production_employment": None,
            "avg_weekly_hours": None,
            "avg_hourly_earnings": 41.0 + 3 / 100,
        },
    ),
    (  # Puerto Rico's hours start in April
        "sae.state_monthly",
        {"date": date(2013, 3, 1), "state_fips": "72", "industry_code": "05000000"},
        {"employment_not_seasonally_adjusted": 693000, "avg_weekly_hours": None},
    ),
    (
        "sae.state_monthly",
        {"date": date(2013, 4, 1), "state_fips": "72", "industry_code": "05000000"},
        {"employment_not_seasonally_adjusted": 694000, "avg_weekly_hours": 40.0 + 4 / 10},
    ),
    (  # BLS's annual averages, not the months' mean (15,206.5 and 41.065)
        "sae.state_annual",
        {"year": 2025, "state_fips": "06", "industry_code": "05000000"},
        {
            "employment_not_seasonally_adjusted": 15255500,
            "avg_hourly_earnings": 41.32,
            "production_employment": None,
            "avg_weekly_hours": None,
        },
    ),
    (  # a partial year: hours averaged over 9 months are null, employment of 12 kept
        "sae.state_annual",
        {"year": 2013, "state_fips": "72", "industry_code": "05000000"},
        {"employment_not_seasonally_adjusted": 696500, "avg_weekly_hours": None},
    ),
    (  # adjusted beside unadjusted
        "sae.metro_monthly",
        {"date": SEP, "metro_code": "19100", "industry_code": "00000000"},
        {
            "employment_not_seasonally_adjusted": 4352100,
            "employment_seasonally_adjusted": 4321000,
            "avg_weekly_hours": None,
        },
    ),
    (
        "sae.metro_annual",
        {"year": 2025, "metro_code": "19100", "industry_code": "00000000"},
        {"employment_not_seasonally_adjusted": 4306500},
    ),
    (
        "sae.metro_division_monthly",
        {"date": SEP, "division_code": "35614", "industry_code": "00000000"},
        {"employment_not_seasonally_adjusted": 6390300, "employment_seasonally_adjusted": None},
    ),
    (
        "sae.metro_division_annual",
        {"year": 2025, "division_code": "35614", "industry_code": "00000000"},
        {"employment_not_seasonally_adjusted": 6306500},
    ),
    (
        "sae.new_york_city_monthly",
        {"date": SEP, "industry_code": "00000000"},
        {"employment_not_seasonally_adjusted": 4801900, "production_employment": None},
    ),
    (
        "sae.new_york_city_annual",
        {"year": 2025, "industry_code": "00000000"},
        {"employment_not_seasonally_adjusted": 4756500},
    ),
    (
        "sae.diffusion_index",
        {"date": SEP, "universe": "states", "span_months": 12},
        {"diffusion_index": 79.4, "preliminary": True},
    ),
    (
        "sae.diffusion_index",
        {"date": date(2026, 8, 1), "universe": "msas", "span_months": 12},
        {"diffusion_index": 60.5, "preliminary": False},
    ),
]
"""(table, key, {column: value}): measures pinned to their raw values on hand-computed rows."""


def _built(name: SaeTable) -> pl.DataFrame:
    with open_lake() as con:
        return build_sae(con, name).collect()


def test_every_sae_table_is_declared_as_its_build_writes_it(lake: Execute) -> None:
    """V13 declares each table with its build's schema, order included, NOT NULL on all but the
    measures other than employment_not_seasonally_adjusted."""
    with open_lake() as con:
        assert tables(con, "data", "bls.sae") == sorted(
            t.name.rpartition(".")[2] for t in SAE_TABLES.values()
        )
        for name, schema, _ in SAE_TABLES.values():
            verified(con, name, schema)
            nullable: list[str] = [
                c
                for (c,) in con.execute(
                    "select column_name from duckdb_columns() where database_name = 'lake' "
                    "and schema_name = 'sae' and table_name = ? and is_nullable "
                    "order by column_index",
                    [name.rpartition(".")[2]],
                ).fetchall()
            ]
            assert nullable == [c for c in schema if c in SAE_NULLABLE], name


@pytest.mark.parametrize("name", list(SAE_TABLES))
def test_build_holds_one_row_per_published_cell(lake: Execute, name: SaeTable) -> None:
    built: pl.DataFrame = _built(name)
    _, schema, key = SAE_TABLES[name]
    assert built.schema == schema
    dimensions: list[str] = [
        c
        for c in schema
        if c not in SAE_MEASURES
        and c not in (EFFECTIVE_DATE, AS_AT_DATE, SOURCED_AT)
        and c != "diffusion_index"
    ]
    assert built.select(dimensions).rows() == EXPECTED[name]
    assert built.select(key).is_unique().all()


@pytest.mark.parametrize(("name", "key", "cells"), CELLS)
def test_each_measure_is_its_raw_value(
    lake: Execute, name: SaeTable, key: dict[str, object], cells: dict[str, object]
) -> None:
    row: pl.DataFrame = _built(name).filter(**key)
    assert row.select(list(cells)).rows(named=True) == [cells]


def test_every_measure_of_the_seeded_california_row_is_distinct(
    raw: Mapping[str, pl.DataFrame],
) -> None:
    """The pin above sees a swapped SAE_MEASURES entry only if no two seeded values are equal."""
    seeded: pl.DataFrame = raw["sm.data.1.AllData"].filter(
        pl.col("series_id").str.contains(r"^SM[US]060000005000000(01|02|03|06|07|08|11|30)$"),
        year=2026,
        period="M09",
    )
    assert seeded["value"].n_unique() == len(seeded) == len(SAE_MEASURES) == len(CALIFORNIA)


def test_lineage_is_the_raw_rows_and_effective_date_follows_the_period(lake: Execute) -> None:
    monthly: pl.DataFrame = _built("sae.state_monthly").filter(date=SEP, industry_code="05000000")
    annual: pl.DataFrame = _built("sae.state_annual").filter(year=2025)
    assert monthly.select(EFFECTIVE_DATE, AS_AT_DATE, SOURCED_AT).rows() == [
        (date(2026, 10, 1), AS_AT, SOURCED)
    ]
    assert annual.select(EFFECTIVE_DATE, AS_AT_DATE, SOURCED_AT).rows() == [
        (date(2026, 1, 1), AS_AT, SOURCED)
    ]


@pytest.mark.parametrize(
    ("code", "level"),
    [
        ("00000000", "total"),
        ("05000000", "aggregate"),
        ("08000000", "aggregate"),
        ("15000000", "supersector"),
        ("90000000", "supersector"),
        ("10000000", "supersector_part"),
        ("43000000", "supersector_part"),
        ("90910000", "government_ownership"),
        ("90940000", "government_ownership"),
        ("90922000", "government_detail"),
        ("90931611", "government_detail"),
        ("95000000", None),  # a new supersector: null, so labels_found refuses it
        ("65620000", "naics_sector"),
        ("43400089", "naics_sector"),
        ("31336000", "naics3"),
        ("65621100", "naics4"),
        ("70722511", "naics5_6"),
        ("42449110", "naics5_6"),
        ("4244911", None),  # not 8 digits
    ],
)
def test_industry_level_by_code_then_shape(code: str, level: str | None) -> None:
    got: pl.DataFrame = pl.DataFrame({"code": [code]}).select(level=industry_level(pl.col("code")))
    assert got.item() == level


def test_write_replaces_the_whole_table(lake: Execute) -> None:
    with open_lake("write") as con:
        assert write_sae(con, "sae.state_monthly", build_sae(con, "sae.state_monthly")) == 28
    lake(
        "delete from lake.raw.bls.sae.data_1_alldata "
        "where series_id like 'SMU72%' or series_id like 'SMU06%' and year = 2025"
    )
    with open_lake("write") as con:  # again, from fewer raw rows: none of the first build stays
        assert write_sae(con, "sae.state_monthly", build_sae(con, "sae.state_monthly")) == 4
        assert con.sql("select count(*) from lake.data.bls.sae.state_monthly").fetchall() == [(4,)]


def test_write_refuses_an_empty_build(lake: Execute) -> None:
    lake("delete from lake.raw.bls.sae.data_1_alldata where series_id like 'SMU369356%'")
    with open_lake("write") as con, pytest.raises(ValueError, match="nothing to write"):
        write_sae(con, "sae.new_york_city_annual", build_sae(con, "sae.new_york_city_annual"))


def test_a_period_that_is_not_a_month_fails_the_build(lake: Execute) -> None:
    lake(
        _observation(
            "SMU36935610000000001", 2026, "M14", 4800.0, footnote=None, effective=date(2026, 10, 1)
        )
    )
    with open_lake("write") as con, pytest.raises(pl.exceptions.InvalidOperationError):
        write_sae(con, "sae.new_york_city_monthly", build_sae(con, "sae.new_york_city_monthly"))


def _observation(
    series_id: str, year: int, period: str, value: float, *, footnote: str | None, effective: date
) -> str:
    """SQL adding one ``sm.data.1.AllData`` row, stamped as the seeded ones are."""
    return (
        "insert into lake.raw.bls.sae.data_1_alldata select "  # noqa: S608
        f"'{series_id}', {year}, '{period}', {value}, "
        f"{'null' if footnote is None else repr(footnote)}, date '{effective}', "
        "dd_as_at_date, dd_sourced_at from lake.raw.bls.sae.data_1_alldata limit 1"
    )


def _label(table: str, code: str, name: str) -> str:
    """SQL adding one row to a two-column ``sm`` label table."""
    return (
        f"insert into lake.raw.bls.sae.{table} select '{code}', '{name}', "  # noqa: S608
        f"dd_effective_date, dd_as_at_date, dd_sourced_at from lake.raw.bls.sae.{table} limit 1"
    )


@pytest.mark.parametrize(
    ("name", "mutations", "check"),
    [
        (  # a label table that repeats a code
            "sae.state_monthly",
            [
                (
                    "insert into lake.raw.bls.sae.industry from lake.raw.bls.sae.industry "
                    "where industry_code = '05000000'"
                )
            ],
            "unique_key",
        ),
        (  # an adjusted month with no unadjusted twin
            "sae.state_monthly",
            [
                _observation(
                    "SMS06000000500000001",
                    2026,
                    "M08",
                    15390.2,
                    footnote=None,
                    effective=date(2026, 9, 1),
                )
            ],
            "labels_found",
        ),
        (  # an industry sm.industry does not name
            "sae.state_monthly",
            [
                _observation(
                    "SMU06000005551100001",
                    2026,
                    "M09",
                    12.3,
                    footnote="P",
                    effective=date(2026, 10, 1),
                )
            ],
            "labels_found",
        ),
        (  # a new xx000000 code: no level
            "sae.state_monthly",
            [
                _label("industry", "95000000", "Something New"),
                _observation(
                    "SMU06000009500000001",
                    2026,
                    "M09",
                    12.3,
                    footnote="P",
                    effective=date(2026, 10, 1),
                ),
            ],
            "labels_found",
        ),
        (  # a diffusion index of a span no column takes
            "sae.diffusion_index",
            [
                _observation(
                    "SMS00000000000000025",
                    2026,
                    "M09",
                    50.0,
                    footnote="P",
                    effective=date(2026, 10, 1),
                )
            ],
            "labels_found",
        ),
        (
            "sae.metro_monthly",
            [
                (
                    "update lake.raw.bls.sae.data_1_alldata "
                    "set dd_effective_date = date '2026-09-01' "
                    "where substr(series_id, 4) = '48191000000000001' and year = 2026"
                )
            ],
            "effective_matches_period",
        ),
        (
            "sae.state_annual",
            [
                _observation(
                    "SMS06000000500000001",
                    2025,
                    "M13",
                    15250.0,
                    footnote=None,
                    effective=date(2026, 1, 1),
                )
            ],
            "annual_unadjusted",
        ),
        (  # a data type no column takes
            "sae.state_monthly",
            [
                _observation(
                    "SMU06000000500000004",
                    2026,
                    "M09",
                    3.1,
                    footnote="P",
                    effective=date(2026, 10, 1),
                )
            ],
            "values_reconcile",
        ),
        (  # two codes of one level that nest
            "sae.state_monthly",
            [_label("industry", "42449110", "Five"), _label("industry", "42449111", "Six")],
            "levels_disjoint",
        ),
        (  # state government beside state and local
            "sae.state_monthly",
            [
                _label("industry", "90920000", "State Government"),
                _observation(
                    "SMU11000009092000001",
                    2026,
                    "M09",
                    20.1,
                    footnote="P",
                    effective=date(2026, 10, 1),
                ),
            ],
            "levels_disjoint",
        ),
        (  # an area code of no route
            "sae.new_york_city_monthly",
            [
                (
                    "insert into lake.raw.bls.sae.series select * "
                    "replace ('SMU06123450000000001' as series_id) "
                    "from lake.raw.bls.sae.series limit 1"
                )
            ],
            "routed",
        ),
        (
            "sae.state_monthly",
            [
                (
                    "update lake.raw.bls.sae.data_1_alldata set value = 12441.6123 "
                    "where series_id = 'SMU06000000500000006'"
                )
            ],
            "counts_whole",
        ),
        (
            "sae.new_york_city_monthly",
            [
                (
                    "update lake.raw.bls.sae.data_1_alldata set dd_as_at_date = dd_as_at_date "
                    "+ interval 1 day where series_id = 'SMU36935610000000001' and period = 'M01'"
                )
            ],
            "one_vintage",
        ),
        (
            "sae.state_monthly",
            [
                (
                    "update lake.raw.bls.sae.data_1_alldata set footnote_codes = null "
                    "where series_id = 'SMU06000000500000003' and year = 2026"
                )
            ],
            "footnote_whole_row",
        ),
    ],
)
def test_a_broken_invariant_fails_its_check_and_writes_nothing(
    lake: Execute, name: SaeTable, mutations: list[str], check: str
) -> None:
    for sql in mutations:
        lake(sql)
    with (
        open_lake("write") as con,
        pytest.raises(AssertionError, match=f"failed check {check}: "),
    ):
        write_sae(con, name, build_sae(con, name))
    with open_lake() as con:
        assert con.sql(f"select count(*) from {SAE_TABLES[name].name}").fetchall() == [(0,)]  # noqa: S608
