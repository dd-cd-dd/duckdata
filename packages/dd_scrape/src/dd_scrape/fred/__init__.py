"""FRED (St. Louis Fed) into ``lake.raw.fred``: one module per dataset, one client (``_api``)."""

from typing import Final

from dd_scrape._dataset import Source, crawl, source
from dd_scrape.fred import catalog, series

SOURCE: Final[Source] = source(
    "fred",
    "FRED, of the St. Louis Fed: economic series.",
    crawl(catalog.DATASET),
    crawl(series.DATASET),
)
