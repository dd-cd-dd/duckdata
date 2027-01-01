"""Scanned House volumes: what GPO's records of one hold, and what a run and the next one land."""

import gzip
import hashlib
import io
import json
import re
import zipfile
from collections.abc import Callable
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Final

import niquests
import polars as pl
import pytest
from canned import Canned, Sent

from dd_scrape._run import RawFile, Run
from dd_scrape.house import _govinfo
from dd_scrape.house._govinfo import (
    GPO,
    ROUNDS,
    Series,
    Shelf,
    dataset,
    effective,
    listed,
    read_mods,
    read_premis,
)
from dd_scrape.house.disbursement_scans import TITLE

type Lake = Callable[[str], pl.DataFrame]

RAW: Final = "lake.raw.house.disbursement_scans"
SERIES: Final = Series(
    "house.disbursement_scans",
    (Shelf("cdoc", re.compile(r"092-1971-1972(/hdoc)?")),),
    re.compile("Clerk"),
    "",
)
ID: Final = "SERIALSET-1-1"
NIGHT, NEXT = "Thu, 31 Dec 2026 08:19:36 GMT", "Fri, 01 Jan 2027 08:19:36 GMT"
AS_AT: Final = datetime(2026, 12, 31, 8, 19, 36, tzinfo=UTC)
RUNS: Final = [Run(datetime(2027, 1, day, tzinfo=UTC), Path(".cache")) for day in (1, 2, 3)]
MODS: Final = f"""<mods xmlns="http://www.loc.gov/mods/v3">
<extension><collectionCode>SERIALSET</collectionCode><dateIngested>2026-03-18</dateIngested>
</extension><originInfo><dateIssued>1971-09-08</dateIssued></originInfo>
<physicalDescription><extent>1 p.</extent></physicalDescription>
<recordInfo><recordChangeDate>2026-04-14</recordChangeDate></recordInfo>
<extension><docClass>HDOC</docClass><accessId>{ID}</accessId></extension>
<titleInfo><title>Report of the Clerk</title></titleInfo></mods>"""
TEXT: Final = b"<alto/>"


def premis(pdf: bytes) -> str:
    """The PREMIS record of a package of this PDF, a page's text and a file of the archive."""
    files = "".join(
        f"""<object><objectCharacteristics><fixity>
<messageDigestAlgorithm>SHA-256</messageDigestAlgorithm>
<messageDigest>{hashlib.sha256(body).hexdigest()}</messageDigest></fixity>
<size>{len(body)}</size><format><formatDesignation><formatName>{kind}</formatName>
</formatDesignation></format></objectCharacteristics><originalName>{name}</originalName><storage>
<contentLocation><contentLocationValue>Public Access Rendition {GPO}/content/pkg/{ID}/{at}/{name}
</contentLocationValue></contentLocation></storage></object>""".replace("\n", "")
        for name, kind, at, body in (
            (f"{ID}.pdf", "application/pdf", "pdf", pdf),
            (f"{ID}-0001.xml", "text/xml", "alto", TEXT),
        )
    )
    return f"""<premis xmlns="info:lc/xmlns/premis-v2"><object><objectCharacteristics/></object>
{files}<event/></premis>"""


def browse(*nodes: dict[str, object]) -> bytes:
    """A page of the browse tree."""
    return json.dumps(
        {"childNodes": [{"nodeValue": node, "childNodes": [], "books": []} for node in nodes]}
    ).encode()


def site(
    monkeypatch: pytest.MonkeyPatch, *, pdf: bytes = b"%PDF-", modified: str = NIGHT, count: int = 2
) -> Sent:
    """GPO's site, with one report of the Clerk, of this PDF, among ``count`` documents."""
    sent: Sent = []
    zipped = io.BytesIO()
    with zipfile.ZipFile(zipped, "w") as z:
        z.writestr(f"{ID}/alto/{ID}-0001.xml", TEXT)
    clerk: dict[str, object] = {
        "packageid": ID,
        "title": "Report of the Clerk",
        "publishdate": "September 8, 1971",
    }
    answers: dict[str, tuple[str, bytes]] = {
        "wssearch/rb/cdoc": (
            "application/json",
            browse({"browsePathAlias": "092-1971-1972", "docCount": count}),
        ),
        "wssearch/rb/cdoc/092-1971-1972": (
            "application/json",
            browse({"browsePathAlias": "092-1971-1972/hdoc", "docCount": count}),
        ),
        "wssearch/rb/cdoc/092-1971-1972/hdoc": (
            "application/json",
            browse({"packageid": "SERIALSET-1-0", "title": "Another"}, clerk),
        ),
        f"metadata/pkg/{ID}/mods.xml": ("application/xml", MODS.encode()),
        f"metadata/pkg/{ID}/premis.xml": ("application/xml", premis(pdf).encode()),
        f"content/pkg/{ID}/pdf/{ID}.pdf": ("application/pdf", pdf),
        f"content/pkg/{ID}.zip": ("application/zip", zipped.getvalue()),
    }
    session = niquests.Session()
    session.adapters.clear()
    for path, (kind, body) in answers.items():
        headers = {
            "Content-Type": kind,
            "Last-Modified": modified,
            "Content-Length": f"{len(body)}",
        }
        session.mount(f"{GPO}/{path}", Canned(200, headers, body, sent))
    monkeypatch.setattr(_govinfo, "SESSION", session)
    monkeypatch.setattr(_govinfo, "FEW", 0)  # the texts come from the zip
    return sent


def test_a_package_s_records_are_read_as_sent_and_an_unknown_format_is_refused(
    tmp_path: Path,
) -> None:
    file = RawFile(tmp_path / "record.gz", AS_AT)
    file.path.write_bytes(gzip.compress(MODS.encode()))
    assert read_mods(ID, file)[1:6] == (
        "SERIALSET",
        "HDOC",
        "Report of the Clerk",
        date(1971, 9, 8),
        "1 p.",
    )
    file.path.write_bytes(gzip.compress(premis(b"%PDF-").encode()))
    rows = read_premis(ID, file)
    assert [(row[1], row[3]) for row in rows] == [(f"{ID}.pdf", 5), (f"{ID}-0001.xml", 7)]
    file.path.write_bytes(gzip.compress(premis(b"").replace("text/xml", "image/jp2").encode()))
    with pytest.raises(ValueError, match="image/jp2"):
        read_premis(ID, file)


def test_only_reports_of_what_the_house_paid_are_of_the_disbursement_scans() -> None:
    letter = "Letter from the Clerk of the House of Representatives, transmitting"
    for title in (
        f"Contingent expenses of the House. {letter} his annual report. December 7, 1870.",
        "Annual report of A. McDowell, Clerk of the House of Representatives, submitting report",
        "Detailed statement of disbursements.January 1 to June 30, 1969.",
        "Stationery for committees. Letter from the Postmaster of the House of Representatives",
        "House document. No. 336. Report of Clerk of House, January 1-March 31, 1992.",
    ):
        assert TITLE.search(title), title
    for title in (
        f"Inventory of public property. {letter} a statement of property in his possession",
        f"Reports to be made to Congress. {letter} list of reports to be made by public officers",
        "Contingent expenses of the State Department. Letter from the Secretary of State",
    ):
        assert not TITLE.search(title), title


def test_a_committee_print_is_effective_once_its_period_has_ended() -> None:
    issued = date(1961, 7, 1)
    packages = pl.DataFrame(
        [
            ("CPRT-1", "Detailed statement of disbursements. Fiscal year 1962: Committee", issued),
            ("CPRT-2", "Detailed statement of disbursements.July 1 to December 31, 1961.", issued),
            ("SERIALSET-1", "Report of the Clerk from January 1 to March 31, 1961", issued),
        ],
        ["package_id", "title", "issued"],
        orient="row",
    )
    assert packages.select(effective(pl.col("issued"))).to_series().to_list() == [
        date(1962, 7, 1),
        date(1962, 1, 1),
        issued,
    ]


def test_a_walk_keeps_the_series_and_refuses_a_branch_cut_short(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    site(monkeypatch)
    found = listed(Run(RUNS[0].sourced_at, tmp_path / "whole"), SERIES)
    assert found.select("browse_path", "row_no", "package_id").rows() == [
        ("cdoc/092-1971-1972/hdoc", 2, ID)
    ]
    site(monkeypatch, count=3)
    with pytest.raises(ValueError, match="2 packages, not 3"):
        listed(Run(RUNS[0].sourced_at, tmp_path / "cut"), SERIES)


def test_a_package_lands_again_only_once_gpo_has_replaced_it(
    lake: Lake, monkeypatch: pytest.MonkeyPatch, naps: list[float]
) -> None:
    del naps
    (task,) = dataset(SERIES).tasks(())
    site(monkeypatch)
    landings = task.scrape(RUNS[0], "from-scratch")
    assert [(at.table.rpartition(".")[2], at.rows) for at in landings] == [
        ("packages", 1),
        ("files", 2),
        ("listing", 1),
        ("documents", 1),
        ("documents", 1),
    ]
    sent = site(monkeypatch)
    for answer in _govinfo.SESSION.adapters.values():
        if isinstance(answer, Canned) and answer.body.startswith((b"<mods", b"<premis")):
            answer.status = 304
    assert task.scrape(RUNS[1], "if-changed") == []
    assert not [url for _, url, _ in sent if "/content/" in url]
    site(monkeypatch, pdf=b"%PDF-2", modified=NEXT)
    landings = task.scrape(RUNS[2], "if-changed")
    assert [(at.table.rpartition(".")[2], at.rows) for at in landings] == [
        ("packages", 1),
        ("files", 2),
        ("documents", 1),
    ]
    assert lake(f"from {RAW}.documents").filter(bytes=6)["content"].to_list() == [b"%PDF-2"]


def test_a_run_ends_without_the_texts_gpo_has_not_zipped_and_the_next_takes_them(
    lake: Lake, monkeypatch: pytest.MonkeyPatch, naps: list[float]
) -> None:
    (task,) = dataset(SERIES).tasks(())
    sent = site(monkeypatch)
    zipped = _govinfo.SESSION.adapters[f"{GPO}/content/pkg/{ID}.zip"]
    assert isinstance(zipped, Canned)
    zipped.status = 503
    monkeypatch.setattr(_govinfo, "SOON", 0)
    task.scrape(RUNS[0], "from-scratch")
    assert lake(f"from {RAW}.documents")["document_id"].to_list() == [f"{ID}.pdf"]
    # once with the PDF, and again in each round after it though ten minutes have not passed
    assert len([url for _, url, _ in sent if url.endswith(".zip")]) == 1 + ROUNDS
    assert naps == []
    zipped.status = 200
    landings = task.scrape(RUNS[1], "if-changed")
    assert landings[-1].table == f"{RAW}.documents"
    assert lake(f"from {RAW}.documents where media_type = 'text/xml'")["content"].to_list() == [
        TEXT
    ]


def test_a_file_that_is_not_as_the_records_say_is_left_out_and_the_others_land(
    lake: Lake, monkeypatch: pytest.MonkeyPatch, naps: list[float]
) -> None:
    del naps
    (task,) = dataset(SERIES).tasks(())
    site(monkeypatch)
    for answer in _govinfo.SESSION.adapters.values():
        if isinstance(answer, Canned) and answer.body.startswith(b"<premis"):
            answer.body = premis(b"%PDF+").encode()
            answer.headers["Content-Length"] = f"{len(answer.body)}"
    with pytest.raises(ValueError, match=f"left out: {ID}.pdf"):
        task.scrape(RUNS[0], "from-scratch")
    assert lake(f"from {RAW}.documents")["document_id"].to_list() == [f"{ID}-0001.xml"]
