"""``dd-clean house build financial_disclosures``: three lists of filings and their PDFs as one."""

from collections.abc import Callable
from datetime import date
from typing import Final

import pytest
from seed_house_financial_disclosures import ANNUAL, APPLE, schedule_report, trade_report

from dd_clean import cli
from dd_clean.house.financial_disclosures._forms import read_form
from dd_clean.house.financial_disclosures._schedules import parse as parse_schedules
from dd_clean.house.financial_disclosures._trades import code_and_ticker, parse
from duckdata import open_lake

type Execute = Callable[[str], object]

RAW: Final = "lake.raw.house.financial_disclosures"


def built(sql: str) -> list[tuple[object, ...]]:
    """What ``sql`` finds in the clean tables once they are built."""
    cli.app(["house", "build", "financial_disclosures"], result_action="return_value")
    with open_lake() as con:
        con.execute("use lake.data.house.financial_disclosures")
        return con.sql(sql).fetchall()


@pytest.mark.usefixtures("name_keys")
def test_a_filing_is_one_row_whichever_lists_name_it() -> None:
    assert built(
        "select doc_id, filing_type_code, report_kind, is_amendment, filing_date, filer_role, "
        "bioguide_id, "
        "index_rows, member_search_rows, candidate_search_rows from filings order by document_id"
    ) == [
        ("8135597", "O", "annual", False, date(2008, 5, 15), "member", None, 2, 1, 0),
        ("10000001", "C", "candidate", False, date(2024, 7, 1), "candidate", None, 1, 0, 1),
        ("30000001", "X", "extension", False, date(2024, 6, 30), None, None, 1, 0, 0),
        ("8000", "W", "withdrawal", False, None, None, None, 1, 0, 0),
        ("8200001", "P", "ptr", True, None, "former_member", None, 0, 1, 0),
        ("20000001", "P", "ptr", None, date(2024, 6, 1), "member", "D000628", 1, 1, 0),
    ]


def test_a_filing_only_a_search_names_has_its_name_and_seat_read_there(lake: Execute) -> None:
    assert built(
        "select name_prefix, first_name, last_name, name_suffix, state_name, district, "
        "state_district, filing_year_start, filing_year_end from filings where index_rows = 0"
    ) == [("HONORABLE", "JO B.", "DOE", "JR.", "California", 48, "CA48", 2012, 2013)]


def test_a_name_in_a_new_form_stops_no_build(lake: Execute, logs: list[str]) -> None:
    lake(f"update {RAW}.member_search set name = 'Roe, MD, Hon.. Ann' where row_no = 3")  # noqa: S608
    assert built(
        "select filer_name, name_prefix, first_name, last_name, search_name from filings "
        "where index_rows = 0"
    ) == [("Hon.. Ann Roe, MD", None, "Hon.. Ann", "Roe, MD", "Roe, MD, Hon.. Ann")]
    assert any("come apart at the last comma" in line for line in logs)


def test_a_filing_says_whether_its_pdf_is_held(lake: Execute) -> None:
    lake(
        f"insert into {RAW}.documents_missing select 'financial-pdfs/2024/8000', '', 404, "  # noqa: S608
        f"dd_effective_date, dd_as_at_date, dd_sourced_at from {RAW}.asset_type_codes limit 1"
    )
    assert built(
        "select doc_id, pdf_status, pdf_missing_status, text_status, "
        "bool_or(page_text ilike '%apple%') from filings left join documents using (document_id) "
        "left join pages using (document_id) group by all order by min(document_id)"
    ) == [
        ("8135597", "held", None, "text", True),
        ("10000001", "held", None, "text", False),
        ("30000001", "held", None, "text", False),
        ("8000", "missing", 404, None, None),
        ("8200001", "held", None, "none", False),
        ("20000001", "held", None, "text", True),
    ]


def test_an_undated_filing_was_there_by_the_day_its_pdf_was_made(lake: Execute) -> None:
    days = " union all ".join(
        f"select dd_effective_date from {name} where document_id = 'ptr-pdfs/2013/8200001'"  # noqa: S608
        for name in ("filings", "documents", "pages", "ptr_reports")
    )
    assert built(days) == [(date(2013, 3, 20),)] * 4


def test_a_trade_is_read_from_its_columns_and_the_lines_below(lake: Execute) -> None:
    assert built(
        "select * exclude (dd_effective_date, dd_as_at_date, dd_sourced_at) from ptr_transactions"
    ) == [
        (
            "ptr-pdfs/2024/20000001", 1, 1, "Hon. Neal P. Dunn", "Member", "FL02", None, "New",
            "spouse", "SP", "Apple Inc. - Common Stock (AAPL) [ST]", "stock", "ST",
            "Stocks (including ADRs)", "AAPL", "sale_partial", "S (partial)", date(2024, 5, 7),
            date(2024, 5, 9), "$15,001 - $50,000", 15001, 50000, True, "Trust ⇒ IRA",
            "Sold to pay taxes", None, None,
        )
    ]  # fmt: skip


def test_a_ptr_says_how_it_was_read(lake: Execute) -> None:
    assert built(
        "select parse_status, transaction_count, is_amendment, printed_name, signed_date, "
        "initial_public_offering from ptr_reports order by document_id"
    ) == [
        ("unparsed_scan", 0, None, None, None, None),
        ("parsed", 1, False, "Hon. Neal P. Dunn", date(2024, 6, 1), False),
    ]


def test_the_accounts_of_a_ptr_are_listed_with_their_owners(lake: Execute) -> None:
    assert built(
        "select page_no, printed_name, report_kind, vehicle, owner, interest_percent, "
        "location from investment_vehicles where starts_with(document_id, 'ptr-pdfs/')"
    ) == [(1, "Hon. Neal P. Dunn", None, "Trust", "spouse", 33, "US")]


@pytest.mark.parametrize(
    ("asset", "ticker"),
    [
        ("SP Plus Corp (SP) [ST]", "SP"),
        ("A bank (SP) [BA]", None),
        ("My 401(K) [PE]", None),
        ("A fund (EIF) [HE]", None),
        ("A fund (VFIAX) [MF]", "VFIAX"),
    ],
)
def test_only_what_can_be_a_ticker_is_one(asset: str, ticker: str | None) -> None:
    assert code_and_ticker(asset)[1] == ticker


def test_an_extension_says_when_a_report_is_due(lake: Execute) -> None:
    assert built(
        "select parse_status, parse_problems, notice_type, printed_name, request_date, "
        "extension_days, original_due_date, new_due_date, report_type_due, report_year, "
        "signed_date from notices"
    ) == [
        ("parsed", None, "extension", "Mr. Ed Poe", date(2024, 6, 28), 10, date(2024, 7, 1),
         date(2024, 7, 11), "Candidate Report", 2024, None)
    ]  # fmt: skip


def test_a_filing_no_list_names_any_longer_leaves_the_tables_of_trades(lake: Execute) -> None:
    trades = "select count(*) from ptr_transactions"
    assert built(trades) == [(1,)]
    for name, place in (("yearly_index", "doc_id"), ("member_search", "href")):
        lake(f"delete from {RAW}.{name} where {place} like '%20000001%'")  # noqa: S608
    assert built(trades) == [(0,)]


def test_a_trade_that_amends_another_is_seen() -> None:
    amended = APPLE._replace(
        cells=("2000094756", *APPLE.cells[1:]), details=("Filing Status: Amended",)
    )
    report = parse(read_form(trade_report("7", APPLE, amended)), "7")
    assert [(t.transaction_id, t.filing_status, t.description) for t in report.trades] == [
        (None, "New", "Sold to pay taxes"),
        ("2000094756", "Amended", None),
    ]
    assert report.problems == ()


def test_what_cannot_be_read_is_null_and_named() -> None:
    odd = APPLE._replace(cells=(*APPLE.cells[:4], "soon", "05/09/2024", "a lot"))
    report = parse(read_form(trade_report("7", odd)), "8")
    (trade,) = report.trades
    assert (trade.transaction_date, trade.amount, trade.amount_low) == (None, "a lot", None)
    assert [p.partition(":")[0] for p in report.problems] == ["it says it is filing 7", "page 1"]
    assert report.problems[1].endswith("its date, amount cannot be read")


def test_an_asset_is_read_with_its_account_and_the_ends_of_its_band(lake: Execute) -> None:
    assert built(
        "select line_no, printed_name, report_kind, report_year, asset_name, subholding_of, "
        "asset_type, ticker, owner, value, value_low, value_high, income_types, income, "
        "income_low, traded_over_1000, description, location, comment from schedule_a_assets"
    ) == [
        (1, "Hon. Mark Pocan", "annual", 2007, "Apple Inc. (AAPL) [ST]", "My IRA",
         "stock", "AAPL", "spouse", "$1,001 - $15,000", 1001, 15000,
         "Tax-Deferred", None, None, True, "Kept since 1999", None, "See B"),
        (2, "Hon. Mark Pocan", "annual", 2007, "A farm [FA]", None, "farm", None, None,
         "Over $50,000,000", 50000000, None, "Rent", "None", 0, False, None, "Pratt, KS, US", None),
        (3, "Hon. Mark Pocan", "annual", 2007, "A loan [OT]", None, "other", None, "joint",
         "Undetermined", None, None, "Interest", "$.30", 0.3, False, None, None, None),
    ]  # fmt: skip


def test_a_report_says_how_many_lines_each_of_its_schedules_has(lake: Execute) -> None:
    assert built(
        "select parse_status, parse_problems, form, schedule_a_rows, schedule_b_rows, "
        "schedule_h_rows, schedule_j_rows, investment_vehicle_rows, signed_date "
        "from schedule_reports order by document_id"
    ) == [
        ("parsed", None, "A", 3, 1, 1, None, 1, date(2008, 5, 15)),
        ("parsed", None, "B", 0, None, None, 1, 1, date(2025, 5, 15)),
    ]


def test_a_cell_or_schedule_that_is_not_understood_is_named() -> None:
    (source, job, _, below), *_ = ANNUAL[2].rows
    odd = (*ANNUAL[:2], ANNUAL[2]._replace(rows=((source, job, "a lot", below),)), *ANNUAL[4:])
    report = parse_schedules(read_form(schedule_report("7", "Annual Report", 2007, *odd)), "7")
    assert report.problems == (
        (
            "schedule C, page 9: line 1, 'Pratt College | Spouse Salary | a lot': "
            "its amount cannot be read"
        ),
        "its form cannot be read",
    )


@pytest.mark.parametrize(
    ("change", "check"),
    [
        ("yearly_index set last = 'ROE' where row_no = 1", "unique_key"),
        ("candidate_search set filing = 'Gift Waiver'", "types_known"),
        ("yearly_index set state_dst = 'ZZ01' where row_no = 5", "offices_known"),
        ("member_search set filing_year = 'soon' where row_no = 1", "years_read"),
    ],
)
def test_a_list_that_says_something_new_is_refused(
    lake: Execute, logs: list[str], change: str, check: str
) -> None:
    lake(f"update {RAW}.{change}")
    with pytest.raises(SystemExit, match=r"failed: financial_disclosures$"):
        cli.app(["house", "build", "financial_disclosures"])
    assert f"failed check {check}" in logs[-1]
