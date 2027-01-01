"""The tables of ``lake.data.senate.lobbying_disclosures``, a ``select`` each, in DuckDB's SQL.

They read ``raw_<table>``, the current version of each record as ``dd_scrape`` landed it, and the
tables made before them. The migration declares their columns. Names that the House's copy of the
same filings has too (``dd_clean.house.lobbying_disclosures``) mean the same there.
"""

from collections.abc import Mapping
from typing import Final, Literal, NamedTuple

from dd_scrape.senate.lobbying_disclosures._lake import FIRST_YEAR
from dd_scrape.senate.lobbying_disclosures._source import SHAPES, Shape
from duckdata import LINEAGE

type ById = Literal["registrants", "clients", "lobbyists"]
"""A list of the API by ``id``, whose records others hold too."""


RAW: Final = (
    "filings",
    "contributions",
    "registrants",
    "clients",
    "lobbyists",
    "constants",
    "listings",
    "unlisted",
)
"""The raw tables read, but for the documents."""


class Build(NamedTuple):
    """How a table is made."""

    key: tuple[str, ...]
    """What no two rows share."""
    select: str
    """Text is without the white space around it, null where that leaves none."""
    sparse: tuple[str, ...] = ()
    """Columns that few rows fill, and that all may lose."""


_NUMBERS: Final = frozenset({"id", "house_registrant_id"})
_FLAGS: Final = frozenset({"client_government_entity", "client_self_select", "new"})


def _json(shape: Shape) -> str:
    """What ``from_json`` is to read an object of ``shape`` as."""

    def typed(key: str, inside: Shape | None) -> str:
        if inside is None:
            dtype = "BIGINT" if key in _NUMBERS else "BOOLEAN" if key in _FLAGS else "VARCHAR"
            return f'"{dtype}"'
        return (
            _json(inside) if key in ("registrant", "client", "lobbyist") else f"[{_json(inside)}]"
        )

    return f"{{{', '.join(f'"{key}": {typed(key, inside)}' for key, inside in shape.items())}}}"


def _inside(endpoint: Literal["filings", "contributions"], key: str) -> Shape:
    """The shape of the object, or of each object of the list, ``key`` of an endpoint's records."""
    if not (shape := SHAPES[endpoint][key]):
        raise ValueError(f"{endpoint}.{key} is a plain value")
    return shape


MACROS: Final = r"""
create or replace temp macro tidy(sent) as
    nullif(regexp_replace(sent, '^[\s\pZ]+|[\s\pZ]+$', '', 'g'), '');
create or replace temp macro new_york(sent) as sent::timestamptz at time zone 'America/New_York';
-- a day no earlier and no later than it can be, else null
create or replace temp macro between_days(sent, earliest, latest) as
    case when sent::date between earliest::date and latest::date then sent::date end;
-- the registrations these filings are about began with the Act, on 1996-01-01
create or replace temp macro since_the_act(sent, as_at) as
    between_days(sent, '1996-01-01', as_at::date + interval 2 year);

-- the House's words for a period
create or replace temp macro period(sent) as case sent
    when 'first_quarter' then 'Q1' when 'second_quarter' then 'Q2' when 'third_quarter' then 'Q3'
    when 'fourth_quarter' then 'Q4' when 'mid_year' then 'H1' when 'year_end' then 'H2'
    else error('no period known: ' || sent) end;
create or replace temp macro period_months(period) as case when period[1] = 'Q' then 3 else 6 end;
create or replace temp macro starts(year, period) as
    make_date(year, 1 + period_months(period) * (period[2]::bigint - 1), 1);
create or replace temp macro ends(year, period) as
    last_day(make_date(year, period_months(period) * period[2]::bigint, 1));

-- when a filing was posted, unless it was before the Act or after it was read
create or replace temp macro posted(sent, as_at) as
    case when new_york(sent) >= timestamp '1996-01-01' and sent::timestamptz <= as_at
        then new_york(sent) end;

create or replace temp macro full_name(person) as nullif(concat_ws(' ', tidy(person.first_name),
    tidy(person.middle_name), tidy(person.last_name), tidy(person.suffix_display)), '');
"""

_CARRIED: Final = ", ".join(LINEAGE)
_LINEAGE: Final = ", ".join(f"f.{column}" for column in LINEAGE)
_ABOUT: Final = """
        f.registrant_id, f.registrant_name, f.client_id, f.client_name, f.report_year,
        f.report_period, f.is_latest"""
"""Of the filing ``f``, on each item of it, so that most questions need no join."""
_REPORT: Final = """
        filing_year::bigint as report_year,
        period(filing_period) as report_period,
        filing_period_display as report_period_name,
        starts(filing_year, period(filing_period)) as period_start,
        ends(filing_year, period(filing_period)) as period_end,
        filing_type as filing_type_code,
        filing_type_display as filing_type_name,
        filing_type[2] in ('A', '@') as is_amendment,
        dt_posted as posted_at_text,
        new_york(dt_posted) < starts(filing_year, period(filing_period))
            as is_posted_before_period,
        filing_document_url as document_url,
        filing_document_content_type as document_media_type"""
"""What a filing and a contribution report both state."""


def _versions(*same: str) -> str:
    """Which of the filings that agree in ``same`` was posted last, and the order of them all.

    An impossible day is none: such a filing goes first, or last if it is an amendment. So does the
    amendment of two posted on one day. What that leaves open goes by id, for a build to agree with
    the next, and ``is_version_order_known`` says so.
    """
    of: str = f"{', '.join(same)}, unlisted_date is null"
    versions: str = (
        f"(partition by {of} order by coalesce(posted_at, case when is_amendment "
        "then timestamp 'infinity' else timestamp '-infinity' end), is_amendment, filing_uuid)"
    )
    return f"""
        row_number() over {versions} as version_no,
        unlisted_date is null and lead(filing_uuid) over {versions} is null as is_latest,
        lead(filing_uuid) over {versions} as replaced_by_filing_uuid,
        count(*) over (partition by {of}) = 1 or (
            count(*) over (partition by {of}) = count(posted_at) over (partition by {of})
            and count(*) over (partition by {of}, posted_at, is_amendment) = 1
        ) as is_version_order_known"""


def _unlisted(endpoint: str, key: str) -> str:
    """The records ``f`` of ``endpoint`` that a later reading of the API than landed them lacked."""
    return f"""
        left join raw_unlisted as u on u.endpoint = '{endpoint}' and u.id = f.{key}::varchar
            and u.dd_sourced_at > f.dd_sourced_at"""


def _directory(name: ById, held: str, newest: str) -> str:
    """The last state read of each id of the API's list ``name``, as its list or a record gave it.

    ``held`` are the objects ``o`` that other records hold, each with the lineage of the last
    record that does, and ``newest`` is what tells their states apart.
    """
    return f"""
        select *, bool_or(is_listed) over (partition by id) as is_in_list,
            max(gone) over (partition by id) as unlisted_date
        from (
            select f.*, true as is_listed, u.dd_effective_date as gone
            from listed_{name} as f {_unlisted(name, "id")}
            union all by name
            select unnest(o), * exclude (o), false as is_listed, null::date as gone from ({held})
        )
        qualify row_number() over (
            partition by id order by {newest} desc, is_listed desc, dd_sourced_at desc
        ) = 1"""  # noqa: S608


_LAST: Final = """
        max_by(dd_sourced_at, dd_as_at_date) as dd_sourced_at,
        max(dd_as_at_date) as dd_as_at_date"""
_PLACE: Final = """
        tidy(o.city) as city,
        tidy(o.state) as state_code,
        tidy(o.state_display) as state_name,
        {more}
        tidy(o.country) as country_code,
        tidy(o.country_display) as country_name,
        tidy(o.ppb_city) as principal_city,
        tidy(o.ppb_state) as principal_state_code,
        tidy(o.ppb_state_display) as principal_state_name,
        tidy(o.ppb_country) as principal_country_code,
        tidy(o.ppb_country_display) as principal_country_name"""


def _listed(column: str, no: str, what: str) -> str:
    """A row for each object ``o`` of the list ``column`` of a filing ``f``, ``no`` its place."""
    return f"""
        select f.filing_uuid, i.{no}, f.form, {_ABOUT}, {what}, {_LINEAGE}
        from (
            select filing_uuid, unnest(items) as o, generate_subscripts(items, 1) as {no}
            from (
                select filing_uuid,
                    from_json({column}, '[{_json(_inside("filings", column))}]') as items
                from raw_filings where {column}::varchar <> '[]'
            )
        ) as i
        join filings as f using (filing_uuid)"""  # noqa: S608


ACTIVITIES: Final = f"""
        select filing_uuid, registrant_id, {_CARRIED}, unnest(items) as a,
            generate_subscripts(items, 1) as activity_no
        from (
            select filing_uuid, (registrant->>'$.id')::bigint as registrant_id, {_CARRIED},
                from_json(lobbying_activities,
                    '[{_json(_inside("filings", "lobbying_activities"))}]') as items
            from raw_filings where lobbying_activities::varchar <> '[]'
        )"""  # noqa: S608
"""``raw_activities``, which several tables are made of."""

BUILDS: Final[Mapping[str, Build]] = {
    "codes": Build(
        ("list", "code"),
        f"""
        select list, value as code, name, row_no::bigint as list_row_no, {_CARRIED}
        from raw_constants""",  # noqa: S608
    ),
    "registrants": Build(
        ("registrant_id",),
        f"""
        select id as registrant_id,
            lpad(house_registrant_id::varchar, 5, '0') as registrant_house_id,
            tidy(name) as registrant_name,
            tidy(description) as registrant_description,
            tidy(address_1) as address1,
            tidy(address_2) as address2,
            tidy(address_3) as address3,
            tidy(address_4) as address4,
            tidy(city) as city,
            tidy(state) as state_code,
            tidy(state_display) as state_name,
            tidy(zip) as zip,
            tidy(country) as country_code,
            tidy(country_display) as country_name,
            tidy(ppb_country) as principal_country_code,
            tidy(ppb_country_display) as principal_country_name,
            tidy(contact_name) as contact_name,
            tidy(contact_telephone) as contact_phone,
            new_york(dt_updated) as updated_at, is_in_list, unlisted_date,
            new_york(dt_updated)::date as dd_effective_date, dd_as_at_date, dd_sourced_at
        from ({
            _directory(
                "registrants",
                f"select from_json(sent, '{_json(SHAPES['registrants'])}') as o, {_LAST} from ("
                + " union all ".join(
                    f"select registrant::varchar as sent, {_CARRIED} from raw_{t}"
                    for t in ("filings", "contributions", "clients", "lobbyists")
                )
                + ") group by sent",
                "dt_updated::timestamptz",
            )
        })""",  # noqa: S608
        ("unlisted_date",),
    ),
    "clients": Build(
        ("client_id",),
        f"""
        select c.id as client_id,
            nullif(c.client_id::varchar, 'New') as client_senate_id,
            tidy(c.name) as client_name,
            c.registrant_id, r.registrant_house_id, r.registrant_name,
            tidy(c.general_description) as client_description,
            c.client_self_select as is_self_lobbying,
            c.client_government_entity as is_client_government_entity,
            since_the_act(c.effective_date, c.dd_as_at_date) as effective_date,
            c.effective_date as effective_date_text,
            tidy(c.state) as state_code,
            tidy(c.state_display) as state_name,
            tidy(c.country) as country_code,
            tidy(c.country_display) as country_name,
            tidy(c.ppb_state) as principal_state_code,
            tidy(c.ppb_state_display) as principal_state_name,
            tidy(c.ppb_country) as principal_country_code,
            tidy(c.ppb_country_display) as principal_country_name,
            c.is_in_list, c.unlisted_date,
            c.dd_as_at_date::date as dd_effective_date, c.dd_as_at_date, c.dd_sourced_at
        from ({
            _directory(
                "clients",
                f"""
                select from_json(sent, '{_json(_inside("filings", "client"))}') as o,
                    registrant_id, {_LAST}
                from (
                    select client::varchar as sent,
                        (registrant->>'$.id')::bigint as registrant_id, {_CARRIED}
                    from raw_filings
                )
                group by sent, registrant_id""",
                "dd_as_at_date",
            )
        }) as c
        join registrants as r using (registrant_id)""",  # noqa: S608
        ("unlisted_date",),
    ),
    "lobbyists": Build(
        ("lobbyist_id",),
        f"""
        select p.id as lobbyist_id,
            full_name(p) as lobbyist_name,
            p.registrant_id, r.registrant_house_id, r.registrant_name,
            tidy(p.prefix) as prefix_code,
            tidy(p.prefix_display) as prefix_name,
            tidy(p.first_name) as first_name,
            tidy(p.nickname) as nickname,
            tidy(p.middle_name) as middle_name,
            tidy(p.last_name) as last_name,
            tidy(p.suffix) as suffix_code,
            tidy(p.suffix_display) as suffix_name,
            p.is_in_list, p.unlisted_date,
            p.dd_as_at_date::date as dd_effective_date, p.dd_as_at_date, p.dd_sourced_at
        from ({
            _directory(
                "lobbyists",
                f"""
                select o, registrant_id, {_LAST}
                from (
                    select unnest(a.lobbyists).lobbyist as o, registrant_id, {_CARRIED}
                    from raw_activities
                    union all
                    select unnest(from_json(conviction_disclosures,
                            '[{_json(_inside("filings", "conviction_disclosures"))}]')).lobbyist,
                        (registrant->>'$.id')::bigint, {_CARRIED}
                    from raw_filings where conviction_disclosures::varchar <> '[]'
                    union all
                    select from_json(lobbyist, '{_json(_inside("contributions", "lobbyist"))}'),
                        (registrant->>'$.id')::bigint, {_CARRIED}
                    from raw_contributions where lobbyist is not null
                )
                group by o, registrant_id""",
                "dd_as_at_date",
            )
        }) as p
        join registrants as r using (registrant_id)""",  # noqa: S608
        ("unlisted_date",),
    ),
    "filings": Build(
        ("filing_uuid",),
        f"""
        select * exclude (registration), {
            _versions(
                "form",
                "registrant_id",
                "client_id",
                "if(registration, null, report_year)",
                "if(registration, null, report_period)",
            )
        }, posted_at::date as posted_date
        from (
            select *, posted(posted_at_text, dd_as_at_date) as posted_at
            from (
                select f.filing_uuid, {_REPORT},
                    f.filing_type[1] = 'R' as registration,
                    if(f.filing_type[1] = 'R', 'LD-1', 'LD-2') as form,
                    case when filing_period like '%quarter' then period(filing_period)[2]::bigint
                        end as report_quarter,
                    f.filing_type[2] in ('T', '@') as is_termination,
                    length(f.filing_type) = 3 as is_no_activity,
                    c.registrant_id, c.registrant_house_id, c.registrant_name,
                    c.client_id, c.client_senate_id, c.client_name,
                    c.is_self_lobbying, c.is_client_government_entity,
                    u.dd_effective_date as unlisted_date,
                    tidy(f.posted_by_name) as posted_by_name,
                    f.income::double as income_usd,
                    f.expenses::double as expenses_usd,
                    upper(f.expenses_method) as expenses_method_code,
                    case upper(f.expenses_method) when 'A' then 'LDA definitions'
                        when 'B' then 'Internal Revenue Code section 6033(b)(8)'
                        when 'C' then 'Internal Revenue Code section 162(e)'
                        else case when f.expenses_method is not null
                            then error('no method known: ' || f.expenses_method) end end
                        as expenses_method_name,
                    since_the_act(f.termination_date, f.dd_as_at_date) as termination_date,
                    f.termination_date as termination_date_text,
                    coalesce(from_json(f.lobbying_activities->'$[*].general_issue_code',
                        '["VARCHAR"]'), []) as issue_area_codes,
                    tidy(f.registrant_address_1) as registrant_address1,
                    tidy(f.registrant_address_2) as registrant_address2,
                    tidy(f.registrant_city) as registrant_city,
                    tidy(f.registrant_state) as registrant_state_code,
                    coalesce(s.name, tidy(f.registrant_state)) as registrant_state_name,
                    tidy(f.registrant_zip) as registrant_zip,
                    n.code as registrant_country_code,
                    tidy(f.registrant_country) as registrant_country_name,
                    p.code as registrant_principal_country_code,
                    tidy(f.registrant_ppb_country) as registrant_principal_country_name,
                    f.registrant_different_address as is_registrant_address_changed,
                    {_LINEAGE}
                from raw_filings as f
                join clients as c on c.client_id = (f.client->>'$.id')::bigint
                left join codes as s on s.list = 'general/states' and s.code = f.registrant_state
                left join codes as n
                    on n.list = 'general/countries' and n.name = f.registrant_country
                left join codes as p
                    on p.list = 'general/countries' and p.name = f.registrant_ppb_country
                {_unlisted("filings", "filing_uuid")}
            )
        )""",  # noqa: S608
        ("unlisted_date",),
    ),
    "activities": Build(
        ("filing_uuid", "activity_no"),
        f"""
        select f.filing_uuid, i.activity_no, f.form, {_ABOUT},
            a.general_issue_code as issue_area_code,
            a.general_issue_code_display as issue_area_name,
            tidy(a.description) as specific_issues,
            list_contains(list_transform(a.government_entities, lambda e: e.id), 2)
                as is_house_contacted,
            list_contains(list_transform(a.government_entities, lambda e: e.id), 1)
                as is_senate_contacted,
            len(a.government_entities)::bigint as government_entities,
            coalesce(f.posted_at >= '2021-02-14', false) as has_entities_by_issue,
            len(a.lobbyists)::bigint as lobbyists,
            tidy(a.foreign_entity_issues) as foreign_entity_interest,
            a.foreign_entity_issues is not null as is_foreign_interest_asked, {_LINEAGE}
        from raw_activities as i join filings as f using (filing_uuid)""",  # noqa: S608
    ),
    "activity_lobbyists": Build(
        ("filing_uuid", "activity_no", "lobbyist_no"),
        f"""
        select f.filing_uuid, i.activity_no, i.lobbyist_no, f.form, {_ABOUT}, i.issue_area_code,
            p.lobbyist_id, p.lobbyist_name,
            tidy(o.covered_position) as covered_position,
            o.new as is_new, {_LINEAGE}
        from (
            select filing_uuid, activity_no, a.general_issue_code as issue_area_code,
                unnest(a.lobbyists) as o, generate_subscripts(a.lobbyists, 1) as lobbyist_no
            from raw_activities
        ) as i
        join filings as f using (filing_uuid)
        join lobbyists as p on p.lobbyist_id = o.lobbyist.id""",  # noqa: S608
    ),
    "activity_government_entities": Build(
        ("filing_uuid", "activity_no", "entity_no"),
        f"""
        select f.filing_uuid, i.activity_no, i.entity_no, f.form, {_ABOUT}, i.issue_area_code,
            o.id::varchar as entity_code,
            tidy(o.name) as entity_name,
            coalesce(f.posted_at >= '2021-02-14', false) as has_entities_by_issue, {_LINEAGE}
        from (
            select filing_uuid, activity_no, a.general_issue_code as issue_area_code,
                unnest(a.government_entities) as o,
                generate_subscripts(a.government_entities, 1) as entity_no
            from raw_activities
        ) as i
        join filings as f using (filing_uuid)""",  # noqa: S608
    ),
    "foreign_entities": Build(
        ("filing_uuid", "entity_no"),
        _listed(
            "foreign_entities",
            "entity_no",
            f"""
            tidy(o.name) as entity_name,
            o.contribution::double as contribution_usd,
            o.ownership_percentage::double as ownership_percent,
            tidy(o.address) as address, {_PLACE.format(more="")}""",
        ),
    ),
    "affiliated_organizations": Build(
        ("filing_uuid", "organization_no"),
        _listed(
            "affiliated_organizations",
            "organization_no",
            f"""
            tidy(o.name) as organization_name,
            tidy(o.url) as organization_url,
            tidy(o.address_1) as address1,
            tidy(o.address_2) as address2,
            tidy(o.address_3) as address3,
            tidy(o.address_4) as address4, {_PLACE.format(more="tidy(o.zip) as zip,")}""",
        ),
    ),
    "convictions": Build(
        ("filing_uuid", "conviction_no"),
        f"""
        select c.* exclude (id), p.lobbyist_name
        from ({
            _listed(
                "conviction_disclosures",
                "conviction_no",
                '''
                o.lobbyist.id as id, o.lobbyist.id as lobbyist_id,
                between_days(o.date, '1950-01-01', f.dd_as_at_date) as conviction_date,
                o.date as conviction_date_text,
                tidy(o.description) as conviction_description''',
            )
        }) as c
        join lobbyists as p using (lobbyist_id)""",  # noqa: S608
    ),
    "contribution_reports": Build(
        ("filing_uuid",),
        f"""
        select *, {
            _versions(
                "filer_type_code", "registrant_id", "lobbyist_id", "report_year", "report_period"
            )
        }, posted_at::date as posted_date
        from (
            select *, posted(posted_at_text, dd_as_at_date) as posted_at
            from (
                select f.filing_uuid, {_REPORT},
                    f.filer_type as filer_type_code,
                    f.filer_type_display as filer_type_name,
                    r.registrant_id, r.registrant_house_id, r.registrant_name,
                    p.lobbyist_id, p.lobbyist_name,
                    u.dd_effective_date as unlisted_date,
                    f.no_contributions as is_no_contributions,
                    json_array_length(f.contribution_items)::bigint as contributions,
                    from_json(f.pacs, '["VARCHAR"]') as pac_names,
                    tidy(f.contact_name) as contact_name,
                    tidy(f.comments) as comments,
                    tidy(f.address_1) as address1,
                    tidy(f.address_2) as address2,
                    tidy(f.city) as city,
                    tidy(f.state) as state_code,
                    tidy(f.state_display) as state_name,
                    tidy(f.zip) as zip,
                    tidy(f.country) as country_code,
                    tidy(f.country_display) as country_name, {_LINEAGE}
                from raw_contributions as f
                join registrants as r on r.registrant_id = (f.registrant->>'$.id')::bigint
                left join lobbyists as p on p.lobbyist_id = (f.lobbyist->>'$.id')::bigint
                {_unlisted("contributions", "filing_uuid")}
            )
        )""",  # noqa: S608
        ("unlisted_date",),
    ),
    "contributions": Build(
        ("filing_uuid", "contribution_no"),
        f"""
        select f.filing_uuid, i.contribution_no, f.registrant_id, f.registrant_name,
            f.filer_type_code, f.lobbyist_id, f.lobbyist_name, f.report_year, f.report_period,
            f.is_latest,
            o.contribution_type as contribution_type_code,
            o.contribution_type_display as contribution_type_name,
            tidy(o.contributor_name) as contributor_name,
            tidy(o.payee_name) as payee_name,
            tidy(o.honoree_name) as honoree_name,
            o.amount::double as amount_usd,
            between_days(o.date, '1996-01-01', f.dd_as_at_date) as contribution_date,
            o.date as contribution_date_text, {_LINEAGE}
        from (
            select filing_uuid, unnest(items) as o, generate_subscripts(items, 1) as contribution_no
            from (
                select filing_uuid, from_json(contribution_items,
                    '[{_json(_inside("contributions", "contribution_items"))}]') as items
                from raw_contributions where contribution_items::varchar <> '[]'
            )
        ) as i
        join contribution_reports as f using (filing_uuid)""",  # noqa: S608
    ),
    "coverage": Build(
        ("part",),
        # a part's listings land in the order of their days: the last stands for all before it
        f"""
        with run as (
            select {", ".join(f"max({c}) as {c}" for c in LINEAGE)}
            from ({
            " union all ".join(f"select {_CARRIED} from raw_{t}" for t in RAW if t != "unlisted")
        })
        ),
        reports as (select unnest({[*FIRST_YEAR.items()]}) as first),
        parts as (
            select unnest(['registrants', 'clients', 'lobbyists']) as endpoint, null as report_year,
                endpoint as part
            union all
            select endpoint, null, endpoint || '_named'
            from (select unnest(['registrants', 'clients', 'lobbyists']) as endpoint)
            union all
            select first[1], y, first[1] || '_' || y
            from reports, run, range(first[2]::bigint, year(run.dd_sourced_at) + 1) as years(y)
        ),
        here as (
            select 'filings' as endpoint, report_year, count(*) as records from filings
            where unlisted_date is null group by all
            union all
            select 'contributions', report_year, count(*) from contribution_reports
            where unlisted_date is null group by all
            {
            "".join(
                f" union all select '{t}', null, count(*) from {t} "
                "where is_in_list and unlisted_date is null"
                for t in ("registrants", "clients", "lobbyists")
            )
        }
        ),
        read as (
            select part, max(posted_to) as posted_through_date,
                max_by(count, dd_sourced_at) filter (kind = 'total') as records_stated,
                max_by(count - records, dd_sourced_at) filter (kind = 'total') as records_missing,
                count(*) filter (kind = 'listing') as listings,
                sum(requests)::bigint as requests, sum(restarts)::bigint as restarts,
                {", ".join(f"max({c}) as {c}" for c in LINEAGE)}
            from raw_listings group by part
        )
        select p.part, p.endpoint, p.report_year::bigint as report_year,
            coalesce(r.records_missing = 0, false) as is_complete,
            r.posted_through_date, r.records_stated, r.records_missing,
            coalesce(h.records, 0) as records_here,
            coalesce(r.listings, 0) as listings,
            coalesce(r.requests, 0) as requests,
            coalesce(r.restarts, 0) as restarts,
            {", ".join(f"coalesce(r.{c}, run.{c}) as {c}" for c in LINEAGE)}
        from parts as p cross join run
        left join read as r using (part)
        left join here as h
            on h.endpoint = p.endpoint and h.report_year is not distinct from p.report_year""",  # noqa: S608
    ),
}
"""In the order they are made, as many read those before them."""
