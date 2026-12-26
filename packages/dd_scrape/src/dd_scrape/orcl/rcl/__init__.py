"""The Register of Consultant Lobbyists into ``.cache/raw/orcl/rcl/<run>/``, then the lake.

See ``docs/sourcing/orcl/RCL_register_of_consultant_lobbyists.md``.
"""

from pathlib import Path
from typing import Final, override

from loguru import logger

from dd_scrape._dataset import Crawl
from dd_scrape._run import Landed, Run
from dd_scrape.orcl.rcl._accounts import accounts
from dd_scrape.orcl.rcl._lake import land
from dd_scrape.orcl.rcl._pages import LISTINGS, downloads
from dd_scrape.orcl.rcl._register import profiles, search
from dd_scrape.orcl.rcl._source import CSV_NAME, FILE_HOST, INDEX, SITE, Response, hold, request

__all__ = ["DATASET"]


def bulk(into: Path) -> int:
    """Hold the index page, the current register and every CSV the index links: how many CSVs.

    What a run that died among them left is deleted first, so the index and its CSVs are of one
    moment. The index's other links, the 2015-2022 workbooks, are on a host that answers 403.
    """
    for stale in into.glob("*.gz"):
        stale.unlink()
    index: Response = request(f"{SITE}/{INDEX}")
    links: list[str] = [d.href for d in downloads(index.body) if d.href.startswith(FILE_HOST)]
    if not links or len(links) != index.body.count(FILE_HOST.encode()):
        raise ValueError(f"{INDEX}: {len(links)} links to {FILE_HOST}, not each mention of it")
    hold(into, INDEX, index)
    for url in (f"{SITE}/bg_CurrentYearsRegister", *links):
        resp: Response = request(url)
        name: str = resp.file.removesuffix(".csv")
        if not CSV_NAME.fullmatch(name):
            raise ValueError(f"{url}: file name {resp.file!r}: not a CSV this reads")
        hold(into, name, resp)
    return len(links) + 1


class Rcl(Crawl):
    """One crawl, of everything."""

    @override
    def fetch(self, subset: tuple[str, ...], run: Run, *, if_changed: bool) -> Run:
        into: Path = run.dir
        if not (into / "search").exists():
            logger.info(f"{bulk(into)} bulk CSVs")
            (into / "search").mkdir()  # the bulk files are complete: --resume keeps them
        logger.info(f"{accounts(into)} statements of accounts")
        for listing in LISTINGS:
            ids: list[str] = search(listing, into)
            profiles(listing, ids, into)
            logger.info(f"{len(ids)} {listing}' profiles")
        return run

    @override
    def sink(self, held: Run) -> list[Landed]:
        return land(held)


DATASET: Final = Rcl(
    key="orcl.rcl",
    about="The UK Register of Consultant Lobbyists: bulk files, directory, profiles, accounts "
    "(~13,600 requests, half an hour)",
    compares=False,
)
