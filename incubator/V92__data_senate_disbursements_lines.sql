-- The lines of the Report of the Secretary of the Senate: each payment and each person's pay of the typeset reports
-- since 2011, the balance sheets they are under, and how far each PDF could be read. Written by
-- `dd-clean senate build disbursements`. See docs/knowledge-base/senate/disbursements/clean_tables.md.
create table lake.data.senate.disbursements.parses (
    document_id varchar not null,
    report_id varchar not null,
    parse_status varchar not null,
    parse_problems varchar,
    typed_pages integer[] not null,
    parser_version integer not null,
    sha256 varchar not null,
    page_count integer,
    account_count integer not null,
    line_count integer not null,
    salary_count integer not null,
    sums_checked integer not null,
    sums_reconciled integer not null,
    summary_matches boolean,
    unread_lines varchar[] not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on table lake.data.senate.disbursements.parses is
'How far the lines of each PDF of the reports could be read

One row per PDF that report_parts counts: document_id.
parsed, parsed_with_gaps and checks_failed have rows in accounts, lines and
salaries. checks_failed is mostly the report''s own doing: a sum that is not
that of the lines above it.';
comment on column lake.data.senate.disbursements.parses.document_id is
'File at GPO, as in report_parts';
comment on column lake.data.senate.disbursements.parses.report_id is
'Report it is of, as in reports';
comment on column lake.data.senate.disbursements.parses.parse_status is
'parsed, parsed_with_gaps, checks_failed, unparsed_layout, _scan or not_landed';
comment on column lake.data.senate.disbursements.parses.parse_problems is
'Why it could not be read, or what of it. Null if nothing';
comment on column lake.data.senate.disbursements.parses.typed_pages is
'Pages that are pictures, typed by a person. Empty if none';
comment on column lake.data.senate.disbursements.parses.parser_version is
'Version of the reader; a newer one reads the PDF again';
comment on column lake.data.senate.disbursements.parses.sha256 is
'SHA-256 of the file, in hexadecimal';
comment on column lake.data.senate.disbursements.parses.page_count is
'Pages of the PDF; null until it has landed';
comment on column lake.data.senate.disbursements.parses.account_count is
'Balance sheets read';
comment on column lake.data.senate.disbursements.parses.line_count is
'Rows in lines';
comment on column lake.data.senate.disbursements.parses.salary_count is
'Rows in salaries';
comment on column lake.data.senate.disbursements.parses.sums_checked is
'Sums printed below lines, each compared with its lines';
comment on column lake.data.senate.disbursements.parses.sums_reconciled is
'Of those, the ones equal to the cent';
comment on column lake.data.senate.disbursements.parses.summary_matches is
'Whether appropriations come to the total below them; null if none was read';
comment on column lake.data.senate.disbursements.parses.unread_lines is
'Page and text of each line of print that fits no column. Empty if none';
comment on column lake.data.senate.disbursements.parses.dd_effective_date is
'When GPO says the package was issued';
comment on column lake.data.senate.disbursements.parses.dd_as_at_date is
'When GPO last changed the package';
comment on column lake.data.senate.disbursements.parses.dd_sourced_at is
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
    available_usd decimal(18, 2) not null,
    supplementals_usd decimal(18, 2) not null,
    transfers_usd decimal(18, 2) not null,
    rescissions_usd decimal(18, 2) not null,
    net_expenditures_usd decimal(18, 2) not null,
    receipts_usd decimal(18, 2),
    closing_balance_usd decimal(18, 2) not null,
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
comment on column lake.data.senate.disbursements.appropriations.closing_balance_usd is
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
    office_name varchar not null,
    member_name varchar,
    bioguide_id varchar,
    appropriation_no varchar,
    appropriation varchar not null,
    funding_year varchar,
    first_funding_year integer,
    last_funding_year integer,
    funding_title varchar,
    authorization_usd decimal(18, 2) not null,
    supplementals_usd decimal(18, 2) not null,
    transfers_usd decimal(18, 2) not null,
    rescissions_usd decimal(18, 2),
    available_usd decimal(18, 2) not null,
    net_expenditures_usd decimal(18, 2) not null,
    net_expenditures_to_date_usd decimal(18, 2) not null,
    closing_balance_usd decimal(18, 2) not null,
    line_count integer not null,
    salary_count integer not null,
    salaries_usd decimal(18, 2) not null,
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
comment on column lake.data.senate.disbursements.accounts.office_name is
'Senator, committee, officer or fund, as printed; spelling varies';
comment on column lake.data.senate.disbursements.accounts.member_name is
'Senator whose office, interns or protection it pays, as printed: the surname alone for the last two. Null for others';
comment on column lake.data.senate.disbursements.accounts.bioguide_id is
'Bioguide ID of that Senator, by name and year; null if not one person';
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
comment on column lake.data.senate.disbursements.accounts.closing_balance_usd is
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
    object_class varchar not null,
    object_class_code varchar,
    net_expenditures_usd decimal(18, 2),
    net_expenditures_to_date_usd decimal(18, 2),
    printed_sum_usd decimal(18, 2),
    printed_sum_page_no integer,
    line_count integer not null,
    line_sum_usd decimal(18, 2),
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
comment on column lake.data.senate.disbursements.account_expenses.object_class is
'Kind of expense, as printed, with and for an ampersand';
comment on column lake.data.senate.disbursements.account_expenses.object_class_code is
'Federal object class, two digits as in house.disbursements; null if several';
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
    office_name varchar not null,
    funding_year varchar,
    period_start date not null,
    period_end date not null,
    object_class varchar,
    object_class_code varchar,
    voucher_no varchar,
    voucher_line_no integer,
    transaction_date date,
    payee_name varchar,
    service_start_date date,
    service_end_date date,
    description varchar,
    detail varchar,
    amount_usd decimal(18, 2) not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on table lake.data.senate.disbursements.lines is
'What the Senate paid, line by line, since April 2011

One row per line with an amount: document_id, line_no.
object_class Net Payroll Expenses is pay by class, without names: the people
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
comment on column lake.data.senate.disbursements.lines.office_name is
'Office of that account';
comment on column lake.data.senate.disbursements.lines.funding_year is
'Funding year of that account';
comment on column lake.data.senate.disbursements.lines.period_start is
'First day of the report''s period';
comment on column lake.data.senate.disbursements.lines.period_end is
'Last day of the report''s period';
comment on column lake.data.senate.disbursements.lines.object_class is
'Name of the sum below it; null if it is in none';
comment on column lake.data.senate.disbursements.lines.object_class_code is
'Federal object class, two digits, as in house.disbursements';
comment on column lake.data.senate.disbursements.lines.voucher_no is
'The Senate''s number for the voucher or payment';
comment on column lake.data.senate.disbursements.lines.voucher_line_no is
'Line of that document, from 1; only the first has the number in print';
comment on column lake.data.senate.disbursements.lines.transaction_date is
'Day it was posted';
comment on column lake.data.senate.disbursements.lines.payee_name is
'Who was paid, as printed; often a card company or a staff member';
comment on column lake.data.senate.disbursements.lines.service_start_date is
'First day of the service or the obligation';
comment on column lake.data.senate.disbursements.lines.service_end_date is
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
    office_name varchar not null,
    funding_year varchar,
    period_start date not null,
    period_end date not null,
    employee_name varchar,
    bioguide_id varchar,
    position varchar,
    days_worked varchar,
    amount_usd decimal(18, 2) not null,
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
comment on column lake.data.senate.disbursements.salaries.office_name is
'Office of that account';
comment on column lake.data.senate.disbursements.salaries.funding_year is
'Funding year of that account';
comment on column lake.data.senate.disbursements.salaries.period_start is
'First day of the report''s period';
comment on column lake.data.senate.disbursements.salaries.period_end is
'Last day of the report''s period';
comment on column lake.data.senate.disbursements.salaries.employee_name is
'LAST, FIRST MIDDLE as printed; null for pay with no name';
comment on column lake.data.senate.disbursements.salaries.bioguide_id is
'Bioguide ID of a Senator, by name; null for staff';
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

alter table lake.data.senate.disbursements.parses set sorted by (document_id asc);
alter table lake.data.senate.disbursements.appropriations set sorted by (document_id asc, line_no asc);
alter table lake.data.senate.disbursements.accounts set sorted by (document_id asc, account_no asc);
alter table lake.data.senate.disbursements.account_expenses set sorted by (
    document_id asc, account_no asc, expense_no asc
);
alter table lake.data.senate.disbursements.lines set sorted by (document_id asc, line_no asc);
alter table lake.data.senate.disbursements.salaries set sorted by (document_id asc, salary_no asc);
