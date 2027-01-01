-- The schedules of the annual, new filer, candidate and termination reports of data.house.financial_disclosures, and of
-- their amendments, read from the PDFs of the House's e-filing system: a table per schedule, and schedule_reports with
-- how the reading of every such report held went. Beside them notices, what the letters say: extensions, withdrawals
-- and the like. dd-clean house build financial_disclosures reads the PDFs that are new since the last build
-- (docs/knowledge-base/house/financial_disclosures/clean_tables.md).

create table lake.data.house.financial_disclosures.schedule_reports (
    document_id varchar not null,
    parse_status varchar not null,
    parse_problems varchar,
    form varchar,
    printed_name varchar,
    filer_status varchar,
    state_district varchar,
    report_kind varchar,
    report_type varchar,
    report_year bigint,
    filing_date date,
    period_start date,
    period_end date,
    initial_public_offering boolean,
    trust_excluded boolean,
    assets_excluded boolean,
    certified boolean,
    signed_by varchar,
    signed_date date,
    filer_comments varchar,
    schedule_a_rows bigint,
    schedule_b_rows bigint,
    schedule_c_rows bigint,
    schedule_d_rows bigint,
    schedule_e_rows bigint,
    schedule_f_rows bigint,
    schedule_g_rows bigint,
    schedule_h_rows bigint,
    schedule_i_rows bigint,
    schedule_j_rows bigint,
    investment_vehicle_rows bigint,
    sha256 varchar not null,
    parser_version bigint not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.data.house.financial_disclosures.schedule_reports is
'How each report with schedules was read, and what it says of itself

One row per annual, new filer, candidate or termination report or amendment
whose PDF is held, scans too; document_id joins filings
parse_status says whether its lines are in the schedule tables: no scan''s are
An amendment mostly repeats the whole report: take a filer''s last of a year';
comment on column lake.data.house.financial_disclosures.schedule_reports.document_id is
'Key: joins filings, documents and the schedule tables';
comment on column lake.data.house.financial_disclosures.schedule_reports.parse_status is
'parsed; parsed_with_gaps: see parse_problems; unparsed_scan, _layout, _file';
comment on column lake.data.house.financial_disclosures.schedule_reports.parse_problems is
'What was not understood, by page, a line each; null if parsed or a scan';
comment on column lake.data.house.financial_disclosures.schedule_reports.form is
'A: annual, termination; B: candidate, new filer; null if unparsed, as below';
comment on column lake.data.house.financial_disclosures.schedule_reports.printed_name is
'As printed, with the title, unlike filings.filer_name; null if unparsed';
comment on column lake.data.house.financial_disclosures.schedule_reports.filer_status is
'As printed: Member, Former Member, Congressional Candidate';
comment on column lake.data.house.financial_disclosures.schedule_reports.state_district is
'As printed: TX06';
comment on column lake.data.house.financial_disclosures.schedule_reports.report_kind is
'annual, candidate, new_filer, termination or amendment; the Senate''s words';
comment on column lake.data.house.financial_disclosures.schedule_reports.report_type is
'As printed: Annual Report, Candidate Report, Amendment Report, ...';
comment on column lake.data.house.financial_disclosures.schedule_reports.report_year is
'As printed: year an annual report covers, else mostly that of filing';
comment on column lake.data.house.financial_disclosures.schedule_reports.filing_date is
'Day it was filed, as printed';
comment on column lake.data.house.financial_disclosures.schedule_reports.period_start is
'First day of Period Covered, which form B may print';
comment on column lake.data.house.financial_disclosures.schedule_reports.period_end is
'Last day of Period Covered, as typed';
comment on column lake.data.house.financial_disclosures.schedule_reports.initial_public_offering is
'Whether the filer says they bought shares in one; null on form B';
comment on column lake.data.house.financial_disclosures.schedule_reports.trust_excluded is
'Whether the filer says details of a trust are left out';
comment on column lake.data.house.financial_disclosures.schedule_reports.assets_excluded is
'Whether the filer says a spouse''s or child''s assets are left out';
comment on column lake.data.house.financial_disclosures.schedule_reports.certified is
'Whether the box that certifies it as true is ticked';
comment on column lake.data.house.financial_disclosures.schedule_reports.signed_by is
'Name under Digitally Signed';
comment on column lake.data.house.financial_disclosures.schedule_reports.signed_date is
'Day under Digitally Signed';
comment on column lake.data.house.financial_disclosures.schedule_reports.filer_comments is
'Of the filer on the whole report, as one line; null if none';
comment on column lake.data.house.financial_disclosures.schedule_reports.schedule_a_rows is
'Its rows in schedule_a_assets; 0 if it says None disclosed';
comment on column lake.data.house.financial_disclosures.schedule_reports.schedule_b_rows is
'Its rows in schedule_b_transactions; null if it has no such schedule';
comment on column lake.data.house.financial_disclosures.schedule_reports.schedule_c_rows is
'Its rows in schedule_c_earned_income';
comment on column lake.data.house.financial_disclosures.schedule_reports.schedule_d_rows is
'Its rows in schedule_d_liabilities';
comment on column lake.data.house.financial_disclosures.schedule_reports.schedule_e_rows is
'Its rows in schedule_e_positions';
comment on column lake.data.house.financial_disclosures.schedule_reports.schedule_f_rows is
'Its rows in schedule_f_agreements';
comment on column lake.data.house.financial_disclosures.schedule_reports.schedule_g_rows is
'Its rows in schedule_g_gifts; null if it has no such schedule';
comment on column lake.data.house.financial_disclosures.schedule_reports.schedule_h_rows is
'Its rows in schedule_h_travel; null if it has no such schedule';
comment on column lake.data.house.financial_disclosures.schedule_reports.schedule_i_rows is
'Its rows in schedule_i_charity_payments; null if it has none such';
comment on column lake.data.house.financial_disclosures.schedule_reports.schedule_j_rows is
'Its rows in schedule_j_compensation; null if it has no such schedule';
comment on column lake.data.house.financial_disclosures.schedule_reports.investment_vehicle_rows is
'Its rows in investment_vehicles';
comment on column lake.data.house.financial_disclosures.schedule_reports.sha256 is
'Of the PDF that was read, as in documents';
comment on column lake.data.house.financial_disclosures.schedule_reports.parser_version is
'Of our parser; a build reads again what an earlier one has read';
comment on column lake.data.house.financial_disclosures.schedule_reports.dd_effective_date is
'As in filings: day the report was filed';
comment on column lake.data.house.financial_disclosures.schedule_reports.dd_as_at_date is
'When the Clerk last changed the PDF (Last-Modified)';
comment on column lake.data.house.financial_disclosures.schedule_reports.dd_sourced_at is
'Start of the scrape that landed the PDF';

create table lake.data.house.financial_disclosures.schedule_a_assets (
    document_id varchar not null,
    line_no bigint not null,
    page_no bigint not null,
    printed_name varchar,
    filer_status varchar,
    state_district varchar,
    report_kind varchar,
    report_type varchar,
    report_year bigint,
    asset_name varchar,
    subholding_of varchar,
    asset_type varchar,
    asset_type_as_published varchar,
    asset_type_name varchar,
    ticker varchar,
    owner varchar,
    owner_as_published varchar,
    value varchar,
    value_low double,
    value_high double,
    income_types varchar,
    income varchar,
    income_low double,
    income_high double,
    preceding_income varchar,
    preceding_income_low double,
    preceding_income_high double,
    traded_over_1000 boolean,
    description varchar,
    location varchar,
    comment varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.data.house.financial_disclosures.schedule_a_assets is
'Schedule A: assets, and the income they gave, of filers and their families

One row per asset listed in an e-filed report, with its value as a band
Scans are not in it: schedule_reports says which reports were read
An amendment lists the assets again: take a filer''s last report of a year';
comment on column lake.data.house.financial_disclosures.schedule_a_assets.document_id is
'The report; joins filings and schedule_reports';
comment on column lake.data.house.financial_disclosures.schedule_a_assets.line_no is
'Place in the schedule, from 1; key with document_id';
comment on column lake.data.house.financial_disclosures.schedule_a_assets.page_no is
'Page of the PDF the line begins on';
comment on column lake.data.house.financial_disclosures.schedule_a_assets.printed_name is
'As printed, with the title: Hon. Mike Kelly; unlike filings.filer_name';
comment on column lake.data.house.financial_disclosures.schedule_a_assets.filer_status is
'As printed: Member, Former Member, Congressional Candidate';
comment on column lake.data.house.financial_disclosures.schedule_a_assets.state_district is
'As printed: TX06';
comment on column lake.data.house.financial_disclosures.schedule_a_assets.report_kind is
'annual, candidate, new_filer, termination or amendment; the Senate''s words';
comment on column lake.data.house.financial_disclosures.schedule_a_assets.report_type is
'As printed: Annual Report, Candidate Report, Amendment Report, ...';
comment on column lake.data.house.financial_disclosures.schedule_a_assets.report_year is
'As printed: year an annual report covers, else mostly that of filing';
comment on column lake.data.house.financial_disclosures.schedule_a_assets.asset_name is
'As written, with ticker and code: Apple Inc. (AAPL) [ST]';
comment on column lake.data.house.financial_disclosures.schedule_a_assets.subholding_of is
'Accounts or vehicles it is held in, as the filer names them, ⇒ between';
comment on column lake.data.house.financial_disclosures.schedule_a_assets.asset_type is
'stock, mutual_fund, ...: one list for both chambers; null without a code';
comment on column lake.data.house.financial_disclosures.schedule_a_assets.asset_type_as_published is
'The code that ends asset_name, chosen by the filer; null before 2018';
comment on column lake.data.house.financial_disclosures.schedule_a_assets.asset_type_name is
'The House''s words for the code, from asset_types';
comment on column lake.data.house.financial_disclosures.schedule_a_assets.ticker is
'What ends asset_name in parentheses if it looks like a ticker; unchecked';
comment on column lake.data.house.financial_disclosures.schedule_a_assets.owner is
'spouse, joint or dependent_child; null if blank, so never self';
comment on column lake.data.house.financial_disclosures.schedule_a_assets.owner_as_published is
'As printed: SP, DC or JT; null if left blank, which need not mean the filer';
comment on column lake.data.house.financial_disclosures.schedule_a_assets.value is
'As written, mostly a band: $1,001 - $15,000, None, Undetermined';
comment on column lake.data.house.financial_disclosures.schedule_a_assets.value_low is
'Lower end in dollars; 0 if None; null if Undetermined';
comment on column lake.data.house.financial_disclosures.schedule_a_assets.value_high is
'Upper end in dollars; null if "over" or Undetermined';
comment on column lake.data.house.financial_disclosures.schedule_a_assets.income_types is
'As written: Dividends, Interest, Rent, Tax-Deferred, None, ...';
comment on column lake.data.house.financial_disclosures.schedule_a_assets.income is
'As written; on form B of the year to filing; mostly blank if Tax-Deferred';
comment on column lake.data.house.financial_disclosures.schedule_a_assets.income_low is
'Lower end in dollars; 0 if None; null if blank or Not Applicable';
comment on column lake.data.house.financial_disclosures.schedule_a_assets.income_high is
'Upper end in dollars; null as income_low, or if "over"';
comment on column lake.data.house.financial_disclosures.schedule_a_assets.preceding_income is
'Of the year before; form B only';
comment on column lake.data.house.financial_disclosures.schedule_a_assets.preceding_income_low is
'Lower end in dollars, as income_low';
comment on column lake.data.house.financial_disclosures.schedule_a_assets.preceding_income_high is
'Upper end in dollars, as income_high';
comment on column lake.data.house.financial_disclosures.schedule_a_assets.traded_over_1000 is
'Box ticked for a trade over $1,000 in the year; form A only';
comment on column lake.data.house.financial_disclosures.schedule_a_assets.description is
'Of the filer, as one line';
comment on column lake.data.house.financial_disclosures.schedule_a_assets.location is
'Of an asset that is no security: Clarksville, TN, US';
comment on column lake.data.house.financial_disclosures.schedule_a_assets.comment is
'Of the filer on this line, as one line';
comment on column lake.data.house.financial_disclosures.schedule_a_assets.dd_effective_date is
'As in filings: day the report was filed';
comment on column lake.data.house.financial_disclosures.schedule_a_assets.dd_as_at_date is
'When the Clerk last changed the PDF (Last-Modified)';
comment on column lake.data.house.financial_disclosures.schedule_a_assets.dd_sourced_at is
'Start of the scrape that landed the PDF';

create table lake.data.house.financial_disclosures.schedule_b_transactions (
    document_id varchar not null,
    line_no bigint not null,
    page_no bigint not null,
    printed_name varchar,
    filer_status varchar,
    state_district varchar,
    report_kind varchar,
    report_type varchar,
    report_year bigint,
    asset_name varchar,
    subholding_of varchar,
    asset_type varchar,
    asset_type_as_published varchar,
    asset_type_name varchar,
    ticker varchar,
    owner varchar,
    owner_as_published varchar,
    transaction_type varchar,
    transaction_type_as_published varchar,
    transaction_date_text varchar,
    transaction_date date,
    amount varchar,
    amount_low double,
    amount_high double,
    capital_gain_over_200 boolean,
    description varchar,
    location varchar,
    comment varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.data.house.financial_disclosures.schedule_b_transactions is
'Schedule B: purchases, sales and exchanges over $1,000 in the year

One row per trade listed in an e-filed annual or termination report
PTRs list trades too, and sooner: do not add ptr_transactions to these
An amendment lists the trades again: take a filer''s last report of a year';
comment on column lake.data.house.financial_disclosures.schedule_b_transactions.document_id is
'The report; joins filings and schedule_reports';
comment on column lake.data.house.financial_disclosures.schedule_b_transactions.line_no is
'Place in the schedule, from 1; key with document_id';
comment on column lake.data.house.financial_disclosures.schedule_b_transactions.page_no is
'Page of the PDF the line begins on';
comment on column lake.data.house.financial_disclosures.schedule_b_transactions.printed_name is
'As printed, with the title: Hon. Mike Kelly; unlike filings.filer_name';
comment on column lake.data.house.financial_disclosures.schedule_b_transactions.filer_status is
'As printed: Member, Former Member, Congressional Candidate';
comment on column lake.data.house.financial_disclosures.schedule_b_transactions.state_district is
'As printed: TX06';
comment on column lake.data.house.financial_disclosures.schedule_b_transactions.report_kind is
'annual, candidate, new_filer, termination or amendment; the Senate''s words';
comment on column lake.data.house.financial_disclosures.schedule_b_transactions.report_type is
'As printed: Annual Report, Candidate Report, Amendment Report, ...';
comment on column lake.data.house.financial_disclosures.schedule_b_transactions.report_year is
'As printed: year an annual report covers, else mostly that of filing';
comment on column lake.data.house.financial_disclosures.schedule_b_transactions.asset_name is
'As written, with ticker and code: Apple Inc. (AAPL) [ST]';
comment on column lake.data.house.financial_disclosures.schedule_b_transactions.subholding_of is
'Accounts or vehicles it is held in, as the filer names them, ⇒ between';
comment on column lake.data.house.financial_disclosures.schedule_b_transactions.asset_type is
'stock, mutual_fund, ...: one list for both chambers; null without a code';
comment on column lake.data.house.financial_disclosures.schedule_b_transactions.asset_type_as_published is
'The code that ends asset_name, chosen by the filer; null before 2018';
comment on column lake.data.house.financial_disclosures.schedule_b_transactions.asset_type_name is
'The House''s words for the code, from asset_types';
comment on column lake.data.house.financial_disclosures.schedule_b_transactions.ticker is
'What ends asset_name in parentheses if it looks like a ticker; unchecked';
comment on column lake.data.house.financial_disclosures.schedule_b_transactions.owner is
'spouse, joint or dependent_child; null if blank, so never self';
comment on column lake.data.house.financial_disclosures.schedule_b_transactions.owner_as_published is
'As printed: SP, DC or JT; null if left blank, which need not mean the filer';
comment on column lake.data.house.financial_disclosures.schedule_b_transactions.transaction_type is
'purchase, sale_full, sale_partial or exchange; S unmarked is sale_full';
comment on column lake.data.house.financial_disclosures.schedule_b_transactions.transaction_type_as_published is
'As printed: P, S, S (partial), E';
comment on column lake.data.house.financial_disclosures.schedule_b_transactions.transaction_date_text is
'As written: 05/7/2013, Monthly, Quarterly, Bi-weekly';
comment on column lake.data.house.financial_disclosures.schedule_b_transactions.transaction_date is
'The day, if transaction_date_text is one';
comment on column lake.data.house.financial_disclosures.schedule_b_transactions.amount is
'As written, mostly a band: $1,001 - $15,000';
comment on column lake.data.house.financial_disclosures.schedule_b_transactions.amount_low is
'Lower end in dollars; for Over $50,000,000, 50000000';
comment on column lake.data.house.financial_disclosures.schedule_b_transactions.amount_high is
'Upper end in dollars; null if "over"; amount_low if the amount is exact';
comment on column lake.data.house.financial_disclosures.schedule_b_transactions.capital_gain_over_200 is
'Box ticked for a gain over $200; null if no sale, which has no box';
comment on column lake.data.house.financial_disclosures.schedule_b_transactions.description is
'Of the filer, as one line';
comment on column lake.data.house.financial_disclosures.schedule_b_transactions.location is
'Of an asset that is no security: Clarksville, TN, US';
comment on column lake.data.house.financial_disclosures.schedule_b_transactions.comment is
'Of the filer on this line, as one line';
comment on column lake.data.house.financial_disclosures.schedule_b_transactions.dd_effective_date is
'As in filings: day the report was filed';
comment on column lake.data.house.financial_disclosures.schedule_b_transactions.dd_as_at_date is
'When the Clerk last changed the PDF (Last-Modified)';
comment on column lake.data.house.financial_disclosures.schedule_b_transactions.dd_sourced_at is
'Start of the scrape that landed the PDF';

create table lake.data.house.financial_disclosures.schedule_c_earned_income (
    document_id varchar not null,
    line_no bigint not null,
    page_no bigint not null,
    printed_name varchar,
    filer_status varchar,
    state_district varchar,
    report_kind varchar,
    report_type varchar,
    report_year bigint,
    source varchar,
    income_type varchar,
    amount varchar,
    amount_usd double,
    preceding_amount varchar,
    preceding_amount_usd double,
    comment varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.data.house.financial_disclosures.schedule_c_earned_income is
'Schedule C: salaries, pensions, fees and other earned income

One row per source in an e-filed report; a spouse''s may lack the amount
An amendment lists them again: take a filer''s last report of a year';
comment on column lake.data.house.financial_disclosures.schedule_c_earned_income.document_id is
'The report; joins filings and schedule_reports';
comment on column lake.data.house.financial_disclosures.schedule_c_earned_income.line_no is
'Place in the schedule, from 1; key with document_id';
comment on column lake.data.house.financial_disclosures.schedule_c_earned_income.page_no is
'Page of the PDF the line begins on';
comment on column lake.data.house.financial_disclosures.schedule_c_earned_income.printed_name is
'As printed, with the title: Hon. Mike Kelly; unlike filings.filer_name';
comment on column lake.data.house.financial_disclosures.schedule_c_earned_income.filer_status is
'As printed: Member, Former Member, Congressional Candidate';
comment on column lake.data.house.financial_disclosures.schedule_c_earned_income.state_district is
'As printed: TX06';
comment on column lake.data.house.financial_disclosures.schedule_c_earned_income.report_kind is
'annual, candidate, new_filer, termination or amendment; the Senate''s words';
comment on column lake.data.house.financial_disclosures.schedule_c_earned_income.report_type is
'As printed: Annual Report, Candidate Report, Amendment Report, ...';
comment on column lake.data.house.financial_disclosures.schedule_c_earned_income.report_year is
'As printed: year an annual report covers, else mostly that of filing';
comment on column lake.data.house.financial_disclosures.schedule_c_earned_income.source is
'Who paid, as written';
comment on column lake.data.house.financial_disclosures.schedule_c_earned_income.income_type is
'As written: Salary, Spouse Salary, Pension';
comment on column lake.data.house.financial_disclosures.schedule_c_earned_income.amount is
'As written; on form B of the year to filing';
comment on column lake.data.house.financial_disclosures.schedule_c_earned_income.amount_usd is
'In dollars; null if blank or N/A';
comment on column lake.data.house.financial_disclosures.schedule_c_earned_income.preceding_amount is
'Of the year before, as written; form B only';
comment on column lake.data.house.financial_disclosures.schedule_c_earned_income.preceding_amount_usd is
'In dollars; null if blank or N/A';
comment on column lake.data.house.financial_disclosures.schedule_c_earned_income.comment is
'Of the filer on this line, as one line';
comment on column lake.data.house.financial_disclosures.schedule_c_earned_income.dd_effective_date is
'As in filings: day the report was filed';
comment on column lake.data.house.financial_disclosures.schedule_c_earned_income.dd_as_at_date is
'When the Clerk last changed the PDF (Last-Modified)';
comment on column lake.data.house.financial_disclosures.schedule_c_earned_income.dd_sourced_at is
'Start of the scrape that landed the PDF';

create table lake.data.house.financial_disclosures.schedule_d_liabilities (
    document_id varchar not null,
    line_no bigint not null,
    page_no bigint not null,
    printed_name varchar,
    filer_status varchar,
    state_district varchar,
    report_kind varchar,
    report_type varchar,
    report_year bigint,
    owner varchar,
    owner_as_published varchar,
    creditor varchar,
    date_incurred varchar,
    liability_type varchar,
    amount varchar,
    amount_low double,
    amount_high double,
    comment varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.data.house.financial_disclosures.schedule_d_liabilities is
'Schedule D: debts over $10,000 of filers and their families

One row per debt listed in an e-filed report
An amendment lists them again: take a filer''s last report of a year';
comment on column lake.data.house.financial_disclosures.schedule_d_liabilities.document_id is
'The report; joins filings and schedule_reports';
comment on column lake.data.house.financial_disclosures.schedule_d_liabilities.line_no is
'Place in the schedule, from 1; key with document_id';
comment on column lake.data.house.financial_disclosures.schedule_d_liabilities.page_no is
'Page of the PDF the line begins on';
comment on column lake.data.house.financial_disclosures.schedule_d_liabilities.printed_name is
'As printed, with the title: Hon. Mike Kelly; unlike filings.filer_name';
comment on column lake.data.house.financial_disclosures.schedule_d_liabilities.filer_status is
'As printed: Member, Former Member, Congressional Candidate';
comment on column lake.data.house.financial_disclosures.schedule_d_liabilities.state_district is
'As printed: TX06';
comment on column lake.data.house.financial_disclosures.schedule_d_liabilities.report_kind is
'annual, candidate, new_filer, termination or amendment; the Senate''s words';
comment on column lake.data.house.financial_disclosures.schedule_d_liabilities.report_type is
'As printed: Annual Report, Candidate Report, Amendment Report, ...';
comment on column lake.data.house.financial_disclosures.schedule_d_liabilities.report_year is
'As printed: year an annual report covers, else mostly that of filing';
comment on column lake.data.house.financial_disclosures.schedule_d_liabilities.owner is
'spouse, joint or dependent_child; null if blank, so never self';
comment on column lake.data.house.financial_disclosures.schedule_d_liabilities.owner_as_published is
'As printed: SP, DC or JT; null if left blank, which need not mean the filer';
comment on column lake.data.house.financial_disclosures.schedule_d_liabilities.creditor is
'As written';
comment on column lake.data.house.financial_disclosures.schedule_d_liabilities.date_incurred is
'As written, mostly month and year: October 2020';
comment on column lake.data.house.financial_disclosures.schedule_d_liabilities.liability_type is
'As written: Mortgage on personal residence';
comment on column lake.data.house.financial_disclosures.schedule_d_liabilities.amount is
'As written, mostly a band: $250,001 - $500,000';
comment on column lake.data.house.financial_disclosures.schedule_d_liabilities.amount_low is
'Lower end in dollars; for Over $50,000,000, 50000000';
comment on column lake.data.house.financial_disclosures.schedule_d_liabilities.amount_high is
'Upper end in dollars; null if "over"; amount_low if the amount is exact';
comment on column lake.data.house.financial_disclosures.schedule_d_liabilities.comment is
'Of the filer on this line, as one line';
comment on column lake.data.house.financial_disclosures.schedule_d_liabilities.dd_effective_date is
'As in filings: day the report was filed';
comment on column lake.data.house.financial_disclosures.schedule_d_liabilities.dd_as_at_date is
'When the Clerk last changed the PDF (Last-Modified)';
comment on column lake.data.house.financial_disclosures.schedule_d_liabilities.dd_sourced_at is
'Start of the scrape that landed the PDF';

create table lake.data.house.financial_disclosures.schedule_e_positions (
    document_id varchar not null,
    line_no bigint not null,
    page_no bigint not null,
    printed_name varchar,
    filer_status varchar,
    state_district varchar,
    report_kind varchar,
    report_type varchar,
    report_year bigint,
    position_held varchar,
    entity_name varchar,
    comment varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.data.house.financial_disclosures.schedule_e_positions is
'Schedule E: positions held outside the government

One row per position listed in an e-filed report
An amendment lists them again: take a filer''s last report of a year';
comment on column lake.data.house.financial_disclosures.schedule_e_positions.document_id is
'The report; joins filings and schedule_reports';
comment on column lake.data.house.financial_disclosures.schedule_e_positions.line_no is
'Place in the schedule, from 1; key with document_id';
comment on column lake.data.house.financial_disclosures.schedule_e_positions.page_no is
'Page of the PDF the line begins on';
comment on column lake.data.house.financial_disclosures.schedule_e_positions.printed_name is
'As printed, with the title: Hon. Mike Kelly; unlike filings.filer_name';
comment on column lake.data.house.financial_disclosures.schedule_e_positions.filer_status is
'As printed: Member, Former Member, Congressional Candidate';
comment on column lake.data.house.financial_disclosures.schedule_e_positions.state_district is
'As printed: TX06';
comment on column lake.data.house.financial_disclosures.schedule_e_positions.report_kind is
'annual, candidate, new_filer, termination or amendment; the Senate''s words';
comment on column lake.data.house.financial_disclosures.schedule_e_positions.report_type is
'As printed: Annual Report, Candidate Report, Amendment Report, ...';
comment on column lake.data.house.financial_disclosures.schedule_e_positions.report_year is
'As printed: year an annual report covers, else mostly that of filing';
comment on column lake.data.house.financial_disclosures.schedule_e_positions.position_held is
'As written: Board Member, Trustee';
comment on column lake.data.house.financial_disclosures.schedule_e_positions.entity_name is
'As written';
comment on column lake.data.house.financial_disclosures.schedule_e_positions.comment is
'Of the filer on this line, as one line';
comment on column lake.data.house.financial_disclosures.schedule_e_positions.dd_effective_date is
'As in filings: day the report was filed';
comment on column lake.data.house.financial_disclosures.schedule_e_positions.dd_as_at_date is
'When the Clerk last changed the PDF (Last-Modified)';
comment on column lake.data.house.financial_disclosures.schedule_e_positions.dd_sourced_at is
'Start of the scrape that landed the PDF';

create table lake.data.house.financial_disclosures.schedule_f_agreements (
    document_id varchar not null,
    line_no bigint not null,
    page_no bigint not null,
    printed_name varchar,
    filer_status varchar,
    state_district varchar,
    report_kind varchar,
    report_type varchar,
    report_year bigint,
    agreement_date varchar,
    parties varchar,
    terms varchar,
    comment varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.data.house.financial_disclosures.schedule_f_agreements is
'Schedule F: agreements on future work, leave, pay or pension plans

One row per agreement listed in an e-filed report
An amendment lists them again: take a filer''s last report of a year';
comment on column lake.data.house.financial_disclosures.schedule_f_agreements.document_id is
'The report; joins filings and schedule_reports';
comment on column lake.data.house.financial_disclosures.schedule_f_agreements.line_no is
'Place in the schedule, from 1; key with document_id';
comment on column lake.data.house.financial_disclosures.schedule_f_agreements.page_no is
'Page of the PDF the line begins on';
comment on column lake.data.house.financial_disclosures.schedule_f_agreements.printed_name is
'As printed, with the title: Hon. Mike Kelly; unlike filings.filer_name';
comment on column lake.data.house.financial_disclosures.schedule_f_agreements.filer_status is
'As printed: Member, Former Member, Congressional Candidate';
comment on column lake.data.house.financial_disclosures.schedule_f_agreements.state_district is
'As printed: TX06';
comment on column lake.data.house.financial_disclosures.schedule_f_agreements.report_kind is
'annual, candidate, new_filer, termination or amendment; the Senate''s words';
comment on column lake.data.house.financial_disclosures.schedule_f_agreements.report_type is
'As printed: Annual Report, Candidate Report, Amendment Report, ...';
comment on column lake.data.house.financial_disclosures.schedule_f_agreements.report_year is
'As printed: year an annual report covers, else mostly that of filing';
comment on column lake.data.house.financial_disclosures.schedule_f_agreements.agreement_date is
'As written: a day, a month or a year';
comment on column lake.data.house.financial_disclosures.schedule_f_agreements.parties is
'As written';
comment on column lake.data.house.financial_disclosures.schedule_f_agreements.terms is
'As written';
comment on column lake.data.house.financial_disclosures.schedule_f_agreements.comment is
'Of the filer on this line, as one line';
comment on column lake.data.house.financial_disclosures.schedule_f_agreements.dd_effective_date is
'As in filings: day the report was filed';
comment on column lake.data.house.financial_disclosures.schedule_f_agreements.dd_as_at_date is
'When the Clerk last changed the PDF (Last-Modified)';
comment on column lake.data.house.financial_disclosures.schedule_f_agreements.dd_sourced_at is
'Start of the scrape that landed the PDF';

create table lake.data.house.financial_disclosures.schedule_g_gifts (
    document_id varchar not null,
    line_no bigint not null,
    page_no bigint not null,
    printed_name varchar,
    filer_status varchar,
    state_district varchar,
    report_kind varchar,
    report_type varchar,
    report_year bigint,
    source varchar,
    description varchar,
    value varchar,
    value_usd double,
    comment varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.data.house.financial_disclosures.schedule_g_gifts is
'Schedule G: gifts

One row per gift listed in an e-filed annual or termination report; few are
An amendment lists them again: take a filer''s last report of a year';
comment on column lake.data.house.financial_disclosures.schedule_g_gifts.document_id is
'The report; joins filings and schedule_reports';
comment on column lake.data.house.financial_disclosures.schedule_g_gifts.line_no is
'Place in the schedule, from 1; key with document_id';
comment on column lake.data.house.financial_disclosures.schedule_g_gifts.page_no is
'Page of the PDF the line begins on';
comment on column lake.data.house.financial_disclosures.schedule_g_gifts.printed_name is
'As printed, with the title: Hon. Mike Kelly; unlike filings.filer_name';
comment on column lake.data.house.financial_disclosures.schedule_g_gifts.filer_status is
'As printed: Member, Former Member, Congressional Candidate';
comment on column lake.data.house.financial_disclosures.schedule_g_gifts.state_district is
'As printed: TX06';
comment on column lake.data.house.financial_disclosures.schedule_g_gifts.report_kind is
'annual, candidate, new_filer, termination or amendment; the Senate''s words';
comment on column lake.data.house.financial_disclosures.schedule_g_gifts.report_type is
'As printed: Annual Report, Candidate Report, Amendment Report, ...';
comment on column lake.data.house.financial_disclosures.schedule_g_gifts.report_year is
'As printed: year an annual report covers, else mostly that of filing';
comment on column lake.data.house.financial_disclosures.schedule_g_gifts.source is
'Who gave it, as written';
comment on column lake.data.house.financial_disclosures.schedule_g_gifts.description is
'As written';
comment on column lake.data.house.financial_disclosures.schedule_g_gifts.value is
'As written: $2,400';
comment on column lake.data.house.financial_disclosures.schedule_g_gifts.value_usd is
'In dollars';
comment on column lake.data.house.financial_disclosures.schedule_g_gifts.comment is
'Of the filer on this line, as one line';
comment on column lake.data.house.financial_disclosures.schedule_g_gifts.dd_effective_date is
'As in filings: day the report was filed';
comment on column lake.data.house.financial_disclosures.schedule_g_gifts.dd_as_at_date is
'When the Clerk last changed the PDF (Last-Modified)';
comment on column lake.data.house.financial_disclosures.schedule_g_gifts.dd_sourced_at is
'Start of the scrape that landed the PDF';

create table lake.data.house.financial_disclosures.schedule_h_travel (
    document_id varchar not null,
    line_no bigint not null,
    page_no bigint not null,
    printed_name varchar,
    filer_status varchar,
    state_district varchar,
    report_kind varchar,
    report_type varchar,
    report_year bigint,
    source varchar,
    start_date date,
    end_date date,
    itinerary varchar,
    days_at_own_expense bigint,
    lodging_included boolean,
    food_included boolean,
    family_included boolean,
    comment varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.data.house.financial_disclosures.schedule_h_travel is
'Schedule H: trips that others paid for or reimbursed

One row per trip listed in an e-filed annual or termination report
An amendment lists them again: take a filer''s last report of a year';
comment on column lake.data.house.financial_disclosures.schedule_h_travel.document_id is
'The report; joins filings and schedule_reports';
comment on column lake.data.house.financial_disclosures.schedule_h_travel.line_no is
'Place in the schedule, from 1; key with document_id';
comment on column lake.data.house.financial_disclosures.schedule_h_travel.page_no is
'Page of the PDF the line begins on';
comment on column lake.data.house.financial_disclosures.schedule_h_travel.printed_name is
'As printed, with the title: Hon. Mike Kelly; unlike filings.filer_name';
comment on column lake.data.house.financial_disclosures.schedule_h_travel.filer_status is
'As printed: Member, Former Member, Congressional Candidate';
comment on column lake.data.house.financial_disclosures.schedule_h_travel.state_district is
'As printed: TX06';
comment on column lake.data.house.financial_disclosures.schedule_h_travel.report_kind is
'annual, candidate, new_filer, termination or amendment; the Senate''s words';
comment on column lake.data.house.financial_disclosures.schedule_h_travel.report_type is
'As printed: Annual Report, Candidate Report, Amendment Report, ...';
comment on column lake.data.house.financial_disclosures.schedule_h_travel.report_year is
'As printed: year an annual report covers, else mostly that of filing';
comment on column lake.data.house.financial_disclosures.schedule_h_travel.source is
'Who paid, as written';
comment on column lake.data.house.financial_disclosures.schedule_h_travel.start_date is
'First day of the trip';
comment on column lake.data.house.financial_disclosures.schedule_h_travel.end_date is
'Last day of the trip';
comment on column lake.data.house.financial_disclosures.schedule_h_travel.itinerary is
'As written: Washington, DC - Amman, Jordan - Washington, DC';
comment on column lake.data.house.financial_disclosures.schedule_h_travel.days_at_own_expense is
'As written; null where the form has no such column, 2013 and some of 2015';
comment on column lake.data.house.financial_disclosures.schedule_h_travel.lodging_included is
'Box ticked: lodging was paid';
comment on column lake.data.house.financial_disclosures.schedule_h_travel.food_included is
'Box ticked: food was paid';
comment on column lake.data.house.financial_disclosures.schedule_h_travel.family_included is
'Box ticked: a relative''s trip was paid too';
comment on column lake.data.house.financial_disclosures.schedule_h_travel.comment is
'Of the filer on this line, as one line';
comment on column lake.data.house.financial_disclosures.schedule_h_travel.dd_effective_date is
'As in filings: day the report was filed';
comment on column lake.data.house.financial_disclosures.schedule_h_travel.dd_as_at_date is
'When the Clerk last changed the PDF (Last-Modified)';
comment on column lake.data.house.financial_disclosures.schedule_h_travel.dd_sourced_at is
'Start of the scrape that landed the PDF';

create table lake.data.house.financial_disclosures.schedule_i_charity_payments (
    document_id varchar not null,
    line_no bigint not null,
    page_no bigint not null,
    printed_name varchar,
    filer_status varchar,
    state_district varchar,
    report_kind varchar,
    report_type varchar,
    report_year bigint,
    source varchar,
    activity varchar,
    activity_date date,
    amount varchar,
    amount_usd double,
    charity_name varchar,
    comment varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.data.house.financial_disclosures.schedule_i_charity_payments is
'Schedule I: fees paid to a charity instead of to the filer

One row per payment listed in an e-filed annual or termination report; few are
An amendment lists them again: take a filer''s last report of a year';
comment on column lake.data.house.financial_disclosures.schedule_i_charity_payments.document_id is
'The report; joins filings and schedule_reports';
comment on column lake.data.house.financial_disclosures.schedule_i_charity_payments.line_no is
'Place in the schedule, from 1; key with document_id';
comment on column lake.data.house.financial_disclosures.schedule_i_charity_payments.page_no is
'Page of the PDF the line begins on';
comment on column lake.data.house.financial_disclosures.schedule_i_charity_payments.printed_name is
'As printed, with the title: Hon. Mike Kelly; unlike filings.filer_name';
comment on column lake.data.house.financial_disclosures.schedule_i_charity_payments.filer_status is
'As printed: Member, Former Member, Congressional Candidate';
comment on column lake.data.house.financial_disclosures.schedule_i_charity_payments.state_district is
'As printed: TX06';
comment on column lake.data.house.financial_disclosures.schedule_i_charity_payments.report_kind is
'annual, candidate, new_filer, termination or amendment; the Senate''s words';
comment on column lake.data.house.financial_disclosures.schedule_i_charity_payments.report_type is
'As printed: Annual Report, Candidate Report, Amendment Report, ...';
comment on column lake.data.house.financial_disclosures.schedule_i_charity_payments.report_year is
'As printed: year an annual report covers, else mostly that of filing';
comment on column lake.data.house.financial_disclosures.schedule_i_charity_payments.source is
'Who paid, as written';
comment on column lake.data.house.financial_disclosures.schedule_i_charity_payments.activity is
'As written: Speech, Article';
comment on column lake.data.house.financial_disclosures.schedule_i_charity_payments.activity_date is
'As written';
comment on column lake.data.house.financial_disclosures.schedule_i_charity_payments.amount is
'As written: $2,000';
comment on column lake.data.house.financial_disclosures.schedule_i_charity_payments.amount_usd is
'In dollars';
comment on column lake.data.house.financial_disclosures.schedule_i_charity_payments.charity_name is
'As written; some leave it blank';
comment on column lake.data.house.financial_disclosures.schedule_i_charity_payments.comment is
'Of the filer on this line, as one line';
comment on column lake.data.house.financial_disclosures.schedule_i_charity_payments.dd_effective_date is
'As in filings: day the report was filed';
comment on column lake.data.house.financial_disclosures.schedule_i_charity_payments.dd_as_at_date is
'When the Clerk last changed the PDF (Last-Modified)';
comment on column lake.data.house.financial_disclosures.schedule_i_charity_payments.dd_sourced_at is
'Start of the scrape that landed the PDF';

create table lake.data.house.financial_disclosures.schedule_j_compensation (
    document_id varchar not null,
    line_no bigint not null,
    page_no bigint not null,
    printed_name varchar,
    filer_status varchar,
    state_district varchar,
    report_kind varchar,
    report_type varchar,
    report_year bigint,
    source varchar,
    duties varchar,
    comment varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.data.house.financial_disclosures.schedule_j_compensation is
'Schedule J: who paid the filer over $5,000 in a year for their services

One row per payer in an e-filed candidate or new filer report; no amounts
An amendment lists them again: take a filer''s last report of a year';
comment on column lake.data.house.financial_disclosures.schedule_j_compensation.document_id is
'The report; joins filings and schedule_reports';
comment on column lake.data.house.financial_disclosures.schedule_j_compensation.line_no is
'Place in the schedule, from 1; key with document_id';
comment on column lake.data.house.financial_disclosures.schedule_j_compensation.page_no is
'Page of the PDF the line begins on';
comment on column lake.data.house.financial_disclosures.schedule_j_compensation.printed_name is
'As printed, with the title: Hon. Mike Kelly; unlike filings.filer_name';
comment on column lake.data.house.financial_disclosures.schedule_j_compensation.filer_status is
'As printed: Member, Former Member, Congressional Candidate';
comment on column lake.data.house.financial_disclosures.schedule_j_compensation.state_district is
'As printed: TX06';
comment on column lake.data.house.financial_disclosures.schedule_j_compensation.report_kind is
'annual, candidate, new_filer, termination or amendment; the Senate''s words';
comment on column lake.data.house.financial_disclosures.schedule_j_compensation.report_type is
'As printed: Annual Report, Candidate Report, Amendment Report, ...';
comment on column lake.data.house.financial_disclosures.schedule_j_compensation.report_year is
'As printed: year an annual report covers, else mostly that of filing';
comment on column lake.data.house.financial_disclosures.schedule_j_compensation.source is
'Name and address of who paid, as written';
comment on column lake.data.house.financial_disclosures.schedule_j_compensation.duties is
'What the filer did for it, as written';
comment on column lake.data.house.financial_disclosures.schedule_j_compensation.comment is
'Of the filer on this line, as one line';
comment on column lake.data.house.financial_disclosures.schedule_j_compensation.dd_effective_date is
'As in filings: day the report was filed';
comment on column lake.data.house.financial_disclosures.schedule_j_compensation.dd_as_at_date is
'When the Clerk last changed the PDF (Last-Modified)';
comment on column lake.data.house.financial_disclosures.schedule_j_compensation.dd_sourced_at is
'Start of the scrape that landed the PDF';

create table lake.data.house.financial_disclosures.investment_vehicles (
    document_id varchar not null,
    line_no bigint not null,
    page_no bigint not null,
    printed_name varchar,
    filer_status varchar,
    state_district varchar,
    report_kind varchar,
    report_type varchar,
    report_year bigint,
    vehicle varchar,
    owner varchar,
    owner_as_published varchar,
    interest_percent double,
    location varchar,
    description varchar,
    comment varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.data.house.financial_disclosures.investment_vehicles is
'Accounts, trusts and companies that hold the assets and trades of a report

One row per vehicle listed at the end of an e-filed report or PTR
vehicle is what the assets and trades have in subholding_of
owner can say whose a trade is that has none itself';
comment on column lake.data.house.financial_disclosures.investment_vehicles.document_id is
'The report; joins filings, and schedule_reports or ptr_reports';
comment on column lake.data.house.financial_disclosures.investment_vehicles.line_no is
'Place in the list, from 1; key with document_id';
comment on column lake.data.house.financial_disclosures.investment_vehicles.page_no is
'Page of the PDF the line begins on';
comment on column lake.data.house.financial_disclosures.investment_vehicles.printed_name is
'As printed, with the title: Hon. Mike Kelly; unlike filings.filer_name';
comment on column lake.data.house.financial_disclosures.investment_vehicles.filer_status is
'As printed: Member, Former Member, Congressional Candidate';
comment on column lake.data.house.financial_disclosures.investment_vehicles.state_district is
'As printed: TX06';
comment on column lake.data.house.financial_disclosures.investment_vehicles.report_kind is
'annual, candidate, new_filer, termination or amendment; the Senate''s words';
comment on column lake.data.house.financial_disclosures.investment_vehicles.report_type is
'As printed: Annual Report, Candidate Report, ...; null on a PTR';
comment on column lake.data.house.financial_disclosures.investment_vehicles.report_year is
'As printed: year an annual report covers; null on a PTR';
comment on column lake.data.house.financial_disclosures.investment_vehicles.vehicle is
'As the filer names it, with those it is in before it, ⇒ between';
comment on column lake.data.house.financial_disclosures.investment_vehicles.owner is
'spouse, joint or dependent_child; null if blank, so never self';
comment on column lake.data.house.financial_disclosures.investment_vehicles.owner_as_published is
'As printed: SP, DC or JT; null if none is given';
comment on column lake.data.house.financial_disclosures.investment_vehicles.interest_percent is
'Share of the vehicle that is owned, if printed: 50';
comment on column lake.data.house.financial_disclosures.investment_vehicles.location is
'As written';
comment on column lake.data.house.financial_disclosures.investment_vehicles.description is
'Of the filer, as one line';
comment on column lake.data.house.financial_disclosures.investment_vehicles.comment is
'Of the filer on this vehicle, as one line';
comment on column lake.data.house.financial_disclosures.investment_vehicles.dd_effective_date is
'As in filings: day the report was filed';
comment on column lake.data.house.financial_disclosures.investment_vehicles.dd_as_at_date is
'When the Clerk last changed the PDF (Last-Modified)';
comment on column lake.data.house.financial_disclosures.investment_vehicles.dd_sourced_at is
'Start of the scrape that landed the PDF';

create table lake.data.house.financial_disclosures.notices (
    document_id varchar not null,
    parse_status varchar not null,
    parse_problems varchar,
    notice_type varchar,
    printed_name varchar,
    filer_status varchar,
    state_district varchar,
    request_date date,
    extension_days bigint,
    original_due_date date,
    new_due_date date,
    report_type_due varchar,
    report_year bigint,
    termination_date date,
    withdrawal_state varchar,
    withdrawal_date date,
    new_position varchar,
    position_start date,
    waiver_granted_date date,
    occasion varchar,
    occasion_date date,
    signed_by varchar,
    signed_date date,
    sha256 varchar not null,
    parser_version bigint not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.data.house.financial_disclosures.notices is
'What the letters to the Clerk say: extensions, withdrawals and the like

One row per filing of types X, W, D, E, G, R and B whose PDF is held
parse_status says whether its fields are read: no scan''s are
An extension says when a report is due: compare its filing_date with that';
comment on column lake.data.house.financial_disclosures.notices.document_id is
'Key: joins filings, documents and pages';
comment on column lake.data.house.financial_disclosures.notices.parse_status is
'parsed; parsed_with_gaps: see parse_problems; unparsed_scan, _layout, _file';
comment on column lake.data.house.financial_disclosures.notices.parse_problems is
'What was not understood, a line each; null if parsed or a scan';
comment on column lake.data.house.financial_disclosures.notices.notice_type is
'extension, withdrawal, below_threshold, termination_exemption, gift_waiver';
comment on column lake.data.house.financial_disclosures.notices.printed_name is
'As printed, with the title, unlike filings.filer_name; null if unparsed';
comment on column lake.data.house.financial_disclosures.notices.filer_status is
'As printed: Member, Former Member, Congressional Candidate';
comment on column lake.data.house.financial_disclosures.notices.state_district is
'As printed: VA05';
comment on column lake.data.house.financial_disclosures.notices.request_date is
'Of an extension: day it was asked for; the lists may date it days later';
comment on column lake.data.house.financial_disclosures.notices.extension_days is
'Days asked for; null on those that leave the number out';
comment on column lake.data.house.financial_disclosures.notices.original_due_date is
'Day the report was due before any extension';
comment on column lake.data.house.financial_disclosures.notices.new_due_date is
'Day it is due now: take the latest of a filer''s requests';
comment on column lake.data.house.financial_disclosures.notices.report_type_due is
'As printed: Original Report (annual), Candidate Report, ...';
comment on column lake.data.house.financial_disclosures.notices.report_year is
'Of the report that is due, as printed: the year an annual one covers';
comment on column lake.data.house.financial_disclosures.notices.termination_date is
'Of an extension for a last report: day the filer left office';
comment on column lake.data.house.financial_disclosures.notices.withdrawal_state is
'State under whose laws a candidate withdrew; at times left empty';
comment on column lake.data.house.financial_disclosures.notices.withdrawal_date is
'Day a candidate withdrew';
comment on column lake.data.house.financial_disclosures.notices.new_position is
'Federal post that exempts from a last report, as typed: U.S. Senate';
comment on column lake.data.house.financial_disclosures.notices.position_start is
'First day in that post';
comment on column lake.data.house.financial_disclosures.notices.waiver_granted_date is
'Day the Committee on Ethics waived the gift rule';
comment on column lake.data.house.financial_disclosures.notices.occasion is
'Of the gifts: Wedding/Engagement';
comment on column lake.data.house.financial_disclosures.notices.occasion_date is
'Day of the occasion, or expected day';
comment on column lake.data.house.financial_disclosures.notices.signed_by is
'Name under the letter; null on an extension, which is not signed';
comment on column lake.data.house.financial_disclosures.notices.signed_date is
'Day under the letter';
comment on column lake.data.house.financial_disclosures.notices.sha256 is
'Of the PDF that was read, as in documents';
comment on column lake.data.house.financial_disclosures.notices.parser_version is
'Of our parser; a build reads again what an earlier one has read';
comment on column lake.data.house.financial_disclosures.notices.dd_effective_date is
'As in filings: day the letter was filed';
comment on column lake.data.house.financial_disclosures.notices.dd_as_at_date is
'When the Clerk last changed the PDF (Last-Modified)';
comment on column lake.data.house.financial_disclosures.notices.dd_sourced_at is
'Start of the scrape that landed the PDF';

alter table lake.data.house.financial_disclosures.schedule_reports set sorted by (document_id);
alter table lake.data.house.financial_disclosures.schedule_a_assets set sorted by (document_id, line_no);
alter table lake.data.house.financial_disclosures.schedule_b_transactions set sorted by (document_id, line_no);
alter table lake.data.house.financial_disclosures.schedule_c_earned_income set sorted by (document_id, line_no);
alter table lake.data.house.financial_disclosures.schedule_d_liabilities set sorted by (document_id, line_no);
alter table lake.data.house.financial_disclosures.schedule_e_positions set sorted by (document_id, line_no);
alter table lake.data.house.financial_disclosures.schedule_f_agreements set sorted by (document_id, line_no);
alter table lake.data.house.financial_disclosures.schedule_g_gifts set sorted by (document_id, line_no);
alter table lake.data.house.financial_disclosures.schedule_h_travel set sorted by (document_id, line_no);
alter table lake.data.house.financial_disclosures.schedule_i_charity_payments set sorted by (document_id, line_no);
alter table lake.data.house.financial_disclosures.schedule_j_compensation set sorted by (document_id, line_no);
alter table lake.data.house.financial_disclosures.investment_vehicles set sorted by (document_id, line_no);
alter table lake.data.house.financial_disclosures.notices set sorted by (document_id);
