"""Lobbying Disclosure Act filings from the LDA.gov API.

Into ``lake.raw.senate.lobbying_disclosures``: see
``docs/sourcing/senate/LDA_lobbying_disclosure.md``.
"""

from datetime import UTC, datetime
from functools import partial
from typing import Final

from dd_scrape._run import Dataset, Landed, Mode, Run, Subset, Task
from dd_scrape.senate.lobbying_disclosures._lake import FIRST_YEAR, Part, constants, scrape
from dd_scrape.senate.lobbying_disclosures._source import Endpoint

__all__ = ["DATASET"]


def parts() -> dict[str, Part]:
    """Every part but the constants, in the order to read them: the ids, then the newest reports."""
    lists: tuple[Endpoint, ...] = ("registrants", "clients", "lobbyists")
    return {
        part.name: part
        for part in (
            *(Part(endpoint, endpoint) for endpoint in lists),
            *(
                Part(f"{endpoint}_{year}", endpoint, year)
                for endpoint, first in FIRST_YEAR.items()
                for year in range(datetime.now(UTC).year, first - 1, -1)
            ),
            *(Part(f"{endpoint}_named", endpoint, named=True) for endpoint in lists),
        )
    }


def codes(run: Run, _: Mode) -> list[Landed]:
    """The code lists: read whole and landed where they changed, in either mode."""
    return constants(run)


def named(token: str) -> str:
    """The part of that name, else a ``ValueError``."""
    if token != "constants" and token not in parts():  # noqa: S105
        raise ValueError(f"{token!r} is no part")
    return token


def tasks(subset: tuple[str, ...]) -> list[Task]:
    """A task for each part named, or for every one."""
    of = parts()
    return [
        Task(name, codes if name == "constants" else partial(scrape, of[name]))
        for name in dict.fromkeys(map(named, subset)) or ("constants", *of)
    ]


DATASET: Final = Dataset(
    "US federal lobbying registrations, reports and contributions (from scratch about 118,000 "
    "requests, 6 days without an LDA_API_KEY; if changed about 100 and what is new)",
    tasks,
    Subset(
        "constants, registrants, clients, lobbyists, filings_YYYY (from 1999), "
        "contributions_YYYY (from 2008), registrants_named, clients_named, lobbyists_named (the "
        "ids other records name and the list lacks: last)",
        named,
    ),
    clean=False,
    resumes=True,
    stops=True,
)
