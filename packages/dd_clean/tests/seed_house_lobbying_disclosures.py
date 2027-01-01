"""A few filings of the House Clerk's, landed as ``dd_scrape`` lands them; none is real.

Smith & Lee LLP registers to lobby for Acme Corp., reports a quarter, amends it, and it and its
lobbyist Ann B. Lee report what they gave. Old Guild files for a half-year of 2007.
"""

from collections.abc import Mapping, Sequence
from datetime import UTC, date, datetime
from hashlib import sha256
from typing import Final

import polars as pl

from dd_scrape.house.lobbying_disclosures._forms import FORMS, FormName, Layout, read, schema
from duckdata import AS_AT_DATE, EFFECTIVE_DATE, SOURCED_AT
from duckdata.registry import table

_AS_AT: Final = datetime(2026, 10, 21, 13, 0, tzinfo=UTC)
_LINEAGE: Final = {
    EFFECTIVE_DATE: date(2026, 10, 20),
    AS_AT_DATE: _AS_AT,
    SOURCED_AT: datetime(2026, 11, 7, 16, 51, 5, tzinfo=UTC),
}
_LINEAGE_TYPES: Final = {
    EFFECTIVE_DATE: pl.Date(),
    AS_AT_DATE: pl.Datetime("us", "UTC"),
    SOURCED_AT: pl.Datetime("us", "UTC"),
}


def _filing(root: str, **given: str) -> bytes:
    """The XML of a form, blank but for what is ``given`` by column."""

    def inside(layout: Layout, prefix: str) -> str:
        own = [*(name.removesuffix("?") for name in layout.texts.split()), *layout.lists]
        return "".join(f"<{n}>{given.get(prefix + n, '')}</{n}>" for n in own) + "".join(
            f"<{n.removesuffix('?')}>{inside(part, p)}</{n.removesuffix('?')}>"
            for n, (p, part) in layout.parts.items()
        )

    return f"<{root}>{inside(FORMS[root][1], '')}</{root}>".encode()


def _of(**given: str) -> str:
    """Elements with a text each."""
    return "".join(f"<{name}>{text}</{name}>" for name, text in given.items())


def _lobbyist(first: str = "", last: str = "", position: str = "") -> str:
    names = _of(lobbyist_first_name=first, lobbyist_last_name=last, lobbyist_suffix="")
    return f"<lobbyist>{names}{_of(covered_position=position, lobbyist_new='N')}</lobbyist>"


def _activity(area: str, issues: str, agencies: str, lobbyists: str) -> str:
    texts = _of(issue_area_code=area, foreign_entity_issues="", federal_agencies=agencies)
    said = f"<specific_issues>{_of(description=issues)}</specific_issues>"
    return f"<ali_info>{texts}{said}<lobbyists>{lobbyists}</lobbyists></ali_info>"


_BLANK: Final = _activity("", "", "", _lobbyist())
_ORG: Final = "".join(
    f"<affiliated_org_{n}>{text}</affiliated_org_{n}>"
    for n, text in {"name": "Acme Holding", "address": "", "city": "Reno", "state": "NV"}.items()
) + _of(
    affiliated_org_zip="",
    affiliated_org_country="USA",
    affiliated_prin_org_city="",
    affiliated_prin_org_state="",
    affiliated_prin_org_country="",
)
_ENTITY: Final = _of(
    name="Acme AG", address="", city="Zug", state="", country="SUI", prin_city="", prin_state="",
    prin_country="", contribution="5000", ownership_percentage="51",
)  # fmt: skip
_CONVICTED: Final = _of(
    lobbyist_name="Bo Smith", conviction_date="3/4/2010", conviction_description="Bribery"
)
_ACME: Final[Mapping[str, str]] = {
    "organization_name": "Smith &amp; Lee LLP",
    "client_name": "Acme Corp.",
    "house_id": "312340001",
    "senate_id": "400000001-12",
    "report_year": "2026",
    "self_select": "N",
}
_GAVE: Final[Mapping[str, str]] = {
    "organization_name": "Smith &amp; Lee LLP",
    "house_reg_id": "31234",
    "senate_reg_id": "400000001",
    "report_year": "2026",
    "report_type": "MM",
    "signed_date": "7/30/2026 9:00:00 AM",
    "certifiedcontent": "true",
}


def _gift(amount: str, day: str) -> str:
    who = _of(type="FECA", contributor_name="Self", payee_name="Doe for Senate")
    return f"<contribution>{who}{_of(recipient_name='Jan Doe', amount=amount, date=day)}</contribution>"  # noqa: E501


_ZIPS: Final[Mapping[str, Mapping[str, bytes]]] = {
    "LD/2007_MidYear_XML.zip": {
        "200000001.xml": _filing(
            "LOBBYINGDISCLOSURE2",
            organization_name="Old Guild",
            client_name="Old Guild",
            house_id="300010000",
            senate_id="29-",
            report_year="2007",
            report_type="MM",
            signed_date="8/14/2007",
            expenses="20000.0",
            alis="<ali_info><issue_area_code>LBR</issue_area_code><foreign_entity_issues/>"
            "<specific_issues><description>H.R. 1</description><description>S. 2</description>"
            "</specific_issues><federal_agencies><house>Y</house><senate>N</senate>"
            "<other>Labor, and its regions</other></federal_agencies>"
            f"<lobbyists>{_lobbyist('Cy', 'Old')}{_lobbyist(position='Clerk')}</lobbyists>"
            "</ali_info>",
        )
    },
    "LD/2026_3rdQuarter_XML.zip": {
        "300000001.xml": _filing(
            "LOBBYINGDISCLOSURE1",
            **{**_ACME, "senate_id": "400000001"},
            report_type="RR",
            reg_type="2",
            signed_date="7/1/2026 10:00:00 AM",
            effective_date="6/1/26",
            alis=_of(ali_code="TAX") + "<ali_code/><ali_code>HCR</ali_code>",
            lobbyists=_lobbyist("Ann", "Lee", "Aide, Sen. Doe") + _lobbyist() + _lobbyist("Bo"),
            affiliated_orgs=f"<affiliated_org>{_ORG}</affiliated_org>",
            foreign_entities=f"<foreign_entity>{_ENTITY}</foreign_entity>",
            convictions=f"<conviction_detail>{_CONVICTED}</conviction_detail>",
        ),
        "300000002.xml": _filing(
            "LOBBYINGDISCLOSURE2",
            **_ACME,
            report_type="Q3",
            signed_date="10/19/2026 4:05:06 PM",
            income="40000.0",
            contact_email="ann@smithlee.example",
            alis=_BLANK
            + _activity("TAX", "H.R. 1", "U.S. SENATE,,Energy, Dept of", _lobbyist("Ann", "Lee")),
        ).replace(b"<contact_phone></contact_phone>", b""),
        # an amendment with a character XML has no place for
        "300000003.xml": _filing(
            "LOBBYINGDISCLOSURE2",
            **{**_ACME, "senate_id": "400000001--12"},
            report_type="3A",
            signed_date="10/20/2026 4:05:06 PM",
            income="50000.0",
            alis=_activity("TAX", "H.R.&#x2; 1", "U.S. SENATE", _lobbyist("Ann", "Lee")),
        ),
    },
    "LC/2026_MidYear_XML.zip": {
        "700000001.xml": _filing(
            "CONTRIBUTIONDISCLOSURE",
            **_GAVE,
            filer_type="L",
            lobbyist_first_name="Ann",
            lobbyist_middle_name="B.",
            lobbyist_last_name="Lee",
            amendment="false",
            no_contributions="false",
            contributions=_gift("$1,000 .00", "5-1-26") + _gift("50.00a", "5/1/2026a"),
        ),
        "700000002.xml": _filing(
            "CONTRIBUTIONDISCLOSURE",
            **_GAVE,
            filer_type="O",
            amendment="False",
            no_contributions="true",
            pacs="<pac><name>Smith &amp; Lee PAC</name></pac>",
        ),
        "700000003.xml": bytes(9),
    },
}


def _unreadable(content: bytes) -> bool:
    return b"&#x2;" in content or not any(content)


def _landed() -> Mapping[str, pl.DataFrame]:
    """The rows of each raw table."""
    forms: dict[FormName, list[Mapping[str, object]]] = {name: [] for name, _ in FORMS.values()}
    unreadable: list[Mapping[str, object]] = []
    archives: list[Mapping[str, object]] = []
    for filename, files in _ZIPS.items():
        for member, content in files.items():
            row: dict[str, object] = {"filename": filename, "member_name": member}
            if _unreadable(content):
                error = "reference to invalid character number: line 1, column 9"
                unreadable.append(row | {"error": error, "content": content} | _LINEAGE)
            else:
                form, texts = read(content)
                forms[form].append(row | texts | _LINEAGE)
        archives.append(
            {
                "filename": filename,
                "url": f"https://house.example/{filename}",
                "name": filename[3:],
                "last_modified": _AS_AT,
                "bytes": 1,
                "sha256": sha256(filename.encode()).hexdigest(),
                "contents_sha256": sha256(filename.encode()).hexdigest(),
                "files": len(files),
                "unreadable_files": sum(map(_unreadable, files.values())),
            }
            | _LINEAGE
        )
    # one more is listed than has landed
    listed: Sequence[str] = [*_ZIPS, "LC/2026_YearEnd_XML.zip"]
    listings: list[Mapping[str, object]] = [
        {"filename": f"{f[:3]}list.json", "row_no": n, "name": f[3:], "file": f[3:]} | _LINEAGE
        for n, f in enumerate(listed, 1)
    ]
    text = {"filename": pl.String(), "member_name": pl.String()}
    return {
        "listings": pl.DataFrame(listings),
        "archives": pl.DataFrame(archives),
        "unreadable": pl.DataFrame(unreadable),
    } | {
        name: pl.DataFrame(
            forms[name],
            text | schema(layout) | {"error_elements": pl.List(pl.String())} | _LINEAGE_TYPES,
        )
        for name, layout in FORMS.values()
    }


RAW: Final[Mapping[str, pl.DataFrame]] = {
    table("raw", "house.lobbying_disclosures", name): rows for name, rows in _landed().items()
}
