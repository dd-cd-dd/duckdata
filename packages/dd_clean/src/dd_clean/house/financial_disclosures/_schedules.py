"""Reports with schedules, read from the PDFs of the House's e-filing system.

They are the annual, new filer, candidate and termination reports, and their amendments.
``parse`` turns one PDF as it is drawn (``_forms``) into a report and the lines of its schedules. A
cell belongs to the head whose box it stands under, and a line of a table ends where the shading
changes: every other one is grey. Nothing is guessed: what is not understood is null, and named in
the report's ``problems``.
"""

import re
from collections.abc import Iterable, Mapping, Sequence
from datetime import date
from functools import reduce
from math import inf
from typing import Final, Literal, NamedTuple

from dd_clean.house.financial_disclosures._forms import (
    Form,
    Mark,
    Run,
    Shade,
    as_day,
    dollar_bounds,
    form_lines,
    heading_shape,
    joined,
    line_text,
)
from dd_clean.house.financial_disclosures._trades import (
    CAPITAL_SIZE,
    DETAIL_SIZE,
    DETAILS,
    FILING_ID,
    OWNERS,
    ROW_NEAR,
    TRANSACTION_TYPES,
    Detail,
    code_and_ticker,
)

type Schedule = Literal["A", "B", "C", "D", "E", "F", "G", "H", "I", "J"]
type Listed = Schedule | Literal["vehicles"]
type Section = Listed | Literal["filer", "filing", "comments", "exclusions", "signature"]
type Question = Literal["IPO", "Trusts", "Exemption"]

SECTIONS: Final[Mapping[tuple[str, ...], Section]] = {
    heading_shape("Filer Information"): "filer",
    heading_shape("Filing Information"): "filing",
    heading_shape('Schedule A: Assets and "Unearned" Income'): "A",
    heading_shape("Schedule B: Transactions"): "B",
    heading_shape("Schedule C: Earned Income"): "C",
    heading_shape("Schedule D: Liabilities"): "D",
    heading_shape("Schedule E: Positions"): "E",
    heading_shape("Schedule F: Agreements"): "F",
    heading_shape("Schedule G: Gifts"): "G",
    heading_shape("Schedule H: Travel Payments and Reimbursements"): "H",
    heading_shape("Schedule I: Payments Made to Charity in Lieu of Honoraria"): "I",
    heading_shape("Schedule J: Compensation in Excess of $5,000 Paid by One Source"): "J",
    heading_shape("Schedule A Asset Class Details"): "vehicles",
    heading_shape("Schedule A and B Asset Class Details"): "vehicles",
    heading_shape("Schedule A Investment Vehicle Details"): "vehicles",
    heading_shape("Schedule A and B Investment Vehicle Details"): "vehicles",
    heading_shape("Exclusions of Spouse, Dependent, or Trust Information"): "exclusions",
    heading_shape("Comments"): "comments",
    heading_shape("Certification and Signature"): "signature",
}
FORMS: Final[Mapping[str, str]] = {"ABCDEFGHI": "A", "ACDEFJ": "B"}
"""The form by the schedules it has."""
FILER_STATUSES: Final = frozenset({"Member", "Former Member", "Congressional Candidate"})
REPORT_TYPES: Final = frozenset(
    {
        "Annual Report",
        "Candidate Report",
        "New Filer Report",
        "Terminated Filer Report",
        "Amendment Report",
    }
)
HEADS: Final[Mapping[Schedule, tuple[tuple[str, ...], ...]]] = {
    "A": (
        ("Asset", "Owner", "Value of Asset", "Income Type(s)", "Income", "Tx. > $1,000?"),
        (
            "Asset",
            "Owner",
            "Value of Asset",
            "Income Type(s)",
            "Income Current Year to Filing",
            "Income Preceding Year",
        ),
    ),
    "B": (("Asset", "Owner", "Date", "Tx. Type", "Amount", "Cap. Gains > $200?"),),
    "C": (
        ("Source", "Type", "Amount"),
        ("Source", "Type", "Amount Current Year to Filing", "Amount Preceding Year"),
    ),
    "D": (("Owner", "Creditor", "Date Incurred", "Type", "Amount of Liability"),),
    "E": (("Position", "Name of Organization"),),
    "F": (("Date", "Parties To", "Terms of Agreement"),),
    "G": (("Source", "Description", "Value"),),
    "H": (
        (
            "Source",
            "Start Date",
            "End Date",
            "Itinerary",
            "Days at Own Exp.",
            "Lodging?",
            "Food?",
            "Family?",
        ),
        ("Source", "Start Date", "End Date", "Itinerary", "Lodging?", "Food?", "Family?"),
    ),
    "I": (("Source", "Activity", "Date", "Amount", "Charity Name"),),
    "J": (("Source (Name and Address)", "Brief Description of Duties"),),
}
"""The heads each schedule has had; one that ends in a question mark is over boxes."""
NO_AMOUNT: Final = frozenset({"N/A", "Not Applicable", "Undetermined", "$"})
"""What stands for an amount and says none; the last is one left empty."""
LINE_GAP: Final = 21.75
"""Points: lines of text in one line of a table are at most 21 apart, those of two at least 22.5."""
VEHICLE_GAP: Final = 14
"""Points: lines on one investment vehicle are 10 to 12 apart, those of two 18."""
FOOTNOTE: Final = re.compile(
    r"\* +(?:Asset class details|Investment vehicle details|For the complete list of)",
    re.IGNORECASE,
)
"""Below the tables of schedules A and B."""
VEHICLE: Final = re.compile(
    r"(?P<name>.+?)(?: \((?P<percent>[\d.]+)% Interest\))?(?: \(Owner: (?P<owner>\w+)\))?"
)


class Asset(NamedTuple):
    """A line of schedule A. ``income`` is that of the year reported, or to the day of filing."""

    page_no: int
    asset: str | None
    subholding_of: str | None
    asset_type_code: str | None
    ticker: str | None
    owner_code: str | None
    value: str | None
    value_low: float | None
    value_high: float | None
    income_types: str | None
    income: str | None
    income_low: float | None
    income_high: float | None
    preceding_income: str | None
    preceding_income_low: float | None
    preceding_income_high: float | None
    traded_over_1000: bool | None
    description: str | None
    location: str | None
    comments: str | None


class Transaction(NamedTuple):
    """A line of schedule B."""

    page_no: int
    asset: str | None
    subholding_of: str | None
    asset_type_code: str | None
    ticker: str | None
    owner_code: str | None
    transaction_type_code: str | None
    transaction_date_text: str | None
    transaction_date: date | None
    amount: str | None
    amount_low: float | None
    amount_high: float | None
    capital_gain_over_200: bool | None
    description: str | None
    location: str | None
    comments: str | None


class EarnedIncome(NamedTuple):
    """A line of schedule C. ``amount`` is that of the year reported, or to the day of filing."""

    page_no: int
    source: str | None
    income_type: str | None
    amount: str | None
    amount_usd: float | None
    preceding_amount: str | None
    preceding_amount_usd: float | None
    comments: str | None


class Liability(NamedTuple):
    """A line of schedule D."""

    page_no: int
    owner_code: str | None
    creditor: str | None
    date_incurred: str | None
    liability_type: str | None
    amount: str | None
    amount_low: float | None
    amount_high: float | None
    comments: str | None


class Position(NamedTuple):
    """A line of schedule E."""

    page_no: int
    position: str | None
    organization: str | None
    comments: str | None


class Agreement(NamedTuple):
    """A line of schedule F."""

    page_no: int
    agreement_date: str | None
    parties: str | None
    terms: str | None
    comments: str | None


class Gift(NamedTuple):
    """A line of schedule G."""

    page_no: int
    source: str | None
    description: str | None
    value: str | None
    value_usd: float | None
    comments: str | None


class Trip(NamedTuple):
    """A line of schedule H."""

    page_no: int
    source: str | None
    start_date: date | None
    end_date: date | None
    itinerary: str | None
    days_at_own_expense: int | None
    lodging_included: bool | None
    food_included: bool | None
    family_included: bool | None
    comments: str | None


class CharityPayment(NamedTuple):
    """A line of schedule I."""

    page_no: int
    source: str | None
    activity: str | None
    activity_date: date | None
    amount: str | None
    amount_usd: float | None
    charity_name: str | None
    comments: str | None


class Client(NamedTuple):
    """A line of schedule J."""

    page_no: int
    source: str | None
    duties: str | None
    comments: str | None


class Vehicle(NamedTuple):
    """An account or company of schedule A or B that holds others, from the list below them."""

    page_no: int
    vehicle: str | None
    owner_code: str | None
    interest_percent: float | None
    location: str | None
    description: str | None
    comments: str | None


type ListedLine = (
    Asset
    | Transaction
    | EarnedIncome
    | Liability
    | Position
    | Agreement
    | Gift
    | Trip
    | CharityPayment
    | Client
    | Vehicle
)


class ScheduleReport(NamedTuple):
    """What a report says of itself, the lines of its schedules, and what was not understood."""

    form: str | None
    """A of annual and termination reports, B of candidates and new filers; amendments use both."""
    filer_name: str | None
    filer_status: str | None
    state_district: str | None
    report_type: str | None
    filing_year: int | None
    filing_date: date | None
    period_start: date | None
    period_end: date | None
    initial_public_offering: bool | None
    trust_excluded: bool | None
    assets_excluded: bool | None
    certified: bool | None
    signed_by: str | None
    signed_date: date | None
    comments: str | None
    lines: Mapping[Listed, tuple[ListedLine, ...]]
    """Empty for a schedule that says "None disclosed."; the form has no others than those here."""
    problems: tuple[str, ...]


class _Line(NamedTuple):
    """A line of a table while it is read: its cells and boxes by the head above them."""

    page_no: int
    shaded: bool
    cells: dict[str, str]
    ticks: dict[str, bool]
    details: dict[Detail, str]


def _detail(line: Sequence[Run]) -> tuple[Detail | None, str] | None:
    """The name and the text of a detail that begins with ``line``; None if it goes on with one.

    The name is None where it is unknown. Names are in small capitals: a colon alone makes none.
    """
    end: int = next((n for n, run in enumerate(line, 1) if ":" in run.text), 0)
    if not end or not ("\0" in line[0].text or line[min(end, 2) - 1].size < CAPITAL_SIZE):
        return None
    name, _, begun = line_text(line[:end]).partition(":")
    return DETAILS.get(heading_shape(name)), joined(begun, line_text(line[end:]))


def _take_in(line: Sequence[Run], columns: Mapping[Shade, str], into: _Line) -> str:
    """Add a line of text to the line of the table it belongs to; what is out of place in it."""
    details: dict[Detail, str] = into.details
    if line[0].size < DETAIL_SIZE:
        match _detail(line):
            case None if details:
                last: Detail = [*details][-1]
                details[last] = joined(details[last], line_text(line))
            case None:
                return "is a detail without a name"
            case None, _:
                return "is an unknown detail"
            case name, _ if name in details:
                return "is a detail given twice"
            case name, text:
                details[name] = text
        return ""
    cells: dict[str, str] = {}
    for run in line:
        head: str | None = next(
            (head for box, head in columns.items() if box.left <= run.left < box.right), None
        )
        if head is None:
            return "is not under the heads of the table"
        cells[head] = cells.get(head, "") + run.text
    for head, cell in cells.items():
        if cell.strip():
            into.cells[head] = joined(into.cells.get(head, ""), cell)
    return "comes after the details of its line" if details else ""


def _table(
    lines: Iterable[Sequence[Run]], form: Form
) -> tuple[tuple[str, ...], list[_Line], list[str]]:
    """The heads of a table, its lines, and what is out of place in it.

    A page mostly draws the heads again. A line of the table can go on over the end of a page: it is
    another one only if the shading changes. As a check, the space above it must say so too.
    """
    shades: dict[int, list[Shade]] = {}
    for shade in form.shades:
        if shade.right - shade.left > ROW_NEAR:  # else a border
            shades.setdefault(shade.page_no, []).append(shade)
    table: list[_Line] = []
    problems: list[str] = []
    first: tuple[str, ...] = ()
    columns: dict[Shade, str] = {}
    before: Sequence[Run] = ()
    for line in lines:
        page_no, top = line[0].page_no, line[0].top
        where: str = f"page {page_no}: {line_text(line)!r}"
        here: list[Shade] = [s for s in shades.get(page_no, []) if s.top <= top <= s.bottom]
        boxes: list[Shade] = [shade for shade in here if shade.head]
        if boxes and all(run.bold for run in line if run.text.strip()):
            if not {*boxes} & columns.keys():  # a row of heads, and not one more line of it
                columns = dict.fromkeys(sorted(boxes, key=lambda box: box.left), "")
            for run in line:
                for box in columns:
                    if box.left <= run.left < box.right:
                        columns[box] = joined(columns[box], run.text)
                        break
            continue
        if line[0].size < DETAIL_SIZE and FOOTNOTE.match(line_text(line)):
            break
        heads: tuple[str, ...] = (*columns.values(),)
        if (first := first or heads) != heads or not heads:
            problems.append(f"{where} is below other heads than the page before, or none")
        shaded: bool = len(here) > len(boxes)
        begins: bool = not table or shaded != table[-1].shaded
        if before and before[0].page_no == page_no:
            if (top - before[0].top > LINE_GAP) != begins:
                problems.append(f"{where}: its space and its shading do not agree")
        elif before and line_text(before) == line_text(line) and not begins:
            problems.append(f"{where} ends the page before too")
        before = line
        if begins:
            ticks: dict[str, bool] = {
                head: any(found)
                for box, head in columns.items()
                if head.endswith("?")
                and (
                    found := [
                        mark.ticked
                        for mark in form.marks
                        if mark.page_no == page_no
                        and abs(mark.top - top) < ROW_NEAR
                        and box.left < mark.left < box.right
                    ]
                )
            }
            table.append(_Line(page_no, shaded, {}, ticks, {}))
        if wrong := _take_in(line, columns, table[-1]):
            problems.append(f"{where} {wrong}")
    return first, table, problems


def _vehicles(
    lines: Iterable[Sequence[Run]], shades: Iterable[Shade]
) -> tuple[list[Vehicle], list[str]]:
    """The investment vehicles listed below the schedules, and what is out of place.

    They stand in one grey box, which the program to 2021 cuts at the end of a page, and the other
    draws whole on each page it is seen on: so the space between two lines is known over the end
    of a page too.
    """
    found: list[tuple[int, list[str], dict[Detail, str]]] = []
    problems: list[str] = []
    boxes: dict[int, Shade] = {
        shade.page_no: shade for shade in shades if shade.head and shade.right - shade.left > 400
    }
    before: Run | None = None
    for line in lines:
        page_no, top, text = line[0].page_no, line[0].top, line_text(line)
        if (box := boxes.get(page_no)) is None or not box.top <= top <= box.bottom:
            problems.append(f"page {page_no}: {text!r} is not among the vehicles")
            continue
        gap: float = inf
        if before is not None:
            last: Shade = boxes[before.page_no]
            whole: bool = abs((last.bottom - last.top) - (box.bottom - box.top)) < 1
            gap = (top - box.top) + (last.top if whole else last.bottom) - before.top
        before = line[0]
        named = _detail(line)
        if named is None and gap > VEHICLE_GAP:
            found.append((page_no, [text], {}))
            continue
        details: dict[Detail, str] = found[-1][2] if found else {}
        match named:
            case None if details:
                detail: Detail = [*details][-1]
                details[detail] = joined(details[detail], text)
            case None:
                found[-1][1].append(text)
            case name, begun if name is not None and found and name not in details:
                details[name] = begun
            case _:
                problems.append(f"page {page_no}: {text!r} is an unknown detail, or given twice")
    vehicles: list[Vehicle] = []
    for page_no, names, details in found:
        whole_name: str = reduce(joined, names, "")
        parts = VEHICLE.fullmatch(whole_name)
        owner: str | None = parts["owner"] if parts else None
        percent: str | None = parts["percent"] if parts else None
        if owner not in {None, *OWNERS}:
            problems.append(f"page {page_no}: the owner of {whole_name!r} cannot be read")
        vehicles.append(
            Vehicle(
                page_no,
                vehicle=parts["name"] if parts else whole_name,
                owner_code=owner,
                interest_percent=float(percent) if percent else None,
                location=details.get("location") or None,
                description=details.get("description") or None,
                comments=details.get("comments") or None,
            )
        )
    return vehicles, problems


def _bounds(said: str | None) -> tuple[float | None, float | None, bool]:
    """The ends of an amount in a schedule, and whether it is understood. "None" is zero."""
    if said is None or said in NO_AMOUNT:
        return None, None, True
    if said == "None":
        return 0.0, 0.0, True
    bounds: tuple[float, float | None] | None = dollar_bounds(said)
    return (*bounds, True) if bounds else (None, None, False)


def _exact(said: str | None) -> tuple[float | None, bool]:
    """An amount of a schedule that has no bands, and whether it is understood."""
    low, high, known = _bounds(said)
    return (low, known) if low == high else (None, False)


def _asset(line: _Line) -> tuple[Asset, dict[str, bool]]:
    """A line of schedule A, and whether each of its cells is not understood."""
    said: Mapping[str, str] = line.cells
    owner: str | None = said.get("Owner")
    within, _, asset = said.get("Asset", "").rpartition("\N{RIGHTWARDS DOUBLE ARROW}")
    code, ticker = code_and_ticker(asset.strip())
    income: str | None = said.get("Income") or said.get("Income Current Year to Filing")
    low, high, known = _bounds(said.get("Value of Asset"))
    income_low, income_high, income_known = _bounds(income)
    least, most, preceding_known = _bounds(said.get("Income Preceding Year"))
    read = Asset(
        page_no=line.page_no,
        asset=asset.strip() or None,
        subholding_of=within.strip() or None,
        asset_type_code=code,
        ticker=ticker,
        owner_code=owner,
        value=said.get("Value of Asset"),
        value_low=low,
        value_high=high,
        income_types=said.get("Income Type(s)"),
        income=income,
        income_low=income_low,
        income_high=income_high,
        preceding_income=said.get("Income Preceding Year"),
        preceding_income_low=least,
        preceding_income_high=most,
        traded_over_1000=line.ticks.get("Tx. > $1,000?"),
        description=line.details.get("description") or None,
        location=line.details.get("location") or None,
        comments=line.details.get("comments") or None,
    )
    return read, {
        "asset": read.asset is None,
        "owner": owner not in {None, *OWNERS},
        "value": read.value is None or not known,
        "type of income": read.income_types is None,
        "income": not income_known,
        "income of the year before": not preceding_known,
    }


def _transaction(line: _Line) -> tuple[Transaction, dict[str, bool]]:
    """A line of schedule B, and whether each of its cells is not understood."""
    said: Mapping[str, str] = line.cells
    owner: str | None = said.get("Owner")
    within, _, asset = said.get("Asset", "").rpartition("\N{RIGHTWARDS DOUBLE ARROW}")
    code, ticker = code_and_ticker(asset.strip())
    low, high, known = _bounds(said.get("Amount"))
    read = Transaction(
        page_no=line.page_no,
        asset=asset.strip() or None,
        subholding_of=within.strip() or None,
        asset_type_code=code,
        ticker=ticker,
        owner_code=owner,
        transaction_type_code=said.get("Tx. Type"),
        transaction_date_text=said.get("Date"),
        transaction_date=as_day(said.get("Date", "")),
        amount=said.get("Amount"),
        amount_low=low,
        amount_high=high,
        capital_gain_over_200=line.ticks.get("Cap. Gains > $200?"),
        description=line.details.get("description") or None,
        location=line.details.get("location") or None,
        comments=line.details.get("comments") or None,
    )
    return read, {
        "asset": read.asset is None,
        "owner": owner not in {None, *OWNERS},
        "type": read.transaction_type_code not in TRANSACTION_TYPES,
        "date": read.transaction_date_text is None,
        "amount": read.amount is None or not known,
    }


def _read(schedule: Schedule, heads: Sequence[str], line: _Line) -> tuple[ListedLine, list[str]]:
    """A line of a schedule, and the names of the cells that are not understood."""
    page_no: int = line.page_no
    said: Mapping[str, str] = line.cells
    comments: str | None = line.details.get("comments") or None
    read: ListedLine
    wrong: dict[str, bool]
    match schedule:
        case "A":
            read, wrong = _asset(line)
        case "B":
            read, wrong = _transaction(line)
        case "C":
            earned: str | None = said.get("Amount") or said.get("Amount Current Year to Filing")
            amount, known = _exact(earned)
            preceding, preceding_known = _exact(said.get("Amount Preceding Year"))
            read = EarnedIncome(
                page_no=page_no,
                source=said.get("Source"),
                income_type=said.get("Type"),
                amount=earned,
                amount_usd=amount,
                preceding_amount=said.get("Amount Preceding Year"),
                preceding_amount_usd=preceding,
                comments=comments,
            )
            wrong = {
                "source": read.source is None,
                "type": read.income_type is None,
                "amount": not known,
                "amount of the year before": not preceding_known,
            }
        case "D":
            low, high, known = _bounds(said.get("Amount of Liability"))
            read = Liability(
                page_no=page_no,
                owner_code=said.get("Owner"),
                creditor=said.get("Creditor"),
                date_incurred=said.get("Date Incurred"),
                liability_type=said.get("Type"),
                amount=said.get("Amount of Liability"),
                amount_low=low,
                amount_high=high,
                comments=comments,
            )
            wrong = {
                "owner": read.owner_code not in {None, *OWNERS},
                "creditor": read.creditor is None,
                "date": read.date_incurred is None,
                "type": read.liability_type is None,
                "amount": read.amount is None or not known,
            }
        case "E":
            read = Position(
                page_no, said.get("Position"), said.get("Name of Organization"), comments
            )
            wrong = {"position": read.position is None, "organization": read.organization is None}
        case "F":
            read = Agreement(
                page_no,
                agreement_date=said.get("Date"),
                parties=said.get("Parties To"),
                terms=said.get("Terms of Agreement"),
                comments=comments,
            )
            wrong = {
                "date": read.agreement_date is None,
                "parties": read.parties is None,
                "terms": read.terms is None,
            }
        case "G":
            amount, known = _exact(said.get("Value"))
            read = Gift(
                page_no,
                source=said.get("Source"),
                description=said.get("Description"),
                value=said.get("Value"),
                value_usd=amount,
                comments=comments,
            )
            wrong = {
                "source": read.source is None,
                "description": read.description is None,
                "value": read.value is None or not known,
            }
        case "H":
            days: str = said.get("Days at Own Exp.", "")
            read = Trip(
                page_no,
                source=said.get("Source"),
                start_date=as_day(said.get("Start Date", "")),
                end_date=as_day(said.get("End Date", "")),
                itinerary=said.get("Itinerary"),
                days_at_own_expense=int(days) if days.isdecimal() else None,
                lodging_included=line.ticks.get("Lodging?"),
                food_included=line.ticks.get("Food?"),
                family_included=line.ticks.get("Family?"),
                comments=comments,
            )
            wrong = {
                "source": read.source is None,
                "start": read.start_date is None,
                "end": read.end_date is None,
                "itinerary": read.itinerary is None,
                "days at own expense": days != "" and read.days_at_own_expense is None,
            }
        case "I":
            amount, known = _exact(said.get("Amount"))
            read = CharityPayment(
                page_no,
                source=said.get("Source"),
                activity=said.get("Activity"),
                activity_date=as_day(said.get("Date", "")),
                amount=said.get("Amount"),
                amount_usd=amount,
                charity_name=said.get("Charity Name"),
                comments=comments,
            )
            wrong = {
                "source": read.source is None,
                "activity": read.activity is None,
                "date": read.activity_date is None,
                "amount": read.amount is None or not known,
            }
        case "J":
            read = Client(
                page_no,
                source=said.get("Source (Name and Address)"),
                duties=said.get("Brief Description of Duties"),
                comments=comments,
            )
            wrong = {"source": read.source is None, "duties": read.duties is None}
    if schedule not in {"A", "B"}:
        wrong["details"] = bool(line.details.keys() - {"comments"})
    if schedule != "B" or said.get("Tx. Type", "S").startswith("S"):  # only a sale has the box
        wrong |= {f"box under {head}": head not in line.ticks for head in heads if head[-1] == "?"}
    return read, [cell for cell, is_wrong in wrong.items() if is_wrong]


def _answers(
    lines: Iterable[Sequence[Run]], marks: Sequence[Mark]
) -> dict[Question, frozenset[bool]]:
    """What is ticked below each of the questions on exclusions: one answer if all is well.

    The program to 2021 draws buttons that the end of a page cuts on the next page again.
    """
    answers: dict[Question, frozenset[bool]] = {}
    asked: Question | None = None
    for line in lines:
        match line[0].text.strip():
            case ("IPO" | "Trusts" | "Exemption") as question if line[0].bold:
                asked = question
                answers[asked] = frozenset()
            case "Yes" if asked:
                answers[asked] |= {
                    mark.left < line[0].left
                    for mark in marks
                    if mark.ticked
                    and mark.page_no == line[0].page_no
                    and abs(mark.top - line[0].top) < ROW_NEAR
                }
            case _:
                pass
    return answers


def _itself(of: Mapping[Section, Sequence[Sequence[Run]]], form: Form) -> ScheduleReport:
    """What a report says of itself, outside its schedules, and what of that cannot be read."""
    about: dict[str, str] = {}
    label: str = ""
    for line in (*of.get("filer", []), *of.get("filing", [])):
        label = line_text(run for run in line if run.bold).strip() or label
        value: str = line_text(run for run in line if not run.bold)
        about[label] = joined(about.get(label, ""), value)
    start, _, end = about.get("Period Covered:", "").partition("\N{EN DASH}")
    year: str = about.get("Filing Year:", "")
    answers: dict[Question, frozenset[bool]] = _answers(of.get("exclusions", []), form.marks)
    only: dict[Question, bool] = {
        question: True in given for question, given in answers.items() if len(given) == 1
    }
    signature: Sequence[Sequence[Run]] = of.get("signature", [])
    signer, _, signed = (
        reduce(joined, map(line_text, signature), "")
        .rpartition("Digitally Signed: ")[2]
        .rpartition(",")
    )
    certified: list[bool] = [
        mark.ticked
        for line in signature
        if "I CERTIFY" in line_text(line)
        for mark in form.marks
        if mark.page_no == line[0].page_no and abs(mark.top - line[0].top) < ROW_NEAR
    ]
    report = ScheduleReport(
        form=FORMS.get("".join(name for name in HEADS if name in of)),
        filer_name=about.get("Name:") or None,
        filer_status=about.get("Status:") or None,
        state_district=about.get("State/District:") or None,
        report_type=about.get("Filing Type:") or None,
        filing_year=int(year) if year.isdecimal() else None,
        filing_date=as_day(about.get("Filing Date:", "")),
        period_start=as_day(start.strip()),
        period_end=as_day(end.strip()),
        initial_public_offering=only.get("IPO"),
        trust_excluded=only.get("Trusts"),
        assets_excluded=only.get("Exemption"),
        certified=any(certified) if certified else None,
        signed_by=signer.strip() or None,
        signed_date=as_day(signed.strip()),
        comments=reduce(joined, map(line_text, of.get("comments", [])), "") or None,
        lines={},
        problems=(),
    )
    may_lack: set[str] = {"comments"}
    if report.form == "B":
        may_lack.add("initial_public_offering")
    if "Period Covered:" not in about:
        may_lack |= {"period_start", "period_end"}
    return report._replace(
        problems=(
            *(
                f"its {name.replace('_', ' ')} cannot be read"
                for name, value in report._asdict().items()
                if value is None and name not in may_lack
            ),
            *(
                f"it says something new: {said}"
                for said, known in (
                    (report.filer_status, FILER_STATUSES),
                    (report.report_type, REPORT_TYPES),
                )
                if said and said not in known
            ),
        )
    )


def parse(form: Form, doc_id: str) -> ScheduleReport:
    """The report that ``form`` draws; ``ValueError`` if it has no schedules."""
    problems: list[str] = []
    of: dict[Section, list[list[Run]]] = {}
    printed: set[str] = set()
    for shape, line in form_lines(form):
        if found := FILING_ID.fullmatch(line_text(line)):
            printed.add(found[1])
        elif section := SECTIONS.get(shape):
            of.setdefault(section, []).append(line)
        elif shape:
            problems.append(f"page {line[0].page_no}: {line_text(line)!r} is in an unknown section")
    if "A" not in of:
        raise ValueError("it has no schedule A")
    if printed != {doc_id}:
        problems.append(f"it says it is filing {', '.join(sorted(printed)) or 'nothing'}")
    lines: dict[Listed, tuple[ListedLine, ...]] = {}
    for schedule, known in HEADS.items():
        if schedule not in of:
            continue
        if [line_text(line).strip() for line in of[schedule]] == ["None disclosed."]:
            lines[schedule] = ()
            continue
        heads, table, misplaced = _table(of[schedule], form)
        problems += [f"schedule {schedule}, {problem}" for problem in misplaced]
        if heads not in known:
            problems.append(f"schedule {schedule} has other heads: {', '.join(heads) or 'none'}")
            continue
        if not table:
            problems.append(f"schedule {schedule} has heads and no lines")
        read: list[ListedLine] = []
        for no, line in enumerate(table, 1):
            row, unclear = _read(schedule, heads, line)
            read.append(row)
            if unclear:
                problems.append(
                    f"schedule {schedule}, page {line.page_no}: line {no}, "
                    f"{' | '.join(line.cells.values())!r}: its {', '.join(unclear)} cannot be read"
                )
        lines[schedule] = (*read,)
    vehicles, misplaced = _vehicles(of.get("vehicles", []), form.shades)
    lines["vehicles"] = (*vehicles,)
    report: ScheduleReport = _itself(of, form)
    return report._replace(lines=lines, problems=(*problems, *misplaced, *report.problems))
