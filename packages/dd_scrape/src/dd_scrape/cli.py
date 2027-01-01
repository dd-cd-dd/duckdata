"""``dd-scrape``: every dataset it scrapes, and the commands that work over them.

``DATASETS`` is the one list. A dataset's module says what its tasks are and how one is scraped;
which are chosen, what is checked before the first request, the run directory, the output, what
stops a run and what to type after a failure are here, the same for all.
"""

import os
import shlex
import sys
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Final, Literal

import duckdb
from loguru import logger

import dd_flock
from dd_flock import lakes
from dd_scrape._run import CACHE_ROOT, FAILURES, Dataset, Landed, Mode, Run, Task, refused, told
from dd_scrape.bls import ces, oews, qcew
from dd_scrape.fanniemae import sflp
from dd_scrape.ffiec import hmda
from dd_scrape.fred import catalog, series
from dd_scrape.gleif import code_lists, golden_copy
from dd_scrape.house import disbursement_scans as house_disbursement_scans
from dd_scrape.house import disbursements as house_disbursements
from dd_scrape.house import financial_disclosures as house_financial_disclosures
from dd_scrape.house import foreign_travel as house_foreign_travel
from dd_scrape.house import gift_travel as house_gift_travel
from dd_scrape.house import lobbying_disclosures as house_lobbying_disclosures
from dd_scrape.house import members as house_members
from dd_scrape.house import post_employment as house_post_employment
from dd_scrape.house import printed_financial_disclosures as house_printed_financial_disclosures
from dd_scrape.orcl import rcl
from dd_scrape.senate import disbursements as senate_disbursements
from dd_scrape.senate import financial_disclosures as senate_financial_disclosures
from dd_scrape.senate import gift_travel as senate_gift_travel
from dd_scrape.senate import lobbying_disclosures as senate_lobbying_disclosures
from dd_scrape.senate import members as senate_members
from dd_scrape.senate import post_employment as senate_post_employment
from dd_scrape.ukec import pef
from duckdata import SOURCED_AT, open_lake, tables, unit_key
from duckdata.registry import KnownDatasetName, SourceName, table
from duckify import App, Parameter

DATASETS: Final[Mapping[KnownDatasetName, Dataset]] = {
    "bls.oews": oews.DATASET,
    "bls.ces": ces.NATIONAL,
    "bls.sae": ces.STATE,
    "bls.qcew": qcew.DATASET,
    "fanniemae.sflp": sflp.DATASET,
    "ffiec.hmda": hmda.DATASET,
    "fred.catalog": catalog.DATASET,
    "fred.series": series.DATASET,
    "gleif.golden_copy": golden_copy.DATASET,
    "gleif.code_lists": code_lists.DATASET,
    "house.financial_disclosures": house_financial_disclosures.DATASET,
    "senate.financial_disclosures": senate_financial_disclosures.DATASET,
    "house.gift_travel": house_gift_travel.DATASET,
    "senate.gift_travel": senate_gift_travel.DATASET,
    "house.lobbying_disclosures": house_lobbying_disclosures.DATASET,
    "house.disbursements": house_disbursements.DATASET,
    "house.members": house_members.DATASET,
    "senate.members": senate_members.DATASET,
    "house.post_employment": house_post_employment.DATASET,
    "senate.post_employment": senate_post_employment.DATASET,
    "house.foreign_travel": house_foreign_travel.DATASET,
    "senate.lobbying_disclosures": senate_lobbying_disclosures.DATASET,
    "house.disbursement_scans": house_disbursement_scans.DATASET,
    "house.printed_financial_disclosures": house_printed_financial_disclosures.DATASET,
    "senate.disbursements": senate_disbursements.DATASET,
    "orcl.rcl": rcl.DATASET,
    "ukec.pef": pef.DATASET,
}
"""In the order a source's datasets are scraped."""

app: Final = App(
    name="dd-scrape",
    help="Scrape external data into the lake's raw layer, lake.raw.SOURCE.DATASET, typed close to "
    "how it is published, and download lake files already published. A landing is only ever added "
    "beside what the lake holds; readers take the current one (duckdata.current). Run from the "
    "repo root on a migrated lake.",
    default_parameter=Parameter(negative_iterable=(), negative_bool=()),
    result_action="sys_exit",  # what a command returns is for its caller, not for stdout
)
_ONE_MODE: Final = Parameter(group="Mode: exactly one", show_default=False)
_ALL: Final = Parameter(show_default=False)


class ScrapeError(Exception):
    """A source or the lake failed a command, in the words ``main`` prints.

    Whatever else a command raises, it raised before it asked any source for anything.
    """


def main(*argv: str) -> None:
    """The ``dd-scrape`` script: ``app``, what a command raises made a message and a status."""
    try:
        app(argv or None)
    except ScrapeError as e:
        print(e, file=sys.stderr)
        sys.exit(1)
    except (OSError, ValueError, duckdb.Error) as e:
        print(f"dd-scrape: {e}", file=sys.stderr)
        sys.exit(2)


def chosen(source: SourceName, dataset: str) -> dict[KnownDatasetName, Dataset]:
    """``source``'s dataset of that name, or all of them for ``""``; else a ``ValueError``."""
    of = {key: d for key, d in DATASETS.items() if key.startswith(f"{source}.")}
    if one := {key: d for key, d in of.items() if dataset in ("", key.partition(".")[2])}:
        return one
    names = ", ".join(key.partition(".")[2] for key in of)
    raise ValueError(f"{source} has no dataset {dataset!r}: {names}")


def checked(
    chosen: Mapping[KnownDatasetName, Dataset],
    subset: tuple[str, ...],
    mode: Mode,
    cache: Path,
    *,
    resume: bool,
) -> dict[KnownDatasetName, Run]:
    """The run of each dataset, once nothing is left that a request would find out too late.

    ``ValueError``, ``FileNotFoundError`` or ``duckdb.Error``, no source asked: a mode, a token or
    ``--resume`` the dataset does not take, a key not set, a lake not migrated, lake files that
    this machine lacks and ``if-changed`` reads, or a scrape of documents in either mode, a run that
    has landed, or a clock behind the lake.
    """
    now: datetime = datetime.now(UTC).replace(microsecond=0)
    runs: dict[KnownDatasetName, Run] = {}
    for key, d in chosen.items():
        if mode not in d.modes:
            other = ", or name another dataset" * (len(chosen) > 1)
            raise ValueError(f"{key} has no --{mode}: scrape it --{d.modes[0]}{other}")
        for token in subset:
            if d.subset is None:
                raise ValueError(f"{key} is scraped whole: it takes no subset")
            try:
                d.subset.check(token)
            except ValueError as e:
                raise ValueError(f"{key} has no subset {token!r}: {d.subset.grammar}") from e
        if d.subset is not None and d.subset.one and len(subset) > 1:
            raise ValueError(
                f"{key} takes one subset a run: scrape each of the {len(subset)} alone"
            )
        if resume and not d.resumes:
            raise ValueError(f"{key} has no --resume: run it again without")
        if unset := [name for name in d.env if not os.environ.get(name)]:
            raise ValueError(f"{key} needs {' and '.join(unset)} (.env)")
        runs[key] = Run.latest(key, cache) if resume else Run(now, cache)
    with open_lake() as con:
        for key, run in runs.items():
            stamp = f"{run.sourced_at:%Y-%m-%dT%H:%M:%SZ}"
            names = tables(con, "raw", key)  # its CatalogException: the lake is not migrated
            if "documents" in names:
                lakes.require(con, table("raw", key, "documents"))
            for name in names if chosen[key].resumes else ():
                # a crawl is current by its stamp alone; neither query opens the file of another run
                if resume and "documents" in names:
                    continue  # lands in several transactions: tasks leave out those committed
                target = table("raw", key, name)
                if resume and unit_key(target) == ("filename",):
                    continue  # lands file by file: its tasks leave out those committed
                clash, problem = (
                    (
                        f"from {target} where {SOURCED_AT} = ? limit 1",
                        f"{key}: the latest run, {stamp}, has landed: scrape without --resume",
                    )
                    if resume
                    else (
                        f"from (select max({SOURCED_AT}) as last from {target}) where last >= ?",  # noqa: S608
                        f"{target} holds a run later than {stamp}, this clock's now",
                    )
                )
                if con.execute(clash, [run.sourced_at]).fetchall():
                    raise ValueError(problem)
        if mode == "if-changed":
            lakes.require(con, *(f"lake.raw.{key}" for key in runs))
    return runs


def fresh(dataset: str) -> list[str]:
    """The BLS files ``scrape --if-changed`` would land, as its subset names them; lands nothing."""
    datasets = chosen("bls", dataset)
    checked(datasets, (), "if-changed", CACHE_ROOT, resume=False)
    try:
        return [task.name for d in datasets.values() for task in d.tasks(()) if task.fresh()]
    except FAILURES as e:
        raise ScrapeError(told(e)) from e  # an HTTPError does not pickle, so no step records it


@app.command(usage="Usage: dd-scrape pull (raw|clean) SOURCE [DATASET]")
def pull(
    layer: Literal["raw", "clean"], source: SourceName, dataset: Annotated[str, _ALL] = "", /
) -> None:
    """Download the lake files this machine lacks, as published: lake.raw, or lake.data for clean.

    Exit status: 0 when every file is here; 1 when any is not, run it again for the rest; 2 for a
    wrong argument.

    Parameters
    ----------
    layer
        raw, as scraped, or clean, the tables built from it.
    source
        Who publishes it.
    dataset
        One of the source's datasets. Default: all of them.
    """
    scope: str = f"{source}.{dataset}".rstrip(".")
    datasets = chosen(source, dataset)
    if layer == "clean" and not any(d.clean for d in datasets.values()):
        raise ValueError(f"{scope} is raw only: it has no clean tables")
    try:
        dd_flock.pull(f"lake.{'data' if layer == 'clean' else layer}.{scope}")
    except (OSError, ValueError, duckdb.Error) as e:
        raise ScrapeError(f"dd-scrape: {e}") from e


@app.command(
    usage="Usage: dd-scrape scrape (--from-scratch|--if-changed)\n"
    "       SOURCE [DATASET [SUBSET...]] [--resume] [--cache PATH]",
    help_epilogue="Datasets:\n\n"
    + "\n".join(
        f"- **{key.replace('.', ' ')}** {' '.join(f'`--{mode}`' for mode in d.modes)}"
        f"{' `--resume`' * d.resumes}: {d.about}. Subset: "
        f"{d.subset.grammar if d.subset else 'none, scraped whole'}.{' Raw only.' * (not d.clean)}"
        for key, d in DATASETS.items()
    ),
)
def scrape(
    source: SourceName,
    dataset: Annotated[str, _ALL] = "",
    /,
    *subset: str,
    from_scratch: Annotated[bool, _ONE_MODE] = False,
    if_changed: Annotated[bool, _ONE_MODE] = False,
    resume: bool = False,
    cache: Path = CACHE_ROOT,
) -> list[Landed]:
    """Scrape a source, one of its datasets or a subset of one, and add it to the raw layer.

    A file, or a whole crawl, lands in one transaction or not at all. One line on stdout per table
    it landed in; progress and failures are on stderr. A file that fails does not keep the next
    from running, unless the source refused us.

    Exit status: 0 when everything landed or was nothing new; 1 when any failed, with the command
    that scrapes what is left; 130 after Ctrl-C, with the same; 2 when nothing was asked of any
    source (a wrong argument, a key not set, a lake not migrated, or files that must be read and
    this machine lacks).

    Parameters
    ----------
    source
        Who publishes it.
    dataset
        One of the source's datasets, listed below. Default: all of them, in that order.
    subset
        Parts of the dataset, as its line below spells them. Default: all of it.
    from_scratch
        Land everything asked for. The lake's files need not be on this machine. What the lake
        holds already lands again, as the newer landing that readers take. But a document (a PDF,
        a page image) lands only if new or changed, and those held must be on this machine.
    if_changed
        Leave out what the lake holds already, as well as the source lets it tell. Needs the
        dataset's raw files on this machine (dd-scrape pull raw SOURCE DATASET).
    resume
        Continue a crawl's latest run rather than start one: what it holds is not asked for again.
        Never one still running.
    cache
        Where downloads are kept: CACHE/raw/SOURCE/DATASET/TIMESTAMP/, the run's dd_sourced_at.
    """
    if from_scratch == if_changed:
        raise ValueError("scrape needs exactly one of --from-scratch and --if-changed")
    mode: Mode = "from-scratch" if from_scratch else "if-changed"
    datasets = chosen(source, dataset)
    runs = checked(datasets, subset, mode, cache, resume=resume)
    landed, left = list[Landed](), list[str]()
    halt: BaseException | None = None  # the refusal or Ctrl-C that ended the whole run
    for key, d in datasets.items():
        run, tasks, todo, failed = runs[key], list[Task](), list[Task](), list[str]()
        began, stopped = resume, halt is not None
        try:
            if halt is None:
                if not (tasks := list(d.tasks(subset))):
                    raise LookupError("the source lists no file to scrape")
                todo = [*tasks]
                run.dir(key).mkdir(parents=True, exist_ok=resume)  # no two runs in a second
                began = True
                logger.info(f"{key}: {len(tasks)} to scrape into {run.dir(key)}")
            for task in tasks:
                label: str = task.name or key
                try:
                    added = task.scrape(run, mode)
                except FAILURES as e:
                    if d.stops or refused(e):
                        raise
                    logger.error(f"{label}: {told(e)}")
                    failed.append(task.name)
                else:
                    for target, rows in added:
                        print(f"{label:<32} {rows:>13,} rows -> {target}", flush=True)
                    if not added:
                        print(f"{label:<32} nothing new", flush=True)
                    landed += added
                todo.remove(task)
        except (*FAILURES, KeyboardInterrupt) as e:
            logger.error(f"{(todo[0].name if todo else '') or key}: {told(e)}")
            stopped = True
            halt = e if refused(e) or isinstance(e, KeyboardInterrupt) else None
        if stopped or failed:
            rest = [*failed, *(t.name for t in todo)]
            left.append(
                shlex.join(
                    [
                        "just",
                        *["staged"] * bool(os.environ.get("DD_FLOCK_STAGE_PROJECT")),
                        "scrape",
                        f"--{mode}",
                        *key.split("."),
                        *(rest if mode == "from-scratch" and len(rest) < len(tasks) else subset),
                        *["--resume"] * (d.resumes and began),
                        *["--cache", str(cache)] * (cache != CACHE_ROOT),
                    ]
                )
            )
    if isinstance(halt, KeyboardInterrupt):
        print("\n  ".join(["interrupted; what is left:", *left]), file=sys.stderr)
        raise halt  # cyclopts exits 130
    if left:
        when = "once its cause is fixed, " * (halt is not None)
        raise ScrapeError("\n  ".join([f"failed; {when}what is left:", *left]))
    return landed


@app.command(usage="Usage: dd-scrape discover SOURCE [DATASET]")
def discover(source: SourceName, dataset: Annotated[str, _ALL] = "", /) -> int:
    """List what a source publishes: each file's name, size and date, and what it is.

    Lands nothing. A name listed is a subset token of scrape. The date is the file's Last-Modified;
    the Golden Copy's lines are a publish each, dated by its cut-off.

    Parameters
    ----------
    source
        Who publishes it.
    dataset
        One of the source's datasets. Default: all of them that can be listed.
    """
    datasets = chosen(source, dataset)
    listed = {key: d.discover for key, d in datasets.items() if d.discover}
    if not listed:
        raise ValueError(f"{', '.join(datasets)}: there is no list of files, only a crawl")
    for key in listed:
        if unset := [name for name in datasets[key].env if not os.environ.get(name)]:
            raise ValueError(f"{key} needs {' and '.join(unset)} (.env)")
    failed = 0
    for key, files in listed.items():
        try:
            for f in files():
                print(f"{f.name:<45} {f.size:>15,} B  {f.modified:%Y-%m-%dT%H:%M:%SZ}  {f.note}")
        except FAILURES as e:
            logger.error(f"{key}: {e!r}")
            failed = 1
            if refused(e):
                break
    return failed
