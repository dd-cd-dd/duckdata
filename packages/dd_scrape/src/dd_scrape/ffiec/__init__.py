"""FFIEC's public files into ``lake.raw.ffiec``: one sub-package per dataset."""

from typing import Final

from dd_scrape._dataset import source
from dd_scrape.ffiec import hmda
from duckify import App

SOURCE: Final[App] = source(
    "ffiec",
    "The US bank examination council: mortgage applications.",
    hmda.DATASET,
)
