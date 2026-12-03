"""FRED (St. Louis Fed) discovery: what series exist, filed under which categories and releases.

Not a lake dataset (yet): ``dd-scrape fred catalog`` crawls ``api.stlouisfed.org/fred`` and writes
the catalog as parquet files into a run directory under the cache, for deciding what to extract.
Needs ``FRED_API_KEY``. ``app`` is the ``dd-scrape fred`` cyclopts sub-app, which ``dd_scrape.cli``
registers; as elsewhere, a command ``print``s what it returns on stdout (one file per line) and
logs progress and failures on stderr.
"""

import os
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Final

from cyclopts import App
from loguru import logger

from dd_scrape._run import CACHE_ROOT, RUN_STAMP
from dd_scrape.fred._catalog import (
    BASE,
    CATEGORIES_SCHEMA,
    CATEGORY_SERIES_SCHEMA,
    FAILURES_SCHEMA,
    RELEASES_SCHEMA,
    SERIES_SCHEMA,
    Catalog,
    catalog,
)

__all__ = [
    "BASE",
    "CATEGORIES_SCHEMA",
    "CATEGORY_SERIES_SCHEMA",
    "FAILURES_SCHEMA",
    "RELEASES_SCHEMA",
    "SERIES_SCHEMA",
    "Catalog",
    "app",
    "catalog",
]

app: Final = App(
    name="fred",
    help="FRED (St. Louis Fed) discovery: the category tree with its series and releases "
    "(catalog), as parquet.",
)


@app.command(name="catalog")
def fred_catalog(*, cache: Path = CACHE_ROOT) -> None:
    """Crawl FRED's whole category tree and every release, and write them as parquet.

    Walks fred/category/children breadth-first from the root (category 0), pages every category's
    fred/category/series, then pages fred/release/series for every release in fred/releases and
    joins each series to its release. Nothing is capped: the full crawl is ~2 requests per
    category plus one per thousand series, paced to FRED's 120 requests a minute (hours, not
    minutes). Writes into CACHE/raw/fred/catalog/TIMESTAMP/:

    categories.parquet (one row per category: id, name, parent, depth, root-to-self path and ids,
    notes, child and series counts), category_series.parquet (category id, series id: the
    many-to-many membership), series.parquet (one row per distinct series: title, frequency,
    units, seasonal adjustment, observation range, last update, popularity, release, notes),
    releases.parquet (one row per release, with its series count) and failures.parquet (requests
    that failed after every retry; a failed category/children loses that subtree).

    Each file is one line on stdout (path, rows). A request that fails after its retries is logged
    and skipped; the exit status is 1 if any failed (the files are still written).

    Parameters
    ----------
    cache
        Where run directories go: this run's files land in CACHE/raw/fred/catalog/TIMESTAMP/.
    """
    if not (key := os.environ.get("FRED_API_KEY", "")):
        sys.exit("FRED_API_KEY is not set: get one at https://fred.stlouisfed.org/docs/api/")
    run_dir: Path = cache / "raw" / "fred" / "catalog" / f"{datetime.now(UTC):{RUN_STAMP}}"
    run_dir.mkdir(parents=True)  # no exist_ok: two runs in one second must not share a directory
    logger.info(f"run directory {run_dir}")
    result: Catalog = catalog(key)
    for name, frame in (
        ("categories", result.categories),
        ("category_series", result.category_series),
        ("series", result.series),
        ("releases", result.releases),
        ("failures", result.failures),
    ):
        frame.write_parquet(path := run_dir / f"{name}.parquet")
        print(f"{path} {frame.height:>10,} rows", flush=True)
    logger.info(f"{result.requests:,} requests")
    if result.failures.height:
        sys.exit(f"{result.failures.height} requests failed: see {run_dir / 'failures.parquet'}")
