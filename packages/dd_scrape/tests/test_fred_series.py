"""FRED series scraped from a fake ``api.stlouisfed.org`` into a real ``tmp_path`` lake: a revised
series and one ALFRED does not hold, with ranges of 2 vintage dates and pages of 2 to 4.

``Fred`` stands in for the socket only and answers as the probes recorded FRED: a value's
interval cut to the range asked, a request or cache date where no range is asked, and the 400
that is an answer; it fails a request that spans more vintage dates than FRED allows, where FRED
counts one more for a bound that is not one.
"""

import http
import io
import json
import shutil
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

from dd_scrape._dataset import Flags, plan
from dd_scrape._run import Landed, Run
from dd_scrape.fred import _api, series
from duckdata import SOURCED_AT, current

type Lake = Callable[[str], pl.DataFrame]
type Overlap = Callable[[ModuleType], None]
type Item = dict[str, object]
type Held = set[tuple[str, str, str | None, str]]
"""``(series_id, date, realtime_start, value)`` of every row of ``observations``."""
type Version = tuple[str, str, str]
"""``(date, realtime_start, value)``, held until the day before its date's next vintage."""

KEY: Final = "0123456789abcdef0123456789abcdef"
IDS: Final = ["REVISED", "SNAP"]
TODAY: Final = "2026-12-04"
CAP: Final = 3
"""``VINTAGES`` (2 here) and the one FRED counts more for a bound that is not a vintage."""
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
"""Five vintages are three ranges of ``VINTAGES``: a value is clipped into every one it spans."""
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


def metadata(sid: str, start: str, end: str, units: str, updated: str) -> Item:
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
        "last_updated": updated,
        "popularity": 84,
    }
    return item if sid == "SNAP" else {**item, "notes": f"Notes on {sid}\r\nin {units}"}


class BadRequestError(Exception):
    """A 400, with FRED's message."""


class Fred(HTTPAdapter):
    """FRED's ``series`` endpoints and its releases' listings over the series it holds, which a test
    may change between runs: ``revised`` (in ALFRED) and ``snap`` (not), by id."""

    def __init__(self) -> None:
        super().__init__()
        self.revised: dict[str, list[Version]] = {"REVISED": REVISED.copy()}
        self.snap: dict[str, list[tuple[str, str]]] = {"SNAP": SNAP.copy()}
        self.tags: dict[str, list[Item]] = {sid: tags.copy() for sid, tags in TAGS.items()}
        self.updated: dict[str, str] = dict.fromkeys(IDS, "2026-12-03 15:16:36-06")
        """Each series' ``last_updated``, as its metadata and its release's listing state it."""
        self.unlisted: set[str] = set()
        """The series their release does not list."""
        self.asked: list[str] = []
        """Every request in order: its endpoint and the id asked for."""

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
                    return "seriess", [metadata(sid, TODAY, TODAY, "Index", self.updated[sid])]
                return "seriess", [
                    metadata(sid, vintages[0], "2020-03-31", "Percent", self.updated[sid]),
                    metadata(sid, "2020-04-01", series.LAST, "Index 2020=100", self.updated[sid]),
                ]
            case "series/release":
                return "releases", [*RELEASES[sid]]
            case _:
                created = {"created": "2012-02-27 10:18:19-06", "popularity": 17, "series_count": 4}
                return "tags", [{**tag, **created} for tag in self.tags[sid]]

    def listing(self, release: int) -> list[object]:
        """The series of ``release``, each as its latest metadata has it."""
        return [
            metadata(sid, TODAY, TODAY, "Index", updated)
            for sid, updated in self.updated.items()
            if RELEASES[sid][-1]["id"] == release and sid not in self.unlisted
        ]

    @override
    def send(self, request: PreparedRequest, *args: object, **kwargs: object) -> niquests.Response:
        assert isinstance(request.url, str)
        what = request.url.removeprefix(f"{_api.BASE}/")
        what = what.removesuffix(f"&api_key={KEY}&file_type=json")
        endpoint, _, query = what.partition("?")
        asked = dict(parse_qsl(query))
        self.asked.append(f"{endpoint} {asked.get('series_id') or asked['release_id']}")
        start, end = asked.get("realtime_start", ""), asked.get("realtime_end", "")
        status, headers = 200, {"Last-Modified": "Thu, 03 Dec 2026 21:16:36 GMT"}
        doc: Item = {"realtime_start": start or TODAY, "realtime_end": end or TODAY}
        try:
            if endpoint == "release/series":
                name, items = "seriess", self.listing(int(asked["release_id"]))
            else:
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


def served(fred: Fred) -> Held:
    """What ``observations`` reads as once it has all ``fred`` serves."""
    revised: Held = {(sid, day, at, v) for sid, rows in fred.revised.items() for day, at, v in rows}
    return revised | {(sid, day, None, v) for sid, rows in fred.snap.items() for day, v in rows}


def observations(lake: Lake) -> Held:
    """The last sourced value of each observation, as every reader takes it."""
    rows: list[tuple[str, str, str | None, str]] = lake(
        "from lake.raw.fred.series.observations "
        f"select series_id, date, realtime_start, arg_max(value, {SOURCED_AT}) group by all"
    ).rows()
    return set(rows)


def read(lake: Lake, name: series.Table) -> dict[str, int]:
    """The day of December of each series' current landing in ``name``."""
    target, key = f"lake.raw.fred.series.{name}", "id" if name == "series" else "series_id"
    rows: list[tuple[str, int]] = lake(
        f"select distinct {key}, day({SOURCED_AT}) from {current(target)}"  # noqa: S608
    ).rows()
    assert len(rows) == len(dict(rows))
    return dict(rows)


def started(tmp_path: Path, day: int) -> Run:
    """A run of that day of December."""
    run = Run("fred.series", datetime(2026, 12, day, tzinfo=UTC), tmp_path)
    run.dir.mkdir(parents=True, exist_ok=True)
    return run


def scrape(tmp_path: Path, day: int, *ids: str, if_changed: bool = False) -> dict[str, int]:
    """One scrape of ``ids``, else of both series, on that day: the rows landed per table."""
    landing = plan(series.DATASET, series.DATASET.land, resumes=True).tasks(
        ids or (*IDS,), Flags(if_changed=if_changed)
    )[""]
    return {target.rpartition(".")[2]: rows for target, rows in landing(started(tmp_path, day))}


def crawled(tmp_path: Path, day: int) -> series.Held:
    """What a run of that day holds, every response about both series; it has not landed."""
    run = started(tmp_path, day)
    held = series.DATASET.download((*IDS,), run, if_changed=False)
    assert held is not None
    return held


def test_if_changed_asks_only_about_the_series_fred_has_updated(
    fred: Fred, lake: Lake, tmp_path: Path
) -> None:
    assert scrape(tmp_path, 4, if_changed=True) == ROWS  # nothing held: every id is crawled
    for sid in IDS:  # an older last_updated never sits beside newer observations
        assert fred.asked.index(f"series {sid}") < fred.asked.index(f"series/observations {sid}")
    fred.asked.clear()
    assert scrape(tmp_path, 5, if_changed=True) == {}
    assert sorted(fred.asked) == ["release/series 18", "release/series 189"]

    # a day corrected, one added and the oldest dropped: the two new values are all that lands
    first = observations(lake)
    fred.snap["SNAP"] = [*SNAP[1:3], ("2026-12-03", "12"), (TODAY, "12.5")]
    fred.updated["SNAP"] = "2026-12-05 15:16:36-06"
    fred.asked.clear()
    ones = {"series": 1, "release": 1, "tags": 1}
    assert scrape(tmp_path, 6, if_changed=True) == {"observations": 2, **ones}
    assert not [what for what in fred.asked if what.endswith("REVISED")]
    corrected = ("SNAP", "2026-12-03", None, "11.25")
    assert observations(lake) == first - {corrected} | served(fred)
    names: tuple[series.Table, ...] = ("series", "release", "tags")
    assert [read(lake, name) for name in names] == [{"REVISED": 4, "SNAP": 6}] * 3

    # a value that goes back to an earlier one lands again, or the one between would be read
    fred.snap["SNAP"] = [*SNAP, (TODAY, "12.5")]
    fred.updated["SNAP"] = "2026-12-06 15:16:36-06"
    assert scrape(tmp_path, 7, if_changed=True) == {"observations": 1, **ones}
    assert observations(lake) == served(fred)

    # an id its release does not list is asked about; of a revision, only the new vintage lands
    fred.unlisted.add("REVISED")
    fred.revised["REVISED"] += [(day, "2020-06-10", "6") for day in ("2020-04-01", "2020-05-01")]
    del fred.tags["REVISED"][0]
    assert scrape(tmp_path, 8, if_changed=True) == dict.fromkeys(ROWS, 2)
    assert observations(lake) == served(fred)
    assert [read(lake, name) for name in names] == [{"REVISED": 8, "SNAP": 7}] * 3

    # a last_updated that goes back to one an older landing states is a change
    fred.updated["SNAP"] = "2026-12-03 15:16:36-06"
    assert scrape(tmp_path, 9, "SNAP", if_changed=True) == {"observations": 0, **ones}


def test_from_scratch_lands_everything_without_the_lakes_files(
    fred: Fred, lake: Lake, tmp_path: Path
) -> None:
    assert scrape(tmp_path, 4) == ROWS
    Path("duckdata").rename("elsewhere")
    assert scrape(tmp_path, 5) == ROWS
    shutil.copytree("elsewhere", "duckdata", dirs_exist_ok=True)
    assert landed(lake) == {name: 2 * rows for name, rows in ROWS.items()}
    assert observations(lake) == served(fred)
    assert read(lake, "tags") == {"REVISED": 5, "SNAP": 5}
    with pytest.raises(ValueError, match="the run of 2026-12-05T00:00:00Z has landed already"):
        scrape(tmp_path, 5, "SNAP")


def test_an_older_run_leaves_out_what_a_later_one_landed(
    fred: Fred, lake: Lake, tmp_path: Path
) -> None:
    """The older run saw a value FRED held for a day; the later run, landed first, found the
    value the lake holds and so added no row: the older one's would be read over it."""
    assert scrape(tmp_path, 4) == ROWS
    fred.snap["SNAP"] = [*SNAP[:3], ("2026-12-03", "777")]
    older = crawled(tmp_path, 5)
    fred.snap["SNAP"] = SNAP.copy()
    fred.updated["SNAP"] = "2026-12-05 15:16:36-06"
    assert scrape(tmp_path, 6, "SNAP", if_changed=True)["observations"] == 0
    assert series.DATASET.land(older._replace(ids=["SNAP"])) == []
    Path("duckdata").rename("elsewhere")
    with pytest.raises(FileNotFoundError, match="just pull raw fred series"):
        series.DATASET.land(older)
    shutil.copytree("elsewhere", "duckdata", dirs_exist_ok=True)
    assert [rows for _, rows in series.DATASET.land(older)] == [9, 2, 2, 3]
    assert observations(lake) == served(fred)


def test_an_incomplete_crawl_lands_nothing(fred: Fred, lake: Lake, tmp_path: Path) -> None:
    crawl = crawled(tmp_path, 4)
    held = crawl.run.dir
    [metadata_of_snap] = (held / "series").glob("SNAP_*")
    away = metadata_of_snap.rename(tmp_path / "away")
    with pytest.raises(ValueError, match=r"FRED sent no metadata of \['SNAP'\]"):
        series.DATASET.land(crawl)
    away.rename(metadata_of_snap)
    for name in ("tags", "observations"):  # the last table and the first
        max((held / name).glob("REVISED_*")).unlink()
        with pytest.raises(ValueError, match=rf"{name}: the pages of \['REVISED'\] do not hold"):
            series.DATASET.land(crawl)
    assert landed(lake) == dict.fromkeys(ROWS, 0)


def test_two_landings_of_one_run_at_once_commit_once(
    fred: Fred, lake: Lake, tmp_path: Path, overlapping: Overlap
) -> None:
    crawl = crawled(tmp_path, 4)
    overlapping(series)
    with ThreadPoolExecutor(2) as pool:
        raced: list[Future[list[Landed]]] = [
            pool.submit(series.DATASET.land, crawl) for _ in range(2)
        ]
    failed: list[BaseException] = [e for f in raced if (e := f.exception()) is not None]
    assert [type(e) for e in failed] == [duckdb.TransactionException], failed
    assert landed(lake) == ROWS


def test_a_subset_is_series_ids_in_any_case(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    series.DATASET.check("M1125AUSM343NNBR")
    for token in ("SP500/..", "a b", "", "DFF&limit=1"):
        with pytest.raises(ValueError, match="not a FRED series id"):
            series.DATASET.check(token)

    def crawl(*_: object) -> None: ...

    monkeypatch.setattr(_api, "crawl", crawl)
    run = Run("fred.series", datetime(2026, 12, 4, tzinfo=UTC), tmp_path)
    held = series.DATASET.download(("sp500", "DFF", "SP500"), run, if_changed=False)
    assert held == (run, ["SP500", "DFF"], False)
