"""The lines of a printed Statement of Disbursements, read from the text of its pages.

Up to 2015 Q4 the book is all there is. ``read_book`` takes the text pypdf gives of each page, a
printed line a line in reading order, its columns kept apart by the dot leaders. It returns what
the CSVs of later quarters hold: the lines, the summary before them and the totals, each with its
headings. It reads what is printed and nothing else: a line it cannot read it hands back as such,
and whether the lines add up to the printed totals is for the caller to check.
"""

import re
from collections.abc import Iterable
from typing import Final, Literal, NamedTuple

type Kind = Literal["transaction", "summary", "total"]
type TotalOf = Literal["", "office", "program", "object_class"]


class Entry(NamedTuple):
    """A printed line of an office. What it does not have is empty."""

    line_no: int
    """Its place among the entries of the book from 1."""
    page_no: int
    kind: Kind
    appropriation: str
    organization: str
    program: str = ""
    object_class: str = ""
    total_of: TotalOf = ""
    day: str = ""
    """``07-23``: the year is not printed."""
    code: str = ""
    voucher: str = ""
    payee: str = ""
    start: str = ""
    """``07/23/09``."""
    end: str = ""
    description: str = ""
    amount: str = ""
    year_to_date: str = ""
    """Of a summary line or total; empty in those of the lines."""


class Book(NamedTuple):
    """What ``read_book`` finds."""

    first_page: int
    """Of the body, the part with the offices; 0 if the book has none."""
    last_page: int
    entries: list[Entry]
    unread: list[str]
    """``<page>: <line>`` of each line of the body that is no entry, heading or furniture."""


_PLAIN: Final = {
    ord("\N{RIGHT SINGLE QUOTATION MARK}"): "'",
    ord("\N{LEFT SINGLE QUOTATION MARK}"): "'",
    ord("\N{DOUBLE PRIME}"): '"',
    ord("\N{LEFT DOUBLE QUOTATION MARK}"): '"',
    ord("\N{RIGHT DOUBLE QUOTATION MARK}"): '"',
    ord("\N{EN DASH}"): "-",
    ord("\N{EM DASH}"): "-",
}
"""The typesetter's marks as the CSVs have them: a minus is an en dash up to 2010 Q3."""
HEAD: Final = "DATE VOUCHER NO. PAYEE SERVICE DATES DESCRIPTION YTD AMOUNT QUARTERLY AMOUNT"
"""The column headings of each page of the body."""
_FURNITURE: Final = re.compile(rf"VerDate .*|STATEMENT OF DISBURSEMENTS|{HEAD}|\d+|\(1\)")
_LEADER: Final = re.compile(r"(?: ?\.{4,}| \.{2,3}(?= |$)| *\t)+ ?")
"""Dots that fill a column. A name can end in two: ``DISTRICT OFFICE MANAGER..``."""
_USD: Final = r"-?(?:\d{1,3}(?:,\d{3})+|\d*)\.\d\d"
_TOTAL: Final = re.compile(rf"([^\t]+) TOTALS: ({_USD})(?: ({_USD}))?")
_SUMMARY: Final = re.compile(rf"([^\t]+)\t({_USD}) ({_USD})")
_DAY: Final = r"\d\d/\d\d/\d\d"
_LINE: Final = re.compile(
    r"(?:(\d\d-\d\d) )?(?:([A-Z][A-Z0-9]) (\S*\d\S*)(?: |(?=\t))|(AP|AR|GL)(?: |(?=\t)))?([^\t]*)\t"
    rf"(?:({_DAY})(?: ({_DAY}))?(?: |(?=\t)))?([^\t]*)\t({_USD})"
)
"""Date, code and voucher, any of which can lack; payee; service dates; description; amount. Two
lines have one date (2012Q3, 2014Q3): it stands in the column of the first."""
_OFFICE: Final = re.compile(r"(?:FISCAL YEAR )?\d{4} [^\t]+")
_CONTINUED: Final = re.compile(r" ?-+ ?Con\.?$")


class _Body(NamedTuple):
    """The pages of a book with the offices."""

    first_page: int
    last_page: int
    printed: list[tuple[int, str]]
    """Page and text of each line that is not furniture, a tab for each leader."""
    repeated: dict[int, list[str]]
    """The headings a page repeats, by the place in ``printed`` of the line after them."""


def _body(pages: Iterable[tuple[int, str]]) -> _Body:
    """The run of pages with the printer's ``VerDate`` line, from the first with ``HEAD`` on."""
    printed: list[tuple[int, str]] = []
    repeated: dict[int, list[str]] = {}
    first = last = 0
    for page_no, text in pages:
        lines: list[str] = [line.strip() for line in text.split("\n")]
        if not first and HEAD not in lines:
            continue
        if not any(line.startswith("VerDate ") for line in lines):
            break
        first, last = first or page_no, page_no
        for line in lines:
            if not line or _FURNITURE.fullmatch(line):
                continue
            told: str = _LEADER.sub("\t", line.translate(_PLAIN))
            if _CONTINUED.search(told):
                repeated.setdefault(len(printed), []).append(_CONTINUED.sub("", told))
            else:
                printed.append((page_no, told))
    return _Body(first, last, printed, repeated)


def _total_of(
    printed: list[tuple[int, str]],
    at: int,
    *,
    inside: TotalOf,
    organization: str,
    program: str,
    object_class: str,
) -> TotalOf:
    """What the total in line ``at`` adds up, empty if that is not to be told."""
    label, _, amounts = printed[at][1].partition(" TOTALS: ")
    summed: bool = " " in amounts
    if label == "OFFICE":
        return "office"
    if inside == "object_class":
        return "object_class" if label == object_class else ""
    if inside == "program" and label == object_class and not summed:
        # the second total of the class, or the program's where that is called as its class
        same: list[int] = [
            n
            for n in range(max(at - 8, 0), min(at + 8, len(printed)))
            if printed[n][1].startswith(f"{label} TOTALS: ")
        ]
        second_half: bool = same.index(at) * 2 >= len(same)
        return "program" if label == program and second_half else "object_class"
    if inside == "program" and not program and organization.endswith(f" {label}"):
        return "office"
    if inside == "program" or label == program:
        return "program"
    return "office" if inside == "office" and summed else ""


def read_book(pages: Iterable[tuple[int, str]]) -> Book:
    """The entries of a book, from the number and text of its ``pages`` in order.

    An office is set as
    ``{program {summary line} total} office total {program {class {line} total} total} office
    total`` under its name, and the first of an appropriation under the appropriation's name. Names
    are the House's own and change, so a heading is known by its place in that order, as is a total
    printed under another name than its heading. Left-hand pages repeat the appropriation and the
    office with ``-Con.``, which must be those being read. Where two appropriations of an office are
    set as one, every total is printed once for each, one below the other.
    """
    first, last, printed, repeated = _body(pages)
    entries: list[Entry] = []
    unread: list[str] = []
    appropriation = organization = program = object_class = ""
    inside: TotalOf = ""
    for at, (page_no, line) in enumerate(printed):
        unread += [
            f"{page_no}: {name}-Con."
            for name in repeated.get(at, [])
            if name not in (appropriation, organization)
        ]
        here = Entry(len(entries) + 1, page_no, "total", appropriation, organization)
        if total := _TOTAL.fullmatch(line):
            summed: bool = total[3] is not None
            of: TotalOf = _total_of(
                printed,
                at,
                inside=inside,
                organization=organization,
                program=program,
                object_class=object_class,
            )
            if of == "program" and not program:  # no heading: its total names it
                program = total[1]
                for n in range(len(entries) - 1, -1, -1):
                    if entries[n].program or entries[n].kind != "summary":
                        break
                    entries[n] = entries[n]._replace(program=program)
            match of:
                case "":
                    unread.append(f"{page_no}: {line}")
                    continue
                case "object_class":
                    inside = "program"
                case "program":
                    inside = "office" if inside else ""
                case "office":
                    inside = "office" if summed else ""
            entries.append(
                here._replace(
                    program="" if of == "office" else program,
                    object_class=object_class if of == "object_class" else "",
                    total_of=of,
                    amount=total[3] or total[2],
                    year_to_date=total[2] if summed else "",
                )
            )
        elif (summary := _SUMMARY.fullmatch(line)) and inside in ("office", "program"):
            if inside == "office":
                inside, program = "program", ""
            entries.append(
                here._replace(
                    kind="summary",
                    program=program,
                    object_class=summary[1],
                    amount=summary[3],
                    year_to_date=summary[2],
                )
            )
        elif (found := _LINE.fullmatch(line)) and inside == "object_class":
            day, code, voucher, alone, payee, start, end, description, amount = found.groups("")
            entries.append(
                here._replace(
                    kind="transaction",
                    program=program,
                    object_class=object_class,
                    day=day,
                    code=code or alone,
                    voucher=voucher,
                    payee=payee.removesuffix(" ."),
                    start=start,
                    end=end,
                    description=description.removesuffix(" ."),
                    amount=amount,
                )
            )
        elif "\t" in line:
            unread.append(f"{page_no}: {line}")
        elif _OFFICE.fullmatch(line):
            organization, program, object_class, inside = line, "", "", "office"
        elif not inside or (at + 1 < len(printed) and _OFFICE.fullmatch(printed[at + 1][1])):
            appropriation, organization, program, object_class, inside = line, "", "", "", ""
        elif inside == "office":
            program, object_class, inside = line, "", "program"
        elif inside == "program" or entries[-1].object_class != object_class:
            object_class, inside = line, "object_class"
        else:
            unread.append(f"{page_no}: {line}")
    return Book(first, last, entries, unread)
