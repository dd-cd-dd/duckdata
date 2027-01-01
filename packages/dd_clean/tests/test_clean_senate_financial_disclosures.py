"""``dd-clean senate build financial_disclosures``: the list of reports and their pages as one."""

from collections.abc import Callable
from datetime import date
from typing import Final

import pytest
from seed_senate_financial_disclosures import (
    AMENDED,
    DELISTED,
    GONE,
    NOTICE,
    ORIGINAL,
    PAPER,
    RETRADED,
    TRADES,
)

from dd_clean import cli
from duckdata import open_lake

type Execute = Callable[[str], object]

RAW: Final = "lake.raw.senate.financial_disclosures"


def built(sql: str) -> list[tuple[object, ...]]:
    """What ``sql`` finds in the clean tables once they are built."""
    cli.app(["senate", "build", "financial_disclosures"], result_action="return_value")
    with open_lake() as con:
        con.execute("use lake.data.senate.financial_disclosures")
        return con.sql(sql).fetchall()


def test_every_report_ever_listed_is_a_row_with_its_kind_filer_and_status(
    name_keys: Execute,
) -> None:
    toomey = ("Patrick J Toomey", "T000461")
    assert built(
        "select report_id, report_kind, filer_name, bioguide_id, page_status, is_listed "
        "from reports order by report_id"
    ) == [
        (TRADES, "ptr", *toomey, "held", True),
        (RETRADED, "ptr", *toomey, "held", True),
        (ORIGINAL, "annual", *toomey, "held", True),
        (AMENDED, "annual", *toomey, "held", True),
        (PAPER, "ptr", "PATRICK J TOOMEY", "T000461", "held", True),
        (NOTICE, "extension", *toomey, "held", True),
        (GONE, "candidate", "Lucas T Kunce Jr.", None, "not_opened", True),
        (DELISTED, "blind_trust", "PATRICK J TOOMEY", "T000461", "not_fetched", False),
    ]


def test_an_amendment_and_what_it_replaces_name_each_other(name_keys: Execute) -> None:
    assert built(
        "select amendment_no, amends_report_id, amended_by_report_id, is_superseded "
        "from reports where report_year = 2015 order by filing_date"
    ) == [(None, None, AMENDED, True), (1, ORIGINAL, None, False)]


def test_the_head_and_the_comments_of_a_page_are_columns(name_keys: Execute) -> None:
    assert built(
        "select filed_at::varchar, name_on_page, office_on_page, filing_certified, "
        "filing_omitted_assets, filer_comments from reports "
        "where is_amendment and report_kind = 'annual'"
    ) == [
        ("2016-08-13 19:02:00", "The Honorable Patrick J Toomey", "Senator", True, False,
         "Sold in May & June."),
    ]  # fmt: skip


def test_a_row_of_a_table_is_a_line_of_the_text(name_keys: Execute) -> None:
    [(text,)] = built(f"select report_text from report_texts where report_id = '{ORIGINAL}'")  # noqa: S608
    assert "[x] I certify\n[x] Final\n[ ] Omitted\n" in str(text)
    assert "\n\t1\tSelf\tOther (Advance)\tCurb Records Nashville, TN\t$9,500.50\tn/a\n" in str(text)
    assert "Print Report" not in str(text)


def test_a_notice_is_read_into_columns(name_keys: Execute) -> None:
    assert built(
        "select extended_report_kind, report_year, extension_no, extension_days, new_due_date "
        "from extension_notices"
    ) == [("annual", 2016, 1, 90, date(2017, 8, 13))]


def test_an_extension_has_the_number_of_its_page(lake: Execute) -> None:
    lake(f"update {RAW}.reports set title = replace(title, 'Extension 1', 'Extension 2')")  # noqa: S608
    assert built(
        "select title like '%2', extension_no from extension_notices join reports using (report_id)"
    ) == [(True, 1)]


def test_a_report_leads_to_its_files_and_their_text(name_keys: Execute) -> None:
    name_keys(f"delete from {RAW}.documents where media_type = 'image/gif'")  # noqa: S608
    assert built(
        "select report_kind, file_kind, file_title, added_at::varchar, is_held, page_text "
        "from reports join report_files using (report_id) left join pages using (document_id) "
        "order by report_kind"
    ) == [
        ("annual", "attachment", "Gifts.pdf", "2016-08-12 00:05:00", True, "A watch"),
        ("ptr", "page_image", None, None, False, None),
    ]


def test_a_line_of_a_ptr_is_a_transaction_of_its_filer(name_keys: Execute) -> None:
    assert built(
        "select line_no, transaction_no, transaction_date, owner, owner_as_published, "
        "transaction_type, transaction_type_as_published, ticker, asset_name, received_ticker, "
        "received_asset_name, asset_type, asset_type_as_published, amount_low, amount_high, "
        "bond_coupon_percent, bond_maturity, bond_maturity_date, comment, report_date, filing_date "
        "from ptr_transactions where is_superseded is not true order by line_no"
    ) == [
        (1, 2, date(2015, 1, 15), "self", "Self", "exchange", "Exchange", None,
         "Time Warner", "T", "AT&T Inc.", "stock", "Stock", 50_000_000, None, None, None, None,
         None, date(2015, 2, 10), date(2015, 3, 2)),
        (2, 1, date(2015, 1, 14), "dependent_child", "Child", "purchase", "Purchase", None,
         "Penn Turnpike", None, None, None, None, 1_001, 15_000, 5.0, "12/01/29",
         date(2029, 12, 1), "My son's", date(2015, 2, 10), date(2015, 3, 2)),
    ]  # fmt: skip


def test_every_ptr_says_whether_its_trades_were_read(name_keys: Execute) -> None:
    name_keys(
        f"update {RAW}.report_pages set html = case report_id "  # noqa: S608
        f"when '{TRADES}' then replace(html, '(2 transactions', '(3 transactions') "
        f"when '{RETRADED}' then replace(html, 'Over $50,000,000', 'Unknown') "
        "else html end"
    )
    assert built(
        "select r.report_id, parse_status, parse_problems is null, transaction_count, "
        "stated_transaction_count, r.amends_report_id, count(t.report_id) "
        "from ptr_reports as r left join ptr_transactions as t using (report_id) "
        "group by all order by r.report_id"
    ) == [
        (TRADES, "checks_failed", False, 2, 3, None, 2),
        (RETRADED, "unparsed_layout", False, None, None, TRADES, 0),
        (PAPER, "unparsed_scan", True, None, None, None, 0),
    ]


def test_an_asset_has_its_account_its_band_and_its_income(name_keys: Execute) -> None:
    assert built(
        "select asset_no, parent_asset_no, has_holdings, ticker, asset_name, asset_category, "
        "asset_type, owner, value_low, value_high, income_types, income_low, income_high, "
        "income_other_amount, asset_description, asset_location, comment, bioguide_id "
        "from assets where is_superseded is not true order by line_no"
    ) == [
        ("1", None, True, None, "My IRA", "Retirement Plans", "retirement_account", "joint", None,
         None, None, None, None, None, None, None, None, "T000461"),
        ("1.1", "1", False, "T", "AT&T Inc.", "Corporate Securities", "stock", "joint", 0, 1_000,
         "Dividends, Other (Fee)", 201, 1_000, -56.0, None, None, "Sold", "T000461"),
        ("2", None, False, None, "Farm", "Farm/Ranch", "farm", "spouse", 1_000_000, None,
         "Rent/Royalties", 0, 200, None, "Land (north)", "Casper, WY", None, "T000461"),
    ]  # fmt: skip


def test_shares_sold_short_are_an_option_of_that_type(name_keys: Execute) -> None:
    name_keys(
        f"update {RAW}.report_pages set html = replace(html, '<em>Filer comment: </em>Sold', "  # noqa: S608
        "'<em>Strike price:</em> $1,223.13 | Short Sale<br><em>Filer comment: </em>Sold')"
    )
    assert built(
        "select option_type, option_strike_price, comment from assets "
        "where option_type is not null and is_superseded is not true"
    ) == [("Short Sale", 1_223.13, "Sold")]


def test_each_part_has_a_table_of_its_lines(name_keys: Execute) -> None:
    assert built(
        "select income_type, e.amount_low, e.amount_high, asset_name, received_asset_name, part, "
        "liability_type, rate_percent, term, l.is_flagged, source_name, source_location, duties "
        "from earned_income as e join annual_transactions using (report_id) "
        "join liabilities as l using (report_id) join compensation using (report_id) "
        "where e.is_superseded is not true"
    ) == [
        ("Other (Advance)", 9_500.5, 9_500.5, "Time Warner", "AT&T Inc.", "4a", "Mortgage", 3.5,
         "30 years", True, "Blue Yonder", "Dallas, Texas", "Software"),
    ]  # fmt: skip


def test_every_annual_report_says_whether_its_parts_were_read(name_keys: Execute) -> None:
    name_keys(
        f"update {RAW}.report_pages set html = case report_id "  # noqa: S608
        f"when '{ORIGINAL}' then replace(html, '<td>1.1</td>', '<td>1.2</td>') "
        f"when '{AMENDED}' then replace(html, '$250,001 - $500,000', 'Unknown') "
        "else html end"
    )
    assert built(
        "select r.report_id, r.parse_status, r.line_count, p.part, p.answer, p.line_count, "
        "p.parse_status, p.parse_problems from annual_reports as r "
        "left join annual_report_parts as p "
        "on r.report_id = p.report_id and p.parse_status != 'parsed' order by r.report_id"
    ) == [
        (ORIGINAL, "checks_failed", 12, "3", "Yes", 3, "checks_failed", "1.2 follows 1"),
        (
            AMENDED,
            "parsed_with_gaps",
            11,
            "7",
            None,
            None,
            "unparsed_layout",
            "line 1: no band: 'Unknown'",
        ),
        (GONE, "not_opened", None, None, None, None, None, None),
    ]


def test_a_senator_nobody_knows_yet_has_no_id_and_is_named(
    name_keys: Execute, logs: list[str]
) -> None:
    name_keys(f"update {RAW}.reports set last_name = 'Newcomer' where state_code = 'PA'")  # noqa: S608
    assert built("select distinct bioguide_id from reports") == [(None,)]
    assert any("Newcomer" in line for line in logs)


@pytest.mark.parametrize(
    ("change", "check"),
    [
        ("reports set title = 'Gift Report' where title like 'Cand%'", "titles_known"),
        ("reports set date_filed = date '2016-05-17' where title like '%2015 '", "pages_agree"),
        ("searches set records_total = 6 where facet = 'all'", "counts_reconcile"),
        ("report_pages set html = replace(html, 'timely', 'late')", "pages_read"),
    ],
)
def test_a_wrong_build_is_refused(
    name_keys: Execute, logs: list[str], change: str, check: str
) -> None:
    name_keys(f"update {RAW}.{change}")
    with pytest.raises(SystemExit):
        built("select 1")
    assert f"failed check {check}" in logs[-1]
