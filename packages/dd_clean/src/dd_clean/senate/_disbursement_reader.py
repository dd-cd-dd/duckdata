"""The accounts, payments and salaries of a typeset report of the Secretary of the Senate.

``read_report`` reads the pages of a report since April 2011, as ``_typeset_pages.read_page`` gives
them: a balance sheet for each account, its lines below it and on the pages after, and the mail
tables at the end. Each kind of expense ends with the sum of its lines, and the sheet has it again,
so the reader adds up what it has read. What it has no place for it keeps as ``unread``.
"""

import re
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from decimal import Decimal
from itertools import pairwise
from typing import Final, Literal, NamedTuple

from dd_clean.senate._typeset_pages import Run

type Column = Literal[
    "document", "posted", "payee", "start", "end", "class", "description", "amount", "nowhere"
]

MONEY: Final = re.compile(r"-?\$?-?(?:\d{1,3}(?:,\d{3})+|\d*)\.\d\d")
DAY: Final = re.compile(r"\d\d/\d\d/\d{4}")
INQUIRIES: Final = "EXPENSES OF INQUIRIES"
"""The appropriation of the committees, whose funds are of a resolution: its name is above."""
SUMMED: Final[Mapping[str, str]] = {
    "PERSONNEL COMPENSATION": "Personnel Compensation",
    "NET PAYROLL EXPENSES": "Net Payroll Expenses",
    "TRAVEL AND TRANSPORTATION OF PERSONS": "Travel and Transportation of Persons",
    "OTHER CONTRACTUAL SERVICES": "Other Contractual Services",
    "ACQUISITION OF ASSETS": "Acquisition of Assets",
}
"""The kinds of expense that have lines, and a sum below them, as the sheets write them: of the
others the sheets have a sum alone. The first is of people, in one report only, which has the sum
of the classes of their pay as well."""
HEADING: Final = 30.0
"""The height of the heading of the lines at most, in points."""
MARGIN: Final = re.compile(r"[A-C] ?- ?[\d,]+")
"""The number of a page, which stands upright in a few reports."""
LINE: Final = 2.0
"""What stands nearer than this to each other, up and down, is on one line: they are 5 apart."""
WORKED: Final = re.compile(
    r"\b(?:(?:FROM|TO) )?"
    r"(?:(?:JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)[A-Z]{0,6}\.* ?\d|\d\d?/\d)",
    re.IGNORECASE,
)
"""Where a position ends and the days begin that a part of the period was worked."""
PAY: Final = re.compile(r"PERSONNEL|ANNUITANT|ACTUALLY EMPLOYED|^BENEFITS FOR|WITHHOLDINGS$")
"""What a class of pay is called: no line of a voucher, also where it stands right below one."""
MAIL: Final = re.compile(r"OFFICIAL MAIL ALLOCATIONS .* QUARTER ENDING (\d\d?)/(\d\d)/\d\d")
FIGURE: Final = re.compile(r"\$?[\d,]*\.?\d+")
"""Of a mail table: dollars, pieces, or a share by head of the state."""


class Sheet(NamedTuple):
    """A line of an account's balance sheet, in cents; ``None`` where nothing is printed."""

    label: str
    funds: int | None
    period: int | None
    to_date: int | None


class Account(NamedTuple):
    """An office's funds of one year, or of one resolution of the Senate: a balance sheet."""

    account_no: int
    page_no: int
    period_start: str
    period_end: str
    office: str
    """What the sheet is headed; its ``funding_title`` in one report that has no more."""
    appropriation: str
    funding_year: str | None
    funding_title: str | None
    sheet: list[Sheet]


class Line(NamedTuple):
    """A line with an amount that is no person's pay."""

    account_no: int
    page_no: int
    kind: str | None
    """Of the sum printed below it. ``None`` if none is."""
    document_line_no: int | None
    """1 for the line that has the document's number, and ``None`` if no line has."""
    document: str | None
    posted: str | None
    payee: str | None
    start: str | None
    end: str | None
    description: str | None
    detail: str | None
    """The lines without an amount below it."""
    cents: int


class Salary(NamedTuple):
    """Pay for the period."""

    account_no: int
    page_no: int
    employee: str | None
    """``None`` where the report has no name beside the amount."""
    position: str | None
    worked: str | None
    cents: int


class Subtotal(NamedTuple):
    """The sum printed below the lines of a kind, beside what they add up to."""

    account_no: int
    page_no: int
    kind: str
    cents: int
    read_cents: int
    lines: int


class Appropriation(NamedTuple):
    """A line of the summary in front, in cents."""

    page_no: int
    appropriation_no: str | None
    title: str | None
    funding_year: str
    available: int
    supplementals: int
    transfers: int
    rescissions: int
    net: int
    receipts: int | None
    balance: int


class Mail(NamedTuple):
    """An office's line in the mail table of a quarter."""

    page_no: int
    quarter: tuple[int, int]
    """The month and day it ended. The year in the heading is an old one in S. Doc. 117-5."""
    office: str
    allocation: int | None
    """Of the whole fiscal year, in cents. Only a Senator's office has one, and the shares."""
    pieces: int
    pieces_per_head: Decimal | None
    cost: int
    """In cents."""
    cost_per_head: Decimal | None


class Report(NamedTuple):
    """What is read of a report."""

    appropriations: list[Appropriation]
    """With the line of their sums, whose ``funding_year`` is TOTALS and which has no title."""
    accounts: list[Account]
    lines: list[Line]
    salaries: list[Salary]
    subtotals: list[Subtotal]
    mail: list[Mail]
    """With the line of their sums, whose office is TOTALS, where one is printed."""
    unread: list[tuple[int, str]]
    """The page and the text of what has no place in the others."""


def cents(shown: str) -> int:
    """``-$1,234.56`` as -123456."""
    return int(re.sub(r"[$,.]", "", shown))


def _rows(runs: Iterable[Run]) -> list[list[Run]]:
    """The lines of a page, each from left to right."""
    rows: list[list[Run]] = []
    for run in sorted(runs):
        if rows and run.top - rows[-1][0].top < LINE:
            rows[-1].append(run)
        else:
            rows.append([run])
    return [sorted(row, key=lambda run: run.left) for row in rows]


def _summary(
    page_no: int, runs: Sequence[Run], number: str, title: str
) -> tuple[list[Appropriation], str, str, list[tuple[int, str]]]:
    """The lines of a page of the summary, the appropriation it ends with, and what is unread.

    ``number`` and ``title`` are of the appropriation the page before ended with. Two reports have
    figures that are misprinted, or misread by a machine: ``13,070.028.09``, ``531 '1 01.19``. Such
    a line is taken by its digits alone if it then adds up.
    """
    found: list[Appropriation] = []
    unread: list[tuple[int, str]] = []
    head: float = max(r.top for r in runs if r.text.startswith(("RECEIPTS", "BALANCE AS")))
    for spread in _rows(r for r in runs if r.top > head + 3):
        row: list[Run] = []
        for run in spread:  # a sum can be in pieces: 4, and 140 ,554.57
            text: str = (
                run.text if re.search(r"[^-$\d,. ]", run.text) else run.text.replace(" ", "")
            )
            if (
                row
                and run.left - row[-1].right < 9
                and not re.search(r"[^-$\d,.]", row[-1].text + text)
            ):
                row[-1] = row[-1]._replace(right=run.right, text=row[-1].text + text)
            else:
                row.append(run._replace(text=text))
        sums: list[int] = [cents(r.text) for r in row if MONEY.fullmatch(r.text)]
        words: list[str] = [r.text for r in row if not MONEY.fullmatch(r.text)]
        if sums and len(words) > 1:
            digits: list[int] = [
                int(re.sub(r"\D", "", r.text) or 0) * (1 if r.text[0] in "$0123456789" else -1)
                for r in row[1:]
            ]
            if len(digits) in {6, 7} and sum(digits[:-1]) == digits[-1]:
                words, sums = words[:1], digits
        match words, sums:
            case [year], [  # the sums come after the last appropriation, and are not its own
                available,
                supplementals,
                transfers,
                rescissions,
                net,
                *receipts,
                balance,
            ] if len(receipts) < 2:
                year = re.sub(r"^\W+", "", year)  # a speck the machine took for a sign
                is_total: bool = year.upper() == "TOTALS"
                found.append(
                    Appropriation(
                        page_no, None if is_total else number or None,
                        None if is_total else title or None,
                        "TOTALS" if is_total else year, available, supplementals, transfers,
                        rescissions, net, receipts[0] if receipts else None, balance,
                    )
                )  # fmt: skip
            case [*said], []:
                for word in said:
                    if re.fullmatch(r"\d{4}", word):
                        number, title = word, ""
                    else:
                        title = f"{title} {word}".strip()
            case _:
                unread.append((page_no, " | ".join(r.text for r in row)))
    return found, number, title, unread


def _sheet(account_no: int, page_no: int, runs: Sequence[Run]) -> Account | None:
    """The balance sheet in ``runs``, those above the heading of the lines. ``None`` if unlike."""
    said: dict[str, Run] = {}
    for run in runs:
        for name in ("DETAILED", "NET EXPENDITURES", "TOTAL FUNDING", "Authorization"):
            if run.text.startswith(name):
                said.setdefault(name, run)
    if len(said) != 4:
        return None
    top, period, to_date, first = (
        said[n] for n in ("DETAILED", "NET EXPENDITURES", "TOTAL FUNDING", "Authorization")
    )
    heading: list[list[Run]] = _rows(
        r for r in runs if r.left < first.left - 8 and r.top > top.top + LINE
    )
    lines: list[str] = [" ".join(r.text for r in row) for row in heading]
    of: list[int] = [
        n
        for n, line in enumerate(lines)
        if line.upper().startswith("FUNDING YEAR")
        or "".join(lines[n + 1 : n + 2]).startswith(INQUIRIES)
    ]
    if len(of) != 1:
        return None
    days: list[str] = [
        day.group()
        for run in sorted(runs)
        if period.left - 15 < run.left < to_date.left - 15
        and (day := re.match(r"\d\d?/\d\d?/\d{4}", run.text))
    ]
    if len(days) != 2:
        return None
    printed: str = lines[of[0]]
    by_year: bool = printed.upper().startswith("FUNDING YEAR")
    labels: list[tuple[float, str]] = [
        (row[0].top, " ".join(r.text for r in row))
        for row in _rows(
            r
            for r in runs
            if r.left >= first.left - 8
            and r.top > first.top - 4
            and not MONEY.fullmatch(r.text)
        )
    ]  # fmt: skip
    sums: list[dict[str, int]] = [{} for _ in labels]
    for run in runs:
        if run.top <= first.top - 4 or not MONEY.fullmatch(run.text):
            continue
        at: int = min(range(len(labels)), key=lambda n: abs(labels[n][0] - run.top))
        column: str = (
            "funds" if run.right < period.left + 10 else
            "period" if run.right < to_date.left + 5 else
            "to_date"
        )  # fmt: skip
        if abs(labels[at][0] - run.top) > 3.5:
            if cents(run.text):
                return None
            continue  # a 0.00 that no label is beside
        if column in sums[at]:
            return None
        sums[at][column] = cents(run.text)
    return Account(
        account_no,
        page_no,
        days[0],
        days[1],
        " ".join(lines[: of[0]]) or printed,
        " ".join(lines[of[0] + 1 :]),
        printed[len("Funding Year") :].strip()
        if by_year
        else printed.rpartition(" - FY ")[2]
        if " - FY " in printed
        else None,
        None if by_year else printed,
        [
            Sheet(label.replace(" & ", " and "), s.get("funds"), s.get("period"), s.get("to_date"))
            for (_, label), s in zip(labels, sums, strict=True)
        ],
    )


def _cells(
    runs: Sequence[Run], posted: Run, start: Run, end: Run
) -> tuple[list[list[tuple[Column, Run]]], list[str]]:
    """The lines of a page with the column of each run, and what fits no line.

    ``posted``, ``start`` and ``end`` are the headings of the days, ``runs`` what is below them.

    A name or a position too long for its column is broken, with its line beside the middle of it
    or its first part. The file has the parts one after the other, and they are put together.
    """

    def column(run: Run) -> Column:
        is_day: bool = DAY.fullmatch(run.text) is not None
        if run.left < posted.left - 12:
            return "document"
        if run.left < posted.left + 15:
            return "posted" if is_day else "nowhere"
        if run.left < start.left - 20:
            return "payee"
        if run.left < end.right + 2:
            if not is_day:
                return "class"
            return "start" if run.left < (start.left + end.left) / 2 else "end"
        return "amount" if MONEY.fullmatch(run.text) else "description"

    placed: list[tuple[Column, Run]] = [(column(r), r) for r in runs]
    amounts: list[float] = [r.top for c, r in placed if c == "amount"]
    whole: list[tuple[Column, Run]] = []
    broken: list[tuple[Column, Run, float]] = []
    n: int = 0
    while n < len(placed):
        kind, first = placed[n]
        m: int = n + 1
        while (
            m < len(placed)
            and placed[m][0] == kind
            and kind in {"payee", "description"}
            and not first.bold
            and LINE < placed[m][1].top - placed[m - 1][1].top < 8
        ):
            m += 1
        parts: list[Run] = [r for _, r in placed[n:m]]
        middle: float = (parts[0].top + parts[-1].top) / 2
        # a position is beside a name; what follows the description of a payment is not
        beside_name: bool = any(
            placed[at][0] == "payee"
            and min(abs(placed[at][1].top - y) for y in (first.top, middle)) < LINE
            for at in (n - 1, m)
            if 0 <= at < len(placed)
        )
        lines: int = sum(any(abs(top - r.top) < 1 for top in amounts) for r in parts)
        if m - n > 1 and lines < 2 and (kind == "payee" or beside_name):
            broken.append((kind, first._replace(text=" ".join(r.text for r in parts)), middle))
        else:
            whole += placed[n:m]
        n = m
    rows: list[list[tuple[Column, Run]]] = []
    for kind, run in sorted(whole, key=lambda of: of[1].top):
        if rows and run.top - rows[-1][0][1].top < LINE:
            rows[-1].append((kind, run))
        else:
            rows.append([(kind, run)])
    lost: list[str] = []
    for kind, run, middle in broken:
        beside: list[list[tuple[Column, Run]]] = [
            row
            for row in rows
            if all(c != kind for c, _ in row)
            and any(c == "amount" for c, _ in row)
            and min(abs(row[0][1].top - middle), abs(row[0][1].top - run.top)) < LINE
        ]
        if len(beside) == 1:
            beside[0].append((kind, run))
        else:
            lost.append(run.text)
    return [sorted(row, key=lambda of: of[1].left) for row in rows], lost


def _mail(
    page_no: int, runs: Iterable[Run], quarter: tuple[int, int]
) -> tuple[list[Mail], list[tuple[int, str]]]:
    """The lines of a page of a mail table below its heading, and what is unread."""
    found: list[Mail] = []
    unread: list[tuple[int, str]] = []
    rows: list[list[Run]] = _rows(runs)
    for above, below in pairwise([*rows]):
        if len(above) == 5 and len(below) == 1:  # from 2017 to 2019 one a page has its pieces lower
            above[2:2] = below
            rows.remove(below)
    for row in rows:
        figures: list[str] = []
        for run in reversed(row):
            if not FIGURE.fullmatch(text := run.text.replace(" ", "")):
                break
            figures.insert(0, text.replace(",", ""))
        office: str = " ".join(r.text for r in row[: len(row) - len(figures)])
        match figures:
            case [given, pieces, each, cost, a_head] if office and pieces.isdigit():
                found.append(
                    Mail(
                        page_no, quarter, office, cents(given), int(pieces), Decimal(each),
                        cents(cost), Decimal(a_head),
                    )
                )  # fmt: skip
            case [pieces, cost] if office and pieces.isdigit():
                found.append(
                    Mail(page_no, quarter, office, None, int(pieces), None, cents(cost), None)
                )
            case []:
                pass
            case _:
                unread.append((page_no, " | ".join(r.text for r in row)))
    return found, unread


def read_report(pages: Iterable[tuple[int, Sequence[Run], bool]]) -> Report:  # noqa: PLR0915
    """What the pages of a typeset report say, in their order.

    Of each its number, its text, and whether it is a picture: one among the offices could be a
    balance sheet, and the lines after it are then counted to the office before. It is ``unread``.
    """
    report: Report = Report([], [], [], [], [], [], [])
    number, title = "", ""
    group: list[Line] = []
    """The lines since the last printed sum. Those of pay are of people first and then, again and as
    the sum adds them up, of the classes of pay."""
    classes: list[int] = []
    """Which of the group are set in from the others, as the classes of pay are since 2021."""
    voucher: Line | None = None
    """The last line of a document in the account: the next kind of expense can go on with it."""
    detail: list[str] = []

    def told() -> None:
        """Give the last line the lines without an amount that came after it."""
        if detail:
            group[-1] = group[-1]._replace(detail=" ".join(detail))
            detail.clear()

    def close(kind: str | None) -> tuple[int, int]:
        """Carry the group over, with the kind of its sum; how many lines it has, and their sum."""
        told()
        is_pay: bool = kind in {"Personnel Compensation", "Net Payroll Expenses"} or (
            kind is None and not any(line.document for line in group)
        )
        lines: list[Line] = []
        vouchers: list[Line] = [
            line for line in group if line.document and not PAY.search(line.description or "")
        ]
        # a voucher among the pay that is taken back there is of a kind without a sum of its own
        is_void: bool = is_pay and sum(line.cents for line in vouchers) == 0
        for n, line in enumerate(group):
            # a name with a position and nothing else is a person, also where pages are out of order
            is_bare: bool = bool(line.payee) and not (
                line.document or line.posted or line.start or line.end
            )
            if is_bare or (is_pay and classes and n not in classes and not line.document):
                position: str = line.description or ""
                worked = WORKED.search(position)
                report.salaries.append(
                    Salary(
                        line.account_no,
                        line.page_no,
                        line.payee,
                        (position[: worked.start()] if worked else position).strip() or None,
                        position[worked.start() :] if worked else None,
                        line.cents,
                    )
                )
            else:
                lines.append(line._replace(kind=None if is_void and line in vouchers else kind))
        report.lines.extend(lines)
        if kind == "Personnel Compensation":
            lines = [*group]
        group.clear()
        classes.clear()
        return sum(line.cents for line in lines), len(lines)

    for page_no, runs, is_picture in pages:
        heads: list[Run] = [r for r in runs if r.text.startswith("DOCUMENT NO")]
        days: list[Run] = [
            r
            for name in ("POSTED", "START", "END")
            for r in runs
            if heads and r.text == name and 0 <= r.top - heads[0].top < HEADING
        ]
        if not heads or len(days) != 3:
            is_summary: bool = any(
                r.text.startswith(("APPROPRIATION TITLE", "FUNDING ADJUSTMENTS")) for r in runs
            )
            if is_summary and not report.accounts:  # a second part begins with it again
                found, number, title, left = _summary(page_no, runs, number, title)
                report.appropriations.extend(found)
                report.unread.extend(left)
            mail: list[tuple[Run, re.Match[str]]] = [
                (run, of) for run in runs if (of := MAIL.match(run.text))
            ]
            for run, of in mail:
                posted, left = _mail(
                    page_no, (r for r in runs if r.top > run.top), (int(of[1]), int(of[2]))
                )
                report.mail.extend(posted)
                report.unread.extend(left)
            if report.accounts and is_picture:
                report.unread.append((page_no, "a picture"))
            elif (
                report.accounts
                and not (is_summary or mail)
                and any(MONEY.fullmatch(r.text) for r in runs)
            ):
                report.unread.append((page_no, "dollars without the headings of the lines"))
            continue
        above: list[Run] = [r for r in runs if r.top < heads[0].top - LINE]
        if any(r.text.startswith("NET FUNDS") for r in above):
            close(None)
            account: Account | None = _sheet(len(report.accounts) + 1, page_no, above)
            if account is None:
                raise ValueError(f"page {page_no}: a balance sheet unlike the others")
            report.accounts.append(account)
            voucher = None
        elif not report.accounts:
            raise ValueError(f"page {page_no}: lines before the first balance sheet")
        account_no: int = len(report.accounts)
        rows, lost = _cells([r for r in runs if r.top > days[1].top + 3], *days)
        report.unread.extend((page_no, text) for text in lost)
        for row in rows:
            shown: str = " ".join(run.text for _, run in row)
            if MARGIN.fullmatch(shown):
                continue
            by: defaultdict[Column, list[str]] = defaultdict(list)
            for column, run in row:
                if column != "document" or not re.fullmatch(r"\d\.00", run.text):
                    by[column].append(run.text)  # else a mark of the typesetter's in the margin
            said: dict[Column, str] = {c: " ".join(texts) for c, texts in by.items()}
            amount: int | None = cents(said["amount"]) if len(by["amount"]) == 1 else None
            single: bool = all(len(t) == 1 for c, t in by.items() if c != "description" and t)
            if not said:
                continue
            printed: str = " ".join(t for c, t in said.items() if c != "amount")
            is_sum: bool = printed == "NET PAYROLL EXPENSES" or any(r.bold for _, r in row)
            if is_sum and printed.upper() in SUMMED and amount is not None:
                kind: str = SUMMED[printed.upper()]
                report.subtotals.append(Subtotal(account_no, page_no, kind, amount, *close(kind)))
            elif not single or "nowhere" in said:
                report.unread.append((page_no, shown))
            elif amount is None:
                if said.keys() == {"description"} and group:
                    detail.append(said["description"])
                else:
                    report.unread.append((page_no, shown))
            else:
                told()
                text: str = " ".join(said[c] for c in ("class", "description") if c in said)
                follows: Line | None = (
                    voucher
                    if said.keys() <= {"class", "description", "start", "end", "amount"}
                    and not PAY.search(text)
                    else None
                )
                line: Line = Line(
                    account_no, page_no, None, 1 if "document" in said else None,
                    said.get("document"), said.get("posted"), said.get("payee"),
                    said.get("start"), said.get("end"),
                    text or None, None, amount,
                )  # fmt: skip
                if "class" in said:
                    classes.append(len(group))
                if follows:
                    line = follows._replace(
                        page_no=page_no,
                        document_line_no=(follows.document_line_no or 0) + 1,
                        start=line.start or follows.start,
                        end=line.end or follows.end,
                        description=line.description,
                        cents=amount,
                    )
                group.append(line)
                if line.document:
                    voucher = line
    close(None)
    return report
