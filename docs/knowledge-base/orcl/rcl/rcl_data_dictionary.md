# Register of Consultant Lobbyists: raw tables data dictionary (`duckdata.raw.orcl.rcl.*`)

Types from [V28](../../../../incubator/V28__raw_orcl_rcl.sql). How each table is fetched and landed: [sourcing file](../../../sourcing/orcl/RCL_register_of_consultant_lobbyists.md#raw-tables). Counts are of the crawl of 2026-12-21. Raw keeps every crawl: read the rows of each table's last `dd_sourced_at` ([landings](../../../dev/ARCHITECTURE.md#landings)); the keys below hold within one crawl. Text is as published: dates, quarters and times are strings.

## Tables

| Table | One row per | Key | Rows |
|---|---|---|---:|
| [`duckdata.raw.orcl.rcl.annual_returns_downloads`](#duckdataraworclrclannual_returns_downloads) | Link of the register's index of bulk files | `row_no` | 56 |
| [`duckdata.raw.orcl.rcl.quarter`](#duckdataraworclrclquarter) | Row of a quarterly file: a firm and a client | `filename`, `row_no` | 9,976 |
| [`duckdata.raw.orcl.rcl.yearly_report`](#duckdataraworclrclyearly_report) | Registrant of a year's file | `filename`, `row_no` | 707 |
| [`duckdata.raw.orcl.rcl.currentregister`](#duckdataraworclrclcurrentregister) | Registrant now, in the file made on request | `row_no` | 256 |
| [`duckdata.raw.orcl.rcl.search`](#duckdataraworclrclsearch) | Page of a search listing | `listing`, `page_no` | 135 |
| [`duckdata.raw.orcl.rcl.search_lobbyists`](#duckdataraworclrclsearch_lobbyists) | Registrant the search lists | `id` | 316 |
| [`duckdata.raw.orcl.rcl.search_clients`](#duckdataraworclrclsearch_clients) | Client record the search lists | `id` | 6,237 |
| [`duckdata.raw.orcl.rcl.public_profile`](#duckdataraworclrclpublic_profile) | Lobbyist profile | `id` | 316 |
| [`duckdata.raw.orcl.rcl.public_profile_officers`](#duckdataraworclrclpublic_profile_officers) | Line of a profile's officer list | `id`, `page_no`, `row_no` | 7,344 |
| [`duckdata.raw.orcl.rcl.public_profile_returns`](#duckdataraworclrclpublic_profile_returns) | Client list of a profile: one quarter's return | `id`, `list_no` | 6,599 |
| [`duckdata.raw.orcl.rcl.public_profile_clients`](#duckdataraworclrclpublic_profile_clients) | Client of a client list | `id`, `list_no`, `page_no`, `row_no` | 31,314 |
| [`duckdata.raw.orcl.rcl.client_profile`](#duckdataraworclrclclient_profile) | Client page that opens | `id` | 6,162 |
| [`duckdata.raw.orcl.rcl.client_profile_quarters`](#duckdataraworclrclclient_profile_quarters) | Quarter a client page lists | `id`, `list_no` | 29,050 |
| [`duckdata.raw.orcl.rcl.client_profile_lobbyists`](#duckdataraworclrclclient_profile_lobbyists) | Lobbyist named in a quarter of a client page | `id`, `list_no`, `row_no` | 29,904 |
| [`duckdata.raw.orcl.rcl.client_profile_withheld`](#duckdataraworclrclclient_profile_withheld) | Client id whose page asks for a login | `id` | 75 |
| [`duckdata.raw.orcl.rcl.accounts_search`](#duckdataraworclrclaccounts_search) | Answer of GOV.UK's search for the statements | one row | 1 |
| [`duckdata.raw.orcl.rcl.accounts_content`](#duckdataraworclrclaccounts_content) | Statement of accounts: GOV.UK's page as data | `base_path` | 11 |
| [`duckdata.raw.orcl.rcl.accounts_media`](#duckdataraworclrclaccounts_media) | PDF attached to a statement | `id` | 12 |

## Lineage columns (last three of every table; model: [ARCHITECTURE.md](../../../dev/ARCHITECTURE.md#lineage))

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `dd_effective_date` | date | Always. | Rows of a quarter: the first day after it. `yearly_report`: first day of the month of its newest record. `accounts_content`: the day of `first_published_at`; `accounts_media`: that of its statement. Every other table: the UTC date of `dd_as_at_date`. |
| `dd_as_at_date` | timestamptz | Always. | Pages and `currentregister`: when the page was served. `quarter`, `yearly_report`, `client_profile_withheld`, `accounts_search`: when it was downloaded. `accounts_content`: `updated_at`. `accounts_media`: the PDF's `Last-Modified`. |
| `dd_sourced_at` | timestamptz | Always. | Start of the crawl, one value for all its rows. A table's greatest marks its current ones. |

## `duckdata.raw.orcl.rcl.annual_returns_downloads`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `row_no` | integer | Always. | Place of the link on the page, from 1. |
| `register` | varchar | Always. | Heading the link stands under: `The 2015 Register` to `The 2026 Register`. |
| `download` | varchar | Always. | Text of the link: `Quarter One (January-March 2023)`, `Whole year download`. |
| `href` | varchar | Always. | Address of the file. 16 CSVs from 2023 on open; the 40 workbooks of 2015 to 2022 answer 403. |

## `duckdata.raw.orcl.rcl.quarter`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `filename` | varchar | Always. | `Quarter One 2023` to `Quarter One 2026`, 13 files. The period is only in this name. |
| `row_no` | integer | Always. | Place in the file, from 1. Whole rows repeat (18 extra), so no other column is a key. |
| `consultancy_name` | varchar | Always. | The firm under its name when the file was made; no id. 278 names, one of them `Test CMS`. |
| `client_name` | varchar | Always. | The client as the file spells it; no id. A nil return leaves no row. |

## `duckdata.raw.orcl.rcl.yearly_report`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `filename` | varchar | Always. | `2023 yearly report`, `2024 yearly report`, `2025 yearly report`. |
| `row_no` | integer | Always. | Place in the file, from 1; newest record first. |
| `name` | varchar | Always. | Name when the file was made. |
| `type` | varchar | Always. | `Company`, `Partnership`, `Individual` or `Other`. |
| `created_date` | varchar | Always. | `YYYY-MM-DD HH:MM:SS` as text, zone not stated: when the record was made, not the registration date. |

## `duckdata.raw.orcl.rcl.currentregister`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `filename` | varchar | Always. | `ORCL-CurrentRegister2026`: the year is that of the request. |
| `row_no` | integer | Always. | Place in the file, from 1; newest record first. |
| `name` | varchar | Always. | Name now; equals one current profile's name on all 256. |
| `type` | varchar | Always. | As in `yearly_report`. |
| `created_date` | varchar | Always. | As in `yearly_report`. |

## `duckdata.raw.orcl.rcl.search`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `listing` | varchar | Always. | `lobbyists` (7 pages) or `clients` (128). |
| `page_no` | integer | Always. | Page, from 1. |
| `displaying` | varchar | Always. | The page's counter, `Displaying 301-317 of 317.` It counts rows the page does not draw: 317 against 316 lobbyists, 6,400 against 6,237 clients. |

## `duckdata.raw.orcl.rcl.search_lobbyists`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `page_no` | integer | Always. | Page of the listing. |
| `row_no` | integer | Always. | Row of the page, from 1. |
| `name` | varchar | Always. | Name now. |
| `deactivated` | boolean | Always. | True on the 60 whose profile gives a ceasing day. |
| `id` | varchar | Always. | 18-character id in the profile's url (`001...`), case-sensitive; `registrant_id` in the clean tables. |

## `duckdata.raw.orcl.rcl.search_clients`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `page_no` | integer | Always. | Page of the listing. |
| `row_no` | integer | Always. | Row of the page, from 1. |
| `name` | varchar | Always. | The record's name. Can hold U+00A0 or U+2060. |
| `funded_by` | varchar | Null on 6,042: no `Funded by` block. | Funders, line breaks folded to spaces; `''` where the block is empty (2). |
| `id` | varchar | Always. | 18-character id in the client page's url (`a08...`), case-sensitive. In `client_profile`, or in `client_profile_withheld`. |

## `duckdata.raw.orcl.rcl.public_profile`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `id` | varchar | Always. | 18-character id in the profile's url (`001...`), case-sensitive; `registrant_id` in the clean tables. |
| `name` | varchar | Always. | Name now; former names are overwritten. |
| `ceased` | varchar | Null on 256: current. | Day as text (`13 February 2025`): "Ceased the business of consultant lobbying on". |
| `alternative_trading_names` | varchar | Null on 217: none on the page. | Free text. |
| `registered_since` | varchar | Always. | Day as text (`21 October 2016`). Can be backdated. |
| `address_street` | varchar | Always. | First element of the address, 1 to 5 lines. |
| `address_lines` | varchar[] | Always. | The lines after it: town, county on some, country, postcode. 3 or 4 elements; `''` for a blank line. |
| `company_number` | varchar | Null on 12: none on the page. | As typed; 22 have lost leading zeros, 2 are no company numbers. |
| `website` | varchar | Null on 143: none on the page. | As typed; `http://none` on one. |
| `code_of_conduct` | varchar | Always. | `Yes` 108 or `No` 208: whether there is an undertaking to comply with a relevant code. |
| `code_of_conduct_details` | varchar | Null on 236: none given. | Where the code can be inspected: a link or a name. |
| `code_of_conduct_adheres` | varchar | Null on 284: no such sentence. | `This organisation adheres to the ...` one of two codes. |
| `officers_heading` | varchar | Null on 4: an individual. | `Directors` 285, `Partners` 25, `Executives` 2: the only sign of the registrant's type on the page. |
| `officers_displaying` | varchar | Null on 4: an individual. | Counter of the officer list. |
| `notes` | varchar | Null on 2: no such field. | The Registrar's remarks; `.` means none. |

## `duckdata.raw.orcl.rcl.public_profile_officers`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `id` | varchar | Always. | 18-character id in the profile's url (`001...`), case-sensitive; `registrant_id` in the clean tables. |
| `page_no` | integer | Always. | Page of the list, 50 lines each. |
| `row_no` | integer | Always. | Line of the page, from 1. |
| `person` | varchar | Always. | Name as typed. |
| `role` | varchar | Null on 5: left blank. | Role as typed. |

## `duckdata.raw.orcl.rcl.public_profile_returns`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `id` | varchar | Always. | 18-character id in the profile's url (`001...`), case-sensitive; `registrant_id` in the clean tables. |
| `list_no` | integer | Always. | 0 for the current list, n for the n-th earlier one. Seven profiles list a quarter twice, so this, not `quarter`, is the key. |
| `quarter` | varchar | Always. | `July to September 2026`, as text. No profile has `April to June 2023`. |
| `statement` | varchar | Null on 4,616: not a nil return. | The nil return's sentence: "made no communications which meet the definition of consultant lobbying". |
| `displaying` | varchar | Null on 1,983: a nil return. | Counter of the list (4,604), or `No records to display` (12). |

## `duckdata.raw.orcl.rcl.public_profile_clients`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `id` | varchar | Always. | 18-character id in the profile's url (`001...`), case-sensitive; `registrant_id` in the clean tables. |
| `list_no` | integer | Always. | Joins `public_profile_returns`. |
| `page_no` | integer | Always. | Page of the list, 20 clients each. |
| `row_no` | integer | Always. | Row of the page, from 1. |
| `client` | varchar | Always. | The client's name as the return shows it now; no id. 6,966 spellings. |
| `funded_by` | varchar | Null on 30,515: no `Funded by` block. | Funders as typed; `''` where the block is empty (3). |

## `duckdata.raw.orcl.rcl.client_profile`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `id` | varchar | Always. | 18-character id in the client page's url (`a08...`), case-sensitive. |
| `name` | varchar | Always. | The record's name now. |
| `funded_by` | varchar | Null on 5,973: no `Funded by` block. | Funders today, line breaks kept; `''` where the block is empty (2). |
| `notes` | varchar | Null on 6,160: no remark. | The Registrar's remark on the record. |

## `duckdata.raw.orcl.rcl.client_profile_quarters`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `id` | varchar | Always. | 18-character id in the client page's url (`a08...`), case-sensitive. |
| `list_no` | integer | Always. | 0 for the latest quarter, n for the n-th earlier one. |
| `quarter` | varchar | Always. | As in `public_profile_returns`. |
| `displaying` | varchar | Always. | Counter of the quarter's lobbyists. |

## `duckdata.raw.orcl.rcl.client_profile_lobbyists`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `id` | varchar | Always. | 18-character id in the client page's url (`a08...`), case-sensitive. |
| `list_no` | integer | Always. | Joins `client_profile_quarters`. |
| `row_no` | integer | Always. | Row of the list, from 1. |
| `lobbyist` | varchar | Always. | The firm's name now; no id. Always one profile's `name`. |

## `duckdata.raw.orcl.rcl.client_profile_withheld`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `id` | varchar | Always. | 18-character id in the client page's url (`a08...`), case-sensitive. In `search_clients`, not in `client_profile`. |
| `location` | varchar | Always. | The login address the page redirects to. |

## `duckdata.raw.orcl.rcl.accounts_search`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `results` | struct[] of `link`, `title`, `index`, `es_score`, `_id`, `elasticsearch_type`, `document_type` | Always. | List of the 11 statements found: `link` and `title` say which. |
| `total` | bigint | Always. | Statements found: 11. |
| `start` | bigint | Always. | Offset of the answer: 0. |
| `aggregates` | json | Always. | Sent empty. |
| `suggested_queries` | json | Always. | Sent empty. |
| `suggested_autocomplete` | json | Always. | Sent empty. |
| `es_cluster` | varchar | Always. | GOV.UK's search cluster: `A`. |

## `duckdata.raw.orcl.rcl.accounts_content`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `analytics_identifier` | varchar | Null on 11: always null so far. | GOV.UK's analytics code. |
| `base_path` | varchar | Always. | Path of the page on www.gov.uk. |
| `content_id` | varchar | Always. | GOV.UK's id of the page. |
| `description` | varchar | Always. | One-sentence summary. |
| `details` | json | Always. | The page itself: `attachments` (url, title, pages, paper number, ISBN), `body` (HTML), `documents`, `change_history`. |
| `document_type` | varchar | Always. | `corporate_report`. |
| `first_published_at` | varchar | Always. | When GOV.UK first published it, as text with its offset. |
| `links` | json | Always. | Linked pages: organisations, topics, translations. |
| `locale` | varchar | Always. | `en`. |
| `phase` | varchar | Always. | `live`. |
| `public_updated_at` | varchar | Always. | Last change GOV.UK calls public, as text. |
| `publishing_app` | varchar | Always. | `whitehall`. |
| `publishing_request_id` | varchar | Always. | Id of the publishing request. |
| `publishing_scheduled_at` | varchar | Null on 11: always null so far. | Scheduled publication time. |
| `rendering_app` | varchar | Always. | `frontend`. |
| `scheduled_publishing_delay_seconds` | bigint | Null on 11: always null so far. | Delay of a scheduled publication. |
| `schema_name` | varchar | Always. | `publication`. |
| `title` | varchar | Always. | Title, which names the financial year. |
| `updated_at` | varchar | Always. | Last change of the content item, linked pages included, as text. |
| `withdrawn_notice` | json | Always. | `{}`: none withdrawn. |

## `duckdata.raw.orcl.rcl.accounts_media`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `id` | varchar | Always. | GOV.UK's asset id, part of the PDF's url. |
| `content` | blob | Always. | The PDF, byte for byte. 12 files, 11 statements: 2015-16 has a web and a print version. |
