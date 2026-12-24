# Register of Consultant Lobbyists: clean tables data dictionary (`duckdata.data.orcl.rcl.*`)

Derivation rules, checks, decisions and safe querying: [clean_tables.md](clean_tables.md). Types from [V32](../../../../incubator/V32__data_orcl_rcl.sql). Counts are of the crawl of 2026-12-21.

## Tables

| Table | Grain and key | Rows | Raw that feeds it (`duckdata.raw.orcl.rcl`) |
|---|---|---:|---|
| [`duckdata.data.orcl.rcl.registrants`](#duckdatadataorclrclregistrants) | One row per register entry: `registrant_id`. | 352 | `public_profile`; for `no_profile` entries `yearly_report`, `currentregister` and `quarter` |
| [`duckdata.data.orcl.rcl.officers`](#duckdatadataorclrclofficers) | One row per line of an entry's officer list: (`registrant_id`, `line_no`). | 7,344 | `public_profile_officers` |
| [`duckdata.data.orcl.rcl.returns`](#duckdatadataorclrclreturns) | One row per return on a profile: (`registrant_id`, `quarter_start`, `return_no`). | 6,599 | `public_profile_returns` |
| [`duckdata.data.orcl.rcl.return_clients`](#duckdatadataorclrclreturn_clients) | One row per client name on a return: (`registrant_id`, `quarter_start`, `return_no`, `client_name`). | 31,275 | `public_profile_clients`, dated by `public_profile_returns` |
| [`duckdata.data.orcl.rcl.clients`](#duckdatadataorclrclclients) | One row per client record: `client_id`. | 6,237 | `search_clients`, with `client_profile` where the page opens |
| [`duckdata.data.orcl.rcl.client_page_registrants`](#duckdatadataorclrclclient_page_registrants) | One row per firm a client's page names in a quarter: (`client_id`, `quarter_start`, `registrant_id`). | 29,865 | `client_profile_lobbyists`, dated by `client_profile_quarters` |
| [`duckdata.data.orcl.rcl.quarterly_file_clients`](#duckdatadataorclrclquarterly_file_clients) | One row per client name of a firm in a quarterly file: (`quarter_start`, `name_in_file`, `client_name`). | 9,958 | `quarter` |
| [`duckdata.data.orcl.rcl.register_editions`](#duckdatadataorclrclregister_editions) | One row per registrant of a register file: (`edition`, `registrant_name`); also (`edition`, `record_created_at`). | 963 | `yearly_report`, `currentregister` |
| [`duckdata.data.orcl.rcl.bulk_files`](#duckdatadataorclrclbulk_files) | One row per file the register's index links: `file_name`; `url` is unique too. | 56 | `annual_returns_downloads`, counted against `quarter`, `yearly_report` and `public_profile_returns` |
| [`duckdata.data.orcl.rcl.accounts_years`](#duckdatadataorclrclaccounts_years) | One row per financial year: `financial_year`. | 12 | figures read by hand from `accounts_media`, each with its page and quote in [statements_of_accounts.md](statements_of_accounts.md) |
| [`duckdata.data.orcl.rcl.civil_penalties`](#duckdatadataorclrclcivil_penalties) | One row per penalty a statement names: (`firm_name`, `issued_on`). | 16 | read by hand from `accounts_media`: [the rows with their quotes](statements_of_accounts.md#penalties-named) |
| [`duckdata.data.orcl.rcl.accounts_documents`](#duckdatadataorclrclaccounts_documents) | One row per attachment of a statement's GOV.UK page: `url`. | 18 | `accounts_content`, with the text of `accounts_media` |
| [`duckdata.data.orcl.rcl.accounts_pages`](#duckdatadataorclrclaccounts_pages) | One row per page with text of a statement's PDF: (`financial_year`, `page_no`). | 418 | `accounts_media` |

| All tables | |
|---|---|
| Rebuilt | All 13 from one lake snapshot, replaced whole in one transaction. |
| Text | As typed, unless the row says otherwise. No table holds an empty string: null instead. |
| Quarters | Calendar quarters. `quarter_start` sorts and compares; `year` and `quarter` are its parts. |
| Row order | Not guaranteed: use `order by`. |
| Lineage columns | `dd_effective_date`, `dd_as_at_date`, `dd_sourced_at` end every table: [ARCHITECTURE.md](../../../dev/ARCHITECTURE.md#lineage). Merged lines carry the latest as-at and sourced-at of their lines. |

## `duckdata.data.orcl.rcl.registrants`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `registrant_id` | varchar | Always. | The 18-character id in the profile's url, case-sensitive; `files:<name>` is an id made by the build, for a firm only the bulk files name. Every `registrant_id` of the other tables joins here. |
| `registrant_name` | varchar | Always. | Name as the profile shows it now; for `no_profile`, the last name the files give. Former names are in `register_editions` and `quarterly_file_clients.name_in_file`. Two entries can share one (Kreab Limited, WPP Brands (UK) Limited: a profile and a lost firm). |
| `status` | varchar | Always. | `current` 256, `ceased` 60, `no_profile` 36. `ceased`: the profile gives a ceasing day, even one ahead. `no_profile`: named in the bulk files, without a profile page; why is not published. One of them, `Test CMS`, is a test row. |
| `registrant_type` | varchar | Null on 18: a `no_profile` entry that only a quarterly file names; those files state no type. | `Company`, `Partnership`, `Individual` or `Other`, as declared; not the legal form: some `Partnership` entries carry a private company's number. Decides which particulars the law asks for ([names_and_identifiers.md](names_and_identifiers.md#registrant-type)). |
| `registered_since` | date | Null on 36: `no_profile`. | Day of entry the Registrar holds. Can be backdated, can hide a gap, and is not when the record was made ([dates](names_and_identifiers.md#registered_since-and-record_created_at)). |
| `ceased_on` | date | Null on 292: the entry is current, or `no_profile`. | Day the firm stopped being a consultant lobbyist, per the Registrar. 30 of 60 are the first day of a quarter, 17 are 2026-01-01, one lies ahead (2027-01-01). The earliest is 2025-02-13: earlier leavers have no profile. |
| `company_number` | varchar | Null on 50: `no_profile`; none given (partnerships and individuals owe none); or the text is no Companies House number (2). | `company_number_as_typed` with lost leading zeros restored (22 entries). Joins Companies House. Self-declared: compare the names too ([traps](names_and_identifiers.md#company-number)). Two numbers are on two entries each. |
| `company_number_as_typed` | varchar | Null on 48: `no_profile`, or none on the page. | As on the page. `104-030720` and `4926819938` are no company numbers. |
| `alternative_trading_names` | varchar | Null on 254: `no_profile`, or none on the page. | Free text: brands, former firms, parents, even an address. Commas do not reliably part names. |
| `address` | varchar | Null on 36: `no_profile`. | As printed, one line per line feed. In law a company's registered office, a partnership's main office, an individual's place of business or home. |
| `town` | varchar | Null on 36: `no_profile`, or the line is blank. | The line after the street, as typed; now and then a street. |
| `postcode` | varchar | Null on 36: `no_profile`, or the line is blank. | UK postcode in capitals with its space restored; one is Irish. |
| `country` | varchar | Null on 39: `no_profile`, or the line is blank (3 profiles). | `United Kingdom` 312, `Ireland` 1. UK nations and misspellings read `United Kingdom`; anything else stays as typed. |
| `website` | varchar | Null on 180: `no_profile`, or none given. | As typed; not checked to work. |
| `code_of_conduct_declared` | boolean | Null on 36: `no_profile`. | True: undertakes to follow a code the Registrar accepts as relevant (108; 96 of the 256 current). False is lawful and ordinary ([codes](what_a_return_says.md#codes-of-conduct)). |
| `code_of_conduct_named` | varchar | Null on 320: `no_profile`, or the page has no such sentence. | The code its tick-box sentence names: `Chartered Institute of Public Relations' (CIPR) code of conduct` 23, `Public Affairs Code` 9. |
| `code_of_conduct_details` | varchar | Null on 272: `no_profile`, or none given. | Where the code can be read, mostly a link; can be null though a code is declared. |
| `notes` | varchar | Null on 327: `no_profile`, or no remark. | The Registrar's remarks: gaps, renames, corrected returns, mergers. Not a complete log. |
| `dd_effective_date` | date | Always. | UTC date of `dd_as_at_date`: an entry does not say when its details last changed. |
| `dd_as_at_date` | timestamptz | Always. | When the profile was served; for `no_profile`, when the latest file naming it was downloaded. |
| `dd_sourced_at` | timestamptz | Always. | Start of the crawl that fetched the profile or file. |

## `duckdata.data.orcl.rcl.officers`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `registrant_id` | varchar | Always. | Joins `registrants`. 311 entries have officers: none for individuals, `no_profile` entries and one entry whose list is empty. |
| `registrant_name` | varchar | Always. | The entry's name now. |
| `line_no` | integer | Always. | Place in the list from 1. |
| `officer_name` | varchar | Always. | As typed. Word order varies by firm (surname first at many large partnerships); 37 names at 6 firms have lost letters at source (U+FFFD). Some are organisations. |
| `officer_role` | varchar | Null on 5: left blank at source. | As typed: `Partner` 6,453, `Director` 644, `SeniorManagingDirector&Partner` 116, `Company Secretary` 49, `Managing Director` 47, `Managing Partner` 21, `Shadow Director` 7, `Parner` and `ManagingPartner` 1 each. |
| `dd_effective_date` | date | Always. | UTC date of `dd_as_at_date`: the list states no date. |
| `dd_as_at_date` | timestamptz | Always. | When the page of the list was served. |
| `dd_sourced_at` | timestamptz | Always. | Start of the crawl that fetched the list. |

## `duckdata.data.orcl.rcl.returns`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `registrant_id` | varchar | Always. | Joins `registrants`. 304 entries have a return; 12 profiles have none (6 of them joined on or after 14 October 2026) and no `no_profile` entry has. |
| `registrant_name` | varchar | Always. | The entry's name now, also on rows of old quarters. |
| `quarter_start` | date | Always. | First day of the quarter declared for, 2015-01-01 to 2026-07-01; 2023-04-01 is on no profile. Not the day of filing, which is unknown. |
| `year` | smallint | Always. | Calendar year of `quarter_start`. |
| `quarter` | tinyint | Always. | Calendar quarter of `quarter_start`, 1 to 4. |
| `return_no` | integer | Always. | 1; or 1 and 2 where a profile lists a quarter twice (7 cases). 1 is the one listed first ([misdated lists](coverage_and_comparability.md#a-quarter-listed-twice)). |
| `outcome` | varchar | Always. | `clients` 4,604; `nil` 1,983: the return says it made no communications that meet the legal definition; `blank` 12: neither clients nor that sentence. A quarter without a row is none of these ([nil, blank and no return](what_a_return_says.md#nil-blank-and-no-return)). |
| `clients_named` | integer | Always. | Distinct client names on the return; 0 on `nil` and `blank`. Not a volume of lobbying. |
| `dd_effective_date` | date | Always. | First day after the quarter, as returns fall due in the two weeks that follow. Group by `quarter_start` instead. |
| `dd_as_at_date` | timestamptz | Always. | When the page showing the return was served. Returns are amended in place without a date. |
| `dd_sourced_at` | timestamptz | Always. | Start of the crawl that fetched the return. |

## `duckdata.data.orcl.rcl.return_clients`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `registrant_id` | varchar | Always. | The firm that declared the client. Joins `registrants`, and `returns` with `quarter_start` and `return_no`. 266 entries. |
| `registrant_name` | varchar | Always. | The entry's name now, also on rows of old quarters. LEWIS Communications Ltd stands on 201 rows of 2015 Q1 to 2024 Q4 that Instinctif declared (2024 Q4 by inference). |
| `quarter_start` | date | Always. | First day of the quarter declared for, 2015-01-01 to 2026-07-01, without 2023-04-01. |
| `year` | smallint | Always. | Calendar year of `quarter_start`. A client of four quarters has four rows. |
| `quarter` | tinyint | Always. | Calendar quarter of `quarter_start`, 1 to 4. |
| `return_no` | integer | Always. | As in `returns`. |
| `client_name` | varchar | Always. | The client under one spelling, whatever case and spacing the return used. 6,776 names. Variants in words stay apart (`Bayer`, `Bayer PLC`). Can be a group, a coalition or a list of funders ([who a client can be](what_a_return_says.md#who-a-client-can-be)). |
| `client_name_as_listed` | varchar | Always. | The return's own spelling, hidden characters included; the first line's where lines merged. Differs from `client_name` on 553 rows. |
| `client_id` | varchar | Null on 1,353: no client record bears the name, or two do and neither has exactly this spelling (615 names). | The client record of that name; joins `clients`. Matched on the name: the return gives no id. |
| `funders_shown` | boolean | Always. | True where the page draws a `Funded by` block, even an empty one (795 rows). Not a flag for all-party groups. |
| `funded_by` | varchar | Null on 30,483: no `Funded by` block, or an empty one (3 rows). | Funders as typed, one block of free text with no fixed separator. Null is not "unfunded"; the text can say `No funders`. Not reliably as at the quarter ([funders](what_a_return_says.md#funded_by)). |
| `times_listed` | integer | Always. | Lines the return gives this client: 1 on 31,237 rows, 2 on 37, 3 on 1. |
| `dd_effective_date` | date | Always. | First day after the quarter, as returns fall due in the two weeks that follow. Group by `quarter_start` instead. |
| `dd_as_at_date` | timestamptz | Always. | When the page of the list was served; the latest where merged lines span two pages. |
| `dd_sourced_at` | timestamptz | Always. | Start of the crawl that fetched the list. |

## `duckdata.data.orcl.rcl.clients`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `client_id` | varchar | Always. | The 18-character id in the client page's url, case-sensitive. |
| `client_name` | varchar | Always. | As in `return_clients`. 6,235 names for 6,237 records: `Ticketmaster` and `Association of Independent Multiple Pharmacies` have two records each. |
| `client_name_as_listed` | varchar | Always. | The record's own spelling, hidden characters included. |
| `page_withheld` | boolean | Always. | True where the client's page asks for a login (75). The cause is not published; 6 of the 75 names are on a return. |
| `funders_shown` | boolean | Always. | True where a `Funded by` block is drawn, even an empty one (195). |
| `funded_by` | varchar | Null on 6,044: no `Funded by` block, or an empty one (2). | Funders on the page today, one text for all quarters. The text a return shows is in `return_clients`. |
| `notes` | varchar | Null on 6,235: no remark. | The Registrar's remark; two records have one, each about a client credited to the wrong firm in 2015. |
| `dd_effective_date` | date | Always. | UTC date of `dd_as_at_date`: a client page states no date. |
| `dd_as_at_date` | timestamptz | Always. | When the client's page was served; the listing's for a withheld page. |
| `dd_sourced_at` | timestamptz | Always. | Start of the crawl that fetched the page. |

## `duckdata.data.orcl.rcl.client_page_registrants`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `client_id` | varchar | Always. | Joins `clients`. 6,162 records: withheld pages have no rows. |
| `client_name` | varchar | Always. | The record's `client_name`. |
| `quarter_start` | date | Always. | First day of the quarter the page lists; 2023-04-01 is on no page. |
| `year` | smallint | Always. | Calendar year of `quarter_start`. |
| `quarter` | tinyint | Always. | Calendar quarter of `quarter_start`, 1 to 4. |
| `registrant_id` | varchar | Always. | The firm, found by the exact name the page gives, which is one profile's name now. 265 entries; never `files:`. |
| `registrant_name` | varchar | Always. | The entry's name now, also on rows of old quarters. |
| `return_shows` | varchar | Always. | What the firm's own return for the quarter shows: `this_client` 29,801; `nil` 42 (28 of them WPP Brands, 2022 Q3); `other_clients` 22, all respellings. `blank` and `no_return` are possible and have no row today. |
| `times_listed` | integer | Always. | Lines the page gives this firm. |
| `dd_effective_date` | date | Always. | First day after the quarter, as returns fall due in the two weeks that follow. Group by `quarter_start` instead. |
| `dd_as_at_date` | timestamptz | Always. | When the client's page was served. |
| `dd_sourced_at` | timestamptz | Always. | Start of the crawl that fetched the page. |

## `duckdata.data.orcl.rcl.quarterly_file_clients`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `quarter_start` | date | Always. | First day of the quarter in the file's name, 2023-01-01 to 2026-01-01. |
| `year` | smallint | Always. | Calendar year of `quarter_start`. |
| `quarter` | tinyint | Always. | Calendar quarter of `quarter_start`, 1 to 4. |
| `name_in_file` | varchar | Always. | The firm as the file names it, maybe a former name; 278 names. `Test CMS` is a test row the Registrar published. |
| `registrant_id` | varchar | Always. | The entry that has had that name, or `files:<name>` where no profile has ([how it is found](clean_tables.md#finding-the-entry)). |
| `registrant_match` | varchar | Always. | How it was found: `name` 9,545 (the entry's name now); `record` 267 (another name on its record); `settled` 5 (by hand, Taso Advisory Ltd); `registration_date` 2 (a record tied by its date, Swan Global Services Limited); `none` 139. |
| `client_name` | varchar | Always. | As in `return_clients`. |
| `client_name_as_listed` | varchar | Always. | The file's own spelling; the first line's where lines merged. |
| `client_id` | varchar | Null on 479: no client record bears the name, or two do and neither has exactly this spelling. | The client record of that name; joins `clients`. Matched on the name. |
| `return_shows` | varchar | Always. | What the firm's own return for the quarter shows: `this_client` 9,692; `no_profile` 139; `other_clients` 107 (69 are respellings, by eye); `nil` 11; `no_return` 9; `blank` none today. |
| `partial_file` | boolean | Always. | True where the file names under half the firms whose profiles name clients that quarter, or a fuller one before it: 2023 Q2, 2023 Q3, 2024 Q4, 2025 Q1 (108 rows). Leave them out of any count. |
| `times_listed` | integer | Always. | Lines of the file with this firm and client. |
| `dd_effective_date` | date | Always. | First day after the quarter, as returns fall due in the two weeks that follow. Group by `quarter_start` instead. |
| `dd_as_at_date` | timestamptz | Always. | When the file was downloaded; the host does not say when it was made. |
| `dd_sourced_at` | timestamptz | Always. | Start of the crawl that fetched the file. |

## `duckdata.data.orcl.rcl.register_editions`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `edition` | varchar | Always. | The file's name: `2023 yearly report` 213 rows, `2024 yearly report` 243, `2025 yearly report` 251, `ORCL-CurrentRegister2026` 256. |
| `register_year` | smallint | Always. | The year in that name. The file can be made in the next one: 2023's newest record is of 21 March 2024, 2024's of 29 November 2024, 2025's of 27 March 2026. |
| `registrant_name` | varchar | Always. | Name when the file was made. |
| `registrant_type` | varchar | Always. | As in `registrants`. |
| `record_created_at` | timestamp | Always. | When the record was made in the Registrar's system, zone not stated. The same in every file and after a rename, so it marks one record; not the registration date. 319 records, 16 of them under two names. |
| `registrant_id` | varchar | Always. | The entry that holds the record; joins `registrants`. |
| `registrant_match` | varchar | Always. | `name` 907, `record` 30, `registration_date` 1, `none` 25; meanings as in `quarterly_file_clients`. |
| `dd_effective_date` | date | Always. | First day of the month of the newest record in a yearly file; the day of the crawl for the current one. |
| `dd_as_at_date` | timestamptz | Always. | When the file was downloaded; for the current register, also when it was made. |
| `dd_sourced_at` | timestamptz | Always. | Start of the crawl that fetched the file. |

## `duckdata.data.orcl.rcl.bulk_files`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `file_name` | varchar | Always. | `Quarter One 2023`, `2023 yearly report`; equals `edition` in `register_editions`. |
| `register_year` | smallint | Always. | The year heading the link stands under, 2015 to 2026. |
| `quarter_start` | date | Null on 11: a whole-year file. | First day of the quarter covered. |
| `contents` | varchar | Always. | `clients` 45 files: firm and client pairs of a quarter; `registrants` 11: firms of a year. |
| `url` | varchar | Always. | Where the Registrar published the file. The 40 links for 2015 to 2022 answer 403. |
| `file_version_id` | varchar | Null on 40: the 2015 to 2022 links. | The file host's id of this upload; a replaced file should get another (inferred). |
| `rows_held` | bigint | Always. | Data rows of the file in the lake; 0 on the 40 files that could not be collected. |
| `registrants_in_file` | bigint | Null on 40: the file is not held. | Distinct firm names in the file. |
| `registrants_with_clients` | bigint | Null on 11: a whole-year file. | Entries whose profile names clients in that quarter; 0 for 2023 Q2. |
| `dd_effective_date` | date | Always. | UTC date of `dd_as_at_date`: the index dates no file. |
| `dd_as_at_date` | timestamptz | Always. | When the index page was served. |
| `dd_sourced_at` | timestamptz | Always. | Start of the crawl that fetched the index. |

## `duckdata.data.orcl.rcl.accounts_years`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `financial_year` | varchar | Always. | `2014-15` to `2025-26`, from 1 April; the first starts on 23 May 2014. |
| `year_end` | date | Always. | 31 March, the day `registrants` is counted at. |
| `stated_in` | varchar | Always. | The statement most figures of the row are from: the year's own; `2017-18` for 2016-17, whose statement is not on GOV.UK. |
| `registrants` | bigint | Always. | Firms on the register at `year_end`: the only head count of that day, and before 2023 the only complete one; for later dates see `register_editions`. 2016-17's 123 rests on an ambiguous sentence. |
| `notices_of_intention` | bigint | Null on 3: no statement gives it. | Notices proposing a civil penalty: the step before one. |
| `information_notices` | bigint | Null on 3: no statement gives it. | Formal demands for facts; not findings. 2025-26's 4 include one cancelled. |
| `investigations_concluded` | bigint | Null on 4: no statement gives it. | Worded "conducted" (2019-20, 2020-21), "concluded" (2021-22, 2022-23), then "published summaries of findings". |
| `investigations_active` | bigint | Null on 8: no statement gives it. | "Initiated or continued" in the year; one case can be in two years. |
| `penalties_issued` | bigint | Null on 8: no statement gives a count. | Penalties issued in the year: 0, 1, 1 and 4 in 2014-15, 2015-16, 2017-18 and 2025-26. |
| `penalties_collected_gbp` | bigint | Always. | Cash received in the year, some for older penalties. |
| `penalties_owed_gbp` | bigint | Null on 3: no statement gives it. | Penalties unpaid at `year_end`. |
| `annual_registration_fee_gbp` | bigint | Always. | Full charge for the calendar year `year_end` falls in: 700 for 2015, 950 since. Less in a firm's first year. |
| `quarterly_return_fee_gbp` | double | Always. | Charge per quarterly return: 12.50 throughout. |
| `fee_income_gbp` | bigint | Always. | Fees earned over the year (accruals), as first stated. Use for trends, with the restated figure where there is one. |
| `fee_income_restated_gbp` | bigint | Null on 11: the next statement did not restate it. | 2018-19: 140,406, card fees shown gross as in later years. |
| `fee_receipts_gbp` | bigint | Always. | Fees banked in the year (cash). |
| `operating_cost_gbp` | bigint | Always. | Total cost of the office, as first stated. |
| `operating_cost_restated_gbp` | bigint | Null on 10: the next statement did not restate it. | 2018-19: 224,255. 2020-21: 248,645. |
| `compliance_cost_gbp` | bigint | Null on 2: no statement gives it. | Part of the operating cost spent on compliance and enforcement. |
| `fees_deferred_gbp` | bigint | Null on 2: no statement gives it. | Fees banked for the months after `year_end`. |
| `dd_effective_date` | date | Always. | Day GOV.UK published the `stated_in` statement. 2020-21's came out with 2021-22's, on 2022-10-21. |
| `dd_as_at_date` | timestamptz | Always. | `Last-Modified` of that statement's PDF. |
| `dd_sourced_at` | timestamptz | Always. | Start of the crawl that fetched the PDF. |

## `duckdata.data.orcl.rcl.civil_penalties`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `financial_year` | varchar | Always. | Year of the statement that names the penalty: 2015-16, 2017-18, 2018-19 or 2019-20. |
| `firm_name` | varchar | Always. | As the statement names it. |
| `registrant_id` | varchar | Null on 8: no entry, or more than one, has had the name. The firm can still be here [under another](statements_of_accounts.md#penalties-named). | Joins `registrants`. |
| `registrant_match` | varchar | Always. | `name` 5, `short_name` 3 (equal once a closing Limited, Ltd, LLP or plc is dropped), `none` 8; `record` and `settled` are possible. |
| `issued_on` | date | Always. | Day of the penalty notice. |
| `amount_gbp` | bigint | Null on 1: the statement gives none (iNHouse, 2017). | 150 to 2,000; the law allows at most 7,500. |
| `reason` | varchar | Always. | The fault, in short. |
| `return_quarter_start` | date | Null on 5: the fault is not one return. | Quarter of the missing or incomplete return. |
| `page_no` | integer | Always. | Page of the PDF; joins `accounts_pages` with `financial_year`. |
| `quote` | varchar | Always. | The statement's sentence; the build checks that it is on the page. |
| `dd_effective_date` | date | Always. | Day GOV.UK published the statement. |
| `dd_as_at_date` | timestamptz | Always. | `Last-Modified` of the statement's PDF. |
| `dd_sourced_at` | timestamptz | Always. | Start of the crawl that fetched the PDF. |

## `duckdata.data.orcl.rcl.accounts_documents`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `financial_year` | varchar | Always. | Year the statement covers. |
| `document_format` | varchar | Always. | `pdf` 12, `html` 4, `ods` 2. All attachments of a year are the same statement. |
| `document_title` | varchar | Always. | Title of the attachment; tells the web from the print version of 2015-16. |
| `url` | varchar | Always. | Opens the document. |
| `asset_id` | varchar | Null on 4: a web page. | The file's id; for a PDF, `id` in raw `accounts_media`. |
| `file_name` | varchar | Null on 4: a web page. | Name of the file. |
| `file_bytes` | bigint | Null on 4: a web page. | Size of the file. |
| `pages` | integer | Null on 6: not a PDF. | Pages of the PDF, blanks included: 32 to 44. |
| `commons_paper_number` | varchar | Null on 5: neither GOV.UK nor the PDF's cover has one. | House of Commons paper number (`HC 1166` is `1166`). |
| `commons_session` | varchar | Null on 12: GOV.UK prints none. | Parliamentary session as GOV.UK prints it; 2018-19's `2019-20` looks wrong ([why](statements_of_accounts.md#the-statements)). |
| `isbn` | varchar | Null on 5: a web page or data file for which GOV.UK gives none. | 13 digits, no hyphens. |
| `unique_reference` | varchar | Null on 16: GOV.UK gives none. | The publisher's print reference. |
| `accessible` | boolean | Null on 4: a web page. | GOV.UK's flag that the file suits assistive technology. |
| `text_held` | boolean | Always. | True on the one PDF a year whose text is in `accounts_pages` (11). |
| `statement_title` | varchar | Always. | Title of the GOV.UK page. |
| `statement_url` | varchar | Always. | Address of that page; 11 distinct, one per statement. |
| `statement_description` | varchar | Always. | The page's one-sentence summary. |
| `statement_body` | varchar | Always. | The page's text, HTML as sent. |
| `statement_content_id` | varchar | Always. | GOV.UK's id of the page. |
| `covers_from` | date | Always. | First day covered: 2014-05-23 for the first statement, else 1 April. |
| `covers_to` | date | Always. | Last day covered, 31 March. |
| `published_at` | timestamptz | Always. | When GOV.UK first published the page; can be long after the statement was laid. |
| `dd_effective_date` | date | Always. | UTC date of `published_at`. |
| `dd_as_at_date` | timestamptz | Always. | GOV.UK's `updated_at` of the page. |
| `dd_sourced_at` | timestamptz | Always. | Start of the crawl that fetched the page's data. |

## `duckdata.data.orcl.rcl.accounts_pages`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `financial_year` | varchar | Always. | Year of the statement; 11 of them, without 2016-17. |
| `page_no` | integer | Always. | Page of the PDF from 1, up to 2 above the printed number. Blank pages have no row. |
| `page_text` | varchar | Always. | The PDF's text layer in reading order. Table cells lose their columns, and footnote marks fuse with numbers (`10,7312` is 10,731). |
| `asset_id` | varchar | Always. | The PDF; joins `accounts_documents`. |
| `dd_effective_date` | date | Always. | Day GOV.UK published the statement. |
| `dd_as_at_date` | timestamptz | Always. | `Last-Modified` of the PDF. |
| `dd_sourced_at` | timestamptz | Always. | Start of the crawl that fetched the PDF. |
