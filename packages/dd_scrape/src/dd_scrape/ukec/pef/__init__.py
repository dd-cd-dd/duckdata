"""The Electoral Commission's political finance database into ``lake.raw.ukec.pef``.

See ``docs/sourcing/ukec/PEF_political_finance.md``.
"""

from typing import Final, override

from dd_scrape._dataset import Crawl
from dd_scrape._run import Landed, Run
from dd_scrape.ukec.pef._lake import land
from dd_scrape.ukec.pef._source import fetch

__all__ = ["DATASET"]


class Pef(Crawl):
    """One crawl, of the whole database."""

    @override
    def fetch(self, subset: tuple[str, ...], run: Run, *, if_changed: bool) -> Run:
        fetch(run.dir, run.sourced_at.year)
        return run

    @override
    def sink(self, held: Run) -> list[Landed]:
        return land(held)


DATASET: Final = Pef(
    key="ukec.pef",
    about="UK political donations, loans, spending, accounts and registrations (~6,800 requests, "
    "16 minutes)",
    compares=False,
    clean=False,
)
