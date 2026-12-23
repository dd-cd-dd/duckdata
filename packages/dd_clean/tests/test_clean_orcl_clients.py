"""``lake.data.orcl.rcl.clients`` and ``client_page_registrants`` over the seeded register: a record
from its page or, withheld, from the listing; a page's firms beside their returns; and each check
refusing the rows it is there for."""

from collections.abc import Callable
from datetime import UTC, date, datetime
from typing import Final

import polars as pl
import pytest

from dd_clean._polars import snapshot
from dd_clean.orcl.rcl._clients import (
    CLIENT_PAGE_REGISTRANTS,
    CLIENTS,
    build_client_page_registrants,
    build_clients,
    client_page_registrants_checks,
    clients_checks,
)
from dd_clean.orcl.rcl._shared import Shared, read_shared
from dd_clean.orcl.rcl._write import REGISTER
from duckdata import open_lake

type Execute = Callable[[str], object]

LISTED: Final = datetime(2026, 12, 20, 23, 30, tzinfo=UTC)
"""When the first test has the listing served: the day before the pages."""


def test_a_record_is_its_page_and_a_pages_firms_stand_beside_their_returns(lake: Execute) -> None:
    lake(
        "update lake.raw.orcl.rcl.search_clients set dd_effective_date = '2026-12-20', "
        "dd_as_at_date = '2026-12-20 23:30:00+00'"
    )
    lake(  # the page's hidden character is not in the listing
        "update lake.raw.orcl.rcl.client_profile set name = 'Oak Energy plc' || chr(8288) "
        "where id = 'a08OAK'"
    )
    with open_lake() as con:
        shared: Shared = read_shared(con, snapshot(con))
        _, clients = REGISTER["rcl.clients"](con, shared)
        _, firms = REGISTER["rcl.client_page_registrants"](con, shared)
    assert (len(clients), len(firms)) == (6, 7)
    assert {i: row for i, *row in clients.drop("dd_as_at_date", "dd_sourced_at").iter_rows()} == {
        i: [name, listed, withheld, shown, funders, notes, date(2026, 12, 20 if withheld else 21)]
        for i, name, listed, withheld, shown, funders, notes in (
            # two records of one name; the first in byte order is the spelling of both
            ("a08TICKET1", "TicketMaster", "Ticketmaster", False, False, None, None),
            ("a08TICKET2", "TicketMaster", "TicketMaster", False, False, None, None),
            (
                "a08OAK", "Oak Energy plc", "Oak Energy plc\u2060", False, False, None,
                "Credited to a wrong firm in 2016.",
            ),
            (
                "a08APPG", "APPG on Hedges", "APPG on Hedges", False, True,
                "Hedge Trust\nFence Co", None,
            ),
            ("a08ELDER", "Elder Foods", "Elder Foods", True, False, None, None),
            ("a08YEW", "Yew Bank", "Yew Bank", False, True, None, None),  # a block, but empty
        )
    }  # fmt: skip
    assert clients.filter(client_id="a08ELDER")["dd_as_at_date"].to_list() == [LISTED]
    assert set(
        firms.select(
            "client_id", "quarter_start", "registrant_id", "return_shows", "times_listed"
        ).iter_rows()
    ) == {
        ("a08OAK", date(2026, 7, 1), "001ALDER", "this_client", 1),
        ("a08OAK", date(2023, 1, 1), "001ALDER", "this_client", 2),  # drawn twice
        ("a08OAK", date(2023, 1, 1), "001SWAN", "other_clients", 1),
        ("a08YEW", date(2026, 4, 1), "001ALDER", "nil", 1),
        ("a08YEW", date(2023, 1, 1), "001SWAN", "this_client", 1),
        ("a08YEW", date(2022, 10, 1), "001BIRCH", "blank", 1),
        ("a08YEW", date(2022, 10, 1), "001SWAN", "no_return", 1),
    }


@pytest.mark.usefixtures("lake")
def test_a_row_that_is_not_raws_is_refused_by_name() -> None:
    oak: pl.Expr = pl.col("client_id") == "a08OAK"
    with open_lake() as con:
        shared: Shared = read_shared(con, snapshot(con))
        clients: pl.DataFrame = build_clients(con, shared).collect()
        firms: pl.DataFrame = build_client_page_registrants(con, shared).collect()
        for broken, check in (
            (clients.filter(~oak), "search_clients = clients"),
            (clients.with_columns(notes=pl.lit("A remark")), "client_profile = clients"),
            (
                clients.with_columns(page_withheld=pl.lit(value=False)),
                "withheld = clients.page_withheld",
            ),
            (
                clients.with_columns(pl.col("dd_effective_date").dt.offset_by("1d")),
                "effective = the day read or published",
            ),
        ):
            assert CLIENTS.staged(broken)
            with pytest.raises(AssertionError, match=f"failed check {check}: "):
                clients_checks(con, broken, shared)
        for broken, check in (
            (
                firms.with_columns(return_shows=pl.lit("no_profile")),
                "return_shows of a client page known",
            ),
            (firms.filter(~oak), "client_profile_lobbyists = client_page_registrants"),
        ):
            assert CLIENT_PAGE_REGISTRANTS.staged(broken)
            with pytest.raises(AssertionError, match=f"failed check {check}: "):
                client_page_registrants_checks(con, broken, shared)


def test_pages_that_disagree_with_each_other_are_refused(lake: Execute) -> None:
    raw: Final = "lake.raw.orcl.rcl"
    with open_lake() as con:
        lake(f"update {raw}.search_clients set funded_by = 'Hedge Trust' where id = 'a08APPG'")  # noqa: S608
        with pytest.raises(AssertionError, match=r"listing funders = page funders: (?s:.*)a08APPG"):
            REGISTER["rcl.clients"](con, read_shared(con, snapshot(con)))
        lake(  # the page has a second firm the crawl did not read
            f"update {raw}.client_profile_quarters set displaying = 'Displaying 1-1 of 2.' "  # noqa: S608
            "where id = 'a08OAK' and list_no = 0"
        )
        with pytest.raises(
            AssertionError, match=r"client_profile_quarters redundant: (?s:.*)a08OAK"
        ):
            REGISTER["rcl.client_page_registrants"](con, read_shared(con, snapshot(con)))
        # Kreab's old entry had this name, but it is no profile: a page cannot mean it
        lake(f"update {raw}.public_profile set name = 'Kreab UK' where id = '001KREAB'")  # noqa: S608
        lake(  # and a firm renamed while the crawl ran is told before what follows from it
            f"update {raw}.client_profile_lobbyists set lobbyist = 'Kreab Limited' "  # noqa: S608
            "where id = 'a08YEW' and list_no = 0"
        )
        with pytest.raises(
            AssertionError, match=r"a client page names has a profile: (?s:.*)Kreab Limited"
        ):
            REGISTER["rcl.client_page_registrants"](con, read_shared(con, snapshot(con)))
