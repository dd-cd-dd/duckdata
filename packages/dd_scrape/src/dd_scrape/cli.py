"""``dd-scrape SOURCE [DATASET] COMMAND``: the root app, and the list of sources it is made of.

A source is a child app of the root and each of its datasets a child app of that, whose commands
are the members of its class (``dd_scrape._dataset``).
"""

import sys
from collections.abc import Iterable
from typing import Final

import duckdb

from dd_scrape import bls, fanniemae, ffiec, fred, orcl, ukec
from dd_scrape._dataset import ScrapeError, Source
from duckify import App, Parameter

SOURCES: Final[tuple[Source, ...]] = (
    bls.SOURCE,
    fanniemae.SOURCE,
    ffiec.SOURCE,
    fred.SOURCE,
    orcl.SOURCE,
    ukec.SOURCE,
)


def said(result: Iterable[object] | None) -> None:
    """Print what a command gives, a line each: what the next one takes."""
    for one in result or ():
        print(one, flush=True)


def root(*sources: Source) -> App:
    """The app ``dd-scrape`` over ``sources``."""
    app = App(
        name="dd-scrape",
        help="Scrape external data into the lake's raw layer, lake.raw.SOURCE.DATASET, typed close "
        "to how it is published, and download lake files already published. A landing is only ever "
        "added beside what the lake holds; readers take the current one (duckdata.current). Run "
        "from the repo root on a migrated lake.",
        default_parameter=Parameter(negative_iterable=(), negative_bool=()),
        result_action=(said, "sys_exit_zero"),
    )
    for source in sources:
        app.command(source.app())
    return app


app: Final = root(*SOURCES)


def main(*argv: str) -> None:
    """The ``dd-scrape`` script: ``app``, what a command raises made a message and a status."""
    try:
        app(argv or None)
    except ScrapeError as e:
        print(e, file=sys.stderr)
        sys.exit(1)
    except (OSError, ValueError, duckdb.Error) as e:
        print(f"dd-scrape: {e}", file=sys.stderr)
        sys.exit(2)
