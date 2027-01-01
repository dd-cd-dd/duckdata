"""The printed Biographical Directory of the United States Congress, 1774 to 2005, as rows.

Its text has no marks but the page's own: a biography begins on a line with the surname in capitals
and, within a few lines, says what office the person held. ``read_biographies`` cuts the book there
and takes the name, the relations, the birth, the death and each span of service out of the prose.
"""

import re
import unicodedata
from collections.abc import Mapping
from datetime import date
from itertools import pairwise
from typing import Final, NamedTuple

import polars as pl

from dd_clean._member_lists import STATES

_MONTHS: Final = (
    "January", "February", "March", "April", "May", "June", "July", "August", "September",
    "October", "November", "December",
)  # fmt: skip
_MONTH: Final = "(?:" + "|".join(f"{m}|{m[:3]}\\." for m in _MONTHS) + ")"
_DAY: Final = rf"{_MONTH} ?\d{{1,2}},? ?\d{{4}}"
_ACCENTS: Final[Mapping[str, str]] = {
    "´": "\u0301",  # noqa: RUF001
    "¨": "\u0308",
    "˜": "\u0303",  # noqa: RUF001
    "`": "\u0300",
    "˚": "\u030a",
}
_HEADING: Final = re.compile(
    r"^(?:(?:[A-Z][a-z]{1,2}|[dv][ae]n?|de la|d[ui]|la|Van [Dd]er|Van [Dd]en|Von|ST\.|St\.|[DO]’)"  # noqa: RUF001
    r" ?)*"
    r"[A-ZÀ-Þ][A-ZÀ-Þ'’\-]+(?:[ \-][A-Za-zÀ-Þ'’.\-]*[A-ZÀ-Þ'’]{2,}|-del [A-ZÀ-Þ]{2,}| Y(?= ))*"  # noqa: RUF001
    r"(?:,(?! \d| ?USA)|$| \(| (?=[A-Z][a-z]+, (?:Jr|Sr)\.))"
)
"""A surname in capitals, its particles as printed: ``de la GARZA``, ``McADOO``, ``VAN BUREN``."""
_OFFICE: Final = re.compile(
    r"(?:,|\)) ?((?:(?:an?|the|first) )*(?:Representative|Senator|Delegate|Resident Commissioner|"
    r"Territorial|[\w-]+ President|Vice President|President|Member|see)\b.*?)(?:;|\. |\(|$)"
)
_FURNITURE: Final = re.compile(
    r"^\d+ Biographical Directory|(?:Biographical Directory ?\d+|Biographies ?\d+)\s*$|"
    r"^(?:\[ ?\d+ ?\]|BIOGRAPHIES)\s*$"
)
_KIN: Final = re.compile(
    r"\b(?:son|daughter|father|mother|brother|sister|wife|husband|widow|cousin|nephew|niece|uncle|"
    r"aunt|grand\w+|great-\w+|step\w+|half[- ]\w+|descendant|related|relative|married)\b"
)
_UNITS: Final = (
    "First",
    "Second",
    "Third",
    "Fourth",
    "Fifth",
    "Sixth",
    "Seventh",
    "Eighth",
    "Ninth",
)
_TEENS: Final = (
    "Tenth", "Eleventh", "Twelfth", "Thirteenth", "Fourteenth", "Fifteenth", "Sixteenth",
    "Seventeenth", "Eighteenth", "Nineteenth",
)  # fmt: skip
_TENS: Final = ("Twent", "Thirt", "Fort", "Fift", "Sixt", "Sevent", "Eight", "Ninet")
_BELOW: Final[Mapping[str, int]] = {
    **{word: n for n, word in enumerate((*_UNITS, *_TEENS), 1)},
    **{f"{ten}ieth": 10 * n for n, ten in enumerate(_TENS, 2)},
    **{f"{t}y-{u}": 10 * n + m for n, t in enumerate(_TENS, 2) for m, u in enumerate(_UNITS, 1)},
}
ORDINALS: Final[Mapping[str, int]] = {
    **{word.lower(): n for word, n in _BELOW.items()},
    "one hundredth": 100,
    **{f"one hundred {word}".lower(): 100 + n for word, n in _BELOW.items() if n < 10},
}
"""The number of a Congress by its name in lower case, to the 109th."""
_ORDINAL: Final = "(?:" + "|".join(sorted(ORDINALS, key=len, reverse=True)) + ")"
_CONGRESSES: Final = re.compile(
    rf"\b{_ORDINAL}\b(?=(?:,? (?:and|to|through|the|succeeding|following|one|two|three|four|five|"
    rf"six|seven|eight|nine|ten|eleven|twelve|thirteen|\w+teen|next|{_ORDINAL})\b,?)* Congress)",
    re.IGNORECASE,
)
"""Each Congress a clause names: ``to the Ninety-fifth and to the two succeeding Congresses``."""
_SPAN: Final = re.compile(
    rf"\((?P<start>{_DAY})(?: ?[-–] ?|,? (?:to|until) )(?:to )?(?P<end>{_DAY}|[Pp]resent)\)|"  # noqa: RUF001
    rf"\((?P<misprint>{_MONTH} [^();]*\d{{4}} ?[-–][^();]*)\)|"  # noqa: RUF001
    rf"\bserv(?:ed|ing)(?: \w+ly)?(?: from)? (?P<since>{_MONTH} ?\d{{1,2}}(?:,? ?\d{{4}})?\b)"
    r"(?: \([^()]*\))?,? ?(?:to|until|till)\b(?P<until>[^;]*)|"
    r"\bserved (?:to|until|till)\b(?=[^;(]*\b(?:\d{4}|death)\b)"
    rf"(?P<only>[^;(]*+)(?!\({_MONTH})"
)
"""``(March 4, 1905-March 3, 1909)``, ``served from March 4, 1903, until his death in Chicago,
Ill., July 9, 1906``, ``serving from February 1 to March 3, 1841``, ``took his seat May 10, 1844,
and served until March 3, 1845``."""
_SEAT: Final = re.compile(
    rf"{_ORDINAL}(?:,? [\w-]+){{0,9}} Congress|(?:United|Untied) States? Senate|U\. ?S\. Senate|"
    r"(?:Continental|United States) Congress|to (?:the )?Congress\b|United States House|"
    r"(?<!of the )House of Representatives|(?-i:Resident Commissioner|[Dd]elegate)\b(?! at large)|"
    r"(?-i:to the Senate\b)|to fill the vacancy|succeeding Congress|the same Congress|"
    r"first Representative\b|(?:Senator|Member|Delegate)-elect\b",
    re.IGNORECASE,
)
"""What names a seat in Congress; a State's ``house of representatives`` has no capitals."""
_VERB: Final = re.compile(
    r"(?<!\bwho )(?<!\bwho was )(?<!\bhad been )(?<!\bhaving been )"
    r"(?<!\bduly )(?<!\bgeneral )(?<!\bnew )"
    r"\b(?:(?:re-?)?elected|(?:re)?appointed|(?:re)?nominated|commissioned|became|resigned|"
    r"presented credentials|contested|assigned|promoted|detailed|designated|election|appointment|"
    r"candidate for|called to|installed)\b"
)
_OTHER_OFFICE: Final = re.compile(
    r"\b(?:judge|justice|minister|envoy|postmaster|collector|treasurer|colonel|clerk|secretary|"
    r"mayor|consul|marshal|ambassador|director|superintendent|register|surveyor|comptroller|"
    r"auditor|librarian|general(?! election)|major|captain|professor|sheriff|agent|referee|"
    r"solicitor|attorney|chargé|trustee|regent|assessor|paymaster|receiver|inspector|examiner|"
    r"chancellor|(?<!by )(?<!by the )(?<!by acting )governor|(?<!by )president|speaker|"
    r"(?<!Resident )commissioner|(?:State|Territorial) (?:senate|house)|state senator|legislature|"
    r"board|council|commission|commissioners|judgeship|army|navy|regiment|volunteers)\b",
    re.IGNORECASE,
)
"""An office that is no seat in Congress, though its clause may name the Congress left for it."""
_AGAIN: Final = re.compile(
    r"re-?\w+|resigned|took (?:his|her|the) (?:seat|oath)|"
    r"(?:elected|appointed|election|appointment)\s*"
    rf"(?:$|,|\d|(?:on|in|at|by|for|and|of|{_MONTH}|"
    r"to (?:fill|complete|(?:the|a) (?:full|same|unexpired|remainder))|"
    r"as an? [A-Z]\w+,?(?: [A-Z]\w+)?(?: (?:to that position|(?:in|on|by|and|to fill)\b)|$))\b)"
)
"""A verb that leaves it to the clauses before to say to what."""
_BY: Final = re.compile(
    r"\bby (?:her |his |the |then |acting |husband,? )*(?:Governor|President|legislature)\b|"
    r"\bas the Governor\b|\bout his term as Governor\b"
)
"""Who appointed, whose office is not the one served in."""
_SAT: Final = "(?:seat|seated|oath|sworn|qualified|appointed|beginning|commencing|attended)"
"""What a day stands beside that is the first of a service."""
_ASIDE: Final = (
    r"\bNational Commission\b|"
    r"^(?!.*\b(?:elected|appointed|credentials)\b).*\b(?:[Cc]hair(?:man|woman)?,|"
    r"[Pp]resident pro tempore|[Ll]eader|[Ww]hip|Speaker|Governor|Secretary|emeritus)"
)
"""What dates in brackets are of when not of a seat."""
_NO_PARTY: Final = (
    r"(?:Delegate|Resident|Commissioner|Representative|Senator|Member|Associate|State|United|"
    r"Territorial|Judge|Justice|Presidential|Governor|President|National|Law|Chief|General|Major|Infantry|"
    r"Marine|Volunteer|Jefferson County|B-29|PT)\b"
)
_NAMED: Final = (
    rf"(?P<party>(?!{_NO_PARTY})[A-Z][\w’-]+(?: (?!{_NO_PARTY}|Party\b|\w+’s\b)[A-Z][\w’-]+)*)"  # noqa: RUF001
)
_ELECTED: Final = re.compile(
    r"\b(?:(?:re-?)?elected|appointed|seated|served|serving|election|continued|credentials)\b[^;]*?"
    rf"\b(?:as an?|(?:as the |as a )?candidate of the) {_NAMED}"
)
_CHANGED: Final = re.compile(
    r"\b(?:changed|switched|became|resumed)\b(?: [\w’-]+){0,3}?"  # noqa: RUF001
    r"(?: from (?:an? |the )?[A-Z][\w-]+(?: [A-Z][\w-]+)?)?(?: to| as)?(?: an?| the)? "
    r"(?P<party>(?:Democrat|Republican|Independent)(?:ic)?)\b(?P<when>[^;]*)"
)
"""A change of party, whose day stands behind it or, if not, before it in the clause."""


_SENATE: Final = re.compile(r"(?:States|U\.S\.) Senat(?:e|or)\b|(?:to|in) the Senate\b")
_HOUSE: Final = re.compile(r"(?<!tion in )Congress|House of Rep")


def congress_of(day: date) -> int:
    """The Congress of ``day``: one begins on March 4, and since 1935 on January 3, of odd years."""
    first: date = date(day.year, 1, 3) if day.year > 1934 else date(day.year, 3, 4)
    return (day.year - 1787) // 2 - (day.year % 2 == 1 and day < first)


def of_congress(prose: str, span: re.Match[str]) -> bool:
    """Whether the ``span`` of ``prose`` is of a seat in Congress, by what stands before it.

    What counts is what the last verb of election or appointment was to. ``reelected in 1904 and
    served from``, ``took his seat`` and the like name nothing: the verb before them does.
    """
    clauses: list[str] = re.split(r"; ?", _BY.sub("", prose[: span.start()]))[-9:]
    if _OTHER_OFFICE.search(re.sub(r"\b(?:when|having|by|resign|death|he\b).*", "", span[0])):
        return False
    for clause in reversed(clauses):
        starts: list[int] = [0, *(m.start() for m in _VERB.finditer(clause)), len(clause)]
        for start, end in reversed([*pairwise(starts)]):
            said: str = clause[start:end]
            seat, other = _SEAT.search(said), _OTHER_OFFICE.search(said)
            if seat and (not other or seat.start() < other.start()):
                return not span["only"] or not re.search(
                    r"\buntil (?:his|her) (?:resignation|death)\b", said
                )
            if other or (_VERB.match(said) and not _AGAIN.match(said)):
                return False
        if span["only"] and not _AGAIN.match(clause):
            return False  # without a first day it is of a seat only if its own clause says so
    return False


_PLACES: Final = (*STATES.values(), "Dakota", "Hawaiian", "Philippine")
_STATE: Final = re.compile(rf"\b({'|'.join(sorted(_PLACES, key=len, reverse=True))})\b")


class Books(NamedTuple):
    """What the book holds, a frame to a table."""

    biographies: pl.DataFrame
    services: pl.DataFrame
    parties: pl.DataFrame
    """The party a biography names, and the Congress it is first told for, in its order."""


def _day(text: str) -> date | None:
    """The day ``text`` is, or none: ``February 30`` is a misprint the book has, too."""
    if not re.fullmatch(_DAY, text):
        return None
    month, day, year = re.findall(r"[A-Za-z]{3}|\d+", re.sub(r"(?<=[a-z]{3})[a-z]+", "", text))
    try:
        return date(int(year), [m[:3] for m in _MONTHS].index(month) + 1, int(day))
    except ValueError:
        return None


def _days(span: re.Match[str], died: list[str]) -> tuple[date | None, date | None]:
    """The first and the last day of ``span``: a year printed once is of both, a death the last."""
    told: str = span["end"] or span["until"] or span["only"] or ""
    until: list[str] = re.findall(_DAY, told)
    if not until and re.search(r"\bdeath\b", told):
        until = died[:1]
    since: str = span["start"] or span["since"] or ""
    if span["only"]:
        clause: str = span.string[: span.start()].rpartition(";")[2]
        since = (re.findall(rf"\b{_SAT}\b[^;]*?({_DAY})", clause) or [""])[-1]
    if since and until and not re.search(r"\d{4}$", since):
        since += f", {until[0][-4:]}"
    start, end = (_day(x) for x in (since, *until[:1], "")[:2])
    return (None, None) if start and end and end < start else (start, end)  # a misprint of either


def _flowed(lines: list[str]) -> str:
    """Printed lines as running text: a hyphen with a space after it is the word's own."""
    text: str = re.sub(r"- \n", "-", re.sub(r"(?<=\w)-\n", "", "\n".join(lines)))
    return re.sub(r"\s+", " ", text).strip()


def _accented(page: str) -> str:
    """``page`` with each accent, which the PDF prints after its letter, on the letter."""
    page = re.sub(r"([A-Z])([´¨˜`˚]) (?=[A-Za-z,])", r"\1\2", page)  # noqa: RUF001
    page = re.sub(r"([a-df-z])([´¨˜`˚]) (?=[a-z])", r"\1\2", page)  # noqa: RUF001
    return unicodedata.normalize(
        "NFC",
        re.sub(
            r"([A-Za-zı])([´¨˜`˚])",  # noqa: RUF001
            lambda m: m[1].replace("ı", "i") + _ACCENTS[m[2]],  # noqa: RUF001
            page,
        ),
    )


def read_biographies(pages: Mapping[int, str]) -> Books:  # noqa: PLR0915 - one pass over one book
    """The biographies of the book's ``pages``, by page number, from the last one headed so on.

    ``ValueError`` where no page is headed ``BIOGRAPHIES``.
    """
    begins: list[int] = [
        n for n, page in pages.items() if re.match(r"\s*(?:\[ ?\d+ ?\]\s*)?BIOGRAPHIES\s", page)
    ]
    if not begins:
        raise ValueError("no page of the Biographical Directory is headed BIOGRAPHIES")
    lines: list[tuple[int, str]] = [
        (n, kept)
        for n in range(max(begins), max(pages) + 1)
        for line in _accented(pages[n]).split("\n")
        if (kept := _FURNITURE.sub("", line)).strip()
    ]
    starts: list[tuple[int, str, str]] = []
    """The line a biography begins at, its heading and the office it states."""
    for i, (_, line) in enumerate(lines):
        if not _HEADING.match(line) or (i and re.search(r"\b[Ss]ee $|\b[Ss]ee$", lines[i - 1][1])):
            continue
        text: str = _flowed([x for _, x in lines[i : i + 16]])
        blank: str = re.sub(
            r"\((?:[^()]|\([^()]*\))*\)", lambda m: "(" + "_" * (len(m[0]) - 2) + ")", text
        )
        office = _OFFICE.search(blank)
        bare: int = len(re.sub(r"\(_*\)", "", blank[: office.start()])) if office else 999
        if office and bare < 90 and ";" not in blank[: office.start()]:
            starts.append(
                (i, text[: office.start() + 1].strip(" ,"), text[office.start(1) : office.end(1)])
            )
    biographies: list[dict[str, str | int | date | list[str] | None]] = []
    services: list[dict[str, str | int | bool | date | None]] = []
    parties: list[dict[str, str | int]] = []
    ends: list[int] = [i for i, _, _ in starts[1:]] + [len(lines)]
    for no, ((first, heading, office), end) in enumerate(zip(starts, ends, strict=True), 1):
        text = _flowed([x for _, x in lines[first:end]])
        prose, _, bibliography = text.partition("Bibliography:")
        asides: list[str] = re.findall(r"\(((?:[^()]|\([^()]*\))*)\)", heading)
        name: str = re.sub(r"\s+", " ", re.sub(r"\((?:[^()]|\([^()]*\))*\)", "", heading))
        last, _, given = (
            name.partition(",")
            if "," in name.removesuffix(", Jr.")
            else re.sub(r" (?=[A-Z][a-z])", ",", name, count=1).partition(",")
        )
        elsewhere = re.search(r"^.{,120}?,? \(?[Ss]ee ([A-Z][^()]{,60}?)\.?\)?$", prose.strip())
        suffix = re.search(r",? *\b(Jr\.|Sr\.|II|III|IV)", given)
        born = re.search(r"; ?(?:was )?born\b ?([^;]*)", prose)
        deaths: list[str] = re.findall(
            r"\b(?:died|(?:his|her) death|was killed|was drowned|assassinated)\b ?([^;]*)", prose
        )
        born_days: list[str] = re.findall(_DAY, born[1]) if born else []
        died_days: list[str] = re.findall(_DAY, deaths[-1]) if deaths else []
        biographies.append(
            {
                "biography_no": no,
                "first_page_no": lines[first][0],
                "last_page_no": lines[end - 1][0],
                "name_as_printed": heading,
                "last_name": last.strip(),
                "first_names": re.sub(r",? *\b(Jr\.|Sr\.|II|III|IV)", "", given).strip(" ,")
                or None,
                "suffix": suffix[1] if suffix else None,
                "other_names": "; ".join(a for a in asides if not _KIN.search(a)) or None,
                "relatives": "; ".join(a for a in asides if _KIN.search(a)) or None,
                "offices": re.split(r"(?<=\w) (?=[A-Z]{3,}, )", office)[0].strip(" ,"),
                "see_also": elsewhere[1] if elsewhere else None,
                "states": list(dict.fromkeys(_STATE.findall(office))),
                "born_date": _day(born_days[0]) if born_days else None,
                "born": born[1].strip(" ,") if born else None,
                "died_date": _day(died_days[0]) if died_days else None,
                "died": deaths[-1].strip(" ,.") or None if deaths else None,
                "biography": prose.strip(),
                "bibliography": bibliography.strip() or None,
            }
        )
        seats: set[str] = {
            "senate" if seat == "Senator" else "house"
            for seat in re.findall("Representative|Senator|Delegate|Commissioner", office)
        }
        spans: list[re.Match[str]] = [
            found
            for found in _SPAN.finditer(prose)
            if (
                not re.search(_ASIDE, prose[prose.rfind(";", 0, found.start()) + 1 : found.start()])
                if found["start"] or found["misprint"]
                else of_congress(prose, found)
            )
        ]
        days_of: list[tuple[date | None, date | None]] = [_days(x, died_days) for x in spans]
        for said in sorted(
            (*_ELECTED.finditer(prose), *_CHANGED.finditer(prose)), key=lambda m: m.start("party")
        ):
            clause: str = prose[prose.rfind(";", 0, said.start()) + 1 : said.start()] + said[0]
            after: str = re.split(r";|\bas an? |\b(?:changed|switched)\b", prose[said.end() :])[0]
            moved: bool = "when" in said.groupdict() or said[0].startswith("continued")
            told: str = (said["when"] if "when" in said.groupdict() else said[0] + after) or ""
            named: list[int] = [ORDINALS[x.lower()] for x in _CONGRESSES.findall(told)]
            days: list[date] = [
                x for day in re.findall(_DAY, told) + re.findall(_DAY, clause)[::-1] * moved
                if (x := _day(day))
            ]  # fmt: skip
            years: list[str] = re.findall(r"\b\d{4}\b", told)
            nexts: list[date] = [
                day for x, (day, _) in zip(spans, days_of, strict=True)
                if day and x.start() > said.start()
            ]  # fmt: skip
            since: int | None = None
            if moved and days:
                since = congress_of(days[0])
            elif named:
                since = named[0]
            elif days and "appointed" in said[0]:
                since = congress_of(days[0])
            elif years:  # of an election, which is to the next Congress, or of a change
                since = congress_of(date(int(years[0]) + (not moved), 12, 31))
            elif nexts:
                since = congress_of(nexts[0])
            if since:
                party: str = re.sub("(?<=crat)ic$", "", said["party"])
                parties.append({"biography_no": no, "congress": since, "party": party})
        at: int = 0
        chamber: str | None = None
        for service_no, (span, (start_date, end_date)) in enumerate(
            zip(spans, days_of, strict=True), 1
        ):
            # "until his resignation, having been elected to the United States Senate; reelected"
            before: int = spans[service_no - 2].start() if service_no > 1 else 0
            heard: str = prose[before : span.start()]
            senate: int = max((x.start() for x in _SENATE.finditer(heard)), default=-1)
            house: int = max((x.start() for x in _HOUSE.finditer(heard)), default=-1)
            if start_date and start_date < date(1789, 3, 4):
                chamber = "continental"
            elif len(seats) == 1:
                chamber = min(seats)
            elif max(senate, house) >= 0:  # else "reelected in 1970": to the same seat
                chamber = "senate" if senate > house else "house"
            clause = prose[at : span.start()].rpartition("; ")[2].strip(" ,")
            at = span.end()
            services.append(
                {
                    "biography_no": no,
                    "service_no": service_no,
                    "chamber": chamber,
                    "start_date": start_date,
                    "end_date": end_date,
                    "is_open": (span["end"] or span["misprint"] or "").lower().endswith("present"),
                    "dates_as_printed": span[0].strip("()"),
                    "passage": clause,
                }
            )
    return Books(
        pl.DataFrame(
            biographies,
            {
                "biography_no": pl.Int32(),
                "first_page_no": pl.Int32(),
                "last_page_no": pl.Int32(),
                "name_as_printed": pl.String(),
                "last_name": pl.String(),
                "first_names": pl.String(),
                "suffix": pl.String(),
                "other_names": pl.String(),
                "relatives": pl.String(),
                "offices": pl.String(),
                "see_also": pl.String(),
                "states": pl.List(pl.String()),
                "born_date": pl.Date(),
                "born": pl.String(),
                "died_date": pl.Date(),
                "died": pl.String(),
                "biography": pl.String(),
                "bibliography": pl.String(),
            },
        ),
        pl.DataFrame(
            services,
            {
                "biography_no": pl.Int32(),
                "service_no": pl.Int32(),
                "chamber": pl.String(),
                "start_date": pl.Date(),
                "end_date": pl.Date(),
                "is_open": pl.Boolean(),
                "dates_as_printed": pl.String(),
                "passage": pl.String(),
            },
        ),
        pl.DataFrame(
            parties,
            {"biography_no": pl.Int32(), "congress": pl.Int32(), "party": pl.String()},
        ).with_row_index("said_no", 1),
    )
