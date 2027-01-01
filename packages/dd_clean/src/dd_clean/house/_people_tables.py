"""The ``select`` of each table about persons: ``persons``, ``terms``, ``name_keys``.

They read what ``dd_clean.house._people`` lays; a later one reads the earlier ones by name.
"""

from collections.abc import Mapping
from typing import Final

from dd_clean._member_lists import CARRIED, LATEST, Build
from dd_clean.senate._history import APPOINTED, DIED, LIVING


def _page(document_id: str) -> str:
    """The lineage of a document, to join to every row read from it."""
    return f"(select {CARRIED} from s_documents where document_id = '{document_id}') as d"  # noqa: S608


PEOPLE: Final[Mapping[str, Build]] = {
    "biographies": Build(
        ("biography_no",),
        f"""
        select biography_no, bioguide_id, name_as_printed, last_name, first_names, suffix,
            other_names, relatives, offices, see_also, states, born_date, born, died_date, died,
            biography, bibliography, document_id, first_page_no, last_page_no, {CARRIED}
        from b_biographies
        """,  # noqa: S608
    ),
    "biography_service": Build(
        ("biography_no", "service_no"),
        f"""
        select s.biography_no, s.service_no, b.bioguide_id, s.chamber,
            (select coalesce(list(party order by said_no), []) from (
                select party, min(said_no) as said_no from b_parties as p
                where p.biography_no = s.biography_no and p.congress <= congress_of(
                        greatest(coalesce(s.end_date, date '2005-01-03') - 1, s.start_date))
                    and p.congress >= (select coalesce(max(f.congress), 0) from b_parties as f
                        where f.biography_no = s.biography_no
                            and f.congress <= congress_of(s.start_date))
                group by party)) as parties,
            s.start_date, s.end_date, s.is_open,
            case when s.chamber <> 'continental' then congress_of(s.start_date) end::smallint
                as first_congress,
            case when s.chamber <> 'continental' then congress_of(greatest(s.end_date - 1,
                s.start_date)) end::smallint as last_congress,
            tidy(s.dates_as_printed) as dates_as_printed, tidy(s.passage) as passage, {CARRIED}
        from b_services as s join b_biographies as b using (biography_no)
        """,  # noqa: S608
    ),
    "service_tenures": Build(
        ("state", "name_as_printed"),
        f"""
        select bioguide_id, name_as_printed, state, party, term_count, congresses,
            congresses_as_printed, since_date, document_id, {CARRIED}
        from w_tenure
        """,  # noqa: S608
    ),
    "terms": Build(
        ("bioguide_id", "congress", "chamber"),
        f"""
        select bioguide_id, congress, chamber, mode(state) as state,
            arg_max(district, coalesce(seen_date, start_date, date '1789-01-01')) as district,
            case when count(distinct coalesce(code, party)) filter (where party_rank = 1) = 1
                then any_value(code) filter (where party_rank = 1) end as party,
            case when count(distinct coalesce(code, party)) filter (where party_rank = 1) = 1
                then any_value(coalesce(party_name, party)) filter (where party_rank = 1) end
                as party_name,
            list_sort(coalesce(list(distinct coalesce(code, party)) filter (where party is not null
                and told_by not in ('hearing', 'terms of service') and is_one_of is null),
                list(distinct coalesce(code, party)) filter (where party is not null))) as parties,
            arg_min(start_date, (rank, start_date)) as start_date,
            arg_min(told_by, (rank, start_date)) filter (where start_date is not null)
                as start_date_from,
            arg_max(end_date, (-rank, end_date)) filter (where is_last) as end_date,
            arg_max(told_by, (-rank, end_date)) filter (where is_last and end_date is not null)
                as end_date_from,
            min(seen_date) as first_seen_date, max(seen_date) as last_seen_date,
            congress = (select max(congress) from w_told as w
                where w.told_by in ('clerk', 'senate') and w.chamber = t.chamber)
                and (chamber, bioguide_id) in (select ('senate', bioguide_id) from s_senators
                    union all
                    select ('house', bioguide_id) from h_members
                        where filename = 'MemberData.xml') as is_current,
            congress_start(congress) as congress_start_date,
                congress_start(congress + 1) as congress_end_date,
            list_sort(list(distinct told_by)) as told_by, {LATEST}
        from (  -- who left and came back within a Congress ended with the last spell
            select *, start_date is null or start_date = max(start_date)
                over (partition by bioguide_id, congress, chamber, told_by) as is_last,
                -- who saw a vote, or keeps account of who changed, goes first; then whoever saw
                -- the Member on a day, the last of them; then the book
                rank() over (partition by bioguide_id, congress, chamber order by party is null,
                    case when is_one_of then 7 when told_by in ('roll call', 'clerk',
                        'senate party changes') then 0
                        when seen_date is not null and told_by <> 'hearing' then 1 else
                        case told_by when 'biographical directory' then 2 when 'history of bills'
                            then 3 when 'hearing' then 5 when 'terms of service' then 6 else 4 end
                    end, seen_date desc) as party_rank,
                p.code, case when party = 'L' and congress > 100 then 'Libertarian'
                    else p.name end as party_name
            from w_seats left join w_parties as p
                on p.said = party and not (party = 'L' and congress > 100)
        ) as t group by bioguide_id, congress, chamber
        """,  # noqa: S608
    ),
    "persons": Build(
        ("bioguide_id",),
        f"""
        with names as (
            select bioguide_id, name, congress,
                case told_by when 'clerk' then 1 when 'senate' then 1 when 'directory' then 2
                    when 'record' then 3 when 'hearing' then 4 else 5 end as rank, {CARRIED}
            from w_seats where name is not null
            union all select bioguide_id,
                tidy(last) || ', ' || tidy(first) || coalesce(', ' || tidy(suffix), ''),
                999, 5, {CARRIED} from s_senators_lis
            union all select bioguide_id, name, 0, 6, d.* from s_died cross join {_page(DIED)}
            union all select bioguide_id, name, 0, 6, d.* from s_former cross join {_page(LIVING)}
            union all select bioguide_id, surname || ', ' || replace(name, surname, '')
                || coalesce(', ' || suffix_part(name), ''), 0, 7, d.*
                    from s_appointed cross join {_page(APPOINTED)}
            union all select bioguide_id, last_name || ', ' || concat_ws(', ', first_names, suffix)
                || coalesce(' (' || case when other_names not like 'of %'
                    then other_names end || ')', ''),
                0, 8, {CARRIED} from b_biographies
            union all select name_id, regexp_replace(name, ' \\(..\\)$', ''), 0, 9, {CARRIED}
                from h_roll_call_members
        ), known as (
            select bioguide_id, arg_min(tidy(name), (rank, -congress, name)) as name,
                arg_min(nickname_part(name), (rank, -congress, name)) as nickname,
                arg_min(suffix_part(name), (rank, -congress, name)) as suffix,
                list_sort(list(distinct tidy(name))) as name_variants, {LATEST}
            from names where bioguide_id is not null
                and (rank < 9 or bioguide_id not in (select bioguide_id from names
                    where rank < 9 and bioguide_id is not null))
            group by 1
        ), served as (
            select bioguide_id, min(congress) as first_congress, max(congress) as last_congress,
                bool_or(chamber = 'house') as in_house, bool_or(chamber = 'senate') as in_senate,
                coalesce(list_sort(list(distinct state) filter (where state is not null)), [])
                    as states, bool_or(is_current) as is_current
            from terms group by 1
        ), dead as (
            select bioguide_id, arg_min(died_date, (rank, died_date)) as died_date,
                arg_min(told_by, rank) as told_by from (
                select bioguide_id, died_date, 'senate deaths' as told_by, 1 as rank from s_died
                union all select bioguide_id, died_date, 'senate necrology', 2 from s_former
                union all select bioguide_id, died_date, 'biographical directory', 3
                    from b_biographies
                union all select predecessor_memindex, strptime(nullif(predecessor_vacate_date,
                    ''), '%Y%m%d')::date, 'clerk', 4
                from h_members where predecessor_cause = 'D' and filename = 'MemberData.xml'
            ) where died_date is not null group by 1
        )
        select k.bioguide_id, k.name, last_part(k.name) as last_name,
            first_part(k.name) as first_names, k.suffix, k.nickname,
            tidy(concat_ws(' ', b.first_names, b.suffix)) as full_first_names, k.name_variants,
            coalesce(b.born_date, n.born_date) as born_date,
            case when b.born_date is not null then 'biographical directory'
                when n.born_date is not null then 'directory' end as born_date_from, b.born,
            d.died_date, d.told_by as died_date_from, b.died, b.relatives,
            coalesce(s.in_house, false) as in_house, coalesce(s.in_senate, false) as in_senate,
            coalesce(s.states, []) as states, s.first_congress, s.last_congress,
            coalesce(s.is_current, false) as is_current, l.lis_member_id,
            b.biography_no, k.dd_effective_date, k.dd_as_at_date, k.dd_sourced_at
        from known as k left join served as s using (bioguide_id)
            left join b_biographies as b using (bioguide_id)
        left join w_born as n using (bioguide_id) left join dead as d using (bioguide_id)
        left join s_senators_lis as l using (bioguide_id)
        """,  # noqa: S608
    ),
    "name_keys": Build(
        ("bioguide_id", "congress", "chamber"),
        f"""
        with said as (
            select bioguide_id, last_name, suffix, nickname, unnest(name_variants) as variant
                from persons
        ), keys as (
            select bioguide_id, any_value(last_name) as last_name, any_value(suffix) as suffix,
                name_key(any_value(last_name)) as last_name_key,
                list_sort(list(distinct name_key(last_part(variant)))) as last_name_keys,
                list_sort(list_distinct(flatten(list(name_words(regexp_replace(variant, '^[^,]*,',
                    '')))))) as first_name_keys,
                list_sort(list(distinct name_key(regexp_extract(variant, ',\\s*(\\S)', 1)))
                    filter (where name_key(regexp_extract(variant, ',\\s*(\\S)',
                        1)) is not null)) as first_initials,
                list_sort(list(distinct nickname_part(variant))
                    filter (where nickname_part(variant) is not null))
                    as nicknames
            from said group by 1
        ), heard as (  -- "Bono", "Rodgers (WA)", "Chenoweth": shorter than any list has them
            select bioguide_id, list(distinct name_key(
                regexp_replace(split_part(name, ',', 1), '( \\(| of ).*$', ''))) as heard_keys
            from (
                select name_id as bioguide_id, name from h_roll_call_members
                union all select bioguide_id, name_parsed from h_gpo_record_members
                where chamber is not null
                    and not regexp_matches(name_parsed, '^(Mr|Mrs|Ms|Miss|Dr)\\b')
            ) where bioguide_id is not null and name is not null group by 1
        ), rows as (
            select t.bioguide_id, t.congress, t.chamber, k.last_name_key,
                list_sort(list_distinct(k.last_name_keys || coalesce(h.heard_keys, [])))
                    as last_name_keys, k.first_name_keys,
                k.first_initials, k.last_name, k.suffix, k.nicknames, t.state, t.district, t.party,
                coalesce(t.start_date, t.congress_start_date) as valid_from,
                coalesce(t.end_date, (select min(u.start_date) from terms as u
                    where t.chamber = 'house' and u.chamber = 'senate'
                        and u.bioguide_id = t.bioguide_id and u.congress = t.congress
                        and u.start_date > t.congress_start_date), t.congress_end_date) as valid_to,
                t.start_date is not null and (t.end_date is not null or t.is_current) as is_stated,
                t.dd_effective_date, t.dd_as_at_date, t.dd_sourced_at
            from terms as t join keys as k using (bioguide_id)
                left join heard as h using (bioguide_id)
        )
        select r.* exclude ({CARRIED}),
            (count(*) over (partition by congress, chamber, last_name_key,
                state) - 1)::smallint as same_name_in_state,
            (count(distinct bioguide_id) over (partition by congress, last_name_key) - 1)::smallint
                as same_name_in_congress, {CARRIED}
        from rows as r
        """,  # noqa: S608
    ),
}
