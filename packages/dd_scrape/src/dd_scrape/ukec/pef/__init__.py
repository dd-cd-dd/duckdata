"""The Electoral Commission's political finance database into ``lake.raw.ukec.pef``.

Donations, loans, spending, accounts, registrations and assets and liabilities, as the search
site's CSV export and JSON search serve them (``_source``). ``fetch`` fills a run directory,
``.cache/raw/ukec/pef/<run>/``, which ``--resume`` continues, then ``_lake.land`` replaces the
sixteen tables with it in one transaction (``_schemas`` is what it reads).
See ``docs/sourcing/ukec/PEF_political_finance.md``.

``app`` is the ``dd-scrape ukec pef`` cyclopts sub-app, which ``dd_scrape.ukec`` registers. As in
the other sources, ``fetch`` prints one line per file and one per table on stdout; requests and
failures are loguru's, on stderr.
"""

import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Final

import duckdb
import polars as pl
from cyclopts import App

from dd_scrape._run import CACHE_ROOT, RUN_STAMP, Run
from dd_scrape.ukec.pef._lake import land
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
from duckdata import SOURCED_AT, open_lake, table

__all__ = [
    "BASE",
    "REGISTERS",
    "SESSION",
    "SourceFile",
    "app",
    "download",
    "emblem",
    "fetch",
    "land",
    "pef_fetch",
    "search_page",
    "spending",
    "static_files",
]

app: Final = App(
    name="pef",
    help="The Electoral Commission's political finance database (donations, loans, spending, "
    "accounts, registrations, assets and liabilities) from search.electoralcommission.org.uk "
    "into lake.raw.ukec.pef.",
)


@app.command(name="fetch")
def pef_fetch(*, cache: Path = CACHE_ROOT, resume: bool = False) -> None:
    """Download the whole political finance database and replace lake.raw.ukec.pef with it.

    6,764 requests in about 10 minutes (2026-12-21): four reporting-period lists, the
    whole-register CSVs, donations by accepted year and spending by reporting period (71 files),
    every page of the six registers' JSON search in ``ECRef`` order (5,147 pages) and the 1,546
    party emblems. Four requests go at once, with no pause unless the source pushes back (a 429,
    a 5xx, a reset), which slows them all. Each file is one line on stdout (downloaded | held,
    bytes, name), in the order they land. The source sends no Last-Modified, so
    every run asks for everything. Once every file is held, the sixteen tables are replaced
    together in one transaction, each one line on stdout, if the pages of each register add up
    to the Total they state and the CSVs hold the pages' ECRefs. The first failure stops the run
    with exit status 1 and the lake untouched; --resume then continues it (a complete run sends no
    request and only lands, and one the lake already holds is not landed again). Needs a lake
    migrated through V27.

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
        try:
            with open_lake() as con:
                landed: list[tuple[object, ...]] = con.execute(
                    f"select max({SOURCED_AT}) from {table('raw', 'ukec.pef', 'search')}"  # noqa: S608
                ).fetchall()
        except duckdb.Error as e:
            sys.exit(f"--resume: {type(e).__name__}: {e}")
        match landed:
            case [(datetime() as at,)] if at == run.sourced_at:
                print(f"the lake already holds run {latest}: nothing to do", file=sys.stderr)
                return
            case [(datetime() as at,)] if at > run.sourced_at:
                sys.exit(f"--resume: the lake holds a later run ({at:{RUN_STAMP}}) than {latest}")
            case _:
                pass
    run_dir: Path = run.dir("ukec.pef")
    run_dir.mkdir(parents=True, exist_ok=resume)  # two new runs must not share a directory
    print(f"run directory {run_dir}", file=sys.stderr, flush=True)
    paths: dict[str, Path] = {}  # by name: a register crawled again replaces (deletes) its pages
    try:
        for file, path, status in fetch(run_dir, run.sourced_at.year):
            paths[file.name] = path
            print(f"{status:<10} {path.stat().st_size:>12,} B  {file.name}", flush=True)
        whole: list[Path] = [p for p in paths.values() if p.exists()]
        print(f"{len(whole)} files in {run_dir}", file=sys.stderr, flush=True)
        rows = land(run, whole)
    except (
        OSError,
        EOFError,  # a held gzip cut short
        ValueError,
        TypeError,
        duckdb.Error,
        pl.exceptions.PolarsError,
        KeyboardInterrupt,
    ) as e:
        sys.exit(
            f"{type(e).__name__}: {e}\nnothing landed after {len(paths)} files: run again with "
            f"--resume ({run_dir})"
        )
    print("\n".join(f"{table('raw', 'ukec.pef', t):<45}{n:>10,} rows" for t, n in rows.items()))
