"""What a dataset is, and the generics that make its commands: shared by every source.

A dataset is an object that has the members of the protocol ``Dataset[Part, Held]``: of a class of
its own, or a ``Whole`` (a crawl of everything) or a BLS ``TimeSeries``. None of these classes
derives from another. pyrefly holds the members together by the two type parameters, each what one
command gives and the next takes:

    parts(subset) -> Part        download(Part, Run) -> Held        land(Held) -> Landed

``Part`` names what can fail alone and the next still run: a source file, or a crawl of all that was
asked. ``Held`` is what a download leaves on disk: a ``RawFile``, or what a crawl says it holds.

``plan`` joins ``download`` to what takes its ``Held``, and in doing so is the last to know either
type: a ``Plan[Out]`` says only what comes out, so ``drive`` runs those of several datasets as one.
``files`` or ``crawl`` makes a dataset's child app of ``dd-scrape``, and ``source`` a source's.

Each command is a DBOS step named by where it is, ``bls.ces.scrape``; but ``discover`` yields as it
asks, which no workflow can record.
"""

import os
import shlex
import sys
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from datetime import UTC, datetime
from functools import partial
from pathlib import Path
from typing import Annotated, Final, Literal, NamedTuple, Protocol

import duckdb
from loguru import logger

import dd_flock
from dd_flock import lakes
from dd_scrape._run import CACHE_ROOT, FAILURES, Landed, Listed, RawFile, Run, refused, told
from duckdata import SOURCED_AT, open_lake, tables
from duckdata.registry import KnownDatasetName, SourceName, table
from duckify import App, Parameter, Token


@Parameter(name="*")
class Flags(NamedTuple):
    """How to scrape: the flags of ``scrape`` and ``download``, of a dataset or a whole source."""

    if_changed: Annotated[
        bool,
        Parameter(
            name="--if-changed",
            negative="--from-scratch",
            allow_repeating=False,
            help="Exactly one of the two. --if-changed leaves out what the lake holds already, as "
            "well as the source lets it tell, and needs the dataset's raw files on this machine "
            "(pull raw). --from-scratch takes everything asked for and needs none of them: what "
            "the lake holds lands again, as the newer landing that readers take.",
        ),
    ]
    resume: Annotated[
        bool,
        Parameter(
            help="Continue a crawl's latest run rather than start one: what it holds is not asked "
            "for again. Never one still running."
        ),
    ] = False
    cache: Annotated[
        Path,
        Parameter(
            help="Where downloads are kept: CACHE/raw/SOURCE/DATASET/TIMESTAMP/, the run's "
            "dd_sourced_at."
        ),
    ] = CACHE_ROOT


type Layer = Annotated[
    Literal["raw", "clean"],
    Parameter(help="raw, as scraped, or clean, the tables built from it."),
]


class ScrapeError(Exception):
    """A source or the lake failed a command, in the words ``dd_scrape.cli.main`` prints.

    Whatever else a command raises, it raised before it asked any source for anything.
    """


class Facts(NamedTuple):
    """What is known of a dataset before anything is asked of its source."""

    key: KnownDatasetName
    about: str
    """What it is and what a whole scrape costs, for ``--help``."""
    grammar: str = ""
    """What the tokens of a subset are, for ``--help``; empty where it is only scraped whole."""
    compares: bool = True
    """Whether it has ``--if-changed``: can tell what the lake holds already."""
    clean: bool = True
    """Whether ``lake.data`` has tables built from it."""
    env: tuple[str, ...] = ()
    """The environment variables it cannot run without."""
    stops: bool = False
    """The first failure ends the dataset's run, whatever it was."""


class Dataset[Part, Held](Protocol):
    """What a dataset has; its class says so by having it, not by naming this."""

    @property
    def facts(self) -> Facts: ...

    def check(self, token: str, /) -> object:
        """A token outside ``facts.grammar`` is its ``ValueError``; offline, called first."""

    def parts(self, subset: tuple[str, ...], /) -> Mapping[str, Part]:
        """What checked tokens select, all of it for ``()``, in the order to scrape.

        By the token that selects each alone, or ``""`` for a crawl. Of a dataset of files, the one
        place that may ask the source what it publishes.
        """

    def download(self, part: Part, run: Run, /, *, if_changed: bool) -> Held | None:
        """Download ``part`` into ``run.dir``; ``None`` where there is nothing new to land.

        A crawl does not ask again for what ``run.dir`` holds already.
        """

    def land(self, held: Held, /) -> list[Landed]:
        """Land ``held`` whole, in one transaction, beside what the lake holds."""


class Whole(NamedTuple):
    """A ``Dataset[None, Run]``: one crawl of everything, whose run directory is all it holds."""

    facts: Facts
    fetch: Callable[[Run], object]
    """Hold every response in ``run.dir``, asking for none it holds already."""
    sink: Callable[[Run], list[Landed]]

    def check(self, token: str, /) -> None:
        """It has no parts to name."""
        raise ValueError(token)

    def parts(self, _: tuple[str, ...], /) -> dict[str, None]:
        """The one."""
        return {"": None}

    def download(self, _: None, run: Run, /, *, if_changed: bool) -> Run:
        """``fetch``; it cannot tell what changed."""
        if if_changed:
            raise ValueError(f"{self.facts.key} has no --if-changed")
        self.fetch(run)
        return run

    def land(self, held: Run, /) -> list[Landed]:
        """``sink``."""
        return self.sink(held)


class Plan[Out](NamedTuple):
    """What a command does with one dataset, giving ``Out``: a ``Dataset`` without its types."""

    facts: Facts
    check: Callable[[str], object]
    tasks: Callable[[tuple[str, ...], Flags], Mapping[str, Callable[[Run], Sequence[Out]]]]
    """The task of each part of a subset; one gives nothing where there is nothing new."""
    resumes: bool
    """A crawl: ``--resume`` continues its latest run from the responses it holds."""


class Scrape(Protocol):
    """A dataset's ``scrape``, as called from Python."""

    def __call__(self, *subset: str, flags: Flags) -> list[Landed]: ...


class Registered(NamedTuple):
    """A dataset as its source takes it."""

    app: App
    landings: Plan[Landed]
    scrape: Scrape
    discover: Callable[[], Iterable[Listed]] | None = None
    """Every file the source publishes, as it is asked; ``None`` for a crawl, which has no list."""


class Source(NamedTuple):
    """Who publishes the datasets: their child app, and each by its name within it."""

    app: App
    datasets: Mapping[str, Registered]


def plan[Part, Held, Out](
    d: Dataset[Part, Held], then: Callable[[Held], Iterable[Out]], *, resumes: bool
) -> Plan[Out]:
    """``d.download`` of each part, and ``then`` of what it holds."""

    def task(part: Part, flags: Flags, run: Run) -> list[Out]:
        held = d.download(part, run, if_changed=flags.if_changed)
        return [] if held is None else [*then(held)]

    def tasks(subset: tuple[str, ...], flags: Flags) -> dict[str, Callable[[Run], list[Out]]]:
        return {name: partial(task, part, flags) for name, part in d.parts(subset).items()}

    return Plan(d.facts, d.check, tasks, resumes)


def commands[Part, Held](d: Dataset[Part, Held], *, resumes: bool) -> Registered:
    """The commands of every dataset: ``scrape``, ``download`` and ``pull``."""
    facts = d.facts
    downloads = plan(d, lambda held: (held,), resumes=resumes)
    landings = plan(d, d.land, resumes=resumes)
    takes = f"{'--if-changed or ' * facts.compares}--from-scratch{', --resume' * resumes}"
    app = App(
        name=facts.key.partition(".")[2],
        help=f"{facts.about}.\n\nTakes {takes}. Subset: {facts.grammar or 'none, scraped whole'}."
        f"{' Raw only.' * (not facts.clean)}",
    )

    @app.command(
        usage=usage(facts.key, "scrape", [landings]),
        result_action="sys_exit_zero",  # it has printed what it gives
        step={"name": f"{facts.key}.scrape"},
    )
    def scrape(*subset: str, flags: Flags) -> list[Landed]:
        """Scrape the dataset, or a subset of it, and add it to the raw layer.

        A file, or a whole crawl, lands in one transaction or not at all. One line on stdout per
        table it landed in; progress and failures are on stderr. A file that fails does not keep the
        next from running, unless the source refused us.

        Exit status: 0 when everything landed or was nothing new; 1 when any failed, with the
        command that scrapes what is left; 130 after Ctrl-C, with the same; 2 when nothing was asked
        of any source (a wrong argument, a key not set, a lake not migrated, or files --if-changed
        must read and this machine lacks).

        Parameters
        ----------
        subset
            Parts of the dataset, as its own --help spells them. Default: all of it.
        """
        return drive("scrape", [landings], subset, flags)

    @app.command(
        usage=usage(facts.key, "download", [downloads]),
        result_action="sys_exit_zero",
        step={"name": f"{facts.key}.download"},
    )
    def download(*subset: str, flags: Flags) -> list[Held]:
        """Download the dataset, or a subset of it, and land nothing.

        Prints what it holds: the path of each file, which land takes, or the run directory of a
        crawl, which scrape --resume lands. Checks, failures and exit status are scrape's.

        Parameters
        ----------
        subset
            Parts of the dataset, as its own --help spells them. Default: all of it.
        """
        return drive("download", [downloads], subset, flags)

    @app.command(step={"name": f"{facts.key}.pull"})
    def pull(layer: Layer, /) -> None:
        """Download the lake files this machine lacks, as published.

        Exit status: 0 when every file is here; 1 when any is not, run it again for the rest; 2 for
        a wrong argument.
        """
        pulled(facts.key, [facts], layer)

    return Registered(app, landings, scrape)


def crawl[Part, Held](d: Dataset[Part, Held]) -> Registered:
    """The commands of a dataset that lands all at once: every dataset's, with ``--resume``.

    There is no ``land``: a run directory does not say whether its crawl ended, and one cut short
    must not land as if it were whole. ``scrape --resume`` asks for what is missing first.
    """
    return commands(d, resumes=True)


def files[Part](d: Dataset[Part, RawFile], discover: Callable[[], Iterable[Listed]]) -> Registered:
    """The commands of a dataset of files that land one by one: every dataset's, and two more.

    ``land`` takes a path that ``download`` printed, and ``discover`` lists what the function of
    that name gives.
    """
    made = commands(d, resumes=False)._replace(discover=discover)
    key = d.facts.key

    @made.app.command(name="discover", step={"name": f"{key}.discover"})
    def listing() -> Iterator[Listed]:
        """List what the source publishes: each file's name, size and Last-Modified, and what it is.

        Lands nothing. A name listed is a subset token of scrape and download, unless it is noted
        doc or unknown.
        """
        return discovered([made])

    @made.app.command(step={"name": f"{key}.land"})
    def land(
        raw: Annotated[RawFile, Parameter(converter=_raw_file, n_tokens=1, accepts_keys=False)],
        /,
    ) -> list[Landed]:
        """Add one downloaded file to the raw layer, under the run and the upload its path names.

        In one transaction or not at all; a run lands a file once.

        Parameters
        ----------
        raw
            A path that download printed: CACHE/raw/SOURCE/DATASET/TIMESTAMP/NAME_TIMESTAMP.gz.
        """
        if raw.run.dataset != key:
            raise ValueError(f"{raw} is of {raw.run.dataset}, not {key}")
        d.check(raw.name)
        try:
            return d.land(raw)
        except FAILURES as e:
            raise ScrapeError(f"dd-scrape: {raw.name}: {told(e)}") from e

    return made


def source(name: SourceName, about: str, *datasets: Registered) -> Source:
    """The datasets' apps in one, in the order they are scraped, and the commands that take all."""
    app = App(name=name, help=about)
    landings = [d.landings for d in datasets]
    facts = [d.facts for d in landings]
    for at, d in enumerate(datasets):
        d.app.sort_key = at
        app.command(d.app)

    @app.command(
        usage=usage(name, "scrape", landings),
        result_action="sys_exit_zero",
        step={"name": f"{name}.scrape"},
    )
    def scrape(*, flags: Flags) -> list[Landed]:
        """Scrape every dataset of the source, in order, as one run: one dd_sourced_at.

        Each as its own scrape does it, with the same exit status. A refusal ends them all.
        """
        return drive("scrape", landings, (), flags)

    @app.command(step={"name": f"{name}.pull"})
    def pull(layer: Layer, /) -> None:
        """Download the lake files of every dataset that this machine lacks, as published.

        Exit status: 0 when every file is here; 1 when any is not, run it again for the rest; 2 for
        a wrong argument.
        """
        pulled(name, facts, layer)

    if any(d.discover for d in datasets):

        @app.command(step={"name": f"{name}.discover"})
        def discover() -> Iterator[Listed]:
            """List what the source publishes of every dataset of files, as each one's discover."""
            return discovered(datasets)

    return Source(app, {f.key.partition(".")[2]: d for f, d in zip(facts, datasets, strict=True)})


def _raw_file(_: object, tokens: Sequence[Token]) -> RawFile:
    """``land``'s argument read: cyclopts prints its ``ValueError`` and exits 2."""
    return RawFile.read(tokens[0].value)


def usage[Out](scope: str, command: str, plans: Sequence[Plan[Out]]) -> str:
    """The usage line of ``command`` of ``scope``: the flags all of its ``plans`` take."""
    return " ".join(
        [
            "Usage: dd-scrape",
            *scope.split("."),
            command,
            "(--from-scratch|--if-changed)"
            if all(p.facts.compares for p in plans)
            else "--from-scratch",
            *["[SUBSET...]"] * any(p.facts.grammar and p.facts.key == scope for p in plans),
            *["[--resume]"] * all(p.resumes for p in plans),
            "[--cache PATH]",
        ]
    )


def keyed(facts: Facts) -> None:
    """A ``ValueError`` unless each variable of ``facts.env`` is set."""
    if unset := [name for name in facts.env if not os.environ.get(name)]:
        raise ValueError(f"{facts.key} needs {' and '.join(unset)} (.env)")


def checked[Out](plans: Sequence[Plan[Out]], subset: tuple[str, ...], flags: Flags) -> list[Run]:
    """The run of each dataset, once nothing is left that a request would find out too late.

    ``ValueError``, ``FileNotFoundError`` or ``duckdb.Error``, no source asked: a mode, a token or
    ``--resume`` the dataset does not take, a key not set, a lake not migrated, lake files that
    ``--if-changed`` reads and this machine lacks, a run that has landed, or a clock behind the
    lake.
    """
    now: datetime = datetime.now(UTC).replace(microsecond=0)
    runs: list[Run] = []
    for d, check, _, resumes in plans:
        if flags.if_changed and not d.compares:
            other = ", or name another dataset" * (len(plans) > 1)
            raise ValueError(f"{d.key} has no --if-changed: scrape it --from-scratch{other}")
        for token in subset:
            try:
                check(token)
            except ValueError as e:
                raise ValueError(
                    f"{d.key} has no subset {token!r}: {d.grammar or 'scraped whole'}"
                ) from e
        if flags.resume and not resumes:
            raise ValueError(f"{d.key} has no --resume: run it again without")
        keyed(d)
        run = Run(d.key, now, flags.cache)
        if flags.resume:  # the last started, in either mode
            if not (last := max((p.name for p in run.dir.parent.glob("*T*Z")), default="")):
                raise ValueError(f"no run to resume under {run.dir.parent}")
            run = Run.read(run.dir.with_name(last))
        runs.append(run)
    with open_lake() as con:
        for (d, _, _, resumes), run in zip(plans, runs, strict=True):
            stamp = f"{run.sourced_at:%Y-%m-%dT%H:%M:%SZ}"
            names = tables(con, "raw", d.key)  # its CatalogException: the lake is not migrated
            for name in names if resumes else ():
                # a crawl is current by its stamp alone; neither query opens the file of another run
                target = table("raw", d.key, name)
                clash, problem = (
                    (
                        f"from {target} where {SOURCED_AT} = ? limit 1",
                        f"{d.key}: the latest run, {stamp}, has landed: scrape without --resume",
                    )
                    if flags.resume
                    else (
                        f"from (select max({SOURCED_AT}) as last from {target}) where last >= ?",  # noqa: S608
                        f"{target} holds a run later than {stamp}, this clock's now",
                    )
                )
                if con.execute(clash, [run.sourced_at]).fetchall():
                    raise ValueError(problem)
        if flags.if_changed:
            lakes.require(con, *(f"lake.raw.{d.key}" for d, *_ in plans))
    return runs


def drive[Out](
    command: Literal["scrape", "download"],
    plans: Sequence[Plan[Out]],
    subset: tuple[str, ...],
    flags: Flags,
) -> list[Out]:
    """Run the tasks of each of ``plans``, one stamp for all, printing what each gives.

    A task that fails leaves the next to run, unless its dataset ``stops``; a refusal or Ctrl-C ends
    them all. Then a ``ScrapeError``, or that ``KeyboardInterrupt``, with the ``command`` for what
    is left of each dataset. ``subset`` is what was asked of the one dataset, if anything was.
    """
    runs = checked(plans, subset, flags)
    mode: Final = "--if-changed" if flags.if_changed else "--from-scratch"
    gave, left = list[Out](), list[str]()
    halt: BaseException | None = None  # the refusal or Ctrl-C that ended the whole run
    for (d, _, planned, resumes), run in zip(plans, runs, strict=True):
        tasks: Mapping[str, Callable[[Run], Sequence[Out]]] = {}
        rest, failed = list[str](), list[str]()
        began, stopped = flags.resume, halt is not None
        try:
            if halt is None:
                if not (tasks := planned(subset, flags)):
                    raise LookupError("the source lists no file to scrape")
                rest = [*tasks]
                run.dir.mkdir(parents=True, exist_ok=flags.resume)  # no two runs in a second
                began = True
                logger.info(f"{d.key}: {len(tasks)} to {command} into {run}")
            for name, task in tasks.items():
                label: str = name or d.key
                try:
                    given = task(run)
                except FAILURES as e:
                    if d.stops or refused(e):
                        raise
                    logger.error(f"{label}: {told(e)}")
                    failed.append(name)
                else:
                    if command == "download":  # stdout is paths and nothing else, for land to take
                        logger.info(f"{label}: {len(given) or 'nothing new'}")
                    for one in given or ("nothing new",) * (command == "scrape"):
                        print(f"{label:<32} {one}" if command == "scrape" else one, flush=True)
                    gave += given
                rest.remove(name)
        except (*FAILURES, KeyboardInterrupt) as e:
            logger.error(f"{(rest[0] if rest else '') or d.key}: {told(e)}")
            stopped = True
            halt = e if refused(e) or isinstance(e, KeyboardInterrupt) else None
        if stopped or failed:
            names = [*failed, *rest]
            some = not flags.if_changed and len(names) < len(tasks)
            left.append(
                shlex.join(
                    [
                        "just",
                        *["staged"] * bool(os.environ.get("DD_FLOCK_STAGE_PROJECT")),
                        command,
                        mode,
                        *d.key.split("."),
                        *(names if some else subset),
                        *["--resume"] * (resumes and began),
                        *["--cache", str(flags.cache)] * (flags.cache != CACHE_ROOT),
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


def discovered(datasets: Sequence[Registered]) -> Iterator[Listed]:
    """What each of ``datasets`` that has a list publishes, the next one's too where one fails.

    Then a ``ScrapeError``; a refusal ends the list. A key not set is a ``ValueError``, before any
    request.
    """
    listings = [(d.landings.facts, d.discover) for d in datasets if d.discover]
    for facts, _ in listings:
        keyed(facts)
    failed: list[str] = []
    for facts, discover in listings:
        try:
            yield from discover()
        except FAILURES as e:
            failed.append(f"dd-scrape: {facts.key}: {told(e)}")
            if refused(e):
                break
    if failed:
        raise ScrapeError("\n".join(failed))


def pulled(scope: str, datasets: Sequence[Facts], layer: Layer) -> None:
    """Download the files of ``scope``, a source or a dataset, that ``datasets`` are all of."""
    if layer == "clean" and not any(d.clean for d in datasets):
        raise ValueError(f"{scope} is raw only: it has no clean tables")
    try:
        dd_flock.pull(f"lake.{'data' if layer == 'clean' else layer}.{scope}")
    except (OSError, ValueError, duckdb.Error) as e:
        raise ScrapeError(f"dd-scrape: {e}") from e
