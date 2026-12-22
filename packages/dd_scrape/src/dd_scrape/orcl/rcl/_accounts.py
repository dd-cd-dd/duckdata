"""The Registrar's statements of accounts on GOV.UK, held in ``accounts/`` of the run.

GOV.UK's search API lists them and its content API gives each one's PDF attachments.
"""

import glob
import gzip
import re
from pathlib import Path
from typing import Final

import polars as pl

from dd_scrape.orcl.rcl._source import Response, hold, request

SEARCH: Final = (
    "https://www.gov.uk/api/search.json?filter_organisations=office-of-the-registrar-of-consultant"
    "-lobbyists&filter_format=corporate_report&fields=link&fields=title&count=100"
)
CONTENT: Final = "https://www.gov.uk/api/content"
PDF: Final = re.compile(rb'https://assets\.publishing\.service\.gov\.uk/media/(\w+)/[^/"]+\.pdf')
"""An attachment in a content item, named by its media id."""


def accounts(into: Path) -> int:
    """Hold the search listing, each statement's content item and its PDFs: how many statements.

    Named ``search``, ``<slug>`` and ``<media id>``; what is held is read instead of asked for.
    """

    def take(url: str, name: str, end: bytes) -> bytes:
        """The body held as ``name``, else ``url``'s, held if it ends as a whole one does."""
        if held := [*(into / "accounts").glob(f"{glob.escape(name)}_*.gz")]:
            return gzip.decompress(held[0].read_bytes())
        resp: Response = request(url)
        if not resp.body.rstrip().endswith(end):
            raise ValueError(f"{url}: {len(resp.body):,} B that do not end in {end!r}")
        hold(into, f"accounts/{name}", resp)
        return resp.body

    links: list[str] = (
        pl.read_json(
            take(SEARCH, "search", b"}"),
            schema={"results": pl.List(pl.Struct({"link": pl.String, "title": pl.String}))},
        )
        .explode("results")
        .unnest("results")
        .filter(pl.col("title").str.contains("(?i)statement of accounts"))
        .get_column("link")
        .to_list()
    )
    for link in links:
        item: bytes = take(f"{CONTENT}{link}", link.rsplit("/", 1)[-1], b"}")
        for pdf in PDF.finditer(item):
            take(pdf[0].decode(), pdf[1].decode(), b"%%EOF")
    return len(links)
