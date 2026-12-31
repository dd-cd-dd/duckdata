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
-- `name` is what the list called it then; `last_modified` when the House last built it, which it does without a change to
-- the filings too; `contents_sha256` is over its files' names, checksums, sizes and times; `unreadable_files` are among
-- `files`. `dd_as_at_date` is the time of its newest file. Of the other tables, a landing of a ZIP is what has this row's
-- `filename` and `dd_sourced_at`: `unreadable` has none of a ZIP whose files could all be read.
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
-- that the file does not have. `error_elements` are the list items that the House's own file names `error` instead of by
-- their name, as paths: 'alis[2].lobbyists[1]'. They are in their lists like the rest.
-- `dd_effective_date` is the day it was signed, `dd_as_at_date` the time of its file in the ZIP.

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
