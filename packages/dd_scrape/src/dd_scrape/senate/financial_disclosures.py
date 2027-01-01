"""The Senate's financial disclosure reports (eFD) into ``lake.raw.senate.financial_disclosures``.

A run lists every report the search gives, once whole and once by each value of each filter its
form offers, then whole again: a list that moved meanwhile is read afresh. ``searches`` and
``reports`` land together, then the page of each report the lake lacks (``report_pages``, or
``reports_not_opened``), then the files those pages show (``documents``): the images of a report
filed on paper, the attachments of one filed online. A page or a file held is not asked for again.

The site opens to a session that has ticked its use agreement, and only from a US network.
"""

import gzip
import html
import importlib.metadata
import json
import os
import re
import time
from collections.abc import Callable, Iterator
from datetime import UTC, date, datetime
from email.utils import parsedate_to_datetime
from functools import partial
from itertools import batched
from pathlib import Path
from threading import Lock
from typing import Final, Literal, NamedTuple, get_args
from urllib.parse import quote

import niquests
import polars as pl
from loguru import logger
from tenacity import (
    retry,
    retry_if_exception,
    stop_after_attempt,
    wait_exception,
    wait_exponential_jitter,
)

from dd_flock import lakes
from dd_flock.staging import transaction
from dd_scrape import _proxy
from dd_scrape._documents import Document, held_documents, land_documents
from dd_scrape._lineage import LINEAGE_SCHEMA, stamp
from dd_scrape._run import RUN_STAMP, Dataset, Landed, Mode, Run, Subset, Task, insert, landed
from duckdata import AS_AT_DATE, LINEAGE, claim, current, open_lake
from duckdata.registry import KnownDatasetName, table

NAME: Final[KnownDatasetName] = "senate.financial_disclosures"
SEARCHES: Final = table("raw", NAME, "searches")
REPORTS: Final = table("raw", NAME, "reports")
PAGES: Final = table("raw", NAME, "report_pages")
NOT_OPENED: Final = table("raw", NAME, "reports_not_opened")

HOST: Final = "https://efdsearch.senate.gov"
HOME: Final = f"{HOST}/search/home/"
"""The use agreement: where every address leads while a session has not ticked it."""
SEARCH: Final = f"{HOST}/search/"
"""Where the address of a report that the site lists but does not open leads."""
IMAGES: Final = "https://efd-media-public.senate.gov/media/"
ATTACHMENTS: Final = "https://electronic-financial-disclosure.s3.amazonaws.com/"
UNLAWFUL: Final = (
    "It shall be unlawful for any person to obtain or use a report: for any unlawful purpose; "
    "for any commercial purpose, other than by news and communications media for dissemination "
    "to the general public; for determining or establishing the credit rating of any individual; "
    "or for use, directly or indirectly, in the solicitation of money for any political, "
    "charitable, or other purpose."
)
AGREED: Final = (
    UNLAWFUL,
    "I understand the prohibitions on obtaining and use of financial disclosure reports.",
)
"""The words the project's owner agreed to (commit 3d93a4f): other words are not agreed to."""
FIELDS: Final = frozenset(
    {
        "first_name",
        "last_name",
        "filer_type",
        "senator_state",
        "candidate_state",
        "report_type",
        "submitted_start_date",
        "submitted_end_date",
        "csrfmiddlewaretoken",
    }
)
"""The search form's: a field besides these may be a filter that ``reports`` lacks."""
PAGE_ROWS: Final = 100
"""The most rows the list gives at once, whatever is asked."""
ORDERS: Final = ((4, 1, 0, 3, 2), (1, 0, 3, 4, 2), (3, 4, 0, 1, 2))
"""The columns a pass through a search is sorted by. Reports the sort leaves tied have no fixed
order, so that a page may repeat some and drop as many: every column at once tied none on
2026-12-31, and a further pass is made only where reports are missing."""
ROUNDS: Final = 3
BATCH_PAGES: Final = 500
"""Report pages to a transaction: some ten minutes of asking."""

type Facet = Literal["filer_type", "report_type", "state"]
FACETS: Final[tuple[Facet, ...]] = get_args(Facet.__value__)
LINK: Final = (
    r'^<a href="(?P<path>/search/view/(?:annual|ptr|paper|extension-notice/(?:regular|generic))/'
    r"(?P<report_id>[0-9A-Fa-f]{8}(?:-[0-9A-Fa-f]{4}){3}-[0-9A-Fa-f]{12})/)"
    r'" target="_blank">(?P<title>.+)</a>$'
)
SENT: Final = ("first_name", "last_name", "office", "link", "date_filed")
"""The columns of the list, in its order."""


class Search(NamedTuple):
    """One search: of one value of one filter, or ``all``."""

    facet: Facet | Literal["all"]
    code: str
    label: str


class MovedError(ValueError):
    """The list changed while it was read."""


class LapsedError(OSError):
    """The site sent us to its agreement: the session has ended."""


class CutError(OSError):
    """A page that does not end."""


def _paced(seconds: float) -> Callable[[niquests.PreparedRequest | niquests.Response], None]:
    """A hook that starts requests ``seconds`` apart, however many threads share it."""
    turn = Lock()
    last: list[float] = [-seconds]

    def wait(_: niquests.PreparedRequest | niquests.Response) -> None:
        with turn:
            time.sleep(max(0.0, last[0] + seconds - time.monotonic()))
            last[0] = time.monotonic()

    return wait


SIGNED: Final[dict[str, str]] = {}
"""The signed address of an attachment by its file name, as last read off its report's page: it
works for an hour, so the lake has the address without the signature."""


def _sign(request: niquests.PreparedRequest | niquests.Response) -> None:
    if isinstance(request, niquests.PreparedRequest) and (request.url or "").startswith(
        ATTACHMENTS
    ):
        request.url = SIGNED.get((request.url or "").rpartition("/")[2], request.url)


SITE: Final = niquests.Session(
    headers={"User-Agent": f"dd-scrape/{importlib.metadata.version('dd-scrape')}"},
    timeout=60,
    hooks={"pre_request": [_paced(2.0)]},
)
"""The site's gateway (Akamai) answers some requests with a 403, for some seconds on end: 12 of some
390 requests a second apart, 13 of some 780 two seconds apart (2026-12-31)."""
_proxy.mount(SITE, "efdsearch.senate.gov")
FILES: Final = niquests.Session(
    headers={"User-Agent": f"dd-scrape/{importlib.metadata.version('dd-scrape')}"},
    timeout=60,
    hooks={"pre_request": [_paced(0.55), _sign]},
)
"""The hosts of images and attachments, which answer anyone who has the address."""


def _served(resp: niquests.Response) -> datetime:
    return parsedate_to_datetime(resp.headers["Date"]).astimezone(UTC)


def _agree() -> None:
    """Tick the use agreement for ``SITE``'s session: a ``PermissionError`` if its words changed."""
    SITE.cookies.clear()
    page: str = SITE.get(HOME).raise_for_status().text or ""
    words: str = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", page)).split())
    if missing := [clause for clause in AGREED if clause not in words]:
        raise PermissionError(f"{HOME} no longer says {missing[0]!r}: read it, agree to it anew")
    if not (token := re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', page)):
        raise ValueError(f"{HOME}: no agreement form")
    resp: niquests.Response = SITE.post(
        HOME,
        data={"prohibition_agreement": "1", "csrfmiddlewaretoken": token[1]},
        headers={"Referer": HOME, "Origin": HOST},
    ).raise_for_status()
    if resp.url != SEARCH:
        raise LapsedError(f"the agreement led to {resp.url}")


def _again(e: BaseException) -> bool:
    """Worth asking for again, after a pause: a 403 too, as the gateway's pass."""
    if isinstance(e, niquests.exceptions.HTTPError):
        status: int = (e.response.status_code or 0) if e.response is not None else 0
        return status in (403, 408, 429) or status >= 500
    return isinstance(
        e,
        (
            LapsedError,
            CutError,
            niquests.exceptions.ChunkedEncodingError,
            niquests.exceptions.ConnectionError,
            niquests.exceptions.Timeout,
        ),
    )


def _after(e: BaseException) -> float:
    """The seconds a ``Retry-After`` asks for, 0 where there is none."""
    if isinstance(e, niquests.exceptions.HTTPError) and e.response is not None:
        after: str = e.response.headers.get("Retry-After") or ""
        return float(after) if after.isdigit() else 0.0
    return 0.0


@retry(
    stop=stop_after_attempt(5),
    wait=wait_exponential_jitter(multiplier=20, max=300) + wait_exception(_after),
    retry=retry_if_exception(_again),
    before_sleep=lambda state: logger.warning(
        f"{state.outcome and state.outcome.exception()!r}; again in {state.upcoming_sleep:.0f} s"
    ),
    reraise=True,
)
def ask(url: str, form: dict[str, str] | None = None) -> niquests.Response:
    """GET ``url`` of the site, or POST ``form`` to it, by a session that has agreed.

    A 200, or a 404 or 410; any other status raises once it has outlasted the attempts, a 403 of
    which ends the run (``dd_scrape._run.refused``).
    """
    if not SITE.cookies.get("sessionid"):
        _agree()
    resp: niquests.Response = (
        SITE.get(url)
        if form is None
        else SITE.post(
            url,
            data=form,
            headers={
                "Referer": SEARCH,
                "Origin": HOST,
                "X-CSRFToken": SITE.cookies.get("csrftoken") or "",
            },
        )
    )
    if resp.url == HOME:
        SITE.cookies.clear()
        raise LapsedError(f"{url}: the session has ended")
    if resp.status_code not in (404, 410):
        resp.raise_for_status()
        if form is None and not (resp.content or b"").rstrip().endswith(b"</html>"):
            raise CutError(f"{url}: {len(resp.content or b''):,} B that do not end in </html>")
    return resp


def keep(into: Path, name: str, body: bytes, as_at: datetime) -> Path:
    """``body`` as ``into/<name>_<as_at>.gz``, there whole or not at all."""
    into.mkdir(parents=True, exist_ok=True)
    dest: Path = into / f"{name}_{as_at:{RUN_STAMP}}.gz"
    part: Path = dest.with_name(f"{dest.name}.part")
    with part.open("wb") as f:
        f.write(gzip.compress(body, 1, mtime=int(as_at.timestamp())))
        f.flush()
        os.fsync(f.fileno())  # or a power loss could leave an empty file that a resumed run keeps
    return part.replace(dest)


def _kept(path: Path) -> tuple[str, bytes, datetime]:
    """The name, the body and the as-at date of a file of ``keep``."""
    name, _, stamped = path.name.removesuffix(".gz").rpartition("_")
    as_at: datetime = datetime.strptime(stamped, RUN_STAMP).replace(tzinfo=UTC)
    return name, gzip.decompress(path.read_bytes()), as_at


def rows_of(body: bytes) -> tuple[int, pl.DataFrame]:
    """How many reports a search has, by one page of it, and the rows of that page."""
    sent: dict[str, object] = json.loads(body)
    match sent:
        case {
            "draw": 1,
            "recordsTotal": int() as total,
            "recordsFiltered": int() as filtered,
            "result": "ok",
            "data": list() as rows,
            **others,
        } if total == filtered and not others:
            schema = dict.fromkeys(SENT, pl.String())
            frame = pl.DataFrame(rows, schema, orient="row", strict=True)
            if frame.null_count().sum_horizontal().sum():
                raise ValueError(f"a row of the list lacks a value: {rows}")
            return total, frame
        case _:
            raise ValueError(f"not a page of the list: {body[:200]!r}")


def _search(into: Path, search: Search, name: str) -> pl.DataFrame:
    """Every report ``search`` finds: the columns ``SENT`` and the as-at date of their page.

    Its pages are ``into/<name>.<pass>.<start>``. ``MovedError`` unless they state one total and
    hold as many reports, all distinct.
    """
    found: list[pl.DataFrame] = []
    whole: pl.DataFrame = pl.DataFrame()
    totals: set[int] = set()
    filters: dict[Facet | Literal["all"], dict[str, str]] = {
        "all": {},
        "filer_type": {"filer_types": f"[{search.code}]"},
        "report_type": {"report_types": f"[{search.code}]"},
        "state": {"senator_state": search.code},
    }
    for turn, order in enumerate(ORDERS):
        start: int = 0
        while start < max(totals, default=1):
            if not (held := sorted(into.glob(f"{name}.{turn}.{start}_*.gz"))):
                form: dict[str, str] = {
                    "draw": "1",
                    "start": f"{start}",
                    "length": f"{PAGE_ROWS}",
                    **{f"order[{i}][column]": f"{column}" for i, column in enumerate(order)},
                    **{f"order[{i}][dir]": "asc" for i in range(len(order))},
                    "report_types": "[]",
                    "filer_types": "[]",
                    "submitted_start_date": "",
                    "submitted_end_date": "",
                    "candidate_state": "",
                    "senator_state": "",
                    "office_id": "",
                    "first_name": "",
                    "last_name": "",
                    **filters[search.facet],
                }
                resp: niquests.Response = ask(f"{HOST}/search/report/data/", form)
                body: bytes = resp.content or b""
                rows_of(body)  # or a page that is none would be kept
                held = [keep(into, f"{name}.{turn}.{start}", body, _served(resp))]
            _, body, as_at = _kept(held[0])
            total, rows = rows_of(body)
            totals.add(total)
            if len(totals) > 1 or len(rows) != min(PAGE_ROWS, total - start):
                raise MovedError(f"{name}: {len(rows)} rows from {start} on, of {sorted(totals)}")
            found.append(rows.with_columns(as_at=pl.lit(as_at, LINEAGE_SCHEMA[AS_AT_DATE])))
            start += PAGE_ROWS
        whole = pl.concat(found).unique(SENT, keep="first", maintain_order=True)
        if len(whole) == max(totals) and whole["link"].n_unique() == len(whole):
            return whole
        logger.info(f"{name}: {len(whole):,} of {max(totals):,} reports in {turn + 1} passes")
    raise MovedError(f"{name}: {len(whole):,} reports, though the site says {max(totals):,}")


def searches_of(form: str) -> list[Search]:
    """A search of each value the search form offers, its filters' codes and labels.

    The two state filters find the same (all 50 compared on 2026-12-31), so one of them is read.
    """
    form = form[form.index('id="searchForm"') :].partition("</form>")[0]
    if (
        fields := set(re.findall(r'<(?:input|select|textarea)\b[^>]*?\bname="([^"]*)"', form))
    ) != FIELDS:
        raise ValueError(f"the search form has other fields: {sorted(fields ^ FIELDS)}")
    of: list[Search] = []
    for facet, pattern in (
        ("filer_type", r'name="filer_type" value="([^"]+)"[^>]*>\s*([^<]+?)\s*</label>'),
        ("report_type", r'name="report_type" value="([^"]+)"[^>]*>\s*([^<]+?)\s*</label>'),
        ("state", r'<option value="([^"]+)"[^>]*>\s*([^<]+?)\s*</option>'),
    ):
        among: str = form
        if facet == "state":
            blocks: list[list[tuple[str, str]]] = [
                re.findall(pattern, form.partition(f'name="{name}"')[2].partition("</select>")[0])
                for name in ("senator_state", "candidate_state")
            ]
            if blocks[0] != blocks[1]:
                raise ValueError("the two state filters offer different states")
            among = form.partition('name="senator_state"')[2].partition("</select>")[0]
        offered: list[tuple[str, str]] = re.findall(pattern, among)
        boxes: int = len(re.findall(rf'name="{facet}"', form))
        if not offered or (facet != "state" and len(offered) != boxes):
            raise ValueError(f"the search form offers {offered} as {facet}")
        of += [Search(facet, code, html.unescape(label)) for code, label in offered]
    return of


def _round(into: Path) -> tuple[pl.DataFrame, pl.DataFrame]:
    """The list read once, as the rows of ``reports`` and ``searches``, each with ``as_at``."""
    if not (held := sorted(into.glob("form_*.gz"))):
        resp: niquests.Response = ask(SEARCH)
        held = [keep(into, "form", resp.content or b"", _served(resp))]
    searches: list[Search] = searches_of(_kept(held[0])[1].decode())
    everything = Search("all", "", "")
    whole: pl.DataFrame = _search(into, everything, "all")
    if whole.is_empty():
        raise ValueError("the search lists no report")
    done: list[tuple[str, str, str, int, datetime]] = []
    parts: dict[Facet, list[pl.DataFrame]] = {facet: [] for facet in FACETS}
    for search in searches:
        rows: pl.DataFrame = _search(into, search, f"{search.facet}-{search.code}")
        if search.facet != "all":
            parts[search.facet].append(
                rows.select("link", pl.lit(search.code).alias(f"{search.facet}_code"))
            )
        first: Path = next(iter(into.glob(f"{search.facet}-{search.code}.0.0_*.gz")))
        done.append((*search, len(rows), _kept(first)[2]))
    if (
        not _search(into, everything, "again")
        .select(SENT)
        .sort("link")
        .equals(whole.select(SENT).sort("link"))
    ):
        raise MovedError("the list changed while it was read by filter")
    done.insert(0, (*everything, len(whole), whole["as_at"][0]))
    reports: pl.DataFrame = whole
    for facet in FACETS:
        of: pl.DataFrame = pl.concat(parts[facet])
        links: set[str] = set(of["link"])
        if (
            len(links) != len(of)
            or links - set(whole["link"])
            or (facet != "state" and len(links) != len(whole))
        ):
            raise MovedError(
                f"{facet}: {len(of):,} rows, {len(links):,} reports of the {len(whole):,} listed"
            )
        reports = reports.join(of, on="link", how="left", validate="1:1")
    reports = reports.with_columns(pl.col("link").str.extract_groups(LINK)).unnest("link")
    if odd := reports.filter(pl.col("path").is_null()).height:
        raise ValueError(f"{odd} rows of the list link no report page known: {whole['link'][:3]}")
    if reports["report_id"].n_unique() != len(reports):
        raise ValueError("a report id is listed under two addresses")
    return (
        reports.select(
            "report_id",
            "path",
            "title",
            "first_name",
            "last_name",
            "office",
            pl.col("date_filed").str.to_date("%m/%d/%Y"),
            *(f"{facet}_code" for facet in FACETS),
            "as_at",
        ).sort("report_id"),
        pl.DataFrame(
            done,
            {
                "facet": pl.String(),
                "code": pl.String(),
                "label": pl.String(),
                "records_total": pl.Int64(),
                "as_at": LINEAGE_SCHEMA[AS_AT_DATE],
            },
            orient="row",
        ),
    )


def _listing(run: Run) -> tuple[pl.DataFrame, pl.DataFrame]:
    """The list of ``run``, read from its cache as far as that goes: the first round that holds."""
    for turn in range(1, ROUNDS + 1):
        try:
            return _round(run.dir(NAME) / "list" / f"{turn}")
        except MovedError as e:
            logger.warning(f"round {turn} of the list: {e}")
    raise ValueError(f"the list changed in each of {ROUNDS} readings: start again, not --resume")


def files_of(path: str, page: str, effective_date: date) -> tuple[list[Document], list[str]]:
    """The files the ``page`` at ``path`` shows, and the signed address of each attachment of them.

    A ``ValueError`` where it is laid out otherwise than known, as files could be missed: every
    paper report has images, every annual one attachments or the words that it has none.
    """
    *_, kind, report_id, _ = path.split("/")
    images: list[str] = re.findall(
        r'<img\b(?=[^>]*\bclass="filingImage")[^>]*?\bsrc="([^"]+)"', page
    )
    captions: list[str] = re.findall(r"Page (\d+) of \d+\s*</strong>", page)
    listed: str = page.partition("List of supporting documents")[2].partition("</table>")[0]
    links: list[str] = [html.unescape(link) for link in re.findall(r'href="([^"]+)"', listed)]
    if (
        captions != [f"{n}" for n in range(1, len(images) + 1)]
        or not all(image.startswith(IMAGES) for image in images)
        or not all(link.startswith(ATTACHMENTS) and "?" in link for link in links)
        or len(links) != len(re.findall(r"<tr\b", listed.partition("<tbody>")[2]))
        or page.count("efd-media") != len(images)
        or page.count("amazonaws.com") != len(links)
        or (kind == "paper") != bool(images)
        or (kind == "annual") != (bool(links) or "No attachments added." in page)
    ):
        raise ValueError(
            f"{path}: files not laid out as known: {len(images)} images, {len(captions)} "
            f"captions, {len(links)} attachments"
        )
    unsigned: list[str] = [link.partition("?")[0] for link in links]
    return [
        *(
            Document(f"paper/{report_id}/{n}", image, effective_date)
            for n, image in enumerate(images, 1)
        ),
        *(
            Document(f"attachment/{report_id}/{link.rpartition('/')[2]}", link, effective_date)
            for link in unsigned
        ),
    ], links


def _files(reports: pl.DataFrame) -> tuple[list[tuple[Document, str]], list[str]]:
    """The files of ``reports`` that the lake lacks, by the pages it holds, each with its page.

    Images come first, as an attachment of a type unknown would end the run. Also the address of
    each page that ``files_of`` refuses: the files of the others land regardless.
    """
    held = held_documents(NAME)
    listed: dict[str, tuple[date, str]] = {
        report_id: (filed, path)
        for report_id, filed, path in reports.select("report_id", "date_filed", "path").iter_rows()
    }
    files: list[tuple[Document, str]] = []
    odd: list[str] = []
    with open_lake() as con:
        pages = con.execute(f"select report_id, html from {current(PAGES)}")  # noqa: S608
        while rows := pages.fetchmany(200):
            for report_id, page in rows:
                if report_id not in listed:
                    continue
                filed, path = listed[report_id]
                try:
                    shown, _ = files_of(path, page, filed)
                except ValueError as e:
                    logger.error(f"{e}")
                    odd.append(path)
                    continue
                files += [(document, path) for document in shown if document.id not in held]
    files.sort(  # stable: the images of a report stay in order
        key=lambda file: (file[0].url.startswith(ATTACHMENTS), file[0].effective_date, file[1])
    )
    return files, odd


def _open(into: Path, report_id: str, path: str) -> Path:
    """The answer to a report's address: ``<id>.html``, or ``<id>.answer`` if not its page.

    A report the site does not open is one whose address leads to the search twice.
    """
    url: str = f"{HOST}{path}"
    for _ in range(2):
        resp: niquests.Response = ask(url)
        if resp.url == url and resp.status_code == 200:
            if b"<h1" not in (resp.content or b""):
                raise ValueError(f"{url}: a page without a heading")
            return keep(into, f"{report_id}.html", resp.content or b"", _served(resp))
    answer: str = f"{resp.status_code}"
    if resp.history:
        answer = f"{resp.history[0].status_code} {(resp.url or '').removeprefix(HOST)}"
    if resp.url not in (url, SEARCH):
        raise ValueError(f"{url}: {answer}, neither its page nor the search")
    return keep(into, f"{report_id}.answer", answer.encode(), _served(resp))


def _land_pages(run: Run, wanted: pl.DataFrame, known: frozenset[str]) -> list[Landed]:
    """Open the page of each of ``wanted`` and land it, ``BATCH_PAGES`` to a transaction.

    One that does not open lands in ``reports_not_opened``, unless it is ``known`` to it.
    """
    into: Path = run.dir(NAME) / "pages"
    cached: dict[str, Path] = {p.name.partition(".")[0]: p for p in into.glob("*.gz")}
    rows: dict[str, int] = {}
    asked: int = 0
    for batch in batched(
        wanted.select("report_id", "path", "date_filed").iter_rows(), BATCH_PAGES, strict=False
    ):
        opened: list[tuple[str, str, str, date, datetime]] = []
        closed: list[tuple[str, str, str, date, datetime]] = []
        for report_id, path, filed in batch:
            name, body, as_at = _kept(cached.get(report_id) or _open(into, report_id, path))
            row = (report_id, f"{HOST}{path}", body.decode(), filed, as_at)
            if name.endswith(".html"):
                opened.append(row)
            elif report_id not in known:
                closed.append(row)
        asked += len(batch)
        logger.info(
            f"{asked:,} of {len(wanted):,} reports asked for: {len(opened)} pages to land, "
            f"{len(closed)} newly not opened"
        )
        if not opened and not closed:
            continue
        with open_lake("write") as con, transaction(con):
            for target, column, added in (
                (PAGES, "html", opened),
                (NOT_OPENED, "answer", closed),
            ):
                if not added:
                    continue
                claim(con, target, run.sourced_at, report_id=tuple(row[0] for row in added))
                frame = pl.DataFrame(
                    added,
                    {
                        "report_id": pl.String(),
                        "url": pl.String(),
                        column: pl.String(),
                        "filed": pl.Date(),
                        "as_at": LINEAGE_SCHEMA[AS_AT_DATE],
                    },
                    orient="row",
                )
                landing: pl.LazyFrame = stamp(
                    frame.lazy(),
                    effective_date=pl.col("filed"),
                    as_at=pl.col("as_at"),
                    sourced_at=run.sourced_at,
                ).drop("filed", "as_at")
                insert(con, target, landing, len(frame))
                rows[target] = rows.get(target, 0) + len(frame)
    return [Landed(target, n) for target, n in rows.items()]


def _scrape(subset: frozenset[str], run: Run, mode: Mode) -> list[Landed]:
    """Land the list, the pages the lake lacks and their files: ``if-changed``, only what is new.

    With ``if-changed`` nothing lands, the list included, where the list is the one held and every
    page and file of it is too; a report that did not open is not tried again.
    """
    with open_lake() as con:
        lakes.require(con, f"lake.raw.{NAME}")
    reports, searches = _listing(run)
    if strays := subset - {"list"} - set(reports["report_id"]):
        raise ValueError(f"the site lists no report {sorted(strays)}")
    with open_lake() as con:
        opened: frozenset[str] = frozenset(
            pl.DataFrame(con.sql(f"select report_id from {current(PAGES)}"))["report_id"]  # noqa: S608
        )
        known: frozenset[str] = frozenset(
            pl.DataFrame(con.sql(f"select report_id from {current(NOT_OPENED)}"))["report_id"]  # noqa: S608
        )
        same: bool = all(
            pl.DataFrame(
                con.sql(f"select * exclude ({', '.join(LINEAGE)}) from {current(name)}")  # noqa: S608
            )
            .sort(pl.all())
            .equals(rows.drop("as_at").sort(pl.all()))
            for name, rows in ((REPORTS, reports), (SEARCHES, searches))
        )
    chosen: pl.DataFrame = reports.filter(
        pl.lit(value=not subset) | pl.col("report_id").is_in([*subset])
    )
    wanted: pl.DataFrame = chosen.filter(
        ~pl.col("report_id").is_in([*opened, *(known if mode == "if-changed" else ())])
    ).sort(pl.col("filer_type_code") == "1", "date_filed", "report_id")  # soonest taken down first
    done: list[Landed] = []
    if not landed(REPORTS, run) and (
        mode == "from-scratch" or not same or not wanted.is_empty() or _files(chosen)[0]
    ):
        with open_lake("write") as con, transaction(con):
            for name, rows, effective in (
                (REPORTS, reports, pl.col("date_filed")),
                (SEARCHES, searches, pl.col("as_at").dt.date()),
            ):
                claim(con, name, run.sourced_at)
                landing: pl.LazyFrame = stamp(
                    rows.lazy(),
                    effective_date=effective,
                    as_at=pl.col("as_at"),
                    sourced_at=run.sourced_at,
                ).drop("as_at")
                done.append(insert(con, name, landing, len(rows)))
    done += _land_pages(run, wanted, known)
    files, odd = _files(chosen)
    logger.info(f"{len(files):,} files to land")
    into: Path = run.dir(NAME) / "documents"

    def documents() -> Iterator[Document]:
        read: str = ""
        links: list[str] = []
        for document, path in files:
            if document.url.startswith(ATTACHMENTS) and not any(
                into.glob(f"{quote(document.id, safe='')}.*.gz")
            ):
                if path != read:  # its page again, for a signature of now
                    page: str = ask(f"{HOST}{path}").text or ""
                    links = re.findall(rf'href="({re.escape(ATTACHMENTS)}[^"]+)"', page)
                    links = [html.unescape(link) for link in links]
                    SIGNED.update(
                        {link.partition("?")[0].rpartition("/")[2]: link for link in links}
                    )
                    read = path
                if not any(link.startswith(f"{document.url}?") for link in links):
                    logger.warning(f"{document.url}: its report's page no longer links it")
                    continue
            yield document

    done += land_documents(
        run,
        NAME,
        documents(),
        FILES,
        media_types=(
            "image/gif",
            "application/pdf",
            "application/octet-stream",
            "binary/octet-stream",
            "image/jpeg",
            "image/png",
            "image/tiff",
        ),
        workers=2,
    )
    if odd:
        raise ValueError(f"all has landed but the files of {len(odd)} pages: {odd}")
    return done


def _named(name: str) -> None:
    if not re.fullmatch(r"list|[0-9A-Fa-f]{8}(-[0-9A-Fa-f]{4}){3}-[0-9A-Fa-f]{12}", name):
        raise ValueError(name)


def _tasks(subset: tuple[str, ...]) -> list[Task]:
    return [Task("", partial(_scrape, frozenset(subset)))]


DATASET: Final = Dataset(
    "Senators' and Senate candidates' financial disclosure reports: the list, each report's page, "
    "and the page images and attachments (the list 310 requests, 11 min; every page and file "
    "some 5 h)",
    _tasks,
    Subset("`list`, the list alone, or ids of reports to open besides it", _named),
    resumes=True,
    stops=True,
)
