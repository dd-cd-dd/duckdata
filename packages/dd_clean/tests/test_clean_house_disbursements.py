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
        "select line_no, payee_name, payee_printed, service_start_date, description, amount_usd "
        "from transactions where repair = 'cells_shifted'"
    ) == [
        (
            3,
            "CITI PCARD-CNDTL CR GOOGLE GOOGLE ST",
            "CITI PCARD-CNDTL CR; GOOGLE GOOGLE ST",
            date(2022, 7, 1),
            "SOFTWARE  LESS THAN  $500",
            Decimal("-3.17"),
        )
    ]


def test_the_later_layout_says_whose_office_it_is(lake: Execute) -> None:
    assert built(
        "select member_name, coded_district, budget_year, budget_year_type, object_class, "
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
            "century, appropriation_inferred",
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
        (2, "2022 HON. JODY B. HICE"),
        (3, "2022 HON. JODY B. HICE"),
        (3, "FISCAL YEAR 2022 SUPPLIES AND MATERIALS"),
        (4, "FISCAL YEAR 2022 SUPPLIES AND MATERIALS"),
    ]


def test_a_row_of_a_csv_has_the_appropriation_and_page_of_its_line_in_the_book(
    lake: Execute,
) -> None:
    assert built(
        "select line_no, appropriation, page_no from transactions where quarter = '2022Q3' "
        "order by 1"
    ) == [
        (1, "MEMBERS REPRESENTATIONAL ALLOW", 2),
        (3, "MEMBERS REPRESENTATIONAL ALLOW", 3),
        (7, "STATIONERY REVOLVING FUND", 4),
    ]


def test_a_heading_the_book_leaves_out_is_put_back_and_marked(lake: Execute) -> None:
    assert built(
        "select program, appropriation from transactions "
        "where contains(repair, 'appropriation_inferred') union "
        "from summary select program, appropriation "
        "where repair = 'appropriation_inferred'"
    ) == [("OFFICIAL EXPENSES OF MEMBERS", "MEMBERS REPRESENTATIONAL ALLOW")]


def test_a_quarter_whose_book_has_not_landed_has_the_rows_of_its_csvs(lake: Execute) -> None:
    lake(
        "delete from lake.raw.house.disbursements.documents "
        "where document_id = '2024Q4/single_volume'"
    )
    assert built(
        "select appropriation, page_no, amount_usd from transactions where quarter = '2024Q4'"
    ) == [(None, None, Decimal("120.45"))]


def test_a_book_the_house_has_moved_is_still_the_same(lake: Execute) -> None:
    lake(
        "update lake.raw.house.disbursements.files set url = replace(url, '2010Q3', 'moved') "
        "where quarter = '2010Q3'"
    )
    assert built("select distinct file_name from transactions where quarter = '2010Q3'") == [
        ("moved single_volume.pdf",)
    ]


def test_a_quarter_without_csvs_has_the_lines_of_its_book(lake: Execute) -> None:
    assert built(
        "select page_no, appropriation, member_name, object_class, transaction_date, "
        "transaction_code_name, payee_printed, service_end_date, description, amount_usd "
        "from transactions where quarter = '2010Q3' order by line_no"
    ) == [
        (
            page_no,
            "MEMBERS REPRESENTATION ALLOW",
            "JANE Q. ROE JR.",
            object_class,
            *cells,
        )
        for page_no, object_class, *cells in (
            (
                2,
                "PERSONNEL COMPENSATION",
                None,
                None,
                "DOE, JOHN",
                date(2010, 9, 30),
                "DISTRICT OFFICE MANAGER..",
                Decimal("12000.00"),
            ),
            (
                2,
                "RENT COMMUNICATION UTILITIES",
                date(2010, 8, 2),
                "Accounts Payable",
                "ACME, INC",
                date(2010, 7, 31),
                "TOLLS",
                Decimal("90.00"),
            ),
            (
                3,
                "RENT COMMUNICATION UTILITIES",
                date(2010, 8, 9),
                "Accounts Payable",
                "ACME, INC",
                date(2010, 8, 31),
                "TOLLS",
                Decimal("-15.50"),
            ),
            (
                3,
                "RENT COMMUNICATION UTILITIES",
                None,
                "General Ledger",
                None,
                date(2010, 8, 31),
                "TOLLS",
                Decimal("1.00"),
            ),
        )
    ]


def test_a_book_says_how_it_was_read(lake: Execute) -> None:
    assert built(
        "select document_id, parse_status, first_page, last_page, office_count, "
        "offices_reconciled, csv_row_count, csv_rows_located from parses order by 1"
    ) == [
        ("2010Q3/single_volume", "parsed", 2, 3, 1, 1, None, None),
        ("2022Q3/single_volume", "parsed", 2, 4, 2, 2, 14, 14),
        ("2024Q4/single_volume", "parsed", 2, 2, 1, 1, 7, 7),
    ]


@pytest.mark.usefixtures("name_keys")
def test_a_member_has_the_allowance_and_mail_only_the_book_gives() -> None:
    assert built(
        "select organization, offices.bioguide_id, allowances.bioguide_id, "
        "state, district, allowances.amount_usd, pieces, cost_usd, "
        "offices.amount_usd from offices join lake.data.house.disbursements.allowances "
        "using (quarter, organization) join lake.data.house.disbursements.mass_communications "
        "using (quarter, state, district) where quarter = '2010Q3'"
    ) == [
        (
            "2010 HON. JANE Q. ROE, JR.",
            "R000001",
            "R000001",
            "AS",
            "00",
            Decimal("1400000.00"),
            1000,
            Decimal("500.00"),
            Decimal("12075.50"),
        )
    ]


def test_a_later_book_amends_an_allowance(lake: Execute) -> None:
    assert built(
        "select quarter, period_quarter, amount_usd, is_current from allowances "
        "where state = 'AS' order by 1"
    ) == [
        ("2010Q3", "2010Q3", Decimal("1400000.00"), False),
        ("2022Q3", "2010Q3", Decimal("1450000.00"), True),
    ]


def test_a_book_without_a_table_that_all_have_is_refused(lake: Execute, logs: list[str]) -> None:
    built("select 1 from allowances")
    lake(
        "update lake.data.house.disbursements.pages "
        "set page_text = replace(page_text, 'Representational Allowance', 'Allowance') "
        "where document_id = '2024Q4/single_volume'"
    )
    with pytest.raises(SystemExit):
        cli.app(["house", "build", "disbursements"])
    assert any("2024Q4/single_volume allowances: 0 rows" in line for line in logs)


def test_a_table_of_a_book_says_how_it_was_read_and_checked(lake: Execute) -> None:
    assert built(
        "select table_name, parse_status, first_page, row_count, checks_passed, failed_checks "
        "from table_parses where quarter = '2010Q3' order by 1"
    ) == [
        ("accountability", "parsed", 1, 1, 5, []),
        ("allowances", "parsed", 5, 441, 1, []),
        ("appropriations", "parsed", 1, 5, 9, []),
        ("employee_index", "parsed", 6, 1, 1, []),
        ("excluded_payees", "not_printed", None, 0, 0, []),
        ("general_fund_receipts", "parsed", 1, 2, 2, []),
        ("mass_communications", "parsed", 4, 1, 1, []),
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
