-- The House Clerk's lobbying filings by grain: the three forms, a row per filing, and a table for each list of theirs.
-- dd-clean house build lobbying_disclosures replaces all of them together from raw.house.lobbying_disclosures.
create schema lake.data.house.lobbying_disclosures;
call lake.set_option('parquet_compression', 'zstd', schema => 'data.house.lobbying_disclosures');

create table lake.data.house.lobbying_disclosures.registrations (
    filing_id varchar not null,
    house_document_id bigint not null,
    house_id varchar,
    senate_id varchar,
    registrant_house_id varchar,
    registrant_id bigint not null,
    client_senate_id varchar,
    registrant_name varchar not null,
    client_name varchar not null,
    report_year bigint not null,
    filing_type_code varchar not null,
    filing_type_name varchar not null,
    is_amendment boolean not null,
    registration_type_code varchar not null,
    registration_type_name varchar not null,
    version_no bigint not null,
    is_latest boolean not null,
    replaced_by_filing_id varchar,
    effective_date date,
    effective_date_text varchar,
    filing_date date,
    signed_at timestamp,
    is_self_lobbying boolean,
    issue_area_codes varchar[] not null,
    issue_area_names varchar[] not null,
    specific_issues varchar,
    registrant_description varchar,
    client_description varchar,
    client_address varchar,
    client_city varchar,
    client_state_code varchar,
    client_zip varchar,
    client_zip_ext varchar,
    client_country varchar,
    client_principal_city varchar,
    client_principal_state_code varchar,
    client_principal_zip varchar,
    client_principal_zip_ext varchar,
    client_principal_country varchar,
    affiliated_url varchar,
    registrant_organization_name varchar,
    registrant_prefix varchar,
    registrant_first_name varchar,
    registrant_last_name varchar,
    registrant_address1 varchar,
    registrant_address2 varchar,
    registrant_city varchar,
    registrant_state_code varchar,
    registrant_zip varchar,
    registrant_zip_ext varchar,
    registrant_country varchar,
    registrant_principal_city varchar,
    registrant_principal_state_code varchar,
    registrant_principal_zip varchar,
    registrant_principal_zip_ext varchar,
    registrant_principal_country varchar,
    contact_prefix varchar,
    contact_name varchar,
    contact_phone varchar,
    contact_intl_phone varchar,
    contact_email varchar,
    signer_name varchar,
    signer_email varchar,
    absent_fields varchar[] not null,
    has_convictions boolean,
    is_imported boolean,
    pages bigint,
    xml_error varchar,
    misnamed_elements varchar[] not null,
    source_file varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on table lake.data.house.lobbying_disclosures.registrations is
'Who registered to lobby for which client, and on what (LD-1)

One row per filing: a registration or an amendment of one
is_latest is one row per registrant and client, as last registered
Whether they still lobby is in reports: is_termination, termination_date
Complete from 2013: of the years before, the House has a few only';
comment on column lake.data.house.lobbying_disclosures.registrations.filing_id is
'Key: its ZIP and its number there, 2013_4thQuarter/300622704';
comment on column lake.data.house.lobbying_disclosures.registrations.house_document_id is
'The House''s number, higher the later; 20 are on two filings';
comment on column lake.data.house.lobbying_disclosures.registrations.house_id is
'Registrant (5 digits) and client (4), as filed; a few lack the client';
comment on column lake.data.house.lobbying_disclosures.registrations.senate_id is
'Registrant - client in the Senate''s system, as filed; can have a stray blank';
comment on column lake.data.house.lobbying_disclosures.registrations.registrant_house_id is
'Registrant''s part of house_id; joins contribution_reports';
comment on column lake.data.house.lobbying_disclosures.registrations.registrant_id is
'Registrant''s number at LDA.gov; joins senate.lobbying_disclosures';
comment on column lake.data.house.lobbying_disclosures.registrations.client_senate_id is
'Client''s part of senate_id; null where it has none, as on most LD-1';
comment on column lake.data.house.lobbying_disclosures.registrations.registrant_name is
'Who lobbies: the organisation, or the person where there is none';
comment on column lake.data.house.lobbying_disclosures.registrations.client_name is
'For whom; the registrant itself where is_self_lobbying';
comment on column lake.data.house.lobbying_disclosures.registrations.report_year is
'Year of the registration';
comment on column lake.data.house.lobbying_disclosures.registrations.filing_type_code is
'RR a registration, RA an amendment of one';
comment on column lake.data.house.lobbying_disclosures.registrations.filing_type_name is
'The same in LDA.gov''s words: Registration - Amendment';
comment on column lake.data.house.lobbying_disclosures.registrations.is_amendment is
'Whether filing_type_code is RA';
comment on column lake.data.house.lobbying_disclosures.registrations.registration_type_code is
'The box ticked on the form: 1, 2 or 3';
comment on column lake.data.house.lobbying_disclosures.registrations.registration_type_name is
'That box in words: new registrant, new client, amendment';
comment on column lake.data.house.lobbying_disclosures.registrations.version_no is
'1 is the first filing of the client''s registration in the lake, then 2, 3';
comment on column lake.data.house.lobbying_disclosures.registrations.is_latest is
'Last filed of the client''s registration: filter it, or count twice';
comment on column lake.data.house.lobbying_disclosures.registrations.replaced_by_filing_id is
'The next filing of the client''s registration; null on the last';
comment on column lake.data.house.lobbying_disclosures.registrations.effective_date is
'First day of the lobbying, as typed; a few are wrong years';
comment on column lake.data.house.lobbying_disclosures.registrations.effective_date_text is
'effective_date as typed';
comment on column lake.data.house.lobbying_disclosures.registrations.filing_date is
'Day signed and sent, which can be years after the period';
comment on column lake.data.house.lobbying_disclosures.registrations.signed_at is
'New York time signed and sent; null on filings that give the day alone';
comment on column lake.data.house.lobbying_disclosures.registrations.is_self_lobbying is
'Whether the registrant lobbies for itself; null where not said';
comment on column lake.data.house.lobbying_disclosures.registrations.issue_area_codes is
'What it will lobby on, in the form''s order: TAX, HCR; as in activities';
comment on column lake.data.house.lobbying_disclosures.registrations.issue_area_names is
'issue_area_codes in words, in the same order';
comment on column lake.data.house.lobbying_disclosures.registrations.specific_issues is
'What it will lobby on in the registrant''s words';
comment on column lake.data.house.lobbying_disclosures.registrations.registrant_description is
'The registrant''s business, in its words';
comment on column lake.data.house.lobbying_disclosures.registrations.client_description is
'The client''s business; null where the client is the registrant';
comment on column lake.data.house.lobbying_disclosures.registrations.client_address is
'The client''s address';
comment on column lake.data.house.lobbying_disclosures.registrations.client_city is
'City of that address';
comment on column lake.data.house.lobbying_disclosures.registrations.client_state_code is
'State of that address';
comment on column lake.data.house.lobbying_disclosures.registrations.client_zip is
'ZIP code or postcode of that address';
comment on column lake.data.house.lobbying_disclosures.registrations.client_zip_ext is
'The four digits after that ZIP code';
comment on column lake.data.house.lobbying_disclosures.registrations.client_country is
'Country of that address, a three-letter code';
comment on column lake.data.house.lobbying_disclosures.registrations.client_principal_city is
'City of its main place of business, where it is another';
comment on column lake.data.house.lobbying_disclosures.registrations.client_principal_state_code is
'State of its main place of business, where it is another';
comment on column lake.data.house.lobbying_disclosures.registrations.client_principal_zip is
'ZIP code of its main place of business';
comment on column lake.data.house.lobbying_disclosures.registrations.client_principal_zip_ext is
'The four digits after that ZIP code';
comment on column lake.data.house.lobbying_disclosures.registrations.client_principal_country is
'Country of its main place of business, where it is another';
comment on column lake.data.house.lobbying_disclosures.registrations.affiliated_url is
'Web page that lists the client''s affiliated organisations';
comment on column lake.data.house.lobbying_disclosures.registrations.registrant_organization_name is
'The organisation; null for a person who registers alone';
comment on column lake.data.house.lobbying_disclosures.registrations.registrant_prefix is
'Mr., Ms. and so on, of a person who registers alone';
comment on column lake.data.house.lobbying_disclosures.registrations.registrant_first_name is
'First name of a person who registers alone';
comment on column lake.data.house.lobbying_disclosures.registrations.registrant_last_name is
'Last name of a person who registers alone';
comment on column lake.data.house.lobbying_disclosures.registrations.registrant_address1 is
'First line of the registrant''s address';
comment on column lake.data.house.lobbying_disclosures.registrations.registrant_address2 is
'Second line, where there is one';
comment on column lake.data.house.lobbying_disclosures.registrations.registrant_city is
'City of that address';
comment on column lake.data.house.lobbying_disclosures.registrations.registrant_state_code is
'State code, or a Canadian province''s; null for most places abroad';
comment on column lake.data.house.lobbying_disclosures.registrations.registrant_zip is
'ZIP code, or the postcode abroad';
comment on column lake.data.house.lobbying_disclosures.registrations.registrant_zip_ext is
'The four digits after the ZIP code';
comment on column lake.data.house.lobbying_disclosures.registrations.registrant_country is
'Three-letter code, some not ISO''s: SUI is Switzerland';
comment on column lake.data.house.lobbying_disclosures.registrations.registrant_principal_city is
'City of the main office, where it is another';
comment on column lake.data.house.lobbying_disclosures.registrations.registrant_principal_state_code is
'State of the main office, where it is another';
comment on column lake.data.house.lobbying_disclosures.registrations.registrant_principal_zip is
'ZIP code of the main office, where it is another';
comment on column lake.data.house.lobbying_disclosures.registrations.registrant_principal_zip_ext is
'The four digits after that ZIP code';
comment on column lake.data.house.lobbying_disclosures.registrations.registrant_principal_country is
'Country of the main office, where it is another';
comment on column lake.data.house.lobbying_disclosures.registrations.contact_prefix is
'Of the contact; the House leaves contacts out of nearly all files';
comment on column lake.data.house.lobbying_disclosures.registrations.contact_name is
'Withheld by the House: null in nearly all files';
comment on column lake.data.house.lobbying_disclosures.registrations.contact_phone is
'Telephone of the contact; null in nearly all files';
comment on column lake.data.house.lobbying_disclosures.registrations.contact_intl_phone is
'Telephone abroad; null in nearly all files';
comment on column lake.data.house.lobbying_disclosures.registrations.contact_email is
'E-mail of the contact; null in nearly all files';
comment on column lake.data.house.lobbying_disclosures.registrations.signer_name is
'Who signed, often with a title: Jane Doe, Partner';
comment on column lake.data.house.lobbying_disclosures.registrations.signer_email is
'E-mail of who signed; null in nearly all files';
comment on column lake.data.house.lobbying_disclosures.registrations.absent_fields is
'Null fields not in the file: of a person, given but withheld; else not asked';
comment on column lake.data.house.lobbying_disclosures.registrations.has_convictions is
'Whether it lists a lobbyist''s conviction; null where not asked or not said';
comment on column lake.data.house.lobbying_disclosures.registrations.is_imported is
'The file''s imported mark, which the House does not explain';
comment on column lake.data.house.lobbying_disclosures.registrations.pages is
'Pages of the filing';
comment on column lake.data.house.lobbying_disclosures.registrations.xml_error is
'Why the file is no valid XML; it was read without the character named';
comment on column lake.data.house.lobbying_disclosures.registrations.misnamed_elements is
'Paths of list items the file misnames, kept in place: alis[2]; mostly empty';
comment on column lake.data.house.lobbying_disclosures.registrations.source_file is
'ZIP it came in; joins source_files';
comment on column lake.data.house.lobbying_disclosures.registrations.dd_effective_date is
'Day signed, or the day of the filing''s file if that is earlier';
comment on column lake.data.house.lobbying_disclosures.registrations.dd_as_at_date is
'When the House last wrote the filing''s file';
comment on column lake.data.house.lobbying_disclosures.registrations.dd_sourced_at is
'Start of the scrape that landed it';

create table lake.data.house.lobbying_disclosures.reports (
    filing_id varchar not null,
    house_document_id bigint not null,
    house_id varchar,
    senate_id varchar,
    registrant_house_id varchar,
    registrant_id bigint not null,
    client_senate_id varchar,
    registrant_name varchar not null,
    client_name varchar not null,
    report_year bigint not null,
    report_period varchar not null,
    report_quarter bigint,
    period_start date not null,
    period_end date not null,
    filing_type_code varchar not null,
    filing_type_name varchar not null,
    filing_type_as_published varchar not null,
    is_amendment boolean not null,
    is_termination boolean not null,
    version_no bigint not null,
    is_latest boolean not null,
    replaced_by_filing_id varchar,
    termination_date date,
    termination_date_text varchar,
    is_no_activity boolean not null,
    income_usd double,
    expenses_usd double,
    expenses_method_code varchar,
    expenses_method_name varchar,
    filing_date date,
    signed_at timestamp,
    is_self_lobbying boolean,
    is_client_government_entity boolean,
    is_registrant_address_changed boolean,
    new_client_address varchar,
    new_client_city varchar,
    new_client_state_code varchar,
    new_client_zip varchar,
    new_client_zip_ext varchar,
    new_client_country varchar,
    new_client_principal_city varchar,
    new_client_principal_state_code varchar,
    new_client_principal_zip varchar,
    new_client_principal_zip_ext varchar,
    new_client_principal_country varchar,
    new_client_description varchar,
    new_affiliated_url varchar,
    removed_issue_area_codes varchar[] not null,
    removed_issue_area_names varchar[] not null,
    registrant_organization_name varchar,
    registrant_prefix varchar,
    registrant_first_name varchar,
    registrant_last_name varchar,
    registrant_address1 varchar,
    registrant_address2 varchar,
    registrant_city varchar,
    registrant_state_code varchar,
    registrant_zip varchar,
    registrant_zip_ext varchar,
    registrant_country varchar,
    registrant_principal_city varchar,
    registrant_principal_state_code varchar,
    registrant_principal_zip varchar,
    registrant_principal_zip_ext varchar,
    registrant_principal_country varchar,
    contact_prefix varchar,
    contact_name varchar,
    contact_phone varchar,
    contact_intl_phone varchar,
    contact_email varchar,
    signer_name varchar,
    signer_email varchar,
    absent_fields varchar[] not null,
    has_convictions boolean,
    is_imported boolean,
    pages bigint,
    xml_error varchar,
    misnamed_elements varchar[] not null,
    source_file varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on table lake.data.house.lobbying_disclosures.reports is
'What lobbying for a client cost in a period (LD-2)

One row per filing; filter is_latest, or an amended period counts twice
income_usd is a firm''s fee, expenses_usd an organisation''s own spending
Both null with is_no_activity false: under the form''s threshold
Never add the two: a firm''s fee is in its client''s expenses too
Complete from 2012 Q4 but for 2025 Q2, which is not offered';
comment on column lake.data.house.lobbying_disclosures.reports.filing_id is
'Key: its ZIP and its number there, 2013_4thQuarter/300622704';
comment on column lake.data.house.lobbying_disclosures.reports.house_document_id is
'The House''s number, higher the later; 20 are on two filings';
comment on column lake.data.house.lobbying_disclosures.reports.house_id is
'Registrant (5 digits) and client (4), as filed; a few lack the client';
comment on column lake.data.house.lobbying_disclosures.reports.senate_id is
'Registrant - client in the Senate''s system, as filed; can have a stray blank';
comment on column lake.data.house.lobbying_disclosures.reports.registrant_house_id is
'Registrant''s part of house_id; joins contribution_reports';
comment on column lake.data.house.lobbying_disclosures.reports.registrant_id is
'Registrant''s number at LDA.gov; joins senate.lobbying_disclosures';
comment on column lake.data.house.lobbying_disclosures.reports.client_senate_id is
'Client''s part of senate_id; null where it has none, as on most LD-1';
comment on column lake.data.house.lobbying_disclosures.reports.registrant_name is
'Who lobbies: the organisation, or the person where there is none';
comment on column lake.data.house.lobbying_disclosures.reports.client_name is
'For whom; the registrant itself where is_self_lobbying';
comment on column lake.data.house.lobbying_disclosures.reports.report_year is
'Year reported on';
comment on column lake.data.house.lobbying_disclosures.reports.report_period is
'Q1 to Q4; H1 and H2, half-years, to 2007';
comment on column lake.data.house.lobbying_disclosures.reports.report_quarter is
'1 to 4; null for a half-year';
comment on column lake.data.house.lobbying_disclosures.reports.period_start is
'First day of the period';
comment on column lake.data.house.lobbying_disclosures.reports.period_end is
'Last day of the period';
comment on column lake.data.house.lobbying_disclosures.reports.filing_type_code is
'LDA.gov''s code: Q1, 1A, 1T, 1@; then Y where there was no activity';
comment on column lake.data.house.lobbying_disclosures.reports.filing_type_name is
'The same in LDA.gov''s words: 1st Quarter - Report';
comment on column lake.data.house.lobbying_disclosures.reports.filing_type_as_published is
'The House''s code: filing_type_code without that Y';
comment on column lake.data.house.lobbying_disclosures.reports.is_amendment is
'Whether it amends an earlier report of the period';
comment on column lake.data.house.lobbying_disclosures.reports.is_termination is
'Whether it says that the lobbying for the client has ended';
comment on column lake.data.house.lobbying_disclosures.reports.version_no is
'1 is the first filing of the client''s period in the lake, then 2, 3';
comment on column lake.data.house.lobbying_disclosures.reports.is_latest is
'Last filed of the client''s period: filter it, or count twice';
comment on column lake.data.house.lobbying_disclosures.reports.replaced_by_filing_id is
'The next filing of the client''s period; null on the last';
comment on column lake.data.house.lobbying_disclosures.reports.termination_date is
'Day the lobbying ended, as typed; null on others than terminations';
comment on column lake.data.house.lobbying_disclosures.reports.termination_date_text is
'termination_date as typed';
comment on column lake.data.house.lobbying_disclosures.reports.is_no_activity is
'Whether the box for no lobbying in the period is ticked';
comment on column lake.data.house.lobbying_disclosures.reports.income_usd is
'Dollars from the client, to the nearest 10,000 by the form; can be null';
comment on column lake.data.house.lobbying_disclosures.reports.expenses_usd is
'Dollars spent by a registrant that lobbies for itself; can be null';
comment on column lake.data.house.lobbying_disclosures.reports.expenses_method_code is
'How expenses were counted: A, B, C; N/A on a few';
comment on column lake.data.house.lobbying_disclosures.reports.expenses_method_name is
'That method in words: LDA definitions, or a tax code section';
comment on column lake.data.house.lobbying_disclosures.reports.filing_date is
'Day signed and sent, which can be years after the period';
comment on column lake.data.house.lobbying_disclosures.reports.signed_at is
'New York time signed and sent; null on filings that give the day alone';
comment on column lake.data.house.lobbying_disclosures.reports.is_self_lobbying is
'Whether the registrant lobbies for itself; null where not said';
comment on column lake.data.house.lobbying_disclosures.reports.is_client_government_entity is
'Whether the client is a state or local government or its body';
comment on column lake.data.house.lobbying_disclosures.reports.is_registrant_address_changed is
'Whether the address is said to be another than before';
comment on column lake.data.house.lobbying_disclosures.reports.new_client_address is
'Changes the registration: the client''s new address';
comment on column lake.data.house.lobbying_disclosures.reports.new_client_city is
'City of that address';
comment on column lake.data.house.lobbying_disclosures.reports.new_client_state_code is
'State of that address';
comment on column lake.data.house.lobbying_disclosures.reports.new_client_zip is
'ZIP code or postcode of that address';
comment on column lake.data.house.lobbying_disclosures.reports.new_client_zip_ext is
'The four digits after that ZIP code';
comment on column lake.data.house.lobbying_disclosures.reports.new_client_country is
'Country of that address, a three-letter code';
comment on column lake.data.house.lobbying_disclosures.reports.new_client_principal_city is
'City of its main place of business, where it is another';
comment on column lake.data.house.lobbying_disclosures.reports.new_client_principal_state_code is
'State of its main place of business, where it is another';
comment on column lake.data.house.lobbying_disclosures.reports.new_client_principal_zip is
'ZIP code of its main place of business';
comment on column lake.data.house.lobbying_disclosures.reports.new_client_principal_zip_ext is
'The four digits after that ZIP code';
comment on column lake.data.house.lobbying_disclosures.reports.new_client_principal_country is
'Country of its main place of business, where it is another';
comment on column lake.data.house.lobbying_disclosures.reports.new_client_description is
'Changes the registration: the client''s business';
comment on column lake.data.house.lobbying_disclosures.reports.new_affiliated_url is
'Changes the registration: page listing affiliated organisations';
comment on column lake.data.house.lobbying_disclosures.reports.removed_issue_area_codes is
'Changes the registration: issue areas no longer lobbied on';
comment on column lake.data.house.lobbying_disclosures.reports.removed_issue_area_names is
'removed_issue_area_codes in words, in the same order';
comment on column lake.data.house.lobbying_disclosures.reports.registrant_organization_name is
'The organisation; null for a person who registers alone';
comment on column lake.data.house.lobbying_disclosures.reports.registrant_prefix is
'Mr., Ms. and so on, of a person who registers alone';
comment on column lake.data.house.lobbying_disclosures.reports.registrant_first_name is
'First name of a person who registers alone';
comment on column lake.data.house.lobbying_disclosures.reports.registrant_last_name is
'Last name of a person who registers alone';
comment on column lake.data.house.lobbying_disclosures.reports.registrant_address1 is
'First line of the registrant''s address';
comment on column lake.data.house.lobbying_disclosures.reports.registrant_address2 is
'Second line, where there is one';
comment on column lake.data.house.lobbying_disclosures.reports.registrant_city is
'City of that address';
comment on column lake.data.house.lobbying_disclosures.reports.registrant_state_code is
'State code, or a Canadian province''s; null for most places abroad';
comment on column lake.data.house.lobbying_disclosures.reports.registrant_zip is
'ZIP code, or the postcode abroad';
comment on column lake.data.house.lobbying_disclosures.reports.registrant_zip_ext is
'The four digits after the ZIP code';
comment on column lake.data.house.lobbying_disclosures.reports.registrant_country is
'Three-letter code, some not ISO''s: SUI is Switzerland';
comment on column lake.data.house.lobbying_disclosures.reports.registrant_principal_city is
'City of the main office, where it is another';
comment on column lake.data.house.lobbying_disclosures.reports.registrant_principal_state_code is
'State of the main office, where it is another';
comment on column lake.data.house.lobbying_disclosures.reports.registrant_principal_zip is
'ZIP code of the main office, where it is another';
comment on column lake.data.house.lobbying_disclosures.reports.registrant_principal_zip_ext is
'The four digits after that ZIP code';
comment on column lake.data.house.lobbying_disclosures.reports.registrant_principal_country is
'Country of the main office, where it is another';
comment on column lake.data.house.lobbying_disclosures.reports.contact_prefix is
'Of the contact; the House leaves contacts out of nearly all files';
comment on column lake.data.house.lobbying_disclosures.reports.contact_name is
'Withheld by the House: null in nearly all files';
comment on column lake.data.house.lobbying_disclosures.reports.contact_phone is
'Telephone of the contact; null in nearly all files';
comment on column lake.data.house.lobbying_disclosures.reports.contact_intl_phone is
'Telephone abroad; null in nearly all files';
comment on column lake.data.house.lobbying_disclosures.reports.contact_email is
'E-mail of the contact; null in nearly all files';
comment on column lake.data.house.lobbying_disclosures.reports.signer_name is
'Who signed, often with a title: Jane Doe, Partner';
comment on column lake.data.house.lobbying_disclosures.reports.signer_email is
'E-mail of who signed; null in nearly all files';
comment on column lake.data.house.lobbying_disclosures.reports.absent_fields is
'Null fields not in the file: of a person, given but withheld; else not asked';
comment on column lake.data.house.lobbying_disclosures.reports.has_convictions is
'Whether it lists a lobbyist''s conviction; null where not asked or not said';
comment on column lake.data.house.lobbying_disclosures.reports.is_imported is
'The file''s imported mark, which the House does not explain';
comment on column lake.data.house.lobbying_disclosures.reports.pages is
'Pages of the filing';
comment on column lake.data.house.lobbying_disclosures.reports.xml_error is
'Why the file is no valid XML; it was read without the character named';
comment on column lake.data.house.lobbying_disclosures.reports.misnamed_elements is
'Paths of list items the file misnames, kept in place: alis[2]; mostly empty';
comment on column lake.data.house.lobbying_disclosures.reports.source_file is
'ZIP it came in; joins source_files';
comment on column lake.data.house.lobbying_disclosures.reports.dd_effective_date is
'Day signed, or the day of the filing''s file if that is earlier';
comment on column lake.data.house.lobbying_disclosures.reports.dd_as_at_date is
'When the House last wrote the filing''s file';
comment on column lake.data.house.lobbying_disclosures.reports.dd_sourced_at is
'Start of the scrape that landed it';

create table lake.data.house.lobbying_disclosures.activities (
    filing_id varchar not null,
    activity_no bigint not null,
    house_id varchar,
    registrant_name varchar not null,
    client_name varchar not null,
    report_year bigint not null,
    report_period varchar not null,
    is_latest boolean not null,
    issue_area_code varchar,
    issue_area_name varchar,
    specific_issues varchar,
    specific_issues_texts varchar[] not null,
    is_house_contacted boolean not null,
    is_senate_contacted boolean not null,
    government_entities bigint not null,
    lobbyists bigint not null,
    foreign_entity_interest varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on table lake.data.house.lobbying_disclosures.activities is
'What was lobbied on, issue area by issue area (LD-2)

One row per report and issue area; filter is_latest
Search specific_issues for a bill or a subject, in the filer''s words
Money is per report, never per issue: do not join it here and sum
A report with no lobbying has no row';
comment on column lake.data.house.lobbying_disclosures.activities.filing_id is
'The report; joins reports';
comment on column lake.data.house.lobbying_disclosures.activities.activity_no is
'Key with filing_id: its place on the report';
comment on column lake.data.house.lobbying_disclosures.activities.house_id is
'Registrant and client, as on the filing; joins registrations and reports';
comment on column lake.data.house.lobbying_disclosures.activities.registrant_name is
'Who lobbies, as on the filing';
comment on column lake.data.house.lobbying_disclosures.activities.client_name is
'For whom, as on the filing';
comment on column lake.data.house.lobbying_disclosures.activities.report_year is
'Year the filing is about';
comment on column lake.data.house.lobbying_disclosures.activities.report_period is
'Q1 to Q4, or H1 and H2 to 2007';
comment on column lake.data.house.lobbying_disclosures.activities.is_latest is
'False where a later filing replaced this one: filter it, or count twice';
comment on column lake.data.house.lobbying_disclosures.activities.issue_area_code is
'Area of the issue, three letters: TAX, HCR';
comment on column lake.data.house.lobbying_disclosures.activities.issue_area_name is
'issue_area_code in words';
comment on column lake.data.house.lobbying_disclosures.activities.specific_issues is
'Bills and subjects, as typed; several texts have a blank line between';
comment on column lake.data.house.lobbying_disclosures.activities.specific_issues_texts is
'Its texts one by one where there are several; else empty';
comment on column lake.data.house.lobbying_disclosures.activities.is_house_contacted is
'Whether the House is among the bodies contacted';
comment on column lake.data.house.lobbying_disclosures.activities.is_senate_contacted is
'Whether the Senate is among the bodies contacted';
comment on column lake.data.house.lobbying_disclosures.activities.government_entities is
'Rows of it in activity_government_entities';
comment on column lake.data.house.lobbying_disclosures.activities.lobbyists is
'Lobbyists it names in activity_lobbyists';
comment on column lake.data.house.lobbying_disclosures.activities.foreign_entity_interest is
'Interest of a foreign entity in the issue, as typed';
comment on column lake.data.house.lobbying_disclosures.activities.dd_effective_date is
'Day signed, or the day of the filing''s file if that is earlier';
comment on column lake.data.house.lobbying_disclosures.activities.dd_as_at_date is
'When the House last wrote the filing''s file';
comment on column lake.data.house.lobbying_disclosures.activities.dd_sourced_at is
'Start of the scrape that landed it';

create table lake.data.house.lobbying_disclosures.activity_lobbyists (
    filing_id varchar not null,
    activity_no bigint not null,
    lobbyist_no bigint not null,
    house_id varchar,
    registrant_name varchar not null,
    client_name varchar not null,
    report_year bigint not null,
    report_period varchar not null,
    is_latest boolean not null,
    issue_area_code varchar,
    lobbyist_name varchar,
    lobbyist_first_name varchar,
    lobbyist_last_name varchar,
    lobbyist_suffix varchar,
    covered_position varchar,
    is_new boolean,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on table lake.data.house.lobbying_disclosures.activity_lobbyists is
'Who lobbied on which issue, and their former public office

One row per lobbyist, issue area and report; filter is_latest
Lobbyists have no ID: count distinct names within a registrant
covered_position is asked for once, when first listed, so often null';
comment on column lake.data.house.lobbying_disclosures.activity_lobbyists.filing_id is
'The report; joins reports';
comment on column lake.data.house.lobbying_disclosures.activity_lobbyists.activity_no is
'Place on the report; joins activities';
comment on column lake.data.house.lobbying_disclosures.activity_lobbyists.lobbyist_no is
'Key with the two before: the line of the form';
comment on column lake.data.house.lobbying_disclosures.activity_lobbyists.house_id is
'Registrant and client, as on the filing; joins registrations and reports';
comment on column lake.data.house.lobbying_disclosures.activity_lobbyists.registrant_name is
'Who lobbies, as on the filing';
comment on column lake.data.house.lobbying_disclosures.activity_lobbyists.client_name is
'For whom, as on the filing';
comment on column lake.data.house.lobbying_disclosures.activity_lobbyists.report_year is
'Year the filing is about';
comment on column lake.data.house.lobbying_disclosures.activity_lobbyists.report_period is
'Q1 to Q4, or H1 and H2 to 2007';
comment on column lake.data.house.lobbying_disclosures.activity_lobbyists.is_latest is
'False where a later filing replaced this one: filter it, or count twice';
comment on column lake.data.house.lobbying_disclosures.activity_lobbyists.issue_area_code is
'Area of the issue, three letters: TAX, HCR';
comment on column lake.data.house.lobbying_disclosures.activity_lobbyists.lobbyist_name is
'First name, last name and suffix; null on a line that has a position alone';
comment on column lake.data.house.lobbying_disclosures.activity_lobbyists.lobbyist_first_name is
'As filed';
comment on column lake.data.house.lobbying_disclosures.activity_lobbyists.lobbyist_last_name is
'As filed';
comment on column lake.data.house.lobbying_disclosures.activity_lobbyists.lobbyist_suffix is
'As filed: Jr., Esq., and now and then a Mr. or Ms.';
comment on column lake.data.house.lobbying_disclosures.activity_lobbyists.covered_position is
'Office held in Congress or the executive in the past 20 years, as typed';
comment on column lake.data.house.lobbying_disclosures.activity_lobbyists.is_new is
'Whether the lobbyist is marked as new to the client; null where not said';
comment on column lake.data.house.lobbying_disclosures.activity_lobbyists.dd_effective_date is
'Day signed, or the day of the filing''s file if that is earlier';
comment on column lake.data.house.lobbying_disclosures.activity_lobbyists.dd_as_at_date is
'When the House last wrote the filing''s file';
comment on column lake.data.house.lobbying_disclosures.activity_lobbyists.dd_sourced_at is
'Start of the scrape that landed it';

create table lake.data.house.lobbying_disclosures.activity_government_entities (
    filing_id varchar not null,
    activity_no bigint not null,
    entity_no bigint not null,
    house_id varchar,
    registrant_name varchar not null,
    client_name varchar not null,
    report_year bigint not null,
    report_period varchar not null,
    is_latest boolean not null,
    issue_area_code varchar,
    entity_code varchar,
    entity_name varchar not null,
    entity_name_as_published varchar not null,
    is_free_text boolean not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on table lake.data.house.lobbying_disclosures.activity_government_entities is
'Which part of government was lobbied on which issue

One row per body, issue area and report; filter is_latest
entity_code and entity_name are LDA.gov''s, as in senate.lobbying_disclosures
The House and the Senate are bodies too, on nearly every issue';
comment on column lake.data.house.lobbying_disclosures.activity_government_entities.filing_id is
'The report; joins reports';
comment on column lake.data.house.lobbying_disclosures.activity_government_entities.activity_no is
'Place on the report; joins activities';
comment on column lake.data.house.lobbying_disclosures.activity_government_entities.entity_no is
'Key with the two before: its place on the filing';
comment on column lake.data.house.lobbying_disclosures.activity_government_entities.house_id is
'Registrant and client, as on the filing; joins registrations and reports';
comment on column lake.data.house.lobbying_disclosures.activity_government_entities.registrant_name is
'Who lobbies, as on the filing';
comment on column lake.data.house.lobbying_disclosures.activity_government_entities.client_name is
'For whom, as on the filing';
comment on column lake.data.house.lobbying_disclosures.activity_government_entities.report_year is
'Year the filing is about';
comment on column lake.data.house.lobbying_disclosures.activity_government_entities.report_period is
'Q1 to Q4, or H1 and H2 to 2007';
comment on column lake.data.house.lobbying_disclosures.activity_government_entities.is_latest is
'False where a later filing replaced this one: filter it, or count twice';
comment on column lake.data.house.lobbying_disclosures.activity_government_entities.issue_area_code is
'Area of the issue, three letters: TAX, HCR';
comment on column lake.data.house.lobbying_disclosures.activity_government_entities.entity_code is
'LDA.gov''s number of the body: 1 the Senate; null where it lists none';
comment on column lake.data.house.lobbying_disclosures.activity_government_entities.entity_name is
'The body in LDA.gov''s words: SENATE, Treasury, Dept of';
comment on column lake.data.house.lobbying_disclosures.activity_government_entities.entity_name_as_published is
'As filed, blanks made single: U.S. SENATE, Treasury - Dept of';
comment on column lake.data.house.lobbying_disclosures.activity_government_entities.is_free_text is
'Whether typed by the filer, and so perhaps several bodies in one';
comment on column lake.data.house.lobbying_disclosures.activity_government_entities.dd_effective_date is
'Day signed, or the day of the filing''s file if that is earlier';
comment on column lake.data.house.lobbying_disclosures.activity_government_entities.dd_as_at_date is
'When the House last wrote the filing''s file';
comment on column lake.data.house.lobbying_disclosures.activity_government_entities.dd_sourced_at is
'Start of the scrape that landed it';

create table lake.data.house.lobbying_disclosures.registration_lobbyists (
    filing_id varchar not null,
    lobbyist_no bigint not null,
    change varchar not null,
    form varchar not null,
    house_id varchar,
    registrant_name varchar not null,
    client_name varchar not null,
    report_year bigint not null,
    report_period varchar,
    is_latest boolean not null,
    lobbyist_name varchar,
    lobbyist_first_name varchar,
    lobbyist_last_name varchar,
    lobbyist_suffix varchar,
    covered_position varchar,
    is_new boolean,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on table lake.data.house.lobbying_disclosures.registration_lobbyists is
'Lobbyists a client''s registration was given, and later lost

One row per lobbyist and filing: change says registered or removed
Those added after LD-1 are in activity_lobbyists, with is_new
Who lobbied in a period is in activity_lobbyists too';
comment on column lake.data.house.lobbying_disclosures.registration_lobbyists.filing_id is
'LD-1 or LD-2; joins registrations or reports, as form says';
comment on column lake.data.house.lobbying_disclosures.registration_lobbyists.lobbyist_no is
'Key with filing_id: the line of the form';
comment on column lake.data.house.lobbying_disclosures.registration_lobbyists.change is
'registered on LD-1; removed by an LD-2';
comment on column lake.data.house.lobbying_disclosures.registration_lobbyists.form is
'LD-1 or LD-2';
comment on column lake.data.house.lobbying_disclosures.registration_lobbyists.house_id is
'Registrant and client, as on the filing; joins registrations and reports';
comment on column lake.data.house.lobbying_disclosures.registration_lobbyists.registrant_name is
'Who lobbies, as on the filing';
comment on column lake.data.house.lobbying_disclosures.registration_lobbyists.client_name is
'For whom, as on the filing';
comment on column lake.data.house.lobbying_disclosures.registration_lobbyists.report_year is
'Year the filing is about';
comment on column lake.data.house.lobbying_disclosures.registration_lobbyists.report_period is
'Q1 to Q4, or H1 and H2 to 2007; null on LD-1, which has no period';
comment on column lake.data.house.lobbying_disclosures.registration_lobbyists.is_latest is
'False where a later filing replaced this one: filter it, or count twice';
comment on column lake.data.house.lobbying_disclosures.registration_lobbyists.lobbyist_name is
'First name, last name and suffix; null on a line that has a position alone';
comment on column lake.data.house.lobbying_disclosures.registration_lobbyists.lobbyist_first_name is
'As filed';
comment on column lake.data.house.lobbying_disclosures.registration_lobbyists.lobbyist_last_name is
'As filed';
comment on column lake.data.house.lobbying_disclosures.registration_lobbyists.lobbyist_suffix is
'As filed: Jr., Esq., and now and then a Mr. or Ms.';
comment on column lake.data.house.lobbying_disclosures.registration_lobbyists.covered_position is
'Office held in Congress or the executive, as typed; null on LD-2';
comment on column lake.data.house.lobbying_disclosures.registration_lobbyists.is_new is
'The form''s mark for a new lobbyist; null on LD-2, or where not said';
comment on column lake.data.house.lobbying_disclosures.registration_lobbyists.dd_effective_date is
'Day signed, or the day of the filing''s file if that is earlier';
comment on column lake.data.house.lobbying_disclosures.registration_lobbyists.dd_as_at_date is
'When the House last wrote the filing''s file';
comment on column lake.data.house.lobbying_disclosures.registration_lobbyists.dd_sourced_at is
'Start of the scrape that landed it';

create table lake.data.house.lobbying_disclosures.affiliated_organizations (
    filing_id varchar not null,
    change varchar not null,
    organization_no bigint not null,
    form varchar not null,
    house_id varchar,
    registrant_name varchar not null,
    client_name varchar not null,
    report_year bigint not null,
    report_period varchar,
    is_latest boolean not null,
    organization_name varchar,
    address1 varchar,
    city varchar,
    state_code varchar,
    zip varchar,
    country varchar,
    principal_city varchar,
    principal_state_code varchar,
    principal_country varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on table lake.data.house.lobbying_disclosures.affiliated_organizations is
'Organisations behind a client: who else pays or directs

One row per organisation and filing
change says registered (LD-1), added or removed (LD-2)
Some clients give a web page instead: affiliated_url';
comment on column lake.data.house.lobbying_disclosures.affiliated_organizations.filing_id is
'LD-1 or LD-2; joins registrations or reports, as form says';
comment on column lake.data.house.lobbying_disclosures.affiliated_organizations.change is
'registered on LD-1; added or removed by an LD-2';
comment on column lake.data.house.lobbying_disclosures.affiliated_organizations.organization_no is
'Key with the two before: the line of the form';
comment on column lake.data.house.lobbying_disclosures.affiliated_organizations.form is
'LD-1 or LD-2';
comment on column lake.data.house.lobbying_disclosures.affiliated_organizations.house_id is
'Registrant and client, as on the filing; joins registrations and reports';
comment on column lake.data.house.lobbying_disclosures.affiliated_organizations.registrant_name is
'Who lobbies, as on the filing';
comment on column lake.data.house.lobbying_disclosures.affiliated_organizations.client_name is
'For whom, as on the filing';
comment on column lake.data.house.lobbying_disclosures.affiliated_organizations.report_year is
'Year the filing is about';
comment on column lake.data.house.lobbying_disclosures.affiliated_organizations.report_period is
'Q1 to Q4, or H1 and H2 to 2007; null on LD-1, which has no period';
comment on column lake.data.house.lobbying_disclosures.affiliated_organizations.is_latest is
'False where a later filing replaced this one: filter it, or count twice';
comment on column lake.data.house.lobbying_disclosures.affiliated_organizations.organization_name is
'As filed';
comment on column lake.data.house.lobbying_disclosures.affiliated_organizations.address1 is
'Its address';
comment on column lake.data.house.lobbying_disclosures.affiliated_organizations.city is
'City of that address';
comment on column lake.data.house.lobbying_disclosures.affiliated_organizations.state_code is
'State code; null for most places abroad';
comment on column lake.data.house.lobbying_disclosures.affiliated_organizations.zip is
'ZIP code or postcode';
comment on column lake.data.house.lobbying_disclosures.affiliated_organizations.country is
'Three-letter code, some not ISO''s';
comment on column lake.data.house.lobbying_disclosures.affiliated_organizations.principal_city is
'City of its main place of business, where it is another';
comment on column lake.data.house.lobbying_disclosures.affiliated_organizations.principal_state_code is
'State of its main place of business, where it is another';
comment on column lake.data.house.lobbying_disclosures.affiliated_organizations.principal_country is
'Country of its main place of business, where it is another';
comment on column lake.data.house.lobbying_disclosures.affiliated_organizations.dd_effective_date is
'Day signed, or the day of the filing''s file if that is earlier';
comment on column lake.data.house.lobbying_disclosures.affiliated_organizations.dd_as_at_date is
'When the House last wrote the filing''s file';
comment on column lake.data.house.lobbying_disclosures.affiliated_organizations.dd_sourced_at is
'Start of the scrape that landed it';

create table lake.data.house.lobbying_disclosures.foreign_entities (
    filing_id varchar not null,
    change varchar not null,
    entity_no bigint not null,
    form varchar not null,
    house_id varchar,
    registrant_name varchar not null,
    client_name varchar not null,
    report_year bigint not null,
    report_period varchar,
    is_latest boolean not null,
    entity_name varchar,
    address varchar,
    city varchar,
    state_code varchar,
    country varchar,
    principal_city varchar,
    principal_state_code varchar,
    principal_country varchar,
    contribution_usd double,
    ownership_percent double,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on table lake.data.house.lobbying_disclosures.foreign_entities is
'Foreign owners and backers of a client

One row per entity and filing
change says registered (LD-1), added or removed (LD-2)
A removed one has only its name';
comment on column lake.data.house.lobbying_disclosures.foreign_entities.filing_id is
'LD-1 or LD-2; joins registrations or reports, as form says';
comment on column lake.data.house.lobbying_disclosures.foreign_entities.change is
'registered on LD-1; added or removed by an LD-2';
comment on column lake.data.house.lobbying_disclosures.foreign_entities.entity_no is
'Key with the two before: the line of the form';
comment on column lake.data.house.lobbying_disclosures.foreign_entities.form is
'LD-1 or LD-2';
comment on column lake.data.house.lobbying_disclosures.foreign_entities.house_id is
'Registrant and client, as on the filing; joins registrations and reports';
comment on column lake.data.house.lobbying_disclosures.foreign_entities.registrant_name is
'Who lobbies, as on the filing';
comment on column lake.data.house.lobbying_disclosures.foreign_entities.client_name is
'For whom, as on the filing';
comment on column lake.data.house.lobbying_disclosures.foreign_entities.report_year is
'Year the filing is about';
comment on column lake.data.house.lobbying_disclosures.foreign_entities.report_period is
'Q1 to Q4, or H1 and H2 to 2007; null on LD-1, which has no period';
comment on column lake.data.house.lobbying_disclosures.foreign_entities.is_latest is
'False where a later filing replaced this one: filter it, or count twice';
comment on column lake.data.house.lobbying_disclosures.foreign_entities.entity_name is
'As filed';
comment on column lake.data.house.lobbying_disclosures.foreign_entities.address is
'Its address';
comment on column lake.data.house.lobbying_disclosures.foreign_entities.city is
'City of that address';
comment on column lake.data.house.lobbying_disclosures.foreign_entities.state_code is
'State code; null for most places abroad';
comment on column lake.data.house.lobbying_disclosures.foreign_entities.country is
'Three-letter code, some not ISO''s';
comment on column lake.data.house.lobbying_disclosures.foreign_entities.principal_city is
'City of its main place of business, where it is another';
comment on column lake.data.house.lobbying_disclosures.foreign_entities.principal_state_code is
'State of its main place of business, where it is another';
comment on column lake.data.house.lobbying_disclosures.foreign_entities.principal_country is
'Country of its main place of business, where it is another';
comment on column lake.data.house.lobbying_disclosures.foreign_entities.contribution_usd is
'Dollars given towards the lobbying, as filed';
comment on column lake.data.house.lobbying_disclosures.foreign_entities.ownership_percent is
'Its share of the client, 0 to 100';
comment on column lake.data.house.lobbying_disclosures.foreign_entities.dd_effective_date is
'Day signed, or the day of the filing''s file if that is earlier';
comment on column lake.data.house.lobbying_disclosures.foreign_entities.dd_as_at_date is
'When the House last wrote the filing''s file';
comment on column lake.data.house.lobbying_disclosures.foreign_entities.dd_sourced_at is
'Start of the scrape that landed it';

create table lake.data.house.lobbying_disclosures.convictions (
    filing_id varchar not null,
    conviction_no bigint not null,
    form varchar not null,
    house_id varchar,
    registrant_name varchar not null,
    client_name varchar not null,
    report_year bigint not null,
    report_period varchar,
    is_latest boolean not null,
    lobbyist_name varchar,
    conviction_date date,
    conviction_date_text varchar,
    conviction_description varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on table lake.data.house.lobbying_disclosures.convictions is
'Lobbyists convicted of bribery, fraud and the like

One row per conviction and filing: a lobbyist''s is on every report
Count distinct names and dates, not rows
Asked for since the JACK Act; none before';
comment on column lake.data.house.lobbying_disclosures.convictions.filing_id is
'LD-1 or LD-2; joins registrations or reports, as form says';
comment on column lake.data.house.lobbying_disclosures.convictions.conviction_no is
'Key with filing_id: its place on the filing';
comment on column lake.data.house.lobbying_disclosures.convictions.form is
'LD-1 or LD-2';
comment on column lake.data.house.lobbying_disclosures.convictions.house_id is
'Registrant and client, as on the filing; joins registrations and reports';
comment on column lake.data.house.lobbying_disclosures.convictions.registrant_name is
'Who lobbies, as on the filing';
comment on column lake.data.house.lobbying_disclosures.convictions.client_name is
'For whom, as on the filing';
comment on column lake.data.house.lobbying_disclosures.convictions.report_year is
'Year the filing is about';
comment on column lake.data.house.lobbying_disclosures.convictions.report_period is
'Q1 to Q4, or H1 and H2 to 2007; null on LD-1, which has no period';
comment on column lake.data.house.lobbying_disclosures.convictions.is_latest is
'False where a later filing replaced this one: filter it, or count twice';
comment on column lake.data.house.lobbying_disclosures.convictions.lobbyist_name is
'As filed';
comment on column lake.data.house.lobbying_disclosures.convictions.conviction_date is
'Null where none is stated';
comment on column lake.data.house.lobbying_disclosures.convictions.conviction_date_text is
'conviction_date as typed';
comment on column lake.data.house.lobbying_disclosures.convictions.conviction_description is
'The offence, as typed';
comment on column lake.data.house.lobbying_disclosures.convictions.dd_effective_date is
'Day signed, or the day of the filing''s file if that is earlier';
comment on column lake.data.house.lobbying_disclosures.convictions.dd_as_at_date is
'When the House last wrote the filing''s file';
comment on column lake.data.house.lobbying_disclosures.convictions.dd_sourced_at is
'Start of the scrape that landed it';

create table lake.data.house.lobbying_disclosures.contribution_reports (
    filing_id varchar not null,
    house_document_id bigint not null,
    filer_type_code varchar not null,
    filer_type_name varchar not null,
    filer_type_as_published varchar not null,
    registrant_house_id varchar,
    registrant_id bigint,
    registrant_name varchar not null,
    lobbyist_name varchar,
    report_year bigint not null,
    report_period varchar not null,
    period_start date not null,
    period_end date not null,
    filing_type_code varchar not null,
    filing_type_name varchar not null,
    filing_type_as_published varchar not null,
    is_amendment boolean not null,
    version_no bigint not null,
    is_latest boolean not null,
    replaced_by_filing_id varchar,
    is_no_contributions boolean,
    pac_names varchar[] not null,
    filer_comments varchar,
    is_certified boolean,
    filing_date date,
    signed_at timestamp,
    lobbyist_prefix varchar,
    lobbyist_first_name varchar,
    lobbyist_middle_name varchar,
    lobbyist_last_name varchar,
    lobbyist_suffix varchar,
    lobbyist_house_id varchar,
    address1 varchar,
    address2 varchar,
    city varchar,
    state_code varchar,
    zip varchar,
    zip_ext varchar,
    country varchar,
    contact_prefix varchar,
    contact_name varchar,
    contact_phone varchar,
    contact_email varchar,
    absent_fields varchar[] not null,
    xml_error varchar,
    misnamed_elements varchar[] not null,
    source_file varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on table lake.data.house.lobbying_disclosures.contribution_reports is
'Half-yearly reports of political giving (LD-203)

One row per filing, by a registrant or by one of its lobbyists
Filter is_latest, or an amended half-year counts twice
What was given is in contributions; most reports have none
From 2008';
comment on column lake.data.house.lobbying_disclosures.contribution_reports.filing_id is
'Key: its ZIP and its number there, 2013_4thQuarter/300622704';
comment on column lake.data.house.lobbying_disclosures.contribution_reports.house_document_id is
'The House''s number, higher the later; 20 are on two filings';
comment on column lake.data.house.lobbying_disclosures.contribution_reports.filer_type_code is
'organization (the registrant) or lobbyist (one of its people)';
comment on column lake.data.house.lobbying_disclosures.contribution_reports.filer_type_name is
'The same in LDA.gov''s words: Registrant, Lobbyist';
comment on column lake.data.house.lobbying_disclosures.contribution_reports.filer_type_as_published is
'The House''s letter: O an organization, L a lobbyist';
comment on column lake.data.house.lobbying_disclosures.contribution_reports.registrant_house_id is
'The registrant; joins registrations and reports';
comment on column lake.data.house.lobbying_disclosures.contribution_reports.registrant_id is
'Registrant''s number at LDA.gov; joins senate.lobbying_disclosures';
comment on column lake.data.house.lobbying_disclosures.contribution_reports.registrant_name is
'The registrant, a lobbyist''s employer';
comment on column lake.data.house.lobbying_disclosures.contribution_reports.lobbyist_name is
'First, middle and last name and suffix; null for a registrant''s own';
comment on column lake.data.house.lobbying_disclosures.contribution_reports.report_year is
'Year reported on';
comment on column lake.data.house.lobbying_disclosures.contribution_reports.report_period is
'H1 or H2';
comment on column lake.data.house.lobbying_disclosures.contribution_reports.period_start is
'First day of the half-year';
comment on column lake.data.house.lobbying_disclosures.contribution_reports.period_end is
'Last day of the half-year';
comment on column lake.data.house.lobbying_disclosures.contribution_reports.filing_type_code is
'LDA.gov''s code: MM mid-year, YY year-end; MA and YA amend them';
comment on column lake.data.house.lobbying_disclosures.contribution_reports.filing_type_name is
'The same in LDA.gov''s words: Mid-Year Report';
comment on column lake.data.house.lobbying_disclosures.contribution_reports.filing_type_as_published is
'The House''s code: MM or YY, of an amendment too';
comment on column lake.data.house.lobbying_disclosures.contribution_reports.is_amendment is
'Whether it amends an earlier report';
comment on column lake.data.house.lobbying_disclosures.contribution_reports.version_no is
'1 is the first filing of the filer''s half-year in the lake, then 2, 3';
comment on column lake.data.house.lobbying_disclosures.contribution_reports.is_latest is
'Last filed of the filer''s half-year: filter it, or count twice';
comment on column lake.data.house.lobbying_disclosures.contribution_reports.replaced_by_filing_id is
'The next filing of the filer''s half-year; null on the last';
comment on column lake.data.house.lobbying_disclosures.contribution_reports.is_no_contributions is
'Whether the box for no contributions is ticked; null where not said';
comment on column lake.data.house.lobbying_disclosures.contribution_reports.pac_names is
'Political committees the filer set up or controls, as typed';
comment on column lake.data.house.lobbying_disclosures.contribution_reports.filer_comments is
'As typed, often a correction or a late reason';
comment on column lake.data.house.lobbying_disclosures.contribution_reports.is_certified is
'Whether the filer certifies to know and keep the gift rules';
comment on column lake.data.house.lobbying_disclosures.contribution_reports.filing_date is
'Day signed and sent, which can be years after the period';
comment on column lake.data.house.lobbying_disclosures.contribution_reports.signed_at is
'New York time signed and sent; null on filings that give the day alone';
comment on column lake.data.house.lobbying_disclosures.contribution_reports.lobbyist_prefix is
'Mr., Ms. and so on';
comment on column lake.data.house.lobbying_disclosures.contribution_reports.lobbyist_first_name is
'As filed';
comment on column lake.data.house.lobbying_disclosures.contribution_reports.lobbyist_middle_name is
'As filed';
comment on column lake.data.house.lobbying_disclosures.contribution_reports.lobbyist_last_name is
'As filed';
comment on column lake.data.house.lobbying_disclosures.contribution_reports.lobbyist_suffix is
'As filed';
comment on column lake.data.house.lobbying_disclosures.contribution_reports.lobbyist_house_id is
'The House''s ID of the lobbyist; null in nearly all files';
comment on column lake.data.house.lobbying_disclosures.contribution_reports.address1 is
'Of the filer; the House leaves addresses out of nearly all files';
comment on column lake.data.house.lobbying_disclosures.contribution_reports.address2 is
'Second line; null in nearly all files';
comment on column lake.data.house.lobbying_disclosures.contribution_reports.city is
'Null in nearly all files';
comment on column lake.data.house.lobbying_disclosures.contribution_reports.state_code is
'Null in nearly all files';
comment on column lake.data.house.lobbying_disclosures.contribution_reports.zip is
'Null in nearly all files';
comment on column lake.data.house.lobbying_disclosures.contribution_reports.zip_ext is
'Null in nearly all files';
comment on column lake.data.house.lobbying_disclosures.contribution_reports.country is
'Null in nearly all files';
comment on column lake.data.house.lobbying_disclosures.contribution_reports.contact_prefix is
'Null in nearly all files';
comment on column lake.data.house.lobbying_disclosures.contribution_reports.contact_name is
'Contact of a registrant; null for a lobbyist';
comment on column lake.data.house.lobbying_disclosures.contribution_reports.contact_phone is
'Null in nearly all files';
comment on column lake.data.house.lobbying_disclosures.contribution_reports.contact_email is
'Null in nearly all files';
comment on column lake.data.house.lobbying_disclosures.contribution_reports.absent_fields is
'Null fields not in the file: of a person, given but withheld; else not asked';
comment on column lake.data.house.lobbying_disclosures.contribution_reports.xml_error is
'Why the file is no valid XML; it was read without the character named';
comment on column lake.data.house.lobbying_disclosures.contribution_reports.misnamed_elements is
'Paths of list items the file misnames, kept in place: alis[2]; mostly empty';
comment on column lake.data.house.lobbying_disclosures.contribution_reports.source_file is
'ZIP it came in; joins source_files';
comment on column lake.data.house.lobbying_disclosures.contribution_reports.dd_effective_date is
'Day signed, or the day of the filing''s file if that is earlier';
comment on column lake.data.house.lobbying_disclosures.contribution_reports.dd_as_at_date is
'When the House last wrote the filing''s file';
comment on column lake.data.house.lobbying_disclosures.contribution_reports.dd_sourced_at is
'Start of the scrape that landed it';

create table lake.data.house.lobbying_disclosures.contributions (
    filing_id varchar not null,
    contribution_no bigint not null,
    registrant_house_id varchar,
    registrant_name varchar not null,
    filer_type_code varchar not null,
    lobbyist_name varchar,
    report_year bigint not null,
    report_period varchar not null,
    is_latest boolean not null,
    contribution_type_code varchar,
    contribution_type_name varchar,
    contribution_type_as_published varchar,
    contributor_name varchar,
    payee_name varchar,
    honoree_name varchar,
    amount_usd double,
    amount_text varchar,
    contribution_date date,
    contribution_date_text varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on table lake.data.house.lobbying_disclosures.contributions is
'Political gifts by lobbyists and registrants (LD-203)

One row per item; filter is_latest, or an amended one counts twice
One gift can be on several filers'' reports: see clean_tables.md
before summing across filers
Below 200 dollars a half-year and recipient need not be reported';
comment on column lake.data.house.lobbying_disclosures.contributions.filing_id is
'The report; joins contribution_reports';
comment on column lake.data.house.lobbying_disclosures.contributions.contribution_no is
'Key with filing_id: its place on the report';
comment on column lake.data.house.lobbying_disclosures.contributions.registrant_house_id is
'The registrant; joins registrations and reports';
comment on column lake.data.house.lobbying_disclosures.contributions.registrant_name is
'The registrant, a lobbyist''s employer';
comment on column lake.data.house.lobbying_disclosures.contributions.filer_type_code is
'organization, the registrant itself, or lobbyist, one of its people';
comment on column lake.data.house.lobbying_disclosures.contributions.lobbyist_name is
'Who reports it; null for a registrant''s own';
comment on column lake.data.house.lobbying_disclosures.contributions.report_year is
'Year reported on';
comment on column lake.data.house.lobbying_disclosures.contributions.report_period is
'H1 or H2';
comment on column lake.data.house.lobbying_disclosures.contributions.is_latest is
'False where a later filing replaced this one: filter it, or count twice';
comment on column lake.data.house.lobbying_disclosures.contributions.contribution_type_code is
'feca (to a campaign or PAC), he, me, ple or pic, as at LDA.gov';
comment on column lake.data.house.lobbying_disclosures.contributions.contribution_type_name is
'The same in words: FECA, Honorary Expenses, Meeting Expenses';
comment on column lake.data.house.lobbying_disclosures.contributions.contribution_type_as_published is
'The House''s words: Presidential Inaugural Comm is shortened';
comment on column lake.data.house.lobbying_disclosures.contributions.contributor_name is
'Who gave: often Self, or a PAC; as typed';
comment on column lake.data.house.lobbying_disclosures.contributions.payee_name is
'Who was paid, as typed: a committee, seldom spelt alike';
comment on column lake.data.house.lobbying_disclosures.contributions.honoree_name is
'The official or candidate it was for, as typed';
comment on column lake.data.house.lobbying_disclosures.contributions.amount_usd is
'Dollars; below 0 for a refund or a correction; null if no number was typed';
comment on column lake.data.house.lobbying_disclosures.contributions.amount_text is
'amount_usd as typed';
comment on column lake.data.house.lobbying_disclosures.contributions.contribution_date is
'Null if no day was typed; a few are wrong years';
comment on column lake.data.house.lobbying_disclosures.contributions.contribution_date_text is
'contribution_date as typed';
comment on column lake.data.house.lobbying_disclosures.contributions.dd_effective_date is
'Day signed, or the day of the filing''s file if that is earlier';
comment on column lake.data.house.lobbying_disclosures.contributions.dd_as_at_date is
'When the House last wrote the filing''s file';
comment on column lake.data.house.lobbying_disclosures.contributions.dd_sourced_at is
'Start of the scrape that landed it';

create table lake.data.house.lobbying_disclosures.source_files (
    source_file varchar not null,
    forms varchar not null,
    list_row_no integer,
    listed_name varchar,
    landed_name varchar,
    url varchar,
    modified_at timestamptz,
    bytes bigint,
    sha256 varchar,
    contents_sha256 varchar,
    files bigint,
    repaired_files bigint,
    lost_filing_ids varchar[],
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on table lake.data.house.lobbying_disclosures.source_files is
'Which of the House''s ZIPs the filings are from

One row per ZIP the House lists, and per ZIP landed
files 0: it is empty; files null: listed, and not landed yet
sha256 is of the ZIP as sent';
comment on column lake.data.house.lobbying_disclosures.source_files.source_file is
'Key: path below https://disclosurespreview.house.gov/data/';
comment on column lake.data.house.lobbying_disclosures.source_files.forms is
'LD-1 and LD-2, or LD-203';
comment on column lake.data.house.lobbying_disclosures.source_files.list_row_no is
'Place in the House''s list; null if no longer listed';
comment on column lake.data.house.lobbying_disclosures.source_files.listed_name is
'What the list calls it; ends in the New York time of its newest file';
comment on column lake.data.house.lobbying_disclosures.source_files.landed_name is
'What the list called it when it landed';
comment on column lake.data.house.lobbying_disclosures.source_files.url is
'Where it was';
comment on column lake.data.house.lobbying_disclosures.source_files.modified_at is
'When the House last built the ZIP';
comment on column lake.data.house.lobbying_disclosures.source_files.bytes is
'Size of the ZIP';
comment on column lake.data.house.lobbying_disclosures.source_files.sha256 is
'Of the ZIP as sent';
comment on column lake.data.house.lobbying_disclosures.source_files.contents_sha256 is
'Over its files'' names, CRCs, sizes and times';
comment on column lake.data.house.lobbying_disclosures.source_files.files is
'Filings in it, each a row of its form''s table but for lost_filing_ids';
comment on column lake.data.house.lobbying_disclosures.source_files.repaired_files is
'How many of those rows have an xml_error';
comment on column lake.data.house.lobbying_disclosures.source_files.lost_filing_ids is
'Filings whose file is nothing but zero bytes, so that nothing is known';
comment on column lake.data.house.lobbying_disclosures.source_files.dd_effective_date is
'UTC day of dd_as_at_date';
comment on column lake.data.house.lobbying_disclosures.source_files.dd_as_at_date is
'Time of the ZIP''s newest file; when it is empty, when it was built';
comment on column lake.data.house.lobbying_disclosures.source_files.dd_sourced_at is
'Start of the scrape that landed it';

alter table lake.data.house.lobbying_disclosures.registrations set sorted by (filing_id);
alter table lake.data.house.lobbying_disclosures.reports set sorted by (filing_id);
alter table lake.data.house.lobbying_disclosures.activities set sorted by (filing_id, activity_no);
alter table lake.data.house.lobbying_disclosures.activity_lobbyists set sorted by (filing_id, activity_no, lobbyist_no);
alter table lake.data.house.lobbying_disclosures.activity_government_entities set sorted by (filing_id, activity_no, entity_no);
alter table lake.data.house.lobbying_disclosures.registration_lobbyists set sorted by (filing_id, lobbyist_no);
alter table lake.data.house.lobbying_disclosures.affiliated_organizations set sorted by (filing_id, change, organization_no);
alter table lake.data.house.lobbying_disclosures.foreign_entities set sorted by (filing_id, change, entity_no);
alter table lake.data.house.lobbying_disclosures.convictions set sorted by (filing_id, conviction_no);
alter table lake.data.house.lobbying_disclosures.contribution_reports set sorted by (filing_id);
alter table lake.data.house.lobbying_disclosures.contributions set sorted by (filing_id, contribution_no);
alter table lake.data.house.lobbying_disclosures.source_files set sorted by (source_file);
