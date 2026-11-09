"""The primitives: file names and URLs, the gzipped raw file, the HEAD, the lake's record."""

import gzip
from collections.abc import Callable, Iterator, Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Final

import duckdb
import polars as pl
import pytest

from dd_scrape.bls import (
    CE,
    OE,
    SM,
    BlsDatabase,
    Run,
    file_schema,
    file_url,
    is_data_file,
    replace_raw_table,
    served_modified,
    store_raw,
    table_modified,
)
from duckdata import LAKE
from incubate import load_incubator

MODIFIED: Final = datetime(2026, 10, 14, 12, 30, 0, tzinfo=UTC)
"""Its ``RUN_STAMP`` is ``20261014T123000Z``; ``Wed, 14 Oct 2026 12:30:00 GMT`` as an HTTP date."""
BODY: Final = b"footnote_code\tfootnote_text\r\nA\tData unavailable.\r\n" * 40
type Lake = Callable[[str], pl.DataFrame]
type Check = Callable[[BlsDatabase, str], object]
type Serve = Callable[[int, Mapping[str, str], bytes], list[tuple[str, str, dict[str, str]]]]


def test_file_url_schema_and_lake(monkeypatch: pytest.MonkeyPatch) -> None:
    assert file_url(OE, "oe.series") == "https://download.bls.gov/pub/time.series/oe/oe.series"
    assert is_data_file("ce.data.00a.TotalNonfarm.Employment", CE)
    assert file_schema(CE, "ce.data.0.AllCESSeries").names()[0] == "series_id"  # DATA_SCHEMA
    assert file_schema(SM, "sm.area") is SM.schemas["sm.area"]
    monkeypatch.syspath_prepend(repo := Path(__file__).resolve().parents[3])
    monkeypatch.chdir(repo)
    assert load_incubator().lake() == LAKE  # a copy of incubator.lake_database(): keep in step


@pytest.mark.parametrize(
    ("check", "name"),
    [
        (file_url, "sm.data.1.AllData"),  # another database's
        (file_schema, "ce.data.\uff10"),  # a fullwidth digit
        (served_modified, "ce.data.../etc"),  # nothing that could leave the directory
        (table_modified, "ce.series; drop table x"),
    ],
)
def test_a_name_not_of_the_database_is_refused_before_io(
    check: Check, name: str, serve: Serve, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    sent = serve(200, {"Last-Modified": "Wed, 14 Oct 2026 12:30:00 GMT"}, b"")
    monkeypatch.chdir(tmp_path)  # no lake here: attaching one would be a duckdb.Error
    with pytest.raises(ValueError, match="not a ce file"):
        check(CE, name)
    assert sent == []
    assert list(tmp_path.iterdir()) == []


def test_store_raw_is_stamped_and_atomic(tmp_path: Path) -> None:
    run = Run(datetime(2026, 11, 7, 8, tzinfo=UTC), tmp_path)
    run.dir.mkdir()
    dest: Path = store_raw(run, "ce.footnote", MODIFIED, [BODY[:100], BODY[100:]])
    assert dest == run.dir / "ce.footnote_20261014T123000Z.gz"
    assert gzip.decompress(dest.read_bytes()) == BODY
    assert dest.read_bytes()[4:8] == int(MODIFIED.timestamp()).to_bytes(4, "little")  # mtime
    dest.unlink()

    def broken() -> Iterator[bytes]:
        yield BODY[:100]
        raise OSError("connection reset")

    with pytest.raises(OSError, match="connection reset"):
        store_raw(run, "ce.footnote", MODIFIED, broken())
    assert list(run.dir.iterdir()) == []  # the partly written .gz is deleted


def test_served_modified_is_one_head(serve: Serve, naps: list[float], logs: list[str]) -> None:
    url = "https://download.bls.gov/pub/time.series/sm/sm.footnote"
    sent = serve(200, {"Last-Modified": "Wed, 14 Oct 2026 12:30:00 GMT"}, b"")
    served: datetime = served_modified(SM, "sm.footnote")
    assert (served, served.tzinfo) == (MODIFIED, UTC)
    assert [(m, u) for m, u, _ in sent] == [("HEAD", url)]
    assert naps == [1.0]  # SESSION's pre_request hook
    assert f"HEAD {url}" in logs
    sent = serve(200, {"Content-Length": "0"}, b"")
    with pytest.raises(ValueError, match=r"sm\.footnote: HEAD without a Last-Modified"):
        served_modified(SM, "sm.footnote")
    assert len(sent) == 1  # not retried: the server will not grow a header


def test_table_modified_reads_what_the_sink_wrote(lake: Lake, tmp_path: Path) -> None:
    assert table_modified(CE, "ce.footnote") is None  # the time.series sink creates its tables
    (src := tmp_path / "ce.footnote").write_bytes(BODY)
    assert replace_raw_table(
        CE, src.name, src, quoted=False, extracted_at=datetime.now(UTC), src_modified_at=MODIFIED
    )
    snapshots = lake("select count(*) as n from lake.snapshots()")
    assert table_modified(CE, "ce.footnote") == MODIFIED  # the upload, not the run's start
    # attached read only: the lookup commits nothing, not even an empty snapshot
    assert lake("select count(*) as n from lake.snapshots()").equals(snapshots)
    lake("delete from lake.bls.raw.ce_footnote")
    assert table_modified(CE, "ce.footnote") is None  # empty
    lake("drop schema lake.bls.raw cascade")  # as if V1 had never run
    with pytest.raises(duckdb.CatalogException, match=r"ce\.footnote: the lake has no bls\.raw"):
        table_modified(CE, "ce.footnote")
