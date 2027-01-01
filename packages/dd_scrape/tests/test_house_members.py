"""``dd_scrape.house.members``: which roll calls are taken, and an XML read whole or refused."""

from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Final
from xml.etree import ElementTree as ET

import polars as pl
import pytest

from dd_scrape._member_lists import Page, flat, row
from dd_scrape._run import Landed, Run
from dd_scrape.house import members

type Lake = Callable[[str], pl.DataFrame]

AT: Final = datetime(2026, 12, 22, 9, tzinfo=UTC)
FOLDER: Final = f"{members.CLERK}/evslegacy/2026"
LINE: Final = (
    '<TR><TD><A HREF="http://clerk.house.gov/cgi-bin/vote.asp?year=2026&rollnumber={0}">{0}</A>'
    '</TD>\n<TD><FONT FACE="Arial" SIZE="-1">{1}</FONT></TD>'
)
ROLL: Final = """<rollcall-vote><vote-metadata><majority>R</majority><congress>119</congress>
<session>2nd</session><chamber>U.S. House of Representatives</chamber>
<rollcall-num>{0}</rollcall-num><legis-num>H R 1</legis-num><vote-question>Q</vote-question>
<vote-type>RECORDED VOTE</vote-type><vote-result>Passed</vote-result>
<action-date>{1}-2026</action-date><action-time time-etz="16:41">4:41 PM</action-time>
<vote-desc></vote-desc><vote-totals><totals-by-vote><total-stub>Totals</total-stub>
<yea-total>1</yea-total><nay-total>0</nay-total><present-total>0</present-total>
<not-voting-total>0</not-voting-total></totals-by-vote></vote-totals></vote-metadata>
<vote-data><recorded-vote><legislator name-id="A000370" sort-field="Adams"
unaccented-name="Adams" party="D" state="NC" role="legislator">Adams</legislator>
<vote>Aye</vote></recorded-vote></vote-data></rollcall-vote>"""
LISTED: Final = "<url><loc>https://a/{0}</loc><lastmod>2026</lastmod></url>"
MODS: Final = """<mods xmlns="http://www.loc.gov/mods/v3"><titleInfo><title>T</title></titleInfo>
<originInfo><dateIssued>1995-01-04</dateIssued></originInfo><extension><accessId>{0}</accessId>
<collectionCode>{1}</collectionCode>
<congMember bioGuideId="S000001" gpoId="7" congress="97" role="VOTED YES">
<name type="authority-other">Al</name></congMember>
<congMember bioGuideId="S000001" gpoId="7" congress="97" role="VOTED YES">
<name type="authority-other">Al</name></congMember>
<congMember congress="97" role="SPEAKING"><name type="parsed">Mr. X</name></congMember>
</extension></mods>"""


def test_the_first_roll_call_of_a_month_and_the_last_land_once_and_when_corrected(
    lake: Lake, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    days: list[str] = ["6-Jan", "7-Jan", "3-Feb"]
    roll: list[str] = [ROLL]

    def fetch(url: str, _: Path) -> Page:
        name: str = url.removeprefix(members.CLERK)
        if name.endswith("/index.asp"):  # of 2026, and of 2027 before its first roll call
            return Page("".join(LINE.format(n, d) for n, d in enumerate(days, 1)).encode(), AT)
        number = int(name[-7:-4])
        return Page(roll[0].format(number, days[number - 1]).encode(), AT)

    monkeypatch.setattr(members, "fetch", fetch)
    monkeypatch.setattr(members, "FIRST_ROLL_CALLS", 2026)
    calls, rosters = (f"lake.raw.house.members.{t}" for t in ("roll_calls", "roll_call_members"))
    first, second, third = (
        Run(datetime(*day, tzinfo=UTC), tmp_path)
        for day in ((2026, 12, 23), (2027, 1, 1), (2027, 1, 2))
    )
    assert members.roll_calls(first, "from-scratch") == [Landed(calls, 2), Landed(rosters, 2)]
    assert members.roll_calls(first, "from-scratch") == []  # resumed after it landed
    assert members.roll_calls(second, "if-changed") == []
    days.append("4-Feb")
    assert members.roll_calls(second, "if-changed") == [Landed(calls, 1), Landed(rosters, 1)]
    roll[0] = ROLL.replace("Aye", "No")
    assert members.roll_calls(third, "if-changed") == [Landed(calls, 3), Landed(rosters, 3)]
    assert lake("select distinct filename from lake.raw.house.members.roll_calls")[
        "filename"
    ].sort().to_list() == [f"evs/2026/roll00{n}.xml" for n in (1, 3, 4)]


def test_every_years_bills_an_issue_a_month_and_every_old_hearing_are_read_once(
    lake: Lake, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    issues: list[str] = [
        f"CREC-1995-{d}" for d in ("01-04-v140", "01-04-v141", "01-05", "01-06", "02-01")
    ]

    def fetch(url: str, _: Path) -> Page:
        name: str = url.rpartition("/")[2]
        of: str = name.partition("_")[0]
        if name.endswith("_index.xml"):
            body = f"<loc>{members.GPO}/{of}_1995_sitemap.xml</loc>"
            body += f"<loc>{members.GPO}/{of}_1981_sitemap.xml</loc>" * (of == "CHRG")
        elif name == "CREC_1995_sitemap.xml":
            body = f"<u>{''.join(LISTED.format(issue) for issue in issues)}</u>"
        elif name == "HOB_1995_sitemap.xml":
            body = f"<u>{LISTED.format('HOB-1995')}</u>"
        elif name == "CHRG_1981_sitemap.xml":
            body = f"<u>{LISTED.format('CHRG-97hhrg1')}</u>"
        else:
            package: str = url.split("/")[-2]
            body = MODS.format(package, package.partition("-")[0])
        return Page(body.encode(), AT)

    monkeypatch.setattr(members, "fetch", fetch)
    first, second = (Run(datetime(1995, 2, day, tzinfo=UTC), tmp_path) for day in (23, 24))
    records, people = (f"lake.raw.house.members.{t}" for t in ("gpo_records", "gpo_record_members"))
    assert members.records(first, "from-scratch") == [Landed(records, 4), Landed(people, 8)]
    assert members.records(first, "from-scratch") == []  # resumed after it landed
    assert members.records(second, "if-changed") == []
    assert sorted(
        lake("select package_id from lake.raw.house.members.gpo_records")["package_id"]
    ) == [*("CHRG-97hhrg1", "CREC-1995-01-04-v141", "CREC-1995-01-05", "HOB-1995")]
    named = lake(
        "select role, mentions, names_other, ids_other "
        "from lake.raw.house.members.gpo_record_members where package_id like 'CHRG%'"
    )
    assert sorted(named.rows()) == [
        ("SPEAKING", 1, "[]", "{}"),
        ("VOTED YES", 2, '["Al"]', '{"gpoId": "7"}'),
    ]


def test_an_element_unknown_missing_or_repeated_is_refused() -> None:
    state = ET.fromstring('<state postal-code="AK"><fullname>Alaska</fullname></state>')
    columns = {"@postal-code": "state", "fullname": "state_name"}
    assert row(flat(state), columns) == {"state": "AK", "state_name": "Alaska"}
    with pytest.raises(ValueError, match="sent but not known: fullname"):
        row(flat(state), {"@postal-code": "state"})
    with pytest.raises(ValueError, match="known but not sent: capital"):
        row(flat(state), columns | {"capital": "capital"})
    state.append(state[0])
    with pytest.raises(ValueError, match="more than one fullname"):
        flat(state)
