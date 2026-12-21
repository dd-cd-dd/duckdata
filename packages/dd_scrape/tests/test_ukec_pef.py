"""``dd_scrape.ukec.pef``: the yearly donation splits cover every date, and only data lands."""

import gzip
from collections.abc import Callable, Mapping
from pathlib import Path

import pytest

from dd_scrape.bls import _common
from dd_scrape.ukec.pef import SESSION, download, search_page, static_files

type Serve = Callable[[int, Mapping[str, str], bytes], list[tuple[str, str, dict[str, str]]]]


def test_the_yearly_donation_files_leave_no_accepted_date_out() -> None:
    urls = [f.url for f in static_files(2026) if f.name.startswith("csv_Donations_accepted_")]
    assert len(urls) == 26
    assert urls[0].endswith("&from=&to=2001-12-31")  # open at the start
    assert urls[1].endswith("&from=2002-01-01&to=2002-12-31")
    assert urls[-1].endswith("&from=2026-01-01&to=")  # open at the end


def test_a_challenge_page_never_lands_and_a_csv_lands_as_sent(
    serve: Serve, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    file = search_page("Donations", 0)._replace(format="csv")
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
