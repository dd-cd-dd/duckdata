"""The Register of Consultant Lobbyists into the cache: ``.cache/raw/orcl/rcl/<run>/``.

Through ``_source``'s one session, one request at a time:

- the bulk files: the index page ``CLR_Annual_Returns_Downloads``, every CSV it links on
  ``orcl.file.force.com`` (quarterly returns and yearly register files, 2023 on) and the current
  register, at the top of the run directory;
- the Registrar's statements of accounts from GOV.UK, in ``accounts/`` (``_accounts``);
- the search directory's pages of lobbyists and clients, in ``search/`` (``_register``);
- every lobbyist profile and every client profile it links, in ``lobbyists/`` and ``clients/``,
  the later pages of their paged tables in ``postbacks/`` and the ids that answer with the login
  page in ``withheld/``;
- every lobbyist's earlier client lists, one postback a quarter, in ``quarters/``.

Nothing is parsed or sunk yet. See ``docs/sourcing/orcl/RCL_register_of_consultant_lobbyists.md``.

``app`` is the ``dd-scrape orcl rcl`` cyclopts sub-app (``fetch``), which ``dd_scrape.orcl``
registers. It prints one line per bulk file and per part on stdout; requests and failures are
loguru's, on stderr.
"""

import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Final

from cyclopts import App
from loguru import logger

from dd_scrape._run import CACHE_ROOT, RUN_STAMP, RawFile, Run
from dd_scrape.orcl.rcl._accounts import accounts
from dd_scrape.orcl.rcl._register import profiles, quarters, search
from dd_scrape.orcl.rcl._source import (
    CURRENT,
    FILE_HOST,
    INDEX,
    SITE,
    Link,
    Response,
    csv,
    hold,
    links,
    request,
)

__all__ = ["app", "fetch", "links"]

app: Final = App(
    name="rcl",
    help="The Register of Consultant Lobbyists: its bulk CSVs (2023 on), current register, search "
    "directory, every lobbyist and client profile, and the Registrar's statements of accounts, "
    "into the cache.",
)


@app.command(name="fetch")
def fetch(*, resume: bool = False, cache: Path = CACHE_ROOT) -> None:
    """Download the bulk files, the statements of accounts, the search and every profile and list.

    One request at a time, 1 s apart: on 2026-12-21 13,893 requests over 5.3 hours, 575 MB
    gzipped, nearly all of it the 6,237 client profiles and the lobbyists' 6,716 earlier client
    list pages. The 2015-2022 workbooks the index links are on a host that answers 403: counted,
    never requested. Nothing is compared with an earlier run or the lake yet.

    A dropped connection, a broken body, a timeout, a 408 or a 5xx is retried, up to 4 attempts
    with back-off. Any other failure stops the run with exit status 1 before another request; the
    files already written stay. After a 403 or 429, do not rerun until the cause is known.

    Parameters
    ----------
    resume
        Continue the latest run whose bulk files are complete (its directory holds ``search/``)
        instead of starting one: what it holds is not asked for again. A run that died in the bulk
        files has nothing to resume: start a new one.
    cache
        Where run directories go: the files land gzipped in CACHE/raw/orcl/rcl/TIMESTAMP/
        (TIMESTAMP is this run's start), each named after what it is and its as-at, the
        response's Last-Modified where sent, else its Date.
    """
    run: Run = Run(datetime.now(UTC).replace(microsecond=0), cache)
    if resume:
        runs: Path = run.dir("orcl.rcl").parent
        if not (latest := max((p.parent.name for p in runs.glob("*/search")), default="")):
            sys.exit(f"--resume: no run under {runs} got past its bulk files")
        run = Run(datetime.strptime(latest, RUN_STAMP).replace(tzinfo=UTC), cache)
    into: Path = run.dir("orcl.rcl")
    logger.info(f"run directory {into}")
    step: str = "index page"
    try:
        if not resume:
            into.mkdir(parents=True)  # no exist_ok: two runs in one second must not share it
            resp: Response = request(f"{SITE}/{INDEX}")
            found: list[Link] = links(resp.body.decode())
            raw: RawFile = hold(into, INDEX, resp)
            print(f"{raw.path.name:<55} {raw.path.stat().st_size:>10,} B  {step}", flush=True)
            todo: list[Link] = [Link("current register", f"{SITE}/{CURRENT}")] + [
                link for link in found if link.href.startswith(FILE_HOST)
            ]
            logger.info(f"{len(found)} file links, {len(todo) - 1} on {FILE_HOST}; the rest are "
                        "on a host that answers 403, not requested")  # fmt: skip
            for step, url in todo:
                raw = csv(url, into)
                print(f"{raw.path.name:<55} {raw.path.stat().st_size:>10,} B  {step}", flush=True)
            (into / "search").mkdir()  # the bulk files are complete: --resume may pick this run
        step = "statements of accounts"
        print(f"{len(accounts(into)):>6} statements of accounts in {into / 'accounts'}", flush=True)
        for listing in ("lobbyists", "clients"):
            step = f"search: {listing}"
            ids: list[str] = search(listing, into)
            step = f"{listing}' profiles"
            asked, withheld = profiles(listing, ids, into)
            print(
                f"{len(ids):>6} {listing}' profiles in {into / listing} ({asked:,} asked now, "
                f"{withheld:,} of them withheld)",
                flush=True,
            )
            if listing == "lobbyists":
                step = "lobbyists' earlier client lists"
                asked = quarters(ids, into)
                print(f"{len(ids):>6} lobbyists' earlier client lists in {into / 'quarters'} "
                      f"({asked:,} asked now)", flush=True)  # fmt: skip
    except (OSError, ValueError) as e:  # niquests' errors are OSErrors
        then: str = "--resume" if (into / "search").exists() else "a new run, not --resume,"
        sys.exit(f"stopped at {step}: {e!r}\ncontinue {into} with {then} once the cause is known")
    logger.info(f"done: {sum(1 for _ in into.rglob('*.gz')):,} files in {into}")
