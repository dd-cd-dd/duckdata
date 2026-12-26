"""FRED's catalog against a fake ``api.stlouisfed.org`` and a real ``tmp_path`` lake: two releases,
one source and a category tree with a leaf, in pages of two."""

import http
import io
import json
import shutil
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Final, override
from urllib.parse import parse_qsl

import niquests
import polars as pl
import pytest
from niquests.adapters import HTTPAdapter
from niquests.models import PreparedRequest
from urllib3.response import HTTPResponse

from dd_scrape._dataset import Flags, plan
from dd_scrape._run import Run
from dd_scrape.fred import _api, catalog
from duckdata import SOURCED_AT, current
from duckdata.registry import table

type Lake = Callable[[str], pl.DataFrame]
type Item = dict[str, object]

KEY: Final = "0123456789abcdef0123456789abcdef"
SPAN: Final[Item] = {"realtime_start": "2026-12-04", "realtime_end": "2026-12-04"}
RELEASES: Final[list[Item]] = [
    {"id": 18, **SPAN, "name": "H.15", "press_release": True, "link": "http://fed.example/h"},
    {"id": 189, **SPAN, "name": "S&P", "press_release": False},
]
SERIES: Final[list[Item]] = [
    {"id": sid, **SPAN, "title": sid, "last_updated": "2026-12-03 15:16:36-06"}
    | dict.fromkeys(("observation_start", "observation_end"), "2026-12-03")
    | dict.fromkeys(("frequency", "frequency_short", "units", "units_short"), "D")
    | dict.fromkeys(("seasonal_adjustment", "seasonal_adjustment_short"), "NSA")
    | {"popularity": 84, "group_popularity": 85}
    for sid in ("DFF", "DGS10", "SP500")
]
SERVED: Final[dict[str, list[Item]]] = {
    "releases": RELEASES,
    "sources": [{"id": 1, **SPAN, "name": "Board of Governors"}],
    "source/releases 1": RELEASES[:1],
    "release/series 18": SERIES,
    "release/series 189": [],
    "category/children 0": [{"id": 32991, "name": "Money, Banking, & Finance", "parent_id": 0}],
    "category/children 32991": [],
    "category/series 32991": SERIES[1:],
}
"""Every listing, by endpoint and the id asked for."""
ROWS: Final = {
    "releases": 2,
    "sources": 1,
    "source_releases": 1,
    "release_series": 3,
    "category_children": 1,
    "category_series": 2,
}


class Fred(HTTPAdapter):
    """``SERVED``, paged where a page is asked for; ``fails`` answers first, one failure each."""

    def __init__(self) -> None:
        super().__init__()
        self.asked: list[str] = []
        """Every request: its listing and offset."""
        self.fails: dict[str, list[int]] = {}
        """The statuses still to answer a listing with."""

    @override
    def send(self, request: PreparedRequest, *args: object, **kwargs: object) -> niquests.Response:
        assert isinstance(request.url, str)
        endpoint, _, query = request.url.removeprefix(f"{_api.BASE}/").partition("?")
        asked = dict(parse_qsl(query))
        assert (asked["api_key"], asked["file_type"]) == (KEY, "json")
        of = [v for k, v in asked.items() if k in ("source_id", "release_id", "category_id")]
        listing, offset = " ".join([endpoint, *of]), int(asked.get("offset", 0))
        self.asked.append(f"{listing} {offset}")
        items = SERVED[listing]
        name = {"sources": "sources", "category/children": "categories"}.get(
            endpoint, "seriess" if endpoint.endswith("/series") else "releases"
        )
        doc: Item = {name: items}
        if "limit" in asked:
            doc = {"count": len(items), name: items[offset:][: int(asked["limit"])]}
        status, body = 200, json.dumps(doc).encode()
        if failing := self.fails.get(listing):
            status, body = failing.pop(0), f"no answer to {KEY}".encode()
        raw = HTTPResponse(
            body=io.BytesIO(body),
            headers={"Last-Modified": "Thu, 03 Dec 2026 21:16:36 GMT"},
            status=status,
            reason=http.HTTPStatus(status).phrase,
            preload_content=False,
            request_method="GET",
        )
        return self.build_response(request, raw)


@pytest.fixture
def fred(monkeypatch: pytest.MonkeyPatch) -> Fred:
    fake = Fred()
    monkeypatch.setitem(_api.SESSION.adapters, "https://", fake)
    monkeypatch.setenv("FRED_API_KEY", KEY)
    monkeypatch.setattr(catalog, "LIMIT", 2)
    monkeypatch.setattr(_api, "BACKOFF_S", 0.0)
    return fake


def scrape(run: Run) -> dict[str, int]:
    """One crawl of ``run``: the rows landed per table."""
    run.dir.mkdir(parents=True, exist_ok=True)
    landing = plan(catalog.DATASET, catalog.DATASET.land, resumes=True).tasks(
        (), Flags(if_changed=False)
    )[""]
    return {target.rpartition(".")[2]: rows for target, rows in landing(run)}


def held(lake: Lake) -> dict[str, int]:
    return {
        name: lake(f"from {table('raw', 'fred.catalog', name)} select count(*)").item()
        for name in ROWS
    }


def test_a_crawl_lands_beside_the_last_whose_files_are_elsewhere(
    fred: Fred, lake: Lake, tmp_path: Path
) -> None:
    first, second = (
        Run("fred.catalog", datetime(2026, 12, day, tzinfo=UTC), tmp_path) for day in (4, 5)
    )
    assert scrape(first) == ROWS
    asked = [*(f"{listing} 0" for listing in SERVED), "release/series 18 2"]  # the one second page
    assert sorted(fred.asked) == sorted(asked)
    Path("duckdata").rename("elsewhere")
    assert scrape(second) == ROWS
    shutil.copytree("elsewhere", "duckdata", dirs_exist_ok=True)
    for name, rows in ROWS.items():
        target = table("raw", "fred.catalog", name)
        stamps = lake(f"select {SOURCED_AT} from {current(target)}")  # noqa: S608
        assert stamps.rows() == [(second.sourced_at,)] * rows
    assert held(lake) == {name: 2 * rows for name, rows in ROWS.items()}
    with pytest.raises(ValueError, match="the run of 2026-12-05T00:00:00Z has landed already"):
        catalog.DATASET.land(second)


def test_a_crawl_stops_at_a_403_and_goes_on_from_what_it_holds(
    fred: Fred, lake: Lake, tmp_path: Path
) -> None:
    run = Run("fred.catalog", datetime(2026, 12, 4, tzinfo=UTC), tmp_path)
    fred.fails = {"releases": [502, 502], "category/series 32991": [403]}
    with pytest.raises(PermissionError, match=r"HTTP 403 no answer to \*\*\*"):  # not the key
        scrape(run)
    assert fred.asked.count("releases 0") == 3
    assert fred.asked.count("category/series 32991 0") == 1
    assert held(lake) == dict.fromkeys(ROWS, 0)
    responses = [*run.dir.rglob("*.json.gz")]
    fred.asked.clear()
    assert scrape(run) == ROWS
    assert "category/series 32991 0" in fred.asked
    assert len(fred.asked) + len(responses) == len(SERVED) + 1  # nothing held is asked for again


def test_a_short_listing_in_the_last_table_lands_nothing(
    fred: Fred, lake: Lake, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(catalog, "LIMIT", 1)
    run = Run("fred.catalog", datetime(2026, 12, 4, tzinfo=UTC), tmp_path)
    run.dir.mkdir(parents=True)
    catalog.crawl(run)
    (run.dir / "category_series/32991_1.json.gz").unlink()
    with pytest.raises(ValueError, match=r"category_series: the pages of \[32991\] do not hold"):
        catalog.DATASET.land(run)
    assert held(lake) == dict.fromkeys(ROWS, 0)
