"""The requests every part of the RCL fetch makes, and the one way a response is held in the cache.

``request`` sends one GET or POST through the calling thread's session, when ``PACE`` lets it
start, retried by ``RETRY``, and returns only a 200. ``each`` runs work on ``WORKERS`` threads, so
that many requests are in flight at once. ``hold`` writes a body gzipped to
``<dir>/<name>_<as-at>.gz``. ``csv`` is the pair for a bulk CSV, named by the response; ``take`` for
a page a rerun must not ask for twice: the body held under its name, else requested, checked, held.

The bulk files come from the index page ``CLR_Annual_Returns_Downloads``: every link on
``orcl.file.force.com`` (2023 on, CSVs) is fetched; the 2015-2022 workbooks sit on
``registrarofconsultantlobbyists.org.uk``, which answers 403, so they are counted, never requested.
See ``docs/sourcing/orcl/RCL_register_of_consultant_lobbyists.md``.
"""

import glob
import gzip
import re
import threading
import time
from collections.abc import Callable, Iterable, Iterator, Mapping
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Final, NamedTuple
from urllib.parse import unquote

import attrs
import niquests
from loguru import logger
from tenacity import (
    retry,
    retry_if_exception,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential_jitter,
)

from dd_scrape._run import RUN_STAMP, RawFile

SITE: Final = "https://orcl.my.site.com"
"""The Registrar's Salesforce site: index page, current register, search directory, profiles."""
INDEX: Final = "CLR_Annual_Returns_Downloads"
"""The index page's path on ``SITE``, and the name of its cached copy."""
CURRENT: Final = "bg_CurrentYearsRegister"
"""The current register's path on ``SITE``: a CSV generated on request."""
FILE_HOST: Final = "https://orcl.file.force.com/"
"""The host of the bulk CSVs: the only index links fetched."""
WORKERS: Final = 8
"""Threads ``each`` runs work on, each with its own session: at most this many requests in flight.
The source states no limit (``robots.txt`` allows all, no ``Crawl-delay``)."""
GAP_S: Final = 0.1
MAX_GAP_S: Final = 4.0
"""Seconds between two request starts, at least, across every thread, retries included: at most 10
a second, whatever the source's speed. ``PACE`` doubles the gap each time the source pushes back,
up to ``MAX_GAP_S``."""

_LINK: Final = re.compile(r'<a href="(?P<href>[^"]*)">(?P<text>[^<]*)</a>')
CSV_NAME: Final = re.compile(r"[A-Za-z0-9][A-Za-z0-9 ._-]*\.csv")
"""A ``Content-Disposition`` file name, percent-decoded, safe as a path component: ``Quarter One
2026.csv``, ``2025 yearly report.csv``, ``ORCL-CurrentRegister2026.csv``."""


class Link(NamedTuple):
    """One file link of the index page, as written there."""

    text: str
    """``Whole year download`` or ``Quarter One (January-March 2023)``: the page's own label."""
    href: str
    """The ``href`` verbatim (the page writes ``&`` bare, never ``&amp;``)."""


class Response(NamedTuple):
    """A 200 as ``request`` read it."""

    body: bytes
    as_at: datetime
    """``Last-Modified`` in UTC where sent (``orcl.my.site.com``: when the copy served was
    generated, up to 10 minutes before the request), else the response's ``Date``
    (``orcl.file.force.com`` sends neither ``Last-Modified`` nor ``ETag``)."""
    type: str
    """``Content-Type`` as sent, ``""`` where none is."""
    file: str
    """The ``Content-Disposition`` file name, percent-decoded, ``""`` where none is sent."""


def links(page: str) -> list[Link]:
    """Every file link of the index page, in page order: what is on ``FILE_HOST`` and what is not.

    A file link is one whose text is ``Whole year download`` or starts ``Quarter``. A page that does
    not end in ``</html>``, links no ``FILE_HOST`` file, or names ``FILE_HOST`` anywhere but in such
    a link is a ``ValueError``: cut short, an error page served with a 200, or a layout this would
    read as fewer files.
    """
    found: list[Link] = [
        Link(m["text"], m["href"])
        for m in _LINK.finditer(page)
        if m["text"] == "Whole year download" or m["text"].startswith("Quarter ")
    ]
    fetched: int = sum(link.href.startswith(FILE_HOST) for link in found)
    if not fetched or fetched != page.count(FILE_HOST) or not page.rstrip().endswith("</html>"):
        raise ValueError(
            f"{INDEX}: {fetched} file links on {FILE_HOST} of {page.count(FILE_HOST)} mentions, "
            f"ends {page[-40:]!r}: not the page this reads"
        )
    return found


class Sessions(threading.local):
    """One keep-alive session per thread for every host, with niquests' own User-Agent.

    Nothing names us. Its cookie jar carries the register's cookies from a page to its postbacks,
    which the thread that fetched the page sends. niquests' default of no retries is kept, as its
    first would be immediate and skip ``PACE``: ``RETRY`` repeats the whole ``request`` instead.
    """

    def __init__(self) -> None:
        self.session: niquests.Session = niquests.Session(
            headers={"Accept-Encoding": "identity"},
            timeout=90.0,
            hooks={"pre_request": [lambda req: logger.debug(f"{req.method} {req.url}")]},
        )


SESSIONS: Final = Sessions()


@attrs.define
class Pace:
    """When a request may start, shared by every thread: ``gap`` after the last one started.

    The source pushing back (any failure ``RETRY`` repeats, a 429 or 5xx among them) doubles
    ``gap``, up to ``MAX_GAP_S``, for the rest of the run, and holds every thread until the
    retry's back-off, or the ``Retry-After`` sent, is over. ``stop`` set, no request starts.
    """

    gap: float = GAP_S
    next: float = 0.0
    """``time.monotonic()`` when the next request may start."""
    lock: threading.Lock = attrs.field(factory=threading.Lock)
    stop: threading.Event = attrs.field(factory=threading.Event)

    def start(self, url: str) -> None:
        """Return when a request to ``url`` may start; a ``StoppedError`` once ``stop`` is set."""
        while True:
            with self.lock:
                now: float = time.monotonic()
                if self.next <= now and not self.stop.is_set():
                    self.next = now + self.gap
                    return
                at: float = self.next
            if self.stop.wait(max(at - now, 0.0)):
                raise StoppedError(f"{url}: not asked, the run stopped")

    def slow(self, pause: float, why: str) -> None:
        """Double ``gap`` and hold every request ``pause`` seconds from now, logging ``why``."""
        with self.lock:
            self.gap = min(2 * self.gap, MAX_GAP_S)
            self.next = max(self.next, time.monotonic() + pause)
            logger.warning(f"{why}; every request held {pause:.0f} s, then {self.gap:.1f} s apart")


PACE: Final = Pace()


class StoppedError(OSError):
    """A request not sent because the run stopped: another failed, or Ctrl-C."""


def each[T, R](items: Iterable[T], work: Callable[[T], R]) -> Iterator[R]:
    """``work`` on every item, ``WORKERS`` threads at once; each result as it is done.

    The first exception, Ctrl-C among them, sets ``PACE.stop``: no further request starts, the work
    not begun is dropped, what is in flight finishes or fails, and that first exception is raised,
    not the ``StoppedError`` of a request it kept from starting.
    """
    failed: list[BaseException] = []

    def guarded(item: T) -> R:
        try:
            return work(item)
        except StoppedError:
            raise
        except BaseException as e:
            failed.append(e)
            PACE.stop.set()
            raise

    with ThreadPoolExecutor(WORKERS) as pool:
        running: set[Future[R]] = {pool.submit(guarded, item) for item in items}
        try:
            while running:  # the timeout lets Ctrl-C in while every worker is busy
                done, running = wait(running, timeout=1, return_when=FIRST_COMPLETED)
                yield from (f.result() for f in done)
        except BaseException as e:
            PACE.stop.set()
            for f in running:
                f.cancel()
            if isinstance(e, StoppedError) and failed:
                raise failed[0] from None
            raise


class CutError(OSError):
    """A 200 typed ``text/html`` whose body does not end in ``</html>``: cut short.

    No ``Content-Length`` would say so: the register's pages come over HTTP/2 and 3 without one.
    """


_BACKOFF: Final = wait_exponential_jitter(multiplier=5, max=120)
RETRY: Final = retry(
    stop=stop_after_attempt(4),
    wait=lambda state: max(
        _BACKOFF(state),
        float(after)
        if isinstance(
            e := state.outcome and state.outcome.exception(), niquests.exceptions.HTTPError
        )
        and e.response is not None
        and (after := e.response.headers.get("Retry-After", "")).isdigit()
        else 0.0,
    ),
    sleep=lambda _: None,  # PACE.start waits instead, cut short when the run stops
    retry=retry_if_exception_type(
        (
            CutError,
            niquests.exceptions.ChunkedEncodingError,
            niquests.exceptions.ConnectionError,
            niquests.exceptions.Timeout,
        )
    )
    | retry_if_exception(
        lambda e: (
            isinstance(e, niquests.exceptions.HTTPError)
            and e.response is not None
            and e.response.status_code in (408, 429, *range(500, 600))
        )
    ),
    before_sleep=lambda state: PACE.slow(
        state.upcoming_sleep,
        f"attempt {state.attempt_number}: {state.outcome and state.outcome.exception()!r}",
    ),
    reraise=True,
)
"""Repeats a whole ``request`` whose connection or body broke, that timed out, or that met a 408, a
429 or any 5xx (Cloudflare, in front of the register, answers 520-530 for its origin): up to 4
attempts, about 5, 10 and 20 s apart or after the ``Retry-After`` sent, whichever is later, every
thread held meanwhile (``PACE.slow``). Any other status, 403 among them, is final, as is a fourth
failure: the run stops before another request starts. A body that trickles in is not bounded: the
90 s timeout is per read, and niquests' ``total`` does not cover the body (checked against a local
server)."""


class WithheldError(ValueError):
    """A redirect to the register's login page: the record asked for is not public."""

    def __init__(self, url: str, resp: Response) -> None:
        super().__init__(f"{url}: {resp.body.decode()}")
        self.resp: Response = resp
        """The redirect, its ``Location`` as the body."""


@RETRY
def request(url: str, form: Mapping[str, str] | None = None) -> Response:
    """GET ``url``, or POST ``form`` to it urlencoded: the body and headers of a 200.

    Never across a redirect: a redirect to ``CLR_Login_Page`` (a listed client whose profile is
    not public) is a ``WithheldError``. Any other status but 200 is an ``HTTPError`` or
    ``ValueError``. A body shorter than its ``Content-Length`` (niquests'
    ``ChunkedEncodingError``) and an HTML page that does not end in ``</html>`` (``CutError``) are
    repeated by ``RETRY``.
    """
    PACE.start(url)
    session: niquests.Session = SESSIONS.session
    resp: niquests.Response = (
        session.get(url, allow_redirects=False)
        if form is None
        else session.post(url, data=dict(form), allow_redirects=False)
    )
    match resp.headers.get("Last-Modified") or resp.headers.get("Date"):
        case None:
            raise ValueError(f"{url}: HTTP {resp.status_code}, neither Last-Modified nor Date")
        case stamp:
            as_at: datetime = parsedate_to_datetime(stamp).astimezone(UTC)
    location: str = resp.headers.get("Location") or ""
    if resp.status_code in (301, 302, 303) and location.startswith(f"{SITE}/CLR_Login_Page?"):
        raise WithheldError(url, Response(location.encode(), as_at, "", ""))
    if resp.status_code != 200:
        resp.raise_for_status()
        raise ValueError(f"{url}: HTTP {resp.status_code} {location}")
    body: bytes = resp.content or b""
    kind: str = resp.headers.get("Content-Type") or ""
    if kind.startswith("text/html") and not body.rstrip().endswith(b"</html>"):
        raise CutError(f"{url}: {len(body):,} B of HTML that does not end in </html>")
    named: re.Match[str] | None = re.search(
        r'filename="?([^";]+)"?', resp.headers.get("Content-Disposition") or ""
    )
    return Response(
        body,
        as_at,
        kind,
        unquote(named[1]) if named else "",
    )


def hold(into: Path, name: str, resp: Response) -> RawFile:
    """Write ``resp.body`` gzipped (level 1, mtime ``as_at``) to ``into/<name>_<as_at stamp>.gz``.

    Written as ``.part`` and linked to its name once whole, never over an existing file, so a file
    that exists is complete. ``name`` may hold one ``/``: the sub-directory is made.
    """
    dest: Path = into / f"{name}_{resp.as_at:{RUN_STAMP}}.gz"
    dest.parent.mkdir(exist_ok=True)
    part: Path = dest.with_name(f"{dest.name}.part")
    try:
        with part.open("xb") as raw, gzip.GzipFile("", "wb", 1, raw, resp.as_at.timestamp()) as gz:
            gz.write(resp.body)
        dest.hardlink_to(part)
    finally:
        part.unlink(missing_ok=True)
    return RawFile(dest, resp.as_at)


def csv(url: str, into: Path) -> RawFile:
    """GET the CSV at ``url`` and hold it under its ``Content-Disposition`` name, without ``.csv``.

    A response with no such name, a name that is not ``CSV_NAME``, or typed ``text/html`` (an
    error page) is a ``ValueError`` before anything is written.
    """
    resp: Response = request(url)
    if not CSV_NAME.fullmatch(resp.file) or resp.type.startswith("text/html"):
        raise ValueError(f"GET {url}: {resp.type}, file name {resp.file!r}: not a CSV")
    return hold(into, resp.file.removesuffix(".csv"), resp)


def take(
    url: str,
    into: Path,
    name: str,
    looks_right: Callable[[Response], bool],
) -> bytes:
    """The body held as ``into/<name>_*.gz``, else GET ``url``, check it and hold it.

    ``looks_right`` false (an error or login page served with a 200, a cut body) is a
    ``ValueError`` before anything is written.
    """
    if held := sorted(into.glob(f"{glob.escape(name)}_*.gz")):
        return gzip.decompress(held[-1].read_bytes())
    resp: Response = request(url)
    if not looks_right(resp):
        raise ValueError(f"GET {url}: {resp.type}, {len(resp.body):,} B: not the {name} expected")
    hold(into, name, resp)
    return resp.body
