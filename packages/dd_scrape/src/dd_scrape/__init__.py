"""dd_scrape: independent data collectors that pull external sources into the lake's raw layer.

Each dataset writes its own ``lake.raw.<source>.<dataset>`` schema, which an ``incubator``
migration creates, and caches its downloads under ``.cache/raw/<source>/<dataset>/``
(``dd_scrape._run``); it reaches the lake only through ``duckdata`` (``open_lake``,
``transaction``, ``table``, ``tables``). Each source is a subpackage (``dd_scrape.bls`` for the BLS
``time.series`` databases OEWS ``oe``, CES ``ce`` and SAE ``sm``, and the QCEW CSV files ``qcew``;
``dd_scrape.fanniemae`` for Fannie Mae's Single-Family Loan Performance files,
``dd_scrape.fanniemae.sflp``; ``dd_scrape.ffiec`` for HMDA's national LAR and TS files,
``dd_scrape.ffiec.hmda``; ``dd_scrape.fred`` for FRED's catalog, ``dd_scrape.fred.catalog``, and
all it holds about a series, ``dd_scrape.fred.series``; ``dd_scrape.ukec`` for the Electoral
Commission's political finance database, ``dd_scrape.ukec.pef``, which so far only downloads) that
also defines its own cyclopts sub-app (``bls.app``, ``fanniemae.app``, ``ffiec.app``,
``fred.app``, ``ukec.app``); ``dd_scrape.cli`` is the thin root app they are registered on.
"""

from dd_scrape.cli import app

__all__ = ["app"]
