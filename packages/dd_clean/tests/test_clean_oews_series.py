"""``oews.series``: the build over a seeded ``time.series`` release, its checks and its write.

The release is seeded here, over the ``lake`` fixture's raw ``time.series`` tables: one series of
every kind the decode has a rule for, each with the value and footnote BLS published for it in
May 2025 (the area-relative ones are real-looking).
"""

from collections.abc import Callable
from datetime import UTC, date, datetime

import polars as pl
import pytest
from polars.testing import assert_frame_equal

from dd_clean.bls._oews import OEWS_MEASURES
from dd_clean.bls._oews_series import (
    _DATATYPES,
    OEWS_SERIES,
    build_oews_series,
    write_oews_series,
)
from dd_scrape.bls import OE, bls_table, effective_date, file_schema, stamp
from duckdata import open_lake

type Execute = Callable[[str], None]

AS_AT = datetime(2026, 5, 15, 14, 0, 0, tzinfo=UTC)
SOURCED = datetime(2026, 11, 11, 18, 18, 49, tzinfo=UTC)
SERIES: list[tuple[str, str, str, str, str, float | None, str | None]] = [
    # areatype, area, industry, occupation, datatype, value, footnote
    ("N", "0000000", "000000", "000000", "01", 155495730.0, None),
    ("N", "0000000", "000000", "291211", "13", None, "5"),  # top-coded
    ("N", "0000000", "11--12", "000000", "01", 418040.0, None),  # a one-sector range
    ("N", "0000000", "31--34", "151252", "08", 61.04, None),  # a three-sector range
    ("N", "0000000", "99-100", "000000", "01", 2181830.0, None),  # its end has three digits
    ("N", "0000000", "3250A1", "000000", "01", 556340.0, None),  # a NAICS aggregate
    ("N", "0000000", "999101", "000000", "01", 2775480.0, None),  # all industries, federal
    ("N", "0000000", "611002", "000000", "01", 2640550.0, None),  # 611, state-owned
    ("S", "0600000", "000000", "151252", "16", None, "8"),  # not released
    ("M", "0010180", "000000", "000000", "17", 1.0, None),  # a metro
    ("M", "3900002", "000000", "291211", "04", None, "4"),  # a nonmetro area; paid hourly only
]
"""The seeded release, one row per series."""
EXPECTED: list[tuple[str, ...]] = [
    # area_type, area_name, industry_name, naics_code, ownership, occupation_code,
    # occupation_name, measure, value_status
    ("national", "National", "Cross-industry", "000000", "all", "00-0000", "All Occupations",
     "employment", "published"),
    ("national", "National", "Cross-industry", "000000", "all", "29-1211", "Anesthesiologists",
     "annual_median_wage", "top_coded"),
    ("national", "National", "Sector 11", "11", "all", "00-0000", "All Occupations",
     "employment", "published"),
    ("national", "National", "Sectors 31-33", "31-33", "all", "15-1252", "Software Developers",
     "hourly_median_wage", "published"),
    ("national", "National", "Sector 99", "99", "all", "00-0000", "All Occupations",
     "employment", "published"),
    ("national", "National", "Chemicals", "3250A1", "all", "00-0000", "All Occupations",
     "employment", "published"),
    ("national", "National", "Federal", "000000", "federal", "00-0000", "All Occupations",
     "employment", "published"),
    ("national", "National", "Education, state", "611000", "state", "00-0000",
     "All Occupations", "employment", "published"),
    ("state", "California", "Cross-industry", "000000", "all", "15-1252", "Software Developers",
     "employment_per_1000_jobs", "not_released"),
    ("metro", "Abilene, TX", "Cross-industry", "000000", "all", "00-0000", "All Occupations",
     "location_quotient", "published"),
    ("nonmetro", "Ohio nonmetro", "Cross-industry", "000000", "all", "29-1211",
     "Anesthesiologists", "annual_mean_wage", "not_applicable"),
]  # fmt: skip
"""The decoded labels of each ``SERIES`` row, in the same order."""
LABELS: dict[str, pl.DataFrame] = {
    "oe.area": pl.DataFrame(
        {
            "state_code": ["00", "06", "48", "39"],
            "area_code": ["0000000", "0600000", "0010180", "3900002"],
            "areatype_code": ["N", "S", "M", "M"],
            "area_name": ["National", "California", "Abilene, TX", "Ohio nonmetro"],
        },
        schema=file_schema(OE, "oe.area"),
    ),
    "oe.industry": pl.DataFrame(
        {
            "industry_code": [
                *("000000", "11--12", "31--34", "99-100", "3250A1", "999101", "611002")
            ],
            "industry_name": [
                *("Cross-industry", "Sector 11", "Sectors 31-33", "Sector 99", "Chemicals"),
                *("Federal", "Education, state"),
            ],
            "display_level": [0, 1, 1, 1, 4, 1, 3],
            "selectable": [True] * 7,
            "sort_sequence": [1, 2, 3, 4, 5, 6, 7],
        },
        schema=file_schema(OE, "oe.industry"),
    ),
    "oe.occupation": pl.DataFrame(
        {
            "occupation_code": ["000000", "151252", "291211"],
            "occupation_name": ["All Occupations", "Software Developers", "Anesthesiologists"],
            "occupation_description": ["", "", ""],
            "display_level": [0, 3, 3],
            "selectable": [True, True, True],
            "sort_sequence": [1, 2, 3],
        },
        schema=file_schema(OE, "oe.occupation"),
    ),
}
"""The label tables of the seeded release."""
LINEAGE: tuple[date, datetime, datetime] = (date(2026, 4, 1), AS_AT, SOURCED)
"""The lineage of every built row: its observation's (``dd_effective_date`` is April 1 after
May 2025)."""


def _seed(lake: Execute) -> pl.DataFrame:
    """Replace the ``lake`` fixture's raw ``time.series`` tables with the seeded release; return
    the ``oews.series`` rows it must build, lineage included."""
    ids: list[str] = [f"OEU{a}{area}{i}{o}{d}" for a, area, i, o, d, *_ in SERIES]
    raw: dict[str, pl.DataFrame] = {
        **LABELS,
        "oe.series": pl.DataFrame(
            [
                {
                    "series_id": sid,
                    "seasonal": "U",
                    "areatype_code": a,
                    "industry_code": i,
                    "occupation_code": o,
                    "datatype_code": d,
                    "state_code": area[:2],
                    "area_code": area,
                    "sector_code": "00",
                    "series_title": sid,
                    "footnote_codes": "1",  # the series' own footnote is not the value's
                    "begin_year": 2025,
                    "begin_period": "A01",
                    "end_year": 2025,
                    "end_period": "A01",
                }
                for sid, (a, area, i, o, d, *_) in zip(ids, SERIES, strict=True)
            ],
            schema=file_schema(OE, "oe.series"),
        ),
        "oe.data.1.AllData": pl.DataFrame(
            {
                "series_id": ids,
                "year": [2025] * len(SERIES),
                "period": ["A01"] * len(SERIES),
                "value": [s[5] for s in SERIES],
                "footnote_codes": [s[6] for s in SERIES],
            },
            schema=file_schema(OE, "oe.data.1.AllData"),
        ),
    }
    with open_lake("write") as con:
        for name, df in raw.items():
            stamped: pl.LazyFrame = stamp(
                df.lazy(),
                effective_date=effective_date(name, AS_AT),
                as_at=AS_AT,
                sourced_at=SOURCED,
            )
            con.register("src", stamped.collect_batches(lazy=True))
            con.execute(f"create or replace table {bls_table(name)} as from src")
            con.unregister("src")
    return pl.DataFrame(
        [
            (sid, 2025, "M25", e[0], s[1], e[1], s[2], e[2], *e[3:8], s[5], e[8], *LINEAGE)
            for sid, s, e in zip(ids, SERIES, EXPECTED, strict=True)
        ],
        schema=OEWS_SERIES.schema,
        orient="row",
    ).sort("series_id")


def _lake_rows() -> pl.DataFrame:
    """What ``lake.data.bls.oews.series`` holds, in key order."""
    with open_lake() as con:
        return pl.DataFrame(con.sql(f"from {OEWS_SERIES.name} order by series_id"))


def test_build_decodes_every_kind_of_series_and_write_replaces_the_table(lake: Execute) -> None:
    expected: pl.DataFrame = _seed(lake)
    assert len(_DATATYPES) == 17
    assert set(_DATATYPES.values()) <= OEWS_MEASURES.keys()
    with open_lake("write") as con:
        built: pl.LazyFrame = build_oews_series(con)
        assert built.collect_schema() == OEWS_SERIES.schema
        assert_frame_equal(built.collect(), expected)
        assert write_oews_series(con, built) == len(SERIES)
        assert write_oews_series(con, built) == len(SERIES)  # replaced, not appended
    assert_frame_equal(_lake_rows(), expected)


@pytest.mark.parametrize(
    ("check", "broken"),
    [  # each is one statement on the seeded raw tables, named by the check it must fail
        ("labels_found", "update {d} set footnote_codes = '7' where footnote_codes = '8'"),
        ("labels_found", "update {d} set year = 2026"),  # past the last verified year
        ("labels_found", "update {s} set industry_code = '61--6x' where industry_code = '11--12'"),
        ("labels_found", "delete from {s} where areatype_code = 'S'"),
        ("unique_key", "insert into {o} from {o} where occupation_code = '151252'"),
        ("value_matches_status", "update {d} set value = 0 where footnote_codes = '4'"),
        ("effective_matches_period", "update {d} set dd_effective_date = '2026-05-01'"),
        ("single_period", "update {d} set period = 'A02' where footnote_codes = '5'"),
        (  # a series with no observation
            "rows_reconcile",
            "insert into {s} select * replace (series_id || 'X' as series_id) from {s}",
        ),
    ],
)  # fmt: skip
def test_a_broken_release_fails_its_check_and_keeps_the_previous_rows(
    lake: Execute, check: str, broken: str
) -> None:
    expected: pl.DataFrame = _seed(lake)
    with open_lake("write") as con:
        write_oews_series(con, build_oews_series(con))
    lake(
        broken.format(
            d=bls_table("oe.data.1.AllData"), s=bls_table("oe.series"), o=bls_table("oe.occupation")
        )
    )
    with open_lake("write") as con, pytest.raises(AssertionError, match=f"check {check}:"):
        write_oews_series(con, build_oews_series(con))
    assert_frame_equal(_lake_rows(), expected)


def test_write_refuses_a_drifted_or_empty_build(lake: Execute) -> None:
    _seed(lake)
    with open_lake("write") as con:
        built: pl.LazyFrame = build_oews_series(con)
        with pytest.raises(ValueError, match="drifted from its schema"):
            write_oews_series(con, built.drop("value_status"))
        with pytest.raises(ValueError, match="nothing to write"):
            write_oews_series(con, built.head(0))
