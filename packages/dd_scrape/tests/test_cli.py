"""``dd-scrape``: what it checks before the first request, what a run prints, and what stops it."""

import gzip
import pickle
from collections.abc import Callable, Iterator
from contextlib import suppress
from datetime import UTC, datetime, tzinfo
from functools import partial
from pathlib import Path
from typing import Final, Self, override

import duckdb
import niquests
import polars as pl
import pytest

import dd_flock
from dd_scrape import cli
from dd_scrape._run import Dataset, Landed, Listed, Mode, RawFile, Run, Subset, Task
from dd_scrape.bls import SM, sink_raw_table
from dd_scrape.gleif import code_lists
from duckdata import open_lake, registry, tables

type Lake = Callable[[str], pl.DataFrame]
type Capture = pytest.CaptureFixture[str]
type Scraped = list[tuple[str, Run, Mode]]
"""Every task a ``planned`` dataset ran: its name, its run and its mode."""

MODIFIED: Final = datetime(2026, 10, 14, 12, 30, tzinfo=UTC)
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
    ran: Scraped,
    *tasks: tuple[str, BaseException | None],
    resumes: bool = False,
    stops: bool = False,
) -> Dataset:
    """A dataset of tasks that raise what they are given, else land rows; "none" lands none."""

    def scrape(name: str, problem: BaseException | None, run: Run, mode: Mode) -> list[Landed]:
        ran.append((name, run, mode))
        if problem is not None:
            raise problem
        return [] if name == "none" else [Landed("lake.raw.x.y.z", 1234)]

    def selected(_: tuple[str, ...]) -> list[Task]:
        return [Task(name, partial(scrape, name, problem)) for name, problem in tasks]

    return Dataset(
        "x",
        selected,
        Subset("anything", str),
        resumes=resumes,
        stops=stops,
    )


def test_every_dataset_of_the_lake_is_listed(lake: Lake, capsys: Capture) -> None:
    assert set(cli.DATASETS) == set(registry.DATASETS)
    clean: set[registry.KnownDatasetName] = set()
    with open_lake() as con:
        for key, d in cli.DATASETS.items():
            assert d.modes[0] == "from-scratch"
            tables(con, "raw", key)  # its CatalogException: no migration makes the schema
            with suppress(duckdb.CatalogException):
                clean |= {key} if tables(con, "data", key) else set()
    assert clean == {key for key, d in cli.DATASETS.items() if d.clean}
    assert status("scrape --help") == 0
    out = capsys.readouterr().out
    assert all(f"• {key.replace('.', ' ')} --from-scratch" in out for key in cli.DATASETS)


@pytest.mark.parametrize(
    ("argv", "says"),
    [
        ("scrape bls", "scrape needs exactly one of --from-scratch and --if-changed"),
        (
            "scrape --if-changed --from-scratch bls",
            "scrape needs exactly one of --from-scratch and --if-changed",
        ),
        ("scrape --if-changed bls cse", "bls has no dataset 'cse': oews, ces, sae, qcew"),
        ("scrape --if-changed ukec pef", "ukec.pef has no --if-changed: scrape it --from-scratch"),
        (
            "scrape --if-changed fred",
            "fred.catalog has no --if-changed: scrape it --from-scratch, or name another dataset",
        ),
        ("scrape --from-scratch ukec pef 2024", "ukec.pef is scraped whole: it takes no subset"),
        (
            "scrape --from-scratch fanniemae sflp 2020Q1 2020",
            "fanniemae.sflp has no subset '2020': quarters, e.g. 2020Q1",
        ),
        (
            "scrape --from-scratch gleif golden_copy 20260601-0000 20260701-0000",
            "gleif.golden_copy takes one subset a run: scrape each of the 2 alone",
        ),
        (
            "scrape --from-scratch gleif code_lists roles forms",
            f"gleif.code_lists has no subset 'forms': lists ({', '.join(code_lists.LISTS)})",
        ),
        ("scrape --from-scratch bls ces --resume", "bls.ces has no --resume: run it again without"),
        ("scrape --from-scratch fred series", "fred.series needs FRED_API_KEY (.env)"),
        (
            "scrape --if-changed fanniemae sflp 2020Q1",
            "fanniemae.sflp needs FANNIE_MAE_CLIENT_ID and FANNIE_MAE_CLIENT_SECRET (.env)",
        ),
        (
            "scrape --from-scratch orcl rcl --resume",
            "no run to resume under .cache/raw/orcl/rcl",
        ),
        ("pull raw ukec x", "ukec has no dataset 'x': pef"),
        ("pull clean ukec pef", "ukec.pef is raw only: it has no clean tables"),
        ("pull clean fanniemae", "fanniemae is raw only: it has no clean tables"),
        ("discover fred x", "fred has no dataset 'x': catalog, series"),
        ("discover fred", "fred.catalog, fred.series: there is no list of files, only a crawl"),
        (
            "discover fanniemae",
            "fanniemae.sflp needs FANNIE_MAE_CLIENT_ID and FANNIE_MAE_CLIENT_SECRET (.env)",
        ),
    ],
)
def test_a_usage_error_asks_nothing(argv: str, says: str, lake: Lake, capsys: Capture) -> None:
    assert status(argv) == 2
    assert capsys.readouterr() == ("", f"dd-scrape: {says}\n")
    assert not Path(".cache").exists()


@pytest.mark.parametrize("argv", ["scrape --from-scratch nps", "pull both bls", "discover"])
def test_an_argument_that_does_not_parse_is_a_usage_error(argv: str) -> None:
    assert status(argv) == 2


def test_a_failure_leaves_the_rest_running_and_says_what_is_left(
    lake: Lake, monkeypatch: pytest.MonkeyPatch, capsys: Capture, logs: list[str]
) -> None:
    ran: Scraped = []
    reset = OSError("reset")
    monkeypatch.setattr(
        cli,
        "DATASETS",
        {
            "fred.catalog": planned(ran, ("", reset), resumes=True),
            "fred.series": planned(ran, ("a", None), ("b", reset), ("none", None), ("d", reset)),
            "fanniemae.sflp": planned(ran, ("a", None), ("b", reset), ("c", None), stops=True),
        },
    )
    assert status("scrape --from-scratch fred") == 1
    out, err = capsys.readouterr()
    assert out == f"{'a':<32}         1,234 rows -> lake.raw.x.y.z\n{'none':<32} nothing new\n"
    assert err == (
        "failed; what is left:\n"
        "  just scrape --from-scratch fred catalog --resume\n"
        "  just scrape --from-scratch fred series b d\n"
    )
    assert "fred.catalog: OSError('reset')" in logs
    assert "b: OSError('reset')" in logs
    assert len({run for _, run, _ in ran}) == 1  # one stamp for the datasets of a run

    # --if-changed repeats what was asked; a cache and the stage are carried, quoted for the shell
    monkeypatch.setenv("DD_FLOCK_STAGE_PROJECT", "x")
    with pytest.raises(cli.ScrapeError) as e:
        cli.scrape("fred", "series", "x", "y", if_changed=True, cache=Path("a b"))
    assert str(pickle.loads(pickle.dumps(e.value))) == (  # as DBOS records it  # noqa: S301
        "failed; what is left:\n  just staged scrape --if-changed fred series x y --cache 'a b'"
    )
    monkeypatch.delenv("DD_FLOCK_STAGE_PROJECT")

    ran.clear()
    assert status("scrape --from-scratch fanniemae") == 1
    assert [name for name, _, _ in ran] == ["a", "b"]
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
    monkeypatch.setattr(cli, "datetime", Stopped)
    monkeypatch.setattr(
        cli,
        "DATASETS",
        {
            "bls.ces": planned(ran, ("a", reset), ("b", reset)),
            "bls.sae": planned(ran),
            "fred.series": planned(ran, ("", reset), resumes=True),
        },
    )
    for asked, left, problem in (
        ("bls ces 2024", "bls ces 2024", "b: OSError('reset')"),
        ("bls sae", "bls sae", "bls.sae: LookupError('the source lists no file to scrape')"),
        ("fred series x", "fred series x --resume", "fred.series: OSError('reset')"),
        ("fred series x", "fred series x", "fred.series: FileExistsError(17, 'File exists')"),
    ):
        assert status(f"scrape --from-scratch {asked}") == 1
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
    monkeypatch.setattr(
        cli,
        "DATASETS",
        {
            "bls.oews": planned(
                ran, ("a", OSError("reset")), ("none", None), ("b", problem), ("c", None)
            ),
            "bls.ces": planned(ran, ("d", None)),
            "bls.sae": planned(ran, ("", None), resumes=True),
        },
    )
    code, header = ends
    assert status("scrape --from-scratch bls") == code
    assert [name for name, _, _ in ran] == ["a", "none", "b"]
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
    monkeypatch.setattr(cli, "DATASETS", {"fred.catalog": planned(ran, ("", None), resumes=True)})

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
    assert status("scrape --from-scratch fred catalog --resume") == 0
    out: str = capsys.readouterr().out  # its lines, and not the list it returns
    assert out == f"{'fred.catalog':<32}         1,234 rows -> lake.raw.x.y.z\n"
    latest = Run(datetime(2026, 12, 21, 10, tzinfo=UTC), Path(".cache"))
    assert ran == [("", latest, "from-scratch")]
    assert status("scrape --from-scratch fred catalog --cache elsewhere") == 0

    for p in held:
        p.rename(p.with_suffix(".parquet"))
    landed("2026-12-21 10:00:00Z")
    capsys.readouterr()
    assert status("scrape --from-scratch fred catalog --resume") == 2
    assert capsys.readouterr().err == (
        "dd-scrape: fred.catalog: the latest run, 2026-12-21T10:00:00Z, has landed: "
        "scrape without --resume\n"
    )

    # but with documents, which land in many transactions: its tasks leave out what has landed
    lake("create table lake.raw.fred.catalog.documents as from lake.raw.fred.catalog.sources")
    assert status("scrape --from-scratch fred catalog --resume") == 0

    landed("2099-01-01 00:00:00Z")
    assert status("scrape --from-scratch fred catalog") == 2
    assert "lake.raw.fred.catalog.sources holds a run later than" in capsys.readouterr().err
    for p in Path("duckdata").rglob("documents/*.parquet"):
        p.unlink()  # what a run compares its downloads with
    assert status("scrape --from-scratch fred catalog") == 2
    assert "are not on this machine: just pull raw fred catalog" in capsys.readouterr().err
    assert len(ran) == 3


def test_if_changed_needs_the_raw_files_whatever_the_subset(
    lake: Lake, tmp_path: Path, capsys: Capture
) -> None:
    (src := tmp_path / "footnote.gz").write_bytes(
        gzip.compress(b"footnote_code\tfootnote_text\r\nA\tNo data.\r\n")
    )
    sink_raw_table(SM, "sm.footnote", RawFile(src, MODIFIED), MODIFIED)
    for p in Path("duckdata").rglob("*.parquet"):
        p.unlink()
    assert status("scrape --if-changed bls sae sm.series") == 2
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
    assert status("scrape --from-scratch ukec pef") == 2
    assert "raw.ukec.pef" in capsys.readouterr().err


def test_pull_downloads_a_scope_and_discover_lists_until_refused(
    monkeypatch: pytest.MonkeyPatch, capsys: Capture
) -> None:
    scopes: list[str] = []
    monkeypatch.setattr(dd_flock, "pull", scopes.append)
    for scope in ("raw bls", "clean bls ces", "clean fred", "raw fanniemae sflp"):
        assert status(f"pull {scope}") == 0
    assert scopes == [
        f"lake.{s}" for s in ("raw.bls", "data.bls.ces", "data.fred", "raw.fanniemae.sflp")
    ]

    def broken(scope: str) -> None:
        raise OSError(f"no room for {scope}")

    monkeypatch.setattr(dd_flock, "pull", broken)
    assert status("pull raw orcl") == 1
    assert capsys.readouterr().err == "dd-scrape: no room for lake.raw.orcl\n"

    def listing(*files: str, problem: Exception | None = None) -> Iterator[Listed]:
        for name in files:
            yield Listed(name, 1_000, MODIFIED, "data")
        if problem:
            raise problem

    listed = planned([])._replace
    monkeypatch.setattr(
        cli,
        "DATASETS",
        {
            "bls.oews": listed(discover=partial(listing, "a", problem=OSError("reset"))),
            "bls.ces": listed(discover=partial(listing, "b", problem=PermissionError("403"))),
            "bls.sae": listed(discover=partial(listing, "c")),
        },
    )
    assert status("discover bls") == 1
    assert capsys.readouterr().out == "".join(
        f"{name:<45}           1,000 B  2026-10-14T12:30:00Z  data\n" for name in "ab"
    )
