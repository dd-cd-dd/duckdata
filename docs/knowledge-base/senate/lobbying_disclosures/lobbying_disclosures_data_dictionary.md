# Senate lobbying disclosures: raw tables data dictionary (`duckdata.raw.senate.lobbying_disclosures.*`)

Types from [V66](../../../../incubator/V66__raw_senate_lobbying_disclosures.sql). How the tables are fetched and landed: [sourcing file](../../../sourcing/senate/LDA_lobbying_disclosure.md#raw-tables). Raw keeps every version: the [current one](../../../sourcing/senate/LDA_lobbying_disclosure.md#landing) of a record is the last landed of its key. Columns are the API's keys, values as sent.

Presence is of what was read by 2027-01-01: filings for 1999 (31,498) and 2016 (72,193), contribution reports for 2016 (33,129), all 17,622 registrants, and 138,005 clients, 24,535 of them [new ones](identifiers_and_matching.md#two-numbers-for-a-client). "1999: none" is null on all filings for that year. Lines are of the [printed forms](law_and_forms.md).

## Tables

| Table | One row per | Key of a record |
|---|---|---|
| [`filings`](#duckdatarawsenatelobbying_disclosuresfilings) | Version of an LD-1 or LD-2 filing | `filing_uuid` |
| [`contributions`](#duckdatarawsenatelobbying_disclosurescontributions) | Version of an LD-203 report | `filing_uuid` |
| [`registrants`](#duckdatarawsenatelobbying_disclosuresregistrants) | Version of a registrant | `id` |
| [`clients`](#duckdatarawsenatelobbying_disclosuresclients) | Version of a registrant's client | `id` |
| [`lobbyists`](#duckdatarawsenatelobbying_disclosureslobbyists) | Version of a registrant's lobbyist | `id` |
| [`constants`](#duckdatarawsenatelobbying_disclosuresconstants) | Code of a list | `list`, `row_no` |
| [`listings`](#duckdatarawsenatelobbying_disclosureslistings) | Request read to its end, or part | `listing` |
| [`unlisted`](#duckdatarawsenatelobbying_disclosuresunlisted) | Record the API stopped listing | `endpoint`, `id` |
| [`documents`](#duckdatarawsenatelobbying_disclosuresdocuments) | Part of a filing's document | `document_id`, `part_no` |

## Lineage columns (last three of every table; model: [ARCHITECTURE.md](../../../dev/ARCHITECTURE.md#lineage))

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `dd_effective_date` | date | Always. | Filings, contributions: the Eastern day of `dt_posted`. Registrants: that of `dt_updated`. The others: the UTC date of `dd_as_at_date`. |
| `dd_as_at_date` | timestamptz | Always. | The `Date` of the response the record came in. |
| `dd_sourced_at` | timestamptz | Always. | Start of the run that landed the row. The greatest of a key marks its current version. |

## `duckdata.raw.senate.lobbying_disclosures.filings`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `url` | varchar | Always. | The record's address in the API. |
| `filing_uuid` | varchar | Always. | The filing's identifier. |
| `filing_type` | varchar | Always. | Registration, or period and kind of report: [50 codes](codes.md#filing-types). |
| `filing_type_display` | varchar | Always. | Its name: `1st Quarter - Report (No Activity)`. |
| `filing_year` | integer | Always. | The year the filing is for, 1999 on. Line 8. |
| `filing_period` | varchar | Always. | `first_quarter` to `fourth_quarter`; `mid_year`, `year_end` before 2008. On registrations, that of the client's effective date. |
| `filing_period_display` | varchar | Always. | `1st Quarter (Jan 1 - Mar 31)`. |
| `filing_document_url` | varchar | Always. | The filing as printed, on the web. |
| `filing_document_content_type` | varchar | Always. | `application/pdf` on all of 1999, `text/html` on all of 2016. |
| `income` | varchar | 1999: 43%. 2016: 59%. | A firm's income from the client, dollars. Line 12. [Amounts](amounts.md). |
| `expenses` | varchar | 1999: 8%. 2016: 12%. | An organisation's lobbying expenses, dollars. Line 13. Never with `income`. |
| `expenses_method` | varchar | 1999: none. 2016: 10,573, all with `expenses` among them. | `a`, `b` or `c`: [how they are counted](codes.md#expense-methods). Line 14. |
| `expenses_method_display` | varchar | With `expenses_method`. | Its name. |
| `posted_by_name` | varchar | 1999: none. 2016: always. | Who signed. A person, seldom the registrant. |
| `dt_posted` | varchar | Always. | When it was posted, with offset. Midnight where only the day is known. |
| `termination_date` | varchar | 1999: none. 2016: 3,368, all terminations among them. | Last day of lobbying for the client. Line 10. |
| `registrant_country` | varchar | Always. | Country of the registrant's address as filed, by name. Line 2. |
| `registrant_ppb_country` | varchar | 1999: always. 2016: 4,292. | Country of its principal place of business, by name. Line 3. |
| `registrant_address_1` | varchar | 1999: none. 2016: always. | Street, as filed. |
| `registrant_address_2` | varchar | 1999: none. 2016: 51%. | Street, as filed. |
| `registrant_different_address` | boolean | 1999: none. 2016: 95%. | The box "different from before", true on 4,049. |
| `registrant_city` | varchar | 1999: none. 2016: always. | City, as filed. |
| `registrant_state` | varchar | 1999: none. 2016: 99.9%. | State, as filed. |
| `registrant_zip` | varchar | 1999: none. 2016: 99.9%. | ZIP code, as filed. |
| `registrant` | json | Always. | The registrant, [as it stands today](identifiers_and_matching.md#the-registrant-and-client-are-todays): an object with the keys of [`registrants`](#duckdatarawsenatelobbying_disclosuresregistrants). |
| `client` | json | Always. | The client, as it stands today: an object with the keys of [`clients`](#duckdatarawsenatelobbying_disclosuresclients) but `registrant`. |
| `lobbying_activities` | json | Always. Empty on 5,437 of 1999 and, of 2016, on the 10,343 reports of no activity. | A list of [issues](#lobbying_activities). |
| `conviction_disclosures` | json | Always. Empty on all of 1999 and 2016. | A list of [convictions](#conviction_disclosures), since 2019. |
| `foreign_entities` | json | Always. Filled on 188 of 1999, 330 of 2016. | A list of [foreign entities](#foreign_entities). |
| `affiliated_organizations` | json | Always. Filled on 155 of 1999, 414 of 2016. | A list of [affiliates](#affiliated_organizations). |

### `lobbying_activities[]`

| Key | Presence | Semantics |
|---|---|---|
| `general_issue_code` | Always. | [Issue area](codes.md#issue-areas). Line 15, LD-1 line 11. Once at most on a filing. |
| `general_issue_code_display` | Always. | Its name. |
| `description` | 1999: 4 of 51,930. 2016: always. | Specific issues. Line 16, LD-1 line 12. |
| `foreign_entity_issues` | 1999: none. 2016: on reports, `''` on 97% of their issues. | Interest of a foreign entity in the issue. Line 19. |
| `lobbyists` | Always, may be empty. | Lobbyists on this issue, [below](#lobbying_activitieslobbyists). Line 18, LD-1 line 10. |
| `government_entities` | Always, may be empty. None on registrations. | `id` and `name` of [houses and agencies](codes.md#houses-and-agencies) contacted. Line 17. Posted before 2021-02-14: [of the whole filing](reading_the_fields.md#agencies-are-of-the-filing). |

### `lobbying_activities[].lobbyists[]`

| Key | Presence | Semantics |
|---|---|---|
| `lobbyist` | Always. | An object with the keys of [`lobbyists`](#duckdatarawsenatelobbying_disclosureslobbyists) but `registrant`. |
| `covered_position` | 1999: always, `N/A` on 96%. 2016: 20%. | Past post in government, [as typed](reading_the_fields.md#covered-positions). |
| `new` | 1999: on registrations. 2016: always. | Whether the lobbyist is new for the client; true on registrations. |

### `conviction_disclosures[]`

| Key | Presence | Semantics |
|---|---|---|
| `lobbyist` | Not seen yet: no filing read has one. | The lobbyist, as above. |
| `date` | Not seen yet. | Day of the conviction. |
| `description` | Not seen yet. | The offence and what was done, as typed. |

### `foreign_entities[]`

318 items for 1999, 497 for 2016. LD-1 line 14, LD-2 line 27.

| Key | Presence | Semantics |
|---|---|---|
| `name` | Always. | Name, as typed. |
| `contribution` | All but 3. | Dollars given towards the lobbying, if over the limit. `0.00` where none is stated. |
| `ownership_percentage` | 1999: none. 2016: always. | Share of the client it owns, 0 to 100. |
| `address`, `city` | 1999: none. 2016: always. | Address. |
| `state`, `state_display` | 1999: none. 2016: 71. | State, as code and name. |
| `country`, `country_display` | Always; the code is `''` if undetermined. | [Country](codes.md#countries-and-states), as code and name. |
| `ppb_city` | 1999: none. 2016: 223. | City of the principal place of business. |
| `ppb_state`, `ppb_state_display` | 1999: none. 2016: 39. | Its state. |
| `ppb_country`, `ppb_country_display` | Always; the code is `''` if undetermined. | Its country. |

### `affiliated_organizations[]`

340 items for 1999, 826 for 2016. LD-1 line 13, LD-2 line 25.

| Key | Presence | Semantics |
|---|---|---|
| `name` | Always. | Name, as typed. |
| `url` | 1999: none. 2016: 129. | Web page that lists the affiliates. |
| `address_1`, `city` | 1999: none. 2016: always. | Address. |
| `address_2`, `address_4` | Not filled. | Address. |
| `address_3` | 1999: none. 2016: 28. | Address. |
| `state`, `state_display` | 1999: none. 2016: 798. | State, as code and name. |
| `zip` | 1999: none. 2016: 790. | ZIP code. |
| `country`, `country_display` | Always; the code is `''` on 5. | Country, as code and name. |
| `ppb_city` | 1999: none. 2016: 104. | City of the principal place of business. |
| `ppb_state`, `ppb_state_display` | 1999: none. 2016: 798. | Its state. |
| `ppb_country`, `ppb_country_display` | Always; the code is `''` on 4. | Its country. |

## `duckdata.raw.senate.lobbying_disclosures.contributions`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `url` | varchar | Always. | The record's address in the API. |
| `filing_uuid` | varchar | Always. | The report's identifier. |
| `filing_type` | varchar | Always. | `MM`, `YY`, amended `MA`, `YA`: [halves of the year](codes.md#filing-types). |
| `filing_type_display` | varchar | Always. | Its name. |
| `filing_year` | integer | Always. | The year the report is for, 2008 on. |
| `filing_period` | varchar | Always. | `mid_year` or `year_end`. |
| `filing_period_display` | varchar | Always. | Its name. |
| `filing_document_url` | varchar | Always. | The report as printed, on the web. |
| `filing_document_content_type` | varchar | Always. | `text/html`. |
| `filer_type` | varchar | Always. | `lobbyist` or `organization`. |
| `filer_type_display` | varchar | Always. | `Lobbyist` or `Registrant`. |
| `dt_posted` | varchar | Always. | When it was posted, with offset. |
| `contact_name` | varchar | 9,677, organisations only. | Who to ask. |
| `comments` | varchar | 2,801. | Free text, often on who reports a PAC's gifts. |
| `address_1` | varchar | Always. | The filer's street. |
| `address_2` | varchar | 46%. | The filer's street. |
| `city` | varchar | Always. | The filer's city. |
| `state` | varchar | All but 76. | The filer's state. |
| `state_display` | varchar | With `state`. | Its name. |
| `zip` | varchar | All but 2. | The filer's ZIP code. |
| `country` | varchar | Always, `''` on 92. | The filer's country. |
| `country_display` | varchar | Null on those 92. | Its name. |
| `registrant` | json | Always. | The registrant that files or employs the lobbyist, as it stands today: the keys of [`registrants`](#duckdatarawsenatelobbying_disclosuresregistrants). |
| `lobbyist` | json | 23,450: where `filer_type` is `lobbyist`. | The lobbyist: the keys of [`lobbyists`](#duckdatarawsenatelobbying_disclosureslobbyists) but `registrant`. |
| `no_contributions` | boolean | Always. | True on 21,704, exactly those with an empty `contribution_items`. |
| `pacs` | json | Always, `[]` on 28,368. | A list of texts: committees the filer established or controls. |
| `contribution_items` | json | Always, `[]` on 21,704. | A list of [contributions](#contribution_items). |

### `contribution_items[]`

182,253 items for 2016. All keys are always there.

| Key | Semantics |
|---|---|
| `contribution_type` | `feca`, `he`, `me`, `ple` or `pic`: [types](codes.md#contribution-types). |
| `contribution_type_display` | Its name. |
| `contributor_name` | The filer, or a PAC the filer controls. |
| `payee_name` | Who got the money. |
| `honoree_name` | The official or candidate meant, as typed. `N/A`, `none`. |
| `amount` | Dollars, as typed. Negative on 853. |
| `date` | Day of the gift. |

## `duckdata.raw.senate.lobbying_disclosures.registrants`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `id` | bigint | Always. | The Senate's number: the first half of the "Senate ID". |
| `url` | varchar | Always. | The record's address in the API. |
| `house_registrant_id` | bigint | 10,676 of 17,622. | The House Clerk's number. |
| `name` | varchar | Always. | Name today, mostly in capitals, with former names in brackets. |
| `description` | varchar | 7,968. | Its business. LD-1 line 6. |
| `address_1` | varchar | Always. | Street. |
| `address_2` | varchar | 5,691, `''` on 469 of them. | Street. |
| `address_3` | varchar | 754, `''` on 636 of them. | Street. |
| `address_4` | varchar | 91. | Street. |
| `city` | varchar | 17,094. | City. |
| `state` | varchar | 17,491. | State, [two letters](codes.md#countries-and-states). |
| `state_display` | varchar | With `state`. | Its name. |
| `zip` | varchar | 17,226. | ZIP code, as typed. |
| `country` | varchar | Always, `''` on 1. | Country, two letters. |
| `country_display` | varchar | Always. | Its name. |
| `ppb_country` | varchar | Always, `''` on 4. | Country of the principal place of business. |
| `ppb_country_display` | varchar | Always. | Its name. |
| `contact_name` | varchar | Always, `''` on 4,172. | Who to ask. |
| `contact_telephone` | varchar | Always, `''` on 4,708. | Telephone. |
| `dt_updated` | varchar | Always, 2022-01-13 on. | When the entry last changed, with offset. |

## `duckdata.raw.senate.lobbying_disclosures.clients`

Presence is of 138,005 clients: the 24,535 entered since mid-February 2022 and 113,470 older ones. Clients inside old filings lack more: for 1999, `state` is on 65% of filings, `general_description` on 4%, `client_self_select` on 20%.

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `id` | bigint | Always. | LDA.gov's number of one client at one registrant. |
| `url` | varchar | Always. | The record's address in the API. |
| `client_id` | varchar | Always. | The second half of the "Senate ID", a number, or `New` on a client without one yet, 17 of the newest 24,535. [Unique only with the registrant](identifiers_and_matching.md#two-numbers-for-a-client). |
| `name` | varchar | Always. | Name today, as typed. |
| `general_description` | varchar | 85,468, `''` on 1 of them. | Its business. LD-1 line 9. |
| `client_government_entity` | boolean | 73,392 here, no new one among them. Inside filings: 28% of 1999, nearly all of 2016. | Whether it is a state or local government. |
| `client_self_select` | boolean | 64,374. | Whether the registrant lobbies for itself. Null on most firms' clients in old filings. |
| `state` | varchar | 116,025. | State, two letters. |
| `state_display` | varchar | With `state`. | Its name. |
| `country` | varchar | Always, `''` on 4,362. | Country, two letters. `''` where undetermined. |
| `country_display` | varchar | Always. | Its name. |
| `ppb_state` | varchar | 102,162. | State of the principal place of business. |
| `ppb_state_display` | varchar | With `ppb_state`. | Its name. |
| `ppb_country` | varchar | Always, `''` on 4,365. | Country of the principal place of business. |
| `ppb_country_display` | varchar | Always. | Its name. |
| `effective_date` | varchar | All but 148. Inside filings: all but 199. | When the duty to register for the client arose, as it stands today. `1899-12-30` is empty. |
| `registrant` | json | Always. | The registrant, as it stands today. |

## `duckdata.raw.senate.lobbying_disclosures.lobbyists`

Presence is of the lobbyists inside filings for 2016, a row for each time one is named: the list itself had not been read.

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `id` | bigint | Always. | LDA.gov's number of [one name at one registrant](identifiers_and_matching.md#lobbyists). |
| `prefix` | varchar | 22%. | Title: [7 codes](codes.md#prefixes-and-suffixes). |
| `prefix_display` | varchar | With `prefix`. | Its name. |
| `first_name` | varchar | All but 4 of 363,002. | First name. |
| `nickname` | varchar | 1%. | Nickname. |
| `middle_name` | varchar | 35%. | Middle name or initial. |
| `last_name` | varchar | All but the same 4. | Last name. |
| `suffix` | varchar | 3%. | 23 codes. |
| `suffix_display` | varchar | With `suffix`. | Its name. |
| `registrant` | json | Required by the table. Not inside filings. | The registrant that named the lobbyist, as it stands today. |

## `duckdata.raw.senate.lobbying_disclosures.constants`

731 rows in [eight lists](codes.md).

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `list` | varchar | Always. | The list, by the end of its address: `filing/filingtypes`. |
| `row_no` | integer | Always. | Place in the list, from 1. |
| `value` | varchar | Always. | The code. Of `filing/governmententities`, its `id`. |
| `name` | varchar | Always. | What it stands for. |

## `duckdata.raw.senate.lobbying_disclosures.listings`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `part` | varchar | Always. | Subset token: `filings_2016`, `clients`. |
| `kind` | varchar | Always. | `listing`, a request read to its end, or `total`, which closes a part. |
| `listing` | varchar | Always. | The request, without its page. |
| `posted_from` | date | On requests by date. | First day asked for, Eastern. |
| `posted_to` | date | On requests by date. | Last day asked for. |
| `count` | bigint | Always. | Records the API stated. 0 for an `id` it does not have. |
| `records` | bigint | Always. | `listing`: distinct records read, fewer than `count` where `--if-changed` read a list of ids from the first one lacking. `total`: what the lake then holds of the part. |
| `requests` | integer | Always. | Responses used. |
| `restarts` | integer | Always. | How often it was read again from the start. |

## `duckdata.raw.senate.lobbying_disclosures.unlisted`

Empty until a second whole reading. A record is gone if its row here is later than its last landing.

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `endpoint` | varchar | Required. | Table of the record: `filings`, `clients`. |
| `id` | varchar | Required. | Its `filing_uuid` or `id`. |
| `part` | varchar | Required. | The part whose reading did not show it. |

## `duckdata.raw.senate.lobbying_disclosures.documents`

Empty: [not collected](../../../sourcing/senate/LDA_lobbying_disclosure.md#not-collected).

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Required. | The document. |
| `url` | varchar | Required. | Its address, a `filing_document_url`. |
| `media_type` | varchar | Required. | `application/pdf` or `text/html`. |
| `bytes` | bigint | Required. | Size of the whole document. |
| `sha256` | varchar | Required. | Hash of the whole document. |
| `part_no` | integer | Required. | Place of this part, from 1. |
| `parts` | integer | Required. | Number of parts. |
| `content` | blob | Required. | The bytes of this part, as served. |
