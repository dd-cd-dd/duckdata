-- Lobbying Disclosure Act filings from the LDA.gov API, as the Senate Office of Public Records serves them
-- (docs/sourcing/senate/LDA_lobbying_disclosure.md, Raw tables).
--
-- A row is one record of the API as it was sent. Each key of a record is a column of its name, in the API's order: a
-- text as that text, times and amounts included, a number or a boolean as such, and an object or a list as `json`, its
-- text as sent. A null is one the API sent; what its schema calls never null is `not null` here. A run adds a record only
-- where it is new or changed, so the current one is the last landed of its id.
create schema lake.raw.senate.lobbying_disclosures;
call lake.set_option('parquet_compression', 'zstd', schema => 'raw.senate.lobbying_disclosures');

create table lake.raw.senate.lobbying_disclosures.filings (
    url varchar not null,
    filing_uuid varchar not null,
    filing_type varchar not null,
    filing_type_display varchar not null,
    filing_year integer not null,
    filing_period varchar not null,
    filing_period_display varchar not null,
    filing_document_url varchar not null,
    filing_document_content_type varchar not null,
    income varchar,
    expenses varchar,
    expenses_method varchar,
    expenses_method_display varchar,
    posted_by_name varchar,
    dt_posted varchar not null,
    termination_date varchar,
    registrant_country varchar,
    registrant_ppb_country varchar,
    registrant_address_1 varchar,
    registrant_address_2 varchar,
    registrant_different_address boolean,
    registrant_city varchar,
    registrant_state varchar,
    registrant_zip varchar,
    registrant json not null,
    client json not null,
    lobbying_activities json not null,
    conviction_disclosures json not null,
    foreign_entities json not null,
    affiliated_organizations json not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

create table lake.raw.senate.lobbying_disclosures.contributions (
    url varchar not null,
    filing_uuid varchar not null,
    filing_type varchar not null,
    filing_type_display varchar not null,
    filing_year integer not null,
    filing_period varchar not null,
    filing_period_display varchar not null,
    filing_document_url varchar not null,
    filing_document_content_type varchar not null,
    filer_type varchar not null,
    filer_type_display varchar not null,
    dt_posted varchar not null,
    contact_name varchar,
    comments varchar,
    address_1 varchar,
    address_2 varchar,
    city varchar,
    state varchar,
    state_display varchar,
    zip varchar,
    country varchar,
    country_display varchar,
    registrant json not null,
    lobbyist json,
    no_contributions boolean,
    pacs json,
    contribution_items json not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

create table lake.raw.senate.lobbying_disclosures.registrants (
    id bigint not null,
    url varchar not null,
    house_registrant_id bigint,
    name varchar not null,
    description varchar,
    address_1 varchar not null,
    address_2 varchar,
    address_3 varchar,
    address_4 varchar,
    city varchar,
    state varchar,
    state_display varchar,
    zip varchar,
    country varchar not null,
    country_display varchar not null,
    ppb_country varchar not null,
    ppb_country_display varchar not null,
    contact_name varchar not null,
    contact_telephone varchar not null,
    dt_updated varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- `client_id` is a number, or `New` while the client has none.
create table lake.raw.senate.lobbying_disclosures.clients (
    id bigint not null,
    url varchar not null,
    client_id varchar,
    name varchar not null,
    general_description varchar,
    client_government_entity boolean,
    client_self_select boolean,
    state varchar,
    state_display varchar,
    country varchar not null,
    country_display varchar not null,
    ppb_state varchar,
    ppb_state_display varchar,
    ppb_country varchar not null,
    ppb_country_display varchar not null,
    effective_date varchar,
    registrant json not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

create table lake.raw.senate.lobbying_disclosures.lobbyists (
    id bigint not null,
    prefix varchar,
    prefix_display varchar,
    first_name varchar,
    nickname varchar,
    middle_name varchar,
    last_name varchar,
    suffix varchar,
    suffix_display varchar,
    registrant json not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- The eight lists of `/constants/`, all in one table: `list` is the end of a list's address (`filing/filingtypes`),
-- `row_no` the place in it from 1 and `value` the code, which for `filing/governmententities` is its key `id`.
create table lake.raw.senate.lobbying_disclosures.constants (
    list varchar not null,
    row_no integer not null,
    value varchar not null,
    name varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- What was asked and what the API stated. `listing` is the request without its page and `part` the subset token it
-- belongs to. Of kind `listing`, a request read page by page to its end: `count` is what its pages state and `records`
-- the distinct records read, equal or the listing was read again, and fewer where an --if-changed run read a list
-- of ids from the first it lacked on. One with `?id=` asks for a record that others name and
-- its own list lacked: its count is 0 where the API has none. Of kind `total`, which closes a part: `count` is what the
-- API then states for all of it and `records` what the lake holds of it. `posted_from` and `posted_to` are the days of a
-- listing by date. `requests` counts the responses used, `restarts` how often it was begun again.
create table lake.raw.senate.lobbying_disclosures.listings (
    part varchar not null,
    kind varchar not null,
    listing varchar not null,
    posted_from date,
    posted_to date,
    count bigint not null,
    records bigint not null,
    requests integer not null,
    restarts integer not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- A record the lake held that a whole reading of its part no longer lists: `endpoint` is its table and `id` its
-- `filing_uuid` or `id`. It is gone unless it has landed at the same time or later.
create table lake.raw.senate.lobbying_disclosures.unlisted (
    endpoint varchar not null,
    id varchar not null,
    part varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- The filings' own documents (`filing_document_url`): PDFs of page images for the early ones and HTML for the later, with
-- no one day between them, as `filing_document_content_type` says. None is collected yet.
create table lake.raw.senate.lobbying_disclosures.documents (
    document_id varchar not null,
    url varchar not null,
    media_type varchar not null,
    bytes bigint not null,
    sha256 varchar not null,
    part_no integer not null,
    parts integer not null,
    content blob not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
call lake.set_option(
    'parquet_row_group_size_bytes', '4MB', schema => 'raw.senate.lobbying_disclosures', table_name => 'documents'
);

comment on table lake.raw.senate.lobbying_disclosures.filings is
'Who lobbies for whom, on what and for how much: LD-1 and LD-2 filings

One row per filing (filing_uuid) as the LDA.gov API sent it, from 1999
An amendment is a filing of its own: summing income counts it twice
registrant and client are as they stood when read, not when filed
Issues, lobbyists and agencies are in lobbying_activities';

comment on table lake.raw.senate.lobbying_disclosures.contributions is
'Political contributions lobbyists and registrants report: LD-203

One row per half-yearly report (filing_uuid), from mid-2008
filer_type says whether a lobbyist or an organization files;
lobbyist is null where it is an organization
The contributions are in contribution_items, committees in pacs';

comment on table lake.raw.senate.lobbying_disclosures.registrants is
'Lobbying firms and organizations that register to lobby

One row per version of a registrant (id is the Senate''s)
house_registrant_id joins the House Clerk''s files';

comment on table lake.raw.senate.lobbying_disclosures.clients is
'Clients of lobbying registrants

One row per version of a client, which is one registrant''s:
the same organization has an id for each firm it hires';

comment on table lake.raw.senate.lobbying_disclosures.lobbyists is
'Lobbyists named on filings

One row per version of a lobbyist, one name at one registrant:
a person who changes firm has an id at each';

comment on table lake.raw.senate.lobbying_disclosures.constants is
'What the codes of the other tables stand for

One row per code of each of the API''s eight lists: filing types,
issue areas, agencies, countries, states, prefixes, suffixes, contribution types';

comment on table lake.raw.senate.lobbying_disclosures.listings is
'Check a landing against the totals the API states

One row per request read to its end (kind listing) or per part (kind total)
count is the API''s, records what was read or what the lake holds';

comment on table lake.raw.senate.lobbying_disclosures.unlisted is
'Records that the API has stopped listing

One row per record held that a later whole reading did not show
Leave it out of filings where it is later than the record''s landing';

comment on table lake.raw.senate.lobbying_disclosures.documents is
'The filings'' own documents, as served: none collected yet

Links to them are filings.filing_document_url and that of contributions';
