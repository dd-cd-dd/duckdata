"""dd_scrape: independent data collectors that pull external sources into the lake's raw schemas.

Each source writes its own ``<source>.raw`` schema, which an ``incubator`` migration creates; it
reaches the lake only through ``duckdata`` (``open_lake``, ``transaction``). Each source is a
subpackage (``dd_scrape.bls`` for the BLS ``time.series`` databases OEWS ``oe``, CES ``ce`` and
``sm``, and the QCEW CSV files ``qcew``; ``dd_scrape.hmda`` for HMDA's national LAR and TS files)
that also defines its own cyclopts sub-app (``bls.app``, ``hmda.app``); ``dd_scrape.cli`` is the
thin root app they are registered on.
"""

from dd_scrape.cli import app

__all__ = ["app"]
