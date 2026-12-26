"""What the BLS datasets share: the session, raw files, names, and ``Bls``, the class of all four.

``TimeSeries`` is a ``Bls`` whose files are a database of ``/pub/time.series/``: OEWS, CES and SAE,
not QCEW. A sink inserts: a table keeps every upload of its file that was landed, and readers take
the current one (``duckdata.current``).
"""

import gzip
import importlib.metadata
import io
import os
import re
import time
import zipfile
from abc import abstractmethod
from collections.abc import Callable, Iterable, Iterator, Mapping
from datetime import UTC, date, datetime
from email.utils import parsedate_to_datetime
from typing import Final, Literal, final, override

import niquests
import polars as pl
from attrs import frozen
from loguru import logger
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential_jitter,
)
from urllib3 import Retry

from dd_flock.staging import transaction
from dd_scrape._dataset import Files, Flags, ScrapeError, checked
from dd_scrape._lineage import stamp
from dd_scrape._run import FAILURES, Landed, Listed, RawFile, Run, insert, told, uploads
from duckdata import LINEAGE, claim, open_lake, tables
from duckdata.registry import KnownDatasetName, table
from duckify import App, step

BLS_DATASETS: Final[Mapping[str, KnownDatasetName]] = {
    "oe": "bls.oews",
    "ce": "bls.ces",
    "sm": "bls.sae",
    "qcew": "bls.qcew",
}
DATA_SCHEMA: Final = pl.Schema(
    {
        "series_id": pl.String,
        "year": pl.Int16,
        "period": pl.String,
        "value": pl.Float64,
        "footnote_codes": pl.String,
    }
)
"""One for every ``time.series`` data file: BLS adds and renames them, so none is listed in code."""
CHUNK_BYTES: Final = 1 << 20
SESSION: Final = niquests.Session(
    headers={
        # Akamai 403s an agent without a contact
        "User-Agent": f"dd-scrape/{importlib.metadata.version('dd-scrape')} "
        f"({os.environ.get('DD_SCRAPE_CONTACT', 'cd@mallard.fish')})"
    },
    timeout=120.0,
    retries=Retry(
        total=5,
        backoff_factor=2,
        backoff_max=120,
        status_forcelist=(408, 429, 500, 502, 503, 504),
        # a 429 that outlasts the retries is returned, so ``refused`` sees it
        raise_on_status=False,
    ),
    hooks={
        "pre_request": [
            lambda _: time.sleep(1.0),
            lambda req: logger.info(f"{req.method} {req.url}"),
        ]
    },
)
"""Callers ``raise_for_status``: a ``response`` hook is typed over ``PreparedRequest`` too."""

RETRY: Final = retry(
    stop=stop_after_attempt(4),
    wait=wait_exponential_jitter(multiplier=5, max=120),
    retry=retry_if_exception_type(
        (
            niquests.exceptions.ChunkedEncodingError,
            niquests.exceptions.ContentDecodingError,
            niquests.exceptions.ConnectionError,
        )
    ),
    reraise=True,
)
"""For a body that broke midway. Not an ``HTTPError``: repeating a 403 or a 429 risks a ban."""


@RETRY
def page(url: str) -> str:
    """One GET of the index page ``url``, decoded: what every ``discover`` and page-read parses."""
    with SESSION.get(url, stream=True).raise_for_status() as resp:
        return b"".join(resp.iter_content(CHUNK_BYTES)).decode()


@RETRY
def head(url: str, *, follow: bool = True) -> tuple[datetime, int | None]:
    """One HEAD of ``url``: the ``Last-Modified`` a ``download`` now would stamp, and the size.

    The size is ``None`` where the server withholds it. ``follow`` is false for a history zip: BLS
    answers a missing one with a 301 to a page that is a 200 with a ``Last-Modified`` of its own.
    """
    resp: niquests.Response = SESSION.head(
        url, headers={"Accept-Encoding": "identity"}, allow_redirects=follow
    ).raise_for_status()
    modified: str | None = resp.headers.get("Last-Modified")
    size: str | None = resp.headers.get("Content-Length")
    if resp.status_code != 200 or modified is None:
        raise ValueError(f"{url}: HEAD answered {resp.status_code}, Last-Modified {modified!r}")
    return parsedate_to_datetime(modified).astimezone(UTC), None if size is None else int(size)


@RETRY
def download(
    name: str,
    url: str,
    run: Run,
    body: Callable[[Iterable[bytes]], Iterable[bytes]] = iter,
    *,
    follow: bool = True,
    level: int = 1,
) -> RawFile:
    """GET ``url`` into its ``RawFile`` of ``run``, its chunks passed through ``body``.

    Streamed, because the largest QCEW member is 2.2 GB. The gzip mtime is the ``Last-Modified``, so
    the same body always gives the same bytes. The file is deleted on any failure, one of ``body``
    included: a zip's CRC is checked only at the member's end.
    """
    with SESSION.get(url, stream=True, allow_redirects=follow).raise_for_status() as resp:
        modified: str | None = resp.headers.get("Last-Modified")
        if resp.status_code != 200 or modified is None:
            raise ValueError(f"{name}: HTTP {resp.status_code}, Last-Modified {modified!r}")
        raw = RawFile(run, name, parsedate_to_datetime(modified).astimezone(UTC))
        try:
            with gzip.GzipFile(raw.path, "wb", level, mtime=int(raw.as_at.timestamp())) as fh:
                fh.writelines(body(resp.iter_content(CHUNK_BYTES)))
        except BaseException:
            raw.path.unlink(missing_ok=True)
            raise
        return raw


def unzipped(name: str, chunks: Iterable[bytes], suffix: str = "") -> Iterator[bytes]:
    """The one member named ``*<suffix>`` (any case) of the zip ``chunks``, in 1 MiB chunks.

    The zip is read into memory whole because ``zipfile`` must seek (324 MB at most, the 2023 QCEW
    quarterly); the member streams out CRC-checked, so a corrupt one raises at its end. No member
    or several is a ``ValueError``, a body that is not a zip a ``zipfile.BadZipFile``; both, like
    the read of ``chunks`` itself, happen at the first ``next``: inside ``download``.
    """
    buf: io.BytesIO = io.BytesIO()
    buf.writelines(chunks)
    with zipfile.ZipFile(buf) as zf:
        members: list[str] = [m for m in zf.namelist() if m.lower().endswith(suffix)]
        if len(members) != 1:
            raise ValueError(
                f"{name}: {len(members)} zip members named *{suffix}, expected 1: {members}"
            )
        with zf.open(members[0]) as body:
            yield from iter(lambda: body.read(CHUNK_BYTES), b"")


def bls_table(name: str) -> str:
    """The lake table of the file ``name``: ``oe.data.1.AllData`` -> ``...oews.data_1_alldata``.

    A QCEW data file drops its year, as a kind's yearly files share one table:
    ``qcew.2024_qtrly_singlefile`` -> ``...qcew.qtrly_singlefile``. A name its dataset's schema
    gate admits is ASCII letters, digits, dots and underscores, so the table needs no quoting.
    """
    code, _, stem = name.partition(".")
    return table(
        "raw", BLS_DATASETS[code], re.sub(r"^[0-9]{4}_", "", stem).lower().replace(".", "_")
    )


def typed(
    raw: RawFile, schema: pl.Schema, *, separator: str, quote_char: str | None = '"'
) -> pl.LazyFrame:
    """The file ``raw`` with every cell stripped and cast to ``schema``, its exact header.

    The cast is strict: a bad token raises when the frame is collected instead of becoming null.
    """
    lf: pl.LazyFrame = pl.scan_csv(
        raw.path,
        separator=separator,
        quote_char=quote_char,
        infer_schema=False,
        with_column_names=lambda cols: [c.strip() for c in cols],  # space-padded too
        empty_string_is_null=False,
        raise_if_empty=True,
    )
    if (got := lf.collect_schema().names()) != schema.names():
        raise ValueError(f"{raw.name}: columns {got} != expected {schema.names()}")
    exprs: list[pl.Expr] = []
    for col, dtype in schema.items():
        e: pl.Expr = pl.col(col).str.strip_chars()
        # the only nulls: a suppressed ``value``, no footnote, no disclosure flag (QCEW's ``N``, not
        # disclosable, and ``-``, no such cell, stay text)
        if col == "value":
            e = pl.when(e != "-").then(e)
        elif col == "footnote_codes" or col.endswith("disclosure_code"):
            e = pl.when(e != "").then(e)
        if dtype == pl.Boolean:
            e = e.replace_strict({"T": True, "F": False}, return_dtype=pl.Boolean)
        exprs.append(e.cast(dtype).alias(col))
    return lf.select(exprs)


def effective_date(name: str, as_at: datetime) -> pl.Expr:
    """``dd_effective_date`` of the BLS file ``name``: per row where the file carries a period.

    The first day of the month BLS schedules the row's first release in, by one fixed lag per
    dataset: nominal, so a slipped release or a revision never moves it. A period row reads the
    frame's typed ``year`` and its period column, mapped strictly to ``k``, the release month
    counted in months after January of ``year``: an unknown period code raises when the frame is
    collected, and a null ``year`` or period gives a null date for the sink's ``not null`` to
    reject.

    - ``oe.data.*``: ``A01`` (May) is April of ``year + 1``.
    - ``ce.data.*``, ``sm.data.*``: the month after; the annual average ``M13`` is January of
      ``year + 1``, with ``M12``.
    - ``oe.oesm<YY>all``: April of 20YY + 1, from the file name (the workbook has no year column).
    - ``qcew.<year>_qtrly_singlefile``: by ``qtr``, August, December, March of ``year + 1``, June of
      ``year + 1``; ``qcew.<year>_annual_singlefile``: June of ``year + 1``.
    - A file with no period (a mapping table, ``*.series``, ``oe.release``, ``qcew.*_titles``): the
      UTC date of ``as_at``, the day BLS posted the file.

    ``ValueError`` for a ``name`` of no known shape: nothing falls through to the as-at date. The
    year-less ``qcew.qtrly_singlefile`` is a table, not a file, and raises.
    """
    column: Literal["period", "qtr"]
    months: Mapping[str, int]
    match name.split("."):
        case ["oe", "data", *_]:
            column, months = "period", {"A01": 15}
        case ["ce" | "sm", "data", *_]:
            column, months = "period", {f"M{n:02}": n for n in range(1, 13)} | {"M13": 12}
        case ["oe", stem] if (m := re.fullmatch(r"oesm([0-9]{2})all", stem)) is not None:
            return pl.lit(date(2001 + int(m[1]), 4, 1), pl.Date)
        case ["qcew", stem] if re.fullmatch(r"[0-9]{4}_qtrly_singlefile", stem) is not None:
            column, months = "qtr", {"1": 7, "2": 11, "3": 14, "4": 17}
        case ["qcew", stem] if re.fullmatch(r"[0-9]{4}_annual_singlefile", stem) is not None:
            column, months = "qtr", {"A": 17}
        case ["oe" | "ce" | "sm", _]:
            return pl.lit(as_at.astimezone(UTC).date(), pl.Date)
        case ["qcew", stem] if stem.endswith("_titles"):
            return pl.lit(as_at.astimezone(UTC).date(), pl.Date)
        case _:
            raise ValueError(f"no effective date rule for a file named {name!r}")
    k: pl.Expr = pl.col(column).replace_strict(months, return_dtype=pl.Int32)
    return pl.date(pl.col("year") + k // 12, k % 12 + 1, 1)


def sink_table(raw: RawFile, frame: pl.LazyFrame, rows: int) -> list[Landed]:
    """Land ``frame``, the ``rows`` typed rows of the BLS file ``raw``, in its ``bls_table``.

    One transaction adds one landing. The file's first creates the table, its lineage columns
    ``not null``. A ``ValueError``, nothing written, for a file without rows, columns or dtypes
    that are not the table's, a run that landed the file already (``duckdata.claim``) or a count
    the lake does not write (``insert``). ``raw.name`` goes into SQL through ``bls_table``, so the
    caller must have checked it against its dataset's schemas first.
    """
    if not rows:
        raise ValueError(f"{raw.name}: a file of no rows")
    stamped: pl.LazyFrame = stamp(
        frame,
        effective_date=effective_date(raw.name, raw.as_at),
        as_at=raw.as_at,
        sourced_at=raw.run.sourced_at,
    )
    want: pl.Schema = stamped.collect_schema()
    target: str = bls_table(raw.name)
    with open_lake("write") as con, transaction(con):
        if target.rpartition(".")[2] not in tables(con, "raw", raw.run.dataset):
            con.register("header", pl.LazyFrame(schema=want).collect_batches(lazy=True))
            con.execute(f"create table {target} as from header")
            for column in LINEAGE:
                con.execute(f"alter table {target} alter column {column} set not null")
        claim(con, target, raw.run.sourced_at)
        if (got := pl.DataFrame(con.table(target).limit(0)).schema) != want:
            raise ValueError(f"{raw.name}: {target} holds {dict(got)}, the file is {dict(want)}")
        return [insert(con, target, stamped, rows)]


class Bls(Files[str]):
    """Files known by name, whose upload one HEAD tells: what gives them the command ``fresh``."""

    @abstractmethod
    def schema(self, name: str) -> pl.Schema:
        """The exact schema of the file ``name`` as ``download`` stores it, else ``ValueError``.

        The one gate a name passes before the network, the disk or the lake.
        """

    @abstractmethod
    def url(self, name: str) -> str:
        """The URL of the file ``name``, which ``schema`` checks first."""

    @override
    def check(self, token: str) -> object:
        return self.schema(token)

    def lacks(self, name: str) -> bool:
        """Whether the lake lacks the upload of ``name`` BLS serves; one HEAD at most."""
        file = {"filename": name} if name.startswith("qcew.") else {}
        held = uploads(bls_table(name), **file)
        return (
            not held or head(self.url(name), follow=not name.startswith("oe.oesm"))[0] not in held
        )

    def get(self, name: str, run: Run) -> RawFile:
        """Download the file ``name``, its body as sent."""
        return download(name, self.url(name), run)

    @final
    @override
    def fetch(self, part: str, run: Run, *, if_changed: bool) -> RawFile | None:
        """Nothing where ``--if-changed`` finds the upload served held."""
        return None if if_changed and not self.lacks(part) else self.get(part, run)

    @final
    @step
    def fresh(self) -> list[str]:
        """List the files that scrape --if-changed would land, one HEAD each; land nothing.

        They are a subset to scrape. Needs the dataset's raw files on this machine (pull raw).
        """
        checked([self], (), Flags(if_changed=True))
        try:
            return [name for name in self.parts(()) if self.lacks(name)]
        except FAILURES as e:  # an HTTPError does not pickle, so no step records it
            raise ScrapeError(f"dd-scrape: {self}: {told(e)}") from e

    @override
    def app(self) -> App:
        app = super().app()
        app.command(self.fresh)
        return app


@frozen(kw_only=True, eq=False)
class TimeSeries(Bls):
    """A ``time.series`` database: the files of its one directory."""

    prefix: Literal["oe", "ce", "sm"]
    schemas: Mapping[str, pl.Schema]
    """The fixed tables (mappings and series file), not the data files; in the order to scrape."""
    all_data: tuple[str, ...]
    """The data files whose union is every other one: all that a scrape without a subset takes."""
    docs: frozenset[str]
    """Prose files: listed, never sunk."""

    @property
    def defaults(self) -> tuple[str, ...]:
        """Every fixed table, then ``all_data``: what a scrape without a subset takes; offline."""
        return (*self.schemas, *self.all_data)

    def is_data(self, name: str) -> bool:
        """True for ``<prefix>.data.<stem>``, the stem ASCII letters, digits and dots.

        Also the guard on a name typed at the CLI, which becomes the last segment of a URL and of a
        cache path: a ``/``, a space or a non-ASCII digit is refused before any request or write.
        """
        stem: str = name.removeprefix(f"{self.prefix}.data.")
        return stem != name and stem.isascii() and stem.replace(".", "").isalnum()

    @override
    def schema(self, name: str) -> pl.Schema:
        if name in self.schemas:
            return self.schemas[name]
        if self.is_data(name):
            return DATA_SCHEMA
        raise ValueError(
            f"not a {self.prefix} file (one of {', '.join(self.schemas)} or "
            f"{self.prefix}.data.<letters, digits, dots>): {name!r}"
        )

    @override
    def url(self, name: str) -> str:
        self.schema(name)
        return f"https://download.bls.gov/pub/time.series/{self.prefix}/{name}"

    @override
    def published(self) -> list[Listed]:
        """Every file of the database's directory as table, data, doc or unknown; one GET."""
        return [
            Listed(
                m[4],
                int(m[3]),
                # the listing prints UTC-5 all year, no DST
                datetime.strptime(f"{m[1]} {m[2]} -0500", "%m/%d/%Y %I:%M %p %z").astimezone(UTC),
                "table"
                if m[4] in self.schemas
                else "data"
                if self.is_data(m[4])
                else "doc"
                if m[4] in self.docs
                else "unknown",
            )
            # a ``<dir>`` row (``sm/arcsm/``) has no byte count, so it never matches
            for m in re.finditer(
                r"(\d{1,2}/\d{1,2}/\d{4})\s+(\d{1,2}:\d{2} [AP]M)\s+(\d+)\s+"
                r'<A HREF="[^"]+">([^<]+)</A>',
                # without its trailing slash the server redirects
                page(f"https://download.bls.gov/pub/time.series/{self.prefix}/"),
                re.IGNORECASE,
            )
        ]

    @override
    def parts(self, subset: tuple[str, ...]) -> dict[str, str]:
        """The files named, or ``defaults``; offline."""
        return {name: name for name in subset or self.defaults}

    @override
    def sink(self, raw: RawFile) -> list[Landed]:
        # oe.occupation is the one RFC-4180 quoted file: elsewhere a quote is data
        quote_char: str | None = '"' if raw.name == "oe.occupation" else None
        lf: pl.LazyFrame = typed(raw, self.schema(raw.name), separator="\t", quote_char=quote_char)
        if not isinstance(rows := lf.select(pl.len()).collect().item(), int):
            raise TypeError(f"{raw.name}: counting the file's rows gave {rows!r}")
        return sink_table(raw, lf, rows)
