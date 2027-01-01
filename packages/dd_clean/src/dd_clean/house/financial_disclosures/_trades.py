"""Periodic Transaction Reports (PTRs), read from the PDFs of the House's e-filing system.

``parse`` turns one PDF as it is drawn (``_forms``) into a report and its trades. It goes by the
columns of the table and never guesses: what it does not understand is null, and named in the
report's ``problems``.
"""

import re
from collections.abc import Iterable, Iterator, Mapping, Sequence
from datetime import date, datetime
from typing import Final, Literal, NamedTuple, TypeIs

from dd_clean.house.financial_disclosures._forms import Form, Mark, Run

type Column = Literal[
    "id", "owner", "asset", "transaction", "date", "notification", "amount", "cap."
]
type Section = Literal["filer", "trades", "vehicles", "comments", "offerings", "signature"]
type Detail = Literal["filing_status", "subholding_of", "description", "location", "comments"]


def _shape(heading: str) -> tuple[str, ...]:
    """The first letter and the lengths of the words: what is left of small capitals since 2022."""
    return (heading.strip()[:1].upper(), *(str(len(word)) for word in heading.split()))


COLUMNS: Final[tuple[Column, ...]] = (
    "id", "owner", "asset", "transaction", "date", "notification", "amount", "cap.",
)  # fmt: skip
"""The first words of the heads, in order. The box under ``cap.`` is not on the first forms."""
HEADS_BELOW: Final = frozenset({"type", "date", "gains >", "$200?"})
"""The second and third lines of the heads."""
SECTIONS: Final[Mapping[tuple[str, ...], Section]] = {
    _shape("Filer Information"): "filer",
    _shape("Transactions"): "trades",
    _shape("Asset Class Details"): "vehicles",
    _shape("Investment Vehicle Details"): "vehicles",
    _shape("Comments"): "comments",
    _shape("Initial Public Offerings"): "offerings",
    _shape("Certification and Signature"): "signature",
}
DETAILS: Final[Mapping[tuple[str, ...], Detail]] = {
    _shape("Filing Status"): "filing_status",
    _shape("Subholding Of"): "subholding_of",
    _shape("Description"): "description",
    _shape("Location"): "location",
    _shape("Comments"): "comments",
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
HEADING_SIZE: Final = 11.5
"""Points: a section's heading is 12, at the margin; the report's title 21, in the middle."""
DETAIL_SIZE: Final = 8.8
"""Points: a cell of the table is 9, a detail 8.25 or 8.55."""
CAPITAL_SIZE: Final = 7
"""Points: a small capital to 2021 is 6."""
ROW_NEAR: Final = 8
"""Points that the box of a row or a question may be above or below its text."""
AMOUNT: Final = re.compile(
    r"(?P<over>(?:[A-Za-z/ ]+ )?Over )?\$(?P<low>[\d,]+(?:\.\d+)?)(?: - \$(?P<high>[\d,]+))?"
)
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


def _text(line: Iterable[Run]) -> str:
    """The runs of a line as one text. The spaces between words are drawn, so nothing is added."""
    return "".join(run.text for run in line)


def _join(before: str, text: str) -> str:
    """``text`` after what the lines before it hold, as one line."""
    return " ".join(f"{before} {text}".split())


def _day(text: str) -> date | None:
    """A date as the forms have it, at times without the zero of a day: ``03/4/2015``."""
    try:
        return datetime.strptime(text, "%m/%d/%Y").date()  # noqa: DTZ007 - a day, no time
    except ValueError:
        return None


def _lines(form: Form) -> Iterator[tuple[tuple[str, ...], list[Run]]]:
    """Each line of the report from the top, its runs in the order drawn, with its heading's shape.

    A section goes on over the end of a page. The headings themselves are left out.
    """
    section: tuple[str, ...] = ()
    lines: list[list[Run]] = []
    for run in sorted(form.runs, key=lambda run: (run.page_no, run.top)):
        if lines and run.page_no == lines[-1][0].page_no and run.top - lines[-1][0].top < 1.5:
            lines[-1].append(run)
        elif run.text.strip():
            lines.append([run])
    for line in lines:
        if line[0].size > HEADING_SIZE and line[0].left < 30:
            section = _shape(_text(line))
        else:
            yield section, line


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
        where: str = f"page {line[0].page_no}: {_text(line)!r}"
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
                detail = DETAILS.get(_shape(_text(line[:end]).partition(":")[0]))
                if detail is None or detail in rows[-1].details:
                    problems.append(f"{where} is an unknown detail, or one given twice")
                else:
                    rows[-1].details[detail] = _join("", _text(line[end:]))
            elif detail is None:
                problems.append(f"{where} is a detail without a name")
            else:
                rows[-1].details[detail] = _join(rows[-1].details[detail], _text(line))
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
            rows[-1].cells[column] = _join(rows[-1].cells.get(column, ""), cell)
    return rows, lefts, problems


def _trade(row: _Row, boxes: Sequence[Mark] | None) -> tuple[Trade, list[str]]:
    """A row as a trade, and the names of the cells that are not understood.

    ``boxes`` are those for a capital gain on its page; None where the form has no such column.
    """
    said: dict[Column, str] = row.cells
    asset: str = said.get("asset", "")
    code = ASSET_CODE.search(asset)
    ticker = TICKER.search(asset[: code.start()].rstrip() if code else asset)
    amount = AMOUNT.fullmatch(said.get("amount", ""))
    low: float | None = float(amount["low"].replace(",", "")) if amount else None
    high: str | None = amount["high"] if amount else None
    box: list[bool] = [b.ticked for b in boxes or () if abs(b.top - row.top) < ROW_NEAR]
    trade = Trade(
        page_no=row.page_no,
        transaction_id=said.get("id"),
        owner_code=said.get("owner"),
        asset=asset or None,
        asset_type_code=code[1] if code else None,
        ticker=ticker[1] if ticker and ticker[1] not in NOT_TICKERS else None,
        transaction_type_code=said.get("transaction"),
        transaction_date=_day(said.get("date", "")),
        notification_date=_day(said.get("notification", "")),
        amount=said.get("amount"),
        amount_low=low,
        amount_high=float(high.replace(",", ""))
        if high
        else None
        if amount and amount["over"]
        else low,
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
        "amount": amount is None,
        "box for a capital gain": boxes is not None and not box,
        "filing status": trade.filing_status not in FILING_STATUSES,
    }
    return trade, [cell for cell, is_wrong in wrong.items() if is_wrong]


def parse(form: Form, doc_id: str) -> Report:
    """The report that ``form`` draws; ``ValueError`` if it has no table of transactions."""
    problems: list[str] = []
    of: dict[Section, list[list[Run]]] = {}
    printed: set[str] = set()
    for shape, line in _lines(form):
        if found := FILING_ID.fullmatch(_text(line)):
            printed.add(found[1])
        elif section := SECTIONS.get(shape):
            of.setdefault(section, []).append(line)
        elif shape:
            problems.append(f"page {line[0].page_no}: {_text(line)!r} is in an unknown section")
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
            about[[*about][-1]] = _join(about[[*about][-1]], run.text)
    signature: str = _join("", " ".join(_text(line) for line in of.get("signature", [])))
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
        signed_date=_day(signed.strip()),
        initial_public_offering=offered[0] if len(offered) == 1 else None,
        comments=_join("", " ".join(_text(line) for line in of.get("comments", []))) or None,
        trades=tuple(trades),
        problems=(),
    )
    problems += [
        f"its {name.replace('_', ' ')} cannot be read"
        for name, value in report._asdict().items()
        if value is None and name != "comments"
    ]
    return report._replace(problems=tuple(problems))
