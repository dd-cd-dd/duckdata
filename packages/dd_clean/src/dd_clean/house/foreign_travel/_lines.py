"""What the rows of a report say: whose travel, where, when and for how much.

A name stands once, above or beside the countries the person went to; a cost without a name, such as
``Commercial airfare``, stands under the person or the delegation it was for; and a heading over
both says which visit it was. So each row is read with those above it. Days are printed without
their year, which is taken from the period in the report's heading.
"""

import re
from calendar import monthrange
from collections.abc import Sequence
from datetime import date, timedelta
from typing import Final, Literal, NamedTuple

from dd_clean.house.foreign_travel._texts import MONTHS, TOTAL, Period, Row

type LineKind = Literal["visit", "cost"]
type BodyKind = Literal["committee", "delegation", "other"]

_COST: Final = re.compile(
    r"\b(?:air ?fa\w*|air\w*|transp\w*|trans|aircraft|misc|miscell\w*|costs?|expen\w*|taxi\w*|"
    r"train|"
    r"per diem|lodging|hotel|interpret\w*|translat\w*|representation\w*|bus|rental|cars?|ticket|"
    r"flight|gifts?|tax|taxes|parking|interest|treasury|funds?|meals?|fee|charter|military|milair|"
    r"commercial|commerical|return\w*|refund\w*|embassy|staffdel|codel|deleg\w*|meeting|fsn|"
    r"control rooms?|control officers|conference room|lounge|cell phones?|network adapter|water|"
    r"additional|support|fuel|mileage|ot|overtime|telephone|rail|operations|"
    r"extra class|m\+ie|arcraft|"
    r"luncheon|breakfast|dinner|reception|currency|seminar)\b",
    re.IGNORECASE,
)
"""Words of a cost, and of no person's name."""
_VISIT: Final = re.compile(
    r"(?P<visit>(?:visit|travel|codel|staf+e?del)\b.*?)(?:: |; |--)"
    r"(?P<who>(?:Hon|Mr|Ms|Mrs|Dr)\. .*|[A-Z][\w.]* (?:[A-Z][\w.]* )?[A-Z]\w+)",
    re.IGNORECASE,
)
"""A heading and a person in one label."""
_STAY: Final = re.compile(
    r"(?:(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*[. ]+\d.*\d{4}|"
    r".*\(\d+ nights?\))",
    re.IGNORECASE,
)
"""A label that says when, under the name of who."""
_SHARED: Final = re.compile(
    r"deleg|embass|codel|staffdel|represent|interpr|translat|control room|lunch|breakfast|dinner|"
    r"reception|gifts",
    re.IGNORECASE,
)
"""Of a cost for everybody, where it does not stand under a person."""
_HEADING: Final = re.compile(
    r"(?:visits?|travel|trip|members on|codel|staf+e?del|committee|surve\w+ and|amendment|naa|"
    r"delegation to|visit of)\b(?!.*\b(?:costs?|expenses?)$)|.*\b(?:19|20)\d\d\b|.*delegation to\b",
    re.IGNORECASE,
)
_PERSON: Final = re.compile(
    r"(?:Hon|Dr|Mr|Mrs|Ms|Rep|Sen|Adm|Col|Rev)\b|Majority Leader|Speaker|Delegate (?!Expen)[A-Z]"
)
_ON: Final = re.compile(
    r"(?P<month>[A-Z][a-z]{2})[a-z]*[., ]*(?P<day>\d{1,2})?\b(?:,?\s*(?P<year>\d{4})\b)?|"
    r"(?P<m>\d{1,2})/(?P<d>\d{1,2})\b",
    re.IGNORECASE,
)


class Heading(NamedTuple):
    """What the heading of a report says."""

    amended: bool
    body: str
    """The committee, the delegation or the person whose travel it is, as printed."""
    body_kind: BodyKind
    period_printed: str
    period: Period | None
    """The first and the last day, where the heading has them."""


class Line(NamedTuple):
    """A row that spends, or says where somebody was."""

    row: Row
    kind: LineKind
    visit: str
    """The heading it stands under, or nothing."""
    traveler: str
    """As printed, or nothing for a cost of no one person."""
    item: str
    """What the cost is, or nothing."""
    remark: str
    arrival: date | None
    departure: date | None


class Total(NamedTuple):
    """A printed total and the lines above it that it may add up."""

    row: Row
    first_line: int
    """Of the report's lines, from 0: where those since the total before begin."""
    lines: int
    """How many of the report's lines stand above it."""


def read_heading(heading: str, printed: date) -> Heading:
    """The parts of ``REPORT OF ... TRAVEL, <body>, ... EXPENDED BETWEEN <period>``."""
    text: str = re.sub(r"(?:[-. ]+(?i:Continued)| \\\w+\\|[* .]+)$", "", heading)
    text = re.sub(r"(?<=\d)\((?=\d)|\((?=\d\)\d)|(?<=\d)\)", "", text)
    text = re.sub(r"(?<=\b2)[Oo]{2}(?=\d\b)", "00", re.sub(r"(?<=\d)[Oo](?=\d)", "0", text))
    title = re.search(  # the second until 1974
        r"REPORTS? OF EXPENDITURES? (?:FOR(?: OFF\w+)?(?: FOREIGN)?(?: TRAVEL)?[,\s]*"
        r"|OF FOREIGN CURREN.{0,30}?\bFUNDS\b(?:.{0,20}?AUTHORIZED BY.{0,50}?CONG\b)?[.,\s]*"
        r"(?:(?:OF|BY)\b)?(?: THE\b)?\s*)",
        text,
    )
    start: int = title.end() if title else 0
    spent = re.search(r"[,\s]*(?:\bP)?(?:EXPENDED|EXPANDED|\bBETWEEN \w{3}\w*\.? \d)", text[start:])
    body: str = text[start:][: spent.start()] if spent else text[start:]
    body = re.sub(r"[,\s]+(?:U\.?S\.?,? )?HOUSE (?:OF )?P?REP\w+|,\s*P$", "", f", {body}")
    period: str = text[start:][spent.start() :].strip(", ") if spent else ""
    body = re.sub(r"\s*``IN ACCORDANCE WITH .*", "", body)  # the note that countries are left out
    period = re.sub(r"^P?(?:EXP\w+\s*)?(?:BETWE+N|ON)?\s*(?:BETWEEN )?", "", period)
    days = [
        (MONTHS[found["month"][:3].upper()], found["day"], found["year"])
        if found["month"]
        else (int(found["m"]), found["d"], None)
        for found in _ON.finditer(period)
        if not found["month"] or found["month"][:3].upper() in MONTHS
    ]
    years: list[int] = [int(year) for year in re.findall(r"\b(?:19|20)\d\d\b", period)]
    dated: Period | None = None
    if len(days) > 1 and not years:  # no year: the last such days before the report was printed
        years = [
            printed.year - ((days[-1][0], int(days[-1][1] or 1)) > (printed.month, printed.day))
        ]
    if days and years:
        (first, day, year), (last, until, _) = days[0], days[-1]
        if len(days) == 1 and (to := re.search(r"\d+-(\d+)", period)):
            until = to[1]
        ends: int = years[-1]
        begins: int = int(year) if year else ends - (first > last)
        ended: date = date(ends + last // 12, last % 12 + 1, 1) - timedelta(days=1)
        dated = (  # June 31 is June 30
            date(begins, first, min(int(day or 1), 28) if first == 2 else min(int(day or 1), 30)),
            ended.replace(day=min(int(until or 31), ended.day)),
        )
    body = " ".join(re.sub(r",\s*P$", "", body.strip(", ")).split())
    kind: BodyKind = (
        "committee"
        if re.match(r"(?!.*DELEGATION TO).*(?:COMMIT\w{1,3}EE|COMMISSION ON SECURITY)", body)
        else "delegation"
        if re.search(r"DELEGATION|TRAVEL TO|^TO |GROUP|ASSEMBLY", body)
        else "other"
    )
    # COMMITTEE ON, ... EXPENDED BETWEEN ARMED SERVICES AND JAN. 1 AND MAR. 31, 2008
    scrambled = re.fullmatch(r"([A-Z][A-Z ]+) AND (?=[A-Z]{3,4}\.? \d)(.+)", period)
    if scrambled and body == "COMMITTEE ON":
        body, period = f"{body} {scrambled[1]}", scrambled[2]
    amended: bool = bool(
        re.search(r"AMEND|CORRECTED|ADDENDUM", heading[: title.start() if title else 0])
    )
    return Heading(amended, body, kind, period, dated)


def _days(row: Row, period: Period, printed: date) -> tuple[date | None, date | None]:
    """The arrival and the departure, printed as month and day, never after the Record ``printed``.

    In the year that brings the first nearest to ``period``, and the second to the first. A row with
    a month over 12 has both the other way round.
    """
    found: list[tuple[int, int] | None] = [
        (int(days[place][0]), int(days[place][1])) if days else None
        for text, place in ((row.arrival, 0), (row.departure, -1))
        for days in [re.findall(r"(?<!\d)(\d{1,2})[/\-.](\d{1,2})(?!\d)", text)]
    ]
    turned: bool = any(day is not None and day[0] > 12 for day in found)
    at: list[date | None] = []
    near: Period = period
    for day in found:
        month, of = (0, 0) if day is None else (day[1], day[0]) if turned else day
        on: list[date] = [
            date(year, month, of)
            for year in range(near[0].year - 1, near[1].year + 2)
            if 1 <= month <= 12 and 1 <= of <= monthrange(year, month)[1]
        ]
        nearest: date | None = min(
            (d for d in on if d <= printed),
            key=lambda d, near=near: max((near[0] - d).days, (d - near[1]).days, 0),
            default=None,
        )
        at.append(nearest)
        near = (nearest, nearest) if nearest else near
    return at[0], at[1]


def _summed(row: Row, lines: Sequence[Line], *, last: bool) -> int | None:
    """Of the lines above ``row``, which names nobody, the first of those that it adds up, if any.

    Its dollars are those of the lines down to it, or its lone total near to all of their costs. A
    row of all three costs under a whole table is its total though the sum be wrong, and so is one
    of two costs, one of them that of three lines or more.
    """
    *costs, total = (m.amount or 0.0 for m in row.money[1::2])
    filled: int = sum(map(bool, costs))
    sums: list[float] = [0.0, 0.0, 0.0]
    near: int | None = None
    for n in range(len(lines) - 1, -1, -1):
        sums = [
            before + (m.amount or 0.0)
            for before, m in zip(sums, lines[n].row.money[1:6:2], strict=True)
        ]
        over: int = len(lines) - n
        right: list[bool] = [abs(a - b) < 1.01 for a, b in zip(costs, sums, strict=True)]
        if filled and all(right) and (over > 1 or filled > 1):
            return n
        if total and not filled and abs(total - sum(sums)) < max(1.01, total / 1000):
            return n
        if filled > 1 and over > 2 and any(a and ok for a, ok in zip(costs, right, strict=True)):
            near = n if near is None else near
    return near if near is not None else 0 if last and filled == 3 and len(lines) > 2 else None


def read_rows(rows: Sequence[Row], period: Period, printed: date) -> tuple[list[Line], list[Total]]:
    """The lines of a report and its printed totals, in order.

    ``period`` gives the days their year, and need only be near them.
    """
    lines: list[Line] = []
    totals: list[Total] = []
    visit, traveler, item, under, since, summed = "", "", "", 0, 0, 0

    for row, after in zip(rows, [*rows, None][1:], strict=True):
        label: str = re.sub(r"^(?:COM\d+\*|-+)|[\-}]+$", "", row.label).strip()
        label = label if re.search(r"[A-Za-z]", label) else ""
        if TOTAL.match(label):
            totals.append(Total(row, since, len(lines)))
            since, summed, visit, traveler, item = len(lines), len(lines), "", "", ""
            continue
        if label.startswith("(") and row.empty and lines:
            lines[-1] = lines[-1]._replace(remark=f"{lines[-1].remark} {label}".strip())
            continue
        if (
            _STAY.fullmatch(label)
            and not row.empty
            and (named := re.search(r"Hon\. .+", traveler or visit))
        ):
            visit, traveler, label = label, named[0], ""
        remark: str = ""
        if traveler and (
            re.fullmatch(r"\((?:codel|staf+e?del)\b.*\)", label, re.IGNORECASE)
            or (label.endswith(")") and "(" in traveler and ")" not in traveler)
        ):  # Michael McCaul, and under him (CODEL McCaul) beside his first country
            remark, label = label, ""
        if who_of := _VISIT.fullmatch(label):
            visit, label = who_of["visit"], who_of["who"]
        somewhere: bool = bool(row.country or row.arrival)
        who: str = traveler
        if not (label or somewhere) and any(m.amount for m in row.money[1::2]):
            last: bool = after is None or bool(TOTAL.match(after.label))
            start: int | None = _summed(row, lines[summed:], last=last)
            if start is not None:
                totals.append(Total(row, summed + start, len(lines)))
                summed = len(lines)
                continue
        if label:
            cost: bool = bool(
                _COST.search(label)
                or re.fullmatch(r"(?:personal )?travel(?: day)?", label, re.IGNORECASE)
            ) and not _PERSON.match(label)
            if (
                row.empty
                and not _PERSON.match(label)
                and (_HEADING.match(label) or (not cost and re.search(r"\d", label)))
            ):
                visit, traveler, item = label, "", ""
                continue
            if cost:
                who = "" if _SHARED.search(label) and row.indent <= under else traveler
                item = label
                if not who:
                    traveler = ""
            else:
                who = traveler = label
                under, item = row.indent, ""
        if lines and lines[-1].row.empty and lines[-1].traveler == who and not lines[-1].remark:
            lines.pop()  # a name alone in its row, above its visits
        arrival, departure = _days(row, period, printed)
        lines.append(
            Line(
                row,
                "visit" if row.country and who and not item else "cost",
                visit,
                who,
                item,
                remark,
                arrival,
                departure,
            )
        )
        if item and not somewhere:  # the next row without a name is the person's again
            item = ""
    return lines, totals


_COMMITTEES: Final[tuple[tuple[str, str], ...]] = (
    ("EC00", r"JOINT ECONOMIC"),
    ("IT00", r"TAXATION"),
    ("JP00", r"PRINTING"),
    ("JL00", r"LIBRARY"),
    ("ZS00", r"STRATEGIC COMPETITION"),
    ("IG00", r"INTEL+IGENC ?E"),
    ("HA00", r"HOUSE ADMINISTRATION|HOUSE OVERSIGHT"),
    ("GO00", r"GOVERNMENT REFORM|GOVERNMENT OPERATIONS|OVERSIGHT AND"),
    ("AG00", r"AGRICULTURE"),
    ("AP00", r"APPROPRIAT"),
    ("AS00", r"ARMED SERV|NATIONAL SECURITY"),
    ("BA00", r"BANKING|FINANCIAL SERVICES"),
    ("BU00", r"BUDGET"),
    ("ED00", r"EDUCATION"),
    ("FA00", r"FOREIGN AFFAIRS|INTERNATIONAL RELATIONS"),
    ("HM00", r"HOMELAND SECU"),
    ("SY00", r"SCIENCE"),
    ("IF00", r"COMMERCE"),
    ("II00", r"RESOURCES"),
    ("JU00", r"JUDICIARY"),
    ("PW00", r"INFRASTRUCTURE|PUBLIC WORKS"),
    ("RU00", r"RULES"),
    ("SM00", r"SMALL BUSINESS"),
    ("SO00", r"ETHICS|OFFICIAL CONDUCT"),
    ("VR00", r"VETERANS"),
    ("WM00", r"WAYS AND MEANS"),
)
"""The Clerk's code of a committee (``MemberData.xml``) by words of its names since 1994."""


def committee_code(heading: Heading) -> str | None:
    """The Clerk's code of the committee that stands today for the one ``heading`` names."""
    if heading.body_kind != "committee":
        return None
    return next((code for code, words in _COMMITTEES if re.search(words, heading.body)), None)


def name_of(traveler: str) -> str:
    """``traveler`` without title, office and remarks: ``Hon. John J. Duncan (CODEL Rogers)``.

    A surname set first, ``Olson, Susan``, goes last.
    """
    name: str = re.sub(r"\s*\(.*?(?:\)|$)", "", traveler)
    name = re.sub(r"^(?:(?:Hon|Mr|Mrs|Ms|Dr|Miss|Rep|Sen)\b\.? *)+", "", name)
    name = re.sub(r"^([\w'\-]+), (?!Jr|Sr|staff)([A-Z].*)$", r"\2 \1", name)
    name = re.sub(r",? staff$|(?:, |--)(?!Jr|Sr|I|V|M\.?D).*$", "", name, flags=re.IGNORECASE)
    return name.strip(" ,") or traveler
