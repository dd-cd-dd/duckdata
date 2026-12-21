"""The public surface of Fannie Mae's SF Loan Performance files into ``lake.raw.fanniemae.sflp``.

Every primary acquisition-quarter file, 2000Q1 to the latest, from the Developer Portal's public
API (``_source``), sunk one ``filename`` partition per quarter into ``performance`` (``_lake``).
Self-contained: its own sessions, retry and sink; the run model is ``dd_scrape._run``'s. See
``docs/sourcing/fanniemae/SFLP_single_family_loan_performance.md``.

``app`` is the ``dd-scrape fanniemae sflp`` cyclopts sub-app (``discover`` | ``fetch``). A command
prints one record per line on stdout; progress and requests are loguru's, on stderr. The source's
limits are unknown, so the first failure stops the run: nothing is skipped, and a rerun resumes
at once (a landed quarter costs one link and one tail). No message carries a presigned URL's
signature, the token or the proxy's token.
"""

import re
import sys
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Final

import duckdb
import niquests
import polars as pl
from loguru import logger

from dd_scrape._run import CACHE_ROOT, FetchResult, RawFile, Run
from dd_scrape.fanniemae.sflp._lake import (
    COLUMNS,
    SCHEMA,
    TABLE,
    fetch,
    partitions,
    sink_file,
)
from dd_scrape.fanniemae.sflp._source import (
    API,
    API_BASE,
    AUTH_URL,
    BYTES,
    FIRST,
    TAIL_BYTES,
    Gate,
    Quarter,
    Served,
    credentials,
    download,
    scrub,
    walk,
)
from duckify import App

__all__ = [
    "API",
    "API_BASE",
    "AUTH_URL",
    "BYTES",
    "COLUMNS",
    "SCHEMA",
    "TABLE",
    "TAIL_BYTES",
    "Gate",
    "Quarter",
    "Served",
    "app",
    "download",
    "fetch",
    "partitions",
    "sink_file",
    "walk",
]

app: Final = App(
    name="sflp",
    help="Fannie Mae's Single-Family Loan Performance files (one per acquisition quarter, 2000Q1 "
    "on) from its Developer Portal API into lake.raw.fanniemae.sflp.performance, one filename "
    "partition per quarter. Needs FANNIE_MAE_CLIENT_ID and FANNIE_MAE_CLIENT_SECRET (.env), and "
    "outside the US FANNIE_MAE_PROXY, the proxy the link requests go through.",
)
_FAILURES: Final = (
    OSError,
    ValueError,
    pl.exceptions.PolarsError,
    duckdb.Error,
    zipfile.BadZipFile,
)
"""What one quarter can fail with: HTTP and network (``niquests.exceptions.RequestException`` and
the edge's ``PermissionError`` are ``OSError``s), disk, an answer or zip of another shape, a parse,
or the lake refusing the write. Each stops the run."""


def _stopped(quarter: Quarter, left: int, e: BaseException) -> str:
    """The message that ends a run at ``quarter``, with what to do about a 4xx.

    It quotes ``repr(e)`` with every URL query, a presigned URL's signature, as ``?<signature>``,
    and without the proxy's token.
    """
    status: int | None = (
        e.response.status_code
        if isinstance(e, niquests.exceptions.HTTPError) and e.response is not None
        else None
    )
    refused: bool = isinstance(e, PermissionError) or (status is not None and 400 <= status < 500)
    return (
        f"stopped at {quarter.name} ({left} quarters not attempted): "
        + scrub(re.sub(r"\?[^\s'\"<>]*", "?<signature>", repr(e)))
        + (
            "; refused: do not rerun until the cause is fixed (a 429: wait, and ask Fannie Mae API "
            "support for the quota; a 401/403: the app's credentials or subscription)"
            if refused
            else ""
        )
    )


def _listing(walked: list[Quarter], published: list[Quarter]) -> list[str]:
    """What is wrong with ``published``, the quarters of ``walked`` (``FIRST`` to now) that are.

    ``FIRST`` must be published, no unpublished quarter may come before a published one, and the
    latest must be at most 3 quarters before the current (normally it is 2: a four-month lag).
    """
    problems: list[str] = []
    if FIRST not in published:
        problems.append(f"{FIRST.name} is not published")
    if published and (
        gaps := [q.name for q in walked[: walked.index(published[-1])] if q not in published]
    ):
        problems.append(f"unpublished before a published quarter: {', '.join(gaps)}")
    if not published or published[-1] < walked[max(0, len(walked) - 4)]:
        latest: str = published[-1].name if published else "none"
        problems.append(f"the latest published quarter is {latest}, now is {walked[-1].name}")
    return problems


@app.command(name="discover")
def sflp_discover() -> None:
    """List every published quarter: zip size, Last-Modified, member name and size.

    Walks 2000Q1 to the current quarter, one link request and one 128 KiB tail GET each, at most
    one API request per 36 s (about 65 minutes); never downloads a body. Exits 1 on the first
    failure, or if the listing has a gap, lacks 2000Q1 or ends more than 3 quarters ago.
    """
    try:
        credentials()
    except ValueError as e:
        sys.exit(str(e))
    walked: list[Quarter] = walk(Quarter.of(datetime.now(UTC)))
    published: list[Quarter] = []
    for i, quarter in enumerate(walked):
        try:
            served: RawFile | Served | None = download(quarter.name, None, held=frozenset())
        except _FAILURES as e:
            sys.exit(_stopped(quarter, len(walked) - i - 1, e))
        match served:
            case Served(size=size, modified=modified, member=member, member_size=member_size):
                print(
                    f"{quarter.name:<6} {size:>15,} B  {modified:%Y-%m-%d %H:%M:%S %z}  "
                    f"{member}  {member_size:>16,} B",
                    flush=True,
                )
                published.append(quarter)
            case _:
                pass  # None: not published (a RawFile needs a directory to land in)
    if problems := _listing(walked, published):
        sys.exit("; ".join(problems))


@app.command(name="fetch")
def sflp_fetch(*names: str, cache: Path = CACHE_ROOT, force: bool = False) -> None:
    """Download Fannie Mae SFLP quarter files and sink each into lake.raw.fanniemae.sflp.

    With no names this fetches EVERYTHING published: every acquisition quarter from 2000Q1 to the
    current one (106 files, 65 GB of zips and 3.4 billion rows in December 2026), then checks
    the listing (no gap, 2000Q1 there, the latest at most 3 quarters old) and that the lake holds
    exactly the quarters listed, each from the upload seen. Every release restates every file, so
    after one every quarter downloads again.

    Each quarter's member is copied out of its zip into a gzip (compressed bytes only reach the
    disk) and lands in its own filename partition beside the uploads it holds (nothing is deleted;
    readers take the current upload: the latest dd_as_at_date, then the latest dd_sourced_at), every
    row stamped with dd_effective_date (the first day of the fourth month after its reporting
    period's quarter), dd_as_at_date (the zip's Last-Modified) and dd_sourced_at (this run's start).
    A quarter whose partition holds an upload with the Last-Modified served now is unchanged: one
    link request and one 128 KiB tail GET, nothing written. At most one API request per 36 s.

    The first failure stops the run with exit status 1 and names the quarter; nothing after it is
    attempted. Rerun once its cause is fixed, but after a 429, 403 or 401 only once Fannie Mae's
    side is sorted out, and after the edge's 400 only with FANNIE_MAE_PROXY set. Run from the repo
    root on a lake migrated through V25.

    Parameters
    ----------
    names
        Quarters as YYYYQn (2020Q1), from 2000Q1; a name outside that grammar is a usage error
        before any request. Exactly those are fetched, in order, with no listing check; one the
        API does not list stops the run. Default: every quarter to the current one.
    cache
        Where run directories go: this run's gzips land in CACHE/raw/fanniemae/sflp/TIMESTAMP/
        (TIMESTAMP is this run's start, the rows' dd_sourced_at), each named after its
        Last-Modified. Lineage only: nothing reads them again.
    force
        Download and sink even a quarter whose partition holds the upload served now: a second
        copy, with the same dd_as_at_date and this run's dd_sourced_at, that readers then take.
    """
    try:
        todo: list[Quarter] = list(dict.fromkeys(Quarter.parse(n) for n in names)) or walk(
            Quarter.of(datetime.now(UTC))
        )
        credentials()
        held: dict[str, frozenset[datetime]] = partitions()
    except (ValueError, duckdb.Error) as e:
        sys.exit(str(e))
    run: Run = Run(datetime.now(UTC).replace(microsecond=0), cache)
    run_dir: Path = run.dir("fanniemae.sflp")
    run_dir.mkdir(parents=True)  # no exist_ok: two runs in one second must not share a directory
    logger.info(f"run directory {run_dir}")
    landed: dict[Quarter, datetime] = {}
    for i, quarter in enumerate(todo):
        try:
            r: FetchResult | None = fetch(
                run, quarter.name, held=held.get(quarter.name, frozenset()), force=force
            )
        except _FAILURES as e:
            sys.exit(_stopped(quarter, len(todo) - i - 1, e))
        if r is None:
            if names:
                sys.exit(_stopped(quarter, len(todo) - i - 1, LookupError("the API lists no file")))
            continue
        print(
            f"{r.name:<6} {r.status:<10} {r.as_at:%Y-%m-%dT%H:%M:%SZ} "
            f"{r.bytes:>15,} B {r.rows:>13,} rows -> {r.table}",
            flush=True,
        )
        landed[quarter] = r.as_at
    if names:
        return
    try:
        lake: dict[str, frozenset[datetime]] = partitions()
    except duckdb.Error as e:
        sys.exit(str(e))
    problems: list[str] = [
        *_listing(todo, list(landed)),
        *(
            f"{n} is in the lake but no longer listed: delete its partition if the source "
            "dropped it"
            for n in sorted(lake.keys() - {q.name for q in landed})
        ),
        *(
            f"{q.name}: the lake holds uploads {sorted(lake.get(q.name, frozenset()))}, not {at}"
            for q, at in landed.items()
            if at not in lake.get(q.name, frozenset())
        ),
    ]
    if problems:
        sys.exit("; ".join(problems))
    first, last = min(landed), max(landed)
    print(
        f"lake holds {len(landed)} quarters {first.name}..{last.name}, uploads "
        f"{min(landed.values()):%Y-%m-%dT%H:%M:%SZ} to {max(landed.values()):%Y-%m-%dT%H:%M:%SZ}",
        flush=True,
    )
