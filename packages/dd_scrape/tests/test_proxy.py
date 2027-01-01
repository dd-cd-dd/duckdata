"""Through the US proxy a session goes on as if it had asked the host itself."""

import io

import niquests
import pytest
from urllib3 import HTTPHeaderDict, HTTPSConnectionPool
from urllib3.backend import LowLevelResponse
from urllib3.response import HTTPResponse

from dd_scrape import _proxy


def test_only_the_connection_knows_of_the_proxy(monkeypatch: pytest.MonkeyPatch) -> None:
    asked: list[tuple[str, str, str]] = []

    def urlopen(
        pool: HTTPSConnectionPool, method: str, url: str, headers: dict[str, str], **_: object
    ) -> HTTPResponse:
        asked.append((pool.host, url, headers.get("Cookie", "")))
        if len(asked) == 3:
            raise OSError(f"cannot reach {url}")
        answer, status = HTTPHeaderDict(), 200
        if len(asked) == 1:
            answer["Location"], status = "/home/?a=b", 302
            answer["Set-Cookie"] = "seen=1; Domain=.senate.gov; Path=/"
        return HTTPResponse(
            io.BytesIO(b""),
            headers=answer,
            status=status,
            preload_content=False,
            request_method=method,
            original_response=LowLevelResponse(method, status, 11, "", answer, None),
        )

    monkeypatch.setattr(HTTPSConnectionPool, "urlopen", urlopen)
    monkeypatch.setenv("US_PROXY", "https://proxy.test/pr0xy/")
    session = niquests.Session()
    _proxy.mount(session, "efdsearch.senate.gov")
    assert session.get("https://efdsearch.senate.gov/").url == (
        "https://efdsearch.senate.gov/home/?a=b"
    )
    assert asked == [
        ("proxy.test", "/pr0xy/efdsearch.senate.gov/", ""),
        ("proxy.test", "/pr0xy/efdsearch.senate.gov/home/?a=b", "seen=1"),
    ]
    with pytest.raises(niquests.exceptions.ConnectionError, match="<proxy token>") as e:
        session.get("https://efdsearch.senate.gov/")
    assert "pr0xy" not in repr(e.value)
