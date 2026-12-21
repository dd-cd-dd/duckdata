"""The Registrar of Consultant Lobbyists' public files: one sub-package per dataset.

``app`` is the ``dd-scrape orcl`` cyclopts sub-app, which ``dd_scrape.cli`` registers; each dataset
registers its own sub-app on it (``dd-scrape orcl rcl fetch``).
"""

from typing import Final

from cyclopts import App

from dd_scrape.orcl import rcl

__all__ = ["app", "rcl"]

app: Final = App(
    name="orcl",
    help="The UK Registrar of Consultant Lobbyists' register (rcl): its bulk files, search "
    "directory and profiles, into .cache/raw/orcl/rcl.",
)
app.command(rcl.app)
