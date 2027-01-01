"""Builds ``lake.data.senate.members``: the Senators of today and since 1789.

The Senate's two lists of its Members become one row a Senator, its two lists of who sits where one
row a seat, and the Historical Office's pages a table each, with the Bioguide ID of every Senator
that a first-party source ties to the name (``_history``). The columns: the migration
``V73__data_senate_members.sql``.
"""

from collections.abc import Mapping
from typing import Final

import duckdb

from dd_clean._documents import write_documents
from dd_clean._member_lists import (
    CARRIED,
    MACROS,
    Build,
    view_raw,
    write,
    write_passages,
)  # fmt: skip
from dd_clean._polars import snapshot
from dd_clean.senate._history import (
    APPOINTED,
    CHANGED,
    CHRONOLOGY,
    DIED,
    LIVING,
    NECROLOGY,
    lay_history,
)  # fmt: skip

_NAMED: Final = """
last_part(name) as last_name, first_part(name) as first_names, suffix_part(name) as suffix,
nickname_part(name) as nickname
"""


def _from(document_id: str) -> str:
    """The join that gives a row of a page the page's ID and lineage."""
    return f"cross join (from s_documents where document_id = '{document_id}')"


BUILDS: Final[Mapping[str, Build]] = {
    "senators": Build(
        ("bioguide_id",),
        """
        select s.bioguide_id, l.lis_member_id, s.last_name,
            regexp_replace(s.first_name, ',? (Jr|Sr)\\.?$', '') as first_names,
            coalesce(tidy(l.suffix), suffix_part(s.first_name)) as suffix,
            l.prefix as courtesy, tidy(l.first) as lis_first_name, tidy(l.last) as lis_last_name,
            s.member_full as listed_as, s.party, s.state,
            case s.class when 'Class I' then 1 when 'Class II' then 2 when 'Class III'
                then 3 end::tinyint
                as senate_class,
            l.state_rank::tinyint as state_rank, coalesce(s.leadership_position,
                l.leadership_position)
                as leadership_position,
            tidy(l.home_town) as home_town, tidy(s.address) as address, tidy(l.office) as office,
            tidy(s.phone) as phone, tidy(s.email) as contact_url, tidy(s.website) as website_url,
            s.last_updated::timestamptz as updated_at,
            (strptime(regexp_replace(l.last_update_date, '^\\w+, ', '') || ' '
                || regexp_replace(l.last_update_time, ' E[SD]T$', ''), '%B %d, %Y %-I:%M:%S %p')
                at time zone 'America/New_York') as lis_updated_at,
            s.dd_effective_date, greatest(s.dd_as_at_date, l.dd_as_at_date) as dd_as_at_date,
            s.dd_sourced_at
        from s_senators as s left join s_senators_lis as l using (bioguide_id)
        """,
    ),
    "committees": Build(
        ("committee_code",),
        f"""
        select coalesce(subcommittee_code, committee_code) as committee_code,
            case when subcommittee_code is null then 'committee' else 'subcommittee' end as kind,
            tidy(coalesce(subcommittee_name, committee_name)) as committee_name,
            committee_code as parent_committee_code, tidy(committee_name) as parent_committee_name,
            majority_party, {CARRIED}
        from s_committees
        """,  # noqa: S608
    ),
    "committee_assignments": Build(
        ("committee_code", "bioguide_id"),
        """
        with seats as (
            select m.*, coalesce(m.subcommittee_code, m.committee_code) as code, l.bioguide_id,
                row_number() over (partition by code order by m.row_no) as list_position
            from s_committee_members as m left join s_senators_lis as l
                on name_key(m.last) = name_key(l.last) and m.state = l.state
        )
        select coalesce(s.code, c.code) as committee_code,
            case when s.subcommittee_code is null then 'committee' else 'subcommittee' end as kind,
            tidy(coalesce(n.subcommittee_name, n.committee_name, c.name)) as committee_name,
            coalesce(s.committee_code, c.code) as parent_committee_code,
            coalesce(s.bioguide_id, c.bioguide_id) as bioguide_id,
            coalesce(tidy(s.last), tidy(l.last)) as last_name,
            coalesce(tidy(s.first), tidy(l.first)) as first_names,
            coalesce(s.state, l.state) as state, coalesce(s.party, l.party) as party,
            s.position, c.position as lis_position, s.list_position::smallint as list_position,
            s.code is not null as in_committee_list, c.code is not null as in_senator_list,
            coalesce(s.dd_effective_date, c.dd_effective_date) as dd_effective_date,
            coalesce(s.dd_as_at_date, c.dd_as_at_date) as dd_as_at_date,
            coalesce(s.dd_sourced_at, c.dd_sourced_at) as dd_sourced_at
        from seats as s full join s_senators_lis_committees as c
            on s.code = c.code and s.bioguide_id = c.bioguide_id
        left join s_senators_lis as l on l.bioguide_id = c.bioguide_id
        left join s_committees as n
            on s.code = coalesce(n.subcommittee_code, n.committee_code)
        """,
    ),
    "service_periods": Build(
        ("service_no",),
        f"""
        select service_no, bioguide_id, name_as_printed, {_NAMED}, party, state, start_date,
            end_date,
            end_as_printed is null as is_serving, start_as_printed, end_as_printed, other_service,
            footnote, document_id, {CARRIED}
        from s_service {_from(CHRONOLOGY)}
        """,  # noqa: S608
    ),
    "appointments": Build(
        ("bioguide_id", "appointed_date"),
        f"""
        select bioguide_id, name as senator_name, surname as last_name, party, state,
            appointed_date,
            oath_date, elected, footnote, document_id, {CARRIED}
        from s_appointed {_from(APPOINTED)}
        """,  # noqa: S608
    ),
    "deaths_in_office": Build(
        ("senator_name", "died_date"),
        f"""
        select bioguide_id, name as senator_name, {_NAMED}, state, congress, session, died_date,
            after_adjournment, document_id, {CARRIED}
        from s_died {_from(DIED)}
        """,  # noqa: S608
    ),
    "former_senators": Build(
        ("bioguide_id",),
        f"""
        select bioguide_id, name as senator_name, {_NAMED}, party, state,
            died_date is null as is_living,
            died_date, service as service_as_printed, document_id, {CARRIED}
        from s_former join s_documents on document_id
            = case when died_date is null then '{LIVING}' else '{NECROLOGY}' end
        """,  # noqa: S608
    ),
    "party_changes": Build(
        ("senator_name", "spell_no"),
        f"""
        select as_headed as senator_name, state, bioguide_id, spell_no, party, start_year, end_year,
            as_printed, account, document_id, {CARRIED}
        from s_changed {_from(CHANGED)}
        """,  # noqa: S608
    ),
}
"""The tables of a build, each from the views of raw and the lists that ``build`` lays."""
CHECKS: Final[Mapping[str, tuple[str, str]]] = {
    "lists_agree": (
        "the Senate's two lists name the same Senators, of the same State and party.",
        (
            "select bioguide_id, s.state, l.state as lis_state, s.party, l.party as lis_party "
            "from s_senators as s full join s_senators_lis as l using (bioguide_id) "
            "where s.state is distinct from l.state or s.party is distinct from l.party"
        ),
    ),
    "seats_filled": (
        "every seat on a committee is a Senator's, told by surname and State.",
        "from committee_assignments where bioguide_id is null or last_name is null",
    ),
    "seats_kept": (
        "a committee's list loses no seat.",
        (
            "select count(*) from s_committee_members having count(*) <> "
            "(select count(*) from committee_assignments where in_committee_list)"
        ),
    ),
    "service_in_order": (
        "the chronological list runs by year, and no service ends before it starts.",
        (
            "select * from (select *, lag(start_date) over (order by service_no) as before from "
            "service_periods) where year(start_date) < year(before) or end_date < start_date"
        ),
    ),
    "deaths_counted": (
        "the page of those who died in office counts as many as it lists.",
        (
            "select counted, listed from (select try_cast(regexp_extract("  # noqa: S608
            "string_agg(passage_text, ' ' order by passage_no), "
            "'There have been (\\d+) senators who have died', 1) as int) as counted"
            f" from lake.data.senate.members.passages where document_id = '{DIED}'), "
            "(select count(*) as listed from deaths_in_office) where counted <> listed"
        ),
    ),
}


def build(con: duckdb.DuckDBPyConnection) -> Mapping[str, int]:
    """Bring the documents' text up to date, then replace the other tables as one; their rows.

    A failed check raises and those tables keep their rows. Needs the raw tables of
    ``house.members`` too: GPO's records there tell the IDs of Senators since 1977.
    """
    con.execute("set memory_limit = '4GB'; set threads = 4")
    rows: dict[str, int] = {
        **write_documents(con, "senate.members", workers=2),
        **write_passages(con, "senate.members"),
    }
    con.execute(MACROS)
    version: int = snapshot(con)
    view_raw(con, "house.members", "h", version)
    view_raw(con, "senate.members", "s", version)
    lay_history(con, version)
    return {**rows, **write(con, "senate.members", BUILDS, CHECKS)}
