-- GLEIF's Golden Copy as flat tables, one per thing that repeats: the latest publish landed, all nine replaced together by
-- dd-clean gleif build. They are made for docs/knowledge-base/gleif/golden_copy/gleif.ttl, the R2RML mapping that DuckDB's
-- rdf extension queries them through. R2RML names a table by one bare word, hence the lei_ on every one, and has no lookup,
-- hence an _iri column beside each code that GLEIF's ontology has a term for.
create schema lake.data.gleif;
create schema lake.data.gleif.golden_copy;
call lake.set_option('parquet_compression', 'zstd', schema => 'data.gleif.golden_copy');

create table lake.data.gleif.golden_copy.lei_entities (
    lei varchar not null,
    legal_name varchar not null,
    legal_name_language varchar,
    entity_category varchar not null,
    entity_category_iri varchar not null,
    entity_sub_category varchar,
    entity_sub_category_iri varchar,
    legal_jurisdiction varchar,
    legal_jurisdiction_country varchar,
    legal_jurisdiction_iri varchar,
    legal_form_code varchar not null,
    legal_form_iri varchar,
    legal_form_text varchar,
    entity_status varchar not null,
    entity_status_iri varchar not null,
    entity_creation_date date,
    registration_authority_code varchar not null,
    registration_authority_other varchar,
    registration_authority_entity_id varchar,
    initial_registration_at timestamptz not null,
    last_update_at timestamptz not null,
    next_renewal_at timestamptz not null,
    registration_status varchar not null,
    registration_status_iri varchar not null,
    managing_lou_lei varchar not null,
    validation_sources varchar,
    validation_sources_iri varchar,
    validation_authority_code varchar not null,
    validation_authority_other varchar,
    validation_authority_entity_id varchar,
    conformity_flag varchar,
    spanish_cif varchar,
    french_siren varchar,
    french_legal_category_code varchar,
    nace_class_code varchar,
    french_naf_code varchar,
    french_fund_number varchar,
    french_fund_manager_siren varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
alter table lake.data.gleif.golden_copy.lei_entities set sorted by (lei);
comment on column lake.data.gleif.golden_copy.lei_entities.lei is
'Key: 20 characters; joins every table here, and other data that carries a LEI';
comment on column lake.data.gleif.golden_copy.lei_entities.legal_name is
'As registered, in its own script; other names are in lei_names';
comment on column lake.data.gleif.golden_copy.lei_entities.legal_name_language is
'Language tag as sent, such as en or zh-Hans; case varies';
comment on column lake.data.gleif.golden_copy.lei_entities.entity_category is
'GENERAL, FUND, BRANCH, SOLE_PROPRIETOR and others';
comment on column lake.data.gleif.golden_copy.lei_entities.entity_category_iri is
'entity_category as a class of GLEIF''s ontology';
comment on column lake.data.gleif.golden_copy.lei_entities.entity_sub_category is
'Kind of government entity; null for all but those';
comment on column lake.data.gleif.golden_copy.lei_entities.entity_sub_category_iri is
'entity_sub_category as a class of GLEIF''s ontology';
comment on column lake.data.gleif.golden_copy.lei_entities.legal_jurisdiction is
'Whose law it is formed under: ISO 3166 country, or region such as US-DE';
comment on column lake.data.gleif.golden_copy.lei_entities.legal_jurisdiction_country is
'Country of legal_jurisdiction: use it to count a country with its regions';
comment on column lake.data.gleif.golden_copy.lei_entities.legal_jurisdiction_iri is
'legal_jurisdiction in OMG''s list of countries and regions';
comment on column lake.data.gleif.golden_copy.lei_entities.legal_form_code is
'ISO 20275 (ELF) code; 8888 = not in the list, 9999 = none given';
comment on column lake.data.gleif.golden_copy.lei_entities.legal_form_iri is
'legal_form_code as an IRI; null for 8888 and 9999, which name no form';
comment on column lake.data.gleif.golden_copy.lei_entities.legal_form_text is
'The form in words, mostly where legal_form_code is 8888';
comment on column lake.data.gleif.golden_copy.lei_entities.entity_status is
'ACTIVE, INACTIVE (no longer exists), or NULL, a word GLEIF publishes';
comment on column lake.data.gleif.golden_copy.lei_entities.entity_status_iri is
'entity_status in GLEIF''s ontology';
comment on column lake.data.gleif.golden_copy.lei_entities.entity_creation_date is
'Day formed: UTC 18:30 sent for midnight in India is the next day. 0001 = unknown';
comment on column lake.data.gleif.golden_copy.lei_entities.registration_authority_code is
'Its register in GLEIF''s list; RA888888 = not listed, RA999999 = none';
comment on column lake.data.gleif.golden_copy.lei_entities.registration_authority_other is
'The register in words, where the code is RA888888';
comment on column lake.data.gleif.golden_copy.lei_entities.registration_authority_entity_id is
'Its number in that register, as typed; null where none or n/a is given';
comment on column lake.data.gleif.golden_copy.lei_entities.initial_registration_at is
'When the LEI was first issued';
comment on column lake.data.gleif.golden_copy.lei_entities.last_update_at is
'When the record last changed';
comment on column lake.data.gleif.golden_copy.lei_entities.next_renewal_at is
'Due date of the next check; past it the record soon turns LAPSED';
comment on column lake.data.gleif.golden_copy.lei_entities.registration_status is
'ISSUED, LAPSED (not renewed; the entity may well live), RETIRED and others';
comment on column lake.data.gleif.golden_copy.lei_entities.registration_status_iri is
'registration_status in GLEIF''s ontology';
comment on column lake.data.gleif.golden_copy.lei_entities.managing_lou_lei is
'LEI of the issuer that keeps the record';
comment on column lake.data.gleif.golden_copy.lei_entities.validation_sources is
'How far the issuer checked the record: FULLY_CORROBORATED and lesser grades';
comment on column lake.data.gleif.golden_copy.lei_entities.validation_sources_iri is
'validation_sources in GLEIF''s ontology';
comment on column lake.data.gleif.golden_copy.lei_entities.validation_authority_code is
'Register the record was checked against; mostly registration_authority_code';
comment on column lake.data.gleif.golden_copy.lei_entities.validation_authority_other is
'That register in words, where the list lacks it';
comment on column lake.data.gleif.golden_copy.lei_entities.validation_authority_entity_id is
'Its number there, as typed; null where none or n/a is given';
comment on column lake.data.gleif.golden_copy.lei_entities.conformity_flag is
'Whether GLEIF finds the record meets its policy; can change with no update';
comment on column lake.data.gleif.golden_copy.lei_entities.spanish_cif is
'Spanish tax number, sent by the Spanish issuer alone';
comment on column lake.data.gleif.golden_copy.lei_entities.french_siren is
'French company number, joins Sirene; from the French issuer alone';
comment on column lake.data.gleif.golden_copy.lei_entities.french_legal_category_code is
'INSEE legal category, from the French issuer alone';
comment on column lake.data.gleif.golden_copy.lei_entities.nace_class_code is
'EU industry class, from the French issuer alone';
comment on column lake.data.gleif.golden_copy.lei_entities.french_naf_code is
'French industry class, from the French issuer alone';
comment on column lake.data.gleif.golden_copy.lei_entities.french_fund_number is
'Number of a French fund, from the French issuer alone';
comment on column lake.data.gleif.golden_copy.lei_entities.french_fund_manager_siren is
'SIREN of the fund''s manager, from the French issuer alone';
comment on column lake.data.gleif.golden_copy.lei_entities.dd_effective_date is
'UTC day of the publish the row is from';
comment on column lake.data.gleif.golden_copy.lei_entities.dd_as_at_date is
'The publish: GLEIF''s cut-off, one for all nine tables';
comment on column lake.data.gleif.golden_copy.lei_entities.dd_sourced_at is
'Start of the scrape that landed the publish';
comment on table lake.data.gleif.golden_copy.lei_entities is
'Find a legal entity and read its LEI registration

One row per LEI, of any status: 4 in 10 are lapsed or retired
Hub: lei joins child_lei, parent_lei and every other table here
Codes are GLEIF''s; the _iri beside one is its term in GLEIF''s ontology
The other names, addresses, events and successors are in their own tables';

create table lake.data.gleif.golden_copy.lei_addresses (
    lei varchar not null,
    address_type varchar not null,
    address_suffix varchar not null,
    address_language varchar,
    address_line_1 varchar not null,
    address_line_2 varchar,
    address_line_3 varchar,
    address_line_4 varchar,
    address_number varchar,
    address_number_within_building varchar,
    mail_routing varchar,
    city varchar not null,
    region_code varchar,
    country_code varchar not null,
    postal_code varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
alter table lake.data.gleif.golden_copy.lei_addresses set sorted by (lei, address_suffix);
comment on column lake.data.gleif.golden_copy.lei_addresses.lei is
'Joins lei_entities';
comment on column lake.data.gleif.golden_copy.lei_addresses.address_type is
'LEGAL_ADDRESS, HEADQUARTERS_ADDRESS, or a translation of one of them';
comment on column lake.data.gleif.golden_copy.lei_addresses.address_suffix is
'Key with lei, ends its IRI: LAL legal, HQL headquarters; LAA HQA LAT HQT';
comment on column lake.data.gleif.golden_copy.lei_addresses.address_language is
'Language tag as sent';
comment on column lake.data.gleif.golden_copy.lei_addresses.address_line_1 is
'May hold the whole street address, or a care-of name';
comment on column lake.data.gleif.golden_copy.lei_addresses.address_line_2 is
'Second line as typed';
comment on column lake.data.gleif.golden_copy.lei_addresses.address_line_3 is
'Third line as typed';
comment on column lake.data.gleif.golden_copy.lei_addresses.address_line_4 is
'Fourth line as typed';
comment on column lake.data.gleif.golden_copy.lei_addresses.address_number is
'House number, where sent apart from the lines';
comment on column lake.data.gleif.golden_copy.lei_addresses.address_number_within_building is
'Floor, suite or flat, where sent apart from the lines';
comment on column lake.data.gleif.golden_copy.lei_addresses.mail_routing is
'Care-of or routing words';
comment on column lake.data.gleif.golden_copy.lei_addresses.city is
'As typed, so spellings and case vary';
comment on column lake.data.gleif.golden_copy.lei_addresses.region_code is
'ISO 3166-2, such as US-CA';
comment on column lake.data.gleif.golden_copy.lei_addresses.country_code is
'ISO 3166-1, two letters';
comment on column lake.data.gleif.golden_copy.lei_addresses.postal_code is
'As typed';
comment on column lake.data.gleif.golden_copy.lei_addresses.dd_effective_date is
'UTC day of the publish the row is from';
comment on column lake.data.gleif.golden_copy.lei_addresses.dd_as_at_date is
'The publish: GLEIF''s cut-off, one for all nine tables';
comment on column lake.data.gleif.golden_copy.lei_addresses.dd_sourced_at is
'Start of the scrape that landed the publish';
comment on table lake.data.gleif.golden_copy.lei_addresses is
'Where an entity is registered and where it is run from

One row per LEI and address_suffix; every LEI has LAL and HQL
Filter address_type or address_suffix, or an entity counts twice or more
The other four types restate those two in a language or in ASCII';

create table lake.data.gleif.golden_copy.lei_names (
    lei varchar not null,
    name_type varchar not null,
    name_no bigint not null,
    name varchar not null,
    name_language varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
alter table lake.data.gleif.golden_copy.lei_names set sorted by (lei, name_type, name_no);
comment on column lake.data.gleif.golden_copy.lei_names.lei is
'Joins lei_entities';
comment on column lake.data.gleif.golden_copy.lei_names.name_type is
'PREVIOUS_LEGAL_NAME, TRADING_OR_OPERATING_NAME, or a translation';
comment on column lake.data.gleif.golden_copy.lei_names.name_no is
'Counts a LEI''s names of a type by their text; says nothing of their age';
comment on column lake.data.gleif.golden_copy.lei_names.name is
'As sent';
comment on column lake.data.gleif.golden_copy.lei_names.name_language is
'Language tag as sent';
comment on column lake.data.gleif.golden_copy.lei_names.dd_effective_date is
'UTC day of the publish the row is from';
comment on column lake.data.gleif.golden_copy.lei_names.dd_as_at_date is
'The publish: GLEIF''s cut-off, one for all nine tables';
comment on column lake.data.gleif.golden_copy.lei_names.dd_sourced_at is
'Start of the scrape that landed the publish';
comment on table lake.data.gleif.golden_copy.lei_names is
'Find an entity by a former, trading or translated name

One row per name besides lei_entities.legal_name; most LEIs have none
Union the two to search every name';

create table lake.data.gleif.golden_copy.lei_events (
    lei varchar not null,
    event_key varchar not null,
    event_type varchar not null,
    event_type_iri varchar not null,
    event_status varchar not null,
    event_status_iri varchar not null,
    effective_date date,
    recorded_at timestamptz not null,
    validation_documents varchar not null,
    validation_documents_iri varchar not null,
    validation_reference varchar,
    group_type varchar not null,
    group_type_iri varchar,
    group_id varchar,
    group_sequence_no bigint,
    affected_field_xpaths varchar[] not null,
    affected_field_values varchar[] not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
alter table lake.data.gleif.golden_copy.lei_events set sorted by (lei, event_key);
comment on column lake.data.gleif.golden_copy.lei_events.lei is
'Joins lei_entities';
comment on column lake.data.gleif.golden_copy.lei_events.event_key is
'Key with lei: GLEIF''s md5 of type and recorded text; -2 on for a repeat';
comment on column lake.data.gleif.golden_copy.lei_events.event_type is
'CHANGE_LEGAL_NAME, DISSOLUTION, MERGERS_AND_ACQUISITIONS and others';
comment on column lake.data.gleif.golden_copy.lei_events.event_type_iri is
'event_type in GLEIF''s ontology';
comment on column lake.data.gleif.golden_copy.lei_events.event_status is
'COMPLETED, IN_PROGRESS or WITHDRAWN_CANCELLED';
comment on column lake.data.gleif.golden_copy.lei_events.event_status_iri is
'event_status in GLEIF''s ontology';
comment on column lake.data.gleif.golden_copy.lei_events.effective_date is
'Day it took effect, by the rule of entity_creation_date; can lie ahead';
comment on column lake.data.gleif.golden_copy.lei_events.recorded_at is
'When the issuer recorded it, often long after effective_date';
comment on column lake.data.gleif.golden_copy.lei_events.validation_documents is
'Kind of document that shows it';
comment on column lake.data.gleif.golden_copy.lei_events.validation_documents_iri is
'validation_documents in GLEIF''s ontology';
comment on column lake.data.gleif.golden_copy.lei_events.validation_reference is
'Document or link as typed';
comment on column lake.data.gleif.golden_copy.lei_events.group_type is
'STANDALONE, or how the events of one group_id belong together';
comment on column lake.data.gleif.golden_copy.lei_events.group_type_iri is
'group_type in GLEIF''s ontology, null for STANDALONE';
comment on column lake.data.gleif.golden_copy.lei_events.group_id is
'Same for the events of a lei that are one change; some STANDALONE have one too';
comment on column lake.data.gleif.golden_copy.lei_events.group_sequence_no is
'Meant as the place in the group; of no use, as nearly all are 1 on STANDALONE';
comment on column lake.data.gleif.golden_copy.lei_events.affected_field_xpaths is
'Which fields of the record it changed; empty where not sent';
comment on column lake.data.gleif.golden_copy.lei_events.affected_field_values is
'Their values as sent, one for each of affected_field_xpaths';
comment on column lake.data.gleif.golden_copy.lei_events.dd_effective_date is
'UTC day of the publish the row is from';
comment on column lake.data.gleif.golden_copy.lei_events.dd_as_at_date is
'The publish: GLEIF''s cut-off, one for all nine tables';
comment on column lake.data.gleif.golden_copy.lei_events.dd_sourced_at is
'Start of the scrape that landed the publish';
comment on table lake.data.gleif.golden_copy.lei_events is
'What happened to an entity: renamed, moved, dissolved

One row per event a LEI''s record states; most state none
Nearly all recorded since 2022, so no full history of an entity';

create table lake.data.gleif.golden_copy.lei_successors (
    lei varchar not null,
    successor_no bigint not null,
    successor_lei varchar,
    successor_name varchar,
    successor_name_language varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
alter table lake.data.gleif.golden_copy.lei_successors set sorted by (lei, successor_no);
comment on column lake.data.gleif.golden_copy.lei_successors.lei is
'The entity that has gone; joins lei_entities';
comment on column lake.data.gleif.golden_copy.lei_successors.successor_no is
'Counts a LEI''s successors by their content';
comment on column lake.data.gleif.golden_copy.lei_successors.successor_lei is
'Joins lei_entities.lei; null where only a name is given';
comment on column lake.data.gleif.golden_copy.lei_successors.successor_name is
'Null where a LEI is given';
comment on column lake.data.gleif.golden_copy.lei_successors.successor_name_language is
'Language tag as sent';
comment on column lake.data.gleif.golden_copy.lei_successors.dd_effective_date is
'UTC day of the publish the row is from';
comment on column lake.data.gleif.golden_copy.lei_successors.dd_as_at_date is
'The publish: GLEIF''s cut-off, one for all nine tables';
comment on column lake.data.gleif.golden_copy.lei_successors.dd_sourced_at is
'Start of the scrape that landed the publish';
comment on table lake.data.gleif.golden_copy.lei_successors is
'From an entity that has gone to the one in its place

One row per successor: a LEI, or a name where it has none
An entity can have several';

create table lake.data.gleif.golden_copy.lei_other_validation_authorities (
    lei varchar not null,
    authority_no bigint not null,
    authority_code varchar not null,
    authority_other varchar,
    authority_entity_id varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
alter table lake.data.gleif.golden_copy.lei_other_validation_authorities set sorted by (lei, authority_no);
comment on column lake.data.gleif.golden_copy.lei_other_validation_authorities.lei is
'Joins lei_entities';
comment on column lake.data.gleif.golden_copy.lei_other_validation_authorities.authority_no is
'Counts a LEI''s further registers by their content';
comment on column lake.data.gleif.golden_copy.lei_other_validation_authorities.authority_code is
'Register in GLEIF''s list; RA888888 = not listed, RA999999 = none';
comment on column lake.data.gleif.golden_copy.lei_other_validation_authorities.authority_other is
'The register in words, where the list lacks it';
comment on column lake.data.gleif.golden_copy.lei_other_validation_authorities.authority_entity_id is
'Its number there, as typed; null where none or n/a is given';
comment on column lake.data.gleif.golden_copy.lei_other_validation_authorities.dd_effective_date is
'UTC day of the publish the row is from';
comment on column lake.data.gleif.golden_copy.lei_other_validation_authorities.dd_as_at_date is
'The publish: GLEIF''s cut-off, one for all nine tables';
comment on column lake.data.gleif.golden_copy.lei_other_validation_authorities.dd_sourced_at is
'Start of the scrape that landed the publish';
comment on table lake.data.gleif.golden_copy.lei_other_validation_authorities is
'The further registers an entity was checked against

One row per register besides lei_entities.validation_authority_code';

create table lake.data.gleif.golden_copy.lei_relationships (
    child_lei varchar not null,
    parent_lei varchar not null,
    relationship_type varchar not null,
    relationship_suffix varchar not null,
    relationship_type_iri varchar not null,
    relationship_status varchar not null,
    relationship_status_iri varchar not null,
    accounting_standards varchar[] not null,
    accounting_standard_iris varchar[] not null,
    measurement_method varchar,
    quantifier_amount double,
    quantifier_units varchar,
    initial_registration_at timestamptz not null,
    last_update_at timestamptz not null,
    next_renewal_at timestamptz not null,
    registration_status varchar not null,
    registration_status_iri varchar not null,
    managing_lou_lei varchar not null,
    validation_sources varchar not null,
    validation_sources_iri varchar not null,
    validation_documents varchar not null,
    validation_documents_iri varchar not null,
    validation_reference varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
alter table lake.data.gleif.golden_copy.lei_relationships set sorted by (child_lei, relationship_suffix, parent_lei);
comment on column lake.data.gleif.golden_copy.lei_relationships.child_lei is
'The consolidated, branch, managed, sub- or feeder entity; joins lei';
comment on column lake.data.gleif.golden_copy.lei_relationships.parent_lei is
'Parent, head office, manager, umbrella or master fund; joins lei';
comment on column lake.data.gleif.golden_copy.lei_relationships.relationship_type is
'IS_DIRECTLY_CONSOLIDATED_BY, IS_ULTIMATELY_CONSOLIDATED_BY and four more';
comment on column lake.data.gleif.golden_copy.lei_relationships.relationship_suffix is
'Its type in its IRI: D direct, U ultimate, I branch, M managed, S sub, F feeder';
comment on column lake.data.gleif.golden_copy.lei_relationships.relationship_type_iri is
'relationship_type as a class of GLEIF''s ontology';
comment on column lake.data.gleif.golden_copy.lei_relationships.relationship_status is
'ACTIVE, INACTIVE, or NULL, a word GLEIF publishes';
comment on column lake.data.gleif.golden_copy.lei_relationships.relationship_status_iri is
'relationship_status in GLEIF''s ontology';
comment on column lake.data.gleif.golden_copy.lei_relationships.accounting_standards is
'Standards of the accounts that consolidate it; empty where none sent';
comment on column lake.data.gleif.golden_copy.lei_relationships.accounting_standard_iris is
'accounting_standards in GLEIF''s ontology';
comment on column lake.data.gleif.golden_copy.lei_relationships.measurement_method is
'What quantifier_amount measures; from few issuers';
comment on column lake.data.gleif.golden_copy.lei_relationships.quantifier_amount is
'As sent, from 0 to over 200,000: no reliable ownership share';
comment on column lake.data.gleif.golden_copy.lei_relationships.quantifier_units is
'PERCENTAGE where stated';
comment on column lake.data.gleif.golden_copy.lei_relationships.initial_registration_at is
'When the relationship was first registered';
comment on column lake.data.gleif.golden_copy.lei_relationships.last_update_at is
'When the record last changed';
comment on column lake.data.gleif.golden_copy.lei_relationships.next_renewal_at is
'Due date of the next check';
comment on column lake.data.gleif.golden_copy.lei_relationships.registration_status is
'Of the record, not the link: PUBLISHED, LAPSED (not renewed), rarely PENDING_';
comment on column lake.data.gleif.golden_copy.lei_relationships.registration_status_iri is
'registration_status in GLEIF''s ontology';
comment on column lake.data.gleif.golden_copy.lei_relationships.managing_lou_lei is
'LEI of the issuer that keeps the record';
comment on column lake.data.gleif.golden_copy.lei_relationships.validation_sources is
'How far the issuer checked it: FULLY_CORROBORATED and lesser grades';
comment on column lake.data.gleif.golden_copy.lei_relationships.validation_sources_iri is
'validation_sources in GLEIF''s ontology';
comment on column lake.data.gleif.golden_copy.lei_relationships.validation_documents is
'Kind of document that shows it';
comment on column lake.data.gleif.golden_copy.lei_relationships.validation_documents_iri is
'validation_documents in GLEIF''s ontology';
comment on column lake.data.gleif.golden_copy.lei_relationships.validation_reference is
'Document or link as typed';
comment on column lake.data.gleif.golden_copy.lei_relationships.dd_effective_date is
'UTC day of the publish the row is from';
comment on column lake.data.gleif.golden_copy.lei_relationships.dd_as_at_date is
'The publish: GLEIF''s cut-off, one for all nine tables';
comment on column lake.data.gleif.golden_copy.lei_relationships.dd_sourced_at is
'Start of the scrape that landed the publish';
comment on table lake.data.gleif.golden_copy.lei_relationships is
'Who consolidates, manages or feeds whom

One row per child_lei, parent_lei and relationship_type, of any status
A parent is of accounting consolidation, not of control or ownership share
For live ones: relationship_status = ''ACTIVE''
Add registration_status = ''PUBLISHED'' to leave out records not renewed
No parent here: the reason is in lei_reporting_exceptions';

create table lake.data.gleif.golden_copy.lei_relationship_periods (
    child_lei varchar not null,
    parent_lei varchar not null,
    relationship_type varchar not null,
    relationship_suffix varchar not null,
    period_type varchar not null,
    period_no bigint not null,
    start_date date,
    end_date date,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
alter table lake.data.gleif.golden_copy.lei_relationship_periods set sorted by (
    child_lei, relationship_suffix, parent_lei, period_type, period_no
);
comment on column lake.data.gleif.golden_copy.lei_relationship_periods.child_lei is
'With parent_lei and relationship_suffix joins lei_relationships';
comment on column lake.data.gleif.golden_copy.lei_relationship_periods.parent_lei is
'See child_lei';
comment on column lake.data.gleif.golden_copy.lei_relationship_periods.relationship_type is
'As in lei_relationships';
comment on column lake.data.gleif.golden_copy.lei_relationship_periods.relationship_suffix is
'As in lei_relationships';
comment on column lake.data.gleif.golden_copy.lei_relationship_periods.period_type is
'RELATIONSHIP_PERIOD, ACCOUNTING_PERIOD or DOCUMENT_FILING_PERIOD';
comment on column lake.data.gleif.golden_copy.lei_relationship_periods.period_no is
'Counts a relationship''s periods of a type by their content';
comment on column lake.data.gleif.golden_copy.lei_relationship_periods.start_date is
'First day, by the rule of entity_creation_date; some typing errors, as year 9999';
comment on column lake.data.gleif.golden_copy.lei_relationship_periods.end_date is
'Last day, by the rule of entity_creation_date; null = open or not stated';
comment on column lake.data.gleif.golden_copy.lei_relationship_periods.dd_effective_date is
'UTC day of the publish the row is from';
comment on column lake.data.gleif.golden_copy.lei_relationship_periods.dd_as_at_date is
'The publish: GLEIF''s cut-off, one for all nine tables';
comment on column lake.data.gleif.golden_copy.lei_relationship_periods.dd_sourced_at is
'Start of the scrape that landed the publish';
comment on table lake.data.gleif.golden_copy.lei_relationship_periods is
'When a relationship held, and the accounts that show it

One row per period; a relationship has up to one or more of each type
Joins lei_relationships on child_lei, parent_lei and relationship_suffix';

create table lake.data.gleif.golden_copy.lei_reporting_exceptions (
    lei varchar not null,
    exception_category varchar not null,
    exception_suffix varchar not null,
    exception_category_iri varchar not null,
    exception_reasons varchar[] not null,
    exception_reason_iris varchar[] not null,
    exception_references varchar[] not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
alter table lake.data.gleif.golden_copy.lei_reporting_exceptions set sorted by (lei, exception_suffix);
comment on column lake.data.gleif.golden_copy.lei_reporting_exceptions.lei is
'Joins lei_entities; every one of these has a LEI';
comment on column lake.data.gleif.golden_copy.lei_reporting_exceptions.exception_category is
'DIRECT_ or ULTIMATE_ACCOUNTING_CONSOLIDATION_PARENT: which parent is missing';
comment on column lake.data.gleif.golden_copy.lei_reporting_exceptions.exception_suffix is
'Key with lei, ends its IRI: D direct, U ultimate';
comment on column lake.data.gleif.golden_copy.lei_reporting_exceptions.exception_category_iri is
'exception_category as a class of GLEIF''s ontology';
comment on column lake.data.gleif.golden_copy.lei_reporting_exceptions.exception_reasons is
'NATURAL_PERSONS, NO_KNOWN_PERSON, NON_CONSOLIDATING and others; mostly one';
comment on column lake.data.gleif.golden_copy.lei_reporting_exceptions.exception_reason_iris is
'exception_reasons in GLEIF''s ontology';
comment on column lake.data.gleif.golden_copy.lei_reporting_exceptions.exception_references is
'Meant for the law relied on; mostly the reason in words. Empty where none';
comment on column lake.data.gleif.golden_copy.lei_reporting_exceptions.dd_effective_date is
'UTC day of the publish the row is from';
comment on column lake.data.gleif.golden_copy.lei_reporting_exceptions.dd_as_at_date is
'The publish: GLEIF''s cut-off, one for all nine tables';
comment on column lake.data.gleif.golden_copy.lei_reporting_exceptions.dd_sourced_at is
'Start of the scrape that landed the publish';
comment on table lake.data.gleif.golden_copy.lei_reporting_exceptions is
'Why an entity reports no direct or no ultimate parent

One row per lei and exception_category; GLEIF dates none of them
An exception is not the lack of a parent: read exception_reasons';
