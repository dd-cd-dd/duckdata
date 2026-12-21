"""The Electoral Commission's political finance database, downloaded into the cache.

Donations, loans, spending, accounts, registrations and assets and liabilities, as the search
site's CSV export and JSON search serve them (``_source``). Nothing is parsed or sunk yet: ``fetch``
fills a run directory, ``.cache/raw/ukec/pef/<run>/``, which ``--resume`` continues.
See ``docs/sourcing/ukec/PEF_political_finance.md``.

``app`` is the ``dd-scrape ukec pef`` cyclopts sub-app, which ``dd_scrape.ukec`` registers. As in
the other sources, ``fetch`` prints one line per file on stdout; requests and failures are
loguru's, on stderr.
"""

import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Final

from cyclopts import App

from dd_scrape._run import CACHE_ROOT, RUN_STAMP, Run
from dd_scrape.ukec.pef._source import (
    BASE,
    REGISTERS,
    SESSION,
    SourceFile,
    download,
    emblem,
    fetch,
    search_page,
    spending,
    static_files,
)

__all__ = [
    "BASE",
    "REGISTERS",
    "SESSION",
    "SourceFile",
    "app",
    "download",
    "emblem",
    "fetch",
    "pef_fetch",
    "search_page",
    "spending",
    "static_files",
]

app: Final = App(
    name="pef",
    help="The Electoral Commission's political finance database (donations, loans, spending, "
    "accounts, registrations, assets and liabilities) from search.electoralcommission.org.uk "
    "into the cache for lake.raw.ukec.pef.",
)


@app.command(name="fetch")
def pef_fetch(*, cache: Path = CACHE_ROOT, resume: bool = False) -> None:
    """Download every source file of the political finance database into a run directory.

    6,764 requests in about 2.5 hours (2026-12-21): four reporting-period lists, the
    whole-register CSVs, donations by accepted year and spending by reporting period (71 files,
    2 minutes), every page of the six registers' JSON search in ``ECRef`` order (5,147 pages,
    1 h 56 min) and the 1,546 party emblems. Requests go one at a time, a second apart. Each file
    is one line on stdout (downloaded | held, bytes, name). The first failure stops the run with
    exit status 1; --resume then continues it.

    Parameters
    ----------
    cache
        Where run directories go: files land gzipped in CACHE/raw/ukec/pef/TIMESTAMP/ (this
        run's start), each named <file>_<response Date>.gz.
    resume
        Continue the latest run under CACHE instead of starting one: files it holds are not
        asked for again.
    """
    run: Run = Run(datetime.now(UTC).replace(microsecond=0), cache)
    if resume:
        runs: Path = run.dir("ukec.pef").parent
        if not (latest := max((p.name for p in runs.glob("*T*Z") if p.is_dir()), default="")):
            sys.exit(f"--resume: no run under {runs}")
        run = Run(datetime.strptime(latest, RUN_STAMP).replace(tzinfo=UTC), cache)
    run_dir: Path = run.dir("ukec.pef")
    run_dir.mkdir(parents=True, exist_ok=resume)  # two new runs must not share a directory
    print(f"run directory {run_dir}", file=sys.stderr, flush=True)
    files: int = 0
    try:
        for file, path, status in fetch(run_dir, run.sourced_at.year):
            files += 1
            print(f"{status:<10} {path.stat().st_size:>12,} B  {file.name}", flush=True)
    except (OSError, ValueError, TypeError, KeyboardInterrupt) as e:
        sys.exit(f"{type(e).__name__}: {e}\nstopped after {files} files: run again with --resume")
    print(f"{files} files in {run_dir}", file=sys.stderr, flush=True)
