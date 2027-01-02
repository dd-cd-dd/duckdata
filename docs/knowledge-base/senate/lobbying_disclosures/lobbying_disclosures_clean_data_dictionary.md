# Senate lobbying disclosures: clean tables data dictionary (`duckdata.data.senate.lobbying_disclosures.*`)

Derivation rules, checks, safe querying and what is left out: [clean_tables.md](clean_tables.md). Types from [V67](../../../../incubator/V67__data_senate_lobbying_disclosures.sql). Rows and shares are of a build on 2027-01-01 that had the filings for 1999 and 2016, the contribution reports for 2016 alone, all registrants, and 138,005 clients of LDA.gov's list: fields that few filings of 1999 fill are null in fewer once all years are in. "Raw" is the column, or the key inside its JSON, of [`duckdata.raw.senate.lobbying_disclosures`](lobbying_disclosures_data_dictionary.md) that a field is from.

## Tables

| Table | Grain and key | Rows | Raw that feeds it |
|---|---|---:|---|
| [`duckdata.data.senate.lobbying_disclosures.filings`](#duckdatadatasenatelobbying_disclosuresfilings) | Who pays whom to lobby Washington, and how much. One row per registration or report: `filing_uuid`. | 103,691 | `filings` |
| [`duckdata.data.senate.lobbying_disclosures.activities`](#duckdatadatasenatelobbying_disclosuresactivities) | What was lobbied on, issue area by issue area. One row per filing and issue area: `filing_uuid`, `activity_no`. | 193,168 | `filings.lobbying_activities` |
| [`duckdata.data.senate.lobbying_disclosures.activity_lobbyists`](#duckdatadatasenatelobbying_disclosuresactivity_lobbyists) | Who lobbied on which issue, and their former office. One row per lobbyist, issue area and filing: `filing_uuid`, `activity_no`, `lobbyist_no`. | 582,314 | `filings.lobbying_activities[].lobbyists` |
| [`duckdata.data.senate.lobbying_disclosures.activity_government_entities`](#duckdatadatasenatelobbying_disclosuresactivity_government_entities) | Which part of government was lobbied on which issue. One row per body, issue area and filing: `filing_uuid`, `activity_no`, `entity_no`. | 770,406 | `filings.lobbying_activities[].government_entities` |
| [`duckdata.data.senate.lobbying_disclosures.foreign_entities`](#duckdatadatasenatelobbying_disclosuresforeign_entities) | Foreign owners and backers of a client. One row per entity and filing: `filing_uuid`, `entity_no`. | 815 | `filings.foreign_entities` |
| [`duckdata.data.senate.lobbying_disclosures.affiliated_organizations`](#duckdatadatasenatelobbying_disclosuresaffiliated_organizations) | Organisations behind a client: who else pays or directs. One row per organisation and filing: `filing_uuid`, `organization_no`. | 1,166 | `filings.affiliated_organizations` |
| [`duckdata.data.senate.lobbying_disclosures.convictions`](#duckdatadatasenatelobbying_disclosuresconvictions) | Lobbyists convicted of bribery, fraud and the like. One row per conviction and filing: `filing_uuid`, `conviction_no`. | 0 | `filings.conviction_disclosures` |
| [`duckdata.data.senate.lobbying_disclosures.contribution_reports`](#duckdatadatasenatelobbying_disclosurescontribution_reports) | Half-yearly reports of political giving (LD-203). One row per LD-203 report: `filing_uuid`. | 33,129 | `contributions` |
| [`duckdata.data.senate.lobbying_disclosures.contributions`](#duckdatadatasenatelobbying_disclosurescontributions) | Political gifts by lobbyists and registrants. One row per gift and report: `filing_uuid`, `contribution_no`. | 182,253 | `contributions.contribution_items` |
| [`duckdata.data.senate.lobbying_disclosures.registrants`](#duckdatadatasenatelobbying_disclosuresregistrants) | Firms and organisations that lobby. One row per registrant: `registrant_id`. | 17,622 | `registrants`, and `registrant` of the other four |
| [`duckdata.data.senate.lobbying_disclosures.clients`](#duckdatadatasenatelobbying_disclosuresclients) | For whom registrants lobby. One row per client of a registrant: `client_id`. | 138,005 | `clients`, and `client` of `filings` |
| [`duckdata.data.senate.lobbying_disclosures.lobbyists`](#duckdatadatasenatelobbying_disclosureslobbyists) | People who lobby. One row per lobbyist of a registrant: `lobbyist_id`. | 27,501 | `lobbyists`, and `lobbyist` of `filings` and `contributions` |
| [`duckdata.data.senate.lobbying_disclosures.codes`](#duckdatadatasenatelobbying_disclosurescodes) | Every code of LDA.gov, in words. One row per code of a list: `list`, `code`. | 731 | `constants` |
| [`duckdata.data.senate.lobbying_disclosures.coverage`](#duckdatadatasenatelobbying_disclosurescoverage) | Which part of LDA.gov is here, and is it whole. One row per part of the crawl: `part`. | 53 | `listings` |
| [`duckdata.data.senate.lobbying_disclosures.documents`](#duckdatadatasenatelobbying_disclosuresdocuments) | The filings as LDA.gov shows them. One row per document: `document_id`. | 0 | `documents` |
| [`duckdata.data.senate.lobbying_disclosures.pages`](#duckdatadatasenatelobbying_disclosurespages) | The text of those documents. One row per page of a PDF: `document_id`, `page_no`. | 0 | `documents` |

| All tables | |
|---|---|
| Rebuilt | The first 14 from one lake snapshot, replaced whole in one transaction; `documents` and `pages` after them, for the documents that are new or landed again. |
| Text | As sent, less the white space around it. No table holds an empty string, null instead, but for `pages.page_text`: a page without text has `''`. |
| Versions | `is_latest` is false on a filing that a later one replaced, and on its items. Filter it. |
| Item numbers | The place in the filing's own list, from 1, without gaps. |
| Names | Of registrants, clients and lobbyists: those of today, the same in every table. |
| Row order | Not guaranteed: use `order by`. |
| Lineage columns | `dd_effective_date`, `dd_as_at_date`, `dd_sourced_at` end every table: [ARCHITECTURE.md](../../../dev/ARCHITECTURE.md#lineage). An item has those of its filing. |

## `duckdata.data.senate.lobbying_disclosures.filings`

| Field | Type | Presence | Semantics | Raw |
|---|---|---|---|---|
| `filing_uuid` | varchar | Always. | LDA.gov's id of the filing. | `filing_uuid` |
| `form` | varchar | Always. | LD-1 a registration, LD-2 a report. | `filing_type` |
| `filing_type_code` | varchar | Always. | RR, RA a registration and its amendment; Q1, 1A, 1T, 1@ and so on a report. [All types](codes.md#filing-types). | `filing_type` |
| `filing_type_name` | varchar | Always. | That type in words. | `filing_type_display` |
| `report_year` | bigint | Always. | Year it is for. | `filing_year` |
| `report_period` | varchar | Always. | Q1 to Q4; H1, H2 for the half-years before 2008. | `filing_period` |
| `report_period_name` | varchar | Always. | That period as LDA.gov writes it. | `filing_period_display` |
| `period_start` | date | Always. | First day of the period. | `filing_year`, `filing_period` |
| `period_end` | date | Always. | Last day of the period. | `filing_year`, `filing_period` |
| `report_quarter` | bigint | Null in 30%. | 1 to 4; null for the half-years before 2008. | `filing_period` |
| `is_amendment` | boolean | Always. | Whether it amends one posted before. | `filing_type` |
| `is_termination` | boolean | Always. | Whether it ends the registration. | `filing_type` |
| `is_no_activity` | boolean | Always. | Whether it says that no lobbying took place. | `filing_type` |
| `registrant_id` | bigint | Always. | Who lobbies; joins registrants. [Identifiers](identifiers_and_matching.md#registrants). | `registrant.id` |
| `registrant_house_id` | varchar | Null in 18%. | The House's number of the registrant, where it has one. | `registrant.house_registrant_id` |
| `registrant_name` | varchar | Always. | Their name now, as in registrants. | `registrant.name` |
| `client_id` | bigint | Always. | For whom; joins clients. [Identifiers](identifiers_and_matching.md#two-numbers-for-a-client). | `client.id` |
| `client_senate_id` | varchar | Can be null; none is. | Number of the client within its registrant; null while it has none. | `client.client_id` |
| `client_name` | varchar | Always. | The client's name now, as in clients. | `client.name` |
| `is_self_lobbying` | boolean | Null in 62%. | Whether the registrant lobbies for itself; null where not stated, as on most firms'. | `client.client_self_select` |
| `is_client_government_entity` | boolean | Null in 22%. | Whether the client is a state or local government; null where not stated. | `client.client_government_entity` |
| `income_usd` | double | Null in 46%. | What the client paid the firm in the period; null on LD-1 or if not stated. [Nulls](amounts.md#a-null-amount), [what not to add](amounts.md#what-must-not-be-added). | `income` |
| `expenses_usd` | double | Null in 89%. | What an organisation spent on its own lobbying; null on LD-1 or if not stated. [Nulls](amounts.md#a-null-amount), [what not to add](amounts.md#what-must-not-be-added). | `expenses` |
| `expenses_method_code` | varchar | Null in 90%. | How expenses were counted: A, B or C. [Methods](codes.md#expense-methods). | `expenses_method` |
| `expenses_method_name` | varchar | Null in 90%. | That method: LDA definitions, or a section of the tax code. | `expenses_method` |
| `filing_date` | date | Null in <0.1%. | Day posted, New York; null if before 1996 or still to come. | `dt_posted` |
| `posted_at` | timestamp | Null in <0.1%. | New York time posted; midnight where the day alone is known, as before 2008. | `dt_posted` |
| `posted_at_text` | varchar | Always. | As sent, with its offset from UTC. | `dt_posted` |
| `is_posted_before_period` | boolean | Always. | Posted before the period began: one of the two is wrong, or the report is early. | `dt_posted` |
| `version_no` | bigint | Always. | 1 for the first posted of its versions, then 2, 3. | computed |
| `is_latest` | boolean | Always. | The last posted of its versions, and still listed: filter it, or count twice. [The rule](clean_tables.md#which-filing-counts). | computed |
| `replaced_by_filing_uuid` | varchar | Null in 94.4%. | The next version; null on the last. | computed |
| `is_version_order_known` | boolean | Always. | False if a version shares its posting time, or one has none. | computed |
| `unlisted_date` | date | Null in all so far. | Day a later scrape no longer found it at LDA.gov; null while listed. | `unlisted` |
| `termination_date` | date | Null in 96.8%. | Day the lobbying ended; null if none or an impossible one is given. | `termination_date` |
| `termination_date_text` | varchar | Null in 96.8%. | As sent. | `termination_date` |
| `issue_area_codes` | varchar[] | Always. | Issue areas lobbied on, in the filing's order; empty if none. | `lobbying_activities[].general_issue_code` |
| `posted_by_name` | varchar | Null in 30%. | Who posted it; on hardly any filing of before 2008. | `posted_by_name` |
| `registrant_address1` | varchar | Null in 30%. | First line of the registrant's address on the filing. | `registrant_address_1` |
| `registrant_address2` | varchar | Null in 65%. | Second line. | `registrant_address_2` |
| `registrant_city` | varchar | Null in 30%. | City of that address. | `registrant_city` |
| `registrant_state_code` | varchar | Null in 30%. | State of that address, or a Canadian province. | `registrant_state` |
| `registrant_state_name` | varchar | Null in 30%. | That state in words. | `constants` |
| `registrant_zip` | varchar | Null in 30%. | ZIP code, or the postcode abroad. | `registrant_zip` |
| `registrant_country_code` | varchar | Can be null; none is. | Country of that address; null if the name is not in codes. | `constants` |
| `registrant_country_name` | varchar | Can be null; none is. | That country in words. | `registrant_country` |
| `registrant_principal_country_code` | varchar | Null in 65%. | Country of the main place of business. | `constants` |
| `registrant_principal_country_name` | varchar | Null in 65%. | That country in words. | `registrant_ppb_country` |
| `is_registrant_address_changed` | boolean | Null in 34%. | Whether the filing says that the address is new. | `registrant_different_address` |
| `document_url` | varchar | Always. | The filing as a web page or PDF; equals documents.url. | `filing_document_url` |
| `document_media_type` | varchar | Always. | What that address serves: text/html or application/pdf. | `filing_document_content_type` |
| `dd_effective_date` | date | Always. | Eastern day it was posted. Kept as sent where that day cannot be: 1905-06-24 on one filing. | `dd_effective_date` |
| `dd_as_at_date` | timestamptz | Always. | When LDA.gov answered with it. | `dd_as_at_date` |
| `dd_sourced_at` | timestamptz | Always. | Start of the scrape that landed it. | `dd_sourced_at` |

## `duckdata.data.senate.lobbying_disclosures.activities`

| Field | Type | Presence | Semantics | Raw |
|---|---|---|---|---|
| `filing_uuid` | varchar | Always. | Its filing, in filings. | `filing_uuid` |
| `activity_no` | bigint | Always. | Place in the filing's list, from 1. | computed |
| `form` | varchar | Always. | LD-1 a registration, LD-2 a report. | `filing_type` |
| `registrant_id` | bigint | Always. | Who lobbies; joins registrants. | `registrant.id` |
| `registrant_name` | varchar | Always. | Their name now, as in registrants. | `registrant.name` |
| `client_id` | bigint | Always. | For whom; joins clients. | `client.id` |
| `client_name` | varchar | Always. | The client's name now, as in clients. | `client.name` |
| `report_year` | bigint | Always. | Year the filing is for. | `filing_year` |
| `report_period` | varchar | Always. | Period the filing is for: Q1 to Q4, and H1, H2 before 2008. | `filing_period` |
| `is_latest` | boolean | Always. | False if a later filing replaced its filing: filter it. [The rule](clean_tables.md#which-filing-counts). | computed |
| `issue_area_code` | varchar | Always. | Issue area, such as TAX or HCR. [All codes](codes.md#issue-areas). | `general_issue_code` |
| `issue_area_name` | varchar | Always. | That area in words. | `general_issue_code_display` |
| `specific_issues` | varchar | Null in 27%. | Bills and matters in the filer's words; hardly any before 2008. [How to read it](reading_the_fields.md#specific-issues). | `description` |
| `is_house_contacted` | boolean | Always. | Whether the House is among the bodies contacted. | `government_entities` |
| `is_senate_contacted` | boolean | Always. | Whether the Senate is among the bodies contacted. | `government_entities` |
| `government_entities` | bigint | Always. | How many bodies were contacted. | `government_entities` |
| `has_entities_by_issue` | boolean | Always. | False if the bodies are those of the whole filing, as before 2021-02-14. [Why](reading_the_fields.md#agencies-are-of-the-filing). | `dt_posted` |
| `lobbyists` | bigint | Always. | How many lobbyists are named. | `lobbyists` |
| `foreign_entity_interest` | varchar | Null in 97.6%. | Interest of foreign entities in the issue, in the filer's words. | `foreign_entity_issues` |
| `is_foreign_interest_asked` | boolean | Always. | False on LD-1, which does not ask, and on filings of before 2008. | `foreign_entity_issues` |
| `dd_effective_date` | date | Always. | Eastern day its filing was posted, as sent. | `dd_effective_date` |
| `dd_as_at_date` | timestamptz | Always. | When LDA.gov answered with its filing. | `dd_as_at_date` |
| `dd_sourced_at` | timestamptz | Always. | Start of the scrape that landed it. | `dd_sourced_at` |

## `duckdata.data.senate.lobbying_disclosures.activity_lobbyists`

| Field | Type | Presence | Semantics | Raw |
|---|---|---|---|---|
| `filing_uuid` | varchar | Always. | Its filing, in filings. | `filing_uuid` |
| `activity_no` | bigint | Always. | The issue area; joins activities. | computed |
| `lobbyist_no` | bigint | Always. | Place in its list, from 1; one person can be there twice. | computed |
| `form` | varchar | Always. | LD-1 a registration, LD-2 a report. | `filing_type` |
| `registrant_id` | bigint | Always. | Who lobbies; joins registrants. | `registrant.id` |
| `registrant_name` | varchar | Always. | Their name now, as in registrants. | `registrant.name` |
| `client_id` | bigint | Always. | For whom; joins clients. | `client.id` |
| `client_name` | varchar | Always. | The client's name now, as in clients. | `client.name` |
| `report_year` | bigint | Always. | Year the filing is for. | `filing_year` |
| `report_period` | varchar | Always. | Period the filing is for: Q1 to Q4, and H1, H2 before 2008. | `filing_period` |
| `is_latest` | boolean | Always. | False if a later filing replaced its filing: filter it. [The rule](clean_tables.md#which-filing-counts). | computed |
| `issue_area_code` | varchar | Always. | Issue area, as in activities. [All codes](codes.md#issue-areas). | `general_issue_code` |
| `lobbyist_id` | bigint | Always. | The lobbyist; joins lobbyists. One per registrant, not per person. [Not a person](identifiers_and_matching.md#lobbyists). | `lobbyist.id` |
| `lobbyist_name` | varchar | Null in <0.1%. | Their name now, as in lobbyists. | `lobbyist` |
| `covered_position` | varchar | Null in 50%. | Former public office, in the filer's words; can be N/A. [How to read it](reading_the_fields.md#covered-positions). | `covered_position` |
| `is_new` | boolean | Null in 33%. | Whether new on this filing; null where not stated. | `new` |
| `dd_effective_date` | date | Always. | Eastern day its filing was posted, as sent. | `dd_effective_date` |
| `dd_as_at_date` | timestamptz | Always. | When LDA.gov answered with its filing. | `dd_as_at_date` |
| `dd_sourced_at` | timestamptz | Always. | Start of the scrape that landed it. | `dd_sourced_at` |

## `duckdata.data.senate.lobbying_disclosures.activity_government_entities`

| Field | Type | Presence | Semantics | Raw |
|---|---|---|---|---|
| `filing_uuid` | varchar | Always. | Its filing, in filings. | `filing_uuid` |
| `activity_no` | bigint | Always. | The issue area; joins activities. | computed |
| `entity_no` | bigint | Always. | Place in its list, from 1. | computed |
| `form` | varchar | Always. | LD-1 a registration, LD-2 a report. | `filing_type` |
| `registrant_id` | bigint | Always. | Who lobbies; joins registrants. | `registrant.id` |
| `registrant_name` | varchar | Always. | Their name now, as in registrants. | `registrant.name` |
| `client_id` | bigint | Always. | For whom; joins clients. | `client.id` |
| `client_name` | varchar | Always. | The client's name now, as in clients. | `client.name` |
| `report_year` | bigint | Always. | Year the filing is for. | `filing_year` |
| `report_period` | varchar | Always. | Period the filing is for: Q1 to Q4, and H1, H2 before 2008. | `filing_period` |
| `is_latest` | boolean | Always. | False if a later filing replaced its filing: filter it. [The rule](clean_tables.md#which-filing-counts). | computed |
| `issue_area_code` | varchar | Always. | Issue area, as in activities. [All codes](codes.md#issue-areas). | `general_issue_code` |
| `entity_code` | varchar | Always. | LDA.gov's number of the body: 1 the Senate, 2 the House. [Most frequent](codes.md#houses-and-agencies). | `id` |
| `entity_name` | varchar | Always. | The body, such as Treasury, Dept of. | `name` |
| `has_entities_by_issue` | boolean | Always. | False if the bodies are those of the whole filing, as before 2021-02-14. [Why](reading_the_fields.md#agencies-are-of-the-filing). | `dt_posted` |
| `dd_effective_date` | date | Always. | Eastern day its filing was posted, as sent. | `dd_effective_date` |
| `dd_as_at_date` | timestamptz | Always. | When LDA.gov answered with its filing. | `dd_as_at_date` |
| `dd_sourced_at` | timestamptz | Always. | Start of the scrape that landed it. | `dd_sourced_at` |

## `duckdata.data.senate.lobbying_disclosures.foreign_entities`

| Field | Type | Presence | Semantics | Raw |
|---|---|---|---|---|
| `filing_uuid` | varchar | Always. | Its filing, in filings. | `filing_uuid` |
| `entity_no` | bigint | Always. | Place in the filing's list, from 1. | computed |
| `form` | varchar | Always. | LD-1 a registration, LD-2 a report. | `filing_type` |
| `registrant_id` | bigint | Always. | Who lobbies; joins registrants. | `registrant.id` |
| `registrant_name` | varchar | Always. | Their name now, as in registrants. | `registrant.name` |
| `client_id` | bigint | Always. | For whom; joins clients. | `client.id` |
| `client_name` | varchar | Always. | The client's name now, as in clients. | `client.name` |
| `report_year` | bigint | Always. | Year the filing is for. | `filing_year` |
| `report_period` | varchar | Always. | Period the filing is for: Q1 to Q4, and H1, H2 before 2008. | `filing_period` |
| `is_latest` | boolean | Always. | False if a later filing replaced its filing: filter it. [The rule](clean_tables.md#which-filing-counts). | computed |
| `entity_name` | varchar | Always. | The entity. | `name` |
| `contribution_usd` | double | Null in 0.4%. | What it gave towards the lobbying; 0 where none is stated. | `contribution` |
| `ownership_percent` | double | Null in 39%. | Its share of the client, 0 to 100; 0 where none is stated. | `ownership_percentage` |
| `address` | varchar | Null in 39%. | Street address. | `address` |
| `city` | varchar | Null in 39%. | City of that address. | `city` |
| `state_code` | varchar | Null in 91.3%. | State of that address. | `state` |
| `state_name` | varchar | Null in 91.3%. | That state in words. | `state_display` |
| `country_code` | varchar | Null in 0.2%. | Country of that address. | `country` |
| `country_name` | varchar | Can be null; none is. | That country in words; * Undetermined where the filer chose none. | `country_display` |
| `principal_city` | varchar | Null in 73%. | City of the main place of business, where it is another. | `ppb_city` |
| `principal_state_code` | varchar | Null in 95.2%. | State of the main place of business. | `ppb_state` |
| `principal_state_name` | varchar | Null in 95.2%. | That state in words. | `ppb_state_display` |
| `principal_country_code` | varchar | Null in 0.2%. | Country of the main place of business. | `ppb_country` |
| `principal_country_name` | varchar | Can be null; none is. | That country in words; * Undetermined where the filer chose none. | `ppb_country_display` |
| `dd_effective_date` | date | Always. | Eastern day its filing was posted, as sent. | `dd_effective_date` |
| `dd_as_at_date` | timestamptz | Always. | When LDA.gov answered with its filing. | `dd_as_at_date` |
| `dd_sourced_at` | timestamptz | Always. | Start of the scrape that landed it. | `dd_sourced_at` |

## `duckdata.data.senate.lobbying_disclosures.affiliated_organizations`

| Field | Type | Presence | Semantics | Raw |
|---|---|---|---|---|
| `filing_uuid` | varchar | Always. | Its filing, in filings. | `filing_uuid` |
| `organization_no` | bigint | Always. | Place in the filing's list, from 1. | computed |
| `form` | varchar | Always. | LD-1 a registration, LD-2 a report. | `filing_type` |
| `registrant_id` | bigint | Always. | Who lobbies; joins registrants. | `registrant.id` |
| `registrant_name` | varchar | Always. | Their name now, as in registrants. | `registrant.name` |
| `client_id` | bigint | Always. | For whom; joins clients. | `client.id` |
| `client_name` | varchar | Always. | The client's name now, as in clients. | `client.name` |
| `report_year` | bigint | Always. | Year the filing is for. | `filing_year` |
| `report_period` | varchar | Always. | Period the filing is for: Q1 to Q4, and H1, H2 before 2008. | `filing_period` |
| `is_latest` | boolean | Always. | False if a later filing replaced its filing: filter it. [The rule](clean_tables.md#which-filing-counts). | computed |
| `organization_name` | varchar | Always. | The organisation. | `name` |
| `organization_url` | varchar | Null in 89%. | Web page that the filing gives. | `url` |
| `address1` | varchar | Null in 29%. | First line of its address. | `address_1` |
| `address2` | varchar | Null in all so far. | Second line. | `address_2` |
| `address3` | varchar | Null in 97.6%. | Third line. | `address_3` |
| `address4` | varchar | Null in all so far. | Fourth line. | `address_4` |
| `city` | varchar | Null in 29%. | City of that address. | `city` |
| `state_code` | varchar | Null in 32%. | State of that address. | `state` |
| `state_name` | varchar | Null in 32%. | That state in words. | `state_display` |
| `zip` | varchar | Null in 32%. | ZIP code, or the postcode abroad. | `zip` |
| `country_code` | varchar | Null in 0.4%. | Country of that address. | `country` |
| `country_name` | varchar | Can be null; none is. | That country in words; * Undetermined where the filer chose none. | `country_display` |
| `principal_city` | varchar | Null in 91.1%. | City of the main place of business, where it is another. | `ppb_city` |
| `principal_state_code` | varchar | Null in 32%. | State of the main place of business. | `ppb_state` |
| `principal_state_name` | varchar | Null in 32%. | That state in words. | `ppb_state_display` |
| `principal_country_code` | varchar | Null in 0.3%. | Country of the main place of business. | `ppb_country` |
| `principal_country_name` | varchar | Can be null; none is. | That country in words; * Undetermined where the filer chose none. | `ppb_country_display` |
| `dd_effective_date` | date | Always. | Eastern day its filing was posted, as sent. | `dd_effective_date` |
| `dd_as_at_date` | timestamptz | Always. | When LDA.gov answered with its filing. | `dd_as_at_date` |
| `dd_sourced_at` | timestamptz | Always. | Start of the scrape that landed it. | `dd_sourced_at` |

## `duckdata.data.senate.lobbying_disclosures.convictions`

| Field | Type | Presence | Semantics | Raw |
|---|---|---|---|---|
| `filing_uuid` | varchar | Always. | Its filing, in filings. | `filing_uuid` |
| `conviction_no` | bigint | Always. | Place in the filing's list, from 1. | computed |
| `form` | varchar | Always. | LD-1 a registration, LD-2 a report. | `filing_type` |
| `registrant_id` | bigint | Always. | Who lobbies; joins registrants. | `registrant.id` |
| `registrant_name` | varchar | Always. | Their name now, as in registrants. | `registrant.name` |
| `client_id` | bigint | Always. | For whom; joins clients. | `client.id` |
| `client_name` | varchar | Always. | The client's name now, as in clients. | `client.name` |
| `report_year` | bigint | Always. | Year the filing is for. | `filing_year` |
| `report_period` | varchar | Always. | Period the filing is for: Q1 to Q4, and H1, H2 before 2008. | `filing_period` |
| `is_latest` | boolean | Always. | False if a later filing replaced its filing: filter it. [The rule](clean_tables.md#which-filing-counts). | computed |
| `lobbyist_id` | bigint | Always. | The lobbyist; joins lobbyists. | `lobbyist.id` |
| `lobbyist_name` | varchar | Can be null. | Their name now, as in lobbyists. | `lobbyist` |
| `conviction_date` | date | Can be null. | Day of the conviction; null if none or an impossible one is given. | `date` |
| `conviction_date_text` | varchar | Can be null. | As sent. | `date` |
| `conviction_description` | varchar | Can be null. | The offence, in the filer's words. | `description` |
| `dd_effective_date` | date | Always. | Eastern day its filing was posted, as sent. | `dd_effective_date` |
| `dd_as_at_date` | timestamptz | Always. | When LDA.gov answered with its filing. | `dd_as_at_date` |
| `dd_sourced_at` | timestamptz | Always. | Start of the scrape that landed it. | `dd_sourced_at` |

## `duckdata.data.senate.lobbying_disclosures.contribution_reports`

| Field | Type | Presence | Semantics | Raw |
|---|---|---|---|---|
| `filing_uuid` | varchar | Always. | LDA.gov's id of the report. | `filing_uuid` |
| `filer_type_code` | varchar | Always. | organization for a registrant, lobbyist for one of its lobbyists. | `filer_type` |
| `filer_type_name` | varchar | Always. | That type in words. | `filer_type_display` |
| `registrant_id` | bigint | Always. | The registrant, or the lobbyist's employer; joins registrants. | `registrant.id` |
| `registrant_house_id` | varchar | Null in 21%. | The House's number of the registrant, where it has one. | `registrant.house_registrant_id` |
| `registrant_name` | varchar | Always. | Their name now, as in registrants. | `registrant.name` |
| `lobbyist_id` | bigint | Null in 29%. | The lobbyist who files; joins lobbyists. Null for an organisation. | `lobbyist.id` |
| `lobbyist_name` | varchar | Null in 29%. | Their name now, as in lobbyists. | `lobbyist` |
| `filing_type_code` | varchar | Always. | MM, YY for the two half-years, MA, YA their amendments. [All types](codes.md#filing-types). | `filing_type` |
| `filing_type_name` | varchar | Always. | That type in words. | `filing_type_display` |
| `report_year` | bigint | Always. | Year it is for. | `filing_year` |
| `report_period` | varchar | Always. | H1 or H2. | `filing_period` |
| `report_period_name` | varchar | Always. | That period as LDA.gov writes it. | `filing_period_display` |
| `period_start` | date | Always. | First day of the period. | `filing_year`, `filing_period` |
| `period_end` | date | Always. | Last day of the period. | `filing_year`, `filing_period` |
| `is_amendment` | boolean | Always. | Whether it amends one posted before. | `filing_type` |
| `is_no_contributions` | boolean | Always. | Whether it says that nothing was given. | `no_contributions` |
| `contributions` | bigint | Always. | How many rows of contributions are its. | `contribution_items` |
| `pac_names` | varchar[] | Always. | Political action committees the filer controls; empty if none. | `pacs` |
| `filer_comments` | varchar | Null in 91.5%. | In the filer's words. | `comments` |
| `filing_date` | date | Can be null; none is. | Day posted, New York; null if before 1996 or still to come. | `dt_posted` |
| `posted_at` | timestamp | Can be null; none is. | New York time posted; midnight where the day alone is known, as before 2008. | `dt_posted` |
| `posted_at_text` | varchar | Always. | As sent, with its offset from UTC. | `dt_posted` |
| `is_posted_before_period` | boolean | Always. | Posted before the period began: one of the two is wrong, or the report is early. | `dt_posted` |
| `version_no` | bigint | Always. | 1 for the first posted of its versions, then 2, 3. | computed |
| `is_latest` | boolean | Always. | The last posted of its versions, and still listed: filter it, or count twice. [The rule](clean_tables.md#which-filing-counts). | computed |
| `replaced_by_filing_uuid` | varchar | Null in 95.8%. | The next version; null on the last. | computed |
| `is_version_order_known` | boolean | Always. | False if a version shares its posting time, or one has none. | computed |
| `unlisted_date` | date | Null in all so far. | Day a later scrape no longer found it at LDA.gov; null while listed. | `unlisted` |
| `contact_name` | varchar | Null in 71%. | Whom to ask at an organisation. | `contact_name` |
| `address1` | varchar | Can be null; none is. | First line of the filer's address. | `address_1` |
| `address2` | varchar | Null in 54%. | Second line. | `address_2` |
| `city` | varchar | Can be null; none is. | City of that address. | `city` |
| `state_code` | varchar | Null in 0.2%. | State of that address. | `state` |
| `state_name` | varchar | Null in 0.2%. | That state in words. | `state_display` |
| `zip` | varchar | Null in <0.1%. | ZIP code, or the postcode abroad. | `zip` |
| `country_code` | varchar | Null in 0.3%. | Country of that address. | `country` |
| `country_name` | varchar | Null in 0.3%. | That country in words. | `country_display` |
| `document_url` | varchar | Always. | The report as a web page or PDF; equals documents.url. | `filing_document_url` |
| `document_media_type` | varchar | Always. | What that address serves: text/html or application/pdf. | `filing_document_content_type` |
| `dd_effective_date` | date | Always. | Eastern day it was posted. | `dd_effective_date` |
| `dd_as_at_date` | timestamptz | Always. | When LDA.gov answered with it. | `dd_as_at_date` |
| `dd_sourced_at` | timestamptz | Always. | Start of the scrape that landed it. | `dd_sourced_at` |

## `duckdata.data.senate.lobbying_disclosures.contributions`

| Field | Type | Presence | Semantics | Raw |
|---|---|---|---|---|
| `filing_uuid` | varchar | Always. | Its filing, in contribution_reports. | `filing_uuid` |
| `contribution_no` | bigint | Always. | Place in the report's list, from 1. | computed |
| `filer_type_code` | varchar | Always. | organization for a registrant, lobbyist for one of its lobbyists. | `filer_type` |
| `registrant_id` | bigint | Always. | The registrant, or the lobbyist's employer; joins registrants. | `registrant.id` |
| `registrant_name` | varchar | Always. | Their name now, as in registrants. | `registrant.name` |
| `lobbyist_id` | bigint | Null in 76%. | The lobbyist who reports it; joins lobbyists. Null for an organisation. | `lobbyist.id` |
| `lobbyist_name` | varchar | Null in 76%. | Their name now, as in lobbyists. | `lobbyist` |
| `report_year` | bigint | Always. | Year the report is for. | `filing_year` |
| `report_period` | varchar | Always. | H1 or H2. | `filing_period` |
| `is_latest` | boolean | Always. | False if a later report replaced its report: filter it. [The rule](clean_tables.md#which-filing-counts). | computed |
| `contribution_type_code` | varchar | Always. | feca a campaign gift; he, me, ple, pic the other kinds. [Types](codes.md#contribution-types). | `contribution_type` |
| `contribution_type_name` | varchar | Always. | That kind in words. | `contribution_type_display` |
| `contributor_name` | varchar | Can be null; none is. | Who gave: the filer by name, or a PAC of theirs. | `contributor_name` |
| `payee_name` | varchar | Can be null; none is. | Who was paid. | `payee_name` |
| `honoree_name` | varchar | Can be null; none is. | The official or candidate it was for. | `honoree_name` |
| `amount_usd` | double | Can be null; none is. | The amount as reported; can be 0 or negative, a refund. [Impossible amounts](amounts.md#impossible-amounts). | `amount` |
| `contribution_date` | date | Can be null; none is. | Day given; null if none or an impossible one is given. | `date` |
| `contribution_date_text` | varchar | Can be null; none is. | As sent. | `date` |
| `dd_effective_date` | date | Always. | Eastern day its filing was posted, as sent. | `dd_effective_date` |
| `dd_as_at_date` | timestamptz | Always. | When LDA.gov answered with its filing. | `dd_as_at_date` |
| `dd_sourced_at` | timestamptz | Always. | Start of the scrape that landed it. | `dd_sourced_at` |

## `duckdata.data.senate.lobbying_disclosures.registrants`

| Field | Type | Presence | Semantics | Raw |
|---|---|---|---|---|
| `registrant_id` | bigint | Always. | LDA.gov's id; `registrant_id` in the House's copy too. | `id` |
| `registrant_house_id` | varchar | Null in 39%. | The House's number, where it has one; a few are on two registrants. [Identifiers](identifiers_and_matching.md#registrants). | `house_registrant_id` |
| `registrant_name` | varchar | Always. | The organisation, or the person who lobbies alone. | `name` |
| `registrant_description` | varchar | Null in 55%. | Its business, in its words. | `description` |
| `address1` | varchar | Can be null; none is. | First line of its address. | `address_1` |
| `address2` | varchar | Null in 70%. | Second line. | `address_2` |
| `address3` | varchar | Null in 99.3%. | Third line. | `address_3` |
| `address4` | varchar | Null in 99.5%. | Fourth line. | `address_4` |
| `city` | varchar | Null in 3.0%. | City of that address. | `city` |
| `state_code` | varchar | Null in 0.7%. | State of that address, or a Canadian province. | `state` |
| `state_name` | varchar | Null in 0.7%. | That state in words; a province's code again. | `state_display` |
| `zip` | varchar | Null in 2.2%. | ZIP code, or the postcode abroad. | `zip` |
| `country_code` | varchar | Null in <0.1%. | Country of that address. | `country` |
| `country_name` | varchar | Can be null; none is. | That country in words. | `country_display` |
| `principal_country_code` | varchar | Null in <0.1%. | Country of its main place of business. | `ppb_country` |
| `principal_country_name` | varchar | Can be null; none is. | That country in words. | `ppb_country_display` |
| `contact_name` | varchar | Null in 24%. | Whom to ask. | `contact_name` |
| `contact_phone` | varchar | Null in 27%. | Their telephone number, as typed. | `contact_telephone` |
| `updated_at` | timestamp | Can be null; none is. | New York time of LDA.gov's last change to it. | `dt_updated` |
| `is_in_list` | boolean | Always. | Whether the API's own list had it; if not, a filing did. | computed |
| `unlisted_date` | date | Null in all so far. | Day a later scrape no longer found it at LDA.gov; null while listed. | `unlisted` |
| `dd_effective_date` | date | Always. | New York day of updated_at. | `dt_updated` |
| `dd_as_at_date` | timestamptz | Always. | When LDA.gov answered with this state. | `dd_as_at_date` |
| `dd_sourced_at` | timestamptz | Always. | Start of the scrape that landed it. | `dd_sourced_at` |

## `duckdata.data.senate.lobbying_disclosures.clients`

| Field | Type | Presence | Semantics | Raw |
|---|---|---|---|---|
| `client_id` | bigint | Always. | LDA.gov's id of the client at this registrant. | `id` |
| `client_senate_id` | varchar | Null in <0.1%. | Number of the client within its registrant; null while it has none. [Two numbers](identifiers_and_matching.md#two-numbers-for-a-client). | `client_id` |
| `client_name` | varchar | Always. | The client. | `name` |
| `registrant_id` | bigint | Always. | Who lobbies for it; joins registrants. | `registrant.id` |
| `registrant_house_id` | varchar | Null in 20%. | The House's number of that registrant, where it has one. | `registrant.house_registrant_id` |
| `registrant_name` | varchar | Always. | That registrant's name now. | `registrant.name` |
| `client_description` | varchar | Null in 38%. | Its business, in the filer's words. | `general_description` |
| `is_self_lobbying` | boolean | Null in 53%. | Whether the registrant lobbies for itself; null where not stated. | `client_self_select` |
| `is_client_government_entity` | boolean | Null in 47%. | Whether it is a state or local government; null where not stated. | `client_government_entity` |
| `effective_date` | date | Null in 4.0%. | The client's effective date today; null if none or an impossible one is given. | `effective_date` |
| `effective_date_text` | varchar | Null in 0.1%. | As sent: 1899-12-30 and 1950-12-30 stand for no date. | `effective_date` |
| `state_code` | varchar | Null in 16%. | State of its address. | `state` |
| `state_name` | varchar | Null in 16%. | That state in words. | `state_display` |
| `country_code` | varchar | Null in 3.2%. | Country of its address. | `country` |
| `country_name` | varchar | Can be null; none is. | That country in words; * Undetermined where the filer chose none. | `country_display` |
| `principal_state_code` | varchar | Null in 26%. | State of its main place of business. | `ppb_state` |
| `principal_state_name` | varchar | Null in 26%. | That state in words. | `ppb_state_display` |
| `principal_country_code` | varchar | Null in 3.2%. | Country of its main place of business. | `ppb_country` |
| `principal_country_name` | varchar | Can be null; none is. | That country in words; * Undetermined where the filer chose none. | `ppb_country_display` |
| `is_in_list` | boolean | Always. | Whether the API's own list had it; if not, a filing did. | computed |
| `unlisted_date` | date | Null in all so far. | Day a later scrape no longer found it at LDA.gov; null while listed. | `unlisted` |
| `dd_effective_date` | date | Always. | UTC day of the answer that gave this state. | `dd_effective_date` |
| `dd_as_at_date` | timestamptz | Always. | When LDA.gov answered with this state. | `dd_as_at_date` |
| `dd_sourced_at` | timestamptz | Always. | Start of the scrape that landed it. | `dd_sourced_at` |

## `duckdata.data.senate.lobbying_disclosures.lobbyists`

| Field | Type | Presence | Semantics | Raw |
|---|---|---|---|---|
| `lobbyist_id` | bigint | Always. | LDA.gov's id of the lobbyist at this registrant. | `id` |
| `lobbyist_name` | varchar | Null in <0.1%. | First, middle and last name and suffix. | the names |
| `registrant_id` | bigint | Always. | For whom they work; joins registrants. | `registrant.id` |
| `registrant_house_id` | varchar | Null in 12%. | The House's number of that registrant, where it has one. | `registrant.house_registrant_id` |
| `registrant_name` | varchar | Always. | That registrant's name now. | `registrant.name` |
| `lobbyist_prefix_code` | varchar | Null in 87%. | Mr, Ms and so on. | `prefix` |
| `lobbyist_prefix_name` | varchar | Null in 87%. | That prefix in words. | `prefix_display` |
| `lobbyist_first_name` | varchar | Null in <0.1%. | First name. | `first_name` |
| `lobbyist_nickname` | varchar | Null in 99.7%. | Nickname. | `nickname` |
| `lobbyist_middle_name` | varchar | Null in 59%. | Middle name or initial. | `middle_name` |
| `lobbyist_last_name` | varchar | Null in <0.1%. | Last name. | `last_name` |
| `lobbyist_suffix_code` | varchar | Null in 96.6%. | Jr, III and so on. | `suffix` |
| `lobbyist_suffix_name` | varchar | Null in 96.6%. | That suffix in words. | `suffix_display` |
| `is_in_list` | boolean | Always. | Whether the API's own list had them; if not, a filing did. | computed |
| `unlisted_date` | date | Null in all so far. | Day a later scrape no longer found them at LDA.gov; null while listed. | `unlisted` |
| `dd_effective_date` | date | Always. | UTC day of the answer that gave this state. | `dd_effective_date` |
| `dd_as_at_date` | timestamptz | Always. | When LDA.gov answered with this state. | `dd_as_at_date` |
| `dd_sourced_at` | timestamptz | Always. | Start of the scrape that landed it. | `dd_sourced_at` |

## `duckdata.data.senate.lobbying_disclosures.codes`

| Field | Type | Presence | Semantics | Raw |
|---|---|---|---|---|
| `list` | varchar | Always. | The API's path of the list, such as filing/filingtypes. | `list` |
| `code` | varchar | Always. | The code. | `value` |
| `name` | varchar | Always. | What it means. | `name` |
| `list_row_no` | bigint | Always. | Place in its list. | `row_no` |
| `dd_effective_date` | date | Always. | UTC day of the API's answer. | `dd_effective_date` |
| `dd_as_at_date` | timestamptz | Always. | When LDA.gov answered with it. | `dd_as_at_date` |
| `dd_sourced_at` | timestamptz | Always. | Start of the scrape that landed it. | `dd_sourced_at` |

## `duckdata.data.senate.lobbying_disclosures.coverage`

| Field | Type | Presence | Semantics | Raw |
|---|---|---|---|---|
| `part` | varchar | Always. | The endpoint and, of filings and contributions, the year. | `part` |
| `endpoint` | varchar | Always. | filings, contributions, registrants, clients or lobbyists. | `part` |
| `report_year` | bigint | Null in 11%. | Year of its filings; null for the directories. | `part` |
| `is_complete` | boolean | Always. | Whether it was read to its end and no record LDA.gov counts was missing then. If not, sums and is_latest can change. | `kind`, `count`, `records` |
| `posted_through_date` | date | Null in 94.3%. | Last day of posting asked for; null for the directories. | `posted_to` |
| `records_stated` | bigint | Null in 90.6%. | How many records LDA.gov said it has; null until complete. | `count` |
| `records_missing` | bigint | Null in 90.6%. | How many of those it did not show; null until complete. | `count`, `records` |
| `records_here` | bigint | Always. | Records still listed that these tables hold of it, complete or not. | computed |
| `listings` | bigint | Always. | Listings read, by days of posting. | `listing` |
| `requests` | bigint | Always. | Requests sent for them. | `requests` |
| `restarts` | bigint | Always. | Times a listing changed while read and was begun again. | `restarts` |
| `dd_effective_date` | date | Always. | Last UTC day of its answers; the crawl's, if none of it has landed. | `dd_effective_date` |
| `dd_as_at_date` | timestamptz | Always. | When LDA.gov last answered for it; the crawl's, if none of it has landed. | `dd_as_at_date` |
| `dd_sourced_at` | timestamptz | Always. | Start of the scrape that landed it. | `dd_sourced_at` |

## `duckdata.data.senate.lobbying_disclosures.documents`

| Field | Type | Presence | Semantics | Raw |
|---|---|---|---|---|
| `document_id` | varchar | Always. | The filing_uuid of its filing or contribution report. | `document_id` |
| `url` | varchar | Always. | Where it was; equals document_url there. | `url` |
| `media_type` | varchar | Always. | text/html or application/pdf. | `media_type` |
| `bytes` | bigint | Always. | Size of the file. | `bytes` |
| `sha256` | varchar | Always. | Of the file as served. | `sha256` |
| `page_count` | integer | Can be null. | Pages of a PDF; null for a web page. | computed |
| `text_page_count` | integer | Can be null. | Pages that hold text; fewer than page_count means scans. | computed |
| `text_status` | varchar | Always. | Whether the text could be read, and if not, why. | computed |
| `dd_effective_date` | date | Always. | UTC day of dd_as_at_date. | `dd_effective_date` |
| `dd_as_at_date` | timestamptz | Always. | When LDA.gov served it. | `dd_as_at_date` |
| `dd_sourced_at` | timestamptz | Always. | Start of the scrape that landed it. | `dd_sourced_at` |

## `duckdata.data.senate.lobbying_disclosures.pages`

| Field | Type | Presence | Semantics | Raw |
|---|---|---|---|---|
| `document_id` | varchar | Always. | The filing_uuid of its filing or contribution report. | `document_id` |
| `page_no` | integer | Always. | Page of the document, from 1. | computed |
| `page_text` | varchar | Always. | Its text, `''` where the page holds none. | computed |
| `dd_effective_date` | date | Always. | UTC day of dd_as_at_date. | `dd_effective_date` |
| `dd_as_at_date` | timestamptz | Always. | When LDA.gov served the document. | `dd_as_at_date` |
| `dd_sourced_at` | timestamptz | Always. | Start of the scrape that landed it. | `dd_sourced_at` |
