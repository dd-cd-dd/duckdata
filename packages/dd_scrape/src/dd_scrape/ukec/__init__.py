"""The UK Electoral Commission's data into ``lake.raw.ukec``: one sub-package per dataset.

``app`` is the ``dd-scrape ukec`` cyclopts sub-app, which ``dd_scrape.cli`` registers; each
dataset registers its own sub-app on it (``dd-scrape ukec pef fetch``).
"""

from typing import Final

from cyclopts import App

from dd_scrape.ukec import pef

__all__ = ["app", "pef"]

app: Final = App(
    name="ukec",
    help="UK Electoral Commission data: the political finance database (pef), fetched into the "
    "cache for lake.raw.ukec.pef.",
)
app.command(pef.app)
