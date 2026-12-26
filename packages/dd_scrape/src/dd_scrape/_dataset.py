"""What a command is, what a dataset is, and the app that a source's datasets make.

A ``DucklakeCommand[D, R]`` is given a ``D`` and gives ``R``s. One command depends on another by
requiring what it gives, and pyrefly refuses a pair that does not fit:

    a dataset of files:  download: Run -> RawFile    land: RawFile -> Landed
    a crawl:             download: Run -> Run        land: Run -> Landed

``then`` makes one command of two such: ``scrape`` is ``then(download, land)``. A ``Dataset`` holds
a dataset's commands, and ``source`` makes those of all of a source's its child app of
``dd-scrape``.

Each command of the app is a DBOS step named by where it is, ``bls.ces.scrape``; but ``discover``
yields as it asks, which no workflow can record.
"""

import os
import shlex
import sys
from collections.abc import Callable, Iterable, Iterator, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Final, Literal, NamedTuple, Protocol

import duckdb
from loguru import logger

import dd_flock
from dd_flock import lakes
from dd_scrape._run import CACHE_ROOT, FAILURES, Landed, Listed, RawFile, Run, refused, told
from duckdata import SOURCED_AT, open_lake, tables
from duckdata.registry import KnownDatasetName, SourceName, table
from duckify import App, Parameter

type Requires = Run | RawFile
"""What a command can need: what is asked of a dataset, or a file downloaded."""
type Result = Listed | Run | RawFile | Landed
"""What a command can give. A crawl's download gives the ``Run`` whose directory holds it."""


class DucklakeCommand[D: Requires, R: Result](Protocol):
    """One command of a dataset; any function of these types is one."""

    def __call__(self, needs: D, /) -> Iterable[R]: ...


def then[D: Requires, H: Requires, R: Result](
    first: DucklakeCommand[D, H], second: DucklakeCommand[H, R]
) -> DucklakeCommand[D, R]:
    """``second`` of each thing that ``first`` gives."""

    def both(needs: D, /) -> Iterator[R]:
        for held in first(needs):
            yield from second(held)

    return both


def whole(run: Run, /) -> list[Run]:
    """``Dataset.parts`` of a crawl, which lands all at once: the one part."""
    return [run]


def unnamed(token: str, /) -> None:
    """``Dataset.check`` where there is no part to name."""
    raise ValueError(token)


class Dataset(NamedTuple):
    """A dataset's commands, and what is known of it before anything is asked of its source."""

    key: KnownDatasetName
    about: str
    """What it is and what a whole scrape costs, for ``--help``."""
    download: DucklakeCommand[Run, RawFile | Run]
    """Into ``run.dir``; gives nothing where there is nothing new. A crawl does not ask again for
    what the directory holds."""
    scrape: DucklakeCommand[Run, Landed]
    """``then(download, land)``."""
    land: DucklakeCommand[RawFile, Landed] | None = None
    """One file, in one transaction, beside what the lake holds. ``None`` for a crawl: a run
    directory does not say whether its crawl ended, and one cut short must not land as if whole, so
    ``scrape --resume`` asks for what is missing first."""
    discover: DucklakeCommand[Run, Listed] | None = None
    """Every file the source publishes, as it is asked; ``None`` where it publishes no list."""
    parts: DucklakeCommand[Run, Run] = whole
    """A run of each part of the run's subset, in the order to scrape: what can fail alone and the
    next still run. The one place before ``download`` that may ask the source what it publishes."""
    check: Callable[[str], object] = unnamed
    """A token that ``grammar`` does not admit is its ``ValueError``; offline, called first."""
    grammar: str = ""
    """What the tokens of a subset are, for ``--help``; empty where it is only scraped whole."""
    compares: bool = True
    """Whether it has ``--if-changed``: can tell what the lake holds already."""
    clean: bool = True
    """Whether it has clean tables of its own, ``lake.data.<key>``, for ``pull clean``."""
    env: tuple[str, ...] = ()
    """The environment variables it cannot run without."""
    stops: bool = False
    """The first failure ends the dataset's run, whatever it was."""


class ScrapeError(Exception):
    """A source or the lake failed a command, in the words ``dd_scrape.cli.main`` prints.

    Whatever else a command raises, it raised before it asked any source for anything.
    """


def source(name: SourceName, about: str, *datasets: Dataset) -> App:
    """The app of a source: its own commands, and a child app for each dataset, in scrape order."""
    app = commands(name, about, datasets)
    for at, d in enumerate(datasets):
        takes = (
            f"{'--if-changed or ' * d.compares}--from-scratch{', --resume' * (d.land is None)}. "
            f"Subset: {d.grammar or 'none, scraped whole'}.{' Raw only.' * (not d.clean)}"
        )
        child = commands(d.key, f"{d.about}.\n\nTakes {takes}", [d])
        child.sort_key = at
        app.command(child)
    return app


def commands(scope: SourceName | KnownDatasetName, about: str, datasets: Sequence[Dataset]) -> App:
    """The commands of ``scope``: a source, or the one dataset of ``datasets``."""
    app = App(name=scope.rpartition(".")[2], help=about)
    one: Final = "." in scope

    def extraction(command: Literal["scrape", "download"], says: str) -> None:
        """``drive`` as a command: a ``scrape`` and a ``download`` take the same."""
        usage = [
            "Usage: dd-scrape",
            *scope.split("."),
            command,
            "(--from-scratch|--if-changed)"
            if all(d.compares for d in datasets)
            else "--from-scratch",
            *["[SUBSET...]"] * (one and any(d.grammar for d in datasets)),
            *["[--resume]"] * all(d.land is None for d in datasets),
            "[--cache PATH]",
        ]

        @app.command(
            name=command,
            help=says,
            usage=" ".join(usage),
            result_action="sys_exit_zero",  # it has printed what it gives
            step={"name": f"{scope}.{command}"},
        )
        def extract(
            *subset: Annotated[
                str,
                Parameter(
                    show=one,
                    help="Parts of the dataset, as its own --help spells them. Default: all of it.",
                ),
            ],
            if_changed: Annotated[
                bool,
                Parameter(
                    name="--if-changed",
                    negative="--from-scratch",
                    allow_repeating=False,
                    help="Exactly one of the two. --if-changed leaves out what the lake holds "
                    "already, as well as the source lets it tell, and needs the dataset's raw "
                    "files on this machine (pull raw). --from-scratch takes everything asked for "
                    "and needs none of them: what the lake holds lands again, as the newer landing "
                    "that readers take.",
                ),
            ],
            resume: Annotated[
                bool,
                Parameter(
                    help="Continue a crawl's latest run rather than start one: what it holds is "
                    "not asked for again. Never one still running."
                ),
            ] = False,
            cache: Annotated[
                Path,
                Parameter(
                    help="Where downloads are kept: CACHE/raw/SOURCE/DATASET/TIMESTAMP/, the run's "
                    "dd_sourced_at."
                ),
            ] = CACHE_ROOT,
        ) -> list[Result]:
            if subset and not one:
                raise ValueError(f"{scope} takes no subset: name one of its datasets first")
            return drive(
                command, datasets, subset, if_changed=if_changed, resume=resume, cache=cache
            )

    extraction(
        "scrape",
        "Scrape the dataset, or a subset of it, and add it to the raw layer.\n\n"
        "A file, or a whole crawl, lands in one transaction or not at all. One line on stdout per "
        "table it landed in; progress and failures are on stderr. A file that fails does not keep "
        "the next from running, unless the source refused us.\n\n"
        "Exit status: 0 when everything landed or was nothing new; 1 when any failed, with the "
        "command that scrapes what is left; 130 after Ctrl-C, with the same; 2 when nothing was "
        "asked of any source (a wrong argument, a key not set, a lake not migrated, or files "
        "--if-changed must read and this machine lacks)."
        if one
        else "Scrape every dataset of the source, in order, as one run: one dd_sourced_at.\n\n"
        "Each as its own scrape does it, with the same exit status. A refusal ends them all.",
    )
    if one:
        extraction(
            "download",
            "Download the dataset, or a subset of it, and land nothing.\n\n"
            "Prints what it holds: the path of each file, which land takes, or the run directory "
            "of a crawl, which scrape --resume lands. Checks, failures and exit status are "
            "scrape's.",
        )

    @app.command(step={"name": f"{scope}.pull"})
    def pull(
        layer: Annotated[
            Literal["raw", "clean"],
            Parameter(help="raw, as scraped, or clean, the tables built from it."),
        ],
        /,
    ) -> None:
        """Download the lake files this machine lacks, as published.

        Exit status: 0 when every file is here; 1 when any is not, run it again for the rest; 2 for
        a wrong argument.
        """
        if layer == "clean" and not any(d.clean for d in datasets):
            raise ValueError(f"{scope} is raw only: it has no clean tables")
        try:
            dd_flock.pull(f"lake.{'data' if layer == 'clean' else layer}.{scope}")
        except (OSError, ValueError, duckdb.Error) as e:
            raise ScrapeError(f"dd-scrape: {e}") from e

    if listings := [(d, d.discover) for d in datasets if d.discover]:

        @app.command(step={"name": f"{scope}.discover"})
        def discover() -> Iterator[Listed]:
            """List what the source publishes: each file's name, size, Last-Modified and what it is.

            Lands nothing. A name listed is a subset token of its dataset's scrape and download,
            unless it is noted doc or unknown. A dataset that fails does not keep the next from
            being listed, unless the source refused us.
            """
            for d, _ in listings:
                keyed(d)
            failed: list[str] = []
            for d, listing in listings:
                try:
                    yield from listing(Run(d.key, datetime.now(UTC)))
                except FAILURES as e:
                    failed.append(f"dd-scrape: {d.key}: {told(e)}")
                    if refused(e):
                        break
            if failed:
                raise ScrapeError("\n".join(failed))

    check, land = datasets[0].check, datasets[0].land
    if one and land is not None:

        @app.command(name="land", step={"name": f"{scope}.land"})
        def landing(path: str, /) -> list[Landed]:
            """Add one downloaded file to the raw layer, under the run and upload its path names.

            In one transaction or not at all; a run lands a file once.

            Parameters
            ----------
            path
                One that download printed: CACHE/raw/SOURCE/DATASET/TIMESTAMP/NAME_TIMESTAMP.gz.
            """
            raw = RawFile.read(path)
            if raw.run.dataset != scope:
                raise ValueError(f"{raw} is of {raw.run.dataset}, not {scope}")
            check(raw.name)
            try:
                return [*land(raw)]
            except FAILURES as e:
                raise ScrapeError(f"dd-scrape: {raw.name}: {told(e)}") from e

    return app


def keyed(d: Dataset) -> None:
    """A ``ValueError`` unless each variable of ``d.env`` is set."""
    if unset := [name for name in d.env if not os.environ.get(name)]:
        raise ValueError(f"{d.key} needs {' and '.join(unset)} (.env)")


def checked(
    datasets: Sequence[Dataset],
    subset: tuple[str, ...] = (),
    *,
    if_changed: bool,
    resume: bool = False,
    cache: Path = CACHE_ROOT,
) -> list[Run]:
    """The run of each dataset, once nothing is left that a request would find out too late.

    ``ValueError``, ``FileNotFoundError`` or ``duckdb.Error``, no source asked: a mode, a token or
    ``--resume`` the dataset does not take, a key not set, a lake not migrated, lake files that
    ``--if-changed`` reads and this machine lacks, a run that has landed, or a clock behind the
    lake.
    """
    now: datetime = datetime.now(UTC).replace(microsecond=0)
    runs: list[Run] = []
    for d in datasets:
        if if_changed and not d.compares:
            other = ", or name another dataset" * (len(datasets) > 1)
            raise ValueError(f"{d.key} has no --if-changed: scrape it --from-scratch{other}")
        for token in subset:
            try:
                d.check(token)
            except ValueError as e:
                raise ValueError(
                    f"{d.key} has no subset {token!r}: {d.grammar or 'scraped whole'}"
                ) from e
        if resume and d.land is not None:
            raise ValueError(f"{d.key} has no --resume: run it again without")
        keyed(d)
        run = Run(d.key, now, cache, subset, if_changed)
        if resume:  # the last started, in either mode
            if not (last := max((p.name for p in run.dir.parent.glob("*T*Z")), default="")):
                raise ValueError(f"no run to resume under {run.dir.parent}")
            run = run._replace(sourced_at=Run.read(run.dir.with_name(last)).sourced_at)
        runs.append(run)
    with open_lake() as con:
        for d, run in zip(datasets, runs, strict=True):
            stamp = f"{run.sourced_at:%Y-%m-%dT%H:%M:%SZ}"
            names = tables(con, "raw", d.key)  # its CatalogException: the lake is not migrated
            for name in names if d.land is None else ():
                # a crawl is current by its stamp alone; neither query opens the file of another run
                target = table("raw", d.key, name)
                clash, problem = (
                    (
                        f"from {target} where {SOURCED_AT} = ? limit 1",
                        f"{d.key}: the latest run, {stamp}, has landed: scrape without --resume",
                    )
                    if resume
                    else (
                        f"from (select max({SOURCED_AT}) as last from {target}) where last >= ?",  # noqa: S608
                        f"{target} holds a run later than {stamp}, this clock's now",
                    )
                )
                if con.execute(clash, [run.sourced_at]).fetchall():
                    raise ValueError(problem)
        if if_changed:
            lakes.require(con, *(f"lake.raw.{d.key}" for d in datasets))
    return runs


def drive(
    command: Literal["scrape", "download"],
    datasets: Sequence[Dataset],
    subset: tuple[str, ...] = (),
    *,
    if_changed: bool,
    resume: bool = False,
    cache: Path = CACHE_ROOT,
) -> list[Result]:
    """Run ``command`` on the parts of each of ``datasets``, one stamp for all; print what it gives.

    A part that fails leaves the next to run, unless its dataset ``stops``; a refusal or Ctrl-C ends
    them all. Then a ``ScrapeError``, or that ``KeyboardInterrupt``, with the ``command`` for what
    is left of each dataset. ``subset`` is what was asked of the one dataset, if anything was.
    """
    runs = checked(datasets, subset, if_changed=if_changed, resume=resume, cache=cache)
    mode: Final = "--if-changed" if if_changed else "--from-scratch"
    gave, left = list[Result](), list[str]()
    halt: BaseException | None = None  # the refusal or Ctrl-C that ended the whole run
    for d, run in zip(datasets, runs, strict=True):
        work: DucklakeCommand[Run, Result] = d.scrape if command == "scrape" else d.download
        parts, rest, failed = list[Run](), list[Run](), list[Run]()
        began, stopped = resume, halt is not None
        label: str = d.key
        try:
            if halt is None:
                if not (parts := [*d.parts(run)]):
                    raise LookupError("the source lists no file to scrape")
                rest = [*parts]
                run.dir.mkdir(parents=True, exist_ok=resume)  # no two runs in a second
                began = True
                logger.info(f"{d.key}: {len(parts)} to {command} into {run}")
            for part in parts:
                label = d.key if d.land is None else " ".join(part.subset)
                try:
                    given = [*work(part)]
                except FAILURES as e:
                    if d.stops or refused(e):
                        raise
                    logger.error(f"{label}: {told(e)}")
                    failed.append(part)
                else:
                    if command == "download":  # stdout is paths and nothing else, for land to take
                        logger.info(f"{label}: {len(given) or 'nothing new'}")
                    for one in given or ("nothing new",) * (command == "scrape"):
                        print(f"{label:<32} {one}" if command == "scrape" else one, flush=True)
                    gave += given
                rest.remove(part)
        except (*FAILURES, KeyboardInterrupt) as e:
            logger.error(f"{label}: {told(e)}")
            stopped = True
            halt = e if refused(e) or isinstance(e, KeyboardInterrupt) else None
        if stopped or failed:
            undone = [*failed, *rest]
            some = not if_changed and len(undone) < len(parts)
            left.append(
                shlex.join(
                    [
                        "just",
                        *["staged"] * bool(os.environ.get("DD_FLOCK_STAGE_PROJECT")),
                        command,
                        mode,
                        *d.key.split("."),
                        *([name for part in undone for name in part.subset] if some else subset),
                        *["--resume"] * (d.land is None and began),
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
    return gave
