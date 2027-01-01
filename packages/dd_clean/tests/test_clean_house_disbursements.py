"""``dd-clean house build disbursements``: typed rows that add up to what the House prints."""

from collections.abc import Callable
from datetime import date
from decimal import Decimal

import pytest

from dd_clean import cli
from duckdata import open_lake

type Execute = Callable[[str], object]


def built(sql: str) -> list[tuple[object, ...]]:
    """``found``, all of it built."""
    cli.app(["house", "build", "disbursements"], result_action="return_value")
    return found(sql)


def found(sql: str) -> list[tuple[object, ...]]:
    """What ``sql`` finds in ``lake.data.house.disbursements``."""
    with open_lake() as con:
        return con.sql(sql.replace("from ", "from lake.data.house.disbursements.")).fetchall()


def test_a_payee_split_by_a_comma_is_whole_again(lake: Execute) -> None:
    assert built(
        "select line_no, payee_name, card_merchant, service_start_date, description, amount_usd "
        "from transactions where repair = 'cells_shifted'"
    ) == [
        (
            3,
            "CITI PCARD-CNDTL CR,GOOGLE GOOGLE ST",
            "CNDTL CR,GOOGLE GOOGLE ST",
            date(2022, 7, 1),
            "SOFTWARE  LESS THAN  $500",
            Decimal("-3.17"),
        )
    ]


def test_the_later_layout_says_whose_office_it_is(lake: Execute) -> None:
    assert built(
        "select member_name, state_district, budget_year, budget_year_type, object_class, "
        "vendor_id, service_start_date, repair, document_id "
        "from transactions where quarter = '2024Q4'"
    ) == [
        (
            "MIKE JOHNSON",
            "LA04",
            2024,
            "legislative",
            "RENT COMMUNICATION UTILITIES",
            "33707",
            date(2024, 10, 14),
            "start_year",
            "2024Q4/single_volume",
        )
    ]


def test_a_total_says_what_it_adds_up(lake: Execute) -> None:
    assert built(
        "select line_no, total_of, program, object_class from totals "
        "where organization = 'FISCAL YEAR 2022 SUPPLIES AND MATERIALS' order by line_no"
    ) == [
        (8, "object_class", "SUPPLIES AND MATERIALS", "SUPPLIES AND MATERIALS"),
        (9, "program", "SUPPLIES AND MATERIALS", None),
        (10, "office", None, None),
    ]


def test_an_office_goes_on_to_the_page_after_its_heading(lake: Execute) -> None:
    assert built(
        "select page_no, organization from office_pages where quarter = '2022Q3' order by all"
    ) == [
        (1, "2022 HON. JODY B. HICE"),
        (2, "2022 HON. JODY B. HICE"),
        (2, "FISCAL YEAR 2022 SUPPLIES AND MATERIALS"),
        (3, "FISCAL YEAR 2022 SUPPLIES AND MATERIALS"),
    ]


def test_rows_that_miss_their_printed_total_keep_the_quarter_as_it_was(
    lake: Execute, logs: list[str]
) -> None:
    before = built("select * from transactions order by all")
    lake(
        "update lake.raw.house.disbursements.detail set amount = '12001' "
        "where quarter = '2022Q3' and row_no = 1"
    )
    with pytest.raises(SystemExit):
        cli.app(["house", "build", "disbursements"])
    assert any("totals_reconcile" in line for line in logs)
    assert found("select * from transactions order by all") == before
