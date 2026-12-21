"""The Electoral Commission's political finance search API: the files, the session, the download.

``search.electoralcommission.org.uk`` has no bulk file. Its search page builds its CSV export link
and its results table from undocumented ``/api/`` paths (``/Scripts/Application/pefsearch.js``),
which answer without a key while the page itself is behind a Cloudflare challenge. A register too
big for one export (the edge ends a request at 125 s with a 524) is split: donations by accepted
year, spending by reporting period. The JSON search carries what the CSVs lack (loan ``History``,
itemised accounts, registration officers and emblems, invoice IDs, ``PublishedDate``, the donations
with no accepted date), so every register is also crawled through it, 50 rows a page, in ``ECRef``
order: a unique key, so pages do not shift between requests. The party emblem images follow, named
by the registrations pages. See ``docs/sourcing/ukec/PEF_political_finance.md``.

Nothing here parses a CSV: the only JSON read is what names the next request (the spending
periods, a register's ``Total``, the emblem IDs). ``fetch`` schedules on the calling thread and
``WORKERS`` threads download, every attempt paced by ``PACE``, which the source's pushback slows.
Self-contained: its own session, pace and retry, nothing from another source.
"""

import gzip
import importlib.metadata
import math
import os
import time
from collections import deque
from collections.abc import Iterator
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from pathlib import Path
from threading import Event, Lock
from typing import Final, Literal, NamedTuple

import attrs
import niquests
import polars as pl
from loguru import logger

from dd_scrape._run import RUN_STAMP, RawFile

type Format = Literal["csv", "json", "image"]
type Register = Literal[
    "Assetsandliabilities", "Registrations", "Loans", "Accounts", "Donations", "Spending"
]
type Status = Literal["downloaded", "held"]

BASE: Final = "https://search.electoralcommission.org.uk"
FIRST_YEAR: Final = 2001
"""PPERA's donation rules start in February 2001; the first yearly file is open at its start, so a
mistyped earlier accepted date still lands in it."""
PAGE_ROWS: Final = 50
"""The JSON search returns at most 50 rows a page, whatever ``rows`` asks."""
WORKERS: Final = 4
"""Requests in flight at once. No limit is published or was met; past 4 the origin queues them.
Live, 2026-12-21, deep spending pages: 1 worker 2.9 pages/s at 0.33 s a page, 4 10.4/s at 0.37 s,
8 12.1/s at 0.62 s, 16 12.0/s at 1.24 s."""
ATTEMPTS: Final = 4
BACKOFF_S: Final = 5.0
"""A request the source pushes back on is sent ``ATTEMPTS`` times in all, ``BACKOFF_S`` doubling
before each retry (5, 10, 20 s) unless ``Retry-After`` says otherwise."""
PUSHBACK: Final = (408, 429, 500, 502, 503, 504)
"""Statuses retried. A 524 (the edge gave up on a slow export) is not: asking again costs the origin
another 125 s, so it fails the file, which needs a finer split."""
MIN_GAP_S: Final = 0.25
MAX_GAP_S: Final = 8.0
TIMEOUT_S: Final = 200.0
"""Longer than the edge's own 125 s cutoff, so a slow export ends in its 524, not ours."""
CHUNK_BYTES: Final = 1 << 20
CONTACT: Final = os.environ.get("DD_SCRAPE_CONTACT", "")
"""Appended to the User-Agent when set; no default address."""
USER_AGENT: Final = f"dd-scrape/{importlib.metadata.version('dd-scrape')}" + (
    f" ({CONTACT})" if CONTACT else ""
)
_STAMP_GLOB: Final = "[0-9]" * 8 + "T" + "[0-9]" * 6 + "Z"
"""``RUN_STAMP`` as a glob: ``csv_Registrations_*`` alone would match the descriptions file."""
_PERIODS: Final = pl.Schema({"ReportingPeriodId": pl.Int64})
_TOTAL: Final = pl.Schema({"Total": pl.Int64})
_EMBLEMS: Final = pl.Schema(
    {
        "Result": pl.List(
            pl.Struct({"PartyEmblems": pl.List(pl.Struct({"PartyEmblemId": pl.Int64}))})
        )
    }
)
REGISTERS: Final[tuple[Register, ...]] = (
    "Assetsandliabilities",
    "Registrations",
    "Loans",
    "Accounts",
    "Donations",
    "Spending",
)
"""Crawl order, smallest first: 1, 47, 24, 395, 1,916 and 2,764 pages (2026-12-21)."""
RESTARTS: Final = 3
"""How often one run crawls a register again from its first page when its ``Total`` moves."""


class SourceFile(NamedTuple):
    """One request and the name its body is cached under."""

    name: str
    """``<api path>_<split>``, as the source spells it: ``csv_Donations_accepted_2025``,
    ``search_Loans_000050``, ``Emblems_52``."""
    url: str
    format: Format


def static_files(year: int) -> list[SourceFile]:
    """Every file whose URL is known before a request: all but spending and undated donations.

    The registers that export whole in one request go first (the largest, accounts, about 35 s),
    then donations by accepted year from ``FIRST_YEAR`` to ``year``: the first is open at its
    start, the last at its end, so a mistyped accepted date outside them is still fetched.
    ``prePoll=true`` is not the default and without it 581 donations go missing.
    """
    polls: str = "prePoll=true&postPoll=true"
    by_name: str = "sort=RegulatedEntityName&order=asc"
    return [
        *(
            SourceFile(f"ReportingPeriods_{t}", f"{BASE}/api/ReportingPeriods/{t}", "json")
            for t in ("Donations", "Loans", "Accounts", "Spending")
        ),
        SourceFile(
            "csv_Assetsandliabilities", f"{BASE}/api/csv/Assetsandliabilities?{by_name}", "csv"
        ),
        SourceFile("csv_Registrations", f"{BASE}/api/csv/Registrations?{by_name}", "csv"),
        SourceFile(
            "csv_Registrations_descriptions",
            f"{BASE}/api/csv/Registrations?{by_name}&getDescriptions=true",
            "csv",
        ),
        SourceFile("csv_Loans", f"{BASE}/api/csv/Loans?{by_name}&{polls}", "csv"),
        SourceFile("csv_Accounts", f"{BASE}/api/csv/Accounts?{by_name}", "csv"),
        *(
            SourceFile(
                f"csv_Donations_accepted_{y}",
                f"{BASE}/api/csv/Donations?sort=AcceptedDate&order=asc&{polls}&date=Accepted"
                f"&from={'' if y == FIRST_YEAR else f'{y}-01-01'}"
                f"&to={'' if y == year else f'{y}-12-31'}",
                "csv",
            )
            for y in range(FIRST_YEAR, year + 1)
        ),
    ]


def search_page(register: Register, start: int) -> SourceFile:
    """The JSON search page of ``register`` from row ``start``, in ``ECRef`` order.

    ``prePoll`` and ``postPoll`` are sent to every register (only donations and loans use them):
    without ``prePoll=true`` 581 donations go missing.
    """
    return SourceFile(
        f"search_{register}_{start:06d}",
        f"{BASE}/api/search/{register}?start={start}&rows={PAGE_ROWS}&sort=ECRef&order=asc"
        "&prePoll=true&postPoll=true",
        "json",
    )


def emblem(emblem_id: int) -> SourceFile:
    """One registered party emblem by the ``PartyEmblemId`` of a registrations page.

    Any ``image/*``: by their bytes the 1,546 of 2026-12-21 were JPEG 629, GIF 492, PNG 420 and
    BMP 5. The type is not kept in the name: the bytes say it.
    """
    return SourceFile(
        f"Emblems_{emblem_id}", f"{BASE}/Api/Registrations/Emblems/{emblem_id}", "image"
    )


def spending(period: int) -> SourceFile:
    """One spending reporting period's CSV.

    ``period`` partitions spending; ``from`` and ``to`` are ignored for it.
    ``includeOutsideSection75`` is already true by default; it is sent so the rows flagged
    ``IsOutsideSection75`` stay in if the default changes.
    """
    return SourceFile(
        f"csv_Spending_period_{period}",
        f"{BASE}/api/csv/Spending?sort=DateIncurred&order=asc&period={period}"
        "&includeOutsideSection75=true",
        "csv",
    )


@attrs.define
class Pace:
    """When the next request may start, for every worker: the source's pushback slows them all.

    Starts are ``gap_s`` apart, 0 until the source pushes back (a status of ``PUSHBACK``, a reset or
    a stall). Each pushback holds every start until the failed request's back-off has passed and
    doubles ``gap_s`` (from ``MIN_GAP_S`` to at most ``MAX_GAP_S``); each 200 takes a tenth off it,
    to 0 below half ``MIN_GAP_S``, so one pushback spaces the next 7 starts. ``stop`` cuts every
    wait short once a run has failed.
    """

    gap_s: float = 0.0
    next_at: float = 0.0
    """``time.monotonic()`` before which no request starts."""
    lock: Lock = attrs.field(factory=Lock)
    stop: Event = attrs.field(factory=Event)

    def start(self) -> None:
        while (left := self.reserve()) > 0:  # several woken at once take the slots in turn
            if self.stop.wait(left):
                raise OSError("the run stopped")

    def reserve(self) -> float:
        """Take the next start if it is due, else how long until it is."""
        with self.lock:
            if (left := self.next_at - (now := time.monotonic())) <= 0:
                self.next_at = now + self.gap_s
            return left

    def pushed_back(self, wait_s: float) -> None:
        with self.lock:
            self.gap_s = min(max(self.gap_s * 2, MIN_GAP_S), MAX_GAP_S)
            self.next_at = max(self.next_at, time.monotonic() + wait_s)

    def answered(self) -> None:
        with self.lock:
            self.gap_s = 0.0 if self.gap_s * 0.9 < MIN_GAP_S / 2 else self.gap_s * 0.9


PACE: Final = Pace()
SESSION: Final = niquests.Session(
    headers={"User-Agent": USER_AGENT, "Accept-Encoding": "identity"},
    timeout=TIMEOUT_S,
    hooks={"pre_request": [lambda req: logger.info(f"{req.method} {req.url}")]},
)
"""One keep-alive session for every worker, with no retries of its own: ``download`` retries, so
that every attempt waits on ``PACE`` and every pushback reaches it."""


def download(file: SourceFile, run_dir: Path) -> RawFile:
    """GET ``file`` and gzip its body as sent into ``run_dir / <name>_<as_at>.gz``.

    Each attempt starts when ``PACE`` allows. A status of ``PUSHBACK``, a connection failure, a
    body broken mid-stream or one stalled ``TIMEOUT_S`` (niquests raises that as a
    ``ConnectionError``) is pushback: ``PACE`` slows every worker and the request is sent again
    after its back-off, ``ATTEMPTS`` times in all. Anything else but a 200 with the expected
    ``Content-Type`` (``text/csv``, ``application/json``, ``image/*``) raises at once: a challenge
    page or an error page never lands as data. The API sends no ``Last-Modified`` or ``ETag``, so
    ``as_at`` is the response's ``Date``. The body is streamed into ``.part`` beside the
    destination, checked against ``Content-Length`` when there is one, fsynced and renamed, so a
    file in the run directory is always whole, a power loss included. Gzip level 1, the header
    stamped with ``as_at``.
    """
    attempt: int = 0
    while True:
        attempt += 1
        PACE.start()
        wait_s: float = BACKOFF_S * 2 ** (attempt - 1)
        try:
            with SESSION.get(file.url, stream=True) as resp:
                if resp.status_code in PUSHBACK and attempt < ATTEMPTS:
                    after: str = resp.headers.get("Retry-After") or ""
                    PACE.pushed_back(wait_s := float(after) if after.isdigit() else wait_s)
                    logger.warning(
                        f"{file.name}: HTTP {resp.status_code}; every request held {wait_s:.0f} s"
                    )
                    continue
                if resp.status_code != 200:
                    raise ValueError(f"{file.name}: HTTP {resp.status_code} from {file.url}")
                kind: str = resp.headers.get("Content-Type") or ""
                date: str | None = resp.headers.get("Date")
                length: str | None = resp.headers.get("Content-Length")
                expected: str = {"csv": "text/csv", "json": "application/json", "image": "image/"}[
                    file.format
                ]
                if not kind.startswith(expected) or date is None:
                    raise ValueError(
                        f"{file.name}: Content-Type {kind!r}, Date {date!r}; want {expected}"
                    )
                as_at: datetime = parsedate_to_datetime(date).astimezone(UTC)
                dest: Path = run_dir / f"{file.name}_{as_at:{RUN_STAMP}}.gz"
                part: Path = dest.with_name(f"{dest.name}.part")
                try:
                    with part.open("wb") as raw:
                        with gzip.GzipFile("", "wb", 1, raw, mtime=int(as_at.timestamp())) as gz:
                            received: int = sum(gz.write(c) for c in resp.iter_content(CHUNK_BYTES))
                        raw.flush()
                        os.fsync(raw.fileno())
                except BaseException:
                    part.unlink(missing_ok=True)
                    raise
        except (
            niquests.exceptions.ConnectionError,
            niquests.exceptions.ChunkedEncodingError,
            niquests.exceptions.Timeout,
        ) as e:
            if attempt == ATTEMPTS:
                raise
            PACE.pushed_back(wait_s)
            logger.warning(f"{file.name}: {e!r}; every request held {wait_s:.0f} s")
            continue
        if length is not None and received != int(length):
            part.unlink()
            raise ValueError(f"{file.name}: body {received:,} B, Content-Length {length} B")
        part.rename(dest)
        PACE.answered()
        return RawFile(dest, as_at)


def read_json(path: Path, schema: pl.Schema) -> pl.DataFrame:
    """The held JSON file ``path`` under ``schema``, every column stated.

    A file that cannot be (cut short, not JSON, a column null or missing, no row at all) is
    deleted before the ``ValueError``, so ``--resume`` asks for it again rather than failing on
    it each time.
    """
    try:
        with gzip.open(path, "rb") as fh:  # read here: polars panics on a file's EOFError
            body: bytes = fh.read()
        frame: pl.DataFrame = pl.read_json(body, schema=schema)
        if frame.height and not any(frame.null_count().row(0)):
            return frame
        problem: str = f"no {', '.join(schema)}"
    except (OSError, EOFError, pl.exceptions.PolarsError) as e:
        problem = repr(e)
    path.unlink()
    raise ValueError(f"{path.name}: {problem}; deleted, so --resume asks for it again")


def ints(frame: pl.DataFrame, name: str) -> list[int]:
    """The distinct IDs of ``frame``'s one column, in order, nulls left out."""
    values: list[object] = frame.to_series().drop_nulls().unique(maintain_order=True).to_list()
    if len(out := [v for v in values if isinstance(v, int)]) != len(values):
        raise TypeError(f"{name}: non-integer IDs")
    return out


@attrs.define
class Crawl:
    """One ``fetch``'s bookkeeping: the register of each page, and what each file leads to.

    A register's first page sets its ``Total``; a later page that states another puts the register
    in ``moved``, and ``again`` starts its crawl over once its pages in flight are in.
    """

    run_dir: Path
    held: dict[str, Path]
    """The files already in ``run_dir`` by name: what is not asked for again."""
    page_of: dict[str, Register] = attrs.field(
        factory=lambda: {search_page(r, 0).name: r for r in REGISTERS}
    )
    totals: dict[Register, int] = attrs.field(factory=dict)
    landed: dict[Register, int] = attrs.field(factory=lambda: dict.fromkeys(REGISTERS, 0))
    restarts: dict[Register, int] = attrs.field(factory=lambda: dict.fromkeys(REGISTERS, 0))
    moved: dict[Register, str] = attrs.field(factory=dict)
    """The registers whose ``Total`` moved, and how: crawled again once none of their pages is in
    flight."""
    emblems: dict[str, list[int]] = attrs.field(factory=dict)
    """Each registrations page's ``PartyEmblemId``s."""

    def leads(self, file: SourceFile, path: Path) -> list[SourceFile]:
        """What the landed ``file`` names next, its register's ``Total`` checked."""
        if file.name == "ReportingPeriods_Spending":
            return [spending(p) for p in ints(read_json(path, _PERIODS), file.name)]
        if (register := self.page_of.get(file.name)) is None or register in self.moved:
            return []
        match read_json(path, _TOTAL)["Total"].to_list():
            case [int(total)]:
                pass
            case other:
                raise TypeError(f"{path.name}: Total {other!r}")
        if (first := self.totals.setdefault(register, total)) != total:
            self.moved[register] = f"{first:,} to {total:,} at {file.name}"
            return []
        if register == "Registrations":
            self.emblems[file.name] = ints(
                read_json(path, _EMBLEMS).select(
                    pl.col("Result")
                    .explode()
                    .struct.field("PartyEmblems")
                    .explode()
                    .struct.field("PartyEmblemId")
                ),
                path.name,
            )
        self.landed[register] += 1
        pages: list[SourceFile] = (
            [search_page(register, s) for s in range(PAGE_ROWS, total, PAGE_ROWS)]
            if file.name == search_page(register, 0).name
            else []
        )
        self.page_of.update((p.name, register) for p in pages)
        if register == "Registrations" and self.landed[register] == max(
            math.ceil(total / PAGE_ROWS), 1
        ):
            pages += [
                emblem(i)
                for i in dict.fromkeys(i for n in sorted(self.emblems) for i in self.emblems[n])
            ]
        return pages

    def again(self, register: Register) -> SourceFile:
        """Delete the moved ``register``'s pages: its first page, to crawl it again."""
        if self.restarts[register] == RESTARTS:
            raise ValueError(
                f"{register}: Total moved from {self.moved[register]} on each of "
                f"{RESTARTS + 1} crawls: run again with --resume once it settles"
            )
        self.restarts[register] += 1
        logger.warning(
            f"{register}: Total moved from {self.moved.pop(register)}; its pages deleted, "
            f"crawling it again ({self.restarts[register]} of {RESTARTS})"
        )
        for page in self.run_dir.glob(f"search_{register}_{'[0-9]' * 6}_{_STAMP_GLOB}.gz"):
            self.held.pop(page.name.rsplit("_", 1)[0], None)
            page.unlink()
        del self.totals[register]
        self.landed[register] = 0
        if register == "Registrations":
            self.emblems.clear()
        return search_page(register, 0)


def fetch(run_dir: Path, year: int) -> Iterator[tuple[SourceFile, Path, Status]]:
    """Get every file into ``run_dir``, ``WORKERS`` at a time, yielding each as it lands.

    A held file (``<name>_<stamp>.gz`` already in ``run_dir``: a resumed run) is not asked for
    again, and is read back where it names the next request; a ``.part`` a killed run left is
    deleted. Only this thread schedules: ``static_files(year)`` and the first page of each of
    ``REGISTERS`` first, then what each landed file leads to (``Crawl.leads``), at the back of the
    queue: from ``ReportingPeriods_Spending`` one CSV per spending period, from a register's first
    page its other pages up to the ``Total`` it states, and once every registrations page is in,
    one image per ``PartyEmblemId`` they name. A register's pages are queued together, so its
    crawl takes minutes. The first failure raises and stops the run: no further request starts,
    and the ones in flight finish and stay. A JSON file that cannot be read (cut short, not JSON,
    no ``Total``) is deleted before the ``ValueError``, so ``--resume`` asks for it again. A page
    whose ``Total`` differs from its register's first page (a publication mid-crawl: rows may then
    repeat or be missed, which ``_lake.land`` refuses) stops that register: once its pages in
    flight are in, they are deleted and it is crawled again from its first page, at most
    ``RESTARTS`` times. The directory is listed once, not once per file: a glob per file took 40 s
    over the 6,764 of a whole run.
    """
    for part in run_dir.glob("*.gz.part"):
        logger.warning(f"{part.name}: left half written by a killed run, deleted")
        part.unlink()
    held: dict[str, Path] = {}
    for path in run_dir.glob(f"*_{_STAMP_GLOB}.gz"):
        if (name := path.name.rsplit("_", 1)[0]) in held:
            raise ValueError(f"{name}: 2 copies in {run_dir}")
        held[name] = path
    crawl: Crawl = Crawl(run_dir, held)
    todo: deque[SourceFile] = deque([*static_files(year), *(search_page(r, 0) for r in REGISTERS)])
    running: dict[Future[RawFile], SourceFile] = {}
    PACE.stop.clear()
    pool: ThreadPoolExecutor = ThreadPoolExecutor(WORKERS)
    try:
        while todo or running or crawl.moved:
            while todo and len(running) < WORKERS:
                if crawl.page_of.get((file := todo.popleft()).name) in crawl.moved:
                    continue  # its register is crawled again from its first page
                if (path := held.get(file.name)) is None:
                    running[pool.submit(download, file, run_dir)] = file
                else:
                    yield file, path, "held"
                    todo.extend(crawl.leads(file, path))
            # the timeout lets Ctrl-C in while every worker waits
            for future in (
                wait(running, timeout=1, return_when=FIRST_COMPLETED)[0] if running else ()
            ):
                file = running.pop(future)
                yield file, (path := future.result().path), "downloaded"
                todo.extend(crawl.leads(file, path))
            in_flight: set[Register | None] = {crawl.page_of.get(f.name) for f in running.values()}
            todo.extend(crawl.again(r) for r in list(crawl.moved) if r not in in_flight)
    finally:
        PACE.stop.set()
        pool.shutdown(wait=False, cancel_futures=True)
