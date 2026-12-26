"""Fannie Mae's public files into ``lake.raw.fanniemae``: one sub-package per dataset."""

from typing import Final

from dd_scrape._dataset import Source
from dd_scrape.fanniemae import sflp

SOURCE: Final = Source("fanniemae", "Fannie Mae: loan-level mortgage performance.", (sflp.DATASET,))
