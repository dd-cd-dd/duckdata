from datetime import UTC, datetime
from pathlib import Path
from typing import get_args

import pytest

from dd_scrape._run import CACHE_ROOT, RUN_STAMP, FetchResult, RawFile, Run
from duckdata import DataSet

SOURCED: datetime = datetime(2026, 11, 11, 18, 0, 5, tzinfo=UTC)
DATASETS: tuple[DataSet, ...] = (
    "bls.oews",
    "bls.ces",
    "bls.sae",
    "bls.qcew",
    "ffiec.hmda",
    "fred.catalog",
    "fred.series",
)


def test_stamp_format_is_iso_basic_utc_seconds() -> None:
    assert RUN_STAMP == "%Y%m%dT%H%M%SZ"
    assert f"{SOURCED:{RUN_STAMP}}" == "20261111T180005Z"
    assert datetime.strptime("20261111T180005Z", RUN_STAMP).replace(tzinfo=UTC) == SOURCED
    assert Path(".cache") == CACHE_ROOT


@pytest.mark.parametrize(
    ("dataset", "expected"),
    [
        ("bls.oews", ".cache/raw/bls/oews/20261111T180005Z"),
        ("bls.ces", ".cache/raw/bls/ces/20261111T180005Z"),
        ("bls.sae", ".cache/raw/bls/sae/20261111T180005Z"),
        ("bls.qcew", ".cache/raw/bls/qcew/20261111T180005Z"),
        ("ffiec.hmda", ".cache/raw/ffiec/hmda/20261111T180005Z"),
        ("fred.catalog", ".cache/raw/fred/catalog/20261111T180005Z"),
        ("fred.series", ".cache/raw/fred/series/20261111T180005Z"),
    ],
)
def test_run_dir_mirrors_the_lake_path(dataset: DataSet, expected: str) -> None:
    assert Run(SOURCED, CACHE_ROOT).dir(dataset) == Path(expected)


def test_every_dataset_has_its_own_directory_under_one_stamp(tmp_path: Path) -> None:
    assert get_args(DataSet.__value__) == DATASETS
    run: Run = Run(SOURCED, tmp_path)
    dirs: list[Path] = [run.dir(d) for d in DATASETS]
    assert len(set(dirs)) == len(DATASETS)
    assert {d.name for d in dirs} == {f"{run.sourced_at:{RUN_STAMP}}"}
    assert [d.relative_to(tmp_path).parts[:-1] for d in dirs] == [
        ("raw", *d.split(".")) for d in DATASETS
    ]
    # fetch creates each without exist_ok: a second run of one dataset in the same second fails
    # rather than sharing a directory, while another dataset's directory is unaffected
    for d in dirs:
        d.mkdir(parents=True)
    with pytest.raises(FileExistsError):
        run.dir("bls.oews").mkdir(parents=True)


def test_raw_file_and_fetch_result_carry_as_at(tmp_path: Path) -> None:
    as_at: datetime = datetime(2026, 5, 15, 14, 0, tzinfo=UTC)
    run: Run = Run(SOURCED, tmp_path)
    raw: RawFile = RawFile(run.dir("bls.oews") / f"oe.series_{as_at:{RUN_STAMP}}.gz", as_at)
    assert raw.path.relative_to(tmp_path) == Path(
        "raw/bls/oews/20261111T180005Z/oe.series_20260515T140000Z.gz"
    )
    assert FetchResult._fields == ("name", "status", "as_at", "bytes", "rows", "table")
    result: FetchResult = FetchResult(
        "oe.series", "unchanged", raw.as_at, 0, 0, "lake.raw.bls.oews.series"
    )
    assert result.as_at == as_at
