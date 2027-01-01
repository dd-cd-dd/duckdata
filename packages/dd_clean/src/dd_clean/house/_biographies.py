"""The printed Biographical Directory of the United States Congress, 1774 to 2005, as rows.

Its text has no marks but the page's own: a biography begins on a line with the surname in capitals
and, within a few lines, says what office the person held. ``read_biographies`` cuts the book there
and takes the name, the relations, the birth, the death and each span of service out of the prose.
"""

import re
import unicodedata
from collections.abc import Mapping
from datetime import date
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
_SPAN: Final = re.compile(
    rf"\((?P<start>{_DAY})(?: ?[-–] ?|,? (?:to|until) )(?:to )?(?P<end>{_DAY}|[Pp]resent)\)|"  # noqa: RUF001
    rf"\((?P<misprint>{_MONTH} [^();]*\d{{4}} ?[-–][^();]*)\)|"  # noqa: RUF001
    rf"\bserved from (?P<since>{_DAY}),? ?(?:to|until|till)\b(?P<until>[^;]*)"
)
"""``(March 4, 1905-March 3, 1909)``, or ``served from March 4, 1903, until his death in Chicago,
Ill., July 9, 1906``."""
_OTHER_OFFICE: Final = re.compile(
    r"^(?!.*to the .*(?:Congress|States Senate)).*"
    r"(?:President|(?<!by the )[Gg]overnor(?! until)|Secretary|[Mm]ayor|"
    r"Attorney General|Ambassador)"
)
"""What a clause has whose ``served from`` is of another office than a seat in Congress."""
_PARTY: Final = re.compile(
    r"(?:elected|appointed|seated|served|election|changed)\b[^;]*?\bas an? "
    r"([A-Z][\w-]+(?: (?:[A-Z][\w-]+|and))*)"
)
_PLACES: Final = (*STATES.values(), "Dakota", "Hawaiian", "Philippine")
_STATE: Final = re.compile(rf"\b({'|'.join(sorted(_PLACES, key=len, reverse=True))})\b")


class Books(NamedTuple):
    """What the book holds, a frame to a table."""

    biographies: pl.DataFrame
    services: pl.DataFrame


def _day(text: str) -> date | None:
    """The day ``text`` names, or none: ``February 30`` is a misprint the book has, too."""
    month, day, year = re.findall(r"[A-Za-z]{3}|\d+", re.sub(r"(?<=[a-z]{3})[a-z]+", "", text))
    try:
        return date(int(year), [m[:3] for m in _MONTHS].index(month) + 1, int(day))
    except ValueError:
        return None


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
    services: list[dict[str, str | int | date | None]] = []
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
                "offices": office.strip(" ,"),
                "states": list(dict.fromkeys(_STATE.findall(office))),
                "born_date": _day(born_days[0]) if born_days else None,
                "born": born[1].strip(" ,") if born else None,
                "died_date": _day(died_days[0]) if died_days else None,
                "died": deaths[-1].strip(" ,.") or None if deaths else None,
                "biography": prose.strip(),
                "bibliography": bibliography.strip() or None,
            }
        )
        at: int = 0
        party: str | None = None
        chamber: str | None = None
        seats: set[str] = {
            "senate" if seat == "Senator" else "house"
            for seat in re.findall("Representative|Senator|Delegate|Commissioner", office)
        }
        spans: list[re.Match[str]] = [
            found
            for found in _SPAN.finditer(prose)
            if (
                not found["since"]
                and not re.search(r"National Commission\b[^;(]*\(?$", prose[: found.start()])
            )
            or (
                found["since"]
                and (
                    re.search(
                        r"Congress|States Senate",
                        prose[max(0, found.start() - 400) : found.start()],
                    )
                    # "reelected in 1864 and served from": to what, the clause before it says
                    and not _OTHER_OFFICE.search(
                        re.split(r"; (?!reelected in)", prose[: found.start()])[-1].split(
                            "but was elected "
                        )[-1]
                    )
                )
            )
        ]
        for service_no, span in enumerate(spans, 1):
            before: str = prose[at : span.start()]
            at = span.end()
            if parties := _PARTY.findall(before):
                party = re.sub(
                    r" (?:Delegate|Member-elect|Party|Territorial|and)\b.*", "", parties[-1]
                )
            senate: int = before.rfind("Senate")
            house: int = max(before.rfind("Congress"), before.rfind("House of Rep"))
            start: str = span["start"] or span["since"] or ""
            until: list[str] = re.findall(_DAY, span["end"] or span["until"] or "")
            if not until and re.search(r"\bdeath\b", span["until"] or "") and died_days:
                until = died_days[:1]
            days: list[date | None] = [_day(d) for d in (start, *until[:1]) if d]
            if len(days) == 2 and days[0] and days[1] and days[1] < days[0]:
                days = []  # a misprint of either
            if len(seats) == 1:
                chamber = min(seats)
            elif max(senate, house) >= 0:  # else "reelected in 1970": to the same seat
                chamber = "senate" if senate > house else "house"
            services.append(
                {
                    "biography_no": no,
                    "service_no": service_no,
                    "chamber": chamber,
                    "elected_as": party,
                    "start_date": days[0] if start and days else None,
                    "end_date": days[-1] if until and days else None,
                    "dates_as_printed": span[0].strip("()"),
                    "passage": before.rpartition("; ")[2].strip(" ,"),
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
                "elected_as": pl.String(),
                "start_date": pl.Date(),
                "end_date": pl.Date(),
                "dates_as_printed": pl.String(),
                "passage": pl.String(),
            },
        ),
    )
