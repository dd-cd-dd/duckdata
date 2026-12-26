"""The Electoral Commission's political finance search API, downloaded into a run directory.

``search.electoralcommission.org.uk`` has no bulk file. Its search page builds its CSV export link
and its results table from undocumented ``/api/`` paths, which answer without a key while the page
itself is behind a Cloudflare challenge. A register too big for one export is split: donations by
accepted year, spending by reporting period. The JSON search carries what the CSVs lack, so every
register is also paged through it, in the order of its unique key. See
``docs/sourcing/ukec/PEF_political_finance.md``.
"""

import gzip
import importlib.metadata
import os
from collections.abc import Iterable, Sequence
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Final, Literal, NamedTuple

import niquests
import polars as pl
from loguru import logger
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential
from urllib3 import Retry

from dd_scrape._run import RUN_STAMP, Run

type Register = Literal[
    "Assetsandliabilities", "Registrations", "Loans", "Accounts", "Donations", "Spending"
]

BASE: Final = "https://search.electoralcommission.org.uk"
FIRST_YEAR: Final = 2001
"""PPERA's donation rules start in February 2001."""
PAGE_ROWS: Final = 50
"""The JSON search returns at most 50 rows a page, whatever ``rows`` asks."""
WORKERS: Final = 4
"""Requests in flight at once: no limit is published, but past 4 the origin queues them."""
CONTACT: Final = os.environ.get("DD_SCRAPE_CONTACT", "")
"""Appended to the User-Agent when set; no default address."""
REGISTERS: Final[tuple[Register, ...]] = (
    "Assetsandliabilities",
    "Registrations",
    "Loans",
    "Accounts",
    "Donations",
    "Spending",
)
"""Crawl order, smallest first."""
SESSION: Final = niquests.Session(
    headers={
        "User-Agent": f"dd-scrape/{importlib.metadata.version('dd-scrape')}"
        + (f" ({CONTACT})" if CONTACT else "")
    },
    timeout=200.0,  # past the edge's cutoff
    retries=Retry(
        total=None,
        connect=0,
        read=0,
        status=3,
        backoff_factor=5,
        # not 524, the edge's own 125 s cutoff: asking again costs the origin as much
        status_forcelist=(408, 429, 500, 502, 503, 504),
        raise_on_status=False,  # the last is returned: ``download`` tells a refusal by its status
    ),
    hooks={"pre_request": [lambda req: logger.info(f"{req.method} {req.url}")]},
)
"""Every worker's; ``download`` repeats what ``Retry`` does not, a broken connection or body."""


class SourceFile(NamedTuple):
    """One request and the name its body is cached under."""

    name: str
    """``csv_Donations_accepted_2025``, ``search_Loans_000050``, ``Emblems_52``."""
    url: str
    kind: Literal["text/csv", "application/json", "image/"]
    """What the response's ``Content-Type`` must start with."""


def exports(year: int, periods: Iterable[int]) -> list[SourceFile]:
    """Every CSV export: four registers whole, donations by accepted year, spending by period.

    The first yearly file is open at its start and the last, ``year``'s, at its end, so a mistyped
    accepted date is still fetched. ``periods``, the spending ``ReportingPeriodId``s, partition
    spending. ``prePoll=true`` is not the default: without it 581 donations go missing.
    """
    by_name: str = "sort=RegulatedEntityName&order=asc"
    queries: dict[str, str] = {
        "Assetsandliabilities": f"Assetsandliabilities?{by_name}",
        "Registrations": f"Registrations?{by_name}",
        "Registrations_descriptions": f"Registrations?{by_name}&getDescriptions=true",
        "Loans": f"Loans?{by_name}&prePoll=true&postPoll=true",
        "Accounts": f"Accounts?{by_name}",
        **{
            f"Donations_accepted_{y}": "Donations?sort=AcceptedDate&order=asc&prePoll=true"
            f"&postPoll=true&date=Accepted&from={'' if y == FIRST_YEAR else f'{y}-01-01'}"
            f"&to={'' if y == year else f'{y}-12-31'}"
            for y in range(FIRST_YEAR, year + 1)
        },
        **{
            f"Spending_period_{p}": f"Spending?sort=DateIncurred&order=asc&period={p}"
            "&includeOutsideSection75=true"
            for p in periods
        },
    }
    return [SourceFile(f"csv_{n}", f"{BASE}/api/csv/{q}", "text/csv") for n, q in queries.items()]


def search_page(register: Register, start: int) -> SourceFile:
    """The JSON search page of ``register`` from row ``start``, in ``ECRef`` order.

    Only donations and loans use ``prePoll`` and ``postPoll``; the others ignore them.
    """
    return SourceFile(
        f"search_{register}_{start:06d}",
        f"{BASE}/api/search/{register}?start={start}&rows={PAGE_ROWS}&sort=ECRef&order=asc"
        "&prePoll=true&postPoll=true",
        "application/json",
    )


@retry(
    stop=stop_after_attempt(4),
    wait=wait_exponential(multiplier=5),
    retry=retry_if_exception_type(
        (
            niquests.exceptions.ChunkedEncodingError,
            niquests.exceptions.ConnectionError,
            niquests.exceptions.Timeout,
        )
    ),
    reraise=True,
)
def download(file: SourceFile, run_dir: Path) -> Path:
    """GET ``file`` and hold its body as sent, gzipped, as ``run_dir / <name>_<Date>.gz``.

    A 403, or a 429 that lasts, is a ``PermissionError``, anything else but a 200 of ``file.kind`` a
    ``ValueError``: a challenge page never lands as data. The API sends no ``Last-Modified``, so the
    stamp is the response's ``Date``. The file is fsynced and renamed into place, so one that exists
    is whole.
    """
    resp: niquests.Response = SESSION.get(file.url)
    kind: str = resp.headers.get("Content-Type") or ""
    if resp.status_code != 200 or not kind.startswith(file.kind):
        raise (PermissionError if resp.status_code in (403, 429) else ValueError)(
            f"{file.url}: HTTP {resp.status_code}, {kind!r}: want {file.kind}"
        )
    as_at: datetime = parsedate_to_datetime(resp.headers["Date"]).astimezone(UTC)
    dest: Path = run_dir / f"{file.name}_{as_at:{RUN_STAMP}}.gz"
    part: Path = dest.with_name(f"{dest.name}.part")
    with part.open("wb") as fh:
        fh.write(gzip.compress(resp.content or b"", 1))
        fh.flush()
        os.fsync(fh.fileno())
    return part.rename(dest)


def read_pages(paths: Sequence[Path]) -> pl.DataFrame:
    """The search pages ``paths``, a row each, typed by all of them, with their ``path``.

    Not by the first page: a list empty on one page shows its keys on another.
    """
    lines: bytes = b"\n".join(gzip.decompress(p.read_bytes()) for p in paths)
    return pl.read_ndjson(lines, infer_schema_length=None).with_columns(
        path=pl.Series([str(p) for p in paths])
    )


def fetch(run: Run) -> list[Run]:
    """Hold every file, up to the year the run started in, in ``run.dir``, ``WORKERS`` at a time.

    The period lists, the CSV exports, then each register's pages up to the ``Total`` its first
    one states, and the emblems the registrations name. A file already held (a resumed run) is not
    asked for again. The first failure stops the run: requests in flight finish, few more start.
    """
    held: dict[str, Path] = {p.name.rsplit("_", 1)[0]: p for p in run.dir.glob("*.gz")}

    def one(file: SourceFile) -> Path:
        return held.get(file.name) or download(file, run.dir)

    with ThreadPoolExecutor(WORKERS) as pool:

        def get(files: Iterable[SourceFile]) -> list[Path]:
            # the buffer bounds what still starts behind a failure
            return list(pool.map(one, files, buffersize=2 * WORKERS))

        periods: list[Path] = get(
            SourceFile(
                f"ReportingPeriods_{r}", f"{BASE}/api/ReportingPeriods/{r}", "application/json"
            )
            for r in ("Donations", "Loans", "Accounts", "Spending")
        )
        spending: pl.DataFrame = pl.read_json(gzip.decompress(periods[-1].read_bytes()))
        get(exports(run.sourced_at.year, spending["ReportingPeriodId"].to_list()))
        for register in REGISTERS:
            pages: list[Path] = get([search_page(register, 0)])
            total: int = read_pages(pages)["Total"].item()
            pages += get(search_page(register, n) for n in range(PAGE_ROWS, total, PAGE_ROWS))
            if register == "Registrations":
                emblems: pl.Series = (
                    read_pages(pages)["Result"]
                    .explode()
                    .struct.field("PartyEmblems")
                    .explode()
                    .struct.field("PartyEmblemId")
                    .drop_nulls()
                )
                get(
                    SourceFile(f"Emblems_{i}", f"{BASE}/Api/Registrations/Emblems/{i}", "image/")
                    for i in emblems.to_list()
                )
    return [run]
