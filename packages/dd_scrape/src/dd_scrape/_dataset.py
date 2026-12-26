"""What a dataset is: a class whose members are its commands, and the one driver of all of them.

A command is a typed method that takes what another gives, and but for ``discover``, which yields
as it asks, a DBOS step (``duckify.step``):

=============  =======================  ==========================================================
command        takes                    gives
=============  =======================  ==========================================================
``discover``   nothing                  ``Listed``, a token of a subset unless a doc or unknown
``fresh``      nothing (BLS)            the tokens of what ``--if-changed`` would land
``download``   a subset, ``Flags``      ``RawFile``, or what a crawl holds
``land``       a ``RawFile``            ``Landed``
``scrape``     a subset, ``Flags``      ``Landed``: ``download``, each into ``land``
``pull``       a layer                  nothing: the published lake files are on this machine
=============  =======================  ==========================================================

A dataset derives from one of two generics, by how its source gives it, and writes only what is its
own; pyrefly holds its parts together through the type parameter:

- ``Files[Part]``: files that land one by one. ``parts`` -> ``Part`` -> ``fetch`` -> ``RawFile`` ->
  ``sink`` -> ``Landed``.
- ``Crawl[Held]``: responses that land all at once. ``fetch`` -> ``Held`` -> ``sink`` ->
  ``Landed``.

Both are a ``Downloaded[Held]``, the join of ``download`` and ``land``; a file's ``Held`` is a
``RawFile``.

``Dataset`` is either without its type parameter, and ``Source`` several of them: a child app of
``dd-scrape`` each. ``drive`` runs the tasks of one or several, and says what is left of them.
"""

import os
import shlex
import sys
from abc import ABC, abstractmethod
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from datetime import UTC, datetime
from functools import partial
from pathlib import Path
from typing import Annotated, ClassVar, Final, Literal, NamedTuple, final, override

import duckdb
from attrs import frozen
from loguru import logger

import dd_flock
from dd_flock import lakes
from dd_scrape._run import (
    CACHE_ROOT,
    FAILURES,
    Landed,
    Listed,
    RawFile,
    Run,
    refused,
    told,
)
from duckdata import SOURCED_AT, open_lake, tables
from duckdata.registry import KnownDatasetName, SourceName, table
from duckify import App, Parameter, Token, step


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
type Tasks[Out] = Mapping[str, Callable[[Run], Sequence[Out]]]
"""What can fail alone and the next still run, by the subset token that selects it alone: a source
file, or ``""`` for a crawl of all that was asked. Empty of ``Out`` where there is nothing new."""


class ScrapeError(Exception):
    """A source or the lake failed a command, in the words ``dd_scrape.cli.main`` prints.

    Whatever else a command raises, it raised before it asked any source for anything.
    """


@frozen(kw_only=True, eq=False)
class Dataset(ABC):
    """One dataset, whatever its type parameter: its facts, and the commands every one has."""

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
    resumes: ClassVar[bool] = False
    """A crawl: ``--resume`` continues its latest run from the responses it holds."""

    @override
    def __str__(self) -> str:
        """Its key, which names its steps: ``bls.ces.scrape``."""
        return self.key

    def check(self, token: str) -> object:
        """A token outside ``grammar`` is its ``ValueError``; offline, called before all else."""
        return token

    def published(self) -> Iterable[Listed]:
        """Every file the source publishes, as it is asked; a crawl has none to list."""
        return ()

    @abstractmethod
    def landings(self, subset: tuple[str, ...], *, if_changed: bool) -> Tasks[Landed]:
        """What checked tokens select, all of it for ``()``, downloaded and landed."""

    @final
    @step
    def scrape(self, *subset: str, flags: Flags) -> list[Landed]:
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
        todo = (self, partial(self.landings, subset, if_changed=flags.if_changed))
        return drive("scrape", [todo], subset, flags)

    @final
    @step
    def pull(self, layer: Layer, /) -> None:
        """Download the lake files this machine lacks, as published.

        Exit status: 0 when every file is here; 1 when any is not, run it again for the rest; 2 for
        a wrong argument.
        """
        pulled(self.key, [self], layer)

    def app(self) -> App:
        """The dataset's child app; a subclass adds the commands it adds."""
        takes = f"{'--if-changed or ' * self.compares}--from-scratch{', --resume' * self.resumes}"
        app = App(
            name=self.key.partition(".")[2],
            help=f"{self.about}.\n\nTakes {takes}. Subset: {self.grammar or 'none, scraped whole'}."
            f"{' Raw only.' * (not self.clean)}",
        )
        shown = usage(self, "scrape", [self], subset=bool(self.grammar))
        app.command(self.scrape, result_action="sys_exit_zero", usage=shown)  # it has printed
        app.command(self.pull)
        return app


class Downloaded[Held](Dataset):
    """A dataset whose ``downloads`` give the ``Held`` its ``sink`` takes: the join of the two."""

    @abstractmethod
    def downloads(self, subset: tuple[str, ...], *, if_changed: bool) -> Tasks[Held]:
        """What checked tokens select, all of it for ``()``, downloaded and not landed."""

    @abstractmethod
    def sink(self, held: Held, /) -> list[Landed]:
        """Land ``held`` whole, in one transaction, beside what the lake holds."""

    @final
    @override
    def landings(self, subset: tuple[str, ...], *, if_changed: bool) -> Tasks[Landed]:
        def land(download: Callable[[Run], Sequence[Held]], run: Run) -> list[Landed]:
            return [added for held in download(run) for added in self.sink(held)]

        downloads = self.downloads(subset, if_changed=if_changed)
        return {name: partial(land, download) for name, download in downloads.items()}

    @final
    @step
    def download(self, *subset: str, flags: Flags) -> list[Held]:
        """Download the dataset, or a subset of it, and land nothing.

        Prints what it holds: the path of each file, which land takes, or the run directory of a
        crawl, which scrape --resume lands. Checks, failures and exit status are scrape's.

        Parameters
        ----------
        subset
            Parts of the dataset, as its own --help spells them. Default: all of it.
        """
        todo = (self, partial(self.downloads, subset, if_changed=flags.if_changed))
        return drive("download", [todo], subset, flags)

    @override
    def app(self) -> App:
        app = super().app()
        shown = usage(self, "download", [self], subset=bool(self.grammar))
        app.command(self.download, result_action="sys_exit_zero", usage=shown)
        return app


class Files[Part](Downloaded[RawFile]):
    """A dataset of files that land one by one; ``Part`` is what names one to ``fetch``."""

    @abstractmethod
    @override
    def published(self) -> Iterable[Listed]: ...

    @abstractmethod
    def parts(self, subset: tuple[str, ...]) -> Mapping[str, Part]:
        """The files that checked tokens select, all for ``()``, by name in the order to scrape.

        The one place that may ask the source what it publishes.
        """

    @abstractmethod
    def fetch(self, part: Part, run: Run, *, if_changed: bool) -> RawFile | None:
        """Download ``part`` into ``run.dir``; ``None`` where there is nothing new to land."""

    @final
    @override
    def downloads(self, subset: tuple[str, ...], *, if_changed: bool) -> Tasks[RawFile]:
        """``fetch`` of each of ``parts``."""

        def download(part: Part, run: Run) -> Sequence[RawFile]:
            raw = self.fetch(part, run, if_changed=if_changed)
            return () if raw is None else (raw,)

        return {name: partial(download, part) for name, part in self.parts(subset).items()}

    @final
    def discover(self) -> Iterator[Listed]:
        """List what the source publishes: each file's name, size and Last-Modified, and what it is.

        Lands nothing. A name listed is a subset token of scrape and download, unless it is noted
        doc or unknown.
        """
        return discovered([self])

    @final
    @step
    def land(
        self,
        raw: Annotated[
            RawFile,
            Parameter(converter=_raw_file, n_tokens=1, accepts_keys=False),
        ],
        /,
    ) -> list[Landed]:
        """Add one downloaded file to the raw layer, under the run and the upload its path names.

        In one transaction or not at all; a run lands a file once.

        Parameters
        ----------
        raw
            A path that download printed: CACHE/raw/SOURCE/DATASET/TIMESTAMP/NAME_TIMESTAMP.gz.
        """
        if raw.run.dataset != self.key:
            raise ValueError(f"{raw} is of {raw.run.dataset}, not {self}")
        self.check(raw.name)
        try:
            return self.sink(raw)
        except FAILURES as e:
            raise ScrapeError(f"dd-scrape: {raw.name}: {told(e)}") from e

    @override
    def app(self) -> App:
        app = super().app()
        app.command(self.discover)
        app.command(self.land)
        return app


class Crawl[Held = Run](Downloaded[Held]):
    """A dataset of many responses that land all at once; ``Held`` is what ``fetch`` says it holds.

    It has no command ``land``: a run directory does not say whether its crawl ended, and one cut
    short must not land as if it were whole. ``scrape --resume`` asks for what is missing first.
    """

    resumes: ClassVar[bool] = True

    @abstractmethod
    def fetch(self, subset: tuple[str, ...], run: Run, *, if_changed: bool) -> Held | None:
        """Hold every response about ``subset`` in ``run.dir``; ``None`` where nothing is new.

        What ``run.dir`` holds already is not asked for again.
        """

    @final
    @override
    def downloads(self, subset: tuple[str, ...], *, if_changed: bool) -> Tasks[Held]:
        """The one ``fetch``."""

        def download(run: Run) -> Sequence[Held]:
            held = self.fetch(subset, run, if_changed=if_changed)
            return () if held is None else (held,)

        return {"": download}


class Source[D: Dataset = Dataset](NamedTuple):
    """Who publishes the datasets: their child app, and the commands that take them all."""

    name: SourceName
    about: str
    datasets: tuple[D, ...]
    """In the order they are scraped."""

    @override
    def __str__(self) -> str:
        """Its name, which names its steps: ``bls.scrape``."""
        return self.name

    def dataset(self, name: str) -> D:
        """The dataset ``name``, as ``ces`` of ``bls``, else a ``ValueError``."""
        for d in self.datasets:
            if d.key == f"{self.name}.{name}":
                return d
        names = ", ".join(d.key.partition(".")[2] for d in self.datasets)
        raise ValueError(f"{self} has no dataset {name!r}: {names}")

    @step
    def scrape(self, *, flags: Flags) -> list[Landed]:
        """Scrape every dataset of the source, in order, as one run: one dd_sourced_at.

        Each as its own scrape does it, with the same exit status. A refusal ends them all.
        """
        todo = [(d, partial(d.landings, (), if_changed=flags.if_changed)) for d in self.datasets]
        return drive("scrape", todo, (), flags)

    @step
    def pull(self, layer: Layer, /) -> None:
        """Download the lake files of every dataset that this machine lacks, as published.

        Exit status: 0 when every file is here; 1 when any is not, run it again for the rest; 2 for
        a wrong argument.
        """
        pulled(self.name, self.datasets, layer)

    def discover(self) -> Iterator[Listed]:
        """List what the source publishes of every dataset of files, as each one's discover does."""
        return discovered([d for d in self.datasets if not d.resumes])

    def app(self) -> App:
        """The source's child app: its datasets' apps, and its own commands."""
        app = App(name=self.name, help=self.about)
        for at, d in enumerate(self.datasets):
            child = d.app()
            child.sort_key = at
            app.command(child)
        shown = usage(self, "scrape", self.datasets, subset=False)
        app.command(self.scrape, result_action="sys_exit_zero", usage=shown)
        app.command(self.pull)
        if any(not d.resumes for d in self.datasets):
            app.command(self.discover)
        return app


def _raw_file(_: object, tokens: Sequence[Token]) -> RawFile:
    """``land``'s argument read: cyclopts prints its ``ValueError`` and exits 2."""
    return RawFile.read(tokens[0].value)


def usage(
    scope: Dataset | Source, command: str, datasets: Sequence[Dataset], *, subset: bool
) -> str:
    """The usage line of ``command`` of ``scope``: the flags all of its ``datasets`` take."""
    return " ".join(
        [
            "Usage: dd-scrape",
            *str(scope).split("."),
            command,
            "(--from-scratch|--if-changed)"
            if all(d.compares for d in datasets)
            else "--from-scratch",
            *["[SUBSET...]"] * subset,
            *["[--resume]"] * all(d.resumes for d in datasets),
            "[--cache PATH]",
        ]
    )


def keyed(d: Dataset) -> None:
    """A ``ValueError`` unless each variable of ``d.env`` is set."""
    if unset := [name for name in d.env if not os.environ.get(name)]:
        raise ValueError(f"{d} needs {' and '.join(unset)} (.env)")


def checked(datasets: Sequence[Dataset], subset: tuple[str, ...], flags: Flags) -> list[Run]:
    """The run of each dataset, once nothing is left that a request would find out too late.

    ``ValueError``, ``FileNotFoundError`` or ``duckdb.Error``, no source asked: a mode, a token or
    ``--resume`` the dataset does not take, a key not set, a lake not migrated, lake files that
    ``--if-changed`` reads and this machine lacks, a run that has landed, or a clock behind the
    lake.
    """
    now: datetime = datetime.now(UTC).replace(microsecond=0)
    runs: list[Run] = []
    for d in datasets:
        if flags.if_changed and not d.compares:
            other = ", or name another dataset" * (len(datasets) > 1)
            raise ValueError(f"{d} has no --if-changed: scrape it --from-scratch{other}")
        for token in subset:
            if not d.grammar:
                raise ValueError(f"{d} is scraped whole: it takes no subset")
            try:
                d.check(token)
            except ValueError as e:
                raise ValueError(f"{d} has no subset {token!r}: {d.grammar}") from e
        if flags.resume and not d.resumes:
            raise ValueError(f"{d} has no --resume: run it again without")
        keyed(d)
        run = Run(d.key, now, flags.cache)
        if flags.resume:  # the last started, in either mode
            if not (last := max((p.name for p in run.dir.parent.glob("*T*Z")), default="")):
                raise ValueError(f"no run to resume under {run.dir.parent}")
            run = Run.read(run.dir.with_name(last))
        runs.append(run)
    with open_lake() as con:
        for d, run in zip(datasets, runs, strict=True):
            stamp = f"{run.sourced_at:%Y-%m-%dT%H:%M:%SZ}"
            names = tables(con, "raw", d.key)  # its CatalogException: the lake is not migrated
            for name in names if d.resumes else ():
                # a crawl is current by its stamp alone; neither query opens the file of another run
                target = table("raw", d.key, name)
                clash, problem = (
                    (
                        f"from {target} where {SOURCED_AT} = ? limit 1",
                        f"{d}: the latest run, {stamp}, has landed: scrape without --resume",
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
            lakes.require(con, *(f"lake.raw.{d}" for d in datasets))
    return runs


def drive[Out](
    command: Literal["scrape", "download"],
    todo: Sequence[tuple[Dataset, Callable[[], Tasks[Out]]]],
    subset: tuple[str, ...],
    flags: Flags,
) -> list[Out]:
    """Run the tasks of each dataset of ``todo``, one stamp for all, printing what each gives.

    A task that fails leaves the next to run, unless its dataset ``stops``; a refusal or Ctrl-C ends
    them all. Then a ``ScrapeError``, or that ``KeyboardInterrupt``, with the ``command`` for what
    is left of each dataset. ``subset`` is what was asked of the one dataset, if anything was.
    """
    runs = checked([d for d, _ in todo], subset, flags)
    mode: Final = "--if-changed" if flags.if_changed else "--from-scratch"
    gave, left = list[Out](), list[str]()
    halt: BaseException | None = None  # the refusal or Ctrl-C that ended the whole run
    for (d, plan), run in zip(todo, runs, strict=True):
        tasks: Tasks[Out] = {}
        rest, failed = list[str](), list[str]()
        began, stopped = flags.resume, halt is not None
        try:
            if halt is None:
                if not (tasks := plan()):
                    raise LookupError("the source lists no file to scrape")
                rest = [*tasks]
                run.dir.mkdir(parents=True, exist_ok=flags.resume)  # no two runs in a second
                began = True
                logger.info(f"{d}: {len(tasks)} to {command} into {run}")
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
                        *["--resume"] * (d.resumes and began),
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


def discovered(datasets: Sequence[Dataset]) -> Iterator[Listed]:
    """What each of ``datasets`` has ``published``, the next one's too where one fails.

    Then a ``ScrapeError``; a refusal ends the list. A key not set is a ``ValueError``, before any
    request.
    """
    for d in datasets:
        keyed(d)
    failed: list[str] = []
    for d in datasets:
        try:
            yield from d.published()
        except FAILURES as e:
            failed.append(f"dd-scrape: {d}: {told(e)}")
            if refused(e):
                break
    if failed:
        raise ScrapeError("\n".join(failed))


def pulled(scope: str, datasets: Sequence[Dataset], layer: Layer) -> None:
    """Download the files of ``scope``, a source or a dataset, that ``datasets`` are all of."""
    if layer == "clean" and not any(d.clean for d in datasets):
        raise ValueError(f"{scope} is raw only: it has no clean tables")
    try:
        dd_flock.pull(f"lake.{'data' if layer == 'clean' else layer}.{scope}")
    except (OSError, ValueError, duckdb.Error) as e:
        raise ScrapeError(f"dd-scrape: {e}") from e
