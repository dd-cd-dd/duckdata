"""The one request every part of the RCL crawl makes, and how a response is held in the cache.

See ``docs/sourcing/orcl/RCL_register_of_consultant_lobbyists.md``.
"""

import gzip
import re
from collections.abc import Mapping
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Final, NamedTuple
from urllib.parse import unquote

import niquests
from loguru import logger
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exception,
    wait_exponential_jitter,
)

from dd_scrape._run import RUN_STAMP

SITE: Final = "https://orcl.my.site.com"
"""The Registrar's Salesforce site: index page, current register, search directory, profiles."""
FILE_HOST: Final = "https://orcl.file.force.com/"
"""The host of the bulk CSVs: the only index links downloaded."""
LOGIN: Final = f"{SITE}/CLR_Login_Page?".encode()
"""Where a listed client whose profile is not public redirects to."""
INDEX: Final = "CLR_Annual_Returns_Downloads"
"""The index page's path on ``SITE``, and the name of its cached copy."""
CSV_NAME: Final = re.compile(
    r"(?:(Quarter (?:One|Two|Three|Four) [0-9]{4})|([0-9]{4} yearly report)"
    r"|ORCL-CurrentRegister[0-9]{4})"
)
"""A bulk CSV's name without ``.csv``: a quarter's returns, a yearly register file or the current
register. The response names the file, so nothing else may become a path."""

SESSION: Final = niquests.Session(
    headers={"Accept-Encoding": "identity"},
    timeout=90.0,
    hooks={"pre_request": [lambda req: logger.debug(f"{req.method} {req.url}")]},
)
"""Shared by every thread, with niquests' own User-Agent. ``request`` does the retrying."""


class Response(NamedTuple):
    body: bytes
    """A redirect to ``LOGIN``: the address it redirects to."""
    as_at: datetime
    """``Last-Modified`` where sent, else ``Date``, in UTC."""
    file: str
    """The ``Content-Disposition`` file name, percent-decoded, ``""`` where none is sent."""


class TransientError(OSError):
    """A 408, a 5xx or an HTML page cut short: worth asking for again."""

    def __init__(self, what: str, after: str = "") -> None:
        super().__init__(what)
        self.after: float = float(after) if after.isdigit() else 0.0
        """The seconds its ``Retry-After`` asks for."""


class ThrottledError(TransientError, PermissionError):
    """A 429: a refusal (``dd_scrape._run.refused``) once it outlasts the attempts."""


@retry(
    stop=stop_after_attempt(4),
    wait=wait_exponential_jitter(multiplier=5, max=120)
    + wait_exception(lambda e: e.after if isinstance(e, TransientError) else 0.0),
    retry=retry_if_exception_type(
        (
            TransientError,
            niquests.exceptions.ChunkedEncodingError,
            niquests.exceptions.ConnectionError,
            niquests.exceptions.Timeout,
        )
    ),
    before_sleep=lambda state: logger.warning(
        f"{state.outcome and state.outcome.exception()!r}; again in {state.upcoming_sleep:.0f} s"
    ),
    reraise=True,
)
def request(url: str, form: Mapping[str, str] | None = None) -> Response:
    """GET ``url``, or POST ``form`` to it: a 200, or a redirect to ``LOGIN``.

    A 403, or a 429 that lasts, is a ``PermissionError``, any other status a ``ValueError``; both
    are final. The register sends no ``Content-Length``, so a page that does not end in ``</html>``
    is how a cut one shows.
    """
    resp: niquests.Response = SESSION.request(
        "GET" if form is None else "POST",
        url,
        data=None if form is None else dict(form),
        allow_redirects=False,
    )
    status: int = resp.status_code or 0
    if status in (408, 429) or status >= 500:
        raise (ThrottledError if status == 429 else TransientError)(
            f"{url}: HTTP {status}", resp.headers.get("Retry-After") or ""
        )
    body: bytes = resp.content or b""
    if status != 200:
        body = (resp.headers.get("Location") or "").encode()
        if not body.startswith(LOGIN):
            raise (PermissionError if status == 403 else ValueError)(
                f"{url}: HTTP {status} {body.decode()}"
            )
    elif (resp.headers.get("Content-Type") or "").startswith(
        "text/html"
    ) and not body.rstrip().endswith(b"</html>"):
        raise TransientError(f"{url}: {len(body):,} B of HTML that does not end in </html>")
    named: re.Match[str] | None = re.search(
        r'filename="?([^";]+)"?', resp.headers.get("Content-Disposition") or ""
    )
    stamp: str = resp.headers.get("Last-Modified") or resp.headers.get("Date") or ""
    return Response(
        body,
        parsedate_to_datetime(stamp).astimezone(UTC),
        unquote(named[1]) if named else "",
    )


def hold(into: Path, name: str, resp: Response) -> None:
    """Write ``resp.body`` to ``into/<name>_<as_at>.gz``, renamed from ``.part`` once whole."""
    dest: Path = into / f"{name}_{resp.as_at:{RUN_STAMP}}.gz"
    dest.parent.mkdir(exist_ok=True)
    part: Path = dest.with_name(f"{dest.name}.part")
    part.write_bytes(gzip.compress(resp.body, 1))
    part.replace(dest)
