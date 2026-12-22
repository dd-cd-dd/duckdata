"""The Electoral Commission's political finance database into ``lake.raw.ukec.pef``.

``app`` is the ``dd-scrape ukec pef`` cyclopts sub-app, which ``dd_scrape.ukec`` registers.
See ``docs/sourcing/ukec/PEF_political_finance.md``.
"""

import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Final

import duckdb
import polars as pl

from dd_scrape._run import CACHE_ROOT, RUN_STAMP, Run
from dd_scrape.ukec.pef._lake import land
from dd_scrape.ukec.pef._source import fetch
from duckdata import SOURCED_AT, open_lake, table
from duckify import App

__all__ = ["app"]

app: Final = App(
    name="pef",
    help="The Electoral Commission's political finance database (donations, loans, spending, "
    "accounts, registrations, assets and liabilities) from search.electoralcommission.org.uk "
    "into lake.raw.ukec.pef.",
)


@app.command(name="fetch")
def pef_fetch(*, cache: Path = CACHE_ROOT, resume: bool = False) -> None:
    """Download the whole political finance database and replace lake.raw.ukec.pef with it.

    About 6,800 requests, four at a time, in about 10 minutes: every run asks for everything, as
    the source sends no Last-Modified. Each file and then each of the sixteen tables is one line
    on stdout. The tables are replaced in one transaction once every file is held. The first
    failure stops the run with exit status 1 and the lake untouched; --resume continues it.

    Parameters
    ----------
    cache
        Where run directories go: files land gzipped in CACHE/raw/ukec/pef/TIMESTAMP/ (this
        run's start), each named <file>_<response Date>.gz.
    resume
        Continue the latest run under CACHE instead of starting one: files it holds are not
        asked for again. A run no newer than the lake's is refused.
    """
    run: Run = Run(datetime.now(UTC).replace(microsecond=0), cache)
    if resume:
        runs: Path = run.dir("ukec.pef").parent
        if not (latest := max((p.name for p in runs.glob("*T*Z")), default="")):
            sys.exit(f"--resume: no run under {runs}")
        run = Run(datetime.strptime(latest, RUN_STAMP).replace(tzinfo=UTC), cache)
    run_dir: Path = run.dir("ukec.pef")
    try:
        with open_lake() as con:
            search: str = table("raw", "ukec.pef", "search")
            if con.execute(
                f"from {search} where {SOURCED_AT} >= ? limit 1",
                [run.sourced_at],
            ).fetchall():
                sys.exit(f"{run_dir}: the lake already holds this run or a later one")
        run_dir.mkdir(parents=True, exist_ok=resume)
        fetch(run_dir, run.sourced_at.year)
        rows: dict[str, int] = land(run)
    except (
        OSError,
        ValueError,
        duckdb.Error,
        pl.exceptions.PolarsError,
        KeyboardInterrupt,
    ) as e:  # niquests' errors are OSErrors
        sys.exit(f"{type(e).__name__}: {e}\nnothing landed: continue {run_dir} with --resume")
    print("\n".join(f"{table('raw', 'ukec.pef', t):<45}{n:>10,} rows" for t, n in rows.items()))
