"""One RCL cache run into ``lake.raw.orcl.rcl``: every table read, checked, then written at once.

``frames`` reads a run directory whole into one frame per table of ``incubator/V28``, the
lineage helper columns ``effective`` and ``as_at`` last: the bulk CSVs with polars, the register's
pages with ``_pages``, GOV.UK's JSON with DuckDB (which keeps a nested value's text as sent). It
is a ``ValueError`` before the lake is opened where a file is missing, left over or unreadable, a
paged list does not chain from its first row to its last, or a table's key repeats. ``land`` then
replaces the tables in one DuckLake transaction: each ``quarter`` and ``yearly_report`` partition
the run holds, every other table whole (each is a snapshot of the register or of GOV.UK's list).

The rules for the three lineage columns are the sourcing page's (Lineage columns): a quarter's rows
are due the first day of the month after it; the yearly files the first of the month of their
latest ``CreatedDate``; the statements their ``first_published_at``; every other row the UTC date
of its ``dd_as_at_date``, the stamp of the file it came from (a statement's: its ``updated_at``).
"""

import gzip
import itertools
import re
import time
from collections import defaultdict
from collections.abc import Callable, Sequence
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Final, Literal, NamedTuple

import duckdb
import polars as pl
from loguru import logger

from dd_scrape._lineage import stamp
from dd_scrape._run import RUN_STAMP, Run
from dd_scrape.orcl.rcl import _pages
from dd_scrape.orcl.rcl._source import INDEX
from duckdata import open_lake, table, tables, transaction

type Table = Literal[
    "annual_returns_downloads",
    "quarter",
    "yearly_report",
    "currentregister",
    "search",
    "search_lobbyists",
    "search_clients",
    "public_profile",
    "public_profile_officers",
    "public_profile_returns",
    "public_profile_clients",
    "client_profile",
    "client_profile_quarters",
    "client_profile_lobbyists",
    "client_profile_withheld",
    "accounts_search",
    "accounts_content",
    "accounts_media",
]

KEYS: Final[dict[Table, tuple[str, ...]]] = {
    "annual_returns_downloads": ("row_no",),
    "quarter": ("filename", "row_no"),
    "yearly_report": ("filename", "row_no"),
    "currentregister": ("row_no",),
    "search": ("listing", "page_no"),
    "search_lobbyists": ("page_no", "row_no"),
    "search_clients": ("page_no", "row_no"),
    "public_profile": ("id",),
    "public_profile_officers": ("id", "page_no", "row_no"),
    "public_profile_returns": ("id", "list_no"),
    "public_profile_clients": ("id", "list_no", "page_no", "row_no"),
    "client_profile": ("id",),
    "client_profile_quarters": ("id", "list_no"),
    "client_profile_lobbyists": ("id", "list_no", "row_no"),
    "client_profile_withheld": ("id",),
    "accounts_search": ("start",),
    "accounts_content": ("base_path",),
    "accounts_media": ("id",),
}
"""Each table's key, unique in a run (checked), in V28's table order: the order ``land`` writes."""
PARTITIONED: Final[frozenset[Table]] = frozenset({"quarter", "yearly_report"})
"""Tables partitioned by ``filename``: the run's files replace their own partitions only."""

DTYPES: Final[dict[str, pl.DataType]] = {
    "id": pl.String(),
    "listing": pl.String(),
    "register": pl.String(),
    "download": pl.String(),
    "href": pl.String(),
    "page_no": pl.Int32(),
    "row_no": pl.Int32(),
    "list_no": pl.Int32(),
    "deactivated": pl.Boolean(),
    "address_lines": pl.List(pl.String()),
    "effective": pl.Date(),
    "as_at": pl.Datetime("us", "UTC"),
}
"""The dtype of every page-table column that is not ``pl.String``, by name; ``as_at`` and
``effective`` are the lineage helpers ``stamp`` reads and the frame then drops."""
COLUMNS: Final[dict[Table, tuple[str, ...]]] = {
    "annual_returns_downloads": ("row_no", "register", "download", "href"),
    "search": ("listing", "page_no", "displaying"),
    "search_lobbyists": ("page_no", "row_no", "name", "deactivated", "id"),
    "search_clients": ("page_no", "row_no", "name", "funded_by", "id"),
    "public_profile": ("id", *_pages.Profile._fields),
    "public_profile_officers": ("id", "page_no", "row_no", "person", "role"),
    "public_profile_returns": ("id", "list_no", "quarter", "statement", "displaying"),
    "public_profile_clients": ("id", "list_no", "page_no", "row_no", "client", "funded_by"),
    "client_profile": ("id", "name", "funded_by", "notes"),
    "client_profile_quarters": ("id", "list_no", "quarter", "displaying"),
    "client_profile_lobbyists": ("id", "list_no", "row_no", "lobbyist"),
    "client_profile_withheld": ("id", "location"),
}
"""The columns of the tables built from rows (the pages), before ``effective`` and ``as_at``."""

_DUE: Final = {
    "January to March": 4,
    "April to June": 7,
    "July to September": 10,
    "October to December": 1,
    "Quarter One": 4,
    "Quarter Two": 7,
    "Quarter Three": 10,
    "Quarter Four": 1,
}
_CSV: Final = re.compile(
    r"(Quarter (?:One|Two|Three|Four) [0-9]{4})|([0-9]{4}) yearly report"
    r"|ORCL-CurrentRegister[0-9]{4}"
)
"""A bulk CSV's cache name: a quarter's returns, a yearly register file or the current register."""
_CONTENT: Final = (
    "analytics_identifier",
    "base_path",
    "content_id",
    "description",
    "details",
    "document_type",
    "first_published_at",
    "links",
    "locale",
    "phase",
    "public_updated_at",
    "publishing_app",
    "publishing_request_id",
    "publishing_scheduled_at",
    "rendering_app",
    "scheduled_publishing_delay_seconds",
    "schema_name",
    "title",
    "updated_at",
    "withdrawn_notice",
)
"""A GOV.UK content item's keys, in the order sent: ``accounts_content``'s columns."""
_TYPED: Final = {
    "details": "JSON",
    "links": "JSON",
    "withdrawn_notice": "JSON",
    "scheduled_publishing_delay_seconds": "BIGINT",
}
"""The DuckDB type of each ``_CONTENT`` key that is not ``VARCHAR``, as V28 declares it."""
_LISTING: Final = (
    'results: \'STRUCT(link VARCHAR, title VARCHAR, "index" VARCHAR, es_score DOUBLE, '
    "_id VARCHAR, elasticsearch_type VARCHAR, document_type VARCHAR)[]', total: 'BIGINT', "
    "start: 'BIGINT', aggregates: 'JSON', suggested_queries: 'JSON', "
    "suggested_autocomplete: 'JSON', es_cluster: 'VARCHAR'"
)
"""GOV.UK's search response as ``read_json`` columns, in the order sent: ``accounts_search``."""
_RESULT: Final = (
    "link",
    "title",
    "index",
    "es_score",
    "_id",
    "elasticsearch_type",
    "document_type",
)


def due(quarter: str) -> date:
    """The first day of the month after ``quarter``: when its returns are due and published.

    ``quarter`` is a profile's ``July to September 2026`` or a CSV's ``Quarter Three 2026``.
    """
    match re.fullmatch(rf"({'|'.join(_DUE)}) ([0-9]{{4}})", quarter):
        case re.Match() as m:
            return date(int(m[2]) + (_DUE[m[1]] == 1), _DUE[m[1]], 1)
        case None:
            raise ValueError(f"{quarter!r} is not a quarter")


class Held(NamedTuple):
    """A cache file: its name without the stamp, and the stamp, its ``dd_as_at_date``."""

    path: Path
    name: str
    as_at: datetime


def held(directory: Path) -> dict[str, Held]:
    """Every ``<name>_<stamp>.gz`` in ``directory``, by name; two files of one name is an error."""
    found: dict[str, Held] = {}
    for path in sorted(directory.glob("*.gz")):
        name, _, stamped = path.name.removesuffix(".gz").rpartition("_")
        if name in found:
            raise ValueError(f"{directory}: {name} is held twice")
        found[name] = Held(path, name, datetime.strptime(stamped, RUN_STAMP).replace(tzinfo=UTC))
    return found


def chained(what: str, shown: Sequence[str | None]) -> None:
    """Check that a list's page counters run from row 1 to their total, page after page.

    A list read whole shows ``Displaying 1-20 of 33.`` then ``21-33 of 33.``; a list with no row
    shows ``No records to display`` on one page, and a nil return no counter on one page.
    """
    match shown:
        case [None] | ["No records to display"]:
            return
        case _:
            pass
    spans: list[tuple[int, int, int]] = []
    for s in shown:
        match _pages.COUNTER.fullmatch(s or ""):
            case re.Match() as m if m[1] is not None:
                spans.append((int(m[1]), int(m[2]), int(m[3])))
            case _:
                raise ValueError(f"{what}: counters {list(shown)}")
    if (
        spans[0][0] != 1
        or spans[-1][1] != spans[-1][2]
        or any(b[0] != a[1] + 1 or b[2] != a[2] for a, b in itertools.pairwise(spans))
    ):
        raise ValueError(f"{what}: pages {spans} do not chain from 1 to their total")


def rows_frame(name: Table, rows: Sequence[tuple[object, ...]]) -> pl.DataFrame:
    """``rows`` (each ``COLUMNS[name]`` then ``effective`` and ``as_at``) as a typed frame."""
    columns: tuple[str, ...] = (*COLUMNS[name], "effective", "as_at")
    return pl.DataFrame(
        rows, schema=[(c, DTYPES.get(c, pl.String())) for c in columns], orient="row"
    )


def csvs(into: Path) -> dict[Table, pl.DataFrame]:
    """The bulk CSVs at the top of the run: ``quarter``, ``yearly_report`` and ``currentregister``.

    Every cell text as written (polars, strict UTF-8, ``"`` quoting). The header must be the file
    kind's exactly; the current register's leading empty line and indented header are checked
    and skipped. A row with more fields than its header is an error, a short one nulls that the
    ``not null`` columns refuse.
    """
    parts: dict[Table, list[pl.DataFrame]] = defaultdict(list)
    for name, (path, _, as_at) in held(into).items():
        if name == INDEX:
            continue
        kind: Table
        header: tuple[str, ...]
        body: list[bytes]
        effective: pl.Expr
        match _CSV.fullmatch(name), gzip.decompress(path.read_bytes()).split(b"\n", 2):
            case re.Match() as m, [b"Consultancy Name,Client name", first, *rest] if m[1]:
                kind, header, body = "quarter", ("consultancy_name", "client_name"), [first, *rest]
                effective = pl.lit(due(m[1]), pl.Date)
            case re.Match() as m, [b"Name,Type,CreatedDate", first, *rest] if m[2]:
                kind, header, body = (
                    "yearly_report",
                    ("name", "type", "created_date"),
                    [first, *rest],
                )
                effective = (
                    pl.col("created_date")
                    .str.to_datetime("%Y-%m-%d %H:%M:%S", strict=True)
                    .max()
                    .dt.truncate("1mo")
                    .dt.date()
                )
            case re.Match(), [b"", b"    Name,Type,CreatedDate", *rest]:
                kind, header, body = "currentregister", ("name", "type", "created_date"), rest
                effective = pl.lit(as_at.date(), pl.Date)
            case found, lines:
                raise ValueError(
                    f"{path.name}: {'named' if found else 'unnamed'}, opens {lines[:2]!r}"
                )
        parts[kind].append(
            pl.read_csv(
                b"\n".join(body), has_header=False, new_columns=list(header), infer_schema=False
            ).select(
                pl.lit(name).alias("filename"),
                pl.int_range(1, pl.len() + 1, dtype=pl.Int32).alias("row_no"),
                *header,
                effective.alias("effective"),
                pl.lit(as_at, DTYPES["as_at"]).alias("as_at"),
            )
        )
    if len(parts["currentregister"]) != 1 or not parts["quarter"]:
        raise ValueError(
            f"{into}: {len(parts['currentregister'])} current registers, "
            f"{len(parts['quarter'])} quarter files"
        )
    return {kind: pl.concat(frames) for kind, frames in parts.items()}


def downloads(into: Path) -> pl.DataFrame:
    """``annual_returns_downloads``: every link of the index page's ``details`` blocks."""
    page: Held = held(into)[INDEX]
    rows: list[tuple[int, str, str, str, date, datetime]] = []
    for block in [
        e
        for e in _pages.parse(gzip.decompress(page.path.read_bytes())).walk()
        if e.tag == "details"
    ]:
        register: str = _pages.one(block.kids("summary"), "index headings").words()
        for a in [e for e in block.walk() if e.tag == "a"]:
            rows.append(
                (
                    len(rows) + 1,
                    register,
                    a.words(),
                    _pages.need(a.attrs.get("href") or None, "an index link"),
                    page.as_at.date(),
                    page.as_at,
                )
            )
    if not rows:
        raise ValueError(f"{page.path.name}: no links")
    return rows_frame("annual_returns_downloads", rows)


type Take = Callable[[str, str], tuple[bytes, Held]]
"""Reads one cache file of the run by directory and name, marking it read: ``register``'s."""
type Page[T] = tuple[int, str | None, list[T], Held]
"""One page of a paged list: its number from 1, its counter, its rows and the file it came from."""


def lobbyist(
    i: str, take: Take, later: list[str], quarters: set[str]
) -> dict[Table, list[tuple[object, ...]]]:
    """The rows of lobbyist ``i``: its profile, officers, current list and each earlier list.

    ``later`` names the later pages of its officers and current list in ``postbacks/``. Each
    earlier list's quarter is the label of its link on ``quarters/<i>_000``, the page its
    postbacks were sent from; each list's pages must chain from its first row to its total.
    """
    rows: dict[Table, list[tuple[object, ...]]] = defaultdict(list)
    body, page = take("lobbyists", i)
    profile: _pages.LobbyistPage = _pages.lobbyist(body)
    rows["public_profile"].append((i, *profile.profile, page.as_at.date(), page.as_at))
    officers: list[Page[_pages.Officer]] = [
        (1, profile.profile.officers_displaying, profile.officers, page)
    ]
    lists: list[tuple[int, str, list[Page[_pages.Client]]]] = []
    if profile.current is not None:
        quarter, first = profile.current
        rows["public_profile_returns"].append(
            (i, 0, quarter, first.statement, first.displaying, due(quarter), page.as_at)
        )
        lists.append((0, quarter, [(1, first.displaying, first.clients, page)]))
    for name in later:
        body, held_as = take("postbacks", name)
        answer: _pages.Postback = _pages.postback(body)
        n: int = int(name.rsplit("_", 1)[1])
        if answer.table == "officers":
            officers.append((n, answer.displaying, answer.officers, held_as))
        elif lists and lists[0][0] == 0:
            lists[0][2].append((n, answer.displaying, answer.clients, held_as))
        else:
            raise ValueError(f"postbacks/{name}: a current list page, and {i} has no current list")
    body, again = take("quarters", f"{i}_000")
    for n, quarter in enumerate(_pages.lobbyist(body).earlier, 1):
        pages: list[Page[_pages.Client]] = []
        while (name := f"{i}_{n:03}_{len(pages) + 1:03}") in quarters:
            body, held_as = take("quarters", name)
            answered: _pages.ClientList = _pages.earlier_list(body, n - 1)
            pages.append((len(pages) + 1, answered.displaying, answered.clients, held_as))
            if len(pages) == 1:
                rows["public_profile_returns"].append(
                    (
                        i,
                        n,
                        quarter,
                        answered.statement,
                        answered.displaying,
                        due(quarter),
                        held_as.as_at,
                    )
                )
        if not pages:
            raise ValueError(f"quarters/: no {i}_{n:03}_001, {quarter} on {again.path.name}")
        lists.append((n, quarter, pages))
    if [o[0] for o in officers] != list(range(1, len(officers) + 1)):
        raise ValueError(f"{i}: officer pages {[o[0] for o in officers]}")
    if profile.profile.officers_displaying is not None or len(officers) > 1:
        chained(f"{i} officers", [o[1] for o in officers])
    for p, _, drawn, held_as in officers:
        for o in drawn:
            rows["public_profile_officers"].append((i, p, *o, held_as.as_at.date(), held_as.as_at))
    for n, quarter, pages in lists:
        if [q[0] for q in pages] != list(range(1, len(pages) + 1)):
            raise ValueError(f"{i} list {n}: pages {[q[0] for q in pages]}")
        chained(f"{i} list {n} ({quarter})", [q[1] for q in pages])
        for p, _, drawn_clients, held_as in pages:
            for c in drawn_clients:
                rows["public_profile_clients"].append((i, n, p, *c, due(quarter), held_as.as_at))
    return rows


def register(into: Path) -> dict[Table, pl.DataFrame]:
    """The search, every lobbyist profile with its later pages and earlier lists, every client.

    The search listings give the ids; every id must have its files, every paged list must chain,
    and every file under the register's directories must be read, or it is a ``ValueError``.
    """
    files: dict[str, dict[str, Held]] = {
        d: held(into / d)
        for d in ("search", "lobbyists", "postbacks", "quarters", "clients", "withheld")
    }
    read: set[Path] = set()

    def take(directory: str, name: str) -> tuple[bytes, Held]:
        if (found := files[directory].get(name)) is None:
            raise ValueError(f"{into / directory}: no {name}_*.gz")
        read.add(found.path)
        return gzip.decompress(found.path.read_bytes()), found

    rows: dict[Table, list[tuple[object, ...]]] = defaultdict(list)
    ids: dict[Literal["lobbyists", "clients"], list[str]] = {}
    listings: dict[Literal["lobbyists", "clients"], Table] = {
        "lobbyists": "search_lobbyists",
        "clients": "search_clients",
    }
    for listing, into_table in listings.items():
        shown: list[str] = []
        for n in range(1, sum(1 for k in files["search"] if k.startswith(f"{listing}_")) + 1):
            body, page = take("search", f"{listing}_{n:03}")
            counted, drawn = _pages.search(body, listing)
            shown.append(counted)
            rows["search"].append((listing, n, counted, page.as_at.date(), page.as_at))
            for r in drawn:
                flag: object = r.deactivated if listing == "lobbyists" else r.funded_by
                rows[into_table].append(
                    (n, r.row_no, r.name, flag, r.id, page.as_at.date(), page.as_at)
                )
        chained(f"search {listing}", shown)
        ids[listing] = [str(r[4]) for r in rows[into_table]]
        if len(set(ids[listing])) != len(ids[listing]):
            raise ValueError(f"search {listing}: an id is listed twice")
    later: dict[str, list[str]] = defaultdict(list)
    for name in sorted(files["postbacks"]):
        later[name.split("_", 1)[0]].append(name)
    for i in ids["lobbyists"]:
        for name, found in lobbyist(i, take, later[i], set(files["quarters"])).items():
            rows[name].extend(found)
    for i in ids["clients"]:
        if i in files["withheld"]:
            body, page = take("withheld", i)
            rows["client_profile_withheld"].append(
                (i, body.decode(), page.as_at.date(), page.as_at)
            )
            continue
        body, page = take("clients", i)
        client: _pages.ClientPage = _pages.client(body)
        rows["client_profile"].append(
            (i, client.name, client.funded_by, client.notes, page.as_at.date(), page.as_at)
        )
        for n, q in enumerate(client.quarters):
            chained(f"client {i} {q.quarter}", [q.displaying])
            rows["client_profile_quarters"].append(
                (i, n, q.quarter, q.displaying, due(q.quarter), page.as_at)
            )
            for r, name in enumerate(q.lobbyists, 1):
                rows["client_profile_lobbyists"].append((i, n, r, name, due(q.quarter), page.as_at))
    if left := sorted(
        f.path.name for d in files.values() for f in d.values() if f.path not in read
    ):
        raise ValueError(f"{into}: {len(left)} files no list reaches, e.g. {left[:3]}")
    return {
        name: rows_frame(name, rows[name]) for name in COLUMNS if name != "annual_returns_downloads"
    }


def accounts(into: Path) -> dict[Table, pl.DataFrame]:
    """GOV.UK's search listing, each statement's content item and its PDFs (``accounts/``).

    The JSON is read by DuckDB with every column typed as V28 declares it, so a nested value
    keeps its text as sent; a file whose keys are not ``_CONTENT`` (or the listing's) in that order
    is a ``ValueError``. A PDF's effective date is its statement's, through ``asset_manager_id``.
    """
    files: dict[str, Held] = held(into / "accounts")
    search: Held = files.pop("search")
    pdfs: dict[str, Held] = {
        k: f for k, f in files.items() if gzip.decompress(f.path.read_bytes())[:5] == b"%PDF-"
    }
    items: list[str] = [str(f.path) for k, f in files.items() if k not in pdfs]
    with duckdb.connect(config={"TimeZone": "UTC"}) as con:
        keys: set[tuple[str, ...]] = {
            tuple(str(k) for k in found)
            for (found,) in con.execute(
                "select json_keys(json) from read_json_objects(?, format = 'auto') union all "
                "select json_keys(r) from (select unnest(json_extract(json, '$.results[*]')) as r "
                "from read_json_objects(?, format = 'auto'))",
                [items, str(search.path)],
            ).fetchall()
            if isinstance(found, list)
        }
        if keys != {_CONTENT, _RESULT}:
            raise ValueError(f"{into / 'accounts'}: keys {sorted(keys)}")
        typed: str = ", ".join(f"{k}: '{_TYPED.get(k, 'VARCHAR')}'" for k in _CONTENT)
        con.execute(
            "create table content as select *, (first_published_at::timestamptz at time zone "  # noqa: S608
            "'UTC')::date as effective, updated_at::timestamptz as as_at "
            f"from read_json(?, columns = {{{typed}}}, format = 'auto')",
            [items],
        )
        content: pl.DataFrame = pl.DataFrame(con.sql("from content"))
        dated: pl.DataFrame = pl.DataFrame(
            con.sql(
                "select unnest(json_extract_string(details, "
                "'$.attachments[*].assets[*].asset_manager_id')) as id, effective from content"
            )
        )
        listing: pl.DataFrame = pl.DataFrame(
            con.sql(
                "select *, ?::date as effective, ?::timestamptz as as_at "  # noqa: S608
                f"from read_json(?, columns = {{{_LISTING}}}, format = 'auto')",
                params=[search.as_at.date(), search.as_at, str(search.path)],
            )
        )
    media: pl.DataFrame = pl.DataFrame(
        [(k, gzip.decompress(f.path.read_bytes()), f.as_at) for k, f in pdfs.items()],
        schema=[("id", pl.String()), ("content", pl.Binary()), ("as_at", DTYPES["as_at"])],
        orient="row",
    )
    joined: pl.DataFrame = media.join(dated.unique(), on="id", how="inner", validate="1:1")
    if joined.height != len(pdfs) or content.height != len(items) or not items:
        raise ValueError(
            f"{into / 'accounts'}: {len(items)} statements; {joined.height} of {len(pdfs)} PDFs "
            "are attached to one"
        )
    return {
        "accounts_search": listing.with_columns(pl.col("as_at").dt.convert_time_zone("UTC")),
        "accounts_content": content.with_columns(pl.col("as_at").dt.convert_time_zone("UTC")),
        "accounts_media": joined.select("id", "content", "effective", "as_at"),
    }


def frames(into: Path) -> dict[Table, pl.DataFrame]:
    """Every table of the run directory ``into``, checked, in ``KEYS`` order."""
    started: float = time.perf_counter()
    built: dict[Table, pl.DataFrame] = {
        "annual_returns_downloads": downloads(into),
        **csvs(into),
        **register(into),
        **accounts(into),
    }
    for name, keys in KEYS.items():
        if (repeated := built[name].select(pl.struct(keys).is_duplicated().sum()).item()) != 0:
            raise ValueError(f"{name}: {repeated} rows share their key {keys}")
    logger.info(f"read {into} in {time.perf_counter() - started:.0f} s")
    return {name: built[name] for name in KEYS}


def land(run: Run) -> dict[Table, int]:
    """Replace ``lake.raw.orcl.rcl`` with ``run``'s cache in one transaction; rows per table.

    Nothing is written unless every table reads (``frames``). Each frame is stamped (``stamp``:
    ``effective`` and ``as_at`` become ``dd_effective_date`` and ``dd_as_at_date``, the run's
    start ``dd_sourced_at``) and inserted by name after the rows it replaces are deleted; a lake
    that writes another number of rows than the frame holds rolls everything back.
    """
    built: dict[Table, pl.DataFrame] = frames(run.dir("orcl.rcl"))
    with open_lake("write") as con, transaction(con):
        for name, frame in built.items():
            target: str = table("raw", "orcl.rcl", name)
            con.register(
                f"rcl_{name}",
                stamp(
                    frame.lazy(),
                    effective_date=pl.col("effective"),
                    as_at=pl.col("as_at"),
                    sourced_at=run.sourced_at,
                )
                .drop("effective", "as_at")
                .collect_batches(lazy=True),
            )
            if name in PARTITIONED:
                con.execute(
                    f"delete from {target} where list_contains(?, filename)",  # noqa: S608
                    [frame.get_column("filename").unique().to_list()],
                )
            else:
                con.execute(f"delete from {target}")  # noqa: S608
            wrote: list[tuple[object, ...]] = con.execute(
                f"insert into {target} by name from rcl_{name}"
            ).fetchall()
            con.unregister(f"rcl_{name}")
            if wrote != [(frame.height,)]:
                raise ValueError(f"{name}: the lake wrote {wrote}, the run holds {frame.height}")
    return {name: frame.height for name, frame in built.items()}


def migrated() -> None:
    """Raise a ``ValueError`` unless the lake holds every table ``land`` writes (V28).

    Checked before a crawl of hours, which could not land otherwise.
    """
    with open_lake("read") as con:
        if missing := set(KEYS) - set(tables(con, "raw", "orcl.rcl")):
            raise ValueError(f"lake.raw.orcl.rcl lacks {sorted(missing)}: run `just migrate`")
