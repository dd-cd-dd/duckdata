"""Who the persons are, by Bioguide ID, and the terms they served, out of every source that tells.

``lay_people`` makes the temp tables that ``persons``, ``terms``, ``name_keys`` and ``biographies``
are read from. ``w_told`` has a row for every time a source says that somebody sat: the lists of
today, the editions of the Congressional Directory, GPO's records of hearings and of the
Congressional Record, the Senate's chronological list and the printed Biographical Directory, whose
biographies get their Bioguide ID here, by surname, State and time of service.
"""

import io
import re
from collections.abc import Mapping
from datetime import datetime
from typing import Final

import duckdb
import polars as pl
import pypdf

from dd_clean._member_lists import CARRIED, STATES, lay, served
from dd_clean.house._biographies import read_biographies
from dd_clean.senate._history import CHANGED

BOOK: Final = "biographical_directory/GPO-CDOC-108hdoc222.pdf"
TENURE: Final = "member_info/Terms_of_Service.pdf"
CLERKS: Final = "MemberData.xml"
"""The file of the Members of the current Congress; the others list Members-elect."""
PARTIES: Final[Mapping[str, tuple[str, tuple[str, ...]]]] = {
    "D": ("Democratic", ("Democrat", "Democratic-Farmer-Labor", "Democrat-Farmer-Labor",
        "Union Democrat", "Jefferson Democrat", "Democrat-Liberal", "States Rights Democrat",
        "Van Buren Democrat")),
    "R": ("Republican", ("Union Republican", "Republican-Conservative", "Progressive Republican")),
    "I": ("Independent", ()),
    "ID": ("Independent Democrat", ("Independent-Democrat",)),
    "IR": ("Independent Republican", ()),
    "Pro-Admin": ("Pro-Administration", ()),
    "Anti-Admin": ("Anti-Administration", ()),
    "F": ("Federalist", ("Federal",)),
    "DR": ("Democratic Republican", ("Jeffersonian Republican",)),
    "Adams": ("Adams", ("Adams Republican", "Adams Democrat")),
    "Adams-Clay F": ("Adams-Clay Federalist", ()),
    "Adams-Clay R": ("Adams-Clay Republican", ()),
    "CRR": ("Crawford Republican", ("CR",)),
    "JR": ("Jackson Republican", ("Jacksonian Republican",)),
    "J": ("Jacksonian", ("Jackson", "Jackson Democrat")),
    "AJ": ("Anti-Jackson", ("Anti-Jacksonian",)),
    "NR": ("National Republican", ()),
    "N": ("Nullifier", ()),
    "W": ("Whig", ("States-Rights Whig",)),
    "L": ("Liberty", ()),
    "LO": ("Law & Order", ()),
    "FS": ("Free Soil", ("Free-Soil", "Free Soiler", "Free-Soiler")),
    "Am": ("American (Know-Nothing)", ("American", "AmKN", "AmKn", "AM")),
    "OP": ("Opposition", ()),
    "U": ("Unionist", ("Union",)),
    "UU": ("Unconditional Unionist", ("Uncondidtional Unionist",)),
    "C": ("Conservative", ()),
    "LR": ("Liberal Republican", ()),
    "RA": ("Readjuster", ()),
    "PO": ("Populist", ()),
    "FA": ("Farmer Alliance Party", ()),
    "S": ("Silver", ()),
    "SR": ("Silver Republican", ()),
    "PR": ("Progressive", ()),
    "FL": ("Farmer-Labor", ("Farmer-Laborite",)),
}  # fmt: skip
"""The Senate's codes of the parties since 1789, by the legend of its chronological list, the name
of each, and what else the sources call it. A party the legend lacks keeps its name."""
_SERVICE: Final = re.compile(
    r"(?P<name>[^\d]+?) (?P<terms>\d{1,2}) +(?P<state>[A-Z]{2}) +(?P<party>[A-Z][a-z]+) +"
    r"(?P<congresses>\d+(?:st|nd|rd|th)[\d a-z;]*?) +(?P<since>[A-Z][a-z]+ \d{1,2}, \d{4})"
)
_TENURES: Final = f"""
create or replace temp table w_tenure as
with known as (
    select bioguide_id, state_postal_code as state, lastname || firstname as name, 1 as rank,
        null as congress from h_members where bioguide_id <> ''
    union all select predecessor_memindex, state_postal_code,
        predecessor_lastname || predecessor_firstname, 2, null
    from h_members where predecessor_memindex <> ''
    union all select bioguide_id, state,
        last_part(name_last_first) || split_part(first_part(name_last_first), ' ', 1), 3, congress
    from h_directory_members where chamber = 'H' and name_last_first is not null
    union all select m.bioguide_id, m.state,
        last_part(name_last_first) || split_part(first_part(name_last_first), ' ', 1), 4, r.congress
    from h_gpo_record_members as m join h_gpo_records as r using (package_id)
    where m.chamber = 'H' and name_last_first is not null and r.collection <> 'CHRG'
), found as (
    select t.state, t.name_as_printed, arg_min(k.bioguide_id, k.rank) as bioguide_id
    from w_tenure as t join known as k on k.state = t.state
        and starts_with(name_key(t.name_as_printed), name_key(k.name))
        and (k.congress is null or list_contains(t.congresses, k.congress::smallint))
    where k.bioguide_id is not null group by all
)
select t.*, f.bioguide_id, d.*
from w_tenure as t left join found as f using (state, name_as_printed)
cross join (select document_id, {CARRIED} from h_documents where document_id = '{TENURE}') as d
"""  # noqa: S608
"""The ID of each Member the Clerk's table of service lists: of the Clerk's files, or, for one who
has left since, of whoever GPO's records have for the State in a Congress the table gives."""
_TOLD: Final = f"""
create or replace temp table w_told as
with clerk as (
    select m.*, f.congress_num::smallint as congress,
        strptime(f.publish_date, '%B %d, %Y')::date as day
    from h_members as m join h_member_files as f using (filename) where filename = '{CLERKS}'
)
select bioguide_id, congress, 'house' as chamber, state_postal_code as state,
    statedistrict[3:]::smallint as district, party, day as seen_date,
    strptime(nullif(sworn_date, ''), '%Y%m%d')::date as start_date, null::date as end_date,
    'clerk' as told_by, 2 as rank,
    concat_ws(', ', lastname, tidy(concat_ws(' ', firstname, middlename)), nullif(suffix, ''))
        as name, {CARRIED}
from clerk where bioguide_id <> ''
union all by name
select predecessor_memindex as bioguide_id, congress, 'house' as chamber,
    state_postal_code as state, statedistrict[3:]::smallint as district, predecessor_party as party,
    strptime(nullif(predecessor_vacate_date, ''), '%Y%m%d')::date as end_date, 'clerk' as told_by,
    2 as rank,
    concat_ws(', ', predecessor_lastname, tidy(concat_ws(' ', predecessor_firstname,
        predecessor_middlename))) as name, {CARRIED}
from clerk where predecessor_memindex <> '' and strptime(nullif(predecessor_vacate_date,
    ''), '%Y%m%d') > congress_start(congress)
union all by name
select bioguide_id, congress, 'house' as chamber, state, party[1] as party,
    case when congress = congress_of(since_date) then since_date
        when congress > congress_of(since_date) then congress_start(congress) end as start_date,
    case when congress >= congress_of(since_date) and congress < max(congress) over ()
        then congress_start(congress + 1) end as end_date, 'terms of service' as told_by, 1 as rank,
    {CARRIED}
from (select *, unnest(congresses) as congress from w_tenure) where bioguide_id is not null
union all by name
select m.bioguide_id, e.congress::smallint as congress,
    case m.chamber when 'S' then 'senate' else 'house' end as chamber, m.state,
    try_cast(m.district as smallint) as district, m.party[1] as party,
    e.date_issued::date as seen_date, 'directory' as told_by, 9 as rank,
    coalesce(m.name_last_first, m.name_parsed) as name, m.dd_effective_date, m.dd_as_at_date,
    m.dd_sourced_at
from h_directory_members as m join h_directory_editions as e using (package_id)
    where m.bioguide_id is not null
union all by name
select m.name_id as bioguide_id, r.congress::smallint as congress, 'house' as chamber,
    nullif(m.state, 'XX') as state, m.party[1] as party,
    strptime(r.action_date, '%d-%b-%Y')::date as seen_date, 'roll call' as told_by, 9 as rank,
    m.dd_effective_date, m.dd_as_at_date, m.dd_sourced_at
from h_roll_call_members as m join h_roll_calls as r using (filename) where m.name_id is not null
union all by name
select m.bioguide_id, r.congress::smallint as congress,
    case m.chamber when 'S' then 'senate' else 'house' end as chamber, m.state, m.party[1] as party,
    case r.collection when 'CREC' then r.date_issued::date end as seen_date,
    case r.collection when 'CREC' then 'record' when 'HOB' then 'history of bills'
        else 'hearing' end as told_by, 9 as rank,
    m.name_last_first as name, m.dd_effective_date, m.dd_as_at_date, m.dd_sourced_at
from h_gpo_record_members as m join h_gpo_records as r using (package_id)
where m.bioguide_id is not null and m.chamber is not null and r.congress is not null
union all by name
select bioguide_id, congress_of(last_updated::timestamptz::date)::smallint as congress,
    'senate' as chamber, state, party, last_updated::timestamptz::date as seen_date,
    'senate' as told_by, 9 as rank, last_name || ', ' || first_name as name, {CARRIED}
from s_senators
union all by name
select bioguide_id, congress::smallint as congress, 'senate' as chamber, state,
    case when not contains(party, '/') and party <> 'NA' then party end as party,
    greatest(start_date, congress_start(congress)) as start_date,
    case when end_date <= congress_start(congress + 1) then end_date
        when congress < congress_of(until) then congress_start(congress + 1) end as end_date,
    'senate chronology' as told_by, 1 as rank, name, {CARRIED}
from (
    select *,
        unnest(range(congress_of(start_date), congress_of(greatest(until - 1, start_date)) + 1))
            as congress
    from (
        select * replace (case when serves then null else end_date end as end_date),
            case when serves then d.dd_effective_date else end_date end as until
        from (
            select *,
                bioguide_id in (select bioguide_id from s_senators) and service_no = max(service_no)
                    over (partition by bioguide_id) as serves
            from s_service
        ) cross join (from s_documents where document_id like '%chronlist.pdf') as d
    ) where bioguide_id is not null and start_date is not null and until is not null
)
union all by name
select bioguide_id, congress::smallint as congress, 'senate' as chamber, state,
    case when not contains(party, ',') and party <> 'Unknown' then party end as party,
    greatest(start_date, congress_start(congress)) as start_date,
    case when end_date <= congress_start(congress + 1) then end_date
        when congress < coalesce(last_congress, first_congress) or end_date is not null
        then congress_start(congress + 1) end as end_date, 'senate by state' as told_by, 2 as rank,
    {CARRIED}
from (select s.*, d.* exclude (document_id, url, sha256), unnest(range(first_congress,
        coalesce(last_congress, congress_of(d.dd_effective_date)) + 1)) as congress
    from s_states as s join s_documents as d
        on d.document_id = 'states/' || s.state || '/senators.htm')
where start_date is not null;
"""  # noqa: S608
"""One row per time a source says that a person sat, with the day or the dates if it states them;
``rank`` is whose dates go first. A Senator of today serves, though the chronological list may say
otherwise: it ends the service of Dan Sullivan in 2023."""
_BIOGRAPHIES: Final = """
create or replace temp table w_known as
select bioguide_id, chamber, s.name as state_name, congress,
    name_key(last_part(t.name)) as last_key, suffix_part(t.name) as suffix,
    flatten(list(distinct name_words(regexp_replace(t.name, '^[^,]*,', '')))) as words
from w_told as t left join w_states as s on s.code = t.state where t.name is not null group by all
union
select bioguide_id, 'senate', s.name, congress_of(since), last_key, suffix, words
from s_known as k join w_states as s on s.code = k.state
    where since > date '1977-01-01' or year(since) < 1977;
create or replace temp table w_served as
select b.biography_no, s.service_no, s.chamber,
    unnest(range( congress_of(s.start_date), congress_of(greatest(coalesce(s.end_date, case
        when s.is_open then date '2005-01-03' end) - 1,
        s.start_date)) + 1)) as congress
from b_services as s join b_biographies as b using (biography_no)
    where s.start_date is not null and s.chamber <> 'continental';
create or replace temp table w_pairs as
with book as (
    select biography_no, name_key(last_name) as last_key, states, born_date, died_date, suffix,
        name_words(concat_ws(' ', first_names, other_names)) as words, see_also is null as is_whole,
        (select coalesce(list(distinct chamber), []) from w_served as s
            where s.biography_no = b.biography_no) as chambers
    from b_biographies as b
)
select b.biography_no, k.bioguide_id, max(
        4 * (len(list_filter(k.words, lambda w: len(list_filter(b.words, lambda v:
            starts_with(w, v[:3]) or starts_with(v, w[:3]))) > 0)) > 0)::int
        + 2 * (s.congress is not null)::int + (k.suffix is not distinct
            from b.suffix)::int) + count(distinct s.congress) / 100 as alike
from book as b join w_known as k on coalesce(list_contains(b.states, k.state_name),
    true) and b.is_whole
    and (b.last_key = k.last_key or length(k.last_key) > 5 and length(b.last_key) > 5
        and (starts_with(b.last_key, k.last_key) or starts_with(k.last_key, b.last_key)
            or ends_with(b.last_key, k.last_key) or ends_with(k.last_key, b.last_key))
        -- "Bono Mack, Mary", "Waldholtz, Enid Greene"
        or length(b.last_key) > 3 and (starts_with(k.last_key, b.last_key)
            or list_contains(k.words, b.last_key)) and list_has_any(k.words, b.words[:1]))
left join w_served as s on s.biography_no = b.biography_no and s.congress = k.congress
where s.congress is not null or not list_contains(b.chambers, k.chamber) and k.congress <= 109
    and congress_start(k.congress) >= coalesce(b.born_date + interval 23 year, date '1789-01-01')
    and congress_start(k.congress) <= coalesce(b.died_date, b.born_date + interval 95 year,
        date '2005-12-31')
group by all;
create or replace temp table w_matches (biography_no integer, bioguide_id varchar,
    first_too boolean);
"""
_MATCH: Final = """
insert into w_matches
with best as (
    from w_pairs where biography_no not in (select biography_no from w_matches)
        and bioguide_id not in (select bioguide_id from w_matches) and alike >= {least}
    qualify alike = max(alike) over (partition by biography_no) and alike = max(alike)
        over (partition by bioguide_id)
)
select biography_no, bioguide_id, alike >= 4 from best
qualify count(*) over (partition by biography_no) = 1 and count(*)
    over (partition by bioguide_id) = 1
"""
"""The Bioguide ID of a biography: the one person of the surname whom a source has for the State in
a Congress the biography says was served in. Those whose first names agree are taken before the
rest, and where there are two, the one in the right Congress and of the same suffix, or else in
more of the Congresses."""

_SEATS: Final = f"""
create or replace temp table w_born_in as
select package_id, granule_id, bioguide_id,
    try_strptime(regexp_extract( regexp_replace(biography, '\\s+', ' ', 'g'),
        'born\\b[^;]*?\\b((?:January|February|March|April|May|June|July|'
        || 'August|September|October|November|December) \\d{{1,2}}, \\d{{4}})', 1),
        '%B %d, %Y')::date as born_date
from h_directory_members;
create or replace temp table w_born as
select bioguide_id, arg_max(born_date, (package_id, born_date)) as born_date from w_born_in
where born_date is not null and bioguide_id is not null group by 1;
create or replace temp table w_seats as
with book as (
    select b.bioguide_id, s.chamber, s.congress::smallint as congress, v.start_date,
        case when v.end_date > b.died_date then b.died_date else v.end_date end as end_date,
        v.is_open as is_serving, p.party,
        regexp_matches(v.passage || ' ' || v.dates_as_printed,
            '(changed|switched).{{0,40}} (party|affiliation)|party affiliation') as is_party,
        b.states, b.name_as_printed, b.dd_effective_date, b.dd_as_at_date, b.dd_sourced_at
    from b_biographies as b join w_served as s using (biography_no) join b_services as v
        using (biography_no, service_no)
    asof left join (select biography_no, congress, arg_max(party, said_no) as party
        from b_parties group by all) as p
        on p.biography_no = b.biography_no and p.congress <= s.congress
    where b.bioguide_id is not null and s.chamber <> 'continental'
), sat as (
    select distinct bioguide_id, chamber, congress, state from w_told
), voted as (  -- until 2002 a roll call has no ID: of whom the State had alone by the surname
    select r.congress::smallint as congress, v.state, v.party[1] as party,
        {CARRIED.replace("dd_", "v.dd_")}, strptime(r.action_date, '%d-%b-%Y')::date as seen_date,
        name_key(regexp_replace(split_part(v.name, ',', 1), ' \\(..\\)$', '')) as last_key
    from h_roll_call_members as v join h_roll_calls as r using (filename) where v.name_id is null
), voters as (
    select congress, state, name_key(last_part(name)) as last_key,
        any_value(bioguide_id) as bioguide_id
    from w_told where chamber = 'house' and name is not null
    group by all having count(distinct bioguide_id) = 1
), stated as (
    select bioguide_id, chamber, congress from book union
    select bioguide_id, chamber, congress from w_told where told_by in ('senate chronology',
        'senate by state')
)
select t.* exclude (times, tellings) from (
    select *, count(distinct seen_date) over (partition by bioguide_id, chamber, congress) as times,
        count(*) over (partition by bioguide_id, chamber, congress) as tellings
    from w_told
) as t left join w_born as n using (bioguide_id)
where (tellings > 1 or told_by <> 'roll call' or seen_date > congress_start(t.congress) + 10)
    and (told_by not in ('hearing', 'record')
    or congress_start(t.congress) >= coalesce(n.born_date + interval 24 year, date '1789-01-01')
    and ((t.bioguide_id, t.chamber, t.congress) in (select (bioguide_id, chamber, congress)
            from stated)
        or t.bioguide_id not in (select bioguide_id from stated)
        or t.congress > 108 and t.chamber = 'house' or told_by = 'record' and times > 1))
union all by name
select bioguide_id, congress, chamber, s.code as state,
    case when party = 'Republican' and congress < 30 then 'DR' else party end as party,
    greatest(start_date, congress_start(congress)) as start_date,
    case when end_date <= congress_start(congress + 1) and not is_party then end_date
        when end_date is not null or is_serving and congress < 108
        then congress_start(congress + 1) end as end_date, 'biographical directory' as told_by,
    3 as rank, {CARRIED}
from book left join w_states as s on len(states) = 1 and s.name = states[1]
union all by name
select bioguide_id, congress, 'house' as chamber, state, party, seen_date, 'roll call' as told_by,
    9 as rank, {CARRIED}
from voted join voters using (congress, state, last_key)
union all by name
select t.bioguide_id, t.congress, 'senate' as chamber, t.state, c.party, 'senate party changes'
    as told_by, 9 as rank, d.*
from sat as t asof join (select bioguide_id, start_year, arg_max(party, row_no) as party
    from s_changed where start_year is not null and party is not null group by all) as c
    on c.bioguide_id = t.bioguide_id and c.start_year <= 1788 + 2 * t.congress
cross join (select {CARRIED} from s_documents where document_id = '{CHANGED}') as d
where chamber = 'senate'
union all by name
select distinct t.bioguide_id, t.congress, 'senate' as chamber, t.state,
    unnest(string_split(s.party, '/')) as party, 'senate chronology' as told_by, 9 as rank,
    true as is_one_of, {CARRIED.replace("dd_", "t.dd_")}
from w_told as t join s_service as s using (bioguide_id)
where t.told_by = 'senate chronology' and contains(s.party, '/')
    and t.congress between congress_of(s.start_date) and congress_of(s.end_date - 1)
"""  # noqa: S608
"""``w_told`` with the service the biographies state, less what GPO's records get wrong: a Member
who was a child at the time, or whose service is stated and is of other Congresses or the other
chamber, unless the Record names them there on several days. Nor did they sit whom the opening roll
call alone has: Luke Letlow had died, Matt Gaetz declined. A span the book ends with a change of
party goes on. The parties a Senator had in turn are told last, as ``is_one_of``: the list does not
say when, but for those of whom another page does."""


def read_tenure(document: bytes) -> pl.DataFrame:
    """The Clerk's table of the terms each Member of today has served; ``ValueError`` for none."""
    pages = (page.extract_text() for page in pypdf.PdfReader(io.BytesIO(document)).pages)
    text: str = re.sub(r"\s+", " ", " ".join(pages)).replace("Beginning of present service", "|")
    text = re.sub(r"(?<=[a-z])\d(?= )", "", text)  # the mark of a footnote: "Foster1 Bill"
    rows: list[tuple[str, int, str, str, str, list[int], datetime]] = []
    for row in _SERVICE.finditer(text):
        spans: list[tuple[str, str]] = re.findall(
            r"(\d+)(?:st|nd|rd|th)(?: to (\d+)(?:st|nd|rd|th))?", row["congresses"]
        )
        served_in: list[int] = [n for a, z in spans for n in range(int(a), int(z or a) + 1)]
        rows.append(
            (
                row["name"].rpartition("|")[2].strip(),
                int(row["terms"]),
                row["state"],
                row["party"],
                row["congresses"].strip(),
                served_in,
                datetime.strptime(row["since"], "%B %d, %Y"),  # noqa: DTZ007
            )
        )
    if not rows:
        raise ValueError(f"{TENURE} has no row that can be read")
    return pl.DataFrame(
        rows,
        {
            "name_as_printed": pl.String(),
            "term_count": pl.Int16(),
            "state": pl.String(),
            "party": pl.String(),
            "congresses_as_printed": pl.String(),
            "congresses": pl.List(pl.Int16()),
            "since_date": pl.Datetime(),
        },
        orient="row",
    ).with_columns(pl.col("since_date").dt.date())


def lay_people(con: duckdb.DuckDBPyConnection, version: int) -> None:
    """Lay ``w_told``, ``b_biographies`` and the rest; ``lay_history`` must have laid its own.

    The book is read from the clean table ``pages``, which the build has just brought up to date.
    """
    lay(con, "w_states", pl.DataFrame({"code": [*STATES], "name": [*STATES.values()]}))
    lay(
        con,
        "w_parties",
        pl.DataFrame(
            [
                (said, code, name)
                for code, (name, others) in PARTIES.items()
                for said in dict.fromkeys((code, name, *others))
            ],
            {"said": pl.String(), "code": pl.String(), "name": pl.String()},
            orient="row",
        ),
    )
    lay(con, "w_tenure", read_tenure(served(con, "house.members", TENURE, version)))
    con.execute(_TENURES)
    pages: dict[int, str] = dict(
        con.sql(
            "select page_no, page_text from lake.data.house.members.pages "  # noqa: S608
            f"where document_id = '{BOOK}' order by 1"
        ).fetchall()
    )
    book = read_biographies(pages)
    lay(con, "b_biographies", book.biographies)
    lay(con, "b_services", book.services)
    lay(con, "b_parties", book.parties)
    con.execute(_TOLD)
    con.execute(_BIOGRAPHIES)
    for least in (4, 4, 0):  # a name taken may leave another with one claim
        con.execute(_MATCH.format(least=least))
    con.execute(
        "create or replace temp table b_biographies as select b.*, m.bioguide_id, m.first_too, d.* "  # noqa: S608
        "from b_biographies as b left join w_matches as m using (biography_no) cross join "
        f"(select document_id, {CARRIED} from h_documents where document_id = '{BOOK}') as d"
    )
    con.execute(_SEATS)
