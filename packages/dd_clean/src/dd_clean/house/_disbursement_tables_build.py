"""The tables only the books of ``lake.data.house.disbursements`` have, built from their text.

``build_tables`` reads every book with ``_disbursement_tables`` and replaces eight tables together:
``accountability``, ``appropriations``, ``general_fund_receipts``, ``allowances``,
``mass_communications``, ``excluded_payees`` and ``employee_index``, and ``table_parses``, which
says of each table of each PDF how it was read and checked. The columns:
``incubator/V61__data_house_disbursements_tables.sql``; the rules:
``docs/knowledge-base/house/disbursements/clean_tables.md``.
"""

import re
import unicodedata
from collections import Counter
from collections.abc import Collection, Iterator, Sequence
from decimal import Decimal
from typing import Annotated, Final, Literal, NamedTuple, TypedDict

import duckdb
import narwhals as nw
import polars as pl
from loguru import logger

from dd_clean._bioguide import STAFF_STAY, bioguide_ids
from dd_clean._documents import ParseStatus, documents_table, pages_table
from dd_clean._lake import Declared, LakeFrame, Table, columns
from dd_clean._polars import CheckError, read, replace_together, snapshot, unique_key
from dd_clean.house._disbursement_books import HEAD
from dd_clean.house._disbursement_tables import (
    Accountability,
    Allowance,
    Appropriation,
    Citation,
    Excluded,
    Found,
    Mailing,
    Page,
    Receipt,
    read_accountability,
    read_allowances,
    read_appropriations,
    read_excluded,
    read_index,
    read_mailings,
    read_receipts,
)
from duckdata import LINEAGE
from duckdata.registry import table


class AccountabilityColumns(TypedDict, closed=True):
    """The columns of ``lake.data.house.disbursements.accountability``."""

    quarter: nw.String
    period_quarter: nw.String
    period_start: nw.Date
    period_end: nw.Date
    is_current: nw.Boolean
    opening_balance_usd: nw.Decimal
    appropriations_usd: nw.Decimal
    receipts_usd: nw.Decimal
    available_usd: nw.Decimal
    disbursements_usd: nw.Decimal
    architect_usd: nw.Decimal
    lapsed_usd: nw.Decimal
    deposited_usd: nw.Decimal
    total_disbursed_usd: nw.Decimal
    closing_balance_usd: nw.Decimal
    document_id: nw.String
    page_no: nw.Int32
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class AppropriationsColumns(TypedDict, closed=True):
    """The columns of ``lake.data.house.disbursements.appropriations``."""

    quarter: nw.String
    period_quarter: nw.String
    line_no: nw.Int32
    is_current: nw.Boolean
    appropriation: nw.String
    available_years: nw.String
    opening_balance_usd: nw.Decimal
    transfers_usd: nw.Decimal
    net_disbursements_usd: nw.Decimal
    closing_balance_usd: nw.Decimal
    document_id: nw.String
    page_no: nw.Int32
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class ReceiptsColumns(TypedDict, closed=True):
    """The columns of ``lake.data.house.disbursements.general_fund_receipts``."""

    quarter: nw.String
    period_quarter: nw.String
    line_no: nw.Int32
    is_current: nw.Boolean
    kind: nw.String
    member_name: nw.String
    amount_usd: nw.Decimal
    document_id: nw.String
    page_no: nw.Int32
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class AllowancesColumns(TypedDict, closed=True):
    """The columns of ``lake.data.house.disbursements.allowances``."""

    quarter: nw.String
    line_no: nw.Int32
    period_quarter: nw.String
    is_current: nw.Boolean
    allowance_year: nw.Int32
    member_name: nw.String
    bioguide_id: nw.String
    state: nw.String
    district: nw.String
    amount_usd: nw.Decimal
    organization: nw.String
    document_id: nw.String
    page_no: nw.Int32
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class MailColumns(TypedDict, closed=True):
    """The columns of ``lake.data.house.disbursements.mass_communications``."""

    quarter: nw.String
    period_quarter: nw.String
    period_start: nw.Date
    period_end: nw.Date
    line_no: nw.Int32
    is_current: nw.Boolean
    kind: nw.String
    member_name: nw.String
    state: nw.String
    district: nw.String
    pieces: nw.Int64
    pieces_per_address: nw.Decimal
    cost_usd: nw.Decimal
    cost_per_address_usd: nw.Decimal
    document_id: nw.String
    page_no: nw.Int32
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class ExcludedColumns(TypedDict, closed=True):
    """The columns of ``lake.data.house.disbursements.excluded_payees``."""

    quarter: nw.String
    line_no: nw.Int32
    period_quarter: nw.String
    payee_name: nw.String
    document_id: nw.String
    page_no: nw.Int32
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class IndexColumns(TypedDict, closed=True):
    """The columns of ``lake.data.house.disbursements.employee_index``."""

    quarter: nw.String
    line_no: nw.Int32
    entry_no: nw.Int32
    employee_name: nw.String
    cited_printed_page: nw.Int32
    cited_page_no: nw.Int32
    document_id: nw.String
    page_no: nw.Int32
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class TableParsesColumns(TypedDict, closed=True):
    """The columns of ``lake.data.house.disbursements.table_parses``."""

    document_id: nw.String
    quarter: nw.String
    table_name: nw.String
    parse_status: nw.String
    first_page: nw.Int32
    last_page: nw.Int32
    row_count: nw.Int32
    checks_made: nw.Int32
    checks_passed: nw.Int32
    failed_checks: nw.List
    unread_lines: nw.List
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


type AccountabilityRows = Annotated[pl.DataFrame, AccountabilityColumns]
type AppropriationsRows = Annotated[pl.DataFrame, AppropriationsColumns]
type ReceiptsRows = Annotated[pl.DataFrame, ReceiptsColumns]
type AllowancesRows = Annotated[pl.DataFrame, AllowancesColumns]
type MailRows = Annotated[pl.DataFrame, MailColumns]
type ExcludedRows = Annotated[pl.DataFrame, ExcludedColumns]
type IndexRows = Annotated[pl.DataFrame, IndexColumns]
type TableParsesRows = Annotated[pl.DataFrame, TableParsesColumns]
type Row = Accountability | Appropriation | Receipt | Allowance | Mailing | Excluded | Citation
type Name = Literal[
    "accountability",
    "appropriations",
    "general_fund_receipts",
    "allowances",
    "mass_communications",
    "excluded_payees",
    "employee_index",
]

_USD: Final = nw.Decimal(18, 2)
_AVERAGE: Final = nw.Decimal(18, 4)
ACCOUNTABILITY: Final = Table[LakeFrame, AccountabilityRows](
    table("data", "house.disbursements", "accountability"),
    columns(
        AccountabilityColumns,
        **dict.fromkeys(
            (c for c in AccountabilityColumns.__annotations__ if c.endswith("_usd")), _USD
        ),
    ),
    ("document_id", "period_quarter"),
)
APPROPRIATIONS: Final = Table[LakeFrame, AppropriationsRows](
    table("data", "house.disbursements", "appropriations"),
    columns(
        AppropriationsColumns,
        **dict.fromkeys(
            (c for c in AppropriationsColumns.__annotations__ if c.endswith("_usd")), _USD
        ),
    ),
    ("document_id", "line_no"),
)
GENERAL_FUND_RECEIPTS: Final = Table[LakeFrame, ReceiptsRows](
    table("data", "house.disbursements", "general_fund_receipts"),
    columns(ReceiptsColumns, amount_usd=_USD),
    ("document_id", "line_no"),
)
ALLOWANCES: Final = Table[LakeFrame, AllowancesRows](
    table("data", "house.disbursements", "allowances"),
    columns(AllowancesColumns, amount_usd=_USD),
    ("document_id", "line_no"),
)
MASS_COMMUNICATIONS: Final = Table[LakeFrame, MailRows](
    table("data", "house.disbursements", "mass_communications"),
    columns(MailColumns, pieces_per_address=_AVERAGE, cost_usd=_USD, cost_per_address_usd=_AVERAGE),
    ("document_id", "line_no"),
)
EXCLUDED_PAYEES: Final = Table[LakeFrame, ExcludedRows](
    table("data", "house.disbursements", "excluded_payees"),
    columns(ExcludedColumns),
    ("document_id", "line_no"),
)
EMPLOYEE_INDEX: Final = Table[LakeFrame, IndexRows](
    table("data", "house.disbursements", "employee_index"),
    columns(IndexColumns),
    ("document_id", "line_no"),
)
TABLE_PARSES: Final = Table[LakeFrame, TableParsesRows](
    table("data", "house.disbursements", "table_parses"),
    columns(
        TableParsesColumns,
        failed_checks=nw.List(nw.String()),
        unread_lines=nw.List(nw.String()),
    ),
    ("document_id", "table_name"),
)
TABLES: Final[dict[Name, Declared]] = {
    "accountability": ACCOUNTABILITY,
    "appropriations": APPROPRIATIONS,
    "general_fund_receipts": GENERAL_FUND_RECEIPTS,
    "allowances": ALLOWANCES,
    "mass_communications": MASS_COMMUNICATIONS,
    "excluded_payees": EXCLUDED_PAYEES,
    "employee_index": EMPLOYEE_INDEX,
}

TOLERATED: Final = 20
"""How many lines or checks of a table may fail, and at least one in how many then must not."""
SEATS: Final = 441
"""The districts, and the six seats of delegates and the Resident Commissioner, since 2009."""
SEATS_NEEDED: Final = 430
"""Of them: the House has left out up to four."""
BACK: Final = re.compile(
    r"Summary Tabulation of Mass|Listing of Excluded Information|^ *NAME PAGE NAME PAGE"
    r"|^ *\d{4} Members.? Representational Allowance",
    re.MULTILINE,
)
"""On a page after the offices that has a table, not on the contents before them."""
INTERNS: Final = "Intern Allowance"
SUFFIXES: Final = frozenset({"JR", "SR", "II", "III", "IV", "MD"})


class Checked(NamedTuple):
    """How often the rows of a table were compared with what the book prints of them."""

    made: int
    failed: list[str]
    tolerated: int
    """How many may fail, as misprints of the House: of more the reader has to be wrong."""


def _words(name: str) -> list[str]:
    """The words of a person's name in plain capitals: ``Velázquez, Nydia M.``."""
    plain: str = "".join(
        c for c in unicodedata.normalize("NFD", name) if not unicodedata.combining(c)
    )
    return re.sub(
        r"[^A-Z0-9 ]", " ", re.sub(r"['\N{RIGHT SINGLE QUOTATION MARK}]", "", plain.upper())
    ).split()


def same_person(names: Collection[str], others: Collection[str]) -> dict[str, str]:
    """The one of ``others`` that each of ``names``, set as ``Bishop, Sanford D. Jr.``, is.

    That is the one with the same words in any order, or else the one left that has the whole last
    name and the first given one (``Matsui, Doris O.`` is ``DORIS MATSUI``). Left out is a name
    given twice, one for which there is none or more than one, and two that find the same.
    """
    once: list[str] = [name for name, times in Counter(names).items() if times == 1]
    same: dict[str, list[str]] = {}
    for other in others:
        same.setdefault(" ".join(sorted(_words(other))), []).append(other)
    found: dict[str, str] = {
        name: alike[0]
        for name in once
        if len(alike := same.get(" ".join(sorted(_words(name))), [])) == 1
    }
    left: list[tuple[str, set[str]]] = [
        (other, {*_words(other)}) for other in others if other not in {*found.values()}
    ]
    loosely: dict[str, list[str]] = {}
    for name in once:
        last, _, given = name.partition(",")
        first: list[str] = [word for word in _words(given) if word not in SUFFIXES][:1]
        needed: set[str] = {*_words(last), *first} - SUFFIXES
        alike = [other for other, words in left if needed <= words]
        if name not in found and first and len(alike) == 1:
            loosely.setdefault(alike[0], []).append(name)
    return found | {names[0]: other for other, names in loosely.items() if len(names) == 1}


def read_tables(pages: list[Page]) -> Iterator[tuple[Name, Found[Row], Checked]]:
    """Each table of a book with its rows, checked against what else the book prints.

    There are totals only in the statements. The rest is held against itself: an allowance for
    every seat, as many Members in the table of mail as in that of other messages, two averages
    per address that mean as many addresses, and each name of the index on the page it gives.
    """
    first: int = next((n for n, text in pages if HEAD in text), 0)
    back: int = next((n for n, text in pages if n > first and BACK.search(text)), 1 << 31)
    front: list[Page] = [page for page in pages if page[0] < (first or back)]
    accounts, summary = read_accountability(front), read_appropriations(front)
    receipts = read_receipts(front)
    zero = Decimal()
    added: dict[Name, list[tuple[str, Decimal, Decimal]]] = {
        "accountability": [],
        "appropriations": [],
        "general_fund_receipts": [],
    }
    for of in accounts.rows:
        added["accountability"] += [
            (
                "Total funds available",
                of.available_usd,
                of.opening_balance_usd + of.appropriations_usd + of.receipts_usd,
            ),
            (
                "Total funds disbursed",
                of.total_disbursed_usd,
                of.disbursements_usd
                + (of.architect_usd or zero)
                + (of.lapsed_usd or zero)
                + of.deposited_usd,
            ),
            (
                "Unexpended balance at the end",
                of.closing_balance_usd,
                of.available_usd - of.total_disbursed_usd,
            ),
        ]
        given = [row for row in receipts.rows if row.period_start == of.period_start]
        if given:
            received: Decimal = sum((row.amount_usd for row in given[:-1]), zero)
            added["general_fund_receipts"] += [
                ("Total general fund receipts", given[-1].amount_usd, received),
                ("Receipts of the Statement of Accountability", of.receipts_usd, received),
            ]
        each = [row for row in summary.rows if row.period_start == of.period_start]
        added["appropriations"] += [
            (
                f"{row.appropriation} {row.available_years}".strip(),
                row.closing_balance_usd,
                row.opening_balance_usd
                + (row.transfers_usd or zero)
                - (row.net_disbursements_usd or zero),
            )
            for row in each
        ]
        for total in each[-1:]:
            added["accountability"] += [
                ("Balance at the start", of.opening_balance_usd, total.opening_balance_usd),
                ("Balance at the end", of.closing_balance_usd, total.closing_balance_usd),
            ]
            added["appropriations"] += [
                (
                    "Total at the start",
                    total.opening_balance_usd,
                    sum((row.opening_balance_usd for row in each[:-1]), zero),
                ),
                (
                    "Total transfers",
                    total.transfers_usd or zero,
                    sum((row.transfers_usd or zero for row in each[:-1]), zero),
                ),
                (
                    "Total net disbursements",
                    total.net_disbursements_usd or zero,
                    sum((row.net_disbursements_usd or zero for row in each[:-1]), zero),
                ),
                (
                    "Total at the end",
                    total.closing_balance_usd,
                    sum((row.closing_balance_usd for row in each[:-1]), zero),
                ),
            ]
    sums: dict[Name, Checked] = {
        name: Checked(
            len(pairs),
            [
                f"{what}: {printed} printed, {total} added up"
                for what, printed, total in pairs
                if printed != total
            ],
            len(pairs) // (5 if name == "appropriations" else 2),
        )
        for name, pairs in added.items()
    }
    yield "accountability", accounts, sums["accountability"]
    yield "appropriations", summary, sums["appropriations"]
    yield "general_fund_receipts", receipts, sums["general_fund_receipts"]

    rest: list[Page] = [page for page in pages if page[0] >= back]
    allowances = read_allowances(rest)
    seats: int = len(
        {
            (row.state, row.district)
            for row in allowances.rows
            if not row.amends and row.district.isdigit()
        }
    )
    yield (
        "allowances",
        allowances,
        Checked(
            int(seats > 0),
            [f"{seats} of {SEATS} seats"] if allowances.rows and seats != SEATS else [],
            int(seats >= SEATS_NEEDED),
        ),
    )

    mail = read_mailings(rest)
    last_period = max((row.period_start for row in mail.rows), default=None)
    newest: Counter[str] = Counter(row.kind for row in mail.rows if row.period_start == last_period)
    compared = [
        row
        for row in mail.rows
        if row.pieces and row.cost_usd and row.pieces_per_address and row.cost_per_address_usd
    ]
    last = Decimal("0.0001")  # most books round an average, some cut it off
    unlike: list[str] = [
        f"{row.kind} from {row.period_start}, {row.member_name}: {row.pieces} at "
        f"{row.pieces_per_address} an address, ${row.cost_usd} at ${row.cost_per_address_usd}"
        for row in compared
        if (pieces := row.pieces)
        and (cost := row.cost_usd)
        and (
            pieces * (row.cost_per_address_usd - last) > cost * (row.pieces_per_address + last)
            or cost * (row.pieces_per_address - last) > pieces * (row.cost_per_address_usd + last)
        )
    ]
    if newest["mailings"] != newest["communications"]:
        unlike.append(
            f"{newest['mailings']} Members in mailings, {newest['communications']} in "
            "communications"
        )
    made: int = len(compared) + bool(newest["mailings"])
    yield "mass_communications", mail, Checked(made, unlike, max(TOLERATED, made // TOLERATED))

    yield "excluded_payees", read_excluded(rest), Checked(0, [], 0)

    index = read_index(rest)
    numbers: set[int] = {row.cited_printed_page for row in index.rows}
    cited: dict[int, str] = {
        n - first + 1: f" {' '.join(_words(text))} "
        for n, text in pages
        if n - first + 1 in numbers
    }
    yield (
        "employee_index",
        index,
        Checked(
            len(index.rows),
            [
                f"{row.employee_name}: not on page {row.cited_printed_page}"
                for row in index.rows
                if f" {' '.join(_words(row.employee_name))} "
                not in cited.get(row.cited_printed_page, "")
            ],
            max(TOLERATED, len(index.rows) // TOLERATED),
        ),
    )


def build_rows(
    name: Name,
    rows: Sequence[Row],
    landed_as: pl.DataFrame,
    *,
    first: int,
    offices: pl.DataFrame,
    allowances: pl.DataFrame,
) -> pl.DataFrame:
    """The ``rows`` a document has of table ``name`` in its columns, ``is_current`` still null.

    ``landed_as`` is the id and lineage of the document and ``first`` its page printed 1.
    ``offices`` are those of its quarter, to name the office of an allowance, and ``allowances``
    those of every book so far, to tell the seat in a quarter of who sent mail in it.
    """
    schema: pl.Schema = TABLES[name].schema.to_polars()
    fields: tuple[str, ...] = rows[0]._fields
    member: dict[str, pl.DataType] = {"member_name": pl.String()}
    frame: pl.DataFrame = pl.DataFrame(
        rows,
        pl.Schema({c: schema.get(c, pl.String() if c == "amends" else pl.Date()) for c in fields}),
        orient="row",
    ).with_columns(
        pl.col(c).replace("", None) for c in ("available_years", "member_name") if c in fields
    )
    match name:
        case "appropriations":  # its total is checked, and its balances are in accountability
            fund: pl.Expr = pl.col("appropriation")
            above: pl.Expr = pl.when(fund != INTERNS).then(fund).forward_fill().over("period_start")
            frame = frame.filter(fund != "Total").with_columns(
                # two are called so: it is told whose as the House does in "Intern Allowance-SCSS"
                pl.when(fund == INTERNS).then(pl.format("{}-{}", fund, above)).otherwise(fund)
            )
        case "general_fund_receipts":
            frame = frame.filter(pl.col("kind") != "total")
        case "allowances":
            by: list[str] = ["allowance_year", "amends"]
            tables: list[pl.DataFrame] = []
            for of_year in frame.partition_by(by, maintain_order=True):
                named: dict[str, str] = dict(
                    offices.join(
                        of_year, left_on="budget_year", right_on="allowance_year", how="semi"
                    )
                    .select(pl.col("office_name").str.replace(r"^HON\. ?", ""), "organization")
                    .unique("office_name", keep="none")
                    .iter_rows()
                )
                found = same_person(of_year["member_name"].to_list(), named)
                who = [(one, named[other]) for one, other in found.items()]
                tables.append(
                    of_year.join(
                        pl.DataFrame(who, member | {"organization": pl.String()}, orient="row"),
                        on="member_name",
                        how="left",
                        maintain_order="left",
                    )
                )
            frame = pl.concat(tables)
        case "mass_communications":
            sent: list[pl.DataFrame] = []
            for of_quarter in frame.partition_by("period_start", maintain_order=True):
                day = of_quarter["period_start"].item(0)
                own: pl.DataFrame = allowances.filter(
                    pl.col("quarter") == f"{day.year}Q{(day.month + 2) // 3}",
                    pl.col("quarter") == pl.col("period_quarter"),
                )
                found = same_person({*of_quarter["member_name"]}, own["member_name"].to_list())
                sent.append(
                    of_quarter.join(
                        pl.DataFrame(
                            [*found.items()], member | {"allowed": pl.String()}, orient="row"
                        ),
                        on="member_name",
                        how="left",
                        maintain_order="left",
                    ).join(
                        own.select("state", "district", allowed="member_name"),
                        on="allowed",
                        how="left",
                        maintain_order="left",
                    )
                )
            frame = pl.concat(sent)
        case "employee_index":
            frame = frame.with_columns(cited_page_no=pl.col("cited_printed_page") + first - 1)
        case "accountability" | "excluded_payees":
            pass
    start: pl.Expr = pl.col("period_start")
    quarter: pl.Expr = pl.col("document_id").str.slice(0, 6)
    return (
        frame.join(landed_as, how="cross", maintain_order="left")
        .with_columns(
            quarter=quarter,
            line_no=pl.int_range(1, pl.len() + 1, dtype=pl.Int32()),
            is_current=pl.lit(None, pl.Boolean()),
            bioguide_id=pl.lit(None, pl.String()),
            period_quarter=pl.format("{}Q{}", start.dt.year(), start.dt.quarter())
            if "period_start" in fields
            # a table amended for a whole year is taken for that of its last quarter
            else pl.col("amends")
            .replace("", None)
            .str.replace(r"^(\d{4})$", "${1}Q4")
            .fill_null(quarter)
            if "amends" in fields
            else quarter,
        )
        .select(schema.names())
    )


def build_tables(con: duckdb.DuckDBPyConnection, offices: pl.DataFrame) -> dict[str, int]:
    """Read every book, then replace the eight tables together; the rows, by table.

    ``offices`` has the ``quarter``, ``organization``, ``office_name`` and ``budget_year`` of each
    office built. The volumes of a quarter repeat its book, so of them only the statements of a
    first volume are read, where the book reprints those of another quarter (2017 Q4). A row is
    current unless a later table prints it again: a statement whole, allowances and mail by Member.
    ``CheckError`` if a book lacks a table every book has, if more than twenty lines of one are
    unread, and more than one in twenty, or if more checks fail than it ``tolerated``: fewer are
    logged and in ``table_parses``.
    """
    version: int = snapshot(con)
    texts = pages_table("house.disbursements")
    documents: pl.DataFrame = (
        read(
            con,
            documents_table("house.disbursements"),
            columns=["document_id", *LINEAGE],
            version=version,
        )
        .sort("document_id")
        .collect()
    )
    if documents.is_empty():
        logger.warning("no book has landed, so no table that only books have is built")
        return {}
    built: dict[Name, list[pl.DataFrame]] = {name: [] for name in TABLES}
    parses: list[pl.DataFrame] = []
    for document_id in documents["document_id"]:
        quarter, _, kind = document_id.partition("/")
        landed_as: pl.DataFrame = documents.filter(pl.col("document_id") == document_id)
        wanted: list[Name] = [*TABLES] if kind == "single_volume" else []
        if kind == "volume_1" and built["accountability"]:
            last: pl.DataFrame = built["accountability"][-1]
            if quarter in last["quarter"] and quarter not in last["period_quarter"]:
                wanted = ["accountability", "appropriations", "general_fund_receipts"]
        pages: list[Page] = []
        if wanted:
            pages = (
                read(
                    con,
                    texts,
                    columns=["page_no", "page_text"],
                    where=f"document_id = '{document_id}'",
                    version=version,
                )
                .sort("page_no")
                .collect()
                .rows()
            )
        first: int = next((n for n, text in pages if HEAD in text), 1)
        for name, found, (made, failed, tolerated) in read_tables(pages):
            off: list[str] = [*found.unread, *failed]
            status: ParseStatus | Literal["part_of_book", "not_printed"] = "parsed"
            if name not in wanted:
                status = "part_of_book"
            elif (
                (not found.first_page and name != "excluded_payees")
                or len(found.unread) > max(TOLERATED, len(found.rows) // TOLERATED)
                or len(failed) > tolerated
            ):
                raise CheckError(
                    "book_tables_read",
                    f"{document_id} {name}: {len(found.rows)} rows from page {found.first_page}, "
                    f"{len(found.unread)} lines unread and {len(failed)} of {made} checks failed: "
                    f"{off[:5]}",
                )
            elif not found.first_page:  # only this list has not been in every book
                status = "not_printed"
            elif off:
                status = "parsed_with_gaps" if found.unread else "checks_failed"
                for line in off[:5]:
                    logger.warning(f"{document_id} {name}: {line}")
            counts: list[int | None] = [
                found.first_page or None,
                found.last_page or None,
                *((len(found.rows), made, made - len(failed)) if name in wanted else [None] * 3),
            ]
            parses.append(
                landed_as.select(
                    "document_id",
                    *LINEAGE,
                    *(
                        pl.lit(count, pl.Int32()).alias(c)
                        for c, count in zip(
                            (
                                "first_page",
                                "last_page",
                                "row_count",
                                "checks_made",
                                "checks_passed",
                            ),
                            counts,
                            strict=True,
                        )
                    ),
                    quarter=pl.lit(quarter),
                    table_name=pl.lit(name),
                    parse_status=pl.lit(status),
                    failed_checks=pl.lit(failed, pl.List(pl.String())),
                    unread_lines=pl.lit(found.unread, pl.List(pl.String())),
                ).select(TABLE_PARSES.schema.names())
            )
            if found.rows and name in wanted:
                built[name].append(
                    build_rows(
                        name,
                        found.rows,
                        landed_as,
                        first=first,
                        offices=offices.filter(pl.col("quarter") == quarter),
                        allowances=pl.concat(
                            [ALLOWANCES.schema.to_polars().to_frame(), *built["allowances"]]
                        ),
                    )
                )
    staged: list[tuple[Declared, pl.DataFrame]] = [(TABLE_PARSES, pl.concat(parses))]
    for name, frames in built.items():
        declared: Declared = TABLES[name]
        rows: pl.DataFrame = pl.concat([declared.schema.to_polars().to_frame(), *frames])
        if "is_current" in rows.columns:
            again: list[pl.Expr] = [pl.col("period_quarter")]
            if name in ("allowances", "mass_communications"):
                # an amendment can spell the Member otherwise
                again += [
                    pl.col("kind" if name == "mass_communications" else "allowance_year"),
                    pl.when(pl.col("state").is_null())
                    .then("member_name")
                    .otherwise(
                        pl.concat_str(
                            "state",
                            "district",
                            pl.col("member_name").str.to_uppercase().str.extract(r"^(\w+)"),
                        )
                    ),
                ]
            rows = rows.with_columns(
                is_current=pl.col("quarter") == pl.col("quarter").max().over(again)
            )
        if name == "allowances":
            # the rest are vacant seats: 18th District of Texas
            row: pl.Expr = pl.format("{} {}", "document_id", "line_no")
            ids: pl.DataFrame = bioguide_ids(
                con,
                declared.name,
                rows.filter(pl.col("member_name").str.contains(",", literal=True)).select(
                    key=row,
                    last_name=pl.col("member_name").str.extract(r"^([^,]+)"),
                    first_names=pl.col("member_name").str.extract(r", ?(.+)$"),
                    chamber=pl.lit("house"),
                    state_code="state",
                    day=pl.date("allowance_year", 1, 3),
                    least=0,
                ),
                version=version,
                before=364,
                after=STAFF_STAY,
            )
            rows = (
                rows.drop("bioguide_id")
                .join(ids, left_on=row, right_on="key", how="left", maintain_order="left")
                .select(declared.schema.names())
            )
        by: str = "period_quarter" if name == "accountability" else "line_no"
        unique_key(declared.name, ("document_id", by), rows.lazy())
        staged.append((declared, rows))
    # the list of names left out is all that a book may lack
    replace_together(con, staged, may_be_empty=True)
    return {target.name: rows.height for target, rows in staged}
