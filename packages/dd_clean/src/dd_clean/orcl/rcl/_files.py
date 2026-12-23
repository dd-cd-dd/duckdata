"""``lake.data.orcl.rcl.quarterly_file_clients`` and ``bulk_files``: the register's CSV files.

``quarterly_file_clients`` is what the quarterly files say, one row per client name of a firm in a
file: the one place that still shows the firms whose profiles have gone. A file names a firm as it
was called that day, so each row has the entry it belongs to now and how that was found
(``read_shared``), and what the firm's own returns show of the client (``return_shows``).
``bulk_files`` is the index of files, one row per link, held in the lake or not, with how full each
is; ``partial_file`` marks the clients of a file that has under half the firms it should.

The columns: ``incubator/V32__data_orcl_rcl.sql``.
"""

from collections.abc import Mapping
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
    REGISTRANT_MATCHES,
    SETTLED_NAMES,
    Shared,
    column_checks,
    fold,
    return_shows,
    write_built,
)
from duckdata import AS_AT_DATE, EFFECTIVE_DATE, SOURCED_AT, table


class QuarterlyFileClients(TypedDict, closed=True):
    """The columns of ``lake.data.orcl.rcl.quarterly_file_clients``."""

    quarter_start: nw.Date
    year: nw.Int16
    quarter: nw.Int8
    name_in_file: nw.String
    registrant_id: nw.String
    registrant_match: nw.String
    client_name: nw.String
    client_name_as_listed: nw.String
    client_id: nw.String
    return_shows: nw.String
    partial_file: nw.Boolean
    times_listed: nw.Int32
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class BulkFiles(TypedDict, closed=True):
    """The columns of ``lake.data.orcl.rcl.bulk_files``."""

    file_name: nw.String
    register_year: nw.Int16
    quarter_start: nw.Date
    contents: nw.String
    url: nw.String
    file_version_id: nw.String
    rows_held: nw.Int64
    registrants_in_file: nw.Int64
    registrants_with_clients: nw.Int64
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


type QuarterlyFileClientsRows = Annotated[pl.DataFrame, QuarterlyFileClients]
type BulkFilesRows = Annotated[pl.DataFrame, BulkFiles]

QUARTERLY_FILE_CLIENTS: Final = Table[QuarterlyFileClients, LakeFrame, QuarterlyFileClientsRows](
    table("data", "orcl.rcl", "quarterly_file_clients"),
    {
        "quarter_start": nw.Date(),
        "year": nw.Int16(),
        "quarter": nw.Int8(),
        "name_in_file": nw.String(),
        "registrant_id": nw.String(),
        "registrant_match": nw.String(),
        "client_name": nw.String(),
        "client_name_as_listed": nw.String(),
        "client_id": nw.String(),
        "return_shows": nw.String(),
        "partial_file": nw.Boolean(),
        "times_listed": nw.Int32(),
        **LINEAGE_COLUMNS,
    },
    ("quarter_start", "name_in_file", "client_name"),
)
QUARTERLY_FILE_CLIENTS_NULLABLE: Final[frozenset[str]] = frozenset({"client_id"})
"""The column where null is an answer: no client record, or no single one, bears the name."""

BULK_FILES: Final = Table[BulkFiles, LakeFrame, BulkFilesRows](
    table("data", "orcl.rcl", "bulk_files"),
    {
        "file_name": nw.String(),
        "register_year": nw.Int16(),
        "quarter_start": nw.Date(),
        "contents": nw.String(),
        "url": nw.String(),
        "file_version_id": nw.String(),
        "rows_held": nw.Int64(),
        "registrants_in_file": nw.Int64(),
        "registrants_with_clients": nw.Int64(),
        **LINEAGE_COLUMNS,
    },
    ("file_name",),
)
BULK_FILES_NULLABLE: Final[frozenset[str]] = frozenset(
    {"quarter_start", "file_version_id", "registrants_in_file", "registrants_with_clients"}
)
"""The columns where null is an answer: ``quarter_start`` and ``registrants_with_clients`` of a
whole-year file, ``file_version_id`` of a link without one (2015 to 2022), ``registrants_in_file``
of a file the lake does not hold."""

_QUARTERS: Final[Mapping[str, int]] = {
    "Quarter One": 1,
    "Quarter Two": 2,
    "Quarter Three": 3,
    "Quarter Four": 4,
}
"""The quarters as the index's links and the files' names word them."""


def _firms_with_clients(shared: Shared) -> pl.LazyFrame:
    """How many profiles name clients, by ``quarter_start``; no row where none does."""
    return (
        shared.quarter_outcomes.lazy()
        .filter(pl.col("outcome") == "clients")
        .group_by("quarter_start")
        .agg(registrants_with_clients=pl.len().cast(pl.Int64))
    )


def build_quarterly_file_clients(con: duckdb.DuckDBPyConnection, shared: Shared) -> pl.LazyFrame:
    """One row per client name of a firm in a quarterly file, by ``QUARTERLY_FILE_CLIENTS.key``.

    Lines of one file and firm whose clients fold to one name are one row: ``times_listed`` counts
    them, ``client_name_as_listed`` is the first line's text, ``client_id`` the first any of them
    has, and the lineage the latest of theirs. ``partial_file``: the file names fewer than half as
    many firms as have a return with clients for the quarter; a quarter with no return at all (2023
    Q2) is measured against the last one before it that has some.
    """
    partial: pl.LazyFrame = (
        shared.file_firms.lazy()
        .group_by("filename", "quarter_start")
        .agg(firms=pl.len())
        .sort("quarter_start")
        .join_asof(_firms_with_clients(shared).sort("quarter_start"), on="quarter_start")
        .select("filename", partial_file=pl.col("firms") * 2 < pl.col("registrants_with_clients"))
    )
    merged: pl.LazyFrame = (
        read_raw(con, RAW["quarter"], shared.version)
        .lazy()
        .rename({"consultancy_name": "name_in_file", "client_name": "client_name_as_listed"})
        .join(shared.file_firms.lazy(), on=["filename", "name_in_file"])
        .join(partial, on="filename")
        .join(shared.client_spellings.lazy(), on="client_name_as_listed")
        .sort("row_no")  # a group keeps its rows in this order: first is the file's first
        .group_by(QUARTERLY_FILE_CLIENTS.key)
        .agg(
            pl.col(
                "registrant_id",
                "registrant_match",
                "client_name_as_listed",
                "partial_file",
                EFFECTIVE_DATE,
            ).first(),
            pl.col("client_id").drop_nulls().first(),
            pl.col(AS_AT_DATE, SOURCED_AT).max(),
            times_listed=pl.len().cast(pl.Int32),
        )
        .with_columns(**QUARTER_PARTS)
    )
    return (
        return_shows(merged, shared)
        .select(list(QUARTERLY_FILE_CLIENTS.schema))
        .sort(QUARTERLY_FILE_CLIENTS.key)
    )


def build_bulk_files(con: duckdb.DuckDBPyConnection, shared: Shared) -> pl.LazyFrame:
    """One row per link of the index page, sorted by ``BULK_FILES.key``.

    A link's words and the year heading it make ``file_name``, the ``filename`` its rows have in
    ``raw.orcl.rcl.quarter`` or ``yearly_report``: ``Quarter One 2023``, ``2023 yearly report``. A
    link in other words passes for a whole-year file here, for ``index links read`` to refuse.
    """
    held: pl.LazyFrame = pl.concat(
        [
            read_raw(con, RAW["quarter"], shared.version)
            .lazy()
            .select("filename", firm="consultancy_name"),
            read_raw(con, RAW["yearly_report"], shared.version)
            .lazy()
            .select("filename", firm="name"),
        ]
    )
    label: pl.Expr = pl.col("label")
    year: pl.Expr = pl.col("register_year")
    return (
        read_raw(con, RAW["annual_returns_downloads"], shared.version)
        .lazy()
        .with_columns(
            register_year=pl.col("register").str.extract("([0-9]{4})").cast(pl.Int16),
            label=pl.col("download").str.extract("^(Quarter [0-9A-Za-z_]+) "),
            url="href",
            file_version_id=pl.col("href").str.extract("[?&]ids=([0-9A-Za-z_]+)"),
        )
        .with_columns(
            file_name=pl.when(label.is_null())
            .then(pl.format("{} yearly report", year))
            .otherwise(pl.format("{} {}", label, year)),
            quarter_start=pl.date(
                year,
                label.replace_strict(_QUARTERS, default=None, return_dtype=pl.Int8) * 3 - 2,
                1,
            ),
            contents=pl.when(label.is_null())
            .then(pl.lit("registrants"))
            .otherwise(pl.lit("clients")),
        )
        .join(
            held.group_by(file_name="filename").agg(
                rows_held=pl.len().cast(pl.Int64),
                registrants_in_file=pl.col("firm").n_unique().cast(pl.Int64),
            ),
            on="file_name",
            how="left",
        )
        .join(_firms_with_clients(shared), on="quarter_start", how="left")
        .with_columns(
            pl.col("rows_held").fill_null(0),
            registrants_with_clients=pl.when(label.is_not_null()).then(
                pl.col("registrants_with_clients").fill_null(0)
            ),
        )
        .select(list(BULK_FILES.schema))
        .sort(BULK_FILES.key)
    )


def quarterly_file_clients_checks(
    con: duckdb.DuckDBPyConnection, built: QuarterlyFileClientsRows, shared: Shared
) -> None:
    """``AssertionError`` naming the first invariant raw or ``built`` breaks, in order.

    First what a person decides, each settled in ``SETTLED_NAMES``: ``a lost firm is no profile
    renamed``, ``a dated link shares a client``, ``one firm per entry and file``, ``one profile per
    file name``. Then the faults: ``registrant_match fits its id``, ``quarter =
    quarterly_file_clients`` (every line of raw is in one row, and each row's text is one of its
    lines'), ``partial_file follows bulk_files``, and ``column_checks``.
    """
    target: str = QUARTERLY_FILE_CLIENTS.name
    lf: pl.LazyFrame = built.lazy()
    match: pl.Expr = pl.col("registrant_match")
    refuse(
        target,
        "a lost firm is no profile renamed",
        "no firm without a profile has its whole client list in a file on the return of a profile "
        "that file lacks (one client is too few to tell in a partial file). It may be that "
        "profile's old name: add (name_in_file, registrant_id) to SETTLED_NAMES, or "
        "(name_in_file, None) if they are two firms.",
        lf.with_columns(clients=pl.len().over("quarter_start", "name_in_file"))
        .filter(match == "none", ~pl.col("name_in_file").is_in(list(SETTLED_NAMES)))
        .select("quarter_start", "name_in_file", "client_name", "clients", "partial_file")
        .join(shared.quarter_clients.lazy(), on=["quarter_start", "client_name"])
        .join(lf, on=["quarter_start", "registrant_id"], how="anti")
        .join(
            shared.entries.lazy().filter(  # of two profiles of one name neither can be meant
                ~pl.col("registrant_id").str.starts_with(NO_PROFILE),
                pl.len().over(
                    "registrant_name", pl.col("registrant_id").str.starts_with(NO_PROFILE)
                )
                == 1,
            ),
            on="registrant_id",
        )
        .group_by("name_in_file", "registrant_id", "registrant_name", "quarter_start")
        .agg(pl.col("clients", "partial_file").first(), on_return=pl.len())
        .filter(
            pl.col("on_return") == pl.col("clients"),
            (pl.col("clients") > 1) | ~pl.col("partial_file"),
        )
        .group_by("name_in_file", "registrant_id", "registrant_name")
        .agg(quarters=pl.col("quarter_start").sort(), clients=pl.col("clients").sum())
        .sort("name_in_file", "registrant_id"),
    )
    refuse(
        target,
        "a dated link shares a client",
        "a name tied to a profile by the day of registration alone has a client in common with "
        "that profile's returns. Add (name_in_file, None) to SETTLED_NAMES if they are two firms, "
        "or (name_in_file, registrant_id) if one.",
        lf.filter(match == "registration_date", pl.col("return_shows") != "no_return")
        .group_by("name_in_file", "registrant_id")
        .agg(
            pl.col("client_name").unique().sort().head(5),
            shared=(pl.col("return_shows") == "this_client").any(),
        )
        .filter(~pl.col("shared"))
        .sort("name_in_file"),
    )
    refuse(
        target,
        "one firm per entry and file",
        "no file has an entry under two names: they are two firms, so settle one of names_in_file "
        "in SETTLED_NAMES.",
        lf.group_by("quarter_start", "registrant_id")
        .agg(
            names_in_file=pl.col("name_in_file").unique().sort(),
            names=fold(pl.col("name_in_file")).n_unique(),
        )
        .filter(pl.col("names") > 1)
        .sort("quarter_start", "registrant_id"),
    )
    refuse(
        target,
        "one profile per file name",
        "of the profiles that have had a file's name, one at most has a return for the quarter. "
        "Say in SETTLED_NAMES which of them the name is.",
        shared.file_firms.lazy()
        .filter(pl.col("profiles_filing") > 1)
        .select("filename", "name_in_file", "quarter_start", name_key=fold(pl.col("name_in_file")))
        .join(shared.entry_names.lazy(), on="name_key")
        .join(shared.quarter_outcomes.lazy(), on=["registrant_id", "quarter_start"])
        .group_by("filename", "name_in_file")
        .agg(registrant_ids=pl.col("registrant_id").unique().sort())
        .sort("filename", "name_in_file"),
    )
    refuse(
        target,
        "registrant_match fits its id",
        f"registrant_match is one of {REGISTRANT_MATCHES}, none exactly where the id starts with "
        f"{NO_PROFILE} and exactly where return_shows is no_profile.",
        lf.filter(
            ~match.is_in(REGISTRANT_MATCHES)
            | ((match == "none") != pl.col("registrant_id").str.starts_with(NO_PROFILE))
            | ((match == "none") != (pl.col("return_shows") == "no_profile"))
        ).select(*QUARTERLY_FILE_CLIENTS.key, "registrant_id", "registrant_match", "return_shows"),
    )
    refuse(
        target,
        "quarter = quarterly_file_clients",
        f"the rows are the lines of {RAW['quarter'].name}, merged by file, firm and folded client: "
        "times_listed counts the lines, client_name_as_listed is the text of one, and the filename "
        "is the quarter's. Find which build step lost, doubled or misdated a line.",
        read_raw(con, RAW["quarter"], shared.version)
        .lazy()
        .group_by(
            "filename",
            EFFECTIVE_DATE,
            name_in_file="consultancy_name",
            client=fold(pl.col("client_name")),
        )
        .agg(lines=pl.len(), listed="client_name")
        .join(
            lf.with_columns(client=pl.col("client_name").str.to_lowercase()),
            on=[EFFECTIVE_DATE, "name_in_file", "client"],
            how="full",
            coalesce=True,
        )
        .filter(
            pl.col("lines").ne_missing(pl.col("times_listed"))
            | ~pl.col("client_name_as_listed").is_in("listed")
            | (
                pl.col("filename")
                != pl.format(
                    "{} {}",
                    pl.col("quarter").replace_strict(
                        {n: name for name, n in _QUARTERS.items()},
                        default=None,
                        return_dtype=pl.String,
                    ),
                    "year",
                )
            )
        )
        .select("filename", "quarter_start", "name_in_file", "client", "lines", "times_listed"),
    )
    refuse(
        target,
        "partial_file follows bulk_files",
        "where profiles name clients for the quarter, partial_file is true exactly if "
        "registrants_in_file of bulk_files is under half its registrants_with_clients.",
        lf.select("quarter_start", "partial_file")
        .unique()
        .join(build_bulk_files(con, shared), on="quarter_start")
        .filter(
            pl.col("registrants_with_clients") > 0,
            pl.col("partial_file")
            != (pl.col("registrants_in_file") < pl.col("registrants_with_clients") / 2),
        )
        .select("file_name", "partial_file", "registrants_in_file", "registrants_with_clients"),
    )
    column_checks(QUARTERLY_FILE_CLIENTS, QUARTERLY_FILE_CLIENTS_NULLABLE, built, shared)


def bulk_files_checks(con: duckdb.DuckDBPyConnection, built: BulkFilesRows, shared: Shared) -> None:
    """``AssertionError`` naming the first invariant raw or ``built`` breaks, in order.

    First what a person decides: ``index links read`` and ``every file held is linked``. Then the
    faults: ``unique_url bulk_files``, ``annual_returns_downloads = bulk_files``, ``effective = the
    day read or published`` and ``column_checks``.
    """
    target: str = BULK_FILES.name
    lf: pl.LazyFrame = built.lazy()
    links: pl.LazyFrame = read_raw(con, RAW["annual_returns_downloads"], shared.version).lazy()
    refuse(
        target,
        "index links read",
        f"every link of the index is a Whole year download or one of {list(_QUARTERS)} and its "
        "months. This one is worded in a new way: teach build_bulk_files its quarter.",
        links.filter(
            ~pl.col("download").str.contains(f"^(Whole year download$|({'|'.join(_QUARTERS)}) )")
        ).select("register", "download", "href"),
    )
    refuse(
        target,
        "every file held is linked",
        "each filename of raw.orcl.rcl.quarter and yearly_report is the file_name of a link, with "
        "all its rows_held. The lake holds a file the index no longer links, or links under "
        "another name: find out which, then keep or drop it in raw.",
        pl.concat(
            [
                read_raw(con, RAW["quarter"], shared.version).lazy().select("filename"),
                read_raw(con, RAW["yearly_report"], shared.version).lazy().select("filename"),
            ]
        )
        .group_by("filename")
        .agg(rows=pl.len())
        .join(lf, left_on="filename", right_on="file_name", how="left")
        .filter(pl.col("rows").ne_missing(pl.col("rows_held")))
        .select("filename", "rows", "rows_held")
        .sort("filename"),
    )
    refuse(
        target,
        "unique_url bulk_files",
        "one row per url: two links of the index lead to one file, so one of them is mislabelled.",
        lf.group_by("url").agg("file_name", rows=pl.len()).filter(pl.col("rows") > 1).sort("url"),
    )
    refuse(
        target,
        "annual_returns_downloads = bulk_files",
        "the rows are the links of the index, each under the year that heads it.",
        links.select(url="href", heading="register")
        .join(lf, on="url", how="full", coalesce=True)
        .filter(
            pl.col("heading").is_null()
            | pl.col("file_name").is_null()
            | ~pl.col("heading").str.contains(pl.col("register_year").cast(pl.String))
        )
        .select("url", "heading", "file_name", "register_year"),
    )
    refuse(
        target,
        "effective = the day read or published",
        f"{EFFECTIVE_DATE} is the UTC day of {AS_AT_DATE}: the index dates no file.",
        lf.filter(pl.col(EFFECTIVE_DATE) != pl.col(AS_AT_DATE).dt.date()).select(
            "file_name", EFFECTIVE_DATE, AS_AT_DATE
        ),
    )
    column_checks(BULK_FILES, BULK_FILES_NULLABLE, built, shared)


def write_quarterly_file_clients(con: duckdb.DuckDBPyConnection) -> int:
    """Build, check and replace every row of ``QUARTERLY_FILE_CLIENTS``; the rows written."""
    return write_built(
        con, QUARTERLY_FILE_CLIENTS, build_quarterly_file_clients, quarterly_file_clients_checks
    )


def write_bulk_files(con: duckdb.DuckDBPyConnection) -> int:
    """Build, check and replace every row of ``BULK_FILES``; the rows written."""
    return write_built(con, BULK_FILES, build_bulk_files, bulk_files_checks)
