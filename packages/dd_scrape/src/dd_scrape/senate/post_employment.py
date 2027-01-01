"""The Senate's post-employment reports, into ``lake.raw.senate.post_employment``.

The Secretary publishes a report a year, a page with an XML file of the same rows. Every report the
pages link is read, page and XML, before any lands: ``reports`` is the list of them as the run
found it, ``separations`` the people, added for the files whose rows have changed.
See ``docs/sourcing/senate/PEN_post_employment_reports.md``.
"""

import gzip
import hashlib
import html
import re
import time
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Final, NamedTuple
from urllib.parse import quote
from xml.etree import ElementTree as ET

import niquests
import polars as pl
from loguru import logger
from tenacity import retry, retry_if_exception, stop_after_attempt, wait_exponential_jitter

from dd_flock.staging import transaction
from dd_scrape import _proxy
from dd_scrape._lineage import LINEAGE_SCHEMA, stamp
from dd_scrape._run import RUN_STAMP, Dataset, Landed, Mode, Run, Task, insert
from duckdata import AS_AT_DATE, LINEAGE, claim, current, open_lake
from duckdata.registry import table

SITE: Final = "https://www.senate.gov"
FRONT: Final = "/legislative/Public_Disclosure/post-employment.htm"
FOLDER: Final = "/legislative/termination_disclosure/"
NOT_FOUND: Final = "/pagelayout/general/one_item_and_teasers/file_not_found.htm"
"""Where the site redirects a request for what it does not have."""
REPORTS: Final = table("raw", "senate.post_employment", "reports")
SEPARATIONS: Final = table("raw", "senate.post_employment", "separations")
LISTED: Final = pl.Schema(
    {
        "row_no": pl.Int64(),
        "filename": pl.String(),
        "label": pl.String(),
        "linked_from": pl.String(),
        "served": pl.Boolean(),
        "last_modified": LINEAGE_SCHEMA[AS_AT_DATE],
        "bytes": pl.Int64(),
        "sha256": pl.String(),
        "people": pl.Int64(),
        "note": pl.String(),
    }
)
"""``reports`` before its lineage."""
PEOPLE: Final = pl.Schema(
    {
        "filename": pl.String(),
        "row_no": pl.Int64(),
        **dict.fromkeys(
            ("first", "middle", "last", "office_name", "begin_date", "end_date", "mark"),
            pl.String(),
        ),
    }
)
"""``separations`` before its lineage."""


def _paced(req: niquests.PreparedRequest | niquests.Response) -> None:
    time.sleep(5)
    logger.info(f"asking {req.url}")


SESSION: Final = niquests.Session(timeout=60, hooks={"pre_request": [_paced]})
"""The site's gateway (Akamai) answers some requests with a 403, for some seconds on end: 29 of 71
requests two seconds apart, 2 of 153 five seconds apart (2027-01-01)."""
_proxy.mount(SESSION, "www.senate.gov")


class Page(NamedTuple):
    """What the site answers for a path."""

    body: bytes
    """Empty where it has no such file."""
    as_at: datetime
    """Its ``Last-Modified``, which the site sends for the XML files alone, else its ``Date``."""


class Snapshot(NamedTuple):
    """The reports as they stood together."""

    reports: pl.DataFrame
    as_at: datetime
    """When the front page was served."""
    people: dict[str, tuple[datetime, pl.DataFrame]]
    """The ``Last-Modified`` and the rows of each XML file, by its ``filename``."""


def _transient(e: BaseException) -> bool:
    """Worth asking for again, after a pause: the gateway's passing 403 too."""
    if isinstance(e, niquests.exceptions.HTTPError):
        status: int = (e.response.status_code or 0) if e.response is not None else 0
        return status in (403, 408, 429) or status >= 500
    return isinstance(
        e,
        (
            niquests.exceptions.ChunkedEncodingError,
            niquests.exceptions.ConnectionError,
            niquests.exceptions.Timeout,
        ),
    )


@retry(
    stop=stop_after_attempt(5),
    wait=wait_exponential_jitter(multiplier=20, max=300),
    retry=retry_if_exception(_transient),
    before_sleep=lambda state: logger.warning(
        f"{state.outcome and state.outcome.exception()!r}; again in {state.upcoming_sleep:.0f} s"
    ),
    reraise=True,
)
def ask(path: str, into: Path) -> Page:
    """What the site has at ``path``, from ``into`` where the run holds it, else kept there as sent.

    ``ValueError`` for any answer but the file or the redirect to the not-found page.
    """
    name: str = quote(path, safe="")
    for held in into.glob(f"{name}_????????T??????Z.gz"):
        at: datetime = datetime.strptime(held.name[-19:-3], RUN_STAMP).replace(tzinfo=UTC)
        return Page(gzip.decompress(held.read_bytes()), at)
    resp: niquests.Response = SESSION.get(f"{SITE}{path}", allow_redirects=False).raise_for_status()
    gone: bool = resp.status_code == 302 and resp.headers.get("Location") == f"{SITE}{NOT_FOUND}"
    body: bytes = b"" if gone else resp.content or b""
    if not gone and (resp.status_code != 200 or not body):
        raise ValueError(
            f"{path}: HTTP {resp.status_code}, {len(body)} B, to {resp.headers.get('Location')}"
        )
    stamped: str = resp.headers.get("Last-Modified") or resp.headers["Date"] or ""
    as_at: datetime = parsedate_to_datetime(stamped).astimezone(UTC)
    into.mkdir(parents=True, exist_ok=True)
    part: Path = into / "download.part"
    part.write_bytes(gzip.compress(body, 6, mtime=int(as_at.timestamp())))
    part.replace(into / f"{name}_{as_at:{RUN_STAMP}}.gz")
    return Page(body, as_at)


def links(page: bytes) -> dict[str, str]:
    """The reports a page links, each address with its label: a ``ValueError`` for an unknown one.

    The link of a page to its own XML is relative, and not among them.
    """
    found: dict[str, str] = dict(
        re.findall(rf'<a href="({FOLDER}[^"]*)"[^>]*>([^<]*)</a>', page.decode())
    )
    if page.count(f'"{FOLDER}'.encode()) != len(found) or not all(
        re.fullmatch(rf"{FOLDER}(\d{{4}}/)?report\d{{4}}\.htm", href) for href in found
    ):
        raise ValueError(f"links under {FOLDER} that are not one to each report: {[*found]}")
    return found


def read(filename: str, page: bytes, markup: bytes) -> tuple[pl.DataFrame, str]:
    """The people of a report, as its XML has them, and the page's footnote, ``""`` for none.

    The page alone marks a name with the ``*`` of its footnote. ``ValueError`` unless the XML is of
    the known shape and has the people of the page, in its order, and a footnote goes with a mark.
    """
    root = ET.fromstring(markup)
    if root.tag != "post_employment_lobbying_restrictions":
        raise ValueError(f"{filename}: its root is {root.tag}")
    rows: list[tuple[str | None, ...]] = []
    for e in root:
        match [(c.tag, [f.tag for f in c]) for c in e]:
            case [
                ("name", ["first", "middle", "last"] | ["first", "last"]),
                ("office_name", []),
                ("restriction_period", ["begin_date", "end_date"]),
            ] if e.tag == "previous_employee" and not any(f.attrib for f in e.iter()):
                sent: dict[str, str] = {f.tag: f.text or "" for f in e.iter() if not len(f)}
                rows.append(tuple(map(sent.get, [*PEOPLE][2:-1])))
            case shape:
                raise ValueError(f"{filename}: a {e.tag} of {shape}")
    shown: list[tuple[str, ...]] = re.findall(
        r"<td>([^<]*)</td><td>([^<]*)</td><td>(\d\d/\d\d/\d{4})</td><td>(\d\d/\d\d/\d{4})</td>",
        page.decode(),
    )
    printed = [tuple(" ".join(html.unescape(cell).split()) for cell in row) for row in shown]
    listed = [
        tuple(" ".join(cell.split()) for cell in (f"{last}, {first} {middle or ''}", *others))
        for first, middle, last, *others in ([v or "" for v in row] for row in rows)
    ]
    bare = [(name.removesuffix("*").rstrip(), *others) for name, *others in printed]
    if not rows or listed != bare:
        raise ValueError(f"{filename}: {len(rows)} people, not those of its page ({len(printed)})")
    marks: list[str] = ["*" if name.endswith("*") else "" for name, *_ in printed]
    notes: list[str] = re.findall(r"<p>(\*[^<]*)</p>", page.decode())
    if len(notes) != any(marks):
        raise ValueError(f"{filename}: {marks.count('*')} marks for the footnotes {notes}")
    people = pl.DataFrame(
        [(filename, n, *row, marks[n - 1]) for n, row in enumerate(rows, 1)], PEOPLE, orient="row"
    )
    return people, html.unescape("".join(notes))


def snapshot(run: Run) -> Snapshot:
    """Every report that the front page links, or a page linked from there, read and checked.

    A ``ValueError`` if the front page's links or the report last modified are others once all are
    read: a report moves to its archive when the next year's begins.
    """
    into: Path = run.dir("senate.post_employment")
    front: Page = ask(FRONT, into / "first")
    listed: dict[str, tuple[str, str]] = {
        href: (label, FRONT) for href, label in links(front.body).items()
    }
    reports: list[tuple[object, ...]] = []
    people: dict[str, tuple[datetime, pl.DataFrame]] = {}
    for href in (todo := [*listed]):  # grows by what each page links
        filename: str = href.removeprefix(FOLDER).replace(".htm", ".xml")
        of: tuple[object, ...] = (len(reports) + 1, filename, *listed[href])
        if not (page := ask(href, into / "first")).body:
            logger.warning(f"{href}: not there, though {listed[href][1]} links it")
            reports.append((*of, False, None, None, None, None, ""))
            continue
        for link, label in links(page.body).items():
            if link not in listed:
                listed[link] = (label, href)
                todo.append(link)
        xml: Page = ask(f"{FOLDER}{filename}", into / "first")
        if not xml.body:
            raise ValueError(f"{href}: a report without its XML")
        rows, note = read(filename, page.body, xml.body)
        people[filename] = (xml.as_at, rows)
        sha256: str = hashlib.sha256(xml.body).hexdigest()
        reports.append((*of, True, xml.as_at, len(xml.body), sha256, len(rows), note))
    if not people:
        raise ValueError(f"{FRONT} links no report that is there")
    newest: str = max(people, key=lambda filename: people[filename][0])
    then, now = (
        (ask(f"{FOLDER}{newest}", into / read_at).body, links(ask(FRONT, into / read_at).body))
        for read_at in ("first", "last")
    )
    if then != now:
        raise ValueError("the reports changed while they were read: scrape without --resume")
    return Snapshot(pl.DataFrame(reports, LISTED, orient="row"), front.as_at, people)


def scrape(run: Run, mode: Mode) -> list[Landed]:
    """Land the list of reports and their people, in one transaction.

    ``if-changed`` leaves out the files whose rows are the current ones, and the list too where no
    file and no link is another: a file put there anew with the same rows adds to the list alone.
    """
    reports, as_at, people = snapshot(run)
    if mode == "if-changed":
        with open_lake() as con:
            listed, held = (
                pl.DataFrame(
                    con.sql(f"select * exclude ({', '.join(LINEAGE)}) from {current(name)}")  # noqa: S608
                ).sort("row_no")
                for name in (REPORTS, SEPARATIONS)
            )
        if listed.equals(reports):
            return []
        people = {
            filename: (modified, rows)
            for filename, (modified, rows) in people.items()
            if not held.filter(pl.col("filename") == filename).equals(rows)
        }
    landings: list[pl.DataFrame] = [
        stamp(
            rows.lazy(),
            effective_date=pl.col("begin_date").str.to_date("%m/%d/%Y"),
            as_at=modified,
            sourced_at=run.sourced_at,
        ).collect()
        for modified, rows in people.values()
    ]
    found: pl.LazyFrame = stamp(
        reports.lazy(),
        effective_date=pl.lit(as_at.date(), pl.Date()),
        as_at=as_at,
        sourced_at=run.sourced_at,
    )
    with open_lake("write") as con, transaction(con):
        claim(con, REPORTS, run.sourced_at)
        landed: list[Landed] = [insert(con, REPORTS, found, len(reports))]
        if landings:
            claim(con, SEPARATIONS, run.sourced_at, filename=tuple(people))
            landing: pl.DataFrame = pl.concat(landings)
            landed.append(insert(con, SEPARATIONS, landing.lazy(), len(landing)))
        return landed


def tasks(_: tuple[str, ...]) -> list[Task]:
    """Every report at once."""
    return [Task("", scrape)]


DATASET: Final = Dataset(
    "who left the Senate, from which office, and until when they may not lobby it, a report a "
    "year since 2008 (about 65 requests, 6 min)",
    tasks,
    clean=False,
    resumes=True,
)
