"""What the PDF of a gift travel filing says on its two post-travel forms and its approval letter.

``read_filing`` takes one PDF. What is filled in on a page is in one of three places: in the fields
of the form (widgets), in notes laid over it (annotations), or, once the form has been printed to a
file, among the page's own text. Each has a position, and the Committee's blank forms do not move:
so an answer is known by where it stands, whatever its field is called. ``_TRAVELER`` and
``_SPONSOR`` have the places, one column per version of a form. A form is taken for a version only
if its numbered questions stand where that version has them, all shifted and scaled alike.

Nothing is read from a scan, even one with text: that is the guess of somebody's scanner.
"""

import io
import logging
import math
import re
import signal
from collections.abc import Iterator, Mapping, Sequence
from datetime import date
from itertools import groupby, pairwise
from statistics import linear_regression
from typing import Final, Literal, NamedTuple, Never

import pypdf
from pypdf.generic import (
    ArrayObject,
    ContentStream,
    DictionaryObject,
    FloatObject,
    NameObject,
    PdfObject,
    StreamObject,
)

from dd_clean._documents import PAGE_S

type Form = Literal["employee", "member", "sponsor", "approval"]
"""The Employee and the Member/Officer Post-Travel Disclosure Form, the Sponsor Post-Travel
Disclosure Form, the letter by which the Committee on Ethics approves the trip."""
type ParseStatus = Literal["parsed", "partial", "unparsed_scan", "unparsed_form", "unparsed_blank"]
"""Of a page: everything asked for is read; some is; the text is a scanner's; the layout is none we
know; the form's own words are text, but nothing that was filled in is."""
type EntryKind = Literal["field", "checkbox", "signature", "note", "typed"]
type Matrix = tuple[float, float, float, float, float, float]


LEAP: Final = 1000
"""Thousandths of the font's size: a gap this wide in a string parts two answers."""
DRIFT: Final = 0.8
"""Points a question may stand off its place. Those of a scanned page stand off by more."""
EMPTY: Final = frozenset("o□❑❏¨q")
"""A box not ticked, in the letters of the fonts of signs."""
SCAN: Final = 0.7
"""Of a page: where images cover this share, it is a scan, and its text a scanner's."""


class Entry(NamedTuple):
    """Something filled in on, or laid over, a page; ``left`` and ``bottom`` in points."""

    page_no: int
    entry_no: int
    entry_kind: EntryKind
    field_name: str | None
    question: str | None
    entry_text: str
    left: float
    bottom: float


class TravelerForm(NamedTuple):
    """A post-travel form of a Member, an officer or an employee."""

    page_no: int
    form: Form
    form_version: str | None
    parse_status: ParseStatus
    unread_answers: list[str]
    is_amendment: bool | None
    traveler_name: str | None
    has_relative: bool | None
    relative_name: str | None
    relative_relation: str | None
    departure_date: date | None
    return_date: date | None
    personal_dates: str | None
    departure_city: str | None
    destination: str | None
    return_city: str | None
    sponsors: str | None
    meetings_attended: str | None
    attended_all: bool | None
    not_attended_reason: str | None
    signed_date: date | None
    supervisor_name: str | None
    supervisor_signed_date: date | None


class SponsorForm(NamedTuple):
    """A sponsor's post-travel form, without its table of expenses."""

    page_no: int
    form_version: str | None
    parse_status: ParseStatus
    unread_answers: list[str]
    is_amendment: bool | None
    sponsors: str | None
    destination: str | None
    departure_date: date | None
    return_date: date | None
    travelers: str | None
    is_actual_cost: bool | None
    signer_name: str | None
    signer_title: str | None
    signer_organization: str | None
    signed_date: date | None


type Person = Literal["traveler", "relative"]
type ExpenseType = Literal["transportation", "lodging", "meals", "other"]
type AmountStatus = Literal["stated", "none", "unread"]
"""An amount; nothing was spent, in words (``N/A``); something is written there, but no amount, or
none that can be told from the other numbers."""


class Expense(NamedTuple):
    """An amount in a cell of a sponsor's form, or why there is none."""

    page_no: int
    person: Person
    expense_type: ExpenseType
    item_no: int
    amount_status: AmountStatus
    amount_usd: float | None
    description: str | None
    cell_text: str


class Approval(NamedTuple):
    """A letter of the Committee on Ethics that approves a trip."""

    page_no: int
    parse_status: ParseStatus
    unread_answers: list[str]
    letter_date: date | None
    addressee: str | None
    is_relative_approved: bool | None
    relative_relation: str | None
    destination: str | None
    departure_date: date | None
    return_date: date | None
    sponsors: str | None
    is_late_request: bool | None
    is_retroactive: bool | None
    conditions: str | None


class Filing(NamedTuple):
    """Everything ``read_filing`` finds in a PDF; ``failed`` where pypdf cannot open it.

    ``lost`` has the pages it cannot read, or not within ``PAGE_S``.
    """

    entries: list[Entry]
    traveler_forms: list[TravelerForm]
    sponsor_forms: list[SponsorForm]
    expenses: list[Expense]
    approvals: list[Approval]
    lost: list[int]
    failed: bool = False


class _Box(NamedTuple):
    left: float
    bottom: float
    right: float
    top: float


class _Found(NamedTuple):
    kind: EntryKind
    name: str | None
    """Of the field."""
    question: str | None
    said: str
    box: _Box


class _Layout(NamedTuple):
    form: Form
    version: str
    baselines: tuple[float, ...]
    """Where questions 1 to 6 stand, from the foot of the page."""
    answers: Mapping[str, tuple[_Box, ...]]
    """The box or the lines each answer goes in, by question."""


class _Fit(NamedTuple):
    layout: _Layout
    scale: float
    left: float
    bottom: float


class _Run(NamedTuple):
    text: str
    left: float
    bottom: float
    right: float
    ink: float
    """Where its first letter stands, after any spaces."""
    symbol: bool
    """In a font of signs, such as the black square that ticks a box."""


_TRAVELER: Final = """
-                        | employee 12/2018 | employee 3/2021  | employee 7/2023  | member 12/2018   | member 3/2021    | member 7/2023
questions                | 549.0 528.6 491.4 454.2 433.8 413.4 | 549.6 529.2 492.0 454.8 434.4 414.0 | 544.4 524.0 486.8 449.7 429.4 409.0 | 549.0 528.6 491.4 454.2 433.8 413.4 | 550.0 529.6 492.4 455.2 434.9 414.4 | 533.5 513.1 475.9 438.7 418.3 397.9
original?                | 448 664 457 673  | 454 657 467 671  | 465 670 476 681  | 448 664 457 674  | 454 657 467 671  | 475 667 491 681
amendment?               | 509 664 518 673  | 511 658 524 672  | 518 671 528 681  | 509 664 519 674  | 511 658 524 672  | 531 668 544 681
traveler_name            | 140 548 569 567  | 140 546 569 565  | 137 542 582 560  | 140 548 569 567  | 140 549 569 568  | 149 533 582 551
relative_name            | 217 527 503 547  | 217 525 503 545  | 216 523 503 541  | 217 527 503 547  | 217 528 503 548  | 217 512 503 530
no_relative?             | 559 528 569 538  | 557 526 570 540  | 524 524 535 534  | 558 529 568 538  | 557 529 570 543  | 522 513 537 525
spouse?                  | 182 512 191 521  | 178 508 192 523  | 181 508 192 517  | 182 511 192 522  | 178 511 192 526  | 179 494 195 506
child?                   | 240 511 251 521  | 236 508 249 523  | 240 507 252 517  | 241 510 250 521  | 236 511 249 526  | 241 496 253 507
other?                   | 293 511 303 521  | 288 508 301 523  | 294 506 305 517  | 294 511 303 521  | 288 511 301 526  | 292 495 306 507
other_relation           | 382 510 569 526  | 377 508 569 524  | 382 505 582 522  | 382 510 569 526  | 377 511 569 527  | 384 494 580 511
departure_date           | 157 490 327 509  | 157 488 327 508  | 147 486 328 504  | 157 490 327 509  | 157 491 327 510  | 147 475 327 493
return_date              | 382 490 569 509  | 382 488 569 508  | 382 486 582 504  | 382 490 569 509  | 382 491 569 510  | 381 476 582 493
personal_dates           | 223 473 503 489  | 223 471 503 487  | 216 469 503 485  | 223 473 503 489  | 223 474 503 490  | 216 458 503 474
no_personal_dates?       | 559 475 568 484  | 556 472 569 486  | 524 469 535 480  | 558 474 569 484  | 556 475 569 489  | 522 459 536 471
departure_city           | 129 453 250 472  | 129 451 250 470  | 122 449 250 467  | 129 453 250 472  | 129 454 250 473  | 122 438 250 456
destination              | 316 453 415 472  | 316 451 415 470  | 304 449 415 467  | 316 453 415 472  | 316 454 415 473  | 304 438 415 456
return_city              | 476 453 569 472  | 476 451 569 470  | 473 449 582 467  | 476 453 569 472  | 476 454 569 473  | 476 437 582 456
sponsors                 | 212 432 569 452  | 212 430 569 450  | 212 427 582 446  | 212 432 569 452  | 212 433 569 453  | 220 418 582 436
meetings_attended        | 239 412 569 431  | 56 367 569 412   | 242 408 582 426  | 404 412 569 431  | 54 344 567 409   | 403 396 582 414
meetings_attended        | 58 392 569 411   |                  | 56 389 582 407   | 58 392 569 411   |                  | 54 333 582 394
meetings_attended        |                  |                  |                  | 58 371 569 391   |                  |
meetings_attended        |                  |                  |                  | 58 351 569 370   |                  |
sponsor_form_attached?   | 65 355 75 366    | 63 336 77 349    | 63 355 73 366    | 65 314 76 324    | 63 314 77 327    | 64 291 77 303
primary_form_attached?   | 65 338 75 349    | 63 320 77 332    | 63 336 74 348    | 65 298 76 307    | 63 298 77 310    | 63 274 77 287
traveler_form_attached?  | 65 308 75 318    | 63 291 77 303    | 63 308 72 317    | 65 268 76 276    | 63 269 77 281    | 62 244 75 256
approval_attached?       | 65 292 75 301    | 63 274 77 286    | 62 292 72 301    | 65 249 76 261    | 63 252 77 264    | 63 228 78 241
attended_all?            | 270 254 281 264  | 63 252 77 265    | 63 271 73 281    | 271 214 280 223  | 63 230 77 243    | 65 207 77 219
not_attended_reason      | 135 233 569 253  | 132 192 569 232  | 137 237 582 255  | 135 192 569 212  | 65 150 569 192   | 148 176 582 195
not_attended_reason      | 65 217 571 232   |                  | 56 215 582 234   | 68 165 571 185   |                  | 54 150 582 168
signature                | 135 161 386 181  | 135 151 386 176  | 145 168 382 187  | 168 71 569 90    | 168 71 569 90    | 173 57 582 75
signed_date              | 426 161 569 181  | 427 154 569 174  | 425 168 582 187  | 393 42 569 62    | 393 43 569 63    | 402 31 582 50
supervisor_name          | 179 80 388 99    | 179 72 388 92    | 182 87 387 105   |                  |                  |
supervisor_signed_date   | 426 80 569 99    | 426 72 569 92    | 425 87 582 105   |                  |                  |
supervisor_signature     | 195 52 569 71    | 195 45 569 70    | 198 60 582 79    |                  |                  |
"""  # noqa: E501 - a table reads by its columns
"""Left, bottom, right and top of each answer, in points, from the fields of the Committee's own
fillable forms. A box to tick has a question mark; an answer of several lines has several rows."""
_SPONSOR: Final = """
-                        | sponsor 12/2018  | sponsor 3/2021   | sponsor 7/2023
questions                | 551.4 517.8 501.0 484.2 452.4 284.9 | 528.0 509.4 490.8 472.2 438.6 291.6 | 552.7 523.1 506.3 489.5 457.9 290.5
original?                | 447 663 458 674  | 454 657 467 671  | 480 670 495 683
amendment?               | 509 663 519 674  | 511 658 524 672  | 533 669 546 681
sponsors                 | 201 550 569 566  | 201 526 569 544  | 332 552 582 568
sponsors                 | 57 533 569 548   |                  | 58 535 582 551
destination              | 151 516 569 532  | 151 508 569 524  | 149 522 582 536
departure_date           | 140 500 300 515  | 140 490 300 506  | 136 505 300 521
return_date              | 377 500 569 515  | 377 490 570 506  | 372 504 582 520
travelers                | 157 483 569 499  | 157 471 569 487  | 157 488 582 503
traveler transportation  | 142 352 248 400  | 138 349 253 385  | 142 358 248 405
traveler lodging         | 251 352 357 400  | 255 348 341 384  | 251 358 357 405
traveler meals           | 359 352 454 400  | 344 348 424 384  | 360 358 454 405
traveler other           | 456 352 575 400  | 427 348 570 384  | 457 358 574 405
relative transportation  | 142 302 248 350  | 137 309 252 346  | 142 308 248 355
relative lodging         | 251 302 357 350  | 255 309 341 346  | 251 308 357 355
relative meals           | 359 302 454 350  | 344 309 424 346  | 360 308 454 355
relative other           | 456 302 575 350  | 427 309 570 346  | 457 308 574 355
is_actual_cost?          | 205 271 215 281  | 50 289 66 304    | 53 290 64 302
signature                | 85 222 388 241   | 85 227 388 250   | 85 233 388 249
signed_date              | 421 222 564 238  | 421 227 564 243  | 434 234 582 250
signer_name              | 69 195 388 211   | 69 200 388 216   | 71 205 388 221
signer_title             | 421 195 564 211  | 421 200 564 216  | 427 204 582 220
signer_organization      | 102 167 564 183  | 102 172 564 188  | 105 177 582 193
is_officer?              | 447 147 456 158  | 34 151 50 166    | 47 157 58 168
address                  | 80 118 564 134   | 80 124 564 140   | 85 131 582 147
email                    | 404 92 564 107   | 69 97 366 112    | 404 103 582 119
telephone                | 85 92 366 107    | 421 97 564 112   | 89 102 366 118
"""  # noqa: E501
_FORMS: Final[Mapping[str, Form]] = {
    "employee": "employee",
    "member": "member",
    "sponsor": "sponsor",
}
_PEOPLE: Final[tuple[Person, ...]] = ("traveler", "relative")
_CATEGORIES: Final[tuple[ExpenseType, ...]] = ("transportation", "lodging", "meals", "other")


def _layouts(table: str) -> Iterator[_Layout]:
    rows: list[list[str]] = [line.split("|") for line in table.strip().splitlines()]
    for n in range(1, len(rows[0])):
        form, version = rows[0][n].split()
        answers: dict[str, tuple[_Box, ...]] = {}
        for question, *cells in rows[2:]:
            if place := cells[n - 1].split():
                left, bottom, right, top = map(float, place)
                answers[question.strip()] = (
                    *answers.get(question.strip(), ()),
                    _Box(left, bottom, right, top),
                )
        yield _Layout(_FORMS[form], version, tuple(map(float, rows[1][n].split())), answers)


LAYOUTS: Final[tuple[_Layout, ...]] = (*_layouts(_TRAVELER), *_layouts(_SPONSOR))


def form_of(page_text: str) -> Form | None:
    """Which form or letter a page is, by the printed words that no other page has together."""
    words: str = re.sub(r"[^a-z]", "", page_text.replace("ﬃ", "ffi").replace("ﬁ", "fi").lower())
    if re.search(r"ethicsherebyapprovesyour|committeeapprovesyourrequestforretroactive", words):
        return "approval"
    if "describemeetingsandevents" in words and "nameoftraveler" in words:
        return "employee" if "supervisingmember" in words else "member"
    if "actualamount" in words and "namesoftravelers" in words and "familymember" in words:
        return "sponsor"
    if titled := re.search(  # where a scanner has misread the questions
        r"(employee|officer|sponsor)posttraveldisclosureform.{0,60}thisform(?:isfor|must)", words
    ):
        kind: str = titled[1]
        return "employee" if kind == "employee" else "sponsor" if kind == "sponsor" else "member"
    return None


def _mul(a: Matrix, b: Matrix) -> Matrix:
    return (
        a[0] * b[0] + a[1] * b[2],
        a[0] * b[1] + a[1] * b[3],
        a[2] * b[0] + a[3] * b[2],
        a[2] * b[1] + a[3] * b[3],
        a[4] * b[0] + a[5] * b[2] + b[4],
        a[4] * b[1] + a[5] * b[3] + b[5],
    )


def _dictionary(held: object) -> DictionaryObject:
    """``held``, looked up where it is a reference; empty where it is no dictionary."""
    found: object = held.get_object() if isinstance(held, PdfObject) else held
    return found if isinstance(found, DictionaryObject) else DictionaryObject()


def _list(held: object) -> list[object]:
    found: object = held.get_object() if isinstance(held, PdfObject) else held
    return list(found) if isinstance(found, ArrayObject) else []


def _numbers(held: object) -> list[float]:
    return [float(n) for n in _list(held) if isinstance(n, int | float)]


def _matrix(numbers: Sequence[float]) -> Matrix:
    match numbers:
        case [a, b, c, d, e, f]:
            return (a, b, c, d, e, f)
        case _:
            return (1, 0, 0, 1, 0, 0)


def _width(font: DictionaryObject, shown: object) -> float:
    """How far ``shown`` moves the pen, in thousandths of the font's size.

    Half of it for a letter whose width the font does not give by its code.
    """
    widths, first = _numbers(font.get("/Widths")), font.get("/FirstChar")
    start: int = first if isinstance(first, int) else 0
    codes: Sequence[int] = (
        (shown[::2] if font.get("/Subtype") == "/Type0" else shown)
        if isinstance(shown, bytes)
        else [ord(c) for c in shown]
        if isinstance(shown, str)
        else []
    )
    return sum(widths[c - start] if 0 <= c - start < len(widths) else 500 for c in codes)


def _parted(page: pypdf.PageObject, reader: pypdf.PdfReader) -> None:
    """Have pypdf give each piece of the page's text where it starts.

    It joins what stands on one line, so the four costs of a row are one text. An ``ET`` before
    each move ends a piece and changes nothing else; a leap inside one string is made a move.
    """
    if (held := page.get("/Contents")) is None:
        return
    # as bytes, or what a font numbers in its own way is read as letters here, for good
    content = ContentStream(held, reader, "bytes")
    fonts: DictionaryObject = _dictionary(_dictionary(page.get("/Resources")).get("/Font"))
    font, size = DictionaryObject(), 1.0
    operations: list[tuple[list[PdfObject], bytes]] = []
    for operands, operator in content.operations:
        match operator, operands:
            case b"Tf", [name, int() | float() as points]:
                font, size = _dictionary(fonts.get(name)), float(points)
            case b"Td" | b"TD" | b"Tm" | b"T*", _:
                operations.append(([], b"ET"))
            case b"TJ", [list() as shown] if any(
                isinstance(s, int | float) and s < -LEAP for s in shown
            ):
                piece: ArrayObject = ArrayObject()
                moved: float = 0
                for s in shown:
                    if isinstance(s, int | float) and s < -LEAP:
                        step: float = (
                            (
                                sum(
                                    -p if isinstance(p, int | float) else _width(font, p)
                                    for p in piece
                                )
                                - s
                            )
                            * size
                            / 1000
                        )
                        operations += [
                            ([piece], b"TJ"),
                            ([], b"ET"),
                            ([FloatObject(step), FloatObject(0)], b"Td"),
                        ]
                        moved, piece = moved + step, ArrayObject()
                    else:
                        piece.append(s)
                operations += [
                    ([piece], b"TJ"),
                    ([], b"ET"),
                    ([FloatObject(-moved), FloatObject(0)], b"Td"),
                ]
                continue
            case _:
                pass
        operations.append((operands, operator))
    parted = ContentStream(None, reader, "bytes")
    parted.operations = operations
    page[NameObject("/Contents")] = parted


def _runs(page: pypdf.PageObject, reader: pypdf.PdfReader) -> tuple[list[_Run], float]:
    """The pieces of text of a page, and the share of it that images cover."""
    _parted(page, reader)
    runs: list[_Run] = []
    covered: list[float] = []
    # the matrix and the resources of the page, then of each form XObject it is drawing
    within: list[tuple[Matrix, DictionaryObject]] = [
        ((1, 0, 0, 1, 0, 0), _dictionary(page.get("/Resources")))
    ]

    def before(operator: bytes, operands: list[object], cm: list[float], _: list[float]) -> None:
        if operator == b"Do" and operands:
            outer, resources = within[-1]
            drawn = _dictionary(_dictionary(resources.get("/XObject")).get(operands[0]))
            at: Matrix = _mul(_matrix(cm), outer)
            if drawn.get("/Subtype") == "/Image":
                covered.append(abs(at[0] * at[3] - at[1] * at[2]))
            own = _dictionary(drawn.get("/Resources"))
            within.append((_mul(_matrix(_numbers(drawn.get("/Matrix"))), at), own or resources))

    def after(operator: bytes, operands: list[object], _: list[float], __: list[float]) -> None:
        if operator == b"Do" and operands:
            within.pop()

    def shown(text: str, cm: list[float], tm: list[float], font: object, size: float) -> None:
        if text.strip():
            at: Matrix = _mul(_mul(_matrix(tm), _matrix(cm)), within[-1][0])
            named = _dictionary(font)
            lead: int = len(text) - len(text.lstrip())
            space: float = at[0] * size / 1000
            runs.append(
                _Run(
                    text,
                    at[4],
                    at[5],
                    at[4] + space * _width(named, text.rstrip()),
                    at[4] + space * _width(named, text[:lead]),
                    bool(re.search("dingbat|symbol", str(named.get("/BaseFont")), re.IGNORECASE)),
                )
            )

    page.extract_text(
        visitor_operand_before=before, visitor_operand_after=after, visitor_text=shown
    )
    return runs, sum(covered) / (float(page.mediabox.width) * float(page.mediabox.height))


def _fitted(runs: Sequence[_Run], form: Form, version: str) -> _Fit | None:
    """The version of ``form`` whose questions stand as those of ``runs`` do.

    With how the page is shifted and scaled against it. One of the name ``version`` is taken before
    any other.
    """
    stands: dict[int, _Run] = {}
    for run in sorted(runs, key=lambda r: r.left):  # a line can begin with 5., of a rule's clause
        if number := re.match(r"\s*([1-6])(?:\.|$)", run.text):
            stands.setdefault(int(number[1]), run)
    fits: list[tuple[bool, float, _Fit]] = []
    for layout in LAYOUTS:
        pairs: list[tuple[float, float]] = [
            (at, stands[n].bottom) for n, at in enumerate(layout.baselines, 1) if n in stands
        ]
        if layout.form != form or len(pairs) < 4:
            continue
        line = linear_regression(*zip(*pairs, strict=True))
        if 0.5 < line.slope < 2 and all(
            abs(line.slope * at + line.intercept - got) < DRIFT for at, got in pairs
        ):
            left: float = min(stands[n].left for n in stands) - 35.8 * line.slope
            off: float = max(abs(at - got) for at, got in pairs)
            fits.append(
                (layout.version != version, off, _Fit(layout, line.slope, left, line.intercept))
            )
    return min(fits, key=lambda f: f[:2])[2] if fits else None


def _question(fit: _Fit, box: _Box) -> str | None:
    """Which answer of the form ``box``, of something on the page, is."""
    left, bottom = (box.left - fit.left) / fit.scale, (box.bottom - fit.bottom) / fit.scale
    right, top = (box.right - fit.left) / fit.scale, (box.top - fit.bottom) / fit.scale
    best, most = None, 0.5
    for question, places in fit.layout.answers.items():
        for place in places:
            wide = min(right, place.right + 2) - max(left, place.left - 4)
            high = min(top, place.top + 2) - max(bottom, place.bottom - 4)
            if wide > 0 and high > 0:
                area: float = min(
                    (right - left) * (top - bottom),
                    (place.right - place.left) * (place.top - place.bottom),
                )
                if area > 0 and (share := wide * high / area) > most:
                    best, most = question, share
    return best


def _words(text: str) -> str:
    """``text`` as it can be stored: no NUL, no lone surrogate, one kind of space and line end."""
    plain: str = text.replace("\0", "").replace("\xa0", " ")
    plain = plain.replace("\r\n", "\n").replace("\r", "\n").strip()
    return plain.encode(errors="replace").decode()


def _drawn(widget: DictionaryObject, reader: pypdf.PdfReader) -> str | None:
    """The text a field's place on the page is drawn with; null where that is not plain letters."""
    look = _dictionary(_dictionary(widget.get("/AP")).get("/N"))
    if not isinstance(look, StreamObject):
        return None
    drawn: bytes = b""
    for operands, operator in ContentStream(look, reader, "bytes").operations:
        match operator, operands:
            case b"Tj" | b"'" | b'"', [*_, bytes() as shown]:
                drawn += (b"" if operator == b"Tj" else b"\n") + shown
            case b"TJ", [list() as pieces]:
                for s in pieces:
                    apart: bool = isinstance(s, int | float) and s < -200  # as far as a space
                    drawn += s if isinstance(s, bytes) else b" " * apart
            case b"Td" | b"TD", [_, int() | float() as down] if down:
                drawn += b"\n"
            case b"T*", _:
                drawn += b"\n"
            case b"Do", _:
                return None
            case _:
                pass
    text: str = drawn.decode("latin-1")
    return text if text.isascii() and "".join(text.split()).isprintable() else None


def _filled(widget: DictionaryObject, parent: DictionaryObject, reader: pypdf.PdfReader) -> str:
    """What a field of text shows; empty where it shows nothing.

    A widget without a name is one of the places of its parent, the field, and a value of its own
    is left from an earlier use of the blank. But where PDFs were joined, fields of one name also
    share one value, and only what is drawn is that of each. The value has more where both say
    the same: the letters that are not plain, and the end of a text too long for its box.
    """
    held: object = (parent if "/T" in parent and "/T" not in widget else widget).get("/V")
    value: object = held.get_object() if isinstance(held, PdfObject) else held
    said: str = _words(value) if isinstance(value, str) else ""
    if (drawn := _drawn(widget, reader)) is None:
        return said
    shown, meant = (re.sub(r"[\W_]", "", t).casefold() for t in (drawn, said))
    return said if shown and meant.startswith(shown) else re.sub(r" +", " ", _words(drawn))


def _overlaid(page: pypdf.PageObject, reader: pypdf.PdfReader) -> Iterator[_Found]:
    """What is filled in on a page in fields, or written over it in notes, with where it is.

    A box not ticked, a field left empty and a note without words are not here.
    """
    for held in _list(page.get("/Annots")):
        note = _dictionary(held)
        parent = _dictionary(note.get("/Parent"))
        match _numbers(note.get("/Rect")):
            case [a, b, c, d]:
                box = _Box(min(a, c), min(b, d), max(a, c), max(b, d))
            case _:
                continue
        flags: object = note.get("/F")
        if isinstance(flags, int) and flags & 2:  # hidden
            continue
        if note.get("/Subtype") != "/Widget":
            said: object = note.get("/Contents")
            if (
                note.get("/Subtype") not in {"/Link", "/Popup"}
                and isinstance(said, str)
                and (words := _words(said))
            ):
                yield _Found("note", None, None, words, box)
            continue
        name: str = ".".join(str(n) for n in (parent.get("/T"), note.get("/T")) if n is not None)
        kind: object = note.get("/FT") or parent.get("/FT")
        state: object = note.get("/AS")
        if kind == "/Btn":  # the state shown, as the fields of a group share one value
            if isinstance(state, str) and state != "/Off":
                yield _Found("checkbox", name, None, state.removeprefix("/"), box)
        elif kind == "/Sig":
            if value := _dictionary(note.get("/V") or parent.get("/V")):
                signed: str = " ".join(str(value[k]) for k in ("/Name", "/M") if k in value)
                yield _Found("signature", name, None, _words(signed) or "signed", box)
        elif words := _filled(note, parent, reader):
            yield _Found("field", name, None, words, box)


def _typed(runs: Sequence[_Run], fit: _Fit) -> Iterator[_Found]:
    """The answers of a form that has been printed to a file: what stands among its own words."""
    placed: dict[str, list[_Run]] = {}
    for whole in runs:
        # the lines to write on, and the form's own words that stand close to an answer
        run = whole._replace(
            text=re.sub(r"_{2,}|\b(?:Return City|Date):\s*$|^\s*OR\s*$", "", whole.text)
        )
        text: str = run.text.strip().strip("_")
        spot = _Box(run.ink, run.bottom, run.ink + 6 * fit.scale, run.bottom + 6 * fit.scale)
        if text and (question := _question(fit, spot)):
            if question.endswith("?"):
                if (run.symbol and text not in EMPTY) or text in {"X", "x", "✓", "✔", "■"}:
                    yield _Found("checkbox", None, question, "X", spot)
            else:
                placed.setdefault(question, []).append(run)
    for question, parts in placed.items():
        lines: list[list[_Run]] = []
        for run in sorted(parts, key=lambda r: -r.bottom):
            if lines and abs(lines[-1][0].bottom - run.bottom) < 3:
                lines[-1].append(run)
            else:
                lines.append([run])
        text = ""
        for line in lines:
            end: float = math.inf
            for run in sorted(line, key=lambda r: r.ink):
                text += (" " if run.ink - end > 1.2 * fit.scale else "") + run.text.strip("\n_")
                end = run.right
            text = text.rstrip() + "\n"
        first = lines[0][0]
        box = _Box(first.ink, first.bottom, first.right, first.bottom + 6)
        if words := _words(text):
            yield _Found("typed", None, question, words, box)


_MONTHS: Final = "janfebmaraprmayjunjulaugsepoctnovdec"


def day(text: str | None) -> date | None:
    """The one day ``text`` says, such as ``8/10/21`` or ``Friday, March 11, 2022``; else null."""
    if text is None:
        return None
    found: list[tuple[str, str, str]] = re.findall(
        r"(?<!\d)(\d{1,2})\s*[/.-]\s*(\d{1,2})\s*[/.-]\s*(\d{4}|\d{2})(?!\d)", text
    ) + re.findall(
        r"\b((?:jan|feb|mar|apr|may|june?|july?|aug|sept?|oct|nov|dec)[a-z]*)\.?\s*(\d{1,2})"
        r"(?:st|nd|rd|th)?\s*[.,]?\s*(\d{4})(?!\d)",
        text.lower(),
    )
    match found:
        case [(month, of_month, year)]:
            try:
                return date(
                    int(year) + (2000 if len(year) == 2 else 0),
                    int(month) if month.isdigit() else _MONTHS.index(month[:3]) // 3 + 1,
                    int(of_month),
                )
            except ValueError:
                return None
        case _:
            return None


def days(text: str) -> tuple[date | None, date | None]:
    """First and last day of ``October 13 to 15, 2021`` or ``February 28 to March 1, 2025``."""
    match re.fullmatch(
        r"(\w+) (\d+)(?:, ?(\d{4}))?(?: ?(?:to|-|\u2013|through|and) ?"
        r"(?:(\w+) )?(\d+))?(?:, ?(\d{4}))?",
        text.strip(" ,."),
    ):
        case re.Match() as said:
            month, first, year, to_month, last, to_year = said.groups()
            end: str | None = to_year or year
            return (
                day(f"{month} {first}, {year or end}"),
                day(f"{to_month or month} {last or first}, {end}"),
            )
        case _:
            return None, None


_MONEY: Final = r"\$\s*(?:\d{1,3}(?:,\d{3})+|\d+)?(?:\.\d{1,2})?(?![\d.,]*\d)"
_BARE: Final = (
    r"(?<![A-Za-z\d/.,$-])(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d{2})?"
    r"(?![\d/%]|[.,]\d|-\d|(?:st|nd|rd|th)\b)"
)


type Amounts = tuple[AmountStatus, list[tuple[float | None, str | None]]]
UNREAD: Final[Amounts] = ("unread", [(None, None)])


def amounts(cell: str) -> Amounts:
    """The amounts of a cell of costs, each with what it is for.

    A total is left out where the other amounts add up to it, and the cell is ``unread`` where a
    total is named and they do not, or where a number may or may not be an amount.
    """
    text: str = re.sub(r"[ \t\xa0]+", " ", cell.replace("\r", "\n")).strip()
    if re.fullmatch(r"(?i)(?:n\s*[/.]?\s*a\.?|none|-+|-0-|x)", text):
        return "none", [(None, None)]

    def read(pattern: str) -> list[tuple[int, int, float]]:
        return [
            (m.start(), m.end(), float(re.sub(r"[$,\s]", "", m[0]) or "nan"))
            for m in re.finditer(pattern, text)
            if not re.match(
                r"/(?=[a-z])| ?/ ?(?:day|night|person)\b| (?:per|each|an?) ", text[m.end() :]
            )  # a rate
        ]

    def parted(found: list[tuple[int, int, float]]) -> int | None:
        """Which of the amounts is the sum of the others: the first, or the last."""
        sums: list[float] = [n for *_, n in found]
        for at in (0, -1) if len(found) > (1 if summed else 2) else ():
            if abs(sum(sums) - 2 * sums[at]) < 0.011:
                return at
        return None

    summed: bool = re.search(r"=|\btotal\b", text, re.IGNORECASE) is not None
    dollars = read(_MONEY)
    bare = [b for b in read(_BARE) if not any(s <= b[0] < e for s, e, _ in dollars)]
    both = sorted(dollars + bare)
    found, total = dollars, parted(dollars)
    if total is None and bare:
        if (total := parted(both)) is not None:
            found = both
        elif not dollars:  # amounts without a sign: one to a line, first on it
            found = [
                b
                for b in bare
                if text[: b[0]].rstrip(" ")[-1:] in {"", "\n"}
                and (b[2] >= 20 or "." in text[b[0] : b[1]])  # not 2 nights
            ]
        else:  # a number with cents, or a large one, is money too
            found = sorted(dollars + [b for b in bare if "." in text[b[0] : b[1]]])
            loose = [b for b in bare if b not in found and b[2] >= 20 and not 1990 < b[2] < 2035]
            if loose:
                return UNREAD
            total = parted(found)
    if (
        not found
        or any(math.isnan(n) for *_, n in found)
        or re.search(r"\d, +\d{3}\b", text)  # one amount or two
        or (total is None and summed and len(found) > 1)
        # one amount within the brackets of another, and no sum to say how they relate
        or (total is None and any(text[:s].count("(") > text[:s].count(")") for s, *_ in found[1:]))
    ):
        return UNREAD
    items = found[1:] if total == 0 else found[:-1] if total == -1 else found

    def words(start: int, end: int) -> str | None:
        said: str = re.sub(r"(?i)\btotal\b:?", "", text[start:end])
        said = re.sub(r"\s+", " ", said).strip(" \n-\u2013:;,+=&./")
        if said.startswith("(") and said.find(")") in {len(said) - 1, -1}:
            said = said.strip("() ")
        return (said if "(" in said else said.rstrip(")")) or None

    lines: list[tuple[int, int]] = [
        (text.rfind("\n", 0, s) + 1, (text + "\n").index("\n", e)) for s, e, _ in found
    ]
    # where the words of each amount end, if they stand after it, or on lines of its own
    ends: list[int] = [*(s for s, *_ in found[1:]), len(text)]
    reach: list[int] = [*(start for start, _ in lines[1:]), len(text)]
    placed = [
        (start, end, reached, item)
        for (start, _), end, reached, item in zip(lines, ends, reach, found, strict=True)
        if item in items
    ]
    before: str | None = words(found[0][1] if total == 0 else 0, items[0][0])
    described: list[str | None]
    if len(items) == 1:
        described = [" ".join(w for w in (before, words(items[0][1], len(text))) if w) or None]
    elif len(set(lines)) == len(lines) and all(
        words(start, s) or words(e, (text + "\n").index("\n", e))
        for start, _, _, (s, e, _) in placed
    ):
        described = [
            " ".join(w for w in (words(start, s), words(e, reached)) if w)
            for start, _, reached, (s, e, _) in placed
        ]
    elif before is not None:
        described = [before, *(words(a[1], b[0]) for a, b in pairwise(items))]
    else:
        described = [words(e, end) for _, end, _, (_, e, _) in placed]
    return "stated", [(n, said) for (*_, n), said in zip(items, described, strict=True)]


def _status(wanted: Mapping[str, object], unread: Sequence[str]) -> ParseStatus:
    """By the answers a form is read for; a day of signing, mostly by hand, does not count."""
    missing: list[str] = [w for w in unread if w in wanted]
    return (
        "parsed" if not missing else "unparsed_blank" if len(missing) == len(wanted) else "partial"
    )


def _approval(page_no: int, page_text: str, *, scan: bool) -> Approval:
    """What a letter of approval says. Its sentences are the same in every letter of a kind."""
    text: str = re.sub(r"\s+", " ", page_text)
    said: re.Match[str] | None = re.search(
        r"approves (?:your request for retroactive approval for )?(?P<who>your.*?) (?:proposed )?"
        r"trip to (?P<to>.*?),? ?\d?,? (?:scheduled for|from|on) (?P<when>\w+ \d.*?20\d\d),? "
        # a dot also ends an initial, so a sentence ends where one of theirs begins
        r"sponsored by (?:the )?(?P<by>(?:(?!Committee['\u2019]s|Travel Reg).)*?)\. ?"
        r"(?P<rest>(?:This (?:approval|letter) |We |You |The Committee |Committee travel ).*)",
        text,
    )
    first, last = days(said["when"]) if said else (None, None)
    opening: str = text.partition("Dear ")[0]
    relative: re.Match[str] | None = (
        re.fullmatch(r"your and your ([\w -]+?)(?:['\u2019]s)?", said["who"]) if said else None
    )
    addressee: list[str] = re.findall(
        r"20\d\d ((?:Mr|Ms|Mrs|Miss|Mx|Dr|The Honorable)\b.*?)"
        r"(?= (?:Office of|Committee on|U\.S\. House|House |Subcommittee"
        r"|Democratic|Republican|Joint|Select|Permanent|\d+ |H-\d|S-\d))",
        opening,
    )
    wanted: dict[str, object] = {
        "letter_date": day(opening),
        "destination": said and said["to"],
        "departure_date": first,
        "return_date": last,
        "sponsors": said and said["by"],
    }
    unread: list[str] = [name for name, found in wanted.items() if found is None]
    return Approval(
        page_no,
        "unparsed_scan" if scan else _status(wanted, unread),
        unread,
        day(opening),
        addressee[0] if len(addressee) == 1 else None,
        said and relative is not None,
        relative and relative[1],
        said and said["to"],
        first,
        last,
        said and said["by"],
        "Despite your failure to do so" in text if said else None,
        "retroactive approval" in text if said else None,
        " ".join(
            re.findall(
                r"(?:We (?:also )?note|This letter supersedes) .*?\.(?= [A-Z]|$)", said["rest"]
            )
        )
        or None
        if said
        else None,
    )


def _slow(*_: object) -> Never:
    raise TimeoutError(f"a page took more than {PAGE_S} s")


def read_filing(body: bytes, texts: Mapping[int, str]) -> Filing:
    """The PDF ``body``; ``texts`` has the text of the pages that are a form or a letter.

    A page that cannot be read leaves the others as they are. For a process of its own: it
    sets an alarm, so that no page takes longer than ``PAGE_S``.
    """
    logging.getLogger("pypdf").setLevel(logging.CRITICAL)
    signal.signal(signal.SIGALRM, _slow)
    filing = Filing([], [], [], [], [], [])
    try:
        signal.setitimer(signal.ITIMER_REAL, PAGE_S, PAGE_S)
        reader = pypdf.PdfReader(io.BytesIO(body))
        for page_no, page in enumerate(reader.pages, 1):
            signal.setitimer(signal.ITIMER_REAL, PAGE_S, PAGE_S)
            try:
                _page(filing, reader, page, page_no, texts.get(page_no))
            except Exception:  # noqa: BLE001 - so can a bad page
                filing.lost.append(page_no)
            if page_no % 32 == 0:
                reader.resolved_objects.clear()
    except Exception:  # noqa: BLE001 - a bad file can raise anything
        return filing._replace(failed=True)
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
    return filing


def _page(
    filing: Filing, reader: pypdf.PdfReader, page: pypdf.PageObject, page_no: int, text: str | None
) -> None:
    """Add to ``filing`` what ``page`` has, its ``text`` given where it is a form or a letter."""
    form: Form | None = form_of(text) if text is not None else None
    fit: _Fit | None = None
    scan: bool = False
    typed: list[_Found] = []
    if form is not None and text is not None:
        runs, covered = _runs(page, reader)
        scan = covered > SCAN
        if form == "approval":
            filing.approvals.append(_approval(page_no, "" if scan else text, scan=scan))
        elif not scan:
            dated = re.search(r"(?i)(?:version\s*date|last updated)\s*([\d/]+)", text)
            fit = _fitted(runs, form, dated[1] if dated else "")
            typed = list(_typed(runs, fit)) if fit else []
            if any(
                f.question == "signed_date" and not re.search(r"\d|[^ -~]", f.said) for f in typed
            ):
                fit = None  # typed anew: its foot is not where the questions put it
                typed = []
            if any(
                f.question in {"departure_date", "return_date"}
                and not re.search(
                    r"\d\d?\s*[/.-]\s*\d|(?i:jan|feb|mar|apr|may|ju[nl]|aug|sep|oct|nov|dec)",
                    f.said,
                )
                for f in typed
            ):  # a font that does not say which letters it draws
                typed = []
    found: list[_Found] = [
        *(
            f._replace(question=_question(fit, f.box) if fit else None)
            for f in _overlaid(page, reader)
        ),
        *typed,
    ]
    filing.entries.extend(
        Entry(page_no, n, kind, name, question and question.removesuffix("?"), said, box.left,
              box.bottom)
        for n, (kind, name, question, said, box) in enumerate(found, 1)
    )  # fmt: skip
    if form is None or form == "approval":
        return

    answers: dict[str, str] = {}
    for question, same in groupby(
        sorted(
            (f for f in found if f.question is not None),
            key=lambda f: (f.question or "", f.kind == "typed", -f.box.bottom),
        ),
        key=lambda f: f.question or "",
    ):  # of what a field and the page's own text both say, the field: it lies on top
        said = list(same)
        answers[question] = "\n".join(
            f.said for f in said if (f.kind == "typed") == (said[0].kind == "typed")
        )

    def line(question: str) -> str | None:
        """An answer on one line; null where it is empty or not in letters."""
        words: str = re.sub(r"\s+", " ", answers.get(question, "")).strip()
        return words if re.search(r"\w", words) and words.isprintable() else None

    def either(yes: str, no: str) -> bool | None:
        """Which of two boxes is ticked; null where none or both are."""
        return yes in answers if (yes in answers) != (no in answers) else None

    departed, returned = day(line("departure_date")), day(line("return_date"))
    unparsed: ParseStatus | None = (
        "unparsed_scan" if scan else "unparsed_form" if fit is None else None
    )
    version: str | None = fit.layout.version if fit else None
    if form == "sponsor":
        expenses: list[Expense] = [
            Expense(page_no, person, category, n, status, amount, purpose, cell)
            for person in _PEOPLE
            for category in _CATEGORIES
            if (cell := answers.get(f"{person} {category}"))
            # letters of a font that does not say which they are hold no amount to read
            for status, items in [amounts(cell) if "".join(cell.split()).isprintable() else UNREAD]
            for n, (amount, purpose) in enumerate(items, 1)
        ]
        filing.expenses.extend(expenses)
        wanted: dict[str, object] = {
            "sponsors": line("sponsors"),
            "destination": line("destination"),
            "departure_date": departed,
            "return_date": returned,
            "travelers": line("travelers"),
            "expenses": next((c for c in expenses if c.person == "traveler"), None)
            if all(c.amount_status != "unread" for c in expenses)
            else None,
        }
        unread = [k for k, v in wanted.items() if v is None]
        signed = day(line("signed_date"))
        filing.sponsor_forms.append(
            SponsorForm(
                page_no,
                version,
                unparsed or _status(wanted, unread),
                unread + (["signed_date"] if signed is None else []),
                either("amendment?", "original?"),
                line("sponsors"),
                line("destination"),
                departed,
                returned,
                line("travelers"),
                "is_actual_cost?" in answers if answers else None,
                line("signer_name"),
                line("signer_title"),
                line("signer_organization"),
                signed,
            )
        )
        return
    relative: str | None = line("relative_name")
    if relative and re.fullmatch(r"(?i)n\s*[/.]?\s*a\.?|none|no", relative):
        relative = None
    relation: str | None = next(
        (r for r in ("spouse", "child") if f"{r}?" in answers),
        (line("other_relation") or "other") if "other?" in answers else None,
    )
    wanted = {
        "traveler_name": line("traveler_name"),
        "departure_date": departed,
        "return_date": returned,
        "destination": line("destination"),
        "sponsors": line("sponsors"),
    }
    unread = [k for k, v in wanted.items() if v is None]
    signed = day(line("signed_date"))
    filing.traveler_forms.append(
        TravelerForm(
            page_no,
            form,
            version,
            unparsed or _status(wanted, unread),
            unread + (["signed_date"] if signed is None else []),
            either("amendment?", "original?"),
            line("traveler_name"),
            True if relative or relation else False if "no_relative?" in answers else None,
            relative,
            relation,
            departed,
            returned,
            line("personal_dates"),
            line("departure_city"),
            line("destination"),
            line("return_city"),
            line("sponsors"),
            line("meetings_attended"),
            "attended_all?" in answers if answers else None,
            line("not_attended_reason"),
            signed,
            line("supervisor_name"),
            day(line("supervisor_signed_date")),
        )
    )
