"""QCEW (``qcew``): the program's zipped yearly CSVs and the classification title CSVs.

Not a ``time.series`` database: BLS retired ``time.series/en/`` (404), so its names, URLs and sink
are its own. From 1990, one ``<year>_qtrly_singlefile`` and one ``<year>_annual_singlefile`` per
year, each that year's superset. The yearly files of one kind share one lake table partitioned by
``filename`` (declared by ``incubator/V5__raw_bls_qcew.sql``); a landing holds the whole file.
Suppression is ``disclosure_code = "N"`` with every measure written as ``0``, kept as published. See
``docs/sourcing/bls/QCEW_quarterly_census_of_employment_and_wages.md``.
"""

import re
from collections.abc import Iterable, Iterator, Mapping
from datetime import datetime
from functools import partial
from typing import Final

import polars as pl

from dd_flock.staging import transaction
from dd_scrape._lineage import stamp
from dd_scrape._run import (
    Dataset,
    Landed,
    Listed,
    Mode,
    RawFile,
    Run,
    Subset,
    Task,
    insert,
)
from dd_scrape.bls._common import (
    CHUNK_BYTES,
    SESSION,
    bls_table,
    download,
    effective_date,
    fresh,
    head,
    page,
    typed,
    unzipped,
)
from duckdata import claim, open_lake

TITLES: Final[Mapping[str, tuple[str, str, str]]] = {
    "qcew.area_titles": ("area_fips", "area_title", "areas/area-titles-csv.csv"),
    "qcew.industry_titles": ("industry_code", "industry_title", "industry/industry-titles.csv"),
    "qcew.ownership_titles": ("own_code", "own_title", "ownerships/ownership-titles-csv.csv"),
    "qcew.size_titles": ("size_code", "size_title", "size/size-titles-csv.csv"),
    "qcew.agglevel_titles": (
        "agglvl_code",
        "agglvl_title",
        "aggregation/agg-level-titles-csv.csv",
    ),
}
"""Code column, title column and path, each spelled out: BLS names them by no one rule."""
DATA_SCHEMAS: Final[Mapping[str, pl.Schema]] = {
    kind: pl.Schema(
        {
            # codes stay String: 01000, C1018, 31-33
            "area_fips": pl.String,
            "own_code": pl.String,
            "industry_code": pl.String,
            "agglvl_code": pl.String,
            "size_code": pl.String,
            "year": pl.Int16,
            "qtr": pl.String,  # 1 to 4, or A
            "disclosure_code": pl.String,
        }
        | dict.fromkeys(measures, pl.Int64)  # wages reach 3e12
        | {"lq_disclosure_code": pl.String}
        | {f"lq_{m}": pl.Float64 for m in measures}
        | {"oty_disclosure_code": pl.String}
        | {
            col: dtype
            for m in measures
            for col, dtype in ((f"oty_{m}_chg", pl.Int64), (f"oty_{m}_pct_chg", pl.Float64))
        }
        | {"filename": pl.String}
    )
    for kind, measures in {
        "qtrly": (
            "qtrly_estabs",
            "month1_emplvl",
            "month2_emplvl",
            "month3_emplvl",
            "total_qtrly_wages",
            "taxable_qtrly_wages",
            "qtrly_contributions",
            "avg_wkly_wage",
        ),
        "annual": (
            "annual_avg_estabs",
            "annual_avg_emplvl",
            "total_annual_wages",
            "taxable_annual_wages",
            "annual_contributions",
            "annual_avg_wkly_wage",
            "avg_annual_pay",
        ),
    }.items()
}
"""BLS's header has been the same since 1990, so each kind's yearly files share one schema."""
DATA_NAME_RE: Final = re.compile(r"qcew\.[0-9]{4}_(qtrly|annual)_singlefile")
"""Matched whole: it also guards a name typed at the CLI before it is part of a URL or a path."""
INDEX_URL: Final = "https://www.bls.gov/cew/downloadable-data-files.htm"
"""The only list of the files: the directories they are in answer 403."""


def file_schema(name: str) -> pl.Schema:
    """The exact schema of the QCEW file ``name`` as ``download`` writes it, else ``ValueError``.

    The one gate a name passes before the network or the disk.
    """
    if name in TITLES:
        code, title, _ = TITLES[name]
        return pl.Schema(dict.fromkeys((code, title, "filename"), pl.String))
    if (m := DATA_NAME_RE.fullmatch(name)) is not None:
        return DATA_SCHEMAS[m[1]]
    raise ValueError(
        f"not a qcew file (one of {', '.join(TITLES)} or "
        f"qcew.<year>_{{qtrly,annual}}_singlefile): {name!r}"
    )


def file_url(name: str) -> str:
    """The URL of the QCEW file ``name``: a title's CSV, or a data file's yearly zip."""
    if name in TITLES:
        return f"https://www.bls.gov/cew/classifications/{TITLES[name][2]}"
    file_schema(name)
    stem: str = name.removeprefix("qcew.")
    return f"https://data.bls.gov/cew/data/files/{stem[:4]}/csv/{stem}.zip"


def defaults() -> tuple[str, ...]:
    """The five titles, then every yearly singlefile ``INDEX_URL`` links, by name: one GET.

    A link of any other shape (by area, by size, SIC) is not a data file.
    """
    hrefs: list[tuple[str, str]] = re.findall(
        r'href="https://data\.bls\.gov/cew/data/files/([0-9]{4})/csv/\1_(qtrly|annual)_singlefile\.zip"',
        page(INDEX_URL),
    )
    if not hrefs:
        raise LookupError(f"{INDEX_URL} links no data file")
    return (*TITLES, *sorted({f"qcew.{year}_{kind}_singlefile" for year, kind in hrefs}))


def discover() -> list[Listed]:
    """The files of ``defaults()``, each sized by a HEAD."""
    entries: list[Listed] = []
    for name in defaults():
        modified, size = head(file_url(name))
        if size is None:
            # www.bls.gov withholds the identity Content-Length of its smallest title CSVs
            # (agg-level-titles, 2,750 B) while sending it for the rest: count the body
            with SESSION.get(
                file_url(name), headers={"Accept-Encoding": "identity"}, stream=True
            ).raise_for_status() as resp:
                size = sum(len(chunk) for chunk in resp.iter_content(CHUNK_BYTES))
        entries.append(Listed(name, size, modified, "table" if name in TITLES else "data"))
    return entries


def with_filename(name: str, chunks: Iterable[bytes]) -> Iterator[bytes]:
    r"""The CSV ``chunks`` of the BLS file ``name`` with a trailing ``filename`` column appended.

    Every line gets ``,"<name>"`` (the header ``,"filename"``) before its terminator, which is kept
    as sent: ``\r\n`` on every BLS file today, ``\n`` handled alike, one split across two chunks
    rejoined, none after a final line without. Blank lines (empty, or a lone ``\r``) are dropped:
    polars would read one as an all-null row, which no QCEW schema admits.
    """
    tag: bytes = b',"filename"'
    row: bytes = f',"{name}"'.encode()
    tail: bytes = b""
    for chunk in chunks:
        *lines, tail = (tail + chunk).split(b"\n")
        out: list[bytes] = []
        for line in lines:
            if line.rstrip(b"\r"):
                out.append(
                    line[:-1] + tag + b"\r\n" if line.endswith(b"\r") else line + tag + b"\n"
                )
                tag = row
        yield b"".join(out)
    if tail.rstrip(b"\r"):
        yield tail.rstrip(b"\r") + tag


def sink_file(name: str, raw: RawFile, sourced_at: datetime) -> Landed:
    """Land the whole file ``raw``, ``name`` as ``download`` stored it, in ``bls_table(name)``.

    One transaction adds one landing to the file's partition. A ``ValueError``, nothing written,
    for columns that are not ``file_schema(name)``'s, a file of no rows, a data file's row of
    another year than its name's, a run that landed the file already (``duckdata.claim``) or a
    count the lake does not write (``insert``). A bad token, or a ``qtr`` the file's kind does not
    publish, raises when the frame is read.
    """
    lf: pl.LazyFrame = typed(name, raw.path, file_schema(name), separator=",")
    other: pl.Expr = (
        pl.lit(value=False)
        if name in TITLES
        else pl.col("year") != int(name.removeprefix("qcew.")[:4])
    )
    match lf.select(pl.len(), other.sum().alias("other")).collect().rows():
        case [(int(rows), 0)] if rows > 0:
            pass
        case counted:
            raise ValueError(f"{name}: (rows, rows of another year) are {counted}")
    stamped: pl.LazyFrame = stamp(
        lf,
        effective_date=effective_date(name, raw.as_at),
        as_at=raw.as_at,
        sourced_at=sourced_at,
    )
    target: str = bls_table(name)
    with open_lake("write") as con, transaction(con):
        claim(con, target, sourced_at, filename=name)
        return insert(con, target, stamped, rows)


def scrape(name: str, run: Run, mode: Mode) -> list[Landed]:
    """Download ``name`` and land it; nothing where ``if-changed`` finds the upload served held."""
    url: str = file_url(name)
    if mode == "if-changed" and not fresh(name, url):
        return []

    def body(chunks: Iterable[bytes]) -> Iterable[bytes]:
        return with_filename(name, unzipped(name, chunks) if url.endswith(".zip") else chunks)

    return [sink_file(name, download(name, url, run, body), run.sourced_at)]


def check(token: str) -> None:
    """A subset token: a year or a file name, else ``ValueError``."""
    if DATA_NAME_RE.fullmatch(f"qcew.{token}_qtrly_singlefile") is None:  # not a year
        file_schema(token)


def tasks(subset: tuple[str, ...]) -> list[Task]:
    """The files named and those of the years named; for ``()`` every file.

    Years and ``()`` read the download page's links (one GET); a year it links nothing of is a
    ``LookupError``.
    """
    files: list[str] = [t for t in subset if t.startswith("qcew.")]
    years: list[str] = [t for t in subset if t.isdigit()]
    if years or not subset:
        linked: tuple[str, ...] = defaults()
        files += [n for n in linked if not subset or n[5:9] in years]
        if unlinked := [y for y in years if not any(n[5:9] == y for n in linked)]:
            raise LookupError(f"{INDEX_URL} links no file of {', '.join(unlinked)}")
    return [
        Task(n, partial(scrape, n), partial(fresh, n, file_url(n))) for n in dict.fromkeys(files)
    ]


DATASET: Final = Dataset(
    "QCEW employment and wages by county and industry, 1990 on (78 files, ~11 GB zipped)",
    tasks,
    Subset("years (2024) and file names (qcew.area_titles, qcew.2024_annual_singlefile)", check),
    discover=discover,
)
