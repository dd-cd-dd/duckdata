"""RCL (``dd_scrape.orcl.rcl``): a Visualforce table's counter and its next-page postback, which
failed responses are asked for again, and a crawl's landing."""

import shutil
from collections.abc import Callable, Mapping
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Final, get_args

import duckdb
import polars as pl
import pytest

from dd_scrape import _run
from dd_scrape._run import Landed, Run
from dd_scrape.bls import _common
from dd_scrape.orcl.rcl import _lake, _source
from dd_scrape.orcl.rcl._register import pagers
from duckdata import AS_AT_DATE, EFFECTIVE_DATE, SOURCED_AT, current
from duckdata.registry import table

type Lake = Callable[[str], pl.DataFrame]

FORM: Final = "j_id0:j_id1:j_id76:j_id77:j_id78"
PAGE: Final = (
    f'<div id="{FORM}:consultancySearchRecordCountTop" class="clrPageCount">'
    "Displaying 51-100 of 317.</div>"
    f'<a href="#" id="{FORM}:j_id83" name="{FORM}:j_id83" onclick="A4J.AJAX.Submit('
    f"'{FORM}',event,{{'parameters':{{}}}} );return false;\">Previous Page</a>"
    f'<a href="#" id="{FORM}:j_id87" name="{FORM}:j_id87" onclick="A4J.AJAX.Submit('
    f"'{FORM}',event,{{'parameters':{{}}}} );return false;\">Next Page</a>"
    '<input type="hidden" name="com.salesforce.visualforce.ViewState" value="a&#43;b" />'
)
"""A search page's lobbyist table, cut down: page 2 of 7, a Previous link before the Next."""
CELLS: Final[Mapping[object, object]] = {
    pl.String: "{}",  # json too
    pl.List: list[str](),
    pl.Binary: b"%PDF-",
    pl.Boolean: True,
    pl.Date: date(2026, 12, 4),
    pl.Datetime: datetime(2026, 12, 4, tzinfo=UTC),
    pl.Int32: 1,
    pl.Int64: 1,
}
"""A value of each type the lake's tables have."""


def test_pagers_asks_for_the_next_page_not_the_previous() -> None:
    [pager] = pagers(PAGE.encode())
    assert (pager.name, pager.first, pager.last, pager.of) == (
        "consultancySearchRecordCountTop",
        51,
        100,
        317,
    )
    assert pager.following == {
        "AJAXREQUEST": "_viewRoot",
        FORM: FORM,
        "com.salesforce.visualforce.ViewState": "a+b",
        f"{FORM}:j_id87": f"{FORM}:j_id87",
    }


def test_pagers_refuses_a_cut_table_it_cannot_page() -> None:
    with pytest.raises(ValueError, match="no Next link"):
        pagers(PAGE.replace(">Next Page</a>", ">Next Page</span>").encode())
    assert pagers(PAGE.replace("51-100 of 317", "301-317 of 317").encode())[0].following == {}


@pytest.mark.parametrize(
    ("status", "headers", "body", "form", "waits"),
    [
        (200, {}, b"<html><body>cut short", None, [5, 10, 20]),
        (507, {}, b"<html></html>", {"link": "link"}, [5, 10, 20]),  # a postback, and any 5xx
        (429, {"Retry-After": "60"}, b"", None, [65, 70, 80]),
        (403, {}, b"", None, []),
    ],
)
def test_request_repeats_what_may_pass_and_calls_a_403_or_a_lasting_429_a_refusal(
    monkeypatch: pytest.MonkeyPatch,
    *,
    naps: list[float],
    serve: Callable[[int, Mapping[str, str], bytes], list[tuple[str, str, dict[str, str]]]],
    status: int,
    headers: dict[str, str],
    body: bytes,
    form: dict[str, str] | None,
    waits: list[int],
) -> None:
    sent = serve(
        status,
        {
            "Content-Type": "text/html;charset=UTF-8",
            "Date": "Mon, 21 Dec 2026 08:00:00 GMT",
            **headers,
        },
        body,
    )
    monkeypatch.setitem(_source.SESSION.adapters, "https://", _common.SESSION.adapters["https://"])
    with pytest.raises(PermissionError if status in (403, 429) else _source.TransientError):
        _source.request(f"{_source.SITE}/CLR_Search", form)
    assert [method for method, _, _ in sent] == ["POST" if form else "GET"] * (len(waits) + 1)
    assert [int(s) for s in naps] == waits  # the jitter is under 1 s


def test_a_crawl_lands_whole_beside_the_last_whose_files_are_elsewhere(
    lake: Lake, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    runs = [Run(datetime(2026, 12, day, tzinfo=UTC), tmp_path) for day in (4, 5, 6)]
    names: tuple[_lake.Table, ...] = get_args(_lake.Table.__value__)
    targets: dict[_lake.Table, str] = {name: table("raw", "orcl.rcl", name) for name in names}
    built: dict[_lake.Table, pl.DataFrame] = {
        name: pl.DataFrame({c: [CELLS[t.base_type()]] for c, t in schema.items()}, schema=schema)
        .drop(SOURCED_AT)
        .rename({EFFECTIVE_DATE: "effective", AS_AT_DATE: "as_at"})
        for name, target in targets.items()
        for schema in [lake(f"from {target} limit 0").schema]
    }
    monkeypatch.setattr(_lake, "frames", {run.dir("orcl.rcl"): built for run in runs}.__getitem__)
    first, second, third = runs

    assert _lake.land(first) == [Landed(target, 1) for target in targets.values()]
    Path("duckdata").rename("elsewhere")
    assert _lake.land(second) == [Landed(target, 1) for target in targets.values()]
    shutil.copytree("elsewhere", "duckdata", dirs_exist_ok=True)
    with pytest.raises(ValueError, match="the run of 2026-12-05T00:00:00Z has landed already"):
        _lake.land(second)

    def miscounted(
        con: duckdb.DuckDBPyConnection, name: str, frame: pl.LazyFrame, rows: int
    ) -> Landed:
        return _run.insert(con, name, frame, rows + (name == targets["accounts_media"]))

    with monkeypatch.context() as m:
        m.setattr(_lake, "insert", miscounted)  # the last table's rows are not the frame's
        with pytest.raises(ValueError, match="the lake wrote"):
            _lake.land(third)
    built["accounts_media"] = built["accounts_media"].with_columns(id=pl.lit(None, pl.String))
    with pytest.raises(duckdb.ConstraintException):
        _lake.land(third)
    for target in targets.values():
        assert lake(f"from {target}").height == 2
        stamps = lake(f"select {SOURCED_AT} from {current(target)}")  # noqa: S608
        assert stamps.rows() == [(second.sourced_at,)]
