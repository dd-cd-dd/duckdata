"""``dd-scrape``: discover, fetch and inspect BLS time.series databases (OEWS ``oe``; CES ``ce`` and ``sm``).

``dd-scrape oews ...`` and ``dd-scrape ces ...`` are the per-survey command groups; the bare ``discover``, ``fetch`` and
``inspect`` commands are kept as aliases of ``oews ...`` so existing invocations keep working.
"""

import sys
import zlib
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Annotated, Final, Literal, Never

import niquests
import polars as pl
from cyclopts import App, Parameter
from loguru import logger

from dd_scrape import ces, oews
from dd_scrape.bls import (
    CACHE_ROOT,
    CONTACT,
    HOST,
    HOST_REFUSALS,
    RAW,
    Database,
    DataFile,
    InvariantError,
    ListingEntry,
    PermanentError,
    TransientError,
    discover,
    fetch,
    is_table,
)
from dd_scrape.ces import CE, SM, CeSeriesId, SmSeriesId
from dd_scrape.oews import OE
from dd_scrape.schemas import CeTable, OeTable, SmTable

type CesDb = Literal["ce", "sm"]

app: Final = App(
    name="dd-scrape",
    help="Pull BLS time.series databases from download.bls.gov into raw/, one parquet per BLS file.",
)
oews_app: Final = App(name="oews", help="OEWS (/pub/time.series/oe/): occupational employment and wages, annual.")
ces_app: Final = App(
    name="ces", help="CES national (/pub/time.series/ce/) and state and metro (/pub/time.series/sm/), monthly."
)
app.command(oews_app)
app.command(ces_app)

_FAILURES: Final = (
    PermanentError,
    TransientError,
    InvariantError,
    OSError,
    niquests.exceptions.RequestException,
    pl.exceptions.PolarsError,
)
"""What one failed file can raise (tenacity reraises the original exception once its attempts are spent).
``RequestException`` is already an ``OSError``; it is listed so the dependency on niquests' hierarchy is explicit."""
_DISCOVER_FAILURES: Final = (*_FAILURES, zlib.error, UnicodeDecodeError)
"""What one failed listing can raise: ``discover`` also inflates and decodes the body itself."""
_LISTING_SCHEMA: Final = pl.Schema(
    {"name": pl.String, "size": pl.Int64, "modified": pl.Datetime("us", "UTC"), "kind": pl.String}
)


@app.meta.default
def _launcher(*tokens: Annotated[str, Parameter(show=False, allow_leading_hyphen=True)], verbose: bool = False) -> None:
    """Configure logging, then dispatch.

    Parameters
    ----------
    verbose
        Log at DEBUG instead of INFO.
    """
    logger.remove()
    logger.add(
        sys.stderr,
        level="DEBUG" if verbose else "INFO",
        format="<green>{time:HH:mm:ss}</green> <level>{level: <8}</level> {name}: {message}",
    )
    app(tokens)


def _stop(status: int, skipped: Sequence[str]) -> Never:
    """Exit after a host-level refusal (``HOST_REFUSALS``): every later request would be refused too, so send none."""
    sys.exit(
        f"stopped: {HOST} answered HTTP {status}, which refuses this client rather than one file; "
        f"{len(skipped)} remaining request(s) not sent{': ' + ', '.join(skipped) if skipped else ''}. "
        + (f"Check DD_SCRAPE_CONTACT (sent as {CONTACT!r})" if status == 403 else "Wait")
        + " before retrying."
    )


def _print_listing(entries: Sequence[ListingEntry]) -> None:
    with pl.Config(tbl_rows=-1, tbl_hide_dataframe_shape=True, fmt_str_lengths=90):
        print(pl.LazyFrame(entries, schema=_LISTING_SCHEMA, orient="row").sort("kind", "name").collect())


def _discover_report(listers: Sequence[tuple[str, Callable[[], list[ListingEntry]]]]) -> None:
    """List each ``(prefix, lister)`` in turn and print one table of everything that succeeded.

    A failed listing is reported on stderr and the others still run, except after a host-level refusal, which stops
    at once. The exit status is 1 if any listing failed.
    """
    entries: list[ListingEntry] = []
    failed: list[str] = []
    for i, (prefix, lister) in enumerate(listers):
        try:
            entries.extend(lister())
        except _DISCOVER_FAILURES as e:
            print(f"{prefix:<40} FAILED        {type(e).__name__}: {e}", file=sys.stderr)
            failed.append(prefix)
            if isinstance(e, PermanentError | TransientError) and e.status in HOST_REFUSALS:
                _print_listing(entries)
                _stop(e.status, [f"{p} listing" for p, _ in listers[i + 1 :]])
    _print_listing(entries)
    if failed:
        sys.exit(f"{len(failed)} of {len(listers)} listings failed: {', '.join(failed)}")


def _fetch_report[T: str, F: str](
    db: Database[T, F],
    names: Sequence[T | DataFile],
    *,
    out: Path,
    cache: Path,
    force: bool,
    later: Sequence[str] = (),
) -> list[str]:
    """Fetch each file on its own, printing one line per file; a failure is reported on stderr and returned.

    A host-level refusal exits at once, naming the files not attempted (the rest of ``names``, then ``later``).
    """
    failed: list[str] = []
    for i, name in enumerate(names):
        try:
            for r in fetch(db, (name,), cache=cache, out=out, force=force):
                print(f"{r.name:<40} {r.status:<13} {r.bytes:>15,} B {r.rows:>12,} rows -> {r.parquet}")
        except _FAILURES as e:
            print(f"{name:<40} FAILED        {type(e).__name__}: {e}", file=sys.stderr)
            failed.append(name)
            if isinstance(e, PermanentError | TransientError) and e.status in HOST_REFUSALS:
                _stop(e.status, [*names[i + 1 :], *later])
    return failed


def _inspect[T: str, F: str](db: Database[T, F], series_id: str, raw: Path) -> None:
    """Print the decoded ``series_id`` parts with labels, then its series row and data rows, from whatever is in RAW.

    ``series_id`` must already be valid for ``db``: the parts are sliced by ``db.layout``, the one source of fields.
    """
    s: str = series_id.strip()
    labels: list[pl.LazyFrame] = [
        pl.scan_parquet(path).select(
            pl.lit(field).alias("field"), pl.col(code_col).alias("code"), pl.col(label_col).alias("label")
        )
        for field, (table, code_col, label_col) in db.lookups.items()
        if (path := raw / f"{table}.parquet").is_file()
    ]
    parts: pl.LazyFrame = pl.LazyFrame(
        {"field": list(db.layout), "code": [s[start:stop] for start, stop in db.layout.values()]}
    )
    data: list[Path] = sorted(p for p in raw.glob(f"{db.prefix}.data.*.parquet") if p.is_file())
    with pl.Config(tbl_rows=-1, tbl_cols=-1, tbl_width_chars=200, fmt_str_lengths=80, tbl_hide_dataframe_shape=True):
        print(
            parts.join(pl.concat(labels), on=["field", "code"], how="left", maintain_order="left").collect()
            if labels
            else parts.collect()
        )
        if (path := raw / f"{db.series}.parquet").is_file():
            print(f"\n{db.series} (nullable: {', '.join(db.nullable.get(db.series, {}))})")
            print(pl.scan_parquet(path).filter(pl.col("series_id") == s).collect())
    if data:
        print(f"\n{', '.join(p.stem for p in data)} (nullable: value, footnote_codes)")
        with pl.Config(tbl_rows=26, tbl_width_chars=200):
            print(
                pl.concat([pl.scan_parquet(p).filter(pl.col("series_id") == s) for p in data])
                .unique(subset=["series_id", "year", "period"], keep="first", maintain_order=True)
                .sort("year", "period")
                .collect()
            )


# --------------------------------------------------------------------------------------------------------------------
# oews (also registered at the top level)
# --------------------------------------------------------------------------------------------------------------------


def oews_discover() -> None:
    """List the files in /pub/time.series/oe/ with their kind (table / data / doc / unknown), size and modified time.

    A failed listing is reported on stderr with exit status 1.
    """
    _discover_report([(OE.prefix, lambda: discover(OE))])


def _check_oe_name(type_: type[object], value: str) -> None:
    """cyclopts validator: a fixed oe table or an oe.data.* name, else a usage error listing what is accepted."""
    if not is_table(value, OE):
        raise ValueError(f"not an oe file: expected one of {', '.join(OE.schemas)} or oe.data.<name>")


def oews_fetch(
    *names: Annotated[str, Parameter(validator=_check_oe_name)],
    out: Path = RAW,
    cache: Path = CACHE_ROOT / "oe",
    force: bool = False,
) -> None:
    """Download each file (conditionally, sequentially) and convert it to OUT/NAME.parquet.

    Parameters
    ----------
    names
        Files to fetch: a fixed table (oe.series, oe.area, ...) or any oe.data.* file as `oews discover` lists it.
        Defaults to every fixed table plus oe.data.1.AllData (oe.data.0.Current is byte-identical to it). A data
        file is validated by name pattern only, so a misspelt one fails at fetch time with HTTP 404.
    out
        Directory for the parquet files.
    cache
        Directory for the raw downloads and their .meta.json sidecars (untrusted data, only polars reads it).
    force
        Ignore the cache sidecar and download again even if the server says it is unchanged.

    A failed file (HTTP, network, invariant, parse) is reported and skipped; the exit status is 1 if any failed.
    A 403 (or a 429/503 that outlives every retry) refuses the client, not one file, so it stops the whole run.
    """
    todo: Sequence[OeTable | DataFile] = [n for n in names if is_table(n, OE)] or OE.defaults
    if failed := _fetch_report(OE, todo, out=out, cache=cache, force=force):
        sys.exit(f"{len(failed)} of {len(todo)} files failed: {', '.join(failed)}")


def _check_oe_id(type_: type[object], value: str) -> None:
    """cyclopts validator: turns a malformed id into a usage error instead of a traceback."""
    oews.parse_series_id(value)


def oews_inspect(series_id: Annotated[str, Parameter(validator=_check_oe_id)], *, raw: Path = RAW) -> None:
    """Decode a series_id offline, then show its rows and labels from any parquet files already in RAW.

    Parameters
    ----------
    series_id
        A 25-character OEWS series id, e.g. OEUM001018000000000000001.
    raw
        Directory written by ``fetch``.
    """
    oews.parse_series_id(series_id)  # raises on a malformed id even when called directly, not via the validator
    _inspect(OE, series_id, raw)


for _app in (app, oews_app):
    _app.command(oews_discover, name="discover")
    _app.command(oews_fetch, name="fetch")
    _app.command(oews_inspect, name="inspect")


# --------------------------------------------------------------------------------------------------------------------
# ces
# --------------------------------------------------------------------------------------------------------------------


@ces_app.command(name="discover")
def ces_discover(*, db: Annotated[tuple[CesDb, ...], Parameter(negative=())] = ("ce", "sm")) -> None:
    """List the files in /pub/time.series/ce/ and /sm/ with their kind (table / data / doc / unknown), size and mtime.

    Parameters
    ----------
    db
        Which databases to list (repeat the flag for both).

    A failed listing is reported on stderr and the other still runs (unless the host refused the client); the exit
    status is 1 if any failed.
    """
    listers: dict[CesDb, Callable[[], list[ListingEntry]]] = {"ce": lambda: discover(CE), "sm": lambda: discover(SM)}
    _discover_report([(d, listers[d]) for d in dict.fromkeys(db)])


def _check_ces_name(type_: type[object], value: str) -> None:
    """cyclopts validator: a fixed ce/sm table or a ce.data.*/sm.data.* name, else a usage error."""
    if not (is_table(value, CE) or is_table(value, SM)):
        raise ValueError(
            f"not a ce or sm file: expected one of {', '.join((*CE.schemas, *SM.schemas))}, ce.data.<name> or "
            "sm.data.<name>"
        )


@ces_app.command(name="fetch")
def ces_fetch(
    *names: Annotated[str, Parameter(validator=_check_ces_name)],
    db: Annotated[tuple[CesDb, ...], Parameter(negative=())] = ("ce", "sm"),
    out: Path = RAW,
    cache_root: Path = CACHE_ROOT,
    force: bool = False,
) -> None:
    """Download each file (conditionally, sequentially) and convert it to OUT/NAME.parquet.

    Parameters
    ----------
    names
        BLS file names: a fixed table (ce.series, sm.area, ...) or any ce.data.* / sm.data.* file as `ces discover`
        lists it; each goes to its own database. Defaults to every mapping file, the series file and the `All*`
        data file (ce.data.0.AllCESSeries, sm.data.1.AllData) of each database in --db; every other data file is a
        subset of its `All*` file. A data file is validated by name pattern only, so a misspelt one fails at fetch
        time with HTTP 404.
    db
        Databases whose defaults to fetch when no names are given (repeat the flag for both).
    out
        Directory for the parquet files.
    cache_root
        Raw downloads and their .meta.json sidecars go to CACHE_ROOT/ce and CACHE_ROOT/sm (untrusted data).
    force
        Ignore the cache sidecar and download again even if the server says it is unchanged.

    A failed file (HTTP, network, invariant, parse) is reported and skipped; the exit status is 1 if any failed.
    A 403 (or a 429/503 that outlives every retry) refuses the client, not one file, so it stops both databases.
    """
    ce_names: Sequence[CeTable | DataFile] = (
        [n for n in names if is_table(n, CE)] if names else CE.defaults if "ce" in db else ()
    )
    sm_names: Sequence[SmTable | DataFile] = (
        [n for n in names if is_table(n, SM)] if names else SM.defaults if "sm" in db else ()
    )
    failed: list[str] = [
        *_fetch_report(CE, ce_names, out=out, cache=cache_root / CE.prefix, force=force, later=sm_names),
        *_fetch_report(SM, sm_names, out=out, cache=cache_root / SM.prefix, force=force),
    ]
    if failed:
        sys.exit(f"{len(failed)} of {len(ce_names) + len(sm_names)} files failed: {', '.join(failed)}")


def _check_ces_id(type_: type[object], value: str) -> None:
    """cyclopts validator: turns a malformed id into a usage error instead of a traceback."""
    ces.parse_series_id(value)


@ces_app.command(name="inspect")
def ces_inspect(series_id: Annotated[str, Parameter(validator=_check_ces_id)], *, raw: Path = RAW) -> None:
    """Decode a CES series_id offline, then show its rows and labels from any parquet files already in RAW.

    Parameters
    ----------
    series_id
        A 13-character national id (CES0000000001) or a 20-character state/metro id (SMS01000000000000001).
    raw
        Directory written by ``fetch``.
    """
    match ces.parse_series_id(series_id):
        case CeSeriesId():
            _inspect(CE, series_id, raw)
        case SmSeriesId():
            _inspect(SM, series_id, raw)
