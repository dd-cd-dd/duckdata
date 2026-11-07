"""dd_scrape: independent data collectors that pull external sources to raw parquet.

Knows nothing about ducklake.

Each source is a subpackage (``dd_scrape.bls`` for the BLS ``time.series`` databases: OEWS ``oe``,
CES ``ce`` and ``sm``); ``dd_scrape.cli`` is the thin cyclopts entrypoint over all of them.
"""

from dd_scrape.cli import app, main

__all__ = ["app", "main"]
