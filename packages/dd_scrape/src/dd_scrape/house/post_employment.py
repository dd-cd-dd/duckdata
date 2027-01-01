"""The House's post-employment notifications, into ``lake.raw.house.post_employment``.

The Clerk publishes one ZIP of every year, with the same list as text and as XML. Both are read
whole, must agree, and land together. The source keeps no history, so the landings are it.
See ``docs/sourcing/house/PEN_post_employment_notifications.md``.
"""

import importlib.metadata
import zipfile
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Final, Literal
from xml.etree import ElementTree as ET

import niquests
import polars as pl
from tenacity import retry, retry_if_exception, stop_after_attempt, wait_exponential_jitter

from dd_flock.staging import transaction
from dd_scrape._lineage import stamp
from dd_scrape._run import RUN_STAMP, Dataset, Landed, Mode, RawFile, Run, Task, insert
from duckdata import LINEAGE, claim, current, open_lake
from duckdata.registry import table

type Listing = Literal["notifications_txt", "notifications_xml"]
"""A file of the ZIP, by its table."""

URL: Final = "https://disclosures-clerk.house.gov/public_disc/post-employment/PostEmployment.zip"
FILES: Final = ("PostEmployment.txt", "PostEmployment.xml")
COLUMNS: Final = {
    "EmployeeName": "employee_name",
    "OfficeName": "office_name",
    "TerminationDate": "termination_date",
    "LobbyingEligibilityDate": "lobbying_eligibility_date",
}
"""The raw column of each field, in the source's order: a file with others is refused."""
SESSION: Final = niquests.Session(
    headers={"User-Agent": f"dd-scrape/{importlib.metadata.version('dd-scrape')}"}, timeout=60
)


def _transient(e: BaseException) -> bool:
    """Worth asking for again: a dropped connection, a cut body, a 408, a 429 or a 5xx."""
    if isinstance(e, niquests.exceptions.HTTPError):
        status: int = (e.response.status_code or 0) if e.response is not None else 0
        return status in (408, 429) or status >= 500
    return isinstance(
        e,
        (
            niquests.exceptions.ChunkedEncodingError,
            niquests.exceptions.ConnectionError,
            niquests.exceptions.Timeout,
        ),
    )


@retry(
    stop=stop_after_attempt(4),
    wait=wait_exponential_jitter(multiplier=10, max=120),
    retry=retry_if_exception(_transient),
    reraise=True,
)
def download(run: Run) -> RawFile:
    """The ZIP as sent, from the run's directory where a resumed run holds it, and its date."""
    into: Path = run.dir("house.post_employment")
    for held in into.glob("PostEmployment_*.zip"):
        stamped: str = held.stem.rpartition("_")[2]
        return RawFile(held, datetime.strptime(stamped, RUN_STAMP).replace(tzinfo=UTC))
    resp: niquests.Response = SESSION.get(URL).raise_for_status()
    as_at: datetime = parsedate_to_datetime(resp.headers["Last-Modified"]).astimezone(UTC)
    into.mkdir(parents=True, exist_ok=True)
    part: Path = into / "PostEmployment.part"
    part.write_bytes(resp.content or b"")
    return RawFile(part.replace(into / f"PostEmployment_{as_at:{RUN_STAMP}}.zip"), as_at)


def read(archive: Path) -> dict[Listing, pl.DataFrame]:
    """Both lists of the ZIP, every value as sent, each row numbered from 1.

    ``ValueError`` unless the ZIP holds the two files alone, each of the known fields alone, and
    the two are the same list: they differ only by spaces within a person's name.
    """
    with zipfile.ZipFile(archive) as z:
        if sorted(z.namelist()) != [*FILES]:
            raise ValueError(f"{URL} holds {z.namelist()}, not {FILES}")
        text, markup = (z.read(name) for name in FILES)
    head, *lines = text.decode().removesuffix("\r\n").split("\r\n")
    sent: list[list[str]] = [line.split("\t") for line in lines]
    if head.split("\t") != [*COLUMNS] or any(len(row) != len(COLUMNS) for row in sent):
        raise ValueError(f"{FILES[0]}: not rows of {', '.join(COLUMNS)} under {head!r}")
    root = ET.fromstring(markup)
    if root.tag != "PostEmployment" or any(
        e.tag != "Employee"
        or e.attrib
        or [c.tag for c in e] != [*COLUMNS]
        or any(len(c) or c.attrib for c in e)
        for e in root
    ):
        raise ValueError(f"{FILES[1]}: not a list of Employee with {', '.join(COLUMNS)}")
    txt, xml = (
        pl.DataFrame(rows, dict.fromkeys(COLUMNS.values(), pl.String()), orient="row").select(
            pl.int_range(1, pl.len() + 1, dtype=pl.Int64()).alias("row_no"), pl.all()
        )
        for rows in (sent, [[c.text or "" for c in e] for e in root])
    )
    spaceless: pl.Expr = pl.col("employee_name").str.replace_all(" ", "", literal=True)
    if not len(txt) or not txt.with_columns(spaceless).equals(xml.with_columns(spaceless)):
        raise ValueError(f"{URL}: {len(txt)} rows as text and {len(xml)} as XML, not one list")
    return {"notifications_txt": txt, "notifications_xml": xml}


def scrape(run: Run, mode: Mode) -> list[Landed]:
    """Land both lists; nothing where ``if-changed`` finds that they are the current ones.

    The Clerk writes the ZIP anew whether or not the list has changed, so its rows are compared
    and not its date.
    """
    archive, as_at = download(run)
    lists: dict[Listing, pl.DataFrame] = read(archive)
    landings: dict[Listing, pl.DataFrame] = {
        name: stamp(
            rows.lazy(),
            effective_date=pl.col("termination_date").str.to_date("%m/%d/%Y"),
            as_at=as_at,
            sourced_at=run.sourced_at,
        ).collect()
        for name, rows in lists.items()
    }
    if mode == "if-changed":
        with open_lake() as con:
            held: dict[Listing, pl.DataFrame] = {
                name: pl.DataFrame(
                    con.sql(
                        f"select * exclude ({', '.join(LINEAGE)}) "  # noqa: S608
                        f"from {current(table('raw', 'house.post_employment', name))}"
                    )
                ).sort("row_no")
                for name in lists
            }
        if all(held[name].equals(rows) for name, rows in lists.items()):
            return []
    with open_lake("write") as con, transaction(con):
        landed: list[Landed] = []
        for name, landing in landings.items():
            target: str = table("raw", "house.post_employment", name)
            claim(con, target, run.sourced_at)
            landed.append(insert(con, target, landing.lazy(), len(landing)))
        return landed


def tasks(_: tuple[str, ...]) -> list[Task]:
    """The one ZIP."""
    return [Task("", scrape)]


DATASET: Final = Dataset(
    "who left the House, from which office, and until when they may not lobby it, since November "
    "2007 (one request)",
    tasks,
    resumes=True,
)
