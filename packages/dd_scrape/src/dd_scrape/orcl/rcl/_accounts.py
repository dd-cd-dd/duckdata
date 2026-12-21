"""The Registrar's statements of accounts on GOV.UK: registrants at 31 March, penalties, checks.

GOV.UK's search API lists the office's corporate reports (11 statements, 2014-15 to 2025-26, on
2026-12-21; none found for 2016-17), its content API each one's attachments, and
``assets.publishing.service.gov.uk`` serves the PDFs. The HTML versions some years also have repeat
the PDF and are not fetched.
"""

import io
import re
from pathlib import Path
from typing import Final

import polars as pl

from dd_scrape.orcl.rcl._source import Response, take

SEARCH: Final = (
    "https://www.gov.uk/api/search.json?filter_organisations=office-of-the-registrar-of-consultant"
    "-lobbyists&filter_format=corporate_report&fields=link&fields=title&count=100"
)
CONTENT: Final = "https://www.gov.uk/api/content"
ASSETS: Final = re.compile(r"https://assets\.publishing\.service\.gov\.uk/media/(\w+)/[^/]+\.pdf")
"""An attachment fetched: a PDF on GOV.UK's asset host, named by its media id."""


def whole_json(r: Response) -> bool:
    """Whether ``r`` is JSON to its closing brace: one cut short must not be held.

    A held body is read again on ``--resume``, never asked for.
    """
    return r.type.startswith("application/json") and r.body.rstrip().endswith(b"}")


def accounts(into: Path) -> list[str]:
    """Hold the search listing, each statement's content item and its PDFs under ``accounts/``.

    Named ``accounts/search``, ``accounts/<slug>`` (the content item's JSON) and
    ``accounts/<media id>`` (a PDF); what is held is read instead of asked for. Returns the
    statements' slugs. A listing with no statement, or a body that is not whole JSON or a whole PDF
    (``%%EOF`` in its last 1 KB, as all 12 end), is a ``ValueError``.
    """
    found: pl.DataFrame = (
        pl.read_json(
            io.BytesIO(take(SEARCH, into, "accounts/search", whole_json)),
            schema={"results": pl.List(pl.Struct({"link": pl.String, "title": pl.String}))},
        )
        .explode("results")
        .unnest("results")
        .filter(pl.col("title").str.contains("(?i)statement of accounts"))
    )
    if found.is_empty():
        raise ValueError(f"{SEARCH}: no statement of accounts listed")
    slugs: list[str] = []
    for link in found.get_column("link").to_list():
        slug: str = link.rsplit("/", 1)[-1]
        slugs.append(slug)
        item: pl.DataFrame = pl.read_json(
            io.BytesIO(
                take(
                    f"{CONTENT}{link}",
                    into,
                    f"accounts/{slug}",
                    whole_json,
                )
            ),
            schema={"details": pl.Struct({"attachments": pl.List(pl.Struct({"url": pl.String}))})},
        )
        for url in (
            item.select(pl.col("details").struct.field("attachments"))
            .explode("attachments")
            .unnest("attachments")
            .get_column("url")
            .drop_nulls()
            .to_list()
        ):
            if media := ASSETS.fullmatch(url):
                take(
                    url,
                    into,
                    f"accounts/{media[1]}",
                    lambda r: r.body.startswith(b"%PDF-") and b"%%EOF" in r.body[-1024:],
                )
    return slugs
