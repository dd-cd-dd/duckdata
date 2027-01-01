-- LDA.gov's lobbying filings by grain: filings, a table for each list of theirs, LD-203 reports and the directories.
-- dd-clean senate build lobbying_disclosures replaces all of them together from raw.senate.lobbying_disclosures.
create schema lake.data.senate.lobbying_disclosures;
call lake.set_option('parquet_compression', 'zstd', schema => 'data.senate.lobbying_disclosures');
-- a file passes target_file_size by up to a row group, of which the default of 122,880 rows can take 11 MB here
call lake.set_option('parquet_row_group_size', 61440, schema => 'data.senate.lobbying_disclosures');

create table lake.data.senate.lobbying_disclosures.filings (
    filing_uuid varchar not null,
    form varchar not null,
    filing_type_code varchar not null,
    filing_type_name varchar not null,
    report_year bigint not null,
    report_period varchar not null,
    report_period_name varchar not null,
    period_start date not null,
    period_end date not null,
    report_quarter bigint,
    is_amendment boolean not null,
    is_termination boolean not null,
    is_no_activity boolean not null,
    registrant_id bigint not null,
    registrant_house_id varchar,
    registrant_name varchar not null,
    client_id bigint not null,
    client_senate_id varchar,
    client_name varchar not null,
    is_self_lobbying boolean,
    is_client_government_entity boolean,
    income_usd double,
    expenses_usd double,
    expenses_method_code varchar,
    expenses_method_name varchar,
    filing_date date,
    posted_at timestamp,
    posted_at_text varchar not null,
    is_posted_before_period boolean not null,
    version_no bigint not null,
    is_latest boolean not null,
    replaced_by_filing_uuid varchar,
    is_version_order_known boolean not null,
    unlisted_date date,
    termination_date date,
    termination_date_text varchar,
    issue_area_codes varchar[] not null,
    posted_by_name varchar,
    registrant_address1 varchar,
    registrant_address2 varchar,
    registrant_city varchar,
    registrant_state_code varchar,
    registrant_state_name varchar,
    registrant_zip varchar,
    registrant_country_code varchar,
    registrant_country_name varchar,
    registrant_principal_country_code varchar,
    registrant_principal_country_name varchar,
    is_registrant_address_changed boolean,
    document_url varchar not null,
    document_media_type varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

create table lake.data.senate.lobbying_disclosures.activities (
    filing_uuid varchar not null,
    activity_no bigint not null,
    form varchar not null,
    registrant_id bigint not null,
    registrant_name varchar not null,
    client_id bigint not null,
    client_name varchar not null,
    report_year bigint not null,
    report_period varchar not null,
    is_latest boolean not null,
    issue_area_code varchar not null,
    issue_area_name varchar not null,
    specific_issues varchar,
    is_house_contacted boolean not null,
    is_senate_contacted boolean not null,
    government_entities bigint not null,
    has_entities_by_issue boolean not null,
    lobbyists bigint not null,
    foreign_entity_interest varchar,
    is_foreign_interest_asked boolean not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

create table lake.data.senate.lobbying_disclosures.activity_lobbyists (
    filing_uuid varchar not null,
    activity_no bigint not null,
    lobbyist_no bigint not null,
    form varchar not null,
    registrant_id bigint not null,
    registrant_name varchar not null,
    client_id bigint not null,
    client_name varchar not null,
    report_year bigint not null,
    report_period varchar not null,
    is_latest boolean not null,
    issue_area_code varchar not null,
    lobbyist_id bigint not null,
    lobbyist_name varchar,
    covered_position varchar,
    is_new boolean,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

create table lake.data.senate.lobbying_disclosures.activity_government_entities (
    filing_uuid varchar not null,
    activity_no bigint not null,
    entity_no bigint not null,
    form varchar not null,
    registrant_id bigint not null,
    registrant_name varchar not null,
    client_id bigint not null,
    client_name varchar not null,
    report_year bigint not null,
    report_period varchar not null,
    is_latest boolean not null,
    issue_area_code varchar not null,
    entity_code varchar not null,
    entity_name varchar not null,
    has_entities_by_issue boolean not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

create table lake.data.senate.lobbying_disclosures.foreign_entities (
    filing_uuid varchar not null,
    entity_no bigint not null,
    form varchar not null,
    registrant_id bigint not null,
    registrant_name varchar not null,
    client_id bigint not null,
    client_name varchar not null,
    report_year bigint not null,
    report_period varchar not null,
    is_latest boolean not null,
    entity_name varchar not null,
    contribution_usd double,
    ownership_percent double,
    address varchar,
    city varchar,
    state_code varchar,
    state_name varchar,
    country_code varchar,
    country_name varchar,
    principal_city varchar,
    principal_state_code varchar,
    principal_state_name varchar,
    principal_country_code varchar,
    principal_country_name varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

create table lake.data.senate.lobbying_disclosures.affiliated_organizations (
    filing_uuid varchar not null,
    organization_no bigint not null,
    form varchar not null,
    registrant_id bigint not null,
    registrant_name varchar not null,
    client_id bigint not null,
    client_name varchar not null,
    report_year bigint not null,
    report_period varchar not null,
    is_latest boolean not null,
    organization_name varchar not null,
    organization_url varchar,
    address1 varchar,
    address2 varchar,
    address3 varchar,
    address4 varchar,
    city varchar,
    state_code varchar,
    state_name varchar,
    zip varchar,
    country_code varchar,
    country_name varchar,
    principal_city varchar,
    principal_state_code varchar,
    principal_state_name varchar,
    principal_country_code varchar,
    principal_country_name varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

create table lake.data.senate.lobbying_disclosures.convictions (
    filing_uuid varchar not null,
    conviction_no bigint not null,
    form varchar not null,
    registrant_id bigint not null,
    registrant_name varchar not null,
    client_id bigint not null,
    client_name varchar not null,
    report_year bigint not null,
    report_period varchar not null,
    is_latest boolean not null,
    lobbyist_id bigint not null,
    lobbyist_name varchar,
    conviction_date date,
    conviction_date_text varchar,
    conviction_description varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

create table lake.data.senate.lobbying_disclosures.contribution_reports (
    filing_uuid varchar not null,
    filer_type_code varchar not null,
    filer_type_name varchar not null,
    registrant_id bigint not null,
    registrant_house_id varchar,
    registrant_name varchar not null,
    lobbyist_id bigint,
    lobbyist_name varchar,
    filing_type_code varchar not null,
    filing_type_name varchar not null,
    report_year bigint not null,
    report_period varchar not null,
    report_period_name varchar not null,
    period_start date not null,
    period_end date not null,
    is_amendment boolean not null,
    is_no_contributions boolean not null,
    contributions bigint not null,
    pac_names varchar[] not null,
    filer_comments varchar,
    filing_date date,
    posted_at timestamp,
    posted_at_text varchar not null,
    is_posted_before_period boolean not null,
    version_no bigint not null,
    is_latest boolean not null,
    replaced_by_filing_uuid varchar,
    is_version_order_known boolean not null,
    unlisted_date date,
    contact_name varchar,
    address1 varchar,
    address2 varchar,
    city varchar,
    state_code varchar,
    state_name varchar,
    zip varchar,
    country_code varchar,
    country_name varchar,
    document_url varchar not null,
    document_media_type varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

create table lake.data.senate.lobbying_disclosures.contributions (
    filing_uuid varchar not null,
    contribution_no bigint not null,
    filer_type_code varchar not null,
    registrant_id bigint not null,
    registrant_name varchar not null,
    lobbyist_id bigint,
    lobbyist_name varchar,
    report_year bigint not null,
    report_period varchar not null,
    is_latest boolean not null,
    contribution_type_code varchar not null,
    contribution_type_name varchar not null,
    contributor_name varchar,
    payee_name varchar,
    honoree_name varchar,
    amount_usd double,
    contribution_date date,
    contribution_date_text varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

create table lake.data.senate.lobbying_disclosures.registrants (
    registrant_id bigint not null,
    registrant_house_id varchar,
    registrant_name varchar not null,
    registrant_description varchar,
    address1 varchar,
    address2 varchar,
    address3 varchar,
    address4 varchar,
    city varchar,
    state_code varchar,
    state_name varchar,
    zip varchar,
    country_code varchar,
    country_name varchar,
    principal_country_code varchar,
    principal_country_name varchar,
    contact_name varchar,
    contact_phone varchar,
    updated_at timestamp,
    is_in_list boolean not null,
    unlisted_date date,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

create table lake.data.senate.lobbying_disclosures.clients (
    client_id bigint not null,
    client_senate_id varchar,
    client_name varchar not null,
    registrant_id bigint not null,
    registrant_house_id varchar,
    registrant_name varchar not null,
    client_description varchar,
    is_self_lobbying boolean,
    is_client_government_entity boolean,
    effective_date date,
    effective_date_text varchar,
    state_code varchar,
    state_name varchar,
    country_code varchar,
    country_name varchar,
    principal_state_code varchar,
    principal_state_name varchar,
    principal_country_code varchar,
    principal_country_name varchar,
    is_in_list boolean not null,
    unlisted_date date,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

create table lake.data.senate.lobbying_disclosures.lobbyists (
    lobbyist_id bigint not null,
    lobbyist_name varchar,
    registrant_id bigint not null,
    registrant_house_id varchar,
    registrant_name varchar not null,
    lobbyist_prefix_code varchar,
    lobbyist_prefix_name varchar,
    lobbyist_first_name varchar,
    lobbyist_nickname varchar,
    lobbyist_middle_name varchar,
    lobbyist_last_name varchar,
    lobbyist_suffix_code varchar,
    lobbyist_suffix_name varchar,
    is_in_list boolean not null,
    unlisted_date date,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

create table lake.data.senate.lobbying_disclosures.codes (
    list varchar not null,
    code varchar not null,
    name varchar not null,
    list_row_no bigint not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

create table lake.data.senate.lobbying_disclosures.coverage (
    part varchar not null,
    endpoint varchar not null,
    report_year bigint,
    is_complete boolean not null,
    posted_through_date date,
    records_stated bigint,
    records_missing bigint,
    records_here bigint not null,
    listings bigint not null,
    requests bigint not null,
    restarts bigint not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

create table lake.data.senate.lobbying_disclosures.documents (
    document_id varchar not null,
    url varchar not null,
    media_type varchar not null,
    bytes bigint not null,
    sha256 varchar not null,
    page_count integer,
    text_page_count integer,
    text_status varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
create table lake.data.senate.lobbying_disclosures.pages (
    document_id varchar not null,
    page_no integer not null,
    page_text varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
call lake.set_option(
    'parquet_row_group_size_bytes', '16MB', schema => 'data.senate.lobbying_disclosures', table_name => 'pages'
);

comment on table lake.data.senate.lobbying_disclosures.filings is
'Who pays whom to lobby Washington, and how much

A registration (LD-1) or a quarterly report (LD-2) per row, as LDA.gov has it now.
Filter is_latest. Income is a firm''s, expenses an organisation''s own: do not add them.';
comment on column lake.data.senate.lobbying_disclosures.filings.filing_uuid is
'LDA.gov''s id of the filing';
comment on column lake.data.senate.lobbying_disclosures.filings.form is
'LD-1 a registration, LD-2 a report';
comment on column lake.data.senate.lobbying_disclosures.filings.filing_type_code is
'RR, RA a registration and its amendment; Q1, 1A, 1T, 1@ and so on a report';
comment on column lake.data.senate.lobbying_disclosures.filings.filing_type_name is
'That type in words';
comment on column lake.data.senate.lobbying_disclosures.filings.report_year is
'Year it is for';
comment on column lake.data.senate.lobbying_disclosures.filings.report_period is
'Q1 to Q4; H1, H2 for the half-years before 2008';
comment on column lake.data.senate.lobbying_disclosures.filings.report_period_name is
'That period as LDA.gov writes it';
comment on column lake.data.senate.lobbying_disclosures.filings.period_start is
'First day of the period';
comment on column lake.data.senate.lobbying_disclosures.filings.period_end is
'Last day of the period';
comment on column lake.data.senate.lobbying_disclosures.filings.report_quarter is
'1 to 4; null for the half-years before 2008';
comment on column lake.data.senate.lobbying_disclosures.filings.is_amendment is
'Whether it amends one posted before';
comment on column lake.data.senate.lobbying_disclosures.filings.is_termination is
'Whether it ends the registration';
comment on column lake.data.senate.lobbying_disclosures.filings.is_no_activity is
'Whether it says that no lobbying took place';
comment on column lake.data.senate.lobbying_disclosures.filings.registrant_id is
'Who lobbies; joins registrants';
comment on column lake.data.senate.lobbying_disclosures.filings.registrant_house_id is
'The House''s number of the registrant, where it has one';
comment on column lake.data.senate.lobbying_disclosures.filings.registrant_name is
'Their name now, as in registrants';
comment on column lake.data.senate.lobbying_disclosures.filings.client_id is
'For whom; joins clients';
comment on column lake.data.senate.lobbying_disclosures.filings.client_senate_id is
'Number of the client within its registrant; null while it has none';
comment on column lake.data.senate.lobbying_disclosures.filings.client_name is
'The client''s name now, as in clients';
comment on column lake.data.senate.lobbying_disclosures.filings.is_self_lobbying is
'Whether the registrant lobbies for itself; null where not stated, as on most firms''';
comment on column lake.data.senate.lobbying_disclosures.filings.is_client_government_entity is
'Whether the client is a state or local government; null where not stated';
comment on column lake.data.senate.lobbying_disclosures.filings.income_usd is
'What the client paid the firm in the period; null on LD-1 or if not stated';
comment on column lake.data.senate.lobbying_disclosures.filings.expenses_usd is
'What an organisation spent on its own lobbying; null on LD-1 or if not stated';
comment on column lake.data.senate.lobbying_disclosures.filings.expenses_method_code is
'How expenses were counted: A, B or C';
comment on column lake.data.senate.lobbying_disclosures.filings.expenses_method_name is
'That method: LDA definitions, or a section of the tax code';
comment on column lake.data.senate.lobbying_disclosures.filings.filing_date is
'Day posted, New York; null if before 1996 or still to come';
comment on column lake.data.senate.lobbying_disclosures.filings.posted_at is
'New York time posted; midnight where the day alone is known, as before 2008';
comment on column lake.data.senate.lobbying_disclosures.filings.posted_at_text is
'As sent, with its offset from UTC';
comment on column lake.data.senate.lobbying_disclosures.filings.is_posted_before_period is
'Posted before the period began: one of the two is wrong, or the report is early';
comment on column lake.data.senate.lobbying_disclosures.filings.version_no is
'1 for the first posted of its versions, then 2, 3';
comment on column lake.data.senate.lobbying_disclosures.filings.is_latest is
'The last posted of its versions, and still listed: filter it, or count twice';
comment on column lake.data.senate.lobbying_disclosures.filings.replaced_by_filing_uuid is
'The next version; null on the last';
comment on column lake.data.senate.lobbying_disclosures.filings.is_version_order_known is
'False if a version shares its posting time, or one has none';
comment on column lake.data.senate.lobbying_disclosures.filings.unlisted_date is
'Day a later scrape no longer found it at LDA.gov; null while listed';
comment on column lake.data.senate.lobbying_disclosures.filings.termination_date is
'Day the lobbying ended; null if none or an impossible one is given';
comment on column lake.data.senate.lobbying_disclosures.filings.termination_date_text is
'As sent';
comment on column lake.data.senate.lobbying_disclosures.filings.issue_area_codes is
'Issue areas lobbied on, in the filing''s order; empty if none';
comment on column lake.data.senate.lobbying_disclosures.filings.posted_by_name is
'Who posted it; on hardly any filing of before 2008';
comment on column lake.data.senate.lobbying_disclosures.filings.registrant_address1 is
'First line of the registrant''s address on the filing';
comment on column lake.data.senate.lobbying_disclosures.filings.registrant_address2 is
'Second line';
comment on column lake.data.senate.lobbying_disclosures.filings.registrant_city is
'City of that address';
comment on column lake.data.senate.lobbying_disclosures.filings.registrant_state_code is
'State of that address, or a Canadian province';
comment on column lake.data.senate.lobbying_disclosures.filings.registrant_state_name is
'That state in words';
comment on column lake.data.senate.lobbying_disclosures.filings.registrant_zip is
'ZIP code, or the postcode abroad';
comment on column lake.data.senate.lobbying_disclosures.filings.registrant_country_code is
'Country of that address; null if the name is not in codes';
comment on column lake.data.senate.lobbying_disclosures.filings.registrant_country_name is
'That country in words';
comment on column lake.data.senate.lobbying_disclosures.filings.registrant_principal_country_code is
'Country of the main place of business';
comment on column lake.data.senate.lobbying_disclosures.filings.registrant_principal_country_name is
'That country in words';
comment on column lake.data.senate.lobbying_disclosures.filings.is_registrant_address_changed is
'Whether the filing says that the address is new';
comment on column lake.data.senate.lobbying_disclosures.filings.document_url is
'The filing as a web page or PDF; equals documents.url';
comment on column lake.data.senate.lobbying_disclosures.filings.document_media_type is
'What that address serves: text/html or application/pdf';
comment on column lake.data.senate.lobbying_disclosures.filings.dd_effective_date is
'Eastern day it was posted, an impossible one as sent';
comment on column lake.data.senate.lobbying_disclosures.filings.dd_as_at_date is
'When LDA.gov answered with it';
comment on column lake.data.senate.lobbying_disclosures.filings.dd_sourced_at is
'Start of the scrape that landed it';

comment on table lake.data.senate.lobbying_disclosures.activities is
'What was lobbied on, issue area by issue area

A row per issue area of a filing. Money is per filing: joined to this it repeats.';
comment on column lake.data.senate.lobbying_disclosures.activities.filing_uuid is
'Its filing, in filings';
comment on column lake.data.senate.lobbying_disclosures.activities.activity_no is
'Place in the filing''s list, from 1';
comment on column lake.data.senate.lobbying_disclosures.activities.form is
'LD-1 a registration, LD-2 a report';
comment on column lake.data.senate.lobbying_disclosures.activities.registrant_id is
'Who lobbies; joins registrants';
comment on column lake.data.senate.lobbying_disclosures.activities.registrant_name is
'Their name now, as in registrants';
comment on column lake.data.senate.lobbying_disclosures.activities.client_id is
'For whom; joins clients';
comment on column lake.data.senate.lobbying_disclosures.activities.client_name is
'The client''s name now, as in clients';
comment on column lake.data.senate.lobbying_disclosures.activities.report_year is
'Year the filing is for';
comment on column lake.data.senate.lobbying_disclosures.activities.report_period is
'Period the filing is for: Q1 to Q4, and H1, H2 before 2008';
comment on column lake.data.senate.lobbying_disclosures.activities.is_latest is
'False if a later filing replaced its filing: filter it';
comment on column lake.data.senate.lobbying_disclosures.activities.issue_area_code is
'Issue area, such as TAX or HCR';
comment on column lake.data.senate.lobbying_disclosures.activities.issue_area_name is
'That area in words';
comment on column lake.data.senate.lobbying_disclosures.activities.specific_issues is
'Bills and matters in the filer''s words; hardly any before 2008';
comment on column lake.data.senate.lobbying_disclosures.activities.is_house_contacted is
'Whether the House is among the bodies contacted';
comment on column lake.data.senate.lobbying_disclosures.activities.is_senate_contacted is
'Whether the Senate is among the bodies contacted';
comment on column lake.data.senate.lobbying_disclosures.activities.government_entities is
'How many bodies were contacted';
comment on column lake.data.senate.lobbying_disclosures.activities.has_entities_by_issue is
'False if the bodies are those of the whole filing, as before 2021-02-14';
comment on column lake.data.senate.lobbying_disclosures.activities.lobbyists is
'How many lobbyists are named';
comment on column lake.data.senate.lobbying_disclosures.activities.foreign_entity_interest is
'Interest of foreign entities in the issue, in the filer''s words';
comment on column lake.data.senate.lobbying_disclosures.activities.is_foreign_interest_asked is
'False on LD-1, which does not ask, and on filings of before 2008';
comment on column lake.data.senate.lobbying_disclosures.activities.dd_effective_date is
'Eastern day its filing was posted, an impossible one as sent';
comment on column lake.data.senate.lobbying_disclosures.activities.dd_as_at_date is
'When LDA.gov answered with its filing';
comment on column lake.data.senate.lobbying_disclosures.activities.dd_sourced_at is
'Start of the scrape that landed it';

comment on table lake.data.senate.lobbying_disclosures.activity_lobbyists is
'Who lobbied on which issue, and their former office

A row per lobbyist, issue area and filing. Count distinct lobbyist_id, not rows.';
comment on column lake.data.senate.lobbying_disclosures.activity_lobbyists.filing_uuid is
'Its filing, in filings';
comment on column lake.data.senate.lobbying_disclosures.activity_lobbyists.activity_no is
'The issue area; joins activities';
comment on column lake.data.senate.lobbying_disclosures.activity_lobbyists.lobbyist_no is
'Place in its list, from 1; one person can be there twice';
comment on column lake.data.senate.lobbying_disclosures.activity_lobbyists.form is
'LD-1 a registration, LD-2 a report';
comment on column lake.data.senate.lobbying_disclosures.activity_lobbyists.registrant_id is
'Who lobbies; joins registrants';
comment on column lake.data.senate.lobbying_disclosures.activity_lobbyists.registrant_name is
'Their name now, as in registrants';
comment on column lake.data.senate.lobbying_disclosures.activity_lobbyists.client_id is
'For whom; joins clients';
comment on column lake.data.senate.lobbying_disclosures.activity_lobbyists.client_name is
'The client''s name now, as in clients';
comment on column lake.data.senate.lobbying_disclosures.activity_lobbyists.report_year is
'Year the filing is for';
comment on column lake.data.senate.lobbying_disclosures.activity_lobbyists.report_period is
'Period the filing is for: Q1 to Q4, and H1, H2 before 2008';
comment on column lake.data.senate.lobbying_disclosures.activity_lobbyists.is_latest is
'False if a later filing replaced its filing: filter it';
comment on column lake.data.senate.lobbying_disclosures.activity_lobbyists.issue_area_code is
'Issue area, as in activities';
comment on column lake.data.senate.lobbying_disclosures.activity_lobbyists.lobbyist_id is
'The lobbyist; joins lobbyists. One per registrant, not per person';
comment on column lake.data.senate.lobbying_disclosures.activity_lobbyists.lobbyist_name is
'Their name now, as in lobbyists';
comment on column lake.data.senate.lobbying_disclosures.activity_lobbyists.covered_position is
'Former public office, in the filer''s words; can be N/A';
comment on column lake.data.senate.lobbying_disclosures.activity_lobbyists.is_new is
'Whether new on this filing; null where not stated';
comment on column lake.data.senate.lobbying_disclosures.activity_lobbyists.dd_effective_date is
'Eastern day its filing was posted, an impossible one as sent';
comment on column lake.data.senate.lobbying_disclosures.activity_lobbyists.dd_as_at_date is
'When LDA.gov answered with its filing';
comment on column lake.data.senate.lobbying_disclosures.activity_lobbyists.dd_sourced_at is
'Start of the scrape that landed it';

comment on table lake.data.senate.lobbying_disclosures.activity_government_entities is
'Which part of government was lobbied on which issue

A row per body, issue area and filing.
has_entities_by_issue is false where each issue repeats the bodies of the whole filing.';
comment on column lake.data.senate.lobbying_disclosures.activity_government_entities.filing_uuid is
'Its filing, in filings';
comment on column lake.data.senate.lobbying_disclosures.activity_government_entities.activity_no is
'The issue area; joins activities';
comment on column lake.data.senate.lobbying_disclosures.activity_government_entities.entity_no is
'Place in its list, from 1';
comment on column lake.data.senate.lobbying_disclosures.activity_government_entities.form is
'LD-1 a registration, LD-2 a report';
comment on column lake.data.senate.lobbying_disclosures.activity_government_entities.registrant_id is
'Who lobbies; joins registrants';
comment on column lake.data.senate.lobbying_disclosures.activity_government_entities.registrant_name is
'Their name now, as in registrants';
comment on column lake.data.senate.lobbying_disclosures.activity_government_entities.client_id is
'For whom; joins clients';
comment on column lake.data.senate.lobbying_disclosures.activity_government_entities.client_name is
'The client''s name now, as in clients';
comment on column lake.data.senate.lobbying_disclosures.activity_government_entities.report_year is
'Year the filing is for';
comment on column lake.data.senate.lobbying_disclosures.activity_government_entities.report_period is
'Period the filing is for: Q1 to Q4, and H1, H2 before 2008';
comment on column lake.data.senate.lobbying_disclosures.activity_government_entities.is_latest is
'False if a later filing replaced its filing: filter it';
comment on column lake.data.senate.lobbying_disclosures.activity_government_entities.issue_area_code is
'Issue area, as in activities';
comment on column lake.data.senate.lobbying_disclosures.activity_government_entities.entity_code is
'LDA.gov''s number of the body: 1 the Senate, 2 the House';
comment on column lake.data.senate.lobbying_disclosures.activity_government_entities.entity_name is
'The body, such as Treasury, Dept of';
comment on column lake.data.senate.lobbying_disclosures.activity_government_entities.has_entities_by_issue is
'False if the bodies are those of the whole filing, as before 2021-02-14';
comment on column lake.data.senate.lobbying_disclosures.activity_government_entities.dd_effective_date is
'Eastern day its filing was posted, an impossible one as sent';
comment on column lake.data.senate.lobbying_disclosures.activity_government_entities.dd_as_at_date is
'When LDA.gov answered with its filing';
comment on column lake.data.senate.lobbying_disclosures.activity_government_entities.dd_sourced_at is
'Start of the scrape that landed it';

comment on table lake.data.senate.lobbying_disclosures.foreign_entities is
'Foreign owners and backers of a client

A row per entity and filing.';
comment on column lake.data.senate.lobbying_disclosures.foreign_entities.filing_uuid is
'Its filing, in filings';
comment on column lake.data.senate.lobbying_disclosures.foreign_entities.entity_no is
'Place in the filing''s list, from 1';
comment on column lake.data.senate.lobbying_disclosures.foreign_entities.form is
'LD-1 a registration, LD-2 a report';
comment on column lake.data.senate.lobbying_disclosures.foreign_entities.registrant_id is
'Who lobbies; joins registrants';
comment on column lake.data.senate.lobbying_disclosures.foreign_entities.registrant_name is
'Their name now, as in registrants';
comment on column lake.data.senate.lobbying_disclosures.foreign_entities.client_id is
'For whom; joins clients';
comment on column lake.data.senate.lobbying_disclosures.foreign_entities.client_name is
'The client''s name now, as in clients';
comment on column lake.data.senate.lobbying_disclosures.foreign_entities.report_year is
'Year the filing is for';
comment on column lake.data.senate.lobbying_disclosures.foreign_entities.report_period is
'Period the filing is for: Q1 to Q4, and H1, H2 before 2008';
comment on column lake.data.senate.lobbying_disclosures.foreign_entities.is_latest is
'False if a later filing replaced its filing: filter it';
comment on column lake.data.senate.lobbying_disclosures.foreign_entities.entity_name is
'The entity';
comment on column lake.data.senate.lobbying_disclosures.foreign_entities.contribution_usd is
'What it gave towards the lobbying; 0 where none is stated';
comment on column lake.data.senate.lobbying_disclosures.foreign_entities.ownership_percent is
'Its share of the client, 0 to 100; 0 where none is stated';
comment on column lake.data.senate.lobbying_disclosures.foreign_entities.address is
'Street address';
comment on column lake.data.senate.lobbying_disclosures.foreign_entities.city is
'City of that address';
comment on column lake.data.senate.lobbying_disclosures.foreign_entities.state_code is
'State of that address';
comment on column lake.data.senate.lobbying_disclosures.foreign_entities.state_name is
'That state in words';
comment on column lake.data.senate.lobbying_disclosures.foreign_entities.country_code is
'Country of that address';
comment on column lake.data.senate.lobbying_disclosures.foreign_entities.country_name is
'That country in words; * Undetermined where the filer chose none';
comment on column lake.data.senate.lobbying_disclosures.foreign_entities.principal_city is
'City of the main place of business, where it is another';
comment on column lake.data.senate.lobbying_disclosures.foreign_entities.principal_state_code is
'State of the main place of business';
comment on column lake.data.senate.lobbying_disclosures.foreign_entities.principal_state_name is
'That state in words';
comment on column lake.data.senate.lobbying_disclosures.foreign_entities.principal_country_code is
'Country of the main place of business';
comment on column lake.data.senate.lobbying_disclosures.foreign_entities.principal_country_name is
'That country in words; * Undetermined where the filer chose none';
comment on column lake.data.senate.lobbying_disclosures.foreign_entities.dd_effective_date is
'Eastern day its filing was posted, an impossible one as sent';
comment on column lake.data.senate.lobbying_disclosures.foreign_entities.dd_as_at_date is
'When LDA.gov answered with its filing';
comment on column lake.data.senate.lobbying_disclosures.foreign_entities.dd_sourced_at is
'Start of the scrape that landed it';

comment on table lake.data.senate.lobbying_disclosures.affiliated_organizations is
'Organisations behind a client: who else pays or directs

A row per organisation and filing.';
comment on column lake.data.senate.lobbying_disclosures.affiliated_organizations.filing_uuid is
'Its filing, in filings';
comment on column lake.data.senate.lobbying_disclosures.affiliated_organizations.organization_no is
'Place in the filing''s list, from 1';
comment on column lake.data.senate.lobbying_disclosures.affiliated_organizations.form is
'LD-1 a registration, LD-2 a report';
comment on column lake.data.senate.lobbying_disclosures.affiliated_organizations.registrant_id is
'Who lobbies; joins registrants';
comment on column lake.data.senate.lobbying_disclosures.affiliated_organizations.registrant_name is
'Their name now, as in registrants';
comment on column lake.data.senate.lobbying_disclosures.affiliated_organizations.client_id is
'For whom; joins clients';
comment on column lake.data.senate.lobbying_disclosures.affiliated_organizations.client_name is
'The client''s name now, as in clients';
comment on column lake.data.senate.lobbying_disclosures.affiliated_organizations.report_year is
'Year the filing is for';
comment on column lake.data.senate.lobbying_disclosures.affiliated_organizations.report_period is
'Period the filing is for: Q1 to Q4, and H1, H2 before 2008';
comment on column lake.data.senate.lobbying_disclosures.affiliated_organizations.is_latest is
'False if a later filing replaced its filing: filter it';
comment on column lake.data.senate.lobbying_disclosures.affiliated_organizations.organization_name is
'The organisation';
comment on column lake.data.senate.lobbying_disclosures.affiliated_organizations.organization_url is
'Web page that the filing gives';
comment on column lake.data.senate.lobbying_disclosures.affiliated_organizations.address1 is
'First line of its address';
comment on column lake.data.senate.lobbying_disclosures.affiliated_organizations.address2 is
'Second line';
comment on column lake.data.senate.lobbying_disclosures.affiliated_organizations.address3 is
'Third line';
comment on column lake.data.senate.lobbying_disclosures.affiliated_organizations.address4 is
'Fourth line';
comment on column lake.data.senate.lobbying_disclosures.affiliated_organizations.city is
'City of that address';
comment on column lake.data.senate.lobbying_disclosures.affiliated_organizations.state_code is
'State of that address';
comment on column lake.data.senate.lobbying_disclosures.affiliated_organizations.state_name is
'That state in words';
comment on column lake.data.senate.lobbying_disclosures.affiliated_organizations.zip is
'ZIP code, or the postcode abroad';
comment on column lake.data.senate.lobbying_disclosures.affiliated_organizations.country_code is
'Country of that address';
comment on column lake.data.senate.lobbying_disclosures.affiliated_organizations.country_name is
'That country in words; * Undetermined where the filer chose none';
comment on column lake.data.senate.lobbying_disclosures.affiliated_organizations.principal_city is
'City of the main place of business, where it is another';
comment on column lake.data.senate.lobbying_disclosures.affiliated_organizations.principal_state_code is
'State of the main place of business';
comment on column lake.data.senate.lobbying_disclosures.affiliated_organizations.principal_state_name is
'That state in words';
comment on column lake.data.senate.lobbying_disclosures.affiliated_organizations.principal_country_code is
'Country of the main place of business';
comment on column lake.data.senate.lobbying_disclosures.affiliated_organizations.principal_country_name is
'That country in words; * Undetermined where the filer chose none';
comment on column lake.data.senate.lobbying_disclosures.affiliated_organizations.dd_effective_date is
'Eastern day its filing was posted, an impossible one as sent';
comment on column lake.data.senate.lobbying_disclosures.affiliated_organizations.dd_as_at_date is
'When LDA.gov answered with its filing';
comment on column lake.data.senate.lobbying_disclosures.affiliated_organizations.dd_sourced_at is
'Start of the scrape that landed it';

comment on table lake.data.senate.lobbying_disclosures.convictions is
'Lobbyists convicted of bribery, fraud and the like

A row per conviction and filing: one conviction is on every later filing that names
the lobbyist. Asked since 2019.';
comment on column lake.data.senate.lobbying_disclosures.convictions.filing_uuid is
'Its filing, in filings';
comment on column lake.data.senate.lobbying_disclosures.convictions.conviction_no is
'Place in the filing''s list, from 1';
comment on column lake.data.senate.lobbying_disclosures.convictions.form is
'LD-1 a registration, LD-2 a report';
comment on column lake.data.senate.lobbying_disclosures.convictions.registrant_id is
'Who lobbies; joins registrants';
comment on column lake.data.senate.lobbying_disclosures.convictions.registrant_name is
'Their name now, as in registrants';
comment on column lake.data.senate.lobbying_disclosures.convictions.client_id is
'For whom; joins clients';
comment on column lake.data.senate.lobbying_disclosures.convictions.client_name is
'The client''s name now, as in clients';
comment on column lake.data.senate.lobbying_disclosures.convictions.report_year is
'Year the filing is for';
comment on column lake.data.senate.lobbying_disclosures.convictions.report_period is
'Period the filing is for: Q1 to Q4, and H1, H2 before 2008';
comment on column lake.data.senate.lobbying_disclosures.convictions.is_latest is
'False if a later filing replaced its filing: filter it';
comment on column lake.data.senate.lobbying_disclosures.convictions.lobbyist_id is
'The lobbyist; joins lobbyists';
comment on column lake.data.senate.lobbying_disclosures.convictions.lobbyist_name is
'Their name now, as in lobbyists';
comment on column lake.data.senate.lobbying_disclosures.convictions.conviction_date is
'Day of the conviction; null if none or an impossible one is given';
comment on column lake.data.senate.lobbying_disclosures.convictions.conviction_date_text is
'As sent';
comment on column lake.data.senate.lobbying_disclosures.convictions.conviction_description is
'The offence, in the filer''s words';
comment on column lake.data.senate.lobbying_disclosures.convictions.dd_effective_date is
'Eastern day its filing was posted, an impossible one as sent';
comment on column lake.data.senate.lobbying_disclosures.convictions.dd_as_at_date is
'When LDA.gov answered with its filing';
comment on column lake.data.senate.lobbying_disclosures.convictions.dd_sourced_at is
'Start of the scrape that landed it';

comment on table lake.data.senate.lobbying_disclosures.contribution_reports is
'Half-yearly reports of political giving (LD-203)

A row per report, by a registrant or by one of its lobbyists. Filter is_latest.';
comment on column lake.data.senate.lobbying_disclosures.contribution_reports.filing_uuid is
'LDA.gov''s id of the report';
comment on column lake.data.senate.lobbying_disclosures.contribution_reports.filer_type_code is
'organization for a registrant, lobbyist for one of its lobbyists';
comment on column lake.data.senate.lobbying_disclosures.contribution_reports.filer_type_name is
'That type in words';
comment on column lake.data.senate.lobbying_disclosures.contribution_reports.registrant_id is
'The registrant, or the lobbyist''s employer; joins registrants';
comment on column lake.data.senate.lobbying_disclosures.contribution_reports.registrant_house_id is
'The House''s number of the registrant, where it has one';
comment on column lake.data.senate.lobbying_disclosures.contribution_reports.registrant_name is
'Their name now, as in registrants';
comment on column lake.data.senate.lobbying_disclosures.contribution_reports.lobbyist_id is
'The lobbyist who files; joins lobbyists. Null for an organisation';
comment on column lake.data.senate.lobbying_disclosures.contribution_reports.lobbyist_name is
'Their name now, as in lobbyists';
comment on column lake.data.senate.lobbying_disclosures.contribution_reports.filing_type_code is
'MM, YY for the two half-years, MA, YA their amendments';
comment on column lake.data.senate.lobbying_disclosures.contribution_reports.filing_type_name is
'That type in words';
comment on column lake.data.senate.lobbying_disclosures.contribution_reports.report_year is
'Year it is for';
comment on column lake.data.senate.lobbying_disclosures.contribution_reports.report_period is
'H1 or H2';
comment on column lake.data.senate.lobbying_disclosures.contribution_reports.report_period_name is
'That period as LDA.gov writes it';
comment on column lake.data.senate.lobbying_disclosures.contribution_reports.period_start is
'First day of the period';
comment on column lake.data.senate.lobbying_disclosures.contribution_reports.period_end is
'Last day of the period';
comment on column lake.data.senate.lobbying_disclosures.contribution_reports.is_amendment is
'Whether it amends one posted before';
comment on column lake.data.senate.lobbying_disclosures.contribution_reports.is_no_contributions is
'Whether it says that nothing was given';
comment on column lake.data.senate.lobbying_disclosures.contribution_reports.contributions is
'How many rows of contributions are its';
comment on column lake.data.senate.lobbying_disclosures.contribution_reports.pac_names is
'Political action committees the filer controls; empty if none';
comment on column lake.data.senate.lobbying_disclosures.contribution_reports.filer_comments is
'In the filer''s words';
comment on column lake.data.senate.lobbying_disclosures.contribution_reports.filing_date is
'Day posted, New York; null if before 1996 or still to come';
comment on column lake.data.senate.lobbying_disclosures.contribution_reports.posted_at is
'New York time posted; midnight where the day alone is known, as before 2008';
comment on column lake.data.senate.lobbying_disclosures.contribution_reports.posted_at_text is
'As sent, with its offset from UTC';
comment on column lake.data.senate.lobbying_disclosures.contribution_reports.is_posted_before_period is
'Posted before the period began: one of the two is wrong, or the report is early';
comment on column lake.data.senate.lobbying_disclosures.contribution_reports.version_no is
'1 for the first posted of its versions, then 2, 3';
comment on column lake.data.senate.lobbying_disclosures.contribution_reports.is_latest is
'The last posted of its versions, and still listed: filter it, or count twice';
comment on column lake.data.senate.lobbying_disclosures.contribution_reports.replaced_by_filing_uuid is
'The next version; null on the last';
comment on column lake.data.senate.lobbying_disclosures.contribution_reports.is_version_order_known is
'False if a version shares its posting time, or one has none';
comment on column lake.data.senate.lobbying_disclosures.contribution_reports.unlisted_date is
'Day a later scrape no longer found it at LDA.gov; null while listed';
comment on column lake.data.senate.lobbying_disclosures.contribution_reports.contact_name is
'Whom to ask at an organisation';
comment on column lake.data.senate.lobbying_disclosures.contribution_reports.address1 is
'First line of the filer''s address';
comment on column lake.data.senate.lobbying_disclosures.contribution_reports.address2 is
'Second line';
comment on column lake.data.senate.lobbying_disclosures.contribution_reports.city is
'City of that address';
comment on column lake.data.senate.lobbying_disclosures.contribution_reports.state_code is
'State of that address';
comment on column lake.data.senate.lobbying_disclosures.contribution_reports.state_name is
'That state in words';
comment on column lake.data.senate.lobbying_disclosures.contribution_reports.zip is
'ZIP code, or the postcode abroad';
comment on column lake.data.senate.lobbying_disclosures.contribution_reports.country_code is
'Country of that address';
comment on column lake.data.senate.lobbying_disclosures.contribution_reports.country_name is
'That country in words';
comment on column lake.data.senate.lobbying_disclosures.contribution_reports.document_url is
'The report as a web page or PDF; equals documents.url';
comment on column lake.data.senate.lobbying_disclosures.contribution_reports.document_media_type is
'What that address serves: text/html or application/pdf';
comment on column lake.data.senate.lobbying_disclosures.contribution_reports.dd_effective_date is
'Eastern day it was posted, an impossible one as sent';
comment on column lake.data.senate.lobbying_disclosures.contribution_reports.dd_as_at_date is
'When LDA.gov answered with it';
comment on column lake.data.senate.lobbying_disclosures.contribution_reports.dd_sourced_at is
'Start of the scrape that landed it';

comment on table lake.data.senate.lobbying_disclosures.contributions is
'Political gifts by lobbyists and registrants

A row per gift and report. A PAC''s gift is on its organisation''s report and on those
of the lobbyists who control the PAC: a sum counts it more than once.';
comment on column lake.data.senate.lobbying_disclosures.contributions.filing_uuid is
'Its filing, in contribution_reports';
comment on column lake.data.senate.lobbying_disclosures.contributions.contribution_no is
'Place in the report''s list, from 1';
comment on column lake.data.senate.lobbying_disclosures.contributions.filer_type_code is
'organization for a registrant, lobbyist for one of its lobbyists';
comment on column lake.data.senate.lobbying_disclosures.contributions.registrant_id is
'The registrant, or the lobbyist''s employer; joins registrants';
comment on column lake.data.senate.lobbying_disclosures.contributions.registrant_name is
'Their name now, as in registrants';
comment on column lake.data.senate.lobbying_disclosures.contributions.lobbyist_id is
'The lobbyist who reports it; joins lobbyists. Null for an organisation';
comment on column lake.data.senate.lobbying_disclosures.contributions.lobbyist_name is
'Their name now, as in lobbyists';
comment on column lake.data.senate.lobbying_disclosures.contributions.report_year is
'Year the report is for';
comment on column lake.data.senate.lobbying_disclosures.contributions.report_period is
'H1 or H2';
comment on column lake.data.senate.lobbying_disclosures.contributions.is_latest is
'False if a later report replaced its report: filter it';
comment on column lake.data.senate.lobbying_disclosures.contributions.contribution_type_code is
'feca a campaign gift; he, me, ple, pic the other kinds';
comment on column lake.data.senate.lobbying_disclosures.contributions.contribution_type_name is
'That kind in words';
comment on column lake.data.senate.lobbying_disclosures.contributions.contributor_name is
'Who gave: the filer by name, or a PAC of theirs';
comment on column lake.data.senate.lobbying_disclosures.contributions.payee_name is
'Who was paid';
comment on column lake.data.senate.lobbying_disclosures.contributions.honoree_name is
'The official or candidate it was for';
comment on column lake.data.senate.lobbying_disclosures.contributions.amount_usd is
'The amount as reported; can be 0 or negative, a refund';
comment on column lake.data.senate.lobbying_disclosures.contributions.contribution_date is
'Day given; null if none or an impossible one is given';
comment on column lake.data.senate.lobbying_disclosures.contributions.contribution_date_text is
'As sent';
comment on column lake.data.senate.lobbying_disclosures.contributions.dd_effective_date is
'Eastern day its filing was posted, an impossible one as sent';
comment on column lake.data.senate.lobbying_disclosures.contributions.dd_as_at_date is
'When LDA.gov answered with its filing';
comment on column lake.data.senate.lobbying_disclosures.contributions.dd_sourced_at is
'Start of the scrape that landed it';

comment on table lake.data.senate.lobbying_disclosures.registrants is
'Firms and organisations that lobby

A row per registrant, in the last state read.';
comment on column lake.data.senate.lobbying_disclosures.registrants.registrant_id is
'LDA.gov''s id; registrant_senate_id in the House''s copy';
comment on column lake.data.senate.lobbying_disclosures.registrants.registrant_house_id is
'The House''s number, where it has one; a few are on two registrants';
comment on column lake.data.senate.lobbying_disclosures.registrants.registrant_name is
'The organisation, or the person who lobbies alone';
comment on column lake.data.senate.lobbying_disclosures.registrants.registrant_description is
'Its business, in its words';
comment on column lake.data.senate.lobbying_disclosures.registrants.address1 is
'First line of its address';
comment on column lake.data.senate.lobbying_disclosures.registrants.address2 is
'Second line';
comment on column lake.data.senate.lobbying_disclosures.registrants.address3 is
'Third line';
comment on column lake.data.senate.lobbying_disclosures.registrants.address4 is
'Fourth line';
comment on column lake.data.senate.lobbying_disclosures.registrants.city is
'City of that address';
comment on column lake.data.senate.lobbying_disclosures.registrants.state_code is
'State of that address, or a Canadian province';
comment on column lake.data.senate.lobbying_disclosures.registrants.state_name is
'That state in words; a province''s code again';
comment on column lake.data.senate.lobbying_disclosures.registrants.zip is
'ZIP code, or the postcode abroad';
comment on column lake.data.senate.lobbying_disclosures.registrants.country_code is
'Country of that address';
comment on column lake.data.senate.lobbying_disclosures.registrants.country_name is
'That country in words';
comment on column lake.data.senate.lobbying_disclosures.registrants.principal_country_code is
'Country of its main place of business';
comment on column lake.data.senate.lobbying_disclosures.registrants.principal_country_name is
'That country in words';
comment on column lake.data.senate.lobbying_disclosures.registrants.contact_name is
'Whom to ask';
comment on column lake.data.senate.lobbying_disclosures.registrants.contact_phone is
'Their telephone number, as typed';
comment on column lake.data.senate.lobbying_disclosures.registrants.updated_at is
'New York time of LDA.gov''s last change to it';
comment on column lake.data.senate.lobbying_disclosures.registrants.is_in_list is
'Whether the API''s own list had it; if not, a filing did';
comment on column lake.data.senate.lobbying_disclosures.registrants.unlisted_date is
'Day a later scrape no longer found it at LDA.gov; null while listed';
comment on column lake.data.senate.lobbying_disclosures.registrants.dd_effective_date is
'New York day of updated_at';
comment on column lake.data.senate.lobbying_disclosures.registrants.dd_as_at_date is
'When LDA.gov answered with this state';
comment on column lake.data.senate.lobbying_disclosures.registrants.dd_sourced_at is
'Start of the scrape that landed it';

comment on table lake.data.senate.lobbying_disclosures.clients is
'For whom registrants lobby

A row per client of a registrant, in the last state read: a company with three firms
is three clients.';
comment on column lake.data.senate.lobbying_disclosures.clients.client_id is
'LDA.gov''s id of the client at this registrant';
comment on column lake.data.senate.lobbying_disclosures.clients.client_senate_id is
'Number of the client within its registrant; null while it has none';
comment on column lake.data.senate.lobbying_disclosures.clients.client_name is
'The client';
comment on column lake.data.senate.lobbying_disclosures.clients.registrant_id is
'Who lobbies for it; joins registrants';
comment on column lake.data.senate.lobbying_disclosures.clients.registrant_house_id is
'The House''s number of that registrant, where it has one';
comment on column lake.data.senate.lobbying_disclosures.clients.registrant_name is
'That registrant''s name now';
comment on column lake.data.senate.lobbying_disclosures.clients.client_description is
'Its business, in the filer''s words';
comment on column lake.data.senate.lobbying_disclosures.clients.is_self_lobbying is
'Whether the registrant lobbies for itself; null where not stated';
comment on column lake.data.senate.lobbying_disclosures.clients.is_client_government_entity is
'Whether it is a state or local government; null where not stated';
comment on column lake.data.senate.lobbying_disclosures.clients.effective_date is
'The client''s effective date today; null if none or an impossible one is given';
comment on column lake.data.senate.lobbying_disclosures.clients.effective_date_text is
'As sent: 1899-12-30 and 1950-12-30 stand for no date';
comment on column lake.data.senate.lobbying_disclosures.clients.state_code is
'State of its address';
comment on column lake.data.senate.lobbying_disclosures.clients.state_name is
'That state in words';
comment on column lake.data.senate.lobbying_disclosures.clients.country_code is
'Country of its address';
comment on column lake.data.senate.lobbying_disclosures.clients.country_name is
'That country in words; * Undetermined where the filer chose none';
comment on column lake.data.senate.lobbying_disclosures.clients.principal_state_code is
'State of its main place of business';
comment on column lake.data.senate.lobbying_disclosures.clients.principal_state_name is
'That state in words';
comment on column lake.data.senate.lobbying_disclosures.clients.principal_country_code is
'Country of its main place of business';
comment on column lake.data.senate.lobbying_disclosures.clients.principal_country_name is
'That country in words; * Undetermined where the filer chose none';
comment on column lake.data.senate.lobbying_disclosures.clients.is_in_list is
'Whether the API''s own list had it; if not, a filing did';
comment on column lake.data.senate.lobbying_disclosures.clients.unlisted_date is
'Day a later scrape no longer found it at LDA.gov; null while listed';
comment on column lake.data.senate.lobbying_disclosures.clients.dd_effective_date is
'UTC day of the answer that gave this state';
comment on column lake.data.senate.lobbying_disclosures.clients.dd_as_at_date is
'When LDA.gov answered with this state';
comment on column lake.data.senate.lobbying_disclosures.clients.dd_sourced_at is
'Start of the scrape that landed it';

comment on table lake.data.senate.lobbying_disclosures.lobbyists is
'People who lobby

A row per lobbyist of a registrant, in the last state read: who changes firms, or is
spelt in two ways, has two.';
comment on column lake.data.senate.lobbying_disclosures.lobbyists.lobbyist_id is
'LDA.gov''s id of the lobbyist at this registrant';
comment on column lake.data.senate.lobbying_disclosures.lobbyists.lobbyist_name is
'First, middle and last name and suffix';
comment on column lake.data.senate.lobbying_disclosures.lobbyists.registrant_id is
'For whom they work; joins registrants';
comment on column lake.data.senate.lobbying_disclosures.lobbyists.registrant_house_id is
'The House''s number of that registrant, where it has one';
comment on column lake.data.senate.lobbying_disclosures.lobbyists.registrant_name is
'That registrant''s name now';
comment on column lake.data.senate.lobbying_disclosures.lobbyists.lobbyist_prefix_code is
'Mr, Ms and so on';
comment on column lake.data.senate.lobbying_disclosures.lobbyists.lobbyist_prefix_name is
'That prefix in words';
comment on column lake.data.senate.lobbying_disclosures.lobbyists.lobbyist_first_name is
'First name';
comment on column lake.data.senate.lobbying_disclosures.lobbyists.lobbyist_nickname is
'Nickname';
comment on column lake.data.senate.lobbying_disclosures.lobbyists.lobbyist_middle_name is
'Middle name or initial';
comment on column lake.data.senate.lobbying_disclosures.lobbyists.lobbyist_last_name is
'Last name';
comment on column lake.data.senate.lobbying_disclosures.lobbyists.lobbyist_suffix_code is
'Jr, III and so on';
comment on column lake.data.senate.lobbying_disclosures.lobbyists.lobbyist_suffix_name is
'That suffix in words';
comment on column lake.data.senate.lobbying_disclosures.lobbyists.is_in_list is
'Whether the API''s own list had them; if not, a filing did';
comment on column lake.data.senate.lobbying_disclosures.lobbyists.unlisted_date is
'Day a later scrape no longer found them at LDA.gov; null while listed';
comment on column lake.data.senate.lobbying_disclosures.lobbyists.dd_effective_date is
'UTC day of the answer that gave this state';
comment on column lake.data.senate.lobbying_disclosures.lobbyists.dd_as_at_date is
'When LDA.gov answered with this state';
comment on column lake.data.senate.lobbying_disclosures.lobbyists.dd_sourced_at is
'Start of the scrape that landed it';

comment on table lake.data.senate.lobbying_disclosures.codes is
'Every code of LDA.gov, in words

A row per list and code.';
comment on column lake.data.senate.lobbying_disclosures.codes.list is
'The API''s path of the list, such as filing/filingtypes';
comment on column lake.data.senate.lobbying_disclosures.codes.code is
'The code';
comment on column lake.data.senate.lobbying_disclosures.codes.name is
'What it means';
comment on column lake.data.senate.lobbying_disclosures.codes.list_row_no is
'Place in its list';
comment on column lake.data.senate.lobbying_disclosures.codes.dd_effective_date is
'UTC day of the API''s answer';
comment on column lake.data.senate.lobbying_disclosures.codes.dd_as_at_date is
'When LDA.gov answered with it';
comment on column lake.data.senate.lobbying_disclosures.codes.dd_sourced_at is
'Start of the scrape that landed it';

comment on table lake.data.senate.lobbying_disclosures.coverage is
'Which part of LDA.gov is here, and is it whole

A row per part of the crawl: an endpoint, or a year of one.';
comment on column lake.data.senate.lobbying_disclosures.coverage.part is
'The endpoint and, of filings and contributions, the year';
comment on column lake.data.senate.lobbying_disclosures.coverage.endpoint is
'filings, contributions, registrants, clients or lobbyists';
comment on column lake.data.senate.lobbying_disclosures.coverage.report_year is
'Year of its filings; null for the directories';
comment on column lake.data.senate.lobbying_disclosures.coverage.is_complete is
'Whether it was read to its end and no record LDA.gov counts was missing then';
comment on column lake.data.senate.lobbying_disclosures.coverage.posted_through_date is
'Last day of posting asked for; null for the directories';
comment on column lake.data.senate.lobbying_disclosures.coverage.records_stated is
'How many records LDA.gov said it has; null until complete';
comment on column lake.data.senate.lobbying_disclosures.coverage.records_missing is
'How many of those it did not show; null until complete';
comment on column lake.data.senate.lobbying_disclosures.coverage.records_here is
'Records still listed that these tables hold of it, complete or not';
comment on column lake.data.senate.lobbying_disclosures.coverage.listings is
'Listings read, by days of posting';
comment on column lake.data.senate.lobbying_disclosures.coverage.requests is
'Requests sent for them';
comment on column lake.data.senate.lobbying_disclosures.coverage.restarts is
'Times a listing changed while read and was begun again';
comment on column lake.data.senate.lobbying_disclosures.coverage.dd_effective_date is
'Last UTC day of its answers; the crawl''s, if none of it has landed';
comment on column lake.data.senate.lobbying_disclosures.coverage.dd_as_at_date is
'When LDA.gov last answered for it; the crawl''s, if none of it has landed';
comment on column lake.data.senate.lobbying_disclosures.coverage.dd_sourced_at is
'Start of the scrape that landed it';

comment on table lake.data.senate.lobbying_disclosures.documents is
'The filings as LDA.gov shows them

A web page or PDF per filing, by document_id = filing_uuid. Empty until they are scraped.';
comment on column lake.data.senate.lobbying_disclosures.documents.document_id is
'The filing_uuid of its filing or contribution report';
comment on column lake.data.senate.lobbying_disclosures.documents.url is
'Where it was; equals document_url there';
comment on column lake.data.senate.lobbying_disclosures.documents.media_type is
'text/html or application/pdf';
comment on column lake.data.senate.lobbying_disclosures.documents.bytes is
'Size of the file';
comment on column lake.data.senate.lobbying_disclosures.documents.sha256 is
'Of the file as served';
comment on column lake.data.senate.lobbying_disclosures.documents.page_count is
'Pages of a PDF; null for a web page';
comment on column lake.data.senate.lobbying_disclosures.documents.text_page_count is
'Pages that hold text; fewer than page_count means scans';
comment on column lake.data.senate.lobbying_disclosures.documents.text_status is
'Whether the text could be read, and if not, why';
comment on column lake.data.senate.lobbying_disclosures.documents.dd_effective_date is
'UTC day of dd_as_at_date';
comment on column lake.data.senate.lobbying_disclosures.documents.dd_as_at_date is
'When LDA.gov served it';
comment on column lake.data.senate.lobbying_disclosures.documents.dd_sourced_at is
'Start of the scrape that landed it';

comment on table lake.data.senate.lobbying_disclosures.pages is
'The text of the filings'' documents

A row per page of a PDF, its text empty where the page has none.
Web pages are not in it.';
comment on column lake.data.senate.lobbying_disclosures.pages.document_id is
'The filing_uuid of its filing or contribution report';
comment on column lake.data.senate.lobbying_disclosures.pages.page_no is
'Page of the document, from 1';
comment on column lake.data.senate.lobbying_disclosures.pages.page_text is
'Its text';
comment on column lake.data.senate.lobbying_disclosures.pages.dd_effective_date is
'UTC day of dd_as_at_date';
comment on column lake.data.senate.lobbying_disclosures.pages.dd_as_at_date is
'When LDA.gov served the document';
comment on column lake.data.senate.lobbying_disclosures.pages.dd_sourced_at is
'Start of the scrape that landed it';

alter table lake.data.senate.lobbying_disclosures.documents set sorted by (document_id);
alter table lake.data.senate.lobbying_disclosures.pages set sorted by (document_id, page_no);
alter table lake.data.senate.lobbying_disclosures.filings set sorted by (report_year, registrant_id, client_id, filing_uuid);
alter table lake.data.senate.lobbying_disclosures.activities set sorted by (report_year, registrant_id, filing_uuid, activity_no);
alter table lake.data.senate.lobbying_disclosures.activity_lobbyists set sorted by (report_year, registrant_id, filing_uuid, activity_no, lobbyist_no);
alter table lake.data.senate.lobbying_disclosures.activity_government_entities set sorted by (report_year, registrant_id, filing_uuid, activity_no, entity_no);
alter table lake.data.senate.lobbying_disclosures.foreign_entities set sorted by (report_year, registrant_id, filing_uuid, entity_no);
alter table lake.data.senate.lobbying_disclosures.affiliated_organizations set sorted by (report_year, registrant_id, filing_uuid, organization_no);
alter table lake.data.senate.lobbying_disclosures.convictions set sorted by (report_year, registrant_id, filing_uuid, conviction_no);
alter table lake.data.senate.lobbying_disclosures.contribution_reports set sorted by (report_year, registrant_id, filing_uuid);
alter table lake.data.senate.lobbying_disclosures.contributions set sorted by (report_year, registrant_id, filing_uuid, contribution_no);
alter table lake.data.senate.lobbying_disclosures.registrants set sorted by (registrant_id);
alter table lake.data.senate.lobbying_disclosures.clients set sorted by (client_id);
alter table lake.data.senate.lobbying_disclosures.lobbyists set sorted by (lobbyist_id);
alter table lake.data.senate.lobbying_disclosures.codes set sorted by (list, list_row_no);
alter table lake.data.senate.lobbying_disclosures.coverage set sorted by (part);
