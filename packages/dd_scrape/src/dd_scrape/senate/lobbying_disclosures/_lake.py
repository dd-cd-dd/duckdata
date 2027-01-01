"""The parts of the LDA.gov API, each read listing by listing and landed as it goes.

A part is a subset token: a list of ids, or one filing year of reports, read by the day they were
posted. The filings posted before 2007 bear only their day, thousands to a day, which no reading by
date can settle: they are a part of their own, read registrant by registrant.

A record lands where the lake lacks it or holds another version, in transactions of some
``BATCH_REQUESTS`` responses, each with the ``listings`` it completes. A part's last says what the
API counts for all of it and what the lake then holds, and names in ``unlisted`` the records held
that the API no longer lists. A run that was cut short reads a part's responses back from its cache.
"""

from collections.abc import Iterator
from datetime import date, datetime, timedelta
from itertools import pairwise
from typing import Final, Literal, NamedTuple
from zoneinfo import ZoneInfo

import duckdb
import polars as pl
from loguru import logger

from dd_flock import lakes
from dd_flock.staging import transaction
from dd_scrape._lineage import stamp
from dd_scrape._run import Landed, Mode, Run, insert
from dd_scrape.senate.lobbying_disclosures._source import (
    KEYS,
    SCHEMAS,
    Cache,
    Endpoint,
    Listing,
    Page,
    Read,
    Record,
    by_id,
    read,
)
from duckdata import LINEAGE, SOURCED_AT, claim, current, open_lake
from duckdata.registry import table

type Reports = Literal["filings", "contributions"]

DATASET: Final = "senate.lobbying_disclosures"
EASTERN: Final = ZoneInfo("America/New_York")
"""The API's days, whatever offset a time has."""
FIRST_YEAR: Final[dict[Reports, int]] = {"filings": 1999, "contributions": 2008}
"""The API refuses an earlier ``filing_year``."""
SINCE: Final[dict[Reports, date]] = {
    "filings": date(2007, 1, 1),
    "contributions": date(1900, 1, 1),
}
"""The first day posted of the reports read by year: earlier filings are ``filings_early``."""
DAY: Final = timedelta(days=1)
BATCH_REQUESTS: Final = 500
"""Half an hour's: what a transaction holds, and a listing's end may add to."""
SPLIT: Final = 200
"""The early filings a registrant, or its clients in a state, may have to be read in one listing."""
LISTS: Final = (
    "filing/filingtypes",
    "filing/lobbyingactivityissues",
    "filing/governmententities",
    "general/countries",
    "general/states",
    "lobbyist/prefixes",
    "lobbyist/suffixes",
    "contribution/itemtypes",
)
"""The API's constants, by the end of their addresses."""
_LISTED: Final = pl.Schema(
    {
        "part": pl.String(),
        "kind": pl.String(),
        "listing": pl.String(),
        "posted_from": pl.Date(),
        "posted_to": pl.Date(),
        "count": pl.Int64(),
        "records": pl.Int64(),
        "requests": pl.Int32(),
        "restarts": pl.Int32(),
        "as_at": pl.Datetime("us", "UTC"),
    }
)


class Part(NamedTuple):
    """What a subset token names."""

    name: str
    endpoint: Endpoint
    year: int = 0
    """Of the reports; 0 for those posted before ``SINCE``, and for a list of ids."""


class Plan(NamedTuple):
    """How a part is read, and what it is checked against."""

    total: str
    """The request that states how many records it has."""
    where: str
    """Its records in the lake, as SQL."""
    days: tuple[date | None, date | None]
    """On which they were posted; for a list of ids, none."""
    reads: Iterator[tuple[Listing, Read]]


def through(run: Run) -> date:
    """The last day ``run`` reads the reports of: the one before it began, which has ended."""
    return run.sourced_at.astimezone(EASTERN).date() - DAY


def windows(year: int, first: date, last: date) -> list[tuple[date, date]]:
    """``first`` to ``last``, cut at the months in which most reports of ``year`` are posted.

    So a listing is short enough to be read again, an hour at most, where it moved.
    """
    months: list[date] = [date(year + m // 12, m % 12 + 1, 1) for m in range(16)]
    cuts: list[date] = [first, *(m for m in months if first < m <= last), last + DAY]
    return [(a, b - DAY) for a, b in pairwise(cuts)] if first <= last else []


def posted(first: date, last: date) -> str:
    """The API's filter for the days ``first`` to ``last``; a day alone would stop at midnight."""
    return f"filing_dt_posted_after={first}&filing_dt_posted_before={last}T23:59:59.999999"


def held(
    endpoint: Endpoint, where: str = "true", keys: tuple[str, ...] | Literal["any"] = "any"
) -> str:
    """The version the lake holds of each record that is still listed, as SQL to follow ``from``.

    ``keys`` narrows it to some records. It ends in a ``where`` and names the records ``h``.
    """
    name: str = table("raw", DATASET, endpoint)
    versions: str
    match endpoint:
        case _ if keys == "any":
            versions = current(name)
        case "filings" | "contributions":
            versions = current(name, filing_uuid=keys)
        case _:
            versions = current(name, id=keys)
    return (
        f"(from {versions}) as h where ({where}) "
        f"and not exists (from {table('raw', DATASET, 'unlisted')} as u "
        f"where u.endpoint = '{endpoint}' and u.id = h.{KEYS[endpoint]}::varchar "
        f"and u.{SOURCED_AT} > h.{SOURCED_AT})"
    )


def covered(part: Part, run: Run) -> tuple[date | None, bool]:
    """The last day to which the lake holds all of ``part``, and whether ``run`` has ended it.

    ``None`` if it was never read whole.

    A year's listings land in the order of their days, so the last stands for all before it. The
    reading of a list of ids stands for the day before its run.
    """
    whole: str = "kind = 'total'" if part.name == "filings_early" else "true"
    with open_lake() as con:
        lakes.require(con, f"lake.raw.{DATASET}")
        found: list[tuple[date | None, bool]] = con.execute(
            f"select max(coalesce(posted_to, ({SOURCED_AT} at time zone '{EASTERN.key}')::date - 1)"  # noqa: S608
            f") filter ({whole}), count(*) filter (kind = 'total' and {SOURCED_AT} = ?) > 0 "
            f"from {table('raw', DATASET, 'listings')} where part = ?",
            [run.sourced_at, part.name],
        ).fetchall()
    return found[0]


def early(cache: Cache, total: str) -> Iterator[tuple[Listing, Read]]:
    """The filings posted before 2007, by registrant, until they are as many as ``total`` states.

    In the order of the ids: the registrants of those years have the low ones, so that the rest of
    the list is not asked for. A firm files for all its clients on one day, in no fixed order, so
    the filings of one with many are read first by the state of the client, and by client where
    that has many too, or is none the API lists, as only those can be asked for: few enough of a
    client's share a day to be found.
    """
    with open_lake() as con:
        ids: list[tuple[str]] = con.sql(
            f"select id::varchar from {held('registrants')} order by h.id"  # noqa: S608
        ).fetchall()
        clients: list[tuple[str, str, str]] = con.sql(
            "select distinct registrant->>'$.id', coalesce(s.value, ''), id::varchar "  # noqa: S608
            f"from (select h.* from {held('clients')}) as c left join "
            f"(select distinct value from {table('raw', DATASET, 'constants')} "
            "where list = 'general/states') as s on s.value = c.state order by all"
        ).fetchall()
    if not ids or not clients:
        raise ValueError(
            "filings_early is read by registrant and client: scrape those and the constants first"
        )
    of_firm: dict[str, dict[str, list[str]]] = {}
    for registrant, state, client in clients:
        of_firm.setdefault(registrant, {}).setdefault(state, []).append(client)
    first, last = date(1900, 1, 1), SINCE["filings"] - DAY
    count: int = cache.page("total", total, size=1).count
    seen: int = 0
    for (registrant,) in ids:
        if seen >= count:
            return
        query: str = f"filings/?registrant_id={registrant}&{posted(first, last)}&ordering=dt_posted"
        listing = Listing("filings", f"registrant_{registrant}", query, first, last)
        known: dict[str, Record] = {}
        asked: int = 0
        of: int = cache.page(f"{listing.name}.00001", query).count
        for state, members in of_firm.get(registrant, {}).items() if of > SPLIT else []:
            if len(known) == of:
                break
            parts: dict[str, str] = {state: f"client_state={state}"}
            if (
                not state
                or cache.page(f"{listing.name}_{state}.00001", f"{query}&{parts[state]}").count
                > SPLIT
            ):
                asked += bool(state)
                parts = {client: f"client_id={client}" for client in members}
            for name, asks in parts.items():
                part: Read = read(
                    listing._replace(name=f"{listing.name}_{name}", query=f"{query}&{asks}"), cache
                )
                known |= part.records
                asked += part.requests
        got: Read = read(listing, cache, known)
        seen += got.count
        yield listing, got._replace(requests=got.requests + asked)


def plan(part: Part, cache: Cache, last: date, since: date | None) -> Plan:
    """What to read of ``part`` up to the day ``last``: all, or what came after ``since``."""
    _name, endpoint, year = part
    before: date = SINCE["filings"] - DAY
    midnight: str = f"timestamptz '{SINCE['filings']} 00:00:00 {EASTERN.key}'"
    match endpoint:
        case "filings" if not year:
            total: str = f"filings/?{posted(date(1900, 1, 1), before)}"
            reads = early(cache, total) if since is None else iter(())
            return Plan(
                total, f"dt_posted::timestamptz < {midnight}", (date(1900, 1, 1), before), reads
            )
        case "filings" | "contributions":
            listings: list[Listing] = [
                Listing(
                    endpoint,
                    f"{a}_{b}",
                    f"{endpoint}/?filing_year={year}&{posted(a, b)}&ordering=dt_posted",
                    a,
                    b,
                )
                for a, b in windows(year, since + DAY if since else SINCE[endpoint], last)
            ]
            late: str = (
                f" and dt_posted::timestamptz >= {midnight}" if endpoint == "filings" else ""
            )
            return Plan(
                f"{endpoint}/?filing_year={year}&{posted(SINCE[endpoint], last)}",
                f"filing_year = {year}{late}",
                (SINCE[endpoint], last),
                ((listing, read(listing, cache)) for listing in listings),
            )
        case "registrants" if since is not None:
            first: date = since + DAY
            updated = Listing(
                endpoint,
                f"{first}_{last}",
                f"registrants/?dt_updated_after={first}&dt_updated_before={last}T23:59:59.999999"
                "&ordering=dt_updated",
                first,
                last,
            )
            reads = ((updated, read(updated, cache)) for _ in range(first <= last))
            return Plan(f"{endpoint}/", "true", (None, None), reads)
        case _:
            until: int = 0
            if since is not None:
                with open_lake() as con:
                    top: list[tuple[int]] = con.sql(
                        f"select max(id) from {held(endpoint)}"  # noqa: S608
                    ).fetchall()
                until = top[0][0]
            order: str = "id" if since is None else "-id"
            ids = Listing(endpoint, "by_id", f"{endpoint}/?ordering={order}", last, last)
            pages: Iterator[Read] = by_id(endpoint, cache, newest=since is not None, until=until)
            return Plan(f"{endpoint}/", "true", (None, None), ((ids, page) for page in pages))


def add(
    con: duckdb.DuckDBPyConnection, run: Run, name: str, rows: pl.DataFrame, *key: str
) -> list[Landed]:
    """Add ``rows`` to our own table ``name``, but for those whose ``key`` this run has landed."""
    target: str = table("raw", DATASET, name)
    con.execute(f"delete from {target} where false")  # noqa: S608
    ours: pl.DataFrame = pl.DataFrame(
        con.sql(
            f"select {', '.join(key)} from {target} "  # noqa: S608
            f"where {SOURCED_AT} = timestamptz '{run.sourced_at}'"
        )
    )
    new: pl.DataFrame = rows.join(ours, on=key, how="anti")
    if new.is_empty():
        return []
    frame: pl.LazyFrame = stamp(
        new.lazy(),
        effective_date=pl.col("as_at").dt.date(),
        as_at=pl.col("as_at"),
        sourced_at=run.sourced_at,
    )
    return [insert(con, target, frame.drop("as_at"), new.height)]


def land(
    run: Run, part: Part, batch: dict[str, Record], listed: pl.DataFrame, *, always: bool
) -> list[Landed]:
    """Add to the lake those of ``batch`` that it lacks or holds another version of.

    With them ``listed``, which lands without any too if ``always``. A registrant or client inside
    another record counts by its id alone: it is as it stood when read and changes with no change to
    the record, and ``registrants`` and ``clients`` have its versions. What this run has landed
    already is left out.
    """
    schema: pl.Schema = SCHEMAS[part.endpoint]
    key: str = KEYS[part.endpoint]
    target: str = table("raw", DATASET, part.endpoint)
    sent: pl.DataFrame = pl.DataFrame([r.row for r in batch.values()], schema, orient="row")
    columns: list[str] = [c for c in schema if c not in ("effective", "as_at")]
    by_reference: list[pl.Expr] = [
        pl.col(c).str.json_path_match("$.id") for c in ("registrant", "client") if c in columns
    ]
    landed: list[Landed] = []
    with open_lake("write") as con, transaction(con):
        con.execute("set memory_limit = '2GB'")
        if sent.height:
            have: pl.DataFrame = pl.DataFrame(
                con.sql(f"from {held(part.endpoint, keys=tuple(batch))}")
            )
            ours: list[object] = have.filter(pl.col(SOURCED_AT) == run.sourced_at)[key].to_list()
            same: pl.DataFrame = have.select(pl.col(c).cast(schema[c]) for c in columns)
            fresh: pl.DataFrame = sent.with_columns(by_reference).join(
                same.with_columns(by_reference), on=columns, how="anti", nulls_equal=True
            )
            if twice := fresh.filter(pl.col(key).is_in(ours))[key].to_list():
                logger.warning(f"{target}: changed since this run landed them: {twice}")
            new: pl.DataFrame = sent.join(fresh, on=key, how="semi").filter(
                ~pl.col(key).is_in(ours)
            )
            if new.height:
                units: tuple[str, ...] = tuple(new[key].cast(pl.String()))
                if key == "id":
                    claim(con, target, run.sourced_at, id=units)
                else:
                    claim(con, target, run.sourced_at, filing_uuid=units)
                rows: pl.LazyFrame = stamp(
                    new.lazy(),
                    effective_date=pl.col("effective"),
                    as_at=pl.col("as_at"),
                    sourced_at=run.sourced_at,
                )
                landed.append(insert(con, target, rows.drop("effective", "as_at"), new.height))
            logger.info(f"{part.name}: {new.height:,} new of {sent.height:,} read")
        if landed or always:
            landed += add(con, run, "listings", listed, "listing")
    return landed


def scrape(part: Part, run: Run, mode: Mode) -> list[Landed]:
    """Read ``part`` into ``run``'s cache and land what is new, as it goes.

    ``from-scratch`` reads all of it. ``if-changed`` reads what was posted, registered or updated
    since the last day covered, all of it where that was never done, and lands nothing where that
    is nothing: an older report that the source edited is not found, one it removed shows in the
    count that is checked at the end.
    """
    name, endpoint, year = part
    last: date = through(run)
    if year > last.year:
        return []  # nothing can have been posted of it, and the API may refuse the year
    since, ended = covered(part, run)
    if ended:
        return []  # a resumed run
    whole: bool = mode == "from-scratch" or since is None
    cache: Cache = Cache.of(run.dir(DATASET) / name)
    total, where, days, reads = plan(part, cache, last, None if whole else since)

    done: list[Landed] = []
    keys: set[str] = set()
    batch: dict[str, Record] = {}
    listed: list[tuple[object, ...]] = []
    waiting = asked = 0
    for listing, got in reads:
        batch |= got.records
        keys |= got.records.keys()
        waiting += got.requests
        asked += got.requests
        if got.whole and listing.name == "by_id":
            of = (None, None, got.count, len(keys), asked, 0, got.as_at)
            listed.append((name, "listing", listing.query, *of))
        elif got.whole:
            read_as = (got.count, len(got.records), got.requests, got.restarts, got.as_at)
            listed.append((name, "listing", listing.query, listing.first, listing.last, *read_as))
        if waiting >= BATCH_REQUESTS:
            landed = land(
                run, part, batch, pl.DataFrame(listed, _LISTED, orient="row"), always=whole
            )
            done += landed
            batch.clear()
            waiting = 0
            if landed or whole:  # else they wait: a year's days are covered without a gap
                listed.clear()
    done += land(run, part, batch, pl.DataFrame(listed, _LISTED, orient="row"), always=whole)

    stated: Page = cache.page("total", total, size=1)
    with open_lake("write") as con, transaction(con):
        con.execute("set memory_limit = '2GB'")
        if whole and len(keys) >= stated.count:
            before: pl.DataFrame = pl.DataFrame(
                con.sql(
                    f"select {KEYS[endpoint]}::varchar as id from {held(endpoint, where)} "  # noqa: S608
                    f"and h.{SOURCED_AT} < timestamptz '{run.sourced_at}'"
                )
            )
            if gone := sorted({*before["id"]} - keys):
                logger.warning(f"{name}: no longer listed: {gone}")
                rows = pl.DataFrame({"id": gone}).select(
                    pl.lit(endpoint).alias("endpoint"),
                    "id",
                    pl.lit(name).alias("part"),
                    pl.lit(stated.as_at).dt.cast_time_unit("us").alias("as_at"),
                )
                done += add(con, run, "unlisted", rows, "endpoint", "id")
        counted: list[tuple[int]] = con.sql(
            f"select count(*) from {held(endpoint, where)}"  # noqa: S608
        ).fetchall()
        holds: int = counted[0][0]
        if whole or done:
            row = (name, "total", total, *days, stated.count, holds, 1, 0, stated.as_at)
            done += add(con, run, "listings", pl.DataFrame([row], _LISTED, orient="row"), "listing")
    if holds != stated.count:
        logger.warning(
            f"{name}: the API counts {stated.count:,}, the lake holds {holds:,}: records came or "
            f"went that this run did not read; scrape {name} --from-scratch to find them"
        )
    return [
        Landed(target, sum(x.rows for x in done if x.table == target))
        for target in dict.fromkeys(x.table for x in done)
    ]


def constants(run: Run) -> list[Landed]:
    """Land each of the API's code lists that is not as the lake holds it."""
    cache: Cache = Cache.of(run.dir(DATASET) / "constants")
    target: str = table("raw", DATASET, "constants")
    rows: list[tuple[str, int, str, str, datetime]] = []
    for name in LISTS:
        answer, as_at = cache.get(name.replace("/", "."), f"constants/{name}/")
        code: str = "id" if name == "filing/governmententities" else "value"
        match answer:
            case list() if answer:
                for row_no, item in enumerate(answer, 1):
                    if not isinstance(item, dict) or item.keys() != {code, "name"}:
                        raise ValueError(f"{name}: not a code and its name: {item}")
                    rows.append((name, row_no, str(item[code]), str(item["name"]), as_at))
            case _:
                raise ValueError(f"{name}: the API lists nothing")
    sent = pl.DataFrame(
        rows,
        pl.Schema(
            {
                "list": pl.String(),
                "row_no": pl.Int32(),
                "value": pl.String(),
                "name": pl.String(),
                "as_at": pl.Datetime("us", "UTC"),
            }
        ),
        orient="row",
    )
    with open_lake("write") as con, transaction(con):
        have = pl.DataFrame(
            con.sql(f"select * exclude ({', '.join(LINEAGE)}) from {current(target)}")  # noqa: S608
        )
        changed: list[str] = [
            name
            for name in LISTS
            if not sent.filter(list=name)
            .drop("as_at")
            .equals(have.filter(list=name).sort("row_no"))
        ]
        if not changed:
            return []
        claim(con, target, run.sourced_at, list=tuple(changed))
        new: pl.DataFrame = sent.filter(pl.col("list").is_in(changed))
        frame: pl.LazyFrame = stamp(
            new.lazy(),
            effective_date=pl.col("as_at").dt.date(),
            as_at=pl.col("as_at"),
            sourced_at=run.sourced_at,
        )
        return [insert(con, target, frame.drop("as_at"), new.height)]
