-- The House Clerk's lobbying filings, from https://disclosurespreview.house.gov: the two lists of ZIPs, a row per ZIP
-- landed, and a table for each of the three forms, a row per filing. The unit of every table is `filename`: a list or a
-- ZIP by its path below https://disclosurespreview.house.gov/data/, such as LD/2026_3rdQuarter_XML.zip.
create schema lake.raw.house.lobbying_disclosures;
call lake.set_option('parquet_compression', 'zstd', schema => 'raw.house.lobbying_disclosures');

-- The lists as sent, in their order. `name` ends in a time, of New York, with no zone stated.
create table lake.raw.house.lobbying_disclosures.listings (
    filename varchar not null,
    row_no integer not null,
    name varchar not null,
    file varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- A row for every landing of a ZIP, the empty ones of 2002 and 2003 included: the record that it landed, and of what.
-- Of the other tables, a landing of a ZIP is what has this row's `filename` and `dd_sourced_at`.
create table lake.raw.house.lobbying_disclosures.archives (
    filename varchar not null,
    url varchar not null,
    name varchar not null,
    last_modified timestamptz not null,
    bytes bigint not null,
    sha256 varchar not null,
    contents_sha256 varchar not null,
    files bigint not null,
    unreadable_files bigint not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- The files that are no XML, or not as the forms are known, each as sent with what is wrong with it.
create table lake.raw.house.lobbying_disclosures.unreadable (
    filename varchar not null,
    member_name varchar not null,
    error varchar not null,
    content blob not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- The forms. `member_name` is the filing's file in the ZIP, <House document ID>.xml. Every other column is an element of
-- it, under its own name in snake case: an element inside `updates` starts with `updates_`, a list of elements is a list,
-- in order, blank lines of the form included. Text is as sent, but '' where it is only white space. Null is an element
-- that the file does not have.

-- LD-1, a client taken on, and its amendments.
create table lake.raw.house.lobbying_disclosures.registrations (
    filename varchar not null,
    member_name varchar not null,
    pages varchar not null,
    organization_name varchar not null,
    prefix varchar not null,
    first_name varchar not null,
    last_name varchar not null,
    address1 varchar not null,
    address2 varchar not null,
    city varchar not null,
    state varchar not null,
    zip varchar not null,
    zipext varchar not null,
    country varchar not null,
    principal_city varchar not null,
    principal_state varchar not null,
    principal_zip varchar not null,
    principal_zipext varchar not null,
    contact_prefix varchar,
    contact_name varchar,
    contact_phone varchar,
    contact_intl_phone varchar,
    contact_email varchar,
    signer_email varchar,
    self_select varchar not null,
    client_name varchar not null,
    senate_id varchar not null,
    house_id varchar not null,
    report_year varchar not null,
    report_type varchar not null,
    printed_name varchar not null,
    signed_date varchar not null,
    principal_country varchar not null,
    imported varchar not null,
    reg_type varchar not null,
    registrant_general_description varchar not null,
    client_address varchar not null,
    client_city varchar not null,
    client_state varchar not null,
    client_zip varchar not null,
    client_zip_ext varchar not null,
    client_country varchar not null,
    prin_client_city varchar not null,
    prin_client_state varchar not null,
    prin_client_zip varchar not null,
    prin_client_zip_ext varchar not null,
    prin_client_country varchar not null,
    client_general_description varchar not null,
    specific_issues varchar not null,
    affiliated_url varchar not null,
    effective_date varchar not null,
    conviction_disclosure_indicator varchar,
    convictions struct(
        lobbyist_name varchar,
        conviction_date varchar,
        conviction_description varchar
    )[],
    lobbyists struct(
        lobbyist_first_name varchar,
        lobbyist_last_name varchar,
        lobbyist_suffix varchar,
        covered_position varchar,
        lobbyist_new varchar
    )[] not null,
    alis varchar[] not null,
    affiliated_orgs struct(
        affiliated_org_name varchar,
        affiliated_org_address varchar,
        affiliated_org_city varchar,
        affiliated_org_state varchar,
        affiliated_org_zip varchar,
        affiliated_org_country varchar,
        affiliated_prin_org_city varchar,
        affiliated_prin_org_state varchar,
        affiliated_prin_org_country varchar
    )[] not null,
    foreign_entities struct(
        name varchar,
        address varchar,
        city varchar,
        state varchar,
        country varchar,
        prin_city varchar,
        prin_state varchar,
        prin_country varchar,
        contribution varchar,
        ownership_percentage varchar
    )[] not null,
    error_elements varchar[] not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- LD-2, a period's lobbying for one client: by half-year to 2007, then by quarter.
create table lake.raw.house.lobbying_disclosures.reports (
    filename varchar not null,
    member_name varchar not null,
    pages varchar not null,
    organization_name varchar not null,
    prefix varchar not null,
    first_name varchar not null,
    last_name varchar not null,
    address1 varchar not null,
    address2 varchar not null,
    city varchar not null,
    state varchar not null,
    zip varchar not null,
    zipext varchar not null,
    country varchar not null,
    principal_city varchar not null,
    principal_state varchar not null,
    principal_zip varchar not null,
    principal_zipext varchar not null,
    contact_prefix varchar,
    contact_name varchar,
    contact_phone varchar,
    contact_intl_phone varchar,
    contact_email varchar,
    signer_email varchar,
    self_select varchar not null,
    client_name varchar not null,
    senate_id varchar not null,
    house_id varchar not null,
    report_year varchar not null,
    report_type varchar not null,
    printed_name varchar not null,
    signed_date varchar not null,
    principal_country varchar,
    imported varchar,
    submit_url varchar not null,
    registrant_different_address varchar not null,
    client_govt_entity varchar,
    termination_date varchar not null,
    no_lobbying varchar not null,
    income varchar not null,
    expenses varchar not null,
    expenses_method varchar not null,
    conviction_disclosure_indicator varchar,
    convictions struct(
        lobbyist_name varchar,
        conviction_date varchar,
        conviction_description varchar
    )[],
    updates_client_address varchar not null,
    updates_client_city varchar not null,
    updates_client_state varchar not null,
    updates_client_zip varchar not null,
    updates_client_zipext varchar not null,
    updates_client_country varchar not null,
    updates_prin_client_city varchar not null,
    updates_prin_client_state varchar not null,
    updates_prin_client_zip varchar not null,
    updates_prin_client_zipext varchar not null,
    updates_prin_client_country varchar not null,
    updates_general_description varchar not null,
    updates_affiliated_url varchar,
    updates_inactive_lobbyists struct(
        first_name varchar,
        last_name varchar,
        suffix varchar
    )[] not null,
    updates_inactive_alis varchar[] not null,
    updates_affiliated_orgs struct(
        affiliated_org_name varchar,
        affiliated_org_address varchar,
        affiliated_org_city varchar,
        affiliated_org_state varchar,
        affiliated_org_zip varchar,
        affiliated_org_country varchar,
        affiliated_prin_org_city varchar,
        affiliated_prin_org_state varchar,
        affiliated_prin_org_country varchar
    )[] not null,
    updates_inactive_orgs varchar[] not null,
    updates_foreign_entities struct(
        name varchar,
        address varchar,
        city varchar,
        state varchar,
        country varchar,
        prin_city varchar,
        prin_state varchar,
        prin_country varchar,
        contribution varchar,
        ownership_percentage varchar
    )[] not null,
    updates_inactive_foreign_entities varchar[] not null,
    alis struct(
        issue_area_code varchar,
        foreign_entity_issues varchar,
        federal_agencies varchar,
        federal_agencies_house varchar,
        federal_agencies_senate varchar,
        federal_agencies_other varchar,
        specific_issues varchar[],
        lobbyists struct(
            lobbyist_first_name varchar,
            lobbyist_last_name varchar,
            lobbyist_suffix varchar,
            covered_position varchar,
            lobbyist_new varchar
        )[]
    )[] not null,
    error_elements varchar[] not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- LD-203, a half-year's political contributions of a registrant or a lobbyist, from 2008.
create table lake.raw.house.lobbying_disclosures.contribution_reports (
    filename varchar not null,
    member_name varchar not null,
    filer_type varchar not null,
    organization_name varchar not null,
    lobbyist_prefix varchar not null,
    lobbyist_first_name varchar not null,
    lobbyist_middle_name varchar not null,
    lobbyist_last_name varchar not null,
    lobbyist_suffix varchar not null,
    lobbyist_id varchar,
    address1 varchar,
    address2 varchar,
    city varchar,
    state varchar,
    zip varchar,
    zipext varchar,
    country varchar,
    contact_prefix varchar,
    contact_name varchar,
    contact_phone varchar,
    contact_email varchar,
    senate_reg_id varchar not null,
    house_reg_id varchar not null,
    report_year varchar not null,
    report_type varchar not null,
    amendment varchar not null,
    comments varchar not null,
    signed_date varchar not null,
    certifiedcontent varchar not null,
    no_contributions varchar not null,
    pacs struct(
        name varchar
    )[] not null,
    contributions struct(
        type varchar,
        contributor_name varchar,
        payee_name varchar,
        recipient_name varchar,
        amount varchar,
        date varchar
    )[] not null,
    error_elements varchar[] not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.raw.house.lobbying_disclosures.listings is
'Which ZIPs the House offered, from its two lists as sent

One row per ZIP and list; LD/ holds LD-1 and LD-2 filings, LC/ LD-203
filename is the list; the ZIP is LD/ or LC/ and then file, as in archives
name states the time of the ZIP''s newest file, and can lag it by days
dd_as_at_date is the Last-Modified of the list';

comment on table lake.raw.house.lobbying_disclosures.archives is
'Every landing of a ZIP: what was in it, and which is current

One row per ZIP and landing, the three empty ZIPs of 2002-2003 included
The other tables'' rows of a landing share its filename and dd_sourced_at
files = rows of the form tables + unreadable_files, for each landing
dd_as_at_date is the time of its newest file; empty: its Last-Modified';

comment on table lake.raw.house.lobbying_disclosures.unreadable is
'Filings that could not be parsed, as sent, with the error

Join to the current archives row on filename and dd_sourced_at, always:
a ZIP landed again with nothing unreadable leaves no newer row here, so
the newest rows of this table alone can be of a landing since replaced
Mostly a reference to a control character, which XML 1.0 forbids';

comment on table lake.raw.house.lobbying_disclosures.registrations is
'LD-1: who registered to lobby for which client

One row per filing, amendments apart; repeating groups are list columns
Text as sent; '''' is a blank element, null one that the file does not have
Lists keep the blank lines of the form: filter them after unnest
dd_as_at_date is the time of the filing''s file, New York time in the ZIP';

comment on table lake.raw.house.lobbying_disclosures.reports is
'LD-2: a period''s lobbying for one client, issues and money

One row per filing, amendments apart; half-years to 2007, then quarters
Little before 2012 Q4, when the House''s files begin in earnest
alis has the issues, each with its agencies and lobbyists; null, '''' and
blank lines as in registrations; updates_ columns change a registration';

comment on table lake.raw.house.lobbying_disclosures.contribution_reports is
'LD-203: political contributions by lobbyists and registrants

One row per filing, amendments apart; half-years from 2008
filer_type O is an organisation, L a lobbyist of one
contributions and pacs are list columns; null, '''' and blank lines as in
registrations; amount and date are text as typed';

comment on column lake.raw.house.lobbying_disclosures.listings.name is
'As sent: ends in a time, of New York, with no zone stated';
comment on column lake.raw.house.lobbying_disclosures.archives.name is
'What the list called it then, with the time it stated';
comment on column lake.raw.house.lobbying_disclosures.archives.last_modified is
'When the House last built it, which it does without new filings too';
comment on column lake.raw.house.lobbying_disclosures.archives.sha256 is
'Of the ZIP as sent; a rebuild changes it even where no filing changed';
comment on column lake.raw.house.lobbying_disclosures.archives.contents_sha256 is
'Over its files'' names, CRCs, sizes and times: whether a filing changed';
comment on column lake.raw.house.lobbying_disclosures.archives.unreadable_files is
'How many of files are in unreadable';
comment on column lake.raw.house.lobbying_disclosures.unreadable.content is
'The file byte for byte';
comment on column lake.raw.house.lobbying_disclosures.registrations.member_name is
'The filing''s file in the ZIP: <House document ID>.xml';
comment on column lake.raw.house.lobbying_disclosures.registrations.error_elements is
'Paths of list items the file misnames, kept in place: alis[2].lobbyists[1]';
comment on column lake.raw.house.lobbying_disclosures.registrations.dd_effective_date is
'Day signed; the day of its file where none is stated or it is later';
comment on column lake.raw.house.lobbying_disclosures.reports.member_name is
'The filing''s file in the ZIP: <House document ID>.xml';
comment on column lake.raw.house.lobbying_disclosures.reports.error_elements is
'Paths of list items the file misnames, kept in place: alis[2].lobbyists[1]';
comment on column lake.raw.house.lobbying_disclosures.reports.dd_effective_date is
'Day signed; the day of its file where none is stated or it is later';
comment on column lake.raw.house.lobbying_disclosures.contribution_reports.member_name is
'The filing''s file in the ZIP: <House document ID>.xml';
comment on column lake.raw.house.lobbying_disclosures.contribution_reports.error_elements is
'Paths of list items the file misnames, kept in place: alis[2].lobbyists[1]';
comment on column lake.raw.house.lobbying_disclosures.contribution_reports.dd_effective_date is
'Day signed; the day of its file where none is stated or it is later';
