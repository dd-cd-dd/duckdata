"""``lake.data.senate.post_employment``: who left the Senate, and until when they may not lobby it.

The Senate lists a person in the running report of a year, which outlives the year, and again in
its archive. ``notifications`` has one row for each person, office and day of leaving, from the file
last changed, in the shape of the House's table. ``report_entries`` is every line of every report
with the notification it tells of, ``reports`` the files, ``web_pages`` the text of their pages.
All four are of the reports the Senate served in the last run, and replaced together. The columns:
``incubator/V83__data_senate_post_employment.sql``; the rules:
``docs/knowledge-base/senate/post_employment/clean_tables.md``.
"""

import html
import re
from collections.abc import Sequence
from datetime import date, datetime, timedelta
from typing import Annotated, Final, Literal, NamedTuple, TypedDict

import duckdb
import narwhals as nw
import polars as pl
from loguru import logger

from dd_clean._lake import Declared, LakeFrame, Table, columns, landed
from dd_clean._polars import read, refuse, replace_together, snapshot, unique_key
from dd_clean._post_employment import (
    NOTIFICATIONS,
    SUFFIX,
    KnownBy,
    Notification,
    Office,
    Person,
    PersonKind,
    day,
    name_key,
    senate_office,
    stated,
    tidy,
)
from duckdata.registry import table

SITE: Final = "https://www.senate.gov"
FOLDER: Final = f"{SITE}/legislative/termination_disclosure/"
FRONT: Final = "post-employment.htm"
CORRECTED_WITHIN: Final = timedelta(days=31)
"""How far apart two days of one person leaving one office may be for the later file to correct the
earlier. In the files of 2026 the next pairs are 46 and 59 days apart, each in two archives."""
TWO_YEARS_SINCE: Final = date(2007, 12, 31)
"""Senators who left before are barred for one year, as staff are: Public Law 110-81, sec. 105."""


class ReportEntries(TypedDict, closed=True):
    """The columns of ``lake.data.senate.post_employment.report_entries``."""

    notification_id: nw.String
    filename: nw.String
    row_no: nw.Int64
    report_year: nw.Int16
    report_kind: nw.String
    is_source: nw.Boolean
    is_corrected: nw.Boolean
    first_name: nw.String
    middle_name: nw.String
    last_name: nw.String
    office_name: nw.String
    begin_date: nw.Date
    end_date: nw.Date
    begin_date_as_published: nw.String
    end_date_as_published: nw.String
    mark: nw.String
    mark_note: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class Reports(TypedDict, closed=True):
    """The columns of ``lake.data.senate.post_employment.reports``."""

    filename: nw.String
    report_year: nw.Int16
    report_kind: nw.String
    label: nw.String
    link_no: nw.Int64
    linked_from_url: nw.String
    is_served: nw.Boolean
    people: nw.Int64
    note: nw.String
    xml_url: nw.String
    xml_modified_at: nw.Datetime
    xml_bytes: nw.Int64
    xml_sha256: nw.String
    page_url: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class WebPages(TypedDict, closed=True):
    """The columns of ``lake.data.senate.post_employment.web_pages``."""

    page_url: nw.String
    page_kind: nw.String
    title: nw.String
    page_text: nw.String
    bytes: nw.Int64
    sha256: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


type ReportEntriesRows = Annotated[pl.DataFrame, ReportEntries]
type ReportsRows = Annotated[pl.DataFrame, Reports]
type WebPagesRows = Annotated[pl.DataFrame, WebPages]

REPORT_ENTRIES: Final = Table[LakeFrame, ReportEntriesRows](
    table("data", "senate.post_employment", "report_entries"),
    columns(ReportEntries),
    ("filename", "row_no"),
    nullable=frozenset({"middle_name", "end_date", "mark", "mark_note"}),
)
REPORTS: Final = Table[LakeFrame, ReportsRows](
    table("data", "senate.post_employment", "reports"),
    columns(Reports, xml_modified_at=nw.Datetime("us", "UTC")),
    ("filename",),
    # null where the link is dead, but for the footnote, which few have
    nullable=frozenset({"people", "note", "xml_modified_at", "xml_bytes", "xml_sha256"}),
)
WEB_PAGES: Final = Table[LakeFrame, WebPagesRows](
    table("data", "senate.post_employment", "web_pages"), columns(WebPages), ("page_url",)
)

_STAMP: Final = pl.Datetime("us", "UTC")
RAW_REPORTS: Final[Table] = landed(
    table("raw", "senate.post_employment", "reports"),
    pl.Schema(
        {
            "row_no": pl.Int64(),
            "filename": pl.String(),
            "label": pl.String(),
            "linked_from": pl.String(),
            "served": pl.Boolean(),
            "last_modified": _STAMP,
            "bytes": pl.Int64(),
            "sha256": pl.String(),
            "people": pl.Int64(),
            "note": pl.String(),
        }
    ),
)
RAW_SEPARATIONS: Final[Table] = landed(
    table("raw", "senate.post_employment", "separations"),
    pl.Schema(
        {
            "filename": pl.String(),
            "row_no": pl.Int64(),
            "first": pl.String(),
            "middle": pl.String(),
            "last": pl.String(),
            "office_name": pl.String(),
            "begin_date": pl.String(),
            "end_date": pl.String(),
            "mark": pl.String(),
        }
    ),
)
RAW_PAGES: Final[Table] = landed(
    table("raw", "senate.post_employment", "pages"),
    pl.Schema(
        {
            "filename": pl.String(),
            "url": pl.String(),
            "bytes": pl.Int64(),
            "sha256": pl.String(),
            "content": pl.String(),
        }
    ),
)

type ReportKind = Literal["running", "archive"]


class Entry(NamedTuple):
    """A line of a report, as sent."""

    filename: str
    row_no: int
    first: str
    middle: str | None
    last: str
    office_name: str
    begin_date: str
    end_date: str
    mark: str
    effective: date
    as_at: datetime
    sourced: datetime
    modified: datetime
    """When the Senate last changed the file, by the list of reports."""
    note: str


def _kind(filename: str) -> ReportKind:
    return "archive" if "/" in filename else "running"


def _who(e: Entry, office: Office) -> tuple[PersonKind, KnownBy | None]:
    """Two years are a Senator's, or a Vice President's, who presides over the Senate.

    A Senator who left before ``TWO_YEARS_SINCE`` has one year, as the staff have, and is known by
    the office. ``build`` warns if the office of who has two years is another's. Months are counted,
    as an end such as ``02/29/2009`` is no day; ``ValueError`` for one that is no date at all.
    """
    begins, until = day(e.begin_date), re.fullmatch(r"(\d+)/\d+/(\d{4})", e.end_date)
    if until is None:
        raise ValueError(f"{e.filename} row {e.row_no}: {e.end_date!r} has no month and year")
    if begins and int(until[2]) * 12 + int(until[1]) - begins.year * 12 - begins.month > 13:
        return ("vice president" if office.kind == "vice president" else "member"), "two years"
    if (
        begins
        and begins < TWO_YEARS_SINCE
        and office.kind == "member"
        and name_key(office.member_last or "") == name_key(e.last)
    ):
        return "member", "own office"
    return "officer or employee", None


def latest(entries: Sequence[Entry]) -> dict[tuple[str, int], Entry]:
    """For each line, by file and number, the one that now stands for the same departure.

    It is that of the file last changed which has the person, office and first day, the capitals
    and spaces apart. Where only running reports have the day, and a file changed later has the
    person and office with a day at most ``CORRECTED_WITHIN`` away, that one is the correction.
    """
    departures: dict[tuple[str, str, str], dict[date, list[Entry]]] = {}
    for e in entries:
        if (begins := day(e.begin_date)) is None:
            raise ValueError(f"{e.filename} row {e.row_no}: {e.begin_date!r} is no day")
        who = (name_key(e.first), name_key(e.last), tidy(e.office_name).upper())
        departures.setdefault(who, {}).setdefault(begins, []).append(e)
    stands: dict[tuple[str, int], Entry] = {}
    for days in departures.values():
        newest: dict[date, Entry] = {
            begins: max(said, key=lambda e: (e.modified, e.filename))
            for begins, said in days.items()
        }
        for begins, said in days.items():
            corrections: list[Entry] = [
                other
                for at, other in newest.items()
                if at != begins
                and abs(at - begins) <= CORRECTED_WITHIN
                and other.modified > newest[begins].modified
                and all(_kind(e.filename) == "running" for e in said)
                and other.filename not in {e.filename for e in said}
            ]
            stands |= {
                (e.filename, e.row_no): max(
                    corrections, key=lambda o: (o.modified, o.filename), default=newest[begins]
                )
                for e in said
            }
    while any(stands[e.filename, e.row_no] is not e for e in stands.values()):
        # a correction was corrected, and each is of a later file
        stands = {line: stands[e.filename, e.row_no] for line, e in stands.items()}
    return stands


def shown(page: str) -> str:
    """The text a page shows, a line to a block or to a row of a table."""
    text: str = re.sub(r"(?is)<(script|style|noscript)\b.*?</\1>|<!--.*?-->", " ", page)
    text = re.sub(r"(?i)</t[dh]>\s*", " | ", re.sub(r"\s+", " ", text))
    text = re.sub(r"(?i)<(br|/?(p|div|tr|li|h\d|ul|table|option|title))\b[^>]*>", "\n", text)
    lines: list[str] = [
        tidy(html.unescape(line)) for line in re.sub(r"<[^>]*>", " ", text).split("\n")
    ]
    return "\n".join(line.removesuffix(" |") for line in lines if line.strip(" |"))


def build(con: duckdb.DuckDBPyConnection) -> dict[str, int]:
    """Replace the four tables by the reports the last run found served; the rows of each."""
    version: int = snapshot(con)
    links, separations, pages = (
        read(con, raw, columns=raw.schema.names(), version=version).collect()
        for raw in (RAW_REPORTS, RAW_SEPARATIONS, RAW_PAGES)
    )
    if links.is_empty():
        raise ValueError(
            f"{RAW_REPORTS.name} is empty: just scrape --from-scratch senate post_employment"
        )
    with_people: pl.DataFrame = links.filter(pl.col("served") & (pl.col("people") > 0))
    lines: pl.DataFrame = separations.join(
        with_people.select("filename", "last_modified", "note"), on="filename"
    ).sort("filename", "row_no")
    refuse(
        REPORT_ENTRIES.name,
        "people = lines",
        "every report served has as many lines as the list of reports says it has people.",
        with_people.lazy()
        .join(lines.lazy().group_by("filename").agg(lines=pl.len()), on="filename", how="left")
        .filter(pl.col("people").cast(pl.Int64) != pl.col("lines").fill_null(0))
        .select("filename", "people", "lines"),
    )
    entries: list[Entry] = [Entry(*row) for row in lines.iter_rows()]
    stands: dict[tuple[str, int], Entry] = latest(entries)
    listed: list[Notification] = []
    for e in entries:
        if stands[e.filename, e.row_no] is not e:
            continue
        first, middle, last = (tidy(part or "") for part in (e.first, e.middle, e.last))
        suffix, office = SUFFIX.fullmatch(last), senate_office(e.office_name)
        kind, known_by = _who(e, office)
        listed.append(
            Notification(
                tidy(f"{last}, {first} {middle}"),
                Person(
                    first or None, middle or None, suffix[1] if suffix else last,
                    suffix[2] if suffix else None, None,
                ),
                kind, known_by, e.office_name, office, e.begin_date, e.end_date,
                end_is_eligibility=False, filename=e.filename, row_no=e.row_no,
                effective=e.effective, as_at=e.as_at, sourced=e.sourced,
            )
        )  # fmt: skip
    read_at: pl.Series = links["dd_sourced_at"].dt.date().unique()  # one landing, so one day
    notifications: pl.DataFrame = stated(con, "senate", listed, read_at.item(), version)
    for name, office_name in (
        notifications.filter(
            (pl.col("member_known_by") == "two years")
            & pl.col("office_member_last_name_key").ne_missing(pl.col("last_name_key"))
        )
        .select("name_as_published", "office_name")
        .iter_rows()
    ):
        logger.warning(
            f"{NOTIFICATIONS['senate'].name}: {name} is barred for two years, as a Senator is, but "
            f"left {office_name}"
        )
    source_of: pl.DataFrame = pl.DataFrame(
        [(*line, e.filename, e.row_no) for line, e in stands.items()],
        {
            "filename": pl.String(),
            "row_no": pl.Int64(),
            "source_filename": pl.String(),
            "source_row_no": pl.Int64(),
        },
        orient="row",
    )
    year: pl.Expr = pl.col("filename").str.extract(r"(\d{4})\.xml$").cast(pl.Int16)
    of_report: dict[str, pl.Expr] = {
        "report_year": year,
        "report_kind": pl.when(pl.col("filename").str.contains("/"))
        .then(pl.lit("archive"))
        .otherwise(pl.lit("running")),
    }
    said: pl.Expr = pl.col("begin_date_as_published", "end_date_as_published")
    lf: pl.LazyFrame = (
        lines.lazy()
        .rename({"begin_date": "begin_date_as_published", "end_date": "end_date_as_published"})
        .join(source_of.lazy(), on=["filename", "row_no"])
        .join(
            notifications.lazy().select(
                "notification_id",
                "source_filename",
                "source_row_no",
                begins="termination_date",
                ends="end_date_as_published",
            ),
            on=["source_filename", "source_row_no"],
            how="left",
        )
        .with_columns(said.str.to_date("%m/%d/%Y", strict=False).name.replace("_as_published$", ""))
        .with_columns(
            **of_report,
            is_source=(pl.col("filename") == pl.col("source_filename"))
            & (pl.col("row_no") == pl.col("source_row_no")),
            is_corrected=(pl.col("begin_date") != pl.col("begins"))
            | (pl.col("end_date_as_published") != pl.col("ends")),
            first_name=pl.col("first").str.strip_chars(),
            middle_name=pl.col("middle").str.strip_chars().replace("", None),
            last_name=pl.col("last").str.strip_chars(),
            office_name=pl.col("office_name").str.strip_chars().str.replace_all(r"\s+", " "),
            mark=pl.col("mark").replace("", None),
            mark_note=pl.when(pl.col("mark") != "").then(
                pl.col("note").str.strip_prefix("*").str.strip_chars()
            ),
        )
        .select(REPORT_ENTRIES.schema.names())
        .sort(REPORT_ENTRIES.key)
    )
    report_entries: pl.DataFrame = lf.collect()
    page_of: pl.Expr = pl.col("filename").str.replace(r"\.xml$", ".htm")
    reports: pl.DataFrame = (
        links.lazy()
        .with_columns(
            **of_report,
            link_no="row_no",
            linked_from_url=pl.lit(SITE) + pl.col("linked_from"),
            is_served="served",
            note=pl.col("note").replace("", None),
            xml_url=pl.lit(FOLDER) + pl.col("filename"),
            xml_modified_at="last_modified",
            xml_bytes="bytes",
            xml_sha256="sha256",
            page_url=pl.lit(FOLDER) + page_of,
        )
        .select(REPORTS.schema.names())
        .sort("link_no")
        .collect()
    )
    web_pages: pl.DataFrame = (
        pages.lazy()
        .filter(
            (pl.col("filename") == FRONT)
            | pl.col("filename").is_in(links.filter("served").select(page_of).to_series().implode())
        )
        .with_columns(
            page_url="url",
            page_kind=pl.when(pl.col("filename") == FRONT)
            .then(pl.lit("front page"))
            .otherwise(pl.lit("report")),
            title=pl.col("content").str.extract(r"(?is)<title>\s*(.*?)\s*</title>"),
            page_text=pl.col("content").map_elements(shown, pl.String()),
        )
        .select(WEB_PAGES.schema.names())
        .sort("page_url")
        .collect()
    )
    unique_key(
        REPORT_ENTRIES.name,
        ("filename", "notification_id"),
        lf,
        ": no report has one person, office and day twice",
    )
    unique_key(REPORTS.name, REPORTS.key, reports.lazy())
    refuse(
        WEB_PAGES.name,
        "pages = reports",
        "every report with people in it has its page, and there is the front page.",
        with_people.lazy()
        .select(page_url=pl.lit(FOLDER) + page_of)
        .join(web_pages.lazy(), on="page_url", how="anti")
        .collect()
        .extend(
            pl.DataFrame({"page_url": [] if "front page" in web_pages["page_kind"] else [FRONT]})
        )
        .lazy(),
    )
    staged: list[tuple[Declared, pl.DataFrame]] = [
        (NOTIFICATIONS["senate"], notifications),
        (REPORT_ENTRIES, report_entries),
        (REPORTS, reports),
        (WEB_PAGES, web_pages),
    ]
    replace_together(con, staged)
    return {target.name: len(rows) for target, rows in staged}
