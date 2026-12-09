"""The nine SAE tables: their rows written from the seeded observations, the bands they are built
in and the checks that refuse a broken build."""

from collections.abc import Callable, Mapping
from datetime import date

import polars as pl
import pytest
from polars.testing import assert_frame_equal

from dd_clean._polars import verified
from dd_clean.bls._sae import (
    SAE_MEASURES,
    SAE_TABLES,
    SaeTable,
    build_sae,
    industry_level,
    sae_bands,
    sae_checks,
    supersector_code,
    write_sae,
)
from duckdata import AS_AT_DATE, LINEAGE, SOURCED_AT, open_lake

type Execute = Callable[[str], None]

TP: tuple[str, str, str, str, str] = (
    "05000000",
    "Total Private",
    "aggregate",
    "05",
    "Total Private",
)
"""Total private's industry columns: code, name, level, supersector code and name."""
TNF: tuple[str, str, str, str, str] = ("00000000", "Total Nonfarm", "total", "00", "Total Nonfarm")
CA: tuple[str, str] = ("06", "California")
DALLAS: tuple[str, str] = ("19100", "Dallas-Fort Worth-Arlington, TX")
DIVISION: tuple[str, str] = ("35614", "New York-Jersey City-White Plains, NY-NJ")
SEP: date = date(2026, 9, 1)
EXPECTED: Mapping[SaeTable, list[tuple[object, ...]]] = {
    # without measures and lineage, in key order: year, date (monthly), the area's code and name,
    # the five industry columns, preliminary (monthly). No row of a type 26 alone in its month.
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
        (2023, date(2023, 7, 1), *DALLAS, *TNF, False),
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
PINS: list[tuple[SaeTable, dict[str, object], dict[str, object]]] = [
    (  # every measure from its own seasonal code and data type: no two seeded values are equal
        "sae.state_monthly",
        {"date": SEP, "state_fips": "06", "industry_code": "05000000"},
        {
            "employment_not_seasonally_adjusted": 15542300,  # SMU..01 15,542.3 thousand
            "employment_seasonally_adjusted": 15398700,  # SMS..01 15,398.7
            "production_employment": 12441600,  # SMU..06 12,441.6
            "avg_weekly_hours": 34.6,  # 02
            "avg_hourly_earnings": 42.58,  # 03
            "avg_weekly_earnings": 1473.27,  # 11
            "production_avg_weekly_hours": 33.9,  # 07
            "production_avg_hourly_earnings": 35.12,  # 08
            "production_avg_weekly_earnings": 1190.57,  # 30
        },
    ),
    (  # BLS's M13, not the months' mean; hours of 9 months and earnings of 11 null
        "sae.state_annual",
        {"year": 2013, "state_fips": "72"},
        {
            "employment_not_seasonally_adjusted": 696500,
            "avg_weekly_hours": None,
            "avg_hourly_earnings": None,
        },
    ),
    (  # the span of data type 24, not 21's
        "sae.diffusion_index",
        {"date": SEP, "universe": "states", "span_months": 12},
        {"diffusion_index": 79.4},
    ),
]
"""(table, key, {column: value}): the measures the build's own checks cannot tell apart."""


def test_write_holds_one_row_per_published_cell_built_a_year_at_a_time(
    read_built: Mapping[str, list[list[str]]], raw: Mapping[str, pl.DataFrame]
) -> None:
    """Every table through ``write_sae`` and its checks, a slice per year (``session_built``)."""
    stamps: list[tuple[object, ...]] = (
        raw["sm.data.1.AllData"].select(AS_AT_DATE, SOURCED_AT).unique().rows()
    )
    assert [line for line in read_built["bls"] if line[0].startswith("lake.data.bls.sae.")] == [
        [target, str(len(EXPECTED[name])), "rows"] for name, (target, _, _) in SAE_TABLES.items()
    ]
    written: dict[SaeTable, pl.DataFrame] = {}
    with open_lake() as con:
        for name, (target, schema, key) in SAE_TABLES.items():
            written[name] = pl.DataFrame(verified(con, target, schema).order(", ".join(key)))
    for name, rows in written.items():
        dimensions: list[str] = [
            c for c in rows.columns if c not in {*SAE_MEASURES, "diffusion_index", *LINEAGE}
        ]
        assert rows.select(dimensions).rows() == EXPECTED[name], name
        assert rows.select(AS_AT_DATE, SOURCED_AT).unique().rows() == stamps, name
    for name, key, cells in PINS:
        assert written[name].filter(**key).select(list(cells)).rows(named=True) == [cells]


def test_industry_level_and_supersector_by_code_then_shape() -> None:
    """The codes the seeded build does not level; ``95000000`` fails ``labels_found`` below."""
    cases: list[tuple[str, str | None, str]] = [
        ("43400089", "sector", "40"),  # hand-kept: by shape a naics5_6
        ("90922000", "government_detail", "90"),
        ("65620000", "sector", "65"),
        ("31336000", "naics3", "30"),
        ("65621100", "naics4", "65"),
        ("42449110", "naics5_6", "40"),
        ("4244911", None, "40"),  # not 8 digits
    ]
    code: pl.Expr = pl.col("code")
    got: pl.DataFrame = pl.DataFrame({"code": [c for c, _, _ in cases]}).select(
        code, level=industry_level(code), supersector=supersector_code(code)
    )
    assert got.rows() == cases


@pytest.mark.parametrize(
    ("band", "bands"),
    [
        pytest.param(150_000, [(-(2**15), 2**15 - 1)], id="seeds-one-slice"),
        # 2013, 2025: 32 + 24 monthly observations
        pytest.param(40, [(-(2**15), 2025), (2026, 2**15 - 1)], id="split-between-years"),
    ],
)
@pytest.mark.usefixtures("read_lake")
def test_bands_start_at_a_year_and_cover_every_year(
    monkeypatch: pytest.MonkeyPatch, band: int, bands: list[tuple[int, int]]
) -> None:
    monkeypatch.setattr("dd_clean.bls._sae._BAND", band)
    with open_lake() as con:
        assert sae_bands(con, "sae.state_monthly") == bands


def test_write_replaces_the_whole_table(lake: Execute) -> None:
    with open_lake("write") as con:
        assert write_sae(con, "sae.state_monthly") == 28
    lake(
        "delete from lake.raw.bls.sae.data_1_alldata "
        "where series_id like 'SMU72%' or series_id like 'SMU06%' and year = 2025"
    )
    with open_lake("write") as con:  # again, from fewer raw rows: none of the first build stays
        assert write_sae(con, "sae.state_monthly") == 4
        assert con.sql("select count(*) from lake.data.bls.sae.state_monthly").fetchall() == [(4,)]


def test_write_refuses_an_empty_build(lake: Execute) -> None:
    lake("delete from lake.raw.bls.sae.data_1_alldata where series_id like 'SMU369356%'")
    with open_lake("write") as con, pytest.raises(ValueError, match="nothing to write"):
        write_sae(con, "sae.new_york_city_annual")


@pytest.mark.usefixtures("read_lake")
def test_values_reconcile_refuses_a_lost_job_and_a_year_raw_does_not_publish() -> None:
    with open_lake() as con:
        built: pl.DataFrame = build_sae(con, "sae.metro_monthly").collect()
        tampered: pl.DataFrame = pl.concat(
            [
                built.with_columns(  # 4,191.9 thousand truncated a job short, as a bare cast does
                    employment_not_seasonally_adjusted=pl.col("employment_not_seasonally_adjusted")
                    - (pl.col("date") == date(2023, 7, 1)).cast(pl.Int64)
                ),
                built.filter(pl.col("date") == date(2025, 1, 1)).with_columns(
                    year=pl.lit(2030, pl.Int16),
                    date=pl.col("date").dt.offset_by("5y"),
                    dd_effective_date=pl.col("dd_effective_date").dt.offset_by("5y"),
                ),
            ]
        )
        with pytest.raises(AssertionError, match="failed check values_reconcile: ") as e:
            sae_checks(con, "sae.metro_monthly", tampered)
    assert (
        '{"year":2023,"measure":"employment_not_seasonally_adjusted","built":1,"published":1,'
        '"built_sum":4191899.0,"published_sum":4191900.0}'
    ) in str(e.value)
    assert '{"year":2030,"measure":"employment_not_seasonally_adjusted","built":1,' in str(e.value)


def _observation(
    series_id: str, year: int, period: str, value: float, footnote: str | None = "P"
) -> str:
    """SQL adding one ``sm.data.1.AllData`` row, stamped as the seeded ones are."""
    month: int = int(period[1:])
    effective: date = date(year + 1, 1, 1) if month >= 12 else date(year, month + 1, 1)
    return (
        "insert into lake.raw.bls.sae.data_1_alldata select "  # noqa: S608
        f"'{series_id}', {year}, '{period}', {value}, "
        f"{'null' if footnote is None else repr(footnote)}, date '{effective}', "
        "dd_as_at_date, dd_sourced_at from lake.raw.bls.sae.data_1_alldata limit 1"
    )


def _industry(code: str, name: str) -> str:
    """SQL adding one ``sm.industry`` row."""
    return (
        f"insert into lake.raw.bls.sae.industry select '{code}', '{name}', "  # noqa: S608
        "dd_effective_date, dd_as_at_date, dd_sourced_at from lake.raw.bls.sae.industry limit 1"
    )


@pytest.mark.parametrize(
    ("name", "mutations", "check", "offending"),
    [
        pytest.param(  # a label table that repeats a code
            "sae.state_monthly",
            [
                (
                    "insert into lake.raw.bls.sae.industry from lake.raw.bls.sae.industry "
                    "where industry_code = '05000000'"
                )
            ],
            "unique_key",
            '{"date":"2013-01-01","state_fips":"72","industry_code":"05000000","rows":2}',
            id="label-code-repeated",
        ),
        pytest.param(  # an adjusted month with no unadjusted twin
            "sae.state_monthly",
            [_observation("SMS06000000500000001", 2026, "M08", 15390.2, None)],
            "labels_found",
            '"date":"2026-08-01","state_fips":"06"',
            id="adjusted-month-without-unadjusted",
        ),
        pytest.param(  # an industry sm.industry does not name
            "sae.state_monthly",
            [_observation("SMU06000005551100001", 2026, "M09", 12.3)],
            "labels_found",
            '"industry_code":"55511000","industry_name":null',
            id="industry-unnamed",
        ),
        pytest.param(  # a new xx000000 code: no level
            "sae.state_monthly",
            [
                _industry("95000000", "Something New"),
                _observation("SMU06000009500000001", 2026, "M09", 12.3),
            ],
            "labels_found",
            '"industry_code":"95000000","industry_name":"Something New","industry_level":null',
            id="industry-code-unleveled",
        ),
        pytest.param(  # a diffusion index of a span no column takes
            "sae.diffusion_index",
            [_observation("SMS00000000000000025", 2026, "M09", 50.0)],
            "labels_found",
            '"universe":"states","span_months":null',
            id="diffusion-span-unknown",
        ),
        pytest.param(
            "sae.metro_monthly",
            [
                (
                    "update lake.raw.bls.sae.data_1_alldata "
                    "set dd_effective_date = date '2026-09-01' "
                    "where substr(series_id, 4) = '48191000000000001' and year = 2026"
                )
            ],
            "effective_matches_period",
            (
                '{"date":"2026-09-01","metro_code":"19100","industry_code":"00000000",'
                '"dd_effective_date":"2026-09-01"}'
            ),
            id="effective-date-off-period",
        ),
        pytest.param(
            "sae.state_annual",
            [_observation("SMS06000000500000001", 2025, "M13", 15250.0, None)],
            "annual_unadjusted",
            '{"series_id":"SMS06000000500000001","year":2025,"period":"M13"}',
            id="annual-adjusted-only",
        ),
        pytest.param(  # a data type no column takes
            "sae.state_monthly",
            [_observation("SMU06000000500000004", 2026, "M09", 3.1)],
            "values_reconcile",
            '{"year":2026,"measure":null,"built":0,"published":1,',
            id="data-type-unknown",
        ),
        pytest.param(  # two codes of one level that nest
            "sae.state_monthly",
            [_industry("42449110", "Five"), _industry("42449111", "Six")],
            "levels_disjoint",
            '{"problem":"42449110 nests 42449111"}',
            id="levels-nest",
        ),
        pytest.param(  # state government beside state and local
            "sae.state_monthly",
            [
                _industry("90920000", "State Government"),
                _observation("SMU11000009092000001", 2026, "M09", 20.1),
            ],
            "levels_disjoint",
            '{"problem":"90940000 beside the state/local split in 2026-09-01 11"}',
            id="state-beside-state-and-local",
        ),
        pytest.param(
            # an area code of no route, observed and listed: its rows would be in no table
            "sae.state_monthly",
            [
                _observation("SMU06123450000000001", 2026, "M09", 12.3),
                (
                    "insert into lake.raw.bls.sae.series select * replace "
                    "('SMU06123450000000001' as series_id) from lake.raw.bls.sae.series limit 1"
                ),
            ],
            "routed",
            (
                '{"series_id":"SMU06123450000000001","file":"sm.data.1.AllData"}\n'
                '{"series_id":"SMU06123450000000001","file":"sm.series"}'
            ),
            id="area-code-unrouted",
        ),
        pytest.param(
            "sae.state_monthly",
            [
                (
                    "update lake.raw.bls.sae.data_1_alldata set value = 12441.6123 "
                    "where series_id = 'SMU06000000500000006'"
                )
            ],
            "counts_whole",
            '"series_id":"SMU06000000500000006","year":2026,"period":"M09","value":12441.6123',
            id="fractional-job",
        ),
        pytest.param(  # each slice one upload, but not the same one
            "sae.state_monthly",
            [
                (
                    "update lake.raw.bls.sae.data_1_alldata "
                    "set dd_as_at_date = dd_as_at_date + interval 1 day where year = 2025"
                )
            ],
            "one_vintage",
            '{"dd_as_at_date":"2026-05-16T14:00:00+00:00"}',
            id="slices-from-two-uploads",
        ),
        pytest.param(
            "sae.state_monthly",
            [
                (
                    "update lake.raw.bls.sae.data_1_alldata set footnote_codes = null "
                    "where series_id = 'SMU06000000500000003' and year = 2026"
                )
            ],
            "footnote_whole_row",
            '"industry_code":"05000000","any":true,"all":false',
            id="footnote-on-part-of-row",
        ),
    ],
)
def test_a_broken_invariant_fails_its_check_and_keeps_the_previous_rows(
    built_lake: Execute,
    monkeypatch: pytest.MonkeyPatch,
    *,
    name: SaeTable,
    mutations: list[str],
    check: str,
    offending: str,
) -> None:
    """Checked a slice per year, as the checks of a large table are."""
    target, schema, _ = SAE_TABLES[name]
    with open_lake() as con:  # the table as built from the unbroken raw
        before: pl.DataFrame = pl.DataFrame(verified(con, target, schema))
    for sql in mutations:
        built_lake(sql)
    monkeypatch.setattr("dd_clean.bls._sae._BAND", 1)
    with open_lake("write") as con:
        with pytest.raises(AssertionError, match=rf"{target} failed check {check}: ") as e:
            write_sae(con, name)
        assert offending in str(e.value)
        assert_frame_equal(pl.DataFrame(verified(con, target, schema)), before)
