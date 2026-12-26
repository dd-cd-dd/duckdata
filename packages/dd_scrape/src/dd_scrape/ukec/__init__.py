"""The UK Electoral Commission into ``lake.raw.ukec``: one sub-package per dataset."""

from typing import Final

from dd_scrape._dataset import Source, crawl, source
from dd_scrape.ukec import pef

SOURCE: Final[Source] = source(
    "ukec", "The UK Electoral Commission: political finance.", crawl(pef.DATASET)
)
