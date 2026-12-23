"""``lake.data.orcl.rcl.clients`` and ``client_page_registrants``: the register's client records.

``clients`` has a row per record the register's search lists: its id, name and funders today. Its
page gives them, or the listing where the page asks for a login (``page_withheld``).
``client_page_registrants`` has the firms each page names, quarter by quarter: the declarations of
``return_clients`` seen from the client, with ``return_shows`` saying whether the firm's own return
agrees. A page names a firm by its present name on old quarters too, so the name leads to the one
profile that has it now. The columns: ``incubator/V32__data_orcl_rcl.sql``.

The builds and the checks are polars over reads pinned to one lake snapshot (``Shared.version``).
The checks count every raw row again, whatever the joins of the build kept.
"""

from typing import Annotated, Final, TypedDict

import duckdb
import narwhals as nw
import polars as pl

from dd_clean._lake import LINEAGE_COLUMNS, LakeFrame, Table
from dd_clean._polars import refuse
from dd_clean.orcl.rcl._raw import RAW, read_raw
from dd_clean.orcl.rcl._shared import (
    NO_PROFILE,
    QUARTER_PARTS,
    RETURN_SHOWS,
    Shared,
    column_checks,
    fold,
    quarter_start,
    return_shows,
    tidy,
    write_built,
)
from duckdata import AS_AT_DATE, EFFECTIVE_DATE, LINEAGE, SOURCED_AT, table


class Clients(TypedDict, closed=True):
    """The columns of ``lake.data.orcl.rcl.clients``."""

    client_id: nw.String
    client_name: nw.String
    client_name_as_listed: nw.String
    page_withheld: nw.Boolean
    funders_shown: nw.Boolean
    funded_by: nw.String
    notes: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class ClientPageRegistrants(TypedDict, closed=True):
    """The columns of ``lake.data.orcl.rcl.client_page_registrants``."""

    client_id: nw.String
    client_name: nw.String
    quarter_start: nw.Date
    year: nw.Int16
    quarter: nw.Int8
    registrant_id: nw.String
    registrant_name: nw.String
    return_shows: nw.String
    times_listed: nw.Int32
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


type ClientsRows = Annotated[pl.DataFrame, Clients]
type ClientPageRegistrantsRows = Annotated[pl.DataFrame, ClientPageRegistrants]

CLIENTS: Final = Table[Clients, LakeFrame, ClientsRows](
    table("data", "orcl.rcl", "clients"),
    {
        "client_id": nw.String(),
        "client_name": nw.String(),
        "client_name_as_listed": nw.String(),
        "page_withheld": nw.Boolean(),
        "funders_shown": nw.Boolean(),
        "funded_by": nw.String(),
        "notes": nw.String(),
        **LINEAGE_COLUMNS,
    },
    ("client_id",),
)
CLIENTS_NULLABLE: Final[frozenset[str]] = frozenset({"funded_by", "notes"})
"""The columns where null is the page's: no Funded by block, or an empty one (``funders_shown``
tells which); no remark."""

CLIENT_PAGE_REGISTRANTS: Final = Table[ClientPageRegistrants, LakeFrame, ClientPageRegistrantsRows](
    table("data", "orcl.rcl", "client_page_registrants"),
    {
        "client_id": nw.String(),
        "client_name": nw.String(),
        "quarter_start": nw.Date(),
        "year": nw.Int16(),
        "quarter": nw.Int8(),
        "registrant_id": nw.String(),
        "registrant_name": nw.String(),
        "return_shows": nw.String(),
        "times_listed": nw.Int32(),
        **LINEAGE_COLUMNS,
    },
    ("client_id", "quarter_start", "registrant_id"),
)
CLIENT_PAGE_REGISTRANTS_NULLABLE: Final[frozenset[str]] = frozenset()
"""No column is ever null."""


def build_clients(con: duckdb.DuckDBPyConnection, shared: Shared) -> pl.LazyFrame:
    """One row per client record of the search list, sorted by ``CLIENTS.key``.

    Name, funders, notes and lineage are the page's, or the listing's where there is no page.
    ``funded_by`` loses its carriage returns, and an empty block is null; ``funders_shown`` says
    the listing draws a block.
    """
    return (
        read_raw(con, RAW["search_clients"], shared.version)
        .lazy()
        .join(
            read_raw(con, RAW["client_profile"], shared.version)
            .lazy()
            .with_columns(paged=pl.lit(value=True)),
            on="id",
            how="left",
            suffix="_page",
        )
        .join(shared.client_records.lazy(), left_on="id", right_on="client_id")
        .select(
            "client_name",
            "client_name_as_listed",
            "notes",
            *(pl.coalesce(f"{c}_page", c).alias(c) for c in LINEAGE),
            client_id="id",
            page_withheld=pl.col("paged").is_null(),
            funders_shown=pl.col("funded_by").is_not_null(),
            funded_by=pl.coalesce("funded_by_page", "funded_by")
            .str.replace_all("\r", "", literal=True)
            .replace("", None),
        )
        .select(list(CLIENTS.schema))
        .sort(CLIENTS.key)
    )


def clients_checks(con: duckdb.DuckDBPyConnection, built: ClientsRows, shared: Shared) -> None:
    """``AssertionError`` naming the first invariant raw or ``built`` breaks, in order.

    Against raw: ``search_clients = clients``, ``client_profile = clients``, ``listing funders =
    page funders``, ``withheld = clients.page_withheld``. Then ``effective = the day read or
    published`` and ``column_checks``.
    """
    lf: pl.LazyFrame = built.lazy()
    listing: pl.LazyFrame = read_raw(con, RAW["search_clients"], shared.version).lazy()
    page: pl.LazyFrame = read_raw(con, RAW["client_profile"], shared.version).lazy()
    refuse(
        CLIENTS.name,
        "search_clients = clients",
        "every record the search lists is a row and every row such a record, of the listing's "
        "folded name, funders_shown where the listing draws a block. A page renamed since the "
        "listing was read: crawl again.",
        listing.select("id", "name", block=pl.col("funded_by").is_not_null())
        .join(lf, left_on="id", right_on="client_id", how="full")
        .filter(
            pl.col("client_name").str.to_lowercase().ne_missing(fold(pl.col("name")))
            | pl.col("block").ne_missing(pl.col("funders_shown"))
        )
        .select("id", "name", "block", "client_id", "client_name", "funders_shown"),
    )
    refuse(
        CLIENTS.name,
        "client_profile = clients",
        "every client page is a row with the page's name, notes and funders, not withheld. A page "
        "of a record the search does not list: crawl again.",
        page.select(
            "id",
            "name",
            "notes",
            block=pl.col("funded_by").is_not_null(),
            funders=pl.col("funded_by").str.replace_all("\r", "", literal=True).replace("", None),
        )
        .join(lf, left_on="id", right_on="client_id", how="left", suffix="_built")
        .filter(
            pl.col("client_name_as_listed").ne_missing(pl.col("name"))
            | pl.col("notes_built").ne_missing(pl.col("notes"))
            | pl.col("funders_shown").ne_missing(pl.col("block"))
            | pl.col("funded_by").ne_missing(pl.col("funders"))
            | pl.col("page_withheld").ne_missing(pl.lit(value=False))
        )
        .select(
            "id",
            "name",
            "client_name_as_listed",
            "notes",
            "notes_built",
            "block",
            "funders_shown",
            "funders",
            "funded_by",
            "page_withheld",
        ),
    )
    refuse(
        CLIENTS.name,
        "listing funders = page funders",
        "the listing and the page give a record the same funders, whitespace apart. If the two "
        "pages do differ, the record changed while the crawl ran: crawl again.",
        listing.select("id", "name", "funded_by")
        .join(page.select("id", on_page="funded_by"), on="id")
        .filter(tidy(pl.col("funded_by")).ne_missing(tidy(pl.col("on_page")))),
    )
    refuse(
        CLIENTS.name,
        "withheld = clients.page_withheld",
        "the rows without a page are the records whose page asked for a login. A row with neither: "
        "its page was not fetched, crawl again.",
        read_raw(con, RAW["client_profile_withheld"], shared.version)
        .lazy()
        .select("id", "location")
        .join(
            lf.filter("page_withheld").select("client_id", "client_name"),
            left_on="id",
            right_on="client_id",
            how="full",
        )
        .filter(pl.col("id").is_null() | pl.col("client_id").is_null()),
    )
    refuse(
        CLIENTS.name,
        "effective = the day read or published",
        f"{EFFECTIVE_DATE} is the UTC day of {AS_AT_DATE}: a client page states no date.",
        lf.filter(pl.col(EFFECTIVE_DATE).ne_missing(pl.col(AS_AT_DATE).dt.date())).select(
            "client_id", EFFECTIVE_DATE, AS_AT_DATE
        ),
    )
    column_checks(CLIENTS, CLIENTS_NULLABLE, built, shared)


def write_clients(con: duckdb.DuckDBPyConnection) -> int:
    """Build, check and replace every row of ``CLIENTS`` (``write_built``); the rows written."""
    return write_built(con, CLIENTS, build_clients, clients_checks)


def build_client_page_registrants(con: duckdb.DuckDBPyConnection, shared: Shared) -> pl.LazyFrame:
    """One row per client record, quarter and firm its page names, sorted by the key.

    The firm is the profile of exactly the name printed, never an entry without a profile, though
    one can have the same name. Equal lines of a quarter are one row, ``times_listed`` their count.
    """
    return (
        read_raw(con, RAW["client_profile_lobbyists"], shared.version)
        .lazy()
        .join(
            read_raw(con, RAW["client_profile_quarters"], shared.version)
            .lazy()
            .select("id", "list_no", quarter_start=quarter_start(pl.col("quarter"))),
            on=["id", "list_no"],
        )
        .join(
            shared.entries.lazy().filter(~pl.col("registrant_id").str.starts_with(NO_PROFILE)),
            left_on="lobbyist",
            right_on="registrant_name",
        )
        .group_by("quarter_start", "registrant_id", client_id="id", registrant_name="lobbyist")
        .agg(
            pl.col(EFFECTIVE_DATE).first(),
            pl.col(AS_AT_DATE, SOURCED_AT).max(),
            times_listed=pl.len().cast(pl.Int32),
        )
        .join(shared.client_records.lazy().select("client_id", "client_name"), on="client_id")
        .with_columns(**QUARTER_PARTS)
        .pipe(return_shows, shared)
        .select(list(CLIENT_PAGE_REGISTRANTS.schema))
        .sort(CLIENT_PAGE_REGISTRANTS.key)
    )


def client_page_registrants_checks(
    con: duckdb.DuckDBPyConnection, built: ClientPageRegistrantsRows, shared: Shared
) -> None:
    """``AssertionError`` naming the first invariant raw or ``built`` breaks, in order.

    A person decides ``every firm a client page names has a profile``. Then the faults:
    ``return_shows of a client page known``, ``client_profile_lobbyists = client_page_registrants``,
    ``client_profile_quarters redundant``, and ``column_checks``.
    """
    lf: pl.LazyFrame = built.lazy()
    lines: pl.LazyFrame = read_raw(con, RAW["client_profile_lobbyists"], shared.version).lazy()
    lists: pl.LazyFrame = (
        read_raw(con, RAW["client_profile_quarters"], shared.version)
        .lazy()
        .select("id", "list_no", "displaying", quarter_start=quarter_start(pl.col("quarter")))
    )
    refuse(
        CLIENT_PAGE_REGISTRANTS.name,
        "every firm a client page names has a profile",
        "each firm on a client page is the name of a profile now. One that is not was renamed or "
        "removed while the crawl ran: crawl again.",
        lines.join(
            shared.entries.lazy().filter(~pl.col("registrant_id").str.starts_with(NO_PROFILE)),
            left_on="lobbyist",
            right_on="registrant_name",
            how="anti",
        )
        .group_by("lobbyist")
        .agg(client_pages=pl.col("id").n_unique(), a_client_id=pl.col("id").min())
        .sort("lobbyist"),
    )
    known: list[str] = [shows for shows in RETURN_SHOWS if shows != "no_profile"]
    refuse(
        CLIENT_PAGE_REGISTRANTS.name,
        "return_shows of a client page known",
        f"return_shows is one of {known}: every firm here has a profile.",
        lf.filter(~pl.col("return_shows").is_in(known)).select(
            *CLIENT_PAGE_REGISTRANTS.key, "return_shows"
        ),
    )
    refuse(
        CLIENT_PAGE_REGISTRANTS.name,
        "client_profile_lobbyists = client_page_registrants",
        "every line of a client page is counted in times_listed of its client, quarter and firm, "
        "and every row has its lines. A line with no quarter_start is under no quarter in raw; one "
        "of a client the search does not list: crawl again.",
        lines.join(lists, on=["id", "list_no"], how="left")
        .group_by("id", "quarter_start", "lobbyist")
        .agg(lines=pl.len())
        .join(
            lf.select("client_id", "registrant_name", "times_listed", built_start="quarter_start"),
            left_on=["id", "quarter_start", "lobbyist"],
            right_on=["client_id", "built_start", "registrant_name"],
            how="full",
        )
        .filter(pl.col("lines").ne_missing(pl.col("times_listed"))),
    )
    refuse(
        CLIENT_PAGE_REGISTRANTS.name,
        "client_profile_quarters redundant",
        "the counter over a quarter's firms (displaying) ends in the number of lines the rows "
        "count (lines). Fewer lines: the page has more firms than the crawl read, so look at the "
        "page, then the parser. More: two profiles have a firm's name, which one profile per name "
        "of registrants asks a person to settle.",
        lists.join(
            lf.group_by("client_id", "quarter_start").agg(lines=pl.col("times_listed").sum()),
            left_on=["id", "quarter_start"],
            right_on=["client_id", "quarter_start"],
            how="left",
        ).filter(
            ~pl.col("displaying")
            .str.ends_with(pl.format(" of {}.", "lines"))
            .fill_null(value=False)
        ),
    )
    column_checks(CLIENT_PAGE_REGISTRANTS, CLIENT_PAGE_REGISTRANTS_NULLABLE, built, shared)


def write_client_page_registrants(con: duckdb.DuckDBPyConnection) -> int:
    """Build, check and replace ``CLIENT_PAGE_REGISTRANTS`` (``write_built``); the rows written."""
    return write_built(
        con,
        CLIENT_PAGE_REGISTRANTS,
        build_client_page_registrants,
        client_page_registrants_checks,
    )
