"""``dd-scrape``: what it checks before the first request, what a run prints, and what stops it."""

import gzip
from collections.abc import Callable, Iterator
from contextlib import suppress
from datetime import UTC, datetime
from functools import partial
from pathlib import Path
from typing import Final, get_args

import duckdb
import niquests
import polars as pl
import pytest

import dd_flock
from dd_scrape import cli
from dd_scrape._run import Dataset, Landed, Listed, Mode, Run, Subset, Task
from dd_scrape.bls import SM, qcew, sink_raw_table
from dd_scrape.ffiec.hmda import _lake as hmda
from duckdata import DataSet, open_lake, tables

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
        cli.app(argv.split())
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
    assert set(cli.DATASETS) == set(get_args(DataSet.__value__))
    assert {key.partition(".")[0] for key in cli.DATASETS} == set(get_args(cli.Source.__value__))
    clean: set[DataSet] = set()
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


@pytest.mark.parametrize(
    ("key", "good", "bad"),
    [
        ("bls.oews", "oe.series oe.data.1.AllData oe.oesm24all", ("ce.series", "2024", "../oe")),
        ("bls.ces", "ce.series ce.data.0.AllCESSeries", ("sm.series", "ce.data.a/b", "ce.nope")),
        ("bls.sae", "sm.series sm.data.1.AllData", ("ce.series", "sm.data.")),
        (
            "bls.qcew",
            "2024 qcew.area_titles qcew.2024_annual_singlefile",
            ("2024-Q1", "24", "area_titles", "qcew.2024_q1"),
        ),
        (
            "ffiec.hmda",
            "2024 snapshot dynamic hmda.snapshot_2024_lar",
            ("lar", "ts", "snapshot_2024", "24", "hmda.snapshot_2024_panel"),
        ),
        ("fanniemae.sflp", "2020Q1 2000Q4", ("2020", "2020Q5", "2020q1", "1999Q4")),
        ("fred.series", "SP500 dff A_1", ("SP-500", "a/b", "", "é")),
    ],
)
def test_a_subset_is_checked_offline(key: DataSet, good: str, bad: tuple[str, ...]) -> None:
    subset = cli.DATASETS[key].subset
    assert subset is not None
    for token in good.split():
        subset.check(token)
    for token in bad:
        with pytest.raises(ValueError, match="not a"):
            subset.check(token)


def test_a_subset_selects_tasks(monkeypatch: pytest.MonkeyPatch) -> None:
    def names(key: DataSet, *subset: str) -> list[str]:
        return [task.name for task in cli.DATASETS[key].tasks(subset)]

    def published(products: tuple[str, ...] = ("snapshot", "dynamic")) -> Iterator[Listed]:
        for product in products:
            for year in (2023, 2024):
                yield Listed(f"hmda.{product}_{year}_ts", 1, MODIFIED)

    monkeypatch.setattr(hmda, "discover", published)
    assert len(names("ffiec.hmda")) == 4
    assert names("ffiec.hmda", "2024", "snapshot") == ["hmda.snapshot_2024_ts"]
    assert names("ffiec.hmda", "dynamic", "hmda.snapshot_2023_lar") == [
        "hmda.snapshot_2023_lar",
        "hmda.dynamic_2023_ts",
        "hmda.dynamic_2024_ts",
    ]
    with pytest.raises(LookupError, match="2031"):
        names("ffiec.hmda", "2031")

    linked = ("qcew.area_titles", "qcew.2023_annual_singlefile", "qcew.2024_annual_singlefile")
    monkeypatch.setattr(qcew, "defaults", lambda: linked)
    assert names("bls.qcew") == [*linked]
    assert names("bls.qcew", "2024", linked[0], linked[2]) == [linked[0], linked[2]]
    with pytest.raises(LookupError, match="2031"):
        names("bls.qcew", "2024", "2031")

    # offline: the names are the tasks, each once; a crawl is one task whatever its subset
    assert names("bls.sae", "sm.series", "sm.area", "sm.series") == ["sm.series", "sm.area"]
    assert names("fanniemae.sflp", "2020Q1", "2019Q4") == ["2020Q1", "2019Q4"]
    assert names("fred.series", "dff", "SP500") == [""]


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
    assert cli.scrape("fred", "series", "x", "y", if_changed=True, cache=Path("a b")) == 1
    assert capsys.readouterr().err == (
        "failed; what is left:\n  just staged scrape --if-changed fred series x y --cache 'a b'\n"
    )
    monkeypatch.delenv("DD_FLOCK_STAGE_PROJECT")

    ran.clear()
    assert status("scrape --from-scratch fanniemae") == 1
    assert [name for name, _, _ in ran] == ["a", "b"]
    assert capsys.readouterr().err == (
        "failed; what is left:\n  just scrape --from-scratch fanniemae sflp b c\n"
    )


@pytest.mark.parametrize(
    ("problem", "header"),
    [
        (PermissionError("403"), "failed; once its cause is fixed, what is left:"),
        (KeyboardInterrupt(), "failed; what is left:"),
    ],
)
def test_a_refusal_or_ctrl_c_ends_the_run(
    problem: BaseException,
    header: str,
    lake: Lake,
    monkeypatch: pytest.MonkeyPatch,
    capsys: Capture,
) -> None:
    ran: Scraped = []
    monkeypatch.setattr(
        cli,
        "DATASETS",
        {
            "bls.oews": planned(ran, ("a", OSError("reset")), ("b", problem), ("c", None)),
            "bls.ces": planned(ran, ("d", None)),
            "bls.sae": planned(ran, ("", None), resumes=True),
        },
    )
    assert status("scrape --from-scratch bls") == 1
    assert [name for name, _, _ in ran] == ["a", "b"]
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

    landed("2099-01-01 00:00:00Z")
    assert status("scrape --from-scratch fred catalog") == 2
    assert "lake.raw.fred.catalog.sources holds a run later than" in capsys.readouterr().err
    assert len(ran) == 2


def test_if_changed_needs_the_raw_files_whatever_the_subset(
    lake: Lake, tmp_path: Path, capsys: Capture
) -> None:
    (src := tmp_path / "footnote.gz").write_bytes(
        gzip.compress(b"footnote_code\tfootnote_text\r\nA\tNo data.\r\n")
    )
    sink_raw_table(SM, "sm.footnote", src, quoted=False, as_at=MODIFIED, sourced_at=MODIFIED)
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
    assert scopes == ["raw.bls", "data.bls.ces", "data.fred", "raw.fanniemae.sflp"]

    def broken(scope: str) -> None:
        raise OSError(f"no room for {scope}")

    monkeypatch.setattr(dd_flock, "pull", broken)
    assert status("pull raw orcl") == 1
    assert capsys.readouterr().err == "dd-scrape: no room for raw.orcl\n"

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
