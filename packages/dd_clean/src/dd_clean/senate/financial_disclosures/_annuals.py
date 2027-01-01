"""The ten Parts of each annual, new filer, candidate and termination report filed online.

The page has the same twelve sections since the first of 2014: Parts 1 to 10, of which the fourth is
two, then the attachments and comments, which ``_pages`` reads. ``PARTS`` says how each Part is laid
out. A Part is read whole or not at all: one laid out otherwise than known is ``unparsed_layout``
and has no lines, the others keep theirs, and the build goes on. A report on paper has no words.
"""

import annotationlib
import re
from collections.abc import Collection, Mapping, Sequence
from datetime import date
from typing import Final, Literal, NamedTuple, get_args

import duckdb
import polars as pl
from loguru import logger

from dd_clean._financial_disclosures import SENATE_ASSET_TYPES, SENATE_OWNERS, Owner
from dd_clean._lake import Table, landed
from dd_clean._polars import read
from dd_clean.senate.financial_disclosures._pages import CUT, words
from dd_clean.senate.financial_disclosures._ptrs import ReportStatus, Trade, read_trade, typed_day
from dd_clean.senate.financial_disclosures._reports import (
    DATASET,
    REPORT_PAGES,
    ReportsRows,
    staged,
)
from duckdata import LINEAGE
from duckdata.registry import table

type Part = Literal["1", "2", "3", "4a", "4b", "5", "6", "7", "8", "9", "10"]
type PartStatus = Literal[
    "parsed",  # every line is a row, and the page numbers them without a gap
    "checks_failed",  # every line is a row, but a number is missing or there twice
    "unparsed_layout",  # it has no rows
]


class Honorarium(NamedTuple):
    """A line of Part 1."""

    line_no: int
    item_no: int
    payment_date: date
    activity: str
    amount_usd: float
    payer_name: str | None
    payer_location: str | None
    recipient: str
    comment: str | None
    is_flagged: bool


class Earning(NamedTuple):
    """A line of Part 2."""

    line_no: int
    item_no: int
    recipient: str
    income_type: str
    payer_name: str | None
    payer_location: str | None
    amount: str
    amount_low: float
    amount_high: float | None
    comment: str | None
    is_flagged: bool


class Asset(NamedTuple):
    """A line of Part 3: an asset, or an account or company whose holdings are lines after it."""

    line_no: int
    asset_no: str
    parent_asset_no: str | None
    has_holdings: bool
    ticker: str | None
    asset_name: str | None
    asset_category: str
    asset_type: str | None
    asset_type_as_published: str | None
    owner: str
    owner_as_published: str
    value: str | None
    value_low: float | None
    value_high: float | None
    income_types: str | None
    income: str | None
    income_low: float | None
    income_high: float | None
    income_other_amount: float | None
    account_types: str | None
    company: str | None
    institution: str | None
    provider: str | None
    debtor: str | None
    asset_location: str | None
    asset_description: str | None
    bond_coupon: str | None
    bond_coupon_percent: float | None
    bond_maturity: str | None
    bond_maturity_date: date | None
    option_type: str | None
    option_strike_price: float | None
    option_expiry: str | None
    option_expiry_date: date | None
    crypto_platform: str | None
    work_title: str | None
    publisher: str | None
    comment: str | None


class Gift(NamedTuple):
    """A line of Part 5."""

    line_no: int
    item_no: int
    gift_date: date
    recipient: str
    gift: str
    value_usd: float
    donor_name: str | None
    donor_location: str | None
    comment: str | None
    is_flagged: bool


class Trip(NamedTuple):
    """A line of Part 6."""

    line_no: int
    item_no: int
    travel_dates: str
    start_date: date
    end_date: date | None
    travelers: str
    travel_type: str
    itinerary: str | None
    reimbursed_for: str | None
    amount_usd: float | None
    payer_name: str | None
    payer_location: str | None
    comment: str | None
    is_flagged: bool


class Liability(NamedTuple):
    """A line of Part 7."""

    line_no: int
    item_no: int
    incurred_year: int
    owner: str
    owner_as_published: str
    liability_type: str
    points: str | None
    rate: str | None
    rate_percent: float | None
    term: str | None
    amount: str
    amount_low: float | None
    amount_high: float | None
    creditor_name: str | None
    creditor_location: str | None
    comment: str | None
    is_flagged: bool


class Position(NamedTuple):
    """A line of Part 8."""

    line_no: int
    item_no: int
    position_dates: str
    start_month: date
    end_month: date | None
    is_current: bool
    position_held: str
    entity_name: str | None
    entity_location: str | None
    entity_type: str
    comment: str | None
    is_flagged: bool


class Agreement(NamedTuple):
    """A line of Part 9."""

    line_no: int
    item_no: int
    agreement_month: date
    party_name: str | None
    party_location: str | None
    agreement_type: str
    terms: str | None
    comment: str | None
    is_flagged: bool


class Source(NamedTuple):
    """A line of Part 10."""

    line_no: int
    item_no: int
    source_name: str | None
    source_location: str | None
    duties: str | None
    comment: str | None
    is_flagged: bool


type Line = (
    Honorarium | Earning | Asset | Trade | Gift | Trip | Liability | Position | Agreement | Source
)

# what a cell holds, a group for each thing in it
PLAIN: Final = r"([^<]*)"
NAMED: Final = r'([^<]*)(?:<br>\s*)?<div class="muted">([^<]*)</div>\s*'
"""A name and its place."""
TYPED: Final = r'([^<]*(?:(?:<br>\s*)?<div class="muted">[^<]*</div>\s*)?)'
"""A type, and for ``Other`` the filer's word for it: one text."""
NOTED: Final = (
    r'\s*<div class="mb-2">\s*<small>\s*(?:<span class="text-muted">n/a</span>|([^<]*))\s*</small>'
    r"\s*</div>\s*"
)
FLAG: Final = r'\s*(<i class="fa fa-flag text-error" title="Review before filing"></i>)?\s*'
MARKUP: Final = r"(.*)"
"""Read apart in ``_line``. These cells and the flags are as served there, all others words."""

PARTS: Final[Mapping[Part, tuple[str, tuple[tuple[str, str], ...]]]] = {
    "1": ("Honoraria Payments or Payments to Charity in Lieu of Honoraria", (
        ("", FLAG), ("#", PLAIN), ("Date", PLAIN), ("Activity", PLAIN), ("Amount", PLAIN),
        ("Who Paid?", NAMED), ("Who received payment?", PLAIN), ("Comments", NOTED),
    )),
    "2": ("Earned and Non-Investment Income", (
        ("", FLAG), ("#", PLAIN), ("Who Was Paid", PLAIN), ("Type", TYPED), ("Who Paid", NAMED),
        ("Amount Paid", PLAIN), ("Comments", NOTED),
    )),
    "3": ("Assets", (
        ("", PLAIN), ("Asset", MARKUP),
        ("Asset Type", r'([^<]*)(?:<div class="muted">([^<]*)</div>\s*)?'),
        ("Owner", PLAIN), ("Value", PLAIN), ("Income Type", PLAIN),
        ("Income", r"([^<]*)(?:<br/>\s*Other (\$[^<]*))?"),
    )),
    "4a": ("Periodic Transaction Report Summary", (
        ("", FLAG), ("#", PLAIN), ("Transaction Date", PLAIN), ("Owner", PLAIN),
        ("Ticker", MARKUP), ("Asset Name", MARKUP), ("Type", PLAIN), ("Amount", PLAIN),
        ("Comment", PLAIN),
    )),
    "4b": ("Transactions", (
        ("", FLAG), ("#", PLAIN), ("Owner", PLAIN), ("Ticker", MARKUP), ("Asset Name", MARKUP),
        ("Transaction Type", PLAIN), ("Transaction Date", PLAIN), ("Amount", PLAIN),
        ("Comments", NOTED),
    )),
    "5": ("Gifts", (
        ("", FLAG), ("#", PLAIN), ("Date", PLAIN), ("Recipient", PLAIN), ("Gift", PLAIN),
        ("Value", PLAIN), ("From", NAMED), ("Comments", NOTED),
    )),
    "6": ("Travel", (
        ("", FLAG), ("#", PLAIN), ("Date(s)", PLAIN), ("Traveler(s)", PLAIN),
        ("Travel Type", PLAIN), ("Itinerary", PLAIN),
        ("Reimbursed For", r'([^<]*)(?:<span class="muted">\s*Amount: ([^<]*)</span>\s*)?'),
        ("Who Paid", NAMED), ("Comments", NOTED),
    )),
    "7": ("Liabilities", (
        ("", FLAG), ("#", PLAIN), ("Incurred", PLAIN), ("Debtor", PLAIN), ("Type", PLAIN),
        ("Points", PLAIN),
        ("Rate (Term)", r"([^<]*)<br>\s*(?:<span>)?\s*\(([^<]*)\)\s*(?:</span>\s*)?"),
        ("Amount", PLAIN), ("Creditor", NAMED), ("Comments", NOTED),
    )),
    "8": ("Positions", (
        ("", FLAG), ("#", PLAIN), ("Position Dates", PLAIN), ("Position Held", PLAIN),
        ("Entity", NAMED), ("Entity Type", PLAIN), ("Comments", NOTED),
    )),
    "9": ("Agreements", (
        ("", FLAG), ("#", PLAIN), ("Date", PLAIN), ("Parties Involved", NAMED), ("Type", TYPED),
        ("Status and Terms", PLAIN), ("Comments", NOTED),
    )),
    "10": ("Compensation", (
        ("", FLAG), ("#", PLAIN), ("Source", NAMED), ("Duties", PLAIN), ("Comments", NOTED),
    )),
}  # fmt: skip
"""The heading of each Part, and the heading and the pattern of each of its columns."""
ANSWERS: Final = ("Yes", "No", "Not required", "This is not my first report.")
"""To the question of a Part. Part 4a has none: eFD fills it."""
BAND: Final = re.compile(
    r"\$([\d,]+) - \$([\d,]+)|Over \$([\d,]+)(?: .+)?|None \(or less than \$([\d,]+)\)"
)
EXACT: Final = re.compile(r"\$(-?[\d,]+\.\d\d)")
DETAILS: Final = frozenset(
    {
        "Company", "Debtor", "Description", "Exchange/Platform", "Expires", "Filer comment",
        "Institution", "Matures", "Provider", "Publisher", "Rate/Coupon", "Strike price", "Title",
        "Type",
    }
)  # fmt: skip
"""The labels of what stands in grey under the name of an asset."""
PLACED: Final = ("Real Estate", "Farm/Ranch", "Investment Fund", "Other")
"""The categories of asset whose description ends in a place."""


class Section(NamedTuple):
    """What came of a Part of a page."""

    answer: str | None
    status: PartStatus
    error: str | None
    lines: Sequence[Line]


def _band(said: str) -> tuple[float | None, float | None]:
    """The bounds of a band in whole dollars; None where it is open, or the filer gives no value."""
    if said in {"", "--", "Unascertainable"}:
        return None, None
    if not (m := BAND.fullmatch(said)):
        raise ValueError(f"no band: {said!r}")
    low, high, over, under = (float(part.replace(",", "")) if part else None for part in m.groups())
    return (0.0, under - 1) if under else (over if low is None else low, high)


def _exact(said: str) -> float:
    if not (m := EXACT.fullmatch(said)):
        raise ValueError(f"no exact amount: {said!r}")
    return float(m[1].replace(",", ""))


def _owner(said: str) -> Owner:
    if said not in SENATE_OWNERS:
        raise ValueError(f"no owner: {said!r}")
    return SENATE_OWNERS[said]


def _asset(line_no: int, said: list[str]) -> Asset:
    """The line of Part 3 whose cells say ``said``, the second as served; no holdings yet."""
    number, markup, category, kind, owner, value, income_types, income, other = said
    shown = re.fullmatch(
        r"\s*<strong[^>]*>\s*(?:<a [^>]*>([^<]*)</a> - )?([^<]*)</strong>(.*)",
        markup,
        re.DOTALL,
    )
    if not shown or not re.fullmatch(r"\d+(\.\d+)*", number):
        raise ValueError(f"no name or number: {number} {words(markup)!r}")
    # a label ends in a colon, within its <em> or after it
    before, *labelled = re.split(
        r"<em>\s*([^<:]+?)\s*:?\s*</em>:?",
        re.sub(r"</?div\b[^>]*>|<br\s*/?>", " ", shown[3]),
    )
    details: dict[str, str] = {
        label: text
        for label, grey in zip(labelled[::2], labelled[1::2], strict=True)
        if (text := " ".join(words(grey).split())) not in {"", "--"}
    }
    bank = re.fullmatch(r"(?:\((.*)\))?", words(before))
    if not bank or "<" in "".join((before, *labelled)) or set(labelled[::2]) - DETAILS:
        raise ValueError(f"other words under the name: {words(markup)!r}")
    # the last words in parentheses are a place, where the form asks for one
    placed = re.compile(r"(.*?)\s*\(([^()]*)\)")
    company: str | None = details.get("Company")
    description: str | None = details.get("Description")
    place: str | None = bank[1]
    if company and (at := placed.fullmatch(company)):
        company, place = at[1], at[2]
    elif description and category in PLACED and (at := placed.fullmatch(description)):
        description, place = at[1], at[2]
    coupon: str | None = details.get("Rate/Coupon")
    percent = re.fullmatch(r"(\d*\.?\d+) ?%", coupon or "")
    option = re.fullmatch(
        r"\$([\d,]*\.?\d+) \| (Short Sale|\w+)", details.get("Strike price", "$0 | None")
    )
    if not option:
        raise ValueError(f"another strike price: {details['Strike price']!r}")
    is_option: bool = "Strike price" in details
    value_low, value_high = _band(value)
    income_low, income_high = _band(income)
    return Asset(
        line_no=line_no,
        asset_no=number,
        parent_asset_no=number.rpartition(".")[0] or None,
        has_holdings=False,
        ticker=words(shown[1] or "") or None,
        asset_name=words(shown[2]) or None,
        asset_category=category,
        asset_type=SENATE_ASSET_TYPES.get(kind) or SENATE_ASSET_TYPES.get(category),
        asset_type_as_published=kind or None,
        owner=_owner(owner),
        owner_as_published=owner,
        value=None if value == "--" else value,
        value_low=value_low,
        value_high=value_high,
        income_types=income_types or None,
        income=income or None,
        income_low=income_low,
        income_high=income_high,
        income_other_amount=_exact(other) if other else None,
        account_types=details.get("Type"),
        company=company,
        institution=details.get("Institution"),
        provider=details.get("Provider"),
        debtor=details.get("Debtor"),
        asset_location=place or None,
        asset_description=description,
        bond_coupon=coupon,
        bond_coupon_percent=float(percent[1]) if percent else None,
        bond_maturity=details.get("Matures"),
        bond_maturity_date=typed_day(details.get("Matures")),
        option_type=option[2] if is_option else None,
        option_strike_price=float(option[1].replace(",", "")) if is_option else None,
        option_expiry=details.get("Expires"),
        option_expiry_date=typed_day(details.get("Expires")),
        crypto_platform=details.get("Exchange/Platform"),
        work_title=details.get("Title"),
        publisher=details.get("Publisher"),
        comment=details.get("Filer comment"),
    )


def _line(part: Part, line_no: int, said: list[str]) -> Line:
    """The line of ``part`` whose cells say ``said``: a text for each group of the patterns."""
    flagged: bool = bool(said[0])
    line: Line
    match part:
        case "1":
            _, number, day, activity, amount, payer, place, recipient, comment = said
            line = Honorarium(
                line_no=line_no,
                item_no=int(number),
                payment_date=date.strptime(day, "%m/%d/%Y"),
                activity=activity,
                amount_usd=_exact(amount),
                payer_name=payer or None,
                payer_location=place or None,
                recipient=recipient,
                comment=comment or None,
                is_flagged=flagged,
            )
        case "2":
            _, number, recipient, kind, payer, place, amount, comment = said
            above = re.fullmatch(r"> \$([\d,]+)", amount)
            line = Earning(
                line_no=line_no,
                item_no=int(number),
                recipient=recipient,
                income_type=kind,
                payer_name=payer or None,
                payer_location=place or None,
                amount=amount,
                amount_low=float(above[1].replace(",", "")) if above else _exact(amount),
                amount_high=None if above else _exact(amount),
                comment=comment or None,
                is_flagged=flagged,
            )
        case "3":
            line = _asset(line_no, said)
        case "4a" | "4b":
            if part == "4a":
                _, number, day, owner, tickers, asset, kind, amount, comment = said
            else:
                _, number, owner, tickers, asset, kind, day, amount, comment = said
            line = read_trade(
                line_no,
                number=number,
                day=day,
                owner=owner,
                tickers=tickers,
                asset=asset,
                asset_type="",
                kind=kind,
                amount=amount,
                comment=comment,
            )
        case "5":
            _, number, day, recipient, gift, amount, donor, place, comment = said
            line = Gift(
                line_no=line_no,
                item_no=int(number),
                gift_date=date.strptime(day, "%m/%d/%Y"),
                recipient=recipient,
                gift=gift,
                value_usd=_exact(amount),
                donor_name=donor or None,
                donor_location=place or None,
                comment=comment or None,
                is_flagged=flagged,
            )
        case "6":
            _, number, days, who, kind, itinerary, spent, amount, payer, place, comment = said
            first, _, last = days.partition(" to ")
            line = Trip(
                line_no=line_no,
                item_no=int(number),
                travel_dates=days,
                start_date=date.strptime(first, "%m/%d/%Y"),
                end_date=date.strptime(last, "%m/%d/%Y") if last else None,
                travelers=who.replace(" ,", ","),
                travel_type=kind,
                itinerary=itinerary or None,
                reimbursed_for=spent or None,
                amount_usd=_exact(amount) if amount else None,
                payer_name=payer or None,
                payer_location=place or None,
                comment=comment or None,
                is_flagged=flagged,
            )
        case "7":
            (
                _, number, year, debtor, kind, points, rate, term, amount, creditor, place, comment
            ) = said  # fmt: skip
            percent = re.fullmatch(r"(\d*\.?\d+) ?%{1,2}", rate)
            low, high = _band(amount)
            line = Liability(
                line_no=line_no,
                item_no=int(number),
                incurred_year=int(year),
                owner=_owner(debtor),
                owner_as_published=debtor,
                liability_type=kind,
                points=None if points in {"", "-"} else points,
                rate=rate or None,
                rate_percent=float(percent[1]) if percent else None,
                term=None if term in {"", "--"} else term,
                amount=amount,
                amount_low=low,
                amount_high=high,
                creditor_name=creditor or None,
                creditor_location=place or None,
                comment=comment or None,
                is_flagged=flagged,
            )
        case "8":
            _, number, days, held, entity, place, kind, comment = said
            first, _, last = days.partition(" to ")
            line = Position(
                line_no=line_no,
                item_no=int(number),
                position_dates=days,
                start_month=date.strptime(f"1 {first}", "%d %b %Y"),
                end_month=None if last == "present" else date.strptime(f"1 {last}", "%d %b %Y"),
                is_current=last == "present",
                position_held=held,
                entity_name=entity or None,
                entity_location=place or None,
                entity_type=kind,
                comment=comment or None,
                is_flagged=flagged,
            )
        case "9":
            _, number, month, party, place, kind, terms, comment = said
            line = Agreement(
                line_no=line_no,
                item_no=int(number),
                agreement_month=date.strptime(f"1 {month}", "%d %b %Y"),
                party_name=party or None,
                party_location=place or None,
                agreement_type=kind,
                terms=terms or None,
                comment=comment or None,
                is_flagged=flagged,
            )
        case "10":
            _, number, source, place, duties, comment = said
            line = Source(
                line_no=line_no,
                item_no=int(number),
                source_name=source or None,
                source_location=place or None,
                duties=duties or None,
                comment=comment or None,
                is_flagged=flagged,
            )
    return line


def _read_part(part: Part, section: str) -> Section:
    """The answer and the lines of ``part``; a ``ValueError`` if it is laid out anew."""
    top, _, rest = section.partition("<table")
    answers: list[str] = [words(said) for said in re.findall(r"<strong>([^<]*)</strong>", top)]
    answer: str | None = None if part == "4a" else answers[-1] if answers else ""
    head, _, body = rest.partition("</table>")[0].partition("<tbody")
    rows: list[str] = re.findall(r"<tr\b[^>]*>(.*?)</tr>", body, re.DOTALL)
    if (
        (answer is not None and answer not in ANSWERS)
        or (answer is not None and (answer == "Yes") != bool(rows))
        or len(rows) != body.count("<tr")
        or section.count("<table") > 1
    ):
        raise ValueError(f"the answer is {answer!r}, and {len(rows)} lines follow")
    columns: tuple[tuple[str, str], ...] = PARTS[part][1]
    header: list[str] = [words(cell) for cell in re.findall(r"<th\b.*?</th>", head, re.DOTALL)]
    if rows and header != [name for name, _ in columns]:
        raise ValueError(f"other columns: {header}")
    lines: list[Line] = []
    numbers: list[str] = []
    for line_no, row in enumerate(rows, 1):
        # Part 10 leaves a cell open: each ends where it says so, or where the next begins
        cells: list[str] = re.split(r"<td\b[^>]*>", row)[1:]
        said: list[str] = []
        for (name, pattern), cell in zip(columns, cells, strict=True):
            m = re.fullmatch(pattern, cell.partition("</td>")[0], re.DOTALL)
            if not m or cell.partition("</td>")[2].strip():
                raise ValueError(f"line {line_no}: another {name or 'mark'}: {words(cell)!r}")
            said += m.groups("") if pattern in {FLAG, MARKUP} else map(words, m.groups(""))
        try:
            line: Line = _line(part, line_no, said)
        except ValueError as e:
            raise ValueError(f"line {line_no}: {e}") from e
        if "" in line:
            raise ValueError(f"line {line_no}: nothing in a column never empty: {said}")
        lines.append(line)
        numbers.append(said[0] if part == "3" else said[1])
    odd: list[str] = []
    for before, number in zip(["", *numbers], numbers, strict=False):
        # the next of its kind, 2.1 after 2 or 3 after 2.1.4
        *level, _last = number.split(".")
        above: list[str] = before.split(".")[: len(level) + 1] if before else []
        due: str = ".".join((*level, str(int(above[-1]) + 1 if len(above) > len(level) else 1)))
        if number != due or above[: len(level)] != level:
            odd.append(f"{number} follows {before or 'the heading'}")
    holders: set[str] = {number.rpartition(".")[0] for number in numbers}
    return Section(
        answer,
        "checks_failed" if odd else "parsed",
        ", ".join(odd) or None,
        [
            line._replace(has_holdings=line.asset_no in holders)
            if isinstance(line, Asset)
            else line
            for line in lines
        ],
    )


def read_parts(page: str) -> dict[Part, Section]:
    """Every Part of an annual report's ``page``; a ``ValueError`` if it has other Parts."""
    main: str = CUT.sub("", page.partition('id="content"')[2].partition("</main>")[0])
    sections: dict[str, str] = {
        words(section.partition("</h3>")[0]): section
        for section in re.findall(r"<section\b.*?</section>", main, re.DOTALL)
    }
    headings: dict[str, Part] = {f"Part {part}. {name}": part for part, (name, _) in PARTS.items()}
    if [*sections] != [*headings, "Attachments & Comments"]:
        raise ValueError(f"other Parts: {[*sections]}")
    read_as: dict[Part, Section] = {}
    for heading, part in headings.items():
        try:
            read_as[part] = _read_part(part, sections[heading])
        except ValueError as e:
            read_as[part] = Section(None, "unparsed_layout", f"{e}", ())
    return read_as


DTYPES: Final[Mapping[object, pl.DataType]] = {
    str: pl.String(),
    int: pl.Int64(),
    float: pl.Float64(),
    bool: pl.Boolean(),
    date: pl.Date(),
}


class Filed(NamedTuple):
    """Of the report a row is of, as in ``reports``: these columns follow the row's own."""

    filer_name: str
    bioguide_id: str | None
    state_code: str | None
    report_kind: str
    report_year: int | None
    filing_date: date
    is_amendment: bool
    is_superseded: bool | None
    url: str


class AnnualReport(NamedTuple):
    """The first columns of ``annual_reports``."""

    parse_status: str
    parse_problems: str | None
    line_count: int | None
    title: str
    report_date: date | None
    amendment_no: int | None
    amends_report_id: str | None
    amended_by_report_id: str | None
    attachment_count: int | None
    filer_comments: str | None


class AnnualPart(NamedTuple):
    """The first columns of ``annual_report_parts``."""

    part: str
    part_name: str
    answer: str | None
    line_count: int | None
    parse_status: str
    parse_problems: str | None


def _declared(
    name: str, of: type[tuple[object, ...]], *key: str, without: Collection[str] = ()
) -> Table:
    """The clean table ``name``: ``report_id``, the fields of ``of`` and ``Filed``, the lineage.

    ``key`` follows ``report_id``, and those of it that are no field stand before the fields. A
    column may be null if its field may be None.
    """
    fields: dict[str, object] = {
        **annotationlib.get_annotations(of),
        **annotationlib.get_annotations(Filed),
    }
    dtypes: dict[str, pl.DataType] = {
        field: DTYPES[next((kind for kind in get_args(typed) if kind in DTYPES), typed)]
        for field, typed in fields.items()
        if field not in without
    }
    return landed(
        table("data", DATASET, name),
        pl.Schema({**dict.fromkeys(("report_id", *key), pl.String()), **dtypes}),
    )._replace(
        key=("report_id", *key),
        nullable=frozenset(field for field in dtypes if type(None) in get_args(fields[field])),
    )


OF_A_PTR: Final = ("asset_type", "asset_type_as_published")
"""What the Parts do not say of a trade."""
ANNUAL_REPORTS: Final = _declared("annual_reports", AnnualReport)
ANNUAL_REPORT_PARTS: Final = _declared("annual_report_parts", AnnualPart, "part")
LINES: Final[Mapping[tuple[Part, ...], Table]] = {
    ("1",): _declared("honoraria", Honorarium, "line_no"),
    ("2",): _declared("earned_income", Earning, "line_no"),
    ("3",): _declared("assets", Asset, "line_no"),
    ("4a", "4b"): _declared("annual_transactions", Trade, "part", "line_no", without=OF_A_PTR),
    ("5",): _declared("gifts", Gift, "line_no"),
    ("6",): _declared("travel", Trip, "line_no"),
    ("7",): _declared("liabilities", Liability, "line_no"),
    ("8",): _declared("positions", Position, "line_no"),
    ("9",): _declared("agreements", Agreement, "line_no"),
    ("10",): _declared("compensation", Source, "line_no"),
}
"""The table of each Part's lines. ``annual_transactions`` has two Parts: neither has the type of
the asset, which a PTR has."""


def build_annuals(
    con: duckdb.DuckDBPyConnection, version: int, reports: ReportsRows
) -> tuple[list[tuple[Table, pl.DataFrame]], list[tuple[Table, pl.DataFrame]]]:
    """Every annual report and its Parts, then the lines, at the lake's snapshot ``version``.

    Checked. What could not be read or is inconsistent is logged, and does not stop the build.
    """
    pages: pl.DataFrame = read(
        con,
        REPORT_PAGES,
        columns=["report_id", "html", *LINEAGE],
        where="url like '%/search/view/annual/%'",
        version=version,
    ).collect()
    status: list[tuple[str, ReportStatus, str | None, int | None]] = []
    parts: list[tuple[str | int | None, ...]] = []
    lines: dict[Part, list[tuple[str | int | float | date | None, ...]]] = {p: [] for p in PARTS}
    new: set[str] = set()
    for report_id, page in pages.select("report_id", "html").iter_rows():
        try:
            read_as = read_parts(page)
        except ValueError as e:
            status.append((report_id, "unparsed_layout", f"{e}", None))
            continue
        errors: list[str] = [f"Part {p}: {s.error}" for p, s in read_as.items() if s.error]
        found: set[PartStatus] = {section.status for section in read_as.values()}
        status.append(
            (
                report_id,
                "parsed_with_gaps"
                if "unparsed_layout" in found
                else "checks_failed"
                if "checks_failed" in found
                else "parsed",
                "; ".join(errors) or None,
                sum(len(section.lines) for section in read_as.values()),
            )
        )
        for part, (answer, part_status, error, rows) in read_as.items():
            count: int | None = None if part_status == "unparsed_layout" else len(rows)
            parts.append((report_id, part, PARTS[part][0], answer, count, part_status, error))
            lines[part] += [(report_id, part, *row) for row in rows]
            new |= {
                f"{row.asset_category}: {row.asset_type_as_published}"
                for row in rows
                if isinstance(row, Asset) and row.asset_type is None
            }
    if new:
        logger.warning(f"{ANNUAL_REPORTS.name}: not in SENATE_ASSET_TYPES yet: {sorted(new)}")
    for report_id, read_as, error, _ in status:
        if read_as in {"unparsed_layout", "parsed_with_gaps"}:
            logger.warning(f"{ANNUAL_REPORTS.name}: {report_id} {read_as}: {error}")
    of: pl.LazyFrame = reports.lazy().filter(
        pl.col("report_kind").is_in(["annual", "candidate", "new_filer", "termination"])
    )
    filed: pl.LazyFrame = of.select("report_id", *Filed._fields).join(
        pages.lazy().select("report_id", *LINEAGE), on="report_id"
    )
    text: pl.DataType = pl.String()
    read_status = pl.LazyFrame(
        status,
        {"report_id": text, "parse_status": text, "parse_problems": text, "line_count": pl.Int64()},
        orient="row",
    )
    read_lines: list[tuple[Table, pl.DataFrame]] = []
    for of_parts, lines_of in LINES.items():
        dtypes: pl.Schema = lines_of.schema.to_polars()
        fields: dict[str, pl.DataType] = {
            field: dtypes.get(field, text)
            for field in (
                "report_id",
                "part",
                *(Trade._fields if len(of_parts) > 1 else lines_of.schema.names()[1:]),
            )
            if field not in {*Filed._fields, *LINEAGE}
        }
        rows = [row for part in of_parts for row in lines[part]]
        read_lines.append(
            (
                lines_of,
                staged(
                    lines_of, pl.LazyFrame(rows, fields, orient="row").join(filed, on="report_id")
                ),
            )
        )
    return [
        (
            ANNUAL_REPORTS,
            staged(
                ANNUAL_REPORTS,
                of.join(read_status, on="report_id", how="left").with_columns(
                    parse_status=pl.coalesce(
                        pl.when("is_paper").then(pl.lit("unparsed_scan")),
                        "parse_status",
                        "page_status",
                    )
                ),
            ),
        ),
        (
            ANNUAL_REPORT_PARTS,
            staged(
                ANNUAL_REPORT_PARTS,
                pl.LazyFrame(
                    parts,
                    {c: ANNUAL_REPORT_PARTS.schema.to_polars()[c] for c in
                     ("report_id", *AnnualPart._fields)},
                    orient="row",
                ).join(filed, on="report_id"),
            ),
        ),
    ], read_lines  # fmt: skip
