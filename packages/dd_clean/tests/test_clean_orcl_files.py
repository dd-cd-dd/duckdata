"""``quarterly_file_clients`` and ``bulk_files`` over the seeded register: lines merged to one row
per client name, a file held against the firms it should have, and a refusal that says what a
person must settle."""

from collections.abc import Callable
from datetime import date

import polars as pl
import pytest
from rcl_crawl import GONE, retold

from dd_clean.orcl.rcl._files import (
    BULK_FILES,
    QUARTERLY_FILE_CLIENTS,
    build_bulk_files,
    build_quarterly_file_clients,
    bulk_files_checks,
    quarterly_file_clients_checks,
)
from dd_clean.orcl.rcl._raw import RAW, Crawl, latest_crawl
from dd_clean.orcl.rcl._shared import FILE_FIRMS, Shared, held, read_shared
from dd_clean.orcl.rcl._write import REGISTER
from duckdata import open_lake

type Execute = Callable[[str], object]


def test_the_files_as_clean_tables(lake: Execute) -> None:
    # the first line of the pair in the file is the last the lake holds
    lake("update lake.raw.orcl.rcl.quarter set row_no = 9 where client_name = 'Oak Energy PLC'")
    # a file with 2 of the 3 firms that name clients then is no fragment
    lake(
        "delete from lake.raw.orcl.rcl.quarter where filename = 'Quarter One 2023' "
        "and consultancy_name not in ('Alder Public Affairs Ltd', 'Swan Global Services Limited')"
    )
    with open_lake() as con:
        shared: Shared = read_shared(latest_crawl(con))
        _, clients = REGISTER["rcl.quarterly_file_clients"](con, shared)
        _, files = REGISTER["rcl.bulk_files"](con, shared)
    milltown, q1, q2, q3 = "0014J000008kw6XQAQ", *(date(2023, m, 1) for m in (1, 4, 7))
    assert clients.select(
        "quarter_start", "name_in_file", "registrant_id", "client_name", "client_name_as_listed",
        "client_id", "return_shows", "partial_file", "times_listed",
    ).rows() == [
        (q1, "Alder Public Affairs Ltd", "001ALDER", "Oak Energy plc", "OAK  ENERGY PLC",
         "a08OAK", "this_client", False, 2),
        (q1, "Swan Global Services Limited", "001SWAN", "Yew Bank", "Yew Bank",
         "a08YEW", "this_client", False, 1),
        # no profile has a return for the quarter: held against the 3 firms of an earlier one
        (q2, "TEST CMS", "files:TEST CMS", "A test", "A test", None, "no_profile", True, 1),
        # one firm has a return, and the file has it: but two quarters before 3 had
        (q3, "Taso Advisory Ltd", milltown, "Adobe Systems Europe", "Adobe Systems Europe",
         None, "other_clients", True, 1),
        (q3, "Taso Advisory Ltd", milltown, "Elder Foods", "Elder Foods",
         "a08ELDER", "this_client", True, 1),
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


@pytest.mark.usefixtures("lake")
def test_a_person_is_told_what_to_settle() -> None:
    yearly, quarter, links = (
        RAW.yearly_report,
        RAW.quarter,
        RAW.annual_returns_downloads,
    )
    hill: pl.Expr = pl.col("name").str.starts_with("Hill ")
    with open_lake() as con:
        crawl: Crawl = latest_crawl(con)
        # Swan's return is not held, so nothing but a date ties its old name to it: no file can tell
        alone: Crawl = retold(crawl, RAW.public_profile_returns, pl.col("id") == "001SWAN")
        with pytest.raises(AssertionError, match=r"a dated link shares a client: (?s:.*)001SWAN"):
            REGISTER["rcl.quarterly_file_clients"](con, read_shared(alone))
        # each change adds to those before it, and breaks a check that comes before theirs
        for name, changes, refusal in (
            (  # Birch has had two old names, and one file has both
                "rcl.quarterly_file_clients",
                (
                    (
                        yearly,
                        hill & (pl.col("filename") == "2024 yearly report"),
                        {"name": "Hill Policy Ltd"},
                    ),
                    (
                        quarter,
                        pl.col("consultancy_name") == "Birch & Hill LLP",
                        {"consultancy_name": "Hill Policy Ltd"},
                    ),
                ),
                "one firm per entry and file: .*Hill Policy Ltd.*Hill Strategy Ltd",
            ),
            (
                "rcl.quarterly_file_clients",
                ((quarter, pl.col("client_name") == "Yew Bank", {"client_name": "Willow Homes"}),),
                "a dated link shares a client: .*Swan Global Services Limited.*001SWAN",
            ),
            (  # Birch's old names are on no register file now: only its clients tell
                "rcl.quarterly_file_clients",
                ((yearly, hill, GONE),),
                "a lost firm is no profile renamed: .*Hill Strategy Ltd.*001BIRCH.*2023-01-01",
            ),
            (
                "rcl.bulk_files",
                ((links, pl.col("download").str.starts_with("Quarter Two"), GONE),),
                "every file held is linked: .*Quarter Two 2023",
            ),
            (
                "rcl.bulk_files",
                (
                    (
                        links,
                        pl.col("download").str.starts_with("Quarter Three"),
                        {"download": "Q3 (July-September 2023)"},
                    ),
                ),
                r"index links read: .*Q3 \(July-September 2023\)",
            ),
        ):
            for raw, where, told in changes:
                crawl = retold(crawl, raw, where, **told)
            with pytest.raises(AssertionError, match=f"(?s)failed check {refusal}"):
                REGISTER[name](con, read_shared(crawl))


@pytest.mark.usefixtures("lake")
def test_a_fault_of_the_build_is_named() -> None:
    with open_lake() as con:
        shared: Shared = read_shared(latest_crawl(con))
        clients: pl.DataFrame = held(QUARTERLY_FILE_CLIENTS, build_quarterly_file_clients(shared))
        files: pl.DataFrame = held(BULK_FILES, build_bulk_files(shared))
        filing: pl.DataFrame = shared.file_firms.with_columns(profiles_filing=pl.lit(2, pl.Int64))
        assert QUARTERLY_FILE_CLIENTS.staged(clients)
        assert FILE_FIRMS.staged(filing)
        with pytest.raises(AssertionError, match="failed check one profile per file name: "):
            quarterly_file_clients_checks(clients, shared._replace(file_firms=filing))
        for broken, check in (
            (
                clients.with_columns(
                    registrant_match=pl.when(name_in_file="TEST CMS")
                    .then(pl.lit("name"))
                    .otherwise("registrant_match")
                ),
                "registrant_match fits its id",
            ),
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
                quarterly_file_clients_checks(broken, shared)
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
                bulk_files_checks(broken, shared)
