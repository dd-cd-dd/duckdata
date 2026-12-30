# Golden Copy: raw tables data dictionary (`duckdata.raw.gleif.golden_copy.*`)

Types from [V36](../../../../incubator/V36__raw_gleif_golden_copy.sql). How each table is fetched and landed: [sourcing file](../../../sourcing/gleif/GOLDEN_COPY_lei_level_1_and_2.md#raw-tables). Meanings follow GLEIF's [LEI-CDF 3.1](https://www.gleif.org/en/lei-data/access-and-use-lei-data/level-1-data-lei-cdf-3-1-format), [RR-CDF 2.1](https://www.gleif.org/en/lei-data/access-and-use-lei-data/level-2-data-relationship-record-rr-cdf-2-1-format), [Reporting Exceptions 2.1](https://www.gleif.org/en/lei-data/access-and-use-lei-data/level-2-data-reporting-exceptions-2-1-format), [Data Dictionary](https://www.gleif.org/lei-data/access-and-use-lei-data/gleif-data-dictionary/2025-11-18_gleif-data-dictionary_v1.2_final.pdf) and [validation rules](https://www.gleif.org/lei-data/access-and-use-lei-data/level-1-data-lei-cdf-3-1-format/2026-09-30_state-transition-validation-rules_2.8.6-final.pdf). Presence is the rows of the publish of 2026-12-30 16:00 UTC that have the path; keys hold within one landing ([current landing](../../../dev/ARCHITECTURE.md#landings)).

## Tables

| Table | One row per | Key | Rows |
|---|---|---|---:|
| [`duckdata.raw.gleif.golden_copy.lei2`](#duckdatarawgleifgolden_copylei2) | LEI: an entity and its registration | `lei` | 3,544,228 |
| [`duckdata.raw.gleif.golden_copy.rr`](#duckdatarawgleifgolden_copyrr) | Relationship: a child, a parent, a type | `/StartNode/NodeID/$`, `/RelationshipType/$` of `relationship` | 495,893 |
| [`duckdata.raw.gleif.golden_copy.repex`](#duckdatarawgleifgolden_copyrepex) | Level at which an LEI reports no parent | `lei`, `exceptioncategory` | 6,581,284 |

## How to read a path

| Written | Means | Example |
|---|---|---|
| `/A/B/$` | The text of an element, as a JSON pointer into the column of the heading | `entity->>'/LegalName/$'` |
| `/A/@x` | An attribute | `entity->>'/LegalName/@xml:lang'` |
| Type text | A string: dates, numbers and codes too | `'2024-02-06T21:03:04'` |
| Type array | Always an array of objects, also when it has one. A path in the section of an array starts at one item | `unnest(from_json(entity->'/SuccessorEntity', '["json"]'))` |
| Type object or array | An object when there is one, an array when there are more | See [periods](relationships_and_exceptions.md#periods) |
| Presence | For a path within an array: rows with at least one item that has it | |

## Lineage columns (last three of every table; model: [ARCHITECTURE.md](../../../dev/ARCHITECTURE.md#lineage))

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `dd_effective_date` | date | Always. | The UTC date of `dd_as_at_date`. |
| `dd_as_at_date` | timestamptz | Always. | The publish: its cut-off, at 00:00, 08:00 or 16:00 UTC. The same in the three tables. |
| `dd_sourced_at` | timestamptz | Always. | The start of the run that landed it. The same in the three tables. |

## duckdata.raw.gleif.golden_copy.lei2

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `lei` | varchar | Always. | The [LEI](codes_and_identifiers.md#the-lei): 20 characters. Never deleted, whatever becomes of the entity. |
| `entity` | json | Always. | Who the entity is: [names](#lei2entity-names-form-and-status), [addresses](#lei2entity-legal-address), [successors](#lei2entity-successorentity), [events](#lei2entity-legalentityevents). |
| `registration` | json | Always. | The state of the LEI's [registration](#lei2registration) and who checked it. |
| `extension` | json | Always; the JSON value `null` on 50. | What GLEIF and two countries' issuers [add](#lei2extension) to the format. |

### lei2.entity: names, form and status

| Path | Type | Presence | Semantics |
|---|---|---|---|
| `/LegalName/$` | text | Always. | Official name, in the register's language and script. Not unique. |
| `/LegalName/@xml:lang` | text | 3,522,953 (99%). | Language of the name: 216 tags. |
| `/OtherEntityNames/OtherEntityName` | array | 439,578 (12%). | [Other names](#lei2entity-otherentityname). |
| `/TransliteratedOtherEntityNames/TransliteratedOtherEntityName` | array | 167,314 (5%). | [Names in ASCII](#lei2entity-transliteratedotherentityname). |
| `/OtherAddresses/OtherAddress` | array | 47,514 (1%). | [Addresses in another language](#lei2entity-otheraddress). |
| `/TransliteratedOtherAddresses/TransliteratedOtherAddress` | array | 90,480 (3%). | [Addresses in ASCII](#lei2entity-transliteratedotheraddress). |
| `/RegistrationAuthority/RegistrationAuthorityID/$` | text | Always. | The business register, as a [GLEIF code](codes_and_identifiers.md#registration-authorities): `RA000598`. `RA999999`: none. |
| `/RegistrationAuthority/OtherRegistrationAuthorityID/$` | text | 3,962 (0.1%). | Name of a register that has no code yet; goes with `RA888888`. |
| `/RegistrationAuthority/RegistrationAuthorityEntityID/$` | text | 3,244,473 (92%). | The entity's [number in that register](codes_and_identifiers.md#registration-authorities). |
| `/LegalJurisdiction/$` | text | 3,544,224 (over 99%). | Where the legal form originates: a [country, or country and subdivision](codes_and_identifiers.md#jurisdictions). Not the address. |
| `/EntityCategory/$` | text | Always. | `GENERAL`, `FUND`, `BRANCH`, `SOLE_PROPRIETOR`, `RESIDENT_GOVERNMENT_ENTITY` or `INTERNATIONAL_ORGANIZATION` ([counts](codes_and_identifiers.md#categories)). |
| `/EntitySubCategory/$` | text | 7,315 (0.2%). | Level of government. Only on `RESIDENT_GOVERNMENT_ENTITY`, and not on all. |
| `/LegalForm/EntityLegalFormCode/$` | text | Always. | [ISO 20275 code](codes_and_identifiers.md#legal-forms) of the legal form. `8888`: no code yet; `9999`: no separate form. |
| `/LegalForm/OtherLegalForm/$` | text | 406,943 (11%). | The form in words. Meant for `8888` and `9999`; also beside a real code on 2,201. |
| `/EntityStatus/$` | text | Always. | `ACTIVE`, `INACTIVE` or the text `NULL`: is the [entity](codes_and_identifiers.md#entity-status) operating. |
| `/EntityCreationDate/$` | text | 2,946,978 (83%). | When the entity was founded, a [day sent as a midnight](README.md#days-sent-as-midnights). On every `ISSUED` record but 453; on 60% of `LAPSED` ones. |
| `/SuccessorEntity` | array | 54,140 (2%). | [Who took over](#lei2entity-successorentity). |
| `/LegalEntityEvents/LegalEntityEvent` | array | 766,098 (22%). | [Changes, mergers, dissolutions](#lei2entity-legalentityevents). |

### lei2.entity: legal address

| Path | Type | Presence | Semantics |
|---|---|---|---|
| `/LegalAddress/@xml:lang` | text | 3,522,960 (99%). | Language of the address, as a tag such as `en`. |
| `/LegalAddress/FirstAddressLine/$` | text | Always. | First line of the address. |
| `/LegalAddress/AdditionalAddressLine` | array | 1,107,477 (31%). | Up to three further lines, each `{"$": ...}`. |
| `/LegalAddress/AddressNumber/$` | text | 235,384 (7%). | Building number, where the issuer splits it out; often it stands in the first line instead. |
| `/LegalAddress/AddressNumberWithinBuilding/$` | text | 104,789 (3%). | Floor, suite or flat, where split out. |
| `/LegalAddress/MailRouting/$` | text | 160,291 (5%). | Routing or "care of" line: signals that the address is another party's. |
| `/LegalAddress/City/$` | text | Always. | City of the registered address. |
| `/LegalAddress/Region/$` | text | 2,795,019 (79%). | ISO 3166-2 subdivision, such as `US-CA`. Missing on 90% of Dutch addresses and 18% of Indian ones, 0.1% of US ones. |
| `/LegalAddress/Country/$` | text | Always. | ISO 3166-1 alpha-2 country. |
| `/LegalAddress/PostalCode/$` | text | 3,498,914 (99%). | Postal code, as written locally. Missing most often in AE, HK and IE. |

### lei2.entity: headquarters address

| Path | Type | Presence | Semantics |
|---|---|---|---|
| `/HeadquartersAddress/@xml:lang` | text | 3,522,960 (99%). | As `/LegalAddress/@xml:lang`. |
| `/HeadquartersAddress/FirstAddressLine/$` | text | Always. | First line of the main office. For a fund the rules ask for its manager's address, for a branch the head office's. |
| `/HeadquartersAddress/AdditionalAddressLine` | array | 1,036,138 (29%). | As `/LegalAddress/AdditionalAddressLine`. |
| `/HeadquartersAddress/AddressNumber/$` | text | 235,119 (7%). | As `/LegalAddress/AddressNumber/$`. |
| `/HeadquartersAddress/AddressNumberWithinBuilding/$` | text | 101,966 (3%). | As `/LegalAddress/AddressNumberWithinBuilding/$`. |
| `/HeadquartersAddress/MailRouting/$` | text | 187,162 (5%). | As `/LegalAddress/MailRouting/$`. |
| `/HeadquartersAddress/City/$` | text | Always. | As `/LegalAddress/City/$`. |
| `/HeadquartersAddress/Region/$` | text | 2,816,301 (79%). | As `/LegalAddress/Region/$`. |
| `/HeadquartersAddress/Country/$` | text | Always. | As `/LegalAddress/Country/$`; another country than there on 68,197 rows. |
| `/HeadquartersAddress/PostalCode/$` | text | 3,499,524 (99%). | As `/LegalAddress/PostalCode/$`. |

### lei2.entity: OtherEntityName

| Path | Type | Presence | Semantics |
|---|---|---|---|
| `/$` | text | 439,578 (12%). | The name. |
| `/@xml:lang` | text | 434,739 (12%). | Its language. |
| `/@type` | text | 439,578 (12%). | `PREVIOUS_LEGAL_NAME` (291,041 items), `TRADING_OR_OPERATING_NAME` (164,894), `ALTERNATIVE_LANGUAGE_LEGAL_NAME` (57,789). |

### lei2.entity: TransliteratedOtherEntityName

| Path | Type | Presence | Semantics |
|---|---|---|---|
| `/$` | text | 167,314 (5%). | The legal name in ASCII. |
| `/@xml:lang` | text | 167,306 (5%). | Its language. |
| `/@type` | text | 167,314 (5%). | `PREFERRED_ASCII_TRANSLITERATED_LEGAL_NAME`, given by the entity (96,691 items); `AUTO_ASCII_TRANSLITERATED_LEGAL_NAME`, made by the issuer (71,845). |

### lei2.entity: OtherAddress

| Path | Type | Presence | Semantics |
|---|---|---|---|
| `/@type` | text | 47,514 (1%). | `ALTERNATIVE_LANGUAGE_LEGAL_ADDRESS` (46,532 items) or `ALTERNATIVE_LANGUAGE_HEADQUARTERS_ADDRESS` (46,367): the same place in another language. |
| `/@xml:lang` | text | 47,514 (1%). | As `/LegalAddress/@xml:lang`. |
| `/FirstAddressLine/$` | text | 47,514 (1%). | As `/LegalAddress/FirstAddressLine/$`. |
| `/AdditionalAddressLine` | array | 9,835 (0.3%). | As `/LegalAddress/AdditionalAddressLine`. |
| `/AddressNumber/$` | text | 6 (under 0.1%). | As `/LegalAddress/AddressNumber/$`. |
| `/AddressNumberWithinBuilding/$` | text | 18 (under 0.1%). | As `/LegalAddress/AddressNumberWithinBuilding/$`. |
| `/MailRouting/$` | text | 68 (under 0.1%). | As `/LegalAddress/MailRouting/$`. |
| `/City/$` | text | 47,514 (1%). | As `/LegalAddress/City/$`. |
| `/Region/$` | text | 28,291 (0.8%). | As `/LegalAddress/Region/$`. |
| `/Country/$` | text | 47,514 (1%). | As `/LegalAddress/Country/$`. |
| `/PostalCode/$` | text | 46,821 (1%). | As `/LegalAddress/PostalCode/$`. |

### lei2.entity: TransliteratedOtherAddress

| Path | Type | Presence | Semantics |
|---|---|---|---|
| `/@type` | text | 90,480 (3%). | `AUTO_ASCII_TRANSLITERATED_HEADQUARTERS_ADDRESS` (85,835 items), `AUTO_ASCII_TRANSLITERATED_LEGAL_ADDRESS` (85,623), `PREFERRED_ASCII_TRANSLITERATED_LEGAL_ADDRESS` (3,534), `PREFERRED_ASCII_TRANSLITERATED_HEADQUARTERS_ADDRESS` (3,486). |
| `/@xml:lang` | text | 90,479 (3%). | As `/LegalAddress/@xml:lang`. |
| `/FirstAddressLine/$` | text | 90,480 (3%). | As `/LegalAddress/FirstAddressLine/$`. |
| `/AdditionalAddressLine` | array | 32,816 (0.9%). | As `/LegalAddress/AdditionalAddressLine`. |
| `/AddressNumber/$` | text | 3,424 (0.1%). | As `/LegalAddress/AddressNumber/$`. |
| `/AddressNumberWithinBuilding/$` | text | 3,186 (0.1%). | As `/LegalAddress/AddressNumberWithinBuilding/$`. |
| `/MailRouting/$` | text | 28,754 (0.8%). | As `/LegalAddress/MailRouting/$`. |
| `/City/$` | text | 90,480 (3%). | As `/LegalAddress/City/$`. |
| `/Region/$` | text | 78,013 (2%). | As `/LegalAddress/Region/$`. |
| `/Country/$` | text | 90,480 (3%). | As `/LegalAddress/Country/$`. |
| `/PostalCode/$` | text | 90,367 (3%). | As `/LegalAddress/PostalCode/$`. |

### lei2.entity: SuccessorEntity

| Path | Type | Presence | Semantics |
|---|---|---|---|
| `/SuccessorLEI/$` | text | 36,052 (1%). | LEI of the entity that survives. An item has this or a name, never both. |
| `/SuccessorEntityName/$` | text | 18,256 (0.5%). | Its name, where it has no LEI. |
| `/SuccessorEntityName/@xml:lang` | text | 5,922 (0.2%). | Language of that name. |

### lei2.entity: LegalEntityEvents

| Path | Type | Presence | Semantics |
|---|---|---|---|
| `/LegalEntityEventType/$` | text | 766,098 (22%). | What happened, one of 19 codes seen: `CHANGE_LEGAL_ADDRESS` (445,379 items), `CHANGE_HQ_ADDRESS` (431,067), `DISSOLUTION` (211,008), `CHANGE_LEGAL_NAME` (141,826), `CHANGE_LEGAL_FORM` (60,528), `MERGERS_AND_ACQUISITIONS` (45,823), `LIQUIDATION` (30,595), `CHANGE_OTHER_NAMES` (19,870) and rarer ones. Defined in the rules, 3.30. |
| `/LegalEntityEventEffectiveDate/$` | text | 764,381 (22%). | When it took legal effect, a [day sent as a midnight](README.md#days-sent-as-midnights). May repeat the recorded date where the day is unknown. |
| `/LegalEntityEventRecordedDate/$` | text | 766,098 (22%). | When the issuer recorded it. Sort by this: ten or more items are not in order. |
| `/@event_status` | text | 766,098 (22%). | `COMPLETED` (1,371,956 items), `IN_PROGRESS` (22,224), `WITHDRAWN_CANCELLED` (4,409). A finished event is a second item beside the one in progress. |
| `/@group_type` | text | 766,098 (22%). | `STANDALONE`, or the kind of group the event is part of: `CHANGE_LEGAL_FORM_AND_NAME`, `COMPLEX_CHANGE_LEGAL_FORM`, `REVERSE_TAKEOVER`. |
| `/@group_id` | text | 9,056 (0.3%). | Same text on the events of one group. |
| `/@group_sequence_no` | text | 316 (under 0.1%). | Meant as the order within a group, from 1. Of no use here: 313 of the 324 items are on `STANDALONE` events, which have no group, and all but one say 1. |
| `/ValidationDocuments/$` | text | 766,098 (22%). | Kind of proof: `SUPPORTING_DOCUMENTS`, `OTHER_OFFICIAL_DOCUMENTS`, `REGULATORY_FILING`, `ACCOUNTS_FILING`, `CONTRACTS`. |
| `/ValidationReference/$` | text | 104,191 (3%). | Which document: free text, often a URL. |
| `/AffectedFields/AffectedField` | array | 48,105 (1%). | Fields the event changes, each `{"@field_xpath": ..., "$": ...}`: the XPath of the field in the XML format, and its new value. |

### lei2.registration

| Path | Type | Presence | Semantics |
|---|---|---|---|
| `/InitialRegistrationDate/$` | text | Always. | When the LEI was first issued. |
| `/LastUpdateDate/$` | text | Always. | When the issuer last changed the record. Does not move with [every change](../../../sourcing/gleif/GOLDEN_COPY_lei_level_1_and_2.md#lineage-columns). |
| `/RegistrationStatus/$` | text | Always. | State of the [registration](codes_and_identifiers.md#registration-status): `ISSUED`, `LAPSED`, `RETIRED`, `DUPLICATE`, `ANNULLED`, `PENDING_TRANSFER`, `PENDING_ARCHIVAL`. |
| `/NextRenewalDate/$` | text | Always. | When the registration is due for renewal. Past on a `LAPSED` one: it says since when. |
| `/ManagingLOU/$` | text | Always. | LEI of the [issuer](codes_and_identifiers.md#issuers) that keeps the record. |
| `/ValidationSources/$` | text | 3,544,027 (over 99%). | How far the issuer checked the record against public sources: `FULLY_CORROBORATED` (3,126,603), `ENTITY_SUPPLIED_ONLY` (274,201), `PARTIALLY_CORROBORATED` (143,223). |
| `/ValidationAuthority/ValidationAuthorityID/$` | text | Always. | The register it was checked against, as a [GLEIF code](codes_and_identifiers.md#registration-authorities). The same as the entity's own on 99%. |
| `/ValidationAuthority/OtherValidationAuthorityID/$` | text | 4,578 (0.1%). | Name of a source that has no code. |
| `/ValidationAuthority/ValidationAuthorityEntityID/$` | text | 3,241,012 (91%). | The entity's number there. |
| `/OtherValidationAuthorities/OtherValidationAuthority` | array | 304,447 (9%). | [Further sources](#lei2registration-othervalidationauthority), up to five. |

### lei2.registration: OtherValidationAuthority

| Path | Type | Presence | Semantics |
|---|---|---|---|
| `/ValidationAuthorityID/$` | text | 304,447 (9%). | A further register, as a GLEIF code. |
| `/OtherValidationAuthorityID/$` | text | 128 (under 0.1%). | Name of a source that has no code. |
| `/ValidationAuthorityEntityID/$` | text | 304,072 (9%). | The entity's number there. |

### lei2.extension

| Path | Type | Presence | Semantics |
|---|---|---|---|
| `/gleif:conformity/gleif:conformityflag/$` | text | 3,542,544 (over 99%). | GLEIF's [policy conformity flag](https://www.gleif.org/en/lei-data/access-and-use-lei-data/policy-conformity-flag): `CONFORMING` (1,916,800), `NON_CONFORMING` (1,350,316), `NOT_APPLICABLE` (275,428). Registration current and parents reported; not whether the data is right. |
| `/gleif:Geocoding` | object or array | 2,890,730 (82%). | [Geocoded addresses](#lei2extension-gleifgeocoding), added by GLEIF. |
| `/ext:CIF/$` | text | 160,469 (5%). | [Spanish tax number](codes_and_identifiers.md#siren-and-cif), nine characters. |
| `/leifr:SIREN/$` | text | 139,679 (4%). | [French business number](codes_and_identifiers.md#siren-and-cif), nine digits. |
| `/leifr:LegalFormCodification/$` | text | 139,679 (4%). | French legal category at two digits, [INSEE's list](https://www.insee.fr/fr/information/2028129). |
| `/leifr:LegalFormCodification/@uri` | text | 139,679 (4%). | Always `http://id.insee.fr/codes/cj/n2`, the name of that list. |
| `/leifr:EconomicActivity/leifr:NACEClassCode/$` | text | 140,831 (4%). | Activity as a NACE class: `68.20`. French entities only. |
| `/leifr:EconomicActivity/leifr:SousClasseNAF/$` | text | 140,831 (4%). | Activity as a French [NAF](https://www.insee.fr/fr/information/2120875) subclass: `68.20B`. |
| `/leifr:FundNumber/$` | text | 14,325 (0.4%). | Number of a French fund: `FCP20240078`. Who assigns it is unverified. |
| `/leifr:FundManagerBusinessRegisterID/$` | text | 12,612 (0.4%). | Nine digits on a French fund, by its name the SIREN of its manager. |

### lei2.extension: gleif:Geocoding

| Path | Type | Presence | Semantics |
|---|---|---|---|
| `/gleif:original_address/$` | text | 2,890,729 (82%). | The address that was looked up, as one line. Says which address the item is for: nothing else does. |
| `/gleif:geocoding_date/$` | text | 2,890,730 (82%). | When, without a zone: 2016-05-12 to 2026-12-30. |
| `/gleif:geocoding_failed/$` | text | 342,862 (10%). | Why there is no result: `No geocoding results`, a timeout. Leave out items that have this path: most have no other result, but 26,233 of them, on 24,234 LEIs, have the coordinates and relevance `0.0`. |
| `/gleif:lat/$` | text | 2,617,797 (74%). | Latitude of the match, or `0.0` on some items where the geocoding failed. |
| `/gleif:lng/$` | text | 2,617,797 (74%). | Longitude of the match, or `0.0` on the same failed items. |
| `/gleif:relevance/$` | text | 2,617,799 (74%). | The geocoder's score, 0 to 1. A low one can be another place. |
| `/gleif:match_level/$` | text | 2,607,513 (74%). | How fine the match is: `houseNumber`, `street`, `city` and others. |
| `/gleif:match_type/$` | text | 2,146,750 (61%). | `pointAddress`, `interpolated` or `PA`, for a house number. `PA` is not explained by GLEIF. |
| `/gleif:formatted_address/$` | text | 2,607,513 (74%). | The matched address as one line. |
| `/gleif:bounding_box/$` | text | 2,567,538 (72%). | Corners of the area to show on a map, as text. |
| `/gleif:mapped_location_id/$` | text | 2,607,513 (74%). | The geocoder's own id of the place. |
| `/gleif:mapped_street/$` | text | 2,316,915 (65%). | Street of the match. |
| `/gleif:mapped_housenumber/$` | text | 2,146,958 (61%). | House number of the match. |
| `/gleif:mapped_postalcode/$` | text | 2,509,610 (71%). | Postal code of the match. |
| `/gleif:mapped_city/$` | text | 2,605,039 (74%). | City of the match. |
| `/gleif:mapped_district/$` | text | 1,653,403 (47%). | District of the match. |
| `/gleif:mapped_state/$` | text | 2,364,722 (67%). | State of the match, `CA`; not an ISO 3166-2 code. |
| `/gleif:mapped_country/$` | text | 2,607,488 (74%). | Country of the match, ISO 3166-1 alpha-3: `USA`. |

## duckdata.raw.gleif.golden_copy.rr

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `relationship` | json | Always. | [Who, whom, how and since when](#rrrelationship). |
| `registration` | json | Always. | The state of the [relationship record](#rrregistration), and how it was checked. |

### rr.relationship

| Path | Type | Presence | Semantics |
|---|---|---|---|
| `/StartNode/NodeID/$` | text | Always. | LEI of the child: the entity that reports. Always in `lei2`. |
| `/StartNode/NodeIDType/$` | text | Always. | Always `LEI`. |
| `/EndNode/NodeID/$` | text | Always. | LEI of the [parent, manager, umbrella, master or head office](relationships_and_exceptions.md#six-types). Not in `lei2` on 4. |
| `/EndNode/NodeIDType/$` | text | Always. | Always `LEI`. |
| `/RelationshipType/$` | text | Always. | One of [six types](relationships_and_exceptions.md#six-types). `IS_FUND-MANAGED_BY` has a hyphen. |
| `/RelationshipStatus/$` | text | Always. | `ACTIVE` (495,457), the text `NULL` (377) or `INACTIVE` (59): is the [relationship](relationships_and_exceptions.md#status) current. |
| `/RelationshipPeriods/RelationshipPeriod` | object or array | 495,821 (over 99%). | [Periods](relationships_and_exceptions.md#periods). |
| `/RelationshipQualifiers/RelationshipQualifier` | array | 154,468 (31%). | [Accounting standard](#rrrelationship-relationshipqualifier). |
| `/RelationshipQuantifiers/RelationshipQuantifier` | array | 53,696 (11%). | [A figure](#rrrelationship-relationshipquantifier), rarely useful. |

### rr.relationship: RelationshipPeriod

| Path | Type | Presence | Semantics |
|---|---|---|---|
| `/PeriodType/$` | text | 495,821 (over 99%). | `RELATIONSHIP_PERIOD`: the relationship itself. `ACCOUNTING_PERIOD`: the accounts that prove it. `DOCUMENT_FILING_PERIOD`: the filing of the proof. |
| `/StartDate/$` | text | 495,566 (over 99%). | Its first day, a [day sent as a midnight](README.md#days-sent-as-midnights). |
| `/EndDate/$` | text | 261,850 (53%). | Its last day. Of the relationship's own period, only on 23 rows. |

### rr.relationship: RelationshipQualifier

| Path | Type | Presence | Semantics |
|---|---|---|---|
| `/QualifierDimension/$` | text | 154,468 (31%). | Always `ACCOUNTING_STANDARD`. |
| `/QualifierCategory/$` | text | 143,871 (29%). | The parent's accounting standard: `IFRS` (72,308 items), `OTHER_ACCOUNTING_STANDARD` (55,679), `US_GAAP` (15,688), `GOVERNMENT_ACCOUNTING_STANDARD` (233). |

### rr.relationship: RelationshipQuantifier

| Path | Type | Presence | Semantics |
|---|---|---|---|
| `/MeasurementMethod/$` | text | 53,696 (11%). | Always `ACCOUNTING_CONSOLIDATION`. |
| `/QuantifierAmount/$` | text | 53,696 (11%). | A number as text, mostly 100. Do not take it for a [share held](relationships_and_exceptions.md#a-parent-is-accounting-consolidation): it runs to 213,800. |
| `/QuantifierUnits/$` | text | 33,317 (7%). | `PERCENTAGE`, where given. |

### rr.registration

| Path | Type | Presence | Semantics |
|---|---|---|---|
| `/InitialRegistrationDate/$` | text | Always. | When the record was first made; the relationship is usually older. |
| `/LastUpdateDate/$` | text | Always. | When the issuer last changed the record. |
| `/RegistrationStatus/$` | text | Always. | `PUBLISHED` (390,924), `LAPSED` (104,960), `PENDING_ARCHIVAL` (8) or `PENDING_TRANSFER` (1): state of the [record](relationships_and_exceptions.md#status). |
| `/NextRenewalDate/$` | text | Always. | When the record is due for renewal. |
| `/ManagingLOU/$` | text | Always. | LEI of the issuer that keeps the record; the child's own but for 240. |
| `/ValidationSources/$` | text | Always. | How far it was checked: `FULLY_CORROBORATED` (335,889), `ENTITY_SUPPLIED_ONLY` (142,436), `PARTIALLY_CORROBORATED` (17,568). |
| `/ValidationDocuments/$` | text | Always. | Kind of proof: `SUPPORTING_DOCUMENTS` (203,864), `ACCOUNTS_FILING` (146,910), `OTHER_OFFICIAL_DOCUMENTS` (121,179), `REGULATORY_FILING` (15,320), `CONTRACTS` (8,620). |
| `/ValidationReference/$` | text | 98,564 (20%). | Which document: free text, often a URL. |

## duckdata.raw.gleif.golden_copy.repex

| Path | Type | Presence | Semantics |
|---|---|---|---|
| `lei` | varchar | Always. | LEI of the entity that reports no parent. Always in `lei2`. |
| `exceptioncategory` | varchar | Always. | The level: `DIRECT_ACCOUNTING_CONSOLIDATION_PARENT` (3,294,276) or `ULTIMATE_ACCOUNTING_CONSOLIDATION_PARENT` (3,287,008). |
| `exceptionreason` | json | Always. | Array of [reasons](relationships_and_exceptions.md#ten-reasons), `[{"$": "NATURAL_PERSONS"}]`; one on 99.8%, up to eight. |
| `exceptionreason[]/$` | text | Always. | The reason: one of ten codes. |
| `exceptionreference` | json | 2,985 (under 0.1%). | Array of up to four texts, meant for the law relied on. |
| `exceptionreference[]/$` | text | 2,985 (under 0.1%). | Free text: mostly the reason in words, or a parent's name. |
| `extension` | json | 255,767 (4%). | Always `{"gleif:Deletion": null}`: says nothing. |
| `/gleif:Deletion` | JSON null | 255,767 (4%). | Never holds a value. |

## In the formats, not in the files

| Element | Format | Note |
|---|---|---|
| `EntityExpirationDate`, `EntityExpirationReason` | LEI-CDF, deprecated | The end of an entity is an event: `DISSOLUTION`, `LIQUIDATION`, `MERGERS_AND_ACQUISITIONS` |
| `AssociatedEntity` | LEI-CDF, deprecated | A fund's manager or umbrella is a relationship in `rr` |
| `NextVersion` | All three | Room for the fields of a later minor version |
