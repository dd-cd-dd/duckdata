"""FRED (St. Louis Fed) into ``lake.raw.fred``: one module per dataset, one client (``_api``)."""

from typing import Final

from dd_scrape._dataset import source
from dd_scrape.fred import catalog, series
from duckify import App

SOURCE: Final[App] = source(
    "fred",
    "FRED, of the St. Louis Fed: economic series.",
    catalog.DATASET,
    series.DATASET,
)
