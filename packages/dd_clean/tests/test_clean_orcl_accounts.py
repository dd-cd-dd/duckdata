"""The statements of accounts over the seeded raw layer, whose PDFs print a few made-up figures:
what is read of each document, and that a hand-read figure or fine stands only on its page."""

from collections.abc import Callable, Mapping
from datetime import UTC, date, datetime
from typing import Final, Literal

import polars as pl
import pytest
from rcl_crawl import retold

from dd_clean.orcl.rcl import _accounts
from dd_clean.orcl.rcl._accounts import (
    ACCOUNTS_DOCUMENTS,
    ACCOUNTS_PAGES,
    accounts_documents_checks,
    accounts_pages_checks,
    build_accounts_documents,
    build_accounts_pages,
)
from dd_clean.orcl.rcl._accounts_figures import Figure, Penalty, Quote
from dd_clean.orcl.rcl._raw import RAW, Crawl, latest_crawl, read_raw
from dd_clean.orcl.rcl._shared import Shared, read_shared
from dd_clean.orcl.rcl._write import REGISTER, STATEMENTS, StatementsTable
from duckdata import open_lake

type Execute = Callable[[str], object]

LEDGER: Final = (
    "Registrants 213, 240 and 247, penalties nil, fees 950 and 12.50, income one, receipts 2, "
    "cost 375,2621"
)
FINED: Final = "Swan Global Services Limited was issued a civil penalty of £150 on 14 May 2024."
OTHERS: Final = (  # the page curls the apostrophe
    "The Registrar's other fines of £150 on 14 May 2024: Swan FS Limited, Hill Strategy Ltd, "
    "Alder Public Affairs, Taso Advisory Ltd, Gorse Limited, Kreab Limited."
)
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
    return Quote(3, LEDGER, cells | counts)


def _fine(words: str, *firms: str) -> Penalty:
    """A penalty notice to ``firms`` that ``asset2025web`` prints in ``words``."""
    return Penalty(4, words, firms, date(2024, 5, 14), 150, "late return", None)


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
                _fine(FINED, "Swan Global Services Limited"),
                _fine(
                    OTHERS,
                    "Swan FS Limited",
                    "Hill Strategy Ltd",
                    "Alder Public Affairs",
                    "Taso Advisory Ltd",
                    "Gorse Limited",
                    "Kreab Limited",
                ),
            )
        },
    )


def _refusal(name: StatementsTable | Literal["rcl.civil_penalties"]) -> str:
    with open_lake() as con:
        crawl: Crawl = latest_crawl(con)
        if name == "rcl.civil_penalties":
            shared: Shared = read_shared(crawl)
            with pytest.raises(AssertionError) as refused:
                REGISTER[name](con, shared)
        else:
            with pytest.raises(AssertionError) as refused:
                STATEMENTS[name](con, crawl)
    return str(refused.value)


@pytest.mark.usefixtures("lake")
def test_each_document_page_figure_and_fine_of_the_statements() -> None:
    with open_lake() as con:
        crawl: Crawl = latest_crawl(con)
        _, documents = STATEMENTS["rcl.accounts_documents"](con, crawl)
        _, pages = STATEMENTS["rcl.accounts_pages"](con, crawl)
        _, years = STATEMENTS["rcl.accounts_years"](con, crawl)
        _, fined = REGISTER["rcl.civil_penalties"](con, read_shared(crawl))
    isbns: tuple[str, str] = ("9781528654487", "9781528663502")
    assert documents.sort("document_title").select(
        "financial_year", "document_format", "document_title", "asset_id", "pages", "text_held",
        "commons_paper_number", "commons_session", "isbn", "unique_reference", "covers_from",
    ).rows() == [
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
    assert documents.filter(document_format="html").select(
        "url", "published_at", "dd_effective_date"
    ).rows() == [
        (
            "https://www.gov.uk/government/publications/statement-of-accounts-2025-to-2026/html",
            datetime(2026, 7, 15, 23, 30, tzinfo=UTC),  # past midnight in London, not in UTC
            date(2026, 7, 15),
        )
    ]
    assert pages.select(
        "financial_year", "page_no", "asset_id", pl.col("page_text").str.split("\n").list.first()
    ).rows() == [  # page 2 is blank, and the print version is not held
        ("2024-25", 1, "asset2025web", "HC 1166"),  # nothing around the text
        ("2024-25", 3, "asset2025web", "At 31 March 2025 the Register had 240 registrants."),
        ("2024-25", 4, "asset2025web", f"\u2022 {FINED}"),  # a bullet, not a private character
        ("2025-26", 1, "asset2026", "HC 506"),
        ("2025-26", 2, "asset2026", "At 31 March 2026 the Register had 247 registrants."),
    ]
    assert years.select(
        "financial_year",
        "year_end",
        "stated_in",
        "registrants",
        "operating_cost_restated_gbp",
        "penalties_collected_gbp",
        "quarterly_return_fee_gbp",
        "information_notices",
        "dd_effective_date",
    ).rows() == [  # no statement for 2023-24 is held: the next one states it
        ("2023-24", date(2024, 3, 31), "2024-25", 213, None, 0, 12.5, None, date(2025, 7, 15)),
        ("2024-25", date(2025, 3, 31), "2024-25", 240, 324_147, 0, 12.5, None, date(2025, 7, 15)),
        ("2025-26", date(2026, 3, 31), "2025-26", 247, None, 0, 12.5, None, date(2026, 7, 15)),
    ]
    assert {
        firm: (entry, match)
        for firm, entry, match in fined.select(
            "firm_name", "registrant_id", "registrant_match"
        ).iter_rows()
    } == {
        "Swan FS Limited": ("001SWAN", "name"),
        "Swan Global Services Limited": (None, "none"),  # tied by a date alone
        "Hill Strategy Ltd": ("001BIRCH", "record"),
        "Alder Public Affairs": ("001ALDER", "short_name"),
        "Taso Advisory Ltd": ("0014J000008kw6XQAQ", "settled"),
        "Gorse Limited": (None, "none"),  # two entries of the name
        # the profile registered in 2026: only the firm the files alone show was there to fine
        "Kreab Limited": ("files:Kreab Limited", "name"),
    }


@pytest.mark.usefixtures("lake")
def test_a_misread_figure_or_fine_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    both: Final = {"2024-25": 240, "2025-26": 247}
    read: Quote = _years(*both, registrants=both)
    for quotes, check in (
        ((_years("2024-25", registrants={"2024-25": 240}),), "figures read for every statement"),
        ((read._replace(page_no=9),), "figure on its page"),
        ((read._replace(page_no=4),), "figure on its page"),
        # a digit mistyped, and a number that is only part of the one printed
        ((read, Quote(3, LEDGER, {("2024-25", "registrants"): 241})), "figure in its quote"),
        ((read, Quote(3, LEDGER, {("2024-25", "registrants"): 24})), "figure in its quote"),
        ((read, Quote(3, LEDGER, {("2024-25", "registrants"): 247})), "one figure a cell"),
        ((read, _years("2022-23", registrants={"2022-23": 213})), "years without a gap"),
    ):
        monkeypatch.setattr(_accounts, "FIGURES", {"asset2025web": quotes})
        assert f"failed check {check}: " in _refusal("rcl.accounts_years")
    fine: Penalty = _fine(OTHERS, "Swan FS Limited")
    for asset, misread, check in (
        ("asset2025web", fine._replace(firms=("Swan Limited",)), "penalty in its quote"),
        ("asset2025web", fine._replace(issued_on=date(2024, 5, 4)), "penalty in its quote"),
        ("asset2025web", fine._replace(amount_gbp=15), "penalty in its quote"),
        ("asset2025web", fine._replace(page_no=3), "penalty quote on its page"),
        # a PDF the lake does not hold: its fine is not dropped in silence
        ("gone", fine, "penalty quote on its page"),
    ):
        monkeypatch.setattr(_accounts, "PENALTIES", {asset: (misread,)})
        assert f"failed check {check}: " in _refusal("rcl.civil_penalties")
    monkeypatch.setattr(_accounts, "PENALTIES", {})
    with open_lake() as con, pytest.raises(ValueError, match=r"civil_penalties: nothing to write"):
        REGISTER["rcl.civil_penalties"](con, read_shared(latest_crawl(con)))


@pytest.mark.usefixtures("lake")
def test_a_statement_that_is_not_as_expected_is_refused() -> None:
    details: pl.Expr = pl.col("details")
    web: pl.Expr = pl.col("id") == "asset2025web"
    with open_lake() as con:
        crawl: Crawl = latest_crawl(con)
        media: pl.DataFrame = read_raw(crawl, RAW["accounts_media"])
        other: bytes = media.filter(web)["content"].item().replace(b"had 240", b"had 249")
        documents: pl.DataFrame = build_accounts_documents(crawl).collect()
        pages: pl.DataFrame = build_accounts_pages(crawl).collect()
        for told, names, check in (
            (
                retold(crawl, RAW["accounts_search"], pl.lit(value=True)),
                ("rcl.accounts_documents",),
                "accounts_search redundant",
            ),
            (
                retold(crawl, RAW["accounts_media"], pl.col("id") == "asset2025print"),
                ("rcl.accounts_documents",),
                "accounts_media all described",
            ),
            (  # one year's two PDFs differ: the one read may lack words of the other
                retold(crawl, RAW["accounts_media"], web, content=pl.lit(other)),
                ("rcl.accounts_pages",),
                "a second PDF of a year has the same characters",
            ),
            *(
                (
                    retold(
                        crawl,
                        RAW["accounts_content"],
                        details.str.contains(old, literal=True),
                        details=details.str.replace_all(old, new, literal=True),
                    ),
                    names,
                    check,
                )
                for old, new, names, check in (
                    (
                        '"number_of_pages": 4',
                        '"number_of_pages": 5',
                        ("rcl.accounts_pages",),
                        "PDF pages = GOV.UK's count",
                    ),
                    (
                        '"attachment_type": "html"',
                        '"content_type": "text/csv"',
                        ("rcl.accounts_documents",),
                        "document_format known",
                    ),
                    (  # a statement put up before its files are
                        '"attachments"',
                        '"attached"',
                        ("rcl.accounts_documents", "rcl.accounts_pages", "rcl.accounts_years"),
                        "one text per statement",
                    ),
                )
            ),
        ):
            for name in names:
                with pytest.raises(AssertionError, match=f"failed check {check}: "):
                    STATEMENTS[name](con, told)
        for unlike, check in (
            (documents.head(-1), "accounts attachments = accounts_documents"),
            (documents.with_columns(isbn=pl.lit(None, pl.String)), "a printed ISBN is read"),
        ):
            assert ACCOUNTS_DOCUMENTS.staged(unlike)
            with pytest.raises(AssertionError, match=f"failed check {check}: "):
                accounts_documents_checks(unlike, crawl)
        for unlike in (
            pages.head(-1),
            pages.with_columns(pl.col("page_text").str.head(6)),
        ):
            assert ACCOUNTS_PAGES.staged(unlike)
            with pytest.raises(AssertionError, match="failed check every word kept: "):
                accounts_pages_checks(unlike, crawl)
