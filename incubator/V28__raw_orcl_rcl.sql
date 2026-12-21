-- The Office of the Registrar of Consultant Lobbyists (UK), a new source, raw only. One table per
-- kind of download of `dd-scrape orcl rcl fetch`, holding all it does, all filled by one fetch
-- (docs/sourcing/orcl/RCL_register_of_consultant_lobbyists.md, Raw tables).
create schema lake.raw.orcl;
create schema lake.raw.orcl.rcl;
-- zstd: names repeat down every list. Set before the creates, as in V24 and V25.
call lake.set_option('parquet_compression', 'zstd', schema => 'raw.orcl.rcl');
-- No inlined rows: dd_flock cannot rebuild list, struct, json or blob columns inlined
-- (docs/dev/lake-patterns.md, Constraints and schema). Before the creates, as in V19.
call lake.set_option('data_inlining_row_limit', 0, schema => 'raw.orcl.rcl');

-- The index of bulk files (`CLR_Annual_Returns_Downloads`): one row per link, in page order.
-- `register` is the heading of the link's block (`The 2023 Register`), `download` the link's text.
create table lake.raw.orcl.rcl.annual_returns_downloads (
    row_no integer not null,
    register varchar not null,
    download varchar not null,
    href varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- The bulk CSVs: every cell as text, untrimmed, under its header in snake case. `filename` is the
-- cache file's name without its stamp (`Quarter One 2023`, `2023 yearly report`,
-- `ORCL-CurrentRegister2026`) and `row_no` the data row's place in the file from 1: the files
-- repeat whole rows (18 in `quarter`) and carry no key. No cell of the run is empty.
create table lake.raw.orcl.rcl.quarter (
    filename varchar not null,
    row_no integer not null,
    consultancy_name varchar not null,
    client_name varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

create table lake.raw.orcl.rcl.yearly_report (
    filename varchar not null,
    row_no integer not null,
    name varchar not null,
    type varchar not null,
    created_date varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

create table lake.raw.orcl.rcl.currentregister (
    filename varchar not null,
    row_no integer not null,
    name varchar not null,
    type varchar not null,
    created_date varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- The register's pages (`CLR_Search`, `CLR_Public_Profile`, `CLR_Client_Profile`). A page has no
-- field names, so a column is named after the heading or label its value sits under. Text is as
-- the page has it with HTML whitespace trimmed at both ends; a `<br>` is a line feed and each line
-- is trimmed; an element that is absent or blank is null. `id` is the 18-character Salesforce id
-- of the page's URL. `page_no` counts a list's pager from 1 and `row_no` a page's rows from 1 as
-- drawn, the left half table then the right. `displaying` is a counter as written
-- (`Displaying 1-50 of 317.`, `No records to display`).

-- One row per search page of a listing (`lobbyists`, `clients`): its counter, which over-counts.
create table lake.raw.orcl.rcl.search (
    listing varchar not null,
    page_no integer not null,
    displaying varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- `deactivated` is the row's `deactivated-account` class: a registrant that has ceased lobbying.
create table lake.raw.orcl.rcl.search_lobbyists (
    page_no integer not null,
    row_no integer not null,
    name varchar not null,
    deactivated boolean not null,
    id varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- `funded_by` is the text of a row drawn as an expandable `Funded by` block (an all-party
-- parliamentary group or similar body): null on a plain row, '' where the block is drawn empty.
-- The same in public_profile_clients and client_profile.
create table lake.raw.orcl.rcl.search_clients (
    page_no integer not null,
    row_no integer not null,
    name varchar not null,
    funded_by varchar,
    id varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- One row per lobbyist profile: the entry's details as they read now. `address_street` is the
-- address's first element, of one or more lines; `address_lines` the lines after it, three or four,
-- a blank one ''. `officers_heading` is `Directors`, `Partners` or `Executives`, and with
-- `officers_displaying` null on a profile that draws no officer list.
create table lake.raw.orcl.rcl.public_profile (
    id varchar not null,
    name varchar not null,
    ceased varchar,
    alternative_trading_names varchar,
    registered_since varchar not null,
    address_street varchar not null,
    address_lines varchar[] not null,
    company_number varchar,
    website varchar,
    code_of_conduct varchar not null,
    code_of_conduct_details varchar,
    code_of_conduct_adheres varchar,
    officers_heading varchar,
    officers_displaying varchar,
    notes varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- One row per officer drawn, every page of the list (50 a page).
create table lake.raw.orcl.rcl.public_profile_officers (
    id varchar not null,
    page_no integer not null,
    row_no integer not null,
    person varchar not null,
    role varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- One row per client list of a profile, a quarter's return. `list_no` 0 is the current list and n
-- the n-th link under `Previous client lists`: a profile can list a quarter twice (7 do), so the
-- quarter is no key. `statement` is a nil return's sentence, its whitespace runs single spaces;
-- `displaying` the counter of the list's first page, `No records to display` for a list with no
-- client and no statement (12). Every row of the run has one of the two and not the other.
create table lake.raw.orcl.rcl.public_profile_returns (
    id varchar not null,
    list_no integer not null,
    quarter varchar not null,
    statement varchar,
    displaying varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- One row per client drawn in a list of public_profile_returns, every page of it.
create table lake.raw.orcl.rcl.public_profile_clients (
    id varchar not null,
    list_no integer not null,
    page_no integer not null,
    row_no integer not null,
    client varchar not null,
    funded_by varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- One row per client profile that opens.
create table lake.raw.orcl.rcl.client_profile (
    id varchar not null,
    name varchar not null,
    funded_by varchar,
    notes varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- One row per quarter a client profile lists. `list_no` 0 is the block under `Consultant lobbyists
-- engaged in <quarter>` and n the n-th block under `Previous consultant lobbyists engaged`.
create table lake.raw.orcl.rcl.client_profile_quarters (
    id varchar not null,
    list_no integer not null,
    quarter varchar not null,
    displaying varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- One row per lobbyist drawn in a quarter of client_profile_quarters: a name, with no id or link.
create table lake.raw.orcl.rcl.client_profile_lobbyists (
    id varchar not null,
    list_no integer not null,
    row_no integer not null,
    lobbyist varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- One row per client id of the search listing whose profile redirects to the login page instead of
-- opening: `location` is the redirect's `Location` header, all the answer holds.
create table lake.raw.orcl.rcl.client_profile_withheld (
    id varchar not null,
    location varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- The Registrar's statements of accounts on GOV.UK (the cache's `accounts/`). JSON is typed as
-- sent and unparsed (a string varchar, a time its text, an integer bigint), each key a column in
-- the order sent. A nested value with no fixed shape is `json`: its text as sent, keys in order.

-- One row per response of GOV.UK's search API (`/api/search.json`), the list of statements.
-- `es_score` and the three empty values are typed by guess.
create table lake.raw.orcl.rcl.accounts_search (
    results struct(
        link varchar,
        title varchar,
        "index" varchar,
        es_score double,
        _id varchar,
        elasticsearch_type varchar,
        document_type varchar
    )[] not null,
    total bigint not null,
    start bigint not null,
    aggregates json not null,
    suggested_queries json not null,
    suggested_autocomplete json not null,
    es_cluster varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- One row per statement: its content item (`/api/content<base_path>`). The three columns null on
-- every item (`analytics_identifier`, `publishing_scheduled_at`, `scheduled_publishing_delay_seconds`)
-- are typed by guess.
create table lake.raw.orcl.rcl.accounts_content (
    analytics_identifier varchar,
    base_path varchar not null,
    content_id varchar not null,
    description varchar not null,
    details json not null,
    document_type varchar not null,
    first_published_at varchar not null,
    links json not null,
    locale varchar not null,
    phase varchar not null,
    public_updated_at varchar not null,
    publishing_app varchar not null,
    publishing_request_id varchar not null,
    publishing_scheduled_at varchar,
    rendering_app varchar not null,
    scheduled_publishing_delay_seconds bigint,
    schema_name varchar not null,
    title varchar not null,
    updated_at varchar not null,
    withdrawn_notice json not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- One row per attached PDF fetched (`assets.publishing.service.gov.uk/media/<id>/<filename>`):
-- `id` is the asset id of its URL, the `asset_manager_id` of an attachment in
-- accounts_content.details, and `content` the body byte for byte. 12 PDFs, 11.5 MB, are one parquet
-- file; a published file may not pass 25 MiB (docs/dev/lake-patterns.md).
create table lake.raw.orcl.rcl.accounts_media (
    id varchar not null,
    content blob not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.raw.orcl.rcl.annual_returns_downloads is
'Find the register''s bulk files: every link of its index page

One row per link, 2015 to now: a year''s register or a quarter''s returns
register is the year''s heading, download the link text, href the file
2015 to 2022 are .xlsx on the main site, which refuses us: not collected
From 2023 the files are the quarter and yearly_report tables';

comment on table lake.raw.orcl.rcl.quarter is
'Who lobbied for whom, by quarter, from the bulk CSVs

One row per consultancy and client of a quarter''s returns, as text
filename names the quarter (Quarter One 2023); 2023 Q1 to 2026 Q1
Names only: no ids, and a nil return leaves no row
Some files are near empty and rows repeat: public_profile_clients is fuller';

comment on table lake.raw.orcl.rcl.yearly_report is
'Registrants of a past year, from the yearly bulk CSVs

One row per registrant in a year''s file (filename: 2023 yearly report)
name, type (Company, Partnership, Individual, Other) and created_date
created_date is text with no zone and is not the date of registration
The register when the file was made, not at year end: 2024 stops in November';

comment on table lake.raw.orcl.rcl.currentregister is
'Registrants now, from the live register CSV

One row per current registrant: name, type and created_date as text
Generated on request, so it is the register at dd_as_at_date
Leavers are absent: search_lobbyists and public_profile keep them
created_date has no zone and is not public_profile.registered_since';

comment on table lake.raw.orcl.rcl.search is
'Check a search crawl page by page: each page''s counter

One row per page of the lobbyists or clients listing, 50 rows a page
displaying counts rows the page does not draw: 317 against 316 drawn
The page''s rows are in search_lobbyists or search_clients, on page_no';

comment on table lake.raw.orcl.rcl.search_lobbyists is
'Every registrant the register lists, with its profile id

One row per row of the lobbyists search listing, in the server''s order
id opens public_profile; deactivated marks a registrant that has ceased
The only list of leavers: currentregister has current registrants only';

comment on table lake.raw.orcl.rcl.search_clients is
'Every client the register lists, with its profile id

One row per row of the clients search listing, in the server''s order
id opens client_profile, or client_profile_withheld where it is refused
funded_by is set for an all-party group or similar body
Two ids can share one name; the CSVs have names only';

comment on table lake.raw.orcl.rcl.public_profile is
'A registrant''s entry: address, company number, conduct code

One row per lobbyist profile (id), current details only, as text
company_number is the key to Companies House; pad it to 8 characters
ceased dates a leaver; registered_since and ceased read 21 October 2016
Officers, returns and clients are the public_profile_ tables, on id';

comment on table lake.raw.orcl.rcl.public_profile_officers is
'Directors, partners or executives of each registrant

One row per person and role a lobbyist profile lists, every page
role is as typed (Parner, ManagingPartner) and blank on a few rows
Pairs repeat within a profile: id, page_no and row_no are the key';

comment on table lake.raw.orcl.rcl.public_profile_returns is
'Every quarterly return a registrant has filed, nil ones too

One row per client list on a lobbyist profile: quarters 2015 Q1 to now
statement is set for a nil return, displaying counts a list''s clients
list_no 0 is the current list; a quarter can appear twice, so key on it
Clients are in public_profile_clients, on id and list_no';

comment on table lake.raw.orcl.rcl.public_profile_clients is
'Who lobbied for whom, each quarter since 2015, by profile

One row per client in a client list of a lobbyist profile
Join public_profile_returns on id and list_no for the quarter
Fuller than the quarter CSVs: 2015 on, with funders of all-party groups
Names are as the register shows them now; clients carry no id';

comment on table lake.raw.orcl.rcl.client_profile is
'A client''s page: its name, funders and the Registrar''s note

One row per client profile (id) that opens; 75 more are withheld
funded_by keeps the line breaks the search listing flattens
The quarters and lobbyists are the client_profile_ tables, on id';

comment on table lake.raw.orcl.rcl.client_profile_quarters is
'The quarters each client was lobbied for

One row per quarter a client profile lists, newest first by list_no
displaying counts the quarter''s lobbyists, all drawn on one page
The lobbyists are in client_profile_lobbyists, on id and list_no';

comment on table lake.raw.orcl.rcl.client_profile_lobbyists is
'Which lobbyists each client used, by quarter

One row per lobbyist named in a quarter of a client profile
The mirror of public_profile_clients, keyed by the client''s id
lobbyist is a name with no id: join public_profile on name';

comment on table lake.raw.orcl.rcl.client_profile_withheld is
'Client ids the register lists but will not open

One row per client of search_clients whose profile asks for a login
location is the redirect, all the answer holds
These clients still appear by name in public_profile_clients';

comment on table lake.raw.orcl.rcl.accounts_search is
'The list of the Registrar''s statements of accounts on GOV.UK

One row per search API response; results holds a link and title each
total is the number of corporate reports the office has published
Each statement''s detail is in accounts_content, on results.link';

comment on table lake.raw.orcl.rcl.accounts_content is
'Each statement of accounts: its GOV.UK page and attachments

One row per statement, the content item as sent, times as text
details is json: attachments (url, filename, pages), body, change history
first_published_at dates the statement, updated_at this version
The PDFs are in accounts_media, on the attachment''s asset id';

comment on table lake.raw.orcl.rcl.accounts_media is
'The statements of accounts themselves, as PDF bytes

One row per attached PDF: registrants at 31 March, penalties, checks
content is the file byte for byte; all have a text layer
id is the asset id in the attachment''s url in accounts_content.details
The figures are prose, worded differently each year';

comment on column lake.raw.orcl.rcl.quarter.row_no is
'Place of the row in its file from 1: whole rows repeat and no column is a key';
comment on column lake.raw.orcl.rcl.search.listing is
'Which listing the page is of: lobbyists or clients';
comment on column lake.raw.orcl.rcl.search.displaying is
'The page''s counter as written; its total counts rows the pages do not draw';
comment on column lake.raw.orcl.rcl.search_lobbyists.id is
'Salesforce id in the row''s profile link: public_profile.id';
comment on column lake.raw.orcl.rcl.search_clients.id is
'Salesforce id in the row''s profile link: client_profile.id, or withheld';
comment on column lake.raw.orcl.rcl.public_profile.address_lines is
'Lines after the street as drawn: town, county on some, country, postcode';
comment on column lake.raw.orcl.rcl.public_profile.officers_heading is
'Directors, Partners or Executives: the registrant type; null for an individual';
comment on column lake.raw.orcl.rcl.public_profile_returns.list_no is
'0 for the current list, n for the n-th earlier list: the key with id';
comment on column lake.raw.orcl.rcl.public_profile_returns.statement is
'The nil return''s sentence; null where the list has a counter instead';
comment on column lake.raw.orcl.rcl.public_profile_returns.displaying is
'Counter of the list''s first page, its total the clients; null on a nil return';
comment on column lake.raw.orcl.rcl.public_profile_clients.funded_by is
'Funders of an all-party group or similar body; null on a plain client';
comment on column lake.raw.orcl.rcl.client_profile_quarters.list_no is
'0 for the latest quarter, n for the n-th earlier one: the key with id';
comment on column lake.raw.orcl.rcl.accounts_content.details is
'JSON as sent: attachments, body, change_history and the rest of details';
comment on column lake.raw.orcl.rcl.accounts_content.links is
'JSON as sent: the expanded links (organisations, taxons, translations)';
comment on column lake.raw.orcl.rcl.accounts_media.id is
'Asset id of the PDF''s url: asset_manager_id in accounts_content.details';

-- By filename: a sink replaces one file's rows. Last, as the linter's duckdb dialect stops at the
-- first set partitioned by.
alter table lake.raw.orcl.rcl.quarter set partitioned by (filename);
alter table lake.raw.orcl.rcl.yearly_report set partitioned by (filename);
