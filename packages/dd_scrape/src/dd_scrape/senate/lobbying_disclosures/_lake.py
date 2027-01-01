"""The parts of the LDA.gov API, each read listing by listing and landed as it goes.

A part is a subset token: a list of ids, one filing year of reports, read by the day they were
posted, or the ids that other records name and the list they should be in lacks.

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
    ENDS,
    KEYS,
    SCHEMAS,
    Cache,
    Endpoint,
    Listing,
    Page,
    Read,
    Record,
    UnsettledError,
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
FIRST_DAY: Final = date(1900, 1, 1)
"""Before any filing's: one of 1999 is dated 1905."""
DAY: Final = timedelta(days=1)
BATCH_REQUESTS: Final = 500
"""Half an hour's: what a transaction holds, and a listing's end may add to."""
ROUNDS: Final = 8
"""How often to ask for records that share an instant before their days are read apart."""
NAMED: Final[dict[Endpoint, tuple[str, ...]]] = {
    "registrants": tuple(
        f"select (registrant->>'$.id')::bigint from {table('raw', DATASET, t)}"  # noqa: S608
        for t in ("filings", "contributions", "clients", "lobbyists")
    ),
    "clients": (f"select (client->>'$.id')::bigint from {table('raw', DATASET, 'filings')}",),  # noqa: S608
    "lobbyists": (
        (
            "select unnest(from_json(lobbying_activities->'$[*].lobbyists[*].lobbyist.id', "  # noqa: S608
            f"'[\"BIGINT\"]')) from {table('raw', DATASET, 'filings')}"
        ),
        (
            "select unnest(from_json(conviction_disclosures->'$[*].lobbyist.id', "  # noqa: S608
            f"'[\"BIGINT\"]')) from {table('raw', DATASET, 'filings')}"
        ),
        f"select (lobbyist->>'$.id')::bigint from {table('raw', DATASET, 'contributions')}",  # noqa: S608
    ),
}
"""The ids of each list that other records hold, as queries: what the list must have."""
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
    """Of the reports; 0 for a list of ids."""
    named: bool = False
    """Of a list, only the ids that ``NAMED`` finds and the lake lacks."""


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


def posted(endpoint: Reports, year: int, first: date, last: date) -> Listing:
    """The reports of ``year`` posted on the days ``first`` to ``last``, in that order."""
    days: str = (  # a day alone would stop at its midnight
        f"filing_dt_posted_after={first}&filing_dt_posted_before={last}T23:59:59.999999"
    )
    query: str = f"{endpoint}/?filing_year={year}&{days}&ordering=dt_posted"
    return Listing(endpoint, f"{first}_{last}", query, first, last)


def settled(
    endpoint: Reports, year: int, first: date, last: date, cache: Cache
) -> Iterator[tuple[Listing, Read]]:
    """What ``posted`` lists, read whole: by halves of its days where its order will not settle."""
    listing: Listing = posted(endpoint, year, first, last)
    try:
        got: Read = read(listing, cache, ROUNDS) if first < last else read(listing, cache)
    except UnsettledError as e:
        if first == last:
            raise
        logger.warning(f"{e}: its days are read apart")
        half: date = first + (last - first) // 2
        yield from settled(endpoint, year, first, half, cache)
        yield from settled(endpoint, year, half + DAY, last, cache)
    else:
        yield listing, got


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
    with open_lake() as con:
        lakes.require(con, f"lake.raw.{DATASET}")
        found: list[tuple[date | None, bool]] = con.execute(
            f"select max(coalesce(posted_to, ({SOURCED_AT} at time zone '{EASTERN.key}')::date - 1)"  # noqa: S608
            f"), count(*) filter (kind = 'total' and {SOURCED_AT} = ?) > 0 "
            f"from {table('raw', DATASET, 'listings')} where part = ?",
            [run.sourced_at, part.name],
        ).fetchall()
    return found[0]


def plan(part: Part, cache: Cache, last: date, since: date | None) -> Plan:
    """What to read of ``part`` up to the day ``last``: all, or what came after ``since``."""
    endpoint: Endpoint = part.endpoint
    year: int = part.year
    reads: Iterator[tuple[Listing, Read]]
    match endpoint:
        case "filings" | "contributions":
            reads = (
                one
                for first, end in windows(year, since + DAY if since else FIRST_DAY, last)
                for one in settled(endpoint, year, first, end, cache)
            )
            total: str = posted(endpoint, year, FIRST_DAY, last).query
            return Plan(total, f"filing_year = {year}", (FIRST_DAY, last), reads)
        case _ if part.named:
            # an id above the highest read is newer than the list: the next run reads it there, and
            # would begin after it if it landed now
            with open_lake() as con:
                con.execute("set memory_limit = '2GB'")
                missing: list[tuple[int]] = con.sql(
                    f"select distinct id from ({' union all '.join(NAMED[endpoint])}) as n(id) "  # noqa: S608
                    f"where (id >= {ENDS[endpoint]} or id < (select max(id) "
                    f"from {held(endpoint, f'id < {ENDS[endpoint]}')})) "
                    f"and id not in (select id from {held(endpoint)}) and not exists ("
                    f"from {table('raw', DATASET, 'listings')} as l where l.count = 0 "
                    f"and l.listing = '{endpoint}/?id=' || n.id) order by id"
                ).fetchall()
            logger.info(f"{part.name}: {len(missing):,} ids named elsewhere and not held")
            ones = (
                Listing(endpoint, f"id_{n}", f"{endpoint}/?id={n}", last, last) for (n,) in missing
            )
            return Plan(
                f"{endpoint}/", "true", (None, None), ((one, read(one, cache)) for one in ones)
            )
        case "registrants" if since is not None:
            first = since + DAY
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
            after = held_before = 0
            if since is not None:  # the highest id of the last reading that ended, not of a cut one
                with open_lake() as con:
                    top: list[tuple[int, int]] = con.execute(
                        "select coalesce(max(id), 0), count(distinct id) "  # noqa: S608
                        f"from {table('raw', DATASET, endpoint)} "
                        f"where id < ? and {SOURCED_AT} <= (select max({SOURCED_AT}) "
                        f"from {table('raw', DATASET, 'listings')} where part = ?)",
                        [ENDS[endpoint], part.name],
                    ).fetchall()
                after, held_before = top[0]
            ids = Listing(endpoint, "by_id", f"{endpoint}/?ordering=id", last, last)
            pages: Iterator[Read] = by_id(endpoint, cache, after=after, held_before=held_before)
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
            ours: list[tuple[str | int]] = con.execute(  # a later run may have landed over them
                f"select {key} from {target} "  # noqa: S608
                f"where {SOURCED_AT} = ? and {key} in (select unnest(?))",
                [run.sourced_at, sent[key].to_list()],
            ).fetchall()
            mine: pl.Expr = pl.col(key).is_in([landed_id for (landed_id,) in ours])
            same: pl.DataFrame = have.select(pl.col(c).cast(schema[c]) for c in columns)
            fresh: pl.DataFrame = sent.with_columns(by_reference).join(
                same.with_columns(by_reference), on=columns, how="anti", nulls_equal=True
            )
            if twice := fresh.filter(mine)[key].to_list():
                logger.warning(f"{target}: changed since this run landed them: {twice}")
            new: pl.DataFrame = sent.join(fresh, on=key, how="semi").filter(~mine)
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
    name, endpoint, year, named = part
    last: date = through(run)
    if year > last.year:
        return []  # nothing can have been posted of it, and the API may refuse the year
    since, ended = covered(part, run)
    if ended:
        return []  # a resumed run
    whole: bool = mode == "from-scratch" or since is None
    always: bool = whole or named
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
        if got.whole:
            span = (listing.first, listing.last) if "_after=" in listing.query else (None, None)
            paged: bool = listing.name == "by_id"
            of = (len(keys), asked) if paged else (len(got.records), got.requests)
            row = (name, "listing", listing.query, *span, got.count, *of, got.restarts, got.as_at)
            listed.append(row)
            logger.info(f"{name}: {listing.name} read, {len(keys):,} records so far")
        if waiting >= BATCH_REQUESTS:
            landed = land(
                run, part, batch, pl.DataFrame(listed, _LISTED, orient="row"), always=always
            )
            done += landed
            batch.clear()
            waiting = 0
            if landed or always:  # else they wait: a year's days are covered without a gap
                listed.clear()
    done += land(run, part, batch, pl.DataFrame(listed, _LISTED, orient="row"), always=always)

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
            f"{name}: the API counts {stated.count:,}, the lake holds {holds:,}: records came "
            f"or went unread; --from-scratch {endpoint if named else name} finds them"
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
