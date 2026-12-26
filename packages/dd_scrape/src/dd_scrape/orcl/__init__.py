"""The UK Registrar of Consultant Lobbyists into ``lake.raw.orcl``: one sub-package per dataset."""

from typing import Final

from dd_scrape._dataset import source
from dd_scrape.orcl import rcl
from duckify import App

SOURCE: Final[App] = source(
    "orcl", "The UK Registrar of Consultant Lobbyists: who lobbies for whom.", rcl.DATASET
)
