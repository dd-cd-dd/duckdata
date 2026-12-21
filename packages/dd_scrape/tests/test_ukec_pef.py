"""``dd_scrape.ukec.pef``: the yearly donation splits cover every date, only data lands, a held
page that cannot be read is deleted, and a row's effective date and an undeclared key are read as
the landing reads them."""

import gzip
from collections.abc import Callable, Mapping
from datetime import date
from pathlib import Path

import polars as pl
import pytest

from dd_scrape.bls import _common
from dd_scrape.ukec.pef import SESSION, download, exports, search_page
from dd_scrape.ukec.pef._lake import london, spelled, usable
from dd_scrape.ukec.pef._source import TOTAL, numbers

type Serve = Callable[[int, Mapping[str, str], bytes], list[tuple[str, str, dict[str, str]]]]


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

    def answer(content_type: str, body: bytes) -> list[tuple[str, str, dict[str, str]]]:
        sent = serve(200, {**date, "Content-Type": content_type}, body)  # on the BLS session
        monkeypatch.setitem(SESSION.adapters, "https://", _common.SESSION.adapters["https://"])
        return sent

    answer("text/html", b"<html>")
    with pytest.raises(ValueError, match="Content-Type 'text/html'"):
        download(file, tmp_path)
    assert list(tmp_path.iterdir()) == []
    body = b"\xef\xbb\xbfECRef\r\nC0850140\r\n"
    sent = answer("text/csv", body)
    got = download(file, tmp_path)
    assert got.path.name == "search_Donations_000000_20261221T010431Z.gz"
    assert gzip.decompress(got.path.read_bytes()) == body
    assert [p.name for p in tmp_path.iterdir()] == [got.path.name]
    assert sent[0][2]["User-Agent"].startswith("dd-scrape/")


def test_a_published_date_is_a_london_day_and_a_placeholder_none() -> None:
    days = pl.DataFrame(
        {"d": ["/Date(1782860400000)/", "/Date(-62135596800000)/", "/Date(-2208988800000)/", None]}
    ).select(usable(london(pl.col("d"))))
    assert days.to_series().to_list() == [date(2026, 7, 1), None, None, None]  # 23:00 UTC in BST
    with pytest.raises(pl.exceptions.ComputeError):
        pl.DataFrame({"d": ["2026-07-01"]}).select(london(pl.col("d")))


def test_a_response_is_read_in_the_lakes_types_and_a_key_the_source_adds_is_named() -> None:
    history = pl.Struct({"changetype": pl.String, "loanvalue": pl.Float64})
    declared = pl.Struct({"ecref": pl.String, "value": pl.Float64, "history": pl.List(history)})
    sent = pl.Struct(
        {
            "New": pl.Null,
            "History": pl.List(pl.Struct({"Also": pl.Int64, "ChangeType": pl.String})),
            "ECRef": pl.String,
        }
    )
    read, extra = spelled(declared, sent)
    assert extra == ["New", "History.Also"]
    assert read == pl.Struct(  # the lake's order and types, the source's spelling
        {
            "ECRef": pl.String,
            "value": pl.Float64,  # not sent: reads null
            "History": pl.List(pl.Struct({"ChangeType": pl.String, "loanvalue": pl.Float64})),
        }
    )


def test_a_held_page_that_cannot_be_read_is_deleted_for_resume_to_ask_again(tmp_path: Path) -> None:
    whole = gzip.compress(b'{"Total":1189,"Result":[]}')
    for body in (whole[:-9], gzip.compress(b'{"Message":"An error has occurred."}'), b"<html>"):
        held = tmp_path / "search_Loans_000050_20261221T010431Z.gz"
        held.write_bytes(body)
        with pytest.raises(ValueError, match="deleted, so --resume asks for it again"):
            numbers(held, TOTAL, pl.col("Total"))
        assert not held.exists()
    held.write_bytes(whole)
    assert numbers(held, TOTAL, pl.col("Total")) == [1189]
