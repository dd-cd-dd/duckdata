"""The PDFs of the House's e-filing system as they are drawn: text and check boxes, each in place.

``pages.page_text`` runs the cells of a table together, and of a tick in a box it says nothing. Here
a page is its runs of text (``Run``) and its boxes (``Mark``) with where they stand, so that what
reads a form goes by its columns. Two programs have drawn the forms, one to 2021 and one since.
"""

import logging
from collections.abc import Sequence
from io import BytesIO
from typing import Final, NamedTuple

import pypdf
from pypdf.generic import ByteStringObject, DictionaryObject, TextStringObject
from pypdf.generic._font import Font

GLYPH_TO_ASCII: Final = 29
"""What a glyph's number in Georgia is short of its ASCII code: ``A`` is glyph 36."""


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


class Form(NamedTuple):
    """What a PDF draws, in the order it does."""

    runs: tuple[Run, ...]
    marks: tuple[Mark, ...]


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


def _letters(font: Font, shown: bytes) -> str:
    """The text of a string drawn in ``font``.

    The program to 2021 says ``g`` of some capitals, as in ``(gE)``: where the number of the glyph
    says the other case of the same letter, the glyph is what a reader sees.
    """
    codes: str = font.decode(shown)
    named: list[str] = font.get_unicode_characters(codes)
    if isinstance(font.encoding, dict) or "Georgia" not in font.name or len(codes) != len(named):
        return "".join(named)
    drawn: list[str] = [chr(ord(code) + GLYPH_TO_ASCII) for code in codes]
    return "".join(
        d if n.casefold() == d.casefold() else n for n, d in zip(named, drawn, strict=True)
    )


def _mark(kinds: bytes, xs: Sequence[float], ys: Sequence[float], painted: bytes) -> bool | None:
    """Whether a path is a tick or dot (true), a box or button (false) or anything else.

    A tick is two strokes, a dot a filled circle of 6 points, a box or button an outline of 9 with
    round corners.
    """
    wide, high = max(xs) - min(xs), max(ys) - min(ys)
    match painted:
        case b"S" if kinds == b"mll" and 4 < wide < 7 and 4 < high < 7:
            return True
        case b"f" if b"c" in kinds and 5 < wide < 7 and 5 < high < 7:
            return True
        case b"S" if b"c" in kinds and 8 < wide < 10 and 8 < high < 10:
            return False
        case _:
            return None


def _page(page: pypdf.PageObject, page_no: int) -> Form:
    """The runs of text and the marks of one page."""
    fonts: dict[str, Font] = _fonts(page.get("/Resources"))
    height: float = float(page.mediabox.height)
    runs: list[Run] = []
    marks: list[Mark] = []
    font: Font | None = None
    size: float = 0.0
    saved: list[tuple[Font | None, float]] = []
    fresh: bool = True
    path: list[tuple[bytes, float, float]] = []

    def follow(
        operator: bytes, operands: Sequence[object], cm: list[float], tm: list[float]
    ) -> None:
        """Take in one operator of the page: ``cm`` and ``tm`` are where it finds the pen."""
        nonlocal font, size, fresh

        def place(x: float, y: float) -> tuple[float, float]:
            """A point as its distance from the top of the page and from the left."""
            return height - (x * cm[1] + y * cm[3] + cm[5]), x * cm[0] + y * cm[2] + cm[4]

        match operator, operands:
            case b"q", _:
                saved.append((font, size))
            case b"Q", _ if saved:
                font, size = saved.pop()
            case b"BT", _:
                fresh = True
            case b"Tf", [name, int() | float() as points]:
                font, size, fresh = fonts[str(name)], points, True
            case (b"Tj", shown) | (b"TJ", [[*shown]]):
                if font is None:
                    raise ValueError(f"page {page_no}: text in no font")
                text: str = "".join(
                    _letters(font, s.original_bytes)
                    for s in shown
                    if isinstance(s, ByteStringObject | TextStringObject)
                )
                top, left = place(tm[4], tm[5])
                if "Marlett" in font.name:  # a box to 2021: gfedc, b its tick; nmlkj and i
                    marks.extend(Mark(page_no, top, left, c in "bi") for c in text if c in "cbji")
                elif not fresh and abs(runs[-1].top - top) < 1:
                    runs[-1] = runs[-1]._replace(text=runs[-1].text + text)
                else:
                    points = round(size * abs(tm[3] * cm[3]), 2)
                    runs.append(Run(page_no, top, left, points, "Bold" in font.name, text))
                    fresh = False
            case b"'" | b'"', _:
                raise ValueError(f"page {page_no}: text drawn by another operator, {operator}")
            case b"m" | b"l" | b"c", [*_, int() | float() as x, int() | float() as y]:
                path.append((operator, *place(x, y)))
            case b"S" | b"f" | b"n" | b"s" | b"B" | b"f*", _:
                if path:
                    kinds, tops, lefts = zip(*path, strict=True)
                    if (ticked := _mark(b"".join(kinds), lefts, tops, operator)) is not None:
                        middle = ((max(tops) + min(tops)) / 2, (max(lefts) + min(lefts)) / 2)
                        marks.append(Mark(page_no, *middle, ticked))
                path.clear()

    page.extract_text(visitor_operand_before=follow)
    return Form(tuple(runs), tuple(marks))


def read_form(pdf: bytes) -> Form:
    """The runs of text and the marks of ``pdf``; raises whatever pypdf does, or ``ValueError``."""
    logging.getLogger("pypdf").setLevel(logging.CRITICAL)
    pages: list[Form] = [
        _page(page, page_no) for page_no, page in enumerate(pypdf.PdfReader(BytesIO(pdf)).pages, 1)
    ]
    return Form(
        tuple(run for page in pages for run in page.runs),
        tuple(mark for page in pages for mark in page.marks),
    )
