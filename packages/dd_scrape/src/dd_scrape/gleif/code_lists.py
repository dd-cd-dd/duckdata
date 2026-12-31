"""What GLEIF's codes stand for, into ``lake.raw.gleif.code_lists``: one table per list.

One list is one task: it is downloaded and checked whole, then lands in one transaction or not at
all, whatever becomes of the others. Four lists are a CSV that a page of GLEIF's site links, under a
name with its version; three are GLEIF's API's, which gives them neither a version nor a date.
See ``docs/sourcing/gleif/CODE_LISTS_names_behind_the_codes.md``.
"""

import gzip
import re
import time
from collections.abc import Mapping
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from functools import partial
from typing import Final, Literal, NamedTuple, get_args

import duckdb
import niquests
import polars as pl

from dd_flock.staging import transaction
from dd_scrape._lineage import stamp
from dd_scrape._run import RUN_STAMP, Dataset, Landed, Mode, Run, Subset, Task, insert
from dd_scrape.gleif.golden_copy import RETRY, SESSION
from duckdata import LINEAGE, claim, current, open_lake
from duckdata.registry import table

type CodeList = Literal[
    "legal_forms",
    "roles",
    "registration_authorities",
    "jurisdictions",
    "regions",
    "countries",
    "issuers",
]
"""A list, its table and its subset token."""

LISTS: Final[tuple[CodeList, ...]] = get_args(CodeList.__value__)
SITE: Final = "https://www.gleif.org"
API: Final = "https://api.gleif.org/api/v1"
PAGE_ITEMS: Final = 10_000
"""More than any list has, so that a list is one response and cannot change between pages."""
PAUSE: Final = 1.0
"""Seconds before a request to the API, whose limit is 60 a minute."""


class Csv(NamedTuple):
    """A list published as a CSV."""

    slug: str
    """Of its page, and of the folder of its file."""
    columns: Mapping[str, str]
    """The raw column of each header, in the file's order: a file with others is refused."""


CSVS: Final[Mapping[CodeList, Csv]] = {
    "legal_forms": Csv(
        "iso-20275-entity-legal-forms-code-list",
        {
            "ELF Code": "elf_code",
            "Country of formation": "country_of_formation",
            "Country Code (ISO 3166-1)": "country_code",
            "Jurisdiction of formation": "jurisdiction_of_formation",
            "Country sub-division code (ISO 3166-2)": "country_sub_division_code",
            "Entity Legal Form name Local name": "local_name",
            "Language": "language",
            "Language Code (ISO 639-1)": "language_code",
            "Entity Legal Form name Transliterated name (per ISO 01-140-10)": "transliterated_name",
            "Abbreviations Local language": "abbreviations_local_language",
            "Abbreviations transliterated": "abbreviations_transliterated",
            "Date created YYYY-MM-DD (ISO 8601)": "date_created",
            "ELF Status ACTV/INAC": "elf_status",
            "Modification": "modification",
            "Modification date YYYY-MM-DD (ISO 8601)": "modification_date",
            "Reason": "reason",
        },
    ),
    "roles": Csv(
        "iso-5009-official-organizational-roles-code-list",
        {
            "OOR Code": "oor_code",
            "Country of formation": "country_of_formation",
            "Country Code (ISO 3166-1)": "country_code",
            "Jurisdiction of formation": "jurisdiction_of_formation",
            "Country sub-division code (ISO 3166-2)": "country_sub_division_code",
            "Entity Legal Form name Local name (ELF)": "elf_local_name",
            "ELF Code": "elf_code",
            "Official Organizational Role (OOR)": "official_organizational_role",
            "Language": "language",
            "Language Code (ISO 639-1)": "language_code",
            "OOR Transliterated name (per ISO 01-140-10)": "transliterated_name",
            "Abbreviations OOR Local language": "abbreviations_local_language",
            "Abbreviations OOR transliterated": "abbreviations_transliterated",
            "Date created YYYY-MM-DD (ISO 8601)": "date_created",
            "OOR Status ACTV/INAC": "oor_status",
            "Modification": "modification",
            "Modification date YYYY-MM-DD (ISO 8601)": "modification_date",
            "Reason": "reason",
            "Applicable legislation / regulation": "applicable_legislation_regulation",
        },
    ),
    "registration_authorities": Csv(
        "gleif-registration-authorities-list",
        {
            "Registration Authority Code": "registration_authority_code",
            "Country": "country",
            "Country Code": "country_code",
            "Jurisdiction (country or region)": "jurisdiction",
            "International name of Register": "register_international_name",
            "Local name of Register": "register_local_name",
            "International name of organisation responsible for the Register": (
                "organisation_international_name"
            ),
            "Local name of organisation responsible for the Register": "organisation_local_name",
            "Website": "website",
            "Comments": "comments",
        },
    ),
    "jurisdictions": Csv(
        "gleif-accepted-legal-jurisdictions-code-list",
        {"Jurisdiction": "jurisdiction", "Code": "code", "Type": "type"},
    ),
}
ITEMS: Final[Mapping[CodeList, tuple[str, ...]]] = {
    "regions": ("code", "name", "names"),
    "countries": ("code", "name"),
    "issuers": ("lei", "name", "marketingName", "website", "accreditationDate"),
}
"""The attributes of an item of each list of the API: an item with others is refused."""
ACCREDITATION: Final = (
    "countryCode",
    "accreditedAs",
    "startDate",
    "endDate",
    "isAccreditedForFunds",
)

SCHEMAS: Final[Mapping[CodeList, pl.Schema]] = {
    name: pl.Schema(
        {
            "row_no": pl.Int64(),
            **dict.fromkeys(CSVS[name].columns.values() if name in CSVS else (), pl.String()),
            **dict.fromkeys(map(str.lower, ITEMS.get(name, ())), pl.String()),
            **dict.fromkeys(["jurisdictions"] if name == "issuers" else (), pl.String()),
            **dict.fromkeys(["version"] if name in CSVS else (), pl.String()),
            "source_url": pl.String(),
        }
    )
    for name in LISTS
}
"""The raw tables before their lineage; a JSON column counts as text."""


@RETRY
def get(url: str) -> niquests.Response:
    """GET ``url``, through however many redirects; a status that is no success raises."""
    return SESSION.get(url).raise_for_status()


def hold(run: Run, name: str, as_at: datetime, body: bytes) -> None:
    """Keep ``body`` as sent in the run's directory."""
    dest = run.dir("gleif.code_lists") / f"{name}_{as_at:{RUN_STAMP}}.gz"
    dest.write_bytes(gzip.compress(body, 1, mtime=int(as_at.timestamp())))


def read_csv(name: CodeList, run: Run) -> tuple[pl.DataFrame, datetime]:
    """The file ``name``'s page links now, every cell as sent, and when it was put there.

    The file's address redirects to ``/media/.../<hash>-<unix time>/<file>``, the time the file was
    last modified on the server that answers; GLEIF's servers hold copies up to two minutes apart.
    The ``Last-Modified`` header is no date of the list: it is that of a cache, a day old at most.
    """
    page: str = f"{SITE}/en/lei-data/code-lists/{CSVS[name].slug}"
    folder: str = f"{SITE}/lei-data/code-lists/{CSVS[name].slug}/"
    links: set[str] = set(
        re.findall(r"""href=["']([^"']+\.csv\b[^"']*)["']""", get(page).text or "", re.IGNORECASE)
    )
    files: list[re.Match[str]] = [
        found
        for link in links
        if (found := re.fullmatch(rf"{re.escape(folder)}([^/]*v(\d+(?:\.\d+)+)\.csv)", link))
    ]
    if len(links) != 1 or len(files) != 1:
        raise ValueError(f"{page} links {sorted(links)}, not one CSV named after its version")
    resp: niquests.Response = get(files[0][0])
    if not (put := re.search(r"/media/.*-(\d{10})/[^/]+$", resp.url or "")):
        raise ValueError(f"{files[0][0]} is served from {resp.url}, which does not date it")
    as_at: datetime = datetime.fromtimestamp(int(put[1]), UTC)
    body: bytes = resp.content or b""
    hold(run, files[0][1].removesuffix(".csv"), as_at, body)
    frame: pl.DataFrame = pl.read_csv(body, infer_schema=False, empty_string_is_null=False)
    if frame.columns != [*CSVS[name].columns]:
        raise ValueError(f"{files[0][0]} has the columns {frame.columns}")
    return frame.rename(CSVS[name].columns).with_columns(
        version=pl.lit(files[0][2]), source_url=pl.lit(files[0][0])
    ), as_at


def read_items(path: str, attributes: tuple[str, ...], run: Run) -> tuple[pl.DataFrame, datetime]:
    """Every item the API lists at ``path``, and the ``Date`` of the response.

    A column per attribute, a text as that text and any other value as its JSON, then the whole
    ``item`` as JSON. ``ValueError`` unless every page states the same total and the items, all
    distinct, are as many.
    """
    pages: list[pl.DataFrame] = []
    totals: set[int] = set()
    as_at: datetime = run.sourced_at
    values: str = ", ".join(f"item->>'/attributes/{a}' as \"{a.lower()}\"" for a in attributes)
    last: int = 1
    with duckdb.connect() as con:
        while len(pages) < last:
            time.sleep(PAUSE)
            resp: niquests.Response = get(
                f"{API}/{path}?page[size]={PAGE_ITEMS}&page[number]={len(pages) + 1}"
            )
            body: bytes = resp.content or b""
            as_at = parsedate_to_datetime(resp.headers["Date"]).astimezone(UTC)
            hold(run, f"{path.replace('/', '.')}.{len(pages) + 1}", as_at, body)
            match con.execute(
                "select ($body->>'/meta/pagination/total')::int, "
                "($body->>'/meta/pagination/lastPage')::int",
                {"body": body.decode()},
            ).fetchall():
                case [(int() as total, int() as last)]:
                    totals.add(total)
                case other:
                    raise ValueError(f"{path}: the API states {other} for its total and last page")
            pages.append(
                pl.DataFrame(
                    con.sql(
                        f"select item->>'/id' as id, {values}, item::varchar as item, "  # noqa: S608
                        "json_keys(item->'/attributes') as sent "
                        "from (select unnest(from_json($body->'/data', '[\"json\"]')) as item)",
                        params={"body": body.decode()},
                    )
                )
            )
    items: pl.DataFrame = pl.concat(pages)
    if strays := set(items["sent"].explode().drop_nulls()) ^ set(attributes) if len(items) else ():
        raise ValueError(
            f"{path}: attributes not both sent and expected: {sorted(map(str, strays))}"
        )
    if totals != {len(items)} or items["id"].n_unique() != len(items):
        raise ValueError(
            f"{path}: {len(items)} items, {items['id'].n_unique()} of them distinct, where its "
            f"pages state {sorted(totals)}: the list changed between pages"
        )
    return items.drop("id", "sent"), as_at


def read_api(name: CodeList, run: Run) -> tuple[pl.DataFrame, datetime]:
    """The list ``name`` of the API, whole, and when it was served.

    An issuer comes with ``jurisdictions``, the items of a list of its own. Those are a request
    each, so the issuers are listed again after them: a ``ValueError`` if they changed meanwhile.
    """
    path: str = "lei-issuers" if name == "issuers" else name
    frame, as_at = read_items(path, ITEMS[name], run)
    if name == "issuers":
        accredited: list[str] = []
        for lei in frame["lei"]:
            own, _ = read_items(f"{path}/{lei}/jurisdictions", ACCREDITATION, run)
            accredited.append(f"[{','.join(own['item'])}]")
        again, as_at = read_items(path, ITEMS[name], run)
        if not again.equals(frame):
            raise ValueError(f"{path}: the list changed while the issuers' own lists were read")
        frame = frame.with_columns(jurisdictions=pl.Series(accredited, dtype=pl.String))
    return frame.drop("item").with_columns(source_url=pl.lit(f"{API}/{path}")), as_at


def scrape(name: CodeList, run: Run, mode: Mode) -> list[Landed]:
    """Land the list ``name`` whole; nothing where ``if-changed`` finds its rows are the current."""
    sent, as_at = read_csv(name, run) if name in CSVS else read_api(name, run)
    if sent.is_empty():
        raise ValueError(f"{name}: the source sent no rows")
    rows: pl.DataFrame = sent.select(
        pl.int_range(1, pl.len() + 1, dtype=pl.Int64()).alias("row_no"), pl.all()
    )
    if rows.schema != SCHEMAS[name]:
        raise ValueError(f"{name}: read as {rows.schema}, not as {SCHEMAS[name]}")
    target: str = table("raw", "gleif.code_lists", name)
    if mode == "if-changed":
        with open_lake() as con:
            held = pl.DataFrame(
                con.sql(f"select * exclude ({', '.join(LINEAGE)}) from {current(target)}")  # noqa: S608
            )
        if held.sort("row_no").equals(rows):
            return []
    with open_lake("write") as con, transaction(con):
        claim(con, target, run.sourced_at)
        landing: pl.LazyFrame = stamp(
            rows.lazy(),
            effective_date=pl.lit(as_at.date(), pl.Date()),
            as_at=as_at,
            sourced_at=run.sourced_at,
        )
        return [insert(con, target, landing, len(rows))]


def named(token: str) -> CodeList:
    """The list of that name, else a ``ValueError``."""
    for name in LISTS:
        if name == token:
            return name
    raise ValueError(f"{token!r} is no list")


def tasks(subset: tuple[str, ...]) -> list[Task]:
    """A task for each list named, or for every one."""
    return [Task(n, partial(scrape, n)) for n in dict.fromkeys(map(named, subset)) or LISTS]


DATASET: Final = Dataset(
    "what GLEIF's codes stand for: legal forms, roles, registers, places and LEI issuers, each "
    "list a landing of its own (about 60 requests, 2 min)",
    tasks,
    Subset(f"lists ({', '.join(LISTS)})", named),
)
