"""FFIEC's public files into ``lake.raw.ffiec``: one sub-package per dataset."""

from typing import Final

from dd_scrape._dataset import Source, files, source
from dd_scrape.ffiec import hmda

SOURCE: Final[Source] = source(
    "ffiec",
    "The US bank examination council: mortgage applications.",
    files(hmda.DATASET, hmda.DATASET.discover),
)
