"""What the clean tables say of the seeded reports (``seed_house_foreign_travel``)."""

from collections.abc import Callable
from datetime import UTC, date, datetime

import polars as pl
import pytest
from seed_house_foreign_travel import report

from dd_clean import cli
from dd_clean._polars import CheckError
from dd_clean.house.foreign_travel import build
from dd_clean.house.foreign_travel._dollars import spent_in, spent_on
from dd_clean.house.foreign_travel._lines import read_heading, read_rows
from dd_clean.house.foreign_travel._texts import read_text
from dd_clean.house.foreign_travel._write import scanned_headings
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
        "select report_id, is_current, earlier_report_id, parse_status, totals_status, "
        "(select count(*) from $.travel_lines l where l.report_id = r.report_id and is_counted) "
        "from $.reports r order by all"
    ) == [
        ("2013-09-11-01", False, None, "parsed", "agrees", 0),
        ("2013-09-11-02", True, None, "nothing_spent", "none_printed", 0),
        ("2013-10-12-01", True, "2013-09-11-01", "parsed", "agrees", 3),
        ("2013-11-20-01", True, None, "parsed", "none_printed", 1),
    ]


@pytest.mark.usefixtures("name_keys")
def test_a_member_who_travels_has_the_id_and_staff_none(
    built: Callable[[str], list[tuple[object, ...]]],
) -> None:
    assert built("select distinct traveler_name, bioguide_id from $.travel_lines order by all") == [
        ("Kay Granger", "G000377"),
        ("Tim Morrison", None),
        ("Tim Reif", None),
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


def test_a_row_that_adds_up_those_above_it_is_no_cost() -> None:
    table: str = report(
        "COMMITTEE ON RULES",
        [
            ("Tim Reif", "5/24", "5/27", "Jordan", "300.00", "1,000.00", "", "1,300.00"),
            ("", "5/27", "5/28", "Israel", "200.00", "", "", "200.00"),
            ("", "", "", "", "500.00", "1,000.00", "", "1,500.00"),
            ("    Commercial airfare", "", "", "", "", "1,000.00", "", "1,000.00"),
        ],
    )
    period: tuple[date, date] = (date(2013, 4, 1), date(2013, 6, 30))
    lines, totals = read_rows(read_text(table).reports[0].rows, period, date(2013, 9, 11))
    assert [line.kind for line in lines] == ["visit", "visit", "cost"]
    assert [(total.first_line, total.lines) for total in totals] == [(0, 2)]


@pytest.mark.parametrize(
    ("cells", "spent"),
    [
        (("1,600,000", "6,845.60", "", "8,445.60"), 8445.6),  # a cost that lost its point
        (("480.00", "", "", "9,999.00"), 480.0),  # the total of a trip, on its last line
        (("245.00", "14,716.10", "", "245.00"), 14961.1),  # a total that leaves the fare out
        (("-53.43", "", "", "(53.43)"), -53.43),  # a refund
    ],
)
def test_the_dollars_of_a_line_that_does_not_add_up(
    cells: tuple[str, str, str, str], spent: float
) -> None:
    table: str = report("COMMITTEE ON RULES", [("Tim Reif", "5/24", "5/27", "Jordan", *cells)])
    period: tuple[date, date] = (date(2013, 4, 1), date(2013, 6, 30))
    lines, _ = read_rows(read_text(table).reports[0].rows, period, date(2013, 9, 11))
    assert spent_on(lines[0]).usd == spent


@pytest.mark.parametrize(
    ("fares", "fare_column", "printed", "spent"),
    [
        # one set a column to the left, under foreign currency
        (("    500.00  ...........", "...........       500.00"), 1000.0, 1020.0, [510.0, 510.0]),
        # one fare of the two together, printed beside both
        (("...........       500.00",) * 2, 500.0, 520.0, [510.0, 10.0]),
    ],
)
def test_the_total_of_a_report_shows_what_its_lines_spent(
    fares: tuple[str, str], fare_column: float, printed: float, spent: list[float]
) -> None:
    table: str = report(
        "COMMITTEE ON RULES",
        [(name, "5/24", "5/27", "Jordan", "10.00", "500.00", "", "") for name in ("A Bo", "C Do")],
    )
    for fare in fares:
        table = table.replace("...........       500.00", f"#{fare}", 1)
    period: tuple[date, date] = (date(2013, 4, 1), date(2013, 6, 30))
    rows = read_text(table.replace("#", "")).reports[0].rows
    lines, _ = read_rows(rows, period, date(2013, 9, 11))
    assert [of.usd for of in spent_in(lines, printed, [20.0, fare_column, None])] == spent


def test_column_names_at_the_end_of_a_heading_begin_its_table() -> None:
    lines: list[str] = report(
        "COMMITTEE ON RULES", [("Misty Costa", "5/24", "5/27", "Jordan", "9.00", "", "", "9.00")]
    ).splitlines()
    top: str = f"{lines[0]} {' '.join(lines[2].split())} {lines[3].strip()}"
    (only,) = read_text("\n".join([top, *lines[5:]])).reports
    assert [row.label for row in only.rows] == ["Misty Costa"]


def test_a_scanned_heading_is_read_through_its_misreadings() -> None:
    page: str = (
        "REPORT OF EXPENDITURES FO R OFFICIAL FOREIGN TRAVEL, COMMITIEE ON ARMED SERVICES, "
        "HOUSE OF REPRESENTATIVES, EXPENDED BETWEEN APR. 1 AND\nJUNE 30, 19 94 Name of Member"
    )
    at: datetime = datetime(2027, 1, 1, tzinfo=UTC)
    (row,) = scanned_headings(
        pl.DataFrame([("scan.pdf", 7, page, date(1994, 8, 8), at, at)], orient="row")
    )
    assert row[5:8] == ("COMMITTEE ON ARMED SERVICES", "committee", "AS00")
    assert row[9:11] == (date(1994, 4, 1), date(1994, 6, 30))
