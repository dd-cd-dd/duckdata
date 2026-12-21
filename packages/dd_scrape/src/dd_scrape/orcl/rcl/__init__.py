"""The Register of Consultant Lobbyists into ``.cache/raw/orcl/rcl/<run>/``, then the lake.

Through ``_source``: up to ``WORKERS`` requests in flight, their starts at least ``GAP_S`` apart:

- the bulk files: the index page ``CLR_Annual_Returns_Downloads``, every CSV it links on
  ``orcl.file.force.com`` (quarterly returns and yearly register files, 2023 on) and the current
  register, at the top of the run directory. The 2015-2022 workbooks it links sit on
  ``registrarofconsultantlobbyists.org.uk``, which answers 403: counted, never requested;
- the Registrar's statements of accounts from GOV.UK, in ``accounts/`` (``_accounts``);
- the search directory's pages of lobbyists and clients, in ``search/`` (``_register``);
- every lobbyist profile and every client profile it links, in ``lobbyists/`` and ``clients/``,
  the later pages of their paged tables in ``postbacks/``, each lobbyist's earlier client lists,
  one postback a quarter, in ``quarters/`` and the ids that answer with the login page in
  ``withheld/``.

Once the run holds everything, ``_lake.land`` reads it whole into the 18 tables of
``incubator/V28__raw_orcl_rcl.sql`` and replaces them in one transaction. See
``docs/sourcing/orcl/RCL_register_of_consultant_lobbyists.md``.

``app`` is the ``dd-scrape orcl rcl`` cyclopts sub-app (``fetch``), which ``dd_scrape.orcl``
registers. It prints one line per bulk file, per part and per table landed on stdout; requests and
failures are loguru's, on stderr.
"""

import re
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Final

import duckdb
import polars as pl
from cyclopts import App
from loguru import logger

from dd_scrape._run import CACHE_ROOT, RUN_STAMP, RawFile, Run
from dd_scrape.orcl.rcl._accounts import accounts
from dd_scrape.orcl.rcl._lake import land, migrated
from dd_scrape.orcl.rcl._pages import LISTINGS, Download, Listing, downloads
from dd_scrape.orcl.rcl._register import profiles, search
from dd_scrape.orcl.rcl._source import (
    CURRENT,
    FILE_HOST,
    INDEX,
    SITE,
    Response,
    csv,
    each,
    hold,
    request,
)

__all__ = ["app", "fetch"]

app: Final = App(
    name="rcl",
    help="The Register of Consultant Lobbyists: its bulk CSVs (2023 on), current register, search "
    "directory, every lobbyist and client profile, and the Registrar's statements of accounts, "
    "into the cache and then lake.raw.orcl.rcl.",
)


def bulk(into: Path) -> None:
    """Hold the index page, the current register and every CSV the index links on ``FILE_HOST``.

    Each is one line on stdout. What a run that died among them left is deleted first, so the index
    and its CSVs are of one moment. An index that links no ``FILE_HOST`` file, or names
    ``FILE_HOST`` anywhere but in a link read, is a ``ValueError`` before anything is held: an
    error page served with a 200, or a layout this would read as fewer files.
    """
    for stale in into.glob("*.gz"):
        stale.unlink()
    index: Response = request(f"{SITE}/{INDEX}")
    found: list[Download] = downloads(index.body)
    todo: list[Download] = [
        Download("", "current register", f"{SITE}/{CURRENT}"),
        *(link for link in found if link.href.startswith(FILE_HOST)),
    ]
    if len(todo) == 1 or len(todo) - 1 != index.body.count(FILE_HOST.encode()):
        raise ValueError(
            f"{INDEX}: {len(todo) - 1} links to {FILE_HOST} of "
            f"{index.body.count(FILE_HOST.encode())} mentions: not the page this reads"
        )
    raw: RawFile = hold(into, INDEX, index)
    print(f"{raw.path.name:<55} {raw.path.stat().st_size:>10,} B  index page", flush=True)
    logger.info(
        f"{len(found)} file links, {len(todo) - 1} on {FILE_HOST}; the rest are on a host that "
        "answers 403, not requested"
    )
    for text, raw in each(todo, lambda link: (link.download, csv(link.href, into))):
        print(f"{raw.path.name:<55} {raw.path.stat().st_size:>10,} B  {text}", flush=True)


@app.command(name="fetch")
def fetch(*, resume: bool = False, cache: Path = CACHE_ROOT) -> None:
    """Download the register and the statements of accounts, then land them in lake.raw.orcl.rcl.

    The bulk files, the statements, the search and every profile and list, then every table
    replaced in one transaction.

    Up to 8 requests in flight, at most 10 started a second: about 25 minutes, estimated (5.3 hours
    one at a time). On 2026-12-21 the register took 13,577 requests, 562 MB gzipped, nearly all of
    it the 6,237 client profiles and the lobbyists' 6,716 earlier client list pages. The 2015-2022
    workbooks the index links are on a host that answers 403: counted, never requested. Every run
    asks for everything again: no page states when it last changed.

    The lake must be migrated through V28; that is checked before the first request. Once the run
    holds everything it is read whole (about 30 s) and its 18 tables written in one transaction:
    a file missing, unreadable or left over, a paged list that does not chain to its total or a
    key that repeats lands nothing. Each table is one line on stdout.

    A dropped connection, a body cut short, a timeout, a 408, a 429 or any 5xx is retried, up to
    4 attempts with back-off, every request held meanwhile and the starts twice as far apart from
    then on. Any other failure, Ctrl-C among them, stops the run with exit status 1 before another
    request starts; the requests in flight finish and the files already written stay. After a 403,
    or a 429 that outlasted its retries, do not rerun until the cause is known. A run that
    downloaded everything but did not land is landed by --resume, with no request.

    Parameters
    ----------
    resume
        Continue the latest run instead of starting one: what it holds is not asked for again. Its
        bulk files are kept only once all are held (the directory holds ``search/``); a run that
        died among them asks for them all again, so the index and its CSVs are of one moment.
    cache
        Where run directories go: the files land gzipped in CACHE/raw/orcl/rcl/TIMESTAMP/
        (TIMESTAMP is this run's start), each named after what it is and its as-at, the
        response's Last-Modified where sent, else its Date.
    """
    run: Run = Run(datetime.now(UTC).replace(microsecond=0), cache)
    if resume:  # the latest run, wherever it stopped: an older one would land stale and exit 0
        runs: Path = run.dir("orcl.rcl").parent
        if not (
            latest := max(
                (p.name for p in runs.glob("*") if re.fullmatch(r"[0-9]{8}T[0-9]{6}Z", p.name)),
                default="",
            )
        ):
            sys.exit(f"--resume: no run under {runs}")
        run = Run(datetime.strptime(latest, RUN_STAMP).replace(tzinfo=UTC), cache)
    into: Path = run.dir("orcl.rcl")
    logger.info(f"run directory {into}")
    try:
        migrated()
        into.mkdir(parents=True, exist_ok=resume)  # two new runs in one second must not share it
        if not (into / "search").exists():
            bulk(into)
            (into / "search").mkdir()  # the bulk files are complete: --resume keeps them
        print(f"{len(accounts(into)):>6} statements of accounts in {into / 'accounts'}", flush=True)
        ids: dict[Listing, list[str]] = dict(
            each(LISTINGS, lambda listing: (listing, search(listing, into)))
        )
        for listing in LISTINGS:
            asked, withheld = profiles(listing, ids[listing], into)
            print(
                f"{len(ids[listing]):>6} {listing}' profiles in {into / listing} ({asked:,} asked "
                f"now, {withheld:,} of them withheld)",
                flush=True,
            )
        logger.info(f"{sum(1 for _ in into.rglob('*.gz')):,} files in {into}: landing them")
        for name, rows in land(run).items():
            print(f"{'lake.raw.orcl.rcl.' + name:<50}{rows:>10,} rows", flush=True)
    except (
        OSError,
        ValueError,
        duckdb.Error,
        pl.exceptions.PolarsError,
        KeyboardInterrupt,
    ) as e:  # niquests' errors are OSErrors
        sys.exit(f"{e!r}\nnothing landed: continue {into} with --resume once the cause is known")
