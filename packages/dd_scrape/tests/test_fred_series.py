"""FRED series pulls against a fake ``api.stlouisfed.org`` and a real ``tmp_path`` lake (V16): a
revised series and one ALFRED does not hold, with ranges of 2 vintage dates and pages of 2 to 4,
pulled three times as FRED changes them.

``Fred`` stands in for the socket only and answers as the probes recorded FRED: a value's
interval cut to the range asked, a request or cache date where no range is asked, and the 400
that is an answer; it fails a request that spans more vintage dates than FRED allows, where FRED
counts one more for a bound that is not one.
"""

import http
import io
import json
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from types import ModuleType
from typing import Final, override
from urllib.parse import parse_qsl

import duckdb
import niquests
import polars as pl
import pytest
from niquests.adapters import HTTPAdapter
from niquests.models import PreparedRequest
from urllib3.response import HTTPResponse

from dd_scrape._run import Run
from dd_scrape.fred import _api, series
from duckdata import SOURCED_AT, current

type Lake = Callable[[str], pl.DataFrame]
type Overlap = Callable[[ModuleType], None]
type Item = dict[str, object]
type Held = set[tuple[str, str, str | None, str]]
"""``(series_id, date, realtime_start, value)`` of every row of ``observations``."""
type Version = tuple[str, str, str]
"""``(date, realtime_start, value)``: one value an observation has held, from that vintage until
the day before the next of its date."""

KEY: Final = "0123456789abcdef0123456789abcdef"
TODAY: Final = "2026-12-04"
CAP: Final = 3
"""The vintage dates the fake allows one ``observations`` request: ``VINTAGES`` (2 here) and the
one FRED counts more for a bound that is not a vintage."""
REVISED: Final[list[Version]] = [
    ("2019-12-01", "2020-01-10", "1.0"),
    ("2019-12-01", "2020-02-10", "1.5"),
    ("2019-12-01", "2020-04-10", "1.0"),  # back to its first value
    ("2020-01-01", "2020-02-10", "2.0"),
    ("2020-01-01", "2020-03-10", "."),  # withdrawn, then published again
    ("2020-01-01", "2020-05-10", "2.1"),
    ("2020-02-01", "2020-03-10", "3.0"),
    ("2020-03-01", "2020-04-10", "4.0"),
    ("2020-04-01", "2020-05-10", "5.0"),
]
"""A monthly series of five vintages: three ranges of ``VINTAGES``, each value clipped into every
range it spans."""
SNAP: Final[list[tuple[str, str]]] = [
    ("2026-11-30", "10.5"),
    ("2026-12-01", "."),
    ("2026-12-02", "11"),
    ("2026-12-03", "11.25"),
]
"""A daily series ALFRED does not hold: today's ``(date, value)`` and no vintage."""
TAGS: Final[dict[str, list[Item]]] = {
    "REVISED": [
        {"name": "monthly", "group_id": "freq", "notes": ""},
        {"name": "public domain: citation requested", "group_id": "cc", "notes": None},
        {"name": "usa", "group_id": "geo", "notes": "United States of America"},
    ],
    "SNAP": [{"name": "copyrighted: pre-approval required", "group_id": "cc", "notes": None}],
}
RELEASES: Final[dict[str, list[Item]]] = {
    "REVISED": [
        {"id": 131, "realtime_start": "2020-01-10", "realtime_end": "2020-03-31", "name": "G.13"}
        | {"press_release": True, "link": "http://fed.example/g", "notes": "Gone."},
        {"id": 18, "realtime_start": "2020-04-01", "realtime_end": "9999-12-31", "name": "H.15"}
        | {"press_release": True, "link": "http://fed.example/h"},
    ],
    "SNAP": [
        {"id": 189, "realtime_start": TODAY, "realtime_end": TODAY, "name": "S&P"}
        | {"press_release": False}
    ],
}
ROWS: Final = {"observations": 13, "series": 3, "release": 3, "tags": 4}
NOT_IN_ALFRED: Final = (
    "Bad Request.  The series does not exist in ALFRED but may exist in FRED.  Try setting "
    "realtime_start and realtime_end to today's date or removing the realtime_start and "
    "realtime_end variables."
)


def metadata(sid: str, start: str, end: str, units: str) -> Item:
    """One ``seriess`` item; FRED sends no ``notes`` for ``SNAP``."""
    item: Item = {
        "id": sid,
        "realtime_start": start,
        "realtime_end": end,
        "title": f"Title of {sid}",
        "observation_start": "2019-12-01",
        "observation_end": "2026-12-03",
        "frequency": "Monthly",
        "frequency_short": "M",
        "units": units,
        "units_short": units,
        "seasonal_adjustment": "Not Seasonally Adjusted",
        "seasonal_adjustment_short": "NSA",
        "last_updated": "2026-12-03 15:16:36-06",
        "popularity": 84,
    }
    return item if sid == "SNAP" else {**item, "notes": f"Notes on {sid}\r\nin {units}"}


class BadRequestError(Exception):
    """A 400, with FRED's message."""


class Fred(HTTPAdapter):
    """FRED's ``series`` endpoints over the series it holds, which a test may change between
    pulls: ``revised`` (in ALFRED) and ``snap`` (not), by id."""

    def __init__(self) -> None:
        super().__init__()
        self.revised: dict[str, list[Version]] = {"REVISED": REVISED.copy()}
        self.snap: dict[str, list[tuple[str, str]]] = {"SNAP": SNAP.copy()}
        self.tags: dict[str, list[Item]] = {sid: tags.copy() for sid, tags in TAGS.items()}
        self.generated: str = "Fri, 04 Dec 2026 23:59:59"
        """The ``Last-Modified`` of a response with no ``last_updated`` behind it (release, tags,
        vintage dates): about when FRED generated it, so it moves from pull to pull."""

    def answer(self, endpoint: str, sid: str, start: str, end: str) -> tuple[str, list[object]]:
        """The name and the whole list of a 200; ``BadRequestError`` for a 400."""
        versions = sorted(self.revised.get(sid, []))
        vintages = sorted({vintage for _, vintage, _ in versions})
        ranged = bool(start) or endpoint == "series/vintagedates"
        first, last = start or series.FIRST, end or series.LAST
        spanned = sum(first <= v <= last for v in vintages) + sum(
            bound not in (*vintages, series.FIRST, series.LAST) for bound in (first, last)
        )
        if sid not in (*self.revised, *self.snap):
            raise BadRequestError("Bad Request.  The series does not exist.")
        if ranged and sid in self.snap:
            raise BadRequestError(NOT_IN_ALFRED)
        assert ranged or sid in self.snap or endpoint == "series/tags", "a cache date was asked for"
        assert endpoint != "series/observations" or spanned <= CAP, "more vintages than FRED allows"
        match endpoint:
            case "series/vintagedates":
                return "vintage_dates", [v for v in vintages if first <= v <= last]
            case "series/observations":
                later = [*versions[1:], ("", "", "")][: len(versions)]
                ends = [
                    (date.fromisoformat(then[1]) - timedelta(1)).isoformat()
                    if then[0] == day
                    else series.LAST
                    for (day, _, _), then in zip(versions, later, strict=True)
                ]
                held = [
                    {"realtime_start": max(vintage, first), "realtime_end": min(until, last)}
                    | {"date": day, "value": value}
                    for (day, vintage, value), until in zip(versions, ends, strict=True)
                    if vintage <= last and until >= first
                ]
                today = [
                    {"realtime_start": TODAY, "realtime_end": TODAY, "date": day, "value": value}
                    for day, value in self.snap.get(sid, [])
                ]
                return "observations", [*held, *today]
            case "series":
                if sid in self.snap:
                    return "seriess", [metadata(sid, TODAY, TODAY, "Index")]
                return "seriess", [
                    metadata(sid, vintages[0], "2020-03-31", "Percent"),
                    metadata(sid, "2020-04-01", series.LAST, "Index 2020=100"),
                ]
            case "series/release":
                return "releases", [*RELEASES[sid]]
            case _:
                created = {"created": "2012-02-27 10:18:19-06", "popularity": 17, "series_count": 4}
                return "tags", [{**tag, **created} for tag in self.tags[sid]]

    @override
    def send(self, request: PreparedRequest, *args: object, **kwargs: object) -> niquests.Response:
        assert isinstance(request.url, str)
        what = request.url.removeprefix(f"{_api.BASE}/")
        what = what.removesuffix(f"&api_key={KEY}&file_type=json")
        endpoint, _, query = what.partition("?")
        asked = dict(parse_qsl(query))
        start, end = asked.get("realtime_start", ""), asked.get("realtime_end", "")
        updated = endpoint in ("series", "series/observations")
        modified = f"{'Thu, 03 Dec 2026 21:16:36' if updated else self.generated} GMT"
        status, headers = 200, {"Last-Modified": modified}
        doc: Item = {"realtime_start": start or TODAY, "realtime_end": end or TODAY}
        try:
            name, items = self.answer(endpoint, asked["series_id"], start, end)
            if "limit" in asked:
                limit, offset = int(asked["limit"]), int(asked["offset"])
                doc |= {"order_by": "x", "sort_order": "asc", "count": len(items)}
                doc |= {"offset": offset, "limit": limit}
                items = items[offset:][:limit]
            doc[name] = items
        except BadRequestError as refused:
            status = 400
            doc = {"error_code": 400, "error_message": str(refused)}
        body = json.dumps(doc, separators=(",", ":")).encode()
        raw = HTTPResponse(
            body=io.BytesIO(body),
            headers={"Content-Length": str(len(body))} | (headers if status == 200 else {}),
            status=status,
            reason=http.HTTPStatus(status).phrase,
            preload_content=False,
            request_method="GET",
        )
        return self.build_response(request, raw)


@pytest.fixture
def fred(monkeypatch: pytest.MonkeyPatch, lake: Lake) -> Fred:
    """A fault-free ``Fred`` on the real session, in a migrated lake's directory: ranges of 2
    vintage dates, pages of 4 vintage dates, 3 observations and 2 tags.
    """
    fake = Fred()
    monkeypatch.setitem(_api.SESSION.adapters, "https://", fake)
    monkeypatch.setenv("FRED_API_KEY", KEY)
    monkeypatch.setattr(series, "VINTAGES", CAP - 1)
    for name, limit in (("vintagedates", 4), ("observations", 3), ("tags", 2)):
        paged = series.ENDPOINTS[name]._replace(limit=limit)
        monkeypatch.setitem(series.ENDPOINTS, name, paged)
    return fake


def landed(lake: Lake) -> dict[str, int]:
    return {
        name: lake(f"from lake.raw.fred.series.{name} select count(*)").item()
        for name in series.COLUMNS
    }


def observations(lake: Lake) -> Held:
    """What ``observations`` holds, no row twice."""
    rows: list[tuple[str, str, str | None, str]] = lake(
        "select series_id, date, realtime_start, value from lake.raw.fred.series.observations"
    ).rows()
    assert len(rows) == len(set(rows))
    return set(rows)


def served(fred: Fred) -> Held:
    """What ``observations`` holds once it has all ``fred`` serves."""
    revised: Held = {(sid, day, at, v) for sid, rows in fred.revised.items() for day, at, v in rows}
    return revised | {(sid, day, None, v) for sid, rows in fred.snap.items() for day, v in rows}


def test_a_later_pull_adds_what_changed_and_keeps_what_fred_dropped(
    fred: Fred, lake: Lake, tmp_path: Path
) -> None:
    """observations gains the rows it lacks; series, release and tags gain a series' pull unless
    they hold one with its Last-Modified, and readers take the latest pull."""
    ids = ["REVISED", "SNAP"]
    first, second, third, fourth = (
        Run(datetime(2026, 12, s, tzinfo=UTC), tmp_path) for s in (4, 5, 6, 7)
    )

    def pull(run: Run, *, force: bool = False) -> dict[series.Table, int]:
        run.dir("fred.series").mkdir(parents=True, exist_ok=True)
        roots = [series.Request("vintagedates", i) for i in ids]
        _api.crawl(KEY, run.dir("fred.series"), roots, series.fetch)
        return series.land(run, ids, force=force)

    def read(name: str) -> pl.DataFrame:
        target: str = f"lake.raw.fred.series.{name}"
        return lake(f"from {target} where {current(target)}")

    assert pull(first) == ROWS
    everything = served(fred)
    # FRED revises one month in a new vintage and publishes the next; where it keeps no vintage
    # it corrects a day, adds one and stops serving the oldest; and it drops a tag. The series'
    # metadata is not updated (its Last-Modified stays); release and tags are generated anew
    fred.revised["REVISED"] += [
        ("2020-04-01", "2020-06-10", "5.5"),
        ("2020-05-01", "2020-06-10", "6"),
    ]
    fred.snap["SNAP"] = [("2026-12-01", "."), ("2026-12-02", "11.5"), *SNAP[3:], (TODAY, "12")]
    del fred.tags["REVISED"][0]
    fred.generated = "Sat, 05 Dec 2026 23:59:59"
    assert pull(second) == {**ROWS, "observations": 4, "series": 0, "tags": 3}
    assert observations(lake) == everything | served(fred)
    assert pull(second) == dict.fromkeys(ROWS, 0)  # landing a run twice adds nothing
    assert landed(lake) == {"observations": 17, "series": 3, "release": 6, "tags": 7}
    # nothing deleted: readers take each series' latest pull
    assert read("tags").select("series_id", "name", SOURCED_AT).sort("name").rows() == [
        ("SNAP", "copyrighted: pre-approval required", second.sourced_at),
        ("REVISED", "public domain: citation requested", second.sourced_at),
        ("REVISED", "usa", second.sourced_at),
    ]
    assert read("series").select(SOURCED_AT).unique().item() == first.sourced_at
    assert lake(
        "select value, dd_sourced_at from lake.raw.fred.series.observations "
        "where series_id = 'SNAP' and date = '2026-12-02' order by all"
    ).rows() == [("11", first.sourced_at), ("11.5", second.sourced_at)]
    # a value that goes back to one it held is a row again: the latest sourced is the one to read
    fred.snap["SNAP"][1] = ("2026-12-02", "11")
    assert pull(third) == {"observations": 1, "series": 0, "release": 0, "tags": 0}
    assert lake(
        "select arg_max(value, dd_sourced_at), count(*) from lake.raw.fred.series.observations "
        "where series_id = 'SNAP' and date = '2026-12-02'"
    ).rows() == [("11", 3)]
    # forced: a second copy of every series' pull the lake holds, the one readers then take
    assert pull(fourth, force=True) == {**ROWS, "observations": 0, "tags": 3}
    assert read("series").select(SOURCED_AT).unique().item() == fourth.sourced_at
    assert read("tags").height == 3


def test_two_landings_of_one_run_at_once_commit_once(
    fred: Fred, lake: Lake, tmp_path: Path, overlapping: Overlap
) -> None:
    """Two landings of one run (``--resume`` twice, or once beside the run it continues) share its
    ``dd_sourced_at``: both find nothing of the run held and land it, unless the landing makes its
    own conflict. Then each series' pull is two copies ``current`` reads as one, and
    ``observations`` holds each new value twice in one run."""
    run = Run(datetime(2026, 12, 4, tzinfo=UTC), tmp_path)
    run.dir("fred.series").mkdir(parents=True)
    ids = ["REVISED", "SNAP"]
    _api.crawl(KEY, run.dir("fred.series"), [series.Request("vintagedates", i) for i in ids], series.fetch)  # fmt: skip  # noqa: E501
    overlapping(series)
    with ThreadPoolExecutor(2) as pool:
        raced: list[Future[dict[series.Table, int]]] = [
            pool.submit(series.land, run, ids) for _ in range(2)
        ]
    failed: list[BaseException] = [e for f in raced if (e := f.exception()) is not None]
    assert len(failed) == 1, failed
    assert isinstance(failed[0], duckdb.TransactionException), failed
    assert landed(lake) == ROWS
    observations(lake)  # no row twice
    for name in ("series", "release", "tags"):
        target: str = f"lake.raw.fred.series.{name}"
        assert lake(f"select count(*) from {target} where {current(target)}").item() == ROWS[name]  # noqa: S608
    # the run that failed is resumed: it finds the run landed and adds nothing
    assert series.land(run, ids) == dict.fromkeys(ROWS, 0)
