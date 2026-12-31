"""``dd_scrape.gleif.code_lists``: a list lands whole, as sent and of one version, or not at all."""

import io
import json
from collections.abc import Callable, Mapping
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Final

import niquests
import polars as pl
import pytest

from dd_scrape import cli
from dd_scrape._run import Run
from dd_scrape.gleif import code_lists
from dd_scrape.gleif.code_lists import API, CSVS, SITE, CodeList, scrape
from duckdata import current

type Lake = Callable[[str], pl.DataFrame]
type Site = dict[str, tuple[str, bytes]]
"""What GLEIF answers to a URL: the address it redirects to, and the body."""

SLUG: Final = CSVS["jurisdictions"].slug
PAGE: Final = f"{SITE}/en/lei-data/code-lists/{SLUG}"
FILE: Final = f"{SITE}/lei-data/code-lists/{SLUG}/gleif_acceptedjurisdictions_v1.6.csv"
BODY: Final = '\ufeff"Jurisdiction","Code","Type"\n"Namibia","NA","COUNTRY_ONLY"\n"Nowhere","",""\n'


def served(stamp: int, body: str) -> tuple[str, bytes]:
    """The file as a server answers that put it there at ``stamp``."""
    return f"{SITE}/media/pages/lei-data/code-lists/{SLUG}/b2f0-{stamp}/x.csv", body.encode()


def paged(total: int, last: int, *items: tuple[str, Mapping[str, object]]) -> tuple[str, bytes]:
    """A page of the API, of items with an id and attributes."""
    page: dict[str, object] = {
        "meta": {"pagination": {"total": total, "lastPage": last}},
        "data": [{"id": key, "attributes": attributes} for key, attributes in items],
    }
    return API, json.dumps(page).encode()


def asked(path: str, page: int = 1) -> str:
    """The URL of a page of the API's list at ``path``."""
    return f"{API}/{path}?page[size]=10000&page[number]={page}"


@pytest.fixture
def site(monkeypatch: pytest.MonkeyPatch, naps: list[float]) -> Site:
    """GLEIF with one CSV and one country; a test changes what it answers."""
    answers: Site = {
        PAGE: (PAGE, f'<a href="{FILE}">'.encode()),
        FILE: served(1795684639, BODY),
        asked("countries"): paged(1, 1, ("NA", {"code": "NA", "name": "Namibia"})),
    }

    def get(url: str) -> niquests.Response:
        resp = niquests.Response()
        resp.status_code = 200
        resp.url, body = answers[url]
        resp.headers["Date"] = "Thu, 31 Dec 2026 10:21:33 GMT"
        resp.raw = io.BytesIO(body)
        return resp

    monkeypatch.setattr(code_lists, "get", get)
    return answers


def run(day: int) -> Run:
    """The run of a day of January 2027, its directory made."""
    made = Run(datetime(2027, 1, day, tzinfo=UTC), Path("cache"))
    made.dir("gleif.code_lists").mkdir(parents=True)
    return made


def test_a_file_lands_as_sent_with_its_version_and_when_it_was_put_there(
    lake: Lake, site: Site
) -> None:
    first = run(1)
    scrape("jurisdictions", first, "from-scratch")
    put, day = datetime(2026, 11, 26, 9, 17, 19, tzinfo=UTC), date(2026, 11, 26)
    assert lake("from lake.raw.gleif.code_lists.jurisdictions order by row_no").rows() == [
        (1, "Namibia", "NA", "COUNTRY_ONLY", "1.6", FILE, day, put, first.sourced_at),
        (2, "Nowhere", "", "", "1.6", FILE, day, put, first.sourced_at),
    ]


def test_an_issuer_lands_with_its_accreditations(lake: Lake, site: Site) -> None:
    issuer = {
        "lei": "LOU", "name": "N", "marketingName": "M", "website": "W", "accreditationDate": "D",
    }  # fmt: skip
    right = {
        "countryCode": "NA", "accreditedAs": "A", "startDate": "S", "endDate": None,
        "isAccreditedForFunds": True,
    }  # fmt: skip
    site[asked("lei-issuers")] = paged(1, 1, ("LOU", issuer))
    site[asked("lei-issuers/LOU/jurisdictions")] = paged(1, 1, ("1", right))
    scrape("issuers", run(1), "from-scratch")
    assert lake(
        "select lei, marketingname, jurisdictions->>'/0/attributes/countryCode' "
        "from lake.raw.gleif.code_lists.issuers"
    ).rows() == [("LOU", "M", "NA")]


@pytest.mark.parametrize("name", ["jurisdictions", "countries"])
def test_only_a_list_that_changed_lands_again(lake: Lake, site: Site, name: CodeList) -> None:
    assert scrape(name, run(1), "if-changed")
    site[FILE] = served(1795684672, BODY)  # the other server's copy
    assert scrape(name, run(2), "if-changed") == []
    site[FILE] = served(1795684672, BODY.replace("Nowhere", "Somewhere"))
    site[asked("countries")] = paged(1, 1, ("NA", {"code": "NA", "name": "Namibia (the)"}))
    assert scrape(name, run(3), "if-changed")


def test_a_list_that_goes_back_lands_once_and_is_current(lake: Lake, site: Site) -> None:
    older = site[FILE]
    scrape("jurisdictions", run(1), "if-changed")
    site[FILE] = served(1796000000, BODY.replace("Nowhere", "Somewhere"))
    scrape("jurisdictions", run(2), "if-changed")
    site[FILE] = older
    assert scrape("jurisdictions", run(3), "if-changed")
    assert scrape("jurisdictions", run(4), "if-changed") == []
    names = f"select jurisdiction from {current('lake.raw.gleif.code_lists.jurisdictions')}"  # noqa: S608
    assert lake(f"{names} order by row_no").rows() == [("Namibia",), ("Nowhere",)]


@pytest.mark.parametrize(
    ("name", "answers", "says"),
    [
        ("jurisdictions", {FILE: served(1795684639, BODY.replace("Type", "Kind"))}, "Kind"),
        (
            "jurisdictions",
            {PAGE: (PAGE, f"href='{FILE}' href='b.CSV?v=2'".encode())},
            "not one CSV",
        ),
        (
            "countries",
            {
                asked("countries"): paged(2, 2, ("NA", {"code": "NA", "name": "Namibia"})),
                asked("countries", 2): paged(3, 2, ("NR", {"code": "NR", "name": "Nauru"})),
            },
            "changed between pages",
        ),
        ("countries", {asked("countries"): paged(1, 1, ("NA", {"code": "NA"}))}, "'name'"),
    ],
)
def test_a_list_not_whole_or_not_as_known_does_not_land(
    lake: Lake, site: Site, name: CodeList, answers: Site, says: str
) -> None:
    site |= answers
    with pytest.raises(ValueError, match=says):
        scrape(name, run(1), "from-scratch")
    assert lake(f"from lake.raw.gleif.code_lists.{name}").is_empty()


def test_a_list_that_fails_leaves_the_others_landed(
    lake: Lake, site: Site, capsys: pytest.CaptureFixture[str]
) -> None:
    site[FILE] = served(1795684639, "")
    with pytest.raises(SystemExit):
        cli.main("scrape", "--from-scratch", "gleif", "code_lists", "jurisdictions", "countries")
    assert capsys.readouterr().err == (
        "failed; what is left:\n  just scrape --from-scratch gleif code_lists jurisdictions\n"
    )
    assert lake("from lake.raw.gleif.code_lists.countries").height == 1
