"""``registrants``, ``register_editions`` and ``officers`` over the seeded register: a row for every
entry, with a profile or without, and a refusal that says what a person must decide."""

from collections.abc import Callable
from datetime import UTC, date, datetime
from typing import Final

import polars as pl
import pytest

from dd_clean._polars import snapshot
from dd_clean.orcl.rcl._registrants import (
    OFFICERS,
    REGISTER_EDITIONS,
    REGISTRANTS,
    build_officers,
    build_register_editions,
    build_registrants,
    officers_checks,
    register_editions_checks,
    registrants_checks,
    write_officers,
    write_register_editions,
    write_registrants,
)
from dd_clean.orcl.rcl._shared import Shared, read_shared
from duckdata import open_lake

type Execute = Callable[[str], object]

MILLTOWN: Final = "0014J000008kw6XQAQ"


def test_every_entry_has_a_row_and_every_line_of_a_file_its_entry(lake: Execute) -> None:
    # the 2024 register file and the third quarterly file were served later than all else
    for name in ("yearly_report", "quarter"):
        lake(
            f"update lake.raw.orcl.rcl.{name} set dd_as_at_date = '2026-12-22 00:30:00+00' "  # noqa: S608
            "where filename in ('2024 yearly report', 'Quarter Two 2023')"
        )
    with open_lake("write") as con:
        assert write_registrants(con) == 11
        assert write_register_editions(con) == 13
        assert write_officers(con) == 3
        rows: pl.DataFrame = pl.DataFrame(con.sql(f"from {REGISTRANTS.name} order by all"))
        editions: pl.DataFrame = pl.DataFrame(con.sql(f"from {REGISTER_EDITIONS.name}"))
        officers: pl.DataFrame = pl.DataFrame(con.sql(f"from {OFFICERS.name} order by line_no"))
    assert {
        (i, *facts)
        for i, *facts in rows.select(
            "registrant_id", "status", "registrant_type", "ceased_on", "company_number", "town",
            "postcode", "country",
        ).iter_rows()
    } == {
        # zeros restored, the comma dropped, the space of the postcode restored
        ("001ALDER", "current", "Company", None, "00123456", "London", "SW1A 1AA",
         "United Kingdom"),
        ("001BIRCH", "current", "Partnership", None, "OC123456", "Belfast", "BT1 1AA", None),
        # what it typed is no number, so that is kept beside the null
        ("001SWAN", "ceased", "Company", date(2025, 4, 3), None, "Leeds", "LS1 1AA",
         "United Kingdom"),
        (MILLTOWN, "current", "Other", None, "01234567", "Paris", "75008", "France"),
        ("001KREAB", "current", "Company", None, None, "Glasgow", "G1 1AA", "United Kingdom"),
        ("001FIR", "current", "Individual", None, None, "Dublin 2", "D02 X285", "Ireland"),
        # no profile: a type only where a register file has the firm; two firms of one name
        ("files:Gorse Limited", "no_profile", "Company", None, None, None, None, None),
        ("files:Gorse Limited (2)", "no_profile", "Individual", None, None, None, None, None),
        ("files:Kreab Limited", "no_profile", "Company", None, None, None, None, None),
        ("files:Birch & Hill LLP", "no_profile", None, None, None, None, None, None),
        ("files:TEST CMS", "no_profile", None, None, None, None, None, None),
    }  # fmt: skip
    assert rows.filter(pl.col("registrant_id").is_in(["001ALDER", "001BIRCH"])).select(
        "alternative_trading_names", "address", "website", "code_of_conduct_named", "notes"
    ).rows() == [
        (None, "1 High Street\nMayfair\nLondon,\nEngland\nSW1A1AA", None,
         "PRCA Professional Charter", None),
        (None, "2 Low Road\nBelfast\n\nBT1 1AA", "www.birch.example", None,
         "An earlier name is on old files."),
    ]  # fmt: skip
    # the latest of all the files that name it, and that day in UTC
    served: dict[str, tuple[date, datetime]] = {
        i: (day, at)
        for i, day, at in rows.select(
            "registrant_id", "dd_effective_date", "dd_as_at_date"
        ).iter_rows()
    }
    later: tuple[date, datetime] = (date(2026, 12, 22), datetime(2026, 12, 22, 0, 30, tzinfo=UTC))
    assert {i for i, at in served.items() if at == later} == {
        "files:Gorse Limited (2)",
        "files:TEST CMS",
    }
    # a line's match is its own: Birch's old name leads to it by the record, its name now by itself
    assert set(
        editions.filter(pl.col("registrant_match") != "name")
        .select("register_year", "registrant_name", "registrant_id", "registrant_match")
        .iter_rows()
    ) == {
        (2023, "Hill Strategy Ltd", "001BIRCH", "record"),
        (2024, "Hill Strategy Ltd", "001BIRCH", "record"),
        (2023, "Swan Global Services Limited", "001SWAN", "registration_date"),
        (2023, "Kreab Limited", "files:Kreab Limited", "none"),
        (2023, "Gorse Limited", "files:Gorse Limited", "none"),
        (2024, "Gorse Limited", "files:Gorse Limited (2)", "none"),
    }
    assert officers.select("line_no", "officer_name", "officer_role").rows() == [
        (1, "Ann Alder", "Director"),
        (2, "Ann Alder", "Director"),
        (3, "ALDER Ben", None),
    ]


def test_what_a_person_must_decide_is_refused_the_first_question_first(lake: Execute) -> None:
    profile: str = "update lake.raw.orcl.rcl.public_profile set"
    # a file has Gorse beside Alder: two firms then, whatever Alder's notes say of it
    lake(f"{profile} notes = 'Not to be taken for Gorse Ltd.' where id = '001ALDER'")
    with open_lake("write") as con:
        assert write_registrants(con) == 11
    # each question is asked before the ones still open from the lines above it
    for write, statement, check, named in (
        (write_officers,
         "delete from lake.raw.orcl.rcl.public_profile_officers where row_no = 3",
         "officers_displaying redundant", "Displaying 1-2 of 2."),
        (write_registrants, f"{profile} code_of_conduct = 'Perhaps' where id = '001FIR'",
         "a profile has its fixed facts", "001FIR"),
        (write_registrants,
         "delete from lake.raw.orcl.rcl.search_lobbyists where id = '001SWAN'",
         "search list = profiles", "001SWAN"),
        (write_registrants, f"{profile} notes = 'Once gorse, limited' where id = '001FIR'",
         "a lost firm is no trading name of a profile", "Gorse Limited"),
        (write_registrants, f"{profile} officers_heading = 'Members' where id = '001BIRCH'",
         "registrant_type known", "Members"),
        (write_register_editions, f"{profile} ceased = '1 July 2026' where id = '001FIR'",
         "current register = profiles not ceased", "Jane Fir"),
        (write_register_editions,
         "update lake.raw.orcl.rcl.yearly_report set type = 'LLP' where row_no = 1",
         "registrant_type known", "LLP"),
        (write_registrants, f"{profile} name = 'Jane Fir' where id = '001KREAB'",
         "one profile per name", "001KREAB"),
    ):  # fmt: skip
        lake(statement)
        with (
            open_lake("write") as con,
            pytest.raises(AssertionError, match=f"failed check {check}: ") as refused,
        ):
            write(con)
        assert named in str(refused.value), check


@pytest.mark.usefixtures("lake")
def test_a_row_that_is_not_raws_is_refused_by_the_check_of_its_fault() -> None:
    files: pl.Expr = pl.col("registrant_id") == "files:Gorse Limited"
    alder: pl.Expr = pl.col("registrant_name") == "Alder Public Affairs Ltd"
    next_day: pl.Expr = pl.col("dd_effective_date").dt.offset_by("1d")
    with open_lake() as con:
        shared: Shared = read_shared(con, snapshot(con))
        rows: pl.DataFrame = build_registrants(con, shared).collect()
        editions: pl.DataFrame = build_register_editions(con, shared).collect()
        officers: pl.DataFrame = build_officers(con, shared).collect()
        for broken, check in (
            (rows.with_columns(town=pl.when(files).then(pl.lit("Leeds")).otherwise("town")),
             "status fits its row"),
            (rows.with_columns(address=pl.when(alder).then(pl.lit("1 Low")).otherwise("address")),
             "public_profile = registrants"),
            (rows.filter(~files), "every entry of the files is a registrant"),
            (rows.with_columns(dd_effective_date=next_day),
             "effective = the day read or published"),
        ):  # fmt: skip
            assert REGISTRANTS.staged(broken)
            with pytest.raises(AssertionError, match=f"failed check {check}: "):
                registrants_checks(con, broken, shared)
        named: pl.Expr = pl.when(files).then(pl.lit("name")).otherwise("registrant_match")
        for broken, check in (
            (editions.with_columns(registrant_match=named), "registrant_match fits its id"),
            (editions.filter(~files), r"yearly_report \+ currentregister = register_editions"),
        ):
            assert REGISTER_EDITIONS.staged(broken)
            with pytest.raises(AssertionError, match=f"failed check {check}: "):
                register_editions_checks(con, broken, shared)
        given: pl.DataFrame = officers.with_columns(officer_role=pl.lit("Director"))
        assert OFFICERS.staged(given)
        with pytest.raises(AssertionError, match="failed check officers = raw: "):
            officers_checks(con, given, shared)
