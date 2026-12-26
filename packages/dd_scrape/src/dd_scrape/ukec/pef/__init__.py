"""The Electoral Commission's political finance database into ``lake.raw.ukec.pef``.

See ``docs/sourcing/ukec/PEF_political_finance.md``.
"""

from typing import Final

from dd_scrape._dataset import Dataset, then
from dd_scrape._run import Run
from dd_scrape.ukec.pef._lake import land
from dd_scrape.ukec.pef._source import fetch

__all__ = ["DATASET"]


def download(run: Run) -> list[Run]:
    """Hold every response, up to the year the run started in."""
    fetch(run.dir, run.sourced_at.year)
    return [run]


DATASET: Final = Dataset(
    key="ukec.pef",
    about="UK political donations, loans, spending, accounts and registrations (~6,800 "
    "requests, 16 minutes)",
    compares=False,
    clean=False,
    download=download,
    scrape=then(download, land),
)
