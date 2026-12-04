"""``dd-scrape fred series fetch`` against a fake ``api.stlouisfed.org`` and a real ``tmp_path``
lake (V16): the whole plan for a revised series and one ALFRED does not hold, with ranges of 2
vintage dates and pages of 2 to 4, a second and a third pull, an id FRED does not know, and a
stopped run resumed after its last range outgrew what one request may span.

``Fred`` stands in for the socket only and answers as the probes recorded FRED: a value's
interval cut to the range asked, one vintage counted more for a bound that is not one, a request
or cache date where no range is asked, and its two 400s that are answers. The pacing and the
retries, ``dd_scrape.fred._api``'s, are ``test_fred.py``'s.
"""

import gzip
import http
import io
import json
import re
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Final, override
from urllib.parse import parse_qsl

import niquests
import polars as pl
import pytest
from niquests.adapters import HTTPAdapter
from niquests.models import PreparedRequest
from urllib3.response import HTTPResponse

from dd_scrape import cli
from dd_scrape._run import Run
from dd_scrape.fred import _api, series
from dd_scrape.fred.included import INCLUDED
from duckdata import LINEAGE, open_lake, tables

type Lake = Callable[[str], pl.DataFrame]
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
RUNS: Final = Path(".cache/raw/fred/series")
WHOLE: Final = "realtime_start=1776-07-04&realtime_end=9999-12-31"


def ranged(start: str, end: str, offset: int) -> str:
    """The request for one page of ``REVISED``'s observations over one realtime range."""
    return (
        f"series/observations?series_id=REVISED&realtime_start={start}&realtime_end={end}"
        f"&limit=3&offset={offset}"
    )


PLAN: Final = [
    "series/vintagedates?series_id=REVISED&limit=4&offset=0",
    "series/vintagedates?series_id=REVISED&limit=4&offset=4",
    "series/vintagedates?series_id=SNAP&limit=4&offset=0",
    ranged("1776-07-04", "2020-03-09", 0),
    ranged("2020-03-10", "2020-05-09", 0),
    ranged("2020-03-10", "2020-05-09", 3),
    ranged("2020-05-10", "9999-12-31", 0),
    ranged("2020-05-10", "9999-12-31", 3),
    f"series?series_id=REVISED&{WHOLE}",
    f"series/release?series_id=REVISED&{WHOLE}",
    "series/tags?series_id=REVISED&limit=2&offset=0",
    "series/tags?series_id=REVISED&limit=2&offset=2",
    "series/observations?series_id=SNAP&limit=3&offset=0",
    "series/observations?series_id=SNAP&limit=3&offset=3",
    "series?series_id=SNAP",
    "series/release?series_id=SNAP",
    "series/tags?series_id=SNAP&limit=2&offset=0",
]
"""Every request the crawl must make, each once and without the key, in the order one worker
makes them: each series' vintage dates, then what they lead to, a listing's next page straight
after the one before."""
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
    pulls: ``revised`` (in ALFRED) and ``snap`` (not), by id. ``faults[request]`` are answered
    first, one per attempt; ``sent`` is every attempt, without the key."""

    def __init__(self) -> None:
        super().__init__()
        self.revised: dict[str, list[Version]] = {"REVISED": REVISED.copy()}
        self.snap: dict[str, list[tuple[str, str]]] = {"SNAP": SNAP.copy()}
        self.tags: dict[str, list[Item]] = {sid: tags.copy() for sid, tags in TAGS.items()}
        self.faults: dict[str, list[tuple[int, bytes]]] = {}
        self.sent: list[str] = []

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
        if endpoint == "series/observations" and spanned > CAP:
            raise BadRequestError(
                f"Bad Request.  There are {spanned} vintage dates in the specified real-time "
                f"period: {first} to {last}.  This exceeds the maximum number of vintage dates "
                f"allowed for this file type ({CAP})."
            )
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
        self.sent.append(what)
        endpoint, _, query = what.partition("?")
        asked = dict(parse_qsl(query))
        start, end = asked.get("realtime_start", ""), asked.get("realtime_end", "")
        updated = endpoint in ("series", "series/observations")
        modified = f"{'Thu, 03 Dec 2026 21:16:36' if updated else 'Fri, 04 Dec 2026 23:59:59'} GMT"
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
        if faults := self.faults.get(what, []):
            status, body = faults.pop(0)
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


def fetch(*argv: str) -> None:
    cli.app(["fred", "series", "fetch", *argv], result_action="return_value")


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


def test_v16_declares_each_table_as_land_writes_it(lake: Lake) -> None:
    realtime = {"realtime_start", "realtime_end", "link", "notes"}
    for name, columns in series.COLUMNS.items():
        assert lake(f"from lake.raw.fred.series.{name} limit 0").schema == columns
        nullable = lake(f"describe lake.raw.fred.series.{name}").filter(pl.col("null") == "YES")
        assert set(nullable["column_name"]) == realtime & set(columns)
    with open_lake() as con:
        assert tables(con, "raw", "fred.series") == sorted(series.COLUMNS)


def test_fetch_asks_the_plan_once_and_lands_every_revision(
    fred: Fred, lake: Lake, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(_api, "WORKERS", 1)
    fetch("revised", "SNAP", "REVISED")  # ids in any case, each asked about once
    assert fred.sent == PLAN
    assert [line.split() for line in capsys.readouterr().out.splitlines()] == [
        [f"lake.raw.fred.series.{name}", str(rows), "rows"] for name, rows in ROWS.items()
    ]
    (run_dir,) = RUNS.iterdir()
    sourced_at = datetime.strptime(run_dir.name, "%Y%m%dT%H%M%SZ").replace(tzinfo=UTC)
    updated = datetime(2026, 12, 3, 21, 16, 36, tzinfo=UTC)
    # a value is one row under the vintage FRED states over the whole range, whatever range of
    # the plan carried it; where FRED states none, the dates it echoes are not kept
    assert observations(lake) == served(fred)
    assert lake(
        "select distinct dd_effective_date = date::date, dd_as_at_date, dd_sourced_at "
        "from lake.raw.fred.series.observations"
    ).rows() == [(True, updated, sourced_at)]
    # an item lands as sent; a key FRED omits and the dates it echoes are the only nulls
    versions = lake("from lake.raw.fred.series.series order by id, realtime_start")
    assert versions.drop(LINEAGE).rows(named=True) == [
        metadata("REVISED", "2020-01-10", "2020-03-31", "Percent"),
        metadata("REVISED", "2020-04-01", "9999-12-31", "Index 2020=100"),
        {**metadata("SNAP", TODAY, TODAY, "Index"), "notes": None}
        | {"realtime_start": None, "realtime_end": None},
    ]
    assert versions.select(LINEAGE).unique().rows() == [(date(2026, 12, 3), updated, sourced_at)]
    assert lake(
        "select series_id, id, realtime_start, realtime_end, name, press_release, link, notes "
        "from lake.raw.fred.series.release order by all"
    ).rows() == [
        ("REVISED", 18, "2020-04-01", "9999-12-31", "H.15", True, "http://fed.example/h", None),
        ("REVISED", 131, "2020-01-10", "2020-03-31", "G.13", True, "http://fed.example/g", "Gone."),
        ("SNAP", 189, None, None, "S&P", False, None, None),
    ]
    # a tag lands without the count that is not about the series, its notes null or '' as sent
    tags = lake("from lake.raw.fred.series.tags order by series_id, name")
    assert tags.drop(LINEAGE).rows(named=True) == [
        {"series_id": sid, **tag, "created": "2012-02-27 10:18:19-06", "popularity": 17}
        for sid in ("REVISED", "SNAP")
        for tag in TAGS[sid]
    ]
    generated = datetime(2026, 12, 4, 23, 59, 59, tzinfo=UTC)
    assert tags.select(LINEAGE).unique().rows() == [(date(2026, 12, 4), generated, sourced_at)]
    # a held response is FRED's bytes behind the id asked for and its Last-Modified, never the
    # key; the 400 that is an answer is held as one
    held = {
        p.relative_to(run_dir).as_posix(): gzip.decompress(p.read_bytes())
        for p in run_dir.rglob("*.*")
    }
    assert len(held) == len(PLAN)
    assert not any(KEY.encode() in line for line in held.values())
    assert (
        held["vintagedates/SNAP___0.json.gz"]
        == json.dumps(
            {"id": "SNAP", "error_code": 400, "error_message": NOT_IN_ALFRED}, separators=(",", ":")
        ).encode()
    )
    assert (
        held["observations/REVISED_2020-03-10_2020-05-09_3.json.gz"]
        == json.dumps(
            {"id": "REVISED", "last_modified": "Thu, 03 Dec 2026 21:16:36 GMT"}
            | {"realtime_start": "2020-03-10", "realtime_end": "2020-05-09"}
            | {"order_by": "x", "sort_order": "asc", "count": 5, "offset": 3, "limit": 3}
            | {
                "observations": [
                    {"realtime_start": "2020-03-10", "realtime_end": "2020-05-09"}
                    | {"date": "2020-02-01", "value": "3.0"},
                    {"realtime_start": "2020-04-10", "realtime_end": "2020-05-09"}
                    | {"date": "2020-03-01", "value": "4.0"},
                ]
            },
            separators=(",", ":"),
        ).encode()
    )


def test_a_later_pull_adds_what_changed_and_keeps_what_fred_dropped(
    fred: Fred, lake: Lake, tmp_path: Path
) -> None:
    ids = ["REVISED", "SNAP"]
    first, second, third = (Run(datetime(2026, 12, s, tzinfo=UTC), tmp_path) for s in (4, 5, 6))

    def pull(run: Run) -> dict[series.Table, int]:
        run.dir("fred.series").mkdir(parents=True, exist_ok=True)
        series.crawl(KEY, run.dir("fred.series"), ids)
        return series.land(run, ids)

    assert pull(first) == ROWS
    everything = served(fred)
    # FRED revises one month in a new vintage and publishes the next; where it keeps no vintage
    # it corrects a day, adds one and stops serving the oldest; and it drops a tag
    fred.revised["REVISED"] += [
        ("2020-04-01", "2020-06-10", "5.5"),
        ("2020-05-01", "2020-06-10", "6"),
    ]
    fred.snap["SNAP"] = [("2026-12-01", "."), ("2026-12-02", "11.5"), *SNAP[3:], (TODAY, "12")]
    del fred.tags["REVISED"][0]
    assert pull(second) == {**ROWS, "observations": 4, "tags": 3}
    assert observations(lake) == everything | served(fred)
    assert pull(second) == {**ROWS, "observations": 0, "tags": 3}  # landing twice adds nothing
    assert landed(lake) == {**ROWS, "observations": 17, "tags": 3}
    stamps = lake("select distinct dd_sourced_at from lake.raw.fred.series.tags")
    assert stamps.item() == second.sourced_at
    assert lake(
        "select value, dd_sourced_at from lake.raw.fred.series.observations "
        "where series_id = 'SNAP' and date = '2026-12-02' order by all"
    ).rows() == [("11", first.sourced_at), ("11.5", second.sourced_at)]
    # a value that goes back to one it held is a row again: the latest sourced is the one to read
    fred.snap["SNAP"][1] = ("2026-12-02", "11")
    assert pull(third) == {**ROWS, "observations": 1, "tags": 3}
    assert lake(
        "select arg_max(value, dd_sourced_at), count(*) from lake.raw.fred.series.observations "
        "where series_id = 'SNAP' and date = '2026-12-02'"
    ).rows() == [("11", 3)]


def test_included_is_fred_series_ids_each_once() -> None:
    assert INCLUDED
    assert len(set(INCLUDED)) == len(INCLUDED)
    # as every id of the catalog is, and as fetch asks for it: no case to fold, nothing to escape
    assert [i for i in INCLUDED if not re.fullmatch(r"[A-Z0-9]+", i)] == []


def test_fetch_without_ids_pulls_the_included_series(
    fred: Fred, lake: Lake, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(series, "INCLUDED", ("SNAP",))
    fetch()
    assert sorted(fred.sent) == sorted(what for what in PLAN if "=SNAP" in what)
    assert observations(lake) == {("SNAP", day, None, value) for day, value in SNAP}


def test_an_id_fred_does_not_know_lands_nothing(fred: Fred, lake: Lake) -> None:
    with pytest.raises(SystemExit, match="--resume") as failed:
        fetch("REVISED", "NOPE")
    what = "series/vintagedates?series_id=NOPE&limit=4&offset=0"
    assert str(failed.value).startswith(f"OSError: {what}: HTTP 400 ")
    assert "The series does not exist." in str(failed.value)
    assert fred.sent.count(what) == 1
    assert sum(landed(lake).values()) == 0


def test_a_stopped_run_resumes_and_cuts_a_range_that_outgrew_one_request_again(
    fred: Fred, lake: Lake
) -> None:
    with pytest.raises(SystemExit, match="--resume: no run under"):
        fetch("REVISED", "SNAP", "--resume")
    last = ranged("2020-05-10", "9999-12-31", 0)
    fred.faults[last] = [(403, b"<H1>Access Denied</H1>")]
    with pytest.raises(SystemExit, match="--resume"):
        fetch("REVISED", "SNAP")
    (run_dir,) = RUNS.iterdir()
    assert sum(landed(lake).values()) == 0
    assert len(list(run_dir.rglob("*.json.gz"))) == len(fred.sent) - 1
    # a power loss mid-write leaves the part written aside, which is not a response
    (run_dir / "observations" / "REVISED_2020-05-10_9999-12-31_0.json.tmp").write_bytes(b"\x1f\x8b")
    # three vintages later the range from 2020-05-10 on holds four: FRED refuses it, and it is
    # cut again on the vintage dates FRED lists for it now
    fred.revised["REVISED"] += [
        ("2020-04-01", "2020-06-10", "5.5"),
        ("2020-05-01", "2020-07-10", "6"),
        ("2020-05-01", "2020-08-10", "."),
    ]
    again = "series/vintagedates?series_id=REVISED&realtime_start=2020-05-10"
    again += "&realtime_end=9999-12-31&limit=4&offset=0"
    asked = len(fred.sent)
    fetch("REVISED", "SNAP", "--resume")
    assert set(fred.sent[asked:]).isdisjoint(set(fred.sent[:asked]) - {last})
    assert fred.sent[asked:].count(last) == 1
    assert sorted(what for what in fred.sent[asked:] if "2020-05-10" in what) == [
        ranged("2020-05-10", "2020-07-09", 0),
        ranged("2020-05-10", "2020-07-09", 3),
        last,
        again,
    ]
    assert list(RUNS.iterdir()) == [run_dir]
    assert observations(lake) == served(fred)
    assert landed(lake) == {**ROWS, "observations": 16}
