"""HMDA (``dd_scrape.ffiec.hmda``): the name grammar, the spooled zip download, the streaming sink
into a real ``tmp_path`` lake (V6), ``fetch`` against it, and the ``ffiec hmda`` CLI end to end.

Offline: a fake ``files.ffiec.cfpb.gov`` (``Site``) is mounted on ``hmda.SESSION`` and serves
in-memory zips; every other URL is the 404 page, with its own ``Last-Modified``.
"""

import gzip
import hashlib
import http
import io
import zipfile
from collections.abc import Buffer, Callable
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Final, Literal, override

import duckdb
import niquests
import polars as pl
import pytest
from niquests.adapters import HTTPAdapter
from niquests.models import PreparedRequest
from urllib3.response import HTTPResponse

from dd_scrape import cli
from dd_scrape.ffiec import hmda
from duckdata import AS_AT_DATE, EFFECTIVE_DATE, LINEAGE, SOURCED_AT

type Lake = Callable[[str], pl.DataFrame]

AT: Final = datetime(2026, 11, 9, 8, 0, 0, tzinfo=UTC)
LATER: Final = datetime(2026, 11, 10, 8, 0, 0, tzinfo=UTC)
LAST_MODIFIED: Final = "Tue, 23 Jun 2026 13:29:40 GMT"
MODIFIED: Final = datetime(2026, 6, 23, 13, 29, 40, tzinfo=UTC)
LAR_2025: Final = "hmda.snapshot_2025_lar"
TS_2025: Final = "hmda.snapshot_2025_ts"


class Site(HTTPAdapter):
    """``files.ffiec.cfpb.gov`` in memory: ``files[url] = (headers, body)``; anything else is the
    HTML 404 page, whose ``Last-Modified`` and ``ETag`` are its own. A HEAD gets the headers and no
    body; ``Content-Length`` is not enforced, so a short body reaches ``download``'s own check."""

    def __init__(self) -> None:
        super().__init__()
        self.files: dict[str, tuple[dict[str, str], bytes]] = {}
        self.sent: list[tuple[str, str]] = []

    def put(self, name: str, body: bytes, modified: str = LAST_MODIFIED, **extra: str) -> None:
        headers: dict[str, str] = {"Last-Modified": modified, "Content-Length": str(len(body))}
        self.files[hmda.HmdaFile.parse(name).url] = (headers | extra, body)

    @override
    def send(self, request: PreparedRequest, *args: object, **kwargs: object) -> niquests.Response:
        assert isinstance(request.method, str)
        assert isinstance(request.url, str)
        self.sent.append((request.method, request.url))
        not_found: tuple[dict[str, str], bytes] = (
            {
                "Content-Type": "text/html",
                "Content-Length": "9",
                "Last-Modified": "Wed, 29 Oct 2025 00:00:59 GMT",
                "ETag": '"00856cd708f643dd26c0a873abb803cf:1761696059.57402"',
            },
            b"not found",
        )
        status, (headers, body) = (
            (200, self.files[request.url]) if request.url in self.files else (404, not_found)
        )
        raw = HTTPResponse(
            body=io.BytesIO(b"" if request.method == "HEAD" else body),
            headers=headers,
            status=status,
            reason=http.HTTPStatus(status).phrase,
            preload_content=False,
            decode_content=False,
            enforce_content_length=False,
            request_method=request.method,
        )
        return self.build_response(request, raw)


@pytest.fixture
def site(monkeypatch: pytest.MonkeyPatch, naps: list[float]) -> Site:
    """A fresh fake site on the real ``hmda.SESSION`` (the polite delay recorded, not slept)."""
    fake: Site = Site()
    monkeypatch.setitem(hmda.SESSION.adapters, "https://", fake)
    return fake


class Unseekable(io.RawIOBase):
    """A write-only stream ``zipfile`` cannot seek, so it writes data descriptors (GP flag bit 3),
    as every 2020+ LAR zip has."""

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
    headers (a ZIP64 extra in each local header), ``stream`` writes data descriptors."""
    out: io.BytesIO | Unseekable = Unseekable() if stream else io.BytesIO()
    with zipfile.ZipFile(out, "w", method) as zf:
        for name, data in members:
            if name.endswith("/"):
                zf.writestr(name, b"")
            else:
                with zf.open(name, "w", force_zip64=zip64) as fh:
                    fh.write(data)
    return out.buf.getvalue() if isinstance(out, Unseekable) else out.getvalue()


def lar(*rows: dict[str, str], header: tuple[str, ...] = hmda.LAR_COLUMNS) -> str:
    """A pipe LAR: ``header`` then one line per row, every unnamed cell ``1`` and the year 2025."""
    base: dict[str, str] = dict.fromkeys(hmda.LAR_COLUMNS, "1") | {"activity_year": "2025"}
    lines: list[str] = ["|".join((base | r)[c] for c in hmda.LAR_COLUMNS) for r in rows]
    return "\n".join(["|".join(header), *lines]) + "\n"


TS: Final = (
    "|".join(hmda.TS_COLUMNS)
    + "\n2025|4|549300WN576XI5QFH005|75-2945170|7|Aspire Financial, Inc.|TX|Dallas|75244|570\n"
    + '2025|4|5493001PFX3DEW7WS117|36-4148587|9|"Home Financing Center, Inc."|FL|Coral Gables|'
    + "02842|2\n"
    + "2025|4|254900KXU3FHXTSV7Z07||9|A\\C Aibonite\u00f1a Cr\ufffddito|PR||66086-0219|0\n"
)
"""A transmittal sheet: an RFC-quoted name (2021 has one), a backslash and U+FFFD in a name, empty
tax id and city, and zips with leading zeros and ZIP+4."""
WEIRD: Final = {
    "derived_msa_md": "99999",
    "county_code": "06071",
    "census_tract": "06071010100",
    "combined_loan_to_value_ratio": "36.2800000000000011",
    "interest_rate": "Exempt",
    "rate_spread": "NA",
    "reverse_mortgage": "1111",
    "discount_points": "",
    "income": "-12252",
    "debt_to_income_ratio": "20%-<30%",
    "total_units": "5-24",
    "applicant_age": ">74",
    "applicant_ethnicity_2": "",
    "aus_5": "",
    "loan_amount": "275000.0",
}
"""Cells that must land verbatim: leading zeros, float noise, sentinels, ranges, empty slots."""


def started(tmp_path: Path, at: datetime = AT) -> hmda.Run:
    run = hmda.Run(at, tmp_path / ".cache")
    run.dir("ffiec.hmda").mkdir(parents=True)
    return run


def sink(tmp_path: Path, name: str, text: str, at: datetime = AT) -> int:
    """Gzip ``text`` and sink it as ``name``, sourced ``at`` from upload ``MODIFIED`` (or ``at``
    when later, so a later run's rows are a later upload's)."""
    (src := tmp_path / f"{name}.gz").write_bytes(gzip.compress(text.encode()))
    return hmda.replace_file_partition(name, src, as_at=MODIFIED if at == AT else at, sourced_at=at)


def publish_years(site: Site, last: int, products: tuple[hmda.Product, ...]) -> None:
    for product in products:
        for year in range(2018, last + 1):
            for kind in hmda.KINDS:
                site.put(hmda.HmdaFile(product, year, kind).name, f"{product}{year}{kind}".encode())


@pytest.mark.parametrize(
    ("name", "url"),
    [
        pytest.param(
            LAR_2025,
            "https://files.ffiec.cfpb.gov/static-data/snapshot/2025/2025_public_lar_pipe.zip",
            id="snapshot-lar",
        ),
        pytest.param(
            "hmda.dynamic_2024_ts",
            "https://files.ffiec.cfpb.gov/dynamic-data/2024/2024_ts.zip",
            id="dynamic-ts",
        ),
    ],
)
def test_names_build_the_published_urls(name: str, url: str) -> None:
    assert hmda.HmdaFile.parse(name).url == url


@pytest.mark.parametrize(
    "name",
    [
        pytest.param("hmda.snapshot_2017_lar", id="year-before-2018"),  # another schema
        pytest.param("hmda.oneyear_2024_lar", id="unknown-product"),
        pytest.param("hmda.snapshot_2025_panel", id="unknown-kind"),
        pytest.param("snapshot_2025_lar", id="no-prefix"),
        pytest.param("hmda.snapshot_2025_lar\n", id="trailing-newline"),
        pytest.param("hmda.snapshot_2025_lar/../x", id="path-trick"),
        pytest.param("hmda.snapshot_20250_lar", id="padded-year"),
        pytest.param("hmda.snapshot_\uff12\uff10\uff12\uff15_lar", id="fullwidth-digits"),
    ],
)
def test_the_name_grammar_is_matched_whole(name: str) -> None:
    with pytest.raises(ValueError, match="not an hmda file"):
        hmda.HmdaFile.parse(name)


def test_the_column_tuples_are_the_observed_headers() -> None:
    """The md5s of the header lines ``docs/sourcing/ffiec/HMDA_home_mortgage_disclosure_act.md``
    records."""
    assert [
        hashlib.md5(("|".join(c) + "\n").encode(), usedforsecurity=False).hexdigest()
        for c in (hmda.LAR_COLUMNS, hmda.LAR_2018_COLUMNS)
    ] == ["9ff21ad929e77eff917d560c7becce88", "7d4d025e977167916d2ae6b59b2043fb"]


MEMBER: Final = lar({}, WEIRD).encode()


@pytest.mark.parametrize(
    "body",
    [
        zipped(("2025_public_lar_pipe.txt", MEMBER)),
        # every 2018+ LAR member is past 4 GiB: ZIP64 sizes, and 2020+ data descriptors
        zipped(("2021_public_lar_psv.txt", MEMBER), zip64=True, stream=True),
        # the 2018 snapshot TS layout: a __MACOSX/ directory and its ._ resource fork
        zipped(
            ("2018_public_ts_pipe.txt", MEMBER),
            ("__MACOSX/", b""),
            ("__MACOSX/._2018_public_ts_pipe.txt", b"\x00\x05\x16\x07junk"),
        ),
    ],
    ids=["plain", "zip64-data-descriptor", "macosx-junk"],
)
def test_download_gzips_the_one_member(site: Site, tmp_path: Path, body: bytes) -> None:
    site.put(LAR_2025, body)
    run: hmda.Run = started(tmp_path)
    got: hmda.RawFile = hmda.download(LAR_2025, run)
    assert got == hmda.RawFile(run.dir("ffiec.hmda") / f"{LAR_2025}_20260623T132940Z.gz", MODIFIED)
    assert gzip.decompress(got.path.read_bytes()) == MEMBER
    assert list(run.dir("ffiec.hmda").iterdir()) == [got.path]  # the spool is gone
    assert site.sent == [("GET", hmda.HmdaFile.parse(LAR_2025).url)]
    # the same upload is the same bytes, whichever run downloads it
    assert hmda.download(LAR_2025, started(tmp_path, LATER)).path.read_bytes() == (
        got.path.read_bytes()
    )


@pytest.mark.parametrize(
    ("body", "headers", "match"),
    [
        (zipped(("a.txt", b"x"), ("b.txt", b"y")), {}, r"\['a.txt', 'b.txt'\]"),
        (zipped(("a.txt", b"x"), method=zipfile.ZIP_STORED), {}, r"not plain deflate \(method 0"),
        (zipped(("a.txt", b"x")), {"Content-Length": "999999"}, "Content-Length 999,999"),
    ],
    ids=["two-members", "stored", "short-body"],
)
def test_download_refuses_what_it_cannot_rewrap_and_leaves_nothing(
    site: Site, tmp_path: Path, body: bytes, headers: dict[str, str], match: str
) -> None:
    site.put(LAR_2025, body, **headers)
    run: hmda.Run = started(tmp_path)
    with pytest.raises(ValueError, match=match):
        hmda.download(LAR_2025, run)
    assert list(run.dir("ffiec.hmda").iterdir()) == []
    assert len(site.sent) == 1  # not retried


@pytest.mark.parametrize("field", ["crc", "body"])
def test_a_corrupt_member_is_found_by_the_sink_before_the_lake(
    site: Site, lake: Lake, tmp_path: Path, field: Literal["crc", "body"]
) -> None:
    """``download`` copies the deflate stream unchecked; the sink's line pass inflates it all and
    checks the CRC before opening the lake, so the partition and the snapshots stay as they were."""
    body: bytes = zipped(
        ("2025_public_lar_pipe.txt", lar(*({"lei": str(i)} for i in range(500))).encode())
    )
    cd: int = body.index(b"PK\x01\x02")  # the central directory's entry: its CRC is at +16
    site.put(
        LAR_2025,
        body[: cd + 16] + bytes([body[cd + 16] ^ 1]) + body[cd + 17 :]
        if field == "crc"
        else body[:200] + bytes(b ^ 0x55 for b in body[200:260]) + body[260:],
    )
    count: int = lake("from lake.snapshots()").height
    raw: hmda.RawFile = hmda.download(LAR_2025, started(tmp_path))
    with pytest.raises(OSError, match=r"corrupt (gzip|deflate) stream"):
        hmda.replace_file_partition(LAR_2025, raw.path, as_at=raw.as_at, sourced_at=AT)
    assert lake("from lake.snapshots()").height == count
    assert hmda.partition_as_at(LAR_2025) is None


def test_sink_lands_every_value_verbatim_and_stamped(lake: Lake, tmp_path: Path) -> None:
    """LAR text cells verbatim, the TS's quoted and odd text, and the 2018 snapshot's
    ``loan_to_value_ratio`` header and literal ``""`` cells read as the empty string the other
    years write. ``dd_effective_date`` is March 1 after the file's year (the filing deadline)."""
    assert sink(tmp_path, LAR_2025, lar(WEIRD, {"lei": "B"})) == 2
    assert sink(tmp_path, TS_2025, TS) == 3
    q2018: dict[str, str] = {"activity_year": "2018", "discount_points": '""'}
    na2018: dict[str, str] = {"activity_year": "2018", "discount_points": "NA"}
    assert (
        sink(tmp_path, "hmda.snapshot_2018_lar", lar(q2018, na2018, header=hmda.LAR_2018_COLUMNS))
        == 2
    )
    assert lake("from lake.raw.ffiec.hmda.lar where lei = '1' and activity_year = 2025").row(
        0, named=True
    ) == {
        **dict.fromkeys(hmda.LAR_COLUMNS, "1"),
        "activity_year": 2025,
        **WEIRD,
        "filename": LAR_2025,
        EFFECTIVE_DATE: date(2026, 3, 1),
        AS_AT_DATE: MODIFIED,
        SOURCED_AT: AT,
    }
    assert lake(
        f"select discount_points, combined_loan_to_value_ratio, {EFFECTIVE_DATE} "  # noqa: S608
        "from lake.raw.ffiec.hmda.lar where activity_year = 2018 order by all"
    ).rows() == [("", "1", date(2019, 3, 1)), ("NA", "1", date(2019, 3, 1))]
    assert lake(
        "select * exclude (filename, dd_effective_date, dd_as_at_date, dd_sourced_at) "
        "from lake.raw.ffiec.hmda.ts order by lar_count desc"
    ).rows() == [
        (2025, "4", "549300WN576XI5QFH005", "75-2945170", "7", "Aspire Financial, Inc.", "TX",
         "Dallas", "75244", 570),
        (2025, "4", "5493001PFX3DEW7WS117", "36-4148587", "9", "Home Financing Center, Inc.", "FL",
         "Coral Gables", "02842", 2),
        (2025, "4", "254900KXU3FHXTSV7Z07", "", "9", "A\\C Aibonite\u00f1a Cr\ufffddito", "PR", "",
         "66086-0219", 0),
    ]  # fmt: skip


@pytest.mark.parametrize(
    "text",
    [
        pytest.param(lar({}).replace("lei", "legal_entity_id", 1), id="renamed-column"),
        # the 2018 rename is for exactly the 2018 header, not any header with the substring
        pytest.param(
            lar({}).replace("combined_loan_to_value_ratio", "loan_to_value_ratio|x", 1),
            id="extra-column-after-ltv-rename",
        ),
        pytest.param(TS, id="ts-where-a-lar-is-due"),
    ],
)
def test_sink_refuses_drifted_headers_before_the_lake(tmp_path: Path, text: str) -> None:
    """No lake fixture: refused before the sink attaches one."""
    with pytest.raises(ValueError, match=r"columns .* != expected"):
        sink(tmp_path, LAR_2025, text)


def test_sink_refuses_naive_stamps_before_the_lake(tmp_path: Path) -> None:
    (src := tmp_path / "x.gz").write_bytes(gzip.compress(lar({}).encode()))
    with pytest.raises(ValueError, match="naive"):
        hmda.replace_file_partition(
            LAR_2025, src, as_at=MODIFIED.replace(tzinfo=None), sourced_at=AT
        )


def test_sink_replaces_only_its_partition_and_rolls_back_whole(
    lake: Lake, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Snapshot and dynamic of one year coexist (same effective date, own upload). A row of another
    year or with a field too few or too many (polars alone would pad a short row with ``""``) is
    refused by the line pass; a failed cast or a count mismatch rolls back the delete and the
    insert: the previous partitions and the snapshot count stay as they were."""
    dynamic: str = "hmda.dynamic_2025_lar"
    assert sink(tmp_path, dynamic, lar({}, {}, {})) == 3
    assert sink(tmp_path, LAR_2025, lar({}, {})) == 2
    held: pl.DataFrame = lake("from lake.raw.ffiec.hmda.lar order by filename")
    assert sink(tmp_path, TS_2025, TS) == 3
    count: int = lake("from lake.snapshots()").height
    for year in ("2024", '"2025"'):
        with pytest.raises(ValueError, match=r"of 2 rows, 0 .* and 1 are not activity_year 2025"):
            sink(tmp_path, LAR_2025, lar({}, {"activity_year": year}), LATER)
    full: str = lar({}).splitlines()[1]
    for row in (
        full.rsplit("|", 1)[0],
        full + "|1",
        full.replace("|1|", '|"1|1"|', 1),  # a pipe inside quotes: not in any file seen
    ):
        with pytest.raises(ValueError, match=r"of 2 rows, 1 have not 99 fields and 0 are not"):
            sink(tmp_path, LAR_2025, lar({}) + row + "\n", LATER)
    with pytest.raises(duckdb.InvalidInputException):
        sink(tmp_path, TS_2025, TS.replace("|570\n", "|NA\n"), LATER)
    with monkeypatch.context() as mp:
        mp.setattr(pl, "len", lambda: pl.lit(5))  # the independent count disagrees
        with pytest.raises(ValueError, match=r"wrote \[\(1,\)\], counted 5"):
            sink(tmp_path, LAR_2025, lar({}), LATER)
    assert lake("from lake.snapshots()").height == count
    assert lake("from lake.raw.ffiec.hmda.lar order by filename").equals(held)
    assert hmda.partition_as_at(TS_2025) == MODIFIED
    assert sink(tmp_path, LAR_2025, lar({"lei": "new"}), LATER) == 1
    assert lake(
        f"select filename, lei, {', '.join(LINEAGE)}, count(*) "  # noqa: S608
        "from lake.raw.ffiec.hmda.lar group by all order by all"
    ).rows() == [
        (dynamic, "1", date(2026, 3, 1), MODIFIED, AT, 3),
        (LAR_2025, "new", date(2026, 3, 1), LATER, LATER, 1),
    ]


def test_fetch_downloads_only_when_the_served_upload_differs(
    site: Site, lake: Lake, tmp_path: Path
) -> None:
    """Never sunk: GET, no HEAD. The same upload again: one HEAD, no write. Another upload
    (equality, not "newer"): HEAD then GET. ``force``: GET, no HEAD. A partition holding two
    uploads is no one upload: GET. Gone from the site: an error."""
    ts_zip: bytes = zipped(("2025_public_ts_pipe.txt", TS.encode()))
    site.put(TS_2025, ts_zip)
    url: str = hmda.HmdaFile.parse(TS_2025).url
    first: hmda.Run = started(tmp_path)
    r: hmda.FetchResult = hmda.fetch(first, TS_2025)
    gz: Path = first.dir("ffiec.hmda") / f"{TS_2025}_20260623T132940Z.gz"
    assert r == hmda.FetchResult(
        TS_2025, "downloaded", MODIFIED, gz.stat().st_size, 3, "lake.raw.ffiec.hmda.ts"
    )
    assert site.sent == [("GET", url)]
    assert hmda.partition_as_at("hmda.dynamic_2025_ts") is None  # its own partition only

    site.sent.clear()
    count: int = lake("from lake.snapshots()").height
    run: hmda.Run = started(tmp_path, LATER)
    assert hmda.fetch(run, TS_2025) == r._replace(status="unchanged", bytes=0, rows=0)
    assert site.sent == [("HEAD", url)]
    assert list(run.dir("ffiec.hmda").iterdir()) == []
    assert lake("from lake.snapshots()").height == count

    site.sent.clear()
    earlier: datetime = datetime(2025, 11, 21, 18, 27, 51, tzinfo=UTC)
    site.put(TS_2025, ts_zip, "Fri, 21 Nov 2025 18:27:51 GMT")
    r = hmda.fetch(run, TS_2025)
    assert (r.status, r.as_at, r.rows) == ("downloaded", earlier, 3)
    assert site.sent == [("HEAD", url), ("GET", url)]
    assert hmda.partition_as_at(TS_2025) == earlier

    for force in (True, False):
        site.sent.clear()
        if not force:
            lake(f"update lake.raw.ffiec.hmda.ts set {AS_AT_DATE} = now() where lar_count = 0")  # noqa: S608
            assert hmda.partition_as_at(TS_2025) is None
        assert hmda.fetch(run, TS_2025, force=force).status == "downloaded"
        assert site.sent == [("GET", url)]

    site.files.clear()
    site.sent.clear()
    with pytest.raises(FileNotFoundError, match="404"):
        hmda.fetch(run, TS_2025)
    assert site.sent == [("HEAD", url)]


def test_fetch_on_a_lake_without_v6_fails_before_any_request(
    site: Site, lake: Lake, tmp_path: Path
) -> None:
    lake("drop table lake.raw.ffiec.hmda.lar")
    with pytest.raises(duckdb.CatalogException, match="lar"):
        hmda.fetch(started(tmp_path), LAR_2025, force=True)
    assert site.sent == []


def test_bare_fetch_sinks_every_published_file_and_exits_1_on_a_failure(
    site: Site, lake: Lake, logs: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    """``ffiec hmda fetch`` through discovery, download and sink: TS before LAR within a year, one
    run directory whose stamp is every row's ``dd_sourced_at``, a broken zip logged and skipped and
    the files after it still fetched."""
    published: list[hmda.HmdaFile] = [
        hmda.HmdaFile(p, y, k)
        for p, last in (("snapshot", 2018), ("dynamic", 2019))
        for y in range(2018, last + 1)
        for k in hmda.KINDS
    ]
    for f in published:
        text: str = (
            TS.replace("2025|", f"{f.year}|")
            if f.kind == "ts"
            else lar(
                {"activity_year": str(f.year)},
                header=hmda.LAR_2018_COLUMNS
                if f.name == "hmda.snapshot_2018_lar"
                else hmda.LAR_COLUMNS,
            )
        )
        site.put(f.name, zipped(("member.txt", text.encode())))
    site.put("hmda.dynamic_2018_lar", zipped(("a.txt", b"x"), ("b.txt", b"y")))
    with pytest.raises(SystemExit, match=r"^1 of 6 files failed: hmda\.dynamic_2018_lar$"):
        cli.app(["ffiec", "hmda", "fetch"])
    sunk: list[str] = [f.name for f in published if f.name != "hmda.dynamic_2018_lar"]
    out: list[str] = capsys.readouterr().out.splitlines()
    assert [line.split()[:3] for line in out] == [
        [n, "downloaded", "2026-06-23T13:29:40Z"] for n in sunk
    ]
    (run_dir,) = Path(".cache/raw/ffiec/hmda").iterdir()
    assert sorted(p.name for p in run_dir.iterdir()) == sorted(
        f"{n}_20260623T132940Z.gz" for n in sunk
    )
    rows: pl.DataFrame = lake(
        "select filename, count(*) as n, any_value(dd_sourced_at) as s "
        "from lake.raw.ffiec.hmda.lar group by all union all by name "
        "select filename, count(*) as n, any_value(dd_sourced_at) as s "
        "from lake.raw.ffiec.hmda.ts group by all order by filename"
    )
    assert rows.select("filename", "n").rows() == sorted(
        (n, 3 if n.endswith("_ts") else 1) for n in sunk
    )
    assert rows["s"].dt.strftime(hmda.RUN_STAMP).unique().to_list() == [run_dir.name]
    assert f"run directory {run_dir}" in logs  # progress and failures: the log, not stdout
    assert any(line.startswith("hmda.dynamic_2018_lar: ValueError(") for line in logs)


type Calls = list[tuple[str, Path, bool]]


@pytest.fixture
def calls(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Calls:
    """``hmda.fetch`` faked (recording ``(name, run.dir("ffiec.hmda"), force)``) and the cwd a
    fresh directory: what the CLI selects, without a lake."""
    recorded: Calls = []

    def fetch(run: hmda.Run, name: str, *, force: bool = False) -> hmda.FetchResult:
        recorded.append((name, run.dir("ffiec.hmda"), force))
        return hmda.FetchResult(
            name, "downloaded", MODIFIED, 10, 5, hmda.HmdaFile.parse(name).table
        )

    monkeypatch.setattr(hmda, "fetch", fetch)
    monkeypatch.chdir(tmp_path)
    return recorded


def test_fetch_selects_by_product_and_year_in_discovery_order_or_by_name(
    calls: Calls, site: Site
) -> None:
    publish_years(site, 2025, hmda.PRODUCTS)
    argv: list[str] = ["--year", "2024", "--year", "2023", "--year", "2024"]
    argv += ["--product", "dynamic", "--product", "snapshot", "--product", "dynamic"]
    cli.app(
        ["ffiec", "hmda", "fetch", *argv, "--force", "--cache", "c"], result_action="return_value"
    )
    assert [n for n, *_ in calls] == [
        f"hmda.{p}_{y}_{k}"
        for p in ("dynamic", "snapshot")
        for y in (2023, 2024)
        for k in ("ts", "lar")
    ]
    assert {(d.parent, f) for _, d, f in calls} == {(Path("c/raw/ffiec/hmda"), True)}
    assert {m for m, _ in site.sent} == {"HEAD"}
    calls.clear()
    site.sent.clear()
    cli.app(
        ["ffiec", "hmda", "fetch", LAR_2025, "hmda.dynamic_2018_ts", LAR_2025],
        result_action="return_value",
    )
    assert [(n, f) for n, _, f in calls] == [(LAR_2025, False), ("hmda.dynamic_2018_ts", False)]
    assert site.sent == []  # names are taken as given: no discovery


@pytest.mark.parametrize(
    ("argv", "message"),
    [
        ([LAR_2025, "hmda.oneyear_2024_lar"], "not an hmda file"),
        ([LAR_2025, "--year", "2025"], "not with --product or --year"),
        ([LAR_2025, "--product", "dynamic"], "not with --product or --year"),
        (["--product", "dynamic", "--year", "2017", "--year", "2026"], "no HMDA files selected"),
    ],
    ids=["bad-name", "name-and-year", "name-and-product", "no-such-year"],
)
def test_fetch_usage_errors_start_no_run(
    calls: Calls, site: Site, argv: list[str], message: str
) -> None:
    publish_years(site, 2025, hmda.PRODUCTS)
    with pytest.raises(SystemExit, match=message):
        cli.app(["ffiec", "hmda", "fetch", *argv])
    assert calls == []
    # names are checked before any request; only a --product/--year selection discovers
    assert {m for m, _ in site.sent} == ({"HEAD"} if argv[0].startswith("--") else set())
    assert not Path(".cache").exists()


def test_discover_lists_up_to_the_first_unpublished_year_and_exits_1_on_a_failed_product(
    site: Site, logs: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    """A year counts as published if either file is (a TS ahead of its LAR is listed); the first
    year with neither ends the product, so a later file is never asked for. Dates are the file's,
    never the 404 page's; a HEAD without its headers fails its product and not the others, and the
    files that product listed before it are already printed."""
    publish_years(site, 2019, ("snapshot",))
    publish_years(site, 2018, ("dynamic",))
    site.put("hmda.snapshot_2020_ts", b"a TS ahead of its LAR")
    site.put("hmda.snapshot_2022_lar", b"after a gap: never reached")
    site.files[hmda.HmdaFile.parse("hmda.dynamic_2019_ts").url] = ({}, b"")
    with pytest.raises(SystemExit, match=r"^1 of 2 listings failed: dynamic$"):
        cli.app(["ffiec", "hmda", "discover"])
    out: list[str] = capsys.readouterr().out.splitlines()
    assert out[0] == f"{'hmda.snapshot_2018_ts':<25} {14:>15,} B  2026-06-23 13:29:40 +0000"
    assert [line.split()[0] for line in out] == [
        *(f"hmda.snapshot_{y}_{k}" for y in (2018, 2019) for k in ("ts", "lar")),
        "hmda.snapshot_2020_ts",
        "hmda.dynamic_2018_ts",
        "hmda.dynamic_2018_lar",
    ]
    assert {line.split()[-3] for line in out} == {"2026-06-23"}
    assert [m for m, _ in site.sent] == ["HEAD"] * 11  # snapshot 2018-2021, dynamic 2018 + 2019 TS
    assert [line for line in logs if not line.startswith("HEAD https://")] == [
        next(line for line in logs if line.startswith("dynamic listing: ValueError("))
    ]
