-- The clean tables of the Register of Consultant Lobbyists, beside the raw ones of V28: one table per
-- thing the Registrar publishes, so no table blends two accounts of the same quarter.
--   the register's pages: registrants, officers, returns, return_clients
--   its client pages:     clients, client_page_registrants
--   its bulk files:       quarterly_file_clients, register_editions, bulk_files
--   its accounts:         accounts_years, civil_penalties, accounts_documents, accounts_pages
-- registrants also holds the firms only a bulk file names, under an id of ours, so that every
-- registrant_id joins it. Rows come from dd-clean, not from here.
create schema lake.data.orcl;
create schema lake.data.orcl.rcl;
-- zstd, as V28 set it for the raw schema: names repeat down every table. Before the creates.
call lake.set_option('parquet_compression', 'zstd', schema => 'data.orcl.rcl');

-- The register's pages: the entry, its officers, its returns, the clients a return names.

create table lake.data.orcl.rcl.registrants (
    registrant_id varchar not null,
    registrant_name varchar not null,
    status varchar not null,
    registrant_type varchar,
    registered_since date,
    ceased_on date,
    company_number varchar,
    company_number_as_typed varchar,
    alternative_trading_names varchar,
    address varchar,
    town varchar,
    postcode varchar,
    country varchar,
    website varchar,
    code_of_conduct_declared boolean,
    code_of_conduct_named varchar,
    code_of_conduct_details varchar,
    notes varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on column lake.data.orcl.rcl.registrants.registrant_id is
'Key: the id in the profile''s url, case-sensitive; files:<name> is an id of ours';
comment on column lake.data.orcl.rcl.registrants.registrant_name is
'Name now, or in the latest file for no_profile; former ones: register_editions';
comment on column lake.data.orcl.rcl.registrants.status is
'current; ceased; no_profile = named in the bulk files, with no profile page';
comment on column lake.data.orcl.rcl.registrants.registrant_type is
'Company, Partnership, Individual or Other as declared; null if no file says';
comment on column lake.data.orcl.rcl.registrants.registered_since is
'Entry date the Registrar holds; can be backdated and hides gaps: see notes';
comment on column lake.data.orcl.rcl.registrants.ceased_on is
'Day it stopped being a consultant lobbyist; can lie ahead; null = none stated';
comment on column lake.data.orcl.rcl.registrants.company_number is
'Joins Companies House, zeros restored; self-declared, so compare the names too';
comment on column lake.data.orcl.rcl.registrants.company_number_as_typed is
'As on the page, maybe short of zeros or no such number; partnerships owe none';
comment on column lake.data.orcl.rcl.registrants.alternative_trading_names is
'Free text, not a list of aliases: holds parents, former names, even an address';
comment on column lake.data.orcl.rcl.registrants.address is
'As printed, a line each; registered office, main office or an individual''s home';
comment on column lake.data.orcl.rcl.registrants.town is
'First line after the street as typed, so its case varies; null where left blank';
comment on column lake.data.orcl.rcl.registrants.postcode is
'Postcode, its space and capitals restored if UK or Irish; null where blank';
comment on column lake.data.orcl.rcl.registrants.country is
'UK nations and spellings read United Kingdom, others as typed; null where blank';
comment on column lake.data.orcl.rcl.registrants.website is
'As typed, not always a working address; null says only that none was given';
comment on column lake.data.orcl.rcl.registrants.code_of_conduct_declared is
'True = undertakes to follow a code the Registrar accepts; false is lawful';
comment on column lake.data.orcl.rcl.registrants.code_of_conduct_named is
'The code its tick-box sentence names; if null, see code_of_conduct_details';
comment on column lake.data.orcl.rcl.registrants.code_of_conduct_details is
'Where the code can be read, mostly a link; can be null though one is declared';
comment on column lake.data.orcl.rcl.registrants.notes is
'The Registrar''s remarks: gaps, renames, corrected returns; no complete log';
comment on column lake.data.orcl.rcl.registrants.dd_effective_date is
'UTC date of dd_as_at_date: an entry does not say when its details last changed';
comment on column lake.data.orcl.rcl.registrants.dd_as_at_date is
'When the profile was served; for no_profile, when the latest file naming it was';
comment on column lake.data.orcl.rcl.registrants.dd_sourced_at is
'Start of the crawl that fetched the profile or file';
comment on table lake.data.orcl.rcl.registrants is
'Look up a lobbying firm: its register entry as it reads now

One row per register entry, not per company: a firm that rejoins can have two
Filter status = ''current'' for today; officers and returns join on registrant_id
Most firms gone before 2023 have no row: absence is not "never registered"
no_profile = only bulk files name it, not that the Registrar removed the entry
Its id is ours, files:<name>, and what only a profile states is null';

create table lake.data.orcl.rcl.officers (
    registrant_id varchar not null,
    registrant_name varchar not null,
    line_no integer not null,
    officer_name varchar not null,
    officer_role varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on column lake.data.orcl.rcl.officers.registrant_id is
'No row = no officer listed, as for individuals, or an entry with no profile';
comment on column lake.data.orcl.rcl.officers.registrant_name is
'The entry''s name now, so the list reads without a join';
comment on column lake.data.orcl.rcl.officers.line_no is
'Place in the entry''s list from 1: tells apart repeated name and role pairs';
comment on column lake.data.orcl.rcl.officers.officer_name is
'As typed: some firms write surname first, and some letters are lost at source';
comment on column lake.data.orcl.rcl.officers.officer_role is
'As typed, so group with care (Parner, ManagingPartner); null where left blank';
comment on column lake.data.orcl.rcl.officers.dd_effective_date is
'UTC date of dd_as_at_date: the list states no date';
comment on column lake.data.orcl.rcl.officers.dd_as_at_date is
'When the page of the list was served, seconds apart within a long list';
comment on column lake.data.orcl.rcl.officers.dd_sourced_at is
'Start of the crawl that fetched the list';
comment on table lake.data.orcl.rcl.officers is
'See who each firm names as directors or partners now

One row per line of an entry''s list of directors, partners or executives
Not the people who lobby: the register does not name them
Today''s list with no dates: it cannot say who was there in a past quarter
A few big partnerships fill most lines, so counts measure legal form
A person repeats per role and namesakes occur: line_no completes the key';

create table lake.data.orcl.rcl.returns (
    registrant_id varchar not null,
    registrant_name varchar not null,
    quarter_start date not null,
    year smallint not null,
    quarter tinyint not null,
    return_no integer not null,
    outcome varchar not null,
    clients_named integer not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on column lake.data.orcl.rcl.returns.registrant_id is
'The entry that filed; joins registrants, where a new entry may have no return';
comment on column lake.data.orcl.rcl.returns.registrant_name is
'Name now, also on old returns: the site rewrites it, so no evidence of the past';
comment on column lake.data.orcl.rcl.returns.quarter_start is
'First day of the quarter declared for, not of filing; filing dates are unknown';
comment on column lake.data.orcl.rcl.returns.year is
'Calendar year of the quarter; sort and compare on quarter_start';
comment on column lake.data.orcl.rcl.returns.quarter is
'Calendar quarter, 1 to 4; a first return is often for the one before joining';
comment on column lake.data.orcl.rcl.returns.return_no is
'1, or its place on the page where a quarter shows twice; one may be misdated';
comment on column lake.data.orcl.rcl.returns.outcome is
'clients; nil = says no contact met the legal definition; blank = shows neither';
comment on column lake.data.orcl.rcl.returns.clients_named is
'Distinct client_name on the return; not volume of lobbying; 0 if nil or blank';
comment on column lake.data.orcl.rcl.returns.dd_effective_date is
'First day after the quarter: returns fall due 2 weeks on; group by quarter_start';
comment on column lake.data.orcl.rcl.returns.dd_as_at_date is
'When the page showing the return was served; returns are amended with no date';
comment on column lake.data.orcl.rcl.returns.dd_sourced_at is
'Start of the crawl that fetched the return';
comment on table lake.data.orcl.rcl.returns is
'See which firms filed each quarter, with clients or nil

One row per quarterly return on a lobbyist profile, 2015 Q1 on, as amended
No row is not a nil: late, unpaid, not registered, or never published
2023 Q2 is on no profile; its few traces are in quarterly_file_clients
Firms with no profile are missing: accounts_years has the full head count
The clients are return_clients, on registrant_id, quarter_start, return_no';

create table lake.data.orcl.rcl.return_clients (
    registrant_id varchar not null,
    registrant_name varchar not null,
    quarter_start date not null,
    year smallint not null,
    quarter tinyint not null,
    return_no integer not null,
    client_name varchar not null,
    client_name_as_listed varchar not null,
    client_id varchar,
    funders_shown boolean not null,
    funded_by varchar,
    times_listed integer not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on column lake.data.orcl.rcl.return_clients.registrant_id is
'The firm that declared the client; joins returns and registrants';
comment on column lake.data.orcl.rcl.return_clients.registrant_name is
'Entry''s name now, also on old rows; LEWIS holds returns Instinctif made';
comment on column lake.data.orcl.rcl.return_clients.quarter_start is
'First day of the quarter declared for, not of the lobbying or the filing';
comment on column lake.data.orcl.rcl.return_clients.year is
'Calendar year; a client of four quarters is four rows, so count distinct names';
comment on column lake.data.orcl.rcl.return_clients.quarter is
'Calendar quarter, 1 to 4';
comment on column lake.data.orcl.rcl.return_clients.return_no is
'With firm and quarter names the return; 2 only where a quarter is shown twice';
comment on column lake.data.orcl.rcl.return_clients.client_name is
'One spelling whatever the case or spacing: count and join on it; may be a group';
comment on column lake.data.orcl.rcl.return_clients.client_name_as_listed is
'As the return spells it; the first line''s where lines of one client_name merged';
comment on column lake.data.orcl.rcl.return_clients.client_id is
'Client record of this name, joins clients; null where no single record bears it';
comment on column lake.data.orcl.rcl.return_clients.funders_shown is
'True = the page draws a Funded by block; mostly for APPGs, but no APPG flag';
comment on column lake.data.orcl.rcl.return_clients.funded_by is
'As typed, maybe not as at the quarter; may say No funders; null is not unfunded';
comment on column lake.data.orcl.rcl.return_clients.times_listed is
'Lines the return gives this client; over 1 is a repeat, no sign of more lobbying';
comment on column lake.data.orcl.rcl.return_clients.dd_effective_date is
'First day after the quarter, the same as on its return';
comment on column lake.data.orcl.rcl.return_clients.dd_as_at_date is
'When the page of the list was served; the latest where a repeat spans two';
comment on column lake.data.orcl.rcl.return_clients.dd_sourced_at is
'Start of the crawl that fetched the list';
comment on table lake.data.orcl.rcl.return_clients is
'Who lobbied for whom, each quarter since 2015: start here

One row per client named on a return, as the register shows it today
A row means lobbied for, or paid to lobby for; not whom, when or how much
Firms that left before 2025 are mostly missing, all years: growth is too steep
quarterly_file_clients has a few of them from 2023: leave it out of a trend
2023 Q2 is on no profile; the 2017 Q3 jump is mostly one firm, Policy Connect';

-- The register's client pages.

create table lake.data.orcl.rcl.clients (
    client_id varchar not null,
    client_name varchar not null,
    client_name_as_listed varchar not null,
    page_withheld boolean not null,
    funders_shown boolean not null,
    funded_by varchar,
    notes varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on column lake.data.orcl.rcl.clients.client_id is
'Key: the id in the client page''s url, case-sensitive; no meaning elsewhere';
comment on column lake.data.orcl.rcl.clients.client_name is
'Joins client_name elsewhere; two records can share one, so prefer client_id';
comment on column lake.data.orcl.rcl.clients.client_name_as_listed is
'The record''s own spelling now, hidden characters included';
comment on column lake.data.orcl.rcl.clients.page_withheld is
'True = its page asks for a login, cause unknown; name and id are still public';
comment on column lake.data.orcl.rcl.clients.funders_shown is
'True = a Funded by block is drawn, even an empty one; not an APPG flag';
comment on column lake.data.orcl.rcl.clients.funded_by is
'Funders on the page today; return_clients has the text each return shows now';
comment on column lake.data.orcl.rcl.clients.notes is
'The Registrar''s remark on the record, such as a client credited to a wrong firm';
comment on column lake.data.orcl.rcl.clients.dd_effective_date is
'UTC date of dd_as_at_date: a client page states no date';
comment on column lake.data.orcl.rcl.clients.dd_as_at_date is
'When the client''s page was served, or the listing''s for a withheld one';
comment on column lake.data.orcl.rcl.clients.dd_sourced_at is
'Start of the crawl that fetched the page';
comment on table lake.data.orcl.rcl.clients is
'Look up a client record: its id, name and funders today

One row per client the register''s search lists; it announces more than it lists
A record, not an organisation: Bayer, Bayer PLC and Bayer UK are three
Some names on returns have no record here, so do not inner join to it
Which firms acted for a client is client_page_registrants, on client_id
All-party groups (APPGs) and coalitions are clients too, funders beside them';

create table lake.data.orcl.rcl.client_page_registrants (
    client_id varchar not null,
    client_name varchar not null,
    quarter_start date not null,
    year smallint not null,
    quarter tinyint not null,
    registrant_id varchar not null,
    registrant_name varchar not null,
    return_shows varchar not null,
    times_listed integer not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on column lake.data.orcl.rcl.client_page_registrants.client_id is
'The client record; joins clients. Two records can show the same firm and quarter';
comment on column lake.data.orcl.rcl.client_page_registrants.client_name is
'The record''s client_name in clients, so the list reads without a join';
comment on column lake.data.orcl.rcl.client_page_registrants.quarter_start is
'First day of the quarter the page lists; 2023 Q2 is on no page';
comment on column lake.data.orcl.rcl.client_page_registrants.year is
'Calendar year of the quarter; sort and compare on quarter_start';
comment on column lake.data.orcl.rcl.client_page_registrants.quarter is
'Calendar quarter, 1 to 4';
comment on column lake.data.orcl.rcl.client_page_registrants.registrant_id is
'The firm, found by the name the page gives: it is one entry''s name now';
comment on column lake.data.orcl.rcl.client_page_registrants.registrant_name is
'The firm''s name now, as the page prints it on old quarters too';
comment on column lake.data.orcl.rcl.client_page_registrants.return_shows is
'What the firm''s return shows: this_client, other_clients, nil, blank, no_return';
comment on column lake.data.orcl.rcl.client_page_registrants.times_listed is
'Lines the page gives this firm; over 1 is a repeat, no sign of more lobbying';
comment on column lake.data.orcl.rcl.client_page_registrants.dd_effective_date is
'First day after the quarter, the same rule as returns';
comment on column lake.data.orcl.rcl.client_page_registrants.dd_as_at_date is
'When the client''s page was served; one value for all its quarters';
comment on column lake.data.orcl.rcl.client_page_registrants.dd_sourced_at is
'Start of the crawl that fetched the page';
comment on table lake.data.orcl.rcl.client_page_registrants is
'Which firms a client''s own page names, quarter by quarter

One row per client record, quarter and firm its page names
The same declarations as return_clients seen from the client: never add the two
Follow one client by id here; return_clients is the fuller list
other_clients = its return has clients, none under this name: often a respelling
nil = its return says nil, yet this page names the firm for that quarter';

-- The Registrar's bulk files.

create table lake.data.orcl.rcl.quarterly_file_clients (
    quarter_start date not null,
    year smallint not null,
    quarter tinyint not null,
    name_in_file varchar not null,
    registrant_id varchar not null,
    registrant_match varchar not null,
    client_name varchar not null,
    client_name_as_listed varchar not null,
    client_id varchar,
    return_shows varchar not null,
    partial_file boolean not null,
    times_listed integer not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on column lake.data.orcl.rcl.quarterly_file_clients.quarter_start is
'First day of the quarter in the file''s name';
comment on column lake.data.orcl.rcl.quarterly_file_clients.year is
'Calendar year in the file''s name; sort and compare on quarter_start';
comment on column lake.data.orcl.rcl.quarterly_file_clients.quarter is
'Calendar quarter in the file''s name, 1 to 4';
comment on column lake.data.orcl.rcl.quarterly_file_clients.name_in_file is
'The firm as the file names it, maybe a former name; Test CMS is a test row';
comment on column lake.data.orcl.rcl.quarterly_file_clients.registrant_id is
'The entry now, maybe passed on (Instinctif to LEWIS); files:<name> = no profile';
comment on column lake.data.orcl.rcl.quarterly_file_clients.registrant_match is
'By name, record (its other name), registration_date, settled (by hand) or none';
comment on column lake.data.orcl.rcl.quarterly_file_clients.client_name is
'One spelling whatever the case or spacing: count and join on it; may be a group';
comment on column lake.data.orcl.rcl.quarterly_file_clients.client_name_as_listed is
'As the file spells it; the first line''s where lines of one client_name merged';
comment on column lake.data.orcl.rcl.quarterly_file_clients.client_id is
'Client record of this name, joins clients; null where no single record bears it';
comment on column lake.data.orcl.rcl.quarterly_file_clients.return_shows is
'this_client, other_clients (often respelt), nil, blank, no_return or no_profile';
comment on column lake.data.orcl.rcl.quarterly_file_clients.partial_file is
'True = under half the firms profiles show then, or in a fuller quarter before';
comment on column lake.data.orcl.rcl.quarterly_file_clients.times_listed is
'Lines of the file with this pair; over 1 is a repeat, no sign of more lobbying';
comment on column lake.data.orcl.rcl.quarterly_file_clients.dd_effective_date is
'First day after the quarter, the same rule as returns';
comment on column lake.data.orcl.rcl.quarterly_file_clients.dd_as_at_date is
'When the file was downloaded: the host states no date, so not its export';
comment on column lake.data.orcl.rcl.quarterly_file_clients.dd_sourced_at is
'Start of the crawl that fetched the file';
comment on table lake.data.orcl.rcl.quarterly_file_clients is
'Returns as the quarterly CSVs give them, lost firms too

One row per firm and client of a file, 2023 Q1 on; the files hold no nil returns
Another version of return_clients, not more of it: never add the two whole
Add only no_return and no_profile rows: the returns that no profile shows
Files start in 2023, so that sum steps up there: for trends, return_clients only
Filter out partial_file before any count: those files are fragments';

create table lake.data.orcl.rcl.register_editions (
    edition varchar not null,
    register_year smallint not null,
    registrant_name varchar not null,
    registrant_type varchar not null,
    record_created_at timestamp not null,
    registrant_id varchar not null,
    registrant_match varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on column lake.data.orcl.rcl.register_editions.edition is
'The file''s name; filter to one, or a firm is counted once per file';
comment on column lake.data.orcl.rcl.register_editions.register_year is
'Year in the file''s name; the file itself can be made in the next one';
comment on column lake.data.orcl.rcl.register_editions.registrant_name is
'Name when the file was made; the same name can be another firm in another file';
comment on column lake.data.orcl.rcl.register_editions.registrant_type is
'Company, Partnership, Individual or Other as declared; not the legal form';
comment on column lake.data.orcl.rcl.register_editions.record_created_at is
'Marks one record across files and renames; not its registration; zone unstated';
comment on column lake.data.orcl.rcl.register_editions.registrant_id is
'The entry this record is; joins registrants; files:<name> if it has no profile';
comment on column lake.data.orcl.rcl.register_editions.registrant_match is
'By name, record (its other name), registration_date, settled (by hand) or none';
comment on column lake.data.orcl.rcl.register_editions.dd_effective_date is
'Month of the newest entry in a yearly file; the crawl day for the current one';
comment on column lake.data.orcl.rcl.register_editions.dd_as_at_date is
'When the file was downloaded; a yearly file''s own date is unknown';
comment on column lake.data.orcl.rcl.register_editions.dd_sourced_at is
'Start of the crawl that fetched the file';
comment on table lake.data.orcl.rcl.register_editions is
'Who was on the register in each file, under its name then

One row per registrant of a register file: the yearly ones and the current one
Pick one edition before counting: a firm is in every one it was listed in
An edition is the register when made, not everyone who was on it that year
Two names on one record: a rename, or it passed on, as from Instinctif to LEWIS
Official head counts at each 31 March are in accounts_years';

create table lake.data.orcl.rcl.bulk_files (
    file_name varchar not null,
    register_year smallint not null,
    quarter_start date,
    contents varchar not null,
    url varchar not null,
    file_version_id varchar,
    rows_held bigint not null,
    registrants_in_file bigint,
    registrants_with_clients bigint,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on column lake.data.orcl.rcl.bulk_files.file_name is
'Key; equals edition in register_editions, and names a quarter otherwise';
comment on column lake.data.orcl.rcl.bulk_files.register_year is
'The year heading the link sits under';
comment on column lake.data.orcl.rcl.bulk_files.quarter_start is
'First day of the quarter covered; null for a whole-year file';
comment on column lake.data.orcl.rcl.bulk_files.contents is
'clients = firm and client pairs of a quarter; registrants = firms of a year';
comment on column lake.data.orcl.rcl.bulk_files.url is
'Where the Registrar published it; the 2015 to 2022 links refuse downloads';
comment on column lake.data.orcl.rcl.bulk_files.file_version_id is
'File host''s id of this upload, probably new if replaced; null on older links';
comment on column lake.data.orcl.rcl.bulk_files.rows_held is
'Data rows in the lake; 0 = not collected, no sign that the file is empty';
comment on column lake.data.orcl.rcl.bulk_files.registrants_in_file is
'Distinct firm names in the file; null where the file is not held';
comment on column lake.data.orcl.rcl.bulk_files.registrants_with_clients is
'Firms whose profile names clients then, 0 for 2023 Q2; null for a year''s file';
comment on column lake.data.orcl.rcl.bulk_files.dd_effective_date is
'UTC date of dd_as_at_date: the index dates no file';
comment on column lake.data.orcl.rcl.bulk_files.dd_as_at_date is
'When the index page was served; not when a file was uploaded';
comment on column lake.data.orcl.rcl.bulk_files.dd_sourced_at is
'Start of the crawl that fetched the index';
comment on table lake.data.orcl.rcl.bulk_files is
'Check which of the register''s bulk files exist and how full

One row per file the register''s index links, 2015 to now
rows_held 0 marks a file not collected, as the workbooks of 2015 to 2022
Held files are in quarterly_file_clients and register_editions
Few registrants_in_file is a fragment: partial_file in quarterly_file_clients
The current register is no bulk file: it is generated on request';

-- The Registrar's statements of accounts.

create table lake.data.orcl.rcl.accounts_years (
    financial_year varchar not null,
    year_end date not null,
    stated_in varchar not null,
    registrants bigint not null,
    notices_of_intention bigint,
    information_notices bigint,
    investigations_concluded bigint,
    investigations_active bigint,
    penalties_issued bigint,
    penalties_collected_gbp bigint not null,
    penalties_owed_gbp bigint,
    annual_registration_fee_gbp bigint not null,
    quarterly_return_fee_gbp double not null,
    fee_income_gbp bigint not null,
    fee_income_restated_gbp bigint,
    fee_receipts_gbp bigint not null,
    operating_cost_gbp bigint not null,
    operating_cost_restated_gbp bigint,
    compliance_cost_gbp bigint,
    fees_deferred_gbp bigint,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on column lake.data.orcl.rcl.accounts_years.financial_year is
'Year from 1 April, as 2024-25; 2014-15 starts on 23 May 2014';
comment on column lake.data.orcl.rcl.accounts_years.year_end is
'31 March, the date registrants is counted at';
comment on column lake.data.orcl.rcl.accounts_years.stated_in is
'Its main source: its own statement, or the next year''s where that is not online';
comment on column lake.data.orcl.rcl.accounts_years.registrants is
'On the register at year_end; 2016-17''s 123 rests on an ambiguous sentence';
comment on column lake.data.orcl.rcl.accounts_years.notices_of_intention is
'Notices proposing a civil penalty, the step before one; most led to one';
comment on column lake.data.orcl.rcl.accounts_years.information_notices is
'Formal demands for facts, not findings; 2025-26 includes one later cancelled';
comment on column lake.data.orcl.rcl.accounts_years.investigations_concluded is
'Its own series, worded conducted, then concluded, then findings published';
comment on column lake.data.orcl.rcl.accounts_years.investigations_active is
'Begun or continued in the year, so a case can be in two years: never sum';
comment on column lake.data.orcl.rcl.accounts_years.penalties_issued is
'Only where a statement gives a count; civil_penalties has the named ones';
comment on column lake.data.orcl.rcl.accounts_years.penalties_collected_gbp is
'Cash received in the year, some for older penalties; not penalties imposed';
comment on column lake.data.orcl.rcl.accounts_years.penalties_owed_gbp is
'Unpaid at year_end; can be in the next year''s penalties_collected_gbp too';
comment on column lake.data.orcl.rcl.accounts_years.annual_registration_fee_gbp is
'Full charge for the calendar year year_end falls in; less in a firm''s first year';
comment on column lake.data.orcl.rcl.accounts_years.quarterly_return_fee_gbp is
'Charge for each quarterly return in that year, on top of the annual one';
comment on column lake.data.orcl.rcl.accounts_years.fee_income_gbp is
'Earned, first stated; trends: coalesce(fee_income_restated_gbp, fee_income_gbp)';
comment on column lake.data.orcl.rcl.accounts_years.fee_income_restated_gbp is
'Restated by the next statement on the basis later years use; null if it was not';
comment on column lake.data.orcl.rcl.accounts_years.fee_receipts_gbp is
'Fees banked in the year (cash), mostly for the calendar year that began in it';
comment on column lake.data.orcl.rcl.accounts_years.operating_cost_gbp is
'Total cost of the office as first stated; fee income covers only part of it';
comment on column lake.data.orcl.rcl.accounts_years.operating_cost_restated_gbp is
'As the next statement restated it; null where it did not';
comment on column lake.data.orcl.rcl.accounts_years.compliance_cost_gbp is
'Part of operating cost spent on compliance and enforcement';
comment on column lake.data.orcl.rcl.accounts_years.fees_deferred_gbp is
'Fees banked for the months after year_end';
comment on column lake.data.orcl.rcl.accounts_years.dd_effective_date is
'Day GOV.UK published the stated_in statement: 2020-21''s came 15 months late';
comment on column lake.data.orcl.rcl.accounts_years.dd_as_at_date is
'Last-Modified of the stated_in statement''s PDF';
comment on column lake.data.orcl.rcl.accounts_years.dd_sourced_at is
'Start of the crawl that fetched the PDF';
comment on table lake.data.orcl.rcl.accounts_years is
'Registrants, notices, penalties and fees, official by year

One row per financial year to 31 March, from the statements of accounts
registrants is the head count at 31 March, and before 2023 the only full one
Read by hand from prose and tables; the build finds each number on its page
Null = no statement gives the figure; a dash, nil or "there were no" is 0
Do not add notices, investigations and penalties: one case can be in all';

create table lake.data.orcl.rcl.civil_penalties (
    financial_year varchar not null,
    firm_name varchar not null,
    registrant_id varchar,
    registrant_match varchar not null,
    issued_on date not null,
    amount_gbp bigint,
    reason varchar not null,
    return_quarter_start date,
    page_no integer not null,
    quote varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on column lake.data.orcl.rcl.civil_penalties.financial_year is
'Year of the statement that names the penalty; joins accounts_pages';
comment on column lake.data.orcl.rcl.civil_penalties.firm_name is
'As the statement names it, which can be a short or former name';
comment on column lake.data.orcl.rcl.civil_penalties.registrant_id is
'The entry of that name, joins registrants; null where no entry''s name fits';
comment on column lake.data.orcl.rcl.civil_penalties.registrant_match is
'By name, record (its other name), settled (by hand), short_name (less Ltd), none';
comment on column lake.data.orcl.rcl.civil_penalties.issued_on is
'Day of the penalty notice; with firm_name the key';
comment on column lake.data.orcl.rcl.civil_penalties.amount_gbp is
'Penalty in pounds, at most 7,500 by law; null where the statement gives none';
comment on column lake.data.orcl.rcl.civil_penalties.reason is
'Why, in short; quote has the statement''s words';
comment on column lake.data.orcl.rcl.civil_penalties.return_quarter_start is
'Quarter of the missing or incomplete return; null if the fault is no one return';
comment on column lake.data.orcl.rcl.civil_penalties.page_no is
'PDF page, not the printed number; joins accounts_pages with financial_year';
comment on column lake.data.orcl.rcl.civil_penalties.quote is
'The sentence that says so, to cite or to check';
comment on column lake.data.orcl.rcl.civil_penalties.dd_effective_date is
'Day GOV.UK published the statement, not the day of the penalty';
comment on column lake.data.orcl.rcl.civil_penalties.dd_as_at_date is
'Last-Modified of the statement''s PDF';
comment on column lake.data.orcl.rcl.civil_penalties.dd_sourced_at is
'Start of the crawl that fetched the PDF';
comment on table lake.data.orcl.rcl.civil_penalties is
'Firms fined by the Registrar, where a statement names them

One row per penalty a statement of accounts names, the first in December 2015
Not all penalties: from 2020-21 on, statements stop naming the firms
Read by hand; quote is the statement''s sentence, checked against its page
registrant_id is null where no entry has the name: gone, or here under another
accounts_years has pounds collected and owed by year, not pounds imposed';

create table lake.data.orcl.rcl.accounts_documents (
    financial_year varchar not null,
    document_format varchar not null,
    document_title varchar not null,
    url varchar not null,
    asset_id varchar,
    file_name varchar,
    file_bytes bigint,
    pages integer,
    commons_paper_number varchar,
    commons_session varchar,
    isbn varchar,
    unique_reference varchar,
    accessible boolean,
    text_held boolean not null,
    statement_title varchar not null,
    statement_url varchar not null,
    statement_description varchar not null,
    statement_body varchar not null,
    statement_content_id varchar not null,
    covers_from date not null,
    covers_to date not null,
    published_at timestamptz not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on column lake.data.orcl.rcl.accounts_documents.financial_year is
'Year the statement covers; joins accounts_years and accounts_pages';
comment on column lake.data.orcl.rcl.accounts_documents.document_format is
'pdf, html or ods; one statement can have two pdfs of the same words';
comment on column lake.data.orcl.rcl.accounts_documents.document_title is
'Title of the attachment, which tells web from print version';
comment on column lake.data.orcl.rcl.accounts_documents.url is
'Key: opens the document itself';
comment on column lake.data.orcl.rcl.accounts_documents.asset_id is
'File id, equal to raw accounts_media.id for a PDF; null for a web page';
comment on column lake.data.orcl.rcl.accounts_documents.file_name is
'Name of the file; null for a web page';
comment on column lake.data.orcl.rcl.accounts_documents.file_bytes is
'Size of the file; null for a web page';
comment on column lake.data.orcl.rcl.accounts_documents.pages is
'Pages of the PDF, blanks included; null for other formats';
comment on column lake.data.orcl.rcl.accounts_documents.commons_paper_number is
'HC number, from the PDF''s cover where GOV.UK leaves it out; null if unstated';
comment on column lake.data.orcl.rcl.accounts_documents.commons_session is
'Session as GOV.UK prints it beside the number, maybe wrong; null where absent';
comment on column lake.data.orcl.rcl.accounts_documents.isbn is
'13 digits, from the PDF where GOV.UK leaves it out; null if neither has one';
comment on column lake.data.orcl.rcl.accounts_documents.unique_reference is
'Publisher''s print reference; null on most';
comment on column lake.data.orcl.rcl.accounts_documents.accessible is
'GOV.UK''s flag that a file suits assistive technology; null for a web page';
comment on column lake.data.orcl.rcl.accounts_documents.text_held is
'True for the one PDF a year whose text is in accounts_pages';
comment on column lake.data.orcl.rcl.accounts_documents.statement_title is
'Title of the GOV.UK page the document hangs on';
comment on column lake.data.orcl.rcl.accounts_documents.statement_url is
'That page; count distinct on it to count statements';
comment on column lake.data.orcl.rcl.accounts_documents.statement_description is
'That page''s one-sentence summary';
comment on column lake.data.orcl.rcl.accounts_documents.statement_body is
'That page''s text as HTML; the early ones give the exact dates covered';
comment on column lake.data.orcl.rcl.accounts_documents.statement_content_id is
'GOV.UK''s id for that page, not the attachment''s or the file''s';
comment on column lake.data.orcl.rcl.accounts_documents.covers_from is
'First day covered: 23 May 2014 for the first, else 1 April';
comment on column lake.data.orcl.rcl.accounts_documents.covers_to is
'Last day covered, 31 March';
comment on column lake.data.orcl.rcl.accounts_documents.published_at is
'When GOV.UK first published the page, not when the statement was laid';
comment on column lake.data.orcl.rcl.accounts_documents.dd_effective_date is
'UTC date of published_at';
comment on column lake.data.orcl.rcl.accounts_documents.dd_as_at_date is
'GOV.UK''s updated_at: moves when linked pages change, so no sign of a revision';
comment on column lake.data.orcl.rcl.accounts_documents.dd_sourced_at is
'Start of the crawl that fetched the page''s data';
comment on table lake.data.orcl.rcl.accounts_documents is
'Find and cite the Registrar''s statements of accounts

One row per file or web page attached to a statement on GOV.UK
PDF, web page and data file of one year are the same statement: do not add them
No statement for 2016-17 is on GOV.UK
text_held marks the PDF of each year whose words are in accounts_pages
Laid before the Commons: cite by commons_paper_number and financial_year';

create table lake.data.orcl.rcl.accounts_pages (
    financial_year varchar not null,
    page_no integer not null,
    page_text varchar not null,
    asset_id varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on column lake.data.orcl.rcl.accounts_pages.financial_year is
'Year of the statement; joins accounts_documents where text_held';
comment on column lake.data.orcl.rcl.accounts_pages.page_no is
'Page of the PDF, up to 2 above the printed number; blank pages have no row';
comment on column lake.data.orcl.rcl.accounts_pages.page_text is
'Text layer in reading order: search with ilike, quote after a look at the PDF';
comment on column lake.data.orcl.rcl.accounts_pages.asset_id is
'The PDF: raw accounts_media.id, whose bytes the text is from';
comment on column lake.data.orcl.rcl.accounts_pages.dd_effective_date is
'Day GOV.UK published the statement';
comment on column lake.data.orcl.rcl.accounts_pages.dd_as_at_date is
'Last-Modified of the PDF';
comment on column lake.data.orcl.rcl.accounts_pages.dd_sourced_at is
'Start of the crawl that fetched the PDF';
comment on table lake.data.orcl.rcl.accounts_pages is
'Search the words of the statements of accounts, by page

One row per page with text, one PDF a year from 2014-15; 2016-17 is not online
For enforcement, guidance changes and checks that accounts_years leaves out
Table cells lose their columns and footnote marks fuse with numbers
Where a year has a web and a print PDF, only one is here: the words are the same
Layout, logos and signatures are only in the PDF: accounts_documents.url';
