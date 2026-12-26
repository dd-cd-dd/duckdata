"""Fannie Mae's public files into ``lake.raw.fanniemae``: one sub-package per dataset."""

from typing import Final

from dd_scrape._dataset import Source, files, source
from dd_scrape.fanniemae import sflp

SOURCE: Final[Source] = source(
    "fanniemae",
    "Fannie Mae: loan-level mortgage performance.",
    files(sflp.DATASET, sflp.DATASET.discover),
)
