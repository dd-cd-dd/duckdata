"""The Senate's gift rule travel filings into ``lake.data.senate.gift_travel``.

``filings`` has a row per filing that any landing of the Senate's index lists, ``documents`` and
``pages`` the PDFs of them (``dd_clean._documents``), which are scans without text. The columns:
``incubator/V55__data_senate_gift_travel.sql``.
"""

from collections.abc import Mapping
from typing import Annotated, Final, Literal, TypedDict

import duckdb
import narwhals as nw
import polars as pl

from dd_clean._documents import documents_table, write_documents
from dd_clean._lake import LakeFrame, Table, columns, landed
from dd_clean._polars import read, refuse, replace, snapshot, unique_key
from duckdata import LINEAGE, SOURCED_AT
from duckdata.registry import KnownDatasetName, table

type FilerRole = Literal["member", "employee"]

DATASET: Final[KnownDatasetName] = "senate.gift_travel"
WORKERS: Final = 2
"""Processes that read PDFs: a scan can take one of them hundreds of MB."""
ROLES: Final[Mapping[str, FilerRole]] = {
    "Member Reimbursed Travel": "member",
    "Employee Reimbursed Travel": "employee",
}
"""Who files a report of each title."""
SENATORS: Final[Mapping[str, str]] = {
    "ALSOBROOKS, ANGELA": "A000382", "ARMSTRONG, ALAN": "A000383", "BALDWIN, TAMMY": "B001230",
    "BANKS, JIM": "B001299", "BARRASSO, JOHN": "B001261", "BENNET, MICHAEL": "B001267",
    "BLACKBURN, MARSHA": "B001243", "BLUMENTHAL, RICHARD": "B001277",
    "BLUNT ROCHESTER,LISA": "B001303", "BOOKER, CORY": "B001288", "BOOZMAN, JOHN": "B001236",
    "BRAUN, MIKE": "B001310", "BRITT, KATIE": "B001319", "BROWN, SHERROD": "B000944",
    "BUDD,TED": "B001305", "BUTLER, LAPHONZA": "B001320", "BUTLER., LAPHONZA": "B001320",
    "CANTWELL, MARIA": "C000127", "CAPITO, SHELLEY MOORE": "C001047", "CARDIN, BEN": "C000141",
    "CARPER, TOM": "C000174", "CASEY, BOB": "C001070", "CASSIDY, BILL": "C001075",
    "COLLINS, SUSAN": "C001035", "COONS, CHRIS": "C001088", "CORNYN, JOHN": "C001056",
    "CORTEZ MASTO, CATHERINE": "C001113", "COTTON, TOM": "C001095", "CRAMER, KEVIN": "C001096",
    "CRAPO, MIKE": "C000880", "CRUZ, TED": "C001098", "CURTIS, JOHN": "C001114",
    "DAINES, STEVE": "D000618", "DUCKWORTH, TAMMY": "D000622", "DURBIN, RICHARD": "D000563",
    "ERNST, JONI": "E000295", "FETTERMAN, JOHN": "F000479", "FISCHER, DEBRA": "F000463",
    "GALLEGO, RUBEN": "G000574", "GILLIBRAND, KIRSTEN": "G000555", "GRAHAM, LINDSEY": "G000359",
    "GRASSLEY, CHUCK": "G000386", "HAGERTY, BILL": "H000601", "HASSAN, MAGGIE": "H001076",
    "HAWLEY, JOSH": "H001089", "HEINRICH, MARTIN": "H001046", "HICKENLOOPER, JOHN": "H000273",
    "HIRONO, MAZIE": "H001042", "HOEVEN, JOHN": "H001061", "HUSTED, JON": "H001104",
    "HYDE-SMITH, CINDY": "H001079", "JOHNSON, RON": "J000293", "JUSTICE, JIM": "J000312",
    "KAINE, TIM": "K000384", "KELLY, MARK": "K000377", "KENNEDY, JOHN": "K000393",
    "KIM, ANDY": "K000394", "KING, ANGUS": "K000383", "KLOBUCHAR, AMY": "K000367",
    "LANKFORD, JAMES": "L000575", "LEE, MIKE": "L000577", "LUJAN, BEN RAY": "L000570",
    "LUMMIS, CYNTHIA": "L000571", "MANCHIN, JOE": "M001183", "MARKEY, ED": "M000133",
    "MARSHALL, ROGER": "M001198", "MCCONNELL, MITCH": "M000355", "MCCORMICK, DAVID": "M001243",
    "MENENDEZ, ROBERT": "M000639", "MERKLEY, JEFF": "M001176", "MOODY, ASHLEY": "M001244",
    "MORAN, JERRY": "M000934", "MORENO, BERNIE": "M001242", "MULLIN, MARKWAYNE": "M001190",
    "MURKOWSKI, LISA": "M001153", "MURPHY, CHRIS": "M001169", "MURRAY, PATTY": "M001111",
    "OSSOFF, JON": "O000174", "PADILLA, ALEX": "P000145", "PAUL, RAND": "P000603",
    "PETERS, GARY": "P000595", "PORTMAN, ROB": "P000449", "REED, JACK": "R000122",
    "RICKETTS, PETE": "R000618", "RISCH, JAMES E": "R000584", "ROMNEY, MITT": "R000615",
    "ROSEN, JACKY": "R000608", "ROUNDS, MIKE": "R000605", "RUBIO, MARCO": "R000595",
    "SANDERS, BERNARD": "S000033", "SASSE, BEN": "S001197", "SCHATZ, BRIAN": "S001194",
    "SCHIFF, ADAM": "S001150", "SCHMITT, ERIC": "S001227", "SCHUMER, CHUCK": "S000148",
    "SCOTT, RICK": "S001217", "SCOTT, TIM": "S001184", "SHAHEEN, JEANNE": "S001181",
    "SHEEHY, TIM": "S001232", "SINEMA, KYRSTEN": "S001191", "SLOTKIN, ELISSA": "S001208",
    "SMITH, TINA": "S001203", "STABENOW, DEBBIE": "S000770", "SULLIVAN, DAN": "S001198",
    "THUNE, JOHN": "T000250", "TILLIS, THOM": "T000476", "TOOMEY, PAT": "T000461",
    "TUBERVILLE, TOMMY": "T000278", "VAN HOLLEN, CHRIS": "V000128", "VANCE, J.D.": "V000137",
    "WARNER, MARK": "W000805", "WARNOCK, RAPHAEL": "W000790", "WARREN, ELIZABETH": "W000817",
    "WELCH, PETER": "W000800", "WHITEHOUSE, SHELDON": "W000802", "WICKER, ROGER": "W000437",
    "WYDEN, RON": "W000779", "YOUNG, TODD": "Y000064",
}  # fmt: skip
"""The Bioguide ID of each Senator, by the index's name of the office: from the Senate's lists of
Senators and of former Senators, and for Lindsey Graham from GPO's Congressional Directory."""
OTHER_OFFICES: Final = frozenset({"BERRY, SONCERIA"})
"""Offices of no Senator: she was the Secretary of the Senate."""
TRIP: Final = (
    "filer_last_name",
    "filer_first_name",
    "office_name",
    "begin_travel_date",
    "end_travel_date",
)
"""What filings of one trip have in common: the index has no word for it."""


class Filings(TypedDict, closed=True):
    """The columns of ``lake.data.senate.gift_travel.filings``."""

    document_id: nw.String
    filer_last_name: nw.String
    filer_first_name: nw.String
    filer_role: nw.String
    office_name: nw.String
    senator_bioguide_id: nw.String
    report_title: nw.String
    begin_travel_date: nw.Date
    end_travel_date: nw.Date
    date_received: nw.Date
    transaction_date: nw.Date
    reporting_year: nw.Int64
    trip_filing_no: nw.Int64
    trip_filing_count: nw.Int64
    page_count: nw.Int64
    pdf_url: nw.String
    pdf_held: nw.Boolean
    in_index: nw.Boolean
    index_version_count: nw.Int64
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


type FilingsRows = Annotated[pl.DataFrame, Filings]

FILINGS: Final = Table[LakeFrame, FilingsRows](
    table("data", DATASET, "filings"),
    columns(Filings),
    ("document_id",),
    nullable=frozenset({"senator_bioguide_id"}),
)
INDEX: Final = landed(
    table("raw", DATASET, "filings"),
    pl.Schema(
        {
            "document_id": pl.String(),
            "last_name": pl.String(),
            "first_name": pl.String(),
            "office_name": pl.String(),
            "reporting_year": pl.Int32(),
            "begin_travel_date": pl.Date(),
            "end_travel_date": pl.Date(),
            "date_received": pl.Date(),
            "transaction_date": pl.Date(),
            "pages": pl.Int32(),
            "report_title": pl.String(),
            "doc_url": pl.String(),
        }
    ),
)


def build_filings(con: duckdb.DuckDBPyConnection, version: int) -> FilingsRows:
    """Every filing of the index at the lake's snapshot ``version``, as last listed, checked.

    The Senate drops a filing four years after it was received, so the current landing says only
    which filings are still listed: what is said of one comes from the last landing that lists it.
    """
    current: pl.LazyFrame = read(con, INDEX, columns=["document_id"], version=version)
    # every landing, unlike any other read of raw: a filing dropped since is in the earlier ones
    listed: pl.LazyFrame = pl.DataFrame(
        con.sql(f"from {INDEX.name} at (version => {version:d})")
    ).lazy()
    held: pl.LazyFrame = read(
        con, documents_table(DATASET), columns=["document_id"], version=version
    )
    said: list[str] = [c for c in INDEX.schema if c not in LINEAGE]
    trip_order = pl.struct("date_received", "transaction_date", "document_id")
    built: pl.DataFrame = (
        listed.with_columns(
            index_version_count=pl.struct(said).n_unique().over("document_id").cast(pl.Int64)
        )
        .filter(pl.col(SOURCED_AT) == pl.col(SOURCED_AT).max().over("document_id"))
        .rename(
            {
                "last_name": "filer_last_name",
                "first_name": "filer_first_name",
                "pages": "page_count",
                "doc_url": "pdf_url",
            }
        )
        .join(current.with_columns(in_index=True).unique(), "document_id", "left")
        .join(held.with_columns(pdf_held=True), "document_id", "left")
        .with_columns(
            pl.col("in_index", "pdf_held").fill_null(value=False),
            pl.col("reporting_year", "page_count").cast(pl.Int64),
            filer_role=pl.col("report_title").replace_strict(ROLES, default=None),
            senator_bioguide_id=pl.col("office_name").replace_strict(SENATORS, default=None),
            trip_filing_no=trip_order.rank("ordinal").over(TRIP).cast(pl.Int64),
            trip_filing_count=pl.len().over(TRIP).cast(pl.Int64),
        )
        .select(FILINGS.schema.names())
        .sort("document_id")
        .collect()
    )
    if not FILINGS.staged(built):  # only narrows the type: the select above gives the columns
        raise ValueError(f"{FILINGS.name} has drifted from its schema: {built.schema}")
    if built.is_empty():
        raise ValueError(
            f"{INDEX.name} holds nothing: just scrape --from-scratch {DATASET.replace('.', ' ')}"
        )
    unique_key(FILINGS.name, FILINGS.key, built.lazy())
    refuse(
        FILINGS.name,
        "titles_known",
        "a report's title is one of ROLES. Find out who files a new one, and name it there.",
        built.lazy().filter(pl.col("filer_role").is_null()).select("document_id", "report_title"),
    )
    refuse(
        FILINGS.name,
        "offices_known",
        "an office is a Senator's of SENATORS or one of OTHER_OFFICES. Add a new one there.",
        built.lazy()
        .filter(
            pl.col("senator_bioguide_id").is_null() & ~pl.col("office_name").is_in(OTHER_OFFICES)
        )
        .select("office_name")
        .unique()
        .sort("office_name"),
    )
    refuse(
        FILINGS.name,
        "members_in_their_own_office",
        "a Member's report is of the Senator whose office it names, so has the Senator's id.",
        built.lazy()
        .filter(
            (pl.col("filer_role") == "member")
            & (pl.col("office_name").str.extract(r"^([^,]+?)\.?,") != pl.col("filer_last_name"))
        )
        .select("document_id", "filer_last_name", "filer_first_name", "office_name"),
    )
    refuse(
        FILINGS.name,
        "documents_listed",
        "every PDF held is of a filing that some landing of the index lists.",
        held.join(built.lazy(), "document_id", "anti"),
    )
    return built


def build(con: duckdb.DuckDBPyConnection) -> dict[str, int]:
    """Read the PDFs not read yet, then build the filings anew; the rows each table then has.

    A crawl still running does no harm: ``pdf_held`` is false for a PDF not yet landed.
    """
    rows: dict[str, int] = write_documents(con, DATASET, workers=WORKERS)
    return {FILINGS.name: replace(con, FILINGS, build_filings(con, snapshot(con))), **rows}
