# House lobbying disclosures: raw tables data dictionary (`duckdata.raw.house.lobbying_disclosures.*`)

Types from [V62](../../../../incubator/V62__raw_house_lobbying_disclosures.sql). How the tables are fetched and landed: [sourcing file](../../../sourcing/house/LD_lobbying_disclosures.md#raw-tables). Raw keeps every landing: read the [current ones](../../../dev/ARCHITECTURE.md#landings). Every form column is text as sent, named as its XML element in snake case. **Null** is an element the file does not have, **blank** (`''`) one that is empty or white space. Shares are of the crawl of 2026-12-31; line numbers are of the [printed forms](law_and_forms.md).

## Tables

| Table | One row per | Key within the current landings | Rows |
|---|---|---|---:|
| [`duckdata.raw.house.lobbying_disclosures.listings`](#duckdatarawhouselobbying_disclosureslistings) | ZIP that a list names | `filename`, `row_no` | 150 |
| [`duckdata.raw.house.lobbying_disclosures.archives`](#duckdatarawhouselobbying_disclosuresarchives) | ZIP | `filename` | 150 |
| [`duckdata.raw.house.lobbying_disclosures.registrations`](#duckdatarawhouselobbying_disclosuresregistrations) | LD-1 filing | `filename`, `member_name` | 67,481 |
| [`duckdata.raw.house.lobbying_disclosures.reports`](#duckdatarawhouselobbying_disclosuresreports) | LD-2 filing | `filename`, `member_name` | 1,130,873 |
| [`duckdata.raw.house.lobbying_disclosures.contribution_reports`](#duckdatarawhouselobbying_disclosurescontribution_reports) | LD-203 filing | `filename`, `member_name` | 664,654 |
| [`duckdata.raw.house.lobbying_disclosures.unreadable`](#duckdatarawhouselobbying_disclosuresunreadable) | File that is not valid XML | `filename`, `member_name` | 20 |

## Lineage columns (last three of every table; model: [ARCHITECTURE.md](../../../dev/ARCHITECTURE.md#lineage))

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `dd_effective_date` | date | Always. | Filings: the day in `signed_date`, or the New York day of the filing's own file where none is stated or the signed day is later. `unreadable`: the day of the file. `archives`: the UTC date of `dd_as_at_date`. `listings`: the UTC date of the list's `Last-Modified`. |
| `dd_as_at_date` | timestamptz | Always. | Filings and `unreadable`: the time of the filing's file inside the ZIP, read as New York time, even seconds only. `archives`: the time of the ZIP's newest file; of an empty ZIP, its `Last-Modified`. `listings`: the list's `Last-Modified`. |
| `dd_sourced_at` | timestamptz | Always. | Start of the run that landed the row. A ZIP's greatest marks its current landing. |

## `duckdata.raw.house.lobbying_disclosures.listings`

The two lists as sent, in their order.

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `filename` | varchar | Always. | The list: `LD/LdSearchPastFilings.json` or `LC/LcSearchPastFilings.json`. |
| `row_no` | integer | Always. | Place in the list, from 1. |
| `name` | varchar | Always. | What the list calls the ZIP, ending in a time: `2026 3rdQuarter XML (12/24/2026 11:33:03 AM)`. The time is New York's and that of the ZIP's newest file when the list was made; the list can lag by days. |
| `file` | varchar | Always. | File name of the ZIP. Its `filename` elsewhere is `LD/` or `LC/`, as the list, and then this. |

## `duckdata.raw.house.lobbying_disclosures.archives`

The three empty ZIPs are here and nowhere else. `files` equals the rows of the ZIP in the three form tables and `unreadable`.

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `filename` | varchar | Always. | The ZIP, by its path under `https://disclosurespreview.house.gov/data/`: `LD/2026_3rdQuarter_XML.zip`. It states the year and period. |
| `url` | varchar | Always. | Where it was downloaded. |
| `name` | varchar | Always. | What the list called it at that landing. |
| `last_modified` | timestamptz | Always. | The ZIP's `Last-Modified`: when the House last built it, which happens without new filings too. |
| `bytes` | bigint | Always. | Size of the ZIP. 22 is an empty one. |
| `sha256` | varchar | Always. | Of the ZIP as sent. A rebuild changes it even where no filing changed. |
| `contents_sha256` | varchar | Always. | Over its files' names, CRCs, sizes and times: differs only if a filing changed. |
| `files` | bigint | Always. | Files in the ZIP, one per filing. |
| `unreadable_files` | bigint | Always. | How many of them are in `unreadable`. |

## `duckdata.raw.house.lobbying_disclosures.registrations`

What each line asks: [LD-1](law_and_forms.md#ld-1-registration).

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `filename` | varchar | Always. | The ZIP, by its path under `https://disclosurespreview.house.gov/data/`: `LD/2026_3rdQuarter_XML.zip`. It states the year and period. |
| `member_name` | varchar | Always. | The filing's file in the ZIP, `<House document ID>.xml`. The House's number of the filing, [unique within a ZIP](identifiers_and_matching.md#member_name). |
| `pages` | varchar | Blank in <0.1%. | Pages of the printed form. |
| `organization_name` | varchar | Blank in 1.3%. | Registrant, if an organisation or firm (LD-1 line 3, LD-2 line 1). Blank for a self-employed person, whose name is in the next three. |
| `prefix` | varchar | Blank in 98.6%. | Self-employed registrant: `Mr.`, `Ms.`, `Mrs.`. |
| `first_name` | varchar | Blank in 98.7%. | Self-employed registrant: first name. |
| `last_name` | varchar | Blank in 98.7%. | Self-employed registrant: last name. |
| `address1` | varchar | Always. | Registrant: street. |
| `address2` | varchar | Blank in 45%. | Registrant: second line. |
| `city` | varchar | Always. | Registrant: city. |
| `state` | varchar | Blank in 0.1%. | Registrant: two-letter state; blank abroad. |
| `zip` | varchar | Always. | Registrant: postcode. |
| `zipext` | varchar | Blank in 94.7%. | Registrant: ZIP+4 digits. |
| `country` | varchar | Always. | Registrant: three-letter country, [Olympic style](codes.md#countries): `USA`, `GER`, `SUI`. |
| `principal_city` | varchar | Blank in 93.6%. | Registrant's principal place of business, if elsewhere (LD-1 line 4, LD-2 line 3): city. |
| `principal_state` | varchar | Blank in 93.7%. | The same: state. |
| `principal_zip` | varchar | Blank in 93.6%. | The same: postcode. |
| `principal_zipext` | varchar | Blank in 99.7%. | The same: ZIP+4 digits. |
| `contact_prefix` | varchar | Null in 98.7%, blank in 0.9%. | Contact: title. [Withheld](reading_the_fields.md#contact-details-are-withheld): null where the filer gave one. |
| `contact_name` | varchar | Null in 99.6%, blank in <0.1%. | Contact: name. Withheld. |
| `contact_phone` | varchar | Null in 99.3%, blank in 0.3%. | Contact: US telephone. Withheld. |
| `contact_intl_phone` | varchar | Null in 8.8%, blank in 91.2%. | Contact: foreign telephone. Withheld. |
| `contact_email` | varchar | Null in 99.6%, blank in <0.1%. | Contact: e-mail. Withheld. |
| `signer_email` | varchar | Null in 99.5%, blank in <0.1%. | E-mail of who signed. Withheld. |
| `self_select` | varchar | Blank in <0.1%. | `Y`: the registrant is its own client, an organisation with in-house lobbyists. `N`: a firm lobbying for another; so too, by all signs, where it is blank (to early 2015). |
| `client_name` | varchar | Always. | Client as typed (LD-1 and LD-2 line 7). Where `self_select` is `Y`, the registrant's own name. |
| `senate_id` | varchar | Always. | The Senate's registrant ID, on most filings followed by `-` and its number for the client: [how to read it](identifiers_and_matching.md#senate_id). |
| `house_id` | varchar | Blank in <0.1%. | The House's registrant ID, five digits, then four for the client: [how to read it](identifiers_and_matching.md#house_id). |
| `report_year` | varchar | Always. | Year the filing is for. Always the year in `filename`. |
| `report_type` | varchar | Always. | Kind of filing: `RR`, `RA`; `Q1`, `1A`, `1T`, `1@` and so on. [All codes](codes.md#report-types). |
| `printed_name` | varchar | Always. | Who signed, as typed. |
| `signed_date` | varchar | Always. | When the filing was signed and sent, `1/20/2026 3:54:39 PM`, New York time; to early 2015 often the day alone, `01/21/2014`. Since 2022-02-18 the Senate's `dt_posted` [to the second](identifiers_and_matching.md#matching-the-senates-copy). [Forms of dates](reading_the_fields.md#dates). |
| `principal_country` | varchar | Blank in 93.6%. | The same: country. |
| `imported` | varchar | Always. | `Y` or `N`; the House does not explain it. What it means is unverified. `Y` on at most 2% for any year. |
| `reg_type` | varchar | Always. | `1` new registrant, `2` new client of an existing registrant, `3` amendment. [Codes](codes.md#registration-types). |
| `registrant_general_description` | varchar | Always. | The registrant's business (line 6). |
| `client_address` | varchar | Blank in 5.3%. | Client (line 7): street. |
| `client_city` | varchar | Blank in 5.3%. | Client (line 7): city. |
| `client_state` | varchar | Blank in 8.3%. | Client (line 7): state. |
| `client_zip` | varchar | Blank in 5.4%. | Client (line 7): postcode. |
| `client_zip_ext` | varchar | Blank in 95.3%. | Client (line 7): ZIP+4 digits. |
| `client_country` | varchar | Blank in 5.3%. | Client (line 7): country. |
| `prin_client_city` | varchar | Blank in 94.4%. | Client's principal place of business, if elsewhere (line 8): city. |
| `prin_client_state` | varchar | Blank in 94.8%. | Client's principal place of business, if elsewhere (line 8): state. |
| `prin_client_zip` | varchar | Blank in 94.4%. | Client's principal place of business, if elsewhere (line 8): postcode. |
| `prin_client_zip_ext` | varchar | Blank in 99.7%. | Client's principal place of business, if elsewhere (line 8): ZIP+4 digits. |
| `prin_client_country` | varchar | Blank in 94.4%. | Client's principal place of business, if elsewhere (line 8): country. |
| `client_general_description` | varchar | Blank in 5.3%. | The client's business (line 9). |
| `specific_issues` | varchar | Blank in <0.1%. | Specific issues, present and expected, as one text (line 12). |
| `affiliated_url` | varchar | Blank in 97.8%. | Page of the client's site that lists its members, given instead of `affiliated_orgs` (line 13). |
| `effective_date` | varchar | Always. | Day the duty to register arose, as typed (line 1). |
| `conviction_disclosure_indicator` | varchar | Null in 37%. | `Y`: a listed lobbyist has a conviction to disclose; `N`: none (LD-1 line 15, LD-2 line 29). Null: not asked, as before 2019. |
| `convictions` | struct[] | Null in 37%. 0 to 2 items, mostly 0. | Those convictions: [fields below](#registrationsconvictions). |
| `lobbyists` | struct[] | 5 to 83 items, mostly 5. | Lobbyists expected to act for the client (line 10): [fields below](#registrationslobbyists). |
| `alis` | varchar[] | 9 to 126 items, mostly 9. | Issue areas expected (line 11): [codes](codes.md#issue-areas), then blanks. |
| `affiliated_orgs` | struct[] | 3 to 42 items, mostly 3. | Affiliated organisations (line 13): [fields below](#registrationsaffiliated_orgs). |
| `foreign_entities` | struct[] | 2 to 54 items, mostly 2. | Foreign entities (line 14): [fields below](#registrationsforeign_entities). |
| `error_elements` | varchar[] | 0 to 0 items, mostly 0. | Paths of list items that the file misnames, kept in their place: `pacs[2]`, `alis[2].lobbyists[1]`. |

### `registrations.convictions`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `lobbyist_name` | varchar | Always. | Lobbyist, as typed. |
| `conviction_date` | varchar | Always. | Day of the conviction, as typed. |
| `conviction_description` | varchar | Always. | Court and offence. |

### `registrations.lobbyists`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `lobbyist_first_name` | varchar | Blank in 54%. | First name, as typed. Middle names and initials can be in it. |
| `lobbyist_last_name` | varchar | Blank in 54%. | Last name. Blank on an unused line of the form. |
| `lobbyist_suffix` | varchar | Blank in 99.0%. | Suffix: `Jr.`, `III`, `Esq.`; also titles such as `Mr.`. |
| `covered_position` | varchar | Blank in 70%. | Posts held in Congress or as a covered executive official in the 20 years before first lobbying for this client, as typed. [What is in it](reading_the_fields.md#covered-positions). |
| `lobbyist_new` | varchar | Blank in <0.1%. | `N` even on blank lines: of no use on this form. |

### `registrations.affiliated_orgs`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `affiliated_org_name` | varchar | Blank in 96.6%. | Name. Blank on an unused line. |
| `affiliated_org_address` | varchar | Blank in 96.6%. | Street. |
| `affiliated_org_city` | varchar | Blank in 96.6%. | City. |
| `affiliated_org_state` | varchar | Blank in 96.9%. | State. |
| `affiliated_org_zip` | varchar | Blank in 96.6%. | Postcode. |
| `affiliated_org_country` | varchar | Blank in 96.6%. | Country. |
| `affiliated_prin_org_city` | varchar | Blank in 99.5%. | Principal place of business, if elsewhere: city. |
| `affiliated_prin_org_state` | varchar | Blank in 99.5%. | The same: state. |
| `affiliated_prin_org_country` | varchar | Blank in 99.5%. | The same: country. |

### `registrations.foreign_entities`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `name` | varchar | Blank in 94.8%. | Name. Blank on an unused line. |
| `address` | varchar | Blank in 94.8%. | Street. |
| `city` | varchar | Blank in 94.8%. | City. |
| `state` | varchar | Blank in 99.5%. | State or province. |
| `country` | varchar | Blank in 94.8%. | Country. |
| `prin_city` | varchar | Blank in 99.2%. | Principal place of business, if elsewhere: city. |
| `prin_state` | varchar | Blank in 99.9%. | The same: state or province. |
| `prin_country` | varchar | Blank in 99.2%. | The same: country. |
| `contribution` | varchar | Blank in 94.8%. | Its contribution to the lobbying, in dollars, as typed; owed above $5,000. Mostly `0`. |
| `ownership_percentage` | varchar | Blank in 94.8%. | Share of the client it owns, in per cent, as typed. |

## `duckdata.raw.house.lobbying_disclosures.reports`

What each line asks: [LD-2](law_and_forms.md#ld-2-activity-report).

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `filename` | varchar | Always. | The ZIP, by its path under `https://disclosurespreview.house.gov/data/`: `LD/2026_3rdQuarter_XML.zip`. It states the year and period. |
| `member_name` | varchar | Always. | The filing's file in the ZIP, `<House document ID>.xml`. The House's number of the filing, [unique within a ZIP](identifiers_and_matching.md#member_name). |
| `pages` | varchar | Blank in <0.1%. | Pages of the printed form. |
| `organization_name` | varchar | Blank in 1.4%. | Registrant, if an organisation or firm (LD-1 line 3, LD-2 line 1). Blank for a self-employed person, whose name is in the next three. |
| `prefix` | varchar | Blank in 98.6%. | Self-employed registrant: `Mr.`, `Ms.`, `Mrs.`. |
| `first_name` | varchar | Blank in 98.6%. | Self-employed registrant: first name. |
| `last_name` | varchar | Blank in 98.6%. | Self-employed registrant: last name. |
| `address1` | varchar | Always. | Registrant: street. |
| `address2` | varchar | Blank in 47%. | Registrant: second line. |
| `city` | varchar | Always. | Registrant: city. |
| `state` | varchar | Blank in 0.1%. | Registrant: two-letter state; blank abroad. |
| `zip` | varchar | Blank in <0.1%. | Registrant: postcode. |
| `zipext` | varchar | Blank in 94.6%. | Registrant: ZIP+4 digits. |
| `country` | varchar | Always. | Registrant: three-letter country, [Olympic style](codes.md#countries): `USA`, `GER`, `SUI`. |
| `principal_city` | varchar | Blank in 94.0%. | Registrant's principal place of business, if elsewhere (LD-1 line 4, LD-2 line 3): city. |
| `principal_state` | varchar | Blank in 94.1%. | The same: state. |
| `principal_zip` | varchar | Blank in 94.0%. | The same: postcode. |
| `principal_zipext` | varchar | Blank in 99.6%. | The same: ZIP+4 digits. |
| `contact_prefix` | varchar | Null in 99.3%, blank in 0.7%. | Contact: title. [Withheld](reading_the_fields.md#contact-details-are-withheld): null where the filer gave one. |
| `contact_name` | varchar | Null in >99.9%. | Contact: name. Withheld. |
| `contact_phone` | varchar | Null in 99.0%, blank in 1.0%. | Contact: US telephone. Withheld. |
| `contact_intl_phone` | varchar | Null in 11%, blank in 89%. | Contact: foreign telephone. Withheld. |
| `contact_email` | varchar | Null in >99.9%. | Contact: e-mail. Withheld. |
| `signer_email` | varchar | Null in >99.9%, blank in <0.1%. | E-mail of who signed. Withheld. |
| `self_select` | varchar | Blank in 2.1%. | `Y`: the registrant is its own client, an organisation with in-house lobbyists. `N`: a firm lobbying for another; so too, by all signs, where it is blank (to early 2015). |
| `client_name` | varchar | Always. | Client as typed (LD-1 and LD-2 line 7). Where `self_select` is `Y`, the registrant's own name. |
| `senate_id` | varchar | Always. | The Senate's registrant ID, on most filings followed by `-` and its number for the client: [how to read it](identifiers_and_matching.md#senate_id). |
| `house_id` | varchar | Always. | The House's registrant ID, five digits, then four for the client: [how to read it](identifiers_and_matching.md#house_id). |
| `report_year` | varchar | Always. | Year the filing is for. Always the year in `filename`. |
| `report_type` | varchar | Always. | Kind of filing: `RR`, `RA`; `Q1`, `1A`, `1T`, `1@` and so on. [All codes](codes.md#report-types). |
| `printed_name` | varchar | Always. | Who signed, as typed. |
| `signed_date` | varchar | Blank in <0.1%. | When the filing was signed and sent, `1/20/2026 3:54:39 PM`, New York time; to early 2015 often the day alone, `01/21/2014`. Since 2022-02-18 the Senate's `dt_posted` [to the second](identifiers_and_matching.md#matching-the-senates-copy). [Forms of dates](reading_the_fields.md#dates). |
| `principal_country` | varchar | Null in <0.1%, blank in 94.0%. | The same: country. |
| `imported` | varchar | Null in <0.1%. | `Y` or `N`; the House does not explain it. What it means is unverified, and its use changed: `Y` on at most 4% for each year to 2014, 84% for 2015, 91% to 95% since. [Not comparable](reading_the_fields.md#indicators). |
| `submit_url` | varchar | Blank in all. | Nothing: an empty element. |
| `registrant_different_address` | varchar | Blank in <0.1%. | `Y`: the address differs from the last one given (line 2). Mostly `N`; also `off`, `No` and, once, `on`. |
| `client_govt_entity` | varchar | Null in <0.1%, blank in <0.1%. | `Y`: the client is a state or local government or its instrument (line 7). |
| `termination_date` | varchar | Blank in 95.0%. | Day lobbying for the client ended, as typed (line 10). On terminations and their amendments. |
| `no_lobbying` | varchar | Blank in 85%. | `Y`: no lobbying in the period (line 11). Otherwise blank, seldom `N`. |
| `income` | varchar | Blank in 35%. | A firm's income from the client for lobbying, in dollars: `20000.00` (line 12). Blank: under $5,000, or none, or not given: [reading a blank](amounts.md#a-blank-amount). |
| `expenses` | varchar | Blank in 88%. | An organisation's lobbying expenses, in dollars (line 13). Blank as for `income`. |
| `expenses_method` | varchar | Blank in 86%. | How expenses are defined: `A`, `B` or `C` (line 14). [Codes](codes.md#expense-methods). Blank for firms, but for mistakes. |
| `conviction_disclosure_indicator` | varchar | Null in 41%, blank in 7.6%. | `Y`: a listed lobbyist has a conviction to disclose; `N`: none (LD-1 line 15, LD-2 line 29). Null: not asked, as before 2019. Blank: a report of no activity. |
| `convictions` | struct[] | Null in 41%. 0 to 4 items, mostly 0. | Those convictions: [fields below](#reportsconvictions). |
| `updates_client_address` | varchar | Blank in 99.7%. | Client's new address (line 20): street. |
| `updates_client_city` | varchar | Blank in 99.7%. | Client's new address (line 20): city. |
| `updates_client_state` | varchar | Blank in 99.7%. | Client's new address (line 20): state. |
| `updates_client_zip` | varchar | Blank in 99.7%. | Client's new address (line 20): postcode. |
| `updates_client_zipext` | varchar | Blank in >99.9%. | Client's new address (line 20): ZIP+4 digits. |
| `updates_client_country` | varchar | Blank in 99.7%. | Client's new address (line 20): country. |
| `updates_prin_client_city` | varchar | Blank in >99.9%. | Client's new principal place of business (line 21): city. |
| `updates_prin_client_state` | varchar | Blank in >99.9%. | Client's new principal place of business (line 21): state. |
| `updates_prin_client_zip` | varchar | Blank in >99.9%. | Client's new principal place of business (line 21): postcode. |
| `updates_prin_client_zipext` | varchar | Blank in >99.9%. | Client's new principal place of business (line 21): ZIP+4 digits. |
| `updates_prin_client_country` | varchar | Blank in >99.9%. | Client's new principal place of business (line 21): country. |
| `updates_general_description` | varchar | Blank in >99.9%. | New description of the client's business (line 22). |
| `updates_affiliated_url` | varchar | Null in <0.1%, blank in 99.7%. | Page of the client's site that lists its members (line 25). |
| `updates_inactive_lobbyists` | struct[] | 0 to 84 items, mostly 4. | Lobbyists who no longer act for the client (line 23): [fields below](#reportsupdates_inactive_lobbyists). |
| `updates_inactive_alis` | varchar[] | 0 to 189 items, mostly 9. | Issue areas that no longer apply (line 24): codes, then blanks. |
| `updates_affiliated_orgs` | struct[] | 0 to 42 items, mostly 2. | Affiliated organisations added (line 25): [fields below](#reportsupdates_affiliated_orgs). |
| `updates_inactive_orgs` | varchar[] | 0 to 63 items, mostly 3. | Affiliated organisations removed (line 26): names, then blanks. |
| `updates_foreign_entities` | struct[] | 0 to 25 items, mostly 1. | Foreign entities added (line 27): [fields below](#reportsupdates_foreign_entities). |
| `updates_inactive_foreign_entities` | varchar[] | 0 to 126 items, mostly 6. | Foreign entities removed (line 28): names, then blanks. |
| `alis` | struct[] | 1 to 52 items, mostly 1. | The pages of lobbying activity, one per issue area (lines 15 to 19): [fields below](#reportsalis). A filing without activity has one blank page. |
| `error_elements` | varchar[] | 0 to 49 items, mostly 0. | Paths of list items that the file misnames, kept in their place: `pacs[2]`, `alis[2].lobbyists[1]`. |

### `reports.convictions`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `lobbyist_name` | varchar | Blank in <0.1%. | Lobbyist, as typed. |
| `conviction_date` | varchar | Blank in <0.1%. | Day of the conviction, as typed. |
| `conviction_description` | varchar | Blank in <0.1%. | Court and offence. |

### `reports.updates_inactive_lobbyists`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `first_name` | varchar | Blank in 98.1%. | First name. |
| `last_name` | varchar | Blank in 98.1%. | Last name. Blank on an unused line. |
| `suffix` | varchar | Blank in >99.9%. | Suffix. |

### `reports.updates_affiliated_orgs`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `affiliated_org_name` | varchar | Blank in 99.7%. | Name. Blank on an unused line. |
| `affiliated_org_address` | varchar | Blank in 99.7%. | Street. |
| `affiliated_org_city` | varchar | Blank in 99.7%. | City. |
| `affiliated_org_state` | varchar | Blank in 99.7%. | State. |
| `affiliated_org_zip` | varchar | Blank in 99.7%. | Postcode. |
| `affiliated_org_country` | varchar | Blank in 99.7%. | Country. |
| `affiliated_prin_org_city` | varchar | Blank in >99.9%. | Principal place of business, if elsewhere: city. |
| `affiliated_prin_org_state` | varchar | Blank in >99.9%. | The same: state. |
| `affiliated_prin_org_country` | varchar | Blank in >99.9%. | The same: country. |

### `reports.updates_foreign_entities`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `name` | varchar | Null in <0.1%, blank in 99.7%. | Name. Blank on an unused line. |
| `address` | varchar | Null in <0.1%, blank in 99.7%. | Street. |
| `city` | varchar | Null in <0.1%, blank in 99.7%. | City. |
| `state` | varchar | Null in <0.1%, blank in >99.9%. | State or province. |
| `country` | varchar | Null in <0.1%, blank in 99.7%. | Country. |
| `prin_city` | varchar | Null in <0.1%, blank in 99.9%. | Principal place of business, if elsewhere: city. |
| `prin_state` | varchar | Null in <0.1%, blank in >99.9%. | The same: state or province. |
| `prin_country` | varchar | Blank in >99.9%. | The same: country. |
| `contribution` | varchar | Null in <0.1%, blank in 99.7%. | Its contribution to the lobbying, in dollars, as typed; owed above $5,000. Mostly `0`. |
| `ownership_percentage` | varchar | Null in <0.1%, blank in 99.7%. | Share of the client it owns, in per cent, as typed. |

### `reports.alis`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `issue_area_code` | varchar | Null in <0.1%, blank in 6.8%. | General issue area (line 15): [codes](codes.md#issue-areas). Blank on a page without activity. |
| `foreign_entity_issues` | varchar | Null in <0.1%, blank in 96.4%. | Interest of a foreign entity in these issues (line 19). |
| `federal_agencies` | varchar | Null in <0.1%, blank in 9.7%. | Houses of Congress and agencies contacted on this issue (line 17), as one text with commas. [How to split it](reading_the_fields.md#federal_agencies). |
| `federal_agencies_house` | varchar | Null in >99.9%, blank in <0.1%. | `Y`: the House was contacted. Only in files for before 2008, in place of `federal_agencies`. |
| `federal_agencies_senate` | varchar | Null in >99.9%, blank in <0.1%. | `Y`: the Senate was contacted. Likewise. |
| `federal_agencies_other` | varchar | Null in >99.9%, blank in <0.1%. | Agencies contacted, parted by commas or line breaks. Likewise. |
| `specific_issues` | varchar[] | 1 to 6 items, mostly 1. | Specific issues lobbied on (line 16); one text per page on nearly all. |
| `lobbyists` | struct[] | Null in <0.1%. 9 to 84 items, mostly 9. | Lobbyists active on this issue (line 18): [fields below](#reportsalislobbyists). |

### `reports.alis.lobbyists`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `lobbyist_first_name` | varchar | Blank in 73%. | First name, as typed. Middle names and initials can be in it. |
| `lobbyist_last_name` | varchar | Blank in 73%. | Last name. Blank on an unused line of the form. |
| `lobbyist_suffix` | varchar | Blank in 99.3%. | Suffix: `Jr.`, `III`, `Esq.`; also titles such as `Mr.`. |
| `covered_position` | varchar | Blank in 93.7%. | Posts held in Congress or as a covered executive official in the 20 years before first lobbying for this client, as typed. [What is in it](reading_the_fields.md#covered-positions). |
| `lobbyist_new` | varchar | Blank in 5.9%. | `Y`: first listed for this client on this report. `N` or blank otherwise. |

## `duckdata.raw.house.lobbying_disclosures.contribution_reports`

What the form asks: [LD-203](law_and_forms.md#ld-203-contribution-report).

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `filename` | varchar | Always. | The ZIP, by its path under `https://disclosurespreview.house.gov/data/`: `LC/2026_MidYear_XML.zip`. It states the year and period. |
| `member_name` | varchar | Always. | The filing's file in the ZIP, `<House document ID>.xml`. The House's number of the filing, [unique within a ZIP](identifiers_and_matching.md#member_name). |
| `filer_type` | varchar | Always. | `O` a registrant, `L` a lobbyist. |
| `organization_name` | varchar | Always. | The registrant; on a lobbyist's report the employer. |
| `lobbyist_prefix` | varchar | Blank in 29%. | Lobbyist: title. Blank on `O`. |
| `lobbyist_first_name` | varchar | Blank in 28%. | Lobbyist: first name. Blank on `O`. |
| `lobbyist_middle_name` | varchar | Blank in 75%. | Lobbyist: middle name. |
| `lobbyist_last_name` | varchar | Blank in 28%. | Lobbyist: last name. Blank on `O`. |
| `lobbyist_suffix` | varchar | Blank in 97.1%. | Lobbyist: suffix. |
| `lobbyist_id` | varchar | Null in 87%, blank in 13%. | The lobbyist's ID in the filing system. [Withheld](reading_the_fields.md#contact-details-are-withheld): null on lobbyists' reports but a few; on `O` null, and blank since the end of 2018. |
| `address1` | varchar | Null in >99.9%, blank in <0.1%. | Filer: street. Withheld. |
| `address2` | varchar | Null in 76%, blank in 24%. | Filer: second line. Withheld. |
| `city` | varchar | Null in >99.9%, blank in <0.1%. | Filer: city. Withheld. |
| `state` | varchar | Null in 99.9%, blank in 0.1%. | Filer: two-letter state; blank abroad. Withheld. |
| `zip` | varchar | Null in >99.9%, blank in <0.1%. | Filer: postcode. Withheld. |
| `zipext` | varchar | Null in 59%, blank in 41%. | Filer: ZIP+4 digits. Withheld. |
| `country` | varchar | Null in >99.9%, blank in <0.1%. | Filer: three-letter country, [Olympic style](codes.md#countries): `USA`, `GER`, `SUI`. Withheld. |
| `contact_prefix` | varchar | Null in 69%, blank in 31%. | Contact: title. |
| `contact_name` | varchar | Null in <0.1%, blank in 72%. | Contact of a registrant's report; blank on `L`. |
| `contact_phone` | varchar | Null in 99.7%, blank in 0.3%. | Contact: telephone. Withheld. |
| `contact_email` | varchar | Null in >99.9%, blank in <0.1%. | Contact: e-mail. Withheld. |
| `senate_reg_id` | varchar | Blank in <0.1%. | The Senate's registrant ID: `senate_id` of the other forms up to the `-`. |
| `house_reg_id` | varchar | Always. | The House's registrant ID: the first five digits of `house_id` of the other forms. |
| `report_year` | varchar | Always. | Year the report is for. The year in `filename`, but for three reports for 2009 in `LC/2008_MidYear_XML.zip`. |
| `report_type` | varchar | Always. | `MM` first half, `YY` second half of the year. Amendments have the same code. |
| `amendment` | varchar | Always. | `True` or `False`, to the end of 2018 `true` or `false`: whether it amends an earlier report. |
| `comments` | varchar | Blank in 91.6%. | Free text of the filer. |
| `signed_date` | varchar | Always. | When it was signed and sent, as in the other forms. |
| `certifiedcontent` | varchar | Always. | `true`: the filer certifies to know the gift and travel rules and to have broken neither. |
| `no_contributions` | varchar | Blank in 1.0%. | `true`: nothing to report; `false` or blank: see `contributions`. |
| `pacs` | struct[] | 0 to 11 items, mostly 1. | Political committees the filer established or controls: [fields below](#contribution_reportspacs). To the end of 2018 the first item is blank. |
| `contributions` | struct[] | 0 to 1,126 items, mostly 1. | The contributions: [fields below](#contribution_reportscontributions). To the end of 2018 the first item is blank. |
| `error_elements` | varchar[] | 0 to 1 items, mostly 0. | Paths of list items that the file misnames, kept in their place: `pacs[2]`, `alis[2].lobbyists[1]`. |

### `contribution_reports.pacs`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `name` | varchar | Blank in 78%. | Name of the committee. |

### `contribution_reports.contributions`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `type` | varchar | Blank in 11%. | Kind: `FECA`, `Honorary Expenses` and three more. [Types](codes.md#contribution-types). |
| `contributor_name` | varchar | Blank in 11%. | Who paid: `Self`, or the name of a PAC. |
| `payee_name` | varchar | Blank in 11%. | Who received the money. |
| `recipient_name` | varchar | Blank in 11%. | Honouree: the official or candidate it was for. |
| `amount` | varchar | Blank in 11%. | Dollars, [as typed](reading_the_fields.md#contribution-amounts). |
| `date` | varchar | Blank in 11%. | Day, [as typed](reading_the_fields.md#dates). |

## `duckdata.raw.house.lobbying_disclosures.unreadable`

Read it only through a join to the current `archives` on `filename` and `dd_sourced_at`: a ZIP landed again with every file readable leaves no newer row here.

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `filename` | varchar | Always. | The ZIP, by its path under `https://disclosurespreview.house.gov/data/`: `LD/2026_3rdQuarter_XML.zip`. It states the year and period. |
| `member_name` | varchar | Always. | The filing's file in the ZIP, `<House document ID>.xml`. The House's number of the filing, [unique within a ZIP](identifiers_and_matching.md#member_name). |
| `error` | varchar | Always. | What the XML parser said, with the line and column: `reference to invalid character number: line 72, column 142`. |
| `content` | blob | Always. | The file byte for byte. [How to recover it](reading_the_fields.md#files-that-are-not-valid-xml). |
