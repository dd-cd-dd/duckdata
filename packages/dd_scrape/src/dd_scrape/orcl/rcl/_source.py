"""The requests every part of the RCL fetch makes, and the one way a response is held in the cache.

``request`` sends one GET or POST through ``SESSION``, when ``PACE`` lets it start, retried by
``RETRY``, and returns only a 200. ``each`` runs work on ``WORKERS`` threads, so that many requests
are in flight at once. ``hold`` writes a body gzipped to ``<dir>/<name>_<as-at>.gz``. ``csv`` is
the pair for a bulk CSV, named by the response; ``take`` for a page a rerun must not ask for twice:
the body held under its name, else requested, checked, held. See
``docs/sourcing/orcl/RCL_register_of_consultant_lobbyists.md``.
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
"""Threads ``each`` runs work on: at most this many requests in flight, within ``SESSION``'s pool
of 10 connections a host. The source states no limit (``robots.txt`` allows all, no
``Crawl-delay``)."""
GAP_S: Final = 0.1
MAX_GAP_S: Final = 4.0
"""Seconds between two request starts, at least, across every thread, retries included: at most 10
a second, whatever the source's speed. ``PACE`` doubles the gap each time the source pushes back,
up to ``MAX_GAP_S``."""

CSV_NAME: Final = re.compile(r"[A-Za-z0-9][A-Za-z0-9 ._-]*\.csv")
"""A ``Content-Disposition`` file name, percent-decoded, safe as a path component: ``Quarter One
2026.csv``, ``2025 yearly report.csv``, ``ORCL-CurrentRegister2026.csv``."""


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


SESSION: Final = niquests.Session(
    headers={"Accept-Encoding": "identity"},
    timeout=90.0,
    hooks={"pre_request": [lambda req: logger.debug(f"{req.method} {req.url}")]},
)
"""One keep-alive session for every host and thread (a niquests session is thread-safe), with
niquests' own User-Agent: nothing names us. A postback needs no session of its own: the page's
state travels in its ``ViewState`` fields, and the register's cookies (a consent policy and a
``BrowserId``) are the same for every page. niquests' default of no retries is kept, as its first
would be immediate and skip ``PACE``: ``RETRY`` repeats the whole ``request`` instead."""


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
        """Return when a request to ``url`` may start; an ``OSError`` once ``stop`` is set."""
        while True:
            with self.lock:
                now: float = time.monotonic()
                if self.next <= now and not self.stop.is_set():
                    self.next = now + self.gap
                    return
                at: float = self.next
            if self.stop.wait(max(at - now, 0.0)):
                raise OSError(f"{url}: not asked, the run stopped")

    def slow(self, pause: float, why: str) -> None:
        """Double ``gap`` and hold every request ``pause`` seconds from now, logging ``why``."""
        with self.lock:
            self.gap = min(2 * self.gap, MAX_GAP_S)
            self.next = max(self.next, time.monotonic() + pause)
            logger.warning(f"{why}; every request held {pause:.0f} s, then {self.gap:.1f} s apart")


PACE: Final = Pace()


def each[T, R](items: Iterable[T], work: Callable[[T], R]) -> Iterator[R]:
    """``work`` on every item, ``WORKERS`` threads at once; each result as it is done.

    The first exception, Ctrl-C among them, sets ``PACE.stop`` and is raised: no further request
    starts, the work not begun is dropped and what is in flight ends at its next request.
    """
    with ThreadPoolExecutor(WORKERS) as pool:
        running: set[Future[R]] = {pool.submit(work, item) for item in items}
        try:
            while running:  # the timeout lets Ctrl-C in while every worker is busy
                done, running = wait(running, timeout=1, return_when=FIRST_COMPLETED)
                yield from (f.result() for f in done)
        except BaseException:
            PACE.stop.set()
            pool.shutdown(cancel_futures=True)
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
    resp: niquests.Response = (
        SESSION.get(url, allow_redirects=False)
        if form is None
        else SESSION.post(url, data=dict(form), allow_redirects=False)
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
    return Response(body, as_at, kind, unquote(named[1]) if named else "")


def hold(into: Path, name: str, resp: Response) -> RawFile:
    """Write ``resp.body`` gzipped (level 1) to ``into/<name>_<as_at stamp>.gz``.

    Written as ``.part`` and renamed once whole, so a file that exists is complete. ``name`` may
    hold one ``/``: the sub-directory is made.
    """
    dest: Path = into / f"{name}_{resp.as_at:{RUN_STAMP}}.gz"
    dest.parent.mkdir(exist_ok=True)
    part: Path = dest.with_name(f"{dest.name}.part")
    part.write_bytes(gzip.compress(resp.body, 1))
    part.replace(dest)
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
