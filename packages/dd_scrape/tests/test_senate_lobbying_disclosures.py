"""``dd_scrape.senate.lobbying_disclosures``: a listing is read whole whatever the API does to it
meanwhile, and a run adds only the records that are new or changed.

``Api`` stands in for LDA.gov at ``download``: it filters, orders and pages as the API does, and
gives records that share an instant in an order of its own on every request.
"""

import gzip
import json
import random
import re
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from itertools import pairwise
from pathlib import Path
from typing import Final
from urllib.parse import parse_qsl, urlsplit

import niquests
import polars as pl
import pytest
from canned import Canned, Sent

from dd_scrape._run import RUN_STAMP, Run
from dd_scrape.senate.lobbying_disclosures import _lake, _source, parts
from dd_scrape.senate.lobbying_disclosures._source import (
    SHAPES,
    Cache,
    Endpoint,
    Json,
    Listing,
    by_id,
    read,
    strays,
)

type Lake = Callable[[str], pl.DataFrame]

SERVED: Final = datetime(2026, 12, 31, 20, 0, 0, tzinfo=UTC)
RUNS: Final = [SERVED + timedelta(days=n) for n in range(4)]
YEAR: Final = _lake.Part("filings_2016", "filings", 2016)
RAW: Final = "lake.raw.senate.lobbying_disclosures"


def blank(endpoint: Endpoint, **values: Json) -> dict[str, Json]:
    """A record of ``endpoint`` with every key, blank but for ``values``."""
    lists = ("lobbying_activities", "conviction_disclosures", "pacs", "contribution_items")
    texts = {
        k: ([] if k in lists or k.endswith(("entities", "organizations")) else "")
        for k in SHAPES[endpoint]
    }
    typed = {k: None for k in ("house_registrant_id", "registrant_different_address") if k in texts}
    return {**texts, **typed, **values}


def filing(
    n: int, posted: str, *, income: str = "10000.00", name: str = "FIRM", client_id: int = 9
) -> dict[str, Json]:
    """The ``n``-th filing of 2016, of the registrant 7 as ``name`` for a client."""
    firm = blank("registrants", id=7, name=name)
    client: dict[str, Json] = dict.fromkeys(SHAPES["clients"].keys() - {"registrant"}, None)
    return blank(
        "filings",
        filing_uuid=f"uuid-{n:04d}",
        filing_year=2016,
        dt_posted=posted,
        income=income,
        registrant=firm,
        client={**client, "id": client_id},
    )


class Api:
    """LDA.gov, in place of ``_source.download``."""

    def __init__(self) -> None:
        self.filings: list[dict[str, Json]] = []
        self.registrants: list[dict[str, Json]] = []
        self.clients: list[dict[str, Json]] = []
        self.asked: list[str] = []
        self.before: Callable[[int], None] = lambda _: None
        """Called with the number of a request before it is answered."""
        self.random: random.Random = random.Random(7)  # noqa: S311

    def __call__(self, url: str, dest: Path) -> Path:
        self.before(len(self.asked) + 1)
        self.asked.append(url)
        asks = dict(parse_qsl(urlsplit(url).query))
        endpoint = urlsplit(url).path.split("/")[-2]
        found = {"registrants": self.registrants, "clients": self.clients}.get(
            endpoint, self.filings
        )
        found = [
            r
            for r in self.random.sample(found, len(found))
            if asks.get("filing_year", "") in ("", str(r.get("filing_year")))
            and asks.get("id", "") in ("", str(r.get("id")))
            and asks.get("filing_dt_posted_after", "") <= str(r.get("dt_posted", ""))
            and str(r.get("dt_posted", "")) <= asks.get("filing_dt_posted_before", "9")
        ]
        ordering = asks.get("ordering", "dt_posted")
        order = ordering.removeprefix("-")
        found.sort(key=lambda r: f"{r.get(order, '')!s:>40}", reverse=ordering != order)
        size, page = int(asks.get("page_size", 25)), int(asks.get("page", 1))
        body: Json = {
            "count": len(found),
            "next": None,
            "previous": None,
            "results": [*found[size * (page - 1) : size * page]],
        }
        if page > 1 and size * (page - 1) >= len(found):
            body = {"detail": "Invalid page."}
        held = dest.with_name(f"{dest.name}_{SERVED:{RUN_STAMP}}.gz")
        held.write_bytes(gzip.compress(json.dumps(body).encode()))
        return held


@pytest.fixture
def api(monkeypatch: pytest.MonkeyPatch) -> Api:
    fake = Api()
    monkeypatch.setattr(_source, "download", fake)
    return fake


def client(n: int) -> dict[str, Json]:
    """The client ``n`` of the registrant 7."""
    typed = dict.fromkeys(("client_id", "client_government_entity", "client_self_select"))
    return blank("clients", id=n, registrant=blank("registrants", id=7)) | typed


def listing(year: int = 2016) -> Listing:
    query = f"filings/?filing_year={year}&ordering=dt_posted"
    return Listing("filings", "all", query, date(2016, 1, 1), date(2016, 12, 31))


def test_the_windows_of_a_year_hold_every_day_once() -> None:
    days = _lake.windows(2016, date(1900, 1, 1), date(2026, 12, 30))
    assert (days[0][0], days[-1][1]) == (date(1900, 1, 1), date(2026, 12, 30))
    assert all(end + timedelta(days=1) == start for (_, end), (start, _) in pairwise(days))
    assert (date(2016, 7, 1), date(2016, 7, 31)) in days
    assert _lake.windows(2016, date(2026, 12, 31), date(2026, 12, 30)) == []


def test_records_that_share_an_instant_in_no_fixed_order_are_all_read(
    api: Api, tmp_path: Path
) -> None:
    single = [filing(n, f"2016-01-01T00:{n:02d}:00-05:00") for n in range(20)]
    few = [filing(n, "2016-02-01T00:00:00-05:00") for n in range(20, 30)]  # over the first page
    many = [filing(n, "2016-08-16T00:00:00-04:00") for n in range(30, 200)]
    api.filings = [*many, *single, *few]
    got = read(listing(), Cache.of(tmp_path))
    assert (len(got.records), got.count) == (200, 200)
    assert got.requests > 8  # some page was asked again


def test_a_month_whose_order_will_not_settle_is_read_by_its_days(
    api: Api, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(_lake, "ROUNDS", 0)
    api.filings = [filing(n, f"2016-07-{n % 2 + 1:02d}T00:00:00-04:00") for n in range(100)]
    got = [*_lake.settled("filings", 2016, date(2016, 7, 1), date(2016, 7, 2), Cache.of(tmp_path))]
    assert [len(read_as.records) for _, read_as in got] == [50, 50]
    assert [one.first.day for one, _ in got] == [1, 2]


def test_a_listing_that_changes_while_it_is_read_is_read_again(api: Api, tmp_path: Path) -> None:
    api.filings = [filing(n, f"2016-01-01T01:{n:02d}:00-05:00") for n in range(60)]

    def remove(request: int) -> None:
        if request == 2:
            del api.filings[0]

    api.before = remove
    got = read(listing(), Cache.of(tmp_path))
    assert (len(got.records), got.restarts) == (59, 1)
    assert "uuid-0000" not in got.records


def test_a_list_of_ids_that_shrinks_while_it_is_read_skips_none(api: Api, tmp_path: Path) -> None:
    api.registrants = [blank("registrants", id=n, dt_updated="") for n in range(1, 101)]

    def remove(request: int) -> None:
        if request == 3:
            del api.registrants[:3]

    api.before = remove
    read_ids = {k for page in by_id("registrants", Cache.of(tmp_path)) for k in page.records}
    assert read_ids == {str(n) for n in range(1, 101)}


def test_a_list_of_ids_cut_short_goes_on_from_the_page_before(api: Api, tmp_path: Path) -> None:
    api.registrants = [blank("registrants", id=n, dt_updated="") for n in range(1, 101)]
    reading = by_id("registrants", Cache.of(tmp_path))
    next(reading), next(reading)
    # meanwhile one is removed and one added: the count stands, and all others move up a place
    api.registrants = [blank("registrants", id=n, dt_updated="") for n in range(2, 102)]
    read_ids = {k for page in by_id("registrants", Cache.of(tmp_path)) for k in page.records}
    assert read_ids == {str(n) for n in range(1, 102)}


def test_a_page_that_is_not_json_is_asked_for_again_and_never_held(
    naps: list[float], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    sent: Sent = []
    headers = {"Date": "Thu, 31 Dec 2026 20:00:00 GMT"}
    url = f"{_source.BASE}clients/?page=1"
    monkeypatch.setitem(_source.SESSION.adapters, "https://", Canned(200, headers, b"<html>", sent))
    with pytest.raises(json.JSONDecodeError):
        _source.download(url, tmp_path / "a")
    assert len(sent) == 12
    assert [*tmp_path.iterdir()] == []
    monkeypatch.setitem(_source.SESSION.adapters, "https://", Canned(403, headers, b"{}", sent))
    with pytest.raises(niquests.exceptions.HTTPError):  # refused: asked once
        _source.download(url, tmp_path / "a")
    assert len(sent) == 13
    monkeypatch.setitem(_source.SESSION.adapters, "https://", Canned(200, headers, b"{}", sent))
    held = _source.download(url, tmp_path / "a")
    assert (held.name, gzip.decompress(held.read_bytes())) == ("a_20261231T200000Z.gz", b"{}")
    assert min(naps[-1:]) > 4  # the pace


def test_a_key_the_api_adds_drops_or_nests_is_named() -> None:
    sent = filing(1, "2016-01-01T00:00:00-05:00")
    assert not [*strays(sent, SHAPES["filings"], "filing")]
    del sent["income"]
    sent |= {"extra": 1, "expenses": ["1"], "foreign_entities": [{"name": "A"}]}
    odd = {*strays(sent, SHAPES["filings"], "filing")}
    assert {"filing.income", "filing.extra", "filing.expenses"} < odd
    assert "filing.foreign_entities.ppb_city" in odd


def test_a_run_lands_only_what_is_new_or_changed(
    api: Api, lake: Lake, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(_lake, "BATCH_REQUESTS", 2)

    def rows(run: int, mode: _lake.Mode) -> dict[str, int]:
        landed = _lake.scrape(YEAR, Run(RUNS[run], Path(".cache")), mode)
        return {re.sub(r".*\.", "", x.table): x.rows for x in landed}

    api.filings = [filing(n, f"2016-07-{n % 28 + 1:02d}T00:00:00-04:00") for n in range(100)]

    def cut(request: int) -> None:
        if request > 12:
            raise ConnectionError

    api.before = cut
    with pytest.raises(ConnectionError):
        rows(0, "from-scratch")
    api.before = lambda _: None
    rows(0, "from-scratch")  # resumed: the same run, and nothing asked again
    assert not {*api.asked[:12]} & {*api.asked[12:]}
    sql = f"select count(*) as n, count(distinct dd_sourced_at) as runs from {RAW}.filings"  # noqa: S608
    assert lake(sql).rows() == [(100, 1)]

    api.filings = [  # the registrant changed its name: no filing did
        filing(n, f"2016-07-{n % 28 + 1:02d}T00:00:00-04:00", name="NEW") for n in range(100)
    ]
    assert rows(1, "if-changed") == {}
    api.filings += [filing(100, "2026-12-31T09:00:00-05:00")]
    assert rows(2, "if-changed") == {"filings": 1, "listings": 2}

    api.filings = [*api.filings[1:], filing(1, "2016-07-02T00:00:00-04:00", income="1.00")][1:]
    assert rows(3, "from-scratch")["filings"] == 1
    assert lake(f"select id from {RAW}.unlisted").rows() == [("uuid-0000",)]  # noqa: S608
    total = f"select count, records from {RAW}.listings where kind = 'total' order by dd_sourced_at"  # noqa: S608
    assert lake(total).rows() == [(100, 100), (101, 101), (100, 100)]


def test_a_later_run_reads_the_ids_that_one_cut_short_did_not(
    api: Api, lake: Lake, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(_lake, "BATCH_REQUESTS", 2)
    clients = parts()["clients"]
    api.clients = [client(n) for n in range(1, 101)]
    _lake.scrape(clients, Run(RUNS[0], Path(".cache")), "from-scratch")
    api.clients = [client(n) for n in range(1, 301)]

    def cut(request: int) -> None:
        if request > 10:
            raise ConnectionError

    api.before = cut
    with pytest.raises(ConnectionError):
        _lake.scrape(clients, Run(RUNS[1], Path(".cache")), "if-changed")
    api.before = lambda _: None
    _lake.scrape(clients, Run(RUNS[2], Path(".cache")), "if-changed")
    _lake.scrape(clients, Run(RUNS[1], Path(".cache")), "if-changed")  # overtaken, and resumed
    sql = f"select count(*), count(distinct id) from {RAW}.clients"  # noqa: S608
    assert lake(sql).rows() == [(300, 300)]


def test_a_new_client_is_found_below_the_ids_of_the_old_ones(api: Api, lake: Lake) -> None:
    clients = parts()["clients"]
    old = [client(n) for n in range(100_000, 100_100)]
    api.clients = [*(client(n) for n in range(44_400, 44_460)), *old]
    _lake.scrape(clients, Run(RUNS[0], Path(".cache")), "from-scratch")
    api.clients += [client(n) | {"client_id": "New"} for n in range(44_460, 44_500)]
    api.asked.clear()
    _lake.scrape(clients, Run(RUNS[1], Path(".cache")), "if-changed")
    assert len(api.asked) == 5  # from the page before the last of them on, and the total
    sql = f"select client_id, count(*) from {RAW}.clients group by all order by 2"  # noqa: S608
    assert lake(sql).rows() == [("New", 40), (None, 160)]


def test_an_id_that_a_filing_names_and_its_list_missed_is_asked_for(api: Api, lake: Lake) -> None:
    run = Run(RUNS[0], Path(".cache"))
    api.clients = [client(n) for n in (1, 2, 9)]
    _lake.scrape(parts()["clients"], run, "from-scratch")
    api.clients = [client(n) for n in (1, 2, 5, 9, 12)]
    api.filings = [filing(n, "2016-07-01T00:00:00-04:00", client_id=n) for n in (2, 4, 5, 12)]
    _lake.scrape(YEAR, run, "from-scratch")
    _lake.scrape(parts()["clients_named"], run, "from-scratch")
    assert lake(f"select id from {RAW}.clients order by id").rows() == [(1,), (2,), (5,), (9,)]  # noqa: S608
    sql = f"select listing, count from {RAW}.listings where part = 'clients_named' and count < 2"  # noqa: S608
    assert lake(f"{sql} order by all").rows() == [("clients/?id=4", 0), ("clients/?id=5", 1)]
