"""The House's gift travel filings into ``lake.data.house.gift_travel``.

``filings`` has a row per filing that any landing of the Clerk's yearly files or of the search
lists, ``destinations`` a row per place it names, ``index_entries`` what each yearly file says of it
now, ``documents`` and ``pages`` the PDFs (``dd_clean._documents``), and the tables of
``dd_clean.house._trips`` what the forms in them say. The columns:
``incubator/V51__data_house_gift_travel.sql``, and V52 for the forms.
"""

from collections.abc import Mapping
from typing import Annotated, Final, Literal, NamedTuple, TypedDict

import duckdb
import narwhals as nw
import polars as pl
from loguru import logger

from dd_clean._bioguide import STAFF_STAY, bioguide_ids
from dd_clean._documents import documents_table, write_documents
from dd_clean._lake import LakeFrame, Table, columns, landed
from dd_clean._polars import read, refuse, replace_together, snapshot, unique_key
from dd_clean.house._places import STATES, place
from dd_clean.house._trips import write_trips
from duckdata import AS_AT_DATE, EFFECTIVE_DATE, LINEAGE, SOURCED_AT
from duckdata.registry import KnownDatasetName, table

type FilerRole = Literal["member", "employee"]

DATASET: Final[KnownDatasetName] = "house.gift_travel"
WORKERS: Final = 2
"""Processes that read PDFs: a scan can take one of them hundreds of MB."""
GAP: Final = 20
"""At most this many filings may the yearly files and the search tell differently: the search is
read live, the files are made the night before. On 2026-12-31 there was none."""
ROLES: Final[Mapping[str, FilerRole]] = {"MT": "member", "ST": "employee"}
"""Whose trips the PDFs of each folder are, but for a few put in the other."""


class Filings(TypedDict, closed=True):
    """The columns of ``lake.data.house.gift_travel.filings``."""

    document_id: nw.String
    filing_year: nw.Int64
    is_amendment: nw.Boolean
    filer_name: nw.String
    filer_role_code: nw.String
    filer_role: nw.String
    member_name: nw.String
    member_last_name: nw.String
    member_first_name: nw.String
    member_bioguide_id: nw.String
    state_code: nw.String
    state_name: nw.String
    district: nw.Int64
    state_district: nw.String
    departure_date: nw.Date
    return_date: nw.Date
    destinations: nw.List
    sponsor: nw.String
    sponsor_lines: nw.List
    trip_filing_no: nw.Int64
    trip_filing_count: nw.Int64
    pdf_url: nw.String
    pdf_held: nw.Boolean
    in_index: nw.Boolean
    in_search: nw.Boolean
    is_withdrawn: nw.Boolean
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class Destinations(TypedDict, closed=True):
    """The columns of ``lake.data.house.gift_travel.destinations``."""

    document_id: nw.String
    destination_no: nw.Int64
    destination: nw.String
    country: nw.String
    us_state_code: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class IndexEntries(TypedDict, closed=True):
    """The columns of ``lake.data.house.gift_travel.index_entries``."""

    index_file: nw.String
    document_id: nw.String
    first_row_no: nw.Int64
    row_count: nw.Int64
    filing_year: nw.Int64
    filing_type: nw.String
    filer_name: nw.String
    member_name: nw.String
    state_code: nw.String
    district_code: nw.String
    departure_date: nw.Date
    return_date: nw.Date
    destination: nw.String
    sponsor: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


type FilingsRows = Annotated[pl.DataFrame, Filings]
type DestinationsRows = Annotated[pl.DataFrame, Destinations]
type IndexEntriesRows = Annotated[pl.DataFrame, IndexEntries]


class Built(NamedTuple):
    """The rows of the three tables made from the two lists, of one snapshot of the lake."""

    filings: FilingsRows
    destinations: DestinationsRows
    index_entries: IndexEntriesRows


_TEXTS: Final = nw.List(nw.String())
FILINGS: Final = Table[LakeFrame, FilingsRows](
    table("data", DATASET, "filings"),
    columns(Filings, destinations=_TEXTS, sponsor_lines=_TEXTS),
    ("document_id",),
    nullable=frozenset(
        {
            "filing_year", "filer_name", "filer_role_code", "filer_role", "member_bioguide_id",
            "state_code",
            "state_name", "district", "state_district", "departure_date", "return_date",
            "sponsor", "trip_filing_no", "trip_filing_count", "pdf_url",
        }
    ),
)  # fmt: skip
DESTINATIONS: Final = Table[LakeFrame, DestinationsRows](
    table("data", DATASET, "destinations"),
    columns(Destinations),
    ("document_id", "destination_no"),
    nullable=frozenset({"country", "us_state_code"}),
)
INDEX_ENTRIES: Final = Table[LakeFrame, IndexEntriesRows](
    table("data", DATASET, "index_entries"),
    columns(IndexEntries),
    ("index_file", "document_id"),
    nullable=frozenset(
        {
            "filer_name", "state_code", "district_code", "departure_date", "return_date",
            "destination", "sponsor",
        }
    ),
)  # fmt: skip
INDEX: Final = landed(
    table("raw", DATASET, "yearly_index"),
    pl.Schema(
        {
            "filename": pl.String(),
            "row_no": pl.Int32(),
            **dict.fromkeys(
                (
                    "doc_id", "filer_name", "member_name", "state", "district", "year",
                    "destination", "filing_type", "departure_date", "return_date",
                    "travel_sponsor",
                ),
                pl.String(),
            ),
        }
    ),
)  # fmt: skip
SEARCH: Final = landed(
    table("raw", DATASET, "search_results"),
    pl.Schema(
        {
            "doc_id": pl.String(),
            "pdf_path": pl.String(),
            "member_name": pl.String(),
            "is_amendment": pl.Boolean(),
            "filer_name": pl.String(),
            "destinations": pl.List(pl.String()),
            "travel_dates": pl.String(),
            "travel_dates_sort": pl.String(),
            "sponsor": pl.String(),
        }
    ),
)


def build_lists(con: duckdb.DuckDBPyConnection, version: int) -> Built:
    """The three tables from the yearly files and the search at the snapshot ``version``, checked.

    The Clerk drops a filing six years after it was received, and blanks the row of one withdrawn.
    So what is said of a filing comes from the last landing that says it, of any age: from the
    search, which is live, then from the newest file that has the value. The current landings say
    only which filings are listed still.
    """

    # every landing, where any other build reads the current one: a filing dropped is in an older
    def ever(raw: Table) -> pl.LazyFrame:
        return pl.DataFrame(con.sql(f"from {raw.name} at (version => {version:d})")).lazy()

    def spaced(text: pl.Expr) -> pl.Expr:
        """Without the spaces at its ends and all but one of any others in a row."""
        return text.str.replace_all(r"\s+", " ").str.strip_chars()

    entry: list[str] = ["filename", SOURCED_AT, "doc_id"]
    entries: pl.DataFrame = (
        ever(INDEX)
        .sort("row_no")
        .group_by(entry, maintain_order=True)
        .agg(
            pl.col("row_no").first().cast(pl.Int64).alias("first_row_no"),
            pl.len().cast(pl.Int64).alias("row_count"),
            pl.col("destination").alias("places"),
            pl.struct(pl.exclude("row_no", "destination", *entry)).n_unique().alias("said"),
            pl.exclude("row_no", "destination", *entry).first(),
        )
        .with_columns(pl.col(pl.String).exclude("filename", "doc_id").replace("", None))
        .with_columns(
            pl.col("departure_date", "return_date").str.to_date("%m/%d/%Y"),
            pl.col("year").cast(pl.Int64),
            destination=pl.col("places").list.join(", ").replace("", None),
        )
        # of two files that list a filing, the one named for the later year is made every night
        .sort("filename", SOURCED_AT, descending=True)
        .collect()
    )
    refuse(
        INDEX_ENTRIES.name,
        "one_row_per_destination",
        "rows of one filing in one file differ in the destination alone.",
        entries.lazy().filter(pl.col("said") > 1).select("filename", "doc_id"),
    )
    index: pl.LazyFrame = read(
        con, INDEX, columns=["filename", SOURCED_AT, "doc_id"], version=version
    ).unique()
    index_entries: pl.DataFrame = (
        entries.lazy()
        .join(index, entry, "semi")
        .rename(
            {
                "filename": "index_file",
                "doc_id": "document_id",
                "year": "filing_year",
                "state": "state_code",
                "district": "district_code",
                "travel_sponsor": "sponsor",
            }
        )
        .select(INDEX_ENTRIES.schema.names())
        .sort(INDEX_ENTRIES.key)
        .collect()
    )

    dates: pl.Expr = pl.col("travel_dates").str.split(" - ")
    search: pl.LazyFrame = (
        ever(SEARCH)
        .filter(pl.col(SOURCED_AT) == pl.col(SOURCED_AT).max().over("doc_id"))
        .select(
            "doc_id",
            "is_amendment",
            "destinations",
            *LINEAGE,
            member_name=spaced(pl.col("member_name")),
            filer_name=spaced(pl.col("filer_name")),
            sponsor=pl.col("sponsor").replace("", None),
            departure_date=dates.list.first().str.to_date("%m/%d/%Y"),
            return_date=dates.list.last().str.to_date("%m/%d/%Y"),
            filer_role_code=pl.col("pdf_path").str.split("/").list.get(1),
            filing_year=pl.col("pdf_path").str.split("/").list.get(2).cast(pl.Int64),
            pdf_url=pl.concat_str(
                pl.lit("https://disclosures-clerk.house.gov/"), pl.col("pdf_path")
            ),
        )
    )
    whole: pl.Expr = pl.col("return_date").is_not_null()
    indexed: pl.LazyFrame = (
        entries.lazy()
        .with_columns(spaced(pl.col("filer_name", "member_name")))
        .group_by("doc_id", maintain_order=True)
        .agg(
            whole.first().alias("last_whole"),
            # a blank row is always an Original of the year of its file, whatever was filed when
            pl.col("year").filter(whole).first().alias("filing_year"),
            (
                pl.coalesce(
                    pl.col("filing_type").filter(whole).first(), pl.col("filing_type").first()
                )
                == "Amendment"
            ).alias("is_amendment"),
            pl.coalesce(
                pl.col(EFFECTIVE_DATE).filter(whole).first(), pl.col(EFFECTIVE_DATE).first()
            ).alias(EFFECTIVE_DATE),
            # the files escape an ampersand twice in a few places, and nowhere else
            pl.col("places")
            .filter(whole)
            .first()
            .list.eval(pl.element().str.replace_all("&amp;", "&", literal=True))
            .alias("destinations"),
            pl.col("travel_sponsor").drop_nulls().first().alias("sponsor"),
            pl.col(
                "filer_name", "member_name", "state", "district", "departure_date", "return_date"
            )
            .drop_nulls()
            .first(),
            pl.col(AS_AT_DATE, SOURCED_AT).max(),
        )
    )
    both: list[str] = [
        "filing_year", "is_amendment", "filer_name", "member_name", "departure_date",
        "return_date", "destinations", "sponsor", EFFECTIVE_DATE,
    ]  # fmt: skip
    current: pl.LazyFrame = read(con, SEARCH, columns=["doc_id"], version=version)
    held: pl.LazyFrame = read(
        con, documents_table(DATASET), columns=["document_id"], version=version
    )
    joined: pl.DataFrame = (
        indexed.join(search, "doc_id", "full", suffix="_listed", coalesce=True)
        .join(index.select("doc_id", in_index=True).unique(), "doc_id", "left")
        .join(current.with_columns(in_search=True), "doc_id", "left")
        .join(held.select(doc_id="document_id", pdf_held=True), "doc_id", "left")
        .with_columns(pl.col("in_index", "in_search", "pdf_held").fill_null(value=False))
        .collect()
    )
    untold = joined.lazy().filter(
        pl.col("in_index", "in_search"),
        pl.any_horizontal(
            pl.col(c).ne_missing(pl.col(f"{c}_listed")) for c in both if c != "destinations"
        )
        | (pl.col("destinations").list.join(", ").str.split("").list.sort()
           != pl.col("destinations_listed").list.join(", ").str.split("").list.sort()),
    )  # fmt: skip
    differ: list[str] = untold.collect()["doc_id"].to_list()
    if differ:
        logger.warning(f"told differently by the files and the search: {', '.join(differ[:50])}")
    refuse(
        FILINGS.name,
        "lists_agree",
        f"the yearly files and the search say the same of a filing, but for {GAP} at most.",
        untold.filter(len(differ) > GAP).select("doc_id"),
    )

    lines: pl.Expr = pl.col("sponsor").str.split("\n").list.eval(spaced(pl.element()))
    trip: list[pl.Expr] = [
        pl.col("filer_name").str.to_lowercase(),
        pl.col("departure_date"),
        pl.col("return_date"),
        pl.col("is_withdrawn"),
    ]
    filings: pl.DataFrame = (
        joined.lazy()
        .with_columns(
            is_withdrawn=~pl.col("in_search") & ~pl.col("last_whole").fill_null(value=True)
        )
        .with_columns(pl.coalesce(f"{c}_listed", c).alias(c) for c in both)
        .with_columns(
            pl.max_horizontal(c, f"{c}_listed").alias(c) for c in (AS_AT_DATE, SOURCED_AT)
        )
        .rename({"doc_id": "document_id", "state": "state_code"})
        .with_columns(
            pl.col("destinations").fill_null([])
            .list.eval(spaced(pl.element()).str.strip_chars_end(" ,")),
            filer_role=pl.col("filer_role_code").replace_strict(ROLES, default=None),
            member_last_name=pl.col("member_name").str.extract(r"^(.*?), "),
            member_first_name=pl.col("member_name").str.extract(r"^.*?, (.*)$"),
            state_name=pl.col("state_code").replace_strict(STATES, default=None),
            district=pl.col("district").cast(pl.Int64),
            state_district=pl.col("state_code") + pl.col("district").str.zfill(2),
            sponsor=spaced(pl.col("sponsor")),
            sponsor_lines=lines.fill_null([]).list.eval(
                pl.element().filter(pl.element() != "")
            ),
            trip_filing_no=pl.when(~pl.col("is_withdrawn")).then(
                pl.struct("is_amendment", "document_id").rank("ordinal").over(trip)
            ).cast(pl.Int64),
            trip_filing_count=pl.when(~pl.col("is_withdrawn")).then(
                pl.len().over(trip)
            ).cast(pl.Int64),
        )
        .collect()
    )  # fmt: skip
    ids: pl.DataFrame = bioguide_ids(
        con,
        FILINGS.name,
        filings.filter(pl.col("member_last_name").is_not_null()).select(
            "state_code",
            key="document_id",
            last_name="member_last_name",
            first_names="member_first_name",
            chamber=pl.lit("house"),
            # a filing that is withdrawn can have no dates
            day=pl.coalesce("departure_date", pl.date("filing_year", 6, 1)),
            least=pl.col("state_code").is_null(),  # a surname will do with its State
        ),
        version=version,
        after=STAFF_STAY,
    ).rename({"key": "document_id", "bioguide_id": "member_bioguide_id"})
    filings = (
        filings.join(ids, "document_id", "left").select(FILINGS.schema.names()).sort("document_id")
    )
    named: list[str] = filings["destinations"].explode().drop_nulls().unique().sort().to_list()
    places = pl.LazyFrame(
        [(text, *place(text)) for text in named],
        {"destination": pl.String(), "country": pl.String(), "us_state_code": pl.String()},
        orient="row",
    )
    destinations: pl.DataFrame = (
        filings.lazy()
        .filter(pl.col("destinations").list.len() > 0)
        .select(
            "document_id",
            pl.int_ranges(1, pl.col("destinations").list.len() + 1).alias("destination_no"),
            pl.col("destinations").alias("destination"),
            *LINEAGE,
        )
        .explode("destination_no", "destination")
        .join(places, "destination", "left")
        .select(DESTINATIONS.schema.names())
        .sort(DESTINATIONS.key)
        .collect()
    )
    if filings.is_empty():
        raise ValueError(
            f"{INDEX.name} holds nothing: just scrape --from-scratch house gift_travel"
        )
    if not (
        FILINGS.staged(filings)
        and DESTINATIONS.staged(destinations)
        and INDEX_ENTRIES.staged(index_entries)
    ):  # only narrows the types: the selects above give the columns
        raise ValueError(f"{DATASET}: the rows to write have drifted from their schemas")

    unique_key(FILINGS.name, FILINGS.key, filings.lazy())
    unique_key(DESTINATIONS.name, DESTINATIONS.key, destinations.lazy())
    unique_key(INDEX_ENTRIES.name, INDEX_ENTRIES.key, index_entries.lazy())
    refuse(
        FILINGS.name,
        "filings_whole",
        "a filing that is not withdrawn has a filer, dates, a sponsor and a destination.",
        filings.lazy()
        .filter(
            ~pl.col("is_withdrawn"),
            pl.any_horizontal(
                pl.col("filer_name", "departure_date", "return_date", "sponsor").is_null()
            )
            | (pl.col("destinations").list.len() == 0),
        )
        .select("document_id", "filer_name", "departure_date", "return_date", "sponsor"),
    )
    refuse(
        FILINGS.name,
        "codes_known",
        "a state is one of STATES, a folder one of ROLES. Find out what a new one is, and add it.",
        filings.lazy()
        .filter(
            (pl.col("state_code").is_not_null() & pl.col("state_name").is_null())
            | (pl.col("filer_role_code").is_not_null() & pl.col("filer_role").is_null())
        )
        .select("document_id", "state_code", "filer_role_code"),
    )
    refuse(
        FILINGS.name,
        "documents_listed",
        "every PDF held is of a filing that some landing of the search lists.",
        held.join(filings.lazy().filter(pl.col("pdf_url").is_not_null()), "document_id", "anti"),
    )
    return Built(filings, destinations, index_entries)


def build(con: duckdb.DuckDBPyConnection) -> dict[str, int]:
    """Read the PDFs not read yet, then make the other tables anew; the rows each table then has.

    A crawl still running does no harm: ``pdf_held`` is false for a PDF not yet landed.
    """
    rows: dict[str, int] = write_documents(con, DATASET, workers=WORKERS)
    rows |= write_trips(con, workers=WORKERS)
    built: Built = build_lists(con, snapshot(con))
    replace_together(
        con,
        [
            (FILINGS, built.filings),
            (DESTINATIONS, built.destinations),
            (INDEX_ENTRIES, built.index_entries),
        ],
    )
    return {
        FILINGS.name: len(built.filings),
        DESTINATIONS.name: len(built.destinations),
        INDEX_ENTRIES.name: len(built.index_entries),
        **rows,
    }
