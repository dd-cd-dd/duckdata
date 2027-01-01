"""What each line of a report spent in US dollars, where its columns do not say it plainly.

The Record sets some dollars a column to the left, under foreign currency; prints a cost of the
delegation's beside every member of it; and misprints figures. The line's own total and the totals
of the report show which it is. Nothing printed is changed: ``Spent.basis`` names what was taken.
See ``docs/knowledge-base/house/foreign_travel/clean_tables.md``.
"""

import re
from collections.abc import Sequence
from typing import Final, Literal, NamedTuple

from dd_clean.house.foreign_travel._lines import Line

type Basis = Literal[
    "costs",
    "costs, some set as foreign",
    "costs, less a shared one",
    "total",
    "total, not costs",
    "nothing",
]

NEAR: Final = 1.01
"""Dollars: sums of the Record's agree to a dollar, as some are rounded."""


class Spent(NamedTuple):
    """The US dollars of a line."""

    usd: float | None
    basis: Basis


def _costs(line: Line) -> float:
    return round(sum(m.amount or 0.0 for m in line.row.money[1:6:2]), 2)


def _misplaced(line: Line) -> float:
    """The amounts under foreign currency that name none, a total's only beside one in dollars."""
    dollars: bool = line.row.money[7].amount is not None
    return sum(m.amount or 0.0 for m in line.row.money[: 7 if dollars else 6 : 2] if not m.words)


def spent_on(line: Line) -> Spent:
    """The dollars of a line by itself: of its three costs, or its total where none is printed.

    Or its total where that shows one of the costs to have a digit too many or its point lost:
    1,600,000 and 6,845.60, which make 8,445.60. Amounts under foreign currency are dollars where
    no currency is named and the line adds up only with them.
    """
    parts: list[float] = [m.amount for m in line.row.money[1:6:2] if m.amount is not None]
    total: float | None = line.row.money[7].amount
    added: float = _costs(line)
    foreign: float = _misplaced(line)
    left = line.row.money[6]
    whole: float | None = left.amount if total is None and not left.words else total
    if foreign and whole is not None and abs(added + foreign - whole) < NEAR <= abs(added - whole):
        return Spent(round(added + foreign, 2), "costs, some set as foreign")
    if not parts:
        return Spent(total, "nothing" if total is None else "total")
    for part in parts if total and added > total else []:
        meant: float = round(part - (added - (total or 0.0)), 2)
        if meant >= 1 and (
            part > 10 * (total or 0.0)
            or any(abs(part / 10**places - meant) < NEAR for places in (1, 2, 3))
            or re.fullmatch(rf"\d{{1,2}}0*{re.escape(f'{meant:.2f}')}", f"{part:.2f}")
        ):
            return Spent(total, "total, not costs")
    return Spent(added, "costs")


def _put_right(
    lines: Sequence[Line], spent: list[Spent], printed: float, columns: Sequence[float | None]
) -> None:
    """Add to ``spent`` the dollars set as foreign, by the report's total or that of a column."""
    left: list[int] = [
        n
        for n, line in enumerate(lines)
        if line.row.money[7].amount is None
        and spent[n].basis != "costs, some set as foreign"
        and _misplaced(line)
    ]
    off: float = abs(
        sum(s.usd or 0.0 for s in spent) + sum(_misplaced(lines[n]) for n in left) - printed
    )
    for c in range(3):
        foreign, dollars = (
            sum(x.row.money[of].amount or 0.0 for x in lines if not x.row.money[of].words)
            for of in (2 * c, 2 * c + 1)
        )
        column: float = (columns[c] if c < len(columns) else None) or 0.0
        if off < NEAR or (
            column and abs(dollars + foreign - column) < NEAR <= abs(dollars - column)
        ):
            for n in left:
                cell = lines[n].row.money[2 * c]
                if cell.amount and not cell.words:
                    usd: float = round((spent[n].usd or 0.0) + cell.amount, 2)
                    spent[n] = Spent(usd, "costs, some set as foreign")


def spent_in(
    lines: Sequence[Line], printed: float | None, columns: Sequence[float | None]
) -> list[Spent]:
    """The dollars of each line of a report whose ``printed`` total is so much, and its ``columns``.

    The whole report shows more. Amounts under foreign currency are dollars where its total, or that
    of their column, needs them. A cost that several lines print was spent once where its column's
    total is that cost: the first line keeps it. And where the total is the sum of the line totals
    and not of the costs, a line whose costs are above its total has one misprinted.
    """
    plain: list[Spent] = [
        Spent(_costs(line), "costs") if s.basis == "total, not costs" else s
        for line in lines
        for s in [spent_on(line)]
    ]
    if printed is None:
        return [spent_on(line) for line in lines]

    def off(of: Sequence[Spent]) -> float:
        return abs(sum(s.usd or 0.0 for s in of) - printed)

    if off(plain) < NEAR:
        return plain
    spent: list[Spent] = [spent_on(line) for line in lines]
    _put_right(lines, spent, printed, columns)
    for c, column in enumerate(columns):
        alike: list[int] = [
            n
            for n, line in enumerate(lines)
            if column and abs((line.row.money[2 * c + 1].amount or 0.0) - column) < 0.01
        ]
        once: list[Spent] = [
            Spent(round((s.usd or 0.0) - (column or 0.0), 2), "costs, less a shared one")
            if n in alike[1:]
            else s
            for n, s in enumerate(spent)
        ]
        spent = once if off(once) < off(spent) else spent
    if off(spent) < NEAR:
        return spent
    totals: list[float | None] = [line.row.money[7].amount for line in lines]
    capped: list[Spent] = [
        Spent(total, "total, not costs")
        if s.basis == "costs" and total and (s.usd or 0.0) > total + NEAR
        else s
        for s, total in zip(spent, totals, strict=True)
    ]
    by_line: float = abs(sum(total or 0.0 for total in totals) - printed)
    return capped if by_line < NEAR or off(capped) < NEAR else spent
