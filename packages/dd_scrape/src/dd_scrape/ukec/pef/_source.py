"""The Electoral Commission's political finance search API: the files, the session, the download.

``search.electoralcommission.org.uk`` has no bulk file. Its search page builds its CSV export link
and its results table from undocumented ``/api/`` paths (``/Scripts/Application/pefsearch.js``),
which answer without a key while the page itself is behind a Cloudflare challenge. A register too
big for one export (the edge ends a request at 125 s with a 524) is split: donations by accepted
year, spending by reporting period. The JSON search carries what the CSVs lack (loan ``History``,
itemised accounts, registration officers and emblems, invoice IDs, ``PublishedDate``, the donations
with no accepted date), so every register is also crawled through it, 50 rows a page, in ``ECRef``
order: a unique key, so pages do not shift between requests. The party emblem images follow, named
by the registrations pages. See ``docs/sourcing/ukec/PEF_political_finance.md``.

Nothing here parses a CSV: the only JSON read is what names the next request (the spending
periods, a register's ``Total``, the emblem IDs). Self-contained: its own session and retry,
nothing from another source.
"""

import gzip
import importlib.metadata
import os
import time
from collections.abc import Iterator
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Final, Literal, NamedTuple

import niquests
import polars as pl
from loguru import logger
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential_jitter
from urllib3 import Retry

from dd_scrape._run import RUN_STAMP, RawFile

type Format = Literal["csv", "json", "image"]
type Register = Literal[
    "Assetsandliabilities", "Registrations", "Loans", "Accounts", "Donations", "Spending"
]
type Status = Literal["downloaded", "held"]

BASE: Final = "https://search.electoralcommission.org.uk"
FIRST_YEAR: Final = 2001
"""PPERA's donation rules start in February 2001; the first yearly file is open at its start, so a
mistyped earlier accepted date still lands in it."""
PAGE_ROWS: Final = 50
"""The JSON search returns at most 50 rows a page, whatever ``rows`` asks."""
POLITE_DELAY_S: Final = 1.0
"""Seconds ``SESSION`` waits before each request. No limit is published or was met."""
TIMEOUT_S: Final = 200.0
"""Longer than the edge's own 125 s cutoff, so a slow export ends in its 524, not ours."""
CHUNK_BYTES: Final = 1 << 20
CONTACT: Final = os.environ.get("DD_SCRAPE_CONTACT", "")
"""Appended to the User-Agent when set; no default address."""
USER_AGENT: Final = f"dd-scrape/{importlib.metadata.version('dd-scrape')}" + (
    f" ({CONTACT})" if CONTACT else ""
)
_STAMP_GLOB: Final = "[0-9]" * 8 + "T" + "[0-9]" * 6 + "Z"
"""``RUN_STAMP`` as a glob: ``csv_Registrations_*`` alone would match the descriptions file."""
_PERIODS: Final = pl.Schema({"ReportingPeriodId": pl.Int64})
_TOTAL: Final = pl.Schema({"Total": pl.Int64})
_EMBLEMS: Final = pl.Schema(
    {
        "Result": pl.List(
            pl.Struct({"PartyEmblems": pl.List(pl.Struct({"PartyEmblemId": pl.Int64}))})
        )
    }
)
REGISTERS: Final[tuple[Register, ...]] = (
    "Assetsandliabilities",
    "Registrations",
    "Loans",
    "Accounts",
    "Donations",
    "Spending",
)
"""Crawl order, smallest first: 1, 47, 24, 395, 1,916 and 2,764 pages (2026-12-21)."""


class SourceFile(NamedTuple):
    """One request and the name its body is cached under."""

    name: str
    """``<api path>_<split>``, as the source spells it: ``csv_Donations_accepted_2025``,
    ``search_Loans_000050``, ``Emblems_52``."""
    url: str
    format: Format


def static_files(year: int) -> list[SourceFile]:
    """Every file whose URL is known before a request: all but spending and undated donations.

    The registers that export whole in one request go first (the largest, accounts, about 35 s),
    then donations by accepted year from ``FIRST_YEAR`` to ``year``: the first is open at its
    start, the last at its end, so a mistyped accepted date outside them is still fetched.
    ``prePoll=true`` is not the default and without it 581 donations go missing.
    """
    polls: str = "prePoll=true&postPoll=true"
    by_name: str = "sort=RegulatedEntityName&order=asc"
    return [
        *(
            SourceFile(f"ReportingPeriods_{t}", f"{BASE}/api/ReportingPeriods/{t}", "json")
            for t in ("Donations", "Loans", "Accounts", "Spending")
        ),
        SourceFile(
            "csv_Assetsandliabilities", f"{BASE}/api/csv/Assetsandliabilities?{by_name}", "csv"
        ),
        SourceFile("csv_Registrations", f"{BASE}/api/csv/Registrations?{by_name}", "csv"),
        SourceFile(
            "csv_Registrations_descriptions",
            f"{BASE}/api/csv/Registrations?{by_name}&getDescriptions=true",
            "csv",
        ),
        SourceFile("csv_Loans", f"{BASE}/api/csv/Loans?{by_name}&{polls}", "csv"),
        SourceFile("csv_Accounts", f"{BASE}/api/csv/Accounts?{by_name}", "csv"),
        *(
            SourceFile(
                f"csv_Donations_accepted_{y}",
                f"{BASE}/api/csv/Donations?sort=AcceptedDate&order=asc&{polls}&date=Accepted"
                f"&from={'' if y == FIRST_YEAR else f'{y}-01-01'}"
                f"&to={'' if y == year else f'{y}-12-31'}",
                "csv",
            )
            for y in range(FIRST_YEAR, year + 1)
        ),
    ]


def search_page(register: Register, start: int) -> SourceFile:
    """The JSON search page of ``register`` from row ``start``, in ``ECRef`` order.

    ``prePoll`` and ``postPoll`` are sent to every register (only donations and loans use them):
    without ``prePoll=true`` 581 donations go missing.
    """
    return SourceFile(
        f"search_{register}_{start:06d}",
        f"{BASE}/api/search/{register}?start={start}&rows={PAGE_ROWS}&sort=ECRef&order=asc"
        "&prePoll=true&postPoll=true",
        "json",
    )


def emblem(emblem_id: int) -> SourceFile:
    """One registered party emblem by the ``PartyEmblemId`` of a registrations page.

    Any ``image/*``: by their bytes the 1,546 of 2026-12-21 were JPEG 629, GIF 492, PNG 420 and
    BMP 5. The type is not kept in the name: the bytes say it.
    """
    return SourceFile(
        f"Emblems_{emblem_id}", f"{BASE}/Api/Registrations/Emblems/{emblem_id}", "image"
    )


def spending(period: int) -> SourceFile:
    """One spending reporting period's CSV.

    ``period`` partitions spending; ``from`` and ``to`` are ignored for it.
    ``includeOutsideSection75`` is already true by default; it is sent so the rows flagged
    ``IsOutsideSection75`` stay in if the default changes.
    """
    return SourceFile(
        f"csv_Spending_period_{period}",
        f"{BASE}/api/csv/Spending?sort=DateIncurred&order=asc&period={period}"
        "&includeOutsideSection75=true",
        "csv",
    )


SESSION: Final = niquests.Session(
    headers={"User-Agent": USER_AGENT, "Accept-Encoding": "identity"},
    timeout=TIMEOUT_S,
    retries=Retry(
        total=3, backoff_factor=5, backoff_max=120, status_forcelist=(408, 429, 500, 502, 503, 504)
    ),
    hooks={
        "pre_request": [
            lambda _: time.sleep(POLITE_DELAY_S),
            lambda req: logger.info(f"{req.method} {req.url}"),
        ]
    },
)
"""One keep-alive session. urllib3's ``Retry`` repeats connection failures and 408/429/5xx with
back-off, honouring ``Retry-After``; a 524 (the edge gave up on a slow export) is not in the list:
asking again costs the origin another 125 s, so it fails the file, which needs a finer split."""

RETRY: Final = retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential_jitter(multiplier=5, max=120),
    retry=retry_if_exception_type(
        (niquests.exceptions.ChunkedEncodingError, niquests.exceptions.ConnectionError)
    ),
    reraise=True,
)
"""Repeats a whole request whose body broke mid-stream, up to 3 attempts."""


@RETRY
def download(file: SourceFile, run_dir: Path) -> RawFile:
    """GET ``file`` and gzip its body as sent into ``run_dir / <name>_<as_at>.gz``.

    Anything but a 200 with the expected ``Content-Type`` (``text/csv``, ``application/json``,
    ``image/*``) raises: a challenge page or an error page never lands as data. The API sends no
    ``Last-Modified`` or ``ETag``, so ``as_at`` is the response's ``Date``. The body is streamed
    into ``.part`` beside the destination, checked against ``Content-Length`` when there is one,
    and renamed, so a file in the run directory is always whole. Gzip level 1, the header stamped
    with ``as_at``.
    """
    with SESSION.get(file.url, stream=True) as resp:
        if resp.status_code != 200:
            raise ValueError(f"{file.name}: HTTP {resp.status_code} from {file.url}")
        kind: str = resp.headers.get("Content-Type") or ""
        date: str | None = resp.headers.get("Date")
        length: str | None = resp.headers.get("Content-Length")
        expected: str = {"csv": "text/csv", "json": "application/json", "image": "image/"}[
            file.format
        ]
        if not kind.startswith(expected) or date is None:
            raise ValueError(f"{file.name}: Content-Type {kind!r}, Date {date!r}; want {expected}")
        as_at: datetime = parsedate_to_datetime(date).astimezone(UTC)
        dest: Path = run_dir / f"{file.name}_{as_at:{RUN_STAMP}}.gz"
        part: Path = dest.with_name(f"{dest.name}.part")
        try:
            with (
                part.open("wb") as raw,
                gzip.GzipFile("", "wb", 1, raw, mtime=int(as_at.timestamp())) as gz,
            ):
                received: int = sum(gz.write(c) for c in resp.iter_content(CHUNK_BYTES))
        except BaseException:
            part.unlink(missing_ok=True)
            raise
    if length is not None and received != int(length):
        part.unlink()
        raise ValueError(f"{file.name}: body {received:,} B, Content-Length {length} B")
    part.rename(dest)
    return RawFile(dest, as_at)


def fetch(run_dir: Path, year: int) -> Iterator[tuple[SourceFile, Path, Status]]:
    """Get every file into ``run_dir``, yielding each as it lands; a file already there is held.

    A held file (``<name>_<stamp>.gz`` already in ``run_dir``: a resumed run) is not asked for
    again, and is read back where it names the next request. Order: ``static_files(year)``, then
    spending, one CSV per period of ``ReportingPeriods_Spending``, then every page of each of
    ``REGISTERS`` until the latest page's ``Total``, then one image per ``PartyEmblemId`` in the
    registrations pages. The first failure raises and stops the run. A ``Total`` that moves
    during a crawl (a publication mid-run) is logged: rows may then repeat or be missed, which the
    parse stage sees by deduplicating on ``ECRef`` against ``Total``.
    """

    def get(file: SourceFile) -> tuple[SourceFile, Path, Status]:
        match sorted(run_dir.glob(f"{file.name}_{_STAMP_GLOB}.gz")):
            case [held]:
                return file, held, "held"
            case []:
                return file, download(file, run_dir).path, "downloaded"
            case many:
                raise ValueError(f"{file.name}: {len(many)} copies in {run_dir}")

    def read(path: Path, schema: pl.Schema) -> pl.DataFrame:
        with gzip.open(path, "rb") as fh:
            return pl.read_json(fh, schema=schema)

    def ints(frame: pl.DataFrame, name: str) -> list[int]:
        values: list[object] = frame.to_series().drop_nulls().unique(maintain_order=True).to_list()
        if len(out := [v for v in values if isinstance(v, int)]) != len(values):
            raise TypeError(f"{name}: non-integer IDs")
        return out

    periods: Path | None = None
    for file in static_files(year):
        yield (got := get(file))
        if file.name == "ReportingPeriods_Spending":
            periods = got[1]
    if periods is None:
        raise ValueError("ReportingPeriods_Spending was not fetched")
    for period in ints(read(periods, _PERIODS), "ReportingPeriods_Spending"):
        yield get(spending(period))
    emblems: list[int] = []
    for register in REGISTERS:
        start: int = 0
        first: int | None = None
        total: int = 1
        while start < total:
            yield (got := get(search_page(register, start)))
            match read(got[1], _TOTAL)["Total"].to_list():
                case [int(total)]:
                    pass
                case other:
                    raise TypeError(f"{got[1].name}: Total {other!r}")
            if first is None:
                first = total
            elif total != first:
                logger.warning(f"{register}: Total moved from {first:,} to {total:,} mid-crawl")
            if register == "Registrations":
                emblems += ints(
                    read(got[1], _EMBLEMS).select(
                        pl.col("Result")
                        .explode()
                        .struct.field("PartyEmblems")
                        .explode()
                        .struct.field("PartyEmblemId")
                    ),
                    got[1].name,
                )
            start += PAGE_ROWS
    for emblem_id in dict.fromkeys(emblems):
        yield get(emblem(emblem_id))
