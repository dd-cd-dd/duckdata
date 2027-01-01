"""Fannie Mae's SFLP: what each mode asks for and lands, what a missing quarter means, and what a
failure may quote."""

import http
import io
import json
import re
import zipfile
from collections.abc import Callable
from datetime import UTC, datetime
from email.utils import format_datetime
from pathlib import Path
from typing import Final, override

import niquests
import polars as pl
import pytest
from niquests.adapters import HTTPAdapter
from niquests.models import PreparedRequest
from urllib3.response import HTTPResponse

from dd_scrape._run import Landed, RawFile, Run
from dd_scrape.fanniemae.sflp import COLUMNS, DATASET, _lake, _source
from dd_scrape.fanniemae.sflp._source import Quarter
from duckdata import AS_AT_DATE, SOURCED_AT

type Lake = Callable[[str], pl.DataFrame]

MEMBER: Final = (
    "|".join("032020" if c == "monthly_reporting_period" else "" for c in COLUMNS) + "\r\n"
).encode() * 2
FIRST, SECOND = (datetime(2026, month, 24, 12, 0, 0, tzinfo=UTC) for month in (7, 10))
"""The ``Last-Modified`` of two releases of ``2020Q1``."""
RUNS: Final = [datetime(2026, 12, day, 8, 0, 0, tzinfo=UTC) for day in range(1, 5)]


class Portal(HTTPAdapter):
    """The token endpoint, the API, which lists ``2020Q1`` alone, and the bucket it links."""

    def __init__(self) -> None:
        super().__init__()
        self.modified: datetime = FIRST
        self.failing: tuple[str, int, dict[str, str]] = ("", 0, {})
        """Hosts whose URL holds the first answer the status and headers, with no body."""
        self.asked: list[str] = []
        """``link`` or the ``Range`` of every request but those for a token."""

    @override
    def send(self, request: PreparedRequest, *args: object, **kwargs: object) -> niquests.Response:
        assert isinstance(request.url, str)
        assert request.headers is not None
        url: str = request.url
        status, headers, body = 200, dict[str, str](), b""
        if url == _source.AUTH_URL:
            token = {"access_token": "t0ken", "token_type": "Bearer", "expires_in": 3600}
            body = json.dumps(token).encode()
        else:
            span = str(request.headers.get("Range", "link"))
            self.asked.append(span)
            if self.failing[0] and self.failing[0] in url:
                _, status, headers = self.failing
            elif span != "link":
                with zipfile.ZipFile(buf := io.BytesIO(), "w", zipfile.ZIP_DEFLATED) as zf:
                    zf.writestr("2020Q1.csv", MEMBER)
                whole = buf.getvalue()
                found = re.fullmatch(r"bytes=([0-9]*)-([0-9]*)", span)
                assert found is not None
                start = int(found[1]) if found[1] else max(0, len(whole) - int(found[2]))
                status, body = 206, whole[start:]
                headers = {
                    "Content-Range": f"bytes {start}-{len(whole) - 1}/{len(whole)}",
                    "Last-Modified": format_datetime(self.modified, usegmt=True),
                }
            elif url.endswith("/years/2020/quarters/Q1"):
                link = "https://bucket.test/2020Q1.zip?X-Amz-Signature=s1gned"
                body = json.dumps({"lphResponse": [{"s3Uri": link}]}).encode()
            else:
                status = 404
        raw = HTTPResponse(
            body=io.BytesIO(body), headers=headers, status=status, preload_content=False,
            reason=http.HTTPStatus(status).phrase, decode_content=False, request_method="GET",
        )  # fmt: skip
        return self.build_response(request, raw)


@pytest.fixture
def portal(monkeypatch: pytest.MonkeyPatch, naps: list[float]) -> Portal:
    """A ``Portal`` in place of the network, credentials set, and no proxy."""
    adapter = Portal()
    for session in (_source.API, _source.BYTES):
        monkeypatch.setitem(session.adapters, "https://", adapter)
    monkeypatch.setenv("FANNIE_MAE_CLIENT_ID", "id")
    monkeypatch.setenv("FANNIE_MAE_CLIENT_SECRET", "secret")
    for name in ("US_PROXY", "FANNIE_MAE_PROXY"):
        monkeypatch.delenv(name, raising=False)
    return adapter


def started(at: datetime, cache: Path) -> Run:
    run = Run(at, cache)
    run.dir("fanniemae.sflp").mkdir(parents=True)
    return run


def test_each_mode_downloads_what_it_should(portal: Portal, lake: Lake, tmp_path: Path) -> None:
    """A link and the zip's tail tell the upload served; only one not held costs the body."""
    one, two, three, four = (started(at, tmp_path) for at in RUNS)
    [task] = DATASET.tasks(("2020Q1",))
    tail, body, landed = f"bytes=-{_source.TAIL_BYTES}", "bytes=0-", [Landed(_lake.TABLE, 2)]

    def asked() -> list[str]:
        spans = [*portal.asked]
        portal.asked.clear()
        return spans

    assert task.scrape(one, "if-changed") == landed
    assert asked() == ["link", tail, body]
    assert task.scrape(two, "if-changed") == []
    assert asked() == ["link", tail]
    portal.modified = SECOND
    assert task.scrape(two, "if-changed") == landed
    portal.modified = FIRST  # an older upload that the lake holds
    assert task.scrape(three, "if-changed") == []
    assert task.scrape(four, "from-scratch") == landed
    assert lake(
        f"select filename, dd_effective_date::varchar, {AS_AT_DATE}, {SOURCED_AT}, count(*) "  # noqa: S608
        f"from {_lake.TABLE} group by all order by {SOURCED_AT}"
    ).rows() == [
        ("2020Q1", "2020-07-01", upload, run.sourced_at, 2)
        for upload, run in ((FIRST, one), (SECOND, two), (FIRST, four))
    ]
    # another quarter is another unit, which the same run may land
    (src := tmp_path / "member.csv").write_bytes(MEMBER)
    assert [_lake.sink_file("2020Q2", RawFile(src, FIRST), one.sourced_at)] == landed
    # a row short of a field lands nothing: polars alone would pad it
    src.write_bytes(MEMBER + MEMBER[1:])
    with pytest.raises(ValueError, match=r"of 4 rows, 1 have not 114 fields"):
        _lake.sink_file("2020Q1", RawFile(src, SECOND), three.sourced_at)


def test_a_quarter_not_listed_is_nothing_new_only_while_its_release_may_be_due(
    portal: Portal, tmp_path: Path
) -> None:
    run = started(RUNS[0], tmp_path)  # in 2026Q4
    for name in ("2026Q2", "2026Q3", "2026Q4"):
        quarter = Quarter.parse(name)
        assert _lake.scrape(quarter, run, "from-scratch") == []
    for name in ("2026Q1", "2027Q1"):
        with pytest.raises(LookupError, match=f"{name}: the API lists no file"):
            _lake.scrape(Quarter.parse(name), run, "from-scratch")
    walked = [t.name for t in DATASET.tasks(())]
    assert walked[:5] == ["2000Q1", "2000Q2", "2000Q3", "2000Q4", "2001Q1"]
    now = datetime.now(UTC)
    assert walked[-1] == f"{now.year}Q{(now.month + 2) // 3}"
    assert DATASET.subset is not None
    for token in ("1999Q4", "2020q1", "2020Q5", "2020", "../2020Q1"):
        with pytest.raises(ValueError, match="not an acquisition quarter"):
            DATASET.subset.check(token)


@pytest.mark.parametrize(
    "failure",
    [
        (("bucket.test", 403, {}), PermissionError, 2),
        (("bucket.test", 503, {}), OSError, 8),  # four attempts, each with a new link
        (("proxy.test", 429, {}), PermissionError, 1),
        (("proxy.test", 400, {"x-cache": "Error from cloudfront"}), PermissionError, 1),
    ],
)
def test_a_failure_quotes_no_secret_and_a_refusal_is_asked_once(
    portal: Portal,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    logs: list[str],
    failure: tuple[tuple[str, int, dict[str, str]], type[OSError], int],
) -> None:
    failing, error, requests = failure
    monkeypatch.setenv("FANNIE_MAE_PROXY", "https://proxy.test/pr0xy/")
    portal.failing = failing
    into: Path = started(RUNS[0], tmp_path).dir("fanniemae.sflp")
    with pytest.raises(OSError, match=str(failing[1])) as e:
        _source.download(Quarter(2020, 1), into, held=frozenset())
    assert type(e.value) is error
    assert len(portal.asked) == requests
    assert not list(into.iterdir())
    for text in (repr(e.value), *logs):
        assert not re.search("s1gned|pr0xy|t0ken|secret", text), text
