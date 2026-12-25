"""The raw RCL tables the builds read, as ``dd_scrape`` lands them.

``lake.raw.orcl.rcl`` holds 18 (``incubator/V28__raw_orcl_rcl.sql``). ``search``, the counters of
the search pages, is in no table and no check, so it is not declared. ``read_raw`` reads the current
landing of one as a frame whose columns pyrefly checks, ``read_register_files`` those of the two
register files. Both read a ``Crawl``: one lake snapshot, each table of it once, however many builds
and checks ask.
"""

from typing import Annotated, Final, NamedTuple, TypedDict

import duckdb
import narwhals as nw
import polars as pl

from dd_clean._lake import LakeFrame, Table, columns
from dd_clean._polars import read, snapshot
from duckdata.registry import table


class AnnualReturnsDownloads(TypedDict, closed=True):
    """``lake.raw.orcl.rcl.annual_returns_downloads``: one row per link of the index page."""

    row_no: nw.Int32
    register: nw.String
    download: nw.String
    href: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class Quarter(TypedDict, closed=True):
    """``lake.raw.orcl.rcl.quarter``: one row per line of a quarterly file."""

    filename: nw.String
    row_no: nw.Int32
    consultancy_name: nw.String
    client_name: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class YearlyReport(TypedDict, closed=True):
    """``lake.raw.orcl.rcl.yearly_report``: one row per line of a yearly register file."""

    filename: nw.String
    row_no: nw.Int32
    name: nw.String
    type: nw.String
    created_date: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class CurrentRegister(TypedDict, closed=True):
    """``lake.raw.orcl.rcl.currentregister``: one row per line of the current register file."""

    filename: nw.String
    row_no: nw.Int32
    name: nw.String
    type: nw.String
    created_date: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class SearchLobbyists(TypedDict, closed=True):
    """``lake.raw.orcl.rcl.search_lobbyists``: one row per registrant the search lists."""

    page_no: nw.Int32
    row_no: nw.Int32
    name: nw.String
    deactivated: nw.Boolean
    id: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class SearchClients(TypedDict, closed=True):
    """``lake.raw.orcl.rcl.search_clients``: one row per client record the search lists."""

    page_no: nw.Int32
    row_no: nw.Int32
    name: nw.String
    funded_by: nw.String
    id: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class PublicProfile(TypedDict, closed=True):
    """``lake.raw.orcl.rcl.public_profile``: one row per registrant's profile."""

    id: nw.String
    name: nw.String
    ceased: nw.String
    alternative_trading_names: nw.String
    registered_since: nw.String
    address_street: nw.String
    address_lines: nw.List
    company_number: nw.String
    website: nw.String
    code_of_conduct: nw.String
    code_of_conduct_details: nw.String
    code_of_conduct_adheres: nw.String
    officers_heading: nw.String
    officers_displaying: nw.String
    notes: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class PublicProfileOfficers(TypedDict, closed=True):
    """``lake.raw.orcl.rcl.public_profile_officers``: one row per officer of a profile."""

    id: nw.String
    page_no: nw.Int32
    row_no: nw.Int32
    person: nw.String
    role: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class PublicProfileReturns(TypedDict, closed=True):
    """``lake.raw.orcl.rcl.public_profile_returns``: a return, one row per client list."""

    id: nw.String
    list_no: nw.Int32
    quarter: nw.String
    statement: nw.String
    displaying: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class PublicProfileClients(TypedDict, closed=True):
    """``lake.raw.orcl.rcl.public_profile_clients``: one row per client drawn in a list."""

    id: nw.String
    list_no: nw.Int32
    page_no: nw.Int32
    row_no: nw.Int32
    client: nw.String
    funded_by: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class ClientProfile(TypedDict, closed=True):
    """``lake.raw.orcl.rcl.client_profile``: one row per client page that opens."""

    id: nw.String
    name: nw.String
    funded_by: nw.String
    notes: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class ClientProfileQuarters(TypedDict, closed=True):
    """``lake.raw.orcl.rcl.client_profile_quarters``: one row per quarter of a client page."""

    id: nw.String
    list_no: nw.Int32
    quarter: nw.String
    displaying: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class ClientProfileLobbyists(TypedDict, closed=True):
    """``lake.raw.orcl.rcl.client_profile_lobbyists``: a firm named in a quarter."""

    id: nw.String
    list_no: nw.Int32
    row_no: nw.Int32
    lobbyist: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class ClientProfileWithheld(TypedDict, closed=True):
    """``lake.raw.orcl.rcl.client_profile_withheld``: a page that asks for a login."""

    id: nw.String
    location: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class AccountsSearch(TypedDict, closed=True):
    """``lake.raw.orcl.rcl.accounts_search``: GOV.UK's one answer listing the statements."""

    results: nw.List
    total: nw.Int64
    start: nw.Int64
    aggregates: nw.String
    suggested_queries: nw.String
    suggested_autocomplete: nw.String
    es_cluster: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class AccountsContent(TypedDict, closed=True):
    """``lake.raw.orcl.rcl.accounts_content``: one row per statement, JSON as text."""

    analytics_identifier: nw.String
    base_path: nw.String
    content_id: nw.String
    description: nw.String
    details: nw.String
    document_type: nw.String
    first_published_at: nw.String
    links: nw.String
    locale: nw.String
    phase: nw.String
    public_updated_at: nw.String
    publishing_app: nw.String
    publishing_request_id: nw.String
    publishing_scheduled_at: nw.String
    rendering_app: nw.String
    scheduled_publishing_delay_seconds: nw.Int64
    schema_name: nw.String
    title: nw.String
    updated_at: nw.String
    withdrawn_notice: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class AccountsMedia(TypedDict, closed=True):
    """``lake.raw.orcl.rcl.accounts_media``: one row per PDF, its bytes."""

    id: nw.String
    content: nw.Binary
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class RAW:
    """Each ``lake.raw.orcl.rcl`` table the builds read, by its ``dd_scrape`` name."""

    annual_returns_downloads: Final = Table[
        LakeFrame, Annotated[pl.DataFrame, AnnualReturnsDownloads]
    ](table("raw", "orcl.rcl", "annual_returns_downloads"), columns(AnnualReturnsDownloads))
    quarter: Final = Table[LakeFrame, Annotated[pl.DataFrame, Quarter]](
        table("raw", "orcl.rcl", "quarter"), columns(Quarter)
    )
    yearly_report: Final = Table[LakeFrame, Annotated[pl.DataFrame, YearlyReport]](
        table("raw", "orcl.rcl", "yearly_report"), columns(YearlyReport)
    )
    currentregister: Final = Table[LakeFrame, Annotated[pl.DataFrame, CurrentRegister]](
        table("raw", "orcl.rcl", "currentregister"), columns(CurrentRegister)
    )
    search_lobbyists: Final = Table[LakeFrame, Annotated[pl.DataFrame, SearchLobbyists]](
        table("raw", "orcl.rcl", "search_lobbyists"), columns(SearchLobbyists)
    )
    search_clients: Final = Table[LakeFrame, Annotated[pl.DataFrame, SearchClients]](
        table("raw", "orcl.rcl", "search_clients"), columns(SearchClients)
    )
    public_profile: Final = Table[LakeFrame, Annotated[pl.DataFrame, PublicProfile]](
        table("raw", "orcl.rcl", "public_profile"),
        columns(PublicProfile, address_lines=nw.List(nw.String())),
    )
    public_profile_officers: Final = Table[
        LakeFrame, Annotated[pl.DataFrame, PublicProfileOfficers]
    ](table("raw", "orcl.rcl", "public_profile_officers"), columns(PublicProfileOfficers))
    public_profile_returns: Final = Table[LakeFrame, Annotated[pl.DataFrame, PublicProfileReturns]](
        table("raw", "orcl.rcl", "public_profile_returns"), columns(PublicProfileReturns)
    )
    public_profile_clients: Final = Table[LakeFrame, Annotated[pl.DataFrame, PublicProfileClients]](
        table("raw", "orcl.rcl", "public_profile_clients"), columns(PublicProfileClients)
    )
    client_profile: Final = Table[LakeFrame, Annotated[pl.DataFrame, ClientProfile]](
        table("raw", "orcl.rcl", "client_profile"), columns(ClientProfile)
    )
    client_profile_quarters: Final = Table[
        LakeFrame, Annotated[pl.DataFrame, ClientProfileQuarters]
    ](table("raw", "orcl.rcl", "client_profile_quarters"), columns(ClientProfileQuarters))
    client_profile_lobbyists: Final = Table[
        LakeFrame, Annotated[pl.DataFrame, ClientProfileLobbyists]
    ](table("raw", "orcl.rcl", "client_profile_lobbyists"), columns(ClientProfileLobbyists))
    client_profile_withheld: Final = Table[
        LakeFrame, Annotated[pl.DataFrame, ClientProfileWithheld]
    ](table("raw", "orcl.rcl", "client_profile_withheld"), columns(ClientProfileWithheld))
    accounts_search: Final = Table[LakeFrame, Annotated[pl.DataFrame, AccountsSearch]](
        table("raw", "orcl.rcl", "accounts_search"),
        columns(
            AccountsSearch,
            results=nw.List(
                nw.Struct(
                    {
                        "link": nw.String(),
                        "title": nw.String(),
                        "index": nw.String(),
                        "es_score": nw.Float64(),
                        "_id": nw.String(),
                        "elasticsearch_type": nw.String(),
                        "document_type": nw.String(),
                    }
                )
            ),
        ),
    )
    accounts_content: Final = Table[LakeFrame, Annotated[pl.DataFrame, AccountsContent]](
        table("raw", "orcl.rcl", "accounts_content"), columns(AccountsContent)
    )
    accounts_media: Final = Table[LakeFrame, Annotated[pl.DataFrame, AccountsMedia]](
        table("raw", "orcl.rcl", "accounts_media"), columns(AccountsMedia)
    )


class Crawl(NamedTuple):
    """The raw tables at one lake snapshot: what every build and check of one write reads."""

    con: duckdb.DuckDBPyConnection
    version: int
    """The snapshot, for a read that is not ``read_raw``'s."""
    held: dict[str, pl.DataFrame]
    """The tables ``read_raw`` has read, by lake name."""


def latest_crawl(con: duckdb.DuckDBPyConnection) -> Crawl:
    """The raw tables as the lake's latest snapshot has them, none read yet."""
    return Crawl(con, snapshot(con), {})


def read_raw[F: LakeFrame, D: pl.DataFrame](crawl: Crawl, raw: Table[F, D]) -> D:
    """The current landing of ``raw``, one of ``RAW``, its columns checked; read when first asked.

    pyrefly follows no schema that holds a list column, so the frames of ``public_profile`` and
    ``accounts_search`` are bare ones: a misspelt column fails there only when run.
    """
    con, version, held = crawl
    if raw.name not in held:
        held[raw.name] = read(con, raw, columns=list(raw.schema), version=version).collect()
    rows: pl.DataFrame = held[raw.name]
    if not raw.staged(rows):  # read refuses a drifted table first: this only narrows the type
        raise ValueError(f"{raw.name} has drifted from its expected schema: {dict(rows.schema)}")
    return rows


def read_register_files(crawl: Crawl) -> pl.LazyFrame:
    """Every line of the register files, the yearly ones and today's.

    ``record_created_at`` is ``created_date`` as a timestamp, null for a text that is none: the
    comparison of ``register_editions`` with raw names it.
    """
    return (
        pl.concat([read_raw(crawl, RAW.yearly_report), read_raw(crawl, RAW.currentregister)])
        .lazy()
        .with_columns(
            record_created_at=pl.col("created_date").str.to_datetime(
                "%Y-%m-%d %H:%M:%S", strict=False
            )
        )
    )
