"""What the tables of ``lake.data.orcl.rcl`` share, over the seeded register: one entry per firm
whatever a file calls it, one name per client, and checks that name the column that is wrong."""

from datetime import date
from typing import Final

import narwhals as nw
import polars as pl
import pytest
from rcl_crawl import retold

from dd_clean._lake import Table
from dd_clean.orcl.rcl._raw import RAW, Crawl, latest_crawl
from dd_clean.orcl.rcl._shared import (
    QUARTER_PARTS,
    Shared,
    column_checks,
    quarter_start,
    read_shared,
    return_shows,
)
from dd_clean.orcl.rcl._write import TABLES
from duckdata import LINEAGE, open_lake, tables

Q1_2023: Final = date(2023, 1, 1)
MILLTOWN: Final = "0014J000008kw6XQAQ"


def _shared() -> Shared:
    with open_lake() as con:
        return read_shared(latest_crawl(con))


@pytest.mark.usefixtures("lake")
def test_a_name_in_a_file_leads_to_the_entry_that_had_it_then() -> None:
    shared: Shared = _shared()
    assert {
        (f, name): (i, match, filing)
        for f, name, _, i, match, filing in shared.file_firms.iter_rows()
    } == {
        ("Quarter One 2023", "Alder Public Affairs Ltd"): ("001ALDER", "name", 1),
        # Birch's name now was another firm's then: the file has both
        ("Quarter One 2023", "Hill Strategy Ltd"): ("001BIRCH", "record", 1),
        ("Quarter One 2023", "Birch & Hill LLP"): ("files:Birch & Hill LLP", "none", 0),
        # no file ties Swan's old name to its new one, the day it registered does
        ("Quarter One 2023", "Swan Global Services Limited"): ("001SWAN", "registration_date", 1),
        # the profile of this name registered in 2026
        ("Quarter One 2023", "Kreab Limited"): ("files:Kreab Limited", "none", 0),
        ("Quarter One 2023", "Test CMS"): ("files:TEST CMS", "none", 0),  # its latest spelling
        ("Quarter Two 2023", "TEST CMS"): ("files:TEST CMS", "none", 0),
        ("Quarter Three 2023", "Taso Advisory Ltd"): (MILLTOWN, "settled", 1),
    }
    # two firms of one name, both gone, are two entries of that name
    assert shared.entries.filter(registrant_name="Gorse Limited")["registrant_id"].to_list() == [
        "files:Gorse Limited",
        "files:Gorse Limited (2)",
    ]


@pytest.mark.usefixtures("lake")
def test_a_profile_that_came_later_or_a_day_two_share_ties_no_name() -> None:
    profiles, files = RAW["public_profile"], RAW["currentregister"]
    row: pl.Expr = pl.col("id")
    with open_lake() as con:
        crawl: Crawl = latest_crawl(con)
        # the profile a name was settled to has gone: the name is a firm with none, as before
        gone: Shared = read_shared(retold(crawl, profiles, row == MILLTOWN))
        # Kreab's new entry is on no register file yet: the record its old one left is not its
        early: Shared = read_shared(
            retold(
                retold(crawl, files, pl.col("name") == "Kreab Limited"),
                profiles,
                row == "001KREAB",
                ceased="1 December 2026",
            )
        )
        # Birch ceased and registered the day Swan did: which of them the record is, no day tells
        both: Shared = read_shared(
            retold(
                crawl,
                profiles,
                row == "001BIRCH",
                name="Birch LLP",
                ceased="1 May 2025",
                registered_since="05 June 2018",
            )
        )
        # Fir has another name than its record and has not ceased: the day alone is no tie
        current: Shared = read_shared(retold(crawl, profiles, row == "001FIR", name="Jane Pine"))
    assert gone.file_firms.filter(name_in_file="Taso Advisory Ltd")["registrant_id"].to_list() == [
        "files:Taso Advisory Ltd"
    ]
    for shared, name in (
        (early, "Kreab Limited"),
        (both, "Swan Global Services Limited"),
        (current, "Jane Fir"),
    ):
        assert shared.records.filter(last_name=name).select(
            "registrant_id", "registrant_match"
        ).rows() == [(f"files:{name}", "none")]


@pytest.mark.usefixtures("lake")
def test_a_client_has_one_name_and_a_firms_returns_say_whether_they_show_it() -> None:
    shared: Shared = _shared()
    spelt: dict[str, tuple[str, str | None]] = {
        text: (name, i) for text, name, i in shared.client_spellings.iter_rows()
    }
    for text in ("OAK  ENERGY PLC", "Oak\u00a0 Energy plc "):
        assert spelt[text] == ("Oak Energy plc", "a08OAK")
    # no record has the name: the spelling on two lines, though the other is first in byte order
    with open_lake() as con:
        lines: Crawl = retold(
            latest_crawl(con), RAW["quarter"], pl.col("client_name") == "Nettle Ltd",
            client_name="A TEST",
        )  # fmt: skip
        names: pl.DataFrame = read_shared(lines).client_spellings
    assert names.filter(client_name_as_listed="A TEST")["client_name"].to_list() == ["A test"]
    # two records of one folded name: each keeps its id, both have the one spelling
    assert spelt["Ticketmaster"] == ("TicketMaster", "a08TICKET1")
    assert spelt["TicketMaster"] == ("TicketMaster", "a08TICKET2")
    assert spelt["Rowan Group\u2060"] == ("Rowan Group", None)  # no record
    asked: pl.LazyFrame = pl.LazyFrame(
        [
            ("001SWAN", "January to March 2023", "this_client"),
            ("001ALDER", "January to March 2023", "other_clients"),
            ("001ALDER", "April to June 2026", "nil"),
            ("001BIRCH", "October to December 2022", "blank"),
            ("001SWAN", "October to December 2022", "no_return"),
            ("files:Kreab Limited", "January to March 2023", "no_profile"),
        ],
        schema=["registrant_id", "label", "expected"],
        orient="row",
    ).with_columns(quarter_start=quarter_start(pl.col("label")), client_name=pl.lit("Yew Bank"))
    shown: pl.DataFrame = return_shows(asked, shared).collect()
    assert len(shown) == 6
    assert shown.filter(pl.col("return_shows") != pl.col("expected")).is_empty()


@pytest.mark.usefixtures("lake")
def test_column_checks_name_the_column_that_is_wrong() -> None:
    shared: Shared = _shared()
    good: pl.DataFrame = pl.DataFrame(
        {
            "registrant_id": ["001SWAN"],
            "registrant_name": ["Swan FS Limited"],
            "quarter_start": [Q1_2023],
            "client_name": ["Oak Energy plc"],
            "client_name_as_listed": ["OAK  ENERGY PLC"],
            "client_id": ["a08OAK"],
            "return_shows": ["other_clients"],
            "dd_effective_date": [date(2023, 4, 1)],
        }
    ).with_columns(**QUARTER_PARTS)
    target: Table = Table(
        "lake.data.orcl.rcl.dd_scratch",
        nw.Schema.from_polars(good.schema),
        ("registrant_id", "client_name"),
    )
    nullable: frozenset[str] = frozenset({"client_id"})
    column_checks(target, nullable, good, shared)
    for broken, check in (
        (pl.concat([good, good]), "unique_key dd_scratch"),
        (good.with_columns(quarter_start=pl.lit(None, pl.Date)), "no null but where documented"),
        (good.with_columns(registrant_name=pl.lit("")), "no blank text"),
        (good.with_columns(registrant_id=pl.lit("001GONE")), "ids join registrants"),
        (good.with_columns(registrant_name=pl.lit("Swan")), "registrant_name is the entry's"),
        (good.with_columns(quarter=pl.lit(2, pl.Int8)), "effective = the day after the quarter"),
        (good.with_columns(client_name=pl.lit("OAK ENERGY PLC")), "one spelling per client name"),
        (
            good.with_columns(client_name_as_listed=pl.lit("Oak Energy")),
            "client_name folds from client_name_as_listed",
        ),
        (good.with_columns(client_id=pl.lit("a08YEW")), "client_id bears the name"),
        (
            good.with_columns(client_id=pl.lit(None, pl.String)),
            "a name with one record has its id",
        ),
        (
            good.with_columns(return_shows=pl.lit("this_client")),
            "return_shows this_client if and only if on the return",
        ),
    ):
        with pytest.raises(AssertionError, match=f"failed check {check}: "):
            column_checks(target, nullable, broken, shared)


@pytest.mark.usefixtures("lake")
def test_the_migration_says_what_every_table_and_column_is() -> None:
    with open_lake() as con:
        held: list[str] = tables(con, "data", "orcl.rcl")
        # no raw table has the name of a clean one, so the leaf of the schema is enough
        said: pl.DataFrame = pl.DataFrame(
            con.sql(
                "select table_name, comment as said, 'table' as kind, 0 as place "
                "from duckdb_tables() where database_name = 'lake' and schema_name = 'rcl' "
                "union all select table_name, comment, column_name, column_index "
                "from duckdb_columns() where database_name = 'lake' and schema_name = 'rcl'"
            )
        ).filter(pl.col("table_name").is_in(held))
    assert set(held) == {name.removeprefix("rcl.") for name in TABLES}
    columns: pl.DataFrame = said.filter(pl.col("kind") != "table").sort("place")
    assert columns.filter(pl.col("said").str.len_chars().fill_null(999) > 80).is_empty()
    for name in held:
        title, blank, *lines = said.filter(table_name=name, kind="table")["said"].item().split("\n")
        assert (len(title) <= 60, blank, len(lines) <= 5) == (True, "", True), name
        assert max(len(line) for line in lines) <= 80, name
        assert tuple(columns.filter(table_name=name)["kind"].to_list()[-3:]) == LINEAGE, name
