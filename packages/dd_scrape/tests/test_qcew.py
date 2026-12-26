"""QCEW: a yearly file lands whole, all its quarters, beside the uploads of it the lake holds."""

import io
import zipfile
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime
from email.utils import format_datetime
from pathlib import Path
from typing import Final, Literal

import duckdb
import polars as pl
import pytest

from dd_scrape._dataset import Flags, plan
from dd_scrape._run import Landed, Run
from dd_scrape.bls import QCEW, qcew
from dd_scrape.bls._common import lacks
from duckdata import AS_AT_DATE, SOURCED_AT, current

type Lake = Callable[[str], pl.DataFrame]
type Mode = Literal["if-changed", "from-scratch"]
type Serve = Callable[[int, Mapping[str, str], bytes], list[tuple[str, str, dict[str, str]]]]

NAME: Final = "qcew.2024_qtrly_singlefile"
TABLE: Final = "lake.raw.bls.qcew.qtrly_singlefile"
OLDEST, FIRST, SECOND = (datetime(2025, month, 5, 13, 0, 0, tzinfo=UTC) for month in (1, 3, 6))
"""Three uploads of ``NAME``."""


def singlefile(*quarters: str, year: str = "2024", named: bool = False) -> bytes:
    """The CSV of one row per quarter, every cell of its column's type; ``named`` as ``download``
    stores it, with ``NAME`` in each row."""
    cols: list[str] = [c for c in qcew.DATA_SCHEMAS["qtrly"] if named or c != "filename"]

    def cell(c: str, q: str) -> str:
        match c, qcew.DATA_SCHEMAS["qtrly"][c]:
            case ("qtr", _):
                return f'"{q}"'
            case ("year", _):
                return year
            case ("filename", _):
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


def test_a_file_lands_whole_beside_the_uploads_held(
    serve: Serve, lake: Lake, tmp_path: Path
) -> None:
    """What each mode requests, lands and leaves current, of uploads with different quarters."""
    runs = [
        Run(QCEW.facts.key, datetime(2025, 10, day, 8, 0, 0, tzinfo=UTC), tmp_path)
        for day in range(1, 6)
    ]
    for run in runs:
        run.dir.mkdir(parents=True)

    def scraped(
        run: Run, mode: Mode, at: datetime, *quarters: str, name: str = NAME
    ) -> tuple[Sequence[Landed], list[str]]:
        """What a scrape landed, and the methods of its requests, BLS serving that upload."""
        with zipfile.ZipFile(buf := io.BytesIO(), "w") as zf:
            zf.writestr("singlefile.csv", singlefile(*quarters, year=name[5:9]))
        sent = serve(200, {"Last-Modified": format_datetime(at, usegmt=True)}, buf.getvalue())
        landing = plan(QCEW, QCEW.land, resumes=False).tasks(
            (name,), Flags(if_changed=mode == "if-changed")
        )[name]
        return landing(run), [method for method, *_ in sent]

    def read() -> list[tuple[object, ...]]:
        return lake(
            f"select qtr, {AS_AT_DATE}, {SOURCED_AT} from "  # noqa: S608
            f"{current(TABLE, filename=NAME)} order by qtr"
        ).rows()

    one, two, three, four, five = runs
    # the lake holds nothing of the file: no HEAD
    assert scraped(one, "if-changed", FIRST, "1", "2", "3") == ([Landed(TABLE, 3)], ["GET"])
    # another file of the same table is another unit, which the same run may land
    other = "qcew.2023_qtrly_singlefile"
    assert scraped(one, "if-changed", FIRST, "1", name=other) == ([Landed(TABLE, 1)], ["GET"])
    assert scraped(two, "if-changed", FIRST, "1", "2", "3") == ([], ["HEAD"])
    assert not lacks(QCEW.facts.key, NAME, QCEW.url(NAME))
    assert scraped(two, "from-scratch", FIRST, "1", "2", "3") == ([Landed(TABLE, 3)], ["GET"])
    assert read() == [(q, FIRST, two.sourced_at) for q in "123"]
    # the unit is the file: a quarter that a newer upload lacks is not current
    assert scraped(three, "if-changed", SECOND, "1", "2") == ([Landed(TABLE, 2)], ["HEAD", "GET"])
    newest = [(q, SECOND, three.sourced_at) for q in "12"]
    assert read() == newest
    # BLS rolls back: an upload held is nothing new, one not held lands but is not current
    assert scraped(four, "if-changed", FIRST, "1", "2", "3") == ([], ["HEAD"])
    assert scraped(four, "if-changed", OLDEST, "4") == ([Landed(TABLE, 1)], ["HEAD", "GET"])
    assert read() == newest
    # a quarter that no quarterly file publishes, as any bad token, lands none of the file
    held: int = lake(f"from {TABLE}").height
    with pytest.raises(duckdb.InvalidInputException, match="replace_strict"):
        scraped(five, "from-scratch", SECOND, "1", "A")
    # and so does a row of another year than the file's name says
    with zipfile.ZipFile(buf := io.BytesIO(), "w") as zf:
        zf.writestr("singlefile.csv", singlefile("1", "2", year="2023"))
    serve(200, {"Last-Modified": format_datetime(SECOND, usegmt=True)}, buf.getvalue())
    with pytest.raises(ValueError, match=r"are \[\(2, 2\)\]"):
        plan(QCEW, QCEW.land, resumes=False).tasks((NAME,), Flags(if_changed=False))[NAME](five)
    assert lake(f"from {TABLE}").height == held == 10


def test_a_subset_is_years_and_file_names(serve: Serve) -> None:
    """The yearly files are those the download page links; a token is checked before it is read."""
    data = [f"qcew.{y}_{k}_singlefile" for y in (2023, 2024) for k in ("annual", "qtrly")]
    hrefs = [*map(QCEW.url, data), "https://data.bls.gov/cew/data/files/2024/sic/x.zip"]
    page = "".join(f'<a href="{href}">' for href in hrefs).encode()

    def names(*subset: str) -> tuple[list[str], int]:
        """The files, and how many requests naming them took."""
        sent = serve(200, {}, page)
        return [*QCEW.parts(subset)], len(sent)

    assert names() == ([*qcew.TITLES, *data], 1)
    assert names("2024") == (data[2:], 1)
    assert names("2024", "qcew.area_titles", data[2]) == ([*["qcew.area_titles"], *data[2:]], 1)
    assert names("qcew.size_titles") == (["qcew.size_titles"], 0)
    with pytest.raises(LookupError, match=r"links no file of 1989, 2025$"):
        names("2024", "1989", "2025")
    serve(200, {}, b"")
    with pytest.raises(LookupError, match="links no data file"):
        QCEW.parts(())
    for token in ("2024", "qcew.area_titles", data[0]):
        QCEW.check(token)
    for token in (
        "2024Q1",
        "24",
        "\u0662\u0660\u0662\u0664",
        "qcew.2024_sic_singlefile",
        "area_titles",
    ):
        with pytest.raises(ValueError, match="not a qcew file"):
            QCEW.check(token)
