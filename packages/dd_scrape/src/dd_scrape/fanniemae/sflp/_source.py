"""Fannie Mae's SF Loan Performance API: quarters, the token gate, both sessions, download.

One request per acquisition quarter, ``GET {API_BASE}/years/{Y}/quarters/Q{n}`` with the raw token
in ``x-public-access-token``, answers ``{"lphResponse": [{"s3Uri": <presigned S3 URL>}]}``; the URL
is a zip holding one pipe-separated member (observed 2026-12-12 for 2000Q1). Every answer this
module does not recognise stops the run. The API's edge refuses networks outside the US, so the
link request can go through a proxy (``_link_response``); the token and S3 requests never do. See
``docs/sourcing/fanniemae/SFLP_single_family_loan_performance.md``.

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
from typing import Final, Literal, NamedTuple, Self, override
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

from dd_scrape._run import FAILURES, RUN_STAMP, RawFile, refused

type QuarterNumber = Literal[1, 2, 3, 4]

AUTH_URL: Final = "https://auth.pingone.com/4c2b23f9-52b1-4f8f-aa1f-1d477590770c/as/token"
"""PingOne's client-credentials endpoint for the Developer Portal's public APIs (observed: a 3600 s
bearer token, no refresh token)."""
API_BASE: Final = "https://api.fanniemae.com/v1/sf-loan-performance-data"
API_INTERVAL_S: Final = 36.0
"""At least this long between the starts of two API requests, retries included: at most 100 an
hour, the only published limit ("capped at 100 files per hour", FAQ Q17)."""
BYTES_DELAY_S: Final = 1.0
"""Seconds ``BYTES`` waits before each S3 request."""
RENEW_BEFORE_S: Final = 300.0
"""A token is renewed this long before it expires, so no request carries one about to lapse."""
TAIL_BYTES: Final = 131_072
"""The ranged GET of a zip's end: its end records and central directory, one member's worth."""
CHUNK_BYTES: Final = 1 << 20
CONTACT: Final = os.environ.get("DD_SCRAPE_CONTACT", "")
"""Appended to the User-Agent when set; no default address: the client id identifies us."""
USER_AGENT: Final = f"dd-scrape/{importlib.metadata.version('dd-scrape')}" + (
    f" ({CONTACT})" if CONTACT else ""
)
_QUARTERS: Final[dict[str, QuarterNumber]] = {"1": 1, "2": 2, "3": 3, "4": 4}
_OF_MONTH: Final[tuple[QuarterNumber, ...]] = (1, 1, 1, 2, 2, 2, 3, 3, 3, 4, 4, 4)


class Quarter(NamedTuple):
    """One acquisition quarter, ``2020Q1``: how a name becomes a URL, a cache file or a partition.

    Ordered as tuples are, so ``FIRST <= q`` reads as time.
    """

    year: int
    quarter: QuarterNumber

    @classmethod
    def parse(cls, name: str) -> Self:
        """``2020Q1`` -> ``Quarter(2020, 1)``, or ``ValueError``.

        The grammar is ``(20[0-9]{2})Q([1-4])`` from 2000Q1, matched whole: the name is rebuilt
        from its parts and compared, so a path, padding, a lower-case ``q``, a trailing newline and
        non-ASCII digits all fail.
        """
        year, _, n = name.partition("Q")
        match _QUARTERS.get(n):
            case int() as q if (
                len(year) == 4
                and year.isascii()
                and year.isdigit()
                and 2000 <= int(year) <= 2099
                and name == f"{year}Q{q}"
            ):
                return cls(int(year), q)
            case _:
                raise ValueError(f"not an acquisition quarter (2000Q1..2099Q4): {name!r}")

    @classmethod
    def of(cls, day: date) -> Self:
        """The quarter ``day`` falls in."""
        return cls(day.year, _OF_MONTH[day.month - 1])

    @property
    def name(self) -> str:
        """``2020Q1``: the source's file name, the CLI's, the cache's and the partition's."""
        return f"{self.year}Q{self.quarter}"

    @property
    def url(self) -> str:
        """The API request that answers this quarter's presigned link."""
        return f"{API_BASE}/years/{self.year}/quarters/Q{self.quarter}"


FIRST: Final = Quarter(2000, 1)
"""The first acquisition quarter Fannie Mae publishes."""


def walk(until: Quarter) -> list[Quarter]:
    """Every quarter from ``FIRST`` to ``until``, both included, in order."""
    return [
        q
        for year in range(FIRST.year, until.year + 1)
        for n in _QUARTERS.values()
        if FIRST <= (q := Quarter(year, n)) <= until
    ]


class Served(NamedTuple):
    """What the source serves for one quarter now, read from the zip's tail alone."""

    name: str
    size: int
    """The zip's bytes: the total of the tail's ``Content-Range``."""
    modified: datetime
    """The zip's ``Last-Modified`` in UTC: the upload, and the rows' ``dd_as_at_date``."""
    member: str
    member_size: int
    """The member's uncompressed bytes."""


def credentials() -> tuple[str, str]:
    """The Developer Portal app's client id and secret, from ``.env``, or ``ValueError``."""
    match os.environ.get("FANNIE_MAE_CLIENT_ID"), os.environ.get("FANNIE_MAE_CLIENT_SECRET"):
        case str(client_id), str(secret) if client_id and secret:
            return client_id, secret
        case _:
            raise ValueError("set FANNIE_MAE_CLIENT_ID and FANNIE_MAE_CLIENT_SECRET (.env)")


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
                AUTH_URL, data={"grant_type": "client_credentials"}, auth=credentials()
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
    time.sleep(BYTES_DELAY_S)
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
    retries=0,
    hooks={"pre_request": [lambda req: logger.info(scrub(f"{req.method} {req.url}"))]},
)
"""The token and link requests. No retries of its own: a retry inside urllib3 would skip
``Gate``'s spacing (its first is immediate), so ``RETRY`` repeats the whole attempt instead. The
token travels in a header, never logged; the one secret an API URL can carry is the proxy's token,
which ``scrub`` takes out of the log line."""
BYTES: Final = niquests.Session(
    headers={"User-Agent": USER_AGENT, "Accept-Encoding": "identity"},
    timeout=120.0,
    retries=0,
    hooks={"pre_request": [_log_bytes]},
)
"""The presigned S3 GETs: no auth (S3 refuses a second auth mechanism, and the token stays off
another host), no retries (urllib3 would log the signed URL), never a HEAD (SigV4 signs the
method: a HEAD on a GET URL is a 403). ``Accept-Encoding: identity`` so the body is the zip's
bytes."""

RETRY: Final = retry(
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
"""Repeats a whole ``_attempt`` (a fresh link, so never an expired URL) whose connection or body
broke, or that met a 5xx, up to 4 times with jittered back-off. A 4xx is never retried."""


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


def _link_response(url: str) -> niquests.Response:
    """``API``'s answer to a GET of ``url``, asked through ``FANNIE_MAE_PROXY`` when that is set.

    The variable holds ``infra``'s ``us_proxy`` output, ``https://<worker>/<token>/``: the Worker
    fetches ``<host>/<path>`` from the US with the same headers, the access token among them. Unset
    or empty, the request goes straight to ``url``.
    """
    proxy: str = os.environ.get("FANNIE_MAE_PROXY", "")
    return API.get(f"{proxy.rstrip('/')}/{url.removeprefix('https://')}" if proxy else url)


def _link(quarter: Quarter) -> str | None:
    """The presigned URL of ``quarter``'s zip, or ``None`` on a 404 (not published).

    The edge's empty CloudFront 400 is a ``PermissionError``; any other 4xx or 5xx raises. A 200
    must be ``{"lphResponse": [{"s3Uri": "https://..."}]}``: none or several entries, or another
    shape, is a ``ValueError`` naming the count or the keys, never the body (a quarter with two
    files must not be half-loaded).
    """
    link: niquests.Response = _link_response(quarter.url)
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


def _rewrap(uri: str, member: zipfile.ZipInfo, served: Served, dest: Path) -> None:
    """Write ``member`` of the zip at ``uri`` to ``dest`` as a gzip, from one ranged GET.

    ``Range: bytes=<local header offset>-`` must start there and carry ``served``'s total and
    ``Last-Modified``, else the object changed between requests (``ValueError``). The 30-byte local
    header is checked and its own name and extra fields skipped; ``dest`` gets a gzip header (mtime
    = ``Last-Modified``), exactly the member's ``compress_size`` deflate bytes (fewer is a
    ``ValueError``: truncated) and the central directory's CRC-32 and size mod 2**32. The rest of
    the body (a data descriptor and the central directory) is never read.
    """
    name: str = served.name
    with BYTES.get(uri, headers={"Range": f"bytes={member.header_offset}-"}, stream=True) as resp:
        start, _, total, modified = _ranged(resp, name)
        if (start, total, modified) != (member.header_offset, served.size, served.modified):
            raise ValueError(
                f"{name}: the object changed between requests (a release is being uploaded): "
                "rerun later"
            )
        chunks = resp.iter_content(CHUNK_BYTES)
        head: bytes = b""
        while len(head) < 30 and (chunk := next(chunks, b"")):
            head += chunk
        match struct.unpack_from("<4s22xHH", head) if len(head) >= 30 else ():
            case (b"PK\x03\x04", int(name_len), int(extra_len)):
                skip: int = 30 + name_len + extra_len
            case _:
                raise ValueError(f"{name}: no local header at {member.header_offset}")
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
                raise ValueError(f"{name}: the body ended {left:,} B short of the member")
            gz.write(struct.pack("<II", member.CRC, member.file_size & 0xFFFFFFFF))


@RETRY
def _attempt(name: str, into: Path | None, held: frozenset[datetime]) -> RawFile | Served | None:
    """One attempt of ``download``, whole: ``RETRY`` repeats it from a new link.

    1. The link (``_link``): ``None`` when the quarter is not published.
    2. The tail: ``Range: bytes=-TAIL_BYTES``, which must be a 206 ending at the object's end.
       ``zipfile`` reads the central directory from it alone. The member is the one entry that is
       not a directory or under ``__MACOSX/``; it must be deflated, unencrypted and named after the
       quarter, else ``ValueError``. This GET is the HEAD of the repo's change detection: a
       presigned GET URL cannot be HEADed.
    3. ``Served`` if ``into`` is ``None`` (a listing) or the ``Last-Modified`` is in ``held``
       (the stamps of the uploads the lake holds of the quarter).
    4. Else the body (``_rewrap``) into ``into/<name>_<as_at>.gz``, deleted again on any
       exception. No inflate, no spool: only compressed bytes reach the disk, and a corrupt stream
       fails the sink's line pass.
    """
    uri: str | None = _link(Quarter.parse(name))
    if uri is None:
        return None
    with BYTES.get(uri, headers={"Range": f"bytes=-{TAIL_BYTES}"}, stream=True) as resp:
        first, last, total, modified = _ranged(resp, name)
        tail: bytes = resp.content or b""  # a 206 of at most TAIL_BYTES: _ranged refused a 200
    if last != total - 1 or len(tail) != last - first + 1:
        raise ValueError(f"{name}: a tail of {len(tail):,} B for bytes {first}-{last}/{total}")
    with zipfile.ZipFile(_Tail(tail, first)) as zf:
        match [
            m for m in zf.infolist() if not m.is_dir() and not m.filename.startswith("__MACOSX/")
        ]:
            case [member] if (
                member.compress_type == zipfile.ZIP_DEFLATED
                and not member.flag_bits & 0x1
                and member.filename.startswith(name)
            ):
                pass
            case [member]:
                raise ValueError(
                    f"{name}: {member.filename} is not a plain deflated {name}* member (method "
                    f"{member.compress_type}, flags {member.flag_bits:#x})"
                )
            case members:
                raise ValueError(
                    f"{name}: expected one data member, got {[m.filename for m in members]}"
                )
    served: Served = Served(name, total, modified, member.filename, member.file_size)
    logger.info(
        f"{name}: {member.filename}, {member.compress_size:,} B deflated of "
        f"{member.file_size:,} B, zip {total:,} B uploaded {modified:%Y-%m-%dT%H:%M:%SZ}"
    )
    if into is None or modified in held:
        return served
    dest: Path = into / f"{name}_{modified:{RUN_STAMP}}.gz"
    try:
        _rewrap(uri, member, served, dest)
    except BaseException:
        dest.unlink(missing_ok=True)
        raise
    return RawFile(dest, modified)


def download(name: str, into: Path | None, *, held: frozenset[datetime]) -> RawFile | Served | None:
    """The file of the quarter ``name`` as a gzip in ``into``, or ``None`` if it is not published.

    ``Served`` alone, no body asked for, where ``into`` is ``None`` or the upload served is one of
    ``held``. Every failure is a ``PermissionError`` where the source refused us and an ``OSError``
    where not, and quotes neither a presigned URL's signature nor the proxy's token.
    """
    try:
        return _attempt(name, into, held)
    except FAILURES as e:
        raise (PermissionError if refused(e) else OSError)(
            scrub(re.sub(r"\?[^\s'\"<>]*", "?<signature>", f"{type(e).__name__}: {e}"))
        ) from None
