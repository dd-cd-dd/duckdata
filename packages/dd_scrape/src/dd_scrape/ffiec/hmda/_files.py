"""HMDA's files on ``files.ffiec.cfpb.gov``: names, URLs, the HTTP session, discovery, download.

Self-contained: nothing here comes from ``dd_scrape.bls`` (its session and retry are duplicated on
purpose, a few dozen lines). There is no listing to read: URLs are built from fixed
patterns and their existence is established by HEAD. See
``docs/sourcing/ffiec/HMDA_home_mortgage_disclosure_act.md``.
"""

import importlib.metadata
import os
import re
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

from dd_scrape._run import RUN_STAMP, Listed, RawFile, Run
from dd_scrape.ffiec.hmda._schemas import Kind, Product
from duckdata.registry import table

USER_AGENT: Final = (
    f"dd-scrape/{importlib.metadata.version('dd-scrape')} "
    f"({os.environ.get('DD_SCRAPE_CONTACT', 'cd@mallard.fish')})"
)
FIRST_YEAR: Final = 2018
"""Files of earlier years have another schema."""
PRODUCTS: Final[tuple[Product, ...]] = ("snapshot", "dynamic")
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
        """``hmda.snapshot_2025_lar`` -> ``("snapshot", 2025, "lar")``, or ``ValueError``."""
        m = re.fullmatch(r"hmda\.(snapshot|dynamic)_(20[0-9]{2})_(lar|ts)", name)
        match m and m.groups():
            case ("snapshot" | "dynamic") as product, str(year), ("lar" | "ts") as kind if (
                int(year) >= FIRST_YEAR
            ):
                return cls(product, int(year), kind)
            case _:
                raise ValueError(
                    f"not an hmda file (hmda.<snapshot|dynamic>_<{FIRST_YEAR}..2099>_<lar|ts>): "
                    f"{name!r}"
                )

    @property
    def name(self) -> str:
        """``hmda.<product>_<year>_<kind>``: the name on the CLI, in the cache and the lake."""
        return f"hmda.{self.product}_{self.year}_{self.kind}"

    @property
    def url(self) -> str:
        """The zip's URL: pipe-delimited, never ``_csv`` (dynamic is pipe only)."""
        stem = (
            f"static-data/snapshot/{self.year}/{self.year}_public_{self.kind}_pipe"
            if self.product == "snapshot"
            else f"dynamic-data/{self.year}/{self.year}_{self.kind}"
        )
        return f"https://files.ffiec.cfpb.gov/{stem}.zip"

    @property
    def table(self) -> str:
        """``lake.raw.ffiec.hmda.<kind>``: the table holding this file's ``filename`` partition."""
        return table("raw", "ffiec.hmda", self.kind)


SESSION: Final = niquests.Session(
    # identity: Content-Length must be the size of the bytes iter_content yields
    headers={"User-Agent": USER_AGENT, "Accept-Encoding": "identity"},
    timeout=120.0,
    retries=Retry(
        total=5,
        backoff_factor=2,
        backoff_max=120,
        status_forcelist=(408, 429, 500, 502, 503, 504),
        raise_on_status=False,  # a 429 that outlasts the retries is returned, so refused sees it
    ),
    hooks={
        "pre_request": [
            lambda _: time.sleep(0.25),
            lambda req: logger.info(f"{req.method} {req.url}"),
        ]
    },
)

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
"""``SESSION`` cannot retry a body that broke mid-stream; a file is a minute, so no Range resume."""


@RETRY
def head(file: HmdaFile) -> Listed | None:
    """One HEAD of ``file``: its size and ``Last-Modified``, or ``None`` on a 404.

    A 404 means "not published"; its own ``Last-Modified`` and ``ETag`` belong to the error page
    and are never read. Any other non-2xx raises; a 2xx without ``Content-Length`` or
    ``Last-Modified`` is a ``ValueError``.
    """
    resp: niquests.Response = SESSION.head(file.url, allow_redirects=True)
    if resp.status_code == 404:
        return None
    resp.raise_for_status()
    size: str | None = resp.headers.get("Content-Length")
    modified: str | None = resp.headers.get("Last-Modified")
    if size is None or modified is None:
        raise ValueError(
            f"{file.name}: HEAD {resp.status_code} without Content-Length or Last-Modified"
        )
    return Listed(file.name, int(size), parsedate_to_datetime(modified).astimezone(UTC))


def discover(products: tuple[Product, ...] = PRODUCTS) -> Iterator[Listed]:
    """Yield every published file of ``products`` as its HEAD answers, sized and dated; no GET.

    Per product, HEAD each year's TS then LAR from ``FIRST_YEAR`` up to the first year with
    neither. Today 2018-2025 for both products: 18 HEADs each (16 files plus the two 404s). The
    order (product, year, TS before LAR) is the order ``scrape`` works in.
    """
    for product in products:
        for year in range(FIRST_YEAR, 2100):
            published: list[Listed] = [
                entry
                # the ~200 KB TS first, so a broken setup fails in a second
                for kind in ("ts", "lar")
                if (entry := head(HmdaFile(product, year, kind))) is not None
            ]
            if not published:
                break
            yield from published


@RETRY
def download(file: HmdaFile, run: Run) -> RawFile:
    """GET the zip of ``file`` and rewrap its one member's deflate stream as a gzip in the run dir.

    That directory is ``run.dir("ffiec.hmda")``, which must exist. The body is spooled in
    ``CHUNK_BYTES`` chunks into an anonymous ``TemporaryFile`` there (up to ~1.52 GB of disk, no
    RAM; removed on close) and must be exactly ``Content-Length`` bytes, else ``ValueError``.
    ``zipfile`` then reads the central directory (ZIP64 and data descriptors need nothing
    special); the member is the one entry that is not a directory and not under ``__MACOSX/`` (0
    or 2+ such is a ``ValueError``: its name is never derived, 2020 and 2021 differ), and it must
    be deflated and unencrypted (``ValueError``).

    A gzip file is a 10-byte header, a raw deflate stream and the CRC-32 and size mod 2**32; a
    deflated zip member is the same stream. So ``<name>_<stamp>.gz`` in that directory (the
    returned ``RawFile.path``, stamped with ``as_at``) is a gzip header (mtime = ``Last-Modified``:
    same body, same bytes), the member's ``compress_size`` bytes copied
    from after its local header (whose name and extra lengths are its own, not the central
    directory's), and the central directory's CRC and size: no inflate, no recompression (0.3 s
    instead of 14 s per uncompressed GB). Nothing checks the stream here: a corrupt one fails the
    sink's line pass (polars checks the deflate stream and the CRC) before the lake is opened. On
    any exception the partial ``.gz`` is deleted: the member is never on disk un-gzipped.
    """
    run_dir: Path = run.dir("ffiec.hmda")
    with tempfile.TemporaryFile(dir=run_dir) as spool:
        with SESSION.get(file.url, stream=True).raise_for_status() as resp:
            modified: str | None = resp.headers.get("Last-Modified")
            size: str | None = resp.headers.get("Content-Length")
            if modified is None or size is None:
                raise ValueError(
                    f"{file.name}: HTTP {resp.status_code} without Last-Modified or Content-Length"
                )
            as_at: datetime = parsedate_to_datetime(modified).astimezone(UTC)
            spooled: int = sum(spool.write(chunk) for chunk in resp.iter_content(CHUNK_BYTES))
        if spooled != int(size):
            raise ValueError(f"{file.name}: body {spooled:,} B, Content-Length {int(size):,} B")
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
                        f"{file.name}: {member.filename} is not plain deflate (method "
                        f"{member.compress_type}, flags {member.flag_bits:#x})"
                    )
                case members:
                    raise ValueError(
                        f"{file.name}: expected one data member, "
                        f"got {[m.filename for m in members]}"
                    )
        spool.seek(member.header_offset)
        local: bytes = spool.read(30)
        match struct.unpack("<4s22xHH", local) if len(local) == 30 else ():
            case (b"PK\x03\x04", int(name_len), int(extra_len)):
                spool.seek(name_len + extra_len, os.SEEK_CUR)
            case _:
                raise ValueError(
                    f"{file.name}: no local header at {member.header_offset}: {local!r}"
                )
        dest: Path = run_dir / f"{file.name}_{as_at:{RUN_STAMP}}.gz"
        try:
            with dest.open("wb") as gz:
                gz.write(
                    b"\x1f\x8b\x08\x00"  # magic, deflate, no flags
                    + struct.pack("<I", int(as_at.timestamp()))
                    + b"\x00\xff"  # no extra flags, OS unknown
                )
                left: int = member.compress_size
                while left and (chunk := spool.read(min(CHUNK_BYTES, left))):
                    left -= gz.write(chunk)  # a short member makes a truncated gzip
                gz.write(struct.pack("<II", member.CRC, member.file_size & 0xFFFFFFFF))
        except BaseException:
            dest.unlink(missing_ok=True)
            raise
    return RawFile(dest, as_at)
