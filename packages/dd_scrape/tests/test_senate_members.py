"""``dd_scrape.senate.members``: lists that stood together land as one snapshot, when changed."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Final

import polars as pl
import pytest

from dd_scrape._member_lists import Page
from dd_scrape._run import Run
from dd_scrape.senate import members

type Lake = Callable[[str], pl.DataFrame]

AT: Final = datetime(2026, 12, 22, 9, tzinfo=UTC)
CONTACT: Final = """<member><member_full>S (D-MD)</member_full><last_name>S</last_name>
<first_name>A</first_name><party>D</party><state>MD</state><address>1 Hart</address>
<phone>{1}</phone><email>e</email><website>w</website><class>Class I</class>
<bioguide_id>S{0:06}</bioguide_id></member>"""
SENATOR: Final = """<senator lis_member_id="S{0}"><name><prefix>Ms.</prefix><first>A</first>
<last>S</last><suffix></suffix></name><party>D</party><state>MD</state><homeTown>H</homeTown>
<stateRank>1</stateRank><bioguideId>S{0:06}</bioguideId><office>1 Hart</office><committees>
<committee code="SLIN00">Select Committee on Intelligence</committee></committees></senator>"""
COMMITTEE: Final = b"""<committee_membership><committees><majority_party>R</majority_party>
<committee_name>Select Committee on Intelligence</committee_name>
<committee_code>SLIN00</committee_code><members><member><name><first>A</first><last>S</last></name>
<state>MD</state><party>D</party><position>Member</position></member></members>
</committees></committee_membership>"""


def served(phone: str, day: int, committees: datetime = AT) -> Callable[[str, Path], Page]:
    """A ``fetch`` of the Senate's lists as rewritten on that day of December."""

    def fetch(url: str, into: Path) -> Page:
        into.mkdir(parents=True, exist_ok=True)
        if url == members.CONTACTS:
            people = "".join(CONTACT.format(n, phone) for n in range(100))
            stamp = f"<last_updated>2026-12-{day}T10:08:00-05:00</last_updated>"
            body = f"<contact_information>{people}{stamp}</contact_information>".encode()
        elif url == members.LIS:
            people = "".join(SENATOR.format(n) for n in range(100))
            stamp = f"<date>Tuesday, December {day}, 2026</date><time>5:00:13 AM EST</time>"
            body = f"<senators><lastUpdate>{stamp}</lastUpdate>{people}</senators>".encode()
        elif url.endswith("SLIN.xml"):
            return Page(COMMITTEE, committees)
        else:
            body = f'<option value="/{members.MEMBERSHIPS}SLIN.htm">'.encode()
        return Page(body, AT)

    return fetch


def unmoved(_: str) -> datetime:
    return AT


def test_the_lists_land_as_one_snapshot_when_more_than_their_clocks_changed(
    lake: Lake, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(members, "modified", unmoved)
    landings: list[int] = []
    for day, phone in ((22, "1"), (23, "1"), (24, "2")):
        monkeypatch.setattr(members, "fetch", served(phone, day))
        run = Run(datetime(2026, 12, day, tzinfo=UTC), tmp_path)
        landings.append(len(members.lists(run, "if-changed")))
    assert landings == [5, 0, 5]
    runs = lake("select distinct dd_sourced_at::date::text d from lake.raw.senate.members.senators")
    assert sorted(runs["d"]) == ["2026-12-22", "2026-12-24"]


def test_lists_that_changed_while_they_were_read_or_are_of_two_days_are_not_kept(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    run = Run(AT, tmp_path)
    monkeypatch.setattr(members, "modified", unmoved)
    monkeypatch.setattr(members, "fetch", served("1", 22, AT - timedelta(days=1)))
    with pytest.raises(ValueError, match="files are not of 2026-12-22"):
        members.snapshot(run)
    monkeypatch.setattr(members, "fetch", served("1", 22, AT + timedelta(minutes=10)))
    with pytest.raises(ValueError, match="while the lists were read"):
        members.snapshot(run)
    assert not (run.dir("senate.members") / "lists").exists()
