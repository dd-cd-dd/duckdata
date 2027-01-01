"""The tables of ``lake.data.house.lobbying_disclosures``, a ``select`` each, in DuckDB's SQL.

They read ``raw_registrations``, ``raw_reports`` and ``raw_contribution_reports``, a filing a row as
``dd_scrape`` parsed it, and the tables made before them. The migration declares their columns.
Names that the Senate's copy of the same filings has too (``dd_clean.senate.lobbying_disclosures``)
mean the same there, and a code's words are LDA.gov's.
"""

from collections.abc import Iterable, Mapping
from typing import Final, Literal, NamedTuple

from dd_clean.house.lobbying_disclosures._codes import (
    CONTRIBUTION_TYPES,
    FILING_TYPES,
    GOVERNMENT_ENTITIES,
    HOUSE_ENTITIES,
)
from duckdata import LINEAGE

ISSUE_AREAS: Final[Mapping[str, str]] = {
    "ACC": "Accounting",
    "ADV": "Advertising",
    "AER": "Aerospace",
    "AGR": "Agriculture",
    "ALC": "Alcohol and Drug Abuse",
    "ANI": "Animals",
    "APP": "Apparel/Clothing Industry/Textiles",
    "ART": "Arts/Entertainment",
    "AUT": "Automotive Industry",
    "AVI": "Aviation/Airlines/Airports",
    "BAN": "Banking",
    "BEV": "Beverage Industry",
    "BNK": "Bankruptcy",
    "BUD": "Budget/Appropriations",
    "CAW": "Clean Air and Water (quality)",
    "CDT": "Commodities (big ticket)",
    "CHM": "Chemicals/Chemical Industry",
    "CIV": "Civil Rights/Civil Liberties",
    "COM": "Communications/Broadcasting/Radio/TV",
    "CON": "Constitution",
    "CPI": "Computer Industry",
    "CPT": "Copyright/Patent/Trademark",
    "CSP": "Consumer Issues/Safety/Products",
    "DEF": "Defense",
    "DIS": "Disaster Planning/Emergencies",
    "DOC": "District of Columbia",
    "ECN": "Economics/Economic Development",
    "EDU": "Education",
    "ENG": "Energy/Nuclear",
    "ENV": "Environment/Superfund",
    "FAM": "Family issues/Abortion/Adoption",
    "FIN": "Financial Institutions/Investments/Securities",
    "FIR": "Firearms/Guns/Ammunition",
    "FOO": "Food Industry (safety, labeling, etc.)",
    "FOR": "Foreign Relations",
    "FUE": "Fuel/Gas/Oil",
    "GAM": "Gaming/Gambling/Casino",
    "GOV": "Government Issues",
    "HCR": "Health Issues",
    "HOM": "Homeland Security",
    "HOU": "Housing",
    "IMM": "Immigration",
    "IND": "Indian/Native American Affairs",
    "INS": "Insurance",
    "INT": "Intelligence",
    "LAW": "Law Enforcement/Crime/Criminal Justice",
    "LBR": "Labor Issues/Antitrust/Workplace",
    "MAN": "Manufacturing",
    "MAR": "Marine/Maritime/Boating/Fisheries",
    "MED": "Medical/Disease Research/Clinical Labs",
    "MIA": "Media (information/publishing)",
    "MMM": "Medicare/Medicaid",
    "MON": "Minting/Money/Gold Standard",
    "NAT": "Natural Resources",
    "PHA": "Pharmacy",
    "POS": "Postal",
    "REL": "Religion",
    "RES": "Real Estate/Land Use/Conservation",
    "RET": "Retirement",
    "ROD": "Roads/Highway",
    "RRR": "Railroads",
    "SCI": "Science/Technology",
    "SMB": "Small Business",
    "SPO": "Sports/Athletics",
    "TAR": "Tariff (miscellaneous tariff bills)",
    "TAX": "Taxation/Internal Revenue Code",
    "TEC": "Telecommunications",
    "TOB": "Tobacco",
    "TOR": "Torts",
    "TOU": "Travel/Tourism",
    "TRA": "Transportation",
    "TRD": "Trade (domestic/foreign)",
    "TRU": "Trucking/Shipping",
    "UNM": "Unemployment",
    "URB": "Urban Development/Municipalities",
    "UTI": "Utilities",
    "VET": "Veterans",
    "WAS": "Waste (hazardous/solid/interstate/nuclear)",
    "WEL": "Welfare",
}
"""What a filer chooses an issue's area from, as
https://lda.gov/api/v1/constants/filing/lobbyingactivityissues/ names them."""


def _map(names: Mapping[str, str]) -> str:
    """A ``MAP`` of DuckDB."""
    return f"map {{{', '.join(f"'{key}': '{value}'" for key, value in names.items())}}}"


class Build(NamedTuple):
    """How a table is made."""

    key: tuple[str, ...]
    """What no two rows share."""
    select: str
    """Text is without the white space around it, null where that leaves none."""
    sparse: tuple[str, ...] = ()
    """Columns that few filings fill, mostly by an oversight of the House: all may lose them."""


_GIFT_CODES: Final = _map(
    {name.replace("Committee", "Comm"): code for code, name in CONTRIBUTION_TYPES.items()}
)
"""By the House's word for a kind of gift: LDA.gov's name, but for Presidential Inaugural Comm."""
_ENTITY_CODES: Final = _map(
    {**{name: code for code, name in GOVERNMENT_ENTITIES.items()}, **HOUSE_ENTITIES}
)
MACROS: Final = rf"""
create or replace temp macro tidy(sent) as
    nullif(regexp_replace(sent, '^[\s\pZ\p{{Cf}}]+|[\s\pZ\p{{Cf}}]+$', '', 'g'), '');

-- LD/2013_4thQuarter_XML.zip, 300622704.xml: 2013_4thQuarter/300622704
create or replace temp macro filing_id(filename, member_name) as
    filename[4:-9] || '/' || member_name[:-5];

-- a date typed month first, whatever is between its numbers, or as 2020-02-10; null if no day
create or replace temp macro numbers(sent) as regexp_extract(
    tidy(sent), '^(\d{{1,2}})[-/. ]+(\d{{1,2}})[-/. ]+(\d{{4}}|\d{{2}})$', ['m', 'd', 'y']
);
create or replace temp macro day(sent) as try_cast(
    case when regexp_full_match(tidy(sent), '\d{{4}}-\d\d-\d\d') then tidy(sent) else concat(
        case when length(numbers(sent).y) = 2
            then case when numbers(sent).y > '50' then '19' else '20' end end,
        numbers(sent).y, '-', lpad(numbers(sent).m, 2, '0'), '-', lpad(numbers(sent).d, 2, '0')
    ) end as date
);

-- money: null where a person typed no number; number: refused there, as a program filled it in
create or replace temp macro money(sent) as
    try_cast(nullif(regexp_replace(sent, '[$,\s\pZ]', '', 'g'), '') as double);
create or replace temp macro number(sent) as case when tidy(sent) is not null
    then coalesce(money(sent), error('no number: ' || sent)) end;
create or replace temp macro ticked(sent) as case
    when lower(tidy(sent)) in ('y', 'yes', 'true', 'on') then true
    when lower(tidy(sent)) in ('n', 'no', 'false', 'off') then false
    when tidy(sent) is not null then error('neither yes nor no: ' || sent) end;
create or replace temp macro full_name(first, middle, last, suffix) as
    nullif(concat_ws(' ', tidy(first), tidy(middle), tidy(last), tidy(suffix)), '');

create or replace temp macro issue_areas() as
    {_map(ISSUE_AREAS)};
-- a code that is new since is its own name, until ISSUE_AREAS has it
create or replace temp macro area_name(code) as coalesce(issue_areas()[tidy(code)], tidy(code));
create or replace temp macro texts(sent) as
    list_filter(list_transform(sent, lambda s: tidy(s)), lambda s: s is not null);
create or replace temp macro area_names(codes) as
    list_transform(texts(codes), lambda c: area_name(c));

create or replace temp macro filing_types() as
    {_map(FILING_TYPES)};
create or replace temp macro filing_type_name(code) as
    coalesce(filing_types()[code], error('no filing type known: ' || code));
create or replace temp macro contribution_type_code(sent) as
    {_GIFT_CODES}[sent];
create or replace temp macro contribution_type_name(sent) as
    coalesce({_map(CONTRIBUTION_TYPES)}[contribution_type_code(sent)], sent);

-- a body of government by any spelling of its name that differs in signs, or in & for and, alone
create or replace temp macro entity_key(name) as
    regexp_replace(replace(lower(name), ' and ', ' & '), '[^a-z0-9]', '', 'g');
create or replace temp table lda_entities as
select entity_key(named.key) as key, named.value as code, {_map(GOVERNMENT_ENTITIES)}[code] as name
from (select unnest(map_entries({_ENTITY_CODES})) as named);

-- the names of a few filings have a comma of their own: Energy, Dept of
create or replace temp macro bodies(sent) as
    string_split(replace(coalesce(sent, ''), ', Dept of', ' - Dept of'), ',');

-- of a report's type: Q1 is the first quarter, 1A 1T 1@ the same, MM and YY the two half-years
create or replace temp macro period(code) as case
    when regexp_full_match(code, 'Q[1-4]|[1-4][AT@]') then 'Q' || regexp_extract(code, '\d')
    when regexp_full_match(code, 'M[MAT@]') then 'H1'
    when regexp_full_match(code, 'Y[YAT@]') then 'H2'
    else error('no report type known: ' || code) end;
create or replace temp macro period_months(period) as case when period[1] = 'Q' then 3 else 6 end;
create or replace temp macro starts(year, period) as
    make_date(year, 1 + period_months(period) * (period[2]::bigint - 1), 1);
create or replace temp macro ends(year, period) as
    last_day(make_date(year, period_months(period) * period[2]::bigint, 1));
"""  # noqa: S608

_CARRIED: Final = ", ".join(LINEAGE)
_FILING: Final = r"""
        filing_id(filename, member_name) as filing_id,
        regexp_extract(member_name, '^(\d+)\.xml$', 1)::bigint as house_document_id,
        filename as source_file"""
"""The House gave a few numbers to two filings, and has a few filings in two ZIPs."""
_SIGNED: Final = """
        day(split_part(tidy(signed_date), ' ', 1)) as filing_date,
        try_strptime(tidy(signed_date), '%m/%d/%Y %I:%M:%S %p') as signed_at"""
_VERSION: Final = """
        row_number() over versions as version_no,
        lead(filing_id) over versions is null as is_latest,
        lead(filing_id) over versions as replaced_by_filing_id"""
_FILED: Final = "house_document_id, dd_as_at_date, source_file"
"""The order filings were made in, also where a file states the day alone: the House counts up."""
_CLIENT: Final = """
        house_id, case when house_id is null or length(house_id) < 9 then lower(client_name) end"""
"""Who lobbies for whom: the House's number, with the client's name where that has no client."""
_REGISTRANT: Final = r"""
        tidy(house_id) as house_id,
        tidy(senate_id) as senate_id,
        nullif(regexp_extract(tidy(house_id), '^(\d{5})(\d{4})?$', 1), '') as registrant_house_id,
        nullif(regexp_extract(tidy(senate_id), '^\d+'), '')::bigint as registrant_id,
        nullif(regexp_extract(tidy(senate_id), '^\d+[-\s]+(\d+)', 1), '') as client_senate_id,
        coalesce(tidy(organization_name), full_name(first_name, null, last_name, null))
            as registrant_name,
        tidy(organization_name) as registrant_organization_name,
        tidy(prefix) as registrant_prefix,
        tidy(first_name) as registrant_first_name,
        tidy(last_name) as registrant_last_name,
        tidy(address1) as registrant_address1,
        tidy(address2) as registrant_address2,
        tidy(city) as registrant_city,
        tidy(state) as registrant_state_code,
        tidy(zip) as registrant_zip,
        tidy(zipext) as registrant_zip_ext,
        tidy(country) as registrant_country,
        tidy(principal_city) as registrant_principal_city,
        tidy(principal_state) as registrant_principal_state_code,
        tidy(principal_zip) as registrant_principal_zip,
        tidy(principal_zipext) as registrant_principal_zip_ext,
        tidy(principal_country) as registrant_principal_country,
        tidy(contact_prefix) as contact_prefix,
        tidy(contact_name) as contact_name,
        tidy(contact_phone) as contact_phone,
        tidy(contact_intl_phone) as contact_intl_phone,
        tidy(contact_email) as contact_email,
        tidy(printed_name) as signer_name,
        tidy(signer_email) as signer_email,
        ticked(self_select) as is_self_lobbying,
        tidy(client_name) as client_name"""
_FORM_ENDS: Final = f"""
        ticked(conviction_disclosure_indicator) as has_convictions,
        ticked(imported) as is_imported,
        try_cast(tidy(pages) as bigint) as pages,
        xml_error, error_elements as misnamed_elements, {_CARRIED}"""


_CONTACT: Final = (
    "contact_prefix",
    "contact_name",
    "contact_phone",
    "contact_intl_phone",
    "contact_email",
    "signer_email",
)
"""Of LD-1 and LD-2, what the House leaves out where it was given: a thousand files have it."""
_FILER: Final = (
    "address1",
    "address2",
    "city",
    "zip",
    "country",
    "contact_prefix",
    "contact_phone",
    "contact_email",
)
"""The same of LD-203, whose ``contact_name`` is there."""


def _absent(names: Iterable[str], **renamed: str) -> str:
    """``absent_fields``: the columns ``names``, and ``renamed`` by raw name, of no element.

    Between them they are those that ``dd_scrape`` marks as not in every file: it refuses a file
    that lacks another.
    """
    fields: Mapping[str, str] = {name: name for name in names} | renamed
    cases: str = ", ".join(f"if({raw} is null, '{field}', null)" for raw, field in fields.items())
    return f"list_filter([{cases}], lambda c: c is not null) as absent_fields"


_ABOUT: Final = """
        f.house_id, f.registrant_name, f.client_name, f.report_year, f.report_period,
        f.is_latest"""
"""Of the filing ``f``, on each item of it, so that most questions need no join."""
_LINEAGE: Final = ", ".join(f"f.{column}" for column in LINEAGE)
_LOBBYIST: Final = """
        full_name(o.lobbyist_first_name, null, o.lobbyist_last_name, o.lobbyist_suffix)
            as lobbyist_name,
        tidy(o.lobbyist_first_name) as lobbyist_first_name,
        tidy(o.lobbyist_last_name) as lobbyist_last_name,
        tidy(o.lobbyist_suffix) as lobbyist_suffix,
        tidy(o.covered_position) as covered_position,
        ticked(o.lobbyist_new) as is_new"""
_LOBBYIST_REMOVED: Final = """
        full_name(o.first_name, null, o.last_name, o.suffix) as lobbyist_name,
        tidy(o.first_name) as lobbyist_first_name,
        tidy(o.last_name) as lobbyist_last_name,
        tidy(o.suffix) as lobbyist_suffix"""
_ORGANIZATION: Final = """
        tidy(o.affiliated_org_name) as organization_name,
        tidy(o.affiliated_org_address) as address1,
        tidy(o.affiliated_org_city) as city,
        tidy(o.affiliated_org_state) as state_code,
        tidy(o.affiliated_org_zip) as zip,
        tidy(o.affiliated_org_country) as country,
        tidy(o.affiliated_prin_org_city) as principal_city,
        tidy(o.affiliated_prin_org_state) as principal_state_code,
        tidy(o.affiliated_prin_org_country) as principal_country"""
_ENTITY: Final = """
        tidy(o.name) as entity_name,
        tidy(o.address) as address,
        tidy(o.city) as city,
        tidy(o.state) as state_code,
        tidy(o.country) as country,
        tidy(o.prin_city) as principal_city,
        tidy(o.prin_state) as principal_state_code,
        tidy(o.prin_country) as principal_country,
        number(o.contribution) as contribution_usd,
        number(o.ownership_percentage) as ownership_percent"""
_CONVICTION: Final = """
        tidy(o.lobbyist_name) as lobbyist_name,
        day(o.conviction_date) as conviction_date,
        tidy(o.conviction_date) as conviction_date_text,
        tidy(o.conviction_description) as conviction_description"""


def _filing_type(report_type: str) -> str:
    """LDA.gov's code and name of a filing's type, of an expression for that code."""
    return f"""{report_type} as filing_type_code,
                filing_type_name({report_type}) as filing_type_name"""


def _listed(no: str, *lists: tuple[Literal["registrations", "reports"], str, str, str]) -> str:
    """A row for each item ``o`` of some lists, ``no`` its place in its list.

    A list is a form, the column it is, what it does to the client's registration and what to
    select of an item. ``f`` is the filing.
    """
    return " union all by name ".join(
        f"""
        select f.filing_id, '{change}' as change, i.{no},
            {
            f"'LD-2' as form, {_ABOUT}"
            if form == "reports"
            else f"'LD-1' as form, {_ABOUT.replace('f.report_period', 'null as report_period')}"
        }, {what}, {_LINEAGE}
        from (
            select {_FILING}, unnest({column}) as o, generate_subscripts({column}, 1) as {no}
            from raw_{form}
        ) as i
        join {form} as f using (filing_id)"""  # noqa: S608
        for form, column, change, what in lists
    )


_ACTIVITIES: Final = f"""
        select {_FILING}, unnest(alis) as a, generate_subscripts(alis, 1) as activity_no
        from raw_reports"""  # noqa: S608

BUILDS: Final[Mapping[str, Build]] = {
    "registrations": Build(
        ("filing_id",),
        f"""
        select *, {_VERSION}
        from (
            select {_FILING}, {_REGISTRANT},
                report_year::bigint as report_year,
                {_filing_type("tidy(report_type)")},
                tidy(report_type) = 'RA' as is_amendment,
                tidy(reg_type) as registration_type_code,
                case tidy(reg_type) when '1' then 'New registrant'
                    when '2' then 'New client for existing registrant' when '3' then 'Amendment'
                    else tidy(reg_type) end
                    as registration_type_name,
                {_SIGNED},
                day(effective_date) as effective_date,
                tidy(effective_date) as effective_date_text,
                tidy(registrant_general_description) as registrant_description,
                tidy(client_general_description) as client_description,
                tidy(client_address) as client_address,
                tidy(client_city) as client_city,
                tidy(client_state) as client_state_code,
                tidy(client_zip) as client_zip,
                tidy(client_zip_ext) as client_zip_ext,
                tidy(client_country) as client_country,
                tidy(prin_client_city) as client_principal_city,
                tidy(prin_client_state) as client_principal_state_code,
                tidy(prin_client_zip) as client_principal_zip,
                tidy(prin_client_zip_ext) as client_principal_zip_ext,
                tidy(prin_client_country) as client_principal_country,
                texts(alis) as issue_area_codes,
                area_names(alis) as issue_area_names,
                tidy(specific_issues) as specific_issues,
                tidy(affiliated_url) as affiliated_url,
                {_absent(_CONTACT, conviction_disclosure_indicator="has_convictions")}, {_FORM_ENDS}
            from raw_registrations
        )
        window versions as (partition by {_CLIENT} order by {_FILED})""",  # noqa: S608
        ("xml_error", *_CONTACT),
    ),
    "reports": Build(
        ("filing_id",),
        f"""
        select *, {_VERSION},
            case when report_period[1] = 'Q' then report_period[2]::bigint end as report_quarter,
            starts(report_year, report_period) as period_start,
            ends(report_year, report_period) as period_end
        from (
            select {_FILING}, {_REGISTRANT},
                report_year::bigint as report_year,
                period(tidy(report_type)) as report_period,
                {
            _filing_type("tidy(report_type) || if(coalesce(ticked(no_lobbying), false), 'Y', '')")
        },
                tidy(report_type) as filing_type_as_published,
                tidy(report_type)[2] in ('A', '@') as is_amendment,
                tidy(report_type)[2] in ('T', '@') as is_termination,
                {_SIGNED},
                day(termination_date) as termination_date,
                tidy(termination_date) as termination_date_text,
                coalesce(ticked(no_lobbying), false) as is_no_activity,
                number(income) as income_usd,
                number(expenses) as expenses_usd,
                tidy(expenses_method) as expenses_method_code,
                case tidy(expenses_method) when 'A' then 'LDA definitions'
                    when 'B' then 'Internal Revenue Code section 6033(b)(8)'
                    when 'C' then 'Internal Revenue Code section 162(e)'
                    when 'N/A' then null when '0' then null
                    else tidy(expenses_method) end
                    as expenses_method_name,
                ticked(client_govt_entity) as is_client_government_entity,
                ticked(registrant_different_address) as is_registrant_address_changed,
                tidy(updates_client_address) as new_client_address,
                tidy(updates_client_city) as new_client_city,
                tidy(updates_client_state) as new_client_state_code,
                tidy(updates_client_zip) as new_client_zip,
                tidy(updates_client_zipext) as new_client_zip_ext,
                tidy(updates_client_country) as new_client_country,
                tidy(updates_prin_client_city) as new_client_principal_city,
                tidy(updates_prin_client_state) as new_client_principal_state_code,
                tidy(updates_prin_client_zip) as new_client_principal_zip,
                tidy(updates_prin_client_zipext) as new_client_principal_zip_ext,
                tidy(updates_prin_client_country) as new_client_principal_country,
                tidy(updates_general_description) as new_client_description,
                tidy(updates_affiliated_url) as new_affiliated_url,
                texts(updates_inactive_alis) as removed_issue_area_codes,
                area_names(updates_inactive_alis) as removed_issue_area_names,
                {
            _absent(
                _CONTACT,
                conviction_disclosure_indicator="has_convictions",
                principal_country="registrant_principal_country",
                client_govt_entity="is_client_government_entity",
                updates_affiliated_url="new_affiliated_url",
                imported="is_imported",
            )
        }, {_FORM_ENDS}
            from raw_reports
        )
        window versions as (partition by {_CLIENT}, report_year, report_period order by {_FILED})
        """,  # noqa: S608
        ("xml_error", *_CONTACT),
    ),
    "activity_lobbyists": Build(
        ("filing_id", "activity_no", "lobbyist_no"),
        f"""
        select * from (
            select f.filing_id, i.activity_no, i.lobbyist_no, {_ABOUT}, i.issue_area_code,
                {_LOBBYIST}, {_LINEAGE}
            from (
                select filing_id, activity_no, tidy(a.issue_area_code) as issue_area_code,
                    unnest(a.lobbyists) as o, generate_subscripts(a.lobbyists, 1) as lobbyist_no
                from ({_ACTIVITIES})
            ) as i
            join reports as f using (filing_id)
            where concat(o.lobbyist_first_name, o.lobbyist_last_name, o.lobbyist_suffix,
                o.covered_position) <> ''
        )
        where coalesce(lobbyist_name, covered_position) is not null""",  # noqa: S608
    ),
    "activity_government_entities": Build(
        ("filing_id", "activity_no", "entity_no"),
        # one text with a comma between; in some files of old, two boxes and a text of the filer's
        f"""
        select f.filing_id, i.activity_no, i.entity_no, {_ABOUT}, i.issue_area_code,
            e.code as entity_code, coalesce(e.name, i.entity.name) as entity_name,
            i.entity.name as entity_name_as_published, i.entity.typed as is_free_text, {_LINEAGE}
        from (
            select filing_id, activity_no, issue_area_code, unnest(named) as entity,
                generate_subscripts(named, 1) as entity_no
            from (
                select filing_id, activity_no, tidy(a.issue_area_code) as issue_area_code,
                    list_filter(list_concat(
                        list_transform(
                            bodies(a.federal_agencies),
                            lambda n: struct_pack(
                                name := tidy(regexp_replace(n, '[\\s\\pZ]+', ' ', 'g')),
                                typed := false
                            )
                        ),
                        [
                            struct_pack(name := case when ticked(a.federal_agencies_senate)
                                then 'U.S. SENATE' end, typed := false),
                            struct_pack(name := case when ticked(a.federal_agencies_house)
                                then 'U.S. HOUSE OF REPRESENTATIVES' end, typed := false),
                            struct_pack(name := tidy(a.federal_agencies_other), typed := true)
                        ]
                    ), lambda n: n.name is not null) as named
                from ({_ACTIVITIES})
            )
        ) as i
        join reports as f using (filing_id)
        left join lda_entities as e on e.key = entity_key(i.entity.name)""",  # noqa: S608
    ),
    "activities": Build(
        ("filing_id", "activity_no"),
        f"""
        select * from (
            select f.filing_id, i.activity_no, {_ABOUT},
                tidy(a.issue_area_code) as issue_area_code,
                area_name(a.issue_area_code) as issue_area_name,
                nullif(array_to_string(texts(a.specific_issues), chr(10) || chr(10)), '')
                    as specific_issues,
                if(len(texts(a.specific_issues)) > 1, texts(a.specific_issues), [])
                    as specific_issues_texts,
                tidy(a.foreign_entity_issues) as foreign_entity_interest,
                coalesce(e.is_house_contacted, false) as is_house_contacted,
                coalesce(e.is_senate_contacted, false) as is_senate_contacted,
                coalesce(e.entities, 0) as government_entities,
                coalesce(l.lobbyists, 0) as lobbyists, {_LINEAGE}
            from ({_ACTIVITIES}) as i
            join reports as f using (filing_id)
            left join (
                select filing_id, activity_no, count(*) as entities,
                    coalesce(bool_or(entity_code = '2'), false) as is_house_contacted,
                    coalesce(bool_or(entity_code = '1'), false) as is_senate_contacted
                from activity_government_entities group by all
            ) as e using (filing_id, activity_no)
            left join (
                select filing_id, activity_no, count(lobbyist_name) as lobbyists
                from activity_lobbyists group by all
            ) as l using (filing_id, activity_no)
        )
        where coalesce(issue_area_code, specific_issues, foreign_entity_interest) is not null
            or government_entities > 0
            or (filing_id, activity_no) in (select (filing_id, activity_no) from activity_lobbyists)
        """,  # noqa: S608
    ),
    "registration_lobbyists": Build(
        ("filing_id", "lobbyist_no"),
        f"""
        select * from ({
            _listed(
                "lobbyist_no",
                ("registrations", "lobbyists", "registered", _LOBBYIST),
                ("reports", "updates_inactive_lobbyists", "removed", _LOBBYIST_REMOVED),
            )
        })
        where coalesce(lobbyist_name, covered_position) is not null""",  # noqa: S608
    ),
    "affiliated_organizations": Build(
        ("filing_id", "change", "organization_no"),
        f"""
        select * from ({
            _listed(
                "organization_no",
                ("registrations", "affiliated_orgs", "registered", _ORGANIZATION),
                ("reports", "updates_affiliated_orgs", "added", _ORGANIZATION),
                (
                    "reports",
                    "updates_inactive_orgs",
                    "removed",
                    "tidy(o) as organization_name",
                ),
            )
        })
        where coalesce(organization_name, address1, city, state_code, zip, country, principal_city,
            principal_state_code, principal_country) is not null""",  # noqa: S608
    ),
    "foreign_entities": Build(
        ("filing_id", "change", "entity_no"),
        f"""
        select * from ({
            _listed(
                "entity_no",
                ("registrations", "foreign_entities", "registered", _ENTITY),
                ("reports", "updates_foreign_entities", "added", _ENTITY),
                (
                    "reports",
                    "updates_inactive_foreign_entities",
                    "removed",
                    "tidy(o) as entity_name",
                ),
            )
        })
        where coalesce(entity_name, address, city, state_code, country, principal_city,
            principal_state_code, principal_country) is not null
            or contribution_usd > 0 or ownership_percent > 0""",  # noqa: S608
    ),
    "convictions": Build(
        ("filing_id", "conviction_no"),
        f"""
        select * exclude (change) from ({
            _listed(
                "conviction_no",
                ("registrations", "convictions", "", _CONVICTION),
                ("reports", "convictions", "", _CONVICTION),
            )
        })
        where coalesce(lobbyist_name, conviction_date_text, conviction_description) is not null
        """,  # noqa: S608
    ),
    "contribution_reports": Build(
        ("filing_id",),
        f"""
        select *, {_VERSION},
            starts(report_year, report_period) as period_start,
            ends(report_year, report_period) as period_end
        from (
            select {_FILING},
                case tidy(filer_type) when 'O' then 'organization' when 'L' then 'lobbyist'
                    else error('no filer type known: ' || filer_type) end as filer_type_code,
                if(tidy(filer_type) = 'O', 'Registrant', 'Lobbyist') as filer_type_name,
                tidy(filer_type) as filer_type_as_published,
                tidy(house_reg_id) as registrant_house_id,
                tidy(senate_reg_id)::bigint as registrant_id,
                tidy(organization_name) as registrant_name,
                full_name(lobbyist_first_name, lobbyist_middle_name, lobbyist_last_name,
                    lobbyist_suffix) as lobbyist_name,
                tidy(lobbyist_prefix) as lobbyist_prefix,
                tidy(lobbyist_first_name) as lobbyist_first_name,
                tidy(lobbyist_middle_name) as lobbyist_middle_name,
                tidy(lobbyist_last_name) as lobbyist_last_name,
                tidy(lobbyist_suffix) as lobbyist_suffix,
                tidy(lobbyist_id) as lobbyist_house_id,
                tidy(address1) as address1,
                tidy(address2) as address2,
                tidy(city) as city,
                tidy(state) as state_code,
                tidy(zip) as zip,
                tidy(zipext) as zip_ext,
                tidy(country) as country,
                tidy(contact_prefix) as contact_prefix,
                tidy(contact_name) as contact_name,
                tidy(contact_phone) as contact_phone,
                tidy(contact_email) as contact_email,
                report_year::bigint as report_year,
                period(tidy(report_type)) as report_period,
                {
            _filing_type("if(ticked(amendment), tidy(report_type)[1] || 'A', tidy(report_type))")
        },
                tidy(report_type) as filing_type_as_published,
                ticked(amendment) as is_amendment,
                {_SIGNED},
                ticked(certifiedcontent) as is_certified,
                ticked(no_contributions) as is_no_contributions,
                texts(list_transform(pacs, lambda p: p.name)) as pac_names,
                tidy(comments) as filer_comments,
                {
            _absent(
                _FILER,
                lobbyist_id="lobbyist_house_id",
                state="state_code",
                contact_name="contact_name",
                zipext="zip_ext",
            )
        },
                xml_error, error_elements as misnamed_elements, {_CARRIED}
            from raw_contribution_reports
        )
        window versions as (
            partition by filer_type_code, registrant_house_id, lower(lobbyist_name), report_year,
                report_period
            order by {_FILED}
        )""",  # noqa: S608
        ("xml_error", "zip_ext", "lobbyist_house_id", "state_code", *_FILER),
    ),
    "contributions": Build(
        ("filing_id", "contribution_no"),
        f"""
        select * from (
            select f.filing_id, i.contribution_no, f.registrant_house_id, f.registrant_name,
                f.filer_type_code, f.lobbyist_name, f.report_year, f.report_period, f.is_latest,
                contribution_type_code(tidy(o.type)) as contribution_type_code,
                contribution_type_name(tidy(o.type)) as contribution_type_name,
                tidy(o.type) as contribution_type_as_published,
                tidy(o.contributor_name) as contributor_name,
                tidy(o.payee_name) as payee_name,
                tidy(o.recipient_name) as honoree_name,
                money(o.amount) as amount_usd,
                tidy(o.amount) as amount_text,
                day(o.date) as contribution_date,
                tidy(o.date) as contribution_date_text, {_LINEAGE}
            from (
                select {_FILING}, unnest(contributions) as o,
                    generate_subscripts(contributions, 1) as contribution_no
                from raw_contribution_reports
            ) as i
            join contribution_reports as f using (filing_id)
        )
        where coalesce(contribution_type_name, contributor_name, payee_name, honoree_name,
            contribution_date_text) is not null or amount_usd <> 0""",  # noqa: S608
    ),
}
"""In the order they are made: those of items read those of filings."""
