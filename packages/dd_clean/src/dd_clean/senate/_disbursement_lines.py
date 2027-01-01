"""The lines of the typeset reports: payments, each person's pay, balance sheets and mail.

``_disbursement_reader`` reads a PDF, and the tables here hold what it found, with what the report
adds up to beside what was read. They depend on the files alone and a report takes a minute, so as
the documents (``dd_clean._documents``) they are not replaced whole: a build reads the reports
landed since the last one, and all of them again when ``PARSER`` is raised. The columns:
``incubator/V92__data_senate_disbursements_lines.sql`` and ``V93``; the rules:
``docs/knowledge-base/senate/disbursements/clean_tables.md``.
"""

import hashlib
import logging
import re
from collections import defaultdict
from collections.abc import Iterator, Sequence
from concurrent.futures import Future, ProcessPoolExecutor, as_completed
from datetime import date, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Annotated, Final, Literal, NamedTuple, TypedDict

import duckdb
import narwhals as nw
import polars as pl
import pypdf
from loguru import logger

from dd_clean._lake import Declared, LakeFrame, Table, columns, landed
from dd_clean._polars import read, replace_together, snapshot
from dd_clean.senate._disbursement_pictures import typed
from dd_clean.senate._disbursement_reader import (
    SUMMED,
    Line,
    Report,
    Sheet,
    Subtotal,
    read_report,
)
from dd_clean.senate._disbursement_scans import NAME
from dd_clean.senate._typeset_pages import Face, Run, is_picture, read_page
from dd_scrape._documents import COLUMNS
from duckdata import LINEAGE
from duckdata.registry import table

NO_EXPENSE: Final = (
    "Authorization", "Supplemental", "Transfers", "Resc", "ORGANIZATION", "UNEXPENDED",
)  # fmt: skip
"""How the lines of a balance sheet begin that are no kind of expense."""
STAFF: Final = ("PERSONNEL COMP. FULL-TIME PERMANENT", "PERSONNEL COMPENSATION")
SOMETIMES: Final = (
    "OTHER PERSONNEL COMPENSATION",
    "RE-EMPLOYED ANNUITANTS",
    "WHEN ACTUALLY EMPLOYED (WAE)",
)
"""The classes of pay whose people a report names, always and in some accounts."""
NUMBERS: Final = (
    ("COMPENSATION OF MEMBERS", "0100"), ("ALLOWANCES OF THE VICE PRES", "0107"),
    ("REPRESENTATION ALLOWANCES", "0108"), ("SALARIES, OFFICERS", "0110"),
    ("NEXT OF KIN", "0115"), ("MISCELLANEOUS ITEMS", "0123"),
    ("SECRETARIES FOR THE MAJORITY", "0172"), ("BUSINESS CONTINUITY", "0175"),
    ("FELLOWSHIPS", "0176"), ("SECRETARY OF THE SENATE", "0126"),
    ("SERGEANT AT ARMS AND DOORKEEPER", "0127"), ("INQUIRIES AND INVESTIGATIONS", "0128"),
    ("NARCOTICS", "0129"), ("PERSONNEL AND OFFICE EXPENSE", "0130"), ("STATIONERY", "0140"),
    ("LEGAL COUNSEL", "0171"), ("CAPITOL GUIDE", "0174"), ("JOINT ECONOMIC", "0181"),
    ("SETTLEMENTS", "0184"), ("LEGISLATIVE COUNSEL", "0185"), ("INAUGURAL", "0186"),
    ("ACCESSIBILITY", "0190"), ("STATEMENT OF APPROPRIATIONS", "0199"),
    ("COMPUTER CENTER", "4046"), ("TH PROMOTION", "4051"), ("PUBLIC RECORDS", "4052"),
    ("GIFT SHOP", "4062"), ("PHOTOGRAPHIC", "4086"), ("RECORDING STUDIO", "4087"),
    ("PAGE RESIDENCE", "4101"), ("HAIR CARE", "4326"),
)  # fmt: skip
"""What the titles on the balance sheets have in them, which have no number, and the number of the
appropriation in the summary; the first that fits."""
INAUGURATION: Final = "0186"
PARSER: Final = 2
"""To be raised with every change of what the reader finds: a build then reads all reports again."""
type ParseStatus = Literal["exact", "differs", "failed", "not parsed", "not landed"]
"""Every line has a place and every printed sum is that of its lines; not so; the reader gave up; a
scan, which it does not read; the file is not in the lake yet."""


class ParsedDocuments(TypedDict, closed=True):
    """The columns of ``lake.data.senate.disbursements.parsed_documents``."""

    document_id: nw.String
    report_id: nw.String
    parse_status: nw.String
    status_note: nw.String
    parser_version: nw.Int32
    sha256: nw.String
    page_count: nw.Int32
    account_count: nw.Int32
    line_count: nw.Int32
    salary_count: nw.Int32
    sum_count: nw.Int32
    matched_sum_count: nw.Int32
    summary_matches: nw.Boolean
    unread_count: nw.Int32
    unread_text: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class Appropriations(TypedDict, closed=True):
    """The columns of ``lake.data.senate.disbursements.appropriations``."""

    document_id: nw.String
    line_no: nw.Int32
    page_no: nw.Int32
    appropriation_no: nw.String
    appropriation: nw.String
    funding_year: nw.String
    first_funding_year: nw.Int32
    last_funding_year: nw.Int32
    is_total: nw.Boolean
    available_usd: nw.Float64
    supplementals_usd: nw.Float64
    transfers_usd: nw.Float64
    rescissions_usd: nw.Float64
    net_expenditures_usd: nw.Float64
    receipts_usd: nw.Float64
    unexpended_usd: nw.Float64
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class Accounts(TypedDict, closed=True):
    """The columns of ``lake.data.senate.disbursements.accounts``."""

    document_id: nw.String
    account_no: nw.Int32
    page_no: nw.Int32
    period_start: nw.Date
    period_end: nw.Date
    sheet_period_end: nw.Date
    office: nw.String
    appropriation_no: nw.String
    appropriation: nw.String
    funding_year: nw.String
    first_funding_year: nw.Int32
    last_funding_year: nw.Int32
    funding_title: nw.String
    authorization_usd: nw.Float64
    supplementals_usd: nw.Float64
    transfers_usd: nw.Float64
    rescissions_usd: nw.Float64
    available_usd: nw.Float64
    net_expenditures_usd: nw.Float64
    net_expenditures_to_date_usd: nw.Float64
    unexpended_usd: nw.Float64
    line_count: nw.Int32
    salary_count: nw.Int32
    salaries_usd: nw.Float64
    sheet_adds_up: nw.Boolean
    lines_match: nw.Boolean
    sheet_matches: nw.Boolean
    salaries_match: nw.Boolean
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class AccountExpenses(TypedDict, closed=True):
    """The columns of ``lake.data.senate.disbursements.account_expenses``."""

    document_id: nw.String
    account_no: nw.Int32
    expense_no: nw.Int32
    expense_kind: nw.String
    net_expenditures_usd: nw.Float64
    net_expenditures_to_date_usd: nw.Float64
    printed_sum_usd: nw.Float64
    printed_sum_page_no: nw.Int32
    line_count: nw.Int32
    line_sum_usd: nw.Float64
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class Lines(TypedDict, closed=True):
    """The columns of ``lake.data.senate.disbursements.lines``."""

    document_id: nw.String
    line_no: nw.Int32
    page_no: nw.Int32
    account_no: nw.Int32
    office: nw.String
    funding_year: nw.String
    expense_kind: nw.String
    document_number: nw.String
    document_line_no: nw.Int32
    posted_date: nw.Date
    payee: nw.String
    service_start: nw.Date
    service_end: nw.Date
    description: nw.String
    detail: nw.String
    amount_usd: nw.Float64
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class Salaries(TypedDict, closed=True):
    """The columns of ``lake.data.senate.disbursements.salaries``."""

    document_id: nw.String
    salary_no: nw.Int32
    page_no: nw.Int32
    account_no: nw.Int32
    office: nw.String
    funding_year: nw.String
    period_start: nw.Date
    period_end: nw.Date
    employee: nw.String
    position: nw.String
    days_worked: nw.String
    amount_usd: nw.Float64
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class MailAllocations(TypedDict, closed=True):
    """The columns of ``lake.data.senate.disbursements.mail_allocations``."""

    document_id: nw.String
    line_no: nw.Int32
    page_no: nw.Int32
    quarter_end: nw.Date
    office: nw.String
    allocation_usd: nw.Float64
    pieces: nw.Int32
    pieces_per_capita: nw.Float64
    cost_usd: nw.Float64
    cost_per_capita_usd: nw.Float64
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


type ParsedDocumentsRows = Annotated[pl.DataFrame, ParsedDocuments]
type AppropriationsRows = Annotated[pl.DataFrame, Appropriations]
type AccountsRows = Annotated[pl.DataFrame, Accounts]
type AccountExpensesRows = Annotated[pl.DataFrame, AccountExpenses]
type LinesRows = Annotated[pl.DataFrame, Lines]
type SalariesRows = Annotated[pl.DataFrame, Salaries]
type MailAllocationsRows = Annotated[pl.DataFrame, MailAllocations]

PARSED_DOCUMENTS: Final = Table[LakeFrame, ParsedDocumentsRows](
    table("data", NAME, "parsed_documents"),
    columns(ParsedDocuments),
    ("document_id",),
    frozenset({"status_note", "page_count", "summary_matches", "unread_text"}),
)
APPROPRIATIONS: Final = Table[LakeFrame, AppropriationsRows](
    table("data", NAME, "appropriations"),
    columns(Appropriations),
    ("document_id", "line_no"),
    frozenset(
        {"appropriation_no", "appropriation", "receipts_usd"}
        | {"first_funding_year", "last_funding_year"}
    ),
)
ACCOUNTS: Final = Table[LakeFrame, AccountsRows](
    table("data", NAME, "accounts"),
    columns(Accounts),
    ("document_id", "account_no"),
    frozenset(
        {"appropriation_no", "funding_year", "funding_title", "rescissions_usd"}
        | {"first_funding_year", "last_funding_year"}
        | {"lines_match", "sheet_matches", "salaries_match"}
    ),
)
ACCOUNT_EXPENSES: Final = Table[LakeFrame, AccountExpensesRows](
    table("data", NAME, "account_expenses"),
    columns(AccountExpenses),
    ("document_id", "account_no", "expense_no"),
    frozenset(
        {"net_expenditures_usd", "net_expenditures_to_date_usd"}
        | {"printed_sum_usd", "printed_sum_page_no", "line_sum_usd"}
    ),
)
LINES: Final = Table[LakeFrame, LinesRows](
    table("data", NAME, "lines"),
    columns(Lines),
    ("document_id", "line_no"),
    frozenset(
        {"funding_year", "expense_kind", "document_number", "document_line_no", "posted_date"}
        | {"payee", "service_start", "service_end", "description", "detail"}
    ),
)
SALARIES: Final = Table[LakeFrame, SalariesRows](
    table("data", NAME, "salaries"),
    columns(Salaries),
    ("document_id", "salary_no"),
    frozenset({"funding_year", "employee", "position", "days_worked"}),
)
MAIL_ALLOCATIONS: Final = Table[LakeFrame, MailAllocationsRows](
    table("data", NAME, "mail_allocations"),
    columns(MailAllocations),
    ("document_id", "line_no"),
    frozenset({"allocation_usd", "pieces_per_capita", "cost_per_capita_usd"}),
)
FOUND: Final = (APPROPRIATIONS, ACCOUNTS, ACCOUNT_EXPENSES, LINES, SALARIES, MAIL_ALLOCATIONS)
"""The tables of what is in a report, in the order of ``Found.rows``; changed with ``PARSED``."""


NO_COUNTS: Final = (0, 0, 0, 0, 0, None, 0)


class Found(NamedTuple):
    """What a PDF comes to."""

    status: ParseStatus
    note: str | None
    """Why it failed, or what it lacks."""
    counts: tuple[int | None, ...]
    """The columns of ``ParsedDocuments`` from ``account_count`` to ``unread_count``."""
    unread: str | None
    rows: tuple[list[tuple[object, ...]], ...]
    """For each of ``FOUND``, without the document and its lineage."""


def _usd(cents: int | None) -> float | None:
    return None if cents is None else cents / 100


def _day(printed: str | None) -> date | None:
    """The day as printed, also in a year that cannot be: 04/24/3013."""
    return datetime.strptime(printed, "%m/%d/%Y").date() if printed else None  # noqa: DTZ007


def funding_years(printed: str | None, until: int, number: str | None) -> tuple[int, int] | None:
    """The first and last year of ``printed``, in a report of the fiscal year ``until``.

    ``2026``, ``2026-2028`` and ``2628`` are years, and ``X`` is none. ``2022`` has been both: a
    year, or 2020 to 2022 in a report before it began. The inauguration has always had two years.
    """
    match re.findall(r"\d+", printed or ""):
        case [year] if 2000 <= int(year) <= until and number != INAUGURATION:
            return int(year), int(year)
        case [years] if len(years) == 4:
            return 2000 + int(years[:2]), 2000 + int(years[2:])
        case [first, last]:
            return int(first), int(last)
        case _:
            return None


def tabulate(report: Report, start: date, end: date) -> Found:
    """The rows of a report on ``start`` to ``end``, and whether they add up to what it says."""
    if not report.accounts:
        raise ValueError("no balance sheet found")
    sums: defaultdict[int, list[tuple[object, ...]]] = defaultdict(list)
    accounts: list[tuple[object, ...]] = []
    office: dict[int, tuple[str, str | None]] = {}
    lines_of: defaultdict[int, list[Line]] = defaultdict(list)
    people_of: defaultdict[int, list[int]] = defaultdict(list)
    printed_of: defaultdict[int, list[Subtotal]] = defaultdict(list)
    for line in report.lines:
        lines_of[line.account_no].append(line)
    for salary in report.salaries:
        people_of[salary.account_no].append(salary.cents)
    for below in report.subtotals:
        printed_of[below.account_no].append(below)
    all_match: bool = True
    for account in report.accounts:
        no: int = account.account_no
        office[no] = (account.office, account.funding_year)
        number: str | None = next((n for of, n in NUMBERS if of in account.appropriation), None)
        by_label: dict[str, Sheet] = {s.label.partition(" AS OF ")[0]: s for s in account.sheet}
        funds: list[int | None] = [
            next((s.funds for label, s in by_label.items() if label.startswith(start)), None)
            for start in NO_EXPENSE[:5]
        ]
        total: Sheet = by_label["ORGANIZATION TOTALS"]
        printed, lines, people = printed_of[no], lines_of[no], people_of[no]
        # those no sum is printed below come to nothing, as a payment taken back does
        lines_match: bool = all(s.cents == s.read_cents for s in printed) and not sum(
            line.cents for line in lines if line.kind is None
        )
        all_match &= lines_match
        paid: defaultdict[str | None, int] = defaultdict(int)
        for line in lines:
            if line.kind == "Net Payroll Expenses":
                paid[line.description] += line.cents
        pay: set[int] = {sum(paid[name] for name in STAFF)}
        for name in SOMETIMES:
            pay |= {some + paid[name] for some in pay}
        left: list[int] = [*range(len(printed))]
        kinds: list[Sheet] = [s for s in account.sheet if not s.label.startswith(NO_EXPENSE)]
        has_lines: bool = bool(lines or printed) or any(
            s.period and s.label in SUMMED.values() for s in kinds
        )
        """Whether there are lines, or the sheet says that there should be."""
        sheet_matches: bool = True
        for s in kinds:
            own: int | None = next((n for n in left if printed[n].kind == s.label), None)
            if own is None:
                sheet_matches &= not (s.period and s.label in SUMMED.values())
                sums[no].append((s.label, _usd(s.period), _usd(s.to_date), None, None, 0, None))
                continue
            left.remove(own)
            below = printed[own]
            # of the members' pay the sheets were without the sign to 2014
            sheet_matches &= abs(s.period or 0) == abs(below.cents)
            sums[no].append(
                (
                    s.label, _usd(s.period), _usd(s.to_date), _usd(below.cents), below.page_no,
                    below.lines, _usd(below.read_cents),
                )
            )  # fmt: skip
        sheet_matches &= not any(printed[n].kind != "Personnel Compensation" for n in left)
        sums[no] += [
            (
                printed[n].kind, None, None, _usd(printed[n].cents), printed[n].page_no,
                printed[n].lines, _usd(printed[n].read_cents),
            )
            for n in left
        ]  # fmt: skip
        accounts.append(
            (
                no, account.page_no, start, end, _day(account.period_end), account.office, number,
                account.appropriation, account.funding_year,
                *(funding_years(account.funding_year, end.year, number) or (None, None)),
                account.funding_title, *(_usd(f) for f in funds),
                _usd(total.period), _usd(total.to_date),
                _usd(by_label["UNEXPENDED BALANCE"].to_date), len(lines), len(people),
                _usd(sum(people)),
                sum(s.period or 0 for s in kinds) == total.period
                and sum(s.to_date or 0 for s in kinds) == total.to_date
                and sum(f or 0 for f in funds[:4]) == funds[4],
                lines_match if has_lines else None,
                sheet_matches if has_lines else None,
                sum(people) in pay if people else None,
            )
        )  # fmt: skip
    matched: int = sum(s.cents == s.read_cents for s in report.subtotals)
    rows = [a for a in report.appropriations if a.funding_year != "TOTALS"]
    totals = [a for a in report.appropriations if a.funding_year == "TOTALS"]
    return Found(
        "exact" if all_match and not report.unread else "differs",
        None if rows else "the summary of appropriations has no text that can be read",
        (
            len(report.accounts), len(report.lines), len(report.salaries), len(report.subtotals),
            matched,
            (
                sum(a.available for a in rows), sum(a.net for a in rows),
                sum(a.balance for a in rows),
            ) == (totals[0].available, totals[0].net, totals[0].balance) if totals else None,
            len(report.unread),
        ),
        "\n".join(f"{page_no}: {text}" for page_no, text in report.unread) or None,
        (
            [
                (
                    n, a.page_no, a.appropriation_no, a.title,
                    a.funding_year,
                    *(funding_years(a.funding_year, end.year, a.appropriation_no) or (None, None)),
                    a.funding_year == "TOTALS", *map(_usd, a[4:]),
                )
                for n, a in enumerate(report.appropriations, 1)
            ],
            accounts,
            [(no, n, *row) for no, rows in sums.items() for n, row in enumerate(rows, 1)],
            [
                (
                    n, x.page_no, x.account_no, *office[x.account_no], x.kind, x.document,
                    x.document_line_no, _day(x.posted), x.payee, _day(x.start), _day(x.end),
                    x.description, x.detail, _usd(x.cents),
                )
                for n, x in enumerate(report.lines, 1)
            ],
            [
                (
                    n, s.page_no, s.account_no, *office[s.account_no], start, end,
                    s.employee, s.position, s.worked, _usd(s.cents),
                )
                for n, s in enumerate(report.salaries, 1)
            ],
            [
                (
                    n, m.page_no,
                    date((end if m.quarter[0] <= end.month else start).year, *m.quarter), m.office,
                    _usd(m.allocation), m.pieces, m.pieces_per_head, _usd(m.cost), m.cost_per_head,
                )
                for n, m in enumerate(report.mail, 1)
            ],
        ),
    )  # fmt: skip


def parse(file: Path, package_id: str, start: date, end: date) -> Found:
    """What ``file`` comes to, in a process of its own; ``failed`` where the reader gives up."""
    logging.getLogger("pypdf").setLevel(logging.CRITICAL)
    reader = pypdf.PdfReader(file)
    faces: dict[int, Face] = {}
    by_hand: dict[int, list[Run]] = typed(package_id)

    def pages() -> Iterator[tuple[int, list[Run], bool]]:
        for page_no, page in enumerate(reader.pages, 1):
            runs: list[Run] = read_page(page, faces)
            if page_no in by_hand:
                yield page_no, by_hand[page_no], False
            else:  # a page with text beside its folio is none that is looked at
                yield page_no, runs, len(runs) < 3 and is_picture(page)
            if page_no % 64 == 0:  # it keeps every object it has read
                reader.resolved_objects.clear()

    try:
        found: Found = tabulate(read_report(pages()), start, end)
    except Exception as e:  # noqa: BLE001 - a bad file can raise anything
        return Found("failed", f"{type(e).__name__}: {e}", NO_COUNTS, None, ([],) * len(FOUND))
    if shown := [page_no for page_no, runs in by_hand.items() if runs]:
        found = found._replace(
            note="; ".join(
                part
                for part in (found.note, f"pages {shown} are pictures, typed by a person")
                if part
            )
        )
    return found


def write_lines(
    con: duckdb.DuckDBPyConnection, report_parts: pl.DataFrame, *, workers: int = 2
) -> dict[str, int]:
    """Bring the tables up to the counted PDFs of ``report_parts``; the rows each then has.

    ``report_parts`` has the ``period_start`` and ``period_end`` of its report too. Read are the
    signed reports that have landed and that the tables lack, or hold of another file or parser; of
    every other PDF ``parsed_documents`` says why it is not read. A transaction per report, and a
    build killed goes on where it stopped. A script that calls this needs
    ``if __name__ == "__main__"``.
    """
    raw: Table = landed(table("raw", NAME, "documents"), COLUMNS)
    key: list[str] = ["document_id", "report_id", "sha256", *LINEAGE]
    wanted: pl.DataFrame = (
        report_parts.lazy()
        .filter("is_counted")
        .select(
            *key,
            "page_count",
            "period_start",
            "period_end",
            parser_version=pl.lit(PARSER, pl.Int32()),
            parse_status=pl.when(~pl.col("is_landed")).then(pl.lit("not landed"))
            .when(pl.col("edition") == "scan").then(pl.lit("not parsed")),
        )
        .collect()
    )  # fmt: skip
    held: pl.DataFrame = read(
        con, PARSED_DOCUMENTS, columns=[*key, "page_count", "parser_version", "parse_status"]
    ).collect()
    gone: list[str] = [*held.join(wanted, on="document_id", how="anti")["document_id"]]
    todo: pl.DataFrame = wanted.join(
        # one to be read has no status yet, and any it is held with will do
        held.with_columns(
            parse_status=pl.when(pl.col("parse_status").is_in(["not landed", "not parsed"])).then(
                "parse_status"
            )
        ),
        on=[*key, "page_count", "parser_version", "parse_status"],
        how="anti",
        nulls_equal=True,
    ).sort("document_id")

    def commit(about: pl.DataFrame, found: Found) -> None:
        """Replace the rows of the PDFs in ``about``; ``found`` is the same of all of them."""
        names: list[str] = [c for c in PARSED_DOCUMENTS.schema.names() if c not in about.columns]
        staged: list[tuple[Declared, pl.DataFrame]] = [
            (
                PARSED_DOCUMENTS,
                about.with_columns(
                    pl.lit(value, PARSED_DOCUMENTS.schema.to_polars()[c]).alias(c)
                    for c, value in zip(
                        names,
                        (found.note, *found.counts, found.unread),
                        strict=True,
                    )
                ).select(PARSED_DOCUMENTS.schema.names()),
            )
        ]
        for of, rows in zip(FOUND, found.rows, strict=True):
            schema: pl.Schema = pl.Schema(
                {
                    c: dtype
                    for c, dtype in of.schema.to_polars().items()
                    if c not in {"document_id", *LINEAGE}
                }
            )
            staged.append(
                (
                    of,
                    pl.DataFrame(rows, schema, orient="row")
                    .join(about.select("document_id", *LINEAGE).head(1), how="cross")
                    .select(of.schema.names()),
                )
            )
        replace_together(con, staged, where=_among([*about["document_id"]]), may_be_empty=True)

    nothing: Found = Found("not parsed", None, NO_COUNTS, None, ([],) * len(FOUND))
    if gone:
        empty = [(of, of.schema.to_polars().to_frame()) for of in (PARSED_DOCUMENTS, *FOUND)]
        replace_together(con, empty, where=_among(gone), may_be_empty=True)
    unread: pl.DataFrame = todo.filter(pl.col("parse_status").is_not_null())
    if not unread.is_empty():
        commit(unread, nothing)
    reports: pl.DataFrame = todo.filter(pl.col("parse_status").is_null())
    version: int = snapshot(con)
    Path(".tmp").mkdir(exist_ok=True)
    with (
        TemporaryDirectory(dir=".tmp", prefix="lines-") as aside,
        ProcessPoolExecutor(workers) as pool,
    ):
        for lot in reports.iter_slices(workers * 2):
            waiting: dict[Future[Found], str] = {}
            for n, (document_id, sha256, start, end) in enumerate(
                lot.select("document_id", "sha256", "period_start", "period_end").iter_rows()
            ):
                parts: pl.DataFrame = (
                    read(
                        con,
                        raw,
                        columns=["part_no", "content"],
                        where=_among([document_id]),
                        version=version,
                    )
                    .sort("part_no")
                    .collect()
                )
                sent: bytes = b"".join(parts["content"])
                if hashlib.sha256(sent).hexdigest() != sha256:
                    raise ValueError(f"{document_id} has been put together wrong")
                file: Path = Path(aside, str(n))
                file.write_bytes(sent)
                waiting[pool.submit(parse, file, document_id.removesuffix(".pdf"), start, end)] = (
                    document_id
                )
            for done in as_completed(waiting):
                found: Found = done.result()
                document_id = waiting[done]
                about = lot.filter(pl.col("document_id") == document_id)
                commit(about.with_columns(parse_status=pl.lit(found.status)), found)
                logger.info(f"{LINES.name}: {document_id} {found.status}, {found.counts}")
    return {
        of.name: con.sql(f"select count(*) from {of.name}").fetchall()[0][0]  # noqa: S608
        for of in (PARSED_DOCUMENTS, *FOUND)
    }


def _among(ids: Sequence[str]) -> str:
    """The predicate for ``ids``, names of GPO's files."""
    return f"document_id in ({', '.join(f"'{i}'" for i in ids)})"
