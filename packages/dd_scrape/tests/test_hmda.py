"""HMDA (``dd_scrape.ffiec.hmda``): the name grammar, discovery by HEAD, the spooled zip download,
the streaming sink into a real ``tmp_path`` lake (V6), ``fetch`` against it, and the ``ffiec hmda``
CLI.

Offline: a fake ``files.ffiec.cfpb.gov`` (``Site``) is mounted on ``hmda.SESSION`` and serves
in-memory zips; every other URL is the 404 page, with its own ``Last-Modified``.
"""

import gzip
import hashlib
import http
import io
import re
import struct
import zipfile
from collections.abc import Buffer, Callable, Iterator
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Final, override

import duckdb
import niquests
import polars as pl
import pytest
from niquests.adapters import HTTPAdapter
from niquests.models import PreparedRequest
from urllib3.response import HTTPResponse

from dd_scrape import cli
from dd_scrape._lineage import LINEAGE_SCHEMA
from dd_scrape.ffiec import hmda
from duckdata import AS_AT_DATE, EFFECTIVE_DATE, LINEAGE, SOURCED_AT, open_lake, tables

type Lake = Callable[[str], pl.DataFrame]

AT: Final = datetime(2026, 11, 9, 8, 0, 0, tzinfo=UTC)
LATER: Final = datetime(2026, 11, 10, 8, 0, 0, tzinfo=UTC)
LAST_MODIFIED: Final = "Tue, 23 Jun 2026 13:29:40 GMT"
MODIFIED: Final = datetime(2026, 6, 23, 13, 29, 40, tzinfo=UTC)
NOT_FOUND_MODIFIED: Final = "Wed, 29 Oct 2025 00:00:59 GMT"
"""The 404 page's own ``Last-Modified``: never to be read as a file's."""
LAR_2025: Final = "hmda.snapshot_2025_lar"
TS_2025: Final = "hmda.snapshot_2025_ts"
STAMPS: Final = (hmda.FILENAME, *LINEAGE)


class Site(HTTPAdapter):
    """``files.ffiec.cfpb.gov`` in memory: ``files[url] = (headers, body)``; anything else is the
    52,452-byte HTML 404 page (here 9 bytes), whose ``Last-Modified`` and ``ETag`` are its own.

    A HEAD gets the file's headers and no body. ``Content-Length`` is whatever the headers say, not
    enforced, so a short body reaches ``download``'s own check.
    """

    def __init__(self) -> None:
        super().__init__()
        self.files: dict[str, tuple[dict[str, str], bytes]] = {}
        self.sent: list[tuple[str, str]] = []

    def put(self, name: str, body: bytes, modified: str = LAST_MODIFIED, **extra: str) -> None:
        """Publish ``body`` at ``name``'s URL with a matching ``Content-Length``."""
        headers: dict[str, str] = {"Last-Modified": modified, "Content-Length": str(len(body))}
        self.files[hmda.HmdaFile.parse(name).url] = (headers | extra, body)

    @override
    def send(self, request: PreparedRequest, *args: object, **kwargs: object) -> niquests.Response:
        assert isinstance(request.method, str)
        assert isinstance(request.url, str)
        self.sent.append((request.method, request.url))
        status, (headers, body) = (
            (200, self.files[request.url])
            if request.url in self.files
            else (
                404,
                (
                    {
                        "Content-Type": "text/html",
                        "Content-Length": "9",
                        "Last-Modified": NOT_FOUND_MODIFIED,
                        "ETag": '"00856cd708f643dd26c0a873abb803cf:1761696059.57402"',
                    },
                    b"not found",
                ),
            )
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
    """A fresh fake site on the real ``hmda.SESSION`` (its hooks and headers are exercised; the
    polite delay is recorded by ``naps``, not slept)."""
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


def zipped(*members: tuple[str, bytes], zip64: bool = False, stream: bool = False) -> bytes:
    """A deflated zip of ``members`` (a name ending in ``/`` is a directory entry); ``zip64``
    forces ZIP64 headers, ``stream`` writes through an unseekable file (data descriptors)."""
    out: io.BytesIO | Unseekable = Unseekable() if stream else io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, data in members:
            if name.endswith("/"):
                zf.writestr(name, b"")
            else:
                with zf.open(name, "w", force_zip64=zip64) as fh:
                    fh.write(data)
    return out.buf.getvalue() if isinstance(out, Unseekable) else out.getvalue()


def stored(*members: tuple[str, bytes]) -> bytes:
    """A zip whose members are stored, not deflated: no deflate stream to rewrap."""
    out: io.BytesIO = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_STORED) as zf:
        for name, data in members:
            zf.writestr(name, data)
    return out.getvalue()


def lar(*rows: dict[str, str], header: tuple[str, ...] = hmda.LAR_COLUMNS) -> str:
    """A pipe LAR: ``header`` then one line per row, every unnamed cell ``1`` and the year 2025."""
    base: dict[str, str] = dict.fromkeys(hmda.LAR_COLUMNS, "1") | {"activity_year": "2025"}
    lines: list[str] = ["|".join((base | r).get(c, "1") for c in hmda.LAR_COLUMNS) for r in rows]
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


def snapshots(lake: Lake) -> int:
    return lake("select count(*) as n from lake.snapshots()")["n"].item()


# names and URLs


def test_a_name_parses_to_its_url_and_table() -> None:
    assert hmda.HmdaFile.parse(LAR_2025) == hmda.HmdaFile("snapshot", 2025, "lar")
    assert [hmda.HmdaFile.parse(n).url for n in (LAR_2025, TS_2025, "hmda.dynamic_2018_lar")] == [
        "https://files.ffiec.cfpb.gov/static-data/snapshot/2025/2025_public_lar_pipe.zip",
        "https://files.ffiec.cfpb.gov/static-data/snapshot/2025/2025_public_ts_pipe.zip",
        "https://files.ffiec.cfpb.gov/dynamic-data/2018/2018_lar.zip",
    ]
    assert hmda.HmdaFile.parse("hmda.dynamic_2024_ts").url == (
        "https://files.ffiec.cfpb.gov/dynamic-data/2024/2024_ts.zip"
    )
    assert (hmda.HmdaFile.parse(LAR_2025).table, hmda.HmdaFile.parse(TS_2025).table) == (
        "lake.raw.ffiec.hmda.lar",
        "lake.raw.ffiec.hmda.ts",
    )


@pytest.mark.parametrize(
    "name",
    [
        "hmda.snapshot_2017_lar",  # old schema, out of scope
        "hmda.snapshot_1999_lar",
        "hmda.oneyear_2024_lar",
        "hmda.snapshot_2025_panel",
        "snapshot_2025_lar",
        "hmda.snapshot_2025_lar\n",
        " hmda.snapshot_2025_lar",
        "hmda.snapshot_2025_lar/../x",
        "hmda.snapshot_20250_lar",
        "hmda.snapshot_\uff12\uff10\uff12\uff15_lar",  # fullwidth digits
        "hmda.dynamic_\u0662\u0660\u0662\u0665_ts",  # Arabic-Indic digits
    ],
)
def test_a_name_outside_the_grammar_gets_no_url_request_or_write(
    site: Site, tmp_path: Path, name: str
) -> None:
    run: hmda.Run = started(tmp_path)
    calls: tuple[Callable[[str], object], ...] = (
        hmda.HmdaFile.parse,
        hmda.head,
        hmda.partition_as_at,
        lambda n: hmda.download(n, run),
        lambda n: hmda.fetch(run, n, force=True),
        lambda n: hmda.replace_file_partition(n, tmp_path / "x.gz", as_at=MODIFIED, sourced_at=AT),
    )
    for call in calls:
        with pytest.raises(ValueError, match="not an hmda file"):
            call(name)
    assert site.sent == []
    assert list(run.dir("ffiec.hmda").iterdir()) == []


def test_lar_columns_are_the_observed_headers() -> None:
    """The md5s of the header lines (with the ``\\n``) that
    ``docs/sourcing/ffiec/HMDA_home_mortgage_disclosure_act.md`` records."""

    def md5(columns: tuple[str, ...]) -> str:
        return hashlib.md5(("|".join(columns) + "\n").encode(), usedforsecurity=False).hexdigest()

    assert len(hmda.LAR_COLUMNS) == len(set(hmda.LAR_COLUMNS)) == 99
    assert md5(hmda.LAR_COLUMNS) == "9ff21ad929e77eff917d560c7becce88"
    assert md5(hmda.LAR_2018_COLUMNS) == "7d4d025e977167916d2ae6b59b2043fb"
    assert hmda.LAR_2018_COLUMNS[22] == "loan_to_value_ratio"
    assert len(hmda.TS_COLUMNS) == 10


# discovery


def publish_years(site: Site, last: int, products: tuple[hmda.Product, ...]) -> None:
    for product in products:
        for year in range(2018, last + 1):
            for kind in hmda.KINDS:
                body: bytes = f"{product}{year}{kind}".encode()
                site.put(hmda.HmdaFile(product, year, kind).name, body)


def test_discover_yields_each_year_ts_then_lar_up_to_the_first_unpublished(site: Site) -> None:
    publish_years(site, 2025, hmda.PRODUCTS)
    site.put("hmda.snapshot_2027_lar", b"a gap is never reached")
    found: Iterator[hmda.ListingEntry] = hmda.discover()
    assert next(found) == hmda.ListingEntry(TS_2025.replace("2025", "2018"), 14, MODIFIED)
    assert len(site.sent) == 2  # lazily: only 2018's TS and LAR have been asked for
    entries: list[hmda.ListingEntry] = list(found)
    assert [e.name for e in entries] == [
        hmda.HmdaFile(p, y, k).name
        for p in hmda.PRODUCTS
        for y in range(2018, 2026)
        for k in hmda.KINDS
    ][1:]
    assert {e.modified for e in entries} == {MODIFIED}  # never the 404 page's
    assert [m for m, _ in site.sent] == ["HEAD"] * 36  # 2 x 2 x (8 + the 404)
    assert hmda.HmdaFile.parse("hmda.dynamic_2026_lar").url in {u for _, u in site.sent}
    site.sent.clear()
    site.put("hmda.dynamic_2026_ts", b"a TS ahead of its LAR is listed")
    assert [e.name for e in hmda.discover(("dynamic", "dynamic"))][-2:] == [
        "hmda.dynamic_2025_lar",
        "hmda.dynamic_2026_ts",
    ]
    assert len(site.sent) == 20


def test_a_head_without_its_headers_or_failing_is_an_error(site: Site) -> None:
    site.files[hmda.HmdaFile.parse(TS_2025).url] = ({"Content-Length": "3"}, b"abc")
    with pytest.raises(ValueError, match="without Content-Length or Last-Modified"):
        hmda.head(TS_2025)
    assert hmda.head(LAR_2025) is None  # a 404: not published


# download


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
    assert struct.unpack("<I", got.path.read_bytes()[4:8]) == (int(MODIFIED.timestamp()),)
    assert list(run.dir("ffiec.hmda").iterdir()) == [got.path]  # the spool is gone
    assert site.sent == [("GET", hmda.HmdaFile.parse(LAR_2025).url)]
    # the same body is the same bytes, whenever it is downloaded
    again: hmda.RawFile = hmda.download(LAR_2025, started(tmp_path, LATER))
    assert again.path.read_bytes() == got.path.read_bytes()


def test_the_zip64_fixture_has_data_descriptors_and_a_zip64_extra() -> None:
    """``zip64-data-descriptor`` above really has what the 2020+ zips have: GP flag bit 3 (sizes and
    CRC zero in the local header) and a ZIP64 extra, so the local header is longer than its name."""
    body: bytes = zipped(("m.txt", MEMBER), zip64=True, stream=True)
    (flags,) = struct.unpack("<H", body[6:8])
    assert flags & 0x8
    assert body[30 + len("m.txt") :][:2] == b"\x01\x00"  # a ZIP64 extra in the local header


@pytest.mark.parametrize(
    ("body", "headers", "error", "match"),
    [
        (zipped(("a.txt", b"x"), ("b.txt", b"y")), {}, ValueError, r"\['a.txt', 'b.txt'\]"),
        (zipped(("__MACOSX/", b""), ("__MACOSX/._a.txt", b"j")), {}, ValueError, r"got \[\]"),
        (b"", {}, zipfile.BadZipFile, "not a zip file"),
        (stored(("a.txt", b"x")), {}, ValueError, r"a.txt is not plain deflate \(method 0"),
        (
            zipped(("a.txt", b"x")),
            {"Content-Length": "999999"},
            ValueError,
            "Content-Length 999,999",
        ),
    ],
    ids=["two-members", "only-junk", "empty", "stored", "short-body"],
)
def test_download_failures_leave_nothing(
    site: Site,
    tmp_path: Path,
    *,
    body: bytes,
    headers: dict[str, str],
    error: type[Exception],
    match: str,
) -> None:
    site.put(LAR_2025, body, **headers)
    run: hmda.Run = started(tmp_path)
    with pytest.raises(error, match=match):
        hmda.download(LAR_2025, run)
    assert list(run.dir("ffiec.hmda").iterdir()) == []
    assert len(site.sent) == 1  # none of these is retried


@pytest.mark.parametrize("field", ["crc", "body"])
def test_a_corrupt_member_is_found_by_the_sink_before_the_lake(
    site: Site, lake: Lake, tmp_path: Path, field: str
) -> None:
    """``download`` copies the deflate stream unchecked; the sink's line pass inflates it all and
    checks the CRC before opening the lake, so the partition and the snapshots stay as they were."""
    body: bytes = zipped(
        ("2025_public_lar_pipe.txt", lar(*({"lei": str(i)} for i in range(500))).encode())
    )
    cd: int = body.index(b"PK\x01\x02")  # the central directory's entry: its CRC is at +16
    (crc,) = struct.unpack("<I", body[cd + 16 : cd + 20])
    site.put(
        LAR_2025,
        body[: cd + 16] + struct.pack("<I", crc ^ 1) + body[cd + 20 :]
        if field == "crc"
        else body[:200] + bytes(b ^ 0x55 for b in body[200:260]) + body[260:],
    )
    count: int = snapshots(lake)
    raw: hmda.RawFile = hmda.download(LAR_2025, started(tmp_path))
    with pytest.raises(OSError, match=r"corrupt (gzip|deflate) stream"):
        hmda.replace_file_partition(LAR_2025, raw.path, as_at=raw.as_at, sourced_at=AT)
    assert snapshots(lake) == count
    assert hmda.partition_as_at(LAR_2025) is None


def test_download_needs_both_headers_and_a_published_file(site: Site, tmp_path: Path) -> None:
    run: hmda.Run = started(tmp_path)
    with pytest.raises(niquests.exceptions.HTTPError, match="404"):
        hmda.download(LAR_2025, run)
    site.files[hmda.HmdaFile.parse(LAR_2025).url] = ({"Content-Length": "1"}, b"x")
    with pytest.raises(ValueError, match="without Last-Modified or Content-Length"):
        hmda.download(LAR_2025, run)
    assert list(run.dir("ffiec.hmda").iterdir()) == []


# sink


def test_v6_declares_each_table_as_the_sink_writes_it(lake: Lake) -> None:
    """Names, order and types of ``SCHEMAS`` (read back through polars), ending with the three
    lineage columns, NOT NULL everywhere, and partitioned by ``filename``."""
    for kind, schema in hmda.SCHEMAS.items():
        assert list(schema.items())[-4:] == [(hmda.FILENAME, pl.String), *LINEAGE_SCHEMA.items()]
        assert lake(f"from lake.raw.ffiec.hmda.{kind} limit 0").schema == schema
        assert lake(f"describe lake.raw.ffiec.hmda.{kind}")["null"].unique().to_list() == ["NO"]
    with open_lake() as con:
        assert tables(con, "raw", "ffiec.hmda") == ["lar", "ts"]
    assert {kind: len(schema) for kind, schema in hmda.SCHEMAS.items()} == {"lar": 103, "ts": 14}
    assert sorted(
        lake(
            "select t.table_name, c.column_name, pc.transform "
            "from __ducklake_metadata_lake.ducklake_partition_column pc "
            "join __ducklake_metadata_lake.ducklake_partition_info pi using (partition_id) "
            "join __ducklake_metadata_lake.ducklake_table t on t.table_id = pc.table_id "
            "join __ducklake_metadata_lake.ducklake_column c "
            "on c.table_id = pc.table_id and c.column_id = pc.column_id "
            "join __ducklake_metadata_lake.ducklake_schema s on s.schema_id = t.schema_id "
            "where pi.end_snapshot is null and t.end_snapshot is null and s.schema_name = 'hmda' "
            "and t.table_name in ('lar', 'ts')"
        ).rows()
    ) == [("lar", "filename", "identity"), ("ts", "filename", "identity")]


def test_sink_keeps_every_lar_value_verbatim_and_never_null(lake: Lake, tmp_path: Path) -> None:
    assert sink(tmp_path, LAR_2025, lar(WEIRD, {"lei": "B"})) == 2
    rows: pl.DataFrame = lake("from lake.raw.ffiec.hmda.lar order by lei")
    assert rows.schema == hmda.SCHEMAS["lar"]
    assert rows.null_count().sum_horizontal().item() == 0
    assert rows.row(0, named=True) == {
        **dict.fromkeys(hmda.LAR_COLUMNS, "1"),
        "activity_year": 2025,
        **WEIRD,
        "filename": LAR_2025,
        EFFECTIVE_DATE: date(2026, 3, 1),
        AS_AT_DATE: MODIFIED,
        SOURCED_AT: AT,
    }
    assert rows["lei"].to_list() == ["1", "B"]


def test_sink_types_the_ts_and_keeps_its_text(lake: Lake, tmp_path: Path) -> None:
    assert sink(tmp_path, TS_2025, TS) == 3
    rows: pl.DataFrame = lake("from lake.raw.ffiec.hmda.ts order by lar_count desc")
    assert rows.schema == hmda.SCHEMAS["ts"]
    assert rows.null_count().sum_horizontal().item() == 0
    assert rows.drop(STAMPS).rows() == [
        (
            2025,
            "4",
            "549300WN576XI5QFH005",
            "75-2945170",
            "7",
            "Aspire Financial, Inc.",
            "TX",
            "Dallas",
            "75244",
            570,
        ),
        (
            2025,
            "4",
            "5493001PFX3DEW7WS117",
            "36-4148587",
            "9",
            "Home Financing Center, Inc.",
            "FL",
            "Coral Gables",
            "02842",
            2,
        ),
        (
            2025,
            "4",
            "254900KXU3FHXTSV7Z07",
            "",
            "9",
            "A\\C Aibonite\u00f1a Cr\ufffddito",
            "PR",
            "",
            "66086-0219",
            0,
        ),
    ]


def test_sink_renames_the_2018_header_and_reads_quoted_empties(lake: Lake, tmp_path: Path) -> None:
    """The 2018 snapshot: ``loan_to_value_ratio`` and literal ``""`` in discount points and lender
    credits, which must read as the empty string the other files write."""
    name: str = "hmda.snapshot_2018_lar"
    text: str = lar(
        {"activity_year": "2018", "discount_points": '""', "lender_credits": '""'},
        {"activity_year": "2018", "discount_points": "NA", "lender_credits": ""},
        header=hmda.LAR_2018_COLUMNS,
    )
    assert sink(tmp_path, name, text) == 2
    rows: pl.DataFrame = lake(
        "select discount_points, lender_credits, combined_loan_to_value_ratio "
        "from lake.raw.ffiec.hmda.lar order by discount_points"
    )
    assert rows.rows() == [("", "", "1"), ("NA", "", "1")]


@pytest.mark.parametrize(
    "text",
    [
        lar({}).replace("lei", "legal_entity_id", 1),
        lar({}).replace("|tract_median_age_of_housing_units", "", 1),  # 98 columns
        lar({}).replace("|", ",", 98),  # a comma copy (the _csv variant)
        # the 2018 rename is for exactly the 2018 header, not for a header that has both
        lar({}).replace("combined_loan_to_value_ratio", "loan_to_value_ratio|x", 1),
        TS,  # a TS where a LAR is due
    ],
    ids=["renamed", "dropped", "comma", "other-ltv-drift", "wrong-kind"],
)
def test_sink_refuses_header_drift_before_the_lake(tmp_path: Path, text: str) -> None:
    """No lake fixture: the header is checked before the sink attaches one."""
    with pytest.raises(ValueError, match=r"columns .* != expected"):
        sink(tmp_path, LAR_2025, text)


def test_sink_refuses_a_naive_stamp_before_the_lake(tmp_path: Path) -> None:
    """No lake fixture: ``stamp`` refuses the frame before the sink attaches one."""
    (src := tmp_path / "x.gz").write_bytes(gzip.compress(lar({}).encode()))
    for as_at, sourced_at in (
        (AT.replace(tzinfo=None), AT),
        (AT, AT.replace(tzinfo=None)),
    ):
        with pytest.raises(ValueError, match="naive"):
            hmda.replace_file_partition(LAR_2025, src, as_at=as_at, sourced_at=sourced_at)


def test_effective_date_is_march_1_after_the_file_year_for_snapshot_and_dynamic(
    lake: Lake, tmp_path: Path
) -> None:
    """The filing deadline of the activity year, from the file name alone: per file year, the same
    for the snapshot and the dynamic file of one year (they differ in ``dd_as_at_date``), for LAR
    and TS alike, and not moved by a later upload or run."""
    for name, at in (
        ("hmda.snapshot_2018_lar", AT),
        ("hmda.snapshot_2024_lar", AT),
        (LAR_2025, AT),
        ("hmda.dynamic_2025_lar", LATER),
    ):
        year: str = str(hmda.HmdaFile.parse(name).year)
        assert sink(tmp_path, name, lar({"activity_year": year}, {"activity_year": year}), at) == 2
    assert sink(tmp_path, TS_2025, TS) == 3
    assert sink(tmp_path, "hmda.dynamic_2025_ts", TS, LATER) == 3
    stamps: str = f"filename, activity_year, {', '.join(LINEAGE)}"
    for kind, rows in (("lar", 2), ("ts", 3)):
        got: pl.DataFrame = lake(
            f"select {stamps}, count(*) as n from lake.raw.ffiec.hmda.{kind} "  # noqa: S608
            "group by all order by all"
        )
        assert got.schema == pl.Schema(
            {"filename": pl.String, "activity_year": pl.Int16, **LINEAGE_SCHEMA, "n": pl.Int64}
        )
        assert got.filter(pl.col("activity_year") == 2025).rows() == [
            (f"hmda.dynamic_2025_{kind}", 2025, date(2026, 3, 1), LATER, LATER, rows),
            (f"hmda.snapshot_2025_{kind}", 2025, date(2026, 3, 1), MODIFIED, AT, rows),
        ]
        assert got.filter(
            pl.col(EFFECTIVE_DATE) != pl.date(pl.col("activity_year") + 1, 3, 1)
        ).is_empty()
    assert lake(
        f"select distinct filename, {EFFECTIVE_DATE} from lake.raw.ffiec.hmda.lar "  # noqa: S608
        "where activity_year < 2025 order by all"
    ).rows() == [
        ("hmda.snapshot_2018_lar", date(2019, 3, 1)),
        ("hmda.snapshot_2024_lar", date(2025, 3, 1)),
    ]
    assert sink(tmp_path, LAR_2025, lar({}), LATER) == 1  # a re-upload moves only the stamps
    assert lake(
        f"select {', '.join(LINEAGE)} from lake.raw.ffiec.hmda.lar "  # noqa: S608
        f"where filename = '{LAR_2025}'"
    ).rows() == [(date(2026, 3, 1), LATER, LATER)]


def test_sink_replaces_only_its_partition_and_rolls_back_whole(
    lake: Lake, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Snapshot and dynamic of one year coexist; a bad year, another year, a short or long row, a
    bad count or a count mismatch leaves the previous partition and the snapshot count as they
    were."""
    dynamic: str = "hmda.dynamic_2025_lar"
    assert sink(tmp_path, LAR_2025, lar({}, {})) == 2
    assert sink(tmp_path, dynamic, lar({}, {}, {})) == 3
    held: pl.DataFrame = lake("from lake.raw.ffiec.hmda.lar order by filename")
    count: int = snapshots(lake)
    for year in ("20x5", "2024", "", "2025.0", '"2025"'):
        with pytest.raises(ValueError, match=r"of 2 rows, 0 .* and 1 are not activity_year 2025"):
            sink(tmp_path, LAR_2025, lar({}, {"activity_year": year}), LATER)
    full: str = lar({}).splitlines()[1]
    for row in (
        full.rsplit("|", 1)[0],  # 98 fields: polars alone would pad the last with ""
        "|".join(full.split("|")[:5]),
        full + "|1",  # 100 fields
        full.replace("|1|", '|"1|1"|', 1),  # a pipe inside quotes: not in any file seen
    ):
        with pytest.raises(ValueError, match=r"of 2 rows, 1 have not 99 fields and 0 are not"):
            sink(tmp_path, LAR_2025, lar({}) + row + "\n", LATER)
    for lar_count in ("1.5", "", "NA"):
        with pytest.raises(duckdb.InvalidInputException):
            sink(tmp_path, TS_2025, TS.replace("|570\n", f"|{lar_count}\n"), LATER)
    with monkeypatch.context() as mp:
        mp.setattr(pl, "len", lambda: pl.lit(5))  # the independent count disagrees
        with pytest.raises(ValueError, match=r"wrote \[\(1,\)\], counted 5"):
            sink(tmp_path, LAR_2025, lar({}), LATER)
    assert snapshots(lake) == count
    assert lake("from lake.raw.ffiec.hmda.lar order by filename").equals(held)
    assert sink(tmp_path, LAR_2025, lar({"lei": "new"}), LATER) == 1
    rows: pl.DataFrame = lake(
        f"select filename, lei, {SOURCED_AT} from lake.raw.ffiec.hmda.lar"  # noqa: S608
    )
    assert rows.group_by("filename", "lei", SOURCED_AT).len().sort("filename").rows() == [
        (dynamic, "1", AT, 3),
        (LAR_2025, "new", LATER, 1),
    ]


def test_partition_as_at_is_the_one_stamp_or_none(lake: Lake, tmp_path: Path) -> None:
    assert hmda.partition_as_at(TS_2025) is None
    assert sink(tmp_path, TS_2025, TS) == 3
    assert hmda.partition_as_at(TS_2025) == MODIFIED
    assert hmda.partition_as_at("hmda.dynamic_2025_ts") is None
    lake(f"update lake.raw.ffiec.hmda.ts set {AS_AT_DATE} = now() where lar_count = 0")  # noqa: S608
    assert hmda.partition_as_at(TS_2025) is None  # two uploads: no one stamp
    lake("drop table lake.raw.ffiec.hmda.ts")
    with pytest.raises(duckdb.CatalogException, match="ts"):
        hmda.partition_as_at(TS_2025)


# fetch


def test_fetch_downloads_only_when_the_served_upload_differs(
    site: Site, lake: Lake, tmp_path: Path
) -> None:
    """Never sunk: GET, no HEAD. The same upload again: one HEAD, no write. Another upload
    (equality, not "newer"): HEAD then GET. ``force``: GET, no HEAD."""
    site.put(TS_2025, zipped(("2025_public_ts_pipe.txt", TS.encode())))
    url: str = hmda.HmdaFile.parse(TS_2025).url
    first: hmda.Run = started(tmp_path)
    r: hmda.FetchResult = hmda.fetch(first, TS_2025)
    gz: Path = first.dir("ffiec.hmda") / f"{TS_2025}_20260623T132940Z.gz"
    assert r == hmda.FetchResult(
        TS_2025, "downloaded", MODIFIED, gz.stat().st_size, 3, "lake.raw.ffiec.hmda.ts"
    )
    assert site.sent == [("GET", url)]

    site.sent.clear()
    count: int = snapshots(lake)
    run: hmda.Run = started(tmp_path, LATER)
    assert hmda.fetch(run, TS_2025) == r._replace(status="unchanged", bytes=0, rows=0)
    assert site.sent == [("HEAD", url)]
    assert (list(run.dir("ffiec.hmda").iterdir()), snapshots(lake)) == ([], count)

    site.sent.clear()
    earlier: datetime = datetime(2025, 11, 21, 18, 27, 51, tzinfo=UTC)
    site.put(
        TS_2025, zipped(("2025_public_ts_pipe.txt", TS.encode())), "Fri, 21 Nov 2025 18:27:51 GMT"
    )
    r = hmda.fetch(run, TS_2025)
    assert (r.status, r.as_at, r.rows) == ("downloaded", earlier, 3)
    assert site.sent == [("HEAD", url), ("GET", url)]
    assert hmda.partition_as_at(TS_2025) == earlier

    site.sent.clear()
    assert (
        hmda.fetch(
            started(tmp_path, datetime(2026, 11, 11, tzinfo=UTC)),
            TS_2025,
            force=True,
        ).rows
        == 3
    )
    assert site.sent == [("GET", url)]

    site.files.clear()
    site.sent.clear()
    with pytest.raises(FileNotFoundError, match="404"):
        hmda.fetch(run, TS_2025)
    assert site.sent == [("HEAD", url)]


def test_fetch_on_a_lake_without_v6_fails_before_any_request_even_forced(
    site: Site, lake: Lake, tmp_path: Path
) -> None:
    lake("drop table lake.raw.ffiec.hmda.lar")
    run: hmda.Run = started(tmp_path)
    for force in (False, True):
        with pytest.raises(duckdb.CatalogException, match="lar"):
            hmda.fetch(run, LAR_2025, force=force)
    assert site.sent == []


# CLI


type Calls = list[tuple[str, Path, bool]]


@pytest.fixture
def calls(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Calls:
    """``hmda.fetch`` faked (recording ``(name, run.dir("ffiec.hmda"), force)``) and the cwd a
    fresh directory; the CLI reaches it as ``hmda.fetch``."""
    recorded: Calls = []

    def fetch(run: hmda.Run, name: str, *, force: bool = False) -> hmda.FetchResult:
        recorded.append((name, run.dir("ffiec.hmda"), force))
        if name == "hmda.snapshot_2019_lar":
            raise OSError("HTTP 503")
        return hmda.FetchResult(
            name, "downloaded", MODIFIED, 10, 5, hmda.HmdaFile.parse(name).table
        )

    monkeypatch.setattr(hmda, "fetch", fetch)
    monkeypatch.chdir(tmp_path)
    return recorded


def test_bare_fetch_is_every_published_file(
    calls: Calls, site: Site, logs: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    """Both products, every year, as ``discover`` yields them (the fake fails 2019's LAR, so 2019
    is published for dynamic only)."""
    publish_years(site, 2018, ("snapshot",))
    publish_years(site, 2019, ("dynamic",))
    cli.app(["ffiec", "hmda", "fetch"], result_action="return_value")
    assert [n for n, *_ in calls] == [
        "hmda.snapshot_2018_ts",
        "hmda.snapshot_2018_lar",
        *(f"hmda.dynamic_{y}_{k}" for y in (2018, 2019) for k in ("ts", "lar")),
    ]
    assert [m for m, _ in site.sent] == ["HEAD"] * 10  # discovery alone: 6 files and 4 404s
    (run_dir,) = {d for _, d, _ in calls}
    assert run_dir.parent == Path(".cache/raw/ffiec/hmda")
    assert re.fullmatch(r"\d{8}T\d{6}Z", run_dir.name)
    assert not any(force for *_, force in calls)
    out: list[str] = capsys.readouterr().out.splitlines()
    assert [line.split()[:3] for line in out] == [  # stdout: one line per file and nothing else
        [n, "downloaded", "2026-06-23T13:29:40Z"] for n, *_ in calls
    ]
    assert out[-1].startswith(f"{'hmda.dynamic_2019_lar':<25} downloaded 2026-06-23T13:29:40Z ")
    assert f"run directory {run_dir}" in logs  # progress and requests: the log, not stdout
    assert f"HEAD {hmda.HmdaFile.parse('hmda.dynamic_2019_lar').url}" in logs
    assert not any("downloaded" in line for line in logs)


@pytest.mark.parametrize(
    ("argv", "names"),
    [
        (
            ["--product", "dynamic", "--product", "dynamic"],
            [f"hmda.dynamic_{y}_{k}" for y in range(2018, 2026) for k in ("ts", "lar")],
        ),
        (
            ["--year", "2024", "--year", "2023", "--year", "2024", "--force"],
            [
                f"hmda.{p}_{y}_{k}"
                for p in hmda.PRODUCTS
                for y in (2023, 2024)
                for k in ("ts", "lar")
            ],
        ),
        (
            ["--year", "2025", "--product", "dynamic", "--product", "snapshot", "--cache", "c"],
            ["hmda.dynamic_2025_ts", "hmda.dynamic_2025_lar", TS_2025, LAR_2025],
        ),
        ([LAR_2025, "hmda.dynamic_2018_ts", LAR_2025], [LAR_2025, "hmda.dynamic_2018_ts"]),
    ],
    ids=["product", "years", "year-and-products", "names"],
)
def test_fetch_selects_ts_before_lar(
    calls: Calls, site: Site, argv: list[str], names: list[str]
) -> None:
    publish_years(site, 2025, hmda.PRODUCTS)
    cli.app(["ffiec", "hmda", "fetch", *argv], result_action="return_value")
    assert [n for n, *_ in calls] == names
    assert {d.parent for _, d, _ in calls} == {
        Path("c" if "--cache" in argv else ".cache") / "raw" / "ffiec" / "hmda"
    }
    assert {f for *_, f in calls} == {"--force" in argv}
    assert {m for m, _ in site.sent} <= {"HEAD"}
    assert bool(site.sent) == (LAR_2025 not in argv)  # names are taken as given: no discovery


@pytest.mark.parametrize(
    ("argv", "message"),
    [
        (["hmda.snapshot_2025_lar", "hmda.oneyear_2024_lar"], "not an hmda file"),
        (["hmda.snapshot_2017_lar"], "not an hmda file"),
        ([LAR_2025, "--year", "2025"], "not with --product or --year"),
        ([LAR_2025, "--product", "dynamic"], "not with --product"),
        (["--all-years"], "Unknown option"),
        (["--product", "oneyear"], "Invalid value"),
        (["--year", "x"], "Invalid value"),
    ],
)
def test_fetch_usage_errors_start_no_run_and_send_nothing(
    calls: Calls, site: Site, capsys: pytest.CaptureFixture[str], argv: list[str], message: str
) -> None:
    with pytest.raises(SystemExit) as exc:
        cli.app(["ffiec", "hmda", "fetch", *argv])
    assert message in re.sub(r"\s+", " ", f"{exc.value.code} {capsys.readouterr()}")
    assert calls == []
    assert site.sent == []
    assert not Path(".cache").exists()


@pytest.mark.parametrize("published", [2017, 2025], ids=["nothing-published", "no-such-year"])
def test_fetch_selecting_nothing_starts_no_run(calls: Calls, site: Site, published: int) -> None:
    """``discover`` stops at 2018's 404s, or publishes no 2017 or 2026: an empty selection is an
    error, not a silent 0."""
    publish_years(site, published, hmda.PRODUCTS)
    with pytest.raises(SystemExit, match="no HMDA files selected"):
        cli.app(
            ["ffiec", "hmda", "fetch", "--product", "dynamic", "--year", "2017", "--year", "2026"]
        )
    assert calls == []
    assert {m for m, _ in site.sent} == {"HEAD"}
    assert not Path(".cache").exists()


def test_fetch_keeps_going_and_exits_1(
    calls: Calls, site: Site, logs: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    publish_years(site, 2020, ("snapshot",))
    with pytest.raises(SystemExit, match=r"^1 of 4 files failed: hmda\.snapshot_2019_lar$"):
        cli.app(["ffiec", "hmda", "fetch", "--year", "2019", "--year", "2020"])
    assert [n for n, *_ in calls] == [
        f"hmda.snapshot_{y}_{k}" for y in (2019, 2020) for k in ("ts", "lar")
    ]
    assert "hmda.snapshot_2019_lar: OSError('HTTP 503')" in logs
    out: str = capsys.readouterr().out
    assert [line.split()[0] for line in out.splitlines()] == [
        "hmda.snapshot_2019_ts",
        "hmda.snapshot_2020_ts",
        "hmda.snapshot_2020_lar",
    ]
    assert "OSError" not in out


def test_discover_prints_each_file_and_exits_1_on_a_failed_product(
    site: Site, logs: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    publish_years(site, 2019, ("snapshot",))
    site.files[hmda.HmdaFile.parse("hmda.dynamic_2018_ts").url] = (
        {},
        b"",
    )  # no headers: ValueError
    with pytest.raises(SystemExit, match=r"^1 of 2 listings failed: dynamic$"):
        cli.app(["ffiec", "hmda", "discover"])
    listed: list[str] = [line.split()[0] for line in capsys.readouterr().out.splitlines()]
    assert listed == [f"hmda.snapshot_{y}_{k}" for y in (2018, 2019) for k in ("ts", "lar")]
    assert {m for m, _ in site.sent} == {"HEAD"}
    # the log holds the requests and the failure, never a listing line
    assert [line for line in logs if not line.startswith("HEAD https://")] == [
        next(line for line in logs if line.startswith("dynamic listing: ValueError("))
    ]
    logs.clear()
    cli.app(["ffiec", "hmda", "discover", "--product", "snapshot"], result_action="return_value")
    assert capsys.readouterr().out.splitlines()[0] == (
        f"{TS_2025.replace('2025', '2018'):<25} {14:>15,} B  2026-06-23 13:29:40 +0000"
    )
    assert logs
    assert all(line.startswith("HEAD https://") for line in logs)
