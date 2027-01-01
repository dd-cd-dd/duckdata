-- The trades of the Senate's periodic transaction reports (PTRs), a row each, and how the reading of each PTR went.
-- dd-clean senate build financial_disclosures makes both anew from raw with the tables of V47
-- (docs/knowledge-base/senate/financial_disclosures/clean_tables.md).
create table lake.data.senate.financial_disclosures.ptr_reports (
    report_id varchar not null,
    parse_status varchar not null,
    parse_problems varchar,
    transaction_count bigint,
    stated_transaction_count bigint,
    stated_self_count bigint,
    stated_joint_count bigint,
    stated_spouse_count bigint,
    stated_child_count bigint,
    title varchar not null,
    report_date date not null,
    filing_date date not null,
    filer_name varchar not null,
    bioguide_id varchar,
    state_code varchar,
    is_amendment boolean not null,
    amendment_no bigint,
    amends_report_id varchar,
    amended_by_report_id varchar,
    is_superseded boolean,
    url varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.data.senate.financial_disclosures.ptr_reports is
'Every periodic transaction report (PTR), and whether its trades could be read

One row per PTR of reports; report_id joins ptr_transactions
Look here before a count of trades: those on paper are unparsed_scan';
comment on column lake.data.senate.financial_disclosures.ptr_reports.report_id is
'Key: joins reports and ptr_transactions';
comment on column lake.data.senate.financial_disclosures.ptr_reports.parse_status is
'parsed; checks_failed: totals differ; unparsed_layout, _scan; not_opened, ...';
comment on column lake.data.senate.financial_disclosures.ptr_reports.parse_problems is
'What could not be read, or which totals differ; null for other statuses';
comment on column lake.data.senate.financial_disclosures.ptr_reports.transaction_count is
'Its rows in ptr_transactions; null if it was not read';
comment on column lake.data.senate.financial_disclosures.ptr_reports.stated_transaction_count is
'Transactions the page itself says it has; null if it was not read';
comment on column lake.data.senate.financial_disclosures.ptr_reports.stated_self_count is
'Of them the filer''s own, as the page says';
comment on column lake.data.senate.financial_disclosures.ptr_reports.stated_joint_count is
'Of them joint ones, as the page says';
comment on column lake.data.senate.financial_disclosures.ptr_reports.stated_spouse_count is
'Of them the spouse''s, as the page says';
comment on column lake.data.senate.financial_disclosures.ptr_reports.stated_child_count is
'Of them a dependent child''s, as the page says';
comment on column lake.data.senate.financial_disclosures.ptr_reports.title is
'As in reports; its day is of the first filing, not of a trade: report_date';
comment on column lake.data.senate.financial_disclosures.ptr_reports.report_date is
'Day of its first filing, also of an amendment; on paper filing_date';
comment on column lake.data.senate.financial_disclosures.ptr_reports.filing_date is
'Day it was filed online, or received on paper';
comment on column lake.data.senate.financial_disclosures.ptr_reports.filer_name is
'As in reports';
comment on column lake.data.senate.financial_disclosures.ptr_reports.bioguide_id is
'As in reports';
comment on column lake.data.senate.financial_disclosures.ptr_reports.state_code is
'As in reports';
comment on column lake.data.senate.financial_disclosures.ptr_reports.is_amendment is
'Its title says so; online it repeats the whole report';
comment on column lake.data.senate.financial_disclosures.ptr_reports.amendment_no is
'1 for the first amendment; null if none, or on paper, which has no number';
comment on column lake.data.senate.financial_disclosures.ptr_reports.amends_report_id is
'The version before it; null if it is unlisted or unclear which';
comment on column lake.data.senate.financial_disclosures.ptr_reports.amended_by_report_id is
'The version after it; null if there is none or it is unclear which';
comment on column lake.data.senate.financial_disclosures.ptr_reports.is_superseded is
'A later version is listed; null where it may be another report''s';
comment on column lake.data.senate.financial_disclosures.ptr_reports.url is
'Address of the report';
comment on column lake.data.senate.financial_disclosures.ptr_reports.dd_effective_date is
'filing_date';
comment on column lake.data.senate.financial_disclosures.ptr_reports.dd_as_at_date is
'As in reports';
comment on column lake.data.senate.financial_disclosures.ptr_reports.dd_sourced_at is
'As in reports';

create table lake.data.senate.financial_disclosures.ptr_transactions (
    report_id varchar not null,
    line_no bigint not null,
    transaction_no bigint not null,
    transaction_date date not null,
    owner varchar not null,
    owner_as_published varchar not null,
    transaction_type varchar not null,
    transaction_type_as_published varchar not null,
    ticker varchar,
    asset_name varchar not null,
    asset_type varchar,
    asset_type_as_published varchar,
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
    report_date date not null,
    filing_date date not null,
    is_amendment boolean not null,
    amendment_no bigint,
    amends_report_id varchar,
    is_superseded boolean,
    url varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.data.senate.financial_disclosures.ptr_transactions is
'The trades in periodic transaction reports filed online since 2014

One row per line of a report: a purchase, sale or exchange of one asset
Count with is_superseded is not true: an amendment repeats every trade
Trades on paper are missing: ptr_reports has the reports not read';
comment on column lake.data.senate.financial_disclosures.ptr_transactions.report_id is
'The report whose page has the line: joins ptr_reports and reports';
comment on column lake.data.senate.financial_disclosures.ptr_transactions.line_no is
'Place on the page, from 1 at the top; key with report_id';
comment on column lake.data.senate.financial_disclosures.ptr_transactions.transaction_no is
'# on the page, mostly highest first; no key: a few reports repeat one';
comment on column lake.data.senate.financial_disclosures.ptr_transactions.transaction_date is
'Day of the trade as the filer gives it, slips of the pen included';
comment on column lake.data.senate.financial_disclosures.ptr_transactions.owner is
'self, spouse, joint or dependent_child, seen from the filer';
comment on column lake.data.senate.financial_disclosures.ptr_transactions.owner_as_published is
'As on the page: Self, Spouse, Joint or Child';
comment on column lake.data.senate.financial_disclosures.ptr_transactions.transaction_type is
'purchase, sale_full, sale_partial or exchange';
comment on column lake.data.senate.financial_disclosures.ptr_transactions.transaction_type_as_published is
'As on the page: Purchase, Sale (Full), Sale (Partial) or Exchange';
comment on column lake.data.senate.financial_disclosures.ptr_transactions.ticker is
'As on the page, of its day; of an exchange the asset given; null if none';
comment on column lake.data.senate.financial_disclosures.ptr_transactions.asset_name is
'As the filer has it; of an exchange the asset given';
comment on column lake.data.senate.financial_disclosures.ptr_transactions.asset_type is
'stock, mutual_fund, ...: one list for both chambers; null if none or new';
comment on column lake.data.senate.financial_disclosures.ptr_transactions.asset_type_as_published is
'Stock, Corporate Bond, Stock Option, ...; null where empty, as to 2015';
comment on column lake.data.senate.financial_disclosures.ptr_transactions.amount is
'Band as on the page: $1,001 - $15,000';
comment on column lake.data.senate.financial_disclosures.ptr_transactions.amount_low is
'Lower bound of the band in dollars; of Over $50,000,000 that figure';
comment on column lake.data.senate.financial_disclosures.ptr_transactions.amount_high is
'Upper bound of the band in dollars; null where the band is open';
comment on column lake.data.senate.financial_disclosures.ptr_transactions.comment is
'The filer''s words; null if none';
comment on column lake.data.senate.financial_disclosures.ptr_transactions.received_ticker is
'Of the asset received in an exchange; null if none';
comment on column lake.data.senate.financial_disclosures.ptr_transactions.received_asset_name is
'Asset received in an exchange; null on other trades, or if not given';
comment on column lake.data.senate.financial_disclosures.ptr_transactions.bond_coupon is
'Rate/Coupon as typed, of bonds: 5.0%, 3.25';
comment on column lake.data.senate.financial_disclosures.ptr_transactions.bond_coupon_percent is
'That rate in percent; null if typed without the sign';
comment on column lake.data.senate.financial_disclosures.ptr_transactions.bond_maturity is
'Matures as typed: 12/01/2029, 9/15/29';
comment on column lake.data.senate.financial_disclosures.ptr_transactions.bond_maturity_date is
'That day, a year of two digits taken as 20xx; null if it is no day';
comment on column lake.data.senate.financial_disclosures.ptr_transactions.option_type is
'Put, Call, Short Sale or Neither, of stock options';
comment on column lake.data.senate.financial_disclosures.ptr_transactions.option_strike_price is
'Strike price of an option in dollars';
comment on column lake.data.senate.financial_disclosures.ptr_transactions.option_expiry is
'Expires as typed, of stock options';
comment on column lake.data.senate.financial_disclosures.ptr_transactions.option_expiry_date is
'That day, read as bond_maturity_date is';
comment on column lake.data.senate.financial_disclosures.ptr_transactions.company is
'Company, of non-public stock and some others';
comment on column lake.data.senate.financial_disclosures.ptr_transactions.company_location is
'Place in parentheses after the company: Philadelphia, PA';
comment on column lake.data.senate.financial_disclosures.ptr_transactions.asset_description is
'Description, mostly of non-public stock';
comment on column lake.data.senate.financial_disclosures.ptr_transactions.crypto_platform is
'Exchange/Platform, of cryptocurrency';
comment on column lake.data.senate.financial_disclosures.ptr_transactions.filer_name is
'As in reports';
comment on column lake.data.senate.financial_disclosures.ptr_transactions.bioguide_id is
'As in reports';
comment on column lake.data.senate.financial_disclosures.ptr_transactions.state_code is
'As in reports';
comment on column lake.data.senate.financial_disclosures.ptr_transactions.report_date is
'Day of the first filing, also on an amendment: for the days to report';
comment on column lake.data.senate.financial_disclosures.ptr_transactions.filing_date is
'Day this version was filed: of an amendment often a year later';
comment on column lake.data.senate.financial_disclosures.ptr_transactions.is_amendment is
'The report is an amendment, which repeats the trades it does not change';
comment on column lake.data.senate.financial_disclosures.ptr_transactions.amendment_no is
'1 for the first amendment; null if none';
comment on column lake.data.senate.financial_disclosures.ptr_transactions.amends_report_id is
'The version of the report before this one; null if none or unclear which';
comment on column lake.data.senate.financial_disclosures.ptr_transactions.is_superseded is
'A later version of the report is listed; null where that is unclear';
comment on column lake.data.senate.financial_disclosures.ptr_transactions.url is
'Address of the page with the line';
comment on column lake.data.senate.financial_disclosures.ptr_transactions.dd_effective_date is
'filing_date';
comment on column lake.data.senate.financial_disclosures.ptr_transactions.dd_as_at_date is
'When the site served the page';
comment on column lake.data.senate.financial_disclosures.ptr_transactions.dd_sourced_at is
'Start of the scrape that landed the page';

alter table lake.data.senate.financial_disclosures.ptr_reports set sorted by (report_id);
alter table lake.data.senate.financial_disclosures.ptr_transactions set sorted by (report_id, line_no);
