"""RCL (``dd_scrape.orcl.rcl``): a Visualforce table's counter and its next-page postback."""

from typing import Final

import pytest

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
