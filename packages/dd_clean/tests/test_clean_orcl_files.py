"""``quarterly_file_clients`` and ``bulk_files`` over the seeded register: lines merged to one row
per client name, a file held against the firms it should have, and a refusal that says what a
person must settle."""

from collections.abc import Callable
from datetime import date

import polars as pl
import pytest

from dd_clean._polars import snapshot
from dd_clean.orcl.rcl._files import (
    BULK_FILES,
    QUARTERLY_FILE_CLIENTS,
    build_bulk_files,
    build_quarterly_file_clients,
    bulk_files_checks,
    quarterly_file_clients_checks,
    write_bulk_files,
    write_quarterly_file_clients,
)
from dd_clean.orcl.rcl._shared import FILE_FIRMS, Shared, read_shared
from duckdata import open_lake

type Execute = Callable[[str], object]


def test_the_files_as_clean_tables(lake: Execute) -> None:
    # the first line of the pair in the file is the last the lake holds
    lake("update lake.raw.orcl.rcl.quarter set row_no = 9 where client_name = 'Oak Energy PLC'")
    # a file with 2 of the 3 firms that name clients then is no fragment
    lake(
        "delete from lake.raw.orcl.rcl.quarter where filename = 'Quarter One 2023' "
        "and consultancy_name not in ('Alder Public Affairs Ltd', 'Hill Strategy Ltd')"
    )
    with open_lake("write") as con:
        assert (write_quarterly_file_clients(con), write_bulk_files(con)) == (5, 7)
        clients: pl.DataFrame = pl.DataFrame(
            con.sql("from lake.data.orcl.rcl.quarterly_file_clients order by all")
        )
        files: pl.DataFrame = pl.DataFrame(
            con.sql("from lake.data.orcl.rcl.bulk_files order by file_name")
        )
    milltown, q1, q2, q3 = "0014J000008kw6XQAQ", *(date(2023, m, 1) for m in (1, 4, 7))
    assert clients.select(
        "quarter_start", "name_in_file", "registrant_id", "client_name", "client_name_as_listed",
        "client_id", "return_shows", "partial_file", "times_listed",
    ).rows() == [
        (q1, "Alder Public Affairs Ltd", "001ALDER", "Oak Energy plc", "OAK  ENERGY PLC",
         "a08OAK", "this_client", False, 2),
        (q1, "Hill Strategy Ltd", "001BIRCH", "Elder Foods", "Elder Foods",
         "a08ELDER", "this_client", False, 1),
        # no profile has a return for the quarter: held against the 3 firms of the one before
        (q2, "TEST CMS", "files:TEST CMS", "A test", "A test", None, "no_profile", True, 1),
        (q3, "Taso Advisory Ltd", milltown, "Adobe Systems Europe", "Adobe Systems Europe",
         None, "other_clients", False, 1),
        (q3, "Taso Advisory Ltd", milltown, "Elder Foods", "Elder Foods",
         "a08ELDER", "this_client", False, 1),
    ]  # fmt: skip
    assert files.select(
        "file_name", "register_year", "quarter_start", "contents", "file_version_id",
        "rows_held", "registrants_in_file", "registrants_with_clients",
    ).rows() == [
        ("2022 yearly report", 2022, None, "registrants", None, 0, None, None),  # not held
        ("2023 yearly report", 2023, None, "registrants", "068Y23", 5, 5, None),
        ("2024 yearly report", 2024, None, "registrants", "068Y24", 3, 3, None),
        ("Quarter Four 2022", 2022, date(2022, 10, 1), "clients", None, 0, None, 0),
        ("Quarter One 2023", 2023, q1, "clients", "068Q1", 3, 2, 3),
        ("Quarter Three 2023", 2023, q3, "clients", "068Q3", 2, 1, 1),
        ("Quarter Two 2023", 2023, q2, "clients", "068Q2", 1, 1, 0),
    ]  # fmt: skip


def test_a_person_is_told_what_to_settle(lake: Execute) -> None:
    # each change adds to those before it, and breaks a check that comes before theirs
    for change, write, refusal in (
        (  # Birch has had two old names, and one file has both
            (
                "update lake.raw.orcl.rcl.yearly_report set name = 'Hill Policy Ltd' "
                "where name = 'Hill Strategy Ltd' and filename = '2024 yearly report'; "
                "update lake.raw.orcl.rcl.quarter set consultancy_name = 'Hill Policy Ltd' "
                "where consultancy_name = 'Birch & Hill LLP'"
            ),
            write_quarterly_file_clients,
            "one firm per entry and file: .*Hill Policy Ltd.*Hill Strategy Ltd",
        ),
        (
            (
                "update lake.raw.orcl.rcl.quarter set client_name = 'Willow Homes' "
                "where client_name = 'Yew Bank'"
            ),
            write_quarterly_file_clients,
            "a dated link shares a client: .*Swan Global Services Limited.*001SWAN",
        ),
        (  # Birch's old names are on no register file now: only its clients tell
            "delete from lake.raw.orcl.rcl.yearly_report where name like 'Hill %'",
            write_quarterly_file_clients,
            "a lost firm is no profile renamed: .*Hill Strategy Ltd.*001BIRCH.*2023-01-01",
        ),
        (
            (
                "delete from lake.raw.orcl.rcl.annual_returns_downloads "
                "where download like 'Quarter Two%'"
            ),
            write_bulk_files,
            "every file held is linked: .*Quarter Two 2023",
        ),
        (
            (
                "update lake.raw.orcl.rcl.annual_returns_downloads "
                "set download = 'Q3 (July-September 2023)' where download like 'Quarter Three%'"
            ),
            write_bulk_files,
            r"index links read: .*Q3 \(July-September 2023\)",
        ),
    ):
        lake(change)
        with (
            open_lake("write") as con,
            pytest.raises(AssertionError, match=f"(?s)failed check {refusal}"),
        ):
            write(con)


@pytest.mark.usefixtures("lake")
def test_a_fault_of_the_build_is_named() -> None:
    with open_lake() as con:
        shared: Shared = read_shared(con, snapshot(con))
        clients: pl.DataFrame = build_quarterly_file_clients(con, shared).collect()
        files: pl.DataFrame = build_bulk_files(con, shared).collect()
        filing: pl.DataFrame = shared.file_firms.with_columns(profiles_filing=pl.lit(2, pl.Int64))
        assert QUARTERLY_FILE_CLIENTS.staged(clients)
        assert FILE_FIRMS.staged(filing)
        with pytest.raises(AssertionError, match="failed check one profile per file name: "):
            quarterly_file_clients_checks(con, clients, shared._replace(file_firms=filing))
        for broken, check in (
            (clients.with_columns(registrant_match=pl.lit("name")), "registrant_match fits its id"),
            (clients.head(-1), "quarter = quarterly_file_clients"),
            (clients.with_columns(pl.col("year") + 1), "quarter = quarterly_file_clients"),
            (
                clients.with_columns(times_listed=pl.lit(1, pl.Int32)),
                "quarter = quarterly_file_clients",
            ),
            (
                clients.with_columns(partial_file=~pl.col("partial_file")),
                "partial_file follows bulk_files",
            ),
        ):
            assert QUARTERLY_FILE_CLIENTS.staged(broken)
            with pytest.raises(AssertionError, match=f"failed check {check}: "):
                quarterly_file_clients_checks(con, broken, shared)
        for broken, check in (
            (files.with_columns(url=pl.lit("https://one.example")), "unique_url bulk_files"),
            (
                files.with_columns(pl.col("register_year") + 1),
                "annual_returns_downloads = bulk_files",
            ),
            (
                files.with_columns(pl.col("dd_effective_date").dt.offset_by("1d")),
                "effective = the day read or published",
            ),
        ):
            assert BULK_FILES.staged(broken)
            with pytest.raises(AssertionError, match=f"failed check {check}: "):
                bulk_files_checks(con, broken, shared)
