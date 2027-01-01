"""The House Clerk's lobbying filings into ``lake.raw.house.lobbying_disclosures``.

Two lists name the ZIPs on offer: LD-1 registrations by year and LD-2 reports by period under
``LD/``, LD-203 contribution reports by half-year under ``LC/``. A ZIP holds an XML file per filing
and is a unit of the lake's tables, by its ``filename``: ``LD/2026_3rdQuarter_XML.zip``. It lands
in one transaction with its row in ``archives``, so one that is there is there whole.
"""

import hashlib
import importlib.metadata
import os
import re
import time
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter
from collections.abc import Collection, Iterator, Mapping, Sequence
from contextlib import suppress
from datetime import UTC, date, datetime, timedelta
from email.utils import parsedate_to_datetime
from functools import partial
from pathlib import Path
from typing import Final, NamedTuple
from zoneinfo import ZoneInfo

import niquests
import polars as pl
from loguru import logger
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential_jitter
from urllib3 import Retry

from dd_flock.staging import transaction
from dd_scrape._lineage import stamp
from dd_scrape._run import (
    FAILURES,
    RUN_STAMP,
    Dataset,
    Landed,
    Mode,
    RawFile,
    Run,
    Subset,
    Task,
    insert,
    refused,
    told,
    uploads,
)
from dd_scrape.house.lobbying_disclosures._forms import FORMS, FormName, Value, read, schema
from duckdata import AS_AT_DATE, SOURCED_AT, claim, current, open_lake
from duckdata.registry import KnownDatasetName, table

NAME: Final[KnownDatasetName] = "house.lobbying_disclosures"
DATA: Final = "https://disclosurespreview.house.gov/data"
LISTS: Final = ("LD/LdSearchPastFilings.json", "LC/LcSearchPastFilings.json")
FILENAME: Final = re.compile(
    r"(L[DC])/(20\d\d)_(?:MidYear|YearEnd|1stQuarter|2ndQuarter|3rdQuarter|4thQuarter|Registrations)"
    r"_XML\.zip"
)
EMPTY: Final = frozenset(
    {"LD/2002_MidYear_XML.zip", "LD/2002_YearEnd_XML.zip", "LD/2003_YearEnd_XML.zip"}
)
"""The ZIPs that hold no filing. Any other that comes without one is refused."""
CLOCK: Final = ZoneInfo("America/New_York")
"""Of the times in the lists and in the ZIPs, which name no zone."""
BATCH: Final = 2_000
"""Filings parsed into one frame."""
SESSION: Final = niquests.Session(
    headers={
        "User-Agent": f"dd-scrape/{importlib.metadata.version('dd-scrape')}",
        "Accept-Encoding": "identity",  # the bytes received are counted against Content-Length
    },
    timeout=120.0,
    retries=Retry(
        total=3,
        backoff_factor=2,
        backoff_max=60,
        status_forcelist=(408, 429, 500, 502, 503, 504),  # 500 is also its answer for no such file
        raise_on_status=False,  # returned after the last, so refused sees a 429
    ),
    hooks={
        "pre_request": [
            lambda _: time.sleep(1.0),
            lambda req: logger.info(f"{req.method} {req.url}"),
        ]
    },
)


class Entry(NamedTuple):
    """A line of a list: a ZIP on offer."""

    filename: str
    """Its path below ``DATA``, the lake's name for it."""
    name: str
    """What the list calls it, with a time: ``2026 3rdQuarter XML (12/24/2026 11:33:03 AM)``."""

    @property
    def stated(self) -> datetime:
        """The time in ``name``: that of the ZIP's newest file when the list was made."""
        at: str = self.name.partition("(")[2].rstrip(")")
        return datetime.strptime(at, "%m/%d/%Y %I:%M:%S %p").replace(tzinfo=CLOCK).astimezone(UTC)


class Held(NamedTuple):
    """The current landing of a ZIP."""

    name: str
    bytes: int
    contents: str
    newest: datetime
    members: int


@retry(
    stop=stop_after_attempt(4),
    wait=wait_exponential_jitter(multiplier=5, max=120),
    retry=retry_if_exception_type(
        (
            niquests.exceptions.ChunkedEncodingError,
            niquests.exceptions.ConnectionError,
            niquests.exceptions.Timeout,
        )
    ),
    reraise=True,
)
def fetch(filename: str, run: Run) -> RawFile:
    """``filename`` in the run's directory as sent, asked for unless it is there already."""
    base, _, suffix = filename.replace("/", "_").rpartition(".")
    if kept := sorted(run.dir(NAME).glob(f"{base}_*.{suffix}")):
        stamped: str = kept[-1].stem.rpartition("_")[2]
        return RawFile(kept[-1], datetime.strptime(stamped, RUN_STAMP).replace(tzinfo=UTC))
    part: Path = run.dir(NAME) / f"{base}.part"
    with (
        SESSION.get(f"{DATA}/{filename}", stream=True).raise_for_status() as resp,
        part.open("wb") as out,
    ):
        got: int = sum(out.write(chunk) for chunk in resp.iter_content(1 << 20))
        out.flush()
        os.fsync(out.fileno())  # or a power loss could leave a file --resume would keep
        size, modified = resp.headers.get("Content-Length"), resp.headers.get("Last-Modified")
    if not isinstance(size, str) or not isinstance(modified, str) or int(size) != got:
        raise niquests.exceptions.ConnectionError(f"{filename}: {got:,} B of {size}, {modified}")
    as_at: datetime = parsedate_to_datetime(modified).astimezone(UTC)
    return RawFile(part.replace(run.dir(NAME) / f"{base}_{as_at:{RUN_STAMP}}.{suffix}"), as_at)


def listed(filename: str, body: bytes) -> list[Entry]:
    """The entries of a list, in its order; a ``ValueError`` where one is not as known."""
    rows: pl.DataFrame = pl.read_json(body)
    if rows.schema != {"name": pl.String(), "file": pl.String()} or rows.is_empty():
        raise ValueError(f"{filename}: {rows.height} entries of {rows.schema}")
    entries: list[Entry] = []
    for name, file in rows.iter_rows():
        entry = Entry(f"{filename[:3]}{file}", name)
        title: str = file.removesuffix(".zip").replace("_", " ")
        if not FILENAME.fullmatch(entry.filename) or not name.startswith(f"{title} ("):
            raise ValueError(f"{filename}: an entry not known, {name!r} of {file!r}")
        entry.stated  # noqa: B018 a time that does not parse is refused here
        entries.append(entry)
    if repeated := [f for f, n in Counter(e.filename for e in entries).items() if n > 1]:
        raise ValueError(f"{filename}: names {repeated} twice")
    return entries


def _frames(
    path: Path, members: Sequence[zipfile.ZipInfo]
) -> Iterator[tuple[FormName | None, pl.DataFrame]]:
    """The filings ``members`` of a ZIP by form, ``BATCH`` at a time; under ``None`` those unread.

    ``as_at`` is the time of the filing's own file, ``effective`` the day it was signed, or that
    file's where it states none or a later one. More unread than a stray few is a form that has
    changed: a ``ValueError``.
    """
    dated = {"member_name": pl.String(), "effective": pl.Date(), "as_at": pl.Datetime("us", "UTC")}
    schemas: dict[FormName | None, pl.Schema] = {
        name: pl.Schema(dated | schema(layout) | {"error_elements": pl.List(pl.String())})
        for name, layout in FORMS.values()
    } | {None: pl.Schema(dated | {"error": pl.String(), "content": pl.Binary()})}
    unread: list[dict[str, str | bytes | date]] = []
    with zipfile.ZipFile(path) as zf:
        for start in range(0, len(members), BATCH):
            rows: dict[FormName, list[dict[str, Value | date]]] = {}
            for member in members[start : start + BATCH]:
                body: bytes = zf.read(member)  # which checks its CRC
                at: datetime = datetime(*member.date_time, tzinfo=CLOCK)
                key: dict[str, str | date] = {
                    "member_name": member.filename,
                    "as_at": at.astimezone(UTC),
                }
                day: date = at.date()
                try:
                    form, row = read(body)
                except (ET.ParseError, ValueError) as e:
                    logger.warning(f"{path.name}: {member.filename} cannot be read: {e}")
                    unread.append(key | {"effective": day, "error": str(e), "content": body})
                    continue
                if signed := re.match(r"\s*(\d+)/(\d+)/(\d{4})\b", str(row["signed_date"])):
                    month, of_month, year = map(int, signed.groups())
                    with suppress(ValueError):  # a day no calendar has
                        day = min(day, date(year, month, of_month))
                rows.setdefault(form, []).append({**key, "effective": day, **row})
            for form, batch in rows.items():
                yield form, pl.DataFrame(batch, schemas[form])
    if len(unread) > max(10, len(members) // 100):
        raise ValueError(
            f"{path.name}: {len(unread):,} of {len(members):,} files cannot be read, the first "
            f"{unread[0]['member_name']}: {unread[0]['error']}"
        )
    if unread:
        yield None, pl.DataFrame(unread, schemas[None])


def land(entry: Entry, run: Run, held: Held | None) -> list[Landed]:
    """Download the ZIP of ``entry`` and land it, unless what is ``held`` has the same files.

    Each filing is in the table of its form, or with its error in ``unreadable``; the ZIP's row in
    ``archives`` says how many of each. Its ``dd_as_at_date`` is that of its newest file, for an
    empty ZIP the ``Last-Modified``, which is when the House last built it.
    """
    path, modified = fetch(entry.filename, run)
    with zipfile.ZipFile(path) as zf:
        # LC/2008_YearEnd has one filing twice, the same to the byte
        members: list[zipfile.ZipInfo] = [
            *{(m.filename, m.CRC, m.file_size): m for m in zf.infolist()}.values()
        ]
    if not members and entry.filename not in EMPTY:
        raise ValueError(f"{entry.filename}: holds no filing")
    names: set[str] = {m.filename for m in members}
    if len(names) < len(members) or not all(re.fullmatch(r"\d+\.xml", n) for n in names):
        raise ValueError(f"{entry.filename}: two files of one name or one not named <number>.xml")
    contents: str = hashlib.sha256(
        "".join(
            f"{m.filename} {m.CRC:08x} {m.file_size} {m.date_time}\n"
            for m in sorted(members, key=lambda m: m.filename)
        ).encode()
    ).hexdigest()
    if held and held.contents == contents:
        return []
    if held and len(members) < held.members:
        logger.warning(f"{entry.filename}: {len(members):,} files, {held.members:,} last time")
    newest: datetime = max(
        (datetime(*m.date_time, tzinfo=CLOCK).astimezone(UTC) for m in members), default=modified
    )
    if members and newest < entry.stated - timedelta(seconds=2):  # a ZIP's times are even seconds
        logger.warning(f"{entry.filename}: its newest file is of {newest}, not {entry.stated}")
    frames: dict[FormName | None, list[pl.DataFrame]] = {}
    for form, frame in _frames(path, members):
        frames.setdefault(form, []).append(frame)
    counts: dict[FormName | None, int] = {k: sum(map(len, v)) for k, v in frames.items()}
    if sum(counts.values()) != len(members):
        raise ValueError(f"{entry.filename}: read {counts} of {len(members):,} files")
    with path.open("rb") as f:
        sha256: str = hashlib.file_digest(f, "sha256").hexdigest()
    archive = pl.DataFrame(
        {
            "url": f"{DATA}/{entry.filename}",
            "name": entry.name,
            "last_modified": modified,
            "bytes": path.stat().st_size,
            "sha256": sha256,
            "contents_sha256": contents,
            "files": len(members),
            "unreadable_files": counts.get(None, 0),
            "effective": newest.date(),
            "as_at": newest,
        }
    )
    with open_lake("write") as con:
        con.execute("set threads = 2")
        with transaction(con):
            done: list[Landed] = []
            for leaf, parts in {
                "archives": [archive],
                **{form or "unreadable": parts for form, parts in frames.items()},
            }.items():
                target: str = table("raw", NAME, leaf)
                rows: pl.DataFrame = pl.concat(parts).with_columns(filename=pl.lit(entry.filename))
                claim(con, target, run.sourced_at, filename=entry.filename)
                landing: pl.LazyFrame = stamp(
                    rows.lazy(),
                    effective_date=pl.col("effective"),
                    as_at=pl.col("as_at"),
                    sourced_at=run.sourced_at,
                ).drop("effective", "as_at")
                done.append(insert(con, target, landing, rows.height))
    logger.info(f"{entry.filename}: landed {len(members):,} files")
    return done


def _land_list(filename: str, run: Run, mode: Mode) -> tuple[list[Entry], list[Landed]]:
    """The run's copy of a list, and what of it landed: nothing if this run or the lake has it."""
    path, as_at = fetch(filename, run)
    entries: list[Entry] = listed(filename, path.read_bytes())
    target: str = table("raw", NAME, "listings")
    if as_at in uploads(mode, target, filename=filename):
        return entries, []
    with open_lake("write") as con, transaction(con):
        if con.execute(
            f"from {target} where {SOURCED_AT} = ? and filename = ? limit 1",
            [run.sourced_at, filename],
        ).fetchall():
            return entries, []
        claim(con, target, run.sourced_at, filename=filename)
        rows = pl.DataFrame({"name": [e.name for e in entries]}).with_columns(
            pl.lit(filename).alias("filename"),
            pl.Series("file", [e.filename[3:] for e in entries]),
            pl.int_range(1, pl.len() + 1, dtype=pl.Int32()).alias("row_no"),
        )
        landing: pl.LazyFrame = stamp(
            rows.lazy(),
            effective_date=pl.lit(as_at.date()),
            as_at=as_at,
            sourced_at=run.sourced_at,
        )
        return entries, [insert(con, target, landing, rows.height)]


def _unchanged(entry: Entry, held: Held) -> bool:
    """Whether the ZIP on offer is the one held, by the time its list states and its size.

    A list can be days older than the ZIP, so the size is asked for: a ZIP that has gained, lost or
    changed a filing is almost never of the same length, and the list says so in time if it is.
    """
    if entry.name != held.name and not (
        timedelta(0) <= entry.stated - held.newest < timedelta(seconds=2)
    ):
        return False
    resp = SESSION.head(f"{DATA}/{entry.filename}").raise_for_status()
    return resp.headers.get("Content-Length") == str(held.bytes)


def scrape(subset: tuple[str, ...], run: Run, mode: Mode) -> list[Landed]:
    """Land both lists, then each ZIP they name, the newest period first; the rows added by table.

    A resumed run reads the lists it holds and leaves out the ZIPs it has landed. ``if-changed``
    leaves out those the lake has as they are on offer. A ZIP that fails keeps no other from
    landing, unless the House refuses us; the run then fails with their names. Once all are done
    the lists are read again: a ZIP they give another time has been rebuilt meanwhile, and is named
    in a warning; what landed is whole, of one build, and the next ``if-changed`` lands the newer.
    A period that the lists leave out is named in a warning too.
    """
    done: list[Landed] = []
    offered: dict[str, Entry] = {}
    for filename in LISTS:
        entries, landed = _land_list(filename, run, mode)
        done += landed
        offered |= {e.filename: e for e in entries}
    last: int = max(int(f[3:7]) for f in offered)  # whose periods are still to come
    halves, quarters = (
        ("MidYear", "YearEnd"),
        ("1stQuarter", "2ndQuarter", "3rdQuarter", "4thQuarter"),
    )
    if lacking := [
        filename
        for year in range(2002, last)
        for folder, periods in (
            ("LD", ("Registrations", *(halves if year < 2008 else quarters))),
            ("LC", halves if year >= 2008 else ()),
        )
        for period in periods
        if (filename := f"{folder}/{year}_{period}_XML.zip") not in offered
    ]:
        logger.warning(f"the lists leave out {len(lacking)} ZIPs, {', '.join(lacking[:9])}")
    chosen: list[Entry] = [offered[f] for f in _select(subset, offered)]
    archives: str = table("raw", NAME, "archives")
    held: dict[str, Held] = {}
    with open_lake() as con:
        ours: set[object] = {
            f
            for (f,) in con.execute(
                f"select filename from {archives} where {SOURCED_AT} = ?",  # noqa: S608
                [run.sourced_at],
            ).fetchall()
        }
        if mode == "if-changed":
            found = pl.DataFrame(
                con.sql(
                    f"select filename, name, bytes, contents_sha256, {AS_AT_DATE}, files "  # noqa: S608
                    f"from {current(archives)}"
                )
            )
            held = {filename: Held(*rest) for filename, *rest in found.iter_rows()}
    for gone in sorted(set(held) - set(offered)):
        logger.warning(f"{gone}: the lake holds it, the House no longer lists it")
    failed: list[str] = []
    asked: bool = False
    for entry in chosen:
        if entry.filename in ours:
            continue
        kept: bool = any(run.dir(NAME).glob(f"{entry.filename.replace('/', '_')[:-4]}_*.zip"))
        try:
            of: Held | None = held.get(entry.filename)
            if of and not kept and _unchanged(entry, of):
                continue
            asked |= not kept
            done += land(entry, run, of)
        except FAILURES as e:
            if refused(e):
                raise
            logger.error(f"{entry.filename}: {told(e)}")
            if isinstance(e, zipfile.BadZipFile):  # or --resume would read it again
                fetch(entry.filename, run).path.unlink()
            failed.append(entry.filename)
    if asked:  # a replay of what the cache holds asks for nothing
        now: Mapping[str, str] = {
            e.filename: e.name
            for filename in LISTS
            for e in listed(
                filename, SESSION.get(f"{DATA}/{filename}").raise_for_status().content or b""
            )
        }
        for entry in chosen:
            if now.get(entry.filename) != entry.name:
                logger.warning(f"{entry.filename}: now listed as {now.get(entry.filename)!r}")
    if failed:
        raise ValueError(f"{len(failed)} of {len(chosen)} ZIPs did not land: {' '.join(failed)}")
    rows: Counter[str] = Counter()
    for target, count in done:
        rows[target] += count
    return [Landed(target, count) for target, count in rows.items()]


def _select(subset: tuple[str, ...], offered: Collection[str]) -> list[str]:
    """The ZIPs named, and those of the lists and years named; for ``()`` every one offered.

    By year, the latest first; within one as the lists have them, from the last.
    """
    lists: set[str] = {t for t in subset if t in ("LD", "LC")} or {"LD", "LC"}
    years: set[str] = {t for t in subset if t.isdigit()}
    named: list[str] = [t for t in subset if FILENAME.fullmatch(t)]
    if missing := [t for t in named if t not in offered]:
        raise LookupError(f"the House does not list {', '.join(missing)}")
    whole: bool = len(named) < len(subset) or not subset
    chosen: list[str] = [
        f for f in offered
        if f in named or (whole and f[:2] in lists and (not years or f[3:7] in years))
    ]  # fmt: skip
    if not chosen:
        raise LookupError(f"the House lists no ZIP of {' '.join(subset)}")
    return sorted(chosen, key=lambda f: f[3:7])[::-1]


def check(token: str) -> None:
    """A subset token: a ZIP, ``LD``, ``LC`` or a year, else a ``ValueError``."""
    if not re.fullmatch(rf"L[DC]|20\d\d|{FILENAME.pattern}", token):
        raise ValueError(token)


def tasks(subset: tuple[str, ...]) -> list[Task]:
    """The one crawl, of what ``subset`` names."""
    return [Task("", partial(scrape, subset))]


DATASET: Final = Dataset(
    "US lobbying registrations, reports and contribution reports, the House Clerk's XML (150 ZIPs, "
    "2.7 GB, about an hour)",
    tasks,
    Subset(
        "ZIPs (LD/2026_3rdQuarter_XML.zip), LD (registrations and reports), LC (contribution "
        "reports) and years (2026); LD 2026 is that year's registrations and reports",
        check,
    ),
    resumes=True,
)
