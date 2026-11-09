"""HMDA's files on ``files.ffiec.cfpb.gov``: names, URLs, the HTTP session, discovery, download.

Self-contained: nothing here comes from ``dd_scrape.bls`` (its session and retry are duplicated on
purpose, a few dozen lines). There is no listing to read: URLs are built from fixed
patterns and their existence is established by HEAD. See ``docs/hmda-extraction-plan.md``.
"""

import importlib.metadata
import os
import struct
import tempfile
import time
import zipfile
from collections.abc import Iterator
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Final, NamedTuple, Self

import niquests
from loguru import logger
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential_jitter
from urllib3 import Retry

from dd_scrape.hmda._schemas import Kind, Product

CONTACT: Final = os.environ.get("DD_SCRAPE_CONTACT", "cd@mallard.fish")
"""Sent in the User-Agent: set ``DD_SCRAPE_CONTACT`` to whoever is running this."""
USER_AGENT: Final = f"dd-scrape/{importlib.metadata.version('dd-scrape')} ({CONTACT})"
BASE: Final = "https://files.ffiec.cfpb.gov"
CACHE_ROOT: Final = Path(".cache")
"""Each run's raw downloads land in ``CACHE_ROOT / "hmda_<stamp>"``: untrusted data that only
polars ever reads."""
RUN_STAMP: Final = "%Y%m%dT%H%M%SZ"
"""ISO 8601 basic, UTC, whole seconds (as bls): run directories and raw files sort by time."""
FIRST_YEAR: Final = 2018
"""The first year of the 99-column public LAR with a header row; 2017 and earlier are other
schemas (and the 2017 pipe zips are 404 anyway), so a name before it is refused."""
LAST_YEAR: Final = 2099
"""The last year the name grammar admits (``20[0-9]{2}``): where discovery would give up."""
PRODUCTS: Final[tuple[Product, ...]] = ("snapshot", "dynamic")
DEFAULT_PRODUCTS: Final[tuple[Product, ...]] = ("snapshot",)
"""What ``defaults`` and a bare ``hmda fetch`` pull: the frozen yearly dataset."""
KINDS: Final[tuple[Kind, ...]] = ("ts", "lar")
"""Fetch order within a year: the ~200 KB TS before the ~0.7-1.5 GB LAR, so a broken setup fails
in a second, not after a gigabyte."""
POLITE_DELAY_S: Final = 0.25
"""Seconds ``SESSION`` waits before each request (no rate limit was observed in ~130 HEADs)."""
CHUNK_BYTES: Final = 1 << 20


class HmdaFile(NamedTuple):
    """One file in scope, ``hmda.<product>_<year>_<kind>`` parsed.

    The only way a name becomes a URL, a cache path or a partition.
    """

    product: Product
    year: int
    kind: Kind

    @classmethod
    def parse(cls, name: str) -> Self:
        r"""``hmda.snapshot_2025_lar`` -> ``HmdaFile("snapshot", 2025, "lar")``, or ``ValueError``.

        The grammar is ``hmda\.(snapshot|dynamic)_(20[0-9]{2})_(lar|ts)``, matched whole: the
        name is rebuilt from its parts and compared, so ``/``, ``..``, padding, a trailing newline
        and non-ASCII digits all fail, and so does a year before ``FIRST_YEAR``.
        """
        product, _, rest = name.removeprefix("hmda.").partition("_")
        year, _, kind = rest.partition("_")
        match product, kind:
            case ("snapshot" | "dynamic") as p, ("lar" | "ts") as k if (
                len(year) == 4
                and year.isascii()
                and year.isdigit()
                and FIRST_YEAR <= int(year) <= LAST_YEAR
                and name == f"hmda.{p}_{year}_{k}"
            ):
                return cls(p, int(year), k)
            case _:
                raise ValueError(
                    f"not an hmda file (hmda.<snapshot|dynamic>_<{FIRST_YEAR}..{LAST_YEAR}>_"
                    f"<lar|ts>): {name!r}"
                )

    @property
    def name(self) -> str:
        """``hmda.<product>_<year>_<kind>``: the name on the CLI, in the cache and the lake."""
        return f"hmda.{self.product}_{self.year}_{self.kind}"

    @property
    def url(self) -> str:
        """The zip's URL: pipe-delimited, never ``_csv`` (dynamic is pipe only)."""
        match self.product:
            case "snapshot":
                return (
                    f"{BASE}/static-data/snapshot/{self.year}/"
                    f"{self.year}_public_{self.kind}_pipe.zip"
                )
            case "dynamic":
                return f"{BASE}/dynamic-data/{self.year}/{self.year}_{self.kind}.zip"

    @property
    def table(self) -> str:
        """``lake.hmda.raw.<kind>``: the table holding this file's ``filename`` partition."""
        return f"lake.hmda.raw.{self.kind}"


class Run(NamedTuple):
    """One extraction: its start and the cache root ``dir`` lives in.

    The start is whole UTC seconds: every row's ``dd_extracted_at`` and the stamp of ``dir``.
    """

    extracted_at: datetime
    cache: Path

    @property
    def dir(self) -> Path:
        """Where this run's raw downloads land: ``<cache>/hmda_<stamp>``."""
        return self.cache / f"hmda_{self.extracted_at:{RUN_STAMP}}"


class ListingEntry(NamedTuple):
    """One published file as its HEAD describes it."""

    name: str
    size: int
    """``Content-Length`` of the zip."""
    modified: datetime
    """``Last-Modified`` in UTC: the upload, not the publication."""


class RawFile(NamedTuple):
    """What ``download`` returns: the gzipped member and its lineage."""

    path: Path
    """``run.dir/<name>_<stamp>.gz``: the zip's one member, its deflate stream in a gzip wrapper."""
    src_modified_at: datetime
    """The response's ``Last-Modified`` in UTC: the stamp in ``path``'s name and the gzip mtime."""


SESSION: Final = niquests.Session(
    headers={"User-Agent": USER_AGENT, "Accept-Encoding": "identity"},
    timeout=120.0,
    retries=Retry(
        total=5, backoff_factor=2, backoff_max=120, status_forcelist=(408, 429, 500, 502, 503, 504)
    ),
    hooks={
        "pre_request": [
            lambda _: time.sleep(POLITE_DELAY_S),
            lambda req: logger.info(f"{req.method} {req.url}"),
        ]
    },
)
"""HMDA's own keep-alive session. ``Accept-Encoding: identity`` so ``Content-Length`` is the size
of the bytes ``iter_content`` yields (the server never encodes, but this makes it a contract). Its
urllib3 ``Retry`` covers connection failures and 408/429/5xx, honouring ``Retry-After``; a 404 is
returned, not retried."""

RETRY: Final = retry(
    stop=stop_after_attempt(4),
    wait=wait_exponential_jitter(multiplier=5, max=120),
    retry=retry_if_exception_type(
        (
            niquests.exceptions.ChunkedEncodingError,
            niquests.exceptions.ContentDecodingError,
            niquests.exceptions.ConnectionError,
        )
    ),
    reraise=True,
)
"""Repeats a whole request whose body broke mid-stream (or whose connection ``Retry`` gave up on),
up to 4 times with jittered back-off. No Range resume: a file is about a minute."""


@RETRY
def head(name: str) -> ListingEntry | None:
    """One HEAD of the HMDA file ``name``: its size and ``Last-Modified``, or ``None`` on a 404.

    A 404 means "not published"; its own ``Last-Modified`` and ``ETag`` belong to the error page
    and are never read. Any other non-2xx raises; a 2xx without ``Content-Length`` or
    ``Last-Modified`` is a ``ValueError``. The name is checked before any request.
    """
    url: str = HmdaFile.parse(name).url
    resp: niquests.Response = SESSION.head(url, allow_redirects=True)
    if resp.status_code == 404:
        return None
    resp.raise_for_status()
    size: str | None = resp.headers.get("Content-Length")
    modified: str | None = resp.headers.get("Last-Modified")
    if size is None or modified is None:
        raise ValueError(f"{name}: HEAD {resp.status_code} without Content-Length or Last-Modified")
    return ListingEntry(name, int(size), parsedate_to_datetime(modified).astimezone(UTC))


def discover(products: tuple[Product, ...] = PRODUCTS) -> Iterator[ListingEntry]:
    """Yield every published file of ``products`` as its HEAD answers, sized and dated; no GET.

    Per product, HEAD each year's TS then LAR from ``FIRST_YEAR`` up to the first year with
    neither. Today 2018-2025 for both products: 18 HEADs each (16 files plus the two 404s). The
    order (product, year, TS before LAR) is the order ``hmda fetch`` works in.
    """
    for product in dict.fromkeys(products):
        for year in range(FIRST_YEAR, LAST_YEAR + 1):
            published: list[ListingEntry] = [
                entry
                for kind in KINDS
                if (entry := head(HmdaFile(product, year, kind).name)) is not None
            ]
            if not published:
                break
            yield from published


def defaults(products: tuple[Product, ...] = DEFAULT_PRODUCTS) -> tuple[str, ...]:
    """What a bare ``hmda fetch`` pulls: per product, its newest published year's TS, then its LAR.

    The newest year is found by HEADing the product's LAR downwards from next year (by the UTC
    clock) to the first that exists: three HEADs today (2027 and 2026 are 404, 2025 is not). A
    product with no LAR from ``FIRST_YEAR`` on is a ``ValueError``.
    """
    names: list[str] = []
    for product in dict.fromkeys(products):
        for year in range(datetime.now(UTC).year + 1, FIRST_YEAR - 1, -1):
            if head(HmdaFile(product, year, "lar").name) is not None:
                names.extend(HmdaFile(product, year, kind).name for kind in KINDS)
                break
        else:
            raise ValueError(f"no {product} LAR published from {FIRST_YEAR} on")
    return tuple(names)


@RETRY
def download(name: str, run: Run) -> RawFile:
    """GET the zip of ``name`` and rewrap its one member's deflate stream as a gzip in ``run.dir``.

    The body is spooled in ``CHUNK_BYTES`` chunks into an anonymous ``TemporaryFile`` in
    ``run.dir`` (up to ~1.52 GB of disk, no RAM; removed on close) and must be exactly
    ``Content-Length`` bytes, else ``ValueError``. ``zipfile`` then reads the central directory
    (ZIP64 and data descriptors need nothing special); the member is the one entry that is not a
    directory and not under ``__MACOSX/`` (0 or 2+ such is a ``ValueError``: its name is never
    derived, 2020 and 2021 differ), and it must be deflated and unencrypted (``ValueError``).

    A gzip file is a 10-byte header, a raw deflate stream and the CRC-32 and size mod 2**32; a
    deflated zip member is the same stream. So ``run.dir/<name>_<stamp>.gz`` is a gzip header
    (mtime = ``Last-Modified``: same body, same bytes), the member's ``compress_size`` bytes copied
    from after its local header (whose name and extra lengths are its own, not the central
    directory's), and the central directory's CRC and size: no inflate, no recompression (0.3 s
    instead of 14 s per uncompressed GB). Nothing checks the stream here: a corrupt one fails the
    sink's line pass (polars checks the deflate stream and the CRC) before the lake is opened. On
    any exception the partial ``.gz`` is deleted: the member is never on disk un-gzipped.
    """
    url: str = HmdaFile.parse(name).url
    with tempfile.TemporaryFile(dir=run.dir) as spool:
        with SESSION.get(url, stream=True).raise_for_status() as resp:
            modified: str | None = resp.headers.get("Last-Modified")
            size: str | None = resp.headers.get("Content-Length")
            if modified is None or size is None:
                raise ValueError(
                    f"{name}: HTTP {resp.status_code} without Last-Modified or Content-Length"
                )
            src_modified_at: datetime = parsedate_to_datetime(modified).astimezone(UTC)
            spooled: int = sum(spool.write(chunk) for chunk in resp.iter_content(CHUNK_BYTES))
        if spooled != int(size):
            raise ValueError(f"{name}: body {spooled:,} B, Content-Length {int(size):,} B")
        spool.seek(0)
        with zipfile.ZipFile(spool) as zf:
            match [
                m
                for m in zf.infolist()
                if not m.is_dir() and not m.filename.startswith("__MACOSX/")
            ]:
                case [member] if member.compress_type == zipfile.ZIP_DEFLATED and not (
                    member.flag_bits & 0x1
                ):
                    pass
                case [member]:
                    raise ValueError(
                        f"{name}: {member.filename} is not plain deflate (method "
                        f"{member.compress_type}, flags {member.flag_bits:#x})"
                    )
                case members:
                    raise ValueError(
                        f"{name}: expected one data member, got {[m.filename for m in members]}"
                    )
        spool.seek(member.header_offset)
        local: bytes = spool.read(30)
        match struct.unpack("<4s22xHH", local) if len(local) == 30 else ():
            case (b"PK\x03\x04", int(name_len), int(extra_len)):
                spool.seek(name_len + extra_len, os.SEEK_CUR)
            case _:
                raise ValueError(f"{name}: no local header at {member.header_offset}: {local!r}")
        dest: Path = run.dir / f"{name}_{src_modified_at:{RUN_STAMP}}.gz"
        try:
            with dest.open("wb") as gz:
                gz.write(
                    b"\x1f\x8b\x08\x00"  # magic, deflate, no flags
                    + struct.pack("<I", int(src_modified_at.timestamp()))
                    + b"\x00\xff"  # no extra flags, OS unknown
                )
                left: int = member.compress_size
                while left and (chunk := spool.read(min(CHUNK_BYTES, left))):
                    left -= gz.write(chunk)  # a short member makes a truncated gzip
                gz.write(struct.pack("<II", member.CRC, member.file_size & 0xFFFFFFFF))
        except BaseException:
            dest.unlink(missing_ok=True)
            raise
    return RawFile(dest, src_modified_at)
