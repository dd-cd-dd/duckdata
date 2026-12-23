"""``lake.data.orcl.rcl.returns`` and ``return_clients`` over the seeded register: every list a
return with its outcome, every client on it once, and a page that reads otherwise refused by
name."""

from collections.abc import Callable
from datetime import UTC, date, datetime
from typing import Final

import polars as pl
import pytest

from dd_clean._polars import snapshot
from dd_clean.orcl.rcl._returns import (
    RETURN_CLIENTS,
    RETURNS,
    build_return_clients,
    return_clients_checks,
    write_return_clients,
    write_returns,
)
from dd_clean.orcl.rcl._shared import read_shared
from duckdata import open_lake

type Execute = Callable[[str], object]

MILLTOWN: Final = "0014J000008kw6XQAQ"
Q4_2015: Final = date(2015, 10, 1)
Q1_2023: Final = date(2023, 1, 1)
Q3_2023: Final = date(2023, 7, 1)
Q3_2026: Final = date(2026, 7, 1)
LATER: Final = datetime(2026, 12, 21, 18, 0, 0, tzinfo=UTC)


def test_write_keeps_every_return_and_merges_the_lines_of_one_client(lake: Execute) -> None:
    # the second page of a list, served later: a name on both, its funders told otherwise there
    lake(
        "insert into lake.raw.orcl.rcl.public_profile_clients select * replace (2 as page_no, "
        "'Moat Ltd' as funded_by, timestamptz '2026-12-21 18:00:00+00' as dd_as_at_date) from "
        "lake.raw.orcl.rcl.public_profile_clients where client = 'APPG on hedges'"
    )
    lake(
        "update lake.raw.orcl.rcl.public_profile_returns set displaying = 'Displaying 1-6 of 6.' "
        "where displaying = 'Displaying 1-5 of 5.'"
    )
    with open_lake("write") as con:
        assert write_returns(con) == 10
        assert write_return_clients(con) == 11
        returns: pl.DataFrame = pl.DataFrame(con.sql(f"from {RETURNS.name}"))
        clients: pl.DataFrame = pl.DataFrame(con.sql(f"from {RETURN_CLIENTS.name}"))
    assert returns.select(
        "registrant_id", "quarter_start", "return_no", "outcome", "clients_named"
    ).sort("registrant_id", "quarter_start", "return_no").rows() == [
        (MILLTOWN, Q3_2023, 1, "clients", 2),
        ("001ALDER", Q4_2015, 1, "clients", 1),  # the page has the quarter twice
        ("001ALDER", Q4_2015, 2, "clients", 1),
        ("001ALDER", Q1_2023, 1, "clients", 2),
        ("001ALDER", date(2026, 4, 1), 1, "nil", 0),
        ("001ALDER", Q3_2026, 1, "clients", 3),
        ("001BIRCH", date(2022, 10, 1), 1, "blank", 0),
        ("001BIRCH", Q1_2023, 1, "clients", 1),
        ("001FIR", Q3_2026, 1, "nil", 0),
        ("001SWAN", Q1_2023, 1, "clients", 1),
    ]
    merged: pl.DataFrame = clients.filter(registrant_id="001ALDER", quarter_start=Q3_2026)
    assert merged.select(
        "client_name", "client_name_as_listed", "client_id", "funders_shown", "funded_by",
        "times_listed",
    ).sort("client_name").rows() == [
        ("APPG on Hedges", "APPG on Hedges", "a08APPG", True, "Hedge Trust\nFence Co\nMoat Ltd", 3),
        ("Oak Energy plc", "Oak\u00a0 Energy plc ", "a08OAK", False, None, 1),
        # two records differ in case alone: the first line's text and id
        ("TicketMaster", "Ticketmaster", "a08TICKET1", False, None, 2),
    ]  # fmt: skip
    assert merged.filter(dd_as_at_date=LATER)["client_name"].to_list() == ["APPG on Hedges"]
    assert clients.filter(quarter_start=Q4_2015).select(
        "return_no", "client_name", "client_name_as_listed", "client_id", "dd_effective_date"
    ).sort("return_no").rows() == [
        (1, "Elder Foods", "Elder Foods", "a08ELDER", date(2016, 1, 1)),
        (2, "Rowan Group", "Rowan Group\u2060", None, date(2016, 1, 1)),
    ]


def test_a_page_that_reads_otherwise_is_refused_by_name_and_first_what_a_person_decides(
    lake: Execute,
) -> None:
    # each fault is added to those before it, and is named before them
    for check, broken in {
        # a client under a nil sentence
        "clients_named = return_clients": (
            "insert into lake.raw.orcl.rcl.public_profile_clients "
            "select * replace ('001FIR' as id) from lake.raw.orcl.rcl.public_profile_clients "
            "where client = 'Yew Bank'"
        ),
        "list_no redundant": (
            "update lake.raw.orcl.rcl.public_profile_returns set list_no = 1 where id = '001FIR'"
        ),
        # a line the crawl missed
        "returns displaying redundant": (
            "delete from lake.raw.orcl.rcl.public_profile_clients where id = '001SWAN'"
        ),
        "returns = raw": (
            "update lake.raw.orcl.rcl.public_profile_returns "
            "set quarter = 'October to May 2022' where quarter = 'October to December 2022'"
        ),
        "nil sentence known": (
            "update lake.raw.orcl.rcl.public_profile_returns "
            "set statement = replace(statement, 'made no', 'had no') where id = '001FIR'"
        ),
        "outcome known": (
            "update lake.raw.orcl.rcl.public_profile_returns "
            "set displaying = 'Late' where id = '001BIRCH'"
        ),
    }.items():
        lake(broken)
        with (
            open_lake("write") as con,
            pytest.raises(AssertionError, match=f"failed check {check}: "),
        ):
            write_returns(con)
    with open_lake() as con:
        assert con.sql(f"from {RETURNS.name}").fetchall() == []


def test_return_clients_is_the_lines_of_raw_and_nothing_else(lake: Execute) -> None:
    refused: Final = "failed check public_profile_clients = return_clients: "
    with open_lake() as con:
        shared = read_shared(con, snapshot(con))
        built: pl.DataFrame = build_return_clients(con, shared).collect()
        assert RETURN_CLIENTS.staged(built)
        return_clients_checks(con, built, shared)
        funded: pl.Expr = pl.col("funded_by")
        for wrong in (
            built.head(-1),
            built.with_columns(times_listed=pl.lit(1, pl.Int32)),
            built.with_columns(client_name_as_listed=pl.col("client_name")),
            built.with_columns(funders_shown=funded.is_null()),
            built.with_columns(funded_by=funded.str.head(11)),
            built.with_columns(funded_by=funded.fill_null("No funders")),
        ):
            assert RETURN_CLIENTS.staged(wrong)
            with pytest.raises(AssertionError, match=refused):
                return_clients_checks(con, wrong, shared)
    # a list whose return is not held: its client is on no row
    lake("delete from lake.raw.orcl.rcl.public_profile_returns where id = '001SWAN'")
    with (
        open_lake("write") as con,
        pytest.raises(AssertionError, match=rf"(?s){refused}.*Yew Bank"),
    ):
        write_return_clients(con)
