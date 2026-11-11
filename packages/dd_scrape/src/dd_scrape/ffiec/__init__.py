"""FFIEC's public files into ``lake.raw.ffiec``: one sub-package per dataset.

``app`` is the ``dd-scrape ffiec`` cyclopts sub-app, which ``dd_scrape.cli`` registers; each
dataset registers its own sub-app on it (``dd-scrape ffiec hmda discover | fetch``).
"""

from typing import Final

from cyclopts import App

from dd_scrape.ffiec import hmda

__all__ = ["app", "hmda"]

app: Final = App(
    name="ffiec",
    help="FFIEC public files into lake.raw.ffiec: HMDA national loan-level files (hmda) into "
    "lake.raw.ffiec.hmda.",
)
app.command(hmda.app)
