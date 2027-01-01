"""Builds ``lake.data.house.members``: the seats of today, and who sat in either chamber and when.

The Clerk's lists become a row a seat, a committee and a place on one; each edition of the
Congressional Directory, roll call, hearing and day of the Congressional Record a row, with its
Members beside it. Out of all of them and the printed Biographical Directory come ``persons``, one
row a Bioguide ID, their ``terms``, and ``name_keys`` to find them by name (``_people``). The
columns: the migration ``V72__data_house_members.sql``.
"""

from collections.abc import Mapping
from typing import Final

import duckdb

from dd_clean._documents import write_documents
from dd_clean._member_lists import CARRIED, MACROS, Build, view_raw, write, write_passages
from dd_clean._polars import snapshot
from dd_clean.house._people import CLERKS, lay_people
from dd_clean.house._people_tables import PEOPLE
from dd_clean.senate._history import lay_history

_DAY: Final = "strptime(nullif({0}, ''), '%Y%m%d')::date as {1}"


_PREDECESSOR: Final = (
    "cause", "bioguide_id", "last_name", "first_name", "middle_name", "official_name",
    "formal_name", "sort_name", "title", "party", "vacate_date", "footnote",
)  # fmt: skip
"""What the list has of who held a seat before, which it says only of a seat that changed hands."""


def _seats(which: str) -> str:
    """The seats of the Clerk's files that pass ``which``, every column of the source's."""
    return f"""
        select m.filename, f.congress_num::smallint as congress, statedistrict as seat,
            state_postal_code as state, state_fullname as state_name,
            statedistrict[3:]::smallint as district, district as district_name,
            bioguide_id = '' as is_vacant, nullif(bioguide_id, '') as bioguide_id,
            nullif(lastname, '') as last_name, nullif(firstname, '') as first_name,
            bare_name(middlename) as middle_name, nullif(suffix, '') as suffix,
            nickname_part(concat_ws(' ', firstname, middlename)) as nickname,
            nullif(courtesy, '') as courtesy, nullif(official_name, '') as official_name,
            nullif(formal_name, '') as formal_name, nullif(namelist, '') as list_name,
            nullif(sort_name, '') as sort_name, nullif(party, '') as party,
            nullif(caucus, '') as caucus, nullif(prior_congress::smallint, 0) as prior_congress,
            nullif(townname, '') as home_town, nullif(office_building, '') as office_building,
            nullif(office_room, '') as office_room, nullif(office_zip, '') as office_zip,
            nullif(office_zip_suffix, '') as office_zip4, nullif(phone, '') as phone,
            {_DAY.format("elected_date", "elected_date")},
            {_DAY.format("sworn_date", "sworn_date")}, nullif(footnote, '') as footnote,
            predecessor_cause, nullif(predecessor_memindex, '') as predecessor_bioguide_id,
            predecessor_lastname as predecessor_last_name,
            predecessor_firstname as predecessor_first_name,
            nullif(predecessor_middlename, '') as predecessor_middle_name,
            predecessor_official_name, predecessor_formal_name,
            nullif(predecessor_title, '') as predecessor_title, predecessor_sort_name,
            predecessor_party, {_DAY.format("predecessor_vacate_date", "predecessor_vacate_date")},
            nullif(predecessor_footnote, '') as predecessor_footnote, m.dd_effective_date,
            m.dd_as_at_date, m.dd_sourced_at
        from h_members as m join h_member_files as f using (filename) where {which}
    """  # noqa: S608


_TAGS: Final = (
    "accessId", "branch", "category", "chamber", "collectionCode", "congress", "docClass",
    "session",
)  # fmt: skip
"""Elements of GPO's records that repeat its ID, its columns or, in every record, one constant."""
_CARRIED_TAGS: Final = (
    "heldDate", "congCommittee", "type", "isAppropriation", "isNomination", "isErrata",
    "jacketId", "granuleClass", "searchTitle", "dateIngested", "congSerial", "classification",
    "heading", "partNumber", "volumeNumber", "bookNumber", "number", "fiscalyear",
    "preferredCitation", "agency", "bill", "nominee", "law", "USCode", "witness",
    "statuteAtLarge", "congDoc", "cfr", "congCommPrint", "congHASC", "otherHostingOrg",
    "submittedMetadata", "waisDatabaseName", "graphicsInPDF", "textInPDF",
)  # fmt: skip
"""Elements of a hearing's record with a column or a row of their own; any other is in
``other_elements``."""


def _said(tag: str, member: str = "text") -> str:
    """What the first element ``tag`` of a record says."""
    return f"(list_filter(elements, lambda e: e->>'tag' = '{tag}')[1]->>'{member}')"


def _all(tag: str, member: str = "text") -> str:
    """What every element ``tag`` of a record says, in its order."""
    return (
        f"list_transform(list_filter(elements, lambda e: e->>'tag' = '{tag}'), "
        f"lambda e: e->>'{member}')"
    )


def _named_in(collection: str) -> Build:
    """Whom each record of a collection of GPO's names, every column of the source's."""
    return Build(
        ("package_id", "row_no"),
        f"""
        select package_id, m.row_no::int as row_no, r.date_issued::date as issued_date,
            m.bioguide_id, tidy(m.name_parsed) as name_parsed, m.name_first_last, m.name_last_first,
            from_json(m.names_other, '["varchar"]') as names_other,
            case m.chamber when 'S' then 'senate' when 'H' then 'house' end as chamber,
            r.congress::smallint as congress, m.congress::smallint as congress_as_sent, m.party,
            m.state, m.role, m.ids_other->>'authorityId' as gpo_authority_id,
            tidy(m.ids_other->>'gpoId') as gpo_id, nullif(m.ids_other, '{{}}') as ids_other,
            m.mentions::int as mentions, {CARRIED.replace("dd_", "m.dd_")}
        from h_gpo_record_members as m join h_gpo_records as r using (package_id)
            where r.collection = '{collection}'
        """,  # noqa: S608
    )


_ISSUE_TAGS: Final = (
    "volume",
    "issue",
    "bookCount",
    "appendId",
    "waisDatabaseName",
    "dateIngested",
)
"""Those of an issue of the Record, or of a year's History of Bills, with a column."""
_ELEMENTS: Final = """
(select *, json_extract(extension, '$[*]') as elements from h_gpo_records where collection = '{0}')
"""
BUILDS: Final[Mapping[str, Build]] = {
    "member_lists": Build(
        ("filename",),
        f"""
        select filename, congress_num::smallint as congress, congress_text,
            session::tinyint as session, filename <> '{CLERKS}' as is_members_elect,
            strptime(publish_date, '%B %d, %Y')::date as published_date, majority as majority_party,
            minority as minority_party, clerk as clerk_name, weburl as website_url, {CARRIED}
        from h_member_files
        """,  # noqa: S608
    ),
    "current_members": Build(
        ("seat",),
        _seats(f"filename = '{CLERKS}'"),
        sparse=("sworn_date", "footnote", *(f"predecessor_{c}" for c in _PREDECESSOR)),
    ),
    "members_elect": Build(("filename", "seat"), _seats(f"filename <> '{CLERKS}'")),
    "committees": Build(
        ("committee_code",),
        f"""
        with both_kinds as (
            select comcode as code, 'committee' as kind, comcode as parent, type, header_text,
                * exclude (type, header_text)
            from h_committees where filename = '{CLERKS}'
            union all by name select subcomcode as code, 'subcommittee' as kind,
                comcode as parent, * from h_subcommittees
            where filename = '{CLERKS}'
        )
        select coalesce(b.code, s.committee_code) as committee_code,
            coalesce(b.kind, case s.committee_type when 'Subcommittee' then 'subcommittee'
                else 'committee' end) as kind,
            coalesce(b.fullname, s.committee_name) as committee_name,
            coalesce(b.parent, case s.committee_type when 'Subcommittee'
                then s.committee_code[:2] || '00' else s.committee_code end)
                as parent_committee_code,
            coalesce(p.fullname, nullif(s.parent_committee, ''), s.committee_name)
                as parent_committee_name,
            coalesce(p.type, lower(nullif(s.committee_type, 'Subcommittee'))) as committee_type,
            b.code is not null as in_list, s.committee_code is not null as in_sheet,
            nullif(b.header_text, '') as header_text, b.ratio_majority::smallint as majority_seats,
            b.ratio_minority::smallint as minority_seats, nullif(b.room, '') as room,
            nullif(b.building_code, '') as building, nullif(b.zip, '') as zip,
            nullif(nullif(b.zip_suffix, '0'), '') as zip4, nullif(b.phone, '') as phone,
            s.committee_name as sheet_name, s.committee_type as sheet_type,
            s.address as sheet_address, s.city as sheet_city, s.state as sheet_state,
            s.zip_code as sheet_zip, nullif(s.telephone, '') as sheet_phone,
            nullif(s.website, '') as website_url,
            coalesce(b.dd_effective_date, s.dd_effective_date) as dd_effective_date,
            coalesce(b.dd_as_at_date, s.dd_as_at_date) as dd_as_at_date,
            coalesce(b.dd_sourced_at, s.dd_sourced_at) as dd_sourced_at
        from both_kinds as b join h_committees as p on p.comcode = b.parent
            and p.filename = b.filename
        full join h_committee_sheet as s on s.committee_code = b.code
        """,  # noqa: S608
        rowless=True,
    ),
    "committee_assignments": Build(
        ("committee_code", "bioguide_id"),
        """
        select a.code as committee_code, c.kind, c.committee_name, c.parent_committee_code,
            c.parent_committee_name, a.bioguide_id, m.seat, m.official_name as member_name, m.state,
            m.district, m.party, m.caucus, a.rank::smallint as party_rank,
            a.leadership as leadership_position, a.dd_effective_date, a.dd_as_at_date,
            a.dd_sourced_at
        from h_committee_assignments as a left join committees as c on c.committee_code = a.code
        left join current_members as m on m.seat = a.statedistrict and m.filename = a.filename
        where a.code is not null
        """,
        rowless=True,
    ),
    "directory_editions": Build(
        ("package_id",),
        f"""
        select e.package_id, title, congress::smallint as congress, congress_years,
            session::tinyint as session, tidy(edition) as edition, date_issued::date as issued_date,
            close_date::date as closed_date, is_digitized::boolean as is_digitized,
            is_interim::boolean as is_interim, is_current_edition::boolean as is_current_edition,
            coalesce(m.members, 0)::int as listed_members, publisher, digital_origin, extent,
            tidy(sudocs) as sudocs, ils_system_id, isbn, former_package_id, preferred_citation,
            wais_database_name, date_ingested::date as ingested_date,
            record_creation_date::date as record_created_date,
            record_change_date::date as record_changed_date, cong_doc_type,
            cong_doc_congress::smallint as cong_doc_congress, cong_doc_number,
            cong_comm_print_chamber, cong_comm_print_congress::smallint as cong_comm_print_congress,
            cong_comm_print_number, pdf_url, text_url,
            sitemap_lastmod::timestamptz as sitemap_changed_at, d.document_id,
            {CARRIED.replace("dd_", "e.dd_")}
        from h_directory_editions as e left join h_documents as d on d.url in (e.pdf_url,
            e.text_url)
        left join (select package_id, count(*) as members from h_directory_members
            group by 1) as m using (package_id)
        """,  # noqa: S608
    ),
    "directory_sections": Build(
        ("package_id", "granule_id"),
        f"""
        select package_id, granule_id, row_no::int as section_no, tidy(title) as title, part_name,
            granule_class, sub_granule_class, state, state_type,
            try_cast(replace(state_population, ',', '') as bigint) as state_population, state_name,
            territory_name, graphics_in_pdf::boolean as graphics_in_pdf,
            tidy(search_title) as search_title, former_granule_id, preferred_citation, details_url,
            pdf_url, html_url, {CARRIED}
        from h_directory_granules
        """,  # noqa: S608
    ),
    "directory_members": Build(
        ("package_id", "granule_id"),
        f"""
        select m.package_id, m.granule_id, e.date_issued::date as issued_date, m.bioguide_id,
            tidy(m.display_name) as display_name, tidy(m.name_parsed) as name_parsed,
            m.name_first_last, m.name_last_first,
            from_json(m.names_other, '["varchar"]') as names_other,
            case m.chamber when 'S' then 'senate' else 'house' end as chamber, m.member_type,
            m.affiliation, m.congress::smallint as congress, m.party, m.state,
            m.district::smallint as district, m.biography, b.born_date,
            string_split(nullif(m.zipcodes, ''), ' ') as zip_codes,
            replace(nullif(regexp_extract(m.constituents, '\\d{{1,3}}(,\\d{{3}})+|\\d{{5,}}'), ''),
                ',', '')::bigint as constituents,
            case when constituents is null or m.constituents not similar to '[\\d,]+'
                then nullif(m.constituents, '') end
                as constituents_text, m.constituents_year::smallint as constituents_year,
            list_transform(json_extract(m.online, '$[*]'),
                lambda o: coalesce(nullif(o->>'href', ''), o->>'text')) as online_urls,
            {CARRIED.replace("dd_", "m.dd_")}
        from h_directory_members as m join h_directory_editions as e using (package_id)
        left join w_born_in as b using (package_id, granule_id)
        """,  # noqa: S608
    ),
    "roll_calls": Build(
        ("roll_call_id",),
        f"""
        select r.filename as roll_call_id, congress::smallint as congress,
            session[1]::tinyint as session, rollcall_num::smallint as roll_call_no,
            strptime(action_date || ' ' || time_etz,
                '%d-%b-%Y %H:%M') at time zone 'America/New_York' as voted_at,
            strptime(action_date, '%d-%b-%Y')::date as voted_date, majority as majority_party,
            coalesce(chamber, committee) as sitting_as, committee is not null as in_committee,
            legis_num as measure, tidy(vote_question) as vote_question, vote_type, vote_result,
            tidy(vote_desc) as description, amendment_num::int as amendment_no, amendment_author,
            yea_total::smallint as yeas, nay_total::smallint as nays,
            present_total::smallint as present, not_voting_total::smallint as not_voting, {CARRIED}
        from h_roll_calls as r
        """,  # noqa: S608
    ),
    **PEOPLE,
    "roll_call_votes": Build(
        ("roll_call_id", "row_no"),
        f"""
        with voters as (
            select v.*, r.congress::smallint as congress,
                strptime(r.action_date, '%d-%b-%Y')::date as day,
                regexp_replace(v.name, ' \\(..\\)$', '') as bare,
                case v.state when 'XX' then regexp_extract(v.name, '\\((..)\\)$', 1)
                    else v.state end as of_state,  -- a Delegate: "Norton (DC)"
                name_key(split_part(bare, ',', 1)) as last_key,
                name_key(split_part(trim(split_part(bare, ',', 2)), ' ', 1)) as first_key
            from h_roll_call_members as v join h_roll_calls as r using (filename)
        ), found as (
            select filename, row_no, any_value(bioguide_id) as bioguide_id from (
                from voters as v join name_keys as k on k.chamber = 'house'
                    and k.congress = v.congress and k.state = v.of_state
                    and list_contains(k.last_name_keys, v.last_key)
                    and v.day between k.valid_from and k.valid_to
                    and (v.first_key is null or list_contains(k.first_initials, v.first_key[1]))
                select v.filename, v.row_no, k.bioguide_id,
                    coalesce(list_contains(k.first_name_keys, v.first_key), false) as is_named
                where v.name_id is null
                qualify is_named = bool_or(is_named) over (partition by v.filename, v.row_no)
            ) group by filename, row_no having count(distinct bioguide_id) = 1
        )
        select v.filename as roll_call_id, v.row_no::smallint as row_no, v.congress,
            coalesce(v.name_id, f.bioguide_id) as bioguide_id,
            case when v.name_id is not null then 'source' when f.bioguide_id is not null
                then 'name' end as bioguide_id_from, v.name, v.unaccented_name,
            v.sort_field as sort_name, v.party, nullif(v.state, 'XX') as state, v.role, v.vote,
            {CARRIED.replace("dd_", "v.dd_")}
        from voters as v left join found as f using (filename, row_no)
        """,  # noqa: S608
    ),
    "hearings": Build(
        ("package_id",),
        f"""
        select package_id, tidy(title) as title, doc_class, lower(chamber) as chamber,
            congress::smallint as congress, session::tinyint as session,
            date_issued::date as issued_date,
            list_sort(list_distinct(list_transform({_all("heldDate")},
                lambda d: try_cast(d as date)))) as held_dates,
            (strftime(issued_date, '%m-%d') not in ('12-31', '01-01') or len(held_dates) > 1)
                and issued_date
                between congress_start(congress::int)
                and congress_start(congress::int + 1) as is_day_known,
            {_said("type")} as hearing_type,
            {_said("isAppropriation")}::boolean as is_appropriation,
            {_said("isNomination")}::boolean as is_nomination,
            {_said("isErrata")}::boolean as is_errata, {_said("fiscalyear")} as fiscal_year,
            {_said("heading")} as heading, coalesce({_said("partNumber")}, part_number) as part,
            {_said("volumeNumber")} as volume, {_said("bookNumber")} as book,
            {_said("number")} as document_no, {_said("preferredCitation")} as preferred_citation,
            tidy({_said("jacketId")}) as jacket_id, tidy({_said("classification")}) as sudocs,
            list_transform(list_filter(elements, lambda e: e->>'tag' = 'congSerial'),
                lambda e: concat_ws(' ', nullif(e->>'prefix', ''), (e->>'congress') || '-'
                || (e->>'number'), nullif(e->>'detail', ''))) as serial_nos,
            {_said("congHASC", "congress")} || '-' || {_said("congHASC", "number")} as hasc_no,
            {_all("otherHostingOrg")} as other_hosts, {_all("witness")} as witnesses, pages,
            tidy({_said("searchTitle")}) as search_title, {_said("granuleClass")} as granule_class,
            {_said("submittedMetadata")} as submitted_metadata,
            {_said("waisDatabaseName")} as wais_database_name,
            {_said("graphicsInPDF")}::boolean as graphics_in_pdf,
            {_said("textInPDF")}::boolean as text_in_pdf,
            {_said("dateIngested")}::date as ingested_date, pdf_url,
            'https://www.govinfo.gov/app/details/' || package_id as details_url,
            sitemap_lastmod::timestamptz as sitemap_changed_at,
            nullif(to_json(list_filter(elements, lambda e: e->>'tag' not
                in {(*_TAGS, *_CARRIED_TAGS)}))::varchar, '[]') as other_elements, {CARRIED}
        from {_ELEMENTS.format("CHRG")}
        """,  # noqa: S608
    ),
    "hearing_committees": Build(
        ("package_id", "committee_no"),
        f"""
        select * exclude (c) from (select package_id, generate_subscripts(committees,
            1)::smallint as committee_no, unnest(committees) as c,
            c->>'authorityId' as gpo_authority_id, case c->>'chamber' when 'S' then 'senate'
                when 'H' then 'house'
                when 'J' then 'joint' end as chamber,
            (c->>'congress')::smallint as congress, c->>'type' as committee_type,
            tidy(coalesce(list_filter(json_extract(c, '$.children[*]'),
                lambda n: n->>'type' = 'authority-standard')[1]->>'text',
                list_filter(json_extract(c, '$.children[*]'),
                    lambda n: n->>'type' = 'parsed')[1]->>'text')) as committee_name,
            tidy(list_filter(json_extract(c, '$.children[*]'),
                lambda n: n->>'type' = 'authority-short')[1]->>'text') as short_name,
            json_extract_string(list_filter(json_extract(c, '$.children[*]'),
                lambda n: n->>'tag' = 'subCommittee')::json,
                '$[*].children[*].text') as subcommittees, {CARRIED}
        from (
            select *, list_filter(elements, lambda e: e->>'tag' = 'congCommittee') as committees
            from {_ELEMENTS.format("CHRG")}
        ))
        """,  # noqa: S608
    ),
    "hearing_references": Build(
        ("package_id", "reference_no"),
        f"""
        select * exclude (e) from (select package_id, generate_subscripts(said,
            1)::smallint as reference_no, unnest(said) as e,
            e->>'tag' as element, coalesce(e->>'type', case when e->>'tag' = 'law' then
                case when (e->>'isPrivate')::boolean then 'PRIVATE' else 'PUBLIC' end end)
                    as document_type,
            (e->>'congress')::smallint as congress, tidy(coalesce(e->>'number',
                e->>'title', e->>'volume')) as number,
            e->>'context' as context, e->>'chamber' as chamber, e->>'state' as state,
            list_filter(json_extract(e, '$.children[*]'),
                lambda n: n->>'tag' = 'name')[1]->>'text' as name,
            list_filter(json_extract(e, '$.children[*]'),
                lambda n: n->>'tag' = 'position')[1]->>'text' as position,
            list_transform(list_filter(json_extract(e, '$.children[*]'),
                lambda n: n->>'tag' not in ('name', 'position')), lambda n: concat_ws(' ',
                    n->>'tag', n->>'number', n->>'pages', n->>'detail'))
                as places, {CARRIED}
        from (
            select *,
                list_filter(elements, lambda e: e->>'tag'
                    in ('agency', 'bill', 'nominee', 'law', 'USCode', 'statuteAtLarge', 'congDoc',
                    'cfr', 'congCommPrint')) as said
            from {_ELEMENTS.format("CHRG")}
        ))
        """,  # noqa: S608
    ),
    "hearing_members": _named_in("CHRG"),
    "record_issues": Build(
        ("package_id",),
        f"""
        select package_id, date_issued::date as issued_date, title, part_number,
            {_said("volume")}::smallint as volume, {_said("issue")}::smallint as issue,
            congress::smallint as congress, session::tinyint as session,
            {_said("bookCount")}::smallint as book_count, {_said("appendId")} as append_id, pages,
            {_said("waisDatabaseName")} as wais_database_name,
            {_said("dateIngested")}::date as ingested_date, pdf_url,
            sitemap_lastmod::timestamptz as sitemap_changed_at,
            nullif(to_json(list_filter(elements, lambda e: e->>'tag' not
                in {(*_TAGS, *_ISSUE_TAGS)}))::varchar, '[]') as other_elements, {CARRIED}
        from {_ELEMENTS.format("CREC")}
        """,  # noqa: S608
    ),
    "record_members": _named_in("CREC"),
    "bill_histories": Build(
        ("package_id",),
        f"""
        select package_id, package_id[5:8]::smallint as year, title,
            {_said("volume")}::smallint as volume, congress::smallint as congress,
            session::tinyint as session, pages,
            {_said("waisDatabaseName")} as wais_database_name,
            {_said("dateIngested")}::date as ingested_date, pdf_url,
            sitemap_lastmod::timestamptz as sitemap_changed_at,
            nullif(to_json(list_filter(elements, lambda e: e->>'tag' not
                in {(*_TAGS, *_ISSUE_TAGS)}))::varchar, '[]') as other_elements, {CARRIED}
        from {_ELEMENTS.format("HOB")}
        """,  # noqa: S608
    ),
    "bill_history_members": _named_in("HOB"),
}
"""The tables in the order they are made: a ``select`` reads raw and the tables before it."""
_ALL_KEPT: Final[Mapping[str, str]] = {
    "current_members": f"h_members where filename = '{CLERKS}'",
    "members_elect": f"h_members where filename <> '{CLERKS}'",
    "committees where in_list": "(select filename from h_committees union all "  # noqa: S608
    f"select filename from h_subcommittees) where filename = '{CLERKS}'",
    "committee_assignments": "h_committee_assignments where code is not null",
    "directory_editions": "h_directory_editions",
    "directory_sections": "h_directory_granules",
    "directory_members": "h_directory_members",
    "roll_calls": "h_roll_calls",
    "roll_call_votes": "h_roll_call_members",
    "hearings": "h_gpo_records where collection = 'CHRG'",
    "record_issues": "h_gpo_records where collection = 'CREC'",
    "bill_histories": "h_gpo_records where collection = 'HOB'",
}
"""The raw rows that a table has one row for each of."""
CHECKS: Final[Mapping[str, tuple[str, str]]] = {
    "rows_kept": (
        "every row of raw is in the clean table made of it.",
        "from ("  # noqa: S608
        + " union all ".join(
            f"select $${name}$$ as made, (select count(*) from {name}) as rows, "  # noqa: S608
            f"(select count(*) from {raw}) as raw_rows"
            for name, raw in _ALL_KEPT.items()
        )
        + """
            union all select 'hearing_members, record_members, bill_history_members',
                (select count(*) from hearing_members) + (select count(*) from record_members)
                    + (select count(*) from bill_history_members),
                (select count(*) from h_gpo_record_members)
        ) where rows <> raw_rows
        """,
    ),
    "seats_tied": (
        "a place on a committee is of a committee and a seat the same file lists.",
        "from committee_assignments where committee_name is null or seat is null",
    ),
    "sheet_tied": (
        "a committee both in the Clerk's list and in the sheet has one name.",
        "from committees where in_list and in_sheet and sheet_name <> committee_name",
    ),
    "left_out_is_empty": (
        "what clean leaves out of raw says nothing: a time written twice, a mark of no footnote.",
        """
        select filename, statedistrict, elected_date, sworn_date, footnote_ref from h_members
        where footnote_ref <> '0' or predecessor_footnote_ref <> '0' or exists (
            from (values (elected_date, elected_date_text), (sworn_date, sworn_date_text),
                (predecessor_vacate_date, predecessor_vacate_date_text)) as d (day, text)
            where day <> '' and strptime(day, '%Y%m%d')
                <> strptime(regexp_replace(text, '\\s+', ' '), '%B %d, %Y')
        )
        union all select package_id, granule_id, null, null, authority_id
        from h_directory_members where authority_id <> ''
        union all select filename, action_date, action_time, time_etz, null from h_roll_calls
        where strptime(action_time, '%I:%M %p') <> strptime(time_etz, '%H:%M')
        """,
    ),
    "votes_add_up": (
        "the votes of a roll call are as many as its totals say.",
        """
        select r.roll_call_id, r.yeas, r.nays, r.present, r.not_voting, v.* exclude (roll_call_id)
        from roll_calls as r join (
            select roll_call_id, count(*) filter (where vote in ('Yea', 'Aye')) as voted_yea,
                count(*) filter (where vote in ('Nay', 'No')) as voted_nay,
                count(*) filter (where vote = 'Present') as voted_present,
                count(*) filter (where vote = 'Not Voting') as did_not
            from roll_call_votes group by 1
        ) as v using (roll_call_id)
        where r.yeas <> voted_yea or r.nays <> voted_nay or r.present <> voted_present
            or r.not_voting <> did_not
        """,
    ),
    "book_read": (
        "the book names a person once for each Bioguide ID, and nobody dies before being born.",
        """
        select bioguide_id, name_as_printed, born_date, died_date from biographies
        where died_date < born_date or bioguide_id in (
            select bioguide_id from biographies group by 1 having count(*) > 1
        )
        """,
    ),
    "one_chamber": (
        "nobody sits in both chambers for more than 90 days, as the sources' dates can overlap.",
        """
        select bioguide_id, congress, h.start_date, h.end_date, s.start_date, s.end_date
        from terms as h join terms as s using (bioguide_id, congress)
        where h.chamber = 'house' and s.chamber = 'senate' and h.start_date is not null
            and h.end_date is not null and s.end_date is not null
            and least(h.end_date, s.end_date) - greatest(h.start_date, s.start_date) > 90
        """,
    ),
    "terms_in_congress": (
        "a term lies in its Congress.",
        """
        select bioguide_id, congress, chamber, start_date, end_date from terms
        where start_date < congress_start_date or end_date > congress_end_date
            or start_date > end_date
        """,
    ),
    "today_serves": (
        "whoever sits today has a term that says so, and nobody else.",
        """
        from (
            select bioguide_id from current_members where not is_vacant
            union all select bioguide_id from s_senators
        ) full join (select bioguide_id as serving from terms where is_current)
            on bioguide_id = serving
        where bioguide_id is null or serving is null
        """,
    ),
    "everybody_named": (
        "every Bioguide ID in a table is of a person.",
        " union all ".join(
            f"select '{name}' as seen_in, bioguide_id from {name} where bioguide_id is not null "  # noqa: S608
            "and bioguide_id not in (select bioguide_id from persons)"
            for name in (
                "current_members",
                "directory_members",
                "roll_call_votes",
                "terms",
                "biographies",
            )
        ),
    ),
}


def build(con: duckdb.DuckDBPyConnection) -> Mapping[str, int]:
    """Bring the documents' text up to date, then replace the other tables as one; their rows.

    A failed check raises and those tables keep their rows. Needs the raw tables of
    ``senate.members`` too. The Biographical Directory is read from the clean ``pages``, which
    the first step has just brought up to date.
    """
    con.execute("set memory_limit = '6GB'; set threads = 4")
    rows: dict[str, int] = {
        **write_documents(con, "house.members", workers=2),
        **write_passages(con, "house.members"),
    }
    con.execute(MACROS)
    version: int = snapshot(con)
    view_raw(con, "house.members", "h", version)
    view_raw(con, "senate.members", "s", version)
    lay_history(con, version)
    lay_people(con, version)
    return {**rows, **write(con, "house.members", BUILDS, CHECKS)}
