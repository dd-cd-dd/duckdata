"""``reports`` and the tables beside it: what the eFD's list, its filters and its pages say.

The list names every report and ``_pages.read_page`` reads the page of each that the lake holds. The
source numbers no person and links no amendment to what it amends: both are worked out here, by
rules that leave null what they cannot tell.
"""

import html
from collections.abc import Mapping
from typing import Annotated, Final, Literal, NamedTuple, TypedDict

import duckdb
import narwhals as nw
import polars as pl
from loguru import logger

from dd_clean._documents import documents_table
from dd_clean._lake import LakeFrame, Table, columns, landed
from dd_clean._polars import CheckError, read, refuse, unique_key
from dd_clean.senate.financial_disclosures._pages import File, Page, read_page
from duckdata import AS_AT_DATE, LINEAGE, SOURCED_AT
from duckdata.registry import KnownDatasetName, table

type ReportKind = Literal[
    "annual",
    "candidate",
    "new_filer",
    "termination",
    "ptr",
    "extension",
    "blind_trust",
    "miscellaneous",
]

DATASET: Final[KnownDatasetName] = "senate.financial_disclosures"
SITE: Final = "https://efdsearch.senate.gov"
KINDS: Final[Mapping[str, tuple[ReportKind, str]]] = {
    r"^Annual Report( for CY \d{4})?$": ("annual", "7"),
    r"^Candidate Report$": ("candidate", "7"),
    r"^New Filer Report( for \d\d/\d\d/\d{4})?$": ("new_filer", "7"),
    r"^Termination( Report( for \d\d/\d\d/\d{4})?)?$": ("termination", "7"),
    r"^Periodic Transaction Report for \d\d/\d\d/\d{4}$": ("ptr", "11"),
    r"^([A-Z][A-Za-z ]+ )?Report( for \d{4})? Due Date Extension( \d+)?$": ("extension", "10"),
    r"^Blind Trust$": ("blind_trust", "14"),
    r"^Miscellaneous Information$": ("miscellaneous", "15"),
}
"""By its title less the words for an amendment, the kind of a report, and the type the site files
that kind under."""
AMENDMENT: Final = r" \(Amendment( \d+)?\)$"
MEMBERS: Final[Mapping[str, str]] = {
    "ALEXANDER, ANDREW LAMAR": "A000360", "ALEXANDER, LAMAR": "A000360",
    "ALLRED, COLIN Z": "A000376", "ALSOBROOKS, ANGELA": "A000382",
    "ALSOBROOKS, ANGELA D": "A000382", "AMASH, JUSTIN": "A000367", "ARMSTRONG, ALAN": "A000383",
    "BALDWIN, TAMMY": "B001230", "BANKS, JAMES": "B001299", "BARRASSO, JOHN A": "B001261",
    "BELL, WESLEY": "B001324", "BENNET, MICHAEL F": "B001267", "BLACKBURN, MARSHA": "B001243",
    "BLUMENTHAL, RICHARD": "B001277", "BLUNT ROCHESTER, LISA": "B001303", "BLUNT, ROY": "B000575",
    "BLUNT, ROY D": "B000575", "BOOKER, CORY A": "B001288", "BOOZMAN, JOHN": "B001236",
    "BOOZMAN, JOHN N": "B001236", "BRAUN, MIKE": "B001310", "BRITT, KATIE": "B001319",
    "BROWN, SCOTT": "B001268", "BROWN, SHERROD": "B000944", "BUDD, THEODORE P": "B001305",
    "BURR, RICHARD M": "B001135", "BUTLER, LAPHONZA R": "B001320", "CANTWELL, MARIA": "C000127",
    "CANTWELL, MARIA E": "C000127", "CAPITO, SHELLEY M": "C001047",
    "CARDIN, BENJAMIN L": "C000141", "CARPER, THOMAS R": "C000174", "CASEY, ROBERT P": "C001070",
    "CASEY, ROBERT P (BOB)": "C001070", "CASSIDY, WILLIAM": "C001075", "COCHRAN, THAD": "C000567",
    "COLLINS, SUSAN M": "C001035", "COONS, CHRISTOPHER A": "C001088", "CORNYN, JOHN": "C001056",
    "CORTEZ MASTO, CATHERINE": "C001113", "COTTON, TOM": "C001095", "CRAMER, KEVIN J": "C001096",
    "CRAPO, MICHAEL D": "C000880", "CRUZ, RAFAEL E": "C001098",
    "CRUZ, RAFAEL EDWARD (TED)": "C001098", "CURTIS, JOHN R": "C001114",
    "DAINES, STEVE": "D000618", "DUCKWORTH, LADDA TAMMY": "D000622", "DUCKWORTH, TAMMY": "D000622",
    "DURBIN, RICHARD J": "D000563", "ENZI, MICHAEL B": "E000285", "ERNST, JONI": "E000295",
    "ERNST, JONI K": "E000295", "FEINSTEIN, DIANNE": "F000062", "FETTERMAN, JOHN": "F000479",
    "FISCHER, DEB S": "F000463", "FISCHER, DEBRA S": "F000463", "FLEMING, JOHN C": "F000456",
    "FRANKEN, ALAN S": "F000457", "GALLEGO, RUBEN": "G000574", "GARDNER, CORY": "G000562",
    "GILLIBRAND, KIRSTEN E": "G000555", "GRAHAM, DARLINE": "G000608", "GRAHAM, LINDSEY": "G000359",
    "GRAHAM, LINDSEY O": "G000359", "GRASSLEY, CHARLES": "G000386",
    "GRASSLEY, CHARLES E": "G000386", "GRAYSON, ALAN M": "G000556",
    "HAGERTY, WILLIAM F": "H000601", "HARRIS, KAMALA": "H001075", "HARRIS, KAMALA D": "H001075",
    "HASSAN, MAGGIE": "H001076", "HAWLEY, JOSHUA D": "H001089", "HEINRICH, MARTIN": "H001046",
    "HELMY, GEORGE S": "H001097", "HICKENLOOPER, JOHN W": "H000273", "HIRONO, MAZIE": "H001042",
    "HIRONO, MAZIE K": "H001042", "HOEVEN, JOHN": "H001061", "HUSTED, JON A": "H001104",
    "HYDE-SMITH, CINDY": "H001079", "INHOFE, JAMES M": "I000024", "ISAKSON, JOHNNY": "I000055",
    "JOHNSON, RON": "J000293", "JONES, DOUG": "J000300", "JUSTICE, JAMES CONLEY": "J000312",
    "KAINE, TIMOTHY M": "K000384", "KELLY, MARK E": "K000377", "KENNEDY, JOHN N": "K000393",
    "KIM, ANDY": "K000394", "KING, ANGUS S": "K000383", "KLOBUCHAR, AMY J": "K000367",
    "LANKFORD, JAMES P": "L000575", "LEAHY, PATRICK": "L000174", "LEAHY, PATRICK J": "L000174",
    "LEE, MICHAEL S": "L000577", "LOEFFLER, KELLY": "L000594", "LUJAN, BEN RAY": "L000570",
    "LUMMIS, CYNTHIA M": "L000571", "MANCHIN, JOSEPH": "M001183", "MARKEY, EDWARD J": "M000133",
    "MARSHALL, ROGER W": "M001198", "MCCONNELL, A. MITCHELL": "M000355",
    "MCCONNELL, MITCH": "M000355", "MCCONNELL, MITCHELL A": "M000355",
    "MCCORMICK, DAVID H": "M001243", "MCSALLY, MARTHA E": "M001197", "MEIJER, PETER J": "M001186",
    "MENENDEZ, ROBERT": "M000639", "MERKLEY, JEFFREY A": "M001176", "MOODY, ASHLEY": "M001244",
    "MORAN, JERRY": "M000934", "MORENO, BERNIE": "M001242", "MUCARSEL-POWELL, DEBBIE": "M001207",
    "MULLIN, MARKWAYNE": "M001190", "MURKOWSKI, LISA A": "M001153",
    "MURPHY, CHRISTOPHER": "M001169", "MURRAY, PATTY": "M001111", "MURRAY, PATTY L": "M001111",
    "OSSOFF, THOMAS J": "O000174", "PADILLA, ALEX": "P000145", "PAUL, RAND": "P000603",
    "PELTOLA, MARY": "P000619", "PERDUE, DAVID": "P000612", "PERDUE, DAVID A": "P000612",
    "PETERS, GARY C": "P000595", "PORTMAN, ROBERT J": "P000449", "REED, JACK": "R000122",
    "REED, JOHN F": "R000122", "RICKETTS, JOHN P": "R000618", "RISCH, JAMES E": "R000584",
    "ROBERTS, PAT": "R000307", "ROGERS, MIKE": "R000572", "ROMNEY, W. MITT": "R000615",
    "ROSEN, JACKLYN S": "R000608", "ROUNDS, M. MICHAEL": "R000605", "ROUNDS, MIKE": "R000605",
    "RUBIO, MARCO": "R000595", "RUBIO, MARCO A": "R000595", "SANDERS, BERNARD": "S000033",
    "SASSE, BENJAMIN E": "S001197", "SCHATZ, BRIAN E": "S001194", "SCHIFF, ADAM B": "S001150",
    "SCHMITT, ERIC": "S001227", "SCHUMER, CHARLES E": "S000148", "SCOTT, RICK": "S001217",
    "SCOTT, TIM": "S001184", "SESSIONS, JEFFERSON B": "S001141", "SHAHEEN, JEANNE": "S001181",
    "SHEEHY, TIM": "S001232", "SHEEHY, TIMOTHY P": "S001232", "SHELBY, RICHARD C": "S000320",
    "SINEMA, KYRSTEN": "S001191", "SLOTKIN, ELISSA": "S001208", "SMITH, TINA": "S001203",
    "STABENOW, DEBBIE": "S000770", "STABENOW, DEBORAH A": "S000770", "SULLIVAN, DAN": "S001198",
    "SULLIVAN, DANIEL S": "S001198", "SUNUNU, JOHN E": "S001078", "TESTER, JON": "T000464",
    "TESTER, RAYMOND J": "T000464", "THUNE, JOHN R": "T000250", "TILLIS, THOMAS R": "T000476",
    "TOOMEY, PATRICK J": "T000461", "TUBERVILLE, THOMAS H": "T000278", "UDALL, THOMAS": "U000039",
    "UDALL, TOM S": "U000039", "VAN HOLLEN, CHRIS": "V000128", "VANCE, JD": "V000137",
    "WARNER, MARK R": "W000805", "WARNOCK, RAPHAEL": "W000790", "WARREN, ELIZABETH": "W000817",
    "WELCH, PETER": "W000800", "WHITEHOUSE, SHELDON": "W000802", "WICKER, ROGER F": "W000437",
    "WYDEN, RON": "W000779", "WYDEN, RON L": "W000779", "WYDEN, RONALD L": "W000779",
    "YOUNG, SENATOR TODD": "Y000064", "YOUNG, TODD": "Y000064"}  # fmt: skip
"""The Bioguide ID of each filer who sits or sat in Congress, by the name in the list, in capitals
and without a suffix: from the Senate's lists of Senators and of former Senators, for Lindsey Graham
and for the candidates who sat in the House from GPO's Congressional Directory and the Clerk's
list."""


class Reports(TypedDict, closed=True):
    """The columns of ``lake.data.senate.financial_disclosures.reports``."""

    report_id: nw.String
    report_kind: nw.String
    title: nw.String
    is_paper: nw.Boolean
    is_amendment: nw.Boolean
    amendment_no: nw.Int64
    amends_report_id: nw.String
    amended_by_report_id: nw.String
    is_superseded: nw.Boolean
    report_year: nw.Int64
    report_date: nw.Date
    date_filed: nw.Date
    filed_at: nw.Datetime
    filer_name: nw.String
    first_name: nw.String
    last_name: nw.String
    name_suffix: nw.String
    bioguide_id: nw.String
    filer_type_code: nw.String
    filer_type_name: nw.String
    state_code: nw.String
    state_name: nw.String
    office: nw.String
    listed_name: nw.String
    name_on_page: nw.String
    office_on_page: nw.String
    candidacy_state_code: nw.String
    candidacy_date: nw.Date
    report_type_code: nw.String
    report_type_name: nw.String
    filing_certified: nw.Boolean
    filing_cannot_be_edited: nw.Boolean
    filing_omitted_assets: nw.Boolean
    filer_comments: nw.String
    page_image_count: nw.Int64
    attachment_count: nw.Int64
    url: nw.String
    page_status: nw.String
    not_opened_answer: nw.String
    is_listed: nw.Boolean
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class ExtensionNotices(TypedDict, closed=True):
    """The columns of ``lake.data.senate.financial_disclosures.extension_notices``."""

    report_id: nw.String
    extended_report_kind: nw.String
    report_year: nw.Int64
    extension_no: nw.Int64
    extension_days: nw.Int64
    new_due_date: nw.Date
    date_filed: nw.Date
    is_amendment: nw.Boolean
    amendment_no: nw.Int64
    filer_name: nw.String
    bioguide_id: nw.String
    state_code: nw.String
    notice_form: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class ReportFiles(TypedDict, closed=True):
    """The columns of ``lake.data.senate.financial_disclosures.report_files``."""

    document_id: nw.String
    report_id: nw.String
    file_kind: nw.String
    file_no: nw.Int64
    file_title: nw.String
    added_at: nw.Datetime
    url: nw.String
    is_held: nw.Boolean
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class ReportTexts(TypedDict, closed=True):
    """The columns of ``lake.data.senate.financial_disclosures.report_texts``."""

    report_id: nw.String
    report_text: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class SearchFilters(TypedDict, closed=True):
    """The columns of ``lake.data.senate.financial_disclosures.search_filters``."""

    facet: nw.String
    code: nw.String
    name: nw.String
    report_count: nw.Int64
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


type ReportsRows = Annotated[pl.DataFrame, Reports]
type ExtensionNoticesRows = Annotated[pl.DataFrame, ExtensionNotices]
type ReportFilesRows = Annotated[pl.DataFrame, ReportFiles]
type ReportTextsRows = Annotated[pl.DataFrame, ReportTexts]
type SearchFiltersRows = Annotated[pl.DataFrame, SearchFilters]

REPORTS: Final = Table[LakeFrame, ReportsRows](
    table("data", DATASET, "reports"),
    columns(Reports),
    ("report_id",),
    nullable=frozenset(
        {
            "amendment_no",
            "amends_report_id",
            "amended_by_report_id",
            "is_superseded",
            "report_year",
            "report_date",
            "filed_at",
            "name_suffix",
            "bioguide_id",
            "state_code",
            "state_name",
            "name_on_page",
            "office_on_page",
            "candidacy_state_code",
            "candidacy_date",
            "filing_certified",
            "filing_cannot_be_edited",
            "filing_omitted_assets",
            "filer_comments",
            "page_image_count",
            "attachment_count",
            "not_opened_answer",
        }
    ),
)
EXTENSION_NOTICES: Final = Table[LakeFrame, ExtensionNoticesRows](
    table("data", DATASET, "extension_notices"),
    columns(ExtensionNotices),
    ("report_id",),
    nullable=frozenset({"amendment_no", "bioguide_id", "state_code"}),
)
REPORT_FILES: Final = Table[LakeFrame, ReportFilesRows](
    table("data", DATASET, "report_files"),
    columns(ReportFiles),
    ("document_id",),
    nullable=frozenset({"file_title", "added_at"}),
)
REPORT_TEXTS: Final = Table[LakeFrame, ReportTextsRows](
    table("data", DATASET, "report_texts"), columns(ReportTexts), ("report_id",)
)
SEARCH_FILTERS: Final = Table[LakeFrame, SearchFiltersRows](
    table("data", DATASET, "search_filters"), columns(SearchFilters), ("facet", "code")
)


def _raw(name: str, *text: str, **others: pl.DataType) -> Table:
    """A raw table of the dataset: the columns of ``text``, then ``others``."""
    return landed(
        table("raw", DATASET, name), pl.Schema({**dict.fromkeys(text, pl.String()), **others})
    )


SEARCHES: Final = _raw("searches", "facet", "code", "label", records_total=pl.Int64())
LISTED: Final = landed(
    table("raw", DATASET, "reports"),
    pl.Schema(
        {
            "report_id": pl.String(),
            "path": pl.String(),
            "title": pl.String(),
            "first_name": pl.String(),
            "last_name": pl.String(),
            "office": pl.String(),
            "date_filed": pl.Date(),
            "filer_type_code": pl.String(),
            "report_type_code": pl.String(),
            "state_code": pl.String(),
        }
    ),
)
REPORT_PAGES: Final = _raw("report_pages", "report_id", "url", "html")
NOT_OPENED: Final = _raw("reports_not_opened", "report_id", "url", "answer")


class Built(NamedTuple):
    """The tables that change together."""

    reports: ReportsRows
    extension_notices: ExtensionNoticesRows
    report_files: ReportFilesRows
    report_texts: ReportTextsRows
    search_filters: SearchFiltersRows


def staged[F: LakeFrame, D: pl.DataFrame](of: Table[F, D], rows: pl.LazyFrame) -> D:
    """``rows`` as ``of`` has them, checked: its key is one, and null is only what may be."""
    built: pl.DataFrame = rows.select(of.schema.names()).sort(of.key).collect()
    if not of.staged(built):  # only narrows the type: the select above gives the columns
        raise ValueError(f"{of.name} has drifted from its schema: {built.schema}")
    unique_key(of.name, of.key, built.lazy())
    refuse(
        of.name,
        "nulls_where_documented",
        f"only {sorted(of.nullable)} may be null.",
        built.lazy().filter(pl.any_horizontal(pl.exclude(of.nullable).is_null())).select(of.key),
    )
    return built


def _pages(con: duckdb.DuckDBPyConnection, version: int) -> tuple[pl.DataFrame, pl.DataFrame]:
    """What every page held says, a row per page, and the files they show, a row per file.

    A ``CheckError`` that names the pages laid out otherwise than known, if there are any.
    """
    held: pl.DataFrame = read(
        con, REPORT_PAGES, columns=[*REPORT_PAGES.schema.names()], version=version
    ).collect()
    pages: list[Page] = []
    files: list[File] = []
    odd: list[str] = []
    for report_id, url, page in held.select("report_id", "url", "html").iter_rows():
        try:
            said, shown = read_page(report_id, url.removeprefix(SITE), page)
        except (ValueError, IndexError) as e:
            odd.append(f"{type(e).__name__}: {e}")
            continue
        pages.append(said)
        files += shown
    if odd:
        raise CheckError(
            "pages_read",
            f"{REPORTS.name} failed check pages_read: {len(odd)} of {len(held):,} pages are laid "
            f"out otherwise than _pages.py knows. Teach it these, up to five of them:\n"
            + "\n".join(odd[:5]),
        )
    texts = dict.fromkeys(
        (
            "report_id",
            "heading",
            "name_on_page",
            "office_on_page",
            "candidacy_state_code",
            "filer_comments",
            "report_text",
        ),
        pl.String(),
    )
    flags = dict.fromkeys(
        ("filing_certified", "filing_cannot_be_edited", "filing_omitted_assets"), pl.Boolean()
    )
    numbers = dict.fromkeys(("page_year", "extension_days", "file_no"), pl.Int64())
    days = dict.fromkeys(("candidacy_date", "new_due_date"), pl.Date())
    clocks = dict.fromkeys(("filed_at", "added_at"), pl.Datetime("us"))
    dtypes: dict[str, pl.DataType] = {**texts, **flags, **numbers, **days, **clocks}
    return (
        pl.DataFrame(pages, {c: dtypes[c] for c in Page._fields}, orient="row").join(
            held.select("report_id", *LINEAGE), on="report_id", how="left"
        ),
        pl.DataFrame(files, {c: dtypes.get(c, pl.String()) for c in File._fields}, orient="row"),
    )


def _versions(reports: pl.LazyFrame) -> pl.LazyFrame:
    """What each of ``reports`` amends and is amended by, and whether a later version replaced it.

    The list numbers the amendments of a report filed online but does not say which report that is:
    it is one of the same filer, kind and period. Where they are as many as leave no doubt, the two
    are joined; else the ids are null, and so is ``is_superseded`` unless it holds of all or of
    none of them. The period of a PTR is its ``report_date``, not the day in the list's title, which
    is in UTC on some reports and not on others. An amendment on paper has no number, and its title
    no period.
    """
    period: pl.Expr = (
        pl.when(pl.col("report_kind") == "ptr")
        .then(pl.col("report_date").cast(pl.String))
        .otherwise(pl.col("report_year").cast(pl.String))
    )
    online: pl.LazyFrame = (
        reports.filter(~pl.col("is_paper"))
        .select(
            "report_id",
            level=pl.col("amendment_no").fill_null(0),
            family=pl.concat_str(
                "filer",
                "report_kind",
                pl.col("title").str.extract(r"^(.+?) Report.* Extension").fill_null(""),
                pl.col("title").str.extract(r" Extension (\d+)").fill_null(""),
                separator="|",
            ),
            period=period,
        )
        .with_columns(vague=pl.col("period").is_null().any().over("family"))
        .with_columns(
            version_of=pl.concat_str(
                "family",
                pl.when("vague").then(pl.lit("")).otherwise("period"),
                separator="|",
            )
        )
        .with_columns(peers=pl.len().over("version_of", "level"))
    )
    levels: pl.LazyFrame = online.select("version_of", "level", "peers").unique()
    later: pl.LazyFrame = (
        levels.join(levels, on="version_of", suffix="_later")
        .filter(pl.col("level_later") > pl.col("level"))
        .group_by("version_of", "level")
        .agg(later=pl.col("peers_later").max())
    )
    sure: pl.LazyFrame = online.filter((pl.col("peers") == 1) & ~pl.col("vague"))
    pairs: pl.LazyFrame = sure.join(
        sure.select("version_of", pl.col("level") + 1, amends_report_id="report_id"),
        on=["version_of", "level"],
    ).select("report_id", "amends_report_id")
    paper: pl.LazyFrame = reports.filter(pl.col("is_paper"))
    amended: pl.LazyFrame = (
        paper.select("report_id", "filer", "report_kind", "date_filed")
        .join(
            paper.filter("is_amendment").select(
                "filer", "report_kind", by="report_id", amended_on="date_filed"
            ),
            on=["filer", "report_kind"],
        )
        .filter(
            (pl.col("by") != pl.col("report_id")) & (pl.col("amended_on") >= pl.col("date_filed"))
        )
        .select("report_id", maybe=pl.lit(value=True))
        .unique()
    )
    return pl.concat(
        [
            online.join(later, on=["version_of", "level"], how="left")
            .join(pairs, on="report_id", how="left")
            .join(
                pairs.select(report_id="amends_report_id", amended_by_report_id="report_id"),
                on="report_id",
                how="left",
            )
            .select(
                "report_id",
                "amends_report_id",
                "amended_by_report_id",
                is_superseded=pl.when(pl.col("later").is_null())
                .then(pl.lit(value=False))
                .when((pl.col("later") >= pl.col("peers")) & ~pl.col("vague"))
                .then(pl.lit(value=True)),
            ),
            paper.join(amended, on="report_id", how="left").select(
                "report_id",
                amends_report_id=pl.lit(None, pl.String()),
                amended_by_report_id=pl.lit(None, pl.String()),
                is_superseded=pl.when(pl.col("maybe").is_null()).then(pl.lit(value=False)),
            ),
        ]
    )


def build_tables(con: duckdb.DuckDBPyConnection, version: int) -> Built:
    """The five tables at the lake's snapshot ``version``, checked."""
    # every landing, unlike any other read of raw: a report taken off the list is in the earlier
    # ones, and so is all that was said of it
    every: pl.LazyFrame = pl.DataFrame(
        con.sql(f"from {LISTED.name} at (version => {version:d})")
    ).lazy()
    listed: pl.LazyFrame = every.filter(
        pl.col(SOURCED_AT) == pl.col(SOURCED_AT).max().over("report_id")
    ).with_columns(is_listed=pl.col(SOURCED_AT) == pl.col(SOURCED_AT).max())
    filters: pl.DataFrame = read(
        con, SEARCHES, columns=[*SEARCHES.schema.names()], version=version
    ).collect()
    if filters.is_empty():
        raise ValueError(
            f"{SEARCHES.name} holds nothing: just scrape --from-scratch {DATASET.replace('.', ' ')}"
        )
    labels: dict[str, pl.LazyFrame] = {
        facet: filters.lazy()
        .filter(pl.col("facet") == facet)
        .select(pl.col("code").alias(f"{facet}_code"), pl.col("label").alias(f"{facet}_name"))
        for facet in ("filer_type", "report_type", "state")
    }
    pages, files = _pages(con, version)
    refused: pl.LazyFrame = read(
        con, NOT_OPENED, columns=["report_id", "answer", AS_AT_DATE, SOURCED_AT], version=version
    )
    held: pl.LazyFrame = read(
        con, documents_table(DATASET), columns=["document_id"], version=version
    )

    def tidy(text: str) -> str:
        return " ".join(html.unescape(text).split())

    def day(text: str) -> pl.Expr:
        return pl.col(text).str.extract(r" for (\d\d/\d\d/\d{4})\b").str.to_date("%m/%d/%Y")

    base: pl.Expr = pl.col("title").str.replace(AMENDMENT, "")
    kind: pl.Expr = pl.coalesce(
        pl.when(base.str.contains(pattern)).then(pl.lit(name))
        for pattern, (name, _) in KINDS.items()
    )
    # a comma, then Jr, III, nothing at all, or a number of the site's own: Duckworth, 2242854
    after: pl.Expr = pl.col("last_name").str.extract(r"^[^,]+,(.*)$").str.strip_chars(" ,")
    shown: pl.LazyFrame = (
        files.lazy()
        .group_by("report_id")
        .agg(
            page_image_count=(pl.col("file_kind") == "page_image").sum().cast(pl.Int64),
            attachment_count=(pl.col("file_kind") == "attachment").sum().cast(pl.Int64),
        )
    )
    reports: pl.DataFrame = (
        listed.with_columns(
            pl.col("title", "first_name", "last_name", "office").map_elements(
                tidy, return_dtype=pl.String
            )
        )
        .with_columns(
            report_kind=kind,
            listed_name=pl.format("{}, {}", "last_name", "first_name"),
            is_paper=pl.col("path").str.starts_with("/search/view/paper/"),
            is_amendment=pl.col("title").str.contains(AMENDMENT),
            amendment_no=pl.col("title").str.extract(AMENDMENT).str.strip_chars().cast(pl.Int64),
            url=SITE + pl.col("path"),
            name_suffix=pl.coalesce(
                pl.when(~after.str.contains(r"^\d*$")).then(after),
                pl.col("first_name").str.extract(r" (III?)$"),
            ),
            last_name=pl.col("last_name").str.extract(r"^([^,]+)").str.strip_chars(),
            first_name=pl.col("first_name").str.replace(r" (III?)$", ""),
        )
        .with_columns(
            filer_name=pl.concat_str(
                "first_name", "last_name", "name_suffix", separator=" ", ignore_nulls=True
            ),
            bioguide_id=pl.concat_str("last_name", "first_name", separator=", ")
            .str.to_uppercase()
            .replace_strict(MEMBERS, default=None, return_dtype=pl.String),
        )
        .join(labels["filer_type"], on="filer_type_code", how="left")
        .join(labels["report_type"], on="report_type_code", how="left")
        .join(labels["state"], on="state_code", how="left")
        .join(
            pages.lazy().with_columns(has_page=pl.lit(value=True)),
            on="report_id",
            how="left",
            suffix="_page",
        )
        .join(
            refused.rename({"answer": "not_opened_answer"}),
            on="report_id",
            how="left",
            suffix="_refused",
        )
        .join(shown, on="report_id", how="left")
        .with_columns(
            pl.when("has_page").then(pl.col("page_image_count", "attachment_count").fill_null(0)),
            filer=pl.coalesce(
                "bioguide_id",
                pl.concat_str("last_name", "first_name", separator=", ").str.to_uppercase(),
            ),
            title_year=pl.col("title").str.extract(r" for (?:CY )?(\d{4})\b").cast(pl.Int64),
            page_status=pl.when("has_page")
            .then(pl.lit("held"))
            .when(pl.col("not_opened_answer").is_not_null())
            .then(pl.lit("not_opened"))
            .otherwise(pl.lit("not_fetched")),
            page_day=day("heading"),
            title_day=day("title"),
            is_first_ptr=(pl.col("report_kind") == "ptr")
            & ~pl.col("is_paper")
            & ~pl.col("is_amendment"),
            **{
                c: pl.max_horizontal(c, f"{c}_page", f"{c}_refused")
                for c in (AS_AT_DATE, SOURCED_AT)
            },
        )
        .with_columns(
            report_year=pl.coalesce("title_year", "page_year"),
            # a PTR's first filing, in Washington; of an amendment whose page is not held the day
            # its title shares with the report it amends may be in UTC
            report_date=pl.coalesce(
                "page_day",
                pl.when("is_first_ptr").then("date_filed"),
                pl.when((pl.col("report_kind") == "ptr") & ~pl.col("is_paper")).then(
                    pl.col("date_filed").filter("is_first_ptr").min().over("filer", "title_day")
                ),
                "title_day",
            ),
        )
        .collect()
    )
    of: pl.LazyFrame = reports.lazy()
    refuse(
        REPORTS.name,
        "titles_known",
        "a title is one of KINDS, and the site files the kind under the type given there. Find out "
        "what a new one is, and name it there.",
        of.filter(
            pl.col("report_kind").is_null()
            | (
                pl.col("report_kind").replace_strict(
                    dict(KINDS.values()), default=None, return_dtype=pl.String
                )
                != pl.col("report_type_code")
            )
        ).select("report_id", "title", "report_type_code"),
    )
    refuse(
        REPORTS.name,
        "labels_found",
        "the search form names every code of a report.",
        of.filter(
            pl.col("filer_type_name").is_null()
            | pl.col("report_type_name").is_null()
            | (pl.col("state_code").is_not_null() & pl.col("state_name").is_null())
        ).select("report_id", "filer_type_code", "report_type_code", "state_code"),
    )
    refuse(
        REPORTS.name,
        "senators_known",
        "a Senator or former Senator has a Bioguide ID in MEMBERS. Add who is new, or the new "
        "spelling of a name, with the ID the Senate's list of Senators gives.",
        of.filter(pl.col("filer_type_code").is_in(["1", "5"]) & pl.col("bioguide_id").is_null())
        .select("listed_name", "state_code")
        .unique()
        .sort("listed_name"),
    )
    # the list's number of an amendment stands: on a few pages it is one higher. Of an extension the
    # page's does: the list has Alsobrooks' of 2024 as 1, 2, 2 and 4
    number: pl.Expr = pl.col("heading").str.extract(AMENDMENT).str.strip_chars().cast(pl.Int64)
    extension: str = r" Extension (\d+)"
    renumbered: pl.Expr = pl.col("heading").str.extract(extension) != pl.col("title").str.extract(
        extension
    )
    for row in (
        of.filter((number != pl.col("amendment_no")) | renumbered).collect().iter_rows(named=True)
    ):
        logger.warning(f"{row['report_id']}: {row['title']!r} in the list, {row['heading']!r} read")
    told: str = r" for(?: (?:CY|Calendar))?(?: \d\d/\d\d/\d{4}| \d{4})?( |$)"

    def alike(heading: pl.Expr) -> pl.Expr:
        """``heading`` without the period and the number of the amendment or the extension."""
        unnumbered: pl.Expr = heading.str.replace(r"\(Amendment \d+\)$", "(Amendment)").str.replace(
            extension, " Extension"
        )
        return unnumbered.str.replace(told, "$1").str.strip_chars()

    refuse(
        REPORTS.name,
        "pages_agree",
        "the page of a report has the kind, year and day of filing that the list has, and is an "
        "amendment if the list says so.",
        of.filter(
            pl.col("heading").is_not_null()
            & ~pl.col("is_paper")
            & (
                (
                    alike(pl.col("heading"))
                    != alike(
                        pl.when(pl.col("report_kind") == "extension")
                        .then(base)
                        .otherwise(pl.col("title"))
                    )
                )
                | (pl.col("title_year") != pl.col("page_year"))
                | (pl.col("filed_at").dt.date() != pl.col("date_filed"))
            )
        ).select("report_id", "title", "heading", "page_year", "date_filed", "filed_at"),
    )
    refuse(
        REPORTS.name,
        "pages_listed",
        "every page held is of a report that some landing of the list names.",
        pages.lazy().join(of, on="report_id", how="anti").select("report_id"),
    )
    refuse(
        REPORT_FILES.name,
        "documents_shown",
        "every file held is one that the page of a report shows.",
        held.join(files.lazy(), on="document_id", how="anti"),
    )
    counted: pl.LazyFrame = pl.concat(
        of.filter("is_listed").with_columns(facet=pl.lit(facet), code=code).select("facet", "code")
        for facet, code in {
            "all": pl.lit(""),
            **{facet: pl.col(f"{facet}_code") for facet in labels},
        }.items()
    )
    refuse(
        SEARCH_FILTERS.name,
        "counts_reconcile",
        "as many reports are listed under each value of each filter as the site says.",
        filters.lazy()
        .join(counted.group_by("facet", "code").len("listed"), on=["facet", "code"], how="left")
        .filter(pl.col("listed").fill_null(0) != pl.col("records_total"))
        .select("facet", "code", "records_total", "listed"),
    )
    noticed: pl.LazyFrame = of.filter(pl.col("extension_days").is_not_null())
    of_page = {c: pl.col(f"{c}_page") for c in (AS_AT_DATE, SOURCED_AT)}
    return Built(
        reports=staged(REPORTS, of.join(_versions(of), on="report_id", how="left")),
        extension_notices=staged(
            EXTENSION_NOTICES,
            noticed.with_columns(
                extended_report_kind=pl.col("title")
                .str.extract(r"^(.+?) Report")
                .str.to_lowercase()
                .str.replace(" ", "_"),
                extension_no=pl.col("heading").str.extract(extension).cast(pl.Int64),
                notice_form=pl.col("url").str.extract(r"/extension-notice/([a-z]+)/"),
                **of_page,
            ),
        ),
        report_files=staged(
            REPORT_FILES,
            files.lazy()
            .join(held.with_columns(is_held=pl.lit(value=True)), on="document_id", how="left")
            .join(pages.lazy().select("report_id", *LINEAGE), on="report_id")
            .with_columns(pl.col("is_held").fill_null(value=False)),
        ),
        report_texts=staged(REPORT_TEXTS, pages.lazy().filter(pl.col("report_text").is_not_null())),
        search_filters=staged(
            SEARCH_FILTERS,
            filters.lazy().rename({"label": "name", "records_total": "report_count"}),
        ),
    )
