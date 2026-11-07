"""dd_clean: friendly, analysis-ready tables built from the lake's raw schemas.

``dd_scrape`` lands each external source as it comes, one ``<source>.raw`` table per source file.
``dd_clean`` reads those tables and writes ``<source>.data``: decoded, typed and shaped for
analysis. All wrangling is narwhals over DuckDB, so the raw tables never leave the database engine.

Each source is a subpackage (``dd_clean.bls`` for the BLS ``time.series`` databases);
``dd_clean.cli`` is the thin cyclopts entrypoint over all of them.
"""

from dd_clean.cli import app

__all__ = ["app"]
