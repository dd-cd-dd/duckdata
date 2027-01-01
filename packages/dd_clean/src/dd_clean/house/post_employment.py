"""``lake.data.house.post_employment``: who left the House, and until when they may not lobby it.

One table, ``notifications``, of the list last landed. The source has it twice, as text and as XML:
the rows are those of the text, and the XML must say the same. The columns:
``incubator/V82__data_house_post_employment.sql``; the rules:
``docs/knowledge-base/house/post_employment/clean_tables.md``.
"""

import re
from datetime import datetime
from typing import Final

import duckdb
import polars as pl

from dd_clean._lake import Table, landed
from dd_clean._polars import read, refuse, replace, snapshot
from dd_clean._post_employment import (
    NOTIFICATIONS,
    SUFFIX,
    KnownBy,
    Notification,
    Office,
    Person,
    PersonKind,
    house_office,
    name_key,
    stated,
)
from duckdata.registry import table

_SENT: Final = pl.Schema(
    {
        "row_no": pl.Int64(),
        "employee_name": pl.String(),
        "office_name": pl.String(),
        "termination_date": pl.String(),
        "lobbying_eligibility_date": pl.String(),
    }
)
TXT: Final[Table] = landed(table("raw", "house.post_employment", "notifications_txt"), _SENT)
XML: Final[Table] = landed(table("raw", "house.post_employment", "notifications_xml"), _SENT)
_MEMBERS: Final = frozenset({("BAKER,RICHARD", "LA-06"), ("Rodriquez,Ciro", "RODRIGUEZ, CIRO")})
"""Members whom no rule finds: Richard Baker sat for Louisiana's 6th until 2008-02-02, and Ciro
Rodriguez is misspelt. Another person at a district is staff, as Young at ``WA-04``."""


def person(name: str) -> Person:
    """The parts of ``LAST, JR.,FIRST "NICK" M.`` or ``LAST,FIRST, M``, without ``The Honorable``.

    The comma before the first name has no space after it. Two names are the other way round,
    ``FREDERICK R.,HILL``: a last name does not end in an initial. ``MiaB.`` lacks a space. A name
    without that comma is a last name whole.
    """
    parts = re.fullmatch(r"(.+?),(?=\S)(?:the honorable +)?(.+)", name.strip(), re.IGNORECASE)
    if parts is None:
        whole: str = re.sub(r"the honorable +", "", name.strip(), flags=re.IGNORECASE)
        return Person(None, None, whole, None, None)
    last, given = parts[1], " ".join(parts[2].split())
    if re.fullmatch(r"\S+ [A-Z]\.", last):
        last, given = given, last
    nickname = re.search(r' ?"([^"]+)"', given)
    if nickname:
        given = given.replace(nickname[0], "")
    suffix = SUFFIX.fullmatch(last)
    first, _, middle = given.partition(", ")
    if not middle:
        initials = re.fullmatch(
            r"(.*?[^ .].*?)((?: (?:[A-Z]|(?:[A-Z]\.+)+))+)",
            re.sub(r"(?<=[a-z])([A-Z]\.)$", r" \1", given),
        )
        first, middle = (initials[1], initials[2].strip()) if initials else (given, "")
    return Person(
        first,
        middle or None,
        suffix[1] if suffix else last,
        suffix[2] if suffix else None,
        nickname[1] if nickname else None,
    )


def _who(
    name: str, who: Person, office_name: str, office: Office
) -> tuple[PersonKind, KnownBy | None]:
    """A Member has the title since 2017, and before it an office of the same name.

    The same is the last name and first given name, or all the names in another order:
    ``RUSSELL PLATTS,TODD`` left ``PLATTS RUSSELL, TODD``.
    """
    if office.kind == "test":
        return "test", None
    if "the honorable" in name.lower():
        return "member", "title"
    of_who, of_office = (
        (name_key(last or ""), *map(name_key, (first or "").split()[:1]))
        for last, first in ((who.last, who.first), (office.member_last, office.member_first))
    )
    words, of_words = (
        sorted(map(name_key, text.replace(",", " ").split())) for text in (name, office_name)
    )
    if (name, office_name) in _MEMBERS or (
        office.member_last is not None
        and (of_who[: len(of_office)] == of_office or words == of_words)
    ):
        return "member", "own office"
    return "officer or employee", None


def build(con: duckdb.DuckDBPyConnection) -> dict[str, int]:
    """Replace ``notifications`` by the list last landed; its rows."""
    version: int = snapshot(con)
    text, markup = (
        read(con, raw, columns=raw.schema.names(), version=version).sort("row_no").collect()
        for raw in (TXT, XML)
    )
    target = NOTIFICATIONS["house"]
    if text.is_empty():
        raise ValueError(f"{TXT.name} is empty: just scrape --from-scratch house post_employment")
    spaced: pl.Expr = pl.col("employee_name").str.replace_all(" ", "")
    refuse(
        target.name,
        "text = xml",
        "the text and the XML are one list, row by row, but for spaces in a name.",
        pl.concat([text.with_columns(spaced), markup.with_columns(spaced)])
        .lazy()
        .group_by(pl.all())
        .agg(lists=pl.len())
        .filter(pl.col("lists") != 2),
    )
    listed: list[Notification] = []
    for row_no, name, office_name, left, free, effective, as_at, sourced in text.iter_rows():
        who, office = person(name), house_office(office_name)
        if who.first and (office.member_first, office.member_last) == (who.last, who.first):
            who = who._replace(first=who.last, last=who.first)  # DAN,BURTON left BURTON, DAN
        kind, known_by = _who(name, who, office_name, office)
        listed.append(
            Notification(
                name, who, kind, known_by, office_name, office, left, free,
                end_is_eligibility=True, filename="PostEmployment.txt", row_no=row_no,
                effective=effective, as_at=as_at, sourced=sourced,
            )
        )  # fmt: skip
    read_at: datetime = max(n.sourced for n in listed)
    return {
        target.name: replace(con, target, stated(con, "house", listed, read_at.date(), version))
    }
