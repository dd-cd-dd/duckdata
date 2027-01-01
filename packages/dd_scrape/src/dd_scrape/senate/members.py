"""Senators by Bioguide ID and the committees they sit on, into ``lake.raw.senate.members``.

Two parts, each a task: ``lists``, every XML list of the Senate's as it stands, landed in one
transaction as one snapshot, and ``documents``, its historical lists, PDFs and pages kept as served.
See ``docs/sourcing/senate/MEM_member_lists.md``.
"""

import re
import shutil
from collections.abc import Iterable
from datetime import date, datetime
from pathlib import Path
from typing import Final, Literal, get_args
from xml.etree import ElementTree as ET
from zoneinfo import ZoneInfo

import polars as pl
from loguru import logger

from dd_scrape._documents import land_documents
from dd_scrape._member_lists import (
    SESSION,
    Listed,
    Page,
    changed,
    documents,
    fetch,
    flat,
    frame,
    land,
    modified,
    row,
)
from dd_scrape._run import Dataset, Landed, Mode, Run, Subset, Task, landed
from duckdata.registry import table

type Part = Literal["lists", "documents"]
"""What a task lands, and its subset token."""

PARTS: Final[tuple[Part, ...]] = get_args(Part.__value__)
SENATE: Final = "https://www.senate.gov"
CONTACTS: Final = f"{SENATE}/general/contact_information/senators_cfm.xml"
LIS: Final = f"{SENATE}/legislative/LIS_MEMBER/cvc_member_data.xml"
MEMBERSHIPS: Final = "general/committee_membership/committee_memberships_"
HISTORY: Final = (
    "artandhistory/history/resources/pdf/chronlist.pdf",
    "general/resources/pdf/senators_phone_list.pdf",
    "senators/AppointedSenators.htm",
    "senators/SenatorsDiedinOffice.htm",
    "senators/SenatorsWhoChangedPartiesDuringSenateService.htm",
    "senators/Biographical/former_senators_alphabetical.htm",
    "senators/Biographical/necrology.htm",
)
"""The lists of Senators, past and present, that are files or pages: each path is its ID."""
STATES: Final = (
    "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "FL", "GA", "HI", "ID", "IL", "IN", "IA",
    "KS", "KY", "LA", "ME", "MD", "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH", "NJ",
    "NM", "NY", "NC", "ND", "OH", "OK", "OR", "PA", "RI", "SC", "SD", "TN", "TX", "UT", "VT",
    "VA", "WA", "WV", "WI", "WY",
)  # fmt: skip
"""Each has a page of every Senator it ever had, with class, terms and Bioguide ID."""

SENATOR: Final = {
    c: c
    for c in (
        *("member_full", "last_name", "first_name", "party", "state", "address", "phone", "email"),
        *("website", "class", "bioguide_id", "leadership_position"),
    )
}
SENATOR_LIS: Final = {
    "@lis_member_id": "lis_member_id",
    "bioguideId": "bioguide_id",
    "name/prefix": "prefix",
    "name/first": "first",
    "name/last": "last",
    "name/suffix": "suffix",
    "party": "party",
    "state": "state",
    "homeTown": "home_town",
    "stateRank": "state_rank",
    "office": "office",
    "leadership_position": "leadership_position",
}
SITS: Final = {"@code": "code", "@position": "position", "": "name"}
SEATED: Final = {
    "name/first": "first",
    "name/last": "last",
    "state": "state",
    "party": "party",
    "position": "position",
}


def snapshot(run: Run) -> dict[str, Page]:
    """The two lists of Senators and each committee's file, by address, as they stood together.

    The list of the Legislative Information System and the committees' files are written anew each
    morning, some minutes apart. So a ``ValueError`` unless those of the committees in the menu
    are of the list's own day in Washington, and, once all are read, if any file has changed
    meanwhile. Only files known to agree are kept for ``--resume``.
    """
    into, part = run.dir("senate.members") / "lists", run.dir("senate.members") / "lists.part"
    held: bool = into.exists()
    if not held:
        shutil.rmtree(part, ignore_errors=True)
    source: Path = into if held else part
    menu: str = fetch(f"{SENATE}/committees/membership.htm", source).body.decode()
    codes: list[str] = sorted(set(re.findall(rf"/{MEMBERSHIPS}([A-Z]{{4}})\.htm", menu)))
    if not codes:
        raise ValueError(f"{SENATE}/committees/membership.htm links no committee")
    pages: dict[str, Page] = {
        url: fetch(url, source)
        for url in (CONTACTS, LIS, *(f"{SENATE}/{MEMBERSHIPS}{code}.xml" for code in codes))
    }
    days: dict[str, date] = {
        url: page.as_at.astimezone(ZoneInfo("America/New_York")).date()
        for url, page in pages.items()
        if url != CONTACTS
    }
    if late := sorted(url for url, day in days.items() if day != days[LIS]):
        raise ValueError(
            f"{len(late)} committees' files are not of {days[LIS]}, as {LIS} is: {late[0]} is of "
            f"{days[late[0]]}. Scrape again after 05:20 in Washington"
        )
    named: set[str] = set(re.findall(r'code="([A-Z]{4})00"', pages[LIS].body.decode()))
    for code in sorted(named.difference(codes)):  # a committee that has ended has left the menu
        url: str = f"{SENATE}/{MEMBERSHIPS}{code}.xml"
        try:
            pages[url] = fetch(url, source)
        except ValueError as e:
            logger.warning(f"{code}: a Senator's committee without a file of its own: {e}")
    if not held:
        for url, page in pages.items():
            if (now := modified(url)) != page.as_at:
                raise ValueError(f"{url}: changed at {now} while the lists were read: scrape again")
        part.replace(into)
    return pages


def lists(run: Run, mode: Mode) -> list[Landed]:
    """The Senators, twice over, and the members of every committee, as one snapshot."""
    if landed(table("raw", "senate.members", "senators"), run):
        return []
    pages: dict[str, Page] = snapshot(run)
    page = pages[CONTACTS]
    root = ET.fromstring(page.body)
    updated: str = flat(root, skip=("member",))["last_updated"]
    senators = [
        row(flat(m), SENATOR, optional=("leadership_position",)) | {"last_updated": updated}
        for m in root.iterfind("member")
    ]
    frames: dict[str, pl.DataFrame] = {
        "senators": frame(
            senators,
            (*SENATOR.values(), "last_updated"),
            page,
            datetime.fromisoformat(updated).date(),
        )
    }

    page = pages[LIS]
    root = ET.fromstring(page.body)
    clock = flat(root, skip=("senator",))
    stamped: dict[str, str | None] = {
        "last_update_date": clock["lastUpdate/date"],
        "last_update_time": clock["lastUpdate/time"],
    }
    day: date = date.strptime(clock["lastUpdate/date"], "%A, %B %d, %Y")
    by_lis, sits = list[dict[str, str | None]](), list[dict[str, str | None]]()
    places: list[set[tuple[str, ...]]] = [set(), set()]
    for senator in root.iterfind("senator"):
        own = row(
            flat(senator, skip=("committees",)), SENATOR_LIS, optional=("leadership_position",)
        )
        by_lis.append(own | stamped)
        sits += [
            {k: own[k] for k in ("lis_member_id", "bioguide_id")}
            | row(flat(c), SITS, optional=("position",))
            for c in senator.iterfind("committees/committee")
        ]
        places[0] |= {
            (c.get("code", ""), str(own["last"]).strip(), str(own["state"]))
            for c in senator.iterfind("committees/committee")
        }
    frames["senators_lis"] = frame(by_lis, (*SENATOR_LIS.values(), *stamped), page, day)
    frames["senators_lis_committees"] = frame(
        sits, ("lis_member_id", "bioguide_id", *SITS.values()), page, day
    )

    committees, seated = list[pl.DataFrame](), list[pl.DataFrame]()
    for url, page in [*pages.items()][2:]:
        code: str = url[-8:-4]
        root = ET.fromstring(page.body)
        head = row(
            flat(root, skip=("committees/members", "committees/subcommittee")),
            {f"committees/{c}": c for c in ("committee_code", "committee_name", "majority_party")},
        )
        if head["committee_code"] != f"{code}00":
            raise ValueError(f"{code}: the file is of {head['committee_code']}")
        listed: list[dict[str, str | None]] = [
            head | {"subcommittee_code": None, "subcommittee_name": None}
        ]
        members: list[dict[str, str | None]] = [
            {"committee_code": head["committee_code"], "subcommittee_code": None}
            | row(flat(m), SEATED)
            for m in root.iterfind("committees/members/member")
        ]
        for sub in root.iterfind("committees/subcommittee"):
            called = row(
                flat(sub, skip=("members",)),
                {"committee_code": "subcommittee_code", "subcommittee_name": "subcommittee_name"},
            )
            listed.append(head | called)
            members += [
                {"committee_code": head["committee_code"]}
                | {"subcommittee_code": called["subcommittee_code"]}
                | row(flat(m), SEATED)
                for m in sub.iterfind("members/member")
            ]
        if not members:
            logger.warning(f"{code}: a committee without a member")
        places[1] |= {
            (f"{code}00", str(m["last"]).strip(), str(m["state"]))
            for m in members
            if not m["subcommittee_code"]
        }
        committees.append(frame(listed, listed[0], page, page.as_at.date()))
        seated.append(
            frame(
                members,
                ("committee_code", "subcommittee_code", *SEATED.values()),
                page,
                page.as_at.date(),
            )
        )
    for name, files in (("committees", committees), ("committee_members", seated)):
        frames[name] = pl.concat(files).with_columns(
            row_no=pl.int_range(1, pl.len() + 1, dtype=pl.Int64())
        )

    ids, others = ({str(s["bioguide_id"]) for s in found} for found in (senators, by_lis))
    if not 90 <= len(senators) <= 100 or not all(re.fullmatch(r"[A-Z]\d{6}", i) for i in ids):
        raise ValueError(f"{CONTACTS}: {len(senators)} Senators, {len(ids)} Bioguide IDs")
    if len(ids) != len(senators) or len(others) != len(by_lis) or not places[1]:
        raise ValueError(
            f"a Bioguide ID twice, {len(ids)} and {len(others)} distinct, or no place on a committee"
        )
    if ids ^ others:  # both are true to the source: the Senate updates them at different times
        logger.warning(f"in one list of Senators alone: {', '.join(sorted(ids ^ others))}")
    if apart := sorted(places[0] ^ places[1]):
        logger.warning(f"{len(apart)} places on a committee in one source alone: {apart}")
    if mode == "if-changed":
        clocks = ("last_updated", *stamped)
        frames = changed("senate.members", frames, ignore=clocks)
    return land(run, "senate.members", frames)


def files(run: Run, _: Mode) -> list[Landed]:
    """The Senate's historical lists, a page to a State among them, and GPO's committee booklets."""
    page = fetch(f"{SENATE}/committees/committee_assignments.htm", run.dir("senate.members"))
    booklets: list[str] = re.findall(r'(?i)href="([^"]+\.pdf)"', page.body.decode())
    if not booklets:
        raise ValueError(f"{SENATE}/committees/committee_assignments.htm links no PDF")
    paths = (*HISTORY, *(f"states/{state}/senators.htm" for state in STATES))
    listed = {path: Listed(f"{SENATE}/{path}") for path in paths}
    for link in booklets:
        if link.startswith("/"):
            listed[link.strip("/")] = Listed(f"{SENATE}{link}")
        elif link.startswith("https://www.govinfo.gov/content/pkg/GPO-CPUB-"):
            listed[f"committee_assignments/{link.rpartition('/')[2]}"] = Listed(link)
        else:
            raise ValueError(f"a booklet of committee assignments elsewhere: {link}")
    return land_documents(
        run,
        "senate.members",
        documents(run, "senate.members", listed),
        SESSION,
        media_types=("application/pdf", "text/html"),
    )


def part_of(token: str) -> Part:
    """The part of that name, else a ``ValueError``."""
    for part in PARTS:
        if part == token:
            return part
    raise ValueError(f"{token!r} is no part")


def tasks(subset: tuple[str, ...]) -> Iterable[Task]:
    """A task for each part named, or for both."""
    scrapes = {"lists": lists, "documents": files}
    return [Task(p, scrapes[p]) for p in dict.fromkeys(map(part_of, subset)) or PARTS]


DATASET: Final = Dataset(
    "Senators by Bioguide ID, today's lists and committees as one snapshot, and the Senate's "
    "historical lists as files (about 220 requests, 6 min)",
    tasks,
    Subset(f"parts ({', '.join(PARTS)})", part_of),
    resumes=True,
)
