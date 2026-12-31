# GLEIF golden copy: clean tables data dictionary (`duckdata.data.gleif.golden_copy.*`)

Derivation rules, checks, decisions and safe querying: [clean_tables.md](clean_tables.md). Prefixes, IRIs and queries of the RDF: [rdf.md](rdf.md). Types from [V37](../../../../incubator/V37__data_gleif_golden_copy.sql), predicates from [gleif.ttl](gleif.ttl), whose terms are those of [GLEIF's ontology](https://github.com/GLEIF-IT/lei-rdf). Counts are of the publish of 2026-12-30 16:00 UTC.

## Tables

| Table | Grain and key | Rows | Raw that feeds it (`duckdata.raw.gleif.golden_copy`) |
|---|---|---:|---|
| [`duckdata.data.gleif.golden_copy.lei_entities`](#duckdatadatagleifgolden_copylei_entities) | One row per LEI: `lei`. | 3,544,228 | `lei2` |
| [`duckdata.data.gleif.golden_copy.lei_addresses`](#duckdatadatagleifgolden_copylei_addresses) | One row per address of an LEI: (`lei`, `address_suffix`). | 7,359,833 | `lei2` |
| [`duckdata.data.gleif.golden_copy.lei_names`](#duckdatadatagleifgolden_copylei_names) | One row per name beside the legal one: (`lei`, `name_type`, `name_no`). | 682,260 | `lei2` |
| [`duckdata.data.gleif.golden_copy.lei_events`](#duckdatadatagleifgolden_copylei_events) | One row per event of an entity: (`lei`, `event_key`). | 1,398,589 | `lei2` |
| [`duckdata.data.gleif.golden_copy.lei_successors`](#duckdatadatagleifgolden_copylei_successors) | One row per successor of an entity: (`lei`, `successor_no`). | 55,055 | `lei2` |
| [`duckdata.data.gleif.golden_copy.lei_other_validation_authorities`](#duckdatadatagleifgolden_copylei_other_validation_authorities) | One row per further register an LEI record was checked against: (`lei`, `authority_no`). | 331,427 | `lei2` |
| [`duckdata.data.gleif.golden_copy.lei_relationships`](#duckdatadatagleifgolden_copylei_relationships) | One row per relationship of a child to a parent: (`child_lei`, `parent_lei`, `relationship_suffix`). | 495,893 | `rr` |
| [`duckdata.data.gleif.golden_copy.lei_relationship_periods`](#duckdatadatagleifgolden_copylei_relationship_periods) | One row per period of a relationship: (`child_lei`, `parent_lei`, `relationship_suffix`, `period_type`, `period_no`). | 871,417 | `rr` |
| [`duckdata.data.gleif.golden_copy.lei_reporting_exceptions`](#duckdatadatagleifgolden_copylei_reporting_exceptions) | One row per parent an entity does not report: (`lei`, `exception_suffix`). | 6,581,284 | `repex` |

| All tables | |
|---|---|
| Rebuilt | All nine from the latest publish raw holds, replaced whole in one transaction. |
| Presence | "Always" is a not-null constraint. |
| Lists | Empty, never null, where nothing was sent. |
| Codes | As published. The word `NULL` in a status is a code, not a null. |
| RDF | The predicate the column is the object of. Blank: not in the graph, or there as the `_iri` column beside it. `L1/`, `L2/` and `ReportingException/` stand for `https://rdf.gleif.org/L1/` and so on. |
| Row order | Not guaranteed: use `order by`. |
| Lineage columns | `dd_effective_date`, `dd_as_at_date`, `dd_sourced_at` end every table and are not in the graph: [ARCHITECTURE.md](../../../dev/ARCHITECTURE.md#lineage). |

## `duckdata.data.gleif.golden_copy.lei_entities`

| Field | Type | Presence | RDF | Semantics |
|---|---|---|---|---|
| `lei` | varchar | Always. | `gleif-L1:LEI`; in the IRI of the entity, `L1/L-{lei}`, and of its record, `L1/L-{lei}-LEI`, which `gleif-L1:identifiesAndRecords` the entity | Legal Entity Identifier: 18 letters and digits, 2 check digits. Joins every table here, and data of others that carries an LEI. |
| `legal_name` | varchar | Always. | `gleif-L1:hasLegalName` | Registered name now, in its own script. Others are in `lei_names`. 125 start or end with a space. |
| `legal_name_language` | varchar | Null on 21,275: no tag sent. |  | Language tag as sent, such as `en` or `zh-Hans`; case varies. |
| `entity_category` | varchar | Always. |  | `GENERAL` 3,137,180, `FUND` 258,453, `SOLE_PROPRIETOR` 138,430, `RESIDENT_GOVERNMENT_ENTITY` 8,085, `BRANCH` 1,990, `INTERNATIONAL_ORGANIZATION` 90. |
| `entity_category_iri` | varchar | Always. | `rdf:type` | `entity_category` as a class of the ontology. |
| `entity_sub_category` | varchar | Null on 3,536,913: not a government entity, or the kind is not given (770). |  | `LOCAL_GOVERNMENT` 5,854, `STATE_GOVERNMENT` 681, `CENTRAL_GOVERNMENT` 581, `SOCIAL_SECURITY` 199. |
| `entity_sub_category_iri` | varchar | Null on 3,536,913: `entity_sub_category` is. | `rdf:type` | `entity_sub_category` as a class of the ontology. |
| `legal_jurisdiction` | varchar | Null on 4: not sent. |  | Whose law it is formed under: an ISO 3166-1 country, or on 385,830 an ISO 3166-2 region such as `US-DE`. 307 values. |
| `legal_jurisdiction_country` | varchar | Null on 4: `legal_jurisdiction` is. | Through `lcc-cr:isSubregionOf`, for a region | Its first two letters. Counts a country with its regions. |
| `legal_jurisdiction_iri` | varchar | Null on 4: `legal_jurisdiction` is. | `gleif-base:hasLegalJurisdiction` | `legal_jurisdiction` in OMG's list of countries and regions. |
| `legal_form_code` | varchar | Always. |  | [ISO 20275](https://www.gleif.org/en/lei-data/code-lists/iso-20275-entity-legal-forms-code-list) code (ELF); 2,504 in use, named in [`legal_forms`](../code_lists/code_lists_clean_data_dictionary.md#duckdatadatagleifcode_listslegal_forms). `8888` 324,610: a code has been asked for. `9999` 87,366: no legal form. |
| `legal_form_iri` | varchar | Null on 411,976: the code is `8888` or `9999`. | `gleif-L1:hasLegalForm` | `legal_form_code` as an IRI of GLEIF's. |
| `legal_form_text` | varchar | Null on 3,137,285: not sent. | `gleif-L1:hasLegalFormText` | The form in words, as typed: 322,074 beside `8888`, 82,668 beside `9999`, 2,201 beside a code. |
| `entity_status` | varchar | Always. |  | `ACTIVE` 3,267,937; `INACTIVE` 267,100, no longer registered or operating; `NULL` 9,191, a word: does not apply. All `DUPLICATE` and `ANNULLED` records have it, and 827 others. |
| `entity_status_iri` | varchar | Always. | `gleif-base:hasEntityStatus` | `entity_status` as a term of the ontology. |
| `entity_creation_date` | date | Null on 597,250: not sent. | `gleif-base:hasEntityCreationDate`, `xsd:date` | Day it was formed, [as the issuer meant it](clean_tables.md#the-day-an-issuer-meant). Runs from the year 1 (1,171, no real day) to 2027-04-01. |
| `registration_authority_code` | varchar | Always. | In the IRI of the register entry; `gleif-L1:hasRegisteredAuthority` | Business register it is in, from [GLEIF's list](https://www.gleif.org/en/lei-data/code-lists/gleif-registration-authorities-list), named in [`registration_authorities`](../code_lists/code_lists_clean_data_dictionary.md#duckdatadatagleifcode_listsregistration_authorities). `RA888888` 4,106: not on the list yet. `RA999999` 270,735: none. Neither makes a register entry in RDF. |
| `registration_authority_other` | varchar | Null on 3,540,266: not sent, mostly because the register is on the list. |  | The register in words. |
| `registration_authority_entity_id` | varchar | Null on 301,445: none sent, or `n/a` in some spelling. | `gleif-L1:hasRegistrationIdentifier`, to the entry `L1/BID-{code}-{id}`; there `gleif-L1:hasEntityID` | Its number in that register, as typed. Two entities can have the same: a fund and its parts. A few are words such as `unknown`. |
| `initial_registration_at` | timestamptz | Always. | `gleif-base:hasInitialRegistrationDate`, `xsd:dateTime` | When the LEI was first issued. From 2012-06-05. |
| `last_update_at` | timestamptz | Always. | `gleif-base:hasLastUpdateDate`, `xsd:dateTime` | When the issuer last changed the record. Does not move with every change, and can lie a little after the cut-off. |
| `next_renewal_at` | timestamptz | Always. | `gleif-base:hasNextRenewalDate`, `xsd:dateTime` | When the record is next due to be checked. In the past for 1,071 that are `ISSUED` and nearly all others. |
| `registration_status` | varchar | Always. |  | Of the LEI, not the entity. `ISSUED` 2,028,770; `LAPSED` 1,238,449, not renewed, though the entity may well live; `RETIRED` 267,470, the entity has ceased; `DUPLICATE` 6,550, another LEI stands for it; `ANNULLED` 1,814, issued in error; `PENDING_TRANSFER` 604 and `PENDING_ARCHIVAL` 571, moving to another issuer. |
| `registration_status_iri` | varchar | Always. | `gleif-base:hasRegistrationStatus` | `registration_status` as a term of the ontology, `gleif-L1:RegistrationStatus...`. |
| `managing_lou_lei` | varchar | Always. | `gleif-L1:hasManagingLOU` | LEI of the issuer that keeps the record (Local Operating Unit); 42 of them. Joins `lei`. |
| `validation_sources` | varchar | Null on 201: not sent. |  | `FULLY_CORROBORATED` (by public sources), `PARTIALLY_CORROBORATED`, `ENTITY_SUPPLIED_ONLY` (rests on what the entity said): 3,126,603, 143,223 and 274,201. |
| `validation_sources_iri` | varchar | Null on 201: `validation_sources` is. | `gleif-L1:hasValidationSources` | `validation_sources` as a term of the ontology. |
| `validation_authority_code` | varchar | Always. | In the IRI of the register entry; `gleif-L1:hasRegisteredAuthority` | Register the record was checked against; `registration_authority_code` on 3,516,476. Also `RA777777`, 535: public legal documents, no register. Neither it nor `RA888888`, 3,934, makes a register entry in RDF. |
| `validation_authority_other` | varchar | Null on 3,539,650: not sent, mostly because the register is on the list. |  | That register in words. |
| `validation_authority_entity_id` | varchar | Null on 303,806: none sent, or `n/a` in some spelling. | `gleif-L1:hasValidationIdentifier`, from the record to the entry; there `gleif-L1:hasEntityID` | Its number there, as typed. |
| `conformity_flag` | varchar | Null on 1,684: not sent. | [`dd:conformityFlag`](rdf.md#conformityFlag) | GLEIF's [policy conformity flag](https://www.gleif.org/en/lei-data/access-and-use-lei-data/policy-conformity-flag): `CONFORMING` 1,916,800, `NON_CONFORMING` 1,350,316, `NOT_APPLICABLE` 275,428. Whether the registration is current and the parents are reported, not how good the data is. Can change without an update. |
| `spanish_cif` | varchar | Null on 3,383,759: only the Spanish issuer sends it. |  | Spanish tax number. |
| `french_siren` | varchar | Null on 3,404,549: only the French issuer sends it. |  | French company number (SIREN). Joins INSEE's Sirene register. |
| `french_legal_category_code` | varchar | Null on 3,404,549: only the French issuer sends it. |  | INSEE's legal category. |
| `nace_class_code` | varchar | Null on 3,403,397: only the French issuer sends it. |  | EU class of economic activity (NACE). |
| `french_naf_code` | varchar | Null on 3,403,397: only the French issuer sends it. |  | French sub-class of economic activity (NAF). |
| `french_fund_number` | varchar | Null on 3,529,903: only the French issuer sends it, for a fund. |  | Number of the fund. |
| `french_fund_manager_siren` | varchar | Null on 3,531,616: only the French issuer sends it, for a fund. |  | SIREN of the fund's manager. |
| `dd_effective_date` | date | Always. |  | UTC date of `dd_as_at_date`: a publish is a snapshot. |
| `dd_as_at_date` | timestamptz | Always. |  | The publish: GLEIF's cut-off in UTC, one for all nine tables. |
| `dd_sourced_at` | timestamptz | Always. |  | Start of the scrape that landed the publish. |

## `duckdata.data.gleif.golden_copy.lei_addresses`

| Field | Type | Presence | RDF | Semantics |
|---|---|---|---|---|
| `lei` | varchar | Always. | In the IRI of the address, `L1/L-{lei}-{address_suffix}` | Joins `lei_entities`. Two rows for 3,406,274 LEIs, more for 137,954. |
| `address_type` | varchar | Always. | Which predicate leads to it from the entity, in the order given: `gleif-L1:hasLegalAddress`, `gleif-L1:hasHeadquartersAddress`, `gleif-L1:hasAlternativeLanguageLegalAddress`, `gleif-L1:hasAlternativeLanguageHeadquartersAddress`, `gleif-L1:hasAutoASCIITransliteratedLegalAddress`, `gleif-L1:hasAutoASCIITransliteratedHeadquartersAddress`, `gleif-L1:hasPreferredASCIITransliteratedLegalAddress`, `gleif-L1:hasPreferredASCIITransliteratedHeadquartersAddress` | `LEGAL_ADDRESS` and `HEADQUARTERS_ADDRESS`, 3,544,228 each: one of both for every LEI. In another language `ALTERNATIVE_LANGUAGE_LEGAL_ADDRESS` 46,532 and `ALTERNATIVE_LANGUAGE_HEADQUARTERS_ADDRESS` 46,367. In ASCII, by a machine `AUTO_ASCII_TRANSLITERATED_LEGAL_ADDRESS` 85,623 and `AUTO_ASCII_TRANSLITERATED_HEADQUARTERS_ADDRESS` 85,835, by the entity `PREFERRED_ASCII_TRANSLITERATED_LEGAL_ADDRESS` 3,534 and `PREFERRED_ASCII_TRANSLITERATED_HEADQUARTERS_ADDRESS` 3,486. |
| `address_suffix` | varchar | Always. | In the IRI of the address | End of its IRI: `LAL` legal, `HQL` headquarters, `LAA` and `HQA` in another language, `LAT` and `HQT` in ASCII. |
| `address_language` | varchar | Null on 42,539: no tag sent. |  | Language tag as sent. |
| `address_line_1` | varchar | Always. | `gleif-base:hasAddressLine1` | Can hold the whole street address, or a care-of name: Apple's legal address starts `C/O C T Corporation System`. |
| `address_line_2` | varchar | Null on 5,134,770: not sent. | `gleif-base:hasAddressLine2` | As typed. |
| `address_line_3` | varchar | Null on 6,780,081: not sent. | `gleif-base:hasAddressLine3` | As typed. |
| `address_line_4` | varchar | Null on 7,243,467: not sent. | `gleif-base:hasAddressLine4` | As typed. |
| `address_number` | varchar | Null on 6,882,607: not sent apart from the lines. | `gleif-base:hasAddressNumber` | House number. |
| `address_number_within_building` | varchar | Null on 7,146,846: not sent apart from the lines. | `gleif-base:hasAddressNumberWithinBuilding` | Floor, suite or flat. |
| `mail_routing` | varchar | Null on 6,956,843: not sent. | `gleif-base:hasMailRouting` | Care-of or routing words. |
| `city` | varchar | Always. | `gleif-base:hasCity` | As typed, so spellings and case vary. |
| `region_code` | varchar | Null on 1,540,766: not sent. | `gleif-base:hasRegion` | ISO 3166-2, such as `US-CA`. On 22 it is of another country than `country_code`. |
| `country_code` | varchar | Always. | `gleif-base:hasCountry` | ISO 3166-1, two letters. |
| `postal_code` | varchar | Null on 91,573: not sent. | `gleif-base:hasPostalCode` | As typed. |
| `dd_effective_date` | date | Always. |  | UTC date of `dd_as_at_date`: a publish is a snapshot. |
| `dd_as_at_date` | timestamptz | Always. |  | The publish: GLEIF's cut-off in UTC, one for all nine tables. |
| `dd_sourced_at` | timestamptz | Always. |  | Start of the scrape that landed the publish. |

## `duckdata.data.gleif.golden_copy.lei_names`

| Field | Type | Presence | RDF | Semantics |
|---|---|---|---|---|
| `lei` | varchar | Always. | In the IRI of the entity | Joins `lei_entities`. 578,143 LEIs have one or more. |
| `name_type` | varchar | Always. | Which predicate: see `name` | `PREVIOUS_LEGAL_NAME` 291,041, `TRADING_OR_OPERATING_NAME` 164,894, `ALTERNATIVE_LANGUAGE_LEGAL_NAME` 57,789; the legal name in ASCII, by the entity `PREFERRED_ASCII_TRANSLITERATED_LEGAL_NAME` 96,691, by a machine `AUTO_ASCII_TRANSLITERATED_LEGAL_NAME` 71,845. |
| `name_no` | bigint | Always. |  | Counts an LEI's names of a type by their text, from 1 to 31. Says nothing of their age, and can change with the next publish. |
| `name` | varchar | Always. | By `name_type`: `gleif-L1:hasPreviousLegalName`, `gleif-L1:hasTradingOrOperatingName`, `gleif-L1:hasAlternativeLanguageLegalName`, `gleif-L1:hasPreferredASCIITransliteratedLegalName`, `gleif-L1:hasAutoASCIITransliteratedLegalName` | As sent. No date says when it was in use. |
| `name_language` | varchar | Null on 5,657: no tag sent. |  | Language tag as sent. |
| `dd_effective_date` | date | Always. |  | UTC date of `dd_as_at_date`: a publish is a snapshot. |
| `dd_as_at_date` | timestamptz | Always. |  | The publish: GLEIF's cut-off in UTC, one for all nine tables. |
| `dd_sourced_at` | timestamptz | Always. |  | Start of the scrape that landed the publish. |

## `duckdata.data.gleif.golden_copy.lei_events`

| Field | Type | Presence | RDF | Semantics |
|---|---|---|---|---|
| `lei` | varchar | Always. | In the IRI of the event, `L1/L{lei}-E{event_key}`; `gleif-base:hasEvent`, from the entity | Joins `lei_entities`. 766,098 LEIs have one or more. |
| `event_key` | varchar | Always. | In the IRI of the event | GLEIF's own hash (MD5) of the type and the recorded time as sent; `-2`, `-3` and so on for one that repeats both (5,090). |
| `event_type` | varchar | Always. |  | 19 types. `CHANGE_LEGAL_ADDRESS` 445,379, `CHANGE_HQ_ADDRESS` 431,067, `DISSOLUTION` 211,008, `CHANGE_LEGAL_NAME` 141,826, `CHANGE_LEGAL_FORM` 60,528, `MERGERS_AND_ACQUISITIONS` 45,823, `LIQUIDATION` 30,595, `CHANGE_OTHER_NAMES` 19,870, `ABSORPTION` 8,133, `BANKRUPTCY` 2,512, `DEMERGER` 811, `INSOLVENCY` 495, `VOLUNTARY_ARRANGEMENT` 289, `BREAKUP` 181, `SPINOFF` 40, `TRANSFORMATION_UMBRELLA_TO_STANDALONE` 13, `ACQUISITION_BRANCH` 12, `TRANSFORMATION_BRANCH_TO_SUBSIDIARY` 4, `TRANSFORMATION_SUBSIDIARY_TO_BRANCH` 3. |
| `event_type_iri` | varchar | Always. | `gleif-base:hasEventKind` | `event_type` as a term of the ontology. |
| `event_status` | varchar | Always. |  | `COMPLETED` 1,371,956, `IN_PROGRESS` 22,224, `WITHDRAWN_CANCELLED` 4,409: announced, and will not happen. |
| `event_status_iri` | varchar | Always. | `gleif-base:hasEventStatus` | `event_status` as a term of the ontology. |
| `effective_date` | date | Null on 3,462: not sent. | `gleif-base:hasEffectiveDate`, `xsd:date` | Day it took effect, [as the issuer meant it](clean_tables.md#the-day-an-issuer-meant). From the year 1 to 2076; 361 lie after the publish. |
| `recorded_at` | timestamptz | Always. | `gleif-base:hasRecordedDate`, `xsd:dateTime` | When the issuer recorded it. 1,384,564 of the events were recorded since 2022: earlier ones are mostly missing. |
| `validation_documents` | varchar | Always. |  | `SUPPORTING_DOCUMENTS`, `OTHER_OFFICIAL_DOCUMENTS`, `REGULATORY_FILING`, `ACCOUNTS_FILING`, `CONTRACTS`: the kind of document that shows it. |
| `validation_documents_iri` | varchar | Always. | `gleif-base:hasValidationDocuments` | `validation_documents` as a term of the ontology. |
| `validation_reference` | varchar | Null on 1,209,738: not sent. | `gleif-base:hasValidationReference` | The document or a link to it, as typed. |
| `group_type` | varchar | Always. |  | `STANDALONE` 1,379,721, or how the events of a group belong together: `CHANGE_LEGAL_FORM_AND_NAME` 18,262, `COMPLEX_CHANGE_LEGAL_FORM` 597, `REVERSE_TAKEOVER` 9. |
| `group_type_iri` | varchar | Null on 1,379,721: `group_type` is `STANDALONE`. | `gleif-L1:hasLegalEntityEventGroupKind`, of the group | `group_type` as a term of the ontology. |
| `group_id` | varchar | Null on 1,380,068: not sent; 569 of them name a `group_type` other than `STANDALONE`. | In the IRI of the group, `L1/L-{lei}-EG{group_id}`; `gleif-L1:hasGroupedEvent`, from the group to the event | The same for the events of an LEI that are one change. 222 `STANDALONE` events have one too: they are no group, and make none in RDF, so filter `group_type <> 'STANDALONE'`. |
| `group_sequence_no` | bigint | Null on 1,398,265: not sent. |  | Meant as the place in the group. Of no use: 313 of the 324 are on `STANDALONE` events, which are no group, and all but one are 1. |
| `affected_field_xpaths` | varchar[] | Always. |  | Which fields of the record it changed, as paths of the XML format. Empty on 1,350,046. |
| `affected_field_values` | varchar[] | Always. |  | A value for each of `affected_field_xpaths`, as sent. |
| `dd_effective_date` | date | Always. |  | UTC date of `dd_as_at_date`: a publish is a snapshot. |
| `dd_as_at_date` | timestamptz | Always. |  | The publish: GLEIF's cut-off in UTC, one for all nine tables. |
| `dd_sourced_at` | timestamptz | Always. |  | Start of the scrape that landed the publish. |

## `duckdata.data.gleif.golden_copy.lei_successors`

| Field | Type | Presence | RDF | Semantics |
|---|---|---|---|---|
| `lei` | varchar | Always. | In the IRI of the entity | The entity that has gone, or the LEI no longer to be used. Joins `lei_entities`. 54,140 LEIs. |
| `successor_no` | bigint | Always. |  | Counts an LEI's successors by their content, from 1 to 53. No rank. |
| `successor_lei` | varchar | Null on 18,832: only a name is given. | `gleif-base:hasSuccessor` | Joins `lei_entities.lei`, always. |
| `successor_name` | varchar | Null on 36,223: an LEI is given. | `gleif-base:hasSuccessorName` | As typed. Each row has an LEI or a name, never both. |
| `successor_name_language` | varchar | Null on 48,592: an LEI is given, or no tag sent. |  | Language tag as sent. |
| `dd_effective_date` | date | Always. |  | UTC date of `dd_as_at_date`: a publish is a snapshot. |
| `dd_as_at_date` | timestamptz | Always. |  | The publish: GLEIF's cut-off in UTC, one for all nine tables. |
| `dd_sourced_at` | timestamptz | Always. |  | Start of the scrape that landed the publish. |

## `duckdata.data.gleif.golden_copy.lei_other_validation_authorities`

| Field | Type | Presence | RDF | Semantics |
|---|---|---|---|---|
| `lei` | varchar | Always. | In the IRI of the record | Joins `lei_entities`. 304,447 LEIs. |
| `authority_no` | bigint | Always. |  | Counts an LEI's further registers by their content, from 1 to 5. No rank. |
| `authority_code` | varchar | Always. | In the IRI of the register entry; `gleif-L1:hasRegisteredAuthority` | From [GLEIF's list](https://www.gleif.org/en/lei-data/code-lists/gleif-registration-authorities-list), named in [`registration_authorities`](../code_lists/code_lists_clean_data_dictionary.md#duckdatadatagleifcode_listsregistration_authorities). `RA888888` 1,837: not on it yet. `RA999999` 3: none. Neither makes a register entry in RDF. |
| `authority_other` | varchar | Null on 331,299: not sent, mostly because the register is on the list. |  | The register in words. |
| `authority_entity_id` | varchar | Null on 378: none sent, or `n/a` in some spelling. | `gleif-L1:hasOtherValidationIdentifier`, from the record to the entry; there `gleif-L1:hasEntityID` | Its number there, as typed. |
| `dd_effective_date` | date | Always. |  | UTC date of `dd_as_at_date`: a publish is a snapshot. |
| `dd_as_at_date` | timestamptz | Always. |  | The publish: GLEIF's cut-off in UTC, one for all nine tables. |
| `dd_sourced_at` | timestamptz | Always. |  | Start of the scrape that landed the publish. |

## `duckdata.data.gleif.golden_copy.lei_relationships`

| Field | Type | Presence | RDF | Semantics |
|---|---|---|---|---|
| `child_lei` | varchar | Always. | `gleif-L2:hasChild`; in the IRI of the relationship, `L2/R-{child_lei}-{parent_lei}-{relationship_suffix}`, and of its record, the same and `-REC`, which `gleif-base:records` the relationship | The consolidated entity, branch, managed fund, sub-fund or feeder fund. Joins `lei_entities.lei`. 308,003 of them, each at most once for a type. |
| `parent_lei` | varchar | Always. | `gleif-L2:hasParent`; [`dd:hasDirectParent`](rdf.md#hasDirectParent), [`dd:hasUltimateParent`](rdf.md#hasUltimateParent), from the child | The parent, head office, manager, umbrella or master fund. Joins `lei_entities.lei`, but for 4 rows. 79,104 of them. On 3,286 rows it is the child itself, 3,271 of them funds that manage themselves. |
| `relationship_type` | varchar | Always. |  | `IS_FUND-MANAGED_BY` 154,204, with a hyphen; `IS_ULTIMATELY_CONSOLIDATED_BY` 134,339; `IS_DIRECTLY_CONSOLIDATED_BY` 128,140; `IS_SUBFUND_OF` 75,756; `IS_INTERNATIONAL_BRANCH_OF` 2,029; `IS_FEEDER_TO` 1,425. Read it from the child to the parent. |
| `relationship_suffix` | varchar | Always. | In the IRI of the relationship | Its type in one letter, as in GLEIF's IRIs: `M`, `U`, `D`, `S`, `I`, `F`, in the order above. |
| `relationship_type_iri` | varchar | Always. | `rdf:type` | `relationship_type` as a class of the ontology. |
| `relationship_status` | varchar | Always. |  | `ACTIVE` 495,457, `NULL` 377, a word: does not apply, `INACTIVE` 59. An ended one mostly leaves the file. |
| `relationship_status_iri` | varchar | Always. | `gleif-L2:hasRelationshipStatus` | `relationship_status` as a term of the ontology. |
| `accounting_standards` | varchar[] | Always. |  | Standards of the accounts that consolidate the child: `IFRS`, `US_GAAP`, `OTHER_ACCOUNTING_STANDARD`, `GOVERNMENT_ACCOUNTING_STANDARD`. Empty on 352,022, of which 10,597 were sent a qualifier that names no standard; two on 37. |
| `accounting_standard_iris` | varchar[] | Always. | `gleif-L2:hasAccountingStandard`, one for each | `accounting_standards` as terms of the ontology. |
| `measurement_method` | varchar | Null on 442,197: no quantifier sent. |  | What `quantifier_amount` measures: `ACCOUNTING_CONSOLIDATION`. |
| `quantifier_amount` | double | Null on 442,197: no quantifier sent. |  | As sent, from 0 to 213,800; 100 on 43,504, over 100 on 16. No reliable share of ownership. |
| `quantifier_units` | varchar | Null on 462,576: no unit sent. |  | `PERCENTAGE`. |
| `initial_registration_at` | timestamptz | Always. | `gleif-base:hasInitialRegistrationDate`, `xsd:dateTime` | When the relationship was first registered. Not when it began: see `lei_relationship_periods`. |
| `last_update_at` | timestamptz | Always. | `gleif-base:hasLastUpdateDate`, `xsd:dateTime` | When the issuer last changed the record. |
| `next_renewal_at` | timestamptz | Always. | `gleif-base:hasNextRenewalDate`, `xsd:dateTime` | When it is next due to be checked. |
| `registration_status` | varchar | Always. |  | Of the record, not the relationship. `PUBLISHED` 390,924, `LAPSED` 104,960 (not renewed), `PENDING_ARCHIVAL` 8, `PENDING_TRANSFER` 1. |
| `registration_status_iri` | varchar | Always. | `gleif-base:hasRegistrationStatus` | `registration_status` as a term of the ontology, `gleif-L2:RegistrationStatus...`. |
| `managing_lou_lei` | varchar | Always. | `gleif-L1:hasManagingLOU` | LEI of the issuer that keeps the record. Joins `lei_entities.lei`. |
| `validation_sources` | varchar | Always. |  | `FULLY_CORROBORATED` (by public sources), `PARTIALLY_CORROBORATED`, `ENTITY_SUPPLIED_ONLY` (rests on what the entity said): 335,889, 17,568 and 142,436. |
| `validation_sources_iri` | varchar | Always. | `gleif-L2:hasValidationSources` | `validation_sources` as a term of the ontology, of `gleif-L1`. |
| `validation_documents` | varchar | Always. |  | `SUPPORTING_DOCUMENTS`, `OTHER_OFFICIAL_DOCUMENTS`, `REGULATORY_FILING`, `ACCOUNTS_FILING`, `CONTRACTS`: the kind of document that shows it. |
| `validation_documents_iri` | varchar | Always. | `gleif-base:hasValidationDocuments` | `validation_documents` as a term of the ontology. |
| `validation_reference` | varchar | Null on 397,329: not sent. | `gleif-base:hasValidationReference` | The document or a link to it, as typed. |
| `dd_effective_date` | date | Always. |  | UTC date of `dd_as_at_date`: a publish is a snapshot. |
| `dd_as_at_date` | timestamptz | Always. |  | The publish: GLEIF's cut-off in UTC, one for all nine tables. |
| `dd_sourced_at` | timestamptz | Always. |  | Start of the scrape that landed the publish. |

## `duckdata.data.gleif.golden_copy.lei_relationship_periods`

| Field | Type | Presence | RDF | Semantics |
|---|---|---|---|---|
| `child_lei` | varchar | Always. | In the IRI of the period, the relationship's and `-{period_type}-{period_no}` | With `parent_lei` and `relationship_suffix` joins `lei_relationships`. |
| `parent_lei` | varchar | Always. | In the IRI of the period | See `child_lei`. |
| `relationship_type` | varchar | Always. |  | As in `lei_relationships`. |
| `relationship_suffix` | varchar | Always. | In the IRI of the period | As in `lei_relationships`. |
| `period_type` | varchar | Always. | Which predicate leads to it: `gleif-L2:hasRelationshipPeriod` from the relationship, `gleif-L2:hasAccountingPeriod` or `gleif-L2:hasDocumentFilingPeriod` from its record | `RELATIONSHIP_PERIOD` 495,819, how long it has held; `ACCOUNTING_PERIOD` 263,579, the accounts that show it; `DOCUMENT_FILING_PERIOD` 112,019, the filing of the document that shows it. |
| `period_no` | bigint | Always. | In the IRI of the period | Counts a relationship's periods of a type by their content; 2 on 5 accounting periods, else 1. |
| `start_date` | date | Null on 711: not sent. | `gleif-base:hasStart`, `xsd:date` | First day, [as the issuer meant it](clean_tables.md#the-day-an-issuer-meant). Some are typing errors: from the year 10 to 9999. |
| `end_date` | date | Null on 598,896: not sent; for a relationship period, still going on (495,796). | `gleif-base:hasEnd`, `xsd:date` | Last day, by the same rule. |
| `dd_effective_date` | date | Always. |  | UTC date of `dd_as_at_date`: a publish is a snapshot. |
| `dd_as_at_date` | timestamptz | Always. |  | The publish: GLEIF's cut-off in UTC, one for all nine tables. |
| `dd_sourced_at` | timestamptz | Always. |  | Start of the scrape that landed the publish. |

## `duckdata.data.gleif.golden_copy.lei_reporting_exceptions`

| Field | Type | Presence | RDF | Semantics |
|---|---|---|---|---|
| `lei` | varchar | Always. | `gleif-repex:hasReportingEntity`; in the IRI of the exception, `ReportingException/X-{lei}-{exception_suffix}` | Joins `lei_entities`, always. 3,303,921 LEIs. |
| `exception_category` | varchar | Always. |  | Which parent is missing: `DIRECT_ACCOUNTING_CONSOLIDATION_PARENT` 3,294,276, `ULTIMATE_ACCOUNTING_CONSOLIDATION_PARENT` 3,287,008. |
| `exception_suffix` | varchar | Always. | In the IRI of the exception | `D` direct, `U` ultimate. |
| `exception_category_iri` | varchar | Always. | `rdf:type` | `exception_category` as a class of the ontology. |
| `exception_reasons` | varchar[] | Always. |  | One on 6,567,766 rows, up to 8; 164 repeat one. `NATURAL_PERSONS`: people control it, with no entity between that would consolidate it. `NON_CONSOLIDATING`: the entities that control it need no consolidated accounts. `NO_KNOWN_PERSON`: nobody known controls it, as with wide shareholding. `NO_LEI`: the parent does not consent to have an LEI. `NON_PUBLIC`: may not be disclosed. The last replaced five that some rows still have: `CONSENT_NOT_OBTAINED`, `BINDING_LEGAL_COMMITMENTS`, `DETRIMENT_NOT_EXCLUDED`, `DISCLOSURE_DETRIMENTAL`, `LEGAL_OBSTACLES`. |
| `exception_reason_iris` | varchar[] | Always. | `gleif-repex:hasExceptionReason`, one for each that differs | `exception_reasons` as terms of the ontology. |
| `exception_references` | varchar[] | Always. | `gleif-repex:hasExceptionReference`, one for each that differs | Free text, as typed: meant for the law relied on, mostly the reason in words, or a parent's name. Empty on 6,578,299. |
| `dd_effective_date` | date | Always. |  | UTC date of `dd_as_at_date`: a publish is a snapshot. |
| `dd_as_at_date` | timestamptz | Always. |  | The publish: GLEIF's cut-off in UTC, one for all nine tables. |
| `dd_sourced_at` | timestamptz | Always. |  | Start of the scrape that landed the publish. |
