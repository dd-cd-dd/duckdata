"""GLEIF's Golden Copy into ``lake.raw.gleif.golden_copy``: one publish's three files, as one.

A publish is what GLEIF held at a UTC cut-off, 00:00, 08:00 or 16:00: every LEI record (``lei2``),
relationship (``rr``) and reporting exception (``repex``). One task downloads the three files of
one publish, reads each whole, and only then adds them to their tables in one transaction, so the
current landings of the three tables are always of one publish.
See ``docs/sourcing/gleif/GOLDEN_COPY_lei_level_1_and_2.md``.
"""

import importlib.metadata
import os
import re
import tempfile
import time
import zipfile
from collections.abc import Iterator, Mapping
from datetime import UTC, datetime
from functools import partial
from pathlib import Path
from typing import Final, Literal, NamedTuple

import duckdb
import niquests
import polars as pl
from loguru import logger
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential_jitter
from urllib3 import Retry

from dd_flock.staging import transaction
from dd_scrape._lineage import stamp
from dd_scrape._run import Dataset, Landed, Listed, Mode, Run, Subset, Task, insert, uploads
from duckdata import claim, open_lake
from duckdata.registry import table

type Kind = Literal["lei2", "rr", "repex"]
"""A file of a publish, in GLEIF's own word for it, which names its table too."""

API: Final = "https://goldencopy.gleif.org/api/v2/golden-copies/publishes"
PUBLISH: Final = "%Y%m%d-%H%M"
"""How GLEIF names a publish: its cut-off in UTC."""
FIRST: Final = datetime(2022, 3, 1, tzinfo=UTC)
"""The files of earlier publishes are of other format versions."""
CHUNK_BYTES: Final = 1 << 20
PARSE_BYTES: Final = 128 << 20
"""JSON read at a time."""
CONTACT: Final = os.environ.get("DD_SCRAPE_CONTACT", "")


class Layout(NamedTuple):
    """How the records of a kind of file become rows."""

    version: str
    """The ``cdf_version`` this reads; another is refused before the download."""
    record: str
    """The one member of an item of the file's array that is the record; empty where the item is."""
    text: tuple[str, ...]
    """Its members that hold one text and are always there: the text alone is landed."""
    nested: tuple[str, ...]
    """Its other members, landed as their JSON; null where a record has none."""


FILES: Final[Mapping[Kind, Layout]] = {
    "lei2": Layout("LEI_3.1", "", ("LEI",), ("Entity", "Registration", "Extension")),
    "rr": Layout("RR_2.1", "RelationshipRecord", (), ("Relationship", "Registration")),
    "repex": Layout(
        "REPEX_2.1",
        "",
        ("LEI", "ExceptionCategory"),
        ("ExceptionReason", "ExceptionReference", "Extension"),
    ),
}

SESSION: Final = niquests.Session(
    # identity: the bytes received are counted against the size the API states
    headers={
        "User-Agent": f"dd-scrape/{importlib.metadata.version('dd-scrape')}"
        + (f" ({CONTACT})" if CONTACT else ""),
        "Accept-Encoding": "identity",
    },
    timeout=120.0,
    retries=Retry(
        total=5,
        backoff_factor=2,
        backoff_max=120,
        status_forcelist=(408, 429, 500, 502, 503, 504),
        raise_on_status=False,  # a 429 that outlasts the retries is returned, so refused sees it
    ),
    hooks={
        "pre_request": [
            lambda _: time.sleep(0.25),
            lambda req: logger.info(f"{req.method} {req.url}"),
        ]
    },
)
RETRY: Final = retry(
    stop=stop_after_attempt(4),
    wait=wait_exponential_jitter(multiplier=5, max=120),
    retry=retry_if_exception_type(
        (niquests.exceptions.ChunkedEncodingError, niquests.exceptions.ConnectionError)
    ),
    reraise=True,
)
"""``SESSION`` cannot retry a body that broke mid-stream; the largest file takes two minutes."""
_FILE: Final = pl.Struct(
    {
        "record_count": pl.Int64(),
        "size": pl.Int64(),
        "url": pl.String(),
        "cdf_version": pl.String(),
    }
)
_PUBLISH: Final = pl.Struct({"publish_date": pl.String(), "full_file": pl.Struct({"json": _FILE})})


class File(NamedTuple):
    """The full JSON file of one kind in one publish, as the API lists it."""

    kind: Kind
    publish: datetime
    url: str
    size: int
    records: int


def listed(kind: Kind, path: str) -> Iterator[File]:
    """The full JSON files of ``kind`` the API lists at ``path``: ``/latest``, a publish, a page."""
    body: bytes = SESSION.get(f"{API}/{kind}{path}").raise_for_status().content or b""
    many: bool = path.startswith("?")
    found: pl.DataFrame = pl.read_json(
        body, schema={"data": pl.List(_PUBLISH) if many else _PUBLISH}
    )
    rows: pl.DataFrame = (
        (found.explode("data") if many else found)
        .unnest("data")
        .unnest("full_file")
        .unnest("json")
        .with_columns(pl.col("publish_date").str.to_datetime("%Y-%m-%d %H:%M:%S", time_zone="UTC"))
    )
    for at, records, size, url, version in rows.iter_rows():
        match at, records, size, url:
            case datetime(), int(), int(), str():
                if version != FILES[kind].version:
                    raise ValueError(
                        f"{kind} of {at:{PUBLISH}} is {version}, this reads {FILES[kind].version}"
                    )
                yield File(kind, at, url, size, records)
            case _:
                raise ValueError(f"{API}/{kind}{path}: a publish with no full JSON file: {at}")


@RETRY
def download(file: File, run: Run) -> Path:
    """GET ``file``'s zip into the run's directory as sent, checked against the size listed."""
    dest: Path = run.dir("gleif.golden_copy") / f"{file.kind}_{file.publish:%Y%m%dT%H%M%SZ}.zip"
    try:
        with (
            SESSION.get(file.url, stream=True).raise_for_status() as resp,
            dest.open("wb") as out,
        ):
            got: int = sum(out.write(chunk) for chunk in resp.iter_content(CHUNK_BYTES))
    except BaseException:
        dest.unlink(missing_ok=True)
        raise
    if got != file.size:
        dest.unlink()
        raise ValueError(f"{dest.name}: body {got:,} B, the API lists {file.size:,} B")
    return dest


def parse(kind: Kind, path: Path, into: Path) -> int:
    r"""Write the records of the zip ``path`` as ``into/<kind>_*.parquet``; how many there are.

    The member is ``{"<name>":[``, the records with ``\n},\n{`` between them, then ``]}``: one
    object too big for a JSON reader. It is cut between records into arrays that DuckDB takes
    apart, text and key order as sent. A cut that is not between records is no JSON, and DuckDB
    says so. Nothing is dropped in silence: a member ``FILES`` does not name, one beside the
    record, or an attribute of a member landed as its text alone is a ``ValueError``.
    """
    layout: Layout = FILES[kind]
    # as text: polars reads DuckDB's JSON type back from parquet as bytes
    columns: str = ", ".join(
        [f"record->>'/{c}/$' as {c.lower()}" for c in layout.text]
        + [f"(record->'/{c}')::varchar as {c.lower()}" for c in layout.nested]
    )
    record: str = f"item->'/{layout.record}'" if layout.record else "item"
    # what is there and lands in no column: every name in each object that is taken apart
    holds: list[tuple[str, tuple[str, ...]]] = [
        ("record", (*layout.text, *layout.nested)),
        *((f"record->'/{c}'", ("$",)) for c in layout.text),
        *([("item", (layout.record,))] if layout.record else []),
    ]
    strays: str = ", ".join(
        f"list_filter(json_keys({of}), lambda k: k not in {[*names]})" for of, names in holds
    )
    rows: int = 0
    with (
        zipfile.ZipFile(path) as zf,
        zf.open(zf.namelist()[0]) as member,
        duckdb.connect() as con,
    ):
        held: bytes = member.read(1 << 12)
        if not re.match(rb'\{"\w+":\[\s*\{', held):
            raise ValueError(f"{path.name}: starts {held[:40]!r}")
        held = held[held.index(b"[") + 1 :]
        more: bool = True
        for part in range(1 << 16):
            chunk: bytes = member.read(PARSE_BYTES)
            held += chunk
            more = bool(chunk)
            cut: int = held.rfind(b"\n},\n{") + 2 if more else held.rindex(b"]}")
            if cut < 2:
                continue
            frame: pl.DataFrame = pl.DataFrame(
                con.sql(
                    f"select {columns}, list_concat({strays}) as strays "  # noqa: S608
                    f"from (select item, {record} as record "
                    "from (select unnest(from_json($items, '[\"json\"]')) as item))",
                    params={"items": f"[{held[:cut].decode()}]"},
                )
            )
            held = held[cut + 1 :]
            if new := set(frame["strays"].explode().drop_nulls()):
                raise ValueError(
                    f"{path.name}: members this does not read: {sorted(map(str, new))}"
                )
            frame.drop("strays").write_parquet(into / f"{kind}_{part:05}.parquet")
            rows += frame.height
            if not more:
                break
    return rows


def scrape(name: str, run: Run, mode: Mode) -> list[Landed]:
    """Land the publish ``name``; nothing where ``if-changed`` finds the lake holds it."""
    at: datetime = named(name)
    if at in uploads(mode, table("raw", "gleif.golden_copy", "lei2")):
        return []
    files: list[File] = [f for kind in FILES for f in listed(kind, f"/{name}")]
    if [f.publish for f in files] != [at] * len(FILES):
        raise ValueError(f"{name}: the API answers with {files}")
    with tempfile.TemporaryDirectory(dir=run.dir("gleif.golden_copy")) as parsed:
        into = Path(parsed)
        for f in files:
            if (rows := parse(f.kind, download(f, run), into)) != f.records:
                raise ValueError(f"{name}: {f.kind} holds {rows:,}, the API lists {f.records:,}")
        with open_lake("write") as con:
            con.execute("set threads = 4")  # a writer a thread, each holding JSON row groups
            with transaction(con):
                for f in files:
                    claim(con, table("raw", "gleif.golden_copy", f.kind), run.sourced_at)
                return [
                    insert(
                        con,
                        table("raw", "gleif.golden_copy", f.kind),
                        stamp(
                            pl.scan_parquet(into / f"{f.kind}_*.parquet"),
                            effective_date=pl.lit(at.date(), pl.Date()),
                            as_at=at,
                            sourced_at=run.sourced_at,
                        ),
                        f.records,
                    )
                    for f in files
                ]


def named(token: str) -> datetime:
    """The cut-off a publish is named after, else a ``ValueError``."""
    at: datetime = datetime.strptime(token, PUBLISH).replace(tzinfo=UTC)
    # the first, as strptime reads 20261230-16 as 01:06
    if f"{at:{PUBLISH}}" != token or at < FIRST or at.hour % 8 or at.minute:
        raise ValueError(f"{token!r} is no cut-off from {FIRST:{PUBLISH}} on")
    return at


def tasks(subset: tuple[str, ...]) -> list[Task]:
    """The publish named, else the latest; its name is asked for once, and all three files by it."""
    names: tuple[str, ...] = subset or tuple(
        f"{f.publish:{PUBLISH}}" for f in listed("lei2", "/latest")
    )
    return [Task(name, partial(scrape, name)) for name in names]


def discover() -> Iterator[Listed]:
    """The last 100 publishes, about 33 days, by their LEI file."""
    for f in listed("lei2", "?per_page=100"):
        note: str = f"{f.records:,} LEI records; the size is lei2's alone"
        yield Listed(f"{f.publish:{PUBLISH}}", f.size, f.publish, note)


DATASET: Final = Dataset(
    "GLEIF's Golden Copy, every LEI record, relationship and reporting exception as of one "
    "publish (1.3 GB zipped, 8 min)",
    tasks,
    Subset(
        "one publish, by its UTC cut-off at 00:00, 08:00 or 16:00 (20261230-1600), from "
        f"{FIRST:{PUBLISH}} on; none is the latest",
        named,
        one=True,  # the tables tell landings apart by the run alone
    ),
    clean=False,
    discover=discover,
)
