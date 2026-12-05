"""FRED (St. Louis Fed) into ``lake.raw.fred``: one module per dataset.

``app`` is the ``dd-scrape fred`` cyclopts sub-app, which ``dd_scrape.cli`` registers; each
dataset registers its own on it (``dd-scrape fred catalog fetch``, ``dd-scrape fred series
fetch``). Both ask ``api.stlouisfed.org`` through ``dd_scrape.fred._api``.
"""

from typing import Final

from cyclopts import App

from dd_scrape.fred import catalog, series

__all__ = ["app", "catalog", "series"]

app: Final = App(
    name="fred",
    help="FRED (St. Louis Fed) into lake.raw.fred: its catalog of releases, sources, categories "
    "and series (catalog) into lake.raw.fred.catalog, and all it holds about the series asked "
    "for, revisions included (series), into lake.raw.fred.series.",
)
app.command(catalog.app)
app.command(series.app)
