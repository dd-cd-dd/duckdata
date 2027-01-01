-- The trades in the Periodic Transaction Reports (PTRs) of data.house.financial_disclosures, read from the PDFs of the
-- House's e-filing system, and for every PTR held how its reading went. dd-clean house build financial_disclosures
-- reads the PDFs that are new since the last build (docs/knowledge-base/house/financial_disclosures/clean_tables.md).
create table lake.data.house.financial_disclosures.ptr_reports (
    document_id varchar not null,
    parse_status varchar not null,
    parse_problems varchar,
    transaction_count bigint not null,
    is_amendment boolean,
    printed_name varchar,
    filer_status varchar,
    state_district varchar,
    signed_by varchar,
    signed_date date,
    initial_public_offering boolean,
    filer_comments varchar,
    sha256 varchar not null,
    parser_version bigint not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.data.house.financial_disclosures.ptr_reports is
'How each Periodic Transaction Report (PTR) was read, and what it says of itself

One row per PTR whose PDF is held, scans too; document_id joins filings
parse_status says whether its trades are in ptr_transactions: no scan''s are
is_amendment: some of its trades correct or delete ones reported before';
comment on column lake.data.house.financial_disclosures.ptr_reports.document_id is
'Key: joins filings, documents and ptr_transactions';
comment on column lake.data.house.financial_disclosures.ptr_reports.parse_status is
'parsed; parsed_with_gaps: see parse_problems; unparsed_scan, _layout, _file';
comment on column lake.data.house.financial_disclosures.ptr_reports.parse_problems is
'What was not understood, by page, a line each; null if parsed or a scan';
comment on column lake.data.house.financial_disclosures.ptr_reports.transaction_count is
'Its rows in ptr_transactions; 0 if unparsed, which is not a report of none';
comment on column lake.data.house.financial_disclosures.ptr_reports.is_amendment is
'Whether any trade in it is Amended or Deleted; null if not read';
comment on column lake.data.house.financial_disclosures.ptr_reports.printed_name is
'As printed, with the title, unlike filings.filer_name; null if unparsed';
comment on column lake.data.house.financial_disclosures.ptr_reports.filer_status is
'As printed: Member, Former Member';
comment on column lake.data.house.financial_disclosures.ptr_reports.state_district is
'As printed: LA05';
comment on column lake.data.house.financial_disclosures.ptr_reports.signed_by is
'Name under Digitally Signed';
comment on column lake.data.house.financial_disclosures.ptr_reports.signed_date is
'Day under Digitally Signed: when it was filed';
comment on column lake.data.house.financial_disclosures.ptr_reports.initial_public_offering is
'Whether the filer says they bought shares in an initial public offering';
comment on column lake.data.house.financial_disclosures.ptr_reports.filer_comments is
'Of the filer on the whole report, as one line; null if none';
comment on column lake.data.house.financial_disclosures.ptr_reports.sha256 is
'Of the PDF that was read, as in documents';
comment on column lake.data.house.financial_disclosures.ptr_reports.parser_version is
'Of our parser; a build reads again what an earlier one has read';
comment on column lake.data.house.financial_disclosures.ptr_reports.dd_effective_date is
'As in filings';
comment on column lake.data.house.financial_disclosures.ptr_reports.dd_as_at_date is
'When the Clerk last changed the PDF (Last-Modified)';
comment on column lake.data.house.financial_disclosures.ptr_reports.dd_sourced_at is
'Start of the scrape that landed the PDF';

create table lake.data.house.financial_disclosures.ptr_transactions (
    document_id varchar not null,
    line_no bigint not null,
    page_no bigint not null,
    printed_name varchar,
    filer_status varchar,
    state_district varchar,
    transaction_id varchar,
    filing_status varchar,
    owner varchar,
    owner_as_published varchar,
    asset_name varchar,
    asset_type varchar,
    asset_type_as_published varchar,
    asset_type_name varchar,
    ticker varchar,
    transaction_type varchar,
    transaction_type_as_published varchar,
    transaction_date date,
    notification_date date,
    amount varchar,
    amount_low double,
    amount_high double,
    capital_gain_over_200 boolean,
    subholding_of varchar,
    description varchar,
    location varchar,
    comment varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.data.house.financial_disclosures.ptr_transactions is
'Trades of Members of the House, spouses and children, from e-filed PTRs

One row per trade as listed in a PDF: purchases, sales, exchanges over $1,000
Scanned PTRs are not in it: ptr_reports says which were read
An Amended row repeats a trade: leave out those and Deleted to count once';
comment on column lake.data.house.financial_disclosures.ptr_transactions.document_id is
'The PTR; joins filings and ptr_reports';
comment on column lake.data.house.financial_disclosures.ptr_transactions.line_no is
'Place in the PTR, from 1; key with document_id';
comment on column lake.data.house.financial_disclosures.ptr_transactions.page_no is
'Page of the PDF the trade begins on';
comment on column lake.data.house.financial_disclosures.ptr_transactions.printed_name is
'As printed, with the title: Hon. Julia Letlow; unlike filings.filer_name';
comment on column lake.data.house.financial_disclosures.ptr_transactions.filer_status is
'As printed: Member, Former Member';
comment on column lake.data.house.financial_disclosures.ptr_transactions.state_district is
'As printed: LA05';
comment on column lake.data.house.financial_disclosures.ptr_transactions.transaction_id is
'Number of the trade that this amends or deletes; the original shows none';
comment on column lake.data.house.financial_disclosures.ptr_transactions.filing_status is
'New; Amended: replaces a trade reported before; Deleted: withdraws one';
comment on column lake.data.house.financial_disclosures.ptr_transactions.owner is
'spouse, joint or dependent_child; null if blank, so never self';
comment on column lake.data.house.financial_disclosures.ptr_transactions.owner_as_published is
'As printed: SP, DC or JT; null if blank; the account may say';
comment on column lake.data.house.financial_disclosures.ptr_transactions.asset_name is
'As written, with ticker and code: 3M Company Common Stock (MMM) [ST]';
comment on column lake.data.house.financial_disclosures.ptr_transactions.asset_type is
'stock, mutual_fund, ...: one list for both chambers; null without a code';
comment on column lake.data.house.financial_disclosures.ptr_transactions.asset_type_as_published is
'The code that ends asset_name, chosen by the filer; null before 2018';
comment on column lake.data.house.financial_disclosures.ptr_transactions.asset_type_name is
'The House''s words for the code, from asset_types';
comment on column lake.data.house.financial_disclosures.ptr_transactions.ticker is
'What ends asset_name in parentheses if it looks like a ticker; unchecked';
comment on column lake.data.house.financial_disclosures.ptr_transactions.transaction_type is
'purchase, sale_full, sale_partial or exchange; S unmarked is sale_full';
comment on column lake.data.house.financial_disclosures.ptr_transactions.transaction_type_as_published is
'As printed: P, S, S (partial), E';
comment on column lake.data.house.financial_disclosures.ptr_transactions.transaction_date is
'Day of the trade as typed, a few mistyped: one is in 2028';
comment on column lake.data.house.financial_disclosures.ptr_transactions.notification_date is
'Day the filer heard of the trade, as typed; it is due 30 days after';
comment on column lake.data.house.financial_disclosures.ptr_transactions.amount is
'As written, mostly a band: $1,001 - $15,000';
comment on column lake.data.house.financial_disclosures.ptr_transactions.amount_low is
'Lower end in dollars; for Over $50,000,000, 50000000';
comment on column lake.data.house.financial_disclosures.ptr_transactions.amount_high is
'Upper end in dollars; null if "over"; amount_low if the amount is exact';
comment on column lake.data.house.financial_disclosures.ptr_transactions.capital_gain_over_200 is
'Box ticked for a gain over $200; null where the form has none, to 2018';
comment on column lake.data.house.financial_disclosures.ptr_transactions.subholding_of is
'Account it is held in, as named, ⇒ between levels: joins investment_vehicles';
comment on column lake.data.house.financial_disclosures.ptr_transactions.description is
'Of the filer, as one line: an option''s terms, a bond''s rate';
comment on column lake.data.house.financial_disclosures.ptr_transactions.location is
'Of an asset that is no security: Clarksville, TN, US';
comment on column lake.data.house.financial_disclosures.ptr_transactions.comment is
'Of the filer on this trade, as one line';
comment on column lake.data.house.financial_disclosures.ptr_transactions.dd_effective_date is
'As in filings: day the PTR was filed';
comment on column lake.data.house.financial_disclosures.ptr_transactions.dd_as_at_date is
'When the Clerk last changed the PDF (Last-Modified)';
comment on column lake.data.house.financial_disclosures.ptr_transactions.dd_sourced_at is
'Start of the scrape that landed the PDF';

comment on table lake.data.house.financial_disclosures.filings is
'Every financial disclosure filing the Clerk of the House lists, 2008 onward

One row per filing and its one PDF: document_id joins documents and pages
Members, former Members and candidates; staff reports are not online
Unites the yearly index and the two searches, as none of them lists all
Since 2014 no list marks a PTR that amends others: see ptr_reports';
comment on column lake.data.house.financial_disclosures.filings.is_amendment is
'Listed as an amendment; null for PTRs from 2014, where ptr_reports says';
alter table lake.data.house.financial_disclosures.ptr_reports set sorted by (document_id);
alter table lake.data.house.financial_disclosures.ptr_transactions set sorted by (document_id, line_no);
