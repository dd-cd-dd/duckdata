"""The statements of accounts over the seeded raw layer, whose PDFs print a few made-up figures:
what is read of each document, and that a hand-read figure or fine stands only on its page."""

from collections.abc import Callable, Mapping
from datetime import UTC, date, datetime
from typing import Final

import duckdb
import pytest

from dd_clean.orcl.rcl import _accounts
from dd_clean.orcl.rcl._accounts import (
    write_accounts_documents,
    write_accounts_pages,
    write_accounts_years,
    write_civil_penalties,
)
from dd_clean.orcl.rcl._accounts_figures import Figure, Penalty, Quote
from duckdata import open_lake

type Execute = Callable[[str], object]
type Write = Callable[[duckdb.DuckDBPyConnection], int]

TOTALS: Final = "Total 375,262 324,147"
FINED: Final = "Swan Global Services Limited was issued a civil penalty of £150 on 14 May 2024."
WHOLE_YEAR: Final[Mapping[Figure, float]] = {  # each figure every year must have
    "penalties_collected_gbp": 0,
    "annual_registration_fee_gbp": 950,
    "quarterly_return_fee_gbp": 12.5,
    "fee_income_gbp": 1,
    "fee_receipts_gbp": 2,
    "operating_cost_gbp": 375_262,
}


def _years(*years: str, registrants: Mapping[str, int]) -> Quote:
    """A quote of ``asset2025web`` that gives ``years`` all they must have."""
    cells: dict[tuple[str, Figure], float] = {
        (y, figure): value for y in years for figure, value in WHOLE_YEAR.items()
    }
    counts: dict[tuple[str, Figure], float] = {
        (y, "registrants"): n for y, n in registrants.items()
    }
    return Quote(3, TOTALS, cells | counts)


def _fine(*firms: str, issued_on: date) -> Penalty:
    """A penalty notice to ``firms`` that ``asset2025web`` prints."""
    return Penalty(4, FINED, firms, issued_on, 150, "late return", None)


@pytest.fixture(autouse=True)
def read_by_hand(monkeypatch: pytest.MonkeyPatch) -> None:
    """Figures and fines of the seed's PDFs in place of the real ones."""
    monkeypatch.setattr(
        _accounts,
        "FIGURES",
        {
            "asset2025web": (
                _years("2023-24", "2024-25", "2025-26", registrants={"2023-24": 213}),
                # the page breaks "regis trants" nowhere, and a quote may
                Quote(3, "the Register had 240 regis trants.", {("2024-25", "registrants"): 240}),
                # words the page does not have: the number is enough from 100 up
                Quote(3, "Total 324,147", {("2024-25", "operating_cost_restated_gbp"): 324_147}),
            ),
            "asset2026": (Quote(2, "had 247 registrants", {("2025-26", "registrants"): 247}),),
        },
    )
    monkeypatch.setattr(
        _accounts,
        "PENALTIES",
        {
            "asset2025web": (
                _fine(
                    "Swan FS Limited",
                    "Swan Global Services Limited",
                    "Hill Strategy Ltd",
                    "Alder Public Affairs",
                    "Taso Advisory Ltd",
                    "Gorse Limited",
                    issued_on=date(2024, 5, 14),
                ),
                _fine("Kreab Limited", issued_on=date(2024, 5, 14)),
            )
        },
    )


def _refusal(write: Write) -> str:
    with open_lake("write") as con, pytest.raises(AssertionError) as refused:
        write(con)
    return str(refused.value)


@pytest.mark.usefixtures("lake")
def test_each_document_page_figure_and_fine_of_the_statements() -> None:
    with open_lake("write") as con:
        assert write_accounts_documents(con) == 4
        assert write_accounts_pages(con) == 5
        assert write_accounts_years(con) == 3
        assert write_civil_penalties(con) == 7
        documents: list[tuple[object, ...]] = con.sql(
            "select financial_year, document_format, document_title, asset_id, pages, text_held, "
            "commons_paper_number, commons_session, isbn, unique_reference, covers_from "
            "from lake.data.orcl.rcl.accounts_documents order by document_title"
        ).fetchall()
        published: list[tuple[object, ...]] = con.sql(
            "select url, published_at, dd_effective_date "
            "from lake.data.orcl.rcl.accounts_documents where document_format = 'html'"
        ).fetchall()
        pages: list[tuple[object, ...]] = con.sql(
            "select financial_year, page_no, asset_id from lake.data.orcl.rcl.accounts_pages "
            "order by all"
        ).fetchall()
        years: list[tuple[object, ...]] = con.sql(
            "select financial_year, year_end, stated_in, registrants, operating_cost_restated_gbp, "
            "penalties_collected_gbp, quarterly_return_fee_gbp, information_notices, "
            "dd_effective_date from lake.data.orcl.rcl.accounts_years order by all"
        ).fetchall()
        fined: dict[object, object] = {
            firm: found
            for firm, *found in con.sql(
                "select firm_name, registrant_id, registrant_match "
                "from lake.data.orcl.rcl.civil_penalties"
            ).fetchall()
        }
    isbns: tuple[str, str] = ("9781528654487", "9781528663502")
    assert documents == [
        ("2025-26", "html", "Statement of Accounts 2025-26 (HTML)", None, None, False,
         None, None, None, None, date(2025, 4, 1)),
        # GOV.UK leaves its numbers out: the PDF prints them, two spaces and all
        ("2024-25", "pdf", "asset2025print", "asset2025print", 3, False,
         "1166", None, isbns[0], "CP 1", date(2024, 4, 1)),
        ("2024-25", "pdf", "asset2025web", "asset2025web", 4, True,
         "1166", "2024-25", isbns[0], None, date(2024, 4, 1)),
        ("2025-26", "pdf", "asset2026", "asset2026", 2, True,
         "506", None, isbns[1], None, date(2025, 4, 1)),
    ]  # fmt: skip
    assert published == [
        (
            "https://www.gov.uk/government/publications/statement-of-accounts-2025-to-2026/html",
            datetime(2026, 7, 15, 23, 30, tzinfo=UTC),  # past midnight in London, not in UTC
            date(2026, 7, 15),
        )
    ]
    assert pages == [  # page 2 is blank, and the print version is not held
        ("2024-25", 1, "asset2025web"),
        ("2024-25", 3, "asset2025web"),
        ("2024-25", 4, "asset2025web"),
        ("2025-26", 1, "asset2026"),
        ("2025-26", 2, "asset2026"),
    ]
    assert years == [  # no statement for 2023-24 is held: the next one states it
        ("2023-24", date(2024, 3, 31), "2024-25", 213, None, 0, 12.5, None, date(2025, 7, 15)),
        ("2024-25", date(2025, 3, 31), "2024-25", 240, 324_147, 0, 12.5, None, date(2025, 7, 15)),
        ("2025-26", date(2026, 3, 31), "2025-26", 247, None, 0, 12.5, None, date(2026, 7, 15)),
    ]
    assert fined == {
        "Swan FS Limited": ["001SWAN", "name"],
        "Swan Global Services Limited": [None, "none"],  # tied by a date alone
        "Hill Strategy Ltd": ["001BIRCH", "record"],
        "Alder Public Affairs": ["001ALDER", "short_name"],
        "Taso Advisory Ltd": ["0014J000008kw6XQAQ", "settled"],
        "Gorse Limited": [None, "none"],  # two entries of the name
        # the profile registered in 2026: only the firm the files alone show was there to fine
        "Kreab Limited": ["files:Kreab Limited", "name"],
    }


@pytest.mark.usefixtures("lake")
def test_a_misread_figure_or_fine_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    both: Final = {"2024-25": 240, "2025-26": 247}
    read: Quote = _years(*both, registrants=both)
    for quotes, check in (
        ((_years("2024-25", registrants={"2024-25": 240}),), "figures read for every statement"),
        ((read._replace(page_no=9),), "figure on its page"),
        ((read._replace(words="nil", page_no=4),), "figure on its page"),
        (
            (read, Quote(3, TOTALS, {("2024-25", "registrants"): 241})),
            "one figure a cell",
        ),
        (
            (read, _years("2022-23", registrants={"2022-23": 209})),
            "years without a gap",
        ),
    ):
        monkeypatch.setattr(_accounts, "FIGURES", {"asset2025web": quotes})
        assert f"failed check {check}: " in _refusal(write_accounts_years)
    fine: Penalty = _fine("Swan FS Limited", issued_on=date(2024, 5, 14))
    for held in (
        {"asset2025web": (fine._replace(words="Swan was fined."),)},
        {"gone": (fine,)},  # a PDF the lake does not hold: its fine is not dropped in silence
    ):
        monkeypatch.setattr(_accounts, "PENALTIES", held)
        assert "failed check penalty quote on its page: " in _refusal(write_civil_penalties)


def test_a_statement_that_is_not_as_expected_is_refused(lake: Execute) -> None:
    content: Final = "lake.raw.orcl.rcl.accounts_content"
    kept: Final = "details = replace(details, '{}', '{}')"
    for change, back, writes, check in (
        (
            kept.format('"number_of_pages": 4', '"number_of_pages": 5'),
            kept.format('"number_of_pages": 5', '"number_of_pages": 4'),
            (write_accounts_pages,),
            "PDF pages = GOV.UK's count",
        ),
        (
            kept.format('"attachment_type": "html"', '"content_type": "text/csv"'),
            kept.format('"content_type": "text/csv"', '"attachment_type": "html"'),
            (write_accounts_documents,),
            "document_format known",
        ),
        (  # a statement put up before its files are
            kept.format('"attachments"', '"attached"'),
            kept.format('"attached"', '"attachments"'),
            (write_accounts_documents, write_accounts_pages, write_accounts_years),
            "one text per statement",
        ),
    ):
        lake(f"update {content} set {change}")  # noqa: S608
        for write in writes:
            assert f"failed check {check}: " in _refusal(write)
        lake(f"update {content} set {back}")  # noqa: S608
    lake("delete from lake.raw.orcl.rcl.accounts_media where id = 'asset2025print'")
    assert "failed check accounts_media all described: " in _refusal(write_accounts_documents)
