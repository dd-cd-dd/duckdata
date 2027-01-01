"""``lake.data.house.disbursements``: what the House spends, by payment, by office and by page.

``build`` reads the books first (``documents`` and ``pages``, only those not read yet), then, at one
lake snapshot, each quarter: its two CSVs and the text of its book, which says of each row what no
CSV has, or up to 2015 Q4, which has no CSVs, the book alone. A quarter's ``transactions``,
``totals``, ``summary``, ``offices``, ``office_pages`` and ``parses`` are checked against the totals
the House prints among the rows and replaced together, so a quarter that is refused keeps what it
had. ``_disbursement_tables_build`` then replaces the tables only the
books have. The columns: ``incubator/V59__data_house_disbursements.sql``, ``V60`` and ``V61``; the
rules: ``docs/knowledge-base/house/disbursements/clean_tables.md``.
"""

from collections.abc import Sequence
from itertools import chain, pairwise
from typing import Annotated, Final, NamedTuple, TypedDict
from urllib.parse import unquote

import duckdb
import narwhals as nw
import polars as pl
from loguru import logger

from dd_clean._bioguide import STAFF_STAY, SUFFIX, bioguide_ids
from dd_clean._documents import ParseStatus, documents_table, pages_table, write_documents
from dd_clean._lake import Declared, LakeFrame, Table, columns, landed
from dd_clean._polars import (
    CheckError,
    read,
    refuse,
    replace,
    replace_together,
    snapshot,
    unique_key,
)
from dd_clean.house._disbursement_books import Book, Entry, read_book
from dd_clean.house._disbursement_tables_build import build_tables
from dd_scrape.house.disbursements import ADDED, COLUMNS
from duckdata import LINEAGE
from duckdata.registry import table


class Transactions(TypedDict, closed=True):
    """The columns of ``lake.data.house.disbursements.transactions``."""

    quarter: nw.String
    quarter_start: nw.Date
    line_no: nw.Int32
    organization: nw.String
    office_name: nw.String
    budget_year: nw.Int32
    budget_year_type: nw.String
    organization_code: nw.String
    member_name: nw.String
    coded_district: nw.String
    appropriation: nw.String
    program: nw.String
    program_code: nw.String
    object_class: nw.String
    object_class_code: nw.String
    object_code: nw.String
    description: nw.String
    transaction_date: nw.Date
    transaction_code: nw.String
    transaction_code_name: nw.String
    voucher_no: nw.String
    payee_name: nw.String
    payee_printed: nw.String
    card_merchant: nw.String
    vendor_id: nw.String
    service_start_date: nw.Date
    service_end_date: nw.Date
    amount_usd: nw.Decimal
    repair: nw.String
    file_name: nw.String
    document_id: nw.String
    page_no: nw.Int32
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class Totals(TypedDict, closed=True):
    """The columns of ``lake.data.house.disbursements.totals``."""

    quarter: nw.String
    quarter_start: nw.Date
    file_kind: nw.String
    line_no: nw.Int32
    organization: nw.String
    office_name: nw.String
    total_of: nw.String
    appropriation: nw.String
    program: nw.String
    object_class: nw.String
    amount_usd: nw.Decimal
    ytd_amount_usd: nw.Decimal
    repair: nw.String
    file_name: nw.String
    document_id: nw.String
    page_no: nw.Int32
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class Summary(TypedDict, closed=True):
    """The columns of ``lake.data.house.disbursements.summary``."""

    quarter: nw.String
    quarter_start: nw.Date
    line_no: nw.Int32
    organization: nw.String
    office_name: nw.String
    budget_year: nw.Int32
    budget_year_type: nw.String
    member_name: nw.String
    appropriation: nw.String
    program: nw.String
    object_class: nw.String
    amount_usd: nw.Decimal
    ytd_amount_usd: nw.Decimal
    repair: nw.String
    file_name: nw.String
    document_id: nw.String
    page_no: nw.Int32
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class Offices(TypedDict, closed=True):
    """The columns of ``lake.data.house.disbursements.offices``."""

    quarter: nw.String
    quarter_start: nw.Date
    organization: nw.String
    office_name: nw.String
    budget_year: nw.Int32
    budget_year_type: nw.String
    organization_codes: nw.List
    member_name: nw.String
    bioguide_id: nw.String
    coded_district: nw.String
    transaction_count: nw.Int32
    amount_usd: nw.Decimal
    summary_amount_usd: nw.Decimal
    document_id: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class OfficePages(TypedDict, closed=True):
    """The columns of ``lake.data.house.disbursements.office_pages``."""

    document_id: nw.String
    page_no: nw.Int32
    quarter: nw.String
    organization: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class Parses(TypedDict, closed=True):
    """The columns of ``lake.data.house.disbursements.parses``."""

    document_id: nw.String
    quarter: nw.String
    parse_status: nw.String
    first_page: nw.Int32
    last_page: nw.Int32
    transaction_count: nw.Int32
    summary_count: nw.Int32
    total_count: nw.Int32
    office_count: nw.Int32
    offices_reconciled: nw.Int32
    sums_checked: nw.Int32
    sums_reconciled: nw.Int32
    unreconciled: nw.List
    unread_lines: nw.List
    csv_row_count: nw.Int32
    csv_rows_located: nw.Int32
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class Files(TypedDict, closed=True):
    """The columns of ``lake.data.house.disbursements.files``."""

    quarter: nw.String
    quarter_start: nw.Date
    kind: nw.String
    document_id: nw.String
    listed_on: nw.String
    listing_no: nw.Int32
    link_text: nw.String
    link_note: nw.String
    file_name: nw.String
    url: nw.String
    media_type: nw.String
    bytes: nw.Int64
    last_modified_at: nw.Datetime
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


type TransactionsRows = Annotated[pl.DataFrame, Transactions]
type TotalsRows = Annotated[pl.DataFrame, Totals]
type SummaryRows = Annotated[pl.DataFrame, Summary]
type OfficesRows = Annotated[pl.DataFrame, Offices]
type OfficePagesRows = Annotated[pl.DataFrame, OfficePages]
type ParsesRows = Annotated[pl.DataFrame, Parses]
type FilesRows = Annotated[pl.DataFrame, Files]

_USD: Final = nw.Decimal(18, 2)
TRANSACTIONS: Final = Table[LakeFrame, TransactionsRows](
    table("data", "house.disbursements", "transactions"),
    columns(Transactions, amount_usd=_USD),
    ("quarter", "line_no"),
)
TOTALS: Final = Table[LakeFrame, TotalsRows](
    table("data", "house.disbursements", "totals"),
    columns(Totals, amount_usd=_USD, ytd_amount_usd=_USD),
    ("quarter", "file_kind", "line_no"),
)
SUMMARY: Final = Table[LakeFrame, SummaryRows](
    table("data", "house.disbursements", "summary"),
    columns(Summary, amount_usd=_USD, ytd_amount_usd=_USD),
    ("quarter", "line_no"),
)
OFFICES: Final = Table[LakeFrame, OfficesRows](
    table("data", "house.disbursements", "offices"),
    columns(
        Offices, organization_codes=nw.List(nw.String()), amount_usd=_USD, summary_amount_usd=_USD
    ),
    ("quarter", "organization"),
)
OFFICE_PAGES: Final = Table[LakeFrame, OfficePagesRows](
    table("data", "house.disbursements", "office_pages"),
    columns(OfficePages),
    ("document_id", "page_no", "organization"),
)
PARSES: Final = Table[LakeFrame, ParsesRows](
    table("data", "house.disbursements", "parses"),
    columns(Parses, unreconciled=nw.List(nw.String()), unread_lines=nw.List(nw.String())),
    ("document_id",),
)
FILES: Final = Table[LakeFrame, FilesRows](
    table("data", "house.disbursements", "files"),
    columns(Files, last_modified_at=nw.Datetime("us", "UTC")),
    ("quarter", "kind"),
)


class Built(NamedTuple):
    """The rows of one quarter's two CSVs, or of its book."""

    transactions: pl.DataFrame
    totals: pl.DataFrame
    summary: pl.DataFrame
    offices: pl.DataFrame


_TEXT: Final = pl.String()
RAW_DETAIL: Final = landed(
    table("raw", "house.disbursements", "detail"),
    pl.Schema(
        {"quarter": _TEXT, "row_no": pl.Int32()}
        | dict.fromkeys((*COLUMNS["detail"], "unnamed", "url"), _TEXT)
    ),
)
RAW_SUMMARY: Final = landed(
    table("raw", "house.disbursements", "summary"),
    pl.Schema(
        {"quarter": _TEXT, "row_no": pl.Int32()}
        | dict.fromkeys((*COLUMNS["summary"], "url"), _TEXT)
    ),
)
RAW_FILES: Final = landed(
    table("raw", "house.disbursements", "files"),
    pl.Schema(
        {"row_no": pl.Int32()}
        | dict.fromkeys(("page", "quarter", "kind", "title", "note", "url", "media_type"), _TEXT)
        | {"bytes": pl.Int64(), "last_modified": pl.Datetime("us", "UTC")}
    ),
)

TRANSACTION_CODES: Final = {
    "AP": "Accounts Payable",
    "AR": "Accounts Receivable",
    "GL": "General Ledger",
}
"""The House's: https://www.house.gov/the-house-explained/open-government/statement-of-disbursements/transaction-codes."""
OLD_CODES: Final = {
    **dict.fromkeys(
        ["CB", "C1", "C2", "C3", "F1", "F2", "P1", "P2", "P5", "P6", "P7", "P9", "OP", "O4"],
        "AP",
    ),
    **dict.fromkeys(["O5", "S6", "S7"], "AP"),
    **dict.fromkeys(("HV", "PR", "SF", "S1", "S3", "S4", "S5", "S8"), "GL"),
    **dict.fromkeys(("CO", "HR"), "AR"),
}
"""What the House says replaced each code of up to 2010 Q3, on the same page. It leaves out four."""
NO_PERSON: Final = r"\b(?:DIST(?:RICT)? OF|CAUCUS|COALITION|STUDY COMMITTEE|ACTIONS TEAM|ENERGY &)"
"""What follows ``HON.`` where the office is a vacant seat or, in 2022 Q4, a caucus."""
MERCHANT: Final = r"^(?:CITI PCARD|CITIBANK) ?-\s*(\S.*)$"
"""The shop, in the payee of a card purchase."""
OFFICIAL_EXPENSES: Final = ("OFFICIAL EXPENSES OF MEMBERS", "ECMO TRANSPORTATION")
"""The programs of a Member's allowance."""
CAO_OFFICES: Final = (
    "PORTFOLIO|CHIEF ADMINISTRATIVE|CAO |HOUSE INFORMATION|HUMAN RESOURCES|COMMUNICATIONS"
    "|OFFICE OF FINANCE"
)
"""The offices the 2009 Q3 book prints under ``HOUSE LEADERSHIP`` and that are not of it."""
FOUND_IN_BOOK: Final = ("appropriation", "page_no", "payee_printed", "repair")
"""What no CSV has and its line in the book does; ``repair`` there is of the appropriation."""
IN_BOOK: Final = {
    "2019 OFFICE OF THE DEMOCRATIC WHIP": "2019 OFFICE OF THE MINORITY WHIP",
    "2020 OFFICE OF THE DEMOCRATIC WHIP": "2020 OFFICE OF THE MINORITY WHIP",
    "2022 OFFICE OF THE DEMOCRATIC WHIP": "2022 OFFICE OF THE MINORITY WHIP",
    "2022 HON.  LAWSON  JR.": "2022 HON. JR. LAWSON, JR.",
    "2022 HON. SUSTAINABLE ENERGY & ENVIRON": "2022 SUSTAINABLE ENERGY & ENVIRONMENT",
}
"""The heading in the book of each office it words otherwise than the CSVs, found by voucher."""
TOLERATED: Final = 20
"""One office in so many may differ between the two CSVs, as in the scrape: the sums are the
House's own, and at most 5 of some 1,000 do."""


def _text(column: str) -> pl.Expr:
    """A raw cell without its padding, null where it is blank."""
    return pl.col(column).str.strip_chars().replace("", None)


def _label(column: str) -> pl.Expr:
    """``_text`` with single spaces: a CSV has one for each comma of the book."""
    return _text(column).str.replace_all(r"[\s,]+", " ")


def _file_name(url: str) -> str:
    return unquote(url).rpartition("/")[2]


def _letters(name: pl.Expr) -> pl.Expr:
    """The letters and digits of a name without its ``HON.``, by which a CSV and a book compare."""
    return name.fill_null("").str.to_uppercase().str.replace_all(r"\bHON\.|[^A-Z0-9]", "")


def _usd(column: str) -> pl.Expr:
    return pl.col(column).str.strip_chars().cast(pl.Decimal(18, 2))


def _office(document_id: str, file_name: str) -> list[pl.Expr]:
    """What ``organization`` and the quarter say of a row's office, and where the row is printed."""
    year: pl.Expr = pl.col("quarter").str.slice(0, 4).cast(pl.Int32)
    number: pl.Expr = pl.col("quarter").str.slice(5, 1).cast(pl.Int32)
    prefix = r"^(?:FISCAL YEAR )?(\d{4}) +"
    name: pl.Expr = _label("organization").str.replace(prefix, "")
    return [
        pl.date(year, number * 3 - 2, 1).alias("quarter_start"),
        pl.col("row_no").alias("line_no"),
        _text("organization").alias("organization"),
        name.alias("office_name"),
        _text("organization").str.extract(prefix).cast(pl.Int32).alias("budget_year"),
        pl.when(~name.str.contains(NO_PERSON))
        .then(name.str.extract(r"^HON\. ?(.+)$"))
        .alias("member_name"),
        pl.lit(file_name).alias("file_name"),
        pl.lit(document_id).alias("document_id"),
        pl.lit(None, pl.String()).alias("appropriation"),
        pl.lit(None, pl.Int32()).alias("page_no"),
    ]


def _year_type(code: pl.Expr) -> pl.Expr:
    """``code`` (``LY2026``) in words, or what ``organization`` says where there is none."""
    office: pl.Expr = pl.col("organization").str.strip_chars()
    return (
        code.str.slice(0, 2)
        .replace_strict({"LY": "legislative", "FY": "fiscal"})
        .fill_null(
            pl.when(office.str.starts_with("FISCAL YEAR "))
            .then(pl.lit("fiscal"))
            .when(office.str.contains(r"^\d{4} HON\."))
            .then(pl.lit("legislative"))
        )
    )


def mended(detail: pl.DataFrame) -> pl.DataFrame:
    """``detail`` with each payee a comma had split whole again, and ``repair`` saying which.

    In such a row every cell after ``vendor_name`` is one column to the right, the amount in the
    unnamed last one. Before 2022 Q4 the file has neither ``vendor_id`` nor ``budget_object_code``.
    """
    split: pl.Expr = _text("unnamed").is_not_null()
    coded: bool = detail["organization_code"].null_count() == 0
    after: list[str] = [
        c
        for c in (*COLUMNS["detail"][COLUMNS["detail"].index("vendor_id") :], "unnamed")
        if coded or c not in ADDED
    ]
    return detail.with_columns(
        pl.when(split)
        .then(pl.concat_str("vendor_name", after[0], separator=","))
        .otherwise("vendor_name")
        .alias("vendor_name"),
        *(
            pl.when(split).then(right).otherwise(column).alias(column)
            for column, right in pairwise(after)
        ),
        pl.when(split).then(pl.lit("cells_shifted")).alias("repair"),
    )


def build_transactions(detail: pl.DataFrame, document_id: str, file_name: str) -> pl.DataFrame:
    """A row per ``DETAIL`` row of ``detail``, a quarter's file as ``mended`` leaves it.

    A date is ``1-Jul-26``, or ``28-MAR-2019`` in one file and four mistyped cells, whose year is
    0026, 1818 or 3019: all are read by the last two digits, of this century, and ``repair`` says
    where that is not the century sent.
    """

    def day(column: str) -> pl.Expr:
        return _text(column).str.replace(r"-(?:\d\d)?(\d\d)$", "-20$1").str.to_date("%d-%b-%Y")

    mistyped: pl.Expr = pl.any_horizontal(
        pl.col("transaction_date", "perform_start_dt", "perform_end_dt")
        .str.strip_chars()
        .str.contains(r"-(?:[013-9]\d|2[1-9])\d\d$")
    )

    payee: pl.Expr = _label("vendor_name")
    return (
        detail.lazy()
        .filter(pl.col("sort_sequence").str.strip_chars() == "DETAIL")
        .with_columns(
            *_office(document_id, file_name),
            budget_year_type=_year_type(_text("fiscal_year_or_legislative_year")),
            organization_code=_text("organization_code"),
            coded_district=_text("organization_code").str.extract(r"^([A-Z]{2}\d\d)[A-Z0-9]{3}$"),
            program=_label("program"),
            program_code=_text("program_code"),
            object_class=_label("sort_subtotal_description"),
            object_class_code=_text("budget_object_class"),
            object_code=_text("budget_object_code"),
            description=_text("description"),
            transaction_date=day("transaction_date"),
            transaction_code=_text("data_source"),
            transaction_code_name=_text("data_source").replace_strict(TRANSACTION_CODES),
            voucher_no=_text("document"),
            payee_name=payee,
            payee_printed=pl.lit(None, pl.String()),
            card_merchant=payee.str.extract(MERCHANT),
            vendor_id=_text("vendor_id").str.replace(r"^0+(\d+)$", "$1"),
            service_start_date=day("perform_start_dt"),
            service_end_date=day("perform_end_dt"),
            amount_usd=_usd("amount"),
            repair=pl.coalesce(
                "repair",
                pl.when(mistyped).then(pl.lit("century")),
            ),
        )
        .select(TRANSACTIONS.schema.names())
        .sort("line_no")
        .collect()
    )


def build_summary(
    summary: pl.DataFrame, offices: pl.DataFrame, document_id: str, file_name: str
) -> pl.DataFrame:
    """A row per line of ``summary``, a quarter's file, that is no total.

    The file has no budget year code: ``offices``, the quarter's ``transactions``, tell the type of
    those the two share.
    """
    types: pl.LazyFrame = offices.lazy().select("organization", told="budget_year_type").unique()
    return (
        summary.lazy()
        .filter(~pl.col("description").str.contains("TOTALS:", literal=True))
        .with_columns(
            *_office(document_id, file_name),
            program=_label("program"),
            object_class=_label("description"),
            amount_usd=_usd("qtd_amount"),
            ytd_amount_usd=_usd("ytd_amount"),
            repair=pl.lit(None, _TEXT),
        )
        .join(types, on="organization", how="left")
        .with_columns(budget_year_type=pl.coalesce("told", _year_type(pl.lit(None, pl.String()))))
        .select(SUMMARY.schema.names())
        .sort("line_no")
        .collect()
    )


def build_totals(
    detail: pl.DataFrame, summary: pl.DataFrame, document_id: str, file_names: tuple[str, str]
) -> pl.DataFrame:
    """A row per total printed in a quarter's two files, in the order of ``file_names``.

    ``description`` names what is added up, ``TRAVEL TOTALS:``. The other cells only repeat the row
    above, so a program's total says nothing of an object class. Where a program is called as its
    class, the totals of the class come first.
    """
    of: pl.Expr = _label("description").str.strip_suffix(" TOTALS:").str.to_uppercase()
    program: pl.Expr = _label("program")
    alike: list[str] = ["organization", "program", "description"]
    second: pl.Expr = pl.int_range(pl.len()).over(alike) * 2 >= pl.len().over(alike)
    cells: list[str] = ["quarter", "row_no", "organization", "program", "description"]
    printed: pl.LazyFrame = pl.concat(
        [
            detail.lazy()
            .filter(pl.col("sort_sequence").str.strip_chars() != "DETAIL")
            .select(
                *cells,
                *LINEAGE,
                named="sort_subtotal_description",
                amount_usd=_usd("amount"),
                ytd_amount_usd=pl.lit(None, pl.Decimal(18, 2)),
                file_kind=pl.lit("detail"),
                file=pl.lit(file_names[0]),
            ),
            summary.lazy()
            .filter(pl.col("description").str.contains("TOTALS:", literal=True))
            .select(
                *cells,
                *LINEAGE,
                named=pl.lit(""),
                amount_usd=_usd("qtd_amount"),
                ytd_amount_usd=_usd("ytd_amount"),
                file_kind=pl.lit("summary"),
                file=pl.lit(file_names[1]),
            ),
        ]
    )
    return (
        printed.sort("file_kind", "row_no")
        .with_columns(*_office(document_id, ""))
        .with_columns(
            file_name=pl.col("file"),
            repair=pl.lit(None, _TEXT),
            total_of=pl.when(of == "OFFICE")
            .then(pl.lit("office"))
            .when((of == _label("named")) & ~((of == program) & second))
            .then(pl.lit("object_class"))
            .when(of == program.str.to_uppercase())
            .then(pl.lit("program"))
            .otherwise(pl.concat_str(pl.lit("? "), "description")),
        )
        .with_columns(
            program=pl.when(pl.col("total_of") != "office").then(program),
            object_class=pl.when(pl.col("total_of") == "object_class").then(_label("named")),
        )
        .select(TOTALS.schema.names())
        .collect()
    )


def build_offices(transactions: pl.DataFrame, summary: pl.DataFrame) -> pl.DataFrame:
    """A row per office in either of a quarter's files, with what each says it spent."""
    about: list[str] = ["quarter", "quarter_start", "organization"]
    said: list[str] = ["office_name", "budget_year", "budget_year_type", "member_name"]
    spent: pl.LazyFrame = (
        transactions.lazy()
        .group_by(about)
        .agg(
            *(pl.col(c).first() for c in said),
            pl.col("organization_code").drop_nulls().unique().sort().alias("organization_codes"),
            pl.col("coded_district").drop_nulls().first(),
            pl.len().cast(pl.Int32).alias("transaction_count"),
            pl.col("amount_usd").sum(),
            *(pl.col(c).max() for c in LINEAGE),
        )
    )
    summed: pl.LazyFrame = (
        summary.lazy()
        .group_by(about)
        .agg(
            *(pl.col(c).first() for c in said),
            pl.col("amount_usd").sum().alias("summary_amount_usd"),
            *(pl.col(c).max() for c in LINEAGE),
        )
    )
    return (
        spent.join(summed, on=about, how="full", coalesce=True, suffix="_summed")
        .with_columns(
            *(pl.coalesce(c, f"{c}_summed").alias(c) for c in said),
            *(pl.max_horizontal(c, f"{c}_summed").alias(c) for c in LINEAGE),
            pl.col("transaction_count").fill_null(0),
            pl.col("organization_codes").fill_null([]),
            pl.col("amount_usd", "summary_amount_usd").cast(pl.Decimal(18, 2)),
            document_id=pl.format("{}/single_volume", "quarter"),
            bioguide_id=pl.lit(None, pl.String()),
        )
        .select(OFFICES.schema.names())
        .sort("organization")
        .collect()
    )


def build_office_pages(pages: pl.DataFrame, offices: pl.DataFrame) -> pl.DataFrame:
    """A row per page of a quarter's book and office of ``offices`` it prints amounts of.

    An office's heading is ``organization`` with its commas back, a caucus with or without ``HON.``,
    or as in ``IN_BOOK``; from its second page on, ``-Con.`` follows it. Only left-hand pages repeat
    it: a right-hand one goes on with the last office of the page before.
    """
    line: pl.Expr = pl.col("line").str.strip_chars()
    office: pl.Expr = _letters(pl.col("organization").replace(IN_BOOK))
    return (
        pages.lazy()
        .sort("page_no")
        .with_columns(line=pl.col("page_text").str.split("\n"))
        .drop("page_text")
        .explode("line")
        .with_columns(
            heading=pl.when(line.str.contains(r"^(?:FISCAL YEAR )?\d{4} [A-Z\d]")).then(
                _letters(line.str.replace(r"\s*\p{Pd}+\s*Con\.?$", ""))
            )
        )
        .with_columns(
            heading=pl.when(
                pl.col("heading").is_in(offices.select(office)["organization"].implode())
            ).then("heading")
        )
        .with_columns(
            named=pl.col("heading").is_not_null(),
            headed=pl.when(pl.col("heading").is_not_null()).then("page_no").forward_fill(),
            heading=pl.col("heading").forward_fill(),
        )
        .filter(
            pl.col("named")
            | (line.str.contains(r"\d\.\d\d$") & (pl.col("headed") >= pl.col("page_no") - 1))
        )
        .join(
            offices.lazy().select("quarter", "organization", heading=office),
            on="heading",
        )
        .select(OFFICE_PAGES.schema.names())
        .unique()
        .sort("page_no", "organization")
        .collect()
    )


def _fund(quarter: str) -> pl.Expr:
    """The appropriation of an entry of a book, where the one in its heading, ``fund``, is wrong.

    The books print an appropriation above its first office only, and in six quarters leave one out:
    what follows stands under the one before. The balances at the front of those books agree with
    this to within what they differ by in other quarters.
    """
    spent: pl.Expr = (
        pl.when(pl.col("total_of") == "office")  # of the program whose total is above
        .then(pl.col("program").replace("", None).forward_fill())
        .otherwise("program")
    )
    return (
        pl.when((pl.col("fund") == "INTERN ALLOWANCES") & spent.is_in(OFFICIAL_EXPENSES))
        .then(pl.lit("MEMBERS REPRESENTATIONAL ALLOW"))  # 2019 Q3, 2019 Q4, 2020 Q2, 2020 Q3
        .when(
            (pl.col("fund") == "MEMBERS REPRESENTATIONAL ALLOW")
            & spent.is_in(["GENERAL EXPENDITURES", "OFFICIAL MAIL"])
        )
        .then(pl.lit("SPECIAL & SELECT COMMITTEES"))  # 2021 Q1
        .when(
            pl.lit(quarter == "2009Q3")
            & (pl.col("fund") == "HOUSE LEADERSHIP")
            & pl.col("organization").str.contains(CAO_OFFICES)
        )
        .then(pl.lit("SALARIES OFFICERS & EMPLOYEES"))
        .otherwise(_text("fund"))
    )


def build_book(
    book: Book, quarter: str, document_id: str, file_name: str, landed_as: pl.DataFrame
) -> Built:
    """The rows of a quarter that only its ``book`` has, in the columns of the CSVs.

    ``landed_as`` is the one row of lineage of the book. Names lose their commas where a CSV has
    none. An entry has its month and day: the year is that of the quarter, and a date outside the
    quarter stays null. ``DO`` is the payee of the line above, and stays where that line is of
    another object class or has none. A service date of 70 to 99 is of the last century.
    """
    entries: pl.LazyFrame = (
        pl.LazyFrame(
            book.entries,
            {name: pl.Int32() if name.endswith("_no") else _TEXT for name in Entry._fields},
            orient="row",
        )
        .rename({"line_no": "row_no", "page_no": "page", "appropriation": "fund"})
        .join(landed_as.lazy(), how="cross")
        .with_columns(quarter=pl.lit(quarter))
        .with_columns(
            *_office(document_id, file_name),
            run=pl.struct("kind", "organization", "program", "object_class").rle_id(),
        )
        .with_columns(
            appropriation=_fund(quarter),
            page_no="page",
            budget_year_type=_year_type(pl.lit(None, _TEXT)),
            program=_label("program"),
            object_class=_label("object_class"),
            total_of=_text("total_of"),
            payee=_text("payee"),
            amount_usd=pl.col("amount").str.replace_all(",", "").cast(pl.Decimal(18, 2)),
            ytd_amount_usd=_text("year_to_date").str.replace_all(",", "").cast(pl.Decimal(18, 2)),
            file_kind=pl.when(pl.col("year_to_date") == "")
            .then(pl.lit("detail"))
            .otherwise(pl.lit("summary")),
        )
        .with_columns(
            repair=pl.when(pl.col("appropriation").ne_missing(_text("fund"))).then(
                pl.lit("appropriation_inferred")
            )
        )
    )
    above: pl.Expr = (
        pl.when(pl.col("payee").ne_missing("DO"))
        .then(pl.col("payee").fill_null(""))
        .forward_fill()
        .over("run")
        .replace("", None)
    )
    day: pl.Expr = pl.concat_str(pl.lit(quarter[:4]), "day", separator="-")
    of_quarter: pl.Expr = (pl.col("day").str.slice(0, 2).cast(pl.Int32, strict=False) + 2) // 3
    transactions: pl.DataFrame = (
        entries.filter(pl.col("kind") == "transaction")
        .with_columns(payee_printed=pl.coalesce(above, "payee"))
        .with_columns(payee_name=_label("payee_printed"))
        .with_columns(
            *(
                pl.lit(None, _TEXT).alias(c)
                for c in (
                    "organization_code",
                    "coded_district",
                    "program_code",
                    "object_class_code",
                    "object_code",
                    "vendor_id",
                )
            ),
            description=_text("description"),
            transaction_date=pl.when(of_quarter == int(quarter[-1])).then(day).str.to_date(),
            transaction_code=_text("code"),
            transaction_code_name=_text("code")
            .replace(OLD_CODES)
            .replace_strict(TRANSACTION_CODES, default=None),
            voucher_no=_text("voucher"),
            card_merchant=pl.col("payee_name").str.extract(MERCHANT),
            service_start_date=_text("start").str.to_date("%m/%d/%y"),
            service_end_date=_text("end").str.to_date("%m/%d/%y"),
        )
        .select(TRANSACTIONS.schema.names())
        .collect()
    )
    totals: pl.DataFrame = (
        entries.filter(pl.col("kind") == "total").select(TOTALS.schema.names()).collect()
    )
    summary: pl.DataFrame = (
        entries.filter(pl.col("kind") == "summary").select(SUMMARY.schema.names()).collect()
    )
    return Built(transactions, totals, summary, build_offices(transactions, summary))


def located(rows: pl.DataFrame, printed: pl.DataFrame, *keys: Sequence[str]) -> pl.DataFrame:
    """``rows`` of a CSV with what only their lines in the book have, ``FOUND_IN_BOOK``.

    ``printed`` are the same rows as ``build_book`` reads them. Their order differs from 2022 Q4 on,
    so a row is the line with the same cells of the first of ``keys``, or else of the next ones.
    Names are compared by ``_letters``, as the book has commas. Where several rows are the same in
    all cells of the first key they are as many lines, in order, if all under one appropriation. A
    row that is not exactly one line keeps its nulls.
    """
    columns: list[str] = [c for c in FOUND_IN_BOOK if c in rows.columns]
    cells: dict[str, pl.Expr] = {
        c: pl.col(c).str.strip_chars_start("0").fill_null("")
        if c == "voucher_no"
        else _letters(pl.col(c).replace(IN_BOOK))
        if rows.schema[c] == pl.String()
        else pl.col(c)
        for c in dict.fromkeys(chain(*keys))
    }
    left: pl.DataFrame = rows.select(pl.int_range(pl.len()).alias("row"), **cells)
    right: pl.DataFrame = printed.select(pl.int_range(pl.len()).alias("at"), *columns, **cells)
    found: list[pl.DataFrame] = []
    for n, key in enumerate(keys):
        nth: list[pl.Expr] = [
            pl.int_range(pl.len()).over(key).alias("nth"),
            pl.len().over(key).alias("times"),
        ]
        one: pl.Expr = (
            pl.col("appropriation").n_unique().over(key) == 1 if n == 0 else pl.len().over(key) == 1
        )
        same: pl.DataFrame = left.with_columns(nth).join(
            right.filter(one).with_columns(nth), on=[*key, "nth", "times"], nulls_equal=True
        )
        found.append(same.select("row", *columns))
        left = left.join(same, on="row", how="anti")
        right = right.join(same, on="at", how="anti")
    return (
        rows.drop(columns)
        .with_row_index("row")
        .with_columns(pl.col("row").cast(pl.Int64()))
        .join(pl.concat(found), on="row", how="left", maintain_order="left")
        .select(rows.columns)
    )


def sums(built: Built) -> pl.DataFrame:
    """What the rows of each office, program and object class add up to, and its printed totals.

    An office or program can have several totals, one per appropriation: they are ``printed`` as
    one. The lines of a summary are its object classes, which have no total; a few name no program.
    """
    keys: list[str] = ["organization", "program", "object_class"]
    return pl.concat(
        rows.lazy()
        .filter(pl.col(keys[depth]).is_not_null())
        .group_by(keys[: depth + 1])
        .agg(added=pl.col(amount).sum())
        .join(
            built.totals.lazy()
            .filter((pl.col("file_kind") == kind) & (pl.col("total_of") == total_of))
            .group_by(keys[: depth + 1])
            .agg(printed=pl.col(amount).sum()),
            on=keys[: depth + 1],
            how="full",
            coalesce=True,
        )
        .select(
            pl.lit(kind).alias("file_kind"),
            pl.lit(amount).alias("amount"),
            pl.lit(total_of).alias("total_of"),
            *keys[: depth + 1],
            *(pl.lit(None, _TEXT).alias(c) for c in keys[depth + 1 :]),
            "added",
            "printed",
        )
        for kind, amount, rows, depths in (
            ("detail", "amount_usd", built.transactions, 3),
            ("summary", "amount_usd", built.summary, 2),
            ("summary", "ytd_amount_usd", built.summary, 2),
        )
        for depth, total_of in enumerate(("office", "program", "object_class")[:depths])
    ).collect()


def build_parse(
    document_id: str, book: Book, built: Built, landed_as: pl.DataFrame
) -> pl.DataFrame:
    """The row of ``parses`` of a ``book`` that was read: how much of it, and whether it adds up."""
    totals: pl.DataFrame = sums(built)
    off: pl.DataFrame = totals.filter(pl.col("added").ne_missing(pl.col("printed"))).sort(
        "file_kind", "amount", "organization", "program", "object_class"
    )
    offices: pl.Series = built.transactions["organization"].unique()
    missed: pl.Series = off.filter(pl.col("file_kind") == "detail")["organization"].unique()
    status: ParseStatus = (
        "unparsed_layout"
        if not book.entries
        else "parsed_with_gaps"
        if book.unread
        else "checks_failed"
        if len(off)
        else "parsed"
    )
    return landed_as.select(
        document_id=pl.lit(document_id),
        quarter=pl.lit(document_id[:6]),
        parse_status=pl.lit(status),
        first_page=pl.lit(book.first_page or None, pl.Int32()),
        last_page=pl.lit(book.last_page or None, pl.Int32()),
        transaction_count=pl.lit(built.transactions.height, pl.Int32()),
        summary_count=pl.lit(built.summary.height, pl.Int32()),
        total_count=pl.lit(built.totals.height, pl.Int32()),
        office_count=pl.lit(len(offices), pl.Int32()),
        offices_reconciled=pl.lit(
            len(offices.filter(~offices.is_in(missed.implode()))), pl.Int32()
        ),
        sums_checked=pl.lit(totals.height, pl.Int32()),
        sums_reconciled=pl.lit(totals.height - off.height, pl.Int32()),
        unreconciled=pl.lit(
            [
                f"{kind} {amount}, {of}: {' / '.join(filter(None, names))}: {printed} printed, "
                f"{added} added up"
                for kind, amount, of, *names, added, printed in off.iter_rows()
            ],
            pl.List(_TEXT),
        ),
        unread_lines=pl.lit(book.unread, pl.List(_TEXT)),
        csv_row_count=pl.lit(None, pl.Int32()),
        csv_rows_located=pl.lit(None, pl.Int32()),
        **{c: pl.col(c) for c in LINEAGE},
    ).select(PARSES.schema.names())


def build_files(files: pl.DataFrame) -> pl.DataFrame:
    """A row per file of the last listing."""
    year: pl.Expr = pl.col("quarter").str.slice(0, 4).cast(pl.Int32)
    number: pl.Expr = pl.col("quarter").str.slice(5, 1).cast(pl.Int32)
    return (
        files.with_columns(
            quarter_start=pl.date(year, number * 3 - 2, 1),
            document_id=pl.when(pl.col("media_type") == "application/pdf").then(
                pl.format("{}/{}", "quarter", "kind")
            ),
            listed_on=pl.col("page"),
            listing_no=pl.col("row_no"),
            link_text=_text("title"),
            link_note=_text("note"),
            file_name=pl.col("url").map_elements(_file_name, _TEXT),
            last_modified_at=pl.col("last_modified"),
        )
        .select(FILES.schema.names())
        .sort("listing_no")
    )


def check_csvs(quarter: str, built: Built, raw_rows: tuple[int, int]) -> None:
    """``CheckError`` if not every row of a quarter's two files is built and adds up."""
    transactions, totals, summary, _ = built
    rows_built: tuple[int, int] = (
        transactions.height + totals.filter(pl.col("file_kind") == "detail").height,
        summary.height + totals.filter(pl.col("file_kind") == "summary").height,
    )
    if rows_built != raw_rows:
        raise CheckError("rows_reconcile", f"{quarter}: {raw_rows} rows in raw, {rows_built} built")
    refuse(
        TOTALS.name,
        "total_known",
        f"{quarter}: a total is of the object class or program of its row, or of the office.",
        totals.lazy().filter(pl.col("total_of").str.starts_with("? ")),
    )
    refuse(
        TOTALS.name,
        "totals_reconcile",
        f"{quarter}: the rows add up to each total of the quarter printed among them.",
        sums(built)
        .lazy()
        .filter((pl.col("amount") == "amount_usd") & pl.col("added").ne_missing(pl.col("printed"))),
    )


def check(quarter: str, built: Built) -> None:
    """``CheckError`` naming the first broken invariant of a quarter.

    The House's own sums differ between the lines and the summary for a few offices: those are
    logged.
    """
    transactions, totals, summary, offices = built
    for target, rows in ((TRANSACTIONS, transactions), (TOTALS, totals), (SUMMARY, summary)):
        unique_key(target.name, target.key, rows.lazy())
    refuse(
        OFFICES.name,
        "offices_unique",
        f"{quarter}: an office has one budget year type, and a Member one district.",
        transactions.lazy()
        .group_by("organization")
        .agg(
            types=pl.col("budget_year_type").n_unique(),
            districts=pl.col("coded_district").drop_nulls().n_unique(),
        )
        .filter((pl.col("types") > 1) | (pl.col("districts") > 1)),
    )
    refuse(
        TRANSACTIONS.name,
        "members_have_districts",
        f"{quarter}: from 2022Q4 a Member's office has a district, and an office with a district "
        "is a Member's or a vacant seat. Else see NO_PERSON.",
        transactions.lazy()
        .filter(
            (pl.col("quarter") >= "2022Q4")
            & (
                pl.col("member_name").is_not_null()
                | pl.col("office_name").str.contains("DIST(?:RICT)? OF")
            ).ne(pl.col("coded_district").is_not_null())
        )
        .select("organization", "organization_code", "member_name", "coded_district")
        .unique(),
    )
    both: pl.DataFrame = offices.drop_nulls(["amount_usd", "summary_amount_usd"])
    unlike: pl.DataFrame = both.filter(pl.col("amount_usd") != pl.col("summary_amount_usd"))
    if unlike.height * TOLERATED > both.height:
        raise CheckError(
            "files_agree", f"{quarter}: {unlike.height} of {both.height} offices differ in summary"
        )
    for name, amount, summed in unlike.select(
        "organization", "amount_usd", "summary_amount_usd"
    ).iter_rows():
        logger.warning(f"{quarter} {name}: {amount} in the lines, {summed} in the summary")


def from_csvs(
    con: duckdb.DuckDBPyConnection,
    quarter: str,
    document_id: str,
    file_names: tuple[str, str],
    version: int,
) -> Built:
    """The rows of a quarter from its detail and summary CSVs, called ``file_names``, checked."""
    detail, summary = (
        read(
            con, raw, columns=raw.schema.names(), version=version, files={"quarter": quarter}
        ).collect()
        for raw in (RAW_DETAIL, RAW_SUMMARY)
    )
    code: pl.Expr = _text("fiscal_year_or_legislative_year")
    refuse(
        TRANSACTIONS.name,
        "budget_year_agrees",
        f"{quarter}: the budget year code, as LY2026, has the year organization starts with.",
        detail.lazy()
        .filter(~pl.col("organization").str.contains(code.str.slice(2)))
        .select("organization", "fiscal_year_or_legislative_year")
        .unique(),
    )
    transactions: pl.DataFrame = build_transactions(mended(detail), document_id, file_names[0])
    lines: pl.DataFrame = build_summary(summary, transactions, document_id, file_names[1])
    built = Built(
        transactions,
        build_totals(detail, summary, document_id, file_names),
        lines,
        build_offices(transactions, lines),
    )
    check_csvs(quarter, built, (detail.height, summary.height))
    return built


def from_book(
    quarter: str, document_id: str, landed_as: pl.DataFrame, pages: pl.DataFrame
) -> tuple[Built, pl.DataFrame]:
    """The rows of a quarter as its book prints them, and the row of ``parses`` of it, checked.

    Nothing of either where the book has not landed: ``landed_as``, its row of ``documents`` with
    its ``file_name``, and ``pages`` are empty then.
    """
    book: Book = read_book(pages.select("page_no", "page_text").iter_rows())
    file_name: str = next(iter(landed_as["file_name"]), "")
    built: Built = build_book(book, quarter, document_id, file_name, landed_as.select(LINEAGE))
    parse: pl.DataFrame = build_parse(document_id, book, built, landed_as)
    for status, count, reconciled, unlike, unread in parse.select(
        "parse_status", "office_count", "offices_reconciled", "unreconciled", "unread_lines"
    ).iter_rows():
        if (count - reconciled) * TOLERATED > count or len(unread) > count or not count:
            raise CheckError(
                "book_adds_up",
                f"{document_id}: {status}, {reconciled} of {count} offices add up to their "
                f"totals, {len(unread)} lines unread: {[*unread, *unlike][:5]}",
            )
        for line in [*unread, *unlike]:
            logger.warning(f"{document_id}: {line}")
    return built, parse


def with_book(quarter: str, built: Built, printed: Built) -> tuple[Built, int]:
    """``built`` from the CSVs with what its lines in the book add, and how many rows have one.

    Until 2022 Q3 the payroll has no voucher in either, after in the CSV alone. ``CheckError`` if
    more than one row in twenty is not found.
    """
    office: list[str] = ["organization", "program", "object_class", "amount_usd"]
    charge: list[str] = [*office, "service_start_date", "service_end_date"]
    complete = Built(
        located(
            built.transactions,
            printed.transactions,
            [*charge, "voucher_no", "payee_name", "description"],
            [*charge, "payee_name", "description"],
            [*charge, "voucher_no"],
            [*office, "voucher_no", "payee_name"],
        ).with_columns(
            repair=pl.concat_str(
                built.transactions["repair"], "repair", separator=", ", ignore_nulls=True
            ).replace("", None)
        ),
        located(built.totals, printed.totals, ["file_kind", "total_of", *office, "ytd_amount_usd"]),
        located(built.summary, printed.summary, [*office, "ytd_amount_usd"]),
        built.offices,
    )
    every: list[pl.DataFrame] = [complete.transactions, complete.totals, complete.summary]
    rows: int = sum(frame.height for frame in every)
    missing: int = sum(frame["page_no"].null_count() for frame in every)
    if printed.transactions.height and missing * TOLERATED > rows:
        raise CheckError(
            "rows_in_book", f"{quarter}: {missing} of {rows} rows of the CSVs are not in the book"
        )
    return complete, rows - missing


def with_members(
    con: duckdb.DuckDBPyConnection, offices: pl.DataFrame, version: int
) -> pl.DataFrame:
    """``offices`` with the ID of each Member whose office one is, of every quarter at once.

    A Member's office of a budget year can still be paid from long after: the year says who it was.
    """
    row: pl.Expr = pl.format("{} {}", "quarter", "organization")
    names_of: pl.Expr = pl.col("member_name").str.replace(SUFFIX, "")
    ids: pl.DataFrame = bioguide_ids(
        con,
        OFFICES.name,
        offices.filter(pl.col("member_name").is_not_null()).select(
            key=row,
            last_name=names_of.str.extract(r"(\S+)$"),
            first_names=names_of.str.extract(r"^(.*) \S+$"),
            chamber=pl.lit("house"),
            state_code=pl.col("coded_district").str.head(2),
            day=pl.date("budget_year", 1, 3),
            least=1,
        ),
        version=version,
        before=364,
        after=STAFF_STAY,
    )
    return (
        offices.drop("bioguide_id")
        .join(ids, left_on=row, right_on="key", how="left", maintain_order="left")
        .select(OFFICES.schema.names())
    )


def build(con: duckdb.DuckDBPyConnection) -> dict[str, int]:
    """Read the books not read yet, then replace every quarter landed; the rows, by table."""
    written: dict[str, int] = write_documents(con, "house.disbursements", workers=2)
    version: int = snapshot(con)
    listed: pl.DataFrame = build_files(
        read(con, RAW_FILES, columns=RAW_FILES.schema.names(), version=version).collect()
    )
    unique_key(FILES.name, FILES.key, listed.lazy())
    names: dict[str, str] = dict(listed.select("url", "file_name").iter_rows())
    documents: pl.DataFrame = (
        read(
            con,
            documents_table("house.disbursements"),
            columns=["document_id", "url", *LINEAGE],
            version=version,
        )
        .collect()
        .with_columns(pl.col("url").map_elements(_file_name, _TEXT).alias("landed_as"))
        # the House can move a book without changing it: it keeps the URL it landed from
        .join(listed.select("document_id", "file_name"), on="document_id", how="left")
        .with_columns(pl.coalesce("file_name", "landed_as").alias("file_name"))
    )
    files: dict[tuple[str, str], str] = {}
    pages = pages_table("house.disbursements")
    for kind, raw in (("detail", RAW_DETAIL), ("summary", RAW_SUMMARY)):
        landings = read(con, raw, columns=["quarter", "url"], version=version).unique().collect()
        files |= {(quarter, kind): url for quarter, url in landings.iter_rows()}
    if unlisted := sorted(set(files.values()) - set(names)):
        raise CheckError(
            "files_listed",
            f"{RAW_FILES.name} does not list {unlisted}: a scrape stopped between the two, "
            "finish it with --resume",
        )
    written[FILES.name] = replace(con, FILES, listed)
    of: pl.Expr = pl.col("document_id").str.slice(0, 6)
    by_quarter: list[pl.DataFrame] = []
    for quarter in sorted({q for q, _ in files} | set(documents.select(of).to_series())):
        document_id: str = f"{quarter}/single_volume"
        book: pl.DataFrame = (
            read(
                con,
                pages,
                columns=pages.schema.names(),
                where=f"document_id = '{document_id}'",
                version=version,
            )
            .sort("page_no")
            .collect()
        )
        if book.is_empty() and (quarter, "detail") not in files:
            logger.warning(f"{quarter}: neither its CSVs nor its book has landed")
            continue
        built, parse = from_book(
            quarter,
            document_id,
            documents.filter(pl.col("document_id") == document_id),
            book,
        )
        if (quarter, "detail") in files:
            sent: Built = from_csvs(
                con,
                quarter,
                document_id,
                (names[files[quarter, "detail"]], names[files[quarter, "summary"]]),
                version,
            )
            built, found = with_book(quarter, sent, built)
            rows: int = sum(frame.height for frame in built[:3])
            parse = parse.with_columns(
                csv_row_count=pl.lit(rows, pl.Int32()), csv_rows_located=pl.lit(found, pl.Int32())
            )
            if found < rows:
                logger.warning(f"{quarter}: {rows - found} of {rows:,} rows are not in the book")
        check(quarter, built)
        offices: pl.DataFrame = built.offices
        by_quarter.append(offices)
        volumes: pl.DataFrame = documents.filter(
            of == quarter, pl.col("document_id") != document_id
        ).select(
            pl.lit(quarter).alias(c)
            if c == "quarter"
            else pl.lit("part_of_book").alias(c)
            if c == "parse_status"
            else pl.lit([], pl.List(_TEXT)).alias(c)
            if c in ("unreconciled", "unread_lines")
            else pl.col(c)
            if c in documents.columns
            else pl.lit(None, pl.Int32()).alias(c)
            for c in PARSES.schema.names()
        )
        on_pages: pl.DataFrame = build_office_pages(book, offices)
        missing = offices.join(on_pages, on="organization", how="anti")["organization"].to_list()
        if book.is_empty():
            logger.warning(f"{quarter}: its book has not landed, so its offices have no pages")
        elif len(missing) * TOLERATED > offices.height:
            raise CheckError(
                "offices_in_book",
                f"{quarter}: {len(missing)} of {offices.height} offices have no heading in "
                f"{document_id}: {missing[:5]}",
            )
        elif missing:
            logger.warning(f"{quarter}: not in the book: {missing}")
        staged: list[tuple[Declared, pl.DataFrame]] = [
            *zip((TRANSACTIONS, TOTALS, SUMMARY), built[:3], strict=True),
            (PARSES, pl.concat([parse, volumes])),
            (OFFICE_PAGES, on_pages),
        ]
        # only the tables of the book, where it has not landed, have no rows
        replace_together(con, staged, where=f"quarter = '{quarter}'", may_be_empty=book.is_empty())
        for target, frame in staged:
            written[target.name] = written.get(target.name, 0) + frame.height
        logger.info(
            f"{quarter}: {built.transactions.height:,} transactions, {offices.height:,} offices"
        )
    every: pl.DataFrame = with_members(con, pl.concat(by_quarter), version)
    written[OFFICES.name] = replace(con, OFFICES, every)
    return written | build_tables(con, every)
