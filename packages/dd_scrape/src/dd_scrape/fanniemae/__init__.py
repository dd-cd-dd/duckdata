"""Fannie Mae's public files into ``lake.raw.fanniemae``: one sub-package per dataset."""

from typing import Final

from dd_scrape._dataset import source
from dd_scrape.fanniemae import sflp
from duckify import App

SOURCE: Final[App] = source(
    "fanniemae",
    "Fannie Mae: loan-level mortgage performance.",
    sflp.DATASET,
)
