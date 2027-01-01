"""The LDA.gov REST API: its records' shapes, one paced request, and a listing read to its end.

The API serves 25 records a page. ``count``, on every page, is how many a listing holds, and is what
a reading is checked against. Two things shape how one is read:

- Filings and contribution reports can be ordered only by ``dt_posted``, and records that share one
  may come in an order that differs from request to request: one page of a firm's filings, asked 7
  times, was 7 different sets of 25. Pages alone then lose some and repeat others. The order has
  held still where ``filing_year`` and a month of posting are asked for together, even for the
  thousands of filings of one day before 2007, which bear no time. Nothing promises that, so a
  reading counts distinct records, and settles those that share an instant across pages (``read``).
- New records arrive all day. So a listing by date ends the day before the run began: it is closed,
  and one whose count moves while it is read is read again from its start.

See ``docs/sourcing/senate/LDA_lobbying_disclosure.md``.
"""

import gzip
import importlib.metadata
import json
import os
import time
from collections import deque
from collections.abc import Iterator, Mapping
from datetime import UTC, date, datetime
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Final, Literal, NamedTuple, Self

import niquests
import polars as pl
from loguru import logger
from tenacity import (
    retry,
    retry_if_exception,
    stop_after_attempt,
    wait_exception,
    wait_exponential_jitter,
)

from dd_scrape._run import RUN_STAMP

type Endpoint = Literal["filings", "contributions", "registrants", "clients", "lobbyists"]
"""A resource of the API that is paged, and its raw table."""
type Json = bool | int | float | str | list[Json] | dict[str, Json] | None
type Shape = Mapping[str, Shape | None]
"""The keys of an object, or of each object of a list, and the shape of each: ``None`` for a plain
value. One with no key is a list of plain values. A null may stand for any."""

BASE: Final = "https://lda.gov/api/v1/"
KEY: Final = os.environ.get("LDA_API_KEY", "")
"""Optional: registering for one takes a person."""
PAUSE: Final = 0.55 if KEY else 4.25
"""Seconds from one request's start to the next's: 120 a minute are allowed with a key and 15
without, for which robots.txt asks for 4 seconds."""
PAGE: Final = 25
"""The most records a page holds, whatever ``page_size`` asks."""
CONTACT: Final = os.environ.get("DD_SCRAPE_CONTACT", "")
"""Appended to the User-Agent when set; no default address."""

_PERSON: Final[Shape] = dict.fromkeys(
    (
        "id",
        "prefix",
        "prefix_display",
        "first_name",
        "nickname",
        "middle_name",
        "last_name",
        "suffix",
        "suffix_display",
    )
)
_REGISTRANT: Final[Shape] = dict.fromkeys(
    (
        "id",
        "url",
        "house_registrant_id",
        "name",
        "description",
        "address_1",
        "address_2",
        "address_3",
        "address_4",
        "city",
        "state",
        "state_display",
        "zip",
        "country",
        "country_display",
        "ppb_country",
        "ppb_country_display",
        "contact_name",
        "contact_telephone",
        "dt_updated",
    )
)
_CLIENT: Final[Shape] = dict.fromkeys(
    (
        "id",
        "url",
        "client_id",
        "name",
        "general_description",
        "client_government_entity",
        "client_self_select",
        "state",
        "state_display",
        "country",
        "country_display",
        "ppb_state",
        "ppb_state_display",
        "ppb_country",
        "ppb_country_display",
        "effective_date",
    )
)
_PLACE: Final[Shape] = dict.fromkeys(
    (
        "city",
        "state",
        "state_display",
        "country",
        "country_display",
        "ppb_city",
        "ppb_state",
        "ppb_state_display",
        "ppb_country",
        "ppb_country_display",
    )
)
_REPORT: Final[Shape] = dict.fromkeys(
    (
        "url",
        "filing_uuid",
        "filing_type",
        "filing_type_display",
        "filing_year",
        "filing_period",
        "filing_period_display",
        "filing_document_url",
        "filing_document_content_type",
    )
)
SHAPES: Final[Mapping[Endpoint, Shape]] = {
    "filings": {
        **_REPORT,
        **dict.fromkeys(
            (
                "income",
                "expenses",
                "expenses_method",
                "expenses_method_display",
                "posted_by_name",
                "dt_posted",
                "termination_date",
                "registrant_country",
                "registrant_ppb_country",
                "registrant_address_1",
                "registrant_address_2",
                "registrant_different_address",
                "registrant_city",
                "registrant_state",
                "registrant_zip",
            )
        ),
        "registrant": _REGISTRANT,
        "client": _CLIENT,
        "lobbying_activities": {
            "general_issue_code": None,
            "general_issue_code_display": None,
            "description": None,
            "foreign_entity_issues": None,
            "lobbyists": {"lobbyist": _PERSON, "covered_position": None, "new": None},
            "government_entities": {"id": None, "name": None},
        },
        "conviction_disclosures": {"lobbyist": _PERSON, "date": None, "description": None},
        "foreign_entities": {
            **_PLACE,
            **dict.fromkeys(("name", "contribution", "ownership_percentage", "address")),
        },
        "affiliated_organizations": {
            **_PLACE,
            **dict.fromkeys(
                ("name", "url", "address_1", "address_2", "address_3", "address_4", "zip")
            ),
        },
    },
    "contributions": {
        **_REPORT,
        **dict.fromkeys(
            (
                "filer_type",
                "filer_type_display",
                "dt_posted",
                "contact_name",
                "comments",
                "address_1",
                "address_2",
                "city",
                "state",
                "state_display",
                "zip",
                "country",
                "country_display",
            )
        ),
        "registrant": _REGISTRANT,
        "lobbyist": _PERSON,
        "no_contributions": None,
        "pacs": {},
        "contribution_items": dict.fromkeys(
            (
                "contribution_type",
                "contribution_type_display",
                "contributor_name",
                "payee_name",
                "honoree_name",
                "amount",
                "date",
            )
        ),
    },
    "registrants": _REGISTRANT,
    "clients": {**_CLIENT, "registrant": _REGISTRANT},
    "lobbyists": {**_PERSON, "registrant": _REGISTRANT},
}
"""Every key a record has: one with another, or without one of them, is refused."""
KEYS: Final[Mapping[Endpoint, str]] = {
    "filings": "filing_uuid",
    "contributions": "filing_uuid",
    "registrants": "id",
    "clients": "id",
    "lobbyists": "id",
}
"""What tells an endpoint's records apart, for ever."""
ENDS: Final[Mapping[Endpoint, int]] = {
    "registrants": 2**62,
    "clients": 100_000,
    "lobbyists": 2**62,
}
"""Below what a list's new ids are. A new record has the highest, but for a client: those entered
since February 2022 count up from 44,400, and the older ones have 100,000 to 213,852."""
_DATED: Final[Mapping[Endpoint, str]] = {
    "filings": "dt_posted",
    "contributions": "dt_posted",
    "registrants": "dt_updated",
}
"""What dates a record: the other endpoints' have no such key."""
_DTYPES: Final[Mapping[str, pl.DataType]] = {
    "id": pl.Int64(),
    "house_registrant_id": pl.Int64(),
    "filing_year": pl.Int32(),
    "registrant_different_address": pl.Boolean(),
    "client_government_entity": pl.Boolean(),
    "client_self_select": pl.Boolean(),
    "no_contributions": pl.Boolean(),
}
SCHEMAS: Final[Mapping[Endpoint, pl.Schema]] = {
    endpoint: pl.Schema(
        {
            **{key: _DTYPES.get(key, pl.String()) for key in shape},
            "effective": pl.Date(),
            "as_at": pl.Datetime("us", "UTC"),
        }
    )
    for endpoint, shape in SHAPES.items()
}
"""The columns of ``Record.row``: an object or a list is its JSON text, a null of either a null."""


class MovedError(ValueError):
    """The source changed a listing while it was read."""


class UnsettledError(ValueError):
    """Records of a listing that share an instant did not all turn up, however often asked for."""


class Page(NamedTuple):
    """One response: what a listing holds, and 25 records of it."""

    count: int
    records: list[Json]
    as_at: datetime
    """The response's ``Date``: the API dates nothing it sends."""


class Record(NamedTuple):
    """One record of a page."""

    key: str
    instant: datetime
    """What a listing by date is ordered by; the page's own time where a record has none."""
    row: tuple[object, ...]
    """By ``SCHEMAS``: its values, its effective date and its page's time."""


class Listing(NamedTuple):
    """A request that pages, whose records' days are ``first`` to ``last``, both included."""

    endpoint: Endpoint
    name: str
    """Of its responses in the cache."""
    query: str
    first: date
    last: date


class Read(NamedTuple):
    """Some records of a listing, or all: ``read``'s one, a page of ``by_id``."""

    records: dict[str, Record]
    requests: int
    count: int
    restarts: int
    as_at: datetime
    whole: bool
    """Whether the listing ends here."""


def _paced(request: niquests.PreparedRequest | niquests.Response) -> None:
    time.sleep(max(0.0, PAUSE - (time.monotonic() - _LAST[0])))
    _LAST.append(time.monotonic())
    logger.info(request.url)


_LAST: Final[deque[float]] = deque([time.monotonic()], maxlen=1)
"""When the last request started; at first now, as another process may just have asked."""
SESSION: Final = niquests.Session(
    headers={
        "User-Agent": f"dd-scrape/{importlib.metadata.version('dd-scrape')}"
        + (f" ({CONTACT})" if CONTACT else ""),
        **({"Authorization": f"Token {KEY}"} if KEY else {}),
    },
    timeout=120,
    hooks={"pre_request": [_paced]},
)


def _transient(e: BaseException) -> bool:
    """Worth asking for again: a dropped connection, a cut body, a 408, a 429 or a 5xx."""
    if isinstance(e, niquests.exceptions.HTTPError):
        status: int = (e.response.status_code or 0) if e.response is not None else 0
        return status in (408, 429) or status >= 500
    return isinstance(
        e,
        (
            niquests.exceptions.ChunkedEncodingError,
            niquests.exceptions.ConnectionError,
            niquests.exceptions.Timeout,
            json.JSONDecodeError,
        ),
    )


def _after(e: BaseException) -> float:
    """The seconds a ``Retry-After`` asks for, 0 where there is none."""
    if isinstance(e, niquests.exceptions.HTTPError) and e.response is not None:
        after: str = e.response.headers.get("Retry-After") or ""
        return float(after) if after.isdigit() else 0.0
    return 0.0


@retry(
    stop=stop_after_attempt(12),  # 50 minutes: a crawl of days outlasts an evening's maintenance
    wait=wait_exponential_jitter(multiplier=5, max=600) + wait_exception(_after),
    retry=retry_if_exception(_transient),
    before_sleep=lambda state: logger.warning(
        f"{state.outcome and state.outcome.exception()!r}; again in {state.upcoming_sleep:.0f} s"
    ),
    reraise=True,
)
def download(url: str, dest: Path) -> Path:
    """GET ``url`` and hold its JSON as sent, gzipped, as ``<dest>_<Date>.gz``.

    A 404 is held too: it is the API's answer to a page past the end. Any other status but a 200
    raises. The file is fsynced and renamed into place, so one that exists is whole.
    """
    resp: niquests.Response = SESSION.get(url)
    if resp.status_code != 404:
        resp.raise_for_status()
    body: bytes = resp.content or b""
    json.loads(body)
    as_at: datetime = parsedate_to_datetime(resp.headers["Date"]).astimezone(UTC)
    held: Path = dest.with_name(f"{dest.name}_{as_at:{RUN_STAMP}}.gz")
    part: Path = held.with_name(f"{held.name}.part")
    with part.open("wb") as fh:
        fh.write(gzip.compress(body, 6, mtime=int(as_at.timestamp())))
        fh.flush()
        os.fsync(fh.fileno())
    return part.replace(held)


class Cache(NamedTuple):
    """The responses a run holds of one part, by name: a response held is not asked for again."""

    dir: Path
    held: dict[str, Path]

    @classmethod
    def of(cls, into: Path) -> Self:
        """The cache in the directory ``into``, made if it is not there."""
        into.mkdir(parents=True, exist_ok=True)
        return cls(into, {p.name.rpartition("_")[0]: p for p in into.glob("*.gz")})

    def get(self, name: str, query: str) -> tuple[Json, datetime]:
        """The answer to ``query``, and when it was given."""
        if name not in self.held:
            self.held[name] = download(f"{BASE}{query}", self.dir / name)
        path: Path = self.held[name]
        stamped: str = path.name.removesuffix(".gz").rpartition("_")[2]
        answer: Json = json.loads(gzip.decompress(path.read_bytes()))
        return answer, datetime.strptime(stamped, RUN_STAMP).replace(tzinfo=UTC)

    def page(self, name: str, query: str, number: int = 1, size: int = PAGE) -> Page:
        """Page ``number`` of ``query``'s listing by ``size``; ``MovedError`` past its end."""
        paged: str = f"{query}{'&' if '?' in query else '?'}page={number}&page_size={size}"
        answer, as_at = self.get(f"{name}.{number}x{size}", paged)
        match answer:
            case {"count": int() as count, "results": list() as records} if answer.keys() == {
                "count",
                "next",
                "previous",
                "results",
            }:
                return Page(count, records, as_at)
            case {"detail": "Invalid page."}:
                raise MovedError(f"{paged}: there is no such page any more")
            case _:
                raise ValueError(f"{paged}: not a page: {json.dumps(answer)[:200]}")

    def forget(self, name: str) -> None:
        """Delete the responses of the listing ``name``."""
        for held in [n for n in self.held if n.startswith(f"{name}.")]:
            self.held.pop(held).unlink()


def strays(value: Json, shape: Shape | None, at: str) -> Iterator[str]:
    """Where ``value`` is not of ``shape``: a key it should not have or lacks, or another kind."""
    match value:
        case dict():
            yield from (f"{at}.{key}" for key in value.keys() ^ (shape or {}).keys())
            for key in value.keys() & (shape or {}).keys():
                yield from strays(value[key], (shape or {})[key], f"{at}.{key}")
        case list() if shape is not None:
            for item in value:
                yield from strays(item, shape, at)
        case None:
            pass
        case _ if shape or isinstance(value, list):
            yield at
        case _:
            pass


def records(endpoint: Endpoint, page: Page) -> list[Record]:
    """The records of ``page``, in its order; a ``ValueError`` where one is not of its shape."""
    shape: Shape = SHAPES[endpoint]
    dated: str = _DATED.get(endpoint, "")
    found: list[Record] = []
    for record in page.records:
        if not isinstance(record, dict) or (odd := sorted({*strays(record, shape, endpoint)})):
            raise ValueError(f"{endpoint}: not the keys expected: {odd}: {str(record)[:200]}")
        sent: str = str(record.get(dated, ""))
        found.append(
            Record(
                str(record[KEYS[endpoint]]),
                datetime.fromisoformat(sent) if sent else page.as_at,
                (
                    *(
                        value
                        if value is None or (of is None and key != "client_id")
                        else str(value)  # a number, or the text "New" while there is none
                        if of is None
                        else json.dumps(value, ensure_ascii=False, separators=(",", ":"))
                        for key, value, of in ((key, record[key], shape[key]) for key in shape)
                    ),
                    date.fromisoformat(sent[:10]) if sent else page.as_at.date(),
                    page.as_at,
                ),
            )
        )
    return found


def _read(listing: Listing, cache: Cache, rounds: int) -> Read:
    """``read``, once: ``MovedError`` where the listing changed meanwhile."""
    found: dict[str, Record] = {}
    instants: list[datetime] = []
    counts: set[int] = set()
    asked: int = 0
    as_at: datetime = datetime.min.replace(tzinfo=UTC)

    def ask(number: int, size: int = PAGE) -> list[Record]:
        nonlocal asked, as_at
        asked += 1
        page: Page = cache.page(f"{listing.name}.{asked:05d}", listing.query, number, size)
        counts.add(page.count)
        got: list[Record] = records(listing.endpoint, page)
        if len(counts) > 1 or len(got) != min(size, max(0, page.count - size * (number - 1))):
            raise MovedError(
                f"{listing.query}: {len(got)} records on page {number}, counts {counts}"
            )
        found.update((record.key, record) for record in got)
        as_at = page.as_at
        return got

    instants += (record.instant for record in ask(1))
    count: int = max(counts)
    for number in range(2, -(-count // PAGE) + 1):
        instants += (record.instant for record in ask(number))
    if instants != sorted(instants):
        raise MovedError(f"{listing.query}: its records are not in the order asked for")
    # the instants two pages share: their places are certain, which records hold them is not
    shared: dict[datetime, tuple[int, int]] = {
        instants[at]: (
            next(i for i in range(at, -1, -1) if i == 0 or instants[i - 1] < instants[at]),
            next(i for i in range(at, count + 1) if i == count or instants[i] > instants[at]),
        )
        for at in range(PAGE, count, PAGE)
        if instants[at - 1] == instants[at]
    }
    for _ in range(rounds):
        for instant, (start, end) in shared.items():
            whole: list[int] = [
                size
                for size in range(PAGE, end - start - 1, -1)
                if start // size == (end - 1) // size
            ]
            size: int = whole[0] if whole else PAGE
            for number in range(start // size + 1, (end - 1) // size + 2):
                if len(found) == count or end - start == sum(
                    record.instant == instant for record in found.values()
                ):
                    break
                ask(number, size)
    if len(found) != count:
        raise UnsettledError(
            f"{listing.query}: {len(found):,} distinct records where it states {count:,}"
        )
    return Read(found, asked, count, 0, as_at, whole=True)


def read(listing: Listing, cache: Cache, rounds: int = 60) -> Read:
    """All of a listing by date: as many distinct records as every one of its pages states.

    Records that share an instant come in no promised order, but always between the same places. So
    where two pages part such a group, and some of it is missing, it is asked for again: on one page
    of a size that holds it whole, or, where it is too long, page by page until none is missing, in
    ``rounds`` at most, or it is an ``UnsettledError``. A listing that moved is forgotten and read
    again, three times at most.
    """
    for restarts in range(3):
        try:
            return _read(listing, cache, rounds)._replace(restarts=restarts)
        except MovedError as e:
            logger.warning(f"{e}: the listing is read again from its start")
            cache.forget(listing.name)
    raise ValueError(f"{listing.query}: it changed on each of 3 readings")


def by_id(
    endpoint: Endpoint, cache: Cache, *, after: int = 0, held_before: int = 0
) -> Iterator[Read]:
    """A listing in the order of ``id``, page by page, open at its end, for records still come.

    With a record removed, the later ones move up a place, and the next page would skip one. So
    where the count has fallen, and where a reading goes on that was cut short, which may have been
    hours ago, the page before is asked for again, back to one that starts no later than the last id
    read. A removal made up for by a new record within seconds stays unseen: ``named`` in ``_lake``
    asks for the ids that other records name.

    ``after`` is for the new ids alone: the highest held of those that end at ``ENDS``, found about
    the page that ``held_before`` records come before.
    """
    query: str = f"{endpoint}/?ordering=id"
    held: dict[int, int] = {  # the page that each request of a reading cut short asked for
        int(name.split(".")[1]): int(name.split(".")[2].partition("x")[0])
        for name in cache.held
        if name.startswith("by_id.")
    }
    count, last, asked = 0, after, 0
    number = done = held_before // PAGE + 1
    while True:
        asked += 1
        number = held.get(asked, max(1, number - (asked == len(held) + 1)))
        try:
            page: Page = cache.page(f"by_id.{asked:05d}", query, number)
        except MovedError:
            number -= 1
            continue
        unsure: bool = number > 1 and (page.count < count or number <= done)
        count = page.count
        found: list[Record] = records(endpoint, page)
        ids: list[int] = [int(record.key) for record in found]
        if ids != sorted(ids):
            raise ValueError(f"{query}: page {number} is not in the order asked for")
        if unsure and ids[0] > last:
            number -= 1
            continue
        ends: bool = number * PAGE >= count or (after > 0 and ids[-1] >= ENDS[endpoint])
        yield Read({r.key: r for r in found}, 1, count, 0, page.as_at, whole=ends)
        if ends:
            return
        last, done, number = ids[-1], number, number + 1
