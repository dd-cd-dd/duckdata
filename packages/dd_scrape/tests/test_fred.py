"""``dd-scrape fred catalog fetch`` against a fake ``api.stlouisfed.org`` and a real ``tmp_path``
lake (V15): the whole plan for a three-level tree, paging (``LIMIT`` is 2), retries, failures
that must land nothing, resuming a run that was stopped or interrupted, and the limiter.

``Fred`` stands in for the socket only: requests go through the real ``_api.SESSION``, and the
bodies carry FRED's envelope and item fields as the probes recorded them, keys in response order,
``notes`` and ``link`` omitted where FRED has none.
"""

import gzip
import http
import io
import json
import signal
import sys
import time
from collections.abc import Callable
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Final, Literal, override

import niquests
import polars as pl
import pytest
from niquests.adapters import HTTPAdapter
from niquests.models import PreparedRequest
from urllib3.response import HTTPResponse

from dd_scrape import cli
from dd_scrape._run import Run
from dd_scrape.fred import _api, catalog
from duckdata import LINEAGE, SOURCED_AT, open_lake, tables

type Lake = Callable[[str], pl.DataFrame]
type Item = dict[str, object]
type Fault = tuple[int, bytes] | Exception | Literal["no Last-Modified", "Ctrl-C"]
"""What ``Fred`` does on one attempt instead of answering with the listing: another status and
body, a raise, the listing without its header, or the listing after a SIGINT to this process."""

KEY: Final = "0123456789abcdef0123456789abcdef"
TODAY: Final[Item] = {"realtime_start": "2026-12-04", "realtime_end": "2026-12-04"}
CHILDREN: Final[dict[int, list[Item]]] = {
    0: [
        {"id": 1, "name": "Prices", "parent_id": 0},
        {"id": 2, "name": "Academic Data ", "parent_id": 0, "notes": "As published."},
    ],
    1: [{"id": 3, "name": "Consumer Price Indexes", "parent_id": 1}],
    2: [],
    3: [],
}
RELEASES: Final[dict[int, Item]] = {
    10: {"id": 10, **TODAY, "name": "Consumer Price Index", "press_release": True}
    | {"link": "http://www.bls.gov/cpi/", "notes": "Monthly.\r\nSee the source."},
    11: {"id": 11, **TODAY, "name": "Empty Release", "press_release": False},
    12: {"id": 12, **TODAY, "name": "H.15", "press_release": True, "link": "https://fed.example"},
}
SOURCES: Final[list[Item]] = [
    {"id": 1, **TODAY, "name": "U.S. Bureau of Labor Statistics", "link": "http://www.bls.gov/"},
    {"id": 2, **TODAY, "name": "Bick, Alexander", "notes": "A person."},
]


def series(sid: str) -> Item:
    """One ``seriess`` item; FRED sends no ``notes`` for ``A``."""
    item: Item = {
        "id": sid,
        **TODAY,
        "title": f" Title of {sid} (DISCONTINUED)",
        "observation_start": "1086-01-01",
        "observation_end": "2036-10-01",
        "frequency": "Not Applicable",
        "frequency_short": "NA",
        "units": "Index 1982-1984=100",
        "units_short": "Index 1982-1984=100",
        "seasonal_adjustment": "Not Seasonally Adjusted",
        "seasonal_adjustment_short": "NSA",
        "last_updated": "2026-11-12 11:07:22-06",
        "popularity": 0,
        "group_popularity": 52,
    }
    return item if sid == "A" else {**item, "notes": f"Notes on {sid}\n<p>with markup</p>"}


LISTINGS: Final[dict[str, tuple[str, list[Item]]]] = {
    "releases?": ("releases", list(RELEASES.values())),
    "sources?": ("sources", SOURCES),
    "source/releases?source_id=1&": ("releases", [RELEASES[10], RELEASES[11]]),
    "source/releases?source_id=2&": ("releases", [RELEASES[10]]),
    "release/series?release_id=10&": ("seriess", [series("A"), series("B"), series("C")]),
    "release/series?release_id=11&": ("seriess", []),
    "release/series?release_id=12&": ("seriess", [series("D")]),
    **{f"category/children?category_id={c}": ("categories", c_) for c, c_ in CHILDREN.items()},
    "category/series?category_id=1&": ("seriess", [series("A"), series("B"), series("C")]),
    "category/series?category_id=2&": ("seriess", []),
    "category/series?category_id=3&": ("seriess", [series("C")]),
}
"""The catalog: each request, up to its paging parameters, and the list it pages through. The
root has no ``category/series``: the plan never asks."""
PLAN: Final = [
    "releases?limit=2&offset=0",
    "releases?limit=2&offset=2",
    "release/series?release_id=12&limit=2&offset=0",
    "release/series?release_id=10&limit=2&offset=0",
    "release/series?release_id=10&limit=2&offset=2",
    "release/series?release_id=11&limit=2&offset=0",
    "sources?limit=2&offset=0",
    "source/releases?source_id=1&limit=2&offset=0",
    "source/releases?source_id=2&limit=2&offset=0",
    "category/children?category_id=0",
    "category/children?category_id=1",
    "category/children?category_id=3",
    "category/series?category_id=3&limit=2&offset=0",
    "category/series?category_id=1&limit=2&offset=0",
    "category/series?category_id=1&limit=2&offset=2",
    "category/children?category_id=2",
    "category/series?category_id=2&limit=2&offset=0",
]
"""Every request the crawl must make, each once and without the key, in the order one worker
makes them: depth-first, what a response leads to before anything known earlier, the rest of its
listing first."""
GENERIC_500: Final = (500, b'{"error_code":500,"error_message":"Internal Server Error"}')
TOO_MANY: Final = (
    429,
    b'{"error_code":429,"error_message":"Too Many Requests.  Exceeded Rate Limit"}',
)
BAD_GATEWAY: Final = (502, b"<html>502 Bad Gateway</html>")
ROWS: Final = {
    "releases": 3,
    "sources": 2,
    "source_releases": 3,
    "release_series": 4,
    "category_children": 3,
    "category_series": 4,
}
RUNS: Final = Path(".cache/raw/fred/catalog")


class Fred(HTTPAdapter):
    """``LISTINGS`` over HTTP, each answer ``lag`` seconds late. ``faults[request]`` are answered
    first and at once, one per attempt; ``sent`` is every attempt, without the key, and ``at``
    when each arrived."""

    def __init__(self) -> None:
        super().__init__()
        self.lag: float = 0.0
        self.faults: dict[str, list[Fault]] = {}
        self.sent: list[str] = []
        self.at: list[float] = []

    @override
    def send(self, request: PreparedRequest, *args: object, **kwargs: object) -> niquests.Response:
        self.at.append(time.monotonic())
        assert isinstance(request.url, str)
        what = request.url.removeprefix(f"{_api.BASE}/")
        what = what.removesuffix(f"&api_key={KEY}&file_type=json")
        self.sent.append(what)
        listing, _, paging = what.partition("limit=")
        name, items = LISTINGS[listing]
        doc: Item = {name: items}
        if paging:
            limit, offset = (int(n) for n in paging.split("&offset="))
            doc = {**TODAY, "order_by": "series_id", "sort_order": "asc", "count": len(items)}
            doc |= {"offset": offset, "limit": limit, name: items[offset:][:limit]}
        status, body = 200, json.dumps(doc, separators=(",", ":")).encode()
        cached = listing in ("releases?", "category/children?category_id=0")
        modified = f"{'Thu, 03' if cached else 'Fri, 04'} Dec 2026 23:59:59 GMT"
        headers = {"Content-Length": str(len(body)), "Last-Modified": modified}
        match (faults := self.faults.get(what, [])) and faults.pop(0):
            case []:
                time.sleep(self.lag)
            case Exception() as error:
                raise error
            case "no Last-Modified":
                del headers["Last-Modified"]
            case "Ctrl-C":
                signal.raise_signal(signal.SIGINT)
            case (int(status), bytes(body)):
                headers["Content-Length"] = str(len(body))
        raw = HTTPResponse(
            body=io.BytesIO(body),
            headers=headers,
            status=status,
            reason=http.HTTPStatus(status).phrase,
            preload_content=False,
            request_method="GET",
        )
        return self.build_response(request, raw)


@pytest.fixture
def fred(monkeypatch: pytest.MonkeyPatch, lake: Lake) -> Fred:
    """A fault-free ``Fred`` on the real session, in a migrated lake's directory: pages of 2 and
    no back-off."""
    fake = Fred()
    monkeypatch.setitem(_api.SESSION.adapters, "https://", fake)
    monkeypatch.setenv("FRED_API_KEY", KEY)
    monkeypatch.setattr(catalog, "LIMIT", 2)
    monkeypatch.setattr(_api, "BACKOFF_S", 0.0)
    monkeypatch.setattr(_api, "SKEW_S", 0.0)
    monkeypatch.setattr(time, "time", lambda: 59.99)  # a 429 waits 10 ms for the next UTC minute
    return fake


def fetch(*argv: str) -> None:
    cli.app(["fred", "catalog", "fetch", *argv], result_action="return_value")


def landed(lake: Lake) -> dict[str, int]:
    return {
        name: lake(f"select count(*) from lake.raw.fred.catalog.{name}").item()  # noqa: S608
        for name in catalog.SWEEPS
    }


def test_v15_declares_each_table_as_land_writes_it(lake: Lake) -> None:
    for name, sweep in catalog.SWEEPS.items():
        assert lake(f"from lake.raw.fred.catalog.{name} limit 0").schema == sweep.columns
        nullable = lake(f"describe lake.raw.fred.catalog.{name}").filter(pl.col("null") == "YES")
        assert set(nullable["column_name"]) == {"link", "notes"} & set(sweep.columns)
    with open_lake() as con:
        assert tables(con, "raw", "fred.catalog") == sorted(catalog.SWEEPS)


def test_fetch_asks_the_plan_once_and_lands_every_item(
    fred: Fred, lake: Lake, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(_api, "WORKERS", 1)
    fetch()
    assert fred.sent == PLAN
    assert [line.split() for line in capsys.readouterr().out.splitlines()] == [
        [f"lake.raw.fred.catalog.{name}", str(rows), "rows"] for name, rows in ROWS.items()
    ]
    (run_dir,) = RUNS.iterdir()
    sourced_at = datetime.strptime(run_dir.name, "%Y%m%dT%H%M%SZ").replace(tzinfo=UTC)
    # an item lands as sent, under the id asked for; a key FRED omits is the only null
    by_category = lake("from lake.raw.fred.catalog.category_series order by category_id, id")
    assert by_category.select("category_id", "id").rows() == [
        (1, "A"),
        (1, "B"),
        (1, "C"),
        (3, "C"),
    ]
    assert by_category.row(0, named=True) == {
        "category_id": 1,
        **series("A"),
        "notes": None,
        "dd_effective_date": date(2026, 12, 4),
        "dd_as_at_date": datetime(2026, 12, 4, 23, 59, 59, tzinfo=UTC),
        "dd_sourced_at": sourced_at,
    }
    assert by_category.drop("notes").null_count().sum_horizontal().item() == 0
    assert lake("from lake.raw.fred.catalog.category_children order by id").drop(LINEAGE).rows(
        named=True
    ) == [{"category_id": c, "notes": None, **child} for c in (0, 1) for child in CHILDREN[c]]
    assert lake(
        "select source_id, id, link, notes from lake.raw.fred.catalog.source_releases order by all"
    ).rows() == [
        (1, 10, "http://www.bls.gov/cpi/", "Monthly.\r\nSee the source."),
        (1, 11, None, None),
        (2, 10, "http://www.bls.gov/cpi/", "Monthly.\r\nSee the source."),
    ]
    # lineage is per response: a list FRED served from yesterday's cache says so
    assert lake(
        f"select distinct {', '.join(LINEAGE)} from lake.raw.fred.catalog.releases"  # noqa: S608
    ).rows() == [(date(2026, 12, 3), datetime(2026, 12, 3, 23, 59, 59, tzinfo=UTC), sourced_at)]
    # a held response is FRED's bytes behind the id asked for and its Last-Modified, never the key
    held = {
        p.relative_to(run_dir).as_posix(): gzip.decompress(p.read_bytes())
        for p in run_dir.rglob("*.*")
    }
    assert len(held) == len(PLAN)
    assert not any(KEY.encode() in line for line in held.values())
    sent = {"count": 3, "offset": 2, "limit": 2, "seriess": [series("C")]}
    assert (
        held["category_series/1_2.json.gz"]
        == json.dumps(
            {"id": 1, "last_modified": "Fri, 04 Dec 2026 23:59:59 GMT", **TODAY}
            | {"order_by": "series_id", "sort_order": "asc", **sent},
            separators=(",", ":"),
        ).encode()
    )


def test_transient_failures_are_retried_and_never_log_the_key(
    fred: Fred, lake: Lake, logs: list[str]
) -> None:
    fred.faults = {
        "category/children?category_id=1": [GENERIC_500, BAD_GATEWAY],
        "category/children?category_id=2": [
            (200, b"<html>not JSON</html>"),
            (200, b'{"error_message":"no list"}'),
            (200, b'{"categories":[{"id":"a type FRED never sent","name":"x","parent_id":2}]}'),
            "no Last-Modified",
        ],
        "release/series?release_id=10&limit=2&offset=2": [
            niquests.ConnectionError(f"reset by peer: /fred/release/series?api_key={KEY}"),
            TimeoutError("a socket error niquests did not wrap"),
        ],
        # a page that states no count could not be checked against the pages that follow it
        "category/series?category_id=3&limit=2&offset=0": [(200, b'{"seriess":[]}')],
        # pacing: however many, they spend no retry
        "sources?limit=2&offset=0": [TOO_MANY] * (_api.RETRIES + 2),
    }
    retried = [what for what, faults in fred.faults.items() for _ in faults]
    fetch()
    assert sorted(fred.sent) == sorted([*PLAN, *retried])
    assert landed(lake) == ROWS
    assert sorted(line.partition(": ")[0] for line in logs if "; again in " in line) == sorted(
        retried
    )
    assert "api_key=***" in "\n".join(logs)
    assert KEY not in "\n".join(logs)


@pytest.mark.parametrize(
    ("faults", "attempts"),
    [
        ([(400, b'{"error_code":400,"error_message":"Bad Request.  No such category."}')], 1),
        ([(500, GENERIC_500[1].replace(b'r"', b'r.  Start date must come first"'))], 1),
        ([(500, GENERIC_500[1] + b"\n"), (404, b"<html>Not Found</html>")], 2),
        ([(403, f"<H1>Access Denied</H1> /fred/category/series?api_key={KEY}".encode())], 1),
        ([BAD_GATEWAY] * (_api.RETRIES + 1), _api.RETRIES + 1),
    ],
)
def test_a_request_that_fails_for_good_lands_nothing(
    fred: Fred, lake: Lake, faults: list[Fault], attempts: int
) -> None:
    what = "category/series?category_id=3&limit=2&offset=0"
    fred.faults[what] = faults.copy()
    with pytest.raises(SystemExit, match="--resume") as failed:
        fetch()
    assert str(failed.value).startswith(f"OSError: {what}: ")
    assert fred.sent.count(what) == attempts
    assert KEY not in str(failed.value)
    assert sum(landed(lake).values()) == 0


def test_a_listing_short_of_its_count_keeps_the_rows_of_the_run_before(
    fred: Fred, lake: Lake, tmp_path: Path
) -> None:
    first, second = (Run(datetime(2026, 12, 4, 1, 25, s, tzinfo=UTC), tmp_path) for s in (0, 1))
    for run in (first, second):
        run.dir("fred.catalog").mkdir(parents=True)
    _api.crawl(KEY, first.dir("fred.catalog"), catalog.ROOTS, catalog.fetch)
    assert catalog.land(first) == ROWS
    # the last table landed misses FRED's count: the five before it are rolled back with it
    short = json.dumps({"count": 5, "seriess": [series("C")]}).encode()
    fred.faults["category/series?category_id=3&limit=2&offset=0"] = [(200, short)]
    _api.crawl(KEY, second.dir("fred.catalog"), catalog.ROOTS, catalog.fetch)
    with pytest.raises(ValueError, match=r"ids \[3\].*category_series/<id>_\*\.json\.gz.*--resume"):
        catalog.land(second)
    for name in catalog.SWEEPS:
        stamps = lake(f"select distinct {SOURCED_AT} from lake.raw.fred.catalog.{name}")  # noqa: S608
        assert stamps.item() == first.sourced_at


def test_a_report_that_cannot_be_printed_does_not_say_nothing_landed(
    fred: Fred, lake: Lake, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(sys, "stdout", closed := io.StringIO())
    closed.close()
    with pytest.raises(ValueError, match="closed file"):
        fetch()
    assert landed(lake) == ROWS


@pytest.mark.parametrize("stopped_by", [(403, b"<H1>Access Denied</H1>"), "Ctrl-C"])
def test_a_stopped_run_resumes_without_refetching_what_it_holds(
    fred: Fred, lake: Lake, stopped_by: Fault
) -> None:
    """The edge's 403 stops the crawl at once; a SIGINT reaches the main thread within a second,
    and the request that was answered meanwhile is held like any other."""
    (other := RUNS / "99991231T235959Z").mkdir(parents=True)  # sorts last, but is not a crawl
    (other / "releases.parquet").touch()
    with pytest.raises(SystemExit, match="--resume: no run under"):
        fetch("--resume")
    roots = [
        "category/children?category_id=0",
        "releases?limit=2&offset=0",
        "sources?limit=2&offset=0",
    ]
    fred.faults[roots[0]] = [stopped_by]
    fred.lag = 0.2  # the crawl is stopped while the other two roots are still in flight
    with pytest.raises(SystemExit, match="--resume"):
        fetch()
    run_dir = min(RUNS.iterdir())
    assert sum(landed(lake).values()) == 0
    refused = roots[: stopped_by != "Ctrl-C"]
    if refused:
        assert set(fred.sent) <= set(roots)  # what the roots in flight lead to was never asked
    assert len(list(run_dir.rglob("*.json.gz"))) == len(fred.sent) - len(refused)
    # a power loss mid-write leaves the part written aside, which is not a response
    (run_dir / "releases" / "0_2.json.tmp").write_bytes(b"\x1f\x8b")
    fred.lag = 0.0
    fetch("--resume")
    assert sorted(fred.sent) == sorted([*PLAN, *refused])  # nothing held was asked again
    assert sorted(RUNS.iterdir()) == [run_dir, other]
    assert landed(lake) == ROWS


def test_no_window_holds_more_request_starts_than_the_limit(
    fred: Fred, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(_api, "PER_WINDOW", 6)
    monkeypatch.setattr(_api, "WINDOW_S", 0.2)
    fred.faults["sources?limit=2&offset=0"] = [GENERIC_500]  # a retry is a request start too
    fetch()
    assert len(fred.at) == len(PLAN) + 1
    assert min(later - earlier for earlier, later in zip(fred.at, fred.at[6:], strict=False)) > 0.19
