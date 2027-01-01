"""The PDFs of the House's e-filing system as drawn: text, check boxes and shading, each in place.

``pages.page_text`` runs the cells of a table together, and of a tick in a box it says nothing. Here
a page is its runs of text (``Run``), its boxes (``Mark``) and its shaded cells (``Shade``) with
where they stand, so that what reads a form goes by its columns and rows. Two programs have drawn
the forms, one to 2021 and one since.
"""

import logging
import re
from collections.abc import Iterable, Iterator, Sequence
from datetime import date, datetime
from io import BytesIO
from math import inf
from typing import Final, NamedTuple

import pypdf
from pypdf.generic import ByteStringObject, DictionaryObject, TextStringObject
from pypdf.generic._font import Font

GLYPH_TO_ASCII: Final = 29
"""What a glyph's number in Georgia is short of its ASCII code: ``A`` is glyph 36."""
HEAD_GREY: Final = 0.9333
"""The shade of the heads of a table, and ..."""
ROW_GREY: Final = 0.9608
"""... of every other row, in both programs: the rows between are white."""
HEADING_SIZE: Final = 11.5
"""Points: a section's heading is 12, at the margin; the report's title 21, in the middle."""
NEXT_CELL: Final = 3
"""Points between two strings that make them cells of their own, in a page drawn again by a third
program, which takes what the Clerk strikes out from a report: it draws several cells in one go."""
AMOUNT: Final = re.compile(
    r"(?P<over>(?:[A-Za-z/ ]+ )?Over )?\$(?P<low>[\d,]+(?:\.\d+)?|\.\d+)(?: - \$(?P<high>[\d,]+))?"
)


class Run(NamedTuple):
    """Text drawn in one go: a line of a cell, or a piece of it. Places are in points."""

    page_no: int
    top: float
    """Of its baseline, from the top of the page."""
    left: float
    size: float
    bold: bool
    text: str
    """With a NUL for each letter that the font has no name for: a small capital, since 2022."""


class Mark(NamedTuple):
    """A check box or radio button (``ticked`` false), or the tick or dot in one (true)."""

    page_no: int
    top: float
    left: float
    ticked: bool


class Shade(NamedTuple):
    """A cell of a table as far as it is shaded: one of its heads, or one of every other row.

    One that began on the page before starts above the heads, which are drawn on each page again.
    """

    page_no: int
    top: float
    left: float
    bottom: float
    right: float
    head: bool


class Form(NamedTuple):
    """What a PDF draws, in the order it does."""

    runs: tuple[Run, ...]
    marks: tuple[Mark, ...]
    shades: tuple[Shade, ...]


def _fonts(resources: object) -> dict[str, Font]:
    """The fonts of a page and of the forms drawn on it, by name.

    ``ValueError`` where two of them share one.
    """
    if not isinstance(resources, DictionaryObject):
        return {}
    here, forms = resources.get("/Font"), resources.get("/XObject")
    fonts: dict[str, Font] = {
        str(name): Font.from_font_resource(font.get_object())
        for name, font in (here.get_object().items() if here is not None else ())
    }
    for form in forms.get_object().values() if forms is not None else ():
        for name, font in _fonts(form.get_object().get("/Resources")).items():
            if fonts.setdefault(name, font) != font:
                raise ValueError(f"two fonts are called {name}")
    return fonts


def _letters(font: Font, shown: bytes) -> tuple[str, float]:
    """The text of a string drawn in ``font``, and its width where a point of size is 1,000.

    The program to 2021 says ``g`` of some capitals, as in ``(gE)``: where the number of the glyph
    says the other case of the same letter, the glyph is what a reader sees.
    """
    codes: str = font.decode(shown)
    widths: dict[str, float] = font.character_widths
    wide: float = sum(widths.get(code, widths.get("default", 500)) for code in codes)
    named: list[str] = font.get_unicode_characters(codes)
    if isinstance(font.encoding, dict) or "Georgia" not in font.name or len(codes) != len(named):
        return "".join(named), wide
    drawn: list[str] = [chr(ord(code) + GLYPH_TO_ASCII) for code in codes]
    return (
        "".join(
            d if n.casefold() == d.casefold() else n for n, d in zip(named, drawn, strict=True)
        ),
        wide,
    )


def _strings(
    font: Font, size: float, left: float, shown: Iterable[object]
) -> Iterator[tuple[float, str, float]]:
    """The strings that one operator draws from ``left`` on: where each begins, its text, its end.

    A number between two is a step back, in thousandths of the size.
    """
    for piece in shown:
        if isinstance(piece, int | float):
            left -= piece * size / 1000
        elif isinstance(piece, ByteStringObject | TextStringObject):
            text, wide = _letters(font, piece.original_bytes)
            yield left, text, left + wide * size / 1000
            left += wide * size / 1000


def _painted(
    page_no: int, path: Sequence[tuple[bytes, float, float]], operator: bytes, grey: float
) -> Mark | Shade | None:
    """What a path is that ``operator`` paints, if it is filled, in ``grey``.

    A tick is two strokes, a dot a filled circle of 6 points, a box or button an outline of 9 with
    round corners.
    """
    kinds: bytes = b"".join(kind for kind, _, _ in path)
    tops, lefts = [top for _, top, _ in path], [left for _, _, left in path]
    top, left, bottom, right = min(tops), min(lefts), max(tops), max(lefts)
    wide, high = right - left, bottom - top
    middle: tuple[int, float, float] = (page_no, (bottom + top) / 2, (right + left) / 2)
    match operator:
        case b"S" if kinds == b"mll" and 4 < wide < 7 and 4 < high < 7:
            return Mark(*middle, ticked=True)
        case b"f" if b"c" in kinds and 5 < wide < 7 and 5 < high < 7:
            return Mark(*middle, ticked=True)
        case b"S" if b"c" in kinds and 8 < wide < 10 and 8 < high < 10:
            return Mark(*middle, ticked=False)
        case b"f" if abs(grey - HEAD_GREY) < 0.001 or abs(grey - ROW_GREY) < 0.001:
            return Shade(page_no, top, left, bottom, right, head=grey < ROW_GREY - 0.001)
        case _:
            return None


def _page(page: pypdf.PageObject, page_no: int) -> Form:
    """What one page draws."""
    fonts: dict[str, Font] = _fonts(page.get("/Resources"))
    height: float = float(page.mediabox.height)
    runs: list[Run] = []
    drawn: list[Mark | Shade] = []
    font: Font | None = None
    size = grey = 0.0
    saved: list[tuple[Font | None, float, float]] = []
    end: float = -inf  # of the last string, on the right, if the next can go on with it
    path: list[tuple[bytes, float, float]] = []

    def follow(
        operator: bytes, operands: Sequence[object], cm: list[float], tm: list[float]
    ) -> None:
        """Take in one operator of the page: ``cm`` and ``tm`` are where it finds the pen."""
        nonlocal font, size, grey, end

        def place(x: float, y: float) -> tuple[float, float]:
            """A point as its distance from the top of the page and from the left."""
            return height - (x * cm[1] + y * cm[3] + cm[5]), x * cm[0] + y * cm[2] + cm[4]

        match operator, operands:
            case b"q", _:
                saved.append((font, size, grey))
            case b"Q", _ if saved:
                font, size, grey = saved.pop()
            case b"rg", [int() | float() as red, int() | float() as green, blue]:
                grey = red if red == green == blue else 0.0
            case b"BT", _:
                end = -inf
            case b"Tf", [name, int() | float() as points]:
                font, size, end = fonts[str(name)], points, -inf
            case (b"Tj", shown) | (b"TJ", [[*shown]]):
                if font is None:
                    raise ValueError(f"page {page_no}: text in no font")
                top, left = place(tm[4], tm[5])
                for begins, text, ends in _strings(font, size * abs(tm[0] * cm[0]), left, shown):
                    if "Marlett" in font.name:  # a box to 2021: gfedc, b its tick; nmlkj and i
                        drawn.extend(
                            Mark(page_no, top, begins, c in "bi") for c in text if c in "cbji"
                        )
                    elif begins <= end + NEXT_CELL and abs(runs[-1].top - top) < 1:
                        runs[-1] = runs[-1]._replace(text=runs[-1].text + text)
                    else:
                        high: float = round(size * abs(tm[3] * cm[3]), 2)
                        runs.append(Run(page_no, top, begins, high, "Bold" in font.name, text))
                    end = ends
            case b"'" | b'"', _:
                raise ValueError(f"page {page_no}: text drawn by another operator, {operator}")
            case b"m" | b"l" | b"c", [*_, int() | float() as x, int() | float() as y]:
                path.append((operator, *place(x, y)))
            case b"re", [
                int() | float() as x,
                int() | float() as y,
                int() | float() as wide,
                int() | float() as high,
            ]:
                path.extend(((operator, *place(x, y)), (operator, *place(x + wide, y + high))))
            case b"S" | b"f" | b"n" | b"s" | b"B" | b"f*", _:
                if path and (painted := _painted(page_no, path, operator, grey)) is not None:
                    drawn.append(painted)
                path.clear()

    page.extract_text(visitor_operand_before=follow)
    return Form(
        tuple(runs),
        tuple(mark for mark in drawn if isinstance(mark, Mark)),
        tuple(shade for shade in drawn if isinstance(shade, Shade)),
    )


def read_form(pdf: bytes) -> Form:
    """What the pages of ``pdf`` draw; raises whatever pypdf does, or ``ValueError``."""
    logging.getLogger("pypdf").setLevel(logging.CRITICAL)
    pages: list[Form] = [
        _page(page, page_no) for page_no, page in enumerate(pypdf.PdfReader(BytesIO(pdf)).pages, 1)
    ]
    return Form(
        tuple(run for page in pages for run in page.runs),
        tuple(mark for page in pages for mark in page.marks),
        tuple(shade for page in pages for shade in page.shades),
    )


def heading_shape(heading: str) -> tuple[str, ...]:
    """The first letter and the lengths of the words: what is left of small capitals since 2022."""
    return (heading.strip()[:1].upper(), *(str(len(word)) for word in heading.split()))


def line_text(line: Iterable[Run]) -> str:
    """The runs of a line as one text. The spaces between words are drawn, so nothing is added."""
    return "".join(run.text for run in line)


def joined(before: str, text: str) -> str:
    """``text`` after what the lines before it hold, as one line.

    A line that ends in the hyphen of a word, ``Profit-`` above ``Sharing``, was cut there: the
    names that a form draws twice, once uncut, show it.
    """
    space: str = "" if re.search(r"\S-$", before) and text[:1].isalnum() else " "
    return " ".join(f"{before}{space}{text}".split())


def as_day(text: str) -> date | None:
    """A date as the forms have it, at times without the zero of a day: ``03/4/2015``."""
    try:
        return datetime.strptime(text, "%m/%d/%Y").date()  # noqa: DTZ007 - a day, no time
    except ValueError:
        return None


def form_lines(form: Form) -> Iterator[tuple[tuple[str, ...], list[Run]]]:
    """Each line of the report from the top, its runs from the left, with its heading's shape.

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
        line.sort(key=lambda run: run.left)
        if line[0].size > HEADING_SIZE and line[0].left < 30:
            section = heading_shape(line_text(line))
        else:
            yield section, line


def dollar_bounds(text: str) -> tuple[float, float | None] | None:
    """The ends of a band as the forms have it, the upper None for "over"; an exact amount is both.

    None if ``text`` is no amount.
    """
    if (amount := AMOUNT.fullmatch(text)) is None:
        return None
    low: float = float(amount["low"].replace(",", ""))
    high: str | None = amount["high"]
    return low, float(high.replace(",", "")) if high else None if amount["over"] else low
