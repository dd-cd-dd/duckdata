"""Periodic Transaction Reports (PTRs), read from the PDFs of the House's e-filing system.

``parse`` turns one PDF as it is drawn (``_forms``) into a report and its trades. It goes by the
columns of the table and never guesses: what it does not understand is null, and named in the
report's ``problems``.
"""

import re
from collections.abc import Iterable, Mapping, Sequence
from datetime import date
from functools import reduce
from typing import Final, Literal, NamedTuple, TypeIs

from dd_clean.house.financial_disclosures._forms import (
    Form,
    Mark,
    Run,
    as_day,
    dollar_bounds,
    form_lines,
    heading_shape,
    joined,
    line_text,
)

type Column = Literal[
    "id", "owner", "asset", "transaction", "date", "notification", "amount", "cap."
]
type Section = Literal["filer", "trades", "vehicles", "comments", "offerings", "signature"]
type Detail = Literal["filing_status", "subholding_of", "description", "location", "comments"]


COLUMNS: Final[tuple[Column, ...]] = (
    "id", "owner", "asset", "transaction", "date", "notification", "amount", "cap.",
)  # fmt: skip
"""The first words of the heads, in order. The box under ``cap.`` is not on the first forms."""
HEADS_BELOW: Final = frozenset({"type", "date", "gains >", "$200?"})
"""The second and third lines of the heads."""
SECTIONS: Final[Mapping[tuple[str, ...], Section]] = {
    heading_shape("Filer Information"): "filer",
    heading_shape("Transactions"): "trades",
    heading_shape("Asset Class Details"): "vehicles",
    heading_shape("Investment Vehicle Details"): "vehicles",
    heading_shape("Comments"): "comments",
    heading_shape("Initial Public Offerings"): "offerings",
    heading_shape("Certification and Signature"): "signature",
}
DETAILS: Final[Mapping[tuple[str, ...], Detail]] = {
    heading_shape("Filing Status"): "filing_status",
    heading_shape("Subholding Of"): "subholding_of",
    heading_shape("Description"): "description",
    heading_shape("Location"): "location",
    heading_shape("Comments"): "comments",
}
"""What the lines below a trade begin with."""
OWNERS: Final[Mapping[str, str]] = {"SP": "spouse", "DC": "dependent child", "JT": "joint"}
TRANSACTION_TYPES: Final[Mapping[str, str]] = {
    "P": "purchase",
    "S": "sale",
    "S (partial)": "partial sale",
    "E": "exchange",
}
FILING_STATUSES: Final = frozenset({"New", "Amended", "Deleted"})
DETAIL_SIZE: Final = 8.8
"""Points: a cell of the table is 9, a detail 8.25 or 8.55."""
CAPITAL_SIZE: Final = 7
"""Points: a small capital to 2021 is 6."""
ROW_NEAR: Final = 8
"""Points that the box of a row or a question may be above or below its text."""
ASSET_CODE: Final = re.compile(r"\[([A-Z0-9]{2})\]$")
TICKER: Final = re.compile(r"\((?:(?:Ticker|Symbol): )?([A-Z]{1,5}(?:[./$-][A-Z]{1,2})?)\)$")
"""In the form the e-filing system gives it, ``(BRK.B)``, or as some filers write it."""
NOT_TICKERS: Final = frozenset({"ADR", "ADS", "AMEX", "ETF", "LLC", "NYSE", "OTC", "REIT"})
"""What else stands there and has the form of one: a kind of asset, or where it is traded."""
FILING_ID: Final = re.compile(r"\s*Filing ID #(\d+)\s*")


class Trade(NamedTuple):
    """One row of the table of transactions and the lines below it."""

    page_no: int
    transaction_id: str | None
    owner_code: str | None
    asset: str | None
    asset_type_code: str | None
    ticker: str | None
    transaction_type_code: str | None
    transaction_date: date | None
    notification_date: date | None
    amount: str | None
    amount_low: float | None
    amount_high: float | None
    capital_gain_over_200: bool | None
    filing_status: str | None
    subholding_of: str | None
    description: str | None
    location: str | None
    comments: str | None


class Report(NamedTuple):
    """Who filed a report, when it was signed, its trades, and what of it was not understood."""

    filer_name: str | None
    filer_status: str | None
    state_district: str | None
    signed_by: str | None
    signed_date: date | None
    initial_public_offering: bool | None
    comments: str | None
    trades: tuple[Trade, ...]
    problems: tuple[str, ...]


class _Row(NamedTuple):
    """A trade while its lines are read."""

    page_no: int
    top: float
    cells: dict[Column, str]
    details: dict[Detail, str]


def _is_column(word: str) -> TypeIs[Column]:
    return word in COLUMNS


def code_and_ticker(asset: str) -> tuple[str | None, str | None]:
    """The code that ends the name of an asset, and the ticker that does or stands before it."""
    code = ASSET_CODE.search(asset)
    ticker = TICKER.search(asset[: code.start()].rstrip() if code else asset)
    return (
        code[1] if code else None,
        ticker[1] if ticker and ticker[1] not in NOT_TICKERS else None,
    )


def _rows(lines: Iterable[Sequence[Run]]) -> tuple[list[_Row], dict[Column, float], list[str]]:
    """The trades of the table's ``lines``, where its columns begin, and what is out of place.

    A trade begins with the line that has its type and dates. The cells go on in the lines after it
    until the first detail, a detail until the next, and a page may end anywhere in between.
    """
    rows: list[_Row] = []
    problems: list[str] = []
    lefts: dict[Column, float] = {}
    detail: Detail | None = None
    for line in lines:
        where: str = f"page {line[0].page_no}: {line_text(line)!r}"
        if line[0].bold:  # the heads, on each page again
            words: list[str] = [run.text.strip().lower() for run in line if run.text.strip()]
            if "owner" in words:
                lefts = {c: run.left for run in line if _is_column(c := run.text.strip().lower())}
                if (*words,) not in {COLUMNS, COLUMNS[:-1]}:
                    raise ValueError(f"{where} are the heads of another table")
            elif not {*words} <= HEADS_BELOW:
                problems.append(f"{where} is no head of the table")
            continue
        if not lefts:
            raise ValueError(f"{where} comes before the heads of the table")
        small: bool = line[0].size < DETAIL_SIZE
        if small and line[0].left < lefts["owner"]:  # the note on asset codes below the table
            continue
        if small and rows:
            end: int = next((n for n, run in enumerate(line, 1) if ":" in run.text), 0)
            if end and ("\0" in line[0].text or line[min(end, 2) - 1].size < CAPITAL_SIZE):
                detail = DETAILS.get(heading_shape(line_text(line[:end]).partition(":")[0]))
                if detail is None or detail in rows[-1].details:
                    problems.append(f"{where} is an unknown detail, or one given twice")
                else:
                    rows[-1].details[detail] = joined("", line_text(line[end:]))
            elif detail is None:
                problems.append(f"{where} is a detail without a name")
            else:
                rows[-1].details[detail] = joined(rows[-1].details[detail], line_text(line))
            continue
        cells: dict[Column, str] = {}
        for run in line:
            column: Column = [c for c, left in lefts.items() if c == "id" or left < run.left + 2][
                -1
            ]
            cells[column] = cells.get(column, "") + run.text
        cells = {column: cell for column, cell in cells.items() if cell.strip()}
        if cells.keys() & {"transaction", "date", "notification"} and not small:
            rows.append(_Row(line[0].page_no, line[0].top, {}, {}))
            detail = None
        elif not rows or rows[-1].details:
            problems.append(f"{where} belongs to no trade")
            continue
        for column, cell in cells.items():
            rows[-1].cells[column] = joined(rows[-1].cells.get(column, ""), cell)
    return rows, lefts, problems


def _trade(row: _Row, boxes: Sequence[Mark] | None) -> tuple[Trade, list[str]]:
    """A row as a trade, and the names of the cells that are not understood.

    ``boxes`` are those for a capital gain on its page; None where the form has no such column.
    """
    said: dict[Column, str] = row.cells
    asset: str = said.get("asset", "")
    code, ticker = code_and_ticker(asset)
    bounds: tuple[float, float | None] | None = dollar_bounds(said.get("amount", ""))
    box: list[bool] = [b.ticked for b in boxes or () if abs(b.top - row.top) < ROW_NEAR]
    trade = Trade(
        page_no=row.page_no,
        transaction_id=said.get("id"),
        owner_code=said.get("owner"),
        asset=asset or None,
        asset_type_code=code,
        ticker=ticker,
        transaction_type_code=said.get("transaction"),
        transaction_date=as_day(said.get("date", "")),
        notification_date=as_day(said.get("notification", "")),
        amount=said.get("amount"),
        amount_low=bounds[0] if bounds else None,
        amount_high=bounds[1] if bounds else None,
        capital_gain_over_200=any(box) if box else None,
        filing_status=row.details.get("filing_status"),
        subholding_of=row.details.get("subholding_of") or None,
        description=row.details.get("description") or None,
        location=row.details.get("location") or None,
        comments=row.details.get("comments") or None,
    )
    wrong: dict[str, bool] = {
        "ID": not (trade.transaction_id or "0").isdigit(),
        "owner": trade.owner_code not in {None, *OWNERS},
        "asset": trade.asset is None,
        "type": trade.transaction_type_code not in TRANSACTION_TYPES,
        "date": trade.transaction_date is None,
        "notification date": trade.notification_date is None,
        "amount": bounds is None,
        "box for a capital gain": boxes is not None and not box,
        "filing status": trade.filing_status not in FILING_STATUSES,
    }
    return trade, [cell for cell, is_wrong in wrong.items() if is_wrong]


def parse(form: Form, doc_id: str) -> Report:
    """The report that ``form`` draws; ``ValueError`` if it has no table of transactions."""
    problems: list[str] = []
    of: dict[Section, list[list[Run]]] = {}
    printed: set[str] = set()
    for shape, line in form_lines(form):
        if found := FILING_ID.fullmatch(line_text(line)):
            printed.add(found[1])
        elif section := SECTIONS.get(shape):
            of.setdefault(section, []).append(line)
        elif shape:
            problems.append(f"page {line[0].page_no}: {line_text(line)!r} is in an unknown section")
    if "trades" not in of:
        raise ValueError("it has no section for transactions")
    if printed != {doc_id}:
        problems.append(f"it says it is filing {', '.join(sorted(printed)) or 'nothing'}")
    rows, lefts, misplaced = _rows(of["trades"])
    problems += misplaced if rows else ["its table has no transactions", *misplaced]
    trades: list[Trade] = []
    for no, row in enumerate(rows, 1):
        boxes: list[Mark] | None = None
        if "cap." in lefts:
            on_page = (m for m in form.marks if m.page_no == row.page_no)
            boxes = [m for m in on_page if m.left > lefts["cap."]]
        trade, unclear = _trade(row, boxes)
        trades.append(trade)
        if unclear:
            problems.append(
                f"page {row.page_no}: trade {no}, {' '.join(row.cells.values())!r}: "
                f"its {', '.join(unclear)} cannot be read"
            )
    about: dict[str, str] = {}
    for run in (run for line in of.get("filer", []) for run in line):
        if run.bold:
            about[run.text.strip()] = ""
        elif about:
            about[[*about][-1]] = joined(about[[*about][-1]], run.text)
    signature: str = reduce(joined, map(line_text, of.get("signature", [])), "")
    signer, _, signed = signature.rpartition("Digitally Signed: ")[2].rpartition(",")
    offered: list[bool] = [
        mark.left < yes.left
        for line in of.get("offerings", [])
        for yes in line
        if yes.text.strip() == "Yes"
        for mark in form.marks
        if mark.ticked and mark.page_no == yes.page_no and abs(mark.top - yes.top) < ROW_NEAR
    ]
    report = Report(
        filer_name=about.get("Name:") or None,
        filer_status=about.get("Status:") or None,
        state_district=about.get("State/District:") or None,
        signed_by=signer.strip() or None,
        signed_date=as_day(signed.strip()),
        initial_public_offering=offered[0] if len(offered) == 1 else None,
        comments=reduce(joined, map(line_text, of.get("comments", [])), "") or None,
        trades=tuple(trades),
        problems=(),
    )
    problems += [
        f"its {name.replace('_', ' ')} cannot be read"
        for name, value in report._asdict().items()
        if value is None and name != "comments"
    ]
    return report._replace(problems=tuple(problems))
