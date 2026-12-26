"""The Electoral Commission's political finance database into ``lake.raw.ukec.pef``.

See ``docs/sourcing/ukec/PEF_political_finance.md``.
"""

from typing import Final

from dd_scrape._dataset import Dataset, then
from dd_scrape.ukec.pef._lake import land
from dd_scrape.ukec.pef._source import fetch

__all__ = ["DATASET"]


DATASET: Final = Dataset(
    key="ukec.pef",
    about="UK political donations, loans, spending, accounts and registrations (~6,800 "
    "requests, 16 minutes)",
    compares=False,
    clean=False,
    download=fetch,
    scrape=then(fetch, land),
)
