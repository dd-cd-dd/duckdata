-- What the codes of GLEIF's Golden Copy stand for: one table per list, each filled by a task and a transaction of its own
-- (docs/sourcing/gleif/CODE_LISTS_names_behind_the_codes.md, Raw tables).
create schema lake.raw.gleif.code_lists;
call lake.set_option('parquet_compression', 'zstd', schema => 'raw.gleif.code_lists');

-- The four CSVs: every cell as text, untrimmed, under its header shortened to snake case. An empty cell is '', so no
-- column is null. `row_no` is the row's place in the file from 1: the first of a code's names is the first GLEIF gives.
-- `version` is from the file's name, `source_url` its address.
create table lake.raw.gleif.code_lists.legal_forms (
    row_no bigint not null,
    elf_code varchar not null,
    country_of_formation varchar not null,
    country_code varchar not null,
    jurisdiction_of_formation varchar not null,
    country_sub_division_code varchar not null,
    local_name varchar not null,
    language varchar not null,
    language_code varchar not null,
    transliterated_name varchar not null,
    abbreviations_local_language varchar not null,
    abbreviations_transliterated varchar not null,
    date_created varchar not null,
    elf_status varchar not null,
    modification varchar not null,
    modification_date varchar not null,
    reason varchar not null,
    version varchar not null,
    source_url varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

create table lake.raw.gleif.code_lists.roles (
    row_no bigint not null,
    oor_code varchar not null,
    country_of_formation varchar not null,
    country_code varchar not null,
    jurisdiction_of_formation varchar not null,
    country_sub_division_code varchar not null,
    elf_local_name varchar not null,
    elf_code varchar not null,
    official_organizational_role varchar not null,
    language varchar not null,
    language_code varchar not null,
    transliterated_name varchar not null,
    abbreviations_local_language varchar not null,
    abbreviations_transliterated varchar not null,
    date_created varchar not null,
    oor_status varchar not null,
    modification varchar not null,
    modification_date varchar not null,
    reason varchar not null,
    applicable_legislation_regulation varchar not null,
    version varchar not null,
    source_url varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

create table lake.raw.gleif.code_lists.registration_authorities (
    row_no bigint not null,
    registration_authority_code varchar not null,
    country varchar not null,
    country_code varchar not null,
    jurisdiction varchar not null,
    register_international_name varchar not null,
    register_local_name varchar not null,
    organisation_international_name varchar not null,
    organisation_local_name varchar not null,
    website varchar not null,
    comments varchar not null,
    version varchar not null,
    source_url varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

create table lake.raw.gleif.code_lists.jurisdictions (
    row_no bigint not null,
    jurisdiction varchar not null,
    code varchar not null,
    type varchar not null,
    version varchar not null,
    source_url varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- The three lists of the API: one column per attribute of an item, lowercased, a text as that text and a list as its
-- JSON. The API states no version. Null: the attribute is sent as null.
create table lake.raw.gleif.code_lists.regions (
    row_no bigint not null,
    code varchar not null,
    name varchar,
    names json not null,
    source_url varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

create table lake.raw.gleif.code_lists.countries (
    row_no bigint not null,
    code varchar not null,
    name varchar not null,
    source_url varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

create table lake.raw.gleif.code_lists.issuers (
    row_no bigint not null,
    lei varchar not null,
    name varchar not null,
    marketingname varchar not null,
    website varchar not null,
    accreditationdate varchar not null,
    jurisdictions json not null,
    source_url varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.raw.gleif.code_lists.legal_forms is
'Names of the legal forms, ISO 20275 (ELF), as published

One row per elf_code, language and local_name; '''' where empty.
elf_code is /LegalForm/EntityLegalFormCode of golden_copy.lei2.
A landing is one version of the list, in version.
Every one kept: read the last dd_sourced_at';
comment on table lake.raw.gleif.code_lists.roles is
'Official roles in each legal form, ISO 5009, as published

One row per oor_code, language and role name; '''' where empty.
elf_code is the legal form; a few of its codes are not in legal_forms.
A landing is one version of the list, in version.
Every one kept: read the last dd_sourced_at';
comment on table lake.raw.gleif.code_lists.registration_authorities is
'The registers behind the RA codes, as published

One row per code and country it serves; '''' where empty.
A code GLEIF withdraws is gone from the next version: see older landings.
A landing is one version of the list, in version.
Every one kept: read the last dd_sourced_at';
comment on table lake.raw.gleif.code_lists.jurisdictions is
'Legal jurisdictions an LEI record may state, as published

One row per code: countries, and the regions with a law of their own.
Not every country: BL, GF, GP, MF, MQ, RE and YT are in countries only.
A landing is one version of the list, in version.
Every one kept: read the last dd_sourced_at';
comment on table lake.raw.gleif.code_lists.regions is
'Names of the regions, ISO 3166-2, from GLEIF''s API

One row per code. names is a JSON list of language and name.
name is null on every row: the API sends it so.
The list has no version: dd_as_at_date is when it was served.
Every one kept: read the last dd_sourced_at';
comment on table lake.raw.gleif.code_lists.countries is
'Names of the countries, ISO 3166-1, from GLEIF''s API

One row per code, the name as ISO has it: Bahamas (the).
The list has no version: dd_as_at_date is when it was served.
Every one kept: read the last dd_sourced_at';
comment on table lake.raw.gleif.code_lists.issuers is
'The LEI issuers and what each is accredited for

One row per issuer; lei is /ManagingLOU of golden_copy.lei2.
jurisdictions is a JSON list of its accreditations; one issuer has none.
The list has no version: dd_as_at_date is when it was served.
Every one kept: read the last dd_sourced_at';
