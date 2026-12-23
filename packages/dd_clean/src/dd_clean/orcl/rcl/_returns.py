"""``lake.data.orcl.rcl.returns`` and ``return_clients``: what each firm declares each quarter.

A lobbyist's profile draws one list of clients per quarterly return: the clients, the sentence that
there were none (nil), or an empty list. ``returns`` has a row per list, so a firm that said nil is
told from a firm that said nothing, and ``return_clients`` a row per client on it, the lines of one
name merged. A quarter a profile shows twice is two returns, told apart by ``return_no``: the page
does not say which is right.

Both show the returns as amended to the day of the crawl. A return has no date of its own, so
``dd_effective_date`` is the first day after its quarter. The columns: ``incubator/V32``.
"""

from typing import Annotated, Final, TypedDict

import duckdb
import narwhals as nw
import polars as pl

from dd_clean._lake import LINEAGE_COLUMNS, LakeFrame, Table
from dd_clean._polars import refuse
from dd_clean.orcl.rcl._raw import RAW, read_raw
from dd_clean.orcl.rcl._shared import (
    OUTCOMES,
    QUARTER_PARTS,
    Shared,
    column_checks,
    fold,
    write_built,
)
from duckdata import LINEAGE, table

NIL_SENTENCE: Final = (
    "No clients listed. During this quarter, {} made no communications which meet the definition "
    "of consultant lobbying as defined by the Transparency of Lobbying, Non-Party Campaigning and "
    "Trade Union Administration Act."
)
"""The one ``statement`` a profile gives in place of a list, its own name in the braces."""
_PAGE: Final = 20
"""The clients a page of a list draws, so the most its counter says are displayed."""


class Returns(TypedDict, closed=True):
    """The columns of ``lake.data.orcl.rcl.returns``."""

    registrant_id: nw.String
    registrant_name: nw.String
    quarter_start: nw.Date
    year: nw.Int16
    quarter: nw.Int8
    return_no: nw.Int32
    outcome: nw.String
    clients_named: nw.Int32
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class ReturnClients(TypedDict, closed=True):
    """The columns of ``lake.data.orcl.rcl.return_clients``."""

    registrant_id: nw.String
    registrant_name: nw.String
    quarter_start: nw.Date
    year: nw.Int16
    quarter: nw.Int8
    return_no: nw.Int32
    client_name: nw.String
    client_name_as_listed: nw.String
    client_id: nw.String
    funders_shown: nw.Boolean
    funded_by: nw.String
    times_listed: nw.Int32
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


type ReturnsRows = Annotated[pl.DataFrame, Returns]
type ReturnClientsRows = Annotated[pl.DataFrame, ReturnClients]

RETURNS: Final = Table[Returns, LakeFrame, ReturnsRows](
    table("data", "orcl.rcl", "returns"),
    {
        "registrant_id": nw.String(),
        "registrant_name": nw.String(),
        "quarter_start": nw.Date(),
        "year": nw.Int16(),
        "quarter": nw.Int8(),
        "return_no": nw.Int32(),
        "outcome": nw.String(),
        "clients_named": nw.Int32(),
        **LINEAGE_COLUMNS,
    },
    ("registrant_id", "quarter_start", "return_no"),
)
RETURN_CLIENTS: Final = Table[ReturnClients, LakeFrame, ReturnClientsRows](
    table("data", "orcl.rcl", "return_clients"),
    {
        "registrant_id": nw.String(),
        "registrant_name": nw.String(),
        "quarter_start": nw.Date(),
        "year": nw.Int16(),
        "quarter": nw.Int8(),
        "return_no": nw.Int32(),
        "client_name": nw.String(),
        "client_name_as_listed": nw.String(),
        "client_id": nw.String(),
        "funders_shown": nw.Boolean(),
        "funded_by": nw.String(),
        "times_listed": nw.Int32(),
        **LINEAGE_COLUMNS,
    },
    ("registrant_id", "quarter_start", "return_no", "client_name"),
)
RETURNS_NULLABLE: Final[frozenset[str]] = frozenset()
"""No column: every return has a quarter and an outcome."""
RETURN_CLIENTS_NULLABLE: Final[frozenset[str]] = frozenset({"client_id", "funded_by"})
"""The columns where null has a meaning: no client record has the name, or several do and none is
listed exactly so (``client_id``); the return gives no funder's text, which is not to say there was
no funder (``funded_by``: ``funders_shown`` says whether the block was drawn, empty)."""


def build_returns(con: duckdb.DuckDBPyConnection, shared: Shared) -> pl.LazyFrame:
    """One row per return of a profile, sorted by ``RETURNS.key``.

    ``clients_named`` counts the distinct folded names of the list. An ``outcome`` that is none of
    ``OUTCOMES`` is the page's own text, which ``returns_checks`` refuses.
    """
    return (
        read_raw(con, RAW["public_profile_returns"], shared.version)
        .lazy()
        .select("list_no", *LINEAGE, registrant_id="id")
        .join(shared.return_lists.lazy(), on=["registrant_id", "list_no"])
        .join(shared.entries.lazy(), on="registrant_id")
        .join(
            read_raw(con, RAW["public_profile_clients"], shared.version)
            .lazy()
            .group_by("list_no", registrant_id="id")
            .agg(clients_named=fold(pl.col("client")).n_unique().cast(pl.Int32)),
            on=["registrant_id", "list_no"],
            how="left",
        )
        .with_columns(pl.col("clients_named").fill_null(0), **QUARTER_PARTS)
        .select(list(RETURNS.schema))
        .sort(RETURNS.key)
    )


def build_return_clients(con: duckdb.DuckDBPyConnection, shared: Shared) -> pl.LazyFrame:
    """One row per client name of a return, sorted by ``RETURN_CLIENTS.key``.

    The lines of one name on one list merge, in line order: the first text, the first id any of
    them leads to, each distinct funders' text once. Every lineage column is the lines' latest;
    ``dd_effective_date`` is the quarter's, so the same on all of them and on the return.
    """
    line: Final = ("page_no", "row_no")
    return (
        read_raw(con, RAW["public_profile_clients"], shared.version)
        .lazy()
        .select(
            "list_no",
            *line,
            *LINEAGE,
            registrant_id="id",
            client_name_as_listed="client",
            block="funded_by",
            funders=pl.col("funded_by").str.replace_all("\r", "", literal=True),
        )
        .join(shared.return_lists.lazy(), on=["registrant_id", "list_no"])
        .join(shared.client_spellings.lazy(), on="client_name_as_listed")
        .group_by(RETURN_CLIENTS.key)
        .agg(
            pl.col("client_name_as_listed").sort_by(line).first(),
            pl.col("client_id").sort_by(line).drop_nulls().first(),
            pl.col(LINEAGE).max(),
            funders_shown=pl.col("block").is_not_null().any(),
            funders=pl.col("funders")
            .sort_by(line)
            .filter(pl.col("funders").sort_by(line) != "")
            .unique(maintain_order=True)
            .str.join("\n"),
            times_listed=pl.len().cast(pl.Int32),
        )
        .join(shared.entries.lazy(), on="registrant_id")
        .with_columns(funded_by=pl.when(pl.col("funders") != "").then("funders"), **QUARTER_PARTS)
        .select(list(RETURN_CLIENTS.schema))
        .sort(RETURN_CLIENTS.key)
    )


def returns_checks(con: duckdb.DuckDBPyConnection, built: ReturnsRows, shared: Shared) -> None:
    """``AssertionError`` naming the first invariant raw or ``built`` breaks, in order.

    What a person must decide: ``outcome known`` and ``nil sentence known``. Then against raw:
    ``returns = raw``, which writes each quarter's label back from its date; ``returns displaying
    redundant`` and ``list_no redundant``, that the two raw columns no table has say nothing more;
    and ``clients_named = return_clients``. Last, ``column_checks``.
    """
    name, _, key = RETURNS
    lf: pl.LazyFrame = built.lazy()
    raw: pl.LazyFrame = (
        read_raw(con, RAW["public_profile_returns"], shared.version)
        .lazy()
        .select("list_no", "statement", "displaying", *LINEAGE, label="quarter", registrant_id="id")
    )
    refuse(
        name,
        "outcome known",
        f"every list is one of {OUTCOMES}: it draws clients, gives the nil sentence or says there "
        "are no records. This one does neither: read the page and name the outcome "
        "(dd_clean.orcl.rcl._shared.Outcome, and the column's comment).",
        lf.filter(~pl.col("outcome").is_in(OUTCOMES)).select(*key, "registrant_name", "outcome"),
    )
    refuse(
        name,
        "nil sentence known",
        f"every statement is '{NIL_SENTENCE}'. This one has other words: read it, then widen "
        "dd_clean.orcl.rcl._returns.NIL_SENTENCE if it still says nil, or name a new outcome.",
        raw.join(shared.entries.lazy(), on="registrant_id")
        .filter(pl.col("statement") != pl.format(NIL_SENTENCE, "registrant_name"))
        .select("registrant_id", "registrant_name", "label", "statement")
        .sort("registrant_id", "label"),
    )
    start: pl.Expr = pl.col("quarter_start")
    refuse(
        name,
        "returns = raw",
        "each list of lake.raw.orcl.rcl.public_profile_returns is one row, with its quarter and "
        "its lineage, and no row is anything else (over: raw's rows less the table's). Over 0: its "
        "profile is not in public_profile, or its label is no quarter as 'January to March 2026'.",
        pl.concat(
            [
                raw.select("registrant_id", "label", *LINEAGE, over=pl.lit(1)),
                lf.select(
                    "registrant_id",
                    pl.concat_str(
                        start.dt.strftime("%B to "), start.dt.offset_by("2mo").dt.strftime("%B %Y")
                    ).alias("label"),
                    *LINEAGE,
                    over=pl.lit(-1),
                ),
            ]
        )
        .group_by("registrant_id", "label", *LINEAGE)
        .agg(pl.col("over").sum())
        .filter(pl.col("over") != 0)
        .sort("registrant_id", "label"),
    )
    lists: pl.LazyFrame = shared.return_lists.lazy().drop("outcome")
    refuse(
        name,
        "returns displaying redundant",
        "the counter above a list says what outcome and the lines held say (expected): if not, "
        "the crawl missed lines or drew some twice.",
        raw.join(lists, on=["registrant_id", "list_no"])
        .join(lf.select(*key, "outcome"), on=key)
        .join(
            read_raw(con, RAW["public_profile_clients"], shared.version)
            .lazy()
            .group_by("list_no", registrant_id="id")
            .agg(lines=pl.len()),
            on=["registrant_id", "list_no"],
            how="left",
        )
        .with_columns(pl.col("lines").fill_null(0))
        .with_columns(
            expected=pl.when(pl.col("outcome") == "blank")
            .then(pl.lit("No records to display"))
            .when(pl.col("outcome") != "nil")
            .then(
                pl.format(
                    "Displaying 1-{} of {}.", pl.min_horizontal("lines", pl.lit(_PAGE)), "lines"
                )
            )
        )
        .filter(pl.col("displaying").ne_missing(pl.col("expected")))
        .select(*key, "displaying", "expected")
        .sort(key),
    )
    refuse(
        name,
        "list_no redundant",
        "list_no counts a profile's lists from 0, the latest quarter first, so it tells no more "
        "than quarter_start and return_no (expected: the list_no they give). If not, the page has "
        "another order, or the crawl missed a list: read the page.",
        lists.sort("quarter_start", "return_no", descending=[True, False])
        .with_columns(expected=pl.int_range(pl.len()).over("registrant_id"))
        .filter(pl.col("list_no") != pl.col("expected"))
        .select(*key, "list_no", "expected")
        .sort(key),
    )
    refuse(
        name,
        "clients_named = return_clients",
        "clients_named is the number of rows return_clients has for the return, over 0 exactly "
        "where outcome is clients (named: those rows).",
        lf.select(*key, "outcome", "clients_named")
        .join(
            build_return_clients(con, shared).group_by(key).agg(named=pl.len()),
            on=key,
            how="full",
            coalesce=True,
        )
        .with_columns(pl.col("named").fill_null(0))
        .filter(
            pl.col("clients_named").ne_missing(pl.col("named"))
            | ((pl.col("outcome") == "clients") != (pl.col("named") > 0))
        )
        .sort(key),
    )
    column_checks(RETURNS, RETURNS_NULLABLE, built, shared)


def return_clients_checks(
    con: duckdb.DuckDBPyConnection, built: ReturnClientsRows, shared: Shared
) -> None:
    """``AssertionError`` naming the first invariant raw or ``built`` breaks, in order.

    ``public_profile_clients = return_clients`` sets each raw line beside the row it merged into:
    the row counts its lines, spells the client as one of them does, says whether any drew a block
    of funders and has the text of every one. Then ``column_checks``. What a person must decide of
    a return is refused by ``returns_checks``.
    """
    merged: Final = ("registrant_id", "quarter_start", "return_no", "name_key")
    funders: pl.Expr = pl.col("funded_by_raw").str.replace_all("\r", "", literal=True)
    refuse(
        RETURN_CLIENTS.name,
        "public_profile_clients = return_clients",
        "each line of lake.raw.orcl.rcl.public_profile_clients is merged into the row of its "
        "return and folded name, and each row is such lines and nothing else (client, "
        "funded_by_raw: the line's; no client: a row of no line; no times_listed: a line in no "
        "row, its list not in public_profile_returns or its profile not in public_profile).",
        read_raw(con, RAW["public_profile_clients"], shared.version)
        .lazy()
        .select(
            "list_no",
            "client",
            registrant_id="id",
            name_key=fold(pl.col("client")),
            funded_by_raw="funded_by",
        )
        .join(shared.return_lists.lazy(), on=["registrant_id", "list_no"], how="left")
        .join(
            built.lazy().select(
                "registrant_id",
                "quarter_start",
                "return_no",
                "client_name_as_listed",
                "funders_shown",
                "funded_by",
                "times_listed",
                name_key=fold(pl.col("client_name")),
            ),
            on=merged,
            how="full",
            coalesce=True,
        )
        .filter(
            pl.col("client").is_null()
            | pl.col("times_listed").is_null()
            | (pl.len().over(merged) != pl.col("times_listed"))
            | ~(pl.col("client") == pl.col("client_name_as_listed")).any().over(merged)
            | (pl.col("funded_by_raw").is_not_null().any().over(merged) != pl.col("funders_shown"))
            | ((funders != "").any().over(merged) != pl.col("funded_by").is_not_null())
            | ~pl.col("funded_by").fill_null("").str.contains(funders, literal=True)
        )
        .select(
            *merged,
            "list_no",
            "client",
            "client_name_as_listed",
            "times_listed",
            "funders_shown",
            "funded_by_raw",
            "funded_by",
        )
        .sort(merged),
    )
    column_checks(RETURN_CLIENTS, RETURN_CLIENTS_NULLABLE, built, shared)


def write_returns(con: duckdb.DuckDBPyConnection) -> int:
    """Build, check and replace every row of ``RETURNS`` (``write_built``); the rows written."""
    return write_built(con, RETURNS, build_returns, returns_checks)


def write_return_clients(con: duckdb.DuckDBPyConnection) -> int:
    """Build, check and replace all of ``RETURN_CLIENTS`` (``write_built``); the rows written."""
    return write_built(con, RETURN_CLIENTS, build_return_clients, return_clients_checks)
