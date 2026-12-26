"""The UK Registrar of Consultant Lobbyists into ``lake.raw.orcl``: one sub-package per dataset."""

from typing import Final

from dd_scrape._dataset import Source
from dd_scrape.orcl import rcl

SOURCE: Final = Source(
    "orcl", "The UK Registrar of Consultant Lobbyists: who lobbies for whom.", (rcl.DATASET,)
)
