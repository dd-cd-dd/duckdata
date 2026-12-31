"""Requests through the project's US proxy, for hosts that refuse networks elsewhere.

``US_PROXY`` (``.env``) is the base URL of the ``us-proxy`` Worker (``infra/README.md``), its token
the last part of the path: it fetches ``<base>/<host>/<path>`` as ``https://<host>/<path>``. Where
it is not set, as on a US network, requests go straight to the host. ``FANNIE_MAE_PROXY``, its
first name, is read too.

``mount`` is all a scraper needs. Its session asks for the source's own addresses and only the
connection goes to the proxy, so what a session does by address goes on as if there were none:
cookies, those of ``Domain=.senate.gov`` included, relative redirects, which the Worker hands back
unfollowed, and the URLs in logs and errors, which never hold the token.
"""

import os
from collections.abc import Callable
from typing import Final, override
from urllib.parse import urlsplit

import niquests
from niquests.adapters import HTTPAdapter
from niquests.models import PreparedRequest
from urllib3 import HTTPConnectionPool, HTTPSConnectionPool

_NAMES: Final = ("US_PROXY", "FANNIE_MAE_PROXY")


def _base() -> str:
    """The proxy's base URL without its last slash, ``""`` where none is set."""
    return next((base for name in _NAMES if (base := os.environ.get(name, ""))), "").rstrip("/")


def through(url: str) -> str:
    """The address that ``url``, an ``https://`` one, is asked for at: it may hold the token."""
    base: str = _base()
    return f"{base}/{url.removeprefix('https://')}" if base else url


def scrub(text: str) -> str:
    """``text`` without the proxy's token: for logs and messages."""
    token: str = urlsplit(_base()).path.strip("/")
    return text.replace(token, "<proxy token>") if token else text


def _scrubbed[**P, R](send: Callable[P, R]) -> Callable[P, R]:
    """``send``, its errors scrubbed: urllib3 quotes the path it asked for."""

    def scrubbed(*args: P.args, **kwargs: P.kwargs) -> R:
        try:
            return send(*args, **kwargs)
        except niquests.exceptions.RequestException as e:
            failed = type(e)(scrub(str(e)), request=e.request)
        raise failed  # outside the except, or it would carry the first as its context

    return scrubbed


class UsProxy(HTTPAdapter):
    """niquests' own adapter, its connections and paths the proxy's."""

    send = _scrubbed(HTTPAdapter.send)

    @override
    def get_connection(
        self, url: str, proxies: dict[str, str] | None = None
    ) -> HTTPConnectionPool | HTTPSConnectionPool:
        return super().get_connection(through(url), proxies)

    @override
    def request_url(self, request: PreparedRequest, proxies: dict[str, str] | None) -> str:
        path: str = super().request_url(request, proxies)
        host: str = urlsplit(request.url or "").netloc
        return f"{urlsplit(base).path}/{host}{path}" if (base := _base()) else path


def mount(session: niquests.Session, *hosts: str) -> None:
    """Send ``session``'s requests to ``hosts`` through the proxy, where one is set.

    Without urllib3's retries, whatever the session's: it logs the path of a request it repeats.
    """
    for host in hosts:
        session.mount(f"https://{host}/", UsProxy())
