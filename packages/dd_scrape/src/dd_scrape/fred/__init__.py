"""FRED (St. Louis Fed) into ``lake.raw.fred``: one module per dataset.

``app`` is the ``dd-scrape fred`` cyclopts sub-app, which ``dd_scrape.cli`` registers; each
dataset registers its own on it (``dd-scrape fred catalog fetch``).
"""

from typing import Final

from cyclopts import App

from dd_scrape.fred import catalog

__all__ = ["app", "catalog"]

app: Final = App(
    name="fred",
    help="FRED (St. Louis Fed) into lake.raw.fred: its catalog of releases, sources, categories "
    "and series (catalog) into lake.raw.fred.catalog.",
)
app.command(catalog.app)
