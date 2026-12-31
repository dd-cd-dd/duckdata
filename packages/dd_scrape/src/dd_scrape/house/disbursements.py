"""The Statement of Disbursements of the House into ``lake.raw.house.disbursements``.

The House publishes a report for each calendar quarter on two pages, the current quarter's and an
archive: a PDF of the whole book from 2009 Q3, and from 2016 Q1 two CSVs, its entries (``detail``)
and its totals (``summary``). A run lists the files of both pages, and the few it knows that they
leave out (``files``), reads every CSV of that list, and then its PDFs (``documents``), all under
one ``dd_sourced_at``. A file is read only as the version listed: one replaced meanwhile ends the
run.

A quarter is the unit of both CSV tables, not a file's name: a revised file has another name, and
stands in for the one before it. See ``docs/sourcing/house/SOD_statement_of_disbursements.md``.
"""

import csv
import gzip
import html
import importlib.metadata
import io
import re
import time
from collections import Counter
from collections.abc import Iterator, Mapping
from datetime import UTC, date, datetime, timedelta
from email.utils import format_datetime, parsedate_to_datetime
from pathlib import Path
from threading import Lock
from typing import Final, Literal, NamedTuple, get_args
from urllib.parse import unquote, urljoin

import niquests
import polars as pl
from loguru import logger
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential_jitter
from urllib3 import Retry

from dd_flock.staging import transaction
from dd_scrape._documents import Document, held_documents, land_documents
from dd_scrape._lineage import stamp
from dd_scrape._run import RUN_STAMP, Dataset, Landed, Mode, Run, Task, insert, landed
from duckdata import AS_AT_DATE, LINEAGE, SOURCED_AT, claim, current, open_lake
from duckdata.registry import table

type Page = Literal["current", "archive", "unlinked"]
type Csv = Literal["detail", "summary"]
type Pdf = Literal["single_volume", "volume_1", "volume_2", "volume_3"]

HOST: Final = "https://www.house.gov"
CURRENT: Final = f"{HOST}/the-house-explained/open-government/statement-of-disbursements"
PAGES: Final[Mapping[Page, str]] = {"current": CURRENT, "archive": f"{CURRENT}/archive"}
"""In the order that lists the quarters newest first."""
FIRST_BOOK: Final = "2009Q3"
FIRST_CSV: Final = "2016Q1"
UNLINKED: Final[Mapping[tuple[str, Pdf], str]] = {
    ("2017Q4", "volume_1"): f"{HOST}/sites/default/files/uploads/documents/SODs/2017q4_vol1.pdf",
}
"""Books the House serves but links from neither page, and that hold what no linked one does: the
2017 Q4 accountability statement, in whose place that quarter's whole book reprints 2017 Q3's."""
FILES: Final = table("raw", "house.disbursements", "files")
DOCUMENTS: Final = table("raw", "house.disbursements", "documents")

ADDED: Final = (
    "fiscal_year_or_legislative_year",
    "organization_code",
    "program_code",
    "budget_object_class",
    "vendor_id",
    "budget_object_code",
)
"""The columns of the detail file from 2022 Q4 on, null before."""
COLUMNS: Final[Mapping[Csv, tuple[str, ...]]] = {
    "detail": (
        "organization",
        "fiscal_year_or_legislative_year",
        "organization_code",
        "program",
        "program_code",
        "sort_subtotal_description",
        "budget_object_class",
        "sort_sequence",
        "transaction_date",
        "data_source",
        "document",
        "vendor_name",
        "vendor_id",
        "perform_start_dt",
        "perform_end_dt",
        "description",
        "budget_object_code",
        "amount",
    ),
    "summary": ("organization", "program", "description", "ytd_amount", "qtd_amount"),
}
"""The headers in snake case, in the files' order."""
LAYOUTS: Final[Mapping[tuple[str, ...], Csv]] = {
    COLUMNS["summary"]: "summary",
    COLUMNS["detail"]: "detail",
    (*COLUMNS["detail"], "unnamed"): "detail",
    (old := tuple(c for c in COLUMNS["detail"] if c not in ADDED)): "detail",
    (*old, "unnamed"): "detail",
}
"""Every header known. ``unnamed`` is a last column without one: see the table's comment."""
MONTHS: Final = ("jan|feb|mar", "apr|may|jun", "jul|aug|sep", "oct|nov|dec")
"""Of each quarter, as the CSVs' names and their dates spell them."""

_LINK: Final = re.compile(
    r'<a\s[^>]*href="([^"]+)"[^>]*>(.*?)</a>(.*?)(?=<a[\s>]|<p>|<h2|</div>)', re.DOTALL
)
_TURN: Final = Lock()


def _paced(request: niquests.PreparedRequest | niquests.Response) -> None:
    with _TURN:
        time.sleep(1)
    logger.info(f"asking for {request.url}")


SESSION: Final = niquests.Session(
    headers={"User-Agent": f"dd-scrape/{importlib.metadata.version('dd-scrape')}"},
    timeout=120.0,
    retries=Retry(
        total=5,
        backoff_factor=2,
        backoff_max=120,
        status_forcelist=(408, 429, 500, 502, 503, 504),
        raise_on_status=False,  # a 429 that outlasts the retries is returned, so refused sees it
    ),
    hooks={"pre_request": [_paced]},
)


class File(NamedTuple):
    """A link and the file it leads to: a row of ``files``. One of ``UNLINKED`` has no text."""

    page: Page
    quarter: str
    kind: Csv | Pdf
    title: str
    note: str
    url: str
    media_type: str
    bytes: int
    last_modified: datetime

    @property
    def document_id(self) -> str:
        """Of a book in ``documents``."""
        return f"{self.quarter}/{self.kind}"

    @property
    def available(self) -> date:
        """``dd_effective_date``: 60 days after the quarter ends, by when the House publishes."""
        year, quarter = int(self.quarter[:4]), int(self.quarter[5])
        return date(year + quarter // 4, quarter % 4 * 3 + 1, 1) + timedelta(days=59)


@retry(
    stop=stop_after_attempt(4),
    wait=wait_exponential_jitter(multiplier=5, max=120),
    retry=retry_if_exception_type(
        (niquests.exceptions.ChunkedEncodingError, niquests.exceptions.ConnectionError)
    ),
    reraise=True,
)
def _ask(method: Literal["GET", "HEAD"], url: str) -> niquests.Response:
    """The response with its body read; anything but a 200, a redirect included, raises."""
    resp: niquests.Response = SESSION.request(method, url, allow_redirects=False)
    if resp.raise_for_status().status_code != 200:
        raise ValueError(f"{url}: HTTP {resp.status_code}")
    return resp


def _version(url: str, etag: str, last_modified: str) -> tuple[int, datetime]:
    """The size of the file unpacked and when it last changed, both as its ``ETag`` states them.

    The server's ``ETag`` is the two in hexadecimal, the time in microseconds. ``Last-Modified``
    wavers: a monitoring agent marks some responses (``:dtagent...``) and takes a second off it. An
    ``ETag`` of another make, or that says otherwise than ``Last-Modified``, is a ``ValueError``.
    """
    stated: datetime = parsedate_to_datetime(last_modified).astimezone(UTC)
    if made := re.fullmatch(r'(?:W/)?"([0-9a-f]+)-([0-9a-f]+)(?:-gzip)?(?::\w+)?"', etag):
        changed: datetime = datetime.fromtimestamp(int(made[2], 16) // 10**6, UTC)
        if changed - stated in (timedelta(0), timedelta(seconds=1)):
            return int(made[1], 16), changed
    raise ValueError(f"{url}: ETag {etag} and Last-Modified {last_modified} do not date it")


def _hold(into: Path, name: str, as_at: datetime, body: bytes) -> tuple[bytes, datetime]:
    """Keep ``body`` as a gzip in the run's directory, there whole or not at all."""
    dest: Path = into / f"{name}_{as_at:{RUN_STAMP}}.gz"
    part: Path = dest.with_suffix(".part")
    part.write_bytes(gzip.compress(body, 1, mtime=int(as_at.timestamp())))
    part.replace(dest)
    return body, as_at


def _held(into: Path, name: str) -> tuple[bytes, datetime] | None:
    """What ``_hold`` kept under that name before this run was stopped."""
    for path in into.glob(f"{name}_*.gz"):
        stamped: str = path.name.removesuffix(".gz").rpartition("_")[2]
        as_at: datetime = datetime.strptime(stamped, RUN_STAMP).replace(tzinfo=UTC)
        return gzip.decompress(path.read_bytes()), as_at
    return None


def links(page: Page, body: str) -> Iterator[tuple[str, Csv | Pdf, str, str, str]]:
    """The quarter, kind, title, note and address of every file that ``page`` links, in its order.

    Only a book's name gives its quarter alike throughout: a CSV is of the book above it, and the
    months, and the year if any, in its own name must agree. A link to a file that is neither is a
    ``ValueError``, so that nothing new on the page goes unread.
    """

    def text(markup: str) -> str:
        """A line per list item, without its tags."""
        lines: str = re.sub(r"</?(?:li|ul|ol|br)\b[^>]*>", "\n", markup)
        plain: list[str] = html.unescape(re.sub(r"<[^>]+>", "", lines)).splitlines()
        return "\n".join(" ".join(line.split()) for line in plain if line.strip())

    quarter: str = ""
    for href, title, note in _LINK.findall(body):
        if "/files/" not in href and not re.search(r"\.(?:pdf|csv|xlsx?|zip|txt)$", href.lower()):
            continue
        name: str = unquote(html.unescape(href)).rpartition("/")[2].lower()
        months: str = MONTHS[int(quarter[5]) - 1] if quarter else ""
        kind: Csv | Pdf
        if book := re.fullmatch(
            r"(\d{4})(q[1-4])[_-](?:singlevolume|vol([1-3]))(?:_signed)?\.pdf", name
        ):
            quarter = f"{book[1]}{book[2].upper()}"
            match book[3]:
                case "1":
                    kind = "volume_1"
                case "2":
                    kind = "volume_2"
                case "3":
                    kind = "volume_3"
                case _:
                    kind = "single_volume"
        elif (
            quarter
            and (sheet := re.match(rf"(?:{months}).*(detail|summ).*csv$", name))
            and {quarter[:4]}.issuperset(re.findall(r"20\d\d", name))
        ):
            kind = "detail" if sheet[1] == "detail" else "summary"
        else:
            raise ValueError(f"the {page} page links {href} under {quarter or 'no quarter'}")
        yield quarter, kind, text(title), text(note), urljoin(HOST, html.unescape(href))


def _listing(into: Path) -> tuple[list[File], dict[Page, datetime]]:
    """Every file both pages link, then ``UNLINKED``, by size and date, and when a page was made.

    Asked for once in a run, and kept: the pages as sent, then the headers of every file. A
    ``ValueError`` unless every quarter from the first to the latest has one book, and one of each
    CSV once there are any: the pages are two requests, and a quarter could move between them.
    """
    made: dict[Page, datetime] = {}
    linked: list[tuple[Page, tuple[str, Csv | Pdf, str, str, str]]] = []
    for page, url in PAGES.items():
        if (held := _held(into, page)) is None:
            resp: niquests.Response = _ask("GET", url)
            stated: str = resp.headers.get("Last-Modified") or resp.headers["Date"]
            as_at: datetime = parsedate_to_datetime(stated).astimezone(UTC)
            held = _hold(into, page, as_at, resp.content or b"")
        made[page] = held[1]
        linked += [(page, link) for link in links(page, held[0].decode())]
    addresses: set[str] = {link[4] for _, link in linked}
    linked += [
        ("unlinked", (quarter, kind, "", "", url))
        for (quarter, kind), url in UNLINKED.items()
        if url not in addresses
    ]
    count: Counter[tuple[str, Csv | Pdf]] = Counter((q, kind) for _, (q, kind, *_) in linked)
    latest: str = max((quarter for quarter, _ in count), default=FIRST_BOOK)
    every: list[str] = [
        f"{year}Q{quarter}"
        for year in range(int(FIRST_BOOK[:4]), int(latest[:4]) + 1)
        for quarter in range(1, 5)
        if FIRST_BOOK <= f"{year}Q{quarter}" <= latest
    ]
    expected: set[tuple[str, Csv | Pdf]] = {
        *((quarter, "single_volume") for quarter in every),
        *((q, kind) for q in every if q >= FIRST_CSV for kind in get_args(Csv.__value__)),
    }
    odd = [key for key in expected | set(count) if count[key] != 1]
    if odd:
        raise ValueError(f"the pages do not link one of each file a quarter: {sorted(odd)}")
    headers = pl.Schema(dict.fromkeys(("url", "type", "etag", "modified"), pl.String()))
    if (kept := _held(into, "headers")) is None:
        now: datetime = datetime.now(UTC)
        heads = [(link[4], _ask("HEAD", link[4]).headers) for _, link in linked]
        rows = [(u, h["Content-Type"], h["ETag"], h["Last-Modified"]) for u, h in heads]
        sent: str = pl.DataFrame(rows, headers, orient="row").write_ndjson()
        kept = _hold(into, "headers", now, sent.encode())
    files: list[File] = []
    for (page, (quarter, kind, title, note, url)), (asked, media, etag, modified) in zip(
        linked,
        pl.read_ndjson(kept[0], schema=headers).iter_rows(),
        strict=True,
    ):
        media_type: str = media.partition(";")[0]
        if asked != url or media_type != ("text/csv" if kind in COLUMNS else "application/pdf"):
            raise ValueError(f"{url}, a {kind}: {asked} is of type {media}")
        files.append(
            File(page, quarter, kind, title, note, url, media_type, *_version(url, etag, modified))
        )
    return files, made


def read(kind: Csv, file: File, body: bytes) -> pl.DataFrame:
    """The rows of a CSV as sent: ``quarter``, ``row_no``, its cells untrimmed, ``url``.

    The few files that are not UTF-8 are Windows-1252. Two files quote nothing, the others what
    holds a quote, which the reader takes alike. A header not in ``LAYOUTS``, a row of another
    width or a file without rows is a ``ValueError``.
    """
    try:
        text: str = body.decode()
    except UnicodeDecodeError:
        text = body.decode("cp1252")
    lines: Iterator[list[str]] = csv.reader(io.StringIO(text, newline=""), strict=True)
    header: list[str] = next(lines, [])
    columns: tuple[str, ...] = tuple(
        c.strip().lower().replace(" ", "_") or "unnamed" for c in header
    )
    if LAYOUTS.get(columns) != kind:
        raise ValueError(f"{file.url}: no {kind} file has the columns {header}")
    rows: list[list[str]] = [*lines]
    if widths := {len(row) for row in rows} ^ {len(columns)}:
        raise ValueError(f"{file.url}: {len(rows)} rows, of {sorted(widths)} cells")
    whole: tuple[str, ...] = COLUMNS[kind] + ("unnamed",) * (kind == "detail")
    return (
        pl.DataFrame(rows, dict.fromkeys(columns, pl.String()), orient="row")
        .with_columns(pl.lit(None, pl.String()).alias(c) for c in whole if c not in columns)
        .select(
            pl.lit(file.quarter).alias("quarter"),
            pl.int_range(1, pl.len() + 1, dtype=pl.Int32()).alias("row_no"),
            *whole,
            pl.lit(file.url).alias("url"),
        )
    )


def reconcile(quarter: str, detail: pl.DataFrame, summary: pl.DataFrame) -> None:
    """A ``ValueError`` unless the two files of ``quarter`` are its own and agree.

    Its own: nine in ten of the entries' dates are in the quarter. Agreeing, for 95 offices in 100:
    an office's entries make its grand total, and its subtotals, stated once by object class and
    once by program, twice that; in the summary, its lines make both the totals of its programs and
    its own; and both files have the same total. The offices that do not are logged, being the
    House's own sums: up to 5 of some 540 in a quarter differ between the files.
    """
    money = pl.Decimal(18, 2)
    entry: pl.Expr = pl.col("sort_sequence") == "DETAIL"
    grand: pl.Expr = pl.col("sort_sequence") == "GRAND TOTAL FOR ORGANIZATION"
    subtotal: pl.Expr = pl.col("sort_sequence") == "SUBTOTAL"
    split: pl.Expr = pl.col("unnamed").str.strip_chars() != ""  # the row a comma split in two
    amount: pl.Expr = (
        pl.when(split)
        .then("unnamed")
        .otherwise("amount")
        .str.strip_chars()
        .cast(money, strict=False)
    )
    dated: str = rf"(?i)-(?:{MONTHS[int(quarter[5]) - 1]})-(?:20)?{quarter[2:4]}$"
    dates: pl.Expr = pl.col("transaction_date").str.strip_chars().filter(entry)
    if strays := detail.filter(~(entry | grand | subtotal))["sort_sequence"].unique().to_list():
        raise ValueError(f"{quarter}: the detail file has rows of {strays}")
    share: object = detail.select(dates.filter(dates != "").str.contains(dated).mean()).item()
    if not isinstance(share, float) or share < 0.9:
        raise ValueError(f"{quarter}: of the detail file's dates, {share} are in the quarter")
    offices: pl.DataFrame = detail.group_by("organization").agg(
        amount.filter(entry).sum().alias("entries"),
        amount.filter(grand).sum().alias("total"),
        amount.filter(subtotal).sum().alias("subtotals"),
    )
    line: pl.Expr = ~pl.col("description").str.contains("TOTALS:", literal=True)
    office: pl.Expr = pl.col("description").str.starts_with("OFFICE TOTALS:")
    spent: pl.Expr = pl.col("qtd_amount").str.strip_chars().cast(money, strict=False)
    summed: pl.DataFrame = summary.group_by("organization").agg(
        spent.filter(line).sum().alias("lines"),
        spent.filter(office).sum().alias("total"),
        spent.filter(~line & ~office).sum().alias("programs"),
    )
    total: pl.Expr = pl.col("total")
    both: pl.DataFrame = offices.join(summed, on="organization")
    if both.is_empty():
        raise ValueError(f"{quarter}: the detail and summary files share no office")
    for what, compared, unlike in (
        (
            "do not add up in the detail file",
            offices,
            (pl.col("entries") != total) | (pl.col("subtotals") != total + total),
        ),
        (
            "do not add up in the summary file",
            summed,
            (pl.col("lines") != total) | (pl.col("programs") != total),
        ),
        ("differ between the files", both, total != pl.col("total_right")),
    ):
        names: list[str] = compared.filter(unlike)["organization"].sort().to_list()
        if len(names) * 20 > compared.height:
            raise ValueError(f"{quarter}: {len(names)} of {compared.height} offices {what}")
        if names:
            logger.warning(f"{quarter}: {len(names)} offices {what}: {names}")


def _pending(run: Run, mode: Mode, files: list[File]) -> list[File]:
    """Those of ``files`` that the lake lacks as listed.

    It has a CSV of the same address and date, and a book of the same date, among the current
    landings for ``if-changed``; for ``from-scratch``, a CSV among this run's own, if it was
    stopped, and no book: ``land_documents`` tells what is the same.
    """
    have: set[tuple[object, ...]] = set()
    with open_lake() as con:
        for kind in COLUMNS:
            name: str = table("raw", "house.disbursements", kind)
            of: str = (
                current(name)
                if mode == "if-changed"
                else f"{name} where {SOURCED_AT} = '{run.sourced_at.isoformat()}'"
            )
            found = pl.DataFrame(con.sql(f"select distinct quarter, url, {AS_AT_DATE} from {of}"))  # noqa: S608
            have |= {(kind, *row) for row in found.iter_rows()}
    books = held_documents("house.disbursements") if mode == "if-changed" else {}
    return [
        f
        for f in files
        if (
            (f.kind, f.quarter, f.url, f.last_modified) not in have
            if f.kind in COLUMNS
            else (held := books.get(f.document_id)) is None or held.as_at != f.last_modified
        )
    ]


def _land_csvs(run: Run, files: list[File], pending: list[File]) -> list[Landed]:
    """Land the ``pending`` CSVs, a quarter's in one transaction, checked against each other."""
    into: Path = run.dir("house.disbursements")
    rows: Counter[str] = Counter()
    for quarter in dict.fromkeys(f.quarter for f in pending if f.kind in COLUMNS):
        frames: dict[Csv, pl.DataFrame] = {}
        new: list[tuple[str, File, pl.DataFrame]] = []
        for kind in COLUMNS:
            [file] = (f for f in files if (f.quarter, f.kind) == (quarter, kind))
            if (held := _held(into, f"{quarter}_{kind}")) is None:
                body: bytes = _ask("GET", file.url).content or b""
                if len(body) != file.bytes:
                    raise ValueError(f"{file.url}: {len(body):,} B of {file.bytes:,}")
                held = _hold(into, f"{quarter}_{kind}", file.last_modified, body)
            frames[kind] = read(kind, file, held[0])
            if file in pending:
                new.append((table("raw", "house.disbursements", kind), file, frames[kind]))
        reconcile(quarter, frames["detail"], frames["summary"])
        with open_lake("write") as con:
            con.execute("set threads = 2")
            con.execute("set partitioned_write_flush_threshold = 65536")
            with transaction(con):
                for name, file, frame in new:
                    claim(con, name, run.sourced_at, quarter=quarter)
                    landing: pl.LazyFrame = stamp(
                        frame.lazy(),
                        effective_date=pl.lit(file.available),
                        as_at=file.last_modified,
                        sourced_at=run.sourced_at,
                    )
                    rows[name] += insert(con, name, landing, frame.height).rows
        counts: str = ", ".join(f"{frame.height:,} {file.kind}" for _, file, frame in new)
        logger.info(f"{quarter}: {counts} rows")
    return [Landed(name, count) for name, count in rows.items()]


def _scrape(run: Run, mode: Mode) -> list[Landed]:
    """Land the listing, then the CSVs, then the PDFs, each as the version listed.

    The listing lands if it changed or if any file is pending, as after a run that stopped: what
    lands has a listing of its own ``dd_sourced_at``.
    """
    files, made = _listing(run.dir("house.disbursements"))
    listed: dict[str, File] = {f.url: f for f in files}

    def as_listed(resp: niquests.PreparedRequest | niquests.Response) -> None:
        """Refuse another version than the one listed before its body is read, let alone landed."""
        if not isinstance(resp, niquests.Response) or resp.request is None:
            return
        if resp.request.method != "GET" or resp.status_code != 200:
            return
        if file := listed.get(resp.url or ""):
            got = _version(file.url, resp.headers["ETag"], resp.headers["Last-Modified"])
            if got != (file.bytes, file.last_modified):
                raise ValueError(
                    f"{file.url}: {got[0]:,} B of {got[1]}, where {file.bytes:,} B of "
                    f"{file.last_modified} were listed: it changed meanwhile, start a new run"
                )
            # what land_documents dates a book by, a second early in some responses
            resp.headers["Last-Modified"] = format_datetime(got[1], usegmt=True)

    SESSION.hooks["response"] = [as_listed]  # not added to those of an earlier run
    pending: list[File] = _pending(run, mode, files)
    rows: pl.DataFrame = pl.DataFrame(files, orient="row").select(
        pl.int_range(1, pl.len() + 1, dtype=pl.Int32()).alias("row_no"),
        pl.all().exclude("last_modified"),
        pl.col("last_modified").cast(pl.Datetime("us", "UTC")),
    )
    same: bool = False
    if not pending:
        with open_lake() as con:
            last = pl.DataFrame(
                con.sql(f"select * exclude ({', '.join(LINEAGE)}) from {current(FILES)}")  # noqa: S608
            )
        same = last.sort("row_no").equals(rows)
    done: list[Landed] = []
    if not same and not landed(FILES, run):
        landing: pl.LazyFrame = stamp(
            rows.lazy().with_columns(
                pl.Series("available", [f.available for f in files], pl.Date()),
                pl.Series(
                    "made",
                    [made.get(f.page, f.last_modified) for f in files],
                    pl.Datetime("us", "UTC"),
                ),
            ),
            effective_date=pl.col("available"),
            as_at=pl.col("made"),
            sourced_at=run.sourced_at,
        ).drop("available", "made")
        with open_lake("write") as con, transaction(con):
            claim(con, FILES, run.sourced_at)
            done.append(insert(con, FILES, landing, rows.height))
    done += _land_csvs(run, files, pending)
    done += land_documents(
        run,
        "house.disbursements",
        (Document(f.document_id, f.url, f.available) for f in pending if f.kind not in COLUMNS),
        SESSION,
    )
    with open_lake() as con:
        sizes: dict[object, object] = dict(
            con.execute(
                f"select document_id, bytes from {current(DOCUMENTS)} and part_no = 1"  # noqa: S608
            ).fetchall()
        )
    if unlike := [
        f.url for f in files if f.kind not in COLUMNS and sizes.get(f.document_id) != f.bytes
    ]:
        raise ValueError(f"the lake lacks {unlike} as listed")
    return done


def _tasks(_: tuple[str, ...]) -> list[Task]:
    return [Task("", _scrape)]


DATASET: Final = Dataset(
    "the Statement of Disbursements of the House: its quarterly CSVs from 2016 and PDFs from 2009 "
    "(about 320 requests, 1.6 GB unpacked, 8 min; 160 requests and 3 min where nothing changed)",
    _tasks,
    clean=False,
    resumes=True,
    stops=True,
)
