"""``dd_scrape.house.lobbying_disclosures``: a ZIP lands whole, each filing with all it holds, and
again only once its filings have changed."""

import io
import json
import zipfile
from collections.abc import Callable, Mapping
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Final, override

import niquests
import polars as pl
import pytest
from canned import Canned, Sent
from niquests.adapters import HTTPAdapter

from dd_scrape import cli
from dd_scrape._run import Run
from dd_scrape.house import lobbying_disclosures
from dd_scrape.house.lobbying_disclosures import DATA, LISTS, SESSION, scrape
from dd_scrape.house.lobbying_disclosures._forms import FORMS, Layout
from duckdata import LINEAGE, current

type Lake = Callable[[str], pl.DataFrame]

RAW: Final = "lake.raw.house.lobbying_disclosures"
Q3: Final = "LD/2026_3rdQuarter_XML.zip"
LC: Final = "LC/2008_MidYear_XML.zip"
NAME: Final = {
    Q3: "2026 3rdQuarter XML (7/24/2026 11:33:03 AM)",
    LC: "2008 MidYear XML (1/10/2024 1:34:01 PM)",
}
STATED: Final = (2026, 7, 24, 11, 33, 2)
CONTRIBUTIONS: Final = """\ufeff<?xml version="1.0" encoding="utf-8"?>
<?xml-stylesheet type='text/xsl' href='../../rpt.xslt'?>
<CONTRIBUTIONDISCLOSURE>
  <filerType>L</filerType><organizationName>Café &amp; Co</organizationName>
  <lobbyistPrefix /><lobbyistFirstName>Ann</lobbyistFirstName><lobbyistMiddleName />
  <lobbyistLastName>Lee</lobbyistLastName><lobbyistSuffix>
  </lobbyistSuffix><contactName></contactName>
  <senateRegID>40015120</senateRegID><houseRegID>39868</houseRegID>
  <reportYear>2008</reportYear><reportType>MM</reportType><amendment>false</amendment>
  <comments> as sent </comments><signedDate>6/30/2008 11:45:30 AM</signedDate>
  <certifiedcontent>true</certifiedcontent><noContributions>false</noContributions>
  <pacs><pac><name /></pac><name>Café PAC</name></pacs>
  <contributions><contribution><type>FECA</type><contributorName>Self</contributorName>
    <payeeName>P</payeeName><recipientName>R</recipientName><amount>250.00</amount>
    <date>05/01/2008</date></contribution></contributions>
</CONTRIBUTIONDISCLOSURE>"""


def report(alis: str = "", more: str = "") -> str:
    """A report with nothing in it but ``alis`` and what else is given."""

    def blank(layout: Layout) -> str:
        return "".join(
            [f"<{name} />" for name in layout.texts.split() if not name.endswith("?")]
            + [f"<{name}>{alis * (name == 'alis')}</{name}>" for name in layout.lists]
            + [f"<{n}>{blank(p)}</{n}>" for n, (_, p) in layout.parts.items() if n[-1] != "?"]
        )

    root = "LOBBYINGDISCLOSURE2"
    return f"<{root}>{blank(FORMS[root][1])}{more}</{root}>"


def zipped(files: Mapping[str, str], at: tuple[int, int, int, int, int, int] = STATED) -> bytes:
    """A ZIP of the filings, all of the time ``at``."""
    body = io.BytesIO()
    with zipfile.ZipFile(body, "w") as zf:
        for name, text in files.items():
            zf.writestr(zipfile.ZipInfo(name, at), text)
    return body.getvalue()


class Site(HTTPAdapter):
    """The House's site: ``files`` by their path, and a 500 for any other, as it answers."""

    def __init__(self, files: dict[str, bytes], names: dict[str, str], sent: Sent) -> None:
        super().__init__()
        self.sent: Sent = sent
        self.files: dict[str, bytes] = files
        self.names: dict[str, str] = names
        """What the lists call each ZIP."""

    @override
    def send(
        self, request: niquests.PreparedRequest, *args: object, **kwargs: object
    ) -> niquests.Response:
        path = str(request.url).removeprefix(f"{DATA}/")
        lists = {
            filename: json.dumps(
                [{"name": n, "file": f[3:]} for f, n in self.names.items() if f[:2] == filename[:2]]
            ).encode()
            for filename in LISTS
        }
        found = (self.files | lists).get(path)
        status, body = (500, b"no such file") if found is None else (200, found)
        headers = {
            "Content-Length": str(len(body)),
            "Last-Modified": "Mon, 27 Jul 2026 08:55:16 GMT",
        }
        return Canned(status, headers, body, self.sent).send(request)


@pytest.fixture
def site(monkeypatch: pytest.MonkeyPatch, naps: list[float]) -> Site:
    """The site with a ZIP of one report and one of one contribution report."""
    files = {Q3: zipped({"301.xml": report()}), LC: zipped({"700.xml": CONTRIBUTIONS})}
    made = Site(files, dict(NAME), [])
    monkeypatch.setitem(SESSION.adapters, "https://", made)
    return made


def run(day: int) -> Run:
    """The run of a day of August 2026, its directory made."""
    made = Run(datetime(2026, 8, day, tzinfo=UTC), Path("cache"))
    made.dir(lobbying_disclosures.NAME).mkdir(parents=True, exist_ok=True)
    return made


def zips(site: Site) -> list[str]:
    """The ZIPs asked for since last asked."""
    asked = [url.removeprefix(f"{DATA}/") for method, url, _ in site.sent if method == "GET"]
    site.sent.clear()
    return [path for path in asked if path.endswith(".zip")]


def test_a_filing_lands_with_all_it_holds(lake: Lake, site: Site) -> None:
    lobbyist = "<lobbyist><lobbyistFirstName>Jo</lobbyistFirstName><lobbyistLastName>X</lobbyistLastName><lobbyistSuffix/><coveredPosition/><lobbyistNew>N</lobbyistNew></lobbyist>"  # noqa: E501
    site.files[Q3] = zipped(
        {
            "301.xml": report(
                "<ali_info><issueAreaCode>TAX</issueAreaCode><foreign_entity_issues/>"
                "<specific_issues><description>H.R. 1</description></specific_issues>"
                "<federal_agencies>\n<house>Y</house></federal_agencies>"
                f"<lobbyists>{lobbyist}</lobbyists></ali_info>"
                "<error><specific_issues><error>S. 2</error></specific_issues></error>",
                "<signerEmail>a@b.c</signerEmail>",
            )
        }
    )
    first = run(1)
    scrape((), first, "from-scratch")
    row = lake(f"from {RAW}.reports").row(0, named=True)
    assert row["alis"][0]["federal_agencies_house"] == "Y"
    assert row["alis"][0]["lobbyists"][0]["lobbyist_first_name"] == "Jo"
    assert row["alis"][1]["specific_issues"] == ["S. 2"]
    assert row["alis"][1]["issue_area_code"] is None  # not there; blank is ''
    assert row["error_elements"] == ["alis[2]", "alis[2].specific_issues[1]"]
    assert (row["signer_email"], row["contact_email"], row["income"]) == ("a@b.c", None, "")
    given = lake(f"from {RAW}.contribution_reports").select(
        "organization_name",
        "comments",
        "lobbyist_suffix",
        pl.col("contributions").list.get(0).struct.field("amount"),
        pl.col("pacs").list.get(1).struct.field("name"),  # sent without its <pac>
        pl.col("error_elements").list.join(" "),
        *LINEAGE,
    )
    at = datetime(2026, 7, 24, 15, 33, 2, tzinfo=UTC)  # 11:33 in New York
    signed = date(2008, 6, 30)
    texts = ("Café & Co", " as sent ", "", "250.00", "Café PAC", "pacs[2]")
    assert given.rows() == [(*texts, signed, at, first.sourced_at)]


def test_only_a_zip_whose_filings_changed_lands_again(lake: Lake, site: Site) -> None:
    scrape((), run(1), "if-changed")
    assert zips(site) == [Q3, LC]
    assert scrape((), run(2), "if-changed") == []
    assert zips(site) == []
    site.names[LC] = NAME[LC].replace("1:34", "2:34")  # listed anew, its filings as they were
    assert scrape((), run(3), "if-changed") == []
    assert zips(site) == [LC]
    site.names[LC] = NAME[LC]
    site.files[Q3] = zipped({"301.xml": report(), "302.xml": report()})  # the list is yet to say
    scrape((), run(4), "if-changed")
    assert zips(site) == [Q3]
    assert lake(f"from {current(f'{RAW}.reports')}").height == 2
    assert lake(f"from {RAW}.reports").height == 3


def test_a_resumed_run_asks_only_for_what_it_lacks(lake: Lake, site: Site) -> None:
    whole = site.files.pop(LC)
    with pytest.raises(ValueError, match=f"1 of 2 ZIPs did not land: {LC}"):
        scrape((), run(1), "from-scratch")
    site.files[LC] = whole
    site.sent.clear()
    resumed = ("scrape", "--from-scratch", "house", "lobbying_disclosures", "--resume")
    with pytest.raises(SystemExit, match="0"):
        cli.main(*resumed, "--cache", "cache")
    assert zips(site) == [LC]
    assert lake(f"from {RAW}.archives")["dd_sourced_at"].n_unique() == 1
    for name in ("listings", "archives", "reports", "contribution_reports"):
        lake(f"truncate {RAW}.{name}")  # another lake, which the same cache fills
    scrape((), run(1), "from-scratch")
    assert site.sent == []
    assert lake(f"from {RAW}.archives").height == 2


def test_a_file_that_cannot_be_read_lands_as_sent_with_its_error(lake: Lake, site: Site) -> None:
    broken = report(more="<signerEmail>&#x2;</signerEmail>")
    strange = report(more="<newElement/>")
    good = {f"{n}.xml": report() for n in range(3)}
    site.files[Q3] = zipped(good | {"8.xml": broken, "9.xml": strange})
    scrape(("LD",), run(1), "from-scratch")
    rows = (
        lake(f"from {RAW}.unreadable")
        .select("member_name", "error", "content")
        .sort("member_name")
        .rows()
    )
    assert [(name, content) for name, _, content in rows] == [
        ("8.xml", broken.encode()),
        ("9.xml", strange.encode()),
    ]
    assert "new_element" in rows[1][1]
    assert lake(f"from {RAW}.archives").select("files", "unreadable_files").rows() == [(5, 2)]
    site.files[Q3] = zipped({f"{n}.xml": strange for n in range(20)})  # the form has changed
    with pytest.raises(ValueError, match="did not land"):
        scrape(("LD",), run(2), "from-scratch")
    assert lake(f"from {RAW}.archives").height == 1


def test_an_empty_zip_lands_only_where_it_is_known_to_be(lake: Lake, site: Site) -> None:
    old = "LD/2002_MidYear_XML.zip"
    site.files |= {old: zipped({}), Q3: zipped({})}
    site.names[old] = "2002 MidYear XML (7/27/2026 6:56:21 AM)"
    with pytest.raises(ValueError, match=f"did not land: {Q3}"):
        scrape((), run(1), "from-scratch")
    landed = lake(f"from {RAW}.archives").select("filename", "files").sort("filename")
    assert landed.rows() == [(LC, 1), (old, 0)]


def test_a_file_that_a_zip_has_twice_lands_once(lake: Lake, site: Site) -> None:
    def twice(text: str) -> bytes:
        body = io.BytesIO(zipped({"301.xml": report()}))
        with zipfile.ZipFile(body, "a") as zf, pytest.warns(UserWarning, match="Duplicate"):
            zf.writestr(zipfile.ZipInfo("301.xml", STATED), text)
        return body.getvalue()

    site.files[Q3] = twice(report())
    scrape(("LD",), run(1), "from-scratch")
    assert lake(f"from {RAW}.reports").height == 1
    site.files[Q3] = twice(report(more="<signerEmail>a@b.c</signerEmail>"))  # which one is it?
    with pytest.raises(ValueError, match="did not land"):
        scrape(("LD",), run(2), "from-scratch")
