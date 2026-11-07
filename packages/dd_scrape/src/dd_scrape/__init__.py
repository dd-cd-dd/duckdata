"""dd_scrape: independent data collectors that pull external sources into the lake's raw schemas.

Each source writes one ``raw_<source>`` schema (created by an ``incubator`` migration), one table
per source file; it knows the lake only as a DuckDB ``ATTACH`` target.

Each source is a subpackage (``dd_scrape.bls`` for the BLS ``time.series`` databases OEWS ``oe``,
CES ``ce`` and ``sm``, and the QCEW CSV files ``qcew``); ``dd_scrape.cli`` is the thin cyclopts
entrypoint over all of them.
"""

from dd_scrape.cli import app

__all__ = ["app"]
