"""``oews.series``: the decode of the seeded ``time.series`` release (conftest's ``TIME_SERIES``),
its checks and its write."""

from collections.abc import Callable, Mapping

import polars as pl
import pytest

from dd_clean.bls import OEWS_SERIES, build_oews_series, write_oews_series
from dd_scrape.bls import bls_table
from duckdata import LINEAGE, open_lake

type Execute = Callable[[str], None]

NATION: tuple[str, str, str] = ("national", "0000000", "National")
CROSS: tuple[str, str, str, str] = ("000000", "Cross-industry", "000000", "all")
ALL: tuple[str, str] = ("00-0000", "All Occupations")
EXPECTED: list[tuple[object, ...]] = [
    # in series_id order: series_id, area_type, area_code, area_name, industry_code,
    # industry_name, naics_code, ownership, occupation_code, occupation_name, measure, value,
    # value_status
    ("OEUM001018000000000000017", "metro", "0010180", "Abilene, TX", *CROSS, *ALL,
     "location_quotient", 1.0, "published"),
    ("OEUM390000200000029121104", "nonmetro", "3900002", "Ohio nonmetro", *CROSS,
     "29-1211", "Anesthesiologists", "annual_mean_wage", None, "not_applicable"),
    ("OEUN000000000000000000001", *NATION, *CROSS, *ALL, "employment", 155495730.0,
     "published"),
    ("OEUN000000000000029121113", *NATION, *CROSS, "29-1211", "Anesthesiologists",
     "annual_median_wage", None, "top_coded"),
    ("OEUN000000011--1200000001", *NATION, "11--12", "Sector 11", "11", "all", *ALL,
     "employment", 418040.0, "published"),
    ("OEUN000000031--3415125208", *NATION, "31--34", "Sectors 31-33", "31-33", "all",
     "15-1252", "Software Developers", "hourly_median_wage", 61.04, "published"),
    ("OEUN00000003250A100000001", *NATION, "3250A1", "Chemicals", "3250A1", "all", *ALL,
     "employment", 556340.0, "published"),
    ("OEUN000000061100200000001", *NATION, "611002", "Education, state", "611000", "state",
     *ALL, "employment", 2640550.0, "published"),
    ("OEUN000000099-10000000001", *NATION, "99-100", "Sector 99", "99", "all", *ALL,
     "employment", 2181830.0, "published"),
    ("OEUN000000099910100000001", *NATION, "999101", "Federal", "000000", "federal", *ALL,
     "employment", 2775480.0, "published"),
    ("OEUS060000000000015125216", "state", "0600000", "California", *CROSS, "15-1252",
     "Software Developers", "employment_per_1000_jobs", None, "not_released"),
]  # fmt: skip
"""The rows ``oews.series`` must hold, without the release's year, methodology and lineage."""


def test_write_decodes_every_kind_of_series(lake: Execute, raw: Mapping[str, pl.DataFrame]) -> None:
    with open_lake("write") as con:
        write_oews_series(con, build_oews_series(con))
        held: pl.DataFrame = pl.DataFrame(con.sql(f"from {OEWS_SERIES.name} order by series_id"))
    assert held.drop("year", "methodology_code", *LINEAGE).rows() == EXPECTED
    # the observation's lineage, never the build's clock
    assert held.select("year", "methodology_code", *LINEAGE).unique().rows() == [
        (2025, "M25", *raw["oe.data.1.AllData"].select(LINEAGE).row(0))
    ]


@pytest.mark.parametrize(
    ("check", "broken"),
    [  # each is one statement on the seeded raw tables, named by the check it must fail
        pytest.param(
            "labels_found",
            "update {d} set footnote_codes = '7' where footnote_codes = '8'",
            id="unknown-footnote",
        ),
        pytest.param("labels_found", "update {d} set year = 2026", id="year-past-last-verified"),
        pytest.param(
            "labels_found",
            "update {s} set industry_code = '61--6x' where industry_code = '11--12'",
            id="unparsable-industry-range",
        ),
        pytest.param(
            "labels_found", "delete from {s} where areatype_code = 'S'", id="area-type-unseen"
        ),
        pytest.param(
            "unique_key",
            "insert into {o} from {o} where occupation_code = '151252'",
            id="duplicate-occupation-label",
        ),
        pytest.param(
            "value_matches_status",
            "update {d} set value = 0 where footnote_codes = '4'",
            id="value-with-null-status",
        ),
        pytest.param(
            "effective_matches_period",
            "update {d} set dd_effective_date = '2026-05-01'",
            id="effective-date-off-period",
        ),
        pytest.param(
            "single_period",
            "update {d} set period = 'A02' where footnote_codes = '5'",
            id="second-period",
        ),
        pytest.param(
            "rows_reconcile",
            "insert into {s} select * replace (series_id || 'X' as series_id) from {s}",
            id="series-without-observation",
        ),
    ],
)
def test_a_broken_release_fails_its_check(lake: Execute, check: str, broken: str) -> None:
    lake(
        broken.format(
            d=bls_table("oe.data.1.AllData"), s=bls_table("oe.series"), o=bls_table("oe.occupation")
        )
    )
    with open_lake("write") as con, pytest.raises(AssertionError, match=f"check {check}:"):
        write_oews_series(con, build_oews_series(con))
