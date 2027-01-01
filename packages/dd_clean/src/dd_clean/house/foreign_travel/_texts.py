"""The reports in a text of the Congressional Record, read out of its fixed-width tables.

A text has a table to a report: a heading, a rule, the column names, a rule, the rows, a rule, the
footnotes and the signature. The Record's typesetting fills each cell with dots, so the columns of a
table are where the dots of its fullest rows stand, and need no table of layouts: they differ a
little from one table to the next, and are wider in some. What a cell or a label has no room for
goes on in the line below. ``read_text`` puts the rows together again and says of each whose travel
it is; an amount it cannot read stays as printed in ``Row.unread``.
See ``docs/knowledge-base/house/foreign_travel/clean_tables.md``.
"""

import re
from collections import Counter
from collections.abc import Iterator, Mapping, Sequence
from datetime import date
from html import unescape
from itertools import pairwise
from typing import Final, Literal, NamedTuple

type LineKind = Literal["heading", "column_names", "row", "rule", "note", "signature", "other"]
type Period = tuple[date, date]
type Span = tuple[int, int]

COSTS: Final = ("per_diem", "transportation", "other_purposes", "total")
"""The four pairs of money columns, in order: each foreign currency, then US dollars."""
_RULE: Final = re.compile(r"-{20}[-\\\d]*-{20}[-\\\d]*")
_TITLE: Final = re.compile(r"REPORTS? OF EXPENDITURES? FOR")
_CELL: Final = re.compile(r"\S+(?: \S+)*")
_DOTS: Final = re.compile(r"[\s.\-]*\.{4,}[\s.\-]*")
_MARK: Final = re.compile(r"\( ?\\([\w*]+)\\ ?\)|\\([\w*]+)\\|(?<![\w*])(\*+)|(\*+)\s*$")
_NEXT: Final = re.compile(r"\\(\d+)\\ *(?=[A-Z])")
"""A footnote that goes on in the line of the one before."""
_MONEY_MARK: Final = re.compile(r"\( ?\\([\w*]+)\\ ?\)|\\([\w*]+)\\|(\*+)|\((\d)\)")
TOTAL: Final = re.compile(
    r"(?!.*\(Airfare)(?:.*\b(?:sub-?)?tota[l;]s?(?!\w)|Committee$)",
    re.IGNORECASE,
)
"""The label of a printed total."""
_DAY: Final = re.compile(r"(\d{1,2})/(\d{1,2})(?!\d)")
_GRID: Final[tuple[Span, ...]] = (
    *((0, 39), (41, 49), (51, 61), (63, 88)),
    *((90 + 13 * n, 101 + 13 * n) for n in range(8)),
)
"""The columns of most tables: for one without a full row to measure."""
_RUN_ON: Final = re.compile(r"\d?Name of Member or employee.*")
"""The column names, where they are set in the line of the heading with no rule about them."""
MONTHS: Final[Mapping[str, int]] = {
    month: n
    for n, month in enumerate(
        ("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"), 1
    )
}


class Money(NamedTuple):
    """A money cell."""

    amount: float | None
    words: str
    """What is printed beside the number or for it: ``FF``, ``pound``, ``(Lodging)``, ``N/A``."""
    marks: tuple[str, ...]
    """Those of the footnotes that qualify it."""
    unread: str
    """The cell, where it has figures that are not one amount."""


class Row(NamedTuple):
    """A row of a table, put together from the lines it is printed on."""

    first_line: int
    last_line: int
    indent: int
    label: str
    """The first column without its marks: a person, a cost, a heading, or nothing."""
    label_marks: tuple[str, ...]
    arrival: str
    departure: str
    country: str
    country_marks: tuple[str, ...]
    money: tuple[Money, ...]
    """Eight: foreign currency and US dollars of each of ``COSTS``."""

    @property
    def empty(self) -> bool:
        return not (self.arrival or self.departure or self.country) and not any(
            m.amount is not None or m.marks or m.unread for m in self.money
        )


class Report(NamedTuple):
    """One report of a text, whose lines are numbered from 1."""

    first_line: int
    last_line: int
    heading: str
    rows: tuple[Row, ...]
    nothing_spent: bool
    """Its table is the form's note to tick a box."""
    notes: tuple[tuple[str, str], ...]
    """The mark and the words of each footnote, in order; no mark for a remark."""
    signature: str


class Text(NamedTuple):
    lines: tuple[str, ...]
    """As served, without their ends."""
    kinds: tuple[LineKind, ...]
    reports: tuple[Report, ...]
    stray_headings: tuple[int, ...]
    """Lines that head a report but no table."""


def plain(line: str) -> str:
    """A line as it was typeset: its columns stand where they should once the HTML is gone."""
    return re.sub(r"</?(?:SUP|strong)>", "", unescape(line)).expandtabs().rstrip()


def _marks(text: str, mark: re.Pattern[str] = _MARK) -> tuple[str, tuple[str, ...]]:
    """``text`` without its footnote marks, and those."""
    found: tuple[str, ...] = tuple(next(filter(None, m.groups())) for m in mark.finditer(text))
    return " ".join(mark.sub(" ", text).split()), found


def money(cell: str) -> Money:
    r"""A money cell, its lines joined: ``\4\ 4,303.85``, ``FF4,733.91``, ``(424.60)``."""
    text, marks = _marks(cell, _MONEY_MARK)
    # a mark without its backslashes
    if bare := re.fullmatch(r"(\d) (\d{1,3},\d{3}\b.*|\d\d?\.\d\d)", text):
        text, marks = bare[2], (*marks, bare[1])
    if re.fullmatch(r"\d \d{3}\.\d\d", text):  # a mark, or thousands without their comma
        return Money(None, "", marks, text)
    text = text.lstrip(" ./+").rstrip(" ./-+")
    text = re.sub(r"(?<=\d) (?=[.,\d]*\d)|(?<=\d\.) (?=\d\d$)", "", text)
    text = re.sub(r"\b(\d{1,3})\.(?=\d{3}\.\d)", r"\1,", text)  # a full stop for a comma
    if not (number := re.search(r"\d[\d,]*(?:\.\d*)?|\.\d+", text)):
        return Money(None, text, marks, "")
    before, after = text[: number.start()], text[number.end() :]
    if re.search(r"\d", after):
        return Money(None, "", marks, text)
    figure: str = re.sub(r",(\d\d)$", r".\1", number[0]).replace(",", "")
    negative: bool = before.endswith("-") or (before.endswith("(") and after.startswith(")"))
    words: str = " ".join(f"{before.rstrip('-(')} {after.lstrip(')')}".replace("$", "").split())
    return Money(0.0 - float(figure) if negative else float(figure), words.strip(" .-"), marks, "")


def _grid(rows: Sequence[str]) -> tuple[Span, ...]:
    """Where the twelve columns of a table stand, by the dots and figures of its full rows."""
    spans: list[Counter[Span]] = [Counter() for _ in _GRID]
    widest: list[Span] = list(_GRID)
    for row in rows:
        cells: list[re.Match[str]] = list(_CELL.finditer(row))
        if len(cells) != (12 if row[:1].strip() or row[:30].strip() else 11):
            continue
        for n, cell in enumerate(cells, 12 - len(cells)):
            if spans[n] or n:
                widest[n] = (
                    (min(widest[n][0], cell.start()), max(widest[n][1], cell.end()))
                    if spans[n]
                    else cell.span()
                )
            spans[n][cell.span()] += 1 if _DOTS.fullmatch(cell[0]) else 0
    if not spans[-1]:
        return _GRID
    dotted: list[Span] = [
        max(of, key=lambda span: of[span]) if of and max(of.values()) else widest[n]
        for n, of in enumerate(spans)
    ]
    return ((0, dotted[1][0] - 1), *dotted[1:])


def _split(line: str, grid: Sequence[Span]) -> list[str]:
    """The twelve cells of a line: each run of words in the column its middle is in."""
    cells: list[str] = [""] * 12
    edges: list[float] = [(end + start) / 2 for (_, end), (start, _) in pairwise(grid)]
    for run in _CELL.finditer(line):
        parts: list[Span] = [run.span()]
        for (_, end), (start, _) in pairwise(grid):  # two cells a single blank apart
            first, last = parts[-1]
            if (
                first < end - 1
                and last > start + 1
                and (gap := line.find(" ", end - 1, start + 1)) > first
            ):
                parts[-1:] = [(first, gap), (gap + 1, last)]
        for first, last in parts:
            middle: float = (first + last) / 2
            column: int = sum(middle > edge for edge in edges) if first >= grid[0][1] - 4 else 0
            cells[column] = f"{cells[column]} {line[first:last]}".strip()
    return cells


def _joined(above: str, below: str) -> str:
    """A cell and what the line below adds to it: the rest of a number, or another word."""
    if re.search(r"[\d.,/]$", above) and re.match(r"[\d.,]", below):
        return above + below
    return f"{above} {below}" if above and not above.endswith("-") else above + below


class _Open(NamedTuple):
    """A row whose next line may still belong to it."""

    first_line: int
    last_line: int
    indent: int
    cells: list[str]
    full: bool
    """A line with its cells has been read: what follows can only add to a cell."""


def _rows(lines: Sequence[tuple[int, str]]) -> Iterator[Row]:
    """The rows of a table, from the numbered lines between its rules."""
    grid: tuple[Span, ...] = _grid([line for _, line in lines])
    row: _Open | None = None

    def closed(of: _Open) -> Row:
        label, label_marks = _marks(re.sub(r"[ .]*\.{2,}[ .]*", " ", of.cells[0]))
        arrival, departure, place = (
            re.sub(r"[ .\-]*\.{2,}[ .]*|^COM\d+\*", " ", cell).strip() for cell in of.cells[1:4]
        )
        country, country_marks = _marks(place)
        return Row(
            *(of.first_line, of.last_line, of.indent, label.rstrip(":. "), label_marks),
            *(arrival, departure, country.rstrip(". "), country_marks),
            tuple(money(cell) for cell in of.cells[4:]),
        )

    for no, line in lines:
        cells: list[str] = _split(line, grid)
        label: str = cells[0]
        indent: int = len(line) - len(line.lstrip())
        others: list[str] = [cell for cell in cells[1:] if cell]
        if not label and row and row.full:
            added: bool = not any("..." in cell for cell in others) and not _DAY.match(cells[1])
            whole: re.Pattern[str] = re.compile(r".*\d\.\d\d")
            stacked: bool = any(  # a second amount under a whole one is a row of its own
                whole.fullmatch(above) and whole.fullmatch(cell)
                for above, cell in zip(row.cells[4:], cells[4:], strict=True)
            )
            if added and not stacked:
                row = row._replace(
                    last_line=no,
                    cells=[
                        _joined(above, cell) if cell else above
                        for above, cell in zip(row.cells, cells, strict=True)
                    ],
                )
                continue
        wraps: bool = bool(label and row and row.cells[0] and indent == row.indent + 1)
        if row and wraps and not (row.full and others):
            first: str = re.sub(r"[ .]*\.{2,}$", "", row.cells[0])
            row = row._replace(
                last_line=no,
                cells=[_joined(first, label), *(cells[1:] if others else row.cells[1:])],
                full=row.full or bool(others),
            )
            continue
        if row:
            yield closed(row)
        row = _Open(no, no, indent, cells, bool(others))
    if row:
        yield closed(row)


def _below(lines: Sequence[str]) -> tuple[list[tuple[str, str]], str, int]:
    """What stands under a table: its footnotes, the signature, and how many lines they take."""
    paragraphs: list[tuple[int, str]] = []
    above: str = ""
    for n, line in enumerate(lines):
        text: str = " ".join(line.split())
        if re.match(r"H?_{6,}", text) or "</pre>" in text:
            break
        name: bool = bool(re.match(r"[A-Z][A-Za-z.'`]*\.? (?:[A-Z]\.? ?)*[A-Z]{2}|HON\. ", text))
        if not text or text.startswith("[[Page"):
            above = ""
            continue
        starts: bool = (
            not above
            or bool(re.match(r"\(?\\|\*", text))
            or not (line.startswith(" ") or paragraphs[-1][1].endswith(","))
            or (above.endswith(".") and name and not re.search(r"\b[A-Z][a-z]{2,4}\.$", above))
        )
        if starts:
            paragraphs.append((n + 1, text))
        else:
            paragraphs[-1] = (n + 1, f"{paragraphs[-1][1]} {text}")
        above = text
    notes: list[tuple[str, str]] = []
    signature: list[str] = []
    used: int = 0
    for end, text in paragraphs:
        if mark := re.match(r"\(?\\([\w*]+)\\\)?\.? *|(\*+) *|(\d)\.? ?(?=[A-Z])", text):
            after: str = mark[1] or mark[2] or mark[3]
            for said, following in pairwise((mark, *_NEXT.finditer(text, mark.end()), None)):
                if said:
                    words: str = text[said.end() : following.start() if following else None]
                    notes.append((after, words.strip()))
                    after = following[1] if following else ""
        elif signature and not re.match(r"On Behalf Of", text):
            break  # the day's other business
        elif (
            re.match(r"(?:[A-Z][\w.'`\-]*,? )+", text)
            and len(text) < 160
            and not re.match(
                r"(?:Please|Note|In accordance|EXECUTIVE COMM|FOR HOUSE STAFF|EXPENDITURE REP|"
                r"REPORTS? OF|PUBLIC BILLS)",
                text,
            )
        ):
            signature.append(text)
        elif re.match(r"EXECUTIVE COMM|EXPENDITURE REP|REPORTS? OF|PUBLIC BILLS", text):
            break
        else:
            notes.append(("", text))
        used = end
    return notes, " ".join(signature), used


def _body(
    shown: Sequence[str], kinds: list[LineKind], between: range
) -> tuple[list[Row], bool, list[tuple[str, str]], str]:
    """What stands ``between`` the rules of a table, with the kind of each line put in ``kinds``.

    Its rows, whether it is the note to tick a box, and the footnotes and the signature that are
    set among the rows instead of below them.
    """
    body: list[tuple[int, str]] = []
    nothing: bool = False
    within: list[tuple[str, str]] = []  # what qualifies the table, set among its rows
    omitted: bool = False
    for at in between:
        text: str = shown[at].strip()
        if not text or text.startswith("[[Page"):
            continue
        if re.fullmatch(r"(\S)\1{5,}", text):
            kinds[at] = "rule"
            continue
        kinds[at] = "row"
        if re.match(r"(?:FOR )?(?:HOUSE|SENATE) COMM\w+:?$|Ple\w+ note\W+If", text, re.IGNORECASE):
            nothing = True
        elif omitted or re.match(
            r"(?:Ple\w+ note: |\W*)In accordance with title", text, re.IGNORECASE
        ):
            if omitted:
                within[-1] = ("", f"{within[-1][1]} {text}")
            else:
                within.append(("", text))
            omitted = "omitted" not in text
            kinds[at] = "note"
        elif of := re.fullmatch(r"([A-Z]{3}): (\w[\w ]+)\.{6,}", text):
            within.append((of[1], of[2]))
            kinds[at] = "note"
        else:
            body.append((at + 1, shown[at]))
    filled: int = max((k for k, (_, line) in enumerate(body) if "..." in line), default=-1)
    after: list[tuple[int, str]] = []  # what was set above the closing rule in place of below
    if TOTAL.search(body[filled][1][:60] if body else ""):
        after = [line for line in body[filled + 1 :] if line[1][:36].strip()]
        body = body[: filled + 1]
    rows: list[Row] = list(_rows(body))
    for no, _ in after:
        kinds[no - 1] = "signature"
    above, signed, _ = _below([line for _, line in after])
    return rows, nothing, within + above, signed


def read_text(content: str) -> Text:
    """Every report of a text, and what each of its lines is."""
    lines: tuple[str, ...] = tuple(line.removesuffix("\r") for line in content.split("\n"))
    shown: list[str] = [plain(line) for line in lines]
    kinds: list[LineKind] = ["other"] * len(lines)
    rules: list[int] = [n for n, line in enumerate(shown) if _RULE.fullmatch(line)]
    # the first line of a heading, its rule or itself where it has none, its words
    heads: list[tuple[int, int, str]] = [
        (n, n, _RUN_ON.sub("", " ".join(line.split())))
        for n, line in enumerate(shown)
        if _TITLE.search(line) and _RUN_ON.search(line)
    ]
    for rule in rules:
        for first in range(rule - 1, max(rule - 6, -1), -1):
            heading: str = " ".join(" ".join(shown[first:rule]).split())
            line: str = shown[first]
            if (
                not line.strip()
                or _RULE.fullmatch(line)
                or (_TITLE.search(line) and _RUN_ON.search(line))
            ):
                break
            if _TITLE.search(" ".join(shown[first].split())):
                heads.append((first, rule, heading))
                break
    heads.sort()
    reports: list[Report] = []
    for n, (first, rule, heading) in enumerate(heads):
        until: int = heads[n + 1][0] if n + 1 < len(heads) else len(lines)
        ruled: bool = first < rule
        named: int = next((r for r in rules if rule < r <= rule + 14), rule) if ruled else rule
        end: int = (
            max((r for r in rules if named < r < until), default=until)
            if ruled
            else max((at for at in range(first, until) if "...." in shown[at]), default=first) + 1
        )
        for at in range(first, named + 1):
            kinds[at] = "heading" if at < rule or not ruled else "column_names"
        rows, nothing, within, signed = _body(shown, kinds, range(named + 1, end))
        under: int = end + ruled
        below, signature, used = _below(shown[under:until])
        below, signature = within + below, signed or signature
        for at in range(under, under + used):
            if shown[at].strip():
                kinds[at] = "note" if re.match(r"\s*\(?\\|\s*\*", shown[at]) else "signature"
        if ruled and end < until:
            kinds[end] = "rule"
        last: int = under + used
        if re.search(r"--Continued$|\(CONTINUED\b", heading) and reports:
            whole: Report = reports.pop()
            reports.append(
                whole._replace(
                    last_line=last,
                    rows=(*whole.rows, *rows),
                    notes=(*whole.notes, *below),
                    signature=whole.signature or signature,
                )
            )
            continue
        reports.append(
            Report(first + 1, last, heading, tuple(rows), nothing, tuple(below), signature)
        )
    stray: list[int] = [
        n
        for n, (line, kind) in enumerate(zip(shown, kinds, strict=True), 1)
        if kind != "heading" and _TITLE.search(" ".join(line.split()))
    ]
    return Text(lines, tuple(kinds), tuple(reports), tuple(stray))
