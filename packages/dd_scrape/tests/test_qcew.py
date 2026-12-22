"""QCEW: a yearly file's quarters land beside the uploads the lake holds, never replacing them."""

import io
import zipfile
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from email.utils import format_datetime
from pathlib import Path
from typing import Final

import polars as pl
import pytest

from dd_scrape.bls import FetchResult, QcewArgs, Run, qcew
from duckdata import AS_AT_DATE, SOURCED_AT, current

type Lake = Callable[[str], pl.DataFrame]
type Serve = Callable[[int, Mapping[str, str], bytes], list[tuple[str, str, dict[str, str]]]]

NAME: Final = "qcew.2024_qtrly_singlefile"
TABLE: Final = "lake.raw.bls.qcew.qtrly_singlefile"
FIRST: Final = datetime(2025, 3, 5, 13, 0, 0, tzinfo=UTC)
SECOND: Final = datetime(2025, 6, 4, 13, 0, 0, tzinfo=UTC)
THIRD: Final = datetime(2025, 9, 3, 13, 0, 0, tzinfo=UTC)


def singlefile(*quarters: str, year: str = "2024", named: bool = False) -> bytes:
    """The CSV of one row per quarter, every cell of its column's type; ``named`` as ``download``
    stores it, with ``NAME`` in each row."""
    cols: list[str] = [c for c in qcew.QCEW_QTRLY_SCHEMA if named or c != qcew.FILENAME]

    def cell(c: str, q: str) -> str:
        match c, qcew.QCEW_QTRLY_SCHEMA[c]:
            case ("qtr", _):
                return f'"{q}"'
            case ("year", _):
                return year
            case (qcew.FILENAME, _):
                return f'"{NAME}"'
            case (_, pl.String):
                return '""' if c.endswith("disclosure_code") else '"x"'
            case (_, pl.Float64):
                return "1.5"
            case _:
                return "1"

    lines: list[str] = [",".join(f'"{c}"' for c in cols)]
    lines += [",".join(cell(c, q) for c in cols) for q in quarters]
    return ("\r\n".join(lines) + "\r\n").encode()


def upload(*quarters: str) -> bytes:
    """A ``2024_qtrly_singlefile.zip`` of ``singlefile``."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("2024.q1-q4.singlefile.csv", singlefile(*quarters))
    return buf.getvalue()


def started(tmp_path: Path, day: int) -> Run:
    run = Run(datetime(2025, 10, day, 8, 0, 0, tzinfo=UTC), tmp_path)
    run.dir("bls.qcew").mkdir(parents=True)
    return run


def test_quarters_land_beside_the_uploads_held(serve: Serve, lake: Lake, tmp_path: Path) -> None:
    """A whole fetch, a ``--quarter`` fetch of a newer upload, the whole file caught up, forced
    copies, and a clash: what each requests, lands and leaves current.
    """

    def offer(at: datetime, *quarters: str) -> list[tuple[str, str, dict[str, str]]]:
        return serve(200, {"Last-Modified": format_datetime(at, usegmt=True)}, upload(*quarters))

    def fetched(run: Run, *, qtr: qcew.Qtr | None = None, force: bool = False) -> FetchResult:
        return qcew.fetch(run, NAME, QcewArgs(qtr=qtr, force=force))

    def landings() -> list[tuple[object, ...]]:
        return (
            lake(f"select qtr, {AS_AT_DATE}, {SOURCED_AT}, count(*) as n from {TABLE} group by all")  # noqa: S608
            .sort("qtr", SOURCED_AT)
            .rows()
        )

    one, two, three = started(tmp_path, 1), started(tmp_path, 2), started(tmp_path, 3)
    # never sunk: straight to the GET, every quarter landed
    sent = offer(FIRST, "1", "2")
    assert fetched(one).rows == 2
    assert [m for m, *_ in sent] == ["GET"]
    assert qcew.held_uploads(NAME) == {"1": {FIRST}, "2": {FIRST}}
    # the upload held: one HEAD, nothing written
    sent = offer(FIRST, "1", "2")
    assert fetched(one) == FetchResult(NAME, "unchanged", FIRST, 0, 0, TABLE)
    assert [m for m, *_ in sent] == ["HEAD"]
    # a newer upload, one quarter of it: that quarter, and the quarter the lake had no row of
    sent = offer(SECOND, "1", "2", "3")
    assert fetched(two, qtr="1").rows == 2
    assert [m for m, *_ in sent] == ["HEAD", "GET"]
    assert fetched(two, qtr="1").status == "unchanged"  # its quarter holds the upload served
    # the whole file again: Q2 alone lacks the upload
    assert fetched(two).rows == 1
    # forced in a run that landed every quarter of this upload: nothing lands twice
    assert fetched(two, force=True).rows == 0
    # forced in a new run: a second copy of each quarter, the one readers take
    assert fetched(three, force=True).rows == 3
    s1, s2, s3 = one.sourced_at, two.sourced_at, three.sourced_at
    assert landings() == [
        ("1", FIRST, s1, 1),
        ("1", SECOND, s2, 1),
        ("1", SECOND, s3, 1),
        ("2", FIRST, s1, 1),
        ("2", SECOND, s2, 1),
        ("2", SECOND, s3, 1),
        ("3", SECOND, s2, 1),
        ("3", SECOND, s3, 1),
    ]
    read: pl.DataFrame = lake(
        f"select qtr, {SOURCED_AT} from {TABLE} "  # noqa: S608
        f"where {current(TABLE, filename=NAME, year=2024)} order by qtr"
    )
    assert read.rows() == [("1", s3), ("2", s3), ("3", s3)]
    # BLS re-posts mid-run: a quarter this run landed from another upload writes nothing
    offer(THIRD, "1", "2", "3")
    with pytest.raises(ValueError, match=r"landed quarter '2' from another upload"):
        fetched(three, qtr="2", force=True)
    with pytest.raises(ValueError, match="no rows of quarter 4"):
        fetched(three, qtr="4", force=True)
    with pytest.raises(ValueError, match="only of a qcew"):
        qcew.fetch(three, "qcew.area_titles", QcewArgs(qtr="1"))
    assert len(landings()) == 8
