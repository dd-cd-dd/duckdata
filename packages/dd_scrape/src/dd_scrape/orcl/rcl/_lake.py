"""One RCL cache run into ``lake.raw.orcl.rcl``: every table read, checked, then written at once.

``frames`` reads a run directory whole into one frame per table of ``incubator/V28``, the lineage
helper columns ``effective`` and ``as_at`` last. ``land`` then replaces the tables in one DuckLake
transaction. The rules for the lineage columns are the sourcing page's
(``docs/sourcing/orcl/RCL_register_of_consultant_lobbyists.md``, Lineage columns).
"""

import gzip
from collections import defaultdict
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Final, Literal

import duckdb
import polars as pl

from dd_flock.staging import transaction
from dd_scrape._lineage import stamp
from dd_scrape._run import RUN_STAMP, RawFile, Run
from dd_scrape.orcl.rcl import _pages
from dd_scrape.orcl.rcl._source import CSV_NAME, FILE_HOST, INDEX
from duckdata import open_lake, table, tables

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

PARTITIONED: Final[frozenset[Table]] = frozenset({"quarter", "yearly_report"})
"""Tables partitioned by ``filename``: the run's files replace their own partitions only."""

DTYPES: Final[dict[str, pl.DataType]] = {
    "page_no": pl.Int32(),
    "row_no": pl.Int32(),
    "list_no": pl.Int32(),
    "deactivated": pl.Boolean(),
    "address_lines": pl.List(pl.String()),
    "effective": pl.Date(),
    "as_at": pl.Datetime("us", "UTC"),
}
"""The dtype of every page-table column that is not ``pl.String``, by name."""
COLUMNS: Final[dict[Table, tuple[str, ...]]] = {
    "annual_returns_downloads": ("row_no", "register", "download", "href"),
    "search": ("listing", "page_no", "displaying"),
    "search_lobbyists": ("page_no", "row_no", "name", "deactivated", "id"),
    "search_clients": ("page_no", "row_no", "name", "funded_by", "id"),
    "public_profile": ("id", *_pages.Profile.__annotations__),
    "public_profile_officers": ("id", "page_no", "row_no", "person", "role"),
    "public_profile_returns": ("id", "list_no", "quarter", "statement", "displaying", "effective"),
    "public_profile_clients": (
        "id",
        "list_no",
        "page_no",
        "row_no",
        "client",
        "funded_by",
        "effective",
    ),
    "client_profile": ("id", "name", "funded_by", "notes"),
    "client_profile_quarters": ("id", "list_no", "quarter", "displaying", "effective"),
    "client_profile_lobbyists": ("id", "list_no", "row_no", "lobbyist", "effective"),
    "client_profile_withheld": ("id", "location"),
}
"""The columns of the tables built from the pages, before ``as_at``. ``effective`` is the date of
``as_at`` where it is not one of them."""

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
_CONTENT: Final = {
    "analytics_identifier": "VARCHAR",
    "base_path": "VARCHAR",
    "content_id": "VARCHAR",
    "description": "VARCHAR",
    "details": "JSON",
    "document_type": "VARCHAR",
    "first_published_at": "VARCHAR",
    "links": "JSON",
    "locale": "VARCHAR",
    "phase": "VARCHAR",
    "public_updated_at": "VARCHAR",
    "publishing_app": "VARCHAR",
    "publishing_request_id": "VARCHAR",
    "publishing_scheduled_at": "VARCHAR",
    "rendering_app": "VARCHAR",
    "scheduled_publishing_delay_seconds": "BIGINT",
    "schema_name": "VARCHAR",
    "title": "VARCHAR",
    "updated_at": "VARCHAR",
    "withdrawn_notice": "JSON",
}
"""A GOV.UK content item's keys in the order sent, typed as V28 declares ``accounts_content``."""
_RESULT: Final = {
    "link": "VARCHAR",
    "title": "VARCHAR",
    "index": "VARCHAR",
    "es_score": "DOUBLE",
    "_id": "VARCHAR",
    "elasticsearch_type": "VARCHAR",
    "document_type": "VARCHAR",
}
_LISTING: Final = {
    "results": f"STRUCT({', '.join(f'"{k}" {v}' for k, v in _RESULT.items())})[]",
    "total": "BIGINT",
    "start": "BIGINT",
    "aggregates": "JSON",
    "suggested_queries": "JSON",
    "suggested_autocomplete": "JSON",
    "es_cluster": "VARCHAR",
}
"""GOV.UK's search response, likewise: ``accounts_search``."""


def due(quarter: str) -> date:
    """The first day of the month after ``quarter``: when its returns are due and published.

    ``quarter`` is a profile's ``July to September 2026`` or a CSV's ``Quarter Three 2026``.
    """
    name, year = quarter.rsplit(" ", 1)
    return date(int(year) + (_DUE[name] == 1), _DUE[name], 1)


def csvs(files: dict[str, RawFile]) -> dict[Table, pl.DataFrame]:
    """The bulk CSVs: ``quarter``, ``yearly_report`` and ``currentregister``, every cell text.

    The header must be the file kind's exactly, the current register's indented.
    """
    parts: dict[Table, list[pl.DataFrame]] = defaultdict(list)
    for name, (path, as_at) in files.items():
        read: pl.DataFrame = pl.read_csv(gzip.decompress(path.read_bytes()), infer_schema=False)
        kind: Table
        match CSV_NAME.fullmatch(name), read.columns:
            case found, ["Consultancy Name", "Client name"] if found and found[1]:
                kind, read.columns = "quarter", ["consultancy_name", "client_name"]
                effective = pl.lit(due(name), pl.Date)
            case found, ["Name", "Type", "CreatedDate"] if found and found[2]:
                kind, read.columns = "yearly_report", ["name", "type", "created_date"]
                created: pl.Expr = pl.col("created_date").str.to_datetime("%Y-%m-%d %H:%M:%S")
                effective = created.max().dt.truncate("1mo").dt.date()
            case found, ["    Name", "Type", "CreatedDate"] if found:
                kind, read.columns = "currentregister", ["name", "type", "created_date"]
                effective = pl.lit(as_at.date(), pl.Date)
            case _, columns:
                raise ValueError(f"{path.name}: header {columns}")
        parts[kind].append(
            read.select(
                pl.lit(name).alias("filename"),
                pl.int_range(1, pl.len() + 1, dtype=pl.Int32).alias("row_no"),
                pl.all(),
                effective.alias("effective"),
                pl.lit(as_at, DTYPES["as_at"]).alias("as_at"),
            )
        )
    return {kind: pl.concat(frames) for kind, frames in parts.items()}


def accounts(files: dict[str, RawFile]) -> dict[Table, pl.DataFrame]:
    """GOV.UK's search listing, each statement's content item and its PDFs.

    The JSON is read by DuckDB, so a nested value keeps its text as sent; DuckDB ignores a key no
    column names, so the keys are compared first. A PDF's effective date is its statement's. The
    session is in UTC, so a ``timestamptz`` reads back as ``Datetime("us", "UTC")``.
    """
    search: RawFile = files["search"]
    bodies: dict[str, bytes] = {k: gzip.decompress(f.path.read_bytes()) for k, f in files.items()}
    pdfs: list[str] = [k for k, body in bodies.items() if body.startswith(b"%PDF-")]
    items: list[str] = [str(f.path) for k, f in files.items() if k not in (*pdfs, "search")]
    with duckdb.connect(config={"TimeZone": "UTC"}) as con:
        if unknown := con.execute(
            "select json_keys(json) as keys from read_json_objects($items) where keys <> $content "
            "union all select json_keys(r) as keys from (select unnest(json_extract(json, "
            "'$.results[*]')) as r from read_json_objects($search)) where keys <> $result",
            {
                "items": items,
                "content": [*_CONTENT],
                "search": str(search.path),
                "result": [*_RESULT],
            },
        ).fetchall():
            raise ValueError(f"accounts/: keys {unknown[0]}")
        con.execute(
            "create table content as select *, (first_published_at::timestamptz at time zone "  # noqa: S608
            "'UTC')::date as effective, updated_at::timestamptz as as_at "
            f"from read_json(?, columns = {_CONTENT})",
            [items],
        )
        content: pl.DataFrame = pl.DataFrame(con.sql("from content"))
        dated: pl.DataFrame = pl.DataFrame(
            con.sql(
                "select distinct unnest(json_extract_string(details, "
                "'$.attachments[*].assets[*].asset_manager_id')) as id, effective from content"
            )
        )
        listing: pl.DataFrame = pl.DataFrame(
            con.sql(
                "select *, ?::date as effective, ?::timestamptz as as_at "  # noqa: S608
                f"from read_json(?, columns = {_LISTING})",
                params=[search.as_at.date(), search.as_at, str(search.path)],
            )
        )
    media: pl.DataFrame = pl.DataFrame(
        [(k, bodies[k], files[k].as_at) for k in pdfs],
        schema=[("id", pl.String()), ("content", pl.Binary()), ("as_at", DTYPES["as_at"])],
        orient="row",
    ).join(dated, on="id", validate="1:1", maintain_order="left")
    if media.height != len(pdfs):
        raise ValueError(f"accounts/: {media.height} of {len(pdfs)} PDFs are a statement's")
    return {
        "accounts_search": listing,
        "accounts_content": content,
        "accounts_media": media.select("id", "content", "effective", "as_at"),
    }


def take(files: dict[str, RawFile], name: str) -> tuple[bytes, datetime]:
    """The body held as ``name`` and its as-at, taken out of ``files``."""
    if name not in files:
        raise ValueError(f"no {name}_*.gz in the run")
    path, as_at = files.pop(name)
    return gzip.decompress(path.read_bytes()), as_at


def lobbyists(ids: list[str], files: dict[str, RawFile]) -> dict[Table, list[tuple[object, ...]]]:
    """The rows of every lobbyist: its profile, officers, current client list and earlier ones.

    An earlier list's quarter is the label of its link on the profile.
    """
    rows: dict[Table, list[tuple[object, ...]]] = defaultdict(list)
    later: dict[str, list[str]] = defaultdict(list)
    for name in files:
        if name.startswith("postbacks/"):
            later[name.removeprefix("postbacks/").split("_")[0]].append(name)
    for i in ids:
        body, as_at = take(files, f"lobbyists/{i}")
        page: _pages.LobbyistPage = _pages.lobbyist(body)
        fields: dict[str, object] = {"id": i, **page.fields, "as_at": as_at}
        rows["public_profile"].append(
            tuple(fields.get(c) for c in (*COLUMNS["public_profile"], "as_at"))
        )
        officers: list[tuple[_pages.OfficerList, datetime]] = [(page.officers, as_at)]
        lists: list[tuple[int, str, list[tuple[_pages.ClientList, datetime]]]] = []
        if page.current is not None:
            lists.append((0, page.current[0], [(page.current[1], as_at)]))
        for name in later[i]:
            body, as_at = take(files, name)
            match _pages.postback(body):
                case _pages.OfficerList() as answer:
                    officers.append((answer, as_at))
                case _pages.ClientList() as answer:
                    lists[0][2].append((answer, as_at))
        for list_no, quarter in enumerate(page.earlier, 1):
            answers: list[tuple[_pages.ClientList, datetime]] = []
            while not answers or f"quarters/{i}_{list_no:03}_{len(answers) + 1:03}" in files:
                body, as_at = take(files, f"quarters/{i}_{list_no:03}_{len(answers) + 1:03}")
                answers.append((_pages.earlier_list(body, list_no - 1), as_at))
            lists.append((list_no, quarter, answers))
        _pages.chained(f"{i} officers", [o.displaying for o, _ in officers])
        for page_no, (listed, as_at) in enumerate(officers, 1):
            for o in listed.officers:
                rows["public_profile_officers"].append((i, page_no, *o, as_at))
        for list_no, quarter, answers in lists:
            _pages.chained(f"{i} {quarter}", [a.displaying for a, _ in answers])
            first, as_at = answers[0]
            rows["public_profile_returns"].append(
                (i, list_no, quarter, first.statement, first.displaying, due(quarter), as_at)
            )
            for page_no, (answer, as_at) in enumerate(answers, 1):
                for c in answer.clients:
                    rows["public_profile_clients"].append(
                        (i, list_no, page_no, *c, due(quarter), as_at)
                    )
    return rows


def frames(into: Path) -> dict[Table, pl.DataFrame]:
    """Every table of the run directory ``into``.

    The search listings give the ids. Every id must have its files, every paged list must chain,
    and every file must be read, or it is a ``ValueError``.
    """
    files: dict[str, RawFile] = {}
    for path in sorted(into.rglob("*.gz")):
        name, _, stamped = str(path.relative_to(into)).removesuffix(".gz").rpartition("_")
        if name in files:
            raise ValueError(f"{into}: {name} is held twice")
        files[name] = RawFile(path, datetime.strptime(stamped, RUN_STAMP).replace(tzinfo=UTC))

    rows: dict[Table, list[tuple[object, ...]]] = defaultdict(list)
    body, as_at = take(files, INDEX)
    links: list[_pages.Download] = _pages.downloads(body)
    for n, link in enumerate(links, 1):
        rows["annual_returns_downloads"].append((n, *link, as_at))
    bulk: dict[str, RawFile] = {k: files.pop(k) for k in [*files] if "/" not in k}
    if len(bulk) != 1 + sum(link.href.startswith(FILE_HOST) for link in links):
        raise ValueError(f"{into}: {len(bulk)} CSVs, not the current register and each one linked")

    ids: dict[_pages.Listing, list[str]] = {"lobbyists": [], "clients": []}
    for listing, found in ids.items():
        shown: list[str] = []
        while (name := f"search/{listing}_{len(shown) + 1:03}") in files:
            body, as_at = take(files, name)
            counted, drawn = _pages.search(body, listing)
            shown.append(counted)
            page_no: int = len(shown)
            rows["search"].append((listing, page_no, counted, as_at))
            for r in drawn:
                found.append(r.id)
                if listing == "lobbyists":
                    rows["search_lobbyists"].append(
                        (page_no, r.row_no, r.name, r.deactivated, r.id, as_at)
                    )
                else:
                    rows["search_clients"].append(
                        (page_no, r.row_no, r.name, r.funded_by, r.id, as_at)
                    )
        _pages.chained(f"search {listing}", shown)

    rows |= lobbyists(ids["lobbyists"], files)
    for i in ids["clients"]:
        if f"withheld/{i}" in files:
            body, as_at = take(files, f"withheld/{i}")
            rows["client_profile_withheld"].append((i, body.decode(), as_at))
            continue
        body, as_at = take(files, f"clients/{i}")
        client: _pages.ClientPage = _pages.client(body)
        rows["client_profile"].append((i, client.name, client.funded_by, client.notes, as_at))
        for list_no, (quarter, drawn_list) in enumerate(client.quarters):
            _pages.chained(f"client {i} {quarter}", [drawn_list.displaying])
            rows["client_profile_quarters"].append(
                (i, list_no, quarter, drawn_list.displaying, due(quarter), as_at)
            )
            for c in drawn_list.clients:
                rows["client_profile_lobbyists"].append(
                    (i, list_no, c.row_no, c.client, due(quarter), as_at)
                )

    built: dict[Table, pl.DataFrame] = csvs(bulk)
    for table_name, columns in COLUMNS.items():
        frame: pl.DataFrame = pl.DataFrame(
            rows[table_name],
            schema=[(c, DTYPES.get(c, pl.String())) for c in (*columns, "as_at")],
            orient="row",
        )
        if "effective" not in columns:
            frame = frame.insert_column(-1, frame.get_column("as_at").dt.date().alias("effective"))
        built[table_name] = frame
    built |= accounts(
        {k.removeprefix("accounts/"): files.pop(k) for k in [*files] if k.startswith("accounts/")}
    )
    if files:
        raise ValueError(f"{into}: {len(files)} files no list reaches, e.g. {[*files][:3]}")
    return built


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
            if wrote != [(frame.height,)]:
                raise ValueError(f"{name}: the lake wrote {wrote}, the run holds {frame.height}")
    return {name: frame.height for name, frame in built.items()}


def migrated() -> None:
    """Raise a ``ValueError`` unless the lake has V28, without which a crawl could not land."""
    with open_lake("read") as con:
        if "accounts_media" not in tables(con, "raw", "orcl.rcl"):
            raise ValueError("lake.raw.orcl.rcl is missing: run `just migrate`")
