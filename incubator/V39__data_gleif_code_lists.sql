-- What the codes of data.gleif.golden_copy stand for. dd-clean gleif build code_lists builds each list of
-- raw.gleif.code_lists on its own, the issuers as two tables replaced together. Column comments state the joins.
create schema lake.data.gleif.code_lists;
call lake.set_option('parquet_compression', 'zstd', schema => 'data.gleif.code_lists');

create table lake.data.gleif.code_lists.legal_forms (
    legal_form_code varchar not null,
    name_no bigint not null,
    name varchar,
    transliterated_name varchar,
    language_code varchar,
    abbreviations varchar,
    transliterated_abbreviations varchar,
    country_code varchar,
    country varchar,
    region_code varchar,
    jurisdiction varchar,
    status varchar not null,
    created_date date not null,
    modification varchar,
    modified_date date,
    reason varchar,
    list_version varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
alter table lake.data.gleif.code_lists.legal_forms set sorted by (legal_form_code, name_no);
comment on column lake.data.gleif.code_lists.legal_forms.legal_form_code is
'ISO 20275 (ELF) code; joins lei_entities and roles. 8888 and 9999 are no form';
comment on column lake.data.gleif.code_lists.legal_forms.name_no is
'1 is one row per code: the English name, else the first GLEIF lists';
comment on column lake.data.gleif.code_lists.legal_forms.name is
'The form in language_code, in its own script; null for 8888, 9999';
comment on column lake.data.gleif.code_lists.legal_forms.transliterated_name is
'name in Latin letters (ISO 01-140-10); the same where it has them';
comment on column lake.data.gleif.code_lists.legal_forms.language_code is
'ISO 639-1 language of name, such as fr; null for 8888, 9999';
comment on column lake.data.gleif.code_lists.legal_forms.abbreviations is
'Short forms of name, as sent; several are parted by ;';
comment on column lake.data.gleif.code_lists.legal_forms.transliterated_abbreviations is
'abbreviations in Latin letters, where those are not';
comment on column lake.data.gleif.code_lists.legal_forms.country_code is
'ISO 3166-1 country whose law has the form; null for 8888 and 9999';
comment on column lake.data.gleif.code_lists.legal_forms.country is
'country_code in words, in English';
comment on column lake.data.gleif.code_lists.legal_forms.region_code is
'ISO 3166-2 region whose law has the form; null where it is the country''s';
comment on column lake.data.gleif.code_lists.legal_forms.jurisdiction is
'The region in words; can be there without region_code';
comment on column lake.data.gleif.code_lists.legal_forms.status is
'ACTV, or INAC: no longer to be used, though old LEI records may have it';
comment on column lake.data.gleif.code_lists.legal_forms.created_date is
'Day the code was added to the list';
comment on column lake.data.gleif.code_lists.legal_forms.modification is
'What was last changed in the row, in GLEIF''s words';
comment on column lake.data.gleif.code_lists.legal_forms.modified_date is
'Day of that change';
comment on column lake.data.gleif.code_lists.legal_forms.reason is
'Why; for 8888 and 9999, what the code stands for';
comment on column lake.data.gleif.code_lists.legal_forms.list_version is
'Version of GLEIF''s list, from the name of its file';
comment on column lake.data.gleif.code_lists.legal_forms.dd_effective_date is
'UTC day of dd_as_at_date';
comment on column lake.data.gleif.code_lists.legal_forms.dd_as_at_date is
'When the file was put on GLEIF''s site; the list may be older';
comment on column lake.data.gleif.code_lists.legal_forms.dd_sourced_at is
'Start of the scrape that landed the list';
comment on table lake.data.gleif.code_lists.legal_forms is
'What a legal form code stands for: GmbH, Limited, S.A.

One row per legal_form_code and name; some codes have several names
Join lei_entities with name_no = 1, or an entity counts once per name
Name a form with its place: Limited Liability Company is one code per state';

create table lake.data.gleif.code_lists.roles (
    role_code varchar not null,
    name_no bigint not null,
    name varchar not null,
    transliterated_name varchar not null,
    language_code varchar not null,
    abbreviations varchar,
    transliterated_abbreviations varchar,
    legal_form_code varchar not null,
    legal_form_name varchar not null,
    country_code varchar not null,
    country varchar not null,
    region_code varchar,
    jurisdiction varchar,
    status varchar not null,
    created_date date not null,
    legislation varchar not null,
    list_version varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
alter table lake.data.gleif.code_lists.roles set sorted by (role_code, name_no);
comment on column lake.data.gleif.code_lists.roles.role_code is
'ISO 5009 (OOR) code of a role in a legal form';
comment on column lake.data.gleif.code_lists.roles.name_no is
'1 is one row per code: the English name, else the first GLEIF lists';
comment on column lake.data.gleif.code_lists.roles.name is
'The role in language_code, in its own script';
comment on column lake.data.gleif.code_lists.roles.transliterated_name is
'name in Latin letters (ISO 01-140-10); the same where it has them';
comment on column lake.data.gleif.code_lists.roles.language_code is
'ISO 639-1 language of name, such as fr; but rs for Serbian, not sr';
comment on column lake.data.gleif.code_lists.roles.abbreviations is
'Short forms of name, as sent; several are parted by a comma';
comment on column lake.data.gleif.code_lists.roles.transliterated_abbreviations is
'abbreviations in Latin letters, where those are not';
comment on column lake.data.gleif.code_lists.roles.legal_form_code is
'Form it is a role in; joins legal_forms, which lacks a few of them';
comment on column lake.data.gleif.code_lists.roles.legal_form_name is
'The form in language_code, as this list words it';
comment on column lake.data.gleif.code_lists.roles.country_code is
'ISO 3166-1 country whose law has the role';
comment on column lake.data.gleif.code_lists.roles.country is
'country_code in words, in English';
comment on column lake.data.gleif.code_lists.roles.region_code is
'ISO 3166-2 region whose law has the role; null where it is the country''s';
comment on column lake.data.gleif.code_lists.roles.jurisdiction is
'The region in words; can be there without region_code';
comment on column lake.data.gleif.code_lists.roles.status is
'ACTV, or INAC: no longer to be used';
comment on column lake.data.gleif.code_lists.roles.created_date is
'Day the code was added to the list';
comment on column lake.data.gleif.code_lists.roles.legislation is
'The law the role is from, in language_code';
comment on column lake.data.gleif.code_lists.roles.list_version is
'Version of GLEIF''s list, from the name of its file';
comment on column lake.data.gleif.code_lists.roles.dd_effective_date is
'UTC day of dd_as_at_date';
comment on column lake.data.gleif.code_lists.roles.dd_as_at_date is
'When the file was put on GLEIF''s site; the list may be older';
comment on column lake.data.gleif.code_lists.roles.dd_sourced_at is
'Start of the scrape that landed the list';
comment on table lake.data.gleif.code_lists.roles is
'Which roles a legal form has: director, partner, liquidator

One row per role_code and name; name_no = 1 is one row per code
A director of two forms is two codes: compare roles by name
No LEI record holds a role code: it is for signatures and credentials';

create table lake.data.gleif.code_lists.registration_authorities (
    registration_authority_code varchar not null,
    name varchar,
    register_name varchar,
    register_local_name varchar,
    organisation_name varchar,
    organisation_local_name varchar,
    website varchar,
    country_codes varchar[] not null,
    countries varchar[] not null,
    jurisdictions varchar[] not null,
    comments varchar[] not null,
    list_version varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
alter table lake.data.gleif.code_lists.registration_authorities set sorted by (registration_authority_code);
comment on column lake.data.gleif.code_lists.registration_authorities.registration_authority_code is
'GLEIF''s RA code; joins lei_entities, also by validation_authority_code';
comment on column lake.data.gleif.code_lists.registration_authorities.name is
'The first there is of the four names below; null for the three special codes';
comment on column lake.data.gleif.code_lists.registration_authorities.register_name is
'The register in English';
comment on column lake.data.gleif.code_lists.registration_authorities.register_local_name is
'The register in its own language';
comment on column lake.data.gleif.code_lists.registration_authorities.organisation_name is
'Who keeps the register, in English';
comment on column lake.data.gleif.code_lists.registration_authorities.organisation_local_name is
'Who keeps it, in its own language';
comment on column lake.data.gleif.code_lists.registration_authorities.website is
'As sent; some have no https:// before them';
comment on column lake.data.gleif.code_lists.registration_authorities.country_codes is
'ISO 3166-1 it serves, or EU, UN; in the list''s order; empty for special codes';
comment on column lake.data.gleif.code_lists.registration_authorities.countries is
'country_codes in words, in the same order';
comment on column lake.data.gleif.code_lists.registration_authorities.jurisdictions is
'Region it serves, or the country again; in the order of country_codes';
comment on column lake.data.gleif.code_lists.registration_authorities.comments is
'GLEIF''s remarks; for the special codes, what they stand for';
comment on column lake.data.gleif.code_lists.registration_authorities.list_version is
'Version of GLEIF''s list, from the name of its file';
comment on column lake.data.gleif.code_lists.registration_authorities.dd_effective_date is
'UTC day of dd_as_at_date';
comment on column lake.data.gleif.code_lists.registration_authorities.dd_as_at_date is
'When the file was put on GLEIF''s site; the list may be older';
comment on column lake.data.gleif.code_lists.registration_authorities.dd_sourced_at is
'Start of the scrape that landed the list';
comment on table lake.data.gleif.code_lists.registration_authorities is
'Which business register or authority an RA code stands for

One row per code, so a join adds no rows; some codes serve several countries
Show name with countries: many are called Commercial Register
RA777777, RA888888 and RA999999 are no register: see comments';

create table lake.data.gleif.code_lists.jurisdictions (
    jurisdiction_code varchar not null,
    name varchar not null,
    country_code varchar not null,
    jurisdiction_type varchar not null,
    list_version varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
alter table lake.data.gleif.code_lists.jurisdictions set sorted by (jurisdiction_code);
comment on column lake.data.gleif.code_lists.jurisdictions.jurisdiction_code is
'ISO 3166 country, or region such as US-DE; joins legal_jurisdiction';
comment on column lake.data.gleif.code_lists.jurisdictions.name is
'In English, a region with its country: Dubai (United Arab Emirates)';
comment on column lake.data.gleif.code_lists.jurisdictions.country_code is
'First two letters of jurisdiction_code';
comment on column lake.data.gleif.code_lists.jurisdictions.jurisdiction_type is
'COUNTRY_ONLY, COUNTRY_AND_SUBDIVISION, or a code outside ISO''s list';
comment on column lake.data.gleif.code_lists.jurisdictions.list_version is
'Version of GLEIF''s list, from the name of its file';
comment on column lake.data.gleif.code_lists.jurisdictions.dd_effective_date is
'UTC day of dd_as_at_date';
comment on column lake.data.gleif.code_lists.jurisdictions.dd_as_at_date is
'When the file was put on GLEIF''s site; the list may be older';
comment on column lake.data.gleif.code_lists.jurisdictions.dd_sourced_at is
'Start of the scrape that landed the list';
comment on table lake.data.gleif.code_lists.jurisdictions is
'Names of the places whose law an entity can be formed under

One row per code: countries, regions with a law of their own, EU, UN, XX
Joins lei_entities.legal_jurisdiction
For the country or region of an address use countries and regions';

create table lake.data.gleif.code_lists.regions (
    region_code varchar not null,
    name_no bigint not null,
    name varchar not null,
    language_code varchar,
    country_code varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
alter table lake.data.gleif.code_lists.regions set sorted by (region_code, name_no);
comment on column lake.data.gleif.code_lists.regions.region_code is
'ISO 3166-2, such as US-CA; joins lei_addresses';
comment on column lake.data.gleif.code_lists.regions.name_no is
'1 is one row per code: the English name, else the first GLEIF lists';
comment on column lake.data.gleif.code_lists.regions.name is
'In language_code, in Latin letters';
comment on column lake.data.gleif.code_lists.regions.language_code is
'ISO 639-1 language of name; null where GLEIF sends none';
comment on column lake.data.gleif.code_lists.regions.country_code is
'First two letters of region_code';
comment on column lake.data.gleif.code_lists.regions.dd_effective_date is
'UTC day of dd_as_at_date';
comment on column lake.data.gleif.code_lists.regions.dd_as_at_date is
'When GLEIF''s API served the list, which it gives no date or version';
comment on column lake.data.gleif.code_lists.regions.dd_sourced_at is
'Start of the scrape that landed the list';
comment on table lake.data.gleif.code_lists.regions is
'Names of states, provinces and other regions, ISO 3166-2

One row per region_code and name; many codes have several names
Join lei_addresses with name_no = 1 and a left join
A few codes in addresses are not in the list';

create table lake.data.gleif.code_lists.countries (
    country_code varchar not null,
    name varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
alter table lake.data.gleif.code_lists.countries set sorted by (country_code);
comment on column lake.data.gleif.code_lists.countries.country_code is
'ISO 3166-1, two letters; joins country_code, but for EU, UN and XX';
comment on column lake.data.gleif.code_lists.countries.name is
'In English as ISO words it: United Arab Emirates (the)';
comment on column lake.data.gleif.code_lists.countries.dd_effective_date is
'UTC day of dd_as_at_date';
comment on column lake.data.gleif.code_lists.countries.dd_as_at_date is
'When GLEIF''s API served the list, which it gives no date or version';
comment on column lake.data.gleif.code_lists.countries.dd_sourced_at is
'Start of the scrape that landed the list';
comment on table lake.data.gleif.code_lists.countries is
'Names of the countries, ISO 3166-1

One row per code; joins lei_addresses.country_code
EU, UN and XX are no countries: jurisdictions has them';

create table lake.data.gleif.code_lists.issuers (
    issuer_lei varchar not null,
    name varchar not null,
    marketing_name varchar not null,
    website varchar not null,
    accreditation_date date not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
alter table lake.data.gleif.code_lists.issuers set sorted by (issuer_lei);
comment on column lake.data.gleif.code_lists.issuers.issuer_lei is
'The issuer''s own LEI; joins lei_entities.managing_lou_lei';
comment on column lake.data.gleif.code_lists.issuers.name is
'Legal name, in its own script';
comment on column lake.data.gleif.code_lists.issuers.marketing_name is
'The name it goes by';
comment on column lake.data.gleif.code_lists.issuers.website is
'Where it issues LEIs';
comment on column lake.data.gleif.code_lists.issuers.accreditation_date is
'Day GLEIF accredited it';
comment on column lake.data.gleif.code_lists.issuers.dd_effective_date is
'UTC day of dd_as_at_date';
comment on column lake.data.gleif.code_lists.issuers.dd_as_at_date is
'When GLEIF''s API served the list, which it gives no date or version';
comment on column lake.data.gleif.code_lists.issuers.dd_sourced_at is
'Start of the scrape that landed the list';
comment on table lake.data.gleif.code_lists.issuers is
'Who issues LEIs: the accredited organisations (LOUs)

One row per issuer accredited now
Join lei_entities.managing_lou_lei to name who keeps a record
Where each may issue is in issuer_jurisdictions';

create table lake.data.gleif.code_lists.issuer_jurisdictions (
    issuer_lei varchar not null,
    accreditation_id varchar not null,
    country_code varchar not null,
    accredited_as varchar not null,
    start_date date not null,
    end_date date,
    accredited_for_funds boolean not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
alter table lake.data.gleif.code_lists.issuer_jurisdictions set sorted by (accreditation_id);
comment on column lake.data.gleif.code_lists.issuer_jurisdictions.issuer_lei is
'Joins issuers';
comment on column lake.data.gleif.code_lists.issuer_jurisdictions.accreditation_id is
'Key: GLEIF''s id of the accreditation';
comment on column lake.data.gleif.code_lists.issuer_jurisdictions.country_code is
'Where it may issue, never a region; joins countries';
comment on column lake.data.gleif.code_lists.issuer_jurisdictions.accredited_as is
'FULLY/PARTIALLY CORROBORATED or ENTITY SUPPLIED ONLY; GLEIF defines neither';
comment on column lake.data.gleif.code_lists.issuer_jurisdictions.start_date is
'Day the accreditation began';
comment on column lake.data.gleif.code_lists.issuer_jurisdictions.end_date is
'Day it ended; null while it lasts';
comment on column lake.data.gleif.code_lists.issuer_jurisdictions.accredited_for_funds is
'Whether it may issue to funds there too';
comment on column lake.data.gleif.code_lists.issuer_jurisdictions.dd_effective_date is
'UTC day of dd_as_at_date';
comment on column lake.data.gleif.code_lists.issuer_jurisdictions.dd_as_at_date is
'When GLEIF''s API served the list, which it gives no date or version';
comment on column lake.data.gleif.code_lists.issuer_jurisdictions.dd_sourced_at is
'Start of the scrape that landed the list';
comment on table lake.data.gleif.code_lists.issuer_jurisdictions is
'In which countries each issuer may issue LEIs

One row per accreditation; an issuer can have a country twice
An issuer with no row has no country yet';
