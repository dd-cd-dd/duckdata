"""What the clean tables say of the seeded reports (``seed_house_foreign_travel``)."""

from collections.abc import Callable
from datetime import date

import pytest
from seed_house_foreign_travel import report

from dd_clean import cli
from dd_clean._polars import CheckError
from dd_clean.house.foreign_travel import build
from dd_clean.house.foreign_travel._lines import read_heading
from dd_clean.house.foreign_travel._texts import read_text
from duckdata import open_lake

type Execute = Callable[[str], object]


@pytest.fixture
def built(lake: Execute) -> Callable[[str], list[tuple[object, ...]]]:
    """The rows of a query, ``$`` the schema, after a build."""
    cli.app(["house", "build", "foreign_travel"], result_action="return_value")

    def rows(sql: str) -> list[tuple[object, ...]]:
        with open_lake() as con:
            return con.sql(sql.replace("$", "lake.data.house.foreign_travel")).fetchall()

    return rows


def test_a_line_is_a_visit_or_a_cost_of_the_person_above_it(
    built: Callable[[str], list[tuple[object, ...]]],
) -> None:
    assert built(
        "select traveler_name, kind, cost_item, country, arrival_date, spent_usd, "
        "is_military_transport, remark from $.travel_lines where report_id = '2013-09-11-01' "
        "order by line_no"
    ) == [
        ("Kay Granger", "visit", None, "Jordan", date(2013, 5, 24), 1141.71, True, None),
        ("Kay Granger", "visit", None, "Israel & Gaza", date(2013, 5, 27), 200.0, False, None),
        ("Kay Granger", "cost", "Commercial airfare", None, None, 8506.4, False, None),
        ("Tim Morrison", "visit", None, "Jordan", date(2013, 5, 24), None, False, "(Lodging)"),
    ]


def test_the_clerks_copy_is_a_printing_and_his_own_day_a_report(
    built: Callable[[str], list[tuple[object, ...]]],
) -> None:
    assert built(
        "select text_filename, report_id, agreement from $.printings "
        "where text_filename not like 'CREC%' order by all"
    ) == [
        ("2013q3sep11.txt", "2013-09-11-01", "same"),
        ("2013q3sep11.txt", "2013-09-11-02", "same"),
        ("2013q4nov20.txt", "2013-11-20-01", "kept"),
    ]


def test_a_report_printed_again_replaces_the_earlier_one(
    built: Callable[[str], list[tuple[object, ...]]],
) -> None:
    assert built(
        "select report_id, is_current, earlier_report_id, parse_status, totals_status "
        "from $.reports order by all"
    ) == [
        ("2013-09-11-01", False, None, "read", "agrees"),
        ("2013-09-11-02", True, None, "nothing spent", "none printed"),
        ("2013-10-12-01", True, "2013-09-11-01", "read", "agrees"),
        ("2013-11-20-01", True, None, "read", "none printed"),
    ]


def test_a_file_that_its_lines_do_not_make_is_refused(lake: Execute) -> None:
    lake("update lake.raw.house.foreign_travel.report_texts set sha256 = 'other'")
    with open_lake("write") as con, pytest.raises(CheckError, match="lines_rebuild_files"):
        build(con)


@pytest.mark.parametrize(
    ("period", "days"),
    [
        ("BETWEEN APR. 1 AND JUNE 31, 2002", (date(2002, 4, 1), date(2002, 6, 30))),
        ("BETWEEN NOV. 19 AND JAN. 3, 2003", (date(2002, 11, 19), date(2003, 1, 3))),
        ("BETWEEN FEB. 21-26, 2002", (date(2002, 2, 21), date(2002, 2, 26))),
        ("BETWEEN OCT. 1", None),
    ],
)
def test_the_days_of_a_heading(period: str, days: tuple[date, date] | None) -> None:
    heading: str = f"REPORT OF EXPENDITURES FOR OFFICIAL FOREIGN TRAVEL, X, EXPENDED {period}"
    assert read_heading(heading, date(2003, 2, 1)).period == days


def test_a_name_goes_on_in_the_line_below() -> None:
    name: str = "Hon. Johnny Isakson (to participate"
    lines: list[str] = report(
        "COMMITTEE ON RULES", [(name, "4/28", "5/1", "Russia", "1,402.00", "", "", "1,402.00")]
    ).splitlines()
    at: int = next(n for n, line in enumerate(lines) if name in line)
    read = read_text("\n".join([*lines[: at + 1], " in CODEL Dreier).", *lines[at + 1 :]]))
    assert [row.label for row in read.reports[0].rows] == [f"{name} in CODEL Dreier)"]
