"""The register's pages read into the rows they hold: one function per kind of cached page.

The pages are server-rendered Visualforce HTML with no field names, so a value is found by the
heading or label over it and by the few named element ids (``companyNumberOutput``,
``clientRecordCount``); generated ids (``j_id77``) shift between page types and are never relied
on. ``parse`` builds a small element tree with the standard library's ``html.parser``; each reader
walks it and raises a ``ValueError`` on a heading, label or table it does not know, so a changed
layout stops the landing instead of losing a field.

Text is read as ``docs/sourcing/orcl/RCL_register_of_consultant_lobbyists.md`` (Raw tables) sets
out: entities decoded, ``<script>`` and ``<style>`` dropped, a ``<br>`` a line break, each line
trimmed of HTML whitespace (U+00A0 and U+2060 kept), empty or absent ``None``. A list is drawn as
a left and a right half table; ``row_no`` counts the left half's rows then the right's, from 1.
"""

import re
from collections.abc import Iterator
from html.parser import HTMLParser
from typing import Final, Literal, NamedTuple, override

VOID: Final = frozenset(
    {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "wbr"}
)
"""Elements with no end tag: never a parent."""
BR: Final = "\x00"
"""Stands for a ``<br>`` in raw text; refused in the page itself."""
TRIM: Final = " \t\n\r\f"
"""HTML whitespace: trimmed from each line. U+00A0 and U+2060 are text."""
QUARTER: Final = (
    r"(?:January to March|April to June|July to September|October to December) [0-9]{4}"
)
"""A quarter as the register writes it: ``July to September 2026``."""
FIXED: Final = frozenset(
    {
        ("label", "Company Number"),
        ("label", "Website"),
        ("h2", "Key registration information"),
        ("h2", "Clients"),
        ("h2", "Relevant code of conduct details"),
        ("h3", "Previous client lists"),
        ("h4", "There are currently no published returns for this Consultant Lobbyist"),
        ("h4", "This organisation has submitted no previous quarterly returns."),
    }
)
"""A lobbyist profile's fixed headings: no column holds them (the values are read by id)."""
COUNTER: Final = re.compile(r"Displaying ([0-9]+)-([0-9]+) of ([0-9]+)\.|No records to display")
"""A list's counter as written: ``Displaying 21-33 of 33.``, or the empty list's sentence."""

type Listing = Literal["lobbyists", "clients"]


class Listed(NamedTuple):
    """What tells one of the search's two listings, and its profiles, from the other's."""

    tab: int
    """``CLR_Search?tab=``."""
    counter: str
    """The search page counter's element id, after its form's."""
    profile: str
    """A profile's path and query on the site, before the 18-character id."""
    title: bytes
    """A profile's page title, as served."""


LISTINGS: Final[dict[Listing, Listed]] = {
    "lobbyists": Listed(
        1,
        "consultancySearchRecordCountTop",
        "CLR_Public_Profile?id=",
        b"<title>Office of the Registrar of Consultant Lobbyists -  Public Profile<",  # two spaces
    ),
    "clients": Listed(
        2,
        "clientSearchRecordCountTop",
        "CLR_Client_Profile?Id=",
        b"<title>Office of the Registrar of Consultant Lobbyists - Client Profile<",
    ),
}


class Element(NamedTuple):
    """One element of a parsed page: its children are elements and text, in page order."""

    tag: str
    attrs: dict[str, str]
    """An attribute written without a value is ``""``."""
    children: list[Element | str]

    @property
    def id(self) -> str:
        return self.attrs.get("id", "")

    def walk(self) -> Iterator[Element]:
        """Every element below this one, in page order (depth first)."""
        for child in self.children:
            if isinstance(child, Element):
                yield child
                yield from child.walk()

    def kids(self, *tags: str) -> list[Element]:
        """The direct children that are elements of one of ``tags``, in page order."""
        return [c for c in self.children if isinstance(c, Element) and c.tag in tags]

    def raw(self, without: Element | None = None) -> str:
        """The visible text below, ``BR`` for each ``<br>``, leaving out the element ``without``."""
        return "".join(
            c
            if isinstance(c, str)
            else BR
            if c.tag == "br"
            else ""
            if c.tag in ("script", "style") or c is without
            else c.raw(without)
            for c in self.children
        )

    def text(self, without: Element | None = None) -> str | None:
        """``raw`` as lines, each trimmed, joined by line feeds; ``None`` where it is empty."""
        lines: list[str] = [line.strip(TRIM) for line in self.raw(without).split(BR)]
        return "\n".join(lines).strip("\n") or None

    def line(self, without: Element | None = None) -> str | None:
        """``text`` where it is one line; a ``ValueError`` where it is more."""
        if (found := self.text(without)) is not None and "\n" in found:
            raise ValueError(f"<{self.tag} id={self.id!r}>: {found!r} is not one line")
        return found

    def words(self, without: Element | None = None) -> str:
        """The visible text with every run of whitespace one space, ``""`` where there is none."""
        return " ".join(self.raw(without).replace(BR, " ").split())


class _Tree(HTMLParser):
    """``html.parser`` into ``Element``s. An end tag closes back to its own element, or nothing.

    ``html.parser``'s defaults do the rest: entities decoded (``convert_charrefs``), and ``<x/>``
    read as ``<x></x>``, so a self-closed element is a leaf as a void one is.
    """

    def __init__(self) -> None:
        super().__init__()
        self.open: list[Element] = [Element("#root", {}, [])]

    @override
    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        element: Element = Element(tag, {k: v or "" for k, v in attrs}, [])
        self.open[-1].children.append(element)
        if tag not in VOID:
            self.open.append(element)

    @override
    def handle_endtag(self, tag: str) -> None:
        for depth in range(len(self.open) - 1, 0, -1):
            if self.open[depth].tag == tag:
                del self.open[depth:]
                return

    @override
    def handle_data(self, data: str) -> None:
        if BR in data:
            raise ValueError("a page holds U+0000, which stands for <br> here")
        self.open[-1].children.append(data)


def parse(body: bytes) -> Element:
    """The page's element tree, read as strict UTF-8: its root holds the top-level nodes."""
    tree: _Tree = _Tree()
    tree.feed(body.decode())
    tree.close()
    return tree.open[0]


def one(found: list[Element], what: str) -> Element:
    """The only element of ``found``; a ``ValueError`` naming ``what`` where there are 0 or 2+."""
    match found:
        case [element]:
            return element
        case _:
            raise ValueError(f"{len(found)} {what}, expected 1")


def need(value: str | None, what: str) -> str:
    """``value``, or a ``ValueError`` naming ``what`` where it is ``None``."""
    if value is None:
        raise ValueError(f"{what} is empty or absent")
    return value


def counter(scope: Element, name: str) -> str | None:
    """The text of the counter whose id ends ``:<name>`` below ``scope``; ``None`` where none is."""
    match [e for e in scope.walk() if e.id.endswith(f":{name}")]:
        case []:
            return None
        case [element] if (shown := element.line()) is not None and COUNTER.fullmatch(shown):
            return shown
        case found:
            raise ValueError(f"{name}: {[e.line() for e in found]} is not one counter")


class Cell(NamedTuple):
    """A name cell: the name, and where it is drawn as a ``Funded by`` block, its funders."""

    name: str
    funded_by: str | None
    """``None`` on a plain cell, ``""`` where the block is drawn empty."""


def cell(td: Element) -> Cell:
    """A name cell: its text, or an ``APPGDetails`` block of name and funders.

    A block holding any text but its summary, ``Funded by`` and the funders, or a cell with text
    beside its block, is a ``ValueError``.
    """
    match [e for e in td.walk() if e.tag == "details"]:
        case []:
            return Cell(need(td.line(), f"<td id={td.id!r}>"), None)
        case [block] if block.attrs.get("class") == "APPGDetails":
            summary: Element = one(block.kids("summary"), "summaries in an APPG block")
            funders: Element = one(
                [e for e in block.walk() if e.attrs.get("class") == "APPGDetailsText"],
                "APPGDetailsText spans",
            )
            rest: str = " ".join(block.raw(summary).replace(funders.raw(), "", 1).split(BR))
            if " ".join(rest.split()) != "Funded by" or td.words(block):
                raise ValueError(f"an APPG block reads {rest!r} beside its funders")
            return Cell(need(summary.line(), "an APPG name"), funders.text() or "")
        case found:
            raise ValueError(f"{len(found)} <details> in <td id={td.id!r}>")


def halves(scope: Element, stem: str) -> list[list[Element]]:
    """The cells of each row of the ``<stem>TableLeft`` then the ``<stem>TableRight`` table below.

    Each half's row indexes (in its first cell's id) must run 0, 1, ... in page order.
    """
    rows: list[list[Element]] = []
    for side in ("Left", "Right"):
        for body in [e for e in scope.walk() if e.id.endswith(f"{stem}Table{side}:tb")]:
            for index, tr in enumerate(body.kids("tr")):
                tds: list[Element] = tr.kids("td")
                if not tds or f"{stem}Table{side}:{index}:" not in tds[0].id:
                    raise ValueError(f"{stem}Table{side}: row {index} is not drawn as row {index}")
                rows.append(tds)
    return rows


class Download(NamedTuple):
    """One link of the index page ``CLR_Annual_Returns_Downloads``."""

    register: str
    """The heading of the link's block: ``The 2023 Register``."""
    download: str
    """``Whole year download`` or ``Quarter One (January-March 2023)``: the link's text."""
    href: str


def downloads(body: bytes) -> list[Download]:
    """Every link of the index page's ``<details>`` blocks, in page order: a block is a year."""
    return [
        Download(
            one(block.kids("summary"), "index headings").words(),
            a.words(),
            need(a.attrs.get("href") or None, "an index link"),
        )
        for block in parse(body).walk()
        if block.tag == "details"
        for a in block.walk()
        if a.tag == "a"
    ]


class Officer(NamedTuple):
    row_no: int
    person: str
    role: str | None


class Client(NamedTuple):
    row_no: int
    client: str
    funded_by: str | None


def officers(scope: Element) -> list[Officer]:
    """The officer rows (``Person``, ``Role``) drawn below ``scope``."""
    found: list[Officer] = []
    for n, tds in enumerate(halves(scope, "affiliates"), 1):
        match tds:
            case [person, role]:
                found.append(Officer(n, need(person.line(), f"officer {n}"), role.line()))
            case _:
                raise ValueError(f"officer row {n} has {len(tds)} cells")
    return found


def clients(scope: Element) -> list[Client]:
    """The client rows drawn below ``scope``: a name and, for an APPG, its funders."""
    found: list[Client] = []
    for n, tds in enumerate(halves(scope, "clients"), 1):
        drawn: Cell = cell(one(tds, f"cells in client row {n}"))
        found.append(Client(n, drawn.name, drawn.funded_by))
    return found


class SearchRow(NamedTuple):
    row_no: int
    name: str
    funded_by: str | None
    deactivated: bool
    id: str


def search(body: bytes, listing: Listing) -> tuple[str, list[SearchRow]]:
    """A search page of ``listing``: its top counter as written, and the rows it draws.

    Page 1 draws both listings; only ``listing``'s panel is read. A row is a name cell (wrapped in
    ``span.deactivated-account`` for a lobbyist that has ceased, an ``APPGDetails`` block for some
    clients) and a ``See Profile for <name>...`` link to the profile and its 18-character id.
    """
    name, profile = LISTINGS[listing].counter, f"/{LISTINGS[listing].profile}"
    panel: Element = one(
        [
            e
            for e in parse(body).walk()
            if e.tag == "span" and e.id.endswith("TablePanel") and counter(e, name)
        ],
        f"{listing} panels",
    )
    rows: list[SearchRow] = []
    for n, tr in enumerate(
        one([e for e in panel.walk() if e.tag == "tbody"], "tbodies").kids("tr"), 1
    ):
        match tr.kids("td"):
            case [named, linked] if re.search(rf":{n - 1}:j_id[0-9]+$", named.id):
                href: str = one([e for e in linked.walk() if e.tag == "a"], "links").attrs.get(
                    "href", ""
                )
                drawn: Cell = cell(named)
                ceased: bool = any(
                    e.attrs.get("class") == "deactivated-account" for e in named.walk()
                )
                if (
                    not re.fullmatch(rf"{re.escape(profile)}[A-Za-z0-9]{{18}}", href)
                    or (listing == "lobbyists" and drawn.funded_by is not None)
                    or (listing == "clients" and ceased)
                ):
                    raise ValueError(
                        f"{listing} row {n}: {href!r}, {drawn!r}, deactivated {ceased}"
                    )
                rows.append(
                    SearchRow(n, drawn.name, drawn.funded_by, ceased, href.removeprefix(profile))
                )
            case tds:
                raise ValueError(f"{listing} row {n}: cells {[td.id for td in tds]}")
    return need(counter(panel, name), f"{listing} counter"), rows


class ClientList(NamedTuple):
    """One page of a lobbyist's client list: the counter, or a nil return's sentence, and rows."""

    statement: str | None
    """A nil return's sentence, whitespace runs single spaces; ``None`` where there is a counter."""
    displaying: str | None
    clients: list[Client]


def client_list(scope: Element, without: Element | None = None) -> ClientList:
    """The client list below ``scope``: rows and counter, or with neither, the text as a statement.

    ``without`` (a heading) is left out of the statement. Rows without a counter, or neither rows,
    counter nor text, is a ``ValueError``.
    """
    drawn: list[Client] = clients(scope)
    match counter(scope, "clientRecordCount"), drawn, scope.words(without):
        case None, [], str(statement) if statement:
            return ClientList(statement, None, [])
        case str(shown), _, _:
            return ClientList(None, shown, drawn)
        case _:
            raise ValueError(f"a client list of {len(drawn)} rows with no counter")


class Profile(NamedTuple):
    """A lobbyist profile's own fields, as ``public_profile`` holds them."""

    name: str
    ceased: str | None
    alternative_trading_names: str | None
    registered_since: str
    address_street: str
    address_lines: list[str]
    company_number: str | None
    website: str | None
    code_of_conduct: str
    code_of_conduct_details: str | None
    code_of_conduct_adheres: str | None
    officers_heading: str | None
    officers_displaying: str | None
    notes: str | None


class LobbyistPage(NamedTuple):
    profile: Profile
    officers: list[Officer]
    current: tuple[str, ClientList] | None
    """The current list's quarter and first page; ``None`` with no published return."""
    earlier: list[str]
    """The quarters of the links under ``Previous client lists``, in page order."""


def lobbyist(body: bytes) -> LobbyistPage:
    """A lobbyist profile (``CLR_Public_Profile``): fields, officers, current list, earlier lists.

    Read from ``div.home`` by the ``h2``, ``h3``, ``h4`` and ``label`` headings of its spans; one
    not listed here is a ``ValueError``. The ``h2`` that is none of the four section headings names
    the officers (``Directors``, ``Partners``, ``Executives``, blank for an individual).
    """
    root: Element = parse(body)
    home: Element = one([e for e in root.walk() if e.attrs.get("class") == "home"], "div.home")
    found: dict[str, str | None] = {}
    address: tuple[str, list[str]] | None = None
    current: tuple[str, ClientList] | None = None
    earlier: dict[int, str] = {}
    for e in home.walk():
        for h in e.kids("h2", "h3", "h4", "label"):
            match e.tag, h.tag, h.words():
                case "span", "label", "Ceased the business of consultant lobbying on":
                    found["ceased"] = e.line(h)
                case _, "label", "Company Number" | "Website" if "for" in h.attrs:
                    pass  # the value is the span named by its for
                case "span", "h3", "Alternative trading names":
                    found["alternative_trading_names"] = e.text(h)
                case "span", "h3", "Registered since":
                    found["registered_since"] = e.line(h)
                case "span", "h3", "Address":
                    p: Element = one(e.kids("p"), "address paragraphs")
                    street: Element = one(p.kids("span"), "address streets")
                    match [line.strip(TRIM) for line in p.raw(street).split(BR)]:
                        case ["", *lines]:
                            address = (need(street.text(), "address street"), lines)
                        case other:
                            raise ValueError(f"address lines {other!r}")
                case "span", "h3", label if m := re.fullmatch(
                    rf"Current client list \(({QUARTER})\)", label
                ):
                    current = (m[1], client_list(e, h))
                case "span", "h4", label if label.startswith("Is there in place an undertaking"):
                    found["code_of_conduct"] = e.line(h)
                case "span", "h4", "Details of where the code of conduct could be inspected:":
                    details: list[str | None] = [span.text() for span in e.kids("span")]
                    if not 1 <= len(details) <= 2:
                        raise ValueError(f"{len(details)} spans of code of conduct details")
                    found["code_of_conduct_details"], found["code_of_conduct_adheres"] = [
                        *details,
                        None,
                    ][:2]
                case "span", "h2", "Notes":
                    found["notes"] = e.text(h)
                case _, tag, label if (tag, label) in FIXED:
                    pass
                case _, "h2", label if "officers_heading" not in found:
                    found["officers_heading"] = label or None
                case _, tag, label:
                    raise ValueError(f"<{tag}> {label!r} under <{e.tag}>")
        if e.tag == "a" and (m := re.search(r":previousReturns:([0-9]+):", e.id)):
            if not re.fullmatch(QUARTER, quarter := e.words()) or int(m[1]) in earlier:
                raise ValueError(f"previous client list {m[1]}: {quarter!r}")
            earlier[int(m[1])] = quarter
        for key, output in (
            ("company_number", ":companyNumberOutput"),
            ("website", ":websiteOutput"),
        ):
            if e.id.endswith(output):
                found[key] = e.line()
    if sorted(earlier) != list(range(len(earlier))) or address is None:
        raise ValueError(f"previous client lists numbered {sorted(earlier)}, address {address!r}")
    return LobbyistPage(
        Profile(
            name=need(one([e for e in root.walk() if e.tag == "h1"], "h1").line(), "name"),
            ceased=found.get("ceased"),
            alternative_trading_names=found.get("alternative_trading_names"),
            registered_since=need(found.get("registered_since"), "Registered since"),
            address_street=address[0],
            address_lines=address[1],
            company_number=found.get("company_number"),
            website=found.get("website"),
            code_of_conduct=need(found.get("code_of_conduct"), "code of conduct"),
            code_of_conduct_details=found.get("code_of_conduct_details"),
            code_of_conduct_adheres=found.get("code_of_conduct_adheres"),
            officers_heading=found.get("officers_heading"),
            officers_displaying=counter(home, "affiliateRecordCount"),
            notes=found.get("notes"),
        ),
        officers(home),
        current,
        [earlier[n] for n in range(len(earlier))],
    )


class Postback(NamedTuple):
    """A later page of a profile's officers or current clients (``postbacks/``)."""

    table: Literal["officers", "clients"]
    displaying: str
    officers: list[Officer]
    clients: list[Client]


def postback(body: bytes) -> Postback:
    """A postback answer holding one later page of the officers or of the current client list."""
    root: Element = parse(body)
    match counter(root, "affiliateRecordCount"), counter(root, "clientRecordCount"):
        case str(shown), None:
            return Postback("officers", shown, officers(root), [])
        case None, str(shown):
            return Postback("clients", shown, [], clients(root))
        case both:
            raise ValueError(f"a postback with counters {both!r}")


def earlier_list(body: bytes, index: int) -> ClientList:
    """A postback answer holding a page of the profile's earlier client list ``index`` (from 0).

    Every ``previousReturns:<n>`` id in it must name ``index``: the answer names no quarter. A
    first page with no counter is a nil return, its text the statement.
    """
    root: Element = parse(body)
    named: set[str] = {
        m[1] for e in root.walk() if (m := re.search(r":previousReturns:([0-9]+):", e.id))
    }
    if named != {str(index)}:
        raise ValueError(f"an answer for list {index} names lists {sorted(named)}")
    return client_list(one([e for e in root.walk() if e.tag == "body"], "bodies"))


class ClientQuarter(NamedTuple):
    quarter: str
    displaying: str
    lobbyists: list[str]


class ClientPage(NamedTuple):
    """A client profile (``CLR_Client_Profile``): name, funders, Notes, and each quarter listed."""

    name: str
    funded_by: str | None
    """The ``h4`` under the name, as typed (often ``Funded by ...``); ``""`` where drawn empty."""
    notes: str | None
    quarters: list[ClientQuarter]
    """The latest quarter first (``list_no`` 0), then each earlier ``<details>`` in page order."""


def client(body: bytes) -> ClientPage:
    """A client profile: its name, funders, each quarter's lobbyists, and Notes.

    The ``h1`` name, the funders in an ``h4.heading-small`` under it, the ``Consultant lobbyists
    engaged in <quarter>`` list, one ``<details>`` per earlier quarter under ``Previous consultant
    lobbyists engaged`` (or a sentence that there is none) and ``Notes``. A lobbyist is a name in a
    single cell, with no id. Any other ``h3`` or ``h4``, or a list without its counter, is a
    ``ValueError``.
    """
    root: Element = parse(body)
    wrapper: Element = one([e for e in root.walk() if e.id == "wrapper"], "#wrapper")
    home: Element = one([e for e in wrapper.walk() if e.attrs.get("class") == "home"], "div.home")
    latest: list[tuple[str, Element]] = []
    earlier: list[tuple[str, Element]] = []
    notes: str | None = None
    none_before: bool = False
    previous: int = 0
    for e in home.walk():
        for h in e.kids("h3", "h4"):
            match h.words():
                case "Notes":
                    notes = one(e.kids("span"), "Notes spans").text()
                case label if m := re.fullmatch(
                    f"Consultant lobbyists engaged in ({QUARTER})", label
                ):
                    latest.append((m[1], e))
                case "Previous consultant lobbyists engaged":
                    previous += 1
                case label if label.startswith("This client has not appeared on any previous"):
                    none_before = True
                case label:
                    raise ValueError(f"<{h.tag}> {label!r}")
        if e.tag == "details" and "class" not in e.attrs:
            if not re.fullmatch(QUARTER, quarter := one(e.kids("summary"), "summaries").words()):
                raise ValueError(f"an earlier quarter labelled {quarter!r}")
            earlier.append((quarter, e))
    if len(latest) != 1 or previous != 1 or none_before == bool(earlier):
        raise ValueError(f"{len(latest)} latest lists, {len(earlier)} earlier, {none_before=}")
    funded: list[Element] = [
        h
        for span in wrapper.kids("span")
        for h in span.kids("h4")
        if h.attrs.get("class") == "heading-small"
    ]
    return ClientPage(
        need(one([e for e in wrapper.walk() if e.tag == "h1"], "h1").line(), "name"),
        (one(funded, "funder headings").text() or "") if funded else None,
        notes,
        [
            ClientQuarter(
                quarter,
                need(counter(scope, "clientRecordCount"), f"{quarter} counter"),
                [c.client for c in clients(scope)],
            )
            for quarter, scope in latest + earlier
        ],
    )
