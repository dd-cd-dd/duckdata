"""RCL (``dd_scrape.orcl.rcl``): a Visualforce table's counter and its next-page postback, and
which failed responses are asked for again."""

from collections.abc import Callable, Mapping
from typing import Final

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
    ("status", "headers", "body", "form", "waits"),
    [
        (200, {}, b"<html><body>cut short", None, [5, 10, 20]),
        (507, {}, b"<html></html>", {"link": "link"}, [5, 10, 20]),  # a postback, and any 5xx
        (429, {"Retry-After": "60"}, b"", None, [65, 70, 80]),
        (403, {}, b"", None, []),
    ],
)
def test_request_repeats_what_may_pass_and_stops_at_a_403(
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
    with pytest.raises(_source.TransientError if waits else ValueError):
        _source.request(f"{_source.SITE}/CLR_Search", form)
    assert [method for method, _, _ in sent] == ["POST" if form else "GET"] * (len(waits) + 1)
    assert [int(s) for s in naps] == waits  # the jitter is under 1 s
