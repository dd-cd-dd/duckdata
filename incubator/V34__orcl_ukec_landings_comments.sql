-- Which rows of raw.orcl.rcl and raw.ukec.pef are current: in each table those of its last
-- crawl, the rule `duckdata.current` applies.

comment on table lake.raw.orcl.rcl.accounts_content is
'Each statement of accounts: its GOV.UK page and attachments

One row per statement, the content item as sent, times as text
details is json: attachments (url, filename, pages), body, change history
first_published_at dates the statement, updated_at this version
The PDFs are in accounts_media, on the attachment''s asset id
Every crawl kept: read only the rows of the last dd_sourced_at';

comment on table lake.raw.orcl.rcl.accounts_media is
'The statements of accounts themselves, as PDF bytes

One row per attached PDF: registrants at 31 March, penalties, checks
content is the file byte for byte; all have a text layer
id is the asset id in the attachment''s url in accounts_content.details
The figures are prose, worded differently each year
Every crawl kept: read only the rows of the last dd_sourced_at';

comment on table lake.raw.orcl.rcl.accounts_search is
'The list of the Registrar''s statements of accounts on GOV.UK

One row per search API response; results holds a link and title each
total is the number of corporate reports the office has published
Each statement''s detail is in accounts_content, on results.link
Every crawl kept: read only the rows of the last dd_sourced_at';

comment on table lake.raw.orcl.rcl.annual_returns_downloads is
'Find the register''s bulk files: every link of its index page

One row per link, 2015 to now: a year''s register or a quarter''s returns
register is the year''s heading, download the link text, href the file
2015 to 2022 are .xlsx on the main site, which refuses us: not collected
From 2023 the files are the quarter and yearly_report tables
Every crawl kept: read only the rows of the last dd_sourced_at';

comment on table lake.raw.orcl.rcl.client_profile is
'A client''s page: its name, funders and the Registrar''s note

One row per client profile (id) that opens; 75 more are withheld
funded_by keeps the line breaks the search listing flattens
The quarters and lobbyists are the client_profile_ tables, on id
Every crawl kept: read only the rows of the last dd_sourced_at';

comment on table lake.raw.orcl.rcl.client_profile_lobbyists is
'Which lobbyists each client used, by quarter

One row per lobbyist named in a quarter of a client profile
The mirror of public_profile_clients, keyed by the client''s id
lobbyist is a name with no id: join public_profile on name
Every crawl kept: read only the rows of the last dd_sourced_at';

comment on table lake.raw.orcl.rcl.client_profile_quarters is
'The quarters each client was lobbied for

One row per quarter a client profile lists, newest first by list_no
displaying counts the quarter''s lobbyists, all drawn on one page
The lobbyists are in client_profile_lobbyists, on id and list_no
Every crawl kept: read only the rows of the last dd_sourced_at';

comment on table lake.raw.orcl.rcl.client_profile_withheld is
'Client ids the register lists but will not open

One row per client of search_clients whose profile asks for a login
location is the redirect, all the answer holds
These clients still appear by name in public_profile_clients
Every crawl kept: read only the rows of the last dd_sourced_at';

comment on table lake.raw.orcl.rcl.currentregister is
'Registrants now, from the live register CSV

One row per current registrant: name, type and created_date as text
Generated on request, so it is the register at dd_as_at_date
Leavers are absent: search_lobbyists and public_profile keep them
created_date has no zone and is not public_profile.registered_since
Every crawl kept: read only the rows of the last dd_sourced_at';

comment on table lake.raw.orcl.rcl.public_profile is
'A registrant''s entry: address, company number, conduct code

One row per lobbyist profile (id), current details only, as text
company_number is the key to Companies House; pad it to 8 characters
ceased dates a leaver; registered_since and ceased read 21 October 2016
Officers, returns and clients are the public_profile_ tables, on id
Every crawl kept: read only the rows of the last dd_sourced_at';

comment on table lake.raw.orcl.rcl.public_profile_clients is
'Who lobbied for whom, each quarter since 2015, by profile

One row per client in a client list of a lobbyist profile
Join public_profile_returns on id and list_no for the quarter
Fuller than the quarter CSVs: 2015 on, with funders of all-party groups
Names are as the register shows them now; clients carry no id
Every crawl kept: read only the rows of the last dd_sourced_at';

comment on table lake.raw.orcl.rcl.public_profile_officers is
'Directors, partners or executives of each registrant

One row per person and role a lobbyist profile lists, every page
role is as typed (Parner, ManagingPartner) and blank on a few rows
Pairs repeat within a profile: id, page_no and row_no are the key
Every crawl kept: read only the rows of the last dd_sourced_at';

comment on table lake.raw.orcl.rcl.public_profile_returns is
'Every quarterly return a registrant has filed, nil ones too

One row per client list on a lobbyist profile: quarters 2015 Q1 to now
statement is set for a nil return, displaying counts a list''s clients
list_no 0 is the current list; a quarter can appear twice, so key on it
Clients are in public_profile_clients, on id and list_no
Every crawl kept: read only the rows of the last dd_sourced_at';

comment on table lake.raw.orcl.rcl.quarter is
'Who lobbied for whom, by quarter, from the bulk CSVs

One row per consultancy and client of a quarter''s returns, as text
filename names the quarter (Quarter One 2023); 2023 Q1 to 2026 Q1
Names only: no ids, and a nil return leaves no row
Some files are near empty and rows repeat: public_profile_clients is fuller
Every crawl kept: read only the rows of the last dd_sourced_at';

comment on table lake.raw.orcl.rcl.search is
'Check a search crawl page by page: each page''s counter

One row per page of the lobbyists or clients listing, 50 rows a page
displaying counts rows the page does not draw: 317 against 316 drawn
The page''s rows are in search_lobbyists or search_clients, on page_no
Every crawl kept: read only the rows of the last dd_sourced_at';

comment on table lake.raw.orcl.rcl.search_clients is
'Every client the register lists, with its profile id

One row per row of the clients search listing, in the server''s order
id opens client_profile, or client_profile_withheld where it is refused
funded_by is set for an all-party group or similar body
Two ids can share one name; the CSVs have names only
Every crawl kept: read only the rows of the last dd_sourced_at';

comment on table lake.raw.orcl.rcl.search_lobbyists is
'Every registrant the register lists, with its profile id

One row per row of the lobbyists search listing, in the server''s order
id opens public_profile; deactivated marks a registrant that has ceased
The only list of leavers: currentregister has current registrants only
Every crawl kept: read only the rows of the last dd_sourced_at';

comment on table lake.raw.orcl.rcl.yearly_report is
'Registrants of a past year, from the yearly bulk CSVs

One row per registrant in a year''s file (filename: 2023 yearly report)
name, type (Company, Partnership, Individual, Other) and created_date
created_date is text with no zone and is not the date of registration
The register when the file was made, not at year end: 2024 stops in November
Every crawl kept: read only the rows of the last dd_sourced_at';

comment on table lake.raw.ukec.pef.csv_accounts is
'Party accounts as the search page exports them, as text

One row per statement of accounts (ecref), 15 columns: four totals and a band
No regulatedentityid: search_accounts has it and the itemised figures
Money is text with a pound sign and commas, a date is DD/MM/YYYY
A date of 01/01/0001 is a placeholder
Every crawl kept: read only the rows of the last dd_sourced_at';

comment on table lake.raw.ukec.pef.csv_assetsandliabilities is
'Party asset and liability totals as exported, as text

One row per party that declared more than 500 pounds of either (ecref)
12 columns, two totals; search_assetsandliabilities itemises them
Money is text with a pound sign and commas, a date is DD/MM/YYYY
Every crawl kept: read only the rows of the last dd_sourced_at';

comment on table lake.raw.ukec.pef.csv_donations is
'Donations as the search page exports them, as text

One row per donation with an accepted date (ecref), 29 columns
One filename per accepted year; undated donations are in no file
Every cell is in search_donations, typed and with more keys: read that first
Money is text with a pound sign and commas, a date is DD/MM/YYYY
Every crawl kept: read only the rows of the last dd_sourced_at';

comment on table lake.raw.ukec.pef.csv_loans is
'Loans as the search page exports them, as text

One row per loan (ecref), 28 columns, the current amounts only
Every cell is in search_loans, which adds the history: read that first
Money is text with a pound sign and commas, a date is DD/MM/YYYY
Every crawl kept: read only the rows of the last dd_sourced_at';

comment on table lake.raw.ukec.pef.csv_registrations is
'Registered entities as the search page exports them, as text

One row per party or campaigner (ecref), 19 columns
No officers, units, emblems or address: search_registrations has them
The number in ecref is the regulatedentityid of the other registers
Every crawl kept: read only the rows of the last dd_sourced_at';

comment on table lake.raw.ukec.pef.csv_registrations_descriptions is
'Party descriptions as the search page exports them, as text

One row per description of a party or minor party, 22 columns
A party with none has one row with null description columns
No key: ecref and description repeat where only the translation differs
The same descriptions are search_registrations.partydescriptions
Every crawl kept: read only the rows of the last dd_sourced_at';

comment on table lake.raw.ukec.pef.csv_spending is
'Campaign spending as the search page exports it, as text

One row per spending item (ecref), 21 columns
One filename per reporting period: its number is the reportingperiodid
Every cell is in search_spending, typed and with more keys: read that first
Money is rounded to pence here; a date of 01/01/1900 is a placeholder
Every crawl kept: read only the rows of the last dd_sourced_at';

comment on table lake.raw.ukec.pef.registrations_emblems is
'UK party emblem images, the bytes as served

One row per partyemblemid of search_registrations.partyemblems
JPEG, GIF, PNG or BMP: the type is in the first bytes, no column names it
Some images are byte-identical under several ids
Every crawl kept: read only the rows of the last dd_sourced_at';

comment on table lake.raw.ukec.pef.reportingperiods is
'Type and dates of the period a register row is filed under

One row per searchtype and reportingperiodid, as the search filters list them
Join a donation, loan, accounts or spending row on reportingperiodid
reportingperiodtypename marks pre-poll periods, which repeat quarterly rows
Dates are /Date(ms)/ text; an end is 23:59:59.997 UK time or midnight
Every crawl kept: read only the rows of the last dd_sourced_at';

comment on table lake.raw.ukec.pef.search is
'Check a search crawl page by page: its totals and clocks

One row per /api/search/{searchtype} response, at most 50 result rows each
total is the register''s size when the page was made: one value a crawl
generated is the server''s clock, within a second of dd_as_at_date
The page''s rows are in search_<searchtype>, joined on start
Every crawl kept: read only the rows of the last dd_sourced_at';

comment on table lake.raw.ukec.pef.search_accounts is
'UK party annual accounts, itemised income, costs and assets

One row per statement of accounts (ecref) of a party or accounting unit
66 money fields with notes; csv_accounts has four totals and a band
soaredacteddocumentid names the statement PDF, which is not collected
A date of /Date(-62135596800000)/ is 0001-01-01, a placeholder
Every crawl kept: read only the rows of the last dd_sourced_at';

comment on table lake.raw.ukec.pef.search_assetsandliabilities is
'Assets and liabilities of newly registered UK parties

One row per party that declared more than 500 pounds of either (ecref)
The items behind the two totals of csv_assetsandliabilities, with notes
Declared when applying to register, which the law asks since 2022-11-24
Every crawl kept: read only the rows of the last dd_sourced_at';

comment on table lake.raw.ukec.pef.search_donations is
'Donations to UK parties and donees, every field as sent

One row per reported donation (ecref): the 68 keys of /api/search/Donations
Only here: the undated rows, publisheddate, donor addresses, returned gifts
Dates are /Date(ms)/ text at UK midnight, money a double: parse before use
Pre-poll reports repeat quarterly rows under another ecref: see the docs
Every crawl kept: read only the rows of the last dd_sourced_at';

comment on table lake.raw.ukec.pef.search_loans is
'Loans to UK parties and donees, with every change reported

One row per loan, credit facility or security (ecref): 67 keys as sent
history lists each repayment, conversion to a donation and change of terms
Amounts are today''s state: amountrepaid, amountconverted, amountoutstanding
Dates are /Date(ms)/ text at UK midnight; csv_loans has 28 of the keys
Every crawl kept: read only the rows of the last dd_sourced_at';

comment on table lake.raw.ukec.pef.search_registrations is
'Registered UK parties and campaigners, officers and units

One row per entity (ecref), deregistered ones included: id is regulatedentityid
Six lists: officers, descriptions, accounting units, emblems, participators
and targeted spending; null where the entity type has none, [] where empty
Every crawl kept: read only the rows of the last dd_sourced_at
partyemblems[].partyemblemid is the key of registrations_emblems';

comment on table lake.raw.ukec.pef.search_spending is
'Campaign spending items of UK parties and campaigners

One row per payment, notional expense or claim (ecref) of a spending return
Itemised from the 2011 polls; earlier returns are a few category totals
Only here: invoice ids, supplier address parts and jointcampaigners
Nation amounts are unrounded shares; 1900-01-01 dates are placeholders
Every crawl kept: read only the rows of the last dd_sourced_at';
