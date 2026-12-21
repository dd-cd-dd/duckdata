"""RCL (``dd_scrape.orcl.rcl``): a Visualforce table's counter and its next-page postback, and
which failed responses are retried, every request held meanwhile."""

import time
from collections.abc import Callable, Mapping
from typing import Final

import niquests
import pytest

from dd_scrape.bls import _common
from dd_scrape.orcl.rcl import _source
from dd_scrape.orcl.rcl._register import pagers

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
    ("status", "body", "error"),
    [
        (200, b"<html><body>cut short", _source.CutError),
        (507, b"<html></html>", niquests.exceptions.HTTPError),  # not in the 500-504 once retried
    ],
)
def test_request_retries_a_cut_page_and_any_5xx(
    monkeypatch: pytest.MonkeyPatch,
    serve: Callable[[int, Mapping[str, str], bytes], list[tuple[str, str, dict[str, str]]]],
    status: int,
    body: bytes,
    error: type[Exception],
) -> None:
    sent = serve(
        status,
        {"Content-Type": "text/html;charset=UTF-8", "Date": "Mon, 21 Dec 2026 08:00:00 GMT"},
        body,
    )
    monkeypatch.setitem(
        _source.SESSIONS.session.adapters, "https://", _common.SESSION.adapters["https://"]
    )
    pace: _source.Pace = _source.Pace()
    held: list[float] = []

    def wait(seconds: float) -> bool:  # a clock that moves only while a request is held
        held.append(seconds)
        return False

    monkeypatch.setattr(time, "monotonic", lambda: sum(held))
    monkeypatch.setattr(pace.stop, "wait", wait)
    monkeypatch.setattr(_source, "PACE", pace)
    with pytest.raises(error):
        _source.request(f"{_source.SITE}/CLR_Search")
    assert len(sent) == 4
    assert [int(s) for s in held if s > 1] == [5, 10, 20]  # every request held, jitter < 1 s
    assert pace.gap == 8 * _source.GAP_S
