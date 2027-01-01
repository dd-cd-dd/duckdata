"""``lake.data.house.disbursements``: what the House spends, by payment, by office and by page.

``build`` reads the books first (``documents`` and ``pages``, only those not read yet), then, at one
lake snapshot, each quarter's two CSVs. A quarter's ``transactions``, ``totals``, ``summary``,
``offices`` and ``office_pages`` are checked against the totals the House prints among the rows and
replaced together, so a quarter that is refused keeps what it had. The columns:
``incubator/V59__data_house_disbursements.sql``; the rules:
``docs/knowledge-base/house/disbursements/clean_tables.md``.
"""

from itertools import pairwise
from typing import Annotated, Final, NamedTuple, TypedDict
from urllib.parse import unquote

import duckdb
import narwhals as nw
import polars as pl
from loguru import logger

from dd_clean._documents import pages_table, write_documents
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
    card_merchant: nw.String
    vendor_id: nw.String
    service_start_date: nw.Date
    service_end_date: nw.Date
    amount_usd: nw.Decimal
    repair: nw.String
    file_name: nw.String
    document_id: nw.String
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
    program: nw.String
    object_class: nw.String
    amount_usd: nw.Decimal
    ytd_amount_usd: nw.Decimal
    file_name: nw.String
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
    program: nw.String
    object_class: nw.String
    amount_usd: nw.Decimal
    ytd_amount_usd: nw.Decimal
    file_name: nw.String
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
FILES: Final = Table[LakeFrame, FilesRows](
    table("data", "house.disbursements", "files"),
    columns(Files, last_modified_at=nw.Datetime("us", "UTC")),
    ("quarter", "kind"),
)


class Built(NamedTuple):
    """The rows of one quarter's two CSVs."""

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
NO_PERSON: Final = r"\b(?:DIST(?:RICT)? OF|CAUCUS|COALITION|STUDY COMMITTEE|ACTIONS TEAM|ENERGY &)"
"""What follows ``HON.`` where the office is a vacant seat or, in 2022 Q4, a caucus."""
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
    """``_text`` with single spaces: the source has one for each comma it drops."""
    return _text(column).str.replace_all(r"\s+", " ")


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

    payee: pl.Expr = _text("vendor_name")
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
            card_merchant=payee.str.extract(r"^(?:CITI PCARD|CITIBANK) ?-\s*(\S.*)$"),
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


def build_summary(summary: pl.DataFrame, offices: pl.DataFrame, file_name: str) -> pl.DataFrame:
    """A row per line of ``summary``, a quarter's file, that is no total.

    The file has no budget year code: ``offices``, the quarter's ``transactions``, tell the type of
    those the two share.
    """
    types: pl.LazyFrame = offices.lazy().select("organization", told="budget_year_type").unique()
    return (
        summary.lazy()
        .filter(~pl.col("description").str.contains("TOTALS:", literal=True))
        .with_columns(
            *_office("", file_name),
            program=_label("program"),
            object_class=_label("description"),
            amount_usd=_usd("qtd_amount"),
            ytd_amount_usd=_usd("ytd_amount"),
        )
        .join(types, on="organization", how="left")
        .with_columns(budget_year_type=pl.coalesce("told", _year_type(pl.lit(None, pl.String()))))
        .select(SUMMARY.schema.names())
        .sort("line_no")
        .collect()
    )


def build_totals(
    detail: pl.DataFrame, summary: pl.DataFrame, file_names: tuple[str, str]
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
        .with_columns(*_office("", ""))
        .with_columns(
            file_name=pl.col("file"),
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

    def plain(name: pl.Expr) -> pl.Expr:
        return name.str.to_uppercase().str.replace_all(r"\bHON\.|[^A-Z0-9]", "")

    line: pl.Expr = pl.col("line").str.strip_chars()
    office: pl.Expr = plain(pl.col("organization").replace(IN_BOOK))
    return (
        pages.lazy()
        .sort("page_no")
        .with_columns(line=pl.col("page_text").str.split("\n"))
        .drop("page_text")
        .explode("line")
        .with_columns(
            heading=pl.when(line.str.contains(r"^(?:FISCAL YEAR )?\d{4} [A-Z]")).then(
                plain(line.str.replace(r"\s*\p{Pd}+\s*Con\.?$", ""))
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
            file_name=pl.Series([unquote(u).rpartition("/")[2] for u in files["url"]], dtype=_TEXT),
            last_modified_at=pl.col("last_modified"),
        )
        .select(FILES.schema.names())
        .sort("listing_no")
    )


def check(quarter: str, built: Built, raw_rows: tuple[int, int]) -> None:
    """``CheckError`` naming the first broken invariant of a quarter.

    ``raw_rows`` are those of its detail and summary files. The House's own sums differ between the
    two for a few offices: those are logged.
    """
    transactions, totals, summary, offices = built
    rows_built: tuple[int, int] = (
        transactions.height + totals.filter(pl.col("file_kind") == "detail").height,
        summary.height + totals.filter(pl.col("file_kind") == "summary").height,
    )
    if rows_built != raw_rows:
        raise CheckError("rows_reconcile", f"{quarter}: {raw_rows} rows in raw, {rows_built} built")
    for target, rows in ((TRANSACTIONS, transactions), (TOTALS, totals), (SUMMARY, summary)):
        unique_key(target.name, target.key, rows.lazy())
    refuse(
        TOTALS.name,
        "total_known",
        f"{quarter}: a total is of the object class or program of its row, or of the office.",
        totals.lazy().filter(pl.col("total_of").str.starts_with("? ")),
    )
    for kind, rows in (("detail", transactions), ("summary", summary)):
        for total_of, by in (
            ("office", ["organization"]),
            ("program", ["organization", "program"]),
            ("object_class", ["organization", "program", "object_class"]),
        ):
            if (kind, total_of) == ("summary", "object_class"):  # its lines are those
                continue
            printed: pl.LazyFrame = (
                totals.lazy()
                .filter((pl.col("file_kind") == kind) & (pl.col("total_of") == total_of))
                .group_by(by)
                .agg(printed=pl.col("amount_usd").sum())
            )
            refuse(
                TOTALS.name,
                "totals_reconcile",
                f"{quarter}: the rows of the {kind} file add up to each {total_of} total in it.",
                rows.lazy()
                .group_by(by)
                .agg(added=pl.col("amount_usd").sum())
                .join(printed, on=by, how="full", coalesce=True)
                .filter(pl.col("added").ne_missing(pl.col("printed"))),
            )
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
        logger.warning(f"{quarter} {name}: {amount} in the detail file, {summed} in the summary")


def build(con: duckdb.DuckDBPyConnection) -> dict[str, int]:
    """Read the books not read yet, then replace every quarter landed; the rows, by table."""
    written: dict[str, int] = write_documents(con, "house.disbursements", workers=2)
    version: int = snapshot(con)
    listed: pl.DataFrame = build_files(
        read(con, RAW_FILES, columns=RAW_FILES.schema.names(), version=version).collect()
    )
    unique_key(FILES.name, FILES.key, listed.lazy())
    names: dict[str, str] = dict(listed.select("url", "file_name").iter_rows())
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
    for quarter in sorted({quarter for quarter, _ in files}):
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
        file_names = (names[files[quarter, "detail"]], names[files[quarter, "summary"]])
        document_id: str = f"{quarter}/single_volume"
        transactions: pl.DataFrame = build_transactions(mended(detail), document_id, file_names[0])
        lines: pl.DataFrame = build_summary(summary, transactions, file_names[1])
        offices: pl.DataFrame = build_offices(transactions, lines)
        built = Built(transactions, build_totals(detail, summary, file_names), lines, offices)
        check(quarter, built, (detail.height, summary.height))
        book: pl.DataFrame = read(
            con,
            pages,
            columns=pages.schema.names(),
            where=f"document_id = '{document_id}'",
            version=version,
        ).collect()
        found: pl.DataFrame = build_office_pages(book, offices)
        staged: list[tuple[Declared, pl.DataFrame]] = [
            *zip((TRANSACTIONS, TOTALS, SUMMARY, OFFICES), built, strict=True)
        ]
        if book.is_empty():
            logger.warning(f"{quarter}: its book has not landed, so its offices have no pages")
        else:
            staged.append((OFFICE_PAGES, found))
            missing = offices.join(found, on="organization", how="anti")["organization"].to_list()
            if len(missing) * TOLERATED > offices.height:
                raise CheckError(
                    "offices_in_book",
                    f"{quarter}: {len(missing)} of {offices.height} offices have no heading in "
                    f"{document_id}: {missing[:5]}",
                )
            if missing:
                logger.warning(f"{quarter}: not in the book: {missing}")
        replace_together(con, staged, where=f"quarter = '{quarter}'")
        for target, rows in staged:
            written[target.name] = written.get(target.name, 0) + rows.height
        logger.info(f"{quarter}: {transactions.height:,} transactions, {offices.height:,} offices")
    return written
