"""dd_scrape: independent data collectors that pull external sources into the lake's raw schemas.

Each source writes its own ``<source>.raw`` schema, which an ``incubator`` migration creates; it
reaches the lake only through ``duckdata`` (``open_lake``, ``transaction``). Each source is a
subpackage (``dd_scrape.bls`` for the BLS ``time.series`` databases OEWS ``oe``, CES ``ce`` and
``sm``, and the QCEW CSV files ``qcew``; ``dd_scrape.hmda`` for HMDA's national LAR and TS files);
``dd_scrape.cli`` is the thin cyclopts entrypoint over all of them.
"""

from dd_scrape.cli import app

__all__ = ["app"]
