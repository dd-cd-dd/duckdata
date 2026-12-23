"""Who is on the register: ``registrants``, ``register_editions`` and ``officers``.

``lake.data.orcl.rcl.registrants`` has a row per register entry. A profile page gives one, as it
reads now. An entry the bulk files alone name gets one too, with ``status`` ``no_profile``, an id of
ours (``files:<name>``) and null for whatever only a profile states, so that every
``registrant_id`` of the dataset joins it. ``register_editions`` is the register files line by line,
each with its entry: names over time. ``officers`` is the list each profile prints. How a name in a
file leads to its entry is ``_shared``'s; here it is only read.

``dd_effective_date`` of ``registrants`` and ``officers`` is the UTC day of ``dd_as_at_date``: a
page states no other. That of ``register_editions`` is the register file's. The columns:
``incubator/V32__data_orcl_rcl.sql``.
"""

from collections.abc import Mapping
from typing import Annotated, Final, Literal, TypedDict

import duckdb
import narwhals as nw
import polars as pl

from dd_clean._lake import LINEAGE_COLUMNS, LakeFrame, Table
from dd_clean._polars import refuse
from dd_clean.orcl.rcl._raw import RAW, read_raw
from dd_clean.orcl.rcl._shared import (
    NO_PROFILE,
    REGISTRANT_MATCHES,
    SETTLED_NAMES,
    Shared,
    column_checks,
    fold,
    write_built,
)
from duckdata import AS_AT_DATE, EFFECTIVE_DATE, LINEAGE, table

type RegistrantStatus = Literal["current", "ceased", "no_profile"]
"""Whether an entry's profile gives a day it ceased, or there is no profile."""
type RegistrantType = Literal["Company", "Partnership", "Individual", "Other"]
"""The kind of registrant, in the words of the register files."""
REGISTRANT_TYPES: Final[tuple[RegistrantType, ...]] = (
    "Company", "Partnership", "Individual", "Other",
)  # fmt: skip
OFFICERS_HEADINGS: Final[Mapping[str, RegistrantType]] = {
    "Directors": "Company",
    "Partners": "Partnership",
    "Executives": "Other",
}
"""What a profile calls its officers -> the ``registrant_type`` it is; an individual has none."""
UNITED_KINGDOM: Final[frozenset[str]] = frozenset(
    {
        "United Kingdom", "UK", "Uk", "U.K.", "UNITED KINGDOM", "United Kingdom,",
        "Unitied Kingdom", "United Kingsom", "England", "England,", "England, UK", "Scotland",
        "Wales",
    }
)  # fmt: skip
"""The country lines that read ``United Kingdom``; any other is kept as typed."""


class Registrants(TypedDict, closed=True):
    """The columns of ``lake.data.orcl.rcl.registrants``."""

    registrant_id: nw.String
    registrant_name: nw.String
    status: nw.String
    registrant_type: nw.String
    registered_since: nw.Date
    ceased_on: nw.Date
    company_number: nw.String
    company_number_as_typed: nw.String
    alternative_trading_names: nw.String
    address: nw.String
    town: nw.String
    postcode: nw.String
    country: nw.String
    website: nw.String
    code_of_conduct_declared: nw.Boolean
    code_of_conduct_named: nw.String
    code_of_conduct_details: nw.String
    notes: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class RegisterEditions(TypedDict, closed=True):
    """The columns of ``lake.data.orcl.rcl.register_editions``."""

    edition: nw.String
    register_year: nw.Int16
    registrant_name: nw.String
    registrant_type: nw.String
    record_created_at: nw.Datetime
    registrant_id: nw.String
    registrant_match: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class Officers(TypedDict, closed=True):
    """The columns of ``lake.data.orcl.rcl.officers``."""

    registrant_id: nw.String
    registrant_name: nw.String
    line_no: nw.Int32
    officer_name: nw.String
    officer_role: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


type RegistrantsRows = Annotated[pl.DataFrame, Registrants]
type RegisterEditionsRows = Annotated[pl.DataFrame, RegisterEditions]
type OfficersRows = Annotated[pl.DataFrame, Officers]

REGISTRANTS: Final = Table[Registrants, LakeFrame, RegistrantsRows](
    table("data", "orcl.rcl", "registrants"),
    {
        "registrant_id": nw.String(),
        "registrant_name": nw.String(),
        "status": nw.String(),
        "registrant_type": nw.String(),
        "registered_since": nw.Date(),
        "ceased_on": nw.Date(),
        "company_number": nw.String(),
        "company_number_as_typed": nw.String(),
        "alternative_trading_names": nw.String(),
        "address": nw.String(),
        "town": nw.String(),
        "postcode": nw.String(),
        "country": nw.String(),
        "website": nw.String(),
        "code_of_conduct_declared": nw.Boolean(),
        "code_of_conduct_named": nw.String(),
        "code_of_conduct_details": nw.String(),
        "notes": nw.String(),
        **LINEAGE_COLUMNS,
    },
    ("registrant_id",),
)
REGISTRANTS_NULLABLE: Final[frozenset[str]] = frozenset(REGISTRANTS.schema) - {
    "registrant_id", "registrant_name", "status", *LINEAGE,
}  # fmt: skip
"""The columns a ``no_profile`` row has null: all that only a profile states, and
``registrant_type`` where a quarterly file alone names the firm. On a profile null is the page's: a
line left blank, "none", or a ``company_number`` that is none; never ``registrant_type``,
``registered_since``, ``address`` or ``code_of_conduct_declared``."""
REGISTER_EDITIONS: Final = Table[RegisterEditions, LakeFrame, RegisterEditionsRows](
    table("data", "orcl.rcl", "register_editions"),
    {
        "edition": nw.String(),
        "register_year": nw.Int16(),
        "registrant_name": nw.String(),
        "registrant_type": nw.String(),
        "record_created_at": nw.Datetime("us"),
        "registrant_id": nw.String(),
        "registrant_match": nw.String(),
        **LINEAGE_COLUMNS,
    },
    ("edition", "registrant_name"),
)
REGISTER_EDITIONS_NULLABLE: Final[frozenset[str]] = frozenset()
"""None: a register file fills every field, and every line has its entry."""
OFFICERS: Final = Table[Officers, LakeFrame, OfficersRows](
    table("data", "orcl.rcl", "officers"),
    {
        "registrant_id": nw.String(),
        "registrant_name": nw.String(),
        "line_no": nw.Int32(),
        "officer_name": nw.String(),
        "officer_role": nw.String(),
        **LINEAGE_COLUMNS,
    },
    ("registrant_id", "line_no"),
)
OFFICERS_NULLABLE: Final[frozenset[str]] = frozenset({"officer_role"})
"""The column where null is the page's: a role left blank."""


def build_register_editions(con: duckdb.DuckDBPyConnection, shared: Shared) -> pl.LazyFrame:
    """One row per line of a register file, sorted by ``REGISTER_EDITIONS.key``.

    ``registrant_match`` is the line's own: ``name`` where it has the name the profile has now,
    else how its record was tied to the profile.
    """
    return (
        pl.concat(
            [
                read_raw(con, RAW["yearly_report"], shared.version).lazy(),
                read_raw(con, RAW["currentregister"], shared.version).lazy(),
            ]
        )
        .with_columns(
            record_created_at=pl.col("created_date").str.to_datetime(
                "%Y-%m-%d %H:%M:%S", strict=False
            )
        )
        .join(shared.records.lazy(), on="record_created_at", how="left")
        .join(shared.entries.lazy(), on="registrant_id", how="left")
        .select(
            "record_created_at",
            "registrant_id",
            *LINEAGE,
            edition="filename",
            register_year=pl.col("filename").str.extract(r"([0-9]{4})").cast(pl.Int16),
            registrant_type="type",
            registrant_match=pl.when(
                pl.col("registrant_match") != "none",
                fold(pl.col("name")) == fold(pl.col("registrant_name")),
            )
            .then(pl.lit("name"))
            .otherwise("registrant_match"),
            registrant_name="name",
        )
        .select(list(REGISTER_EDITIONS.schema))
        .sort(REGISTER_EDITIONS.key)
    )


def build_registrants(con: duckdb.DuckDBPyConnection, shared: Shared) -> pl.LazyFrame:
    """One row per entry, sorted by ``REGISTRANTS.key``: each profile, then who has none.

    A heading or a date the build does not know goes through, as its text or as null, for
    ``registrants_checks`` to name. An entry with no profile takes the type of its register record
    and the latest lineage of all the lines that name it, in register files and quarterly ones.
    """
    lines: pl.Expr = pl.col("address_lines")
    country: pl.Expr = lines.list.get(-2, null_on_oob=True)
    postcode: pl.Expr = lines.list.get(-1, null_on_oob=True)
    code: pl.Expr = postcode.str.replace_all(r"[^A-Z0-9]", "")
    number: pl.Expr = pl.col("company_number")
    profiles: pl.LazyFrame = (
        read_raw(con, RAW["public_profile"], shared.version)
        .lazy()
        .select(
            "code_of_conduct_details",
            *LINEAGE,
            registrant_id="id",
            registrant_name="name",
            status=pl.when(pl.col("ceased").is_null())
            .then(pl.lit("current"))
            .otherwise(pl.lit("ceased")),
            registrant_type=pl.col("officers_heading")
            .replace(OFFICERS_HEADINGS)
            .fill_null("Individual"),
            registered_since=pl.col("registered_since").str.to_date("%d %B %Y", strict=False),
            ceased_on=pl.col("ceased").str.to_date("%d %B %Y", strict=False),
            company_number=pl.when(number.str.contains(r"^[0-9]{1,8}$"))
            .then(number.str.pad_start(8, "0"))
            .when(number.str.contains(r"^[A-Z]{2}[0-9]{6}$"))
            .then(number),
            company_number_as_typed=number,
            alternative_trading_names=pl.col("alternative_trading_names").replace("none", None),
            address=pl.concat_str("address_street", lines.list.join("\n"), separator="\n"),
            town=lines.list.get(0, null_on_oob=True).str.strip_chars_end(",").replace("", None),
            postcode=pl.when(code.str.contains(r"^[A-Z]{1,2}[0-9][A-Z0-9]?[0-9][A-Z]{2}$"))
            .then(code.str.replace(r"(...)$", " ${1}"))
            .when(country == "Ireland", code.str.len_chars() == 7)
            .then(code.str.replace(r"^(...)", "${1} "))
            .otherwise(postcode)
            .replace("", None),
            country=pl.when(country.is_in(UNITED_KINGDOM))
            .then(pl.lit("United Kingdom"))
            .otherwise(country.replace("", None)),
            website=pl.col("website").replace("http://none", None),
            code_of_conduct_declared=pl.col("code_of_conduct").replace_strict(
                {"Yes": True, "No": False}, default=None, return_dtype=pl.Boolean
            ),
            code_of_conduct_named=pl.col("code_of_conduct_adheres").str.replace(
                r"^This organisation adheres to the (.*)\.$", "${1}"
            ),
            notes=pl.col("notes").str.replace(r"^\.[\t\n\f\r ]*", "").replace("", None),
        )
    )
    named: pl.LazyFrame = pl.concat(  # each line of a file whose firm has no profile
        [
            build_register_editions(con, shared).select(
                "registrant_id", "registrant_match", AS_AT_DATE, "dd_sourced_at"
            ),
            read_raw(con, RAW["quarter"], shared.version)
            .lazy()
            .join(
                shared.file_firms.lazy(),
                left_on=["filename", "consultancy_name"],
                right_on=["filename", "name_in_file"],
            )
            .select("registrant_id", "registrant_match", AS_AT_DATE, "dd_sourced_at"),
        ]
    ).filter(pl.col("registrant_match") == "none")
    no_profiles: pl.LazyFrame = (
        named.group_by("registrant_id")
        .agg(pl.col(AS_AT_DATE, "dd_sourced_at").max())
        .join(shared.entries.lazy(), on="registrant_id")
        .join(
            shared.records.lazy().select("registrant_id", registrant_type="last_type"),
            on="registrant_id",
            how="left",
        )
        .with_columns(status=pl.lit("no_profile"), dd_effective_date=pl.col(AS_AT_DATE).dt.date())
    )
    return (
        pl.concat([profiles, no_profiles], how="diagonal")
        .select(list(REGISTRANTS.schema))
        .sort(REGISTRANTS.key)
    )


def build_officers(con: duckdb.DuckDBPyConnection, shared: Shared) -> pl.LazyFrame:
    """One row per line of an entry's officer list, 50 to a page, sorted by ``OFFICERS.key``."""
    return (
        read_raw(con, RAW["public_profile_officers"], shared.version)
        .lazy()
        .join(shared.entries.lazy(), left_on="id", right_on="registrant_id")
        .select(
            "registrant_name",
            *LINEAGE,
            registrant_id="id",
            line_no=(pl.col("page_no") - 1) * 50 + pl.col("row_no"),
            officer_name="person",
            officer_role="role",
        )
        .select(list(OFFICERS.schema))
        .sort(OFFICERS.key)
    )


def registrants_checks(
    con: duckdb.DuckDBPyConnection, built: RegistrantsRows, shared: Shared
) -> None:
    """``AssertionError`` naming the first invariant raw or ``built`` breaks, in order.

    First what a person must decide: ``one profile per name``, ``registrant_type known``, ``a lost
    firm is no trading name of a profile``, ``search list = profiles``, ``a profile has its fixed
    facts``. Then the faults: ``status fits its row``, ``public_profile = registrants``, ``every
    entry of the files is a registrant``, ``effective = the day read or published`` and those of
    ``column_checks``.
    """
    name: str = REGISTRANTS.name
    lf: pl.LazyFrame = built.lazy()
    profiles: pl.LazyFrame = lf.filter(pl.col("status") != "no_profile")
    raw: pl.LazyFrame = read_raw(con, RAW["public_profile"], shared.version).lazy()
    refuse(
        name,
        "one profile per name",
        "no two profiles have one name. Client pages and files give a firm by name only, so the "
        "build needs a rule for which of the two a quarter means: write one (by the dates of "
        "registration, or the return that names the client).",
        profiles.filter(pl.len().over("registrant_name") > 1)
        .select("registrant_name", "registrant_id", "registered_since", "ceased_on")
        .sort("registrant_name", "registrant_id"),
    )
    refuse(
        name,
        "registrant_type known",
        f"registrant_type is one of {REGISTRANT_TYPES}. A kind of registrant not seen before: give "
        "it a word in registrant_type (OFFICERS_HEADINGS) and in its comment.",
        lf.filter(~pl.col("registrant_type").is_in(REGISTRANT_TYPES)).select(
            "registrant_id", "registrant_name", "registrant_type"
        ),
    )
    in_files: pl.LazyFrame = (  # each file's firms: its names, and their entries
        pl.concat(
            [
                build_register_editions(con, shared).select(
                    "registrant_id", "registrant_match", file="edition", text="registrant_name"
                ),
                shared.file_firms.lazy().select(
                    "registrant_id", "registrant_match", file="filename", text="name_in_file"
                ),
            ]
        )
        .collect()
        .lazy()
    )
    words: str = r"[^a-z0-9&]+"
    beside: pl.LazyFrame = in_files.select("registrant_id", "file").unique()
    refuse(
        name,
        "a lost firm is no trading name of a profile",
        "a profile prints this name among its trading names or notes, and no file has the two side "
        "by side: compare their client lists, then add the name, as the files have it, to "
        "SETTLED_NAMES (dd_clean/orcl/rcl/_shared.py) with that registrant_id, or with None if "
        "they are two firms.",
        in_files.filter(
            pl.col("registrant_match") == "none", ~pl.col("text").is_in(list(SETTLED_NAMES))
        )
        .select("text", lost_id="registrant_id")
        .unique()
        .join(
            raw.select(
                "id",
                "name",
                printed=pl.format(
                    " {} ",
                    pl.concat_str(
                        "alternative_trading_names", "notes", separator=" ", ignore_nulls=True
                    )
                    .str.to_lowercase()
                    .str.replace_all(words, " ")
                    .str.strip_chars(" "),
                ),
            ),
            how="cross",
        )
        .filter(
            pl.col("printed").str.contains(
                pl.format(
                    " {} ",
                    fold(pl.col("text"))
                    .str.replace(r",? (limited|ltd|llp|plc)\.?$", "")
                    .str.replace_all(words, " ")
                    .str.strip_chars(" "),
                ),
                literal=True,
            )
        )
        .join(
            beside.join(beside, on="file", suffix="_beside"),
            left_on=["lost_id", "id"],
            right_on=["registrant_id", "registrant_id_beside"],
            how="anti",
        )
        .select(name_in_files="text", registrant_name="name", registrant_id="id")
        .sort("name_in_files", "registrant_id"),
    )
    refuse(
        name,
        "search list = profiles",
        "the search lists every profile, by its name and as deactivated if it has ceased, and no "
        "other. The register changed while the crawl ran: crawl again.",
        read_raw(con, RAW["search_lobbyists"], shared.version)
        .lazy()
        .select("name", "deactivated", listed_id="id")
        .join(profiles, left_on="listed_id", right_on="registrant_id", how="full", coalesce=False)
        .filter(
            pl.col("name").ne_missing(pl.col("registrant_name"))
            | pl.col("deactivated").ne_missing(pl.col("status") == "ceased")
        )
        .select("listed_id", "name", "deactivated", "registrant_id", "registrant_name", "status"),
    )
    refuse(
        name,
        "a profile has its fixed facts",
        "every profile states its type, the day it registered, an address and yes or no to a code "
        "of conduct. Read the page, then the parser.",
        profiles.select(
            "registrant_id",
            "registrant_name",
            "registrant_type",
            "registered_since",
            "address",
            "code_of_conduct_declared",
        ).filter(pl.any_horizontal(pl.all().is_null())),
    )
    refuse(
        name,
        "status fits its row",
        f"status is no_profile exactly where the id starts {NO_PROFILE!r}, and then all but "
        "registrant_type that only a profile states is null; else current without ceased_on, "
        "ceased with one.",
        lf.filter(
            (
                pl.col("status")
                != pl.when(pl.col("registrant_id").str.starts_with(NO_PROFILE))
                .then(pl.lit("no_profile"))
                .when(pl.col("ceased_on").is_null())
                .then(pl.lit("current"))
                .otherwise(pl.lit("ceased"))
            )
            | (
                (pl.col("status") == "no_profile")
                & pl.any_horizontal(
                    pl.col(REGISTRANTS_NULLABLE - {"registrant_type"}).is_not_null()
                )
            )
        ).select("registrant_id", "registrant_name", "status", "ceased_on"),
    )
    stated: pl.Expr = pl.col("code_of_conduct_adheres")
    refuse(
        name,
        "public_profile = registrants",
        "every profile is a row and every other row no_profile; written back as the page has them, "
        "its name, dates, company number, address and code of conduct are the page's; website, "
        "notes and trading names are null exactly where the page says none (differs: the columns).",
        raw.rename({"id": "page_id"})
        .join(
            profiles,
            left_on="page_id",
            right_on="registrant_id",
            how="full",
            coalesce=False,
            suffix="_built",
        )
        .select(
            "page_id",
            "registrant_id",
            differs=pl.concat_list(
                pl.when(differs).then(pl.lit(column))
                for column, differs in {
                    "registrant_name": pl.col("registrant_name").ne_missing(pl.col("name")),
                    "registered_since": pl.col("registered_since_built")
                    .dt.strftime("%d %B %Y")
                    .ne_missing(pl.col("registered_since")),
                    "ceased_on": pl.col("ceased_on")
                    .dt.strftime("%-d %B %Y")
                    .ne_missing(pl.col("ceased")),
                    "company_number_as_typed": pl.col("company_number_as_typed").ne_missing(
                        pl.col("company_number")
                    ),
                    "address": pl.col("address").ne_missing(
                        pl.col("address_street") + "\n" + pl.col("address_lines").list.join("\n")
                    ),
                    "website": pl.col("website_built").is_null()
                    != (pl.col("website").fill_null("http://none") == "http://none"),
                    "code_of_conduct_declared": pl.col("code_of_conduct_declared").ne_missing(
                        pl.col("code_of_conduct") == "Yes"
                    ),
                    "code_of_conduct_named": stated.is_not_null()
                    & ~stated.str.contains(
                        pl.col("code_of_conduct_named").fill_null("\0"), literal=True
                    ),
                    "code_of_conduct_details": pl.col("code_of_conduct_details_built").ne_missing(
                        pl.col("code_of_conduct_details")
                    ),
                    "notes": pl.col("notes_built").is_null()
                    != (pl.col("notes").fill_null(".") == "."),
                    "alternative_trading_names": pl.col("alternative_trading_names_built").is_null()
                    != (pl.col("alternative_trading_names").fill_null("none") == "none"),
                }.items()
            ).list.drop_nulls(),
        )
        .filter(pl.col("differs").list.len() > 0),
    )
    refuse(
        name,
        "every entry of the files is a registrant",
        "the no_profile rows are the entries the register files and the quarterly files name that "
        "no profile claims, one for one.",
        in_files.filter(pl.col("registrant_match") == "none")
        .group_by(file_id="registrant_id")
        .agg(pl.col("file").min())
        .join(
            lf.filter(pl.col("status") == "no_profile").select("registrant_id"),
            left_on="file_id",
            right_on="registrant_id",
            how="full",
            coalesce=False,
        )
        .filter(pl.col("file_id").is_null() | pl.col("registrant_id").is_null()),
    )
    refuse(
        name,
        "effective = the day read or published",
        f"{EFFECTIVE_DATE} is the UTC day of {AS_AT_DATE}.",
        lf.filter(pl.col(EFFECTIVE_DATE) != pl.col(AS_AT_DATE).dt.date()).select(
            "registrant_id", EFFECTIVE_DATE, AS_AT_DATE
        ),
    )
    column_checks(REGISTRANTS, REGISTRANTS_NULLABLE, built, shared)


def register_editions_checks(
    con: duckdb.DuckDBPyConnection, built: RegisterEditionsRows, shared: Shared
) -> None:
    """``AssertionError`` naming the first invariant raw or ``built`` breaks, in order.

    First what a person must decide: ``registrant_type known`` and ``current register = profiles not
    ceased``. Then the faults: ``unique_record register_editions``, ``registrant_match fits its
    id``, ``yearly_report + currentregister = register_editions``, ``register row_no redundant``
    (it is the order of ``record_created_at``, the last made first), ``one record per profile`` and
    those of ``column_checks``.
    """
    name: str = REGISTER_EDITIONS.name
    lf: pl.LazyFrame = built.lazy()
    current: pl.LazyFrame = read_raw(con, RAW["currentregister"], shared.version).lazy()
    raw: pl.LazyFrame = pl.concat(
        [read_raw(con, RAW["yearly_report"], shared.version).lazy(), current]
    )
    profiles: pl.LazyFrame = (
        build_registrants(con, shared).filter(pl.col("status") != "no_profile").collect().lazy()
    )
    refuse(
        name,
        "registrant_type known",
        f"registrant_type is one of {REGISTRANT_TYPES}. A kind of registrant not seen before: give "
        "it a word in registrant_type (REGISTRANT_TYPES) and in its comment.",
        lf.filter(~pl.col("registrant_type").is_in(REGISTRANT_TYPES)).select(
            "edition", "registrant_name", "registrant_type"
        ),
    )
    refuse(
        name,
        "current register = profiles not ceased",
        "the current register file has the profiles that have not ceased, one for one, each by the "
        "same name and type. The register changed while the crawl ran: crawl again.",
        lf.join(current.select(edition="filename").unique(), on="edition", how="semi")
        .select("registrant_id", in_file="registrant_name", type_in_file="registrant_type")
        .join(
            profiles.filter(pl.col("status") == "current").select(
                "registrant_id", "registrant_name", "registrant_type"
            ),
            on="registrant_id",
            how="full",
            coalesce=True,
        )
        .filter(
            pl.col("in_file").ne_missing(pl.col("registrant_name"))
            | (
                pl.col("registrant_type").is_in(REGISTRANT_TYPES)
                & (pl.col("type_in_file") != pl.col("registrant_type"))
            )
        )
        .join(  # two profiles of one name are for 'one profile per name' to say
            profiles.filter(pl.len().over("registrant_name") > 1).select("registrant_name"),
            left_on=pl.coalesce("in_file", "registrant_name"),
            right_on="registrant_name",
            how="anti",
        )
        .sort("registrant_id"),
    )
    refuse(
        name,
        "unique_record register_editions",
        "no register file has two lines of one record_created_at: it tells the records apart.",
        lf.filter(pl.len().over("edition", "record_created_at") > 1).select(
            "edition", "record_created_at", "registrant_name"
        ),
    )
    refuse(
        name,
        "registrant_match fits its id",
        f"registrant_match is one of {REGISTRANT_MATCHES}, and none exactly where the id starts "
        f"{NO_PROFILE!r}.",
        lf.filter(
            ~pl.col("registrant_match").is_in(REGISTRANT_MATCHES)
            | (
                (pl.col("registrant_match") == "none")
                != pl.col("registrant_id").str.starts_with(NO_PROFILE)
            )
        ).select("edition", "registrant_name", "registrant_id", "registrant_match"),
    )
    written: list[str] = ["filename", "name", "type", "created_date"]
    refuse(
        name,
        "yearly_report + currentregister = register_editions",
        "every line of the register files is a row and every row a line (name_built null: the row "
        "is missing or differs; name null: no line has it).",
        raw.select(written)
        .join(
            lf.select(
                filename="edition",
                name="registrant_name",
                type="registrant_type",
                created_date=pl.col("record_created_at").dt.strftime("%Y-%m-%d %H:%M:%S"),
            ),
            on=written,
            how="full",
            coalesce=False,
            nulls_equal=True,
            suffix="_built",
        )
        .filter(pl.col("filename").is_null() | pl.col("filename_built").is_null()),
    )
    refuse(
        name,
        "register row_no redundant",
        "a register file lists its records by created_date, the last made first, so row_no says "
        "nothing register_editions does not. If the order is now another, decide whether to keep "
        "it.",
        raw.select(
            "filename",
            "row_no",
            "name",
            "created_date",
            place=pl.col("created_date").rank("ordinal", descending=True).over("filename"),
        ).filter(pl.col("row_no") != pl.col("place")),
    )
    refuse(
        name,
        "one record per profile",
        "an entry is one register record in every file, whatever name it has there.",
        lf.group_by("registrant_id")
        .agg(pl.col("record_created_at").unique().sort(), pl.col("registrant_name").unique().sort())
        .filter(pl.col("record_created_at").list.len() > 1),
    )
    column_checks(REGISTER_EDITIONS, REGISTER_EDITIONS_NULLABLE, built, shared)


def officers_checks(con: duckdb.DuckDBPyConnection, built: OfficersRows, shared: Shared) -> None:
    """``AssertionError`` naming the first invariant raw or ``built`` breaks, in order.

    ``officers = raw``, ``officers_displaying redundant`` (the counter above a list says what its
    rows do, so the crawl read every page of it), ``effective = the day read or published`` and
    those of ``column_checks``.
    """
    name: str = OFFICERS.name
    lf: pl.LazyFrame = built.lazy()
    lines: pl.LazyFrame = read_raw(con, RAW["public_profile_officers"], shared.version).lazy()
    refuse(
        name,
        "officers = raw",
        "every line of an officer list is a row and every row a line, with its name and role.",
        lines.select("id", "person", "role", line=(pl.col("page_no") - 1) * 50 + pl.col("row_no"))
        .join(
            lf,
            left_on=["id", "line"],
            right_on=["registrant_id", "line_no"],
            how="full",
            coalesce=False,
        )
        .filter(
            pl.col("id").is_null()
            | pl.col("registrant_id").is_null()
            | pl.col("person").ne_missing(pl.col("officer_name"))
            | pl.col("role").ne_missing(pl.col("officer_role"))
        )
        .select(
            "id",
            "line",
            "person",
            "role",
            "registrant_id",
            "line_no",
            "officer_name",
            "officer_role",
        ),
    )
    refuse(
        name,
        "officers_displaying redundant",
        "the counter above each officer list is the number of its rows, 50 to a page, and an "
        "individual has neither. A page of the list was not read, or its page size has changed: "
        "crawl again, then read the parser.",
        read_raw(con, RAW["public_profile"], shared.version)
        .lazy()
        .select("id", "name", "officers_heading", "officers_displaying")
        .join(
            lf.group_by("registrant_id").agg(rows=pl.len()),
            left_on="id",
            right_on="registrant_id",
            how="left",
        )
        .with_columns(
            expected=pl.when(pl.col("rows") > 0)
            .then(pl.format("Displaying 1-{} of {}.", pl.min_horizontal("rows", 50), "rows"))
            .when(pl.col("officers_heading").is_not_null())
            .then(pl.lit("No records to display"))
        )
        .filter(pl.col("officers_displaying").ne_missing(pl.col("expected"))),
    )
    refuse(
        name,
        "effective = the day read or published",
        f"{EFFECTIVE_DATE} is the UTC day of {AS_AT_DATE}.",
        lf.filter(pl.col(EFFECTIVE_DATE) != pl.col(AS_AT_DATE).dt.date()).select(
            *OFFICERS.key, EFFECTIVE_DATE, AS_AT_DATE
        ),
    )
    column_checks(OFFICERS, OFFICERS_NULLABLE, built, shared)


def write_registrants(con: duckdb.DuckDBPyConnection) -> int:
    """Build, check and replace every row of ``REGISTRANTS`` (``write_built``); the rows written."""
    return write_built(con, REGISTRANTS, build_registrants, registrants_checks)


def write_register_editions(con: duckdb.DuckDBPyConnection) -> int:
    """Build, check and replace every row of ``REGISTER_EDITIONS``; the rows written."""
    return write_built(con, REGISTER_EDITIONS, build_register_editions, register_editions_checks)


def write_officers(con: duckdb.DuckDBPyConnection) -> int:
    """Build, check and replace every row of ``OFFICERS`` (``write_built``); the rows written."""
    return write_built(con, OFFICERS, build_officers, officers_checks)
