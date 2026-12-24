"""The Electoral Commission's political finance database into ``lake.raw.ukec.pef``.

See ``docs/sourcing/ukec/PEF_political_finance.md``.
"""

from typing import Final

from dd_scrape._run import Dataset, Landed, Mode, Run, Task
from dd_scrape.ukec.pef._lake import land
from dd_scrape.ukec.pef._source import fetch

__all__ = ["DATASET"]


def scrape(run: Run, _: Mode) -> list[Landed]:
    """Download the whole database into ``run`` and land it."""
    fetch(run.dir("ukec.pef"), run.sourced_at.year)
    return land(run)


def tasks(_: tuple[str, ...]) -> list[Task]:
    """The one crawl."""
    return [Task("", scrape)]


DATASET: Final = Dataset(
    "UK political donations, loans, spending, accounts and registrations (~6,800 requests, 16 "
    "minutes)",
    tasks,
    modes=("from-scratch",),
    clean=False,
    resumes=True,
)
