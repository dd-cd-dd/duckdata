"""``filings``: the yearly index and the two searches as one list, a row per filing.

The Clerk names a filing by the address of its PDF, and so do we (``document_id``). No list has all
filings, and what two of them say of one can differ for a day, as the index is made daily and the
searches answer live: the index is followed, and what a search showed is kept beside it.
"""

from collections.abc import Mapping
from typing import Annotated, Final, Literal, TypedDict

import duckdb
import narwhals as nw
import polars as pl
from loguru import logger

from dd_clean._bioguide import bioguide_ids
from dd_clean._documents import documents_table
from dd_clean._financial_disclosures import HOUSE_ASSET_TYPES, HOUSE_REPORT_KINDS, ReportKind
from dd_clean._lake import LakeFrame, Table, columns, landed
from dd_clean._polars import CheckError, read, refuse, unique_key
from duckdata import AS_AT_DATE, EFFECTIVE_DATE, LINEAGE, SOURCED_AT
from duckdata.registry import KnownDatasetName, table

type FilerRole = Literal["member", "former_member", "candidate"]
type PdfStatus = Literal["held", "missing", "not_fetched"]

DATASET: Final[KnownDatasetName] = "house.financial_disclosures"
SITE: Final = "https://disclosures-clerk.house.gov/public_disc"
FILING_TYPES: Final[Mapping[str, str]] = {
    "FD Original": "O",
    "FD Amendment": "A",
    "Blind Trust": "B",
    "Candidate/Misc": "C",
    "FEC Non-Filer": "D",
    "Term. Exemption": "E",
    "Gift Waiver": "G",
    "New Filer": "H",
    "PTR Original": "P",
    "PTR Amendment": "P",
    "PTR Waiver": "R",
    "Termination": "T",
    "Withdrawal": "W",
    "Extension": "X",
}
"""The letter the index gives a filing that a search labels so. No index row is a ``PTR Amendment``:
the index gives ``P`` to whatever is in the folder of the PTRs."""
PTR_LABELS_END: Final = 2014
"""The first folder year in which the searches call every PTR an original, amendments too."""
LAST_REPORT: Final = 400
"""Days after leaving in which a Member can still file: a report for the last year, late."""
CANDIDATE: Final = "Congressional Candidate"
ROLES: Final[Mapping[str, FilerRole]] = {
    "": "member",
    "Former Member": "former_member",
    CANDIDATE: "candidate",
}
"""What a search writes before a seat."""
STATES: Final[Mapping[str, str]] = {
    "AK": "Alaska", "AL": "Alabama", "AR": "Arkansas", "AZ": "Arizona", "CA": "California",
    "CO": "Colorado", "CT": "Connecticut", "DE": "Delaware", "FL": "Florida", "GA": "Georgia",
    "HI": "Hawaii", "IA": "Iowa", "ID": "Idaho", "IL": "Illinois", "IN": "Indiana",
    "KS": "Kansas", "KY": "Kentucky", "LA": "Louisiana", "MA": "Massachusetts", "MD": "Maryland",
    "ME": "Maine", "MI": "Michigan", "MN": "Minnesota", "MO": "Missouri", "MS": "Mississippi",
    "MT": "Montana", "NC": "North Carolina", "ND": "North Dakota", "NE": "Nebraska",
    "NH": "New Hampshire", "NJ": "New Jersey", "NM": "New Mexico", "NV": "Nevada",
    "NY": "New York", "OH": "Ohio", "OK": "Oklahoma", "OR": "Oregon", "PA": "Pennsylvania",
    "RI": "Rhode Island", "SC": "South Carolina", "SD": "South Dakota", "TN": "Tennessee",
    "TX": "Texas", "UT": "Utah", "VA": "Virginia", "VT": "Vermont", "WA": "Washington",
    "WI": "Wisconsin", "WV": "West Virginia", "WY": "Wyoming",
    "AQ": "American Samoa", "AS": "American Samoa", "DC": "District of Columbia", "GU": "Guam",
    "MP": "Northern Mariana Islands", "PR": "Puerto Rico", "VI": "Virgin Islands",
}  # fmt: skip
"""``AQ`` and ``AS`` are both on filings of the delegate for American Samoa."""
UNEXPLAINED_STATES: Final = frozenset({"CE"})
"""On two filings, of the Member for Virginia's fifth district."""
SEAT: Final = r"^([A-Z]{2})/?(\d{2})?$"
"""``CA12``; a few filings have the state alone, and one ``KS/01``."""
NAME: Final = (
    r"^(?<last>[^,]+), (?:(?<prefix>HON|Hon\.|Dr\.|DR\.|Mr\.|MR\.|Mrs\.|Ms\.)\. )?"
    r"(?<first>[^,]+?)(?: (?<suffix>II|III|IV|Jr\.?|JR[.,]|Sr\.?|SR\.|MD)\.)?$"
)
"""A name as a search writes it: a full stop after the prefix and after the suffix, whatever they
end in (``Rouda, Hon.. Harley E. Jr..``), and ``HON`` for the ``HONORABLE`` of the index. No match
for one with a second comma, as in ``Dunn, MD, FACS, Hon.. Neal Patrick``, or with none."""
NAME_AT_COMMA: Final = r"^(?<last>.+?)(?:, (?<first>[^,]+))?$"
"""Any other name only a search has, apart at its last comma: a new filer stops no build."""


class Filings(TypedDict, closed=True):
    """The columns of ``lake.data.house.financial_disclosures.filings``."""

    document_id: nw.String
    doc_id: nw.String
    folder_year: nw.Int64
    report_kind: nw.String
    filing_type_code: nw.String
    filing_type_name: nw.String
    is_amendment: nw.Boolean
    filing_date: nw.Date
    filer_name: nw.String
    name_prefix: nw.String
    first_name: nw.String
    last_name: nw.String
    name_suffix: nw.String
    bioguide_id: nw.String
    filer_role: nw.String
    state_code: nw.String
    state_name: nw.String
    district: nw.Int64
    state_district: nw.String
    filing_year_start: nw.Int64
    filing_year_end: nw.Int64
    election_year: nw.Int64
    search_name: nw.String
    search_office: nw.String
    index_rows: nw.Int64
    member_search_rows: nw.Int64
    candidate_search_rows: nw.Int64
    pdf_url: nw.String
    pdf_status: nw.String
    pdf_missing_status: nw.Int64
    pdf_missing_at: nw.Datetime
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class AssetTypes(TypedDict, closed=True):
    """The columns of ``lake.data.house.financial_disclosures.asset_types``."""

    asset_type_code: nw.String
    asset_type_name: nw.String
    asset_type: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


type FilingsRows = Annotated[pl.DataFrame, Filings]
type AssetTypesRows = Annotated[pl.DataFrame, AssetTypes]

FILINGS: Final = Table[LakeFrame, FilingsRows](
    table("data", DATASET, "filings"),
    columns(Filings, pdf_missing_at=nw.Datetime("us", "UTC")),
    ("document_id",),
    nullable=frozenset(
        {
            "is_amendment",
            "filing_date",
            "name_prefix",
            "name_suffix",
            "bioguide_id",
            "filer_role",
            "state_code",
            "state_name",
            "district",
            "state_district",
            "filing_year_start",
            "filing_year_end",
            "election_year",
            "search_name",
            "search_office",
            "pdf_missing_status",
            "pdf_missing_at",
        }
    ),
)
ASSET_TYPES: Final = Table[LakeFrame, AssetTypesRows](
    table("data", DATASET, "asset_types"),
    columns(AssetTypes),
    ("asset_type_code",),
    nullable=frozenset({"asset_type"}),
)


def _raw(name: str, text: tuple[str, ...], **others: pl.DataType) -> Table:
    """A raw table of the dataset, in which ``text`` are the columns of text after ``others``."""
    return landed(
        table("raw", DATASET, name), pl.Schema({**others, **dict.fromkeys(text, pl.String())})
    )


YEARLY_INDEX: Final = _raw(
    "yearly_index",
    (
        "prefix",
        "last",
        "first",
        "suffix",
        "filing_type",
        "state_dst",
        "year",
        "filing_date",
        "doc_id",
    ),
    filename=pl.String(),
    row_no=pl.Int64(),
)
MEMBER_SEARCH: Final = _raw(
    "member_search", ("href", "name", "office", "filing_year", "filing"), row_no=pl.Int64()
)
CANDIDATE_SEARCH: Final = _raw(
    "candidate_search", ("href", "name", "office", "election_year", "filing"), row_no=pl.Int64()
)
ASSET_TYPE_CODES: Final = _raw("asset_type_codes", ("asset_code", "asset_name"), row_no=pl.Int64())
DOCUMENTS_MISSING: Final = landed(
    table("raw", DATASET, "documents_missing"),
    pl.Schema({"document_id": pl.String(), "url": pl.String(), "status": pl.Int32()}),
)


def _tidy(column: str) -> pl.Expr:
    """``column`` with each run of spaces as one and none around it; null where that is empty."""
    text: pl.Expr = pl.col(column).str.replace_all(r"\s+", " ").str.strip_chars()
    return text.replace("", None)


def _listed(
    con: duckdb.DuckDBPyConnection, raw: Table, version: int, count: str, **said: pl.Expr
) -> pl.LazyFrame:
    """The filings a list names, each once with what it ``said`` of it and its rows as ``count``.

    ``ValueError`` where nothing has landed. Refused where a list names a filing twice and says
    two things of it: whole repeats are all there have been.
    """
    rows: pl.LazyFrame = read(
        con, raw, columns=[c for c in raw.schema if c != "row_no"], version=version
    )
    if rows.collect().is_empty():
        raise ValueError(
            f"{raw.name} holds nothing: just scrape --from-scratch {DATASET.replace('.', ' ')}"
        )
    listed: pl.LazyFrame = (
        rows.select(**said, **{f"{c}_{count}": pl.col(c) for c in (AS_AT_DATE, SOURCED_AT)})
        .group_by(pl.all())
        .agg(pl.len().cast(pl.Int64).alias(count))
    )
    unique_key(raw.name, ("document_id",), listed, ": a list says two things of a filing")
    return listed


def build_filings(con: duckdb.DuckDBPyConnection, version: int) -> FilingsRows:
    """Every filing of the lists at the lake's snapshot ``version``, checked."""
    in_index: pl.LazyFrame = _listed(
        con,
        YEARLY_INDEX,
        version,
        "index_rows",
        document_id=pl.format(
            "{}/{}/{}",
            pl.when(pl.col("filing_type") == "P")
            .then(pl.lit("ptr-pdfs"))
            .otherwise(pl.lit("financial-pdfs")),
            "year",
            "doc_id",
        ),
        filing_type=pl.col("filing_type"),
        filing_date=pl.when(pl.col("filing_date") != "")
        .then("filing_date")
        .str.to_date("%m/%d/%Y"),
        prefix=_tidy("prefix"),
        first=_tidy("first"),
        last=_tidy("last"),
        suffix=_tidy("suffix"),
        seat=_tidy("state_dst"),
    )
    shown: dict[str, pl.Expr] = {
        "document_id": pl.col("href").str.extract(r"^public_disc/(.+)\.pdf$"),
        # some prefixes are padded with spaces before their full stop
        "search_name": _tidy("name").str.replace(" . ", ". ", literal=True),
        "search_office": _tidy("office").str.replace(" )", ")", literal=True),
        "label": pl.col("filing"),
    }
    members: pl.LazyFrame = _listed(
        con, MEMBER_SEARCH, version, "member_search_rows", **shown, years=pl.col("filing_year")
    )
    candidates: pl.LazyFrame = _listed(
        con,
        CANDIDATE_SEARCH,
        version,
        "candidate_search_rows",
        **shown,
        election_year=pl.col("election_year").cast(pl.Int64).replace(0, None),
    )
    refuse(
        FILINGS.name,
        "one_search",
        "a filing is in the search for Members or in that for candidates. Decide which is followed "
        "where both name it.",
        members.join(candidates, "document_id", "semi").select("document_id"),
    )
    searched: pl.LazyFrame = pl.concat([members, candidates], how="diagonal").with_columns(
        parsed=pl.col("search_name").str.extract_groups(NAME),
        at_comma=pl.col("search_name").str.extract_groups(NAME_AT_COMMA),
        role=pl.col("search_office").str.extract(r"^(?:(.*) \()?[^()]+\)?$").fill_null(""),
        search_seat=pl.col("search_office").str.extract(r"([^( ]+?)\)?$"),
    )
    held: pl.LazyFrame = read(
        con, documents_table(DATASET), columns=["document_id", AS_AT_DATE], version=version
    ).rename({AS_AT_DATE: "pdf_as_at"})
    missing: pl.LazyFrame = read(
        con, DOCUMENTS_MISSING, columns=["document_id", "status", AS_AT_DATE], version=version
    ).select(
        "document_id",
        pdf_missing_status=pl.col("status").cast(pl.Int64),
        pdf_missing_at=pl.col(AS_AT_DATE),
    )
    folder_year: pl.Expr = pl.col("document_id").str.extract(r"/(\d{4})/").cast(pl.Int64)

    def part(name: str) -> pl.Expr:
        """A part of the name: the index's, or where only a search names the filing, read there."""
        read_there: pl.Expr = pl.col("parsed").struct.field(name)
        if name in {"first", "last"}:
            read_there = pl.coalesce(read_there, pl.col("at_comma").struct.field(name))
        return (
            pl.when(pl.col("filing_type").is_not_null())
            .then(name)
            .otherwise(read_there.replace("HON", "HONORABLE") if name == "prefix" else read_there)
        )

    united: pl.DataFrame = (
        in_index.join(searched, "document_id", "full", coalesce=True)
        .join(held, "document_id", "left")
        .join(missing, "document_id", "left")
        .with_columns(
            pl.col("index_rows", "member_search_rows", "candidate_search_rows").fill_null(0),
            seat_or_none=pl.coalesce("seat", "search_seat"),
            code=pl.coalesce(
                "filing_type", pl.col("label").replace_strict(FILING_TYPES, default=None)
            ),
            # no index row is a PTR Amendment, so P has one label here
            name_of_type=pl.coalesce(
                "label",
                pl.col("filing_type").replace_strict(
                    {v: k for k, v in FILING_TYPES.items() if k != "PTR Amendment"}, default=None
                ),
            ),
            **{f"name_{name}": part(name) for name in ("prefix", "first", "last", "suffix")},
            **{
                c: pl.max_horizontal(
                    f"{c}_{n}"
                    for n in ("index_rows", "member_search_rows", "candidate_search_rows")
                )
                for c in (AS_AT_DATE, SOURCED_AT)
            },
        )
        .collect()
    )
    of: pl.LazyFrame = united.lazy()
    refuse(
        FILINGS.name,
        "types_known",
        "a filing's letter and label are a pair of FILING_TYPES. Find out what a new one is, and "
        "name it there.",
        of.filter(
            pl.col("code").is_null()
            | pl.col("name_of_type").is_null()
            | (pl.col("label").replace_strict(FILING_TYPES, default=None) != pl.col("filing_type"))
        ).select("document_id", "filing_type", "label"),
    )
    refuse(
        FILINGS.name,
        "offices_known",
        "an office is one of ROLES with a seat, and a seat a state of STATES with a district.",
        of.filter(
            ~pl.col("seat_or_none").str.contains(SEAT)
            | ~pl.col("seat_or_none").str.head(2).is_in([*STATES, *UNEXPLAINED_STATES])
            | ~pl.col("role").is_in([*ROLES])
        ).select("document_id", "seat", "search_office"),
    )
    composed: pl.Expr = pl.concat_str(
        pl.col("last") + ", ",
        (pl.col("prefix").replace("HONORABLE", "HON") + ". ").fill_null(""),
        "first",
        (" " + pl.col("suffix") + ".").fill_null(""),
    )
    if unparsed := united.filter(
        pl.col("filing_type").is_null(), pl.col("parsed").struct.field("last").is_null()
    )["search_name"].to_list():
        logger.warning(
            f"{FILINGS.name}: {len(unparsed):,} names only a search has are not in the form NAME "
            f"knows, and come apart at the last comma: {'; '.join(unparsed[:5])}"
        )
    if unlike := united.filter(
        (composed == pl.col("search_name"))
        & pl.col("parsed").struct.field("last").is_not_null()
        & pl.any_horizontal(
            pl.col("parsed").struct.field(name).replace("HON", "HONORABLE").ne_missing(pl.col(name))
            for name in ("prefix", "first", "last", "suffix")
        )
    )["document_id"].to_list():
        logger.warning(
            f"{len(unlike):,} names come apart by NAME otherwise than in the index, which is "
            f"followed: does it know a prefix or suffix too few? {', '.join(unlike[:5])}"
        )
    if moved := united.filter(
        (composed != pl.col("search_name")) | (pl.col("seat") != pl.col("search_seat"))
    )["document_id"].to_list():
        logger.warning(
            f"{len(moved):,} filings have another name or seat in a search than in the index, "
            f"which is followed: {', '.join(moved[:5])}"
        )
    state: pl.Expr = pl.col("seat_or_none").str.extract(SEAT)
    district: pl.Expr = pl.col("seat_or_none").str.extract(SEAT, 2)
    of_candidates: ReportKind = "candidate"
    listed_on: pl.Expr = pl.col(AS_AT_DATE).dt.date()
    built: pl.DataFrame = united.with_columns(folder_year=folder_year).select(
        "document_id",
        pl.col("document_id").str.extract(r"(\d+)$").alias("doc_id"),
        "folder_year",
        pl.when((pl.col("code") == "O") & (pl.col("role") == CANDIDATE))
        .then(pl.lit(of_candidates))
        .otherwise(pl.col("code").replace_strict(HOUSE_REPORT_KINDS, default=None))
        .alias("report_kind"),
        pl.col("code").alias("filing_type_code"),
        pl.col("name_of_type").alias("filing_type_name"),
        pl.when(
            (pl.col("name_of_type") != "PTR Original") | (pl.col("folder_year") < PTR_LABELS_END)
        )
        .then(pl.col("name_of_type").is_in(["FD Amendment", "PTR Amendment"]))
        .alias("is_amendment"),
        "filing_date",
        pl.concat_str(
            "name_first", "name_last", "name_suffix", separator=" ", ignore_nulls=True
        ).alias("filer_name"),
        "name_prefix",
        pl.col("name_first").alias("first_name"),
        pl.col("name_last").alias("last_name"),
        "name_suffix",
        pl.col("role").replace_strict(ROLES, return_dtype=pl.String()).alias("filer_role"),
        state.alias("state_code"),
        state.replace_strict(STATES, default=None).alias("state_name"),
        district.cast(pl.Int64).alias("district"),
        pl.concat_str(state, district.fill_null("")).alias("state_district"),
        pl.col("years")
        .str.extract(r"^(\d{4})( - \d{4})?$")
        .cast(pl.Int64)
        .alias("filing_year_start"),
        pl.col("years")
        .str.extract(r"^(?:\d{4} - )?(\d{4})$")
        .cast(pl.Int64)
        .alias("filing_year_end"),
        "election_year",
        "search_name",
        "search_office",
        "index_rows",
        "member_search_rows",
        "candidate_search_rows",
        pl.format("{}/{}.pdf", pl.lit(SITE), "document_id").alias("pdf_url"),
        pl.when(pl.col("pdf_as_at").is_not_null())
        .then(pl.lit("held"))
        .when(pl.col("pdf_missing_at").is_not_null())
        .then(pl.lit("missing"))
        .otherwise(pl.lit("not_fetched"))
        .alias("pdf_status"),
        "pdf_missing_status",
        "pdf_missing_at",
        # an undated filing was there by the end of its year, by the day it was listed and by
        # the day its PDF was last changed
        pl.when(pl.col("filing_date") <= listed_on)
        .then("filing_date")
        .otherwise(
            pl.min_horizontal(
                pl.date("folder_year", 12, 31), listed_on, pl.col("pdf_as_at").dt.date()
            )
        )
        .alias(EFFECTIVE_DATE),
        AS_AT_DATE,
        SOURCED_AT,
    )
    sat: pl.Expr = pl.col("filer_role").is_in(["member", "former_member"])
    ids: pl.DataFrame = bioguide_ids(
        con,
        FILINGS.name,
        built.filter(sat).select(
            "last_name",
            "state_code",
            key="document_id",
            first_names="first_name",
            chamber=pl.lit("house"),
            day=pl.coalesce("filing_date", pl.date("folder_year", 6, 1)),
            least=0,
        ),
        version=version,
        after=LAST_REPORT,
    )
    built = (
        built.join(ids, left_on="document_id", right_on="key", how="left")
        .select(FILINGS.schema.names())
        .sort("document_id")
    )
    unique_key(FILINGS.name, FILINGS.key, built.lazy())
    refuse(
        FILINGS.name,
        "years_read",
        "the search for Members shows a year or two, as 2012 - 2013.",
        built.lazy()
        .filter((pl.col("member_search_rows") > 0) & pl.col("filing_year_end").is_null())
        .select("document_id"),
    )
    for raw in (YEARLY_INDEX, MEMBER_SEARCH, CANDIDATE_SEARCH):
        name: str = raw.name.rpartition(".")[2].removeprefix("yearly_") + "_rows"
        landed_rows: int = read(con, raw, columns=["row_no"], version=version).collect().height
        if built[name].sum() != landed_rows:
            raise CheckError(
                "rows_reconcile",
                f"{FILINGS.name} failed check rows_reconcile: {name} adds up to "
                f"{built[name].sum():,}, {raw.name} has {landed_rows:,} rows",
            )
    if not FILINGS.staged(built):
        raise ValueError(f"{FILINGS.name} was built with other columns: {built.schema}")
    return built


def build_asset_types(con: duckdb.DuckDBPyConnection, version: int) -> AssetTypesRows:
    """The key to the asset codes at the lake's snapshot ``version``."""
    built: pl.DataFrame = (
        read(con, ASSET_TYPE_CODES, columns=["asset_code", "asset_name", *LINEAGE], version=version)
        .rename({"asset_code": "asset_type_code", "asset_name": "asset_type_name"})
        .with_columns(
            asset_type=pl.col("asset_type_code").replace_strict(HOUSE_ASSET_TYPES, default=None)
        )
        .select(ASSET_TYPES.schema.names())
        .sort("asset_type_code")
        .collect()
    )
    unique_key(ASSET_TYPES.name, ASSET_TYPES.key, built.lazy())
    if new := built.filter(pl.col("asset_type").is_null())["asset_type_code"].to_list():
        logger.warning(f"{ASSET_TYPES.name}: codes not in HOUSE_ASSET_TYPES yet: {', '.join(new)}")
    if not ASSET_TYPES.staged(built):
        raise ValueError(f"{ASSET_TYPES.name} was built with other columns: {built.schema}")
    return built
