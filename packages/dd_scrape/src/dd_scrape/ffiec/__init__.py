"""FFIEC's public files into ``lake.raw.ffiec``: one sub-package per dataset."""

from typing import Final

from dd_scrape._dataset import Source
from dd_scrape.ffiec import hmda

SOURCE: Final = Source(
    "ffiec", "The US bank examination council: mortgage applications.", (hmda.DATASET,)
)
