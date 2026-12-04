"""FRED's catalog (``dd_scrape.fred``): ``crawl`` into raw files, then ``assemble`` into tables.

Offline: ``FakeClient`` answers ``Client.get`` from an in-memory three-level tree, one row per page
(``PAGE_LIMIT`` is 1), so the breadth-first walk, pagination, the raw files and every join of
``assemble`` run for real; only the HTTP is missing (``Client.get`` is a thin pacing shim).
"""

import io
import json
from collections.abc import Mapping
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Final, override

import polars as pl
import pytest

from dd_scrape.fred import _catalog
from dd_scrape.fred._catalog import RESPONSES, Client, Endpoint, assemble, crawl

CHILDREN: Final[Mapping[int, list[tuple[int, str]]]] = {
    0: [(1, "A"), (2, "B")],
    1: [(3, "C")],
    2: [(3, "C again")],  # already reached under 1: skipped, not walked twice
    3: [],
}
CATEGORY_SERIES: Final[Mapping[int, list[str]]] = {0: [], 1: ["S1"], 2: ["S3"], 3: ["S1", "S2"]}
RELEASE_SERIES: Final[Mapping[int, list[str]]] = {10: ["S1", "S2"], 11: ["S4"], 12: []}
"""S4 is in no category; S3 in no release; release 12 lists nothing."""


def series(sid: str) -> dict[str, str | int]:
    """One ``seriess`` element as FRED sends it (``notes`` absent for S2)."""
    row: dict[str, str | int] = {
        "id": sid,
        "realtime_start": "2026-12-03",
        "title": f"title {sid}",
        "observation_start": "1950-01-01",
        "observation_end": "2026-10-01",
        "frequency": "Monthly",
        "frequency_short": "M",
        "units": "Index",
        "units_short": "Index",
        "seasonal_adjustment": "Not Seasonally Adjusted",
        "seasonal_adjustment_short": "NSA",
        "last_updated": "2026-11-10 08:12:39-06",
        "popularity": 7,
        "group_popularity": 9,
    }
    return row if sid == "S2" else {**row, "notes": f"notes {sid}"}


class FakeClient(Client):
    """``Client`` with ``get`` answered from ``CHILDREN`` and the series maps; counts requests."""

    @override
    def get(self, endpoint: Endpoint, params: Mapping[str, int]) -> pl.DataFrame:
        self.requests += 1
        offset: int = params.get("offset", 0)
        body: dict[str, object]
        match endpoint:
            case "category":
                body = {"categories": [{"id": 0, "name": "Categories", "parent_id": 0}]}
            case "category/children":
                cid = params["category_id"]
                body = {
                    "categories": [{"id": i, "name": n, "parent_id": cid} for i, n in CHILDREN[cid]]
                }
            case "category/series":
                ids = CATEGORY_SERIES[params["category_id"]]
                body = {"count": len(ids), "seriess": [series(s) for s in ids[offset:][:1]]}
            case "releases":
                rows = [
                    {"id": r, "name": f"release {r}", "press_release": r == 10, "link": ""}
                    for r in RELEASE_SERIES
                ]
                body = {"count": len(rows), "releases": rows[offset:][:1]}
            case "release/series":
                ids = RELEASE_SERIES[params["release_id"]]
                rows = [
                    {k: v for k, v in series(s).items() if k != "notes"} for s in ids[offset:][:1]
                ]
                body = {"count": len(ids), "seriess": rows}
        return pl.read_json(io.BytesIO(json.dumps(body).encode()), schema=RESPONSES[endpoint])


def test_crawl_then_assemble(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(_catalog, "PAGE_LIMIT", 1)
    client = FakeClient("key")
    crawl(client, tmp_path)
    # 1 root + 4 children + category/series pages (1 for 0 and 2, 1 for 1, 2 for 3)
    # + 3 releases pages + release/series pages (2 + 1 + 1)
    assert client.requests == 1 + 4 + 5 + 3 + 4
    assert client.failures == []
    out = assemble(tmp_path)

    assert out.categories.select(
        "category_id", "parent_id", "depth", "path", "n_children", "n_series", "n_series_subtree"
    ).rows() == [
        (0, 0, 0, ["Categories"], 2, 0, 3),
        (1, 0, 1, ["Categories", "A"], 1, 1, 2),
        (3, 1, 2, ["Categories", "A", "C"], 0, 2, 2),
        (2, 0, 1, ["Categories", "B"], 0, 1, 1),
    ]
    assert out.category_series.rows() == [(1, "S1"), (2, "S3"), (3, "S1"), (3, "S2")]
    assert out.series.select(
        "series_id", "release_id", "release_name", "n_categories", "notes"
    ).rows() == [
        ("S1", 10, "release 10", 2, "notes S1"),
        ("S2", 10, "release 10", 1, None),
        ("S3", None, None, 1, "notes S3"),
        ("S4", 11, "release 11", 0, None),
    ]
    assert out.series.row(0, named=True) | {"notes": None} == {
        "series_id": "S1",
        "title": "title S1",
        "frequency": "Monthly",
        "frequency_short": "M",
        "units": "Index",
        "units_short": "Index",
        "seasonal_adjustment": "Not Seasonally Adjusted",
        "seasonal_adjustment_short": "NSA",
        "observation_start": date(1950, 1, 1),
        "observation_end": date(2026, 10, 1),
        "last_updated": datetime(2026, 11, 10, 14, 12, 39, tzinfo=UTC),
        "popularity": 7,
        "group_popularity": 9,
        "release_id": 10,
        "release_name": "release 10",
        "n_categories": 2,
        "notes": None,
    }
    assert out.releases.select("release_id", "press_release", "link", "n_series").rows() == [
        (10, True, None, 2),
        (11, False, None, 1),
        (12, False, None, 0),
    ]
    assert out.failures.is_empty()
