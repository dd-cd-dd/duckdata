"""The register's search directory and every profile it links, held in the run directory.

Each table is paged (``Displaying 51-100 of 6400.``), and its next page is a postback: the page's
``ViewState`` fields and its ``Next`` link's id, POSTed to the page's URL.
"""

import gzip
import html
import re
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Final, NamedTuple

from loguru import logger

from dd_scrape.orcl.rcl import _pages
from dd_scrape.orcl.rcl._pages import LISTINGS, Listed, Listing
from dd_scrape.orcl.rcl._source import LOGIN, SITE, Response, hold, request

WORKERS: Final = 8
"""Profiles asked for at once: the only limit on the request rate, within ``SESSION``'s pool of 10
connections a host. The source states none."""
_COUNTER: Final = re.compile(
    r'id="(?P<form>[^"]+):(?P<name>\w+RecordCount(?:Top)?)" class="clrPageCount">'
    r"Displaying (?P<first>\d+)-(?P<last>\d+) of (?P<of>\d+)\."
)
_QUARTER: Final = re.compile(
    r'<a href="#" id="(?P<id>[^"]+)" name="[^"]+" onclick="A4J\.AJAX\.Submit\(\'(?P<form>[^\']+)\''
    rf",event,[^>]*>(?P<label>{_pages.QUARTER})</a>"
)
"""A link to one of a lobbyist's earlier client lists: ``April to June 2026``."""
_VIEW_STATE: Final = re.compile(
    rb'name="(com\.salesforce\.visualforce\.[A-Za-z]+)" value="([^"]*)"'
)


class Pager(NamedTuple):
    """One paged table, as its counter shows it: ``Displaying <first>-<last> of <of>``."""

    form: str
    """The Visualforce form holding the table: what a postback names."""
    name: str
    """The counter's element id after the form's: ``clientSearchRecordCountTop``."""
    first: int
    last: int
    of: int
    following: dict[str, str]
    """The postback that asks for the next page; empty on the last page."""


def postback(body: bytes, form: str, link: str) -> dict[str, str]:
    """The form a click on the link ``link`` of ``form`` posts back from the page ``body``."""
    state: dict[str, str] = {
        k.decode(): html.unescape(v.decode()) for k, v in _VIEW_STATE.findall(body)
    }
    return {"AJAXREQUEST": "_viewRoot", form: form, **state, link: link}


def pagers(body: bytes) -> list[Pager]:
    """Every paged table on a page or a postback's answer, in page order."""
    text: str = body.decode()
    found: list[Pager] = []
    for m in _COUNTER.finditer(text):
        form, first, last, of = m["form"], int(m["first"]), int(m["last"]), int(m["of"])
        following: dict[str, str] = {}
        if last < of:
            link: re.Match[str] | None = re.search(
                rf'<a href="#" id="({re.escape(form)}:\w+)" name="[^"]+" '
                rf"onclick=\"A4J\.AJAX\.Submit\('{re.escape(form)}',event,[^>]*>Next[^<]*</a>",
                text,
            )
            if link is None:
                raise ValueError(f"{m['name']}: {first}-{last} of {of} and no Next link")
            following = postback(body, form, link[1])
        found.append(Pager(form, m["name"], first, last, of, following))
    return found


def walk(url: str, pager: Pager) -> Iterator[Response]:
    """The pages after ``pager``'s, each checked to start where the one before it ended."""
    while pager.following:
        page: Response = request(url, pager.following)
        match [p for p in pagers(page.body) if p.form == pager.form]:
            case [then] if (then.first, then.of) == (pager.last + 1, pager.of):
                yield page
                pager = then
            case other:
                raise ValueError(f"{url}: after {pager.last} of {pager.of}, {other}")


def search(listing: Listing, into: Path) -> list[str]:
    """Every profile id of ``listing``, in list order, its pages held as ``search/<listing>_NNN``.

    Walked whole before any page is held.
    """
    bodies: list[bytes] = [
        gzip.decompress(p.read_bytes()) for p in sorted((into / "search").glob(f"{listing}_*.gz"))
    ]
    if not bodies:
        url: str = f"{SITE}/CLR_Search?tab={LISTINGS[listing].tab}"
        first: Response = request(url)
        [pager] = [p for p in pagers(first.body) if p.name == LISTINGS[listing].counter]
        pages: list[Response] = [first, *walk(url, pager)]
        for n, page in enumerate(pages, 1):
            hold(into, f"search/{listing}_{n:03}", page)
        bodies = [page.body for page in pages]
    drawn = [_pages.search(body, listing) for body in bodies]
    _pages.chained(f"search/{listing}_* (delete them to ask again)", [shown for shown, _ in drawn])
    return [row.id for _, rows in drawn for row in rows]


def profiles(listing: Listing, ids: list[str], into: Path) -> None:
    """Hold every profile in ``ids`` as ``<listing>/<id>``, ``WORKERS`` at a time.

    Before it, the later pages of the tables it cuts short, as ``postbacks/<id>_<table>_<page>``,
    and each earlier client list it links (a lobbyist's), as ``quarters/<id>_<quarter>_<page>``, so
    a profile held is a profile complete. A profile that is not public is held as
    ``withheld/<id>``, the address it redirects to.
    """
    listed: Listed = LISTINGS[listing]
    done: set[str] = {
        p.name.split("_")[0] for d in (listing, "withheld") for p in (into / d).glob("*.gz")
    }
    todo: dict[str, None] = dict.fromkeys(i for i in ids if i not in done)
    for d in ("postbacks", "quarters"):  # what a run that died left of a profile not held
        for stale in (into / d).glob("*"):
            if stale.name.split("_")[0] in todo:
                stale.unlink()

    def one(i: str) -> None:
        url: str = f"{SITE}/{listed.profile}{i}"
        page: Response = request(url)
        if page.body.startswith(LOGIN):
            hold(into, f"withheld/{i}", page)
            return
        if listed.title not in page.body:
            raise ValueError(f"{url}: {len(page.body):,} B: not one of the {listing}' profiles")
        for t, pager in enumerate(pagers(page.body)):
            for p, later in enumerate(walk(url, pager), 2):
                hold(into, f"postbacks/{i}_{t}_{p:03}", later)
        for q, link in enumerate(_QUARTER.finditer(page.body.decode()), 1):
            answer: Response = request(url, postback(page.body, link["form"], link["id"]))
            shown: list[Pager] = pagers(answer.body)
            if not shown and not re.search(
                rb"No clients listed|No records to display", answer.body
            ):
                raise ValueError(f"{url} {link['label']}: {len(answer.body):,} B: no client list")
            hold(into, f"quarters/{i}_{q:03}_001", answer)
            for pager in shown:
                for p, later in enumerate(walk(url, pager), 2):
                    hold(into, f"quarters/{i}_{q:03}_{p:03}", later)
        hold(into, f"{listing}/{i}", page)

    with ThreadPoolExecutor(WORKERS) as pool:
        # map drops what has not started once one fails; the buffer bounds what starts meanwhile
        for n, _ in enumerate(pool.map(one, todo, buffersize=8 * WORKERS), 1):
            if n % 100 == 0:
                logger.info(f"{listing}: {n:,} of {len(todo):,} profiles")
