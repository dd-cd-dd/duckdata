"""What several tables of ``lake.data.orcl.rcl`` need: names tidied, and found in the register.

The register gives ids on its own pages only. A bulk file names a firm as it was called that day,
a client page as it is called now, and a client is a name everywhere but on its own page. So a
table that joins two publications joins them by name, and must do it as every other table does:
``read_shared`` finds each registrant and each client once, at one lake snapshot, and a build takes
the result (``Shared``) instead of names of its own. Each frame of it is declared as a table is
(``ENTRIES``, ...), though it is in no lake, so pyrefly checks the columns of what is built on it.

Names compare folded: case and whitespace, nothing else, so no Ltd is ever a Limited (``fold``).

``table_checks`` holds the invariants of every table, ``column_checks`` those a column carries into
each that has it. A check only a person can settle raises ``UndecidedError``.
"""

from collections.abc import Mapping
from typing import Annotated, Final, Literal, NamedTuple, TypedDict

import narwhals as nw
import polars as pl

from dd_clean._lake import Columns, LakeFrame, Table
from dd_clean._polars import CheckError, refuse
from dd_clean.orcl.rcl._raw import RAW, Crawl, read_raw, read_register_files
from duckdata import AS_AT_DATE, EFFECTIVE_DATE

type RegistrantMatch = Literal["name", "record", "registration_date", "settled", "none"]
"""How a name in a file led to its entry: ``name``, it is the profile's own; ``record``, another
name on the same register record; ``registration_date``, the record was tied to the profile by the
day it was made; ``settled``, a person tied it (``SETTLED_NAMES``); ``none``, no profile."""
REGISTRANT_MATCHES: Final[tuple[RegistrantMatch, ...]] = (
    "name", "record", "registration_date", "settled", "none",
)  # fmt: skip
type Outcome = Literal["clients", "nil", "blank"]
"""What a return shows: clients, the nil sentence, or neither."""
OUTCOMES: Final[tuple[Outcome, ...]] = ("clients", "nil", "blank")
type ReturnShows = Literal[
    "this_client", "other_clients", "nil", "blank", "no_return", "no_profile"
]
"""What the firm's own returns for a quarter, all together, show of a client some other page or
file gives it (``return_shows``)."""
RETURN_SHOWS: Final[tuple[ReturnShows, ...]] = (
    "this_client", "other_clients", "nil", "blank", "no_return", "no_profile",
)  # fmt: skip

NO_PROFILE: Final = "files:"
"""What the id of an entry with no profile starts with: ``files:<name>``, an id of ours."""
WITHOUT_PROFILE: Final[pl.Expr] = pl.col("registrant_id").str.starts_with(NO_PROFILE)
"""Whether a frame's ``registrant_id`` is of an entry with no profile."""
SETTLED_NAMES: Final[Mapping[str, str | None]] = {
    # Milltown Partners GBR Limited: it prints Taso as its alternative trading name, and its return
    # for 2023 Q3 names the five clients that quarter's file, the only one with Taso, gives Taso
    "Taso Advisory Ltd": "0014J000008kw6XQAQ",
}
"""The names a person has settled: a name exactly as the files have it -> the id of the profile it
belonged to, or ``None`` for a firm that is no profile. A check says when to add one. A name whose
profile has since gone settles nothing."""

QUARTER_PARTS: Final[Mapping[str, pl.Expr]] = {
    "year": pl.col("quarter_start").dt.year().cast(pl.Int16),
    "quarter": pl.col("quarter_start").dt.quarter().cast(pl.Int8),
}
"""The ``year`` and ``quarter`` columns of a frame with ``quarter_start``:
``with_columns(**QUARTER_PARTS)``."""


def tidy(text: pl.Expr) -> pl.Expr:
    """``text`` without U+2060, each run of whitespace (U+00A0 too) one space, none at its ends."""
    return (
        text.str.replace_all("\u2060", "", literal=True)
        .str.replace_all(r"[\t\n\f\r \x{00A0}]+", " ")
        .str.strip_chars(" ")
    )


def fold(text: pl.Expr) -> pl.Expr:
    """``tidy`` in lower case: two names are the same name if this is equal."""
    return tidy(text).str.to_lowercase()


def funders(block: pl.Expr) -> pl.Expr:
    """The text of a page's Funded by block, without its carriage returns; null if there is none."""
    return block.str.replace_all("\r", "", literal=True).replace("", None)


def short_name(key: pl.Expr) -> pl.Expr:
    """A folded name less a closing Limited, Ltd, LLP or plc: a lead to a firm, never proof."""
    return key.str.replace(r",? (limited|ltd|llp|plc)\.?$", "")


def quarter_start(label: pl.Expr) -> pl.Expr:
    """The first day of a quarter from its label on a page, ``October to December 2025``.

    Null for a label that is none, for the table's comparison with raw to name.
    """
    return pl.concat_str(
        pl.lit("1 "), label.str.extract(r"^(\w+) to "), pl.lit(" "), label.str.tail(4)
    ).str.to_date("%d %B %Y", strict=False)


class Entries(TypedDict, closed=True):
    """Every register entry: the ``registrant_id`` and name of each row ``registrants`` has."""

    registrant_id: nw.String
    registrant_name: nw.String
    registered_since: nw.Date


class EntryNames(TypedDict, closed=True):
    """Every name an entry has had, folded, and how that name leads to it."""

    registrant_id: nw.String
    name_key: nw.String
    registrant_match: nw.String


class Records(TypedDict, closed=True):
    """The records behind the register files' lines, each with its entry."""

    record_created_at: nw.Datetime
    last_name: nw.String
    last_type: nw.String
    registrant_id: nw.String
    registrant_match: nw.String


class FileFirms(TypedDict, closed=True):
    """The firm names of each quarterly file, each with its entry."""

    filename: nw.String
    name_in_file: nw.String
    quarter_start: nw.Date
    registrant_id: nw.String
    registrant_match: nw.String
    profiles_filing: nw.Int64


class ReturnLists(TypedDict, closed=True):
    """The client lists of the profiles, each a return, with its quarter and outcome."""

    registrant_id: nw.String
    list_no: nw.Int32
    quarter_start: nw.Date
    return_no: nw.Int32
    outcome: nw.String


class QuarterOutcomes(TypedDict, closed=True):
    """What the returns of an entry for a quarter show, all of them together."""

    registrant_id: nw.String
    quarter_start: nw.Date
    outcome: nw.String


class QuarterClients(TypedDict, closed=True):
    """The client names on the returns of an entry for a quarter."""

    registrant_id: nw.String
    quarter_start: nw.Date
    client_name: nw.String


class ClientSpellings(TypedDict, closed=True):
    """Every text the register has for a client, with its one name and its client record."""

    client_name_as_listed: nw.String
    client_name: nw.String
    client_id: nw.String


class ClientRecords(TypedDict, closed=True):
    """Every client record of the search list, by its name."""

    client_id: nw.String
    client_name: nw.String
    client_name_as_listed: nw.String


type EntriesRows = Annotated[pl.DataFrame, Entries]
type EntryNamesRows = Annotated[pl.DataFrame, EntryNames]
type RecordsRows = Annotated[pl.DataFrame, Records]
type FileFirmsRows = Annotated[pl.DataFrame, FileFirms]
type ReturnListsRows = Annotated[pl.DataFrame, ReturnLists]
type QuarterOutcomesRows = Annotated[pl.DataFrame, QuarterOutcomes]
type QuarterClientsRows = Annotated[pl.DataFrame, QuarterClients]
type ClientSpellingsRows = Annotated[pl.DataFrame, ClientSpellings]
type ClientRecordsRows = Annotated[pl.DataFrame, ClientRecords]

ENTRIES: Final = Table[Entries, LakeFrame, EntriesRows](
    "entries",
    {"registrant_id": nw.String(), "registrant_name": nw.String(), "registered_since": nw.Date()},
    ("registrant_id",),
)
ENTRY_NAMES: Final = Table[EntryNames, LakeFrame, EntryNamesRows](
    "entry_names",
    {"registrant_id": nw.String(), "name_key": nw.String(), "registrant_match": nw.String()},
    ("registrant_id", "name_key", "registrant_match"),
)
RECORDS: Final = Table[Records, LakeFrame, RecordsRows](
    "records",
    {
        "record_created_at": nw.Datetime("us"),
        "last_name": nw.String(),
        "last_type": nw.String(),
        "registrant_id": nw.String(),
        "registrant_match": nw.String(),
    },
    ("record_created_at",),
)
FILE_FIRMS: Final = Table[FileFirms, LakeFrame, FileFirmsRows](
    "file_firms",
    {
        "filename": nw.String(),
        "name_in_file": nw.String(),
        "quarter_start": nw.Date(),
        "registrant_id": nw.String(),
        "registrant_match": nw.String(),
        "profiles_filing": nw.Int64(),
    },
    ("filename", "name_in_file"),
)
RETURN_LISTS: Final = Table[ReturnLists, LakeFrame, ReturnListsRows](
    "return_lists",
    {
        "registrant_id": nw.String(),
        "list_no": nw.Int32(),
        "quarter_start": nw.Date(),
        "return_no": nw.Int32(),
        "outcome": nw.String(),
    },
    ("registrant_id", "list_no"),
)
QUARTER_OUTCOMES: Final = Table[QuarterOutcomes, LakeFrame, QuarterOutcomesRows](
    "quarter_outcomes",
    {"registrant_id": nw.String(), "quarter_start": nw.Date(), "outcome": nw.String()},
    ("registrant_id", "quarter_start"),
)
QUARTER_CLIENTS: Final = Table[QuarterClients, LakeFrame, QuarterClientsRows](
    "quarter_clients",
    {"registrant_id": nw.String(), "quarter_start": nw.Date(), "client_name": nw.String()},
    ("registrant_id", "quarter_start", "client_name"),
)
CLIENT_SPELLINGS: Final = Table[ClientSpellings, LakeFrame, ClientSpellingsRows](
    "client_spellings",
    {
        "client_name_as_listed": nw.String(),
        "client_name": nw.String(),
        "client_id": nw.String(),
    },
    ("client_name_as_listed",),
)
CLIENT_RECORDS: Final = Table[ClientRecords, LakeFrame, ClientRecordsRows](
    "client_records",
    {
        "client_id": nw.String(),
        "client_name": nw.String(),
        "client_name_as_listed": nw.String(),
    },
    ("client_id",),
)


class Shared(NamedTuple):
    """The register at one lake snapshot, as every table must read it (``read_shared``)."""

    crawl: Crawl
    """What it was read from. Every other read of a build and of its checks is of this too."""
    entries: EntriesRows
    """Each entry, a profile or not (``NO_PROFILE``). ``registered_since`` is null for no profile;
    the name of one is its record's last, else the latest in the quarterly files."""
    entry_names: EntryNamesRows
    """An entry with a profile has its own name as ``name``, others as its record or a person tied
    them; one with none has the names of its record, as ``none``."""
    records: RecordsRows
    """Each register record: ``created_date``, the same in every file and through a rename, tells
    them apart. Join a file's line on it for its entry. ``last_name`` and ``last_type`` are those
    of the latest file; ``registrant_match`` is how the record, not a line's name, was tied."""
    file_firms: FileFirmsRows
    """Join ``raw.orcl.rcl.quarter`` on ``filename`` and ``consultancy_name``. ``profiles_filing``
    counts the profiles that have had the name and have a return for the quarter: over 1, the file
    does not say which is meant, and a person must."""
    return_lists: ReturnListsRows
    """Join ``raw.orcl.rcl.public_profile_returns`` and ``_clients`` on ``id`` and ``list_no``. An
    ``outcome`` that is no ``Outcome`` is the page's own text, for a check to refuse."""
    quarter_outcomes: QuarterOutcomesRows
    """``clients`` if any return of the quarter names one, else ``nil`` if any says so."""
    quarter_clients: QuarterClientsRows
    client_spellings: ClientSpellingsRows
    """Join a raw client text on it. ``client_id`` is the record listed under exactly this text if
    only one is, else the one record of the folded name, else null."""
    client_records: ClientRecordsRows
    """``client_name_as_listed`` is the page's name, or the listing's where the page is withheld.
    Two records can share a ``client_name``."""


def held[S: Columns, F: LakeFrame, D: pl.DataFrame](
    target: Table[S, F, D], built: pl.LazyFrame
) -> D:
    """``built`` collected, as the typed rows of ``target``; ``ValueError`` if it is another's."""
    rows: pl.DataFrame = built.collect()
    if not target.staged(rows):
        raise ValueError(
            f"{target.name}: the rows have drifted from its schema: {dict(rows.schema)}"
        )
    return rows


def _find_firms(
    profiles: pl.LazyFrame,
    lines: pl.LazyFrame,
    file_names: pl.LazyFrame,
    quarter_outcomes: QuarterOutcomesRows,
) -> tuple[EntriesRows, EntryNamesRows, RecordsRows, FileFirmsRows]:
    """The entries, their names, the records and the files' firms, each found once.

    ``profiles`` are the profiles, ``lines`` the register files' lines, ``file_names`` the distinct
    firm names of each quarterly file.

    A record goes to one profile. A settled last name goes where it is settled. Else it goes to the
    profile of exactly the record's last name, unless that registered a month or more after the
    record was last seen (a yearly file's day is cut to the month): then a firm is back under a new
    entry, and its old one stays without a profile. Of several records the one last seen latest
    wins, then the latest made. Else it goes to a ceased profile without a record that registered
    the day the record was made, if each is the only one of its kind that day.

    A quarterly file's firm is one of the entries that have had its folded name, less (1) one the
    same file also has under another name, if this is its present one: two firms then, one name
    since; (2) a profile that registered after the quarter and has no return for it; (3) for a
    settled name, every profile but its own. Of the rest a profile comes first, then one with a
    return for the quarter, then the one last seen latest. With none left it is an entry of the
    files alone.
    """
    settled: pl.LazyFrame = (
        pl.LazyFrame(
            [(name, i) for name, i in SETTLED_NAMES.items()],
            schema={"last_name": pl.String(), "settled_id": pl.String()},
            orient="row",
        )
        .join(profiles, left_on="settled_id", right_on="registrant_id", how="left")
        .filter(pl.col("settled_id").is_null() | pl.col("registrant_name").is_not_null())
        .select("last_name", "settled_id", by_hand=pl.lit(value=True))
    )
    last: pl.LazyFrame = (
        lines.sort("last_seen", "filename")
        .unique("record_created_at", keep="last", maintain_order=True)
        .select("record_created_at", "last_seen", last_name="name", last_type="type")
    )
    taken: pl.DataFrame = (
        last.join(settled, on="last_name", how="left")
        .join(
            profiles.select(
                "registered_since", last_name="registrant_name", profile_id="registrant_id"
            ),
            on="last_name",
            how="left",
        )
        .select(
            "record_created_at",
            "last_seen",
            registrant_id=pl.when("by_hand")
            .then("settled_id")
            .when(pl.col("registered_since") < pl.col("last_seen").dt.offset_by("1mo"))
            .then("profile_id"),
            registrant_match=pl.when("by_hand").then(pl.lit("settled")).otherwise(pl.lit("record")),
        )
        .filter(pl.col("registrant_id").is_not_null())
        .sort("last_seen", "record_created_at")
        .unique("registrant_id", keep="last")
        .select("record_created_at", "registrant_id", "registrant_match")
        .collect()
    )
    dated: pl.LazyFrame = (
        profiles.filter(
            pl.col("ceased") & ~pl.col("registrant_id").is_in(taken["registrant_id"].to_list())
        )
        .select("registrant_id", day="registered_since")
        .filter(pl.len().over("day") == 1)
        .join(
            last.filter(
                ~pl.col("record_created_at").is_in(taken["record_created_at"].to_list())
                & ~pl.col("last_name").is_in(list(SETTLED_NAMES))
            )
            .select("record_created_at", day=pl.col("record_created_at").dt.date())
            .filter(pl.len().over("day") == 1),
            on="day",
        )
        .select("record_created_at", "registrant_id", registrant_match=pl.lit("registration_date"))
    )
    entered: pl.LazyFrame = (
        last.join(pl.concat([taken.lazy(), dated]), on="record_created_at", how="left")
        .with_columns(
            nth=pl.col("record_created_at")
            .rank("ordinal")
            .over("last_name", pl.col("registrant_id").is_null())
        )
        .with_columns(
            pl.col("registrant_match").fill_null("none"),
            registrant_id=pl.coalesce(
                "registrant_id",
                pl.concat_str(
                    pl.lit(NO_PROFILE),
                    "last_name",
                    pl.when(pl.col("nth") > 1)
                    .then(pl.format(" ({})", "nth"))
                    .otherwise(pl.lit("")),
                ),
            ),
        )
        .collect()
        .lazy()
    )
    no_profile: pl.Expr = pl.col("registrant_match") == "none"
    names: pl.LazyFrame = (
        pl.concat(
            [
                profiles.select(
                    "registrant_id",
                    name_key=fold(pl.col("registrant_name")),
                    registrant_match=pl.lit("name"),
                    present=pl.lit(value=True),
                    last_seen=pl.lit(None, pl.Date),
                ),
                lines.select("name", "record_created_at")
                .join(entered, on="record_created_at")
                .join(profiles, on="registrant_id", how="left")
                .with_columns(name_key=fold(pl.col("name")))
                .filter(pl.col("name_key").ne_missing(fold(pl.col("registrant_name"))))
                .select(
                    "registrant_id",
                    "name_key",
                    "registrant_match",
                    present=no_profile & (pl.col("name_key") == fold(pl.col("last_name"))),
                    last_seen="last_seen",
                ),
                settled.join(profiles, left_on="settled_id", right_on="registrant_id")
                .filter(fold(pl.col("last_name")) != fold(pl.col("registrant_name")))
                .select(
                    registrant_id="settled_id",
                    name_key=fold(pl.col("last_name")),
                    registrant_match=pl.lit("settled"),
                    present=pl.lit(value=False),
                    last_seen=pl.lit(None, pl.Date),
                ),
            ]
        )
        .unique()
        .collect()
        .lazy()
    )
    filing: pl.Expr = ~no_profile & pl.col("outcome").is_not_null()
    candidates: pl.LazyFrame = (
        file_names.join(names, on="name_key")
        .join(settled.with_columns(name_key=fold(pl.col("last_name"))), on="name_key", how="left")
        .filter(
            pl.col("by_hand").is_null()
            | (pl.col("registrant_id") == pl.col("settled_id"))
            | (pl.col("settled_id").is_null() & no_profile)
        )
        .join(quarter_outcomes.lazy(), on=["registrant_id", "quarter_start"], how="left")
        .join(profiles.select("registrant_id", "registered_since"), on="registrant_id", how="left")
        .filter(
            ~(
                pl.col("present")
                & (pl.col("name_key").n_unique().over("filename", "registrant_id") > 1)
            ),
            (filing | (pl.col("registered_since") < pl.col("after"))).fill_null(value=True),
        )
    )
    found: pl.LazyFrame = (
        candidates.with_columns(profile=~no_profile, filing=filing)
        .sort(
            ["profile", "filing", "last_seen", "registrant_id", "registrant_match"],
            descending=[True, True, True, False, False],
            nulls_last=False,
        )
        .group_by("filename", "name_in_file")
        .agg(
            pl.col("registrant_id", "registrant_match").first(),
            profiles_filing=pl.col("registrant_id").filter("filing").n_unique().cast(pl.Int64),
        )
    )
    unknown: pl.LazyFrame = (  # the latest spelling of a name no entry has had
        file_names.join(found, on=["filename", "name_in_file"], how="anti")
        .sort("after", "name_in_file")
        .group_by("name_key")
        .agg(latest=pl.col("name_in_file").last())
    )
    file_firms: FileFirmsRows = held(
        FILE_FIRMS,
        file_names.join(found, on=["filename", "name_in_file"], how="left")
        .join(unknown, on="name_key", how="left")
        .with_columns(
            pl.coalesce("registrant_id", pl.concat_str(pl.lit(NO_PROFILE), "latest")),
            pl.col("registrant_match").fill_null("none"),
            pl.col("profiles_filing").fill_null(0),
        )
        .select(list(FILE_FIRMS.schema))
        .sort(FILE_FIRMS.key),
    )
    no_profiles: pl.LazyFrame = pl.concat(  # a record's own last name before the files'
        [
            entered.filter(no_profile).select("registrant_id", registrant_name="last_name"),
            file_firms.lazy()
            .filter(no_profile)
            .select(
                "registrant_id",
                registrant_name=pl.col("registrant_id").str.strip_prefix(NO_PROFILE),
            ),
        ]
    ).unique("registrant_id", keep="first", maintain_order=True)
    return (
        held(
            ENTRIES,
            pl.concat(
                [
                    profiles.select(list(ENTRIES.schema)),
                    no_profiles.with_columns(registered_since=pl.lit(None, pl.Date)),
                ]
            ).sort(ENTRIES.key),
        ),
        held(ENTRY_NAMES, names.select(list(ENTRY_NAMES.schema)).unique().sort(ENTRY_NAMES.key)),
        held(RECORDS, entered.select(list(RECORDS.schema)).sort(RECORDS.key)),
        file_firms,
    )


def read_shared(crawl: Crawl) -> Shared:
    """The register's entries, returns and client names in ``crawl``.

    All texts of one folded client name (the client records', the returns', the quarterly files')
    get one ``client_name``: of their tidied spellings one a record bears, then the one on most
    lines, then the first in byte order. How a firm is found is ``_find_firms``.
    """
    profiles: pl.LazyFrame = (
        read_raw(crawl, RAW["public_profile"])
        .lazy()
        .select(
            pl.col("ceased").is_not_null(),
            pl.col("registered_since").str.to_date("%d %B %Y", strict=False),
            registrant_id="id",
            registrant_name="name",
        )
        .collect()
        .lazy()
    )
    quarter: pl.LazyFrame = read_raw(crawl, RAW["quarter"]).lazy()
    listed: pl.LazyFrame = read_raw(crawl, RAW["public_profile_clients"]).lazy()
    lines: pl.LazyFrame = (
        read_register_files(crawl)
        .select("filename", "name", "type", "record_created_at", last_seen=EFFECTIVE_DATE)
        .collect()
        .lazy()
    )

    return_lists: ReturnListsRows = held(
        RETURN_LISTS,
        read_raw(crawl, RAW["public_profile_returns"])
        .lazy()
        .select(
            "list_no",
            registrant_id="id",
            quarter_start=quarter_start(pl.col("quarter")),
            return_no=pl.col("list_no").rank("ordinal").over("id", "quarter").cast(pl.Int32),
            outcome=pl.when(pl.col("statement").is_not_null())
            .then(pl.lit("nil"))
            .when(pl.col("displaying") == "No records to display")
            .then(pl.lit("blank"))
            .when(pl.col("displaying").str.starts_with("Displaying "))
            .then(pl.lit("clients"))
            .otherwise(pl.col("displaying").fill_null("")),
        )
        .select(list(RETURN_LISTS.schema))
        .sort(RETURN_LISTS.key),
    )
    quarter_outcomes: QuarterOutcomesRows = held(
        QUARTER_OUTCOMES,
        return_lists.lazy()
        .group_by("registrant_id", "quarter_start")
        .agg(
            outcome=pl.when((pl.col("outcome") == "clients").any())
            .then(pl.lit("clients"))
            .when((pl.col("outcome") == "nil").any())
            .then(pl.lit("nil"))
            .otherwise(pl.lit("blank"))
        )
        .sort(QUARTER_OUTCOMES.key),
    )

    listings: pl.LazyFrame = (
        read_raw(crawl, RAW["search_clients"])
        .lazy()
        .select("id", "name")
        .join(
            read_raw(crawl, RAW["client_profile"]).lazy().select("id", page="name"),
            on="id",
            how="left",
        )
        .select(client_id="id", listing="name", text=pl.coalesce("page", "name"))
        .collect()
        .lazy()
    )
    texts: pl.LazyFrame = pl.concat(
        [
            listings.select("text", on_record=pl.lit(value=True), lines=pl.lit(0)),
            listed.select(text="client", on_record=pl.lit(value=False), lines=pl.lit(1)),
            quarter.select(text="client_name", on_record=pl.lit(value=False), lines=pl.lit(1)),
        ]
    ).with_columns(spelling=tidy(pl.col("text")), key=fold(pl.col("text")))
    client_names: pl.LazyFrame = (
        texts.group_by("key", "spelling")
        .agg(pl.col("on_record").any(), pl.col("lines").sum())
        .sort("on_record", "lines", "spelling", descending=[True, True, False])
        .group_by("key")
        .agg(client_name=pl.col("spelling").first())
    )
    one: pl.Expr = pl.len() == 1
    client_spellings: ClientSpellingsRows = held(
        CLIENT_SPELLINGS,
        texts.select("text", "key")
        .unique()
        .join(client_names, on="key")
        .join(
            listings.group_by(text="listing").agg(exact=pl.col("client_id").first(), one=one),
            on="text",
            how="left",
        )
        .join(
            listings.group_by(key=fold(pl.col("listing"))).agg(
                folded=pl.col("client_id").first(), one_folded=one
            ),
            on="key",
            how="left",
        )
        .select(
            "client_name",
            client_name_as_listed="text",
            client_id=pl.when("one")
            .then(pl.col("exact"))
            .when("one_folded")
            .then(pl.col("folded")),
        )
        .select(list(CLIENT_SPELLINGS.schema))
        .sort(CLIENT_SPELLINGS.key),
    )
    client_records: ClientRecordsRows = held(
        CLIENT_RECORDS,
        listings.select("client_id", client_name_as_listed="text")
        .join(
            client_spellings.lazy().select("client_name_as_listed", "client_name"),
            on="client_name_as_listed",
        )
        .select(list(CLIENT_RECORDS.schema))
        .sort(CLIENT_RECORDS.key),
    )
    quarter_clients: QuarterClientsRows = held(
        QUARTER_CLIENTS,
        listed.select("list_no", registrant_id="id", client_name_as_listed="client")
        .join(return_lists.lazy(), on=["registrant_id", "list_no"])
        .join(client_spellings.lazy(), on="client_name_as_listed")
        .select(list(QUARTER_CLIENTS.schema))
        .unique()
        .sort(QUARTER_CLIENTS.key),
    )

    entries, entry_names, records, file_firms = _find_firms(
        profiles,
        lines,
        quarter.select(
            "filename",
            name_in_file="consultancy_name",
            name_key=fold(pl.col("consultancy_name")),
            quarter_start=pl.col(EFFECTIVE_DATE).dt.offset_by("-3mo"),
            after=EFFECTIVE_DATE,
        ).unique(),
        quarter_outcomes,
    )
    return Shared(
        crawl,
        entries=entries,
        entry_names=entry_names,
        records=records,
        file_firms=file_firms,
        return_lists=return_lists,
        quarter_outcomes=quarter_outcomes,
        quarter_clients=quarter_clients,
        client_spellings=client_spellings,
        client_records=client_records,
    )


def return_shows(rows: pl.LazyFrame, shared: Shared) -> pl.LazyFrame:
    """``rows`` with ``return_shows``, a ``ReturnShows``: what the firm's returns show of a client.

    ``rows`` names a firm, a quarter and a client (``registrant_id``, ``quarter_start``,
    ``client_name``). All returns of the firm for the quarter count together. ``other_clients`` says
    only that none is under this name: often the client is there respelt.
    """
    return (
        rows.join(
            shared.quarter_outcomes.lazy().select(
                "registrant_id", "quarter_start", _shows="outcome"
            ),
            on=["registrant_id", "quarter_start"],
            how="left",
        )
        .join(
            shared.quarter_clients.lazy().with_columns(_named=pl.lit(value=True)),
            on=["registrant_id", "quarter_start", "client_name"],
            how="left",
        )
        .with_columns(
            return_shows=pl.when(WITHOUT_PROFILE)
            .then(pl.lit("no_profile"))
            .when("_named")
            .then(pl.lit("this_client"))
            .otherwise(
                pl.col("_shows")
                .replace_strict({"clients": "other_clients"}, default=pl.col("_shows"))
                .fill_null("no_return")
            )
        )
        .drop("_shows", "_named")
    )


class UndecidedError(CheckError):
    """A failed check that asks a question of the source: what to do is a person's to decide.

    The faults found beside it can be its consequences, so it is told first.
    """


def table_checks[S: Columns, F: LakeFrame, D: pl.DataFrame](
    target: Table[S, F, D], nullable: frozenset[str], built: pl.DataFrame
) -> None:
    """``CheckError`` naming the first invariant of every table that ``built`` breaks.

    ``unique_key <table>``, ``no null but where documented`` and ``no blank text``. What a person
    must decide comes before these: call this last.
    """
    name, _, key = target
    lf: pl.LazyFrame = built.lazy()
    refuse(
        name,
        f"unique_key {name.rpartition('.')[2]}",
        f"one row per {key}.",
        lf.group_by(key).agg(rows=pl.len()).filter(pl.col("rows") > 1).sort(key),
    )
    refuse(
        name,
        "no null but where documented",
        f"no column is null but {sorted(nullable)}.",
        lf.filter(pl.any_horizontal(pl.exclude(nullable).is_null())),
    )
    refuse(
        name,
        "no blank text",
        "no text is '': a blank at source is null, or its row is a fault of the parser.",
        lf.filter(pl.any_horizontal(pl.col(pl.String) == "")),
    )


def day_check[S: Columns, F: LakeFrame, D: pl.DataFrame](
    target: Table[S, F, D], built: pl.DataFrame, moment: str = AS_AT_DATE
) -> None:
    """``CheckError`` by ``effective = the day read or published``: for a source that dates no row.

    ``moment`` is the column whose UTC day the effective date is.
    """
    refuse(
        target.name,
        "effective = the day read or published",
        f"{EFFECTIVE_DATE} is the UTC day of {moment}.",
        built.lazy()
        .filter(pl.col(EFFECTIVE_DATE).ne_missing(pl.col(moment).dt.date()))
        .select(*target.key, EFFECTIVE_DATE, moment),
    )


def column_checks[S: Columns, F: LakeFrame, D: pl.DataFrame](
    target: Table[S, F, D], nullable: frozenset[str], built: pl.DataFrame, shared: Shared
) -> None:
    """``CheckError`` naming the first invariant a column of ``built`` breaks.

    What holds in every table of the register that has the column, whoever builds it, under one name
    in all of them. First ``table_checks``. ``registrant_id``: ``ids join registrants`` and, where
    the ``registrant_name`` beside it is the entry's (not a file's own, so not beside
    ``registrant_match``), ``registrant_name is the entry's``; with a ``registrant_match`` and never
    null ``registrant_match fits its id``. ``quarter``: ``effective = the day
    after the quarter``. ``client_name``: ``one spelling per client name``, ``client_name folds from
    client_name_as_listed``, and with a ``client_id`` ``client_id bears the name`` and ``a name with
    one record has its id``. ``return_shows``: ``return_shows this_client if and only if on the
    return``. What a person must decide comes before these: call this last.
    """
    name, schema, key = target
    lf: pl.LazyFrame = built.lazy()
    entries: pl.LazyFrame = shared.entries.lazy()
    records: pl.LazyFrame = shared.client_records.lazy()
    table_checks(target, nullable, built)
    if "registrant_id" in schema:
        refuse(
            name,
            "ids join registrants",
            "every registrant_id is an entry of registrants.",
            lf.filter(pl.col("registrant_id").is_not_null())
            .join(entries, on="registrant_id", how="anti")
            .select(key),
        )
    if {"registrant_id", "registrant_name"} <= set(schema) and "registrant_match" not in schema:
        refuse(
            name,
            "registrant_name is the entry's",
            "registrant_name is the name registrants has for the id.",
            lf.join(entries, on="registrant_id", suffix="_entry")
            .filter(pl.col("registrant_name") != pl.col("registrant_name_entry"))
            .select(*key, "registrant_name", "registrant_name_entry"),
        )
    if "registrant_match" in schema and "registrant_id" not in nullable:
        unmatched: pl.Expr = pl.col("registrant_match") == "none"
        fits: pl.Expr = pl.col("registrant_match").is_in(REGISTRANT_MATCHES) & (
            unmatched == WITHOUT_PROFILE
        )
        if "return_shows" in schema:
            fits &= unmatched == (pl.col("return_shows") == "no_profile")
        refuse(
            name,
            "registrant_match fits its id",
            f"registrant_match is one of {REGISTRANT_MATCHES}, none exactly where the id starts "
            f"with {NO_PROFILE} and exactly where return_shows, if there is one, is no_profile.",
            lf.filter(~fits).select(*key, "registrant_id", "registrant_match"),
        )
    if "quarter" in schema:
        start: pl.Expr = pl.col("quarter_start")
        refuse(
            name,
            "effective = the day after the quarter",
            f"quarter_start is the first day of quarter of year, {EFFECTIVE_DATE} the first after.",
            lf.filter(
                (pl.col(EFFECTIVE_DATE) != start.dt.offset_by("3mo"))
                | (start != pl.date("year", pl.col("quarter").cast(pl.Int16) * 3 - 2, 1))
            ).select(*key, "year", "quarter", EFFECTIVE_DATE),
        )
    if "client_name" in schema:
        refuse(
            name,
            "one spelling per client name",
            "client_name is the one spelling every table has for the folded name.",
            lf.select("client_name")
            .unique()
            .join(shared.client_spellings.lazy(), on="client_name", how="anti"),
        )
    if "client_name_as_listed" in schema:
        listed: pl.Expr = pl.col("client_name_as_listed")
        refuse(
            name,
            "client_name folds from client_name_as_listed",
            "client_name is tidy, and the same name as the text listed.",
            lf.filter(
                (pl.col("client_name") != tidy(pl.col("client_name")))
                | (fold(pl.col("client_name")) != fold(listed))
            ).select(*dict.fromkeys((*key, "client_name", "client_name_as_listed"))),
        )
    if {"client_id", "client_name"} <= set(schema):
        refuse(
            name,
            "client_id bears the name",
            "the client record of the id has this client_name.",
            lf.filter(pl.col("client_id").is_not_null())
            .join(records, on=["client_id", "client_name"], how="anti")
            .select("client_id", "client_name")
            .unique(),
        )
        refuse(
            name,
            "a name with one record has its id",
            "client_id is null only where no client record has the client_name, or several do.",
            lf.filter(pl.col("client_id").is_null())
            .select("client_name")
            .unique()
            .join(
                records.group_by("client_name")
                .agg(records=pl.len())
                .filter(pl.col("records") == 1),
                on="client_name",
            ),
        )
    if "return_shows" in schema:
        refuse(
            name,
            "return_shows this_client if and only if on the return",
            f"return_shows is one of {RETURN_SHOWS}, and this_client exactly where a return of the "
            "firm for the quarter names the client.",
            lf.join(
                shared.quarter_clients.lazy().with_columns(named=pl.lit(value=True)),
                on=["registrant_id", "quarter_start", "client_name"],
                how="left",
            )
            .filter(
                ~pl.col("return_shows").is_in(RETURN_SHOWS)
                | ((pl.col("return_shows") == "this_client") != pl.col("named").is_not_null())
            )
            .select(*key, "return_shows", "named"),
        )
