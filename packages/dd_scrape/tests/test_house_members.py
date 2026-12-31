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


def test_the_first_roll_call_of_a_month_and_the_last_land_once(
    lake: Lake, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    days: list[str] = ["6-Jan", "7-Jan", "3-Feb"]

    def fetch(url: str, _: Path) -> Page:
        name: str = url.removeprefix(members.CLERK)
        if name == "/evslegacy/2026/index.asp":
            return Page("".join(LINE.format(n, d) for n, d in enumerate(days, 1)).encode(), AT)
        number = int(name[-7:-4])
        return Page(ROLL.format(number, days[number - 1]).encode(), AT)

    monkeypatch.setattr(members, "fetch", fetch)
    monkeypatch.setattr(members, "FIRST_ROLL_CALLS", 2026)
    calls, rosters = (f"lake.raw.house.members.{t}" for t in ("roll_calls", "roll_call_members"))
    first, second = (Run(datetime(2026, 12, day, tzinfo=UTC), tmp_path) for day in (23, 24))
    assert members.roll_calls(first, "from-scratch") == [Landed(calls, 2), Landed(rosters, 2)]
    assert members.roll_calls(first, "from-scratch") == []  # resumed after it landed
    assert members.roll_calls(second, "if-changed") == []
    days.append("4-Feb")
    assert members.roll_calls(second, "if-changed") == [Landed(calls, 1), Landed(rosters, 1)]
    assert lake("select filename from lake.raw.house.members.roll_calls")[
        "filename"
    ].sort().to_list() == [f"evs/2026/roll00{n}.xml" for n in (1, 3, 4)]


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
