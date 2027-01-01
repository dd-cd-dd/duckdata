-- The lines of the Report of the Secretary of the Senate: each payment and each person's pay of the typeset reports
-- since 2011, the balance sheets they are under, and how far each PDF could be read. Written by
-- `dd-clean senate build disbursements`. See docs/knowledge-base/senate/disbursements/clean_tables.md.
create table lake.data.senate.disbursements.parsed_documents (
    document_id varchar not null,
    report_id varchar not null,
    parse_status varchar not null,
    status_note varchar,
    parser_version integer not null,
    sha256 varchar not null,
    page_count integer,
    account_count integer not null,
    line_count integer not null,
    salary_count integer not null,
    sum_count integer not null,
    matched_sum_count integer not null,
    summary_matches boolean,
    unread_count integer not null,
    unread_text varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on table lake.data.senate.disbursements.parsed_documents is
'How far the lines of each PDF of the reports could be read

One row per PDF that report_parts counts: document_id.
Only exact and differs have rows in accounts, lines and salaries. differs is
mostly the report''s own doing: a sum that is not that of the lines above it.';
comment on column lake.data.senate.disbursements.parsed_documents.document_id is
'File at GPO, as in report_parts';
comment on column lake.data.senate.disbursements.parsed_documents.report_id is
'Report it is of, as in reports';
comment on column lake.data.senate.disbursements.parsed_documents.parse_status is
'exact, differs, failed, not parsed (a scan) or not landed';
comment on column lake.data.senate.disbursements.parsed_documents.status_note is
'Why it failed, what it lacks, or which pages a person typed';
comment on column lake.data.senate.disbursements.parsed_documents.parser_version is
'Version of the reader; a newer one reads the PDF again';
comment on column lake.data.senate.disbursements.parsed_documents.sha256 is
'SHA-256 of the file, in hexadecimal';
comment on column lake.data.senate.disbursements.parsed_documents.page_count is
'Pages of the PDF; null until it has landed';
comment on column lake.data.senate.disbursements.parsed_documents.account_count is
'Balance sheets read';
comment on column lake.data.senate.disbursements.parsed_documents.line_count is
'Rows in lines';
comment on column lake.data.senate.disbursements.parsed_documents.salary_count is
'Rows in salaries';
comment on column lake.data.senate.disbursements.parsed_documents.sum_count is
'Sums printed below lines';
comment on column lake.data.senate.disbursements.parsed_documents.matched_sum_count is
'Sums equal to the lines above them, to the cent';
comment on column lake.data.senate.disbursements.parsed_documents.summary_matches is
'Whether appropriations come to the total below them; null if none was read';
comment on column lake.data.senate.disbursements.parsed_documents.unread_count is
'Lines of print that fit no column, and pages that are pictures';
comment on column lake.data.senate.disbursements.parsed_documents.unread_text is
'Those lines, each after its page number';
comment on column lake.data.senate.disbursements.parsed_documents.dd_effective_date is
'When GPO says the package was issued';
comment on column lake.data.senate.disbursements.parsed_documents.dd_as_at_date is
'When GPO last changed the package';
comment on column lake.data.senate.disbursements.parsed_documents.dd_sourced_at is
'When we read GPO''s record of the file';

create table lake.data.senate.disbursements.appropriations (
    document_id varchar not null,
    line_no integer not null,
    page_no integer not null,
    appropriation_no varchar,
    appropriation varchar,
    funding_year varchar not null,
    first_funding_year integer,
    last_funding_year integer,
    is_total boolean not null,
    available_usd double not null,
    supplementals_usd double not null,
    transfers_usd double not null,
    rescissions_usd double not null,
    net_expenditures_usd double not null,
    receipts_usd double,
    unexpended_usd double not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on table lake.data.senate.disbursements.appropriations is
'The summary of appropriations at the front of each report

One row per appropriation and funding year: document_id, line_no.
Leave out is_total before adding up. Some appropriations have no balance sheet
in accounts, so this is more than the sheets come to.';
comment on column lake.data.senate.disbursements.appropriations.document_id is
'PDF it is in';
comment on column lake.data.senate.disbursements.appropriations.line_no is
'Place in the summary, from 1';
comment on column lake.data.senate.disbursements.appropriations.page_no is
'Page of the PDF, from 1';
comment on column lake.data.senate.disbursements.appropriations.appropriation_no is
'Four digits, as 0110; null for the total';
comment on column lake.data.senate.disbursements.appropriations.appropriation is
'Title of the appropriation; null for the total';
comment on column lake.data.senate.disbursements.appropriations.funding_year is
'2026, 2628 for 2026 to 2028, X for no year, or TOTALS';
comment on column lake.data.senate.disbursements.appropriations.first_funding_year is
'First fiscal year the money is for; null if for no year';
comment on column lake.data.senate.disbursements.appropriations.last_funding_year is
'Last fiscal year the money is for; null if for no year';
comment on column lake.data.senate.disbursements.appropriations.is_total is
'Whether it is the report''s sum of the other rows';
comment on column lake.data.senate.disbursements.appropriations.available_usd is
'Balance or appropriation at the start, in dollars';
comment on column lake.data.senate.disbursements.appropriations.supplementals_usd is
'Supplemental appropriations, in dollars';
comment on column lake.data.senate.disbursements.appropriations.transfers_usd is
'Transfers, in dollars';
comment on column lake.data.senate.disbursements.appropriations.rescissions_usd is
'Rescissions and withdrawals, in dollars';
comment on column lake.data.senate.disbursements.appropriations.net_expenditures_usd is
'Net expenditures of the period, in dollars; negative is spent';
comment on column lake.data.senate.disbursements.appropriations.receipts_usd is
'Receipts, in dollars; null where the summary has no such column';
comment on column lake.data.senate.disbursements.appropriations.unexpended_usd is
'Balance at the end, in dollars';
comment on column lake.data.senate.disbursements.appropriations.dd_effective_date is
'When GPO says the package was issued';
comment on column lake.data.senate.disbursements.appropriations.dd_as_at_date is
'When GPO last changed the package';
comment on column lake.data.senate.disbursements.appropriations.dd_sourced_at is
'When we read GPO''s record of the file';

create table lake.data.senate.disbursements.accounts (
    document_id varchar not null,
    account_no integer not null,
    page_no integer not null,
    period_start date not null,
    period_end date not null,
    sheet_period_end date not null,
    office varchar not null,
    appropriation_no varchar,
    appropriation varchar not null,
    funding_year varchar,
    first_funding_year integer,
    last_funding_year integer,
    funding_title varchar,
    authorization_usd double not null,
    supplementals_usd double not null,
    transfers_usd double not null,
    rescissions_usd double,
    available_usd double not null,
    net_expenditures_usd double not null,
    net_expenditures_to_date_usd double not null,
    unexpended_usd double not null,
    line_count integer not null,
    salary_count integer not null,
    salaries_usd double not null,
    sheet_adds_up boolean not null,
    lines_match boolean,
    sheet_matches boolean,
    salaries_match boolean,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on table lake.data.senate.disbursements.accounts is
'The balance sheet of each office and funding year of a report

One row per sheet: document_id, account_no. An office has one for every
funding year it still had money of. Negative expenditures are money spent.
What it spent on is in account_expenses, each payment in lines.';
comment on column lake.data.senate.disbursements.accounts.document_id is
'PDF it is in';
comment on column lake.data.senate.disbursements.accounts.account_no is
'Place in the PDF, from 1; no number of the Senate''s';
comment on column lake.data.senate.disbursements.accounts.page_no is
'Page of the PDF the sheet is on, from 1';
comment on column lake.data.senate.disbursements.accounts.period_start is
'First day of the report''s period';
comment on column lake.data.senate.disbursements.accounts.period_end is
'Last day of the report''s period';
comment on column lake.data.senate.disbursements.accounts.sheet_period_end is
'Last day as the sheet has it, a misprint where not period_end';
comment on column lake.data.senate.disbursements.accounts.office is
'Senator, committee, officer or fund, as printed; spelling varies';
comment on column lake.data.senate.disbursements.accounts.appropriation_no is
'Its number in appropriations, which the sheet lacks; found by its title';
comment on column lake.data.senate.disbursements.accounts.appropriation is
'Appropriation it is paid from, as printed on the sheet';
comment on column lake.data.senate.disbursements.accounts.funding_year is
'2026, 2628 or 2026-2028, X for no year; null if a resolution is named';
comment on column lake.data.senate.disbursements.accounts.first_funding_year is
'First fiscal year the money is for; null if no year or a resolution';
comment on column lake.data.senate.disbursements.accounts.last_funding_year is
'Last fiscal year the money is for; null if no year or a resolution';
comment on column lake.data.senate.disbursements.accounts.funding_title is
'Resolution or committee funding printed instead of a year';
comment on column lake.data.senate.disbursements.accounts.authorization_usd is
'Authorization, in dollars';
comment on column lake.data.senate.disbursements.accounts.supplementals_usd is
'Supplementals, in dollars';
comment on column lake.data.senate.disbursements.accounts.transfers_usd is
'Transfers, in dollars';
comment on column lake.data.senate.disbursements.accounts.rescissions_usd is
'Rescissions and withdrawals, in dollars; null if left blank';
comment on column lake.data.senate.disbursements.accounts.available_usd is
'Net funds available, in dollars: the four before it';
comment on column lake.data.senate.disbursements.accounts.net_expenditures_usd is
'Net expenditures of the period, in dollars; negative is spent';
comment on column lake.data.senate.disbursements.accounts.net_expenditures_to_date_usd is
'Net expenditures of the funding year so far, in dollars; negative is spent';
comment on column lake.data.senate.disbursements.accounts.unexpended_usd is
'Unexpended balance at the end, in dollars';
comment on column lake.data.senate.disbursements.accounts.line_count is
'Its rows in lines';
comment on column lake.data.senate.disbursements.accounts.salary_count is
'Its rows in salaries';
comment on column lake.data.senate.disbursements.accounts.salaries_usd is
'Sum of its salaries, in dollars';
comment on column lake.data.senate.disbursements.accounts.sheet_adds_up is
'Whether the kinds of expense and the funds come to the sheet''s totals';
comment on column lake.data.senate.disbursements.accounts.lines_match is
'Whether the lines come to each sum printed below them; null if no lines';
comment on column lake.data.senate.disbursements.accounts.sheet_matches is
'Whether those sums are the sheet''s own too; null if no lines';
comment on column lake.data.senate.disbursements.accounts.salaries_match is
'Whether salaries come to the pay in lines; null if nobody is named';
comment on column lake.data.senate.disbursements.accounts.dd_effective_date is
'When GPO says the package was issued';
comment on column lake.data.senate.disbursements.accounts.dd_as_at_date is
'When GPO last changed the package';
comment on column lake.data.senate.disbursements.accounts.dd_sourced_at is
'When we read GPO''s record of the file';

create table lake.data.senate.disbursements.account_expenses (
    document_id varchar not null,
    account_no integer not null,
    expense_no integer not null,
    expense_kind varchar not null,
    net_expenditures_usd double,
    net_expenditures_to_date_usd double,
    printed_sum_usd double,
    printed_sum_page_no integer,
    line_count integer not null,
    line_sum_usd double,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on table lake.data.senate.disbursements.account_expenses is
'What each account spent by kind of expense, and the check on its lines

One row per kind on a balance sheet: document_id, account_no, expense_no.
The sheet has spending as negative, the lines and their sum as positive. Rent,
supplies, printing and the like are a sum on the sheet alone.';
comment on column lake.data.senate.disbursements.account_expenses.document_id is
'PDF it is in';
comment on column lake.data.senate.disbursements.account_expenses.account_no is
'Balance sheet, as in accounts';
comment on column lake.data.senate.disbursements.account_expenses.expense_no is
'Place on the sheet, from 1';
comment on column lake.data.senate.disbursements.account_expenses.expense_kind is
'Kind of expense, as printed, with and for an ampersand';
comment on column lake.data.senate.disbursements.account_expenses.net_expenditures_usd is
'Of the period, in dollars; null if the sheet lacks the kind';
comment on column lake.data.senate.disbursements.account_expenses.net_expenditures_to_date_usd is
'Of the funding year so far, in dollars';
comment on column lake.data.senate.disbursements.account_expenses.printed_sum_usd is
'Sum printed below the lines, in dollars; null if it has no lines';
comment on column lake.data.senate.disbursements.account_expenses.printed_sum_page_no is
'Page of the PDF that sum is on';
comment on column lake.data.senate.disbursements.account_expenses.line_count is
'Lines above that sum';
comment on column lake.data.senate.disbursements.account_expenses.line_sum_usd is
'What those lines come to, in dollars';
comment on column lake.data.senate.disbursements.account_expenses.dd_effective_date is
'When GPO says the package was issued';
comment on column lake.data.senate.disbursements.account_expenses.dd_as_at_date is
'When GPO last changed the package';
comment on column lake.data.senate.disbursements.account_expenses.dd_sourced_at is
'When we read GPO''s record of the file';

create table lake.data.senate.disbursements.lines (
    document_id varchar not null,
    line_no integer not null,
    page_no integer not null,
    account_no integer not null,
    office varchar not null,
    funding_year varchar,
    expense_kind varchar,
    document_number varchar,
    document_line_no integer,
    posted_date date,
    payee varchar,
    service_start date,
    service_end date,
    description varchar,
    detail varchar,
    amount_usd double not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on table lake.data.senate.disbursements.lines is
'What the Senate paid, line by line, since April 2011

One row per line with an amount: document_id, line_no.
expense_kind Net Payroll Expenses is pay by class, without names: the people
are in salaries, whose amounts are in those lines too, so never add both.
Amounts are positive, refunds negative. Days are as printed, some misprinted.';
comment on column lake.data.senate.disbursements.lines.document_id is
'PDF it is in';
comment on column lake.data.senate.disbursements.lines.line_no is
'Place in the PDF, from 1, without the salaries';
comment on column lake.data.senate.disbursements.lines.page_no is
'Page of the PDF, from 1';
comment on column lake.data.senate.disbursements.lines.account_no is
'Balance sheet it is under, as in accounts';
comment on column lake.data.senate.disbursements.lines.office is
'Office of that account';
comment on column lake.data.senate.disbursements.lines.funding_year is
'Funding year of that account';
comment on column lake.data.senate.disbursements.lines.expense_kind is
'Name of the sum below it; null if it is in none';
comment on column lake.data.senate.disbursements.lines.document_number is
'The Senate''s number for the voucher or payment';
comment on column lake.data.senate.disbursements.lines.document_line_no is
'Line of that document, from 1; only the first has the number in print';
comment on column lake.data.senate.disbursements.lines.posted_date is
'Day it was posted';
comment on column lake.data.senate.disbursements.lines.payee is
'Who was paid, as printed; often a card company or a staff member';
comment on column lake.data.senate.disbursements.lines.service_start is
'First day of the service or the obligation';
comment on column lake.data.senate.disbursements.lines.service_end is
'Last day of it';
comment on column lake.data.senate.disbursements.lines.description is
'What it was for, or the class of pay';
comment on column lake.data.senate.disbursements.lines.detail is
'Lines without an amount below it, as the route of a journey';
comment on column lake.data.senate.disbursements.lines.amount_usd is
'Amount, in dollars';
comment on column lake.data.senate.disbursements.lines.dd_effective_date is
'When GPO says the package was issued';
comment on column lake.data.senate.disbursements.lines.dd_as_at_date is
'When GPO last changed the package';
comment on column lake.data.senate.disbursements.lines.dd_sourced_at is
'When we read GPO''s record of the file';

create table lake.data.senate.disbursements.salaries (
    document_id varchar not null,
    salary_no integer not null,
    page_no integer not null,
    account_no integer not null,
    office varchar not null,
    funding_year varchar,
    period_start date not null,
    period_end date not null,
    employee varchar,
    position varchar,
    days_worked varchar,
    amount_usd double not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on table lake.data.senate.disbursements.salaries is
'What each person in the Senate''s offices was paid, half year by half year

One row per line of pay: document_id, salary_no. A person has one for each
office, position and funding year of the half year. Gross pay of the period, not
a year''s. Without benefits, which lines has by office.';
comment on column lake.data.senate.disbursements.salaries.document_id is
'PDF it is in';
comment on column lake.data.senate.disbursements.salaries.salary_no is
'Place in the PDF among the salaries, from 1';
comment on column lake.data.senate.disbursements.salaries.page_no is
'Page of the PDF, from 1';
comment on column lake.data.senate.disbursements.salaries.account_no is
'Balance sheet it is under, as in accounts';
comment on column lake.data.senate.disbursements.salaries.office is
'Office of that account';
comment on column lake.data.senate.disbursements.salaries.funding_year is
'Funding year of that account';
comment on column lake.data.senate.disbursements.salaries.period_start is
'First day of the report''s period';
comment on column lake.data.senate.disbursements.salaries.period_end is
'Last day of the report''s period';
comment on column lake.data.senate.disbursements.salaries.employee is
'LAST, FIRST MIDDLE as printed; null for pay with no name';
comment on column lake.data.senate.disbursements.salaries.position is
'Title; null if none is printed';
comment on column lake.data.senate.disbursements.salaries.days_worked is
'Days of it worked, as FROM DEC. 16; null if the title has none';
comment on column lake.data.senate.disbursements.salaries.amount_usd is
'Pay, in dollars';
comment on column lake.data.senate.disbursements.salaries.dd_effective_date is
'When GPO says the package was issued';
comment on column lake.data.senate.disbursements.salaries.dd_as_at_date is
'When GPO last changed the package';
comment on column lake.data.senate.disbursements.salaries.dd_sourced_at is
'When we read GPO''s record of the file';

alter table lake.data.senate.disbursements.parsed_documents set sorted by (document_id asc);
alter table lake.data.senate.disbursements.appropriations set sorted by (document_id asc, line_no asc);
alter table lake.data.senate.disbursements.accounts set sorted by (document_id asc, account_no asc);
alter table lake.data.senate.disbursements.account_expenses set sorted by (
    document_id asc, account_no asc, expense_no asc
);
alter table lake.data.senate.disbursements.lines set sorted by (document_id asc, line_no asc);
alter table lake.data.senate.disbursements.salaries set sorted by (document_id asc, salary_no asc);
