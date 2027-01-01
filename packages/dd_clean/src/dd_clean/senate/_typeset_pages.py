"""The text of a typeset page with its places, which plain text loses.

``pages.page_text`` runs the columns of the reports since 2011 together: ``STAFF ASSISTANTGRAHAM,
REYNARD E``, a title and a name. The PDF says where each letter stands, and ``read_page`` gives the
text as runs of letters beside each other. The letters are decoded by pypdf and placed by us, with
its plain mode, which passes over nothing.
"""

from collections import Counter
from typing import Final, NamedTuple

from pypdf import PageObject
from pypdf.generic import DictionaryObject, IndirectObject, TextStringObject
from pypdf.generic._font import Font

GAP: Final = 2.5
"""Between two columns at least, in points: a space is some 1.3 wide, and a letter under 5 high."""
SPACE: Final = 0.9
"""Between two words, where the file moves on and writes no space."""


DRAWN: Final = 1000
"""Curves on a page at least where its letters are shapes: one that is read has a few lines."""


class Run(NamedTuple):
    """Letters that stand beside each other, without a gap of a column between them."""

    top: float
    """Of the line they stand on, from an edge of the page that is the same on every page."""
    left: float
    right: float
    text: str
    bold: bool


class Face(NamedTuple):
    """A font, and what of it has been looked up: the text and the width of a code."""

    font: Font
    bold: bool
    letters: dict[str, tuple[str, float]]


class _State(NamedTuple):
    """What a PDF's text operators have set."""

    face: Face | None = None
    size: float = 0.0
    letter_gap: float = 0.0
    word_gap: float = 0.0
    scale: float = 1.0


def read_page(page: PageObject, faces: dict[int, Face]) -> list[Run]:  # noqa: PLR0915
    """The runs of ``page`` read upright, in the order of the file.

    ``faces`` keeps the fonts from page to page. Left out is what stands sideways on the page as
    read: the page number. ``ValueError`` for an operator or a turn of the page not seen so far.
    """
    resources = page["/Resources"]
    listed = resources.get("/Font") if isinstance(resources, DictionaryObject) else None
    mine: dict[str, Face] = {}
    if isinstance(fonts := listed.get_object() if listed else None, DictionaryObject):
        for name in fonts:
            at = fonts.raw_get(name)
            held: int = at.idnum if isinstance(at, IndirectObject) else id(at)
            resource = at.get_object()
            if held not in faces and isinstance(resource, DictionaryObject):
                font: Font = Font.from_font_resource(resource)
                faces[held] = Face(font, "bold" in font.name.lower(), {})
            mine[name] = faces[held]
    turn: int = page.rotation % 360
    if turn not in {0, 90, 180, 270}:
        raise ValueError(f"a page turned by {turn}")
    state: _State = _State()
    kept: list[_State] = []
    moved: float = 0.0
    """Along the line since the last operator that placed the text."""
    runs: list[Run] = []

    def show(sent: object, cm: list[float], tm: list[float]) -> None:
        nonlocal moved
        if state.face is None or not isinstance(sent, (str, bytes)):
            raise ValueError(f"{sent!r} shown in no font")
        raw: bytes = (
            sent.original_bytes if isinstance(sent, TextStringObject) else
            sent.encode("latin-1") if isinstance(sent, str) else sent
        )  # fmt: skip
        font, bold, letters = state.face
        for code in font.decode(raw):
            if code not in letters:
                letters[code] = (
                    "".join(font.get_unicode_characters(code)).replace("\0", ""),
                    font.get_advance(code, font_size=1.0) / 1000,
                )
            letter, width = letters[code]
            ends: float = moved + width * state.size * state.scale
            (x0, y0), (x1, y1) = (
                (x * cm[0] + y * cm[2] + cm[4], x * cm[1] + y * cm[3] + cm[5])
                for x, y in (
                    (along * tm[0] + tm[4], along * tm[1] + tm[5]) for along in (moved, ends)
                )
            )
            moved = ends + (state.letter_gap + state.word_gap * (code == " ")) * state.scale
            left, right, top, slant = {
                0: (x0, x1, -y0, y1 - y0),
                90: (y0, y1, x0, x1 - x0),
                180: (-x0, -x1, y0, y1 - y0),
                270: (-y0, -y1, -x0, x1 - x0),
            }[turn]
            if abs(slant) > 0.01 or right < left:
                continue
            last: Run | None = runs[-1] if runs else None
            if (
                last
                and left < last.right - 0.5
                and any(
                    abs(run.top - top) < 0.3
                    and run.left - 0.5 < left
                    and right < run.right + 0.5
                    and letter in run.text
                    for run in runs[-4:]
                )
            ):
                continue  # printed again on top of itself: DO, DOCUM, CUME, ENT
            if (
                last
                and last.bold == bold
                and abs(last.top - top) < 0.3
                and -1 < left - last.right < GAP
            ):
                apart: str = (
                    " "
                    if left - last.right > SPACE and letter != " " and not last.text.endswith(" ")
                    else ""
                )
                runs[-1] = last._replace(right=right, text=last.text + apart + letter)
            else:
                runs.append(Run(top, left, right, letter, bold))

    def follow(operator: bytes, sent: list[object], cm: list[float], tm: list[float]) -> None:
        nonlocal state, moved
        match operator, sent:
            case b"Tj", [text, *_]:
                show(text, cm, tm)
            case b"TJ", [[*shown], *_]:
                for e in shown:
                    if isinstance(e, (int, float)):
                        moved -= float(e) / 1000 * state.size * state.scale
                    else:
                        show(e, cm, tm)
            case ((b"Td" | b"TD" | b"Tm" | b"T*" | b"BT"), _):
                moved = 0.0
            case b"Tf", [str() as name, int() | float() as size]:
                state = state._replace(face=mine.get(name), size=float(size))
            case b"Tc", [int() | float() as gap]:
                state = state._replace(letter_gap=float(gap))
            case b"Tw", [int() | float() as gap]:
                state = state._replace(word_gap=float(gap))
            case b"Tz", [int() | float() as scale]:
                state = state._replace(scale=float(scale) / 100)
            case b"q", _:
                kept.append(state)
            case b"Q", _ if kept:
                state = kept.pop()
            case ((b"'" | b'"'), _):
                raise ValueError(f"an operator that is not followed: {operator!r}")
            case _:
                pass

    page.extract_text(visitor_operand_before=follow)
    return [run._replace(text=text) for run in runs if (text := " ".join(run.text.split()))]


def is_picture(page: PageObject) -> bool:
    """Whether ``page`` may say something that is not text: it has an image, or letters drawn."""
    operators: Counter[bytes] = Counter()
    page.extract_text(visitor_operand_before=lambda operator, *_: operators.update([operator]))
    resources = page["/Resources"]
    listed = resources.get("/XObject") if isinstance(resources, DictionaryObject) else None
    objects = listed.get_object() if listed else None
    return operators[b"c"] >= DRAWN or (
        isinstance(objects, DictionaryObject)
        and any(
            isinstance(shown := at.get_object(), DictionaryObject)
            and shown.get("/Subtype") == "/Image"
            for at in objects.values()
        )
    )
