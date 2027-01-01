"""``dd-clean senate build disbursements``: a report once, whatever it is published in."""

from collections.abc import Callable
from datetime import date
from decimal import Decimal

import pytest
from seed_senate_disbursements import SCAN, SERIES, SIGNED, VOLUME_1, VOLUME_2

from dd_clean import cli
from dd_clean._polars import CheckError
from dd_clean.senate._disbursement_lines import funding_years
from dd_clean.senate._disbursement_pictures import typed
from dd_clean.senate._disbursement_reader import read_report
from dd_clean.senate.disbursements import Period, build, period
from duckdata import open_lake

type Execute = Callable[[str], object]


def built(sql: str) -> list[tuple[object, ...]]:
    cli.app(["senate", "build", "disbursements"], result_action="return_value")
    with open_lake() as con:
        return con.sql(sql.replace("from ", "from lake.data.senate.disbursements.")).fetchall()


def test_editions_and_volumes_of_a_report_are_one_row(lake: Execute) -> None:
    assert built("select report_id, package_count, page_count from reports order by all") == [
        (SIGNED, 2, 3),
        (SCAN, 1, 1),
        (VOLUME_1, 2, 2),
    ]


def test_each_report_is_counted_once(lake: Execute) -> None:
    assert built("select document_id, part_no from report_parts where is_counted order by 1") == [
        (f"{SIGNED}.pdf", None),
        (f"{SCAN}.pdf", None),
        (f"{VOLUME_1}.pdf", 1),
        (f"{VOLUME_2}.pdf", 2),
    ]


def test_a_file_that_has_not_landed_is_said_to_be(lake: Execute) -> None:
    assert built(
        "select is_pdf_landed, pdf_page_count, page_count, page_texts_landed from report_parts "
        "where package_id like 'SERIALSET-14088%'"
    ) == [(False, None, 1, 0)]


def test_a_cover_page_is_with_its_pdf(lake: Execute) -> None:
    assert built("select cover_text from report_parts where cover_document_id is not null") == [
        ("119th Congress R&E\n\nPart I",)
    ]


def test_a_period_the_title_lacks_is_from_a_page(lake: Execute) -> None:
    assert built(
        "select period_start, period_end, period_basis, period_page_no from reports "
        "where period_source = 'page'"
    ) == [(date(1845, 12, 6), date(1846, 12, 5), "year_ending", 1)]


def test_a_page_has_its_lines_words_and_boxes(lake: Execute) -> None:
    assert built(
        "select p.page_text, w.word, w.whole_word, w.has_hyphen, l.box_kind, l.top_px "
        "from scanned_pages p join lake.data.senate.disbursements.scanned_words w "
        "using (document_id) join lake.data.senate.disbursements.scanned_layout l "
        "on l.document_id = w.document_id and l.box_no = w.line_box_no where w.word_no = 5"
    ) == [
        (
            "expended during the year end-\ning on the 5th December, 1846",
            "end",
            "ending",
            True,
            "TextLine",
            2,
        )
    ]


def test_a_page_gpo_has_no_more_goes(lake: Execute) -> None:
    built("select 1 from reports")
    lake("delete from lake.raw.senate.disbursements.package_files where file_name like '%-0551.%'")
    assert built("select count(*) from scanned_words") == [(0,)]


def test_a_report_is_read_line_by_line(lake: Execute) -> None:
    assert built(
        "select page_no, office_name, funding_year, object_class, object_class_code, voucher_no, "
        "voucher_line_no, payee_name, service_end_date, description, detail, "
        "amount_usd from lines order by line_no"
    ) == [
        (2, "SENATOR JANE ROE", "2026", kind, *rest)
        for kind, *rest in (
            ("Travel and Transportation of Persons", "21", "DV1", 1, "CITIBANK", date(2026, 4, 2),
             "TRAIN", "WASHINGTON TO DOVER", 40),
            ("Travel and Transportation of Persons", "21", "DV1", 2, "CITIBANK", date(2026, 4, 2),
             "TAXI", None, 20),
            (None, None, "DV2", 1, "THE SERGEANT", None, "TAXI", None, 5),
            (None, None, "DV2", 2, "THE SERGEANT", None, "TAXI", None, -5),
            ("Net Payroll Expenses", "11", None, None, None, None,
             "PERSONNEL COMP. FULL-TIME PERMANENT", None, 700),
        )
    ]  # fmt: skip


def test_the_mail_is_by_office_and_quarter(lake: Execute) -> None:
    assert built(
        "select period_end, office_name, allocation_usd, pieces, pieces_per_capita, cost_usd "
        "from mail_allocations order by line_no"
    ) == [
        (date(2026, 6, 30), "ROE", 41_000, 1_200, Decimal("0.01"), 20.5),
        (date(2026, 6, 30), "RULES COMMITTEE", None, 0, None, 0),
    ]


@pytest.mark.usefixtures("name_keys")
def test_a_senators_office_and_mail_have_the_senators_id() -> None:
    assert (
        built(
            "select member_name, bioguide_id from accounts union all "
            "from mail_allocations select 'JANE ROE', bioguide_id where allocation_usd > 0"
        )
        == [("JANE ROE", "R000002")] * 2
    )


def test_an_account_has_the_number_and_years_of_its_money(lake: Execute) -> None:
    assert (
        built(
            "select appropriation_no, first_funding_year, last_funding_year from accounts "
            "union all by name from appropriations select appropriation_no, first_funding_year, "
            "last_funding_year where not is_total"
        )
        == [("0130", 2026, 2026)] * 2
    )


@pytest.mark.parametrize(
    ("printed", "until", "years"),
    [("1115", 2013, (2011, 2015)), ("2022", 2021, (2020, 2022)), ("2022", 2022, (2022, 2022)),
     ("X (NO-YEAR)", 2022, None)],
)  # fmt: skip
def test_funding_years(printed: str, until: int, years: tuple[int, int] | None) -> None:
    assert funding_years(printed, until, "0127") == years


def test_a_page_typed_by_hand_has_its_figures() -> None:
    found = read_report((n, runs, False) for n, runs in typed("GPO-CDOC-118sdoc8").items())
    assert sum(line.cents for line in found.lines) == 61_855_38


def test_pay_is_by_person(lake: Execute) -> None:
    assert built(
        "select employee_name, position, days_worked, period_end, amount_usd from salaries"
    ) == [("DOE, JOHN Q", "CLERK", "FROM JUL. 1", date(2026, 9, 30), 700)]


def test_a_sum_that_is_not_that_of_its_lines_is_told(lake: Execute) -> None:
    assert built(
        "select parse_status, sums_checked, sums_reconciled, lines_match, sheet_matches, "
        "salaries_match, summary_matches from parses "
        "join lake.data.senate.disbursements.accounts using (document_id)"
    ) == [("checks_failed", 2, 1, False, True, True, True)]


def test_a_pdf_that_is_not_read_says_why(lake: Execute) -> None:
    lake(
        "update lake.raw.senate.disbursements.package_files "
        "set sha256 = 'another' where file_name = 'GPO-CDOC-119sdoc8.pdf'"
    )
    assert built("select document_id, parse_status from parses order by all") == [
        (f"{SIGNED}.pdf", "not_landed"),
        (f"{SCAN}.pdf", "unparsed_scan"),
        (f"{VOLUME_1}.pdf", "unparsed_scan"),
        (f"{VOLUME_2}.pdf", "not_landed"),
    ]


def test_gpos_list_is_read(lake: Execute) -> None:
    assert built(
        "select citation, title, serial_set_volume, pdf_mib, report_id from senate_documents"
    ) == [("S. Doc. 29-28", "Report: of expenditures", "Serial Set No. 494 - Documents", 0.5, SCAN)]


@pytest.mark.parametrize(
    ("delete", "message"),
    [
        (f"package_files where file_name = '{SCAN}.pdf'", "each report has PDFs to count"),
        (f"packages where package_id = '{SERIES}'", "whose record has landed"),
        ("report_files", "report_files is empty"),
    ],
)
def test_a_report_without_its_files_is_refused(lake: Execute, delete: str, message: str) -> None:
    lake(f"delete from lake.raw.senate.disbursements.{delete}")  # noqa: S608
    with open_lake("write") as con, pytest.raises((CheckError, ValueError), match=message):
        build(con)


def test_a_period_the_senate_gives_otherwise_is_beside_the_title_s(lake: Execute) -> None:
    lake(
        "update lake.raw.senate.disbursements.report_files "
        "set period = 'April 1, 2026 to October 30, 2026'"
    )
    assert built("select period_end, senate_period from reports where senate_period <> ''") == [
        (date(2026, 9, 30), "April 1, 2026 to October 30, 2026")
    ]


@pytest.mark.parametrize(
    ("title", "start", "end"),
    [
        ("April 1-September 30, 1992", date(1992, 4, 1), date(1992, 9, 30)),
        ("for the fiscal year ended June 30, 1903", date(1902, 7, 1), date(1903, 6, 30)),
        ("for the month of June, 1919", date(1919, 6, 1), date(1919, 6, 30)),
        ("during the year 1822. December 2, 1823", date(1822, 1, 1), date(1822, 12, 31)),
    ],
)
def test_a_title_states_its_period(title: str, start: date, end: date) -> None:
    found: Period | None = period(title, "receipts_and_expenditures")
    assert found is not None
    assert (found.start, found.end) == (start, end)
