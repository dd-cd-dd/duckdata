"""The Register of Consultant Lobbyists into ``.cache/raw/orcl/rcl/<run>/``, then the lake.

``app`` is the ``dd-scrape orcl rcl`` cyclopts sub-app (``fetch``), which ``dd_scrape.orcl``
registers. See ``docs/sourcing/orcl/RCL_register_of_consultant_lobbyists.md``.
"""

import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Final

import duckdb
import polars as pl
from loguru import logger

from dd_scrape._run import CACHE_ROOT, RUN_STAMP, Run
from dd_scrape.orcl.rcl._accounts import accounts
from dd_scrape.orcl.rcl._lake import land, migrated
from dd_scrape.orcl.rcl._pages import LISTINGS, downloads
from dd_scrape.orcl.rcl._register import profiles, search
from dd_scrape.orcl.rcl._source import (
    CSV_NAME,
    FILE_HOST,
    INDEX,
    SITE,
    Response,
    hold,
    request,
)
from duckify import App

__all__ = ["app"]

app: Final = App(
    name="rcl",
    help="The Register of Consultant Lobbyists: its bulk CSVs (2023 on), current register, search "
    "directory, every lobbyist and client profile, and the Registrar's statements of accounts, "
    "into the cache and then lake.raw.orcl.rcl.",
)


def bulk(into: Path) -> int:
    """Hold the index page, the current register and every CSV the index links: how many CSVs.

    What a run that died among them left is deleted first, so the index and its CSVs are of one
    moment. The index's other links, the 2015-2022 workbooks, are on a host that answers 403.
    """
    for stale in into.glob("*.gz"):
        stale.unlink()
    index: Response = request(f"{SITE}/{INDEX}")
    links: list[str] = [d.href for d in downloads(index.body) if d.href.startswith(FILE_HOST)]
    if not links or len(links) != index.body.count(FILE_HOST.encode()):
        raise ValueError(f"{INDEX}: {len(links)} links to {FILE_HOST}, not each mention of it")
    hold(into, INDEX, index)
    for url in (f"{SITE}/bg_CurrentYearsRegister", *links):
        resp: Response = request(url)
        name: str = resp.file.removesuffix(".csv")
        if not CSV_NAME.fullmatch(name):
            raise ValueError(f"{url}: file name {resp.file!r}: not a CSV this reads")
        hold(into, name, resp)
    return len(links) + 1


@app.command(name="fetch")
def fetch(*, resume: bool = False, cache: Path = CACHE_ROOT) -> None:
    """Download the register and the statements of accounts, then land them in lake.raw.orcl.rcl.

    Every run asks for everything again, 13,577 requests on 2026-12-21, 8 at a time: no page
    states when it last changed. Its 18 tables are then replaced in one transaction, or none
    is: a file missing, unreadable or left over, or a paged list that does not chain to its total,
    lands nothing. The lake must be migrated through V28, checked before the first request.

    A dropped connection, a body cut short, a timeout, a 408, a 429 or any 5xx is retried, up to
    4 attempts with back-off. Any other failure, Ctrl-C among them, stops the run with exit status
    1; the profiles already begun finish first. After a 403, or a 429 that outlasted its retries,
    do not rerun until the cause is known.

    Parameters
    ----------
    resume
        Continue the latest run instead of starting one: what it holds is not asked for again,
        and a run that holds everything is landed with no request. Its bulk files are kept only
        once all are held (the directory holds ``search/``).
    cache
        Where run directories go: the files land gzipped in CACHE/raw/orcl/rcl/TIMESTAMP/
        (TIMESTAMP is this run's start), each named after what it is and its as-at, the
        response's Last-Modified where sent, else its Date.
    """
    run: Run = Run(datetime.now(UTC).replace(microsecond=0), cache)
    if resume:  # the latest run, wherever it stopped: an older one would land stale and exit 0
        runs: Path = run.dir("orcl.rcl").parent
        latest: str = max((p.name for p in runs.glob("*T*Z")), default="")
        if not latest:
            sys.exit(f"--resume: no run under {runs}")
        run = Run(datetime.strptime(latest, RUN_STAMP).replace(tzinfo=UTC), cache)
    into: Path = run.dir("orcl.rcl")
    logger.info(f"run directory {into}")
    try:
        migrated()
        into.mkdir(parents=True, exist_ok=resume)  # two new runs in one second must not share it
        if not (into / "search").exists():
            print(f"{bulk(into):>6} bulk CSVs in {into}", flush=True)
            (into / "search").mkdir()  # the bulk files are complete: --resume keeps them
        print(f"{accounts(into):>6} statements of accounts in {into / 'accounts'}", flush=True)
        for listing in LISTINGS:
            ids: list[str] = search(listing, into)
            profiles(listing, ids, into)
            print(f"{len(ids):>6} {listing}' profiles in {into / listing}", flush=True)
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
