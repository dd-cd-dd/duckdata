# House lobbying disclosures: clean tables data dictionary (`duckdata.data.house.lobbying_disclosures.*`)

Derivation rules, checks, safe querying and what is left out: [clean_tables.md](clean_tables.md). Types from [V63](../../../../incubator/V63__data_house_lobbying_disclosures.sql). Rows and shares are of the crawl of 2026-12-31. "Raw" is the column of [`duckdata.raw.house.lobbying_disclosures`](lobbying_disclosures_data_dictionary.md) that a field is from; a dash is the same name.

## Tables

| Table | Grain and key | Rows | Raw that feeds it |
|---|---|---:|---|
| [`duckdata.data.house.lobbying_disclosures.registrations`](#duckdatadatahouselobbying_disclosuresregistrations) | Who registered to lobby for which client, and on what (LD-1). One row per filing: `filing_id`. | 67,481 | `registrations`, `unreadable` |
| [`duckdata.data.house.lobbying_disclosures.reports`](#duckdatadatahouselobbying_disclosuresreports) | What lobbying for a client cost in a period (LD-2). One row per filing: `filing_id`. | 1,130,892 | `reports`, `unreadable` |
| [`duckdata.data.house.lobbying_disclosures.activities`](#duckdatadatahouselobbying_disclosuresactivities) | What was lobbied on, issue area by issue area (LD-2). One row per report and issue area: `filing_id`, `activity_no`. | 2,179,895 | `reports.alis` |
| [`duckdata.data.house.lobbying_disclosures.activity_lobbyists`](#duckdatadatahouselobbying_disclosuresactivity_lobbyists) | Who lobbied on which issue, and their former public office. One row per lobbyist, issue area and report: `filing_id`, `activity_no`, `lobbyist_no`. | 5,790,318 | `reports.alis[].lobbyists` |
| [`duckdata.data.house.lobbying_disclosures.activity_government_entities`](#duckdatadatahouselobbying_disclosuresactivity_government_entities) | Which part of government was lobbied on which issue. One row per body, issue area and report: `filing_id`, `activity_no`, `entity_no`. | 5,814,834 | `federal_agencies` and its three parts |
| [`duckdata.data.house.lobbying_disclosures.registration_lobbyists`](#duckdatadatahouselobbying_disclosuresregistration_lobbyists) | Lobbyists a client's registration was given, and later lost. One row per lobbyist and filing: `filing_id`, `lobbyist_no`. | 251,636 | `registrations.lobbyists`, `reports.updates_inactive_lobbyists` |
| [`duckdata.data.house.lobbying_disclosures.affiliated_organizations`](#duckdatadatahouselobbying_disclosuresaffiliated_organizations) | Organisations behind a client: who else pays or directs. One row per organisation and filing: `filing_id`, `change`, `organization_no`. | 15,662 | `registrations.affiliated_orgs`, `reports.updates_affiliated_orgs`, `reports.updates_inactive_orgs` |
| [`duckdata.data.house.lobbying_disclosures.foreign_entities`](#duckdatadatahouselobbying_disclosuresforeign_entities) | Foreign owners and backers of a client. One row per entity and filing: `filing_id`, `change`, `entity_no`. | 11,196 | `registrations.foreign_entities`, `reports.updates_foreign_entities`, `reports.updates_inactive_foreign_entities` |
| [`duckdata.data.house.lobbying_disclosures.convictions`](#duckdatadatahouselobbying_disclosuresconvictions) | Lobbyists convicted of bribery, fraud and the like. One row per conviction and filing: `filing_id`, `conviction_no`. | 1,570 | `registrations.convictions`, `reports.convictions` |
| [`duckdata.data.house.lobbying_disclosures.contribution_reports`](#duckdatadatahouselobbying_disclosurescontribution_reports) | Half-yearly reports of political giving (LD-203). One row per filing, by a registrant or by one of its lobbyists: `filing_id`. | 664,654 | `contribution_reports`, `unreadable` |
| [`duckdata.data.house.lobbying_disclosures.contributions`](#duckdatadatahouselobbying_disclosurescontributions) | Political gifts by lobbyists and registrants (LD-203). One row per item: `filing_id`, `contribution_no`. | 3,126,024 | `contribution_reports.contributions` |
| [`duckdata.data.house.lobbying_disclosures.source_files`](#duckdatadatahouselobbying_disclosuressource_files) | Which of the House's ZIPs the filings are from. One row per ZIP the House lists, and per ZIP landed: `source_file`. | 150 | `archives`, `listings` |

| All tables | |
|---|---|
| Rebuilt | All 12 from one lake snapshot, replaced whole in one transaction. |
| Text | As typed, less the white space around it. No table holds an empty string: null instead. |
| Versions | `is_latest` is false on a filing that a later one replaced, and on its items. Filter it. |
| Item numbers | The place in the filing's own list. Blank lines of the form are left out, so numbers have gaps. |
| Row order | Not guaranteed: use `order by`. |
| Lineage columns | `dd_effective_date`, `dd_as_at_date`, `dd_sourced_at` end every table: [ARCHITECTURE.md](../../../dev/ARCHITECTURE.md#lineage). An item has those of its filing. |

## `duckdata.data.house.lobbying_disclosures.registrations`

| Field | Type | Presence | Semantics | Raw |
|---|---|---|---|---|
| `filing_id` | varchar | Always. | Key: its ZIP and its number there, 2013_4thQuarter/300622704. [Why not the number alone](clean_tables.md#shape). | `filename`, `member_name` |
| `house_document_id` | bigint | Always. | The House's number, higher the later; 20 are on two filings. It rises with time within a client or filer, and roughly overall. | `member_name` |
| `house_id` | varchar | Null in <0.1%. | Registrant (5 digits) and client (4), as filed; a few lack the client. [How to read it](identifiers_and_matching.md#house_id). | - |
| `senate_id` | varchar | Always. | Registrant - client in the Senate's system, as filed; can have a stray blank. [How to read it](identifiers_and_matching.md#senate_id). | - |
| `registrant_house_id` | varchar | Null in <0.1%. | Registrant's part of `house_id`; joins `contribution_reports`. | `house_id` |
| `registrant_id` | bigint | Always. | Registrant's number at LDA.gov; joins `senate.lobbying_disclosures`. | `senate_id` |
| `client_senate_id` | varchar | Null in 86%. | Client's part of `senate_id`; null where it has none, as on most LD-1. | `senate_id` |
| `registrant_name` | varchar | Always. | Who lobbies: the organisation, or the person where there is none. | `organization_name`, else `first_name` and `last_name` |
| `client_name` | varchar | Always. | For whom; the registrant itself where `is_self_lobbying`. | - |
| `report_year` | bigint | Always. | Year of the registration. | - |
| `filing_type_code` | varchar | Always. | RR a registration, RA an amendment of one. | `report_type` |
| `filing_type_name` | varchar | Always. | The same in LDA.gov's words: Registration - Amendment. | `report_type` |
| `is_amendment` | boolean | Always. | Whether `filing_type_code` is RA. | `report_type` |
| `registration_type_code` | varchar | Always. | The box ticked on the form: 1, 2 or 3. [Codes](codes.md#registration-types). | `reg_type` |
| `registration_type_name` | varchar | Always. | That box in words: new registrant, new client, amendment. | `reg_type` |
| `version_no` | bigint | Always. | 1 is the first filing of the client's registration in the lake, then 2, 3. | computed |
| `is_latest` | boolean | Always. | Last filed of the client's registration: filter it, or count twice. [The rule](clean_tables.md#which-filing-counts). | computed |
| `replaced_by_filing_id` | varchar | Null in 89%. | The next filing of the client's registration; null on the last. | computed |
| `effective_date` | date | Always. | First day of the lobbying, as typed; a few are wrong years. | - |
| `effective_date_text` | varchar | Always. | `effective_date` as typed. | `effective_date` |
| `filing_date` | date | Always. | Day signed and sent, which can be years after the period. | `signed_date` |
| `signed_at` | timestamp | Null in 8.6%. | New York time signed and sent; null on filings that give the day alone. [Matching LDA.gov](identifiers_and_matching.md#matching-the-senates-copy). | `signed_date` |
| `is_self_lobbying` | boolean | Null in <0.1%. | Whether the registrant lobbies for itself; null where not said. | `self_select` |
| `issue_area_codes` | varchar[] | Always. | What it will lobby on, in the form's order: TAX, HCR; as in activities. [All codes](codes.md#issue-areas). | `alis` |
| `issue_area_names` | varchar[] | Always. | `issue_area_codes` in words, in the same order. | `alis` |
| `specific_issues` | varchar | Null in <0.1%. | What it will lobby on in the registrant's words. | - |
| `registrant_description` | varchar | Always. | The registrant's business, in its words. | `registrant_general_description` |
| `client_description` | varchar | Null in 5.3%. | The client's business; null where the client is the registrant. | `client_general_description` |
| `client_address` | varchar | Null in 5.3%. | The client's address. | - |
| `client_city` | varchar | Null in 5.3%. | City of that address. | - |
| `client_state_code` | varchar | Null in 8.3%. | State of that address. | `client_state` |
| `client_zip` | varchar | Null in 5.4%. | ZIP code or postcode of that address. | - |
| `client_zip_ext` | varchar | Null in 95.3%. | The four digits after that ZIP code. | - |
| `client_country` | varchar | Null in 5.3%. | Country of that address, a three-letter code. [Codes](codes.md#countries). | - |
| `client_principal_city` | varchar | Null in 94.4%. | City of its main place of business, where it is another. | `prin_client_city` |
| `client_principal_state_code` | varchar | Null in 94.8%. | State of its main place of business, where it is another. | `prin_client_state` |
| `client_principal_zip` | varchar | Null in 94.4%. | ZIP code of its main place of business. | `prin_client_zip` |
| `client_principal_zip_ext` | varchar | Null in 99.7%. | The four digits after that ZIP code. | `prin_client_zip_ext` |
| `client_principal_country` | varchar | Null in 94.4%. | Country of its main place of business, where it is another. | `prin_client_country` |
| `affiliated_url` | varchar | Null in 97.8%. | Web page that lists the client's affiliated organisations. | - |
| `registrant_organization_name` | varchar | Null in 1.3%. | The organisation; null for a person who registers alone. | `organization_name` |
| `registrant_prefix` | varchar | Null in 98.6%. | Mr., Ms. and so on, of a person who registers alone. | `prefix` |
| `registrant_first_name` | varchar | Null in 98.7%. | First name of a person who registers alone. | `first_name` |
| `registrant_last_name` | varchar | Null in 98.7%. | Last name of a person who registers alone. | `last_name` |
| `registrant_address1` | varchar | Always. | First line of the registrant's address. | `address1` |
| `registrant_address2` | varchar | Null in 45%. | Second line, where there is one. | `address2` |
| `registrant_city` | varchar | Always. | City of that address. | `city` |
| `registrant_state_code` | varchar | Null in 0.1%. | State code, or a Canadian province's; null for most places abroad. | `state` |
| `registrant_zip` | varchar | Always. | ZIP code, or the postcode abroad. | `zip` |
| `registrant_zip_ext` | varchar | Null in 94.7%. | The four digits after the ZIP code. | `zipext` |
| `registrant_country` | varchar | Always. | Three-letter code, some not ISO's: SUI is Switzerland. [Codes](codes.md#countries). | `country` |
| `registrant_principal_city` | varchar | Null in 93.6%. | City of the main office, where it is another. | `principal_city` |
| `registrant_principal_state_code` | varchar | Null in 93.7%. | State of the main office, where it is another. | `principal_state` |
| `registrant_principal_zip` | varchar | Null in 93.6%. | ZIP code of the main office, where it is another. | `principal_zip` |
| `registrant_principal_zip_ext` | varchar | Null in 99.7%. | The four digits after that ZIP code. | `principal_zipext` |
| `registrant_principal_country` | varchar | Null in 93.6%. | Country of the main office, where it is another. | `principal_country` |
| `contact_prefix` | varchar | Null in 99.6%. | Of the contact; the House leaves contacts out of nearly all files. | - |
| `contact_name` | varchar | Null in 99.6%. | Withheld by the House: null in nearly all files. [Why](reading_the_fields.md#contact-details-are-withheld). | - |
| `contact_phone` | varchar | Null in 99.6%. | Telephone of the contact; null in nearly all files. | - |
| `contact_intl_phone` | varchar | Null in >99.9%. | Telephone abroad; null in nearly all files. | - |
| `contact_email` | varchar | Null in 99.6%. | E-mail of the contact; null in nearly all files. | - |
| `signer_name` | varchar | Always. | Who signed, often with a title: Jane Doe, Partner. | `printed_name` |
| `signer_email` | varchar | Null in 99.5%. | E-mail of who signed; null in nearly all files. | - |
| `absent_fields` | varchar[] | Always. | Null fields not in the file: of a person, given but withheld; else not asked. [Why](reading_the_fields.md#contact-details-are-withheld). | computed: null, not blank |
| `has_convictions` | boolean | Null in 37%. | Whether it lists a lobbyist's conviction; null where not asked or not said. [Counting them](reading_the_fields.md#indicators). | `conviction_disclosure_indicator` |
| `is_imported` | boolean | Always. | The file's imported mark, which the House does not explain. [Not comparable over the years](reading_the_fields.md#indicators). | `imported` |
| `pages` | bigint | Null in <0.1%. | Pages of the filing. | - |
| `xml_error` | varchar | Null in all. | Why the file is no valid XML; it was read without the character named. | `unreadable.error` |
| `misnamed_elements` | varchar[] | Always. | Paths of list items the file misnames, kept in place: alis[2]; mostly empty. | `error_elements` |
| `source_file` | varchar | Always. | ZIP it came in; joins `source_files`. | `filename` |
| `dd_effective_date` | date | Always. | Day signed, or the day of the filing's file if that is earlier. | - |
| `dd_as_at_date` | timestamptz | Always. | When the House last wrote the filing's file. | - |
| `dd_sourced_at` | timestamptz | Always. | Start of the scrape that landed it. | - |

## `duckdata.data.house.lobbying_disclosures.reports`

| Field | Type | Presence | Semantics | Raw |
|---|---|---|---|---|
| `filing_id` | varchar | Always. | Key: its ZIP and its number there, 2013_4thQuarter/300622704. [Why not the number alone](clean_tables.md#shape). | `filename`, `member_name` |
| `house_document_id` | bigint | Always. | The House's number, higher the later; 20 are on two filings. It rises with time within a client or filer, and roughly overall. | `member_name` |
| `house_id` | varchar | Always. | Registrant (5 digits) and client (4), as filed; a few lack the client. [How to read it](identifiers_and_matching.md#house_id). | - |
| `senate_id` | varchar | Always. | Registrant - client in the Senate's system, as filed; can have a stray blank. [How to read it](identifiers_and_matching.md#senate_id). | - |
| `registrant_house_id` | varchar | Always. | Registrant's part of `house_id`; joins `contribution_reports`. | `house_id` |
| `registrant_id` | bigint | Always. | Registrant's number at LDA.gov; joins `senate.lobbying_disclosures`. | `senate_id` |
| `client_senate_id` | varchar | Null in <0.1%. | Client's part of `senate_id`; null where it has none, as on most LD-1. | `senate_id` |
| `registrant_name` | varchar | Always. | Who lobbies: the organisation, or the person where there is none. | `organization_name`, else `first_name` and `last_name` |
| `client_name` | varchar | Always. | For whom; the registrant itself where `is_self_lobbying`. | - |
| `report_year` | bigint | Always. | Year reported on. | - |
| `report_period` | varchar | Always. | Q1 to Q4; H1 and H2, half-years, to 2007. | `report_type` |
| `report_quarter` | bigint | Null in <0.1%. | 1 to 4; null for a half-year. | `report_type` |
| `period_start` | date | Always. | First day of the period. | computed |
| `period_end` | date | Always. | Last day of the period. | computed |
| `filing_type_code` | varchar | Always. | LDA.gov's code: Q1, 1A, 1T, 1@; then Y where there was no activity. | `report_type`, `no_lobbying` |
| `filing_type_name` | varchar | Always. | The same in LDA.gov's words: 1st Quarter - Report. | `report_type` |
| `filing_type_as_published` | varchar | Always. | The House's code: `filing_type_code` without that Y. | `report_type` |
| `is_amendment` | boolean | Always. | Whether it amends an earlier report of the period. | `report_type` |
| `is_termination` | boolean | Always. | Whether it says that the lobbying for the client has ended. | `report_type` |
| `version_no` | bigint | Always. | 1 is the first filing of the client's period in the lake, then 2, 3. | computed |
| `is_latest` | boolean | Always. | Last filed of the client's period: filter it, or count twice. [The rule](clean_tables.md#which-filing-counts). | computed |
| `replaced_by_filing_id` | varchar | Null in 95.3%. | The next filing of the client's period; null on the last. | computed |
| `termination_date` | date | Null in 95.0%. | Day the lobbying ended, as typed; null on others than terminations. | - |
| `termination_date_text` | varchar | Null in 95.0%. | `termination_date` as typed. | `termination_date` |
| `is_no_activity` | boolean | Always. | Whether the box for no lobbying in the period is ticked. | `no_lobbying` |
| `income_usd` | double | Null in 35%. | Dollars from the client, to the nearest 10,000 by the form; can be null. [Reading a blank](amounts.md#a-blank-amount). | `income` |
| `expenses_usd` | double | Null in 88%. | Dollars spent by a registrant that lobbies for itself; can be null. [Reading a blank](amounts.md#a-blank-amount). | `expenses` |
| `expenses_method_code` | varchar | Null in 86%. | How expenses were counted: A, B, C; N/A on a few. [Codes](codes.md#expense-methods). | `expenses_method` |
| `expenses_method_name` | varchar | Null in 86%. | That method in words: LDA definitions, or a tax code section. | `expenses_method` |
| `filing_date` | date | Null in <0.1%. | Day signed and sent, which can be years after the period. | `signed_date` |
| `signed_at` | timestamp | Null in 11%. | New York time signed and sent; null on filings that give the day alone. [Matching LDA.gov](identifiers_and_matching.md#matching-the-senates-copy). | `signed_date` |
| `is_self_lobbying` | boolean | Null in 2.1%. | Whether the registrant lobbies for itself; null where not said. | `self_select` |
| `is_client_government_entity` | boolean | Null in <0.1%. | Whether the client is a state or local government or its body. | `client_govt_entity` |
| `is_registrant_address_changed` | boolean | Null in <0.1%. | Whether the address is said to be another than before. | `registrant_different_address` |
| `new_client_address` | varchar | Null in 99.7%. | Changes the registration: the client's new address. | `updates_client_address` |
| `new_client_city` | varchar | Null in 99.7%. | City of that address. | `updates_client_city` |
| `new_client_state_code` | varchar | Null in 99.7%. | State of that address. | `updates_client_state` |
| `new_client_zip` | varchar | Null in 99.7%. | ZIP code or postcode of that address. | `updates_client_zip` |
| `new_client_zip_ext` | varchar | Null in >99.9%. | The four digits after that ZIP code. | `updates_client_zipext` |
| `new_client_country` | varchar | Null in 99.7%. | Country of that address, a three-letter code. | `updates_client_country` |
| `new_client_principal_city` | varchar | Null in >99.9%. | City of its main place of business, where it is another. | `updates_prin_client_city` |
| `new_client_principal_state_code` | varchar | Null in >99.9%. | State of its main place of business, where it is another. | `updates_prin_client_state` |
| `new_client_principal_zip` | varchar | Null in >99.9%. | ZIP code of its main place of business. | `updates_prin_client_zip` |
| `new_client_principal_zip_ext` | varchar | Null in >99.9%. | The four digits after that ZIP code. | `updates_prin_client_zipext` |
| `new_client_principal_country` | varchar | Null in >99.9%. | Country of its main place of business, where it is another. | `updates_prin_client_country` |
| `new_client_description` | varchar | Null in >99.9%. | Changes the registration: the client's business. | `updates_general_description` |
| `new_affiliated_url` | varchar | Null in 99.7%. | Changes the registration: page listing affiliated organisations. | `updates_affiliated_url` |
| `removed_issue_area_codes` | varchar[] | Always. | Changes the registration: issue areas no longer lobbied on. | `updates_inactive_alis` |
| `removed_issue_area_names` | varchar[] | Always. | `removed_issue_area_codes` in words, in the same order. | `updates_inactive_alis` |
| `registrant_organization_name` | varchar | Null in 1.4%. | The organisation; null for a person who registers alone. | `organization_name` |
| `registrant_prefix` | varchar | Null in 98.6%. | Mr., Ms. and so on, of a person who registers alone. | `prefix` |
| `registrant_first_name` | varchar | Null in 98.6%. | First name of a person who registers alone. | `first_name` |
| `registrant_last_name` | varchar | Null in 98.6%. | Last name of a person who registers alone. | `last_name` |
| `registrant_address1` | varchar | Always. | First line of the registrant's address. | `address1` |
| `registrant_address2` | varchar | Null in 47%. | Second line, where there is one. | `address2` |
| `registrant_city` | varchar | Always. | City of that address. | `city` |
| `registrant_state_code` | varchar | Null in 0.1%. | State code, or a Canadian province's; null for most places abroad. | `state` |
| `registrant_zip` | varchar | Null in <0.1%. | ZIP code, or the postcode abroad. | `zip` |
| `registrant_zip_ext` | varchar | Null in 94.6%. | The four digits after the ZIP code. | `zipext` |
| `registrant_country` | varchar | Always. | Three-letter code, some not ISO's: SUI is Switzerland. [Codes](codes.md#countries). | `country` |
| `registrant_principal_city` | varchar | Null in 94.0%. | City of the main office, where it is another. | `principal_city` |
| `registrant_principal_state_code` | varchar | Null in 94.1%. | State of the main office, where it is another. | `principal_state` |
| `registrant_principal_zip` | varchar | Null in 94.0%. | ZIP code of the main office, where it is another. | `principal_zip` |
| `registrant_principal_zip_ext` | varchar | Null in 99.6%. | The four digits after that ZIP code. | `principal_zipext` |
| `registrant_principal_country` | varchar | Null in 94.0%. | Country of the main office, where it is another. | `principal_country` |
| `contact_prefix` | varchar | Null in >99.9%. | Of the contact; the House leaves contacts out of nearly all files. | - |
| `contact_name` | varchar | Null in >99.9%. | Withheld by the House: null in nearly all files. [Why](reading_the_fields.md#contact-details-are-withheld). | - |
| `contact_phone` | varchar | Null in >99.9%. | Telephone of the contact; null in nearly all files. | - |
| `contact_intl_phone` | varchar | Null in >99.9%. | Telephone abroad; null in nearly all files. | - |
| `contact_email` | varchar | Null in >99.9%. | E-mail of the contact; null in nearly all files. | - |
| `signer_name` | varchar | Always. | Who signed, often with a title: Jane Doe, Partner. | `printed_name` |
| `signer_email` | varchar | Null in >99.9%. | E-mail of who signed; null in nearly all files. | - |
| `absent_fields` | varchar[] | Always. | Null fields not in the file: of a person, given but withheld; else not asked. [Why](reading_the_fields.md#contact-details-are-withheld). | computed: null, not blank |
| `has_convictions` | boolean | Null in 48%. | Whether it lists a lobbyist's conviction; null where not asked or not said. [Counting them](reading_the_fields.md#indicators). | `conviction_disclosure_indicator` |
| `is_imported` | boolean | Null in <0.1%. | The file's imported mark, which the House does not explain. [Not comparable over the years](reading_the_fields.md#indicators). | `imported` |
| `pages` | bigint | Null in <0.1%. | Pages of the filing. | - |
| `xml_error` | varchar | Null in >99.9%. | Why the file is no valid XML; it was read without the character named. | `unreadable.error` |
| `misnamed_elements` | varchar[] | Always. | Paths of list items the file misnames, kept in place: alis[2]; mostly empty. | `error_elements` |
| `source_file` | varchar | Always. | ZIP it came in; joins `source_files`. | `filename` |
| `dd_effective_date` | date | Always. | Day signed, or the day of the filing's file if that is earlier. | - |
| `dd_as_at_date` | timestamptz | Always. | When the House last wrote the filing's file. | - |
| `dd_sourced_at` | timestamptz | Always. | Start of the scrape that landed it. | - |

## `duckdata.data.house.lobbying_disclosures.activities`

| Field | Type | Presence | Semantics | Raw |
|---|---|---|---|---|
| `filing_id` | varchar | Always. | The report; joins reports. [Why not the number alone](clean_tables.md#shape). | `filename`, `member_name` |
| `activity_no` | bigint | Always. | Key with `filing_id`: its place on the report. | place in `alis` |
| `house_id` | varchar | Always. | Registrant and client, as on the filing; joins registrations and reports. | of `reports` |
| `registrant_name` | varchar | Always. | Who lobbies, as on the filing. | of `reports` |
| `client_name` | varchar | Always. | For whom, as on the filing. | of `reports` |
| `report_year` | bigint | Always. | Year the filing is about. | of `reports` |
| `report_period` | varchar | Always. | Q1 to Q4, or H1 and H2 to 2007. | of `reports` |
| `is_latest` | boolean | Always. | False where a later filing replaced this one: filter it, or count twice. | of `reports` |
| `issue_area_code` | varchar | Null in <0.1%. | Area of the issue, three letters: TAX, HCR. [All codes](codes.md#issue-areas). | - |
| `issue_area_name` | varchar | Null in <0.1%. | `issue_area_code` in words. | `issue_area_code` |
| `specific_issues` | varchar | Null in <0.1%. | Bills and subjects, as typed; several texts have a blank line between. | - |
| `specific_issues_texts` | varchar[] | Always. | Its texts one by one where there are several; else empty. | `specific_issues` |
| `is_house_contacted` | boolean | Always. | Whether the House is among the bodies contacted. | `federal_agencies`, `federal_agencies_house` |
| `is_senate_contacted` | boolean | Always. | Whether the Senate is among the bodies contacted. | `federal_agencies`, `federal_agencies_senate` |
| `government_entities` | bigint | Always. | Rows of it in `activity_government_entities`. | computed |
| `lobbyists` | bigint | Always. | Lobbyists it names in `activity_lobbyists`. | computed |
| `foreign_entity_interest` | varchar | Null in 96.1%. | Interest of a foreign entity in the issue, as typed. | `foreign_entity_issues` |
| `dd_effective_date` | date | Always. | Day signed, or the day of the filing's file if that is earlier. | - |
| `dd_as_at_date` | timestamptz | Always. | When the House last wrote the filing's file. | - |
| `dd_sourced_at` | timestamptz | Always. | Start of the scrape that landed it. | - |

## `duckdata.data.house.lobbying_disclosures.activity_lobbyists`

| Field | Type | Presence | Semantics | Raw |
|---|---|---|---|---|
| `filing_id` | varchar | Always. | The report; joins reports. [Why not the number alone](clean_tables.md#shape). | `filename`, `member_name` |
| `activity_no` | bigint | Always. | Place on the report; joins activities. | place in `alis` |
| `lobbyist_no` | bigint | Always. | Key with the two before: the line of the form. | place in `lobbyists` |
| `house_id` | varchar | Always. | Registrant and client, as on the filing; joins registrations and reports. | of `reports` |
| `registrant_name` | varchar | Always. | Who lobbies, as on the filing. | of `reports` |
| `client_name` | varchar | Always. | For whom, as on the filing. | of `reports` |
| `report_year` | bigint | Always. | Year the filing is about. | of `reports` |
| `report_period` | varchar | Always. | Q1 to Q4, or H1 and H2 to 2007. | of `reports` |
| `is_latest` | boolean | Always. | False where a later filing replaced this one: filter it, or count twice. | of `reports` |
| `issue_area_code` | varchar | Null in <0.1%. | Area of the issue, three letters: TAX, HCR. [All codes](codes.md#issue-areas). | - |
| `lobbyist_name` | varchar | Null in <0.1%. | First name, last name and suffix; null on a line that has a position alone. | its parts |
| `lobbyist_first_name` | varchar | Null in <0.1%. | As filed. | - |
| `lobbyist_last_name` | varchar | Null in <0.1%. | As filed. | - |
| `lobbyist_suffix` | varchar | Null in 97.4%. | As filed: Jr., Esq., and now and then a Mr. or Ms. | - |
| `covered_position` | varchar | Null in 77%. | Office held in Congress or the executive in the past 20 years, as typed. [What is in it](reading_the_fields.md#covered-positions). | - |
| `is_new` | boolean | Null in <0.1%. | Whether the lobbyist is marked as new to the client; null where not said. | `lobbyist_new` |
| `dd_effective_date` | date | Always. | Day signed, or the day of the filing's file if that is earlier. | - |
| `dd_as_at_date` | timestamptz | Always. | When the House last wrote the filing's file. | - |
| `dd_sourced_at` | timestamptz | Always. | Start of the scrape that landed it. | - |

## `duckdata.data.house.lobbying_disclosures.activity_government_entities`

| Field | Type | Presence | Semantics | Raw |
|---|---|---|---|---|
| `filing_id` | varchar | Always. | The report; joins reports. [Why not the number alone](clean_tables.md#shape). | `filename`, `member_name` |
| `activity_no` | bigint | Always. | Place on the report; joins activities. | place in `alis` |
| `entity_no` | bigint | Always. | Key with the two before: its place on the filing. | computed |
| `house_id` | varchar | Always. | Registrant and client, as on the filing; joins registrations and reports. | of `reports` |
| `registrant_name` | varchar | Always. | Who lobbies, as on the filing. | of `reports` |
| `client_name` | varchar | Always. | For whom, as on the filing. | of `reports` |
| `report_year` | bigint | Always. | Year the filing is about. | of `reports` |
| `report_period` | varchar | Always. | Q1 to Q4, or H1 and H2 to 2007. | of `reports` |
| `is_latest` | boolean | Always. | False where a later filing replaced this one: filter it, or count twice. | of `reports` |
| `issue_area_code` | varchar | Always. | Area of the issue, three letters: TAX, HCR. [All codes](codes.md#issue-areas). | - |
| `entity_code` | varchar | Null in <0.1%. | LDA.gov's number of the body: 1 the Senate; null where it lists none. | `federal_agencies` and its three parts |
| `entity_name` | varchar | Always. | The body in LDA.gov's words: SENATE, Treasury, Dept of. | `federal_agencies` and its three parts |
| `entity_name_as_published` | varchar | Always. | As filed, blanks made single: U.S. SENATE, Treasury - Dept of. | `federal_agencies` and its three parts |
| `is_free_text` | boolean | Always. | Whether typed by the filer, and so perhaps several bodies in one. | which part |
| `dd_effective_date` | date | Always. | Day signed, or the day of the filing's file if that is earlier. | - |
| `dd_as_at_date` | timestamptz | Always. | When the House last wrote the filing's file. | - |
| `dd_sourced_at` | timestamptz | Always. | Start of the scrape that landed it. | - |

## `duckdata.data.house.lobbying_disclosures.registration_lobbyists`

| Field | Type | Presence | Semantics | Raw |
|---|---|---|---|---|
| `filing_id` | varchar | Always. | LD-1 or LD-2; joins registrations or reports, as form says. [Why not the number alone](clean_tables.md#shape). | `filename`, `member_name` |
| `lobbyist_no` | bigint | Always. | Key with `filing_id`: the line of the form. | place in its list |
| `change` | varchar | Always. | registered on LD-1; removed by an LD-2. | the list it is from |
| `form` | varchar | Always. | LD-1 or LD-2. | the table it is from |
| `house_id` | varchar | Null in <0.1%. | Registrant and client, as on the filing; joins registrations and reports. | of the filing |
| `registrant_name` | varchar | Always. | Who lobbies, as on the filing. | of the filing |
| `client_name` | varchar | Always. | For whom, as on the filing. | of the filing |
| `report_year` | bigint | Always. | Year the filing is about. | of the filing |
| `report_period` | varchar | Null in 66%. | Q1 to Q4, or H1 and H2 to 2007; null on LD-1, which has no period. | of the filing |
| `is_latest` | boolean | Always. | False where a later filing replaced this one: filter it, or count twice. | of the filing |
| `lobbyist_name` | varchar | Null in <0.1%. | First name, last name and suffix; null on a line that has a position alone. | its parts |
| `lobbyist_first_name` | varchar | Null in <0.1%. | As filed. | - |
| `lobbyist_last_name` | varchar | Null in <0.1%. | As filed. | - |
| `lobbyist_suffix` | varchar | Null in 97.8%. | As filed: Jr., Esq., and now and then a Mr. or Ms. | - |
| `covered_position` | varchar | Null in 57%. | Office held in Congress or the executive, as typed; null on LD-2. [What is in it](reading_the_fields.md#covered-positions). | - |
| `is_new` | boolean | Null in 34%. | The form's mark for a new lobbyist; null on LD-2, or where not said. | `lobbyist_new` |
| `dd_effective_date` | date | Always. | Day signed, or the day of the filing's file if that is earlier. | - |
| `dd_as_at_date` | timestamptz | Always. | When the House last wrote the filing's file. | - |
| `dd_sourced_at` | timestamptz | Always. | Start of the scrape that landed it. | - |

## `duckdata.data.house.lobbying_disclosures.affiliated_organizations`

| Field | Type | Presence | Semantics | Raw |
|---|---|---|---|---|
| `filing_id` | varchar | Always. | LD-1 or LD-2; joins registrations or reports, as form says. [Why not the number alone](clean_tables.md#shape). | `filename`, `member_name` |
| `change` | varchar | Always. | registered on LD-1; added or removed by an LD-2. | the list it is from |
| `organization_no` | bigint | Always. | Key with the two before: the line of the form. | place in its list |
| `form` | varchar | Always. | LD-1 or LD-2. | the table it is from |
| `house_id` | varchar | Always. | Registrant and client, as on the filing; joins registrations and reports. | of the filing |
| `registrant_name` | varchar | Always. | Who lobbies, as on the filing. | of the filing |
| `client_name` | varchar | Always. | For whom, as on the filing. | of the filing |
| `report_year` | bigint | Always. | Year the filing is about. | of the filing |
| `report_period` | varchar | Null in 45%. | Q1 to Q4, or H1 and H2 to 2007; null on LD-1, which has no period. | of the filing |
| `is_latest` | boolean | Always. | False where a later filing replaced this one: filter it, or count twice. | of the filing |
| `organization_name` | varchar | Always. | As filed. | `affiliated_org_name`; removed: the text |
| `address1` | varchar | Null in 4.9%. | Its address. | `affiliated_org_address` |
| `city` | varchar | Null in 4.9%. | City of that address. | `affiliated_org_city` |
| `state_code` | varchar | Null in 9.7%. | State code; null for most places abroad. | `affiliated_org_state` |
| `zip` | varchar | Null in 5.1%. | ZIP code or postcode. | `affiliated_org_zip` |
| `country` | varchar | Null in 4.9%. | Three-letter code, some not ISO's. [Codes](codes.md#countries). | `affiliated_org_country` |
| `principal_city` | varchar | Null in 83%. | City of its main place of business, where it is another. | `affiliated_prin_org_city` |
| `principal_state_code` | varchar | Null in 83%. | State of its main place of business, where it is another. | `affiliated_prin_org_state` |
| `principal_country` | varchar | Null in 83%. | Country of its main place of business, where it is another. | `affiliated_prin_org_country` |
| `dd_effective_date` | date | Always. | Day signed, or the day of the filing's file if that is earlier. | - |
| `dd_as_at_date` | timestamptz | Always. | When the House last wrote the filing's file. | - |
| `dd_sourced_at` | timestamptz | Always. | Start of the scrape that landed it. | - |

## `duckdata.data.house.lobbying_disclosures.foreign_entities`

| Field | Type | Presence | Semantics | Raw |
|---|---|---|---|---|
| `filing_id` | varchar | Always. | LD-1 or LD-2; joins registrations or reports, as form says. [Why not the number alone](clean_tables.md#shape). | `filename`, `member_name` |
| `change` | varchar | Always. | registered on LD-1; added or removed by an LD-2. | the list it is from |
| `entity_no` | bigint | Always. | Key with the two before: the line of the form. | place in its list |
| `form` | varchar | Always. | LD-1 or LD-2. | the table it is from |
| `house_id` | varchar | Always. | Registrant and client, as on the filing; joins registrations and reports. | of the filing |
| `registrant_name` | varchar | Always. | Who lobbies, as on the filing. | of the filing |
| `client_name` | varchar | Always. | For whom, as on the filing. | of the filing |
| `report_year` | bigint | Always. | Year the filing is about. | of the filing |
| `report_period` | varchar | Null in 66%. | Q1 to Q4, or H1 and H2 to 2007; null on LD-1, which has no period. | of the filing |
| `is_latest` | boolean | Always. | False where a later filing replaced this one: filter it, or count twice. | of the filing |
| `entity_name` | varchar | Null in 0.2%. | As filed. | `name`; removed: the text |
| `address` | varchar | Null in 3.7%. | Its address. | - |
| `city` | varchar | Null in 3.7%. | City of that address. | - |
| `state_code` | varchar | Null in 88%. | State code; null for most places abroad. | `state` |
| `country` | varchar | Null in 3.7%. | Three-letter code, some not ISO's. [Codes](codes.md#countries). | - |
| `principal_city` | varchar | Null in 82%. | City of its main place of business, where it is another. | `prin_city` |
| `principal_state_code` | varchar | Null in 96.2%. | State of its main place of business, where it is another. | `prin_state` |
| `principal_country` | varchar | Null in 81%. | Country of its main place of business, where it is another. | `prin_country` |
| `contribution_usd` | double | Null in 3.7%. | Dollars given towards the lobbying, as filed. | `contribution` |
| `ownership_percent` | double | Null in 3.7%. | Its share of the client, 0 to 100. | `ownership_percentage` |
| `dd_effective_date` | date | Always. | Day signed, or the day of the filing's file if that is earlier. | - |
| `dd_as_at_date` | timestamptz | Always. | When the House last wrote the filing's file. | - |
| `dd_sourced_at` | timestamptz | Always. | Start of the scrape that landed it. | - |

## `duckdata.data.house.lobbying_disclosures.convictions`

| Field | Type | Presence | Semantics | Raw |
|---|---|---|---|---|
| `filing_id` | varchar | Always. | LD-1 or LD-2; joins registrations or reports, as form says. [Why not the number alone](clean_tables.md#shape). | `filename`, `member_name` |
| `conviction_no` | bigint | Always. | Key with `filing_id`: its place on the filing. | place in `convictions` |
| `form` | varchar | Always. | LD-1 or LD-2. | the table it is from |
| `house_id` | varchar | Always. | Registrant and client, as on the filing; joins registrations and reports. | of the filing |
| `registrant_name` | varchar | Always. | Who lobbies, as on the filing. | of the filing |
| `client_name` | varchar | Always. | For whom, as on the filing. | of the filing |
| `report_year` | bigint | Always. | Year the filing is about. | of the filing |
| `report_period` | varchar | Null in 8.9%. | Q1 to Q4, or H1 and H2 to 2007; null on LD-1, which has no period. | of the filing |
| `is_latest` | boolean | Always. | False where a later filing replaced this one: filter it, or count twice. | of the filing |
| `lobbyist_name` | varchar | Always. | As filed. | - |
| `conviction_date` | date | Always. | Null where none is stated. | - |
| `conviction_date_text` | varchar | Always. | `conviction_date` as typed. | `conviction_date` |
| `conviction_description` | varchar | Always. | The offence, as typed. | - |
| `dd_effective_date` | date | Always. | Day signed, or the day of the filing's file if that is earlier. | - |
| `dd_as_at_date` | timestamptz | Always. | When the House last wrote the filing's file. | - |
| `dd_sourced_at` | timestamptz | Always. | Start of the scrape that landed it. | - |

## `duckdata.data.house.lobbying_disclosures.contribution_reports`

| Field | Type | Presence | Semantics | Raw |
|---|---|---|---|---|
| `filing_id` | varchar | Always. | Key: its ZIP and its number there, 2013_4thQuarter/300622704. [Why not the number alone](clean_tables.md#shape). | `filename`, `member_name` |
| `house_document_id` | bigint | Always. | The House's number, higher the later; 20 are on two filings. It rises with time within a client or filer, and roughly overall. | `member_name` |
| `filer_type_code` | varchar | Always. | organization (the registrant) or lobbyist (one of its people). | `filer_type` |
| `filer_type_name` | varchar | Always. | The same in LDA.gov's words: Registrant, Lobbyist. | `filer_type` |
| `filer_type_as_published` | varchar | Always. | The House's letter: O an organization, L a lobbyist. | `filer_type` |
| `registrant_house_id` | varchar | Always. | The registrant; joins registrations and reports. | `house_reg_id` |
| `registrant_id` | bigint | Null in <0.1%. | Registrant's number at LDA.gov; joins `senate.lobbying_disclosures`. | `senate_reg_id` |
| `registrant_name` | varchar | Always. | The registrant, a lobbyist's employer. | `organization_name` |
| `lobbyist_name` | varchar | Null in 28%. | First, middle and last name and suffix; null for a registrant's own. | its parts |
| `report_year` | bigint | Always. | Year reported on. | - |
| `report_period` | varchar | Always. | H1 or H2. | `report_type` |
| `period_start` | date | Always. | First day of the half-year. | computed |
| `period_end` | date | Always. | Last day of the half-year. | computed |
| `filing_type_code` | varchar | Always. | LDA.gov's code: MM mid-year, YY year-end; MA and YA amend them. | `report_type`, `amendment` |
| `filing_type_name` | varchar | Always. | The same in LDA.gov's words: Mid-Year Report. | `report_type`, `amendment` |
| `filing_type_as_published` | varchar | Always. | The House's code: MM or YY, of an amendment too. | `report_type` |
| `is_amendment` | boolean | Always. | Whether it amends an earlier report. | `amendment` |
| `version_no` | bigint | Always. | 1 is the first filing of the filer's half-year in the lake, then 2, 3. | computed |
| `is_latest` | boolean | Always. | Last filed of the filer's half-year: filter it, or count twice. [The rule](clean_tables.md#which-filing-counts). | computed |
| `replaced_by_filing_id` | varchar | Null in 96.1%. | The next filing of the filer's half-year; null on the last. | computed |
| `is_no_contributions` | boolean | Null in 1.0%. | Whether the box for no contributions is ticked; null where not said. | `no_contributions` |
| `pac_names` | varchar[] | Always. | Political committees the filer set up or controls, as typed. | `pacs` |
| `filer_comments` | varchar | Null in 91.6%. | As typed, often a correction or a late reason. | `comments` |
| `is_certified` | boolean | Always. | Whether the filer certifies to know and keep the gift rules. | `certifiedcontent` |
| `filing_date` | date | Always. | Day signed and sent, which can be years after the period. | `signed_date` |
| `signed_at` | timestamp | Always. | New York time signed and sent; null on filings that give the day alone. [Matching LDA.gov](identifiers_and_matching.md#matching-the-senates-copy). | `signed_date` |
| `lobbyist_prefix` | varchar | Null in 29%. | Mr., Ms. and so on. | - |
| `lobbyist_first_name` | varchar | Null in 28%. | As filed. | - |
| `lobbyist_middle_name` | varchar | Null in 75%. | As filed. | - |
| `lobbyist_last_name` | varchar | Null in 28%. | As filed. | - |
| `lobbyist_suffix` | varchar | Null in 97.1%. | As filed. | - |
| `lobbyist_house_id` | varchar | Null in >99.9%. | The House's ID of the lobbyist; null in nearly all files. | `lobbyist_id` |
| `address1` | varchar | Null in >99.9%. | Of the filer; the House leaves addresses out of nearly all files. | - |
| `address2` | varchar | Null in >99.9%. | Second line; null in nearly all files. | - |
| `city` | varchar | Null in >99.9%. | Null in nearly all files. | - |
| `state_code` | varchar | Null in >99.9%. | Null in nearly all files. | `state` |
| `zip` | varchar | Null in >99.9%. | Null in nearly all files. | - |
| `zip_ext` | varchar | Null in >99.9%. | Null in nearly all files. | `zipext` |
| `country` | varchar | Null in >99.9%. | Null in nearly all files. [Codes](codes.md#countries). | - |
| `contact_prefix` | varchar | Null in >99.9%. | Null in nearly all files. | - |
| `contact_name` | varchar | Null in 72%. | Contact of a registrant; null for a lobbyist. [Why](reading_the_fields.md#contact-details-are-withheld). | - |
| `contact_phone` | varchar | Null in >99.9%. | Null in nearly all files. | - |
| `contact_email` | varchar | Null in >99.9%. | Null in nearly all files. | - |
| `absent_fields` | varchar[] | Always. | Null fields not in the file: of a person, given but withheld; else not asked. [Why](reading_the_fields.md#contact-details-are-withheld). | computed: null, not blank |
| `xml_error` | varchar | Null in all. | Why the file is no valid XML; it was read without the character named. | `unreadable.error` |
| `misnamed_elements` | varchar[] | Always. | Paths of list items the file misnames, kept in place: alis[2]; mostly empty. | `error_elements` |
| `source_file` | varchar | Always. | ZIP it came in; joins `source_files`. | `filename` |
| `dd_effective_date` | date | Always. | Day signed, or the day of the filing's file if that is earlier. | - |
| `dd_as_at_date` | timestamptz | Always. | When the House last wrote the filing's file. | - |
| `dd_sourced_at` | timestamptz | Always. | Start of the scrape that landed it. | - |

## `duckdata.data.house.lobbying_disclosures.contributions`

| Field | Type | Presence | Semantics | Raw |
|---|---|---|---|---|
| `filing_id` | varchar | Always. | The report; joins `contribution_reports`. [Why not the number alone](clean_tables.md#shape). | `filename`, `member_name` |
| `contribution_no` | bigint | Always. | Key with `filing_id`: its place on the report. | place in `contributions` |
| `registrant_house_id` | varchar | Always. | The registrant; joins registrations and reports. | of `contribution_reports` |
| `registrant_name` | varchar | Always. | The registrant, a lobbyist's employer. | of `contribution_reports` |
| `filer_type_code` | varchar | Always. | organization, the registrant itself, or lobbyist, one of its people. | of `contribution_reports` |
| `lobbyist_name` | varchar | Null in 72%. | Who reports it; null for a registrant's own. | - |
| `report_year` | bigint | Always. | Year reported on. | of `contribution_reports` |
| `report_period` | varchar | Always. | H1 or H2. | of `contribution_reports` |
| `is_latest` | boolean | Always. | False where a later filing replaced this one: filter it, or count twice. | of `contribution_reports` |
| `contribution_type_code` | varchar | Always. | feca (to a campaign or PAC), he, me, ple or pic, as at LDA.gov. [Types](codes.md#contribution-types). | `type` |
| `contribution_type_name` | varchar | Always. | The same in words: FECA, Honorary Expenses, Meeting Expenses. | `type` |
| `contribution_type_as_published` | varchar | Always. | The House's words: Presidential Inaugural Comm is shortened. | `type` |
| `contributor_name` | varchar | Always. | Who gave: often Self, or a PAC; as typed. | - |
| `payee_name` | varchar | Always. | Who was paid, as typed: a committee, seldom spelt alike. | - |
| `honoree_name` | varchar | Null in <0.1%. | The official or candidate it was for, as typed. | `recipient_name` |
| `amount_usd` | double | Null in <0.1%. | Dollars; below 0 for a refund or a correction; null if no number was typed. | `amount` |
| `amount_text` | varchar | Always. | `amount_usd` as typed. | `amount` |
| `contribution_date` | date | Null in <0.1%. | Null if no day was typed; a few are wrong years. | `date` |
| `contribution_date_text` | varchar | Always. | `contribution_date` as typed. | `date` |
| `dd_effective_date` | date | Always. | Day signed, or the day of the filing's file if that is earlier. | - |
| `dd_as_at_date` | timestamptz | Always. | When the House last wrote the filing's file. | - |
| `dd_sourced_at` | timestamptz | Always. | Start of the scrape that landed it. | - |

## `duckdata.data.house.lobbying_disclosures.source_files`

| Field | Type | Presence | Semantics | Raw |
|---|---|---|---|---|
| `source_file` | varchar | Always. | Key: path below https://disclosurespreview.house.gov/data/. | `archives.filename`; `listings.filename` and `file` |
| `forms` | varchar | Always. | LD-1 and LD-2, or LD-203. | the same |
| `list_row_no` | integer | Always. | Place in the House's list; null if no longer listed. | `listings.row_no` |
| `listed_name` | varchar | Always. | What the list calls it; ends in the New York time of its newest file. | `listings.name` |
| `landed_name` | varchar | Always. | What the list called it when it landed. | `archives.name` |
| `url` | varchar | Always. | Where it was. | `archives.url` |
| `modified_at` | timestamptz | Always. | When the House last built the ZIP. | `archives.last_modified` |
| `bytes` | bigint | Always. | Size of the ZIP. | `archives.bytes` |
| `sha256` | varchar | Always. | Of the ZIP as sent. | `archives.sha256` |
| `contents_sha256` | varchar | Always. | Over its files' names, CRCs, sizes and times. | `archives.contents_sha256` |
| `files` | bigint | Always. | Filings in it, each a row of its form's table but for `lost_filing_ids`. | `archives.files` |
| `repaired_files` | bigint | Always. | How many of those rows have an `xml_error`. | `archives.unreadable_files`, `unreadable.content` |
| `lost_filing_ids` | varchar[] | Always. | Filings whose file is nothing but zero bytes, so that nothing is known. | `unreadable.member_name`, `unreadable.content` |
| `dd_effective_date` | date | Always. | UTC day of `dd_as_at_date`. | - |
| `dd_as_at_date` | timestamptz | Always. | Time of the ZIP's newest file; when it is empty, when it was built. | - |
| `dd_sourced_at` | timestamptz | Always. | Start of the scrape that landed it. | - |
