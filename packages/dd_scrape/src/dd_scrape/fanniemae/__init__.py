"""Fannie Mae's public files into ``lake.raw.fanniemae``: one sub-package per dataset.

``app`` is the ``dd-scrape fanniemae`` cyclopts sub-app, which ``dd_scrape.cli`` registers; each
dataset registers its own sub-app on it (``dd-scrape fanniemae sflp discover | fetch``).
"""

from typing import Final

from cyclopts import App

from dd_scrape.fanniemae import sflp

__all__ = ["app", "sflp"]

app: Final = App(
    name="fanniemae",
    help="Fannie Mae files into lake.raw.fanniemae: the Single-Family Loan Performance quarter "
    "files (sflp) into lake.raw.fanniemae.sflp, local only (the licence forbids redistribution).",
)
app.command(sflp.app)
