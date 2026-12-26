"""``dd-scrape``: what it checks before the first request, what a run prints, and what stops it."""

import gzip
import pickle
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import suppress
from datetime import UTC, datetime, tzinfo
from pathlib import Path
from typing import Final, Self, override

import duckdb
import niquests
import polars as pl
import pytest

import dd_flock
from dd_scrape import _dataset, bls, cli
from dd_scrape._dataset import Dataset, ScrapeError, drive, source, then, whole
from dd_scrape._run import Landed, Listed, RawFile, Run
from dd_scrape.bls import SM
from dd_scrape.fanniemae import sflp
from dd_scrape.ffiec import hmda
from dd_scrape.fred import catalog, series
from dd_scrape.orcl import rcl
from dd_scrape.ukec import pef
from duckdata import open_lake, registry, tables

type Lake = Callable[[str], pl.DataFrame]
type Capture = pytest.CaptureFixture[str]
type Scraped = list[tuple[str, Run]]
"""Every part a ``planned`` dataset was asked for: its name and its run."""

MODIFIED: Final = datetime(2026, 10, 14, 12, 30, tzinfo=UTC)
FOOTNOTE: Final = ".cache/raw/bls/sae/20261107T080000Z/sm.footnote_20261014T123000Z.gz"
COMMANDS: Final = ("scrape", "download", "land", "pull", "discover")
KEYS: Final = ("FRED_API_KEY", "FANNIE_MAE_CLIENT_ID", "FANNIE_MAE_CLIENT_SECRET")


@pytest.fixture(autouse=True)
def offline(monkeypatch: pytest.MonkeyPatch) -> None:
    """No key is set, and a request is a failure of the test, not of a task."""

    def send(_: niquests.Session, request: niquests.PreparedRequest, **kwargs: object) -> None:
        pytest.fail(f"asked for {request.url}")

    monkeypatch.setattr(niquests.Session, "send", send)
    for name in KEYS:
        monkeypatch.delenv(name, raising=False)


def status(argv: str) -> object:
    """The exit status of ``dd-scrape argv``."""
    with pytest.raises(SystemExit) as e:
        cli.main(*argv.split())
    return e.value.code


def planned(
    key: registry.KnownDatasetName,
    ran: Scraped,
    todo: Mapping[str, BaseException | None] = {},
    listing: Sequence[str | Exception] = (),
    *,
    crawl: bool = False,
    stops: bool = False,
) -> Dataset:
    """Files that raise what they are given, else land rows; "none" has nothing new.

    A ``crawl`` is all of ``todo`` at once, ``listing`` what ``discover`` gives or raises in turn.
    """

    def discover(_: Run) -> Iterator[Listed]:
        for one in listing:
            if isinstance(one, Exception):
                raise one
            yield Listed(one, 1_000, MODIFIED, "data")

    def download(run: Run) -> Iterator[RawFile]:
        [name] = [*todo] if crawl else run.subset
        ran.append((name, run))
        if (problem := todo[name]) is not None:
            raise problem
        if name != "none":
            yield RawFile(run, name, MODIFIED)

    def land(_: RawFile) -> list[Landed]:
        return [Landed("lake.raw.x.y.z", 1234)]

    return Dataset(
        key,
        "x",
        download=download,
        scrape=then(download, land),
        land=None if crawl else land,
        discover=None if crawl else discover,
        parts=whole if crawl else lambda run: run.split(todo),
        check=str,
        grammar="anything",
        stops=stops,
    )


def mounted(monkeypatch: pytest.MonkeyPatch, *datasets: Dataset) -> None:
    """``dd-scrape`` is of ``datasets`` alone."""
    by = {name: [d for d in datasets if d.key.startswith(f"{name}.")] for name in registry.SOURCES}
    monkeypatch.setattr(
        cli, "app", cli.root(*(source(name, "x", *ds) for name, ds in by.items() if ds))
    )


def test_every_dataset_of_the_lake_is_listed(lake: Lake, capsys: Capture) -> None:
    datasets = {
        d.key: d
        for d in (
            *bls.DATASETS.values(),
            sflp.DATASET,
            hmda.DATASET,
            catalog.DATASET,
            series.DATASET,
            rcl.DATASET,
            pef.DATASET,
        )
    }
    assert set(datasets) == set(registry.DATASETS)
    clean: set[registry.KnownDatasetName] = set()
    with open_lake() as con:
        for key in datasets:
            tables(con, "raw", key)  # its CatalogException: no migration makes the schema
            with suppress(duckdb.CatalogException):
                clean |= {key} if tables(con, "data", key) else set()
    assert clean == {key for key, d in datasets.items() if d.clean}
    for key, d in datasets.items():
        assert status(f"{key.replace('.', ' ')} --help") == 0
        out = capsys.readouterr().out
        assert " ".join(d.about.split()) in " ".join(out.split())  # its own app, by its key
        shown = {c for c in COMMANDS if f"│ {c} " in out}
        assert shown == {"scrape", "download", "pull"} | (
            {"discover", "land"} if d.land else set[str]()
        )
        assert ("--if-changed" in out) == d.compares


@pytest.mark.parametrize(
    ("argv", "says"),
    [
        ("ukec pef scrape --if-changed", "ukec.pef has no --if-changed: scrape it --from-scratch"),
        (
            "fred scrape --if-changed",
            "fred.catalog has no --if-changed: scrape it --from-scratch, or name another dataset",
        ),
        ("ukec pef scrape --from-scratch 2024", "ukec.pef has no subset '2024': scraped whole"),
        ("ukec pef download --from-scratch 2024", "ukec.pef has no subset '2024': scraped whole"),
        (
            "fanniemae sflp scrape --from-scratch 2020Q1 2020",
            "fanniemae.sflp has no subset '2020': quarters, e.g. 2020Q1",
        ),
        ("bls ces scrape --from-scratch --resume", "bls.ces has no --resume: run it again without"),
        ("fred series scrape --from-scratch", "fred.series needs FRED_API_KEY (.env)"),
        (
            "fanniemae sflp scrape --if-changed 2020Q1",
            "fanniemae.sflp needs FANNIE_MAE_CLIENT_ID and FANNIE_MAE_CLIENT_SECRET (.env)",
        ),
        ("orcl rcl scrape --from-scratch --resume", "no run to resume under .cache/raw/orcl/rcl"),
        (f"bls ces land {FOOTNOTE}", f"{FOOTNOTE} is of bls.sae, not bls.ces"),
        (
            f"bls sae land {FOOTNOTE.replace('sm.footnote', 'sm.x')}",
            "not a sm file (one of " + ", ".join(SM.schemas) + " or sm.data.<letters, digits, "
            "dots>): 'sm.x'",
        ),
        ("ukec pef pull clean", "ukec.pef is raw only: it has no clean tables"),
        ("fanniemae pull clean", "fanniemae is raw only: it has no clean tables"),
        (
            "fanniemae discover",
            "fanniemae.sflp needs FANNIE_MAE_CLIENT_ID and FANNIE_MAE_CLIENT_SECRET (.env)",
        ),
    ],
)
def test_a_usage_error_asks_nothing(argv: str, says: str, lake: Lake, capsys: Capture) -> None:
    assert status(argv) == 2
    assert capsys.readouterr() == ("", f"dd-scrape: {says}\n")
    assert not Path(".cache").exists()


def test_usage_shows_what_a_dataset_or_a_source_takes(capsys: Capture) -> None:
    for argv, takes in (
        ("bls ces scrape", "(--from-scratch|--if-changed) [SUBSET...] [--cache PATH]"),
        ("fred series download", "(--from-scratch|--if-changed) [SUBSET...] [--resume] [--cache"),
        ("fred catalog scrape", "--from-scratch [--resume] [--cache PATH]"),
        ("fred scrape", "--from-scratch [--resume] [--cache PATH]"),
        ("fanniemae scrape", "(--from-scratch|--if-changed) [--cache PATH]"),
    ):
        assert status(f"{argv} --help") == 0
        assert f"Usage: dd-scrape {argv} {takes}" in " ".join(capsys.readouterr().out.split())


@pytest.mark.parametrize(
    "argv",
    [
        "nps scrape --from-scratch",
        "bls cse scrape --if-changed",
        "bls fresh cse",
        "bls scrape",
        "bls ces scrape",
        "bls ces scrape --if-changed --from-scratch",
        "bls scrape --from-scratch ces",
        "bls pull both",
        "fred discover",
        "bls sae land sm.footnote",
        f"bls sae land {FOOTNOTE.replace('sae', 'saf')}",
        "fred series land .cache/raw/fred/series/20261107T080000Z",
    ],
)
def test_an_argument_that_does_not_parse_is_a_usage_error(argv: str) -> None:
    assert status(argv) == 2


def test_a_failure_leaves_the_rest_running_and_says_what_is_left(
    lake: Lake, monkeypatch: pytest.MonkeyPatch, capsys: Capture, logs: list[str]
) -> None:
    ran: Scraped = []
    reset = OSError("reset")
    files = planned(
        key="fred.series", ran=ran, todo={"a": None, "b": reset, "none": None, "d": reset}
    )
    stops = planned(
        key="fanniemae.sflp", ran=ran, todo={"a": None, "b": reset, "c": None}, stops=True
    )
    mounted(
        monkeypatch,
        planned(crawl=True, key="fred.catalog", ran=ran, todo={"": reset}),
        files,
        stops,
    )
    assert status("fred scrape --from-scratch") == 1
    out, err = capsys.readouterr()
    assert out == f"{'a':<32}         1,234 rows -> lake.raw.x.y.z\n{'none':<32} nothing new\n"
    assert err == (
        "failed; what is left:\n"
        "  just scrape --from-scratch fred catalog --resume\n"
        "  just scrape --from-scratch fred series b d\n"
    )
    assert "fred.catalog: OSError('reset')" in logs
    assert "b: OSError('reset')" in logs
    assert len({run.sourced_at for _, run in ran}) == 1  # one stamp for the datasets of a run

    # --if-changed repeats what was asked; a cache and the stage are carried, quoted for the shell
    monkeypatch.setenv("DD_FLOCK_STAGE_PROJECT", "x")
    with pytest.raises(ScrapeError) as e:
        drive("scrape", [files], ("x", "y"), if_changed=True, cache=Path("a b"))
    assert str(pickle.loads(pickle.dumps(e.value))) == (  # as DBOS records it  # noqa: S301
        "failed; what is left:\n  just staged scrape --if-changed fred series x y --cache 'a b'"
    )
    monkeypatch.delenv("DD_FLOCK_STAGE_PROJECT")

    ran.clear()
    assert status("fanniemae scrape --from-scratch") == 1
    assert [name for name, _ in ran] == ["a", "b"]
    assert capsys.readouterr().err == (
        "failed; what is left:\n  just scrape --from-scratch fanniemae sflp b c\n"
    )


def test_what_was_asked_is_left_whole_and_a_run_resumed_only_by_its_own(
    lake: Lake, monkeypatch: pytest.MonkeyPatch, capsys: Capture, logs: list[str]
) -> None:
    class Stopped(datetime):
        """A clock at one second, which two crawls then share."""

        @classmethod
        @override
        def now(cls, tz: tzinfo | None = None) -> Self:
            return cls(2026, 12, 24, 10, tzinfo=tz)

    ran: Scraped = []
    reset = OSError("reset")
    monkeypatch.setattr(_dataset, "datetime", Stopped)
    mounted(
        monkeypatch,
        planned(key="bls.ces", ran=ran, todo={"a": reset, "b": reset}),
        planned(key="bls.sae", ran=ran),
        planned(crawl=True, key="fred.series", ran=ran, todo={"": reset}),
    )
    for asked, left, problem in (
        ("bls ces 2024", "bls ces 2024", "b: OSError('reset')"),
        ("bls sae", "bls sae", "bls.sae: LookupError('the source lists no file to scrape')"),
        ("fred series x", "fred series x --resume", "fred.series: OSError('reset')"),
        ("fred series x", "fred series x", "fred.series: FileExistsError(17, 'File exists')"),
    ):
        source, dataset, *subset = asked.split()
        assert status(f"{source} {dataset} scrape --from-scratch {' '.join(subset)}") == 1
        says = f"failed; what is left:\n  just scrape --from-scratch {left}\n"
        assert capsys.readouterr() == ("", says)
        assert logs[-1] == problem
    assert [name for name, *_ in ran] == ["a", "b", ""]


@pytest.mark.parametrize(
    ("problem", "ends"),
    [
        (PermissionError("403"), (1, "failed; once its cause is fixed, what is left:")),
        (KeyboardInterrupt(), (130, "interrupted; what is left:")),
    ],
)
def test_a_refusal_or_ctrl_c_ends_the_run(
    problem: BaseException,
    ends: tuple[int, str],
    lake: Lake,
    monkeypatch: pytest.MonkeyPatch,
    capsys: Capture,
) -> None:
    ran: Scraped = []
    failing = {"a": OSError("reset"), "none": None, "b": problem, "c": None}
    mounted(
        monkeypatch,
        planned(key="bls.oews", ran=ran, todo=failing),
        planned(key="bls.ces", ran=ran, todo={"d": None}),
        planned(crawl=True, key="bls.sae", ran=ran, todo={"": None}),
    )
    code, header = ends
    assert status("bls scrape --from-scratch") == code
    assert [name for name, _ in ran] == ["a", "none", "b"]
    assert capsys.readouterr().err == (
        f"{header}\n"
        "  just scrape --from-scratch bls oews a b c\n"
        "  just scrape --from-scratch bls ces\n"
        "  just scrape --from-scratch bls sae\n"  # it never began: nothing to resume
    )


def test_a_crawl_resumes_its_latest_run_unless_it_landed(
    lake: Lake, monkeypatch: pytest.MonkeyPatch, capsys: Capture
) -> None:
    ran: Scraped = []
    mounted(monkeypatch, planned(crawl=True, key="fred.catalog", ran=ran, todo={"": None}))

    def landed(stamp: str) -> None:
        lake(
            "insert into lake.raw.fred.catalog.sources by name "
            "select 1 as id, '' as realtime_start, '' as realtime_end, 'n' as name, "
            "date '2026-01-01' as dd_effective_date, "
            f"now() as dd_as_at_date, timestamptz '{stamp}' as dd_sourced_at"
        )

    for stamp in ("20261220T100000Z", "20261221T100000Z"):
        Path(".cache/raw/fred/catalog", stamp).mkdir(parents=True)
    landed("2026-12-20 10:00:00Z")
    held = [p.rename(p.with_suffix(".away")) for p in Path("duckdata").rglob("*.parquet")]
    assert held  # a crawl from scratch reads no older data file
    assert status("fred catalog scrape --from-scratch --resume x") == 0
    out: str = capsys.readouterr().out  # its lines, and not the list it returns
    assert out == f"{'fred.catalog':<32}         1,234 rows -> lake.raw.x.y.z\n"
    latest = Run("fred.catalog", datetime(2026, 12, 21, 10, tzinfo=UTC), Path(".cache"), ("x",))
    assert ran == [("", latest)]
    assert status("fred catalog scrape --from-scratch --cache elsewhere") == 0

    for p in held:
        p.rename(p.with_suffix(".parquet"))
    assert status("fred catalog scrape --if-changed --resume y") == 0
    assert ran.pop() == ("", latest._replace(subset=("y",), if_changed=True))
    landed("2026-12-21 10:00:00Z")
    capsys.readouterr()
    assert status("fred catalog scrape --from-scratch --resume") == 2
    assert capsys.readouterr().err == (
        "dd-scrape: fred.catalog: the latest run, 2026-12-21T10:00:00Z, has landed: "
        "scrape without --resume\n"
    )

    landed("2099-01-01 00:00:00Z")
    assert status("fred catalog scrape --from-scratch") == 2
    assert "lake.raw.fred.catalog.sources holds a run later than" in capsys.readouterr().err
    assert len(ran) == 2


def test_a_path_lands_once_and_if_changed_needs_the_raw_files_whatever_the_subset(
    lake: Lake, capsys: Capture
) -> None:
    raw = RawFile.read(FOOTNOTE)
    raw.run.dir.mkdir(parents=True)
    raw.path.write_bytes(gzip.compress(b"footnote_code\tfootnote_text\r\nA\tNo data.\r\n"))
    assert status(f"bls sae land {FOOTNOTE}") == 0
    assert capsys.readouterr().out == "            1 rows -> lake.raw.bls.sae.footnote\n"
    assert status(f"bls sae land {FOOTNOTE}") == 1
    assert "sm.footnote: " in (err := capsys.readouterr().err)
    assert "has landed already" in err
    for p in Path("duckdata").rglob("*.parquet"):
        p.unlink()
    assert status("bls sae scrape --if-changed sm.series") == 2
    assert capsys.readouterr().err == (
        "dd-scrape: 1 files (0 MB) of lake.raw.bls.sae are not on this machine: "
        "just pull raw bls sae\n"
    )


def test_a_lake_not_migrated_is_a_usage_error(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    clone: Callable[[tuple[Path, str], Path], str],
    egg: tuple[Path, str],
    capsys: Capture,
) -> None:
    monkeypatch.setenv("PGDATABASE", clone(egg, tmp_path))
    monkeypatch.chdir(tmp_path)
    assert status("ukec pef scrape --from-scratch") == 2
    assert "raw.ukec.pef" in capsys.readouterr().err


def test_pull_downloads_a_scope_and_discover_lists_until_refused(
    monkeypatch: pytest.MonkeyPatch, capsys: Capture
) -> None:
    scopes: list[str] = []
    monkeypatch.setattr(dd_flock, "pull", scopes.append)
    for argv in (
        "bls pull raw",
        "bls ces pull clean",
        "fred pull clean",
        "fanniemae sflp pull raw",
    ):
        assert status(argv) == 0
    assert scopes == [
        f"lake.{s}" for s in ("raw.bls", "data.bls.ces", "data.fred", "raw.fanniemae.sflp")
    ]

    def broken(scope: str) -> None:
        raise OSError(f"no room for {scope}")

    monkeypatch.setattr(dd_flock, "pull", broken)
    assert status("orcl pull raw") == 1
    assert capsys.readouterr().err == "dd-scrape: no room for lake.raw.orcl\n"

    mounted(
        monkeypatch,
        planned(key="bls.oews", ran=[], listing=("a", OSError("reset"))),
        planned(key="bls.ces", ran=[], listing=("b", PermissionError("403"))),
        planned(key="bls.sae", ran=[], listing=("c",)),
    )
    assert status("bls discover") == 1
    assert capsys.readouterr().out == "".join(
        f"{name:<45}           1,000 B  2026-10-14T12:30:00Z  data\n" for name in "ab"
    )
