"""FRED (St. Louis Fed) into ``lake.raw.fred``: one module per dataset, one client (``_api``)."""

from typing import Final

from dd_scrape._dataset import Source
from dd_scrape.fred import catalog, series

SOURCE: Final = Source(
    "fred", "FRED, of the St. Louis Fed: economic series.", (catalog.DATASET, series.DATASET)
)
