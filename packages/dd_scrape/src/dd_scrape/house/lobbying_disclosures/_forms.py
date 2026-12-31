"""The three forms as the House keeps them, an XML file per filing, and how one becomes a row.

A form's row holds everything its file does. An element is a column, its name in snake case; a list
of elements is a list column, in the file's order, blank slots of the printed form included. A row
is refused, by a ``ValueError``, where the file has an element, a second one or a text that
``FORMS`` does not place, or lacks one that every file seen has.
"""

import re
import xml.etree.ElementTree as ET
from collections.abc import Mapping
from functools import cache
from typing import Final, Literal, NamedTuple

import polars as pl

type FormName = Literal["registrations", "reports", "contribution_reports"]
"""LD-1, LD-2 and LD-203: the table a filing lands in."""
type Value = str | list[str] | list[Row] | None
"""``None`` is an element that is not there; one that is there and blank is an empty text."""
type Row = dict[str, Value]


class Items(NamedTuple):
    """An element that holds a list."""

    tag: str
    """The name of its elements. Some files have an ``error`` in the place of one, or a text that
    belongs inside one on its own."""
    each: Layout | None = None
    """What each holds; ``None`` where that is a text alone."""


class Layout(NamedTuple):
    """What an element holds, by names in snake case; a ``?`` ends one that not every file has."""

    texts: str
    """The elements that hold a text, each a column."""
    lists: Mapping[str, Items] = {}
    """Those that hold a list, each a column."""
    parts: Mapping[str, tuple[str, Layout]] = {}
    """Those whose elements are columns of the row they are in, their names after a prefix."""
    mixed: bool = False
    """Whether it may have a text of its own, a column named as the prefix is, less its ``_``."""


_LOBBYIST: Final = Layout(
    "lobbyist_first_name lobbyist_last_name lobbyist_suffix covered_position lobbyist_new"
)
_AFFILIATED_ORG: Final = Layout(
    "affiliated_org_name affiliated_org_address affiliated_org_city affiliated_org_state "
    "affiliated_org_zip affiliated_org_country affiliated_prin_org_city affiliated_prin_org_state "
    "affiliated_prin_org_country"
)
_FOREIGN_ENTITY: Final = Layout(
    "name address city state country prin_city prin_state prin_country contribution "
    "ownership_percentage"
)
_CONVICTIONS: Final = Layout(
    "conviction_disclosure_indicator",
    {
        "convictions": Items(
            "conviction_detail", Layout("lobbyist_name conviction_date conviction_description")
        )
    },
)
_REGISTRANT: Final = (
    "pages organization_name prefix first_name last_name address1 address2 city state zip zipext "
    "country principal_city principal_state principal_zip principal_zipext "
    "contact_prefix? contact_name? contact_phone? contact_intl_phone? contact_email? "
    "signer_email? self_select client_name senate_id house_id report_year report_type "
    "printed_name signed_date"
)
FORMS: Final[Mapping[str, tuple[FormName, Layout]]] = {
    "LOBBYINGDISCLOSURE1": (
        "registrations",
        Layout(
            f"{_REGISTRANT} principal_country imported reg_type registrant_general_description "
            "client_address client_city client_state client_zip client_zip_ext client_country "
            "prin_client_city prin_client_state prin_client_zip prin_client_zip_ext "
            "prin_client_country "
            "client_general_description specific_issues affiliated_url effective_date",
            {
                "lobbyists": Items("lobbyist", _LOBBYIST),
                "alis": Items("ali_code"),
                "affiliated_orgs": Items("affiliated_org", _AFFILIATED_ORG),
                "foreign_entities": Items("foreign_entity", _FOREIGN_ENTITY),
            },
            {"conviction_disclosure?": ("", _CONVICTIONS)},
        ),
    ),
    "LOBBYINGDISCLOSURE2": (
        "reports",
        Layout(
            f"{_REGISTRANT} principal_country? imported? submit_url registrant_different_address "
            "client_govt_entity? termination_date no_lobbying income expenses expenses_method",
            {
                "alis": Items(
                    "ali_info",
                    Layout(
                        "issue_area_code foreign_entity_issues",
                        {
                            "specific_issues": Items("description"),
                            "lobbyists": Items("lobbyist", _LOBBYIST),
                        },
                        {
                            "federal_agencies": (
                                "federal_agencies_",
                                Layout("house? senate? other?", mixed=True),
                            )
                        },
                    ),
                )
            },
            {
                "conviction_disclosure?": ("", _CONVICTIONS),
                "updates": (
                    "updates_",
                    Layout(
                        "client_address client_city client_state client_zip client_zipext "
                        "client_country prin_client_city prin_client_state prin_client_zip "
                        "prin_client_zipext prin_client_country general_description "
                        "affiliated_url?",
                        {
                            "inactive_lobbyists": Items(
                                "inactive_lobbyist", Layout("first_name last_name suffix")
                            ),
                            "inactive_alis": Items("ali_code"),
                            "affiliated_orgs": Items("affiliated_org", _AFFILIATED_ORG),
                            "inactive_orgs": Items("inactive_org_name"),
                            "foreign_entities": Items("foreign_entity", _FOREIGN_ENTITY),
                            "inactive_foreign_entities": Items("inactive_foreign_entity"),
                        },
                    ),
                ),
            },
        ),
    ),
    "CONTRIBUTIONDISCLOSURE": (
        "contribution_reports",
        Layout(
            "filer_type organization_name lobbyist_prefix lobbyist_first_name lobbyist_middle_name "
            "lobbyist_last_name lobbyist_suffix lobbyist_id? address1? address2? city? state? zip? "
            "zipext? country? contact_prefix? contact_name? contact_phone? contact_email? "
            "senate_reg_id house_reg_id report_year report_type amendment comments signed_date "
            "certifiedcontent no_contributions",
            {
                "pacs": Items("pac", Layout("name")),
                "contributions": Items(
                    "contribution",
                    Layout("type contributor_name payee_name recipient_name amount date"),
                ),
            },
        ),
    ),
}
"""By the name of the file's outermost element. All but two of 255,091 files of 2002 to 2026 fit."""


@cache
def _snake(tag: str) -> str:
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", tag).lower()


def schema(layout: Layout) -> dict[str, pl.DataType]:
    """The columns of ``layout``'s row."""
    names: list[str] = [*[""] * layout.mixed, *layout.texts.split()]
    columns: dict[str, pl.DataType] = {name.rstrip("?"): pl.String() for name in names}
    for prefix, part in layout.parts.values():
        columns |= {f"{prefix}{c}".rstrip("_"): dtype for c, dtype in schema(part).items()}
    for name, items in layout.lists.items():
        columns[name] = pl.List(pl.Struct(schema(items.each)) if items.each else pl.String())
    return columns


def _read(node: ET.Element, layout: Layout, at: str, errors: list[str]) -> Row:
    """What ``node``, at the path ``at``, holds; the paths of its misnamed items are added."""
    found: dict[str, ET.Element] = {}
    for child in node:
        if found.setdefault(name := _snake(child.tag), child) is not child:
            raise ValueError(f"{at}{name}: there twice")
        if child.tail and not child.tail.isspace():
            raise ValueError(f"{at}{name}: a text after it, {child.tail.strip()[:40]!r}")

    def take(name: str) -> ET.Element | None:
        child: ET.Element | None = found.pop(name.rstrip("?"), None)
        if child is None and node.tag != "error" and not name.endswith("?"):
            raise ValueError(f"{at}{name}: not there")
        if child is not None and child.attrib:
            raise ValueError(f"{at}{name}: has attributes {child.attrib}")
        return child

    def text(child: ET.Element) -> str:
        return "" if not child.text or child.text.isspace() else child.text

    row: Row = {}
    if layout.mixed:
        row[""] = text(node)
    elif own := text(node):
        raise ValueError(f"{at}: a text beside elements, {own.strip()[:40]!r}")
    for name in layout.texts.split():
        if (child := take(name)) is not None:
            if len(child):
                raise ValueError(f"{at}{name}: elements where a text was known")
            row[name.rstrip("?")] = text(child)
    for name, (prefix, part) in layout.parts.items():
        if (child := take(name)) is not None:
            inner: Row = _read(child, part, f"{at}{prefix}", errors)
            row |= {f"{prefix}{column}".rstrip("_"): value for column, value in inner.items()}
    for name, items in layout.lists.items():
        if (child := take(name)) is None:
            continue
        if own := text(child):
            raise ValueError(f"{at}{name}: a text beside elements, {own.strip()[:40]!r}")
        texts, rows = list[str](), list[Row]()
        for n, item in enumerate(child, 1):
            here: str = f"{at}{name}[{n}]"
            alone: bool = items.each is not None and _snake(item.tag) in items.each.texts.split()
            if item.tag == "error" or alone:
                errors.append(here)
            elif _snake(item.tag) != items.tag:
                raise ValueError(f"{here}: a {item.tag}, not a {items.tag}")
            if item.attrib or (item.tail and not item.tail.isspace()):
                raise ValueError(f"{here}: has attributes or a text after it")
            if alone and not len(item):  # <name> where a <pac><name> belongs
                rows.append({_snake(item.tag): text(item)})
            elif items.each:
                rows.append(_read(item, items.each, f"{here}.", errors))
            elif len(item):
                raise ValueError(f"{here}: elements where a text was known")
            else:
                texts.append(text(item))
        row[name] = rows if items.each else texts
    if found:
        raise ValueError(f"{at}: elements not known, {', '.join(found)}")
    return row


def read(body: bytes) -> tuple[FormName, Row]:
    """The form of a filing's XML and its row, ``ET.ParseError`` where it is none.

    The parser takes the encoding from the byte order mark or the declaration, else UTF-8.
    ``error_elements`` holds the paths of the list items not under their proper name, as SQL reads
    them: ``alis[2].lobbyists[1]``.
    """
    root: ET.Element = ET.fromstring(body)
    if root.tag not in FORMS or root.attrib:
        raise ValueError(f"a {root.tag} with attributes {root.attrib}: not a form known")
    name, layout = FORMS[root.tag]
    errors: list[str] = []
    return name, _read(root, layout, "", errors) | {"error_elements": errors}
