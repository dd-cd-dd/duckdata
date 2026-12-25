"""The Registrar's yearly statements of accounts, four tables of ``lake.data.orcl.rcl``.

``accounts_documents`` has each file or web page attached to a statement, ``accounts_pages`` the
text of one PDF of each year (``text_held``: the statement's first), page by page. The figures of
``accounts_years`` and the firms of ``civil_penalties`` are read by hand (``_accounts_figures``),
and both tables are refused unless each is on the page it is said to be on. The columns:
``incubator/V32__data_orcl_rcl.sql``.
"""

import io
import logging
from collections.abc import Mapping
from functools import lru_cache
from typing import Annotated, Final, Literal, TypedDict

import duckdb
import narwhals as nw
import polars as pl
import pypdf

from dd_clean._lake import LINEAGE_COLUMNS, LakeFrame, Table
from dd_clean._polars import refuse, verified
from dd_clean.orcl.rcl._accounts_figures import FIGURES, PENALTIES
from dd_clean.orcl.rcl._raw import RAW, Crawl, read_raw
from dd_clean.orcl.rcl._shared import (
    Shared,
    UndecidedError,
    column_checks,
    day_check,
    fold,
    short_name,
    table_checks,
)
from duckdata import LINEAGE
from duckdata.registry import table

type PenaltyMatch = Literal["name", "record", "settled", "short_name", "none"]
"""How the name of a fined firm led to its entry: as a ``RegistrantMatch``, or by ``short_name``,
equal but for a closing Limited, Ltd, LLP or plc. Never by ``registration_date``: a day in common
is too weak a tie to call a firm fined."""
PENALTY_MATCHES: Final[tuple[PenaltyMatch, ...]] = (
    "name", "record", "settled", "short_name", "none",
)  # fmt: skip
type DocumentFormat = Literal["pdf", "html", "ods"]
DOCUMENT_FORMATS: Final[Mapping[str, DocumentFormat]] = {
    "application/pdf": "pdf",
    "application/vnd.oasis.opendocument.spreadsheet": "ods",
}
"""GOV.UK's content type of an attached file -> its ``document_format``. A web page is ``html``."""


class AccountsYears(TypedDict, closed=True):
    """The columns of ``lake.data.orcl.rcl.accounts_years``."""

    financial_year: nw.String
    year_end: nw.Date
    stated_in: nw.String
    registrants: nw.Int64
    notices_of_intention: nw.Int64
    information_notices: nw.Int64
    investigations_concluded: nw.Int64
    investigations_active: nw.Int64
    penalties_issued: nw.Int64
    penalties_collected_gbp: nw.Int64
    penalties_owed_gbp: nw.Int64
    annual_registration_fee_gbp: nw.Int64
    quarterly_return_fee_gbp: nw.Float64
    fee_income_gbp: nw.Int64
    fee_income_restated_gbp: nw.Int64
    fee_receipts_gbp: nw.Int64
    operating_cost_gbp: nw.Int64
    operating_cost_restated_gbp: nw.Int64
    compliance_cost_gbp: nw.Int64
    fees_deferred_gbp: nw.Int64
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class CivilPenalties(TypedDict, closed=True):
    """The columns of ``lake.data.orcl.rcl.civil_penalties``."""

    financial_year: nw.String
    firm_name: nw.String
    registrant_id: nw.String
    registrant_match: nw.String
    issued_on: nw.Date
    amount_gbp: nw.Int64
    reason: nw.String
    return_quarter_start: nw.Date
    page_no: nw.Int32
    quote: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class AccountsDocuments(TypedDict, closed=True):
    """The columns of ``lake.data.orcl.rcl.accounts_documents``."""

    financial_year: nw.String
    document_format: nw.String
    document_title: nw.String
    url: nw.String
    asset_id: nw.String
    file_name: nw.String
    file_bytes: nw.Int64
    pages: nw.Int32
    commons_paper_number: nw.String
    commons_session: nw.String
    isbn: nw.String
    unique_reference: nw.String
    accessible: nw.Boolean
    text_held: nw.Boolean
    statement_title: nw.String
    statement_url: nw.String
    statement_description: nw.String
    statement_body: nw.String
    statement_content_id: nw.String
    covers_from: nw.Date
    covers_to: nw.Date
    published_at: nw.Datetime
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class AccountsPages(TypedDict, closed=True):
    """The columns of ``lake.data.orcl.rcl.accounts_pages``."""

    financial_year: nw.String
    page_no: nw.Int32
    page_text: nw.String
    asset_id: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


type AccountsYearsRows = Annotated[pl.DataFrame, AccountsYears]
type CivilPenaltiesRows = Annotated[pl.DataFrame, CivilPenalties]
type AccountsDocumentsRows = Annotated[pl.DataFrame, AccountsDocuments]
type AccountsPagesRows = Annotated[pl.DataFrame, AccountsPages]

ACCOUNTS_YEARS: Final = Table[AccountsYears, LakeFrame, AccountsYearsRows](
    table("data", "orcl.rcl", "accounts_years"),
    {
        "financial_year": nw.String(),
        "year_end": nw.Date(),
        "stated_in": nw.String(),
        "registrants": nw.Int64(),
        "notices_of_intention": nw.Int64(),
        "information_notices": nw.Int64(),
        "investigations_concluded": nw.Int64(),
        "investigations_active": nw.Int64(),
        "penalties_issued": nw.Int64(),
        "penalties_collected_gbp": nw.Int64(),
        "penalties_owed_gbp": nw.Int64(),
        "annual_registration_fee_gbp": nw.Int64(),
        "quarterly_return_fee_gbp": nw.Float64(),
        "fee_income_gbp": nw.Int64(),
        "fee_income_restated_gbp": nw.Int64(),
        "fee_receipts_gbp": nw.Int64(),
        "operating_cost_gbp": nw.Int64(),
        "operating_cost_restated_gbp": nw.Int64(),
        "compliance_cost_gbp": nw.Int64(),
        "fees_deferred_gbp": nw.Int64(),
        **LINEAGE_COLUMNS,
    },
    ("financial_year",),
)
ACCOUNTS_YEARS_NULLABLE: Final[frozenset[str]] = frozenset(
    {
        "notices_of_intention",
        "information_notices",
        "investigations_concluded",
        "investigations_active",
        "penalties_issued",
        "penalties_owed_gbp",
        "fee_income_restated_gbp",
        "operating_cost_restated_gbp",
        "compliance_cost_gbp",
        "fees_deferred_gbp",
    }
)
"""The figures some statement leaves out: null is that no statement gives it, or, of a restated
one, that the next statement did not restate it. That there were none is 0."""
CIVIL_PENALTIES: Final = Table[CivilPenalties, LakeFrame, CivilPenaltiesRows](
    table("data", "orcl.rcl", "civil_penalties"),
    {
        "financial_year": nw.String(),
        "firm_name": nw.String(),
        "registrant_id": nw.String(),
        "registrant_match": nw.String(),
        "issued_on": nw.Date(),
        "amount_gbp": nw.Int64(),
        "reason": nw.String(),
        "return_quarter_start": nw.Date(),
        "page_no": nw.Int32(),
        "quote": nw.String(),
        **LINEAGE_COLUMNS,
    },
    ("firm_name", "issued_on"),
)
CIVIL_PENALTIES_NULLABLE: Final[frozenset[str]] = frozenset(
    {"registrant_id", "amount_gbp", "return_quarter_start"}
)
"""Null is that no entry, or more than one, has had the firm's name; that the statement gives no
amount; that the fault was not one return."""
ACCOUNTS_DOCUMENTS: Final = Table[AccountsDocuments, LakeFrame, AccountsDocumentsRows](
    table("data", "orcl.rcl", "accounts_documents"),
    {
        "financial_year": nw.String(),
        "document_format": nw.String(),
        "document_title": nw.String(),
        "url": nw.String(),
        "asset_id": nw.String(),
        "file_name": nw.String(),
        "file_bytes": nw.Int64(),
        "pages": nw.Int32(),
        "commons_paper_number": nw.String(),
        "commons_session": nw.String(),
        "isbn": nw.String(),
        "unique_reference": nw.String(),
        "accessible": nw.Boolean(),
        "text_held": nw.Boolean(),
        "statement_title": nw.String(),
        "statement_url": nw.String(),
        "statement_description": nw.String(),
        "statement_body": nw.String(),
        "statement_content_id": nw.String(),
        "covers_from": nw.Date(),
        "covers_to": nw.Date(),
        "published_at": nw.Datetime("us", "UTC"),
        **LINEAGE_COLUMNS,
    },
    ("url",),
)
ACCOUNTS_DOCUMENTS_NULLABLE: Final[frozenset[str]] = frozenset(
    {
        "asset_id",
        "file_name",
        "file_bytes",
        "pages",
        "commons_paper_number",
        "commons_session",
        "isbn",
        "unique_reference",
        "accessible",
    }
)
"""The file's columns are null for a web page, and ``pages`` for any format but a PDF; the numbers
to cite are null where neither GOV.UK nor, for paper number and ISBN, the PDF gives one."""
ACCOUNTS_PAGES: Final = Table[AccountsPages, LakeFrame, AccountsPagesRows](
    table("data", "orcl.rcl", "accounts_pages"),
    {
        "financial_year": nw.String(),
        "page_no": nw.Int32(),
        "page_text": nw.String(),
        "asset_id": nw.String(),
        **LINEAGE_COLUMNS,
    },
    ("financial_year", "page_no"),
)
ACCOUNTS_PAGES_NULLABLE: Final[frozenset[str]] = frozenset()
"""No column is null: a page without text has no row."""

_GOVUK: Final = "https://www.gov.uk"
_DETAILS: Final = pl.Struct(
    {
        "attachments": pl.List(
            pl.Struct(
                {
                    "attachment_type": pl.String(),
                    "content_type": pl.String(),
                    "title": pl.String(),
                    "url": pl.String(),
                    "assets": pl.List(pl.Struct({"asset_manager_id": pl.String()})),
                    "filename": pl.String(),
                    "file_size": pl.Int64(),
                    "number_of_pages": pl.Int32(),
                    "hoc_paper_number": pl.String(),
                    "isbn": pl.String(),
                    "unique_reference": pl.String(),
                    "accessible": pl.Boolean(),
                }
            )
        ),
        "documents": pl.List(pl.String()),
        "body": pl.String(),
    }
)
"""What is read of ``accounts_content.details``, GOV.UK's JSON of a statement's page."""


# two of the PDFs have a cross-reference pypdf ignores and logs: no text is lost by it
logging.getLogger("pypdf").setLevel(logging.ERROR)


@lru_cache(maxsize=64)
def _page_texts(asset: str, pdf: bytes) -> tuple[str, ...]:
    """The text of each page of ``pdf``. Kept, as four tables and their checks read every PDF.

    ``ValueError`` whatever stops pypdf, so that one PDF stops the tables that read it and no other:
    a malformed file can raise anything there, and an encrypted one a ``DependencyError``.
    """
    try:
        return tuple(page.extract_text() for page in pypdf.PdfReader(io.BytesIO(pdf)).pages)
    except Exception as e:
        raise ValueError(
            f"accounts_media {asset}: pypdf cannot read the PDF: {type(e).__name__}: {e}"
        ) from e


def _pages(crawl: Crawl) -> pl.LazyFrame:
    """Every page of every PDF, blank ones too: ``asset_id``, ``page_no`` from 1 and ``text``."""
    media: pl.DataFrame = read_raw(crawl, RAW["accounts_media"]).select("id", "content")
    return pl.LazyFrame(
        [
            (asset, page_no, text)
            for asset, pdf in media.iter_rows()
            for page_no, text in enumerate(_page_texts(asset, pdf), 1)
        ],
        schema={"asset_id": pl.String(), "page_no": pl.Int32(), "text": pl.String()},
        orient="row",
    )


def _financial_year(year_end: pl.Expr) -> pl.Expr:
    """The financial year that ends on ``year_end``, as ``2024-25``."""
    year: pl.Expr = year_end.dt.year()
    return pl.concat_str(year - 1, pl.lit("-"), year.cast(pl.String).str.tail(2))


def _attachments(crawl: Crawl) -> pl.LazyFrame:
    """Every attachment of every statement, in the page's order, beside its statement's columns.

    ``attachment_no`` counts them all. ``text_held`` marks the first PDF of a statement. A statement
    without attachments has one row, not ``attached``, for the checks to find.
    """
    pdf: pl.Expr = (pl.col("content_type") == "application/pdf").fill_null(value=False)
    return (
        read_raw(crawl, RAW["accounts_content"])
        .lazy()
        .sort("base_path")
        .select(
            "base_path",
            "content_id",
            "description",
            "first_published_at",
            *LINEAGE,
            pl.col("details").str.json_decode(_DETAILS).struct.unnest(),
            statement_title="title",
            covers_to=pl.date(pl.col("title").str.tail(4).cast(pl.Int32, strict=False), 3, 31),
        )
        .explode("attachments")
        .with_columns(
            attached=pl.col("attachments").is_not_null(),
            financial_year=_financial_year(pl.col("covers_to")),
        )
        .unnest("attachments")
        .with_row_index("attachment_no")
        .with_columns(
            asset_id=pl.col("assets").list.first().struct.field("asset_manager_id"),
            text_held=pdf & (pdf.cum_sum().over("base_path", order_by="attachment_no") == 1),
        )
    )


def _refuse_untold(target: str, attachments: pl.LazyFrame) -> None:
    """``one text per statement``, the check the three tables that read the text share."""
    refuse(
        target,
        "one text per statement",
        "each financial year has one statement and that a PDF. Decide where the text and figures "
        "of a year without one, or with two statements, come from (_attachments).",
        attachments.group_by("financial_year")
        .agg(
            pl.col("text_held").sum().alias("texts"),
            pl.col("base_path").unique().sort().alias("statements"),
        )
        .filter(pl.col("texts") != 1)
        .sort("financial_year"),
        raises=UndecidedError,
    )


_IN_WORDS: Final[Mapping[float, tuple[str, ...]]] = {
    0: ("no", "nil", "none", "-", "\u2013"),
    1: ("one", "first", "only"),
    2: ("two",), 3: ("three",), 4: ("four",), 5: ("five",), 6: ("six",), 7: ("seven",),
    8: ("eight",), 9: ("nine",), 10: ("ten",),
}  # fmt: skip
"""How a statement may say a small number, beside the number itself."""


def _figures() -> pl.LazyFrame:
    """``FIGURES``, a row each: the ``number`` as a page prints it, ``said`` as a quote may."""
    return pl.LazyFrame(
        [
            (
                asset,
                quote.page_no,
                quote.words,
                year,
                figure,
                float(value),
                number := f"{value:,.0f}" if float(value).is_integer() else f"{value:,.2f}",
                "|".join((number.replace(".", r"\."), *_IN_WORDS.get(value, ())))
                if value < 100
                else f"{number}[1-9]?",
            )
            for asset, quotes in FIGURES.items()
            for quote in quotes
            for (year, figure), value in quote.figures.items()
        ],
        schema={
            "asset_id": pl.String(),
            "page_no": pl.Int32(),
            "quote": pl.String(),
            "financial_year": pl.String(),
            "figure": pl.String(),
            "value": pl.Float64(),
            "number": pl.String(),
            "said": pl.String(),
        },
        orient="row",
    )


def _quoted(text: str, words: str) -> pl.Expr:
    """Whether column ``text`` has the words of column ``words``; false where it is null.

    Whitespace, soft hyphens and the curl of an apostrophe do not count: a PDF's text layer has or
    lacks them at random.
    """
    page, quote = (
        pl.col(c).str.replace_all(r"[\s\x{00AD}]", "").str.replace_all(r"[\x{2018}\x{2019}]", "'")
        for c in (text, words)
    )
    return page.str.contains(quote, literal=True).fill_null(value=False)


def _lineage(crawl: Crawl) -> pl.LazyFrame:
    """The lineage of each PDF, by ``asset_id``."""
    return read_raw(crawl, RAW["accounts_media"]).lazy().select(*LINEAGE, asset_id="id")


def build_accounts_years(crawl: Crawl) -> pl.LazyFrame:
    """One row per financial year of ``FIGURES``, sorted by ``ACCOUNTS_YEARS.key``.

    ``stated_in``, whose PDF gives the lineage, is the first statement that ends no earlier than the
    year: its own, or the next where GOV.UK has none for it.
    """
    dtypes: pl.Schema = nw.Schema(ACCOUNTS_YEARS.schema).to_polars()
    return (
        _figures()
        .group_by("financial_year")
        .agg(
            pl.col("value").filter(pl.col("figure") == c).max().cast(dtype).alias(c)
            for c, dtype in dtypes.items()
            if c not in {"financial_year", "year_end", "stated_in", *LINEAGE}
        )
        .with_columns(
            year_end=pl.date(
                pl.col("financial_year").str.head(4).cast(pl.Int32, strict=False) + 1, 3, 31
            )
        )
        .sort("year_end")
        .join_asof(
            _attachments(crawl)
            .filter("text_held")
            .select("covers_to", "asset_id", stated_in="financial_year")
            .sort("covers_to"),
            left_on="year_end",
            right_on="covers_to",
            strategy="forward",
        )
        .join(_lineage(crawl), on="asset_id", how="left")
        .select(list(ACCOUNTS_YEARS.schema))
        .sort(ACCOUNTS_YEARS.key)
    )


def accounts_years_checks(built: AccountsYearsRows, crawl: Crawl) -> None:
    """``AssertionError`` naming the first invariant ``FIGURES`` or ``built`` breaks, in order."""
    name: str = ACCOUNTS_YEARS.name
    attachments: pl.LazyFrame = _attachments(crawl)
    _refuse_untold(name, attachments)
    refuse(
        name,
        "figures read for every statement",
        "each statement's year has a row. Read the statement: add its figures to FIGURES and any "
        "firm it names as fined to PENALTIES (_accounts_figures), each with its page and words.",
        attachments.select("financial_year", "statement_title", "url")
        .join(built.lazy(), on="financial_year", how="anti")
        .sort("financial_year"),
        raises=UndecidedError,
    )
    figures: pl.LazyFrame = _figures()
    refuse(
        name,
        "figure in its quote",
        "each figure is printed in its own words: as a number with thousands commas (from 100 "
        "up a footnote mark may be fused to its end), or up to ten in words. The figure or the "
        "words are mistyped: read the page again and correct FIGURES (_accounts_figures).",
        figures.filter(
            ~pl.col("quote").str.contains(
                pl.format("(?i)(^|[^0-9a-z,.])({})([^0-9a-z,]|,[^0-9]|$)", "said")
            )
        ).select("financial_year", "figure", "value", "asset_id", "page_no", "quote"),
        raises=UndecidedError,
    )
    refuse(
        name,
        "figure on its page",
        "each figure's page has its words or, from 100 up, its number. Read the page again and "
        "correct FIGURES (_accounts_figures).",
        figures.join(_pages(crawl), on=["asset_id", "page_no"], how="left")
        .filter(
            ~(
                _quoted("text", "quote")
                | (
                    (pl.col("value") >= 100)
                    & pl.col("text").str.contains(pl.col("number"), literal=True)
                ).fill_null(value=False)  # no such page
            )
        )
        .drop("text", "number", "said"),
        raises=UndecidedError,
    )
    refuse(
        name,
        "one figure a cell",
        "FIGURES has a figure of a year once: of two readings keep the one first stated.",
        figures.group_by("financial_year", "figure")
        .agg("value", "asset_id", "page_no")
        .filter(pl.col("value").list.len() > 1)
        .sort("financial_year", "figure"),
    )
    refuse(
        name,
        "years without a gap",
        "each year ends a year after the one before, and financial_year is the year year_end ends.",
        built.lazy()
        .sort("year_end")
        .with_columns(previous=pl.col("year_end").shift(1))
        .filter(
            (pl.col("previous").dt.offset_by("1y") != pl.col("year_end"))
            | (pl.col("financial_year") != _financial_year(pl.col("year_end")))
        )
        .select("financial_year", "year_end", "previous"),
    )
    table_checks(ACCOUNTS_YEARS, ACCOUNTS_YEARS_NULLABLE, built)


def build_civil_penalties(shared: Shared) -> pl.LazyFrame:
    """One row per firm of each of ``PENALTIES``, sorted by ``CIVIL_PENALTIES.key``.

    The firm's entry is one that has had its name (``ENTRY_NAMES``, but for a tie by date alone);
    failing any, one whose name is the same less a closing Limited, Ltd, LLP or plc. An entry
    registered after the penalty is none, and where two fit neither is taken.
    """
    penalties: pl.LazyFrame = pl.LazyFrame(
        [
            (
                asset,
                firm,
                penalty.issued_on,
                penalty.amount_gbp,
                penalty.reason,
                penalty.return_quarter_start,
                penalty.page_no,
                penalty.words,
            )
            for asset, held in PENALTIES.items()
            for penalty in held
            for firm in penalty.firms
        ],
        schema={
            "asset_id": pl.String(),
            "firm_name": pl.String(),
            "issued_on": pl.Date(),
            "amount_gbp": pl.Int64(),
            "reason": pl.String(),
            "return_quarter_start": pl.Date(),
            "page_no": pl.Int32(),
            "quote": pl.String(),
        },
        orient="row",
    ).with_columns(name_key=fold(pl.col("firm_name")))
    entries: pl.LazyFrame = shared.entries.lazy().with_columns(
        present=fold(pl.col("registrant_name"))
    )
    names: pl.LazyFrame = pl.concat(
        [
            shared.entry_names.lazy()
            .filter(pl.col("registrant_match") != "registration_date")
            .join(entries, on="registrant_id")
            .select(
                "registrant_id",
                "registered_since",
                "name_key",
                registrant_match=pl.when(pl.col("name_key") == pl.col("present"))
                .then(pl.lit("name"))
                .when(pl.col("registrant_match") == "none")  # a record with no profile
                .then(pl.lit("record"))
                .otherwise("registrant_match"),
            ),
            entries.select(  # with the entries the quarterly files alone show
                "registrant_id",
                "registered_since",
                name_key="present",
                registrant_match=pl.lit("name"),
            ),
        ]
    )
    short: pl.Expr = short_name(pl.col("name_key"))
    exact: pl.Expr = pl.col("name_key") == pl.col("name_key_entry")
    found: pl.LazyFrame = (
        penalties.with_columns(short=short)
        .join(names.with_columns(short=short), on="short", suffix="_entry")
        .filter((pl.col("registered_since") <= pl.col("issued_on")).fill_null(value=True))
        .filter(exact | ~exact.any().over(CIVIL_PENALTIES.key))
        .group_by(CIVIL_PENALTIES.key)
        .agg(
            pl.col("registrant_id").min(),
            pl.when(exact).then("registrant_match").otherwise(pl.lit("short_name")).min(),
            entries=pl.col("registrant_id").n_unique(),
        )
        .filter(pl.col("entries") == 1)
    )
    return (
        penalties.join(found, on=CIVIL_PENALTIES.key, how="left")
        .join(
            _attachments(shared.crawl).select("asset_id", "financial_year"),
            on="asset_id",
            how="left",
        )
        .join(_lineage(shared.crawl), on="asset_id", how="left")
        .with_columns(pl.col("registrant_match").fill_null("none"))
        .select(list(CIVIL_PENALTIES.schema))
        .sort(CIVIL_PENALTIES.key)
    )


def civil_penalties_checks(built: CivilPenaltiesRows, shared: Shared) -> None:
    """``AssertionError`` naming the first invariant ``PENALTIES`` or ``built`` breaks, in order."""
    held: pl.LazyFrame = (
        _attachments(shared.crawl).filter("text_held").select("financial_year", "asset_id")
    )
    quote: pl.Expr = pl.col("quote")
    refuse(
        CIVIL_PENALTIES.name,
        "penalty in its quote",
        "the quote has the firm's name, the day (14 May 2024) and the amount, if there is one. One "
        "of them or the quote is mistyped: read the page again and correct PENALTIES "
        "(_accounts_figures).",
        built.lazy()
        .filter(
            ~(
                quote.str.contains(pl.col("firm_name"), literal=True)
                & quote.str.contains("(^|[^0-9])" + pl.col("issued_on").dt.strftime("%-d %B %Y"))
                & quote.str.replace_all(",([0-9]{3})", "${1}")
                .str.contains(pl.format("£{}([^0-9]|$)", "amount_gbp"))
                .fill_null(value=True)
            )
        )
        .select(*CIVIL_PENALTIES.key, "amount_gbp", "page_no", "quote"),
        raises=UndecidedError,
    )
    refuse(
        CIVIL_PENALTIES.name,
        "penalty quote on its page",
        "page page_no of the PDF accounts_pages has for the year has the quote. Read it again and "
        "correct PENALTIES (_accounts_figures).",
        built.lazy()
        .join(held, on="financial_year", how="left")
        .join(_pages(shared.crawl), on=["asset_id", "page_no"], how="left")
        .filter(~_quoted("text", "quote"))
        .select(*CIVIL_PENALTIES.key, "financial_year", "page_no", "quote"),
        raises=UndecidedError,
    )
    refuse(
        CIVIL_PENALTIES.name,
        "registrant_match fits its id",
        f"registrant_match is one of {PENALTY_MATCHES}, none exactly where registrant_id is null.",
        built.lazy()
        .filter(
            ~pl.col("registrant_match").is_in(PENALTY_MATCHES)
            | ((pl.col("registrant_match") == "none") != pl.col("registrant_id").is_null())
        )
        .select(*CIVIL_PENALTIES.key, "registrant_id", "registrant_match"),
    )
    column_checks(CIVIL_PENALTIES, CIVIL_PENALTIES_NULLABLE, built, shared)


def build_accounts_documents(crawl: Crawl) -> pl.LazyFrame:
    """One row per attachment of a statement, sorted by ``ACCOUNTS_DOCUMENTS.key``.

    A paper number or ISBN GOV.UK leaves blank is read from the PDF: the first ``HC`` number on its
    first page, the ISBN on any. The Commons session is only in the page's own listing of the
    document (``details.documents``), found there by its link.
    """
    pages: pl.LazyFrame = _pages(crawl)
    attachments: pl.LazyFrame = _attachments(crawl).filter("attached")
    space: str = r"[\t\n\f\r ]*"
    return (
        attachments.with_columns(
            pl.col("hoc_paper_number", "isbn", "unique_reference").replace("", None)
        )
        .join(
            attachments.explode("documents")
            .filter(pl.col("documents").str.contains(pl.col("url"), literal=True))
            .group_by("attachment_no", maintain_order=True)
            .agg(
                commons_session=pl.col("documents")
                .first()
                .str.extract(r"HC [0-9]+ ([0-9]{4}-[0-9]{2})")
            ),
            on="attachment_no",
            how="left",
        )
        .join(
            pages.group_by("asset_id").agg(
                cover_number=pl.col("text")
                .filter(pl.col("page_no") == 1)
                .first()
                .str.extract(rf"HC{space}([0-9]+)"),
                printed_isbn=pl.col("text")
                .str.extract(rf"ISBN{space}[\x{{2013}}-]?{space}(978[0-9-]{{10,14}})")
                .max(),
            ),
            on="asset_id",
            how="left",
        )
        .select(
            "financial_year",
            "url",
            "asset_id",
            "commons_session",
            "unique_reference",
            "accessible",
            "text_held",
            "statement_title",
            "covers_to",
            *LINEAGE,
            document_format=pl.when(pl.col("attachment_type") == "html")
            .then(pl.lit("html"))
            .otherwise(pl.col("content_type").replace(DOCUMENT_FORMATS).fill_null("")),
            document_title=pl.col("title").str.strip_chars(" "),
            file_name="filename",
            file_bytes="file_size",
            pages="number_of_pages",
            commons_paper_number=pl.coalesce("hoc_paper_number", "cover_number"),
            isbn=pl.coalesce("isbn", "printed_isbn").str.replace_all("-", "", literal=True),
            statement_url=pl.lit(_GOVUK) + pl.col("base_path"),
            statement_description="description",
            statement_body="body",
            statement_content_id="content_id",
            covers_from=pl.coalesce(
                pl.col("body")
                .str.extract(r"from ([0-9]+ [0-9A-Za-z_]+ [0-9]{4})")
                .str.to_date("%d %B %Y"),
                pl.date(pl.col("covers_to").dt.year() - 1, 4, 1),
            ),
            published_at=pl.col("first_published_at").str.to_datetime(
                "%Y-%m-%dT%H:%M:%S%z", time_unit="us"
            ),
        )
        .with_columns(
            pl.when(pl.col("url").str.starts_with("/"))
            .then(pl.lit(_GOVUK) + pl.col("url"))
            .otherwise("url")
            .alias("url")
        )
        .select(list(ACCOUNTS_DOCUMENTS.schema))
        .sort(ACCOUNTS_DOCUMENTS.key)
    )


def accounts_documents_checks(built: AccountsDocumentsRows, crawl: Crawl) -> None:
    """``AssertionError`` naming the first invariant raw or ``built`` breaks, in order."""
    name: str = ACCOUNTS_DOCUMENTS.name
    lf: pl.LazyFrame = built.lazy()
    formats: list[str] = ["html", *DOCUMENT_FORMATS.values()]
    refuse(
        name,
        "document_format known",
        f"document_format is one of {formats}. A new kind of attachment: name it in "
        "DOCUMENT_FORMATS (_accounts) and in the column's comment.",
        lf.filter(~pl.col("document_format").is_in(formats)).select("url", "document_format"),
        raises=UndecidedError,
    )
    _refuse_untold(name, _attachments(crawl))
    refuse(
        name,
        "accounts_search redundant",
        "GOV.UK's search lists the statements accounts_content has, and no other (in: the one that "
        "has it).",
        read_raw(crawl, RAW["accounts_search"])
        .lazy()
        .select("results")
        .explode("results")
        .select(base_path=pl.col("results").struct.field("link"), listed=pl.lit(value=True))
        .join(
            read_raw(crawl, RAW["accounts_content"])
            .lazy()
            .select("base_path", held=pl.lit(value=True)),
            on="base_path",
            how="full",
            coalesce=True,
        )
        .filter(pl.any_horizontal(pl.col("listed", "held").is_null())),
    )
    content: duckdb.DuckDBPyRelation = verified(
        crawl.con, RAW["accounts_content"], version=crawl.version
    )
    refuse(
        name,
        "accounts attachments = accounts_documents",
        "each statement has as many rows as its page has attachments.",
        pl.DataFrame(
            content.query(
                "content",
                f"select '{_GOVUK}' || base_path as statement_url, "  # noqa: S608 a constant, never input
                "json_array_length(details::json, '$.attachments')::bigint as attached "
                "from content",
            )
        )
        .lazy()
        .join(
            lf.group_by("statement_url").agg(rows=pl.len().cast(pl.Int64)),
            on="statement_url",
            how="full",
            coalesce=True,
        )
        .filter(pl.col("attached").fill_null(0) != pl.col("rows").fill_null(0)),
    )
    refuse(
        name,
        "accounts_media all described",
        "the PDFs of accounts_media are those of accounts_documents, each of file_bytes bytes.",
        read_raw(crawl, RAW["accounts_media"])
        .lazy()
        .select(asset_id="id", bytes_held=pl.col("content").bin.size().cast(pl.Int64))
        .join(
            lf.filter(pl.col("document_format") == "pdf").select("asset_id", "url", "file_bytes"),
            on="asset_id",
            how="full",
            coalesce=True,
        )
        .filter(pl.col("bytes_held").ne_missing(pl.col("file_bytes"))),
    )
    refuse(
        name,
        "a printed ISBN is read",
        "isbn is null for no PDF that prints the word ISBN: the build reads it in one form only.",
        lf.filter(pl.col("isbn").is_null())
        .join(_pages(crawl), on="asset_id")
        .filter(pl.col("text").str.to_uppercase().str.contains("ISBN", literal=True))
        .select("url", "page_no"),
    )
    day_check(ACCOUNTS_DOCUMENTS, built, "published_at")
    table_checks(ACCOUNTS_DOCUMENTS, ACCOUNTS_DOCUMENTS_NULLABLE, built)


def build_accounts_pages(crawl: Crawl) -> pl.LazyFrame:
    """One row per page with text of each ``text_held`` PDF, sorted by ``ACCOUNTS_PAGES.key``.

    The text is pypdf's, but for the spaces and line ends around it and the bullets of the Symbol
    and Wingdings fonts, which it leaves as private characters.
    """
    return (
        _pages(crawl)
        .join(
            _attachments(crawl).filter("text_held").select("asset_id", "financial_year"),
            on="asset_id",
        )
        .join(_lineage(crawl), on="asset_id")
        .filter(pl.col("text").str.contains(r"[^\t\n\f\r ]"))
        .with_columns(
            page_text=pl.col("text")
            .str.strip_chars("\n\r ")
            .str.replace_all(r"[\x{F0B7}\x{F0A7}]", "\u2022")
        )
        .select(list(ACCOUNTS_PAGES.schema))
        .sort(ACCOUNTS_PAGES.key)
    )


def accounts_pages_checks(built: AccountsPagesRows, crawl: Crawl) -> None:
    """``AssertionError`` naming the first invariant raw or ``built`` breaks, in order."""
    name: str = ACCOUNTS_PAGES.name
    pages: pl.LazyFrame = _pages(crawl)
    attachments: pl.LazyFrame = _attachments(crawl)
    _refuse_untold(name, attachments)
    pdfs: pl.LazyFrame = attachments.filter(pl.col("content_type") == "application/pdf")
    refuse(
        name,
        "PDF pages = GOV.UK's count",
        "each PDF has the pages GOV.UK says (stated): all of it is read.",
        pages.group_by("asset_id")
        .agg(read=pl.len().cast(pl.Int32))
        .join(
            pdfs.select("asset_id", "url", stated="number_of_pages"),
            on="asset_id",
            how="full",
            coalesce=True,
        )
        .filter(pl.col("read").ne_missing(pl.col("stated"))),
    )
    refuse(
        name,
        "every word kept",
        "each page with text of a statement's PDF is a row, whose page_text has all the page's "
        "characters in its order, whitespace and the glyph of a bullet apart.",
        pages.join(pdfs.filter("text_held").select("asset_id", "url"), on="asset_id")
        .with_columns(
            words=pl.col("text")
            .str.replace_all(r"[\t\n\f\r ]", "")
            .str.replace_all(r"[\x{F0B7}\x{F0A7}]", "\u2022")
        )
        .filter(pl.col("words") != "")
        .join(built.lazy(), on=["asset_id", "page_no"], how="left")
        .filter(pl.col("page_text").str.replace_all(r"[\t\n\f\r ]", "").ne_missing(pl.col("words")))
        .select("asset_id", "page_no", "text", "page_text"),
    )
    refuse(
        name,
        "a second PDF of a year has the same characters",
        "the PDFs of one statement hold the same characters, spaced and ordered as they may be: "
        "else the second has words accounts_pages lacks.",
        pages.group_by("asset_id")
        .agg(
            characters=pl.col("text")
            .str.join()
            .str.replace_all(r"[\t\n\f\r ]", "")
            .str.split("")
            .list.sort()
            .list.join("")
        )
        .join(pdfs.select("asset_id", "financial_year"), on="asset_id")
        .group_by("financial_year")
        .agg(
            "asset_id",
            different=pl.col("characters").n_unique(),
            lengths=pl.col("characters").str.len_chars(),
        )
        .filter(pl.col("different") > 1),
    )
    table_checks(ACCOUNTS_PAGES, ACCOUNTS_PAGES_NULLABLE, built)
