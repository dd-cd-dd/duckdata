"""The UK Electoral Commission into ``lake.raw.ukec``: one sub-package per dataset."""

from typing import Final

from dd_scrape._dataset import source
from dd_scrape.ukec import pef
from duckify import App

SOURCE: Final[App] = source("ukec", "The UK Electoral Commission: political finance.", pef.DATASET)
