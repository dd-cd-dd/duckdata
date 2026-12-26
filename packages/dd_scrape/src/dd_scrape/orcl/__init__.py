"""The UK Registrar of Consultant Lobbyists into ``lake.raw.orcl``: one sub-package per dataset."""

from typing import Final

from dd_scrape._dataset import Source, crawl, source
from dd_scrape.orcl import rcl

SOURCE: Final[Source] = source(
    "orcl", "The UK Registrar of Consultant Lobbyists: who lobbies for whom.", crawl(rcl.DATASET)
)
