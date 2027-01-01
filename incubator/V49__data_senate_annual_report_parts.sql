-- The ten Parts of the Senate's annual, new filer, candidate and termination reports, a table of lines for each, and how
-- the reading of each report went. dd-clean senate build financial_disclosures makes all anew from raw with the tables
-- of V47 and V48 (docs/knowledge-base/senate/financial_disclosures/clean_tables.md).
create table lake.data.senate.financial_disclosures.annual_reports (
    report_id varchar not null,
    parse_status varchar not null,
    parse_problems varchar,
    line_count bigint,
    title varchar not null,
    report_date date,
    amendment_no bigint,
    amends_report_id varchar,
    amended_by_report_id varchar,
    attachment_count bigint,
    filer_comments varchar,
    filer_name varchar not null,
    bioguide_id varchar,
    state_code varchar,
    report_kind varchar not null,
    report_year bigint,
    filing_date date not null,
    is_amendment boolean not null,
    is_superseded boolean,
    url varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.data.senate.financial_disclosures.annual_reports is
'Every annual, new filer, candidate and termination report, and how its Parts were read

One row per report of reports of these kinds; report_id joins the tables of the Parts
Look here before a count of lines: a report on paper is unparsed_scan and has none';
comment on column lake.data.senate.financial_disclosures.annual_reports.report_id is
'Key: joins reports, annual_report_parts and the tables of the Parts';
comment on column lake.data.senate.financial_disclosures.annual_reports.parse_status is
'parsed, checks_failed, parsed_with_gaps, unparsed_layout, _scan, not_opened, ...';
comment on column lake.data.senate.financial_disclosures.annual_reports.parse_problems is
'By Part, what could not be read or which numbers skip or repeat';
comment on column lake.data.senate.financial_disclosures.annual_reports.line_count is
'Its lines in the tables of the Parts; null if it was not read';
comment on column lake.data.senate.financial_disclosures.annual_reports.title is
'As in reports';
comment on column lake.data.senate.financial_disclosures.annual_reports.report_date is
'Day in the title of some: when a term began or ended';
comment on column lake.data.senate.financial_disclosures.annual_reports.amendment_no is
'1 for the first amendment; null if none, or on paper, which has no number';
comment on column lake.data.senate.financial_disclosures.annual_reports.amends_report_id is
'The version before it; null if it is unlisted or unclear which';
comment on column lake.data.senate.financial_disclosures.annual_reports.amended_by_report_id is
'The version after it; null if there is none or it is unclear which';
comment on column lake.data.senate.financial_disclosures.annual_reports.attachment_count is
'Files attached to it: report_files has them; null if its page is not held';
comment on column lake.data.senate.financial_disclosures.annual_reports.filer_comments is
'Comments at the end of the report, as one line; null if none';
comment on column lake.data.senate.financial_disclosures.annual_reports.filer_name is
'As in reports';
comment on column lake.data.senate.financial_disclosures.annual_reports.bioguide_id is
'As in reports: null for candidates who never sat in Congress';
comment on column lake.data.senate.financial_disclosures.annual_reports.state_code is
'As in reports';
comment on column lake.data.senate.financial_disclosures.annual_reports.report_kind is
'annual, candidate, new_filer or termination: they cover other periods';
comment on column lake.data.senate.financial_disclosures.annual_reports.report_year is
'As in reports: of an annual report the calendar year covered';
comment on column lake.data.senate.financial_disclosures.annual_reports.filing_date is
'Day it was filed online, or received on paper';
comment on column lake.data.senate.financial_disclosures.annual_reports.is_amendment is
'Its title says so; online it repeats the whole report';
comment on column lake.data.senate.financial_disclosures.annual_reports.is_superseded is
'A later version is listed; null where it may be another report''s';
comment on column lake.data.senate.financial_disclosures.annual_reports.url is
'Address of the report';
comment on column lake.data.senate.financial_disclosures.annual_reports.dd_effective_date is
'filing_date';
comment on column lake.data.senate.financial_disclosures.annual_reports.dd_as_at_date is
'As in reports';
comment on column lake.data.senate.financial_disclosures.annual_reports.dd_sourced_at is
'As in reports';

create table lake.data.senate.financial_disclosures.annual_report_parts (
    report_id varchar not null,
    part varchar not null,
    part_name varchar not null,
    answer varchar,
    line_count bigint,
    parse_status varchar not null,
    parse_problems varchar,
    filer_name varchar not null,
    bioguide_id varchar,
    state_code varchar,
    report_kind varchar not null,
    report_year bigint,
    filing_date date not null,
    is_amendment boolean not null,
    is_superseded boolean,
    url varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.data.senate.financial_disclosures.annual_report_parts is
'What each annual report answers to each Part, and how many lines it lists

One row per Part of a report filed online whose page was read; Part 4 is 4a and 4b
Tells nothing to report (No) from not asked (Not required)';
comment on column lake.data.senate.financial_disclosures.annual_report_parts.report_id is
'The report: joins annual_reports and reports; key with part';
comment on column lake.data.senate.financial_disclosures.annual_report_parts.part is
'1, 2, 3, 4a, 4b, 5, 6, 7, 8, 9 or 10';
comment on column lake.data.senate.financial_disclosures.annual_report_parts.part_name is
'Heading of the Part: Assets, Liabilities, ...';
comment on column lake.data.senate.financial_disclosures.annual_report_parts.answer is
'Yes, No, Not required, This is not my first report.; null for 4a, or unread';
comment on column lake.data.senate.financial_disclosures.annual_report_parts.line_count is
'Its lines in the table of the Part; null if it was not read';
comment on column lake.data.senate.financial_disclosures.annual_report_parts.parse_status is
'parsed; checks_failed: numbers skip or repeat; unparsed_layout';
comment on column lake.data.senate.financial_disclosures.annual_report_parts.parse_problems is
'What could not be read, or which numbers skip or repeat';
comment on column lake.data.senate.financial_disclosures.annual_report_parts.filer_name is
'As in reports';
comment on column lake.data.senate.financial_disclosures.annual_report_parts.bioguide_id is
'As in reports: null for candidates who never sat in Congress';
comment on column lake.data.senate.financial_disclosures.annual_report_parts.state_code is
'As in reports';
comment on column lake.data.senate.financial_disclosures.annual_report_parts.report_kind is
'annual, candidate, new_filer or termination: they cover other periods';
comment on column lake.data.senate.financial_disclosures.annual_report_parts.report_year is
'As in reports: of an annual report the calendar year covered';
comment on column lake.data.senate.financial_disclosures.annual_report_parts.filing_date is
'Day the report was filed, of an amendment its own';
comment on column lake.data.senate.financial_disclosures.annual_report_parts.is_amendment is
'The report is an amendment, which repeats the lines it does not change';
comment on column lake.data.senate.financial_disclosures.annual_report_parts.is_superseded is
'A later version of the report is listed; null where that is unclear';
comment on column lake.data.senate.financial_disclosures.annual_report_parts.url is
'Address of the report';
comment on column lake.data.senate.financial_disclosures.annual_report_parts.dd_effective_date is
'filing_date';
comment on column lake.data.senate.financial_disclosures.annual_report_parts.dd_as_at_date is
'When the site served the page';
comment on column lake.data.senate.financial_disclosures.annual_report_parts.dd_sourced_at is
'Start of the scrape that landed the page';

create table lake.data.senate.financial_disclosures.honoraria (
    report_id varchar not null,
    line_no bigint not null,
    item_no bigint not null,
    payment_date date not null,
    activity varchar not null,
    amount_usd double not null,
    payer_name varchar,
    payer_location varchar,
    recipient varchar not null,
    comment varchar,
    is_flagged boolean not null,
    filer_name varchar not null,
    bioguide_id varchar,
    state_code varchar,
    report_kind varchar not null,
    report_year bigint,
    filing_date date not null,
    is_amendment boolean not null,
    is_superseded boolean,
    url varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.data.senate.financial_disclosures.honoraria is
'Part 1 of annual reports: payments for a speech, an article or an appearance

One row per payment over $200, to the filer, the spouse, or a charity in lieu
Count with is_superseded is not true: an amendment repeats every line';
comment on column lake.data.senate.financial_disclosures.honoraria.report_id is
'The report whose page has the line: joins annual_reports and reports';
comment on column lake.data.senate.financial_disclosures.honoraria.line_no is
'Place in the table on the page, from 1; key with report_id';
comment on column lake.data.senate.financial_disclosures.honoraria.item_no is
'# on the page; no key: a few pages give one number twice';
comment on column lake.data.senate.financial_disclosures.honoraria.payment_date is
'Date on the page';
comment on column lake.data.senate.financial_disclosures.honoraria.activity is
'Appearance, Speech or Article';
comment on column lake.data.senate.financial_disclosures.honoraria.amount_usd is
'Exact, in dollars';
comment on column lake.data.senate.financial_disclosures.honoraria.payer_name is
'Who paid';
comment on column lake.data.senate.financial_disclosures.honoraria.payer_location is
'City and state or country, as typed';
comment on column lake.data.senate.financial_disclosures.honoraria.recipient is
'A Charity, Self or Spouse; the charity is never named';
comment on column lake.data.senate.financial_disclosures.honoraria.comment is
'The filer''s words; null if none';
comment on column lake.data.senate.financial_disclosures.honoraria.is_flagged is
'The page marks the line with a flag: Review before filing';
comment on column lake.data.senate.financial_disclosures.honoraria.filer_name is
'As in reports';
comment on column lake.data.senate.financial_disclosures.honoraria.bioguide_id is
'As in reports: null for candidates who never sat in Congress';
comment on column lake.data.senate.financial_disclosures.honoraria.state_code is
'As in reports';
comment on column lake.data.senate.financial_disclosures.honoraria.report_kind is
'annual, candidate, new_filer or termination: they cover other periods';
comment on column lake.data.senate.financial_disclosures.honoraria.report_year is
'As in reports: of an annual report the calendar year covered';
comment on column lake.data.senate.financial_disclosures.honoraria.filing_date is
'Day the report was filed, of an amendment its own';
comment on column lake.data.senate.financial_disclosures.honoraria.is_amendment is
'The report is an amendment, which repeats the lines it does not change';
comment on column lake.data.senate.financial_disclosures.honoraria.is_superseded is
'A later version of the report is listed; null where that is unclear';
comment on column lake.data.senate.financial_disclosures.honoraria.url is
'Address of the page with the line';
comment on column lake.data.senate.financial_disclosures.honoraria.dd_effective_date is
'filing_date';
comment on column lake.data.senate.financial_disclosures.honoraria.dd_as_at_date is
'When the site served the page';
comment on column lake.data.senate.financial_disclosures.honoraria.dd_sourced_at is
'Start of the scrape that landed the page';

create table lake.data.senate.financial_disclosures.earned_income (
    report_id varchar not null,
    line_no bigint not null,
    item_no bigint not null,
    recipient varchar not null,
    income_type varchar not null,
    payer_name varchar,
    payer_location varchar,
    amount varchar not null,
    amount_low double not null,
    amount_high double,
    comment varchar,
    is_flagged boolean not null,
    filer_name varchar not null,
    bioguide_id varchar,
    state_code varchar,
    report_kind varchar not null,
    report_year bigint,
    filing_date date not null,
    is_amendment boolean not null,
    is_superseded boolean,
    url varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.data.senate.financial_disclosures.earned_income is
'Part 2 of annual reports: earned and non-investment income

One row per payer and type of income of the filer or the spouse
The Senate salary is not asked for; a spouse''s income is only > $1,000
Count with is_superseded is not true: an amendment repeats every line';
comment on column lake.data.senate.financial_disclosures.earned_income.report_id is
'The report whose page has the line: joins annual_reports and reports';
comment on column lake.data.senate.financial_disclosures.earned_income.line_no is
'Place in the table on the page, from 1; key with report_id';
comment on column lake.data.senate.financial_disclosures.earned_income.item_no is
'# on the page; no key: a few pages give one number twice';
comment on column lake.data.senate.financial_disclosures.earned_income.recipient is
'Who was paid: Self or Spouse';
comment on column lake.data.senate.financial_disclosures.earned_income.income_type is
'Salary, Retirement, Royalties, ..., or Other (in the filer''s words)';
comment on column lake.data.senate.financial_disclosures.earned_income.payer_name is
'Who paid';
comment on column lake.data.senate.financial_disclosures.earned_income.payer_location is
'City and state or country, as typed';
comment on column lake.data.senate.financial_disclosures.earned_income.amount is
'As written: $174,000.00, or > $1,000 for every spouse';
comment on column lake.data.senate.financial_disclosures.earned_income.amount_low is
'That figure in dollars; of > $1,000 it is 1,000, which the income exceeds';
comment on column lake.data.senate.financial_disclosures.earned_income.amount_high is
'The same figure; null for > $1,000';
comment on column lake.data.senate.financial_disclosures.earned_income.comment is
'The filer''s words; null if none';
comment on column lake.data.senate.financial_disclosures.earned_income.is_flagged is
'The page marks the line with a flag: Review before filing';
comment on column lake.data.senate.financial_disclosures.earned_income.filer_name is
'As in reports';
comment on column lake.data.senate.financial_disclosures.earned_income.bioguide_id is
'As in reports: null for candidates who never sat in Congress';
comment on column lake.data.senate.financial_disclosures.earned_income.state_code is
'As in reports';
comment on column lake.data.senate.financial_disclosures.earned_income.report_kind is
'annual, candidate, new_filer or termination: they cover other periods';
comment on column lake.data.senate.financial_disclosures.earned_income.report_year is
'As in reports: of an annual report the calendar year covered';
comment on column lake.data.senate.financial_disclosures.earned_income.filing_date is
'Day the report was filed, of an amendment its own';
comment on column lake.data.senate.financial_disclosures.earned_income.is_amendment is
'The report is an amendment, which repeats the lines it does not change';
comment on column lake.data.senate.financial_disclosures.earned_income.is_superseded is
'A later version of the report is listed; null where that is unclear';
comment on column lake.data.senate.financial_disclosures.earned_income.url is
'Address of the page with the line';
comment on column lake.data.senate.financial_disclosures.earned_income.dd_effective_date is
'filing_date';
comment on column lake.data.senate.financial_disclosures.earned_income.dd_as_at_date is
'When the site served the page';
comment on column lake.data.senate.financial_disclosures.earned_income.dd_sourced_at is
'Start of the scrape that landed the page';

create table lake.data.senate.financial_disclosures.assets (
    report_id varchar not null,
    line_no bigint not null,
    asset_no varchar not null,
    parent_asset_no varchar,
    has_holdings boolean not null,
    ticker varchar,
    asset_name varchar,
    asset_category varchar not null,
    asset_type varchar,
    asset_type_as_published varchar,
    owner varchar not null,
    owner_as_published varchar not null,
    value varchar,
    value_low double,
    value_high double,
    income_types varchar,
    income varchar,
    income_low double,
    income_high double,
    income_other_amount double,
    account_types varchar,
    company varchar,
    institution varchar,
    provider varchar,
    debtor varchar,
    asset_location varchar,
    asset_description varchar,
    bond_coupon varchar,
    bond_coupon_percent double,
    bond_maturity varchar,
    bond_maturity_date date,
    option_type varchar,
    option_strike_price double,
    option_expiry varchar,
    option_expiry_date date,
    crypto_platform varchar,
    work_title varchar,
    publisher varchar,
    comment varchar,
    filer_name varchar not null,
    bioguide_id varchar,
    state_code varchar,
    report_kind varchar not null,
    report_year bigint,
    filing_date date not null,
    is_amendment boolean not null,
    is_superseded boolean,
    url varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.data.senate.financial_disclosures.assets is
'Part 3 of annual reports: assets and the income from them

One row per line: an asset, or an account or company whose holdings follow it
Add up lines where not has_holdings: a line above may repeat what is below it
Count with is_superseded is not true: an amendment repeats every line';
comment on column lake.data.senate.financial_disclosures.assets.report_id is
'The report whose page has the line: joins annual_reports and reports';
comment on column lake.data.senate.financial_disclosures.assets.line_no is
'Place in the table on the page, from 1; key with report_id';
comment on column lake.data.senate.financial_disclosures.assets.asset_no is
'Number on the page: 2.1 is held in 2; a few pages skip or repeat one';
comment on column lake.data.senate.financial_disclosures.assets.parent_asset_no is
'Number of the line it is held in; null at the top';
comment on column lake.data.senate.financial_disclosures.assets.has_holdings is
'Lines below it are held in it';
comment on column lake.data.senate.financial_disclosures.assets.ticker is
'Where the filer picked the asset by its symbol; null if not';
comment on column lake.data.senate.financial_disclosures.assets.asset_name is
'As the filer has it, without the ticker; null if left empty';
comment on column lake.data.senate.financial_disclosures.assets.asset_category is
'Corporate Securities, Mutual Funds, Bank Deposit, ...';
comment on column lake.data.senate.financial_disclosures.assets.asset_type is
'stock, mutual_fund, ...: one list for both chambers; null if none or new';
comment on column lake.data.senate.financial_disclosures.assets.asset_type_as_published is
'Stock, Mutual Fund, IRA, ...; null in categories that have no types';
comment on column lake.data.senate.financial_disclosures.assets.owner is
'self, spouse, joint or dependent_child, seen from the filer';
comment on column lake.data.senate.financial_disclosures.assets.owner_as_published is
'As on the page: Self, Spouse, Joint or Child';
comment on column lake.data.senate.financial_disclosures.assets.value is
'Band as on the page, or Unascertainable; null where it has -- (accounts)';
comment on column lake.data.senate.financial_disclosures.assets.value_low is
'Lower bound in dollars; 0 of None (or less than $1,001)';
comment on column lake.data.senate.financial_disclosures.assets.value_high is
'Upper bound in dollars; null where the band is open or there is none';
comment on column lake.data.senate.financial_disclosures.assets.income_types is
'As listed: Dividends, Capital Gains, Other (Return of Capital)';
comment on column lake.data.senate.financial_disclosures.assets.income is
'Band as on the page; null if empty';
comment on column lake.data.senate.financial_disclosures.assets.income_low is
'Lower bound in dollars; 0 of None (or less than $201)';
comment on column lake.data.senate.financial_disclosures.assets.income_high is
'Upper bound in dollars; null where the band is open or there is none';
comment on column lake.data.senate.financial_disclosures.assets.income_other_amount is
'Exact income of a type Other, beside the band; may be below zero';
comment on column lake.data.senate.financial_disclosures.assets.account_types is
'Of bank deposits: Checking, Savings';
comment on column lake.data.senate.financial_disclosures.assets.company is
'Company, of business entities, non-public stock and receivables';
comment on column lake.data.senate.financial_disclosures.assets.institution is
'Institution, of education savings plans';
comment on column lake.data.senate.financial_disclosures.assets.provider is
'Provider, of annuities and life insurance';
comment on column lake.data.senate.financial_disclosures.assets.debtor is
'Debtor, of receivables from a person';
comment on column lake.data.senate.financial_disclosures.assets.asset_location is
'City and state or country: of the bank, company, fund or property';
comment on column lake.data.senate.financial_disclosures.assets.asset_description is
'Description, of property, funds, companies and others';
comment on column lake.data.senate.financial_disclosures.assets.bond_coupon is
'Rate/Coupon as typed, of bonds: 5.0%, 3.25';
comment on column lake.data.senate.financial_disclosures.assets.bond_coupon_percent is
'That rate in percent; null if typed without the sign';
comment on column lake.data.senate.financial_disclosures.assets.bond_maturity is
'Matures as typed: 12/01/2029, 9/15/29';
comment on column lake.data.senate.financial_disclosures.assets.bond_maturity_date is
'That day, a year of two digits taken as 20xx; null if it is no day';
comment on column lake.data.senate.financial_disclosures.assets.option_type is
'Put, Call, Short Sale or Neither, of stock options';
comment on column lake.data.senate.financial_disclosures.assets.option_strike_price is
'Strike price of an option in dollars';
comment on column lake.data.senate.financial_disclosures.assets.option_expiry is
'Expires as typed, of stock options';
comment on column lake.data.senate.financial_disclosures.assets.option_expiry_date is
'That day, read as bond_maturity_date is';
comment on column lake.data.senate.financial_disclosures.assets.crypto_platform is
'Exchange/Platform, of cryptocurrency';
comment on column lake.data.senate.financial_disclosures.assets.work_title is
'Title, of book publishing rights';
comment on column lake.data.senate.financial_disclosures.assets.publisher is
'Publisher, of those rights';
comment on column lake.data.senate.financial_disclosures.assets.comment is
'Filer comment, under the name; null if none';
comment on column lake.data.senate.financial_disclosures.assets.filer_name is
'As in reports';
comment on column lake.data.senate.financial_disclosures.assets.bioguide_id is
'As in reports: null for candidates who never sat in Congress';
comment on column lake.data.senate.financial_disclosures.assets.state_code is
'As in reports';
comment on column lake.data.senate.financial_disclosures.assets.report_kind is
'annual, candidate, new_filer or termination: they cover other periods';
comment on column lake.data.senate.financial_disclosures.assets.report_year is
'As in reports: of an annual report the calendar year covered';
comment on column lake.data.senate.financial_disclosures.assets.filing_date is
'Day the report was filed, of an amendment its own';
comment on column lake.data.senate.financial_disclosures.assets.is_amendment is
'The report is an amendment, which repeats the lines it does not change';
comment on column lake.data.senate.financial_disclosures.assets.is_superseded is
'A later version of the report is listed; null where that is unclear';
comment on column lake.data.senate.financial_disclosures.assets.url is
'Address of the page with the line';
comment on column lake.data.senate.financial_disclosures.assets.dd_effective_date is
'filing_date';
comment on column lake.data.senate.financial_disclosures.assets.dd_as_at_date is
'When the site served the page';
comment on column lake.data.senate.financial_disclosures.assets.dd_sourced_at is
'Start of the scrape that landed the page';

create table lake.data.senate.financial_disclosures.annual_transactions (
    report_id varchar not null,
    part varchar not null,
    line_no bigint not null,
    transaction_no bigint not null,
    transaction_date date not null,
    owner varchar not null,
    owner_as_published varchar not null,
    transaction_type varchar not null,
    transaction_type_as_published varchar not null,
    ticker varchar,
    asset_name varchar not null,
    amount varchar not null,
    amount_low double not null,
    amount_high double,
    comment varchar,
    received_ticker varchar,
    received_asset_name varchar,
    bond_coupon varchar,
    bond_coupon_percent double,
    bond_maturity varchar,
    bond_maturity_date date,
    option_type varchar,
    option_strike_price double,
    option_expiry varchar,
    option_expiry_date date,
    company varchar,
    company_location varchar,
    asset_description varchar,
    crypto_platform varchar,
    filer_name varchar not null,
    bioguide_id varchar,
    state_code varchar,
    report_kind varchar not null,
    report_year bigint,
    filing_date date not null,
    is_amendment boolean not null,
    is_superseded boolean,
    url varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.data.senate.financial_disclosures.annual_transactions is
'Parts 4a and 4b of annual reports: the trades of the year

One row per line; 4a copies the filer''s online PTRs, 4b has the other trades
Never add 4a to ptr_transactions: nearly all of it is there too
Count with is_superseded is not true: an amendment repeats every line';
comment on column lake.data.senate.financial_disclosures.annual_transactions.report_id is
'The report whose page has the line: joins annual_reports and reports';
comment on column lake.data.senate.financial_disclosures.annual_transactions.part is
'4a: copied by the eFD from PTRs; 4b: entered by the filer';
comment on column lake.data.senate.financial_disclosures.annual_transactions.line_no is
'Place in the table of its part, from 1; key with report_id and part';
comment on column lake.data.senate.financial_disclosures.annual_transactions.transaction_no is
'# on the page';
comment on column lake.data.senate.financial_disclosures.annual_transactions.transaction_date is
'Day of the trade as the filer gives it';
comment on column lake.data.senate.financial_disclosures.annual_transactions.owner is
'self, spouse, joint or dependent_child, seen from the filer';
comment on column lake.data.senate.financial_disclosures.annual_transactions.owner_as_published is
'As on the page: Self, Spouse, Joint or Child';
comment on column lake.data.senate.financial_disclosures.annual_transactions.transaction_type is
'purchase, sale_full, sale_partial or exchange';
comment on column lake.data.senate.financial_disclosures.annual_transactions.transaction_type_as_published is
'As on the page: Purchase, Sale (Full), Sale (Partial) or Exchange';
comment on column lake.data.senate.financial_disclosures.annual_transactions.ticker is
'As on the page, of its day; of an exchange the asset given; null if none';
comment on column lake.data.senate.financial_disclosures.annual_transactions.asset_name is
'As the filer has it; of an exchange the asset given';
comment on column lake.data.senate.financial_disclosures.annual_transactions.amount is
'Band as on the page: $1,001 - $15,000';
comment on column lake.data.senate.financial_disclosures.annual_transactions.amount_low is
'Lower bound of the band in dollars; of Over $50,000,000 that figure';
comment on column lake.data.senate.financial_disclosures.annual_transactions.amount_high is
'Upper bound of the band in dollars; null where the band is open';
comment on column lake.data.senate.financial_disclosures.annual_transactions.comment is
'The filer''s words; null if none';
comment on column lake.data.senate.financial_disclosures.annual_transactions.received_ticker is
'Of the asset received in an exchange; null if none';
comment on column lake.data.senate.financial_disclosures.annual_transactions.received_asset_name is
'Asset received in an exchange; null on other trades, or if not given';
comment on column lake.data.senate.financial_disclosures.annual_transactions.bond_coupon is
'Rate/Coupon as typed, of bonds: 5.0%, 3.25';
comment on column lake.data.senate.financial_disclosures.annual_transactions.bond_coupon_percent is
'That rate in percent; null if typed without the sign';
comment on column lake.data.senate.financial_disclosures.annual_transactions.bond_maturity is
'Matures as typed: 12/01/2029, 9/15/29';
comment on column lake.data.senate.financial_disclosures.annual_transactions.bond_maturity_date is
'That day, a year of two digits taken as 20xx; null if it is no day';
comment on column lake.data.senate.financial_disclosures.annual_transactions.option_type is
'Put, Call, Short Sale or Neither, of stock options';
comment on column lake.data.senate.financial_disclosures.annual_transactions.option_strike_price is
'Strike price of an option in dollars';
comment on column lake.data.senate.financial_disclosures.annual_transactions.option_expiry is
'Expires as typed, of stock options';
comment on column lake.data.senate.financial_disclosures.annual_transactions.option_expiry_date is
'That day, read as bond_maturity_date is';
comment on column lake.data.senate.financial_disclosures.annual_transactions.company is
'Company, of non-public stock and some others';
comment on column lake.data.senate.financial_disclosures.annual_transactions.company_location is
'Place in parentheses after the company: Philadelphia, PA';
comment on column lake.data.senate.financial_disclosures.annual_transactions.asset_description is
'Description, mostly of non-public stock';
comment on column lake.data.senate.financial_disclosures.annual_transactions.crypto_platform is
'Exchange/Platform, of cryptocurrency';
comment on column lake.data.senate.financial_disclosures.annual_transactions.filer_name is
'As in reports';
comment on column lake.data.senate.financial_disclosures.annual_transactions.bioguide_id is
'As in reports: null for candidates who never sat in Congress';
comment on column lake.data.senate.financial_disclosures.annual_transactions.state_code is
'As in reports';
comment on column lake.data.senate.financial_disclosures.annual_transactions.report_kind is
'annual, candidate, new_filer or termination: they cover other periods';
comment on column lake.data.senate.financial_disclosures.annual_transactions.report_year is
'As in reports: of an annual report the calendar year covered';
comment on column lake.data.senate.financial_disclosures.annual_transactions.filing_date is
'Day the report was filed, of an amendment its own';
comment on column lake.data.senate.financial_disclosures.annual_transactions.is_amendment is
'The report is an amendment, which repeats the lines it does not change';
comment on column lake.data.senate.financial_disclosures.annual_transactions.is_superseded is
'A later version of the report is listed; null where that is unclear';
comment on column lake.data.senate.financial_disclosures.annual_transactions.url is
'Address of the page with the line';
comment on column lake.data.senate.financial_disclosures.annual_transactions.dd_effective_date is
'filing_date';
comment on column lake.data.senate.financial_disclosures.annual_transactions.dd_as_at_date is
'When the site served the page';
comment on column lake.data.senate.financial_disclosures.annual_transactions.dd_sourced_at is
'Start of the scrape that landed the page';

create table lake.data.senate.financial_disclosures.gifts (
    report_id varchar not null,
    line_no bigint not null,
    item_no bigint not null,
    gift_date date not null,
    recipient varchar not null,
    gift varchar not null,
    value_usd double not null,
    donor_name varchar,
    donor_location varchar,
    comment varchar,
    is_flagged boolean not null,
    filer_name varchar not null,
    bioguide_id varchar,
    state_code varchar,
    report_kind varchar not null,
    report_year bigint,
    filing_date date not null,
    is_amendment boolean not null,
    is_superseded boolean,
    url varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.data.senate.financial_disclosures.gifts is
'Part 5 of annual reports: gifts

One row per gift above the threshold of its year, not from a relative
Candidates and new filers are not asked
Count with is_superseded is not true: an amendment repeats every line';
comment on column lake.data.senate.financial_disclosures.gifts.report_id is
'The report whose page has the line: joins annual_reports and reports';
comment on column lake.data.senate.financial_disclosures.gifts.line_no is
'Place in the table on the page, from 1; key with report_id';
comment on column lake.data.senate.financial_disclosures.gifts.item_no is
'# on the page; no key: a few pages give one number twice';
comment on column lake.data.senate.financial_disclosures.gifts.gift_date is
'Date on the page';
comment on column lake.data.senate.financial_disclosures.gifts.recipient is
'Self, Spouse or a dependent child';
comment on column lake.data.senate.financial_disclosures.gifts.gift is
'What was given, in the filer''s words';
comment on column lake.data.senate.financial_disclosures.gifts.value_usd is
'Exact, in dollars';
comment on column lake.data.senate.financial_disclosures.gifts.donor_name is
'Who gave it';
comment on column lake.data.senate.financial_disclosures.gifts.donor_location is
'City and state or country, as typed';
comment on column lake.data.senate.financial_disclosures.gifts.comment is
'The filer''s words; null if none';
comment on column lake.data.senate.financial_disclosures.gifts.is_flagged is
'The page marks the line with a flag: Review before filing';
comment on column lake.data.senate.financial_disclosures.gifts.filer_name is
'As in reports';
comment on column lake.data.senate.financial_disclosures.gifts.bioguide_id is
'As in reports: null for candidates who never sat in Congress';
comment on column lake.data.senate.financial_disclosures.gifts.state_code is
'As in reports';
comment on column lake.data.senate.financial_disclosures.gifts.report_kind is
'annual, candidate, new_filer or termination: they cover other periods';
comment on column lake.data.senate.financial_disclosures.gifts.report_year is
'As in reports: of an annual report the calendar year covered';
comment on column lake.data.senate.financial_disclosures.gifts.filing_date is
'Day the report was filed, of an amendment its own';
comment on column lake.data.senate.financial_disclosures.gifts.is_amendment is
'The report is an amendment, which repeats the lines it does not change';
comment on column lake.data.senate.financial_disclosures.gifts.is_superseded is
'A later version of the report is listed; null where that is unclear';
comment on column lake.data.senate.financial_disclosures.gifts.url is
'Address of the page with the line';
comment on column lake.data.senate.financial_disclosures.gifts.dd_effective_date is
'filing_date';
comment on column lake.data.senate.financial_disclosures.gifts.dd_as_at_date is
'When the site served the page';
comment on column lake.data.senate.financial_disclosures.gifts.dd_sourced_at is
'Start of the scrape that landed the page';

create table lake.data.senate.financial_disclosures.travel (
    report_id varchar not null,
    line_no bigint not null,
    item_no bigint not null,
    travel_dates varchar not null,
    start_date date not null,
    end_date date,
    travelers varchar not null,
    travel_type varchar not null,
    itinerary varchar,
    reimbursed_for varchar,
    amount_usd double,
    payer_name varchar,
    payer_location varchar,
    comment varchar,
    is_flagged boolean not null,
    filer_name varchar not null,
    bioguide_id varchar,
    state_code varchar,
    report_kind varchar not null,
    report_year bigint,
    filing_date date not null,
    is_amendment boolean not null,
    is_superseded boolean,
    url varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.data.senate.financial_disclosures.travel is
'Part 6 of annual reports: travel paid for by others

One row per trip; those reported in time under the gift rule are exempt
Candidates and new filers are not asked
Count with is_superseded is not true: an amendment repeats every line';
comment on column lake.data.senate.financial_disclosures.travel.report_id is
'The report whose page has the line: joins annual_reports and reports';
comment on column lake.data.senate.financial_disclosures.travel.line_no is
'Place in the table on the page, from 1; key with report_id';
comment on column lake.data.senate.financial_disclosures.travel.item_no is
'# on the page; no key: a few pages give one number twice';
comment on column lake.data.senate.financial_disclosures.travel.travel_dates is
'As on the page: 02/19/2016 to 02/22/2016';
comment on column lake.data.senate.financial_disclosures.travel.start_date is
'First day';
comment on column lake.data.senate.financial_disclosures.travel.end_date is
'Last day; null where the page has one day only';
comment on column lake.data.senate.financial_disclosures.travel.travelers is
'Self, Spouse, Dependent Child: all who went';
comment on column lake.data.senate.financial_disclosures.travel.travel_type is
'Outside activity, Privately-Sponsored, Personal friendship, ...';
comment on column lake.data.senate.financial_disclosures.travel.itinerary is
'In the filer''s words: DC to Tokyo, Japan and return';
comment on column lake.data.senate.financial_disclosures.travel.reimbursed_for is
'In the filer''s words: Airfare, Lodging, Meals';
comment on column lake.data.senate.financial_disclosures.travel.amount_usd is
'Amount under that, in dollars; null on most, as few give one';
comment on column lake.data.senate.financial_disclosures.travel.payer_name is
'Who paid';
comment on column lake.data.senate.financial_disclosures.travel.payer_location is
'City and state or country, as typed';
comment on column lake.data.senate.financial_disclosures.travel.comment is
'The filer''s words; null if none';
comment on column lake.data.senate.financial_disclosures.travel.is_flagged is
'The page marks the line with a flag: Review before filing';
comment on column lake.data.senate.financial_disclosures.travel.filer_name is
'As in reports';
comment on column lake.data.senate.financial_disclosures.travel.bioguide_id is
'As in reports: null for candidates who never sat in Congress';
comment on column lake.data.senate.financial_disclosures.travel.state_code is
'As in reports';
comment on column lake.data.senate.financial_disclosures.travel.report_kind is
'annual, candidate, new_filer or termination: they cover other periods';
comment on column lake.data.senate.financial_disclosures.travel.report_year is
'As in reports: of an annual report the calendar year covered';
comment on column lake.data.senate.financial_disclosures.travel.filing_date is
'Day the report was filed, of an amendment its own';
comment on column lake.data.senate.financial_disclosures.travel.is_amendment is
'The report is an amendment, which repeats the lines it does not change';
comment on column lake.data.senate.financial_disclosures.travel.is_superseded is
'A later version of the report is listed; null where that is unclear';
comment on column lake.data.senate.financial_disclosures.travel.url is
'Address of the page with the line';
comment on column lake.data.senate.financial_disclosures.travel.dd_effective_date is
'filing_date';
comment on column lake.data.senate.financial_disclosures.travel.dd_as_at_date is
'When the site served the page';
comment on column lake.data.senate.financial_disclosures.travel.dd_sourced_at is
'Start of the scrape that landed the page';

create table lake.data.senate.financial_disclosures.liabilities (
    report_id varchar not null,
    line_no bigint not null,
    item_no bigint not null,
    incurred_year bigint not null,
    owner varchar not null,
    owner_as_published varchar not null,
    liability_type varchar not null,
    points varchar,
    rate varchar,
    rate_percent double,
    term varchar,
    amount varchar not null,
    amount_low double,
    amount_high double,
    creditor_name varchar,
    creditor_location varchar,
    comment varchar,
    is_flagged boolean not null,
    filer_name varchar not null,
    bioguide_id varchar,
    state_code varchar,
    report_kind varchar not null,
    report_year bigint,
    filing_date date not null,
    is_amendment boolean not null,
    is_superseded boolean,
    url varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.data.senate.financial_disclosures.liabilities is
'Part 7 of annual reports: debts over $10,000

One row per debt of the filer, the spouse or a dependent child
The amount is the highest owed in the period, not the balance at its end
Count with is_superseded is not true: an amendment repeats every line';
comment on column lake.data.senate.financial_disclosures.liabilities.report_id is
'The report whose page has the line: joins annual_reports and reports';
comment on column lake.data.senate.financial_disclosures.liabilities.line_no is
'Place in the table on the page, from 1; key with report_id';
comment on column lake.data.senate.financial_disclosures.liabilities.item_no is
'# on the page; no key: a few pages give one number twice';
comment on column lake.data.senate.financial_disclosures.liabilities.incurred_year is
'Year the debt was incurred';
comment on column lake.data.senate.financial_disclosures.liabilities.owner is
'Who owes it: self, spouse, joint or dependent_child';
comment on column lake.data.senate.financial_disclosures.liabilities.owner_as_published is
'Debtor as on the page: Self, Spouse, Joint or Child';
comment on column lake.data.senate.financial_disclosures.liabilities.liability_type is
'Mortgage, Line of Credit, ..., or Other (in the filer''s words)';
comment on column lake.data.senate.financial_disclosures.liabilities.points is
'Points paid, as typed: 0, None, .375; null if empty or -';
comment on column lake.data.senate.financial_disclosures.liabilities.rate is
'Rate as on the page, which adds the sign: 3.375%, prime+2%';
comment on column lake.data.senate.financial_disclosures.liabilities.rate_percent is
'That rate where it is one number; null if not';
comment on column lake.data.senate.financial_disclosures.liabilities.term is
'As typed: 30 years, 30, On Demand; null if none';
comment on column lake.data.senate.financial_disclosures.liabilities.amount is
'Band as on the page: $250,001 - $500,000';
comment on column lake.data.senate.financial_disclosures.liabilities.amount_low is
'Lower bound in dollars; of Over $1,000,000 (...) that figure';
comment on column lake.data.senate.financial_disclosures.liabilities.amount_high is
'Upper bound in dollars; null where the band is open';
comment on column lake.data.senate.financial_disclosures.liabilities.creditor_name is
'Who is owed';
comment on column lake.data.senate.financial_disclosures.liabilities.creditor_location is
'City and state or country, as typed';
comment on column lake.data.senate.financial_disclosures.liabilities.comment is
'The filer''s words; null if none';
comment on column lake.data.senate.financial_disclosures.liabilities.is_flagged is
'The page marks the line with a flag: Review before filing';
comment on column lake.data.senate.financial_disclosures.liabilities.filer_name is
'As in reports';
comment on column lake.data.senate.financial_disclosures.liabilities.bioguide_id is
'As in reports: null for candidates who never sat in Congress';
comment on column lake.data.senate.financial_disclosures.liabilities.state_code is
'As in reports';
comment on column lake.data.senate.financial_disclosures.liabilities.report_kind is
'annual, candidate, new_filer or termination: they cover other periods';
comment on column lake.data.senate.financial_disclosures.liabilities.report_year is
'As in reports: of an annual report the calendar year covered';
comment on column lake.data.senate.financial_disclosures.liabilities.filing_date is
'Day the report was filed, of an amendment its own';
comment on column lake.data.senate.financial_disclosures.liabilities.is_amendment is
'The report is an amendment, which repeats the lines it does not change';
comment on column lake.data.senate.financial_disclosures.liabilities.is_superseded is
'A later version of the report is listed; null where that is unclear';
comment on column lake.data.senate.financial_disclosures.liabilities.url is
'Address of the page with the line';
comment on column lake.data.senate.financial_disclosures.liabilities.dd_effective_date is
'filing_date';
comment on column lake.data.senate.financial_disclosures.liabilities.dd_as_at_date is
'When the site served the page';
comment on column lake.data.senate.financial_disclosures.liabilities.dd_sourced_at is
'Start of the scrape that landed the page';

create table lake.data.senate.financial_disclosures.positions (
    report_id varchar not null,
    line_no bigint not null,
    item_no bigint not null,
    position_dates varchar not null,
    start_month date not null,
    end_month date,
    is_current boolean not null,
    position_held varchar not null,
    entity_name varchar,
    entity_location varchar,
    entity_type varchar not null,
    comment varchar,
    is_flagged boolean not null,
    filer_name varchar not null,
    bioguide_id varchar,
    state_code varchar,
    report_kind varchar not null,
    report_year bigint,
    filing_date date not null,
    is_amendment boolean not null,
    is_superseded boolean,
    url varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.data.senate.financial_disclosures.positions is
'Part 8 of annual reports: positions outside the Senate

One row per position the filer held, paid or not
Count with is_superseded is not true: an amendment repeats every line';
comment on column lake.data.senate.financial_disclosures.positions.report_id is
'The report whose page has the line: joins annual_reports and reports';
comment on column lake.data.senate.financial_disclosures.positions.line_no is
'Place in the table on the page, from 1; key with report_id';
comment on column lake.data.senate.financial_disclosures.positions.item_no is
'# on the page; no key: a few pages give one number twice';
comment on column lake.data.senate.financial_disclosures.positions.position_dates is
'As on the page: Jan 2015 to present';
comment on column lake.data.senate.financial_disclosures.positions.start_month is
'First day of the month it began';
comment on column lake.data.senate.financial_disclosures.positions.end_month is
'First day of the month it ended; null if it goes on';
comment on column lake.data.senate.financial_disclosures.positions.is_current is
'The page says to present, as of the day of filing';
comment on column lake.data.senate.financial_disclosures.positions.position_held is
'Director, Trustee, ..., or Other (in the filer''s words)';
comment on column lake.data.senate.financial_disclosures.positions.entity_name is
'Where it was held';
comment on column lake.data.senate.financial_disclosures.positions.entity_location is
'City and state or country, as typed';
comment on column lake.data.senate.financial_disclosures.positions.entity_type is
'Corporation, Nonprofit Organization, ..., or Other (...)';
comment on column lake.data.senate.financial_disclosures.positions.comment is
'The filer''s words; null if none';
comment on column lake.data.senate.financial_disclosures.positions.is_flagged is
'The page marks the line with a flag: Review before filing';
comment on column lake.data.senate.financial_disclosures.positions.filer_name is
'As in reports';
comment on column lake.data.senate.financial_disclosures.positions.bioguide_id is
'As in reports: null for candidates who never sat in Congress';
comment on column lake.data.senate.financial_disclosures.positions.state_code is
'As in reports';
comment on column lake.data.senate.financial_disclosures.positions.report_kind is
'annual, candidate, new_filer or termination: they cover other periods';
comment on column lake.data.senate.financial_disclosures.positions.report_year is
'As in reports: of an annual report the calendar year covered';
comment on column lake.data.senate.financial_disclosures.positions.filing_date is
'Day the report was filed, of an amendment its own';
comment on column lake.data.senate.financial_disclosures.positions.is_amendment is
'The report is an amendment, which repeats the lines it does not change';
comment on column lake.data.senate.financial_disclosures.positions.is_superseded is
'A later version of the report is listed; null where that is unclear';
comment on column lake.data.senate.financial_disclosures.positions.url is
'Address of the page with the line';
comment on column lake.data.senate.financial_disclosures.positions.dd_effective_date is
'filing_date';
comment on column lake.data.senate.financial_disclosures.positions.dd_as_at_date is
'When the site served the page';
comment on column lake.data.senate.financial_disclosures.positions.dd_sourced_at is
'Start of the scrape that landed the page';

create table lake.data.senate.financial_disclosures.agreements (
    report_id varchar not null,
    line_no bigint not null,
    item_no bigint not null,
    agreement_month date not null,
    party_name varchar,
    party_location varchar,
    agreement_type varchar not null,
    terms varchar,
    comment varchar,
    is_flagged boolean not null,
    filer_name varchar not null,
    bioguide_id varchar,
    state_code varchar,
    report_kind varchar not null,
    report_year bigint,
    filing_date date not null,
    is_amendment boolean not null,
    is_superseded boolean,
    url varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.data.senate.financial_disclosures.agreements is
'Part 9 of annual reports: agreements with outside entities

One row per agreement of the filer: royalties, pensions, future employment
Count with is_superseded is not true: an amendment repeats every line';
comment on column lake.data.senate.financial_disclosures.agreements.report_id is
'The report whose page has the line: joins annual_reports and reports';
comment on column lake.data.senate.financial_disclosures.agreements.line_no is
'Place in the table on the page, from 1; key with report_id';
comment on column lake.data.senate.financial_disclosures.agreements.item_no is
'# on the page; no key: a few pages give one number twice';
comment on column lake.data.senate.financial_disclosures.agreements.agreement_month is
'First day of the month on the page: Jul 2009';
comment on column lake.data.senate.financial_disclosures.agreements.party_name is
'Other party';
comment on column lake.data.senate.financial_disclosures.agreements.party_location is
'City and state or country, as typed';
comment on column lake.data.senate.financial_disclosures.agreements.agreement_type is
'Royalty Agreement, ..., or Other (in the filer''s words)';
comment on column lake.data.senate.financial_disclosures.agreements.terms is
'Status and terms, in the filer''s words';
comment on column lake.data.senate.financial_disclosures.agreements.comment is
'The filer''s words; null if none';
comment on column lake.data.senate.financial_disclosures.agreements.is_flagged is
'The page marks the line with a flag: Review before filing';
comment on column lake.data.senate.financial_disclosures.agreements.filer_name is
'As in reports';
comment on column lake.data.senate.financial_disclosures.agreements.bioguide_id is
'As in reports: null for candidates who never sat in Congress';
comment on column lake.data.senate.financial_disclosures.agreements.state_code is
'As in reports';
comment on column lake.data.senate.financial_disclosures.agreements.report_kind is
'annual, candidate, new_filer or termination: they cover other periods';
comment on column lake.data.senate.financial_disclosures.agreements.report_year is
'As in reports: of an annual report the calendar year covered';
comment on column lake.data.senate.financial_disclosures.agreements.filing_date is
'Day the report was filed, of an amendment its own';
comment on column lake.data.senate.financial_disclosures.agreements.is_amendment is
'The report is an amendment, which repeats the lines it does not change';
comment on column lake.data.senate.financial_disclosures.agreements.is_superseded is
'A later version of the report is listed; null where that is unclear';
comment on column lake.data.senate.financial_disclosures.agreements.url is
'Address of the page with the line';
comment on column lake.data.senate.financial_disclosures.agreements.dd_effective_date is
'filing_date';
comment on column lake.data.senate.financial_disclosures.agreements.dd_as_at_date is
'When the site served the page';
comment on column lake.data.senate.financial_disclosures.agreements.dd_sourced_at is
'Start of the scrape that landed the page';

create table lake.data.senate.financial_disclosures.compensation (
    report_id varchar not null,
    line_no bigint not null,
    item_no bigint not null,
    source_name varchar,
    source_location varchar,
    duties varchar,
    comment varchar,
    is_flagged boolean not null,
    filer_name varchar not null,
    bioguide_id varchar,
    state_code varchar,
    report_kind varchar not null,
    report_year bigint,
    filing_date date not null,
    is_amendment boolean not null,
    is_superseded boolean,
    url varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.data.senate.financial_disclosures.compensation is
'Part 10 of first reports: who paid over $5,000 for the filer''s services

One row per source, clients of the filer''s firm included; the page has no amounts
Asked of candidates and in the first report of a Senator only
Count with is_superseded is not true: an amendment repeats every line';
comment on column lake.data.senate.financial_disclosures.compensation.report_id is
'The report whose page has the line: joins annual_reports and reports';
comment on column lake.data.senate.financial_disclosures.compensation.line_no is
'Place in the table on the page, from 1; key with report_id';
comment on column lake.data.senate.financial_disclosures.compensation.item_no is
'# on the page; no key: a few pages give one number twice';
comment on column lake.data.senate.financial_disclosures.compensation.source_name is
'Who paid, or was served';
comment on column lake.data.senate.financial_disclosures.compensation.source_location is
'City and state or country, as typed';
comment on column lake.data.senate.financial_disclosures.compensation.duties is
'What the filer did, in their words';
comment on column lake.data.senate.financial_disclosures.compensation.comment is
'The filer''s words; null if none';
comment on column lake.data.senate.financial_disclosures.compensation.is_flagged is
'The page marks the line with a flag: Review before filing';
comment on column lake.data.senate.financial_disclosures.compensation.filer_name is
'As in reports';
comment on column lake.data.senate.financial_disclosures.compensation.bioguide_id is
'As in reports: null for candidates who never sat in Congress';
comment on column lake.data.senate.financial_disclosures.compensation.state_code is
'As in reports';
comment on column lake.data.senate.financial_disclosures.compensation.report_kind is
'annual, candidate, new_filer or termination: they cover other periods';
comment on column lake.data.senate.financial_disclosures.compensation.report_year is
'As in reports: of an annual report the calendar year covered';
comment on column lake.data.senate.financial_disclosures.compensation.filing_date is
'Day the report was filed, of an amendment its own';
comment on column lake.data.senate.financial_disclosures.compensation.is_amendment is
'The report is an amendment, which repeats the lines it does not change';
comment on column lake.data.senate.financial_disclosures.compensation.is_superseded is
'A later version of the report is listed; null where that is unclear';
comment on column lake.data.senate.financial_disclosures.compensation.url is
'Address of the page with the line';
comment on column lake.data.senate.financial_disclosures.compensation.dd_effective_date is
'filing_date';
comment on column lake.data.senate.financial_disclosures.compensation.dd_as_at_date is
'When the site served the page';
comment on column lake.data.senate.financial_disclosures.compensation.dd_sourced_at is
'Start of the scrape that landed the page';

alter table lake.data.senate.financial_disclosures.annual_reports set sorted by (report_id);
alter table lake.data.senate.financial_disclosures.annual_report_parts set sorted by (report_id, part);
alter table lake.data.senate.financial_disclosures.honoraria set sorted by (report_id, line_no);
alter table lake.data.senate.financial_disclosures.earned_income set sorted by (report_id, line_no);
alter table lake.data.senate.financial_disclosures.assets set sorted by (report_id, line_no);
alter table lake.data.senate.financial_disclosures.annual_transactions set sorted by (report_id, part, line_no);
alter table lake.data.senate.financial_disclosures.gifts set sorted by (report_id, line_no);
alter table lake.data.senate.financial_disclosures.travel set sorted by (report_id, line_no);
alter table lake.data.senate.financial_disclosures.liabilities set sorted by (report_id, line_no);
alter table lake.data.senate.financial_disclosures.positions set sorted by (report_id, line_no);
alter table lake.data.senate.financial_disclosures.agreements set sorted by (report_id, line_no);
alter table lake.data.senate.financial_disclosures.compensation set sorted by (report_id, line_no);
