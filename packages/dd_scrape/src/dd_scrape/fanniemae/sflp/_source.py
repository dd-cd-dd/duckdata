"""Fannie Mae's SF Loan Performance API: quarters, the token gate, both sessions, download.

One request per acquisition quarter (``_link``) answers the presigned S3 URL of a zip holding one
pipe-separated member. Every answer this module does not recognise stops the run. The API's edge
refuses networks outside the US, so the link request can go through a proxy; the token and S3
requests never do. See ``docs/sourcing/fanniemae/SFLP_single_family_loan_performance.md``.

Self-contained: its own sessions and retry, nothing from another source. Imports nothing from
``_lake``, which imports this.
"""

import importlib.metadata
import io
import json
import math
import os
import re
import struct
import time
import zipfile
from datetime import UTC, date, datetime
from email.utils import parsedate_to_datetime
from itertools import chain
from pathlib import Path
from typing import Final, NamedTuple, Self, override
from urllib.parse import urlsplit

import niquests
from loguru import logger
from niquests.auth import AuthBase
from niquests.models import PreparedRequest
from tenacity import (
    retry,
    retry_if_exception,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential_jitter,
)

from dd_scrape._run import FAILURES, RUN_STAMP, Listed, RawFile, refused

AUTH_URL: Final = "https://auth.pingone.com/4c2b23f9-52b1-4f8f-aa1f-1d477590770c/as/token"
API_INTERVAL_S: Final = 36.0
"""At most 100 requests an hour, as the only published limit is 100 files an hour (FAQ Q17)."""
RENEW_BEFORE_S: Final = 300.0
"""So no request carries a token about to lapse."""
TAIL_BYTES: Final = 131_072
"""Enough for a zip's end records and the central directory of its one member."""
CONTACT: Final = os.environ.get("DD_SCRAPE_CONTACT", "")
"""Appended to the User-Agent when set; no default address: the client id identifies us."""
USER_AGENT: Final = f"dd-scrape/{importlib.metadata.version('dd-scrape')}" + (
    f" ({CONTACT})" if CONTACT else ""
)


class Quarter(NamedTuple):
    """One acquisition quarter, ``2020Q1``: how a name becomes a URL, cache file or partition."""

    year: int
    quarter: int

    @classmethod
    def parse(cls, name: str) -> Self:
        """``2020Q1`` -> ``Quarter(2020, 1)``, or ``ValueError``: it goes into a URL and a path."""
        if (m := re.fullmatch(r"(20[0-9]{2})Q([1-4])", name)) is None:
            raise ValueError(f"not an acquisition quarter (2000Q1..2099Q4): {name!r}")
        return cls(int(m[1]), int(m[2]))

    @property
    def name(self) -> str:
        """``2020Q1``: the source's file name, the CLI's, the cache's and the partition's."""
        return f"{self.year}Q{self.quarter}"


def walk(day: date) -> list[Quarter]:
    """Every quarter from 2000Q1, the first published, to the one ``day`` falls in."""
    until = Quarter(day.year, (day.month + 2) // 3)
    return [
        q
        for year in range(2000, until.year + 1)
        for n in range(1, 5)
        if (q := Quarter(year, n)) <= until
    ]


class Gate(AuthBase):
    """``API``'s auth: the token, renewed when due, and the spacing of API requests.

    The one mutable object here, as a renewing credential must be. The token is minted through
    ``API`` with the client's own basic auth, which overrides this one, so minting does not recurse.
    A token answer of any other shape is a ``ValueError`` naming its keys, never its body; the token
    never enters a message.
    """

    def __init__(self) -> None:
        self.value: str = ""
        self.renew_at: float = -math.inf
        """``time.monotonic()`` from which a new token is minted before the next request."""
        self.last: float = -math.inf
        """``time.monotonic()`` at the start of the previous API request."""

    @override
    def __call__(self, r: PreparedRequest) -> PreparedRequest:
        if time.monotonic() >= self.renew_at:
            resp: niquests.Response = API.post(
                AUTH_URL,
                data={"grant_type": "client_credentials"},
                auth=(os.environ["FANNIE_MAE_CLIENT_ID"], os.environ["FANNIE_MAE_CLIENT_SECRET"]),
            ).raise_for_status()
            match json.loads(resp.content or b"null"):
                case {"access_token": str(value), "token_type": "Bearer", "expires_in": int(lasts)}:
                    self.value, self.renew_at = value, time.monotonic() + lasts - RENEW_BEFORE_S
                    logger.info(f"token renewed (expires in {lasts} s)")
                case dict() as answer:
                    raise ValueError(
                        f"the token answer has keys {sorted(map(str, answer))}, not "
                        "access_token, token_type Bearer and expires_in"
                    )
                case _:
                    raise ValueError("the token answer is not a JSON object")
        if (wait := self.last + API_INTERVAL_S - time.monotonic()) > 0:
            time.sleep(wait)
        self.last = time.monotonic()
        if r.headers is None:
            raise ValueError(f"{r.method} {r.url}: a request without headers")
        r.headers["x-public-access-token"] = self.value
        return r


def scrub(text: str) -> str:
    """``text`` without the proxy's token (the path of ``FANNIE_MAE_PROXY``): for logs, messages."""
    token: str = urlsplit(os.environ.get("FANNIE_MAE_PROXY", "")).path.strip("/")
    return text.replace(token, "<proxy token>") if token else text


def _log_bytes(req: PreparedRequest | niquests.Response) -> None:
    """``BYTES``'s ``pre_request`` hook: the polite delay, then the request minus its signature.

    The query of a presigned URL is its signature, so it is logged as ``?<signature>``.
    """
    time.sleep(1.0)
    url = urlsplit(req.url or "")
    ranged: str | bytes | None = (
        req.headers.get("Range")
        if isinstance(req, PreparedRequest) and req.headers is not None
        else None
    )
    logger.info(f"{req.method} {url.scheme}://{url.netloc}{url.path}?<signature> Range: {ranged!s}")


API: Final = niquests.Session(
    headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
    auth=Gate(),
    timeout=60.0,
    retries=0,  # urllib3's first retry is immediate, which would skip Gate's spacing
    hooks={"pre_request": [lambda req: logger.info(scrub(f"{req.method} {req.url}"))]},
)
"""Logs its URLs whole but for the proxy's token: ours travels in a header."""
BYTES: Final = niquests.Session(
    # identity: the body must be the zip's own bytes
    headers={"User-Agent": USER_AGENT, "Accept-Encoding": "identity"},
    timeout=120.0,
    retries=0,  # urllib3 would log the signed URL
    hooks={"pre_request": [_log_bytes]},
)
"""Without ``API``'s auth: S3 refuses a second mechanism, and the token stays off another host."""


class _Tail(io.BytesIO):
    """The last bytes of a remote zip at their true offsets.

    ``zipfile`` reads only its end records and central directory; a seek before them is a
    ``ValueError``.
    """

    def __init__(self, tail: bytes, offset: int) -> None:
        super().__init__(tail)
        self.offset: int = offset

    @override
    def seek(self, pos: int, whence: int = 0, /) -> int:
        return super().seek(pos - self.offset if whence == 0 else pos, whence) + self.offset

    @override
    def tell(self) -> int:
        return super().tell() + self.offset


def _ranged(resp: niquests.Response, name: str) -> tuple[int, int, int, datetime]:
    """``(first, last, total, Last-Modified)`` of a 206, or raise.

    A 4xx or 5xx raises ``HTTPError``; anything else (a 200 ignored the Range) is a ``ValueError``.
    """
    resp.raise_for_status()
    span: str = resp.headers.get("Content-Range") or ""
    modified: str | None = resp.headers.get("Last-Modified")
    found: re.Match[str] | None = re.fullmatch(r"bytes ([0-9]+)-([0-9]+)/([0-9]+)", span)
    if resp.status_code != 206 or found is None or modified is None:
        raise ValueError(
            f"{name}: HTTP {resp.status_code}, Content-Range {span!r}, Last-Modified "
            f"{modified!r}: not the byte range asked for"
        )
    return (
        int(found[1]),
        int(found[2]),
        int(found[3]),
        parsedate_to_datetime(modified).astimezone(UTC),
    )


def _link(quarter: Quarter) -> str | None:
    """The presigned URL of ``quarter``'s zip, or ``None`` on a 404 (not published).

    The edge's empty CloudFront 400 is a ``PermissionError``; any other 4xx or 5xx raises. A 200
    must be ``{"lphResponse": [{"s3Uri": "https://..."}]}``: none or several entries, or another
    shape, is a ``ValueError`` naming the count or the keys, never the body (a quarter with two
    files must not be half-loaded).
    """
    url: str = (
        f"https://api.fanniemae.com/v1/sf-loan-performance-data/years/{quarter.year}"
        f"/quarters/Q{quarter.quarter}"
    )
    if proxy := os.environ.get("FANNIE_MAE_PROXY", "").rstrip("/"):
        # infra's us_proxy, https://<worker>/<token>/, fetches <host>/<path> from the US
        url = f"{proxy}/{url.removeprefix('https://')}"
    link: niquests.Response = API.get(url)
    if link.status_code == 404:
        return None
    if (
        link.status_code == 400
        and not link.content
        and (link.headers.get("x-cache") or "").startswith("Error from cloudfront")
    ):
        raise PermissionError(
            "api.fanniemae.com's edge refused this network (HTTP 400, empty, x-cache: Error from "
            "cloudfront): set FANNIE_MAE_PROXY (.env) or run from a US network; "
            "docs/sourcing/fanniemae/SFLP_single_family_loan_performance.md"
        )
    link.raise_for_status()
    match json.loads(link.content or b"null"):
        case {"lphResponse": [{"s3Uri": str(uri)}]} if uri.startswith("https://"):
            return uri
        case {"lphResponse": list(entries)}:
            raise ValueError(
                f"{quarter.name}: lphResponse holds {len(entries)} entries, not one with an "
                "https s3Uri"
            )
        case dict() as answer:
            raise ValueError(f"{quarter.name}: a link answer with keys {sorted(map(str, answer))}")
        case _:
            raise ValueError(f"{quarter.name}: a link answer that is not a JSON object")


def _rewrap(uri: str, member: zipfile.ZipInfo, served: Listed, dest: Path) -> None:
    """Write ``member`` of the zip at ``uri`` to ``dest`` as a gzip, from one ranged GET.

    ``Range: bytes=<local header offset>-`` must start there and carry ``served``'s total and
    ``Last-Modified``, else the object changed between requests (``ValueError``). The 30-byte local
    header is checked and its own name and extra fields skipped; ``dest`` gets a gzip header (mtime
    = ``Last-Modified``), exactly the member's ``compress_size`` deflate bytes (fewer is a
    ``ValueError``: truncated) and the central directory's CRC-32 and size mod 2**32. The rest of
    the body (a data descriptor and the central directory) is never read.
    """
    with BYTES.get(uri, headers={"Range": f"bytes={member.header_offset}-"}, stream=True) as resp:
        start, _, total, modified = _ranged(resp, served.name)
        if (start, total, modified) != (member.header_offset, served.size, served.modified):
            raise ValueError(
                f"{served.name}: the object changed between requests (a release is being "
                "uploaded): rerun later"
            )
        chunks = resp.iter_content(1 << 20)
        head: bytes = b""
        while len(head) < 30 and (chunk := next(chunks, b"")):
            head += chunk
        match struct.unpack_from("<4s22xHH", head) if len(head) >= 30 else ():
            case (b"PK\x03\x04", int(name_len), int(extra_len)):
                skip: int = 30 + name_len + extra_len
            case _:
                raise ValueError(f"{served.name}: no local header at {member.header_offset}")
        left: int = member.compress_size
        with dest.open("wb") as gz:
            gz.write(
                b"\x1f\x8b\x08\x00"  # magic, deflate, no flags
                + struct.pack("<I", int(modified.timestamp()))
                + b"\x00\xff"  # no extra flags, OS unknown
            )
            for piece in chain((head,), chunks):
                if skip >= len(piece):
                    skip -= len(piece)
                    continue
                left -= gz.write(memoryview(piece)[skip : skip + left])
                skip = 0
                if not left:
                    break
            if left:
                raise ValueError(f"{served.name}: the body ended {left:,} B short of the member")
            gz.write(struct.pack("<II", member.CRC, member.file_size & 0xFFFFFFFF))


# a fresh link each time, so never an expired URL; a 4xx is never retried
@retry(
    stop=stop_after_attempt(4),
    wait=wait_exponential_jitter(multiplier=5, max=120),
    retry=retry_if_exception_type(
        (
            niquests.exceptions.ChunkedEncodingError,
            niquests.exceptions.ContentDecodingError,
            niquests.exceptions.ConnectionError,
            niquests.exceptions.Timeout,
        )
    )
    | retry_if_exception(
        lambda e: (
            isinstance(e, niquests.exceptions.HTTPError)
            and e.response is not None
            and e.response.status_code in (500, 502, 503, 504)
        )
    ),
    reraise=True,
)
def _attempt(
    quarter: Quarter, into: Path | None, held: frozenset[datetime]
) -> RawFile | Listed | None:
    """One attempt of ``download``, whole.

    1. The link (``_link``): ``None`` when the quarter is not published.
    2. The tail: ``Range: bytes=-TAIL_BYTES``, which must be a 206 ending at the object's end.
       ``zipfile`` reads the central directory from it alone. The member is the one entry that is
       not a directory or under ``__MACOSX/``; it must be deflated, unencrypted and named after the
       quarter, else ``ValueError``. This GET is the HEAD of the repo's change detection: a
       presigned URL's signature covers the method, so a HEAD on it is a 403.
    3. ``Listed`` if ``into`` is ``None`` or the zip's ``Last-Modified``, the rows'
       ``dd_as_at_date``, is in ``held`` (the uploads the lake holds of the quarter).
    4. Else the body (``_rewrap``) into ``into/<name>_<as_at>.gz``, deleted again on any
       exception. No inflate, no spool: only compressed bytes reach the disk, and a corrupt stream
       fails the sink's line pass.
    """
    uri: str | None = _link(quarter)
    if uri is None:
        return None
    with BYTES.get(uri, headers={"Range": f"bytes=-{TAIL_BYTES}"}, stream=True) as resp:
        first, last, total, modified = _ranged(resp, quarter.name)
        tail: bytes = resp.content or b""  # a 206 of at most TAIL_BYTES: _ranged refused a 200
    if last != total - 1 or len(tail) != last - first + 1:
        raise ValueError(
            f"{quarter.name}: a tail of {len(tail):,} B for bytes {first}-{last}/{total}"
        )
    with zipfile.ZipFile(_Tail(tail, first)) as zf:
        match [
            m for m in zf.infolist() if not m.is_dir() and not m.filename.startswith("__MACOSX/")
        ]:
            case [member] if (
                member.compress_type == zipfile.ZIP_DEFLATED
                and not member.flag_bits & 0x1
                and member.filename.startswith(quarter.name)
            ):
                pass
            case [member]:
                raise ValueError(
                    f"{quarter.name}: {member.filename} is not a plain deflated "
                    f"{quarter.name}* member (method {member.compress_type}, "
                    f"flags {member.flag_bits:#x})"
                )
            case members:
                raise ValueError(
                    f"{quarter.name}: expected one data member, got {[m.filename for m in members]}"
                )
    served = Listed(quarter.name, total, modified, member.filename)
    logger.info(
        f"{quarter.name}: {member.filename}, {member.compress_size:,} B deflated of "
        f"{member.file_size:,} B, zip {total:,} B uploaded {modified:%Y-%m-%dT%H:%M:%SZ}"
    )
    if into is None or modified in held:
        return served
    dest: Path = into / f"{quarter.name}_{modified:{RUN_STAMP}}.gz"
    try:
        _rewrap(uri, member, served, dest)
    except BaseException:
        dest.unlink(missing_ok=True)
        raise
    return RawFile(dest, modified)


def download(
    quarter: Quarter, into: Path | None, *, held: frozenset[datetime]
) -> RawFile | Listed | None:
    """The file of ``quarter`` as a gzip in ``into``, or ``None`` if it is not published.

    ``Listed`` alone, no body asked for, where ``into`` is ``None`` or the upload served is one of
    ``held``. Every failure is a ``PermissionError`` where the source refused us and an ``OSError``
    where not, and quotes neither a presigned URL's signature nor the proxy's token.
    """
    try:
        return _attempt(quarter, into, held)
    except FAILURES as e:
        raise (PermissionError if refused(e) else OSError)(
            scrub(re.sub(r"\?[^\s'\"<>]*", "?<signature>", f"{type(e).__name__}: {e}"))
        ) from None
