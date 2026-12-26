"""``dd_scrape.ukec.pef``: the yearly donation splits cover every date, only data lands, a row's
effective date and an undeclared key are read as the landing reads them, and a crawl lands whole."""

import gzip
import json
import shutil
from collections.abc import Callable, Mapping
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Final

import polars as pl
import pytest

from dd_scrape._run import Run
from dd_scrape.bls import _common
from dd_scrape.ukec.pef._lake import Dtype, land, london, reported, spelled
from dd_scrape.ukec.pef._source import REGISTERS, SESSION, download, exports, search_page
from duckdata import EFFECTIVE_DATE, LINEAGE, SOURCED_AT, current, open_lake, tables
from duckdata.registry import table

type Lake = Callable[[str], pl.DataFrame]
type Serve = Callable[[int, Mapping[str, str], bytes], list[tuple[str, str, dict[str, str]]]]

SPELLED: Final = {
    name.lower(): name
    for name in (
        "ECRef",
        "AcceptedDate",
        "ApprovedDate",
        "DateDescriptionFirstApproved",
        "DateEmblemFirstApproved",
        "PartyEmblemId",
        "PartyEmblems",
        "PublishedDate",
        "ReportedDate",
        "ReportingPeriodDescription",
        "ReportingPeriodEndDate",
        "ReportingPeriodId",
        "Result",
        "ReturnSubmittedDate",
        "SubmittedDate",
        "Total",
    )
}
"""The keys and headers read by name, as the source spells them, by the lake's."""


def test_the_yearly_donation_files_leave_no_accepted_date_out() -> None:
    urls = [f.url for f in exports(2026, []) if f.name.startswith("csv_Donations_accepted_")]
    assert len(urls) == 26
    assert urls[0].endswith("&from=&to=2001-12-31")  # open at the start
    assert urls[1].endswith("&from=2002-01-01&to=2002-12-31")
    assert urls[-1].endswith("&from=2026-01-01&to=")  # open at the end


def test_a_challenge_page_never_lands_and_a_csv_lands_as_sent(
    serve: Serve, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    file = search_page("Donations", 0)._replace(kind="text/csv")
    date = {"Date": "Mon, 21 Dec 2026 01:04:31 GMT"}

    def answer(
        content_type: str, body: bytes, status: int = 200
    ) -> list[tuple[str, str, dict[str, str]]]:
        sent = serve(status, {**date, "Content-Type": content_type}, body)  # on the BLS session
        monkeypatch.setitem(SESSION.adapters, "https://", _common.SESSION.adapters["https://"])
        return sent

    answer("text/html", b"<html>")
    with pytest.raises(ValueError, match="HTTP 200, 'text/html'"):
        download(file, tmp_path)
    for refusal in (403, 429):
        answer("text/html", b"<html>", refusal)
        with pytest.raises(PermissionError, match=f"HTTP {refusal}"):
            download(file, tmp_path)
    assert list(tmp_path.iterdir()) == []
    body = b"\xef\xbb\xbfECRef\r\nC0850140\r\n"
    sent = answer("text/csv", body)
    got = download(file, tmp_path)
    assert got.name == "search_Donations_000000_20261221T010431Z.gz"
    assert gzip.decompress(got.read_bytes()) == body
    assert list(tmp_path.iterdir()) == [got]
    assert sent[0][2]["User-Agent"].startswith("dd-scrape/")


def test_a_published_date_is_a_london_day_and_a_placeholder_none() -> None:
    days = pl.DataFrame(
        {"d": ["/Date(1782860400000)/", "/Date(-62135596800000)/", "/Date(-2208988800000)/", None]}
    ).select(reported("d"))
    assert days.to_series().to_list() == [date(2026, 7, 1), None, None, None]  # 23:00 UTC in BST
    with pytest.raises(pl.exceptions.ComputeError):
        pl.DataFrame({"d": ["2026-07-01"]}).select(london("d"))


def test_a_response_is_read_in_the_lakes_types_and_a_key_the_source_adds_is_named() -> None:
    lake = pl.List(pl.Struct({"changetype": pl.String, "loanvalue": pl.Float64}))
    sent = pl.List(pl.Struct({"LoanValue": pl.Float64, "ChangeType": pl.Null}))
    assert spelled(lake, sent, "history") == pl.List(
        pl.Struct({"LoanValue": pl.Float64, "ChangeType": pl.String})
    )
    assert spelled(lake, pl.List(pl.Null), "history") == lake  # empty on every row
    with pytest.raises(ValueError, match="'Also'"):
        spelled(lake, pl.List(pl.Struct({"Also": pl.Int64})), "history")
    with pytest.raises(ValueError, match="id: String sent where the lake holds Int64"):
        spelled(pl.Int64(), pl.String(), "id")


def crawled(lake: Lake, run: Run) -> Path:
    """``run``'s directory, holding a crawl of one row a register: every key the lake declares."""
    into = run.dir
    into.mkdir(parents=True)

    def value(dtype: Dtype) -> object:
        match dtype:
            case pl.List():
                return [value(dtype.inner)]
            case pl.Struct():
                return {SPELLED.get(f.name, f.name): value(f.dtype) for f in dtype.fields}
            case pl.String():
                return "/Date(1782860400000)/"  # 2026-07-01 in London
            case pl.Boolean():
                return True
            case pl.Float64():
                return 1.5
            case _:
                return 1

    def item(name: str, *ours: str) -> dict[str, object]:
        """A row of the table ``name`` as sent, without the columns that are ``ours``."""
        schema = lake(f"from {table('raw', 'ukec.pef', name)} limit 0").schema
        return {
            SPELLED.get(c, c): value(t) for c, t in schema.items() if c not in (*LINEAGE, *ours)
        }

    def hold(name: str, body: bytes) -> None:
        (into / f"{name}_20261221T010431Z.gz").write_bytes(gzip.compress(body))

    def export(name: str, table_name: str) -> None:
        row = item(table_name, "filename") | {"ApprovedDate": "01/07/2026"}
        row |= {"DateDescriptionFirstApproved": "01/07/2026 00:00:00"}
        header = list(item(table_name, "filename"))
        hold(name, f"{','.join(header)}\r\n{','.join(str(row[c]) for c in header)}\r\n".encode())

    for r in ("Donations", "Loans", "Accounts", "Spending"):
        hold(f"ReportingPeriods_{r}", json.dumps([item("reportingperiods", "searchtype")]).encode())
    for r in REGISTERS:
        found = item(f"search_{r.lower()}", "start")
        page = item("search", "searchtype", "start") | {"Result": [found]}
        hold(f"search_{r}_000000", json.dumps(page).encode())
        export(f"csv_{r}_accepted_2026", f"csv_{r.lower()}")
    export("csv_Registrations_descriptions", "csv_registrations_descriptions")
    hold("Emblems_1", b"GIF89a")
    return into


def test_a_crawl_lands_whole_beside_the_last_whose_files_are_elsewhere(
    lake: Lake, tmp_path: Path
) -> None:
    first, second, third = (
        Run("ukec.pef", datetime(2026, 12, d, tzinfo=UTC), tmp_path) for d in (21, 22, 23)
    )
    with open_lake() as con:
        targets = {table("raw", "ukec.pef", name) for name in tables(con, "raw", "ukec.pef")}
    crawled(lake, first)
    assert dict(land(first)) == dict.fromkeys(targets, 1) | {
        table("raw", "ukec.pef", "reportingperiods"): 4,
        table("raw", "ukec.pef", "search"): 6,
    }
    crawled(lake, second)
    Path("duckdata").rename("elsewhere")
    assert {target for target, _ in land(second)} == targets
    shutil.copytree("elsewhere", "duckdata", dirs_exist_ok=True)
    with pytest.raises(ValueError, match="the run of 2026-12-22T00:00:00Z has landed already"):
        land(second)

    into = crawled(lake, third)
    [last] = into.glob("csv_Registrations_descriptions_*")  # of the table landed last
    last.write_bytes(gzip.compress(gzip.decompress(last.read_bytes()).replace(b"ECRef", b"Also")))
    with pytest.raises(ValueError, match=r"'also'.* are not both sent and declared"):
        land(third)
    [page] = into.glob("search_Loans_*")
    cut = gzip.decompress(page.read_bytes()).replace(b'"Total": 1', b'"Total": 2')
    page.write_bytes(gzip.compress(cut))
    with pytest.raises(ValueError, match="the source changed during the run"):
        land(third)
    assert not [*into.glob("*_Loans_*_*")]  # --resume asks for the register again, and no other
    assert [*into.glob("*_Accounts_*")]
    for target in targets:
        assert lake(f"from {target} select distinct {SOURCED_AT}").height == 2
        stamps = lake(f"select distinct {SOURCED_AT} from {current(target)}")  # noqa: S608
        assert stamps.rows() == [(second.sourced_at,)]
    days = lake(f"from {table('raw', 'ukec.pef', 'csv_loans')} select distinct {EFFECTIVE_DATE}")
    assert days.to_series().to_list() == [date(2026, 7, 1)]
