"""The register itself on ``orcl.my.site.com``: the search directory and every profile it links.

``CLR_Search`` lists every lobbyist (``tab=1``, 317 counted on 2026-12-21, leavers marked
deactivated) and every client (``tab=2``, 6,400 counted), 50 a page, each with the Salesforce id of
its profile. A lobbyist profile (``CLR_Public_Profile?id=``) holds the registration details, its
officers and the latest quarter's clients; a client profile (``CLR_Client_Profile?Id=``) holds
every quarter's lobbyists, 2015 on. Ids cannot be counted out: an unknown one answers 200 with the
login page.

Every table is paged (``Displaying 1-50 of 997.``): later pages are Visualforce postbacks, the
page's ``ViewState`` fields, ``AJAXREQUEST=_viewRoot``, the table's form id and the id of its
``Next`` link, POSTed to the page's URL, which answer with that table's panel only. The search is
walked to its end; on a profile every table cut short is walked, its pages held in ``postbacks/``.
Each of a lobbyist's earlier client lists is one more postback from its profile, held in
``quarters/``: the client profiles alone miss clients the search does not link (116 of the 1,341
names on the lobbyists' July-September 2026 lists had no client profile of that name, 2026-12-21).

A profile and everything posted back from it is one chain of requests on one thread; the profiles
are fetched ``WORKERS`` ids at once (``each``).
"""

import gzip
import html
import itertools
import re
from pathlib import Path
from typing import Final, NamedTuple

from loguru import logger

from dd_scrape.orcl.rcl._pages import LISTINGS, Listed, Listing
from dd_scrape.orcl.rcl._source import SITE, Response, WithheldError, each, hold, request

SEARCH: Final = f"{SITE}/CLR_Search"
_COUNTER: Final = re.compile(
    r'id="(?P<form>[^"]+):(?P<name>\w+RecordCount(?:Top)?)" class="clrPageCount">'
    r"Displaying (?P<first>\d+)-(?P<last>\d+) of (?P<of>\d+)\."
)
_QUARTER: Final = re.compile(
    r'<a href="#" id="(?P<id>[^"]+)" name="[^"]+" onclick="A4J\.AJAX\.Submit\(\'(?P<form>[^\']+)\''
    r",event,[^>]*>(?P<label>(?:January|April|July|October) to [A-Z][a-z]+ \d{4})</a>"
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
    if not state:
        raise ValueError(f"{form}: a page with no ViewState to post back")
    return {"AJAXREQUEST": "_viewRoot", form: form, **state, link: link}


def pagers(body: bytes) -> list[Pager]:
    """Every paged table on a page or a postback's answer, in page order.

    A table cut short whose form has no ``Next`` link is a ``ValueError``.
    """
    text: str = body.decode()
    found: list[Pager] = []
    for m in _COUNTER.finditer(text):
        first, last, of = int(m["first"]), int(m["last"]), int(m["of"])
        link: re.Match[str] | None = re.search(
            rf'<a href="#" id="(?P<id>{re.escape(m["form"])}:\w+)" name="[^"]+" '
            rf"onclick=\"A4J\.AJAX\.Submit\('{re.escape(m['form'])}',event,[^>]*>Next[^<]*</a>",
            text,
        )
        if last < of and link is None:
            raise ValueError(f"{m['name']}: {first}-{last} of {of} and no Next link")
        following: dict[str, str] = (
            postback(body, m["form"], link["id"]) if last < of and link is not None else {}
        )
        found.append(Pager(m["form"], m["name"], first, last, of, following))
    return found


def walk(url: str, page: Response, form: str) -> list[Response]:
    """The pages after ``page`` of the table in ``form``, by postback, checked to chain to its end.

    A page that does not show the table, or does not start where the one before ended, is a
    ``ValueError``.
    """
    pages: list[Response] = [page]
    shown: list[Pager] = []
    while True:
        match [p for p in pagers(pages[-1].body) if p.form == form]:
            case [pager]:
                shown.append(pager)
            case other:
                raise ValueError(f"{url}: {len(other)} tables in {form} on page {len(pages)}")
        if not pager.following:
            break
        pages.append(request(url, pager.following))
        if len(pages) % 20 == 0:
            logger.info(f"{pager.name}: {pager.last:,} of {pager.of:,} shown")
    if (
        shown[0].first != 1
        or shown[-1].last != shown[-1].of
        or any(b.first != a.last + 1 or b.of != a.of for a, b in itertools.pairwise(shown))
    ):
        raise ValueError(f"{url} {form}: {[(p.first, p.last, p.of) for p in shown][:4]}...")
    return pages[1:]


def search(listing: Listing, into: Path) -> list[str]:
    """Every profile id of ``listing``, in list order, its pages held as ``search/<listing>_NNN``.

    Walked whole before any page is held, so a listing is held whole or not at all; a held one is
    read again instead. One that does not read whole is a ``ValueError``: delete
    ``search/<listing>_*`` and run again.
    """
    listed: Listed = LISTINGS[listing]
    held: list[Path] = sorted((into / "search").glob(f"{listing}_*.gz"))
    bodies: list[bytes] = [gzip.decompress(p.read_bytes()) for p in held]
    if not held:
        url: str = f"{SEARCH}?tab={listed.tab}"
        first: Response = request(url)
        form: str = next((p.form for p in pagers(first.body) if p.name == listed.counter), "")
        walked: list[Response] = [first, *walk(url, first, form)]
        for n, r in enumerate(walked, 1):
            hold(into, f"search/{listing}_{n:03}", r)
        bodies = [r.body for r in walked]
    shown: list[Pager] = [p for b in bodies for p in pagers(b) if p.name == listed.counter]
    if len(shown) != len(bodies) or shown[-1].last != shown[-1].of:
        raise ValueError(f"{listing}: {len(bodies)} pages held do not read whole: delete them")
    ids: list[str] = list(
        dict.fromkeys(
            i
            for b in bodies
            for i in re.findall(rf'href="/{re.escape(listed.profile)}(\w{{18}})"', b.decode())
        )
    )
    logger.info(f"{listing}: {len(bodies)} pages, {shown[-1].of:,} counted, {len(ids):,} linked")
    return ids


def profiles(listing: Listing, ids: list[str], into: Path) -> tuple[int, int]:
    """Hold every profile in ``ids`` as ``<listing>/<id>``: how many this call asked, and withheld.

    Per profile, one chain: the page; the later pages of every table it cuts short, held as
    ``postbacks/<id>_<table>_<NNN>`` (``table`` counts the page's paged tables from 0, ``NNN``
    from 002); then each earlier client list the page links (a lobbyist's: a client profile links
    none), one postback a quarter and the later pages of a list over 20 clients, held as
    ``quarters/<id>_<NNN>_<PPP>`` (``NNN`` the quarter's place among the page's links from 001,
    ``PPP`` the page from 001). The profile is held last, so a profile held is a profile complete
    and is not asked for again; what a run that died left of the others is deleted first. An id
    that redirects to the login page is held as ``withheld/<id>``, the ``Location`` its body. A
    page that is not ``listing``'s profile, or a quarter's answer with neither a client list, a
    nil statement (``No clients listed``) nor ``No records to display``, is a ``ValueError``.
    """
    listed: Listed = LISTINGS[listing]
    done: set[str] = {  # listed once: a glob per id is quadratic, 25 s over 6,237 clients
        p.name.split("_", 1)[0]
        for p in itertools.chain((into / listing).glob("*.gz"), (into / "withheld").glob("*.gz"))
    }
    todo: list[str] = [i for i in ids if i not in done]
    unheld: frozenset[str] = frozenset(todo)
    for stale in itertools.chain((into / "postbacks").glob("*"), (into / "quarters").glob("*")):
        if stale.name.split("_", 1)[0] in unheld:
            stale.unlink()

    def one(i: str) -> bool:
        url: str = f"{SITE}/{listed.profile}{i}"
        try:
            page: Response = request(url)
        except WithheldError as e:
            logger.warning(f"withheld: {e}")
            hold(into, f"withheld/{i}", e.resp)
            return True
        if listed.title not in page.body:
            raise ValueError(f"{url}: {page.type}, {len(page.body):,} B: not a {listing} profile")
        for t, pager in enumerate(pagers(page.body)):
            if pager.following:
                for p, r in enumerate(walk(url, page, pager.form), 2):
                    hold(into, f"postbacks/{i}_{t}_{p:03}", r)
        for q, link in enumerate(_QUARTER.finditer(page.body.decode()), 1):
            answer: Response = request(url, postback(page.body, link["form"], link["id"]))
            shown: list[Pager] = [p for p in pagers(answer.body) if p.name == "clientRecordCount"]
            if not shown and not re.search(
                rb"No clients listed|No records to display", answer.body
            ):
                raise ValueError(f"{url} {link['label']}: {len(answer.body):,} B: no client list")
            hold(into, f"quarters/{i}_{q:03}_001", answer)
            for pager in shown:
                if pager.following:
                    for p, r in enumerate(walk(url, answer, pager.form), 2):
                        hold(into, f"quarters/{i}_{q:03}_{p:03}", r)
        hold(into, f"{listing}/{i}", page)
        return False

    withheld: int = 0
    for n, was_withheld in enumerate(each(todo, one), 1):
        withheld += was_withheld
        if n % 100 == 0:
            logger.info(f"{listing}: {n:,} of {len(todo):,} profiles asked now")
    return len(todo), withheld
