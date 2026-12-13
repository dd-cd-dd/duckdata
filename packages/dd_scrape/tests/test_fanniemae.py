"""Fannie Mae SFLP (``dd_scrape.fanniemae.sflp``): the quarter grammar, the token gate and its
spacing, the tail-and-range download, the streaming sink into a real ``tmp_path`` lake (V25),
``fetch`` against it, and the ``fanniemae sflp`` CLI end to end.

Offline: a fake source (``Source``) is mounted on both ``sflp.API`` and ``sflp.BYTES`` and plays
PingOne's token endpoint, the API's link answers and S3's ranged GETs over in-memory zips. A
``Fault`` queued for a request kind rewrites the next reply of that kind.
"""

import gzip
import hashlib
import http
import io
import json
import re
import struct
import time
import zipfile
from collections.abc import Buffer, Callable
from datetime import UTC, date, datetime, tzinfo
from pathlib import Path
from typing import Final, Literal, NamedTuple, Self, override
from urllib.parse import urlsplit

import duckdb
import niquests
import polars as pl
import pytest
from niquests.adapters import HTTPAdapter
from niquests.models import PreparedRequest
from urllib3.response import HTTPResponse

from dd_scrape import cli
from dd_scrape._run import FetchResult, RawFile, Run
from dd_scrape.fanniemae import sflp
from duckdata import AS_AT_DATE, EFFECTIVE_DATE, SOURCED_AT

type Lake = Callable[[str], pl.DataFrame]
type Kind = Literal["token", "link", "tail", "body"]

AT: Final = datetime(2026, 11, 9, 8, 0, 0, tzinfo=UTC)
LAST_MODIFIED: Final = "Wed, 28 Oct 2026 12:00:00 GMT"
MODIFIED: Final = datetime(2026, 10, 28, 12, 0, 0, tzinfo=UTC)
MINTED: Final = "TOKENVALUE"
SIGNATURE: Final = "SECRETSIG"
PROXY: Final = "https://us-proxy.test/PROXYTOKEN/"
NOW: Final = datetime(2001, 2, 15, 9, 0, 0, tzinfo=UTC)
"""The frozen clock of the CLI tests: the walk is 2000Q1..2001Q1."""


class Reply(NamedTuple):
    status: int
    headers: dict[str, str]
    body: bytes
    enforce: bool = False
    """Enforce ``Content-Length``: a shorter body breaks mid-stream."""


type Fault = Callable[[Reply], Reply]


def s3(name: str) -> str:
    return f"https://bucket.s3.amazonaws.com/{name}.zip?X-Amz-Signature={SIGNATURE}"


class Source(HTTPAdapter):
    """PingOne, the API and S3 in memory: ``zips[quarter]`` is published, served with
    ``modified[quarter]`` (default ``LAST_MODIFIED``); any other quarter's link is a 404. A request
    of ``PROXY`` is answered as the URL after it, and recorded in ``sent`` as it was sent."""

    def __init__(self) -> None:
        super().__init__()
        self.zips: dict[str, bytes] = {}
        self.modified: dict[str, str] = {}
        self.faults: dict[Kind, list[Fault]] = {}
        self.sent: list[tuple[Kind, str, dict[str, str]]] = []
        self.mints: int = 0

    def reply(self, kind: Kind, url: str, headers: dict[str, str]) -> Reply:
        match kind:
            case "token":
                self.mints += 1
                token = {"access_token": MINTED, "token_type": "Bearer", "expires_in": 3600}
                return Reply(200, {"Content-Type": "application/json"}, json.dumps(token).encode())
            case "link":
                year, _, q = url.removeprefix(f"{sflp.API_BASE}/years/").split("/")
                if (name := f"{year}{q}") not in self.zips:
                    return Reply(404, {"Content-Type": "application/json"}, b"{}")
                body: bytes = json.dumps({"lphResponse": [{"s3Uri": s3(name)}]}).encode()
                return Reply(200, {"Content-Type": "application/json"}, body)
            case "tail" | "body":
                name = urlsplit(url).path.strip("/").removesuffix(".zip")
                whole: bytes = self.zips[name]
                spec: str = headers["Range"].removeprefix("bytes=")
                first: int = (
                    max(0, len(whole) - int(spec[1:])) if kind == "tail" else int(spec[:-1])
                )
                return Reply(
                    206,
                    {
                        "Content-Range": f"bytes {first}-{len(whole) - 1}/{len(whole)}",
                        "Content-Length": str(len(whole) - first),
                        "Last-Modified": self.modified.get(name, LAST_MODIFIED),
                    },
                    whole[first:],
                )

    @override
    def send(self, request: PreparedRequest, *args: object, **kwargs: object) -> niquests.Response:
        assert isinstance(request.method, str)
        assert isinstance(request.url, str)
        assert request.headers is not None
        headers: dict[str, str] = {
            k: v for k, v in request.headers.items() if isinstance(k, str) and isinstance(v, str)
        }
        url: str = request.url.replace(PROXY, "https://")
        kind: Kind = (
            "token"
            if url == sflp.AUTH_URL
            else "link"
            if url.startswith(sflp.API_BASE)
            else "tail"
            if headers.get("Range", "").startswith("bytes=-")
            else "body"
        )
        self.sent.append((kind, request.url, headers))
        reply: Reply = self.reply(kind, url, headers)
        if self.faults.get(kind):
            reply = self.faults[kind].pop(0)(reply)
        raw = HTTPResponse(
            body=io.BytesIO(reply.body),
            headers=reply.headers,
            status=reply.status,
            reason=http.HTTPStatus(reply.status).phrase,
            preload_content=False,
            decode_content=False,
            enforce_content_length=reply.enforce,
            request_method=request.method,
        )
        return self.build_response(request, raw)

    def kinds(self) -> list[Kind]:
        return [kind for kind, _, _ in self.sent]


@pytest.fixture
def source(monkeypatch: pytest.MonkeyPatch, naps: list[float]) -> Source:
    """A fresh fake on both real sessions (sleeps recorded, not slept), a fresh token gate, the
    credentials set and no proxy, whatever ``.env`` holds."""
    fake: Source = Source()
    for session in (sflp.API, sflp.BYTES):
        monkeypatch.setitem(session.adapters, "https://", fake)
    monkeypatch.setattr(sflp.API, "auth", sflp.Gate())
    monkeypatch.setenv("FANNIE_MAE_CLIENT_ID", "client")
    monkeypatch.setenv("FANNIE_MAE_CLIENT_SECRET", "secret")
    monkeypatch.delenv("FANNIE_MAE_PROXY", raising=False)
    return fake


class Frozen(datetime):
    @classmethod
    @override
    def now(cls, tz: tzinfo | None = None) -> Self:
        return cls(NOW.year, NOW.month, NOW.day, NOW.hour, tzinfo=UTC)


@pytest.fixture
def frozen(monkeypatch: pytest.MonkeyPatch) -> None:
    """The CLI's clock at ``NOW``: its walk ends at 2001Q1 and its run is stamped ``NOW``."""
    monkeypatch.setattr(sflp, "datetime", Frozen)


class Unseekable(io.RawIOBase):
    """A write-only stream ``zipfile`` cannot seek, so it writes data descriptors (flag bit 3)."""

    def __init__(self) -> None:
        super().__init__()
        self.buf: io.BytesIO = io.BytesIO()

    @override
    def writable(self) -> bool:
        return True

    @override
    def write(self, b: Buffer, /) -> int:
        return self.buf.write(b)


def zipped(
    *members: tuple[str, bytes],
    zip64: bool = False,
    stream: bool = False,
    method: int = zipfile.ZIP_DEFLATED,
) -> bytes:
    """A zip of ``members`` (a name ending in ``/`` is a directory entry); ``zip64`` forces ZIP64
    headers, ``stream`` writes data descriptors."""
    out: io.BytesIO | Unseekable = Unseekable() if stream else io.BytesIO()
    with zipfile.ZipFile(out, "w", method) as zf:
        for name, data in members:
            if name.endswith("/"):
                zf.writestr(name, b"")
            else:
                with zf.open(name, "w", force_zip64=zip64) as fh:
                    fh.write(data)
    return out.buf.getvalue() if isinstance(out, Unseekable) else out.getvalue()


def rows(*overrides: dict[str, str]) -> bytes:
    """One CRLF line of 114 pipe fields per override: empty but for a loan and its period."""
    base: dict[str, str] = dict.fromkeys(sflp.COLUMNS, "") | {
        "loan_identifier": "100023020488",
        "monthly_reporting_period": "012000",
    }
    return "".join(
        "|".join((base | o)[c] for c in sflp.COLUMNS) + "\r\n" for o in overrides
    ).encode()


def publish(source: Source, *names: str) -> None:
    for name in names:
        source.zips[name] = zipped((f"{name}.csv", rows({"loan_identifier": name})))


def started(tmp_path: Path, at: datetime = AT) -> Run:
    run: Run = Run(at, tmp_path / ".cache")
    run.dir("fanniemae.sflp").mkdir(parents=True)
    return run


def sink(tmp_path: Path, name: str, data: bytes, as_at: datetime = MODIFIED) -> int:
    (src := tmp_path / f"{name}.gz").write_bytes(gzip.compress(data))
    return sflp.replace_file_partition(name, src, as_at=as_at, sourced_at=AT)


@pytest.mark.parametrize("name", ["2000Q1", "2026Q2", "2099Q4"])
def test_the_quarter_grammar_is_matched_whole(name: str) -> None:
    assert sflp.Quarter.parse(name).name == name
    assert sflp.Quarter.parse("2020Q1").url == f"{sflp.API_BASE}/years/2020/quarters/Q1"
    for bad in (
        "1999Q4",
        "2020Q5",
        "2020q1",
        "2020Q1\n",
        "".join(chr(0xFF10 + int(d)) for d in "2020") + "Q1",  # full-width digits
        "../2020Q1",
        "2020Q01",
        "20200Q1",
    ):
        with pytest.raises(ValueError, match="not an acquisition quarter"):
            sflp.Quarter.parse(bad)
    assert sflp.walk(sflp.Quarter(2001, 2))[-6:] == [
        sflp.Quarter(2000, 1),
        sflp.Quarter(2000, 2),
        sflp.Quarter(2000, 3),
        sflp.Quarter(2000, 4),
        sflp.Quarter(2001, 1),
        sflp.Quarter(2001, 2),
    ]
    assert sflp.Quarter.of(date(2026, 12, 12)) == sflp.Quarter(2026, 4)


BIG: Final = rows({}) + b"".join(hashlib.sha256(i.to_bytes(4)).digest() for i in range(13_000))
"""A member whose zip outgrows the tail, so the central directory is read at a true offset > 0."""


@pytest.mark.parametrize(
    "body",
    [
        zipped(("2000Q1.csv", BIG)),
        zipped(("2000Q1.csv", BIG), zip64=True, stream=True),
        zipped(("__MACOSX/", b""), ("__MACOSX/._x", b"junk"), ("2000Q1.csv", BIG)),
    ],
    ids=["plain", "zip64-data-descriptor", "macosx-junk-first"],
)
def test_download_rewraps_the_member_from_a_tail_and_one_ranged_get(
    source: Source, tmp_path: Path, body: bytes
) -> None:
    source.zips["2000Q1"] = body
    offset: int = next(
        m.header_offset
        for m in zipfile.ZipFile(io.BytesIO(body)).infolist()
        if m.filename == "2000Q1.csv"
    )
    run_dir: Path = started(tmp_path).dir("fanniemae.sflp")
    got: RawFile | sflp.Served | None = sflp.download("2000Q1", run_dir, held=None)
    assert isinstance(got, RawFile)
    assert got == RawFile(run_dir / "2000Q1_20261028T120000Z.gz", MODIFIED)
    data: bytes = got.path.read_bytes()
    assert gzip.decompress(data) == BIG
    assert struct.unpack_from("<I", data, 4) == (int(MODIFIED.timestamp()),)
    assert list(run_dir.iterdir()) == [got.path]
    assert [(k, h.get("Range")) for k, _, h in source.sent] == [
        ("token", None),
        ("link", None),
        ("tail", f"bytes=-{sflp.TAIL_BYTES}"),
        ("body", f"bytes={offset}-"),
    ]
    assert source.sent[1][2]["x-public-access-token"] == MINTED
    for kind, _, headers in source.sent:
        if kind in ("tail", "body"):
            assert {"x-public-access-token", "authorization"}.isdisjoint(h.lower() for h in headers)


def flag_encrypted(body: bytes) -> bytes:
    cd: int = body.index(b"PK\x01\x02")  # the central directory entry: its flags are at +8
    return body[: cd + 8] + bytes([body[cd + 8] | 1]) + body[cd + 9 :]


GOOD: Final = zipped(("2000Q1.csv", rows({})))


def changed(reply: Reply) -> Reply:
    return reply._replace(headers=reply.headers | {"Last-Modified": "Thu, 29 Oct 2026 0:00 GMT"})


def ignored(_: Reply) -> Reply:
    """S3 ignored the Range: the whole object, a 200."""
    return Reply(200, {"Last-Modified": LAST_MODIFIED}, GOOD)


def truncated(reply: Reply) -> Reply:
    """The object ends 50 bytes into the member: a clean, short body."""
    return reply._replace(body=reply.body[:50], headers=reply.headers | {"Content-Length": "50"})


def other_shape(reply: Reply) -> Reply:
    return reply._replace(body=b'{"files": []}')


def links(n: int) -> Fault:
    body: bytes = json.dumps({"lphResponse": [{"s3Uri": s3("2000Q1")}] * n}).encode()
    return lambda reply: reply._replace(body=body)


@pytest.mark.parametrize(
    ("body", "kind", "fault", "match"),
    [
        (zipped(("2000Q1.csv", b"x"), method=zipfile.ZIP_STORED), None, None, r"\(method 0"),
        (zipped(("2000Q1.csv", b"x"), ("2000Q1b.csv", b"y")), None, None, "one data member"),
        (flag_encrypted(GOOD), None, None, r"flags 0x1\)"),
        (zipped(("2000Q2.csv", b"x")), None, None, r"not a plain deflated 2000Q1\* member"),
        (GOOD, "tail", ignored, "HTTP 200"),
        (GOOD, "body", changed, "changed between requests"),
        (GOOD, "body", truncated, "short of the member"),
        (GOOD, "link", links(0), "holds 0 entries"),
        (GOOD, "link", links(2), "holds 2 entries"),
        (GOOD, "link", other_shape, r"keys \['files'\]"),
    ],
    ids=[
        "stored",
        "two-members",
        "encrypted",
        "another-quarter",
        "range-ignored",
        "modified-between",
        "truncated",
        "no-link",
        "two-links",
        "other-shape",
    ],
)
def test_download_refuses_what_it_cannot_rewrap_and_leaves_nothing(
    source: Source,
    tmp_path: Path,
    *,
    body: bytes,
    kind: Kind | None,
    fault: Fault | None,
    match: str,
) -> None:
    source.zips["2000Q1"] = body
    if kind is not None and fault is not None:
        source.faults[kind] = [fault]
    run_dir: Path = started(tmp_path).dir("fanniemae.sflp")
    with pytest.raises(ValueError, match=match):
        sflp.download("2000Q1", run_dir, held=None)
    assert list(run_dir.iterdir()) == []
    assert source.kinds().count("link") == 1  # not retried


@pytest.mark.parametrize("field", ["crc", "body"])
def test_a_corrupt_member_is_found_by_the_line_pass_before_the_lake(
    source: Source, tmp_path: Path, field: Literal["crc", "body"]
) -> None:
    """``download`` copies the deflate stream unchecked; the sink's line pass inflates it all and
    checks the CRC before opening the lake (no lake fixture: reaching it would be a
    ``duckdb.Error``)."""
    body: bytes = zipped(
        ("2000Q1.csv", rows(*({"loan_identifier": f"{i:012d}"} for i in range(500))))
    )
    assert zipfile.ZipFile(io.BytesIO(body)).infolist()[0].compress_size > 300
    cd: int = body.index(b"PK\x01\x02")  # its CRC is at +16
    source.zips["2000Q1"] = (
        body[: cd + 16] + bytes([body[cd + 16] ^ 1]) + body[cd + 17 :]
        if field == "crc"
        else body[:100] + bytes(b ^ 0x55 for b in body[100:160]) + body[160:]
    )
    got: RawFile | sflp.Served | None = sflp.download(
        "2000Q1", started(tmp_path).dir("fanniemae.sflp"), held=None
    )
    assert isinstance(got, RawFile)
    with pytest.raises(OSError, match=r"corrupt (gzip|deflate) stream"):
        sflp.replace_file_partition("2000Q1", got.path, as_at=got.as_at, sourced_at=AT)


WEIRD: Final = {
    "loan_identifier": "000023020488",
    "seller_name": 'Say "Hi", Inc.',
    "current_actual_upb": "0.00",
    "current_loan_delinquency_status": "XX",
    "metropolitan_statistical_area": "00000",
    "loan_age": "-1",
    "position_114": "end",
}
"""Cells that must land verbatim: leading zeros, a quote, sentinels, a mask, the last field (whose
CR must be stripped)."""


def test_sink_lands_every_value_verbatim_and_stamped(lake: Lake, tmp_path: Path) -> None:
    data: bytes = rows(WEIRD, {"monthly_reporting_period": "062026", "loan_identifier": "2"})
    assert sink(tmp_path, "2000Q1", data) == 2
    got: pl.DataFrame = lake(
        "from lake.raw.fanniemae.sflp.performance order by monthly_reporting_period"
    )
    assert got.schema == sflp.SCHEMA
    assert got.row(0, named=True) == {
        **dict.fromkeys(sflp.COLUMNS, ""),
        "monthly_reporting_period": "012000",
        **WEIRD,
        "filename": "2000Q1",
        EFFECTIVE_DATE: date(2000, 7, 1),
        AS_AT_DATE: MODIFIED,
        SOURCED_AT: AT,
    }
    assert got.row(1, named=True)[EFFECTIVE_DATE] == date(2026, 10, 1)
    assert sflp.partitions() == {"2000Q1": MODIFIED}


def test_sink_refuses_ragged_rows_before_the_lake_and_bad_periods_roll_back(
    lake: Lake, tmp_path: Path
) -> None:
    """A row of 113 or 115 fields is refused by the line pass (polars alone would pad a short
    row); a period that is not MMYYYY fails in the stream and rolls back the delete: the previous
    partition and the snapshot count stay as they were."""
    assert sink(tmp_path, "2000Q1", rows({}, {})) == 2
    held: pl.DataFrame = lake("from lake.raw.fanniemae.sflp.performance")
    count: int = lake("from lake.snapshots()").height
    line: bytes = rows({})
    for ragged in (line.replace(b"|", b"", 1), line.replace(b"\r\n", b"|\r\n")):
        with pytest.raises(ValueError, match=r"of 2 rows, 1 have not 114 fields"):
            sink(tmp_path, "2000Q1", line + ragged, AT)
    with pytest.raises(duckdb.Error):
        sink(tmp_path, "2000Q1", rows({}, {"monthly_reporting_period": "132000"}), AT)
    assert lake("from lake.snapshots()").height == count
    assert lake("from lake.raw.fanniemae.sflp.performance").equals(held)
    assert sflp.partitions() == {"2000Q1": MODIFIED}


def test_fetch_downloads_only_when_the_served_upload_differs(
    source: Source, lake: Lake, tmp_path: Path
) -> None:
    """Never sunk: link, tail, body. The same upload again: link and tail, nothing written.
    Another upload (equality, not "newer"): a download. ``force``: a download. Unpublished:
    ``None``."""
    publish(source, "2000Q1")
    run: Run = started(tmp_path)
    r: FetchResult | None = sflp.fetch(run, "2000Q1", held=None)
    gz: Path = run.dir("fanniemae.sflp") / "2000Q1_20261028T120000Z.gz"
    assert r == FetchResult("2000Q1", "downloaded", MODIFIED, gz.stat().st_size, 1, sflp.TABLE)
    assert sflp.partitions() == {"2000Q1": MODIFIED}

    source.sent.clear()
    count: int = lake("from lake.snapshots()").height
    assert sflp.fetch(run, "2000Q1", held=MODIFIED) == FetchResult(
        "2000Q1", "unchanged", MODIFIED, 0, 0, sflp.TABLE
    )
    assert source.kinds() == ["link", "tail"]  # the token is reused
    assert lake("from lake.snapshots()").height == count

    gz.unlink()
    source.modified["2000Q1"] = "Mon, 26 Oct 2026 09:00:00 GMT"
    earlier: datetime = datetime(2026, 10, 26, 9, tzinfo=UTC)
    r = sflp.fetch(run, "2000Q1", held=MODIFIED)
    assert r is not None
    assert (r.status, r.as_at, r.rows) == ("downloaded", earlier, 1)
    assert sflp.partitions() == {"2000Q1": earlier}

    source.sent.clear()
    (run.dir("fanniemae.sflp") / "2000Q1_20261026T090000Z.gz").unlink()
    r = sflp.fetch(run, "2000Q1", held=earlier, force=True)
    assert r is not None
    assert r.status == "downloaded"
    assert source.kinds() == ["link", "tail", "body"]
    assert sflp.fetch(run, "2000Q2", held=None) is None


def test_bare_fetch_walks_to_the_current_quarter_and_checks_what_landed(
    source: Source, lake: Lake, frozen: None, capsys: pytest.CaptureFixture[str], logs: list[str]
) -> None:
    publish(source, "2000Q1", "2000Q2", "2000Q3")
    cli.app(["fanniemae", "sflp", "fetch"], result_action="return_value")
    out: list[str] = capsys.readouterr().out.splitlines()
    assert [line.split()[:3] for line in out[:3]] == [
        [n, "downloaded", "2026-10-28T12:00:00Z"] for n in ("2000Q1", "2000Q2", "2000Q3")
    ]
    assert out[3] == (
        "lake holds 3 quarters 2000Q1..2000Q3, uploads 2026-10-28T12:00:00Z to 2026-10-28T12:00:00Z"
    )
    assert len(out) == 4
    assert sflp.partitions() == dict.fromkeys(("2000Q1", "2000Q2", "2000Q3"), MODIFIED)
    (run_dir,) = Path(".cache/raw/fanniemae/sflp").iterdir()
    assert run_dir.name == "20010215T090000Z"
    assert lake(
        "select distinct dd_sourced_at from lake.raw.fanniemae.sflp.performance"
    ).rows() == [(NOW,)]
    assert source.kinds().count("link") == 5  # 2000Q1..2001Q1
    assert f"run directory {run_dir}" in logs
    assert not any(SIGNATURE in line or MINTED in line for line in logs)


@pytest.mark.parametrize(
    ("published", "extra", "match"),
    [
        (("2000Q1", "2000Q3"), (), r"unpublished before a published quarter: 2000Q2$"),
        (("2000Q2", "2000Q3"), (), r"^2000Q1 is not published; unpublished .*: 2000Q1$"),
        (("2000Q1",), (), r"^the latest published quarter is 2000Q1, now is 2001Q1$"),
        (("2000Q1", "2000Q2"), ("2000Q4",), r"^2000Q4 is in the lake but no longer listed"),
    ],
    ids=["gap", "no-first", "stale", "extra-partition"],
)
def test_the_listing_and_landing_checks_fail_the_run(
    source: Source,
    lake: Lake,
    frozen: None,
    tmp_path: Path,
    *,
    published: tuple[str, ...],
    extra: tuple[str, ...],
    match: str,
) -> None:
    publish(source, *published)
    for name in extra:
        sink(tmp_path, name, rows({}))
    with pytest.raises(SystemExit, match=match):
        cli.app(["fanniemae", "sflp", "fetch"])
    assert set(sflp.partitions()) == {*published, *extra}


@pytest.mark.parametrize(
    ("kind", "status", "headers", "match"),
    [
        ("token", 401, {}, "401 Client Error"),
        ("link", 429, {}, "429 Client Error"),
        ("link", 400, {"x-cache": "Error from cloudfront"}, "edge refused this network"),
        ("link", 403, {}, "403 Client Error"),
        ("tail", 403, {}, r"403 Client Error.*bucket\.s3\.amazonaws\.com/2000Q1\.zip\?<signature>"),
    ],
    ids=["token-401", "link-429", "edge-400", "link-403", "s3-403"],
)
def test_a_4xx_from_any_host_stops_the_run_before_another_request(
    source: Source,
    lake: Lake,
    frozen: None,
    logs: list[str],
    *,
    kind: Kind,
    status: int,
    headers: dict[str, str],
    match: str,
) -> None:
    publish(source, "2000Q1", "2000Q2", "2000Q3")
    source.faults[kind] = [lambda _: Reply(status, headers, b"")]
    count: int = lake("from lake.snapshots()").height
    with pytest.raises(SystemExit) as stopped:
        cli.app(["fanniemae", "sflp", "fetch"])
    message: str = str(stopped.value)
    assert message.startswith("stopped at 2000Q1 (4 quarters not attempted): ")
    assert "do not rerun until the cause is fixed" in message
    assert source.kinds()[-1] == kind  # the failing request was the last sent
    assert source.kinds().count(kind) == 1  # not retried
    assert lake("from lake.snapshots()").height == count
    for text in (message, *logs):
        assert SIGNATURE not in text
        assert MINTED not in text
    assert re.search(match, message)


def test_only_the_link_goes_through_the_proxy_and_its_token_stays_out_of_every_message(
    source: Source, lake: Lake, logs: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FANNIE_MAE_PROXY", PROXY)
    publish(source, "2000Q1")
    source.faults["link"] = [lambda r: r, lambda _: Reply(403, {}, b"")]
    cli.app(["fanniemae", "sflp", "fetch", "2000Q1"], result_action="return_value")
    assert set(sflp.partitions()) == {"2000Q1"}
    with pytest.raises(SystemExit) as stopped:
        cli.app(["fanniemae", "sflp", "fetch", "2000Q1"])
    proxied: str = f"{PROXY}{sflp.Quarter(2000, 1).url.removeprefix('https://')}"
    assert [(kind, url.startswith(PROXY)) for kind, url, _ in source.sent] == [
        ("token", False),
        ("link", True),
        ("tail", False),
        ("body", False),
        ("link", True),
    ]
    assert {url for kind, url, _ in source.sent if kind == "link"} == {proxied}
    assert all(h["x-public-access-token"] == MINTED for k, _, h in source.sent if k == "link")
    assert "403 Client Error" in str(stopped.value)
    assert "us-proxy.test/<proxy token>/api.fanniemae.com" in str(stopped.value)
    assert f"GET {proxied.replace('PROXYTOKEN', '<proxy token>')}" in logs
    assert not any("PROXYTOKEN" in text for text in (str(stopped.value), *logs))


def test_a_broken_body_is_retried_whole_with_a_fresh_link(
    source: Source, tmp_path: Path, naps: list[float]
) -> None:
    source.zips["2000Q1"] = zipped(("2000Q1.csv", BIG))
    source.faults["body"] = [lambda r: r._replace(body=r.body[: len(r.body) // 2], enforce=True)]
    run_dir: Path = started(tmp_path).dir("fanniemae.sflp")
    got: RawFile | sflp.Served | None = sflp.download("2000Q1", run_dir, held=None)
    assert isinstance(got, RawFile)
    assert gzip.decompress(got.path.read_bytes()) == BIG
    assert source.kinds() == ["token", "link", "tail", "body", "link", "tail", "body"]
    assert any(5 <= nap <= 6 for nap in naps)  # tenacity's first back-off
    assert list(run_dir.iterdir()) == [got.path]


def test_the_token_is_reused_then_renewed_and_api_requests_are_36_s_apart(
    source: Source, monkeypatch: pytest.MonkeyPatch, logs: list[str]
) -> None:
    clock: list[float] = [1000.0]
    slept: list[float] = []

    def nap(seconds: float) -> None:
        slept.append(seconds)
        clock[0] += seconds

    monkeypatch.setattr(time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(time, "sleep", nap)
    publish(source, "2000Q1")
    for _ in range(2):
        assert isinstance(sflp.download("2000Q1", None, held=None), sflp.Served)
    assert source.mints == 1
    assert slept == [1.0, 35.0, 1.0]  # S3's delay, then the API's 36 s from the previous start
    clock[0] += 3300.0  # past the renewal point, 300 s before the hour
    assert isinstance(sflp.download("2000Q1", None, held=None), sflp.Served)
    assert source.mints == 2
    assert source.kinds() == ["token", "link", "tail", "link", "tail", "token", "link", "tail"]
    assert logs.count("token renewed (expires in 3600 s)") == 2
    assert not any(MINTED in line for line in logs)


@pytest.mark.parametrize(
    ("argv", "unset", "match"),
    [
        (["2000Q1", "2020q1"], False, "not an acquisition quarter"),
        (["2000Q1"], True, "set FANNIE_MAE_CLIENT_ID and FANNIE_MAE_CLIENT_SECRET"),
    ],
    ids=["bad-name", "no-credentials"],
)
def test_usage_errors_start_no_run(
    source: Source,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    *,
    argv: list[str],
    unset: bool,
    match: str,
) -> None:
    """No lake fixture: both are refused before the lake is read."""
    monkeypatch.chdir(tmp_path)
    if unset:
        monkeypatch.delenv("FANNIE_MAE_CLIENT_SECRET")
    with pytest.raises(SystemExit, match=match):
        cli.app(["fanniemae", "sflp", "fetch", *argv])
    assert source.sent == []
    assert not Path(".cache").exists()


def test_discover_lists_published_quarters_and_exits_1_on_a_gap(
    source: Source, frozen: None, capsys: pytest.CaptureFixture[str]
) -> None:
    publish(source, "2000Q1", "2000Q2", "2000Q3")
    cli.app(["fanniemae", "sflp", "discover"], result_action="return_value")
    out: list[str] = capsys.readouterr().out.splitlines()
    size: int = len(source.zips["2000Q1"])
    member: int = len(rows({"loan_identifier": "2000Q1"}))
    assert out[0] == (
        f"2000Q1 {size:>15,} B  2026-10-28 12:00:00 +0000  2000Q1.csv  {member:>16,} B"
    )
    assert [line.split()[0] for line in out] == ["2000Q1", "2000Q2", "2000Q3"]
    assert "body" not in source.kinds()  # a listing never downloads
    del source.zips["2000Q2"]
    with pytest.raises(SystemExit, match="unpublished before a published quarter: 2000Q2"):
        cli.app(["fanniemae", "sflp", "discover"])
