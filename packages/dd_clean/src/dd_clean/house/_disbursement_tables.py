"""The tables a Statement of Disbursements prints before and after its offices.

No CSV has them. ``read_accountability``, ``read_appropriations`` and ``read_receipts`` take the
pages before the offices, the other readers those after, all as the text pypdf gives: a printed row
a line, its cells in order. Each hands back the rows with their page and the lines it could not
read. Like ``read_book`` it reads what is printed and nothing else; whether the rows add up is for
the caller to check.
"""

import re
from collections.abc import Iterable, Sequence
from datetime import date, datetime
from decimal import Decimal
from typing import Final, Literal, NamedTuple

type Page = tuple[int, str]
type Mail = Literal["mailings", "communications", "both"]


class Accountability(NamedTuple):
    """The Statement of Accountability of a quarter. ``None`` is a line it does not have."""

    page_no: int
    period_start: date
    period_end: date
    opening_balance_usd: Decimal
    appropriations_usd: Decimal
    receipts_usd: Decimal
    available_usd: Decimal
    disbursements_usd: Decimal
    architect_usd: Decimal | None
    lapsed_usd: Decimal | None
    deposited_usd: Decimal
    total_disbursed_usd: Decimal
    closing_balance_usd: Decimal


class Appropriation(NamedTuple):
    """A line of the Summary of Transactions by Appropriations; the last is ``Total``."""

    page_no: int
    period_start: date
    appropriation: str
    available_years: str
    """``2026``, ``2026/2027`` or ``no year``; empty where none is printed."""
    opening_balance_usd: Decimal
    transfers_usd: Decimal | None
    """What came in, less what went out. ``None``, as the next, for a cell left blank."""
    net_disbursements_usd: Decimal | None
    closing_balance_usd: Decimal


class Receipt(NamedTuple):
    """A line of the Summary of General Fund Receipts; the last is the total."""

    page_no: int
    period_start: date
    kind: Literal["miscellaneous", "gift", "total"]
    member_name: str
    """Who gave part of the salary back. Empty but for a gift, and for one without a name."""
    amount_usd: Decimal


class Allowance(NamedTuple):
    """A Member's allowance of a year."""

    page_no: int
    allowance_year: int
    amends: str
    """``2017Q3`` or ``2016``, what an amended table corrects; empty for the quarter's own."""
    member_name: str
    state: str
    district: str
    amount_usd: Decimal


class Mailing(NamedTuple):
    """A Member's mass mailings or communications of a quarter. ``None`` is a cell left blank."""

    page_no: int
    kind: Mail
    period_start: date
    period_end: date
    member_name: str
    pieces: int | None
    pieces_per_address: Decimal
    cost_usd: Decimal | None
    cost_per_address_usd: Decimal


class Excluded(NamedTuple):
    """Who was paid in an earlier quarter and left out of its book."""

    page_no: int
    period_start: date
    payee_name: str


class Citation(NamedTuple):
    """A page of the book that the index of officers and employees gives for a name."""

    page_no: int
    entry_no: int
    """Place of the name in the index from 1: it has a row for each page given."""
    employee_name: str
    cited_printed_page: int


class Found[R](NamedTuple):
    """What a reader finds: no rows and no page where the book has no such table."""

    first_page: int
    last_page: int
    rows: Sequence[R]
    unread: list[str]
    """``<page>: <line>`` of each line that is no row, heading or furniture."""


_PLAIN: Final = {
    ord("\N{RIGHT SINGLE QUOTATION MARK}"): "'",
    ord("\N{LEFT SINGLE QUOTATION MARK}"): "'",
    ord("\N{LEFT DOUBLE QUOTATION MARK}"): '"',
    ord("\N{RIGHT DOUBLE QUOTATION MARK}"): '"',
    ord("\N{EN DASH}"): "-",
    ord("\N{EM DASH}"): "-",
}
_FURNITURE: Final = re.compile(r"VerDate .*|\d+|\(?[IVXL]+\)?|'")
_DATE: Final = r"(?:Jan|Feb|Mar|Apr|May|June?|July?|Aug|Sep|Oct|Nov|Dec)[a-z]*\.? \d{1,2}"
_DAY: Final = rf"{_DATE}, ?\d{{4}}"
_PERIOD: Final = re.compile(
    rf"(?:FROM )?({_DATE})(, ?\d{{4}})? ?(?:-|TO) ?({_DATE})(, ?\d{{4}}).*", re.IGNORECASE
)
_USD: Final = re.compile(
    r"(\()? ?(?:\$ ?)?(\()? ?(\d[\d,]*[.,]\d\d?(?!\d)|\.\d\d|(?<=\$ )\d{1,3}(?:,\d{3})+)(?: ?\))?"
)
"""``$ 1,234.56``, ``(1,234.56)``, ``($ 1,234.56)``; misprinted ``28,384,57`` and ``875.0``; of
2025 Q4 ``$ 2,101,911,000``."""
_YEARS: Final = re.compile(r"(?:^| )(?:(\d{4}(?:/\d{4})?)|\((no year)\)):?$")


def lines(text: str) -> list[str]:
    """The lines of a page that are not blank, in plain marks and single spaces."""
    return [
        plain
        for line in text.translate(_PLAIN).split("\n")
        if (plain := re.sub(r"\s+", " ", line).strip())
    ]


def _usd(printed: re.Match[str]) -> Decimal:
    whole, _, cents = re.sub(r",(?=\d\d?$)", ".", printed[3]).partition(".")
    amount = Decimal(f"{whole.replace(',', '') or 0}.{cents or 0}")
    return -amount if printed[1] or printed[2] else amount


def _period(line: str) -> tuple[date, date] | None:
    """The days of ``July 1 - September 30, 2017 - AMENDED``, one year or two."""
    if not (found := _PERIOD.fullmatch(line)):
        return None
    first_date, first_year, last_date, year = found.groups()
    first, last = (
        datetime.strptime(  # noqa: DTZ007
            re.sub(r"^([a-z]{3})[a-z]*\.? (\d+), ?", r"\1 \2 ", day, flags=re.IGNORECASE),
            "%b %d %Y",
        ).date()
        for day in (f"{first_date}{first_year or year}", f"{last_date}{year}")
    )
    return first, last


class _Statement(NamedTuple):
    """The lines under one of the three headings before the offices."""

    kind: Literal["accountability", "summary", "receipts"]
    first_day: date
    last_day: date
    lines: list[tuple[int, str, list[Decimal]]]
    """Page, the words of the line and its amounts."""


def _statements(pages: Iterable[Page]) -> list[_Statement]:
    """The statements in order. The first tells the quarter, the others are of the same."""
    found: list[_Statement] = []
    days: tuple[date, date] | None = None
    inside = False
    for page_no, text in pages:
        for line in lines(text):
            if period := _period(line):  # above the Statement of Accountability
                days, inside = period, False
            elif days and line.startswith(("STATEMENT OF ACC", "SUMMARY OF TR", "SUMMARY OF GEN")):
                kind = (
                    "accountability"
                    if line.startswith("STATEMENT")
                    else "summary"
                    if line.startswith("SUMMARY OF TR")
                    else "receipts"
                )
                found.append(_Statement(kind, *days, []))
                inside = True
            elif inside and not _FURNITURE.fullmatch(line):
                plain: str = re.sub(
                    r"(?:\.{2,}|\N{HORIZONTAL ELLIPSIS})[. \N{HORIZONTAL ELLIPSIS}]*", " ", line
                )
                words: str = re.sub(r"[ $]+", " ", _USD.sub(" ", plain)).strip()
                amounts: list[Decimal] = [_usd(amount) for amount in _USD.finditer(plain)]
                found[-1].lines.append((page_no, words, amounts))
    return found


def read_accountability(pages: Iterable[Page]) -> Found[Accountability]:
    """The Statement of Accountability of the quarter, in 2011 Q1 after that of the one before.

    Its labels and amounts can stand in two blocks: the amounts are given to the labels in order.
    """
    rows: list[Accountability] = []
    unread: list[str] = []
    seen: list[int] = []
    for kind, first_day, last_day, printed in _statements(pages):
        if kind != "accountability" or not printed:
            continue
        seen.append(printed[0][0])
        labels: list[str] = [words for _, words, _ in printed]
        given: list[str] = [
            name
            for name, label in (
                ("opening", r"Unexpended balance"),
                ("appropriations", r"Appropriations|.*Continuing Resolution"),
                ("receipts", r"the Treasury"),
                ("added", r"the Treasury"),  # the two before, without a label
                ("available", r"Total funds available"),
                ("disbursements", r"Disbursements for salaries"),
                ("architect", r"Architect of the Capitol"),
                ("lapsed", r"general fund of the Treasury"),
                ("deposited", r"Deposited in general fund"),
                ("disbursed", r"Total funds disbursed"),
                ("closing", r"Unexpended balance"),
            )
            if any(re.match(label, words, re.IGNORECASE) for words in labels)
        ]
        amounts: list[Decimal] = [amount for _, _, found in printed for amount in found]
        if len(given) != len(amounts) or len({*given} - {"architect", "lapsed"}) != 9:
            unread.append(f"{seen[-1]}: {' '.join(labels)}")
            continue
        of: dict[str, Decimal] = dict(zip(given, amounts, strict=True))
        rows.append(
            Accountability(
                seen[-1],
                first_day,
                last_day,
                of["opening"],
                of["appropriations"],
                of["receipts"],
                of["available"],
                of["disbursements"],
                of.get("architect"),
                of.get("lapsed"),
                of["deposited"],
                of["disbursed"],
                of["closing"],
            )
        )
    return Found(min(seen, default=0), max(seen, default=0), rows, unread)


def read_appropriations(pages: Iterable[Page]) -> Found[Appropriation]:
    """The Summary of Transactions by Appropriations under each Statement of Accountability.

    A line has four amounts, and a label that can run over several lines; its appropriation is that
    of the line above where only years are printed. Books to 2010 Q3 leave cells blank: two amounts
    are the balances, three have the disbursements between them, or the transfer where all there
    was lapsed and 0.00 is left. Books to 2011 Q1 print what left as a transfer above zero, before
    the disbursements: it gets a minus here.
    """
    rows: list[Appropriation] = []
    unread: list[str] = []
    seen: list[int] = []
    for kind, first_day, _, printed in _statements(pages):
        if kind != "summary":
            continue
        # the column headings end with the day of the closing balance, a date or none of two
        start: int = next(
            (n for n, (_, words, _) in enumerate(printed) if re.search(rf"{_DAY}$", words)), 0
        )
        heading: str = " ".join(words for _, words, _ in printed[: start + 1])
        outgoing: bool = 0 <= heading.find("Net ") < heading.find("Transfers")
        appropriation = label = ""
        amounts: list[Decimal] = []
        for n, (page_no, words, found) in enumerate(printed[start + 1 :], start + 1):
            years: re.Match[str] | None = _YEARS.search(label)
            if (
                words
                and label
                and not amounts
                and (years or label.endswith(":"))
                and not (re.fullmatch(r"\(no year\):?", words))
            ):
                appropriation, label = label.strip(" :"), ""
            label = f"{label} {words}".strip()
            amounts += found
            seen.append(page_no)
            # a line ends with its fourth amount, or where the next one begins
            if len(amounts) < 4 and (
                not amounts or (n + 1 < len(printed) and not printed[n + 1][1])
            ):
                continue
            if years := _YEARS.search(label):
                appropriation = label[: years.start()].strip(" :") or appropriation
            else:
                appropriation = label.strip(" :")
            transfers = net = None
            match amounts:
                case [opening, closing]:
                    pass
                case [opening, moved, closing] if moved == opening and not closing:
                    transfers = -moved
                case [opening, net, closing]:
                    pass
                case [opening, one, other, closing]:
                    net, transfers = (one, -other) if outgoing else (other, one)
                case _:
                    unread.append(f"{page_no}: {label} {' '.join(map(str, amounts))}")
                    label, amounts = "", amounts[:0]
                    continue
            held: str = (years[1] or years[2]) if years else ""
            rows.append(
                Appropriation(
                    page_no, first_day, appropriation, held, opening, transfers, net, closing
                )
            )
            label, amounts = "", amounts[:0]
    return Found(min(seen, default=0), max(seen, default=0), rows, unread)


def read_receipts(pages: Iterable[Page]) -> Found[Receipt]:
    """The Summary of General Fund Receipts and Gifts: what came in, and each Member's gift."""
    rows: list[Receipt] = []
    unread: list[str] = []
    seen: list[int] = []
    for kind, first_day, _, printed in _statements(pages):
        unnamed: list[Decimal] = []
        for page_no, words, amounts in printed if kind == "receipts" else []:
            seen.append(page_no)
            match amounts:
                case [amount] if not words:  # the sum of the gifts, and before it those unnamed
                    unnamed.append(amount)
                case [amount] if words.startswith("Total"):
                    rows += [
                        Receipt(page_no, first_day, "gift", "", gift)
                        for gift in unnamed[:-1]
                        if gift
                    ]
                    rows.append(Receipt(page_no, first_day, "total", "", amount))
                case [amount] if words.startswith("Miscellaneous"):
                    rows.append(Receipt(page_no, first_day, "miscellaneous", "", amount))
                case [amount]:
                    member: str = words.removesuffix(" .")
                    rows.append(Receipt(page_no, first_day, "gift", member, amount))
                case _ if not words.startswith(("UNITED STATES", "Gifts to United States")):
                    unread.append(f"{page_no}: {words}")
                case _:
                    pass
    return Found(min(seen, default=0), max(seen, default=0), rows, unread)


def read_allowances(pages: Iterable[Page]) -> Found[Allowance]:
    """The Members' Representational Allowances, after a page with the formula.

    A book can add a table that amends an earlier one: its heading, or that of its formula, says so.
    The islands get their postal code: some books print NMI, and many the old AQ of American Samoa.
    """
    rows: list[Allowance] = []
    unread: list[str] = []
    seen: list[int] = []
    amends = ""
    for page_no, text in pages:
        printed: list[str] = lines(text)
        if "MEMBERS' REPRESENTATIONAL ALLOWANCE" in "".join(printed[:4]):
            amended: list[tuple[date, date] | None] = [
                _period(line) for line in printed[:4] if line.endswith("AMENDED")
            ]
            amends = "amended" if amended else ""
            if amended and (period := amended[0]):
                amends = f"{period[0].year}Q{(period[0].month + 2) // 3}"
            # the heading of an amended table can follow on the same page
        year = 0
        for line in printed:
            if title := re.fullmatch(
                r"(\d{4}) Members' Representational Allowance(?: \(Continued\)| - Amended)?", line
            ):
                year = int(title[1])
                amends = str(year) if line.endswith("Amended") else amends
                seen.append(page_no)
            elif row := re.fullmatch(
                r"(.+?),? ([A-Z]{2,3}) ?-? ?(\d{1,2}|CM) ?(\$ ?\d[\d,]*(?:\.\d\d)?|\d[\d,]*\.\d\d)",
                line,
            ):
                if not year:  # no heading above it on the page, so of no known year
                    unread.append(f"{page_no}: {line}")
                    continue
                rows.append(
                    Allowance(
                        page_no,
                        year,
                        amends,
                        row[1].rstrip("*"),
                        {"NMI": "MP", "AQ": "AS"}.get(row[2], row[2]),
                        row[3].zfill(2),
                        Decimal(re.sub(r"[$, ]", "", row[4])),
                    )
                )
            elif year and not _FURNITURE.fullmatch(line) and not line.startswith("Name State Dist"):
                unread.append(f"{page_no}: {line}")
    return Found(min(seen, default=0), max(seen, default=0), rows, unread)


def read_mailings(pages: Iterable[Page]) -> Found[Mailing]:
    """The Summary Tabulations of Mass Mailings and of Mass Communications, one table to 2011 Q1.

    The tables of the quarter come first, then those of earlier ones for the Members they amend.
    """
    amount = r"-?\d[\d,]*(?:\.\d+)?|-?\.\d+"
    rows: list[Mailing] = []
    unread: list[str] = []
    seen: list[int] = []
    kinds: Final[dict[str, Mail]] = {
        "Mass Mailings": "mailings",
        "Mass Communications": "communications",
        "Mass Mailings and Communications": "both",
    }
    for page_no, text in pages:
        printed: list[str] = lines(text)
        kind: Mail | None = None
        period: tuple[date, date] | None = None
        inside = False
        for line in printed:
            if line.startswith("Summary Tabulation of "):
                kind = kinds.get(line.removeprefix("Summary Tabulation of "))
                seen.append(page_no)
            elif not inside:
                period = period or _period(line)
                inside = (
                    bool(seen) and seen[-1] == page_no and line.startswith("U.S. Representative")
                )
            elif (
                (
                    row := re.fullmatch(rf"(.+?) ({amount}) ({amount}) ({amount}) ({amount})", line)
                    # four decimals, two, four: what is left tells which is missing
                    or re.fullmatch(
                        r"(.+?)(?: (\d[\d,]*))? (\d+\.\d{4})(?: (\d[\d,]*\.\d\d))? (\d+\.\d{4})",
                        line,
                    )
                )
                and kind
                and period
            ):
                pieces, per_address, cost, cost_per_address = (
                    Decimal(cell.replace(",", "")) if cell else None for cell in row.groups()[1:]
                )
                if per_address is None or cost_per_address is None or (pieces or 0) % 1:
                    unread.append(f"{page_no}: {line}")
                    continue
                rows.append(
                    Mailing(
                        page_no,
                        kind,
                        *period,
                        re.sub(r"^Hon\w+ ", "", row[1]),
                        None if pieces is None else int(pieces),
                        per_address,
                        cost,
                        cost_per_address,
                    )
                )
            elif not re.fullmatch(
                r"(?: ?(?:Average|No\.|Cost|Distributed|Per|Household|Address|Total))+|\d+|'", line
            ):
                unread.append(f"{page_no}: {line}")
    return Found(min(seen, default=0), max(seen, default=0), rows, unread)


def read_excluded(pages: Iterable[Page]) -> Found[Excluded]:
    """The Listing of Excluded Information From Previous Statement of Disbursements, one page."""
    for page_no, text in pages:
        printed: list[str] = lines(text)
        if "Listing of Excluded Information" not in printed:
            continue
        period = next(filter(None, map(_period, printed)), None)
        last: int = next(
            (n for n, line in enumerate(printed) if line.endswith("specific transactions.")), 0
        )
        if not period or not last:
            return Found(page_no, page_no, [], [f"{page_no}: {' '.join(printed)}"])
        payees: list[str] = [
            line
            for line in printed[last + 1 :]
            if not _FURNITURE.fullmatch(line) and line != "No witnesses during the period."
        ]
        return Found(page_no, page_no, [Excluded(page_no, period[0], p) for p in payees], [])
    return Found(0, 0, [], [])


def read_index(pages: Iterable[Page]) -> Found[Citation]:
    """The Alphabetical Index of House Officers and Employees, a row a name and page.

    A name, leader dots and its pages, which can go on for lines: while one ends in a comma.
    The dot of a last initial cannot be told from the leader dots, and goes with them.
    """
    rows: list[Citation] = []
    unread: list[str] = []
    seen: list[int] = []
    entry_no = 0
    wrapped = employee = pages_held = ""
    for page_no, text in pages:
        printed: list[str] = lines(text)
        start: int = next(
            (n for n, line in enumerate(printed) if line.startswith("NAME PAGE NAME PAGE")), -1
        )
        if start < 0:
            continue
        seen.append(page_no)
        for line in printed[start + 1 :]:
            if line.startswith("VerDate "):
                continue
            cited: str = line
            if not (pages_held.endswith(",") and re.fullmatch(r"(?:\d+, ?)*\d+,?", line)):
                # a long name has its dots and pages on the next line
                entry = re.fullmatch(r"(.*?)[ .]+((?:\d+, ?)*\d+,?)", f"{wrapped}{line}")
                if not entry:
                    unread += [f"{page_no}: {wrapped}"] if wrapped else []
                    wrapped = line
                    continue
                employee, cited = entry.groups()
                wrapped = ""
                entry_no += 1
            pages_held = cited
            rows += [
                Citation(page_no, entry_no, employee, int(page))
                for page in cited.split(",")
                if page.strip()
            ]
    unread += [f"{max(seen)}: {wrapped}"] if wrapped else []
    return Found(min(seen, default=0), max(seen, default=0), rows, unread)
