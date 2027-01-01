-- The tables only the books of the Statement of Disbursements print, before and after their offices: no CSV has them.
-- table_parses says how each was read and checked. The build fills all.
create table lake.data.house.disbursements.accountability (
    quarter varchar not null,
    period_quarter varchar not null,
    period_start date not null,
    period_end date not null,
    is_current boolean not null,
    opening_balance_usd decimal(18, 2) not null,
    appropriations_usd decimal(18, 2) not null,
    receipts_usd decimal(18, 2) not null,
    available_usd decimal(18, 2) not null,
    disbursements_usd decimal(18, 2) not null,
    architect_usd decimal(18, 2),
    lapsed_usd decimal(18, 2),
    deposited_usd decimal(18, 2) not null,
    total_disbursed_usd decimal(18, 2) not null,
    closing_balance_usd decimal(18, 2) not null,
    document_id varchar not null,
    page_no integer not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on table lake.data.house.disbursements.accountability is
'The House''s Statement of Accountability: its money at the start of a quarter, in, out and at the end

One row per statement: (document_id, period_quarter). Filter is_current for one a quarter
disbursements_usd is net of what revolving funds took in and of bills not yet paid: less than the sum of transactions';
comment on column lake.data.house.disbursements.accountability.quarter is
'Calendar quarter of the book, as 2026Q3';
comment on column lake.data.house.disbursements.accountability.period_quarter is
'Calendar quarter the statement is of: not that of the book where it corrects or repeats the one before';
comment on column lake.data.house.disbursements.accountability.period_start is
'First day of the period as printed';
comment on column lake.data.house.disbursements.accountability.period_end is
'Last day of the period as printed';
comment on column lake.data.house.disbursements.accountability.is_current is
'Whether no later book prints the statement of this quarter again';
comment on column lake.data.house.disbursements.accountability.opening_balance_usd is
'Unexpended balance at the start of the period, in dollars';
comment on column lake.data.house.disbursements.accountability.appropriations_usd is
'Appropriated in the period, in dollars, less what was transferred or taken back: can be below zero';
comment on column lake.data.house.disbursements.accountability.receipts_usd is
'Received for the general fund of the Treasury, Members'' gifts of salary among it, in dollars';
comment on column lake.data.house.disbursements.accountability.available_usd is
'Total funds available, in dollars: the three before together, misprinted in 2015Q3 and 2016Q2';
comment on column lake.data.house.disbursements.accountability.disbursements_usd is
'Disbursements for salaries and expenses and canceled checks, in dollars';
comment on column lake.data.house.disbursements.accountability.architect_usd is
'Transferred to the Architect of the Capitol, in dollars. Null where the statement has no such line';
comment on column lake.data.house.disbursements.accountability.lapsed_usd is
'Lapsed appropriations given back to the Treasury, in dollars. Null where the statement has no such line';
comment on column lake.data.house.disbursements.accountability.deposited_usd is
'Receipts deposited in the general fund, in dollars';
comment on column lake.data.house.disbursements.accountability.total_disbursed_usd is
'Total funds disbursed, in dollars: the four before together';
comment on column lake.data.house.disbursements.accountability.closing_balance_usd is
'Unexpended balance at the end of the period, in dollars';
comment on column lake.data.house.disbursements.accountability.document_id is
'PDF that prints it, as 2026Q3/single_volume; joins documents and pages';
comment on column lake.data.house.disbursements.accountability.page_no is
'Page of the PDF, from 1; joins pages';
comment on column lake.data.house.disbursements.accountability.dd_effective_date is
'Quarter end plus 60 days, by when the House says it publishes';
comment on column lake.data.house.disbursements.accountability.dd_as_at_date is
'When the House last changed the file';
comment on column lake.data.house.disbursements.accountability.dd_sourced_at is
'Start of the scrape that landed the file';

create table lake.data.house.disbursements.appropriations (
    quarter varchar not null,
    period_quarter varchar not null,
    line_no integer not null,
    is_current boolean not null,
    appropriation varchar not null,
    available_years varchar,
    opening_balance_usd decimal(18, 2) not null,
    transfers_usd decimal(18, 2),
    net_disbursements_usd decimal(18, 2),
    closing_balance_usd decimal(18, 2) not null,
    document_id varchar not null,
    page_no integer not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on table lake.data.house.disbursements.appropriations is
'Balance of each House appropriation before and after a quarter, and what was spent of it: the Summary of Transactions

One row per appropriation and its years: (document_id, line_no). Filter is_current for one set a quarter
Its printed totals are the balances of accountability and are left out here';
comment on column lake.data.house.disbursements.appropriations.quarter is
'Calendar quarter of the book, as 2026Q3';
comment on column lake.data.house.disbursements.appropriations.period_quarter is
'Calendar quarter the summary is of: not that of the book where it corrects or repeats the one before';
comment on column lake.data.house.disbursements.appropriations.line_no is
'Place of the row among those of the PDF, from 1';
comment on column lake.data.house.disbursements.appropriations.is_current is
'Whether no later book prints the summary of this quarter again';
comment on column lake.data.house.disbursements.appropriations.appropriation is
'Appropriation or fund, as printed: Members'' Representational Allowance. Names change a little over the years. Two are '
'printed Intern Allowance: here the one they stand under follows, as in Intern Allowance-House Leadership Offices';
comment on column lake.data.house.disbursements.appropriations.available_years is
'Fiscal years it can be spent for: 2026, 2026/2027 or no year. Null where none is printed';
comment on column lake.data.house.disbursements.appropriations.opening_balance_usd is
'Balance before, in dollars';
comment on column lake.data.house.disbursements.appropriations.transfers_usd is
'Appropriated or moved in, in dollars; below zero for what left. Turned to this sign until 2011Q1, which prints what '
'left above zero. Null where the cell is blank';
comment on column lake.data.house.disbursements.appropriations.net_disbursements_usd is
'Spent, in dollars, less what a revolving fund took in: below zero if that was more. From 2013Q4 also counts a '
'balance that lapsed, until then in transfers_usd. Null where the cell is blank';
comment on column lake.data.house.disbursements.appropriations.closing_balance_usd is
'Balance after, in dollars';
comment on column lake.data.house.disbursements.appropriations.document_id is
'PDF that prints it, as 2026Q3/single_volume; joins documents and pages';
comment on column lake.data.house.disbursements.appropriations.page_no is
'Page of the PDF, from 1; joins pages';
comment on column lake.data.house.disbursements.appropriations.dd_effective_date is
'Quarter end plus 60 days, by when the House says it publishes';
comment on column lake.data.house.disbursements.appropriations.dd_as_at_date is
'When the House last changed the file';
comment on column lake.data.house.disbursements.appropriations.dd_sourced_at is
'Start of the scrape that landed the file';

create table lake.data.house.disbursements.general_fund_receipts (
    quarter varchar not null,
    period_quarter varchar not null,
    line_no integer not null,
    is_current boolean not null,
    kind varchar not null,
    member_name varchar,
    amount_usd decimal(18, 2) not null,
    document_id varchar not null,
    page_no integer not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on table lake.data.house.disbursements.general_fund_receipts is
'What the House received for the Treasury in a quarter: its receipts, and what Members gave back of their salary

One row per line: (document_id, line_no). Filter is_current: a quarter then adds up to receipts_usd of accountability';
comment on column lake.data.house.disbursements.general_fund_receipts.quarter is
'Calendar quarter of the book, as 2026Q3';
comment on column lake.data.house.disbursements.general_fund_receipts.period_quarter is
'Calendar quarter the receipts are of: not that of the book where it corrects or repeats the one before';
comment on column lake.data.house.disbursements.general_fund_receipts.line_no is
'Place of the row among those of the PDF, from 1';
comment on column lake.data.house.disbursements.general_fund_receipts.is_current is
'Whether no later book prints the receipts of this quarter again';
comment on column lake.data.house.disbursements.general_fund_receipts.kind is
'miscellaneous (one row a quarter) or gift (a Member''s gift to reduce the public debt)';
comment on column lake.data.house.disbursements.general_fund_receipts.member_name is
'Who gave, as printed: Stefanik, Elise M. Spellings vary. Null but for a gift, and for one of 2022Q4 without a name';
comment on column lake.data.house.disbursements.general_fund_receipts.amount_usd is
'Received, in dollars';
comment on column lake.data.house.disbursements.general_fund_receipts.document_id is
'PDF that prints it, as 2026Q3/single_volume; joins documents and pages';
comment on column lake.data.house.disbursements.general_fund_receipts.page_no is
'Page of the PDF, from 1; joins pages';
comment on column lake.data.house.disbursements.general_fund_receipts.dd_effective_date is
'Quarter end plus 60 days, by when the House says it publishes';
comment on column lake.data.house.disbursements.general_fund_receipts.dd_as_at_date is
'When the House last changed the file';
comment on column lake.data.house.disbursements.general_fund_receipts.dd_sourced_at is
'Start of the scrape that landed the file';

create table lake.data.house.disbursements.allowances (
    quarter varchar not null,
    line_no integer not null,
    period_quarter varchar not null,
    is_current boolean not null,
    allowance_year integer not null,
    member_name varchar not null,
    bioguide_id varchar,
    state varchar not null,
    district varchar not null,
    amount_usd decimal(18, 2) not null,
    organization varchar,
    document_id varchar not null,
    page_no integer not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on table lake.data.house.disbursements.allowances is
'Each Member''s allowance for the year, with state and district: what the office may spend

One row per Member or vacant seat of a book''s table: (document_id, line_no). Filter is_current for one table a quarter
The amount is of the year, or of the part of it served, and repeats each quarter: never add quarters up
Joins offices on quarter and organization, which gives its offices the district as of the book';
comment on column lake.data.house.disbursements.allowances.quarter is
'Calendar quarter of the book, as 2026Q3';
comment on column lake.data.house.disbursements.allowances.line_no is
'Place of the row among those of the PDF, from 1';
comment on column lake.data.house.disbursements.allowances.allowance_year is
'Legislative year of the allowance, January 3 to January 2';
comment on column lake.data.house.disbursements.allowances.period_quarter is
'Calendar quarter the amount is of: before quarter for an amended table, in 2017Q4 that of 2017Q3, in 2017Q3 four '
'rows of the year 2016, given here as 2016Q4';
comment on column lake.data.house.disbursements.allowances.is_current is
'Whether no later book amends this Member''s amount of the quarter';
comment on column lake.data.house.disbursements.allowances.member_name is
'Member as printed: Bishop, Sanford D. Jr. A vacant seat is 20th District of Florida; 2017Q2 has three caucuses';
comment on column lake.data.house.disbursements.allowances.bioguide_id is
'Bioguide ID of that Member, found by name, state and year; null for a vacant seat, or if not just one fits';
comment on column lake.data.house.disbursements.allowances.state is
'Postal code of the state or territory; AA for a caucus. AS and MP where the book has AQ and NMI';
comment on column lake.data.house.disbursements.allowances.district is
'District as two digits, 00 at large; CM for a caucus. Misprinted in 2014 for Shuster (PA 01, not 09) and Gowdy '
'(SC 06, not 04)';
comment on column lake.data.house.disbursements.allowances.amount_usd is
'Allowance, in dollars';
comment on column lake.data.house.disbursements.allowances.organization is
'The Member''s office of that budget year; with quarter joins offices and transactions. Matched by name: null where '
'not exactly one office of the quarter has it, as for a vacant seat';
comment on column lake.data.house.disbursements.allowances.document_id is
'PDF that prints it, as 2026Q3/single_volume; joins documents and pages';
comment on column lake.data.house.disbursements.allowances.page_no is
'Page of the PDF, from 1; joins pages';
comment on column lake.data.house.disbursements.allowances.dd_effective_date is
'Quarter end plus 60 days, by when the House says it publishes';
comment on column lake.data.house.disbursements.allowances.dd_as_at_date is
'When the House last changed the file';
comment on column lake.data.house.disbursements.allowances.dd_sourced_at is
'Start of the scrape that landed the file';

create table lake.data.house.disbursements.mass_communications (
    quarter varchar not null,
    period_quarter varchar not null,
    period_start date not null,
    period_end date not null,
    line_no integer not null,
    is_current boolean not null,
    kind varchar not null,
    member_name varchar not null,
    state varchar,
    district varchar,
    pieces bigint,
    pieces_per_address decimal(18, 4) not null,
    cost_usd decimal(18, 2),
    cost_per_address_usd decimal(18, 4) not null,
    document_id varchar not null,
    page_no integer not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on table lake.data.house.disbursements.mass_communications is
'How much mass mail and how many other mass messages each Member sent in a quarter, and the cost

One row per Member, kind and table: (document_id, line_no). Books amend earlier quarters: filter is_current
The cost is also in transactions, as printing, franked mail or advertising: do not add the two up';
comment on column lake.data.house.disbursements.mass_communications.quarter is
'Calendar quarter of the book, as 2026Q3';
comment on column lake.data.house.disbursements.mass_communications.period_quarter is
'Calendar quarter the messages were sent in: before quarter for an amended row, back to 2009Q1';
comment on column lake.data.house.disbursements.mass_communications.period_start is
'First day of the period as printed';
comment on column lake.data.house.disbursements.mass_communications.period_end is
'Last day of the period as printed; January 2 for a fourth quarter';
comment on column lake.data.house.disbursements.mass_communications.line_no is
'Place of the row among those of the PDF, from 1';
comment on column lake.data.house.disbursements.mass_communications.is_current is
'Whether no later book amends this Member''s row of the period and kind';
comment on column lake.data.house.disbursements.mass_communications.kind is
'mailings (by post), communications (telephone, text, e-mail, internet) or both, the one table until 2011Q1';
comment on column lake.data.house.disbursements.mass_communications.member_name is
'Member as printed, without Honorable: typed by hand, so spellings vary. Two are Rogers, Mike until 2014Q4';
comment on column lake.data.house.disbursements.mass_communications.state is
'State of the Member, from allowances of the period by name. Null where not exactly one name there is the same';
comment on column lake.data.house.disbursements.mass_communications.district is
'District of the Member, two digits, found as state';
comment on column lake.data.house.disbursements.mass_communications.pieces is
'Pieces or messages sent; 0 for none. Null on 3 rows with the cell blank';
comment on column lake.data.house.disbursements.mass_communications.pieces_per_address is
'Pieces for each address of the district, as printed';
comment on column lake.data.house.disbursements.mass_communications.cost_usd is
'Cost in dollars, printing and production with it. Null on 2 rows with the cell blank';
comment on column lake.data.house.disbursements.mass_communications.cost_per_address_usd is
'Cost for each address of the district, in dollars, as printed';
comment on column lake.data.house.disbursements.mass_communications.document_id is
'PDF that prints it, as 2026Q3/single_volume; joins documents and pages';
comment on column lake.data.house.disbursements.mass_communications.page_no is
'Page of the PDF, from 1; joins pages';
comment on column lake.data.house.disbursements.mass_communications.dd_effective_date is
'Quarter end plus 60 days, by when the House says it publishes';
comment on column lake.data.house.disbursements.mass_communications.dd_as_at_date is
'When the House last changed the file';
comment on column lake.data.house.disbursements.mass_communications.dd_sourced_at is
'Start of the scrape that landed the file';

create table lake.data.house.disbursements.excluded_payees (
    quarter varchar not null,
    line_no integer not null,
    period_quarter varchar not null,
    payee_name varchar not null,
    document_id varchar not null,
    page_no integer not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on table lake.data.house.disbursements.excluded_payees is
'Witnesses and others whose names an earlier book left out, as the next one lists them, since 2013Q2

One row per name as printed: (document_id, line_no). The list does not say which payment was meant';
comment on column lake.data.house.disbursements.excluded_payees.quarter is
'Calendar quarter of the book with the list, as 2026Q3';
comment on column lake.data.house.disbursements.excluded_payees.line_no is
'Place of the name in the list, from 1';
comment on column lake.data.house.disbursements.excluded_payees.period_quarter is
'Calendar quarter whose book left the name out';
comment on column lake.data.house.disbursements.excluded_payees.payee_name is
'Name as printed; can repeat in a list';
comment on column lake.data.house.disbursements.excluded_payees.document_id is
'PDF that prints it, as 2026Q3/single_volume; joins documents and pages';
comment on column lake.data.house.disbursements.excluded_payees.page_no is
'Page of the PDF, from 1; joins pages';
comment on column lake.data.house.disbursements.excluded_payees.dd_effective_date is
'Quarter end plus 60 days, by when the House says it publishes';
comment on column lake.data.house.disbursements.excluded_payees.dd_as_at_date is
'When the House last changed the file';
comment on column lake.data.house.disbursements.excluded_payees.dd_sourced_at is
'Start of the scrape that landed the file';

create table lake.data.house.disbursements.employee_index (
    quarter varchar not null,
    line_no integer not null,
    entry_no integer not null,
    employee_name varchar not null,
    cited_printed_page integer not null,
    cited_page_no integer not null,
    document_id varchar not null,
    page_no integer not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on table lake.data.house.disbursements.employee_index is
'The index of each book: on which pages an officer or employee of the House is listed

One row per name and page it gives: (document_id, line_no)
cited_page_no joins pages and office_pages, which has the office: two employees of one name share an entry';
comment on column lake.data.house.disbursements.employee_index.quarter is
'Calendar quarter of the book, as 2026Q3';
comment on column lake.data.house.disbursements.employee_index.line_no is
'Place of the row among those of the PDF, from 1';
comment on column lake.data.house.disbursements.employee_index.entry_no is
'Place of the name in the index, from 1: the same on each row of an entry';
comment on column lake.data.house.disbursements.employee_index.employee_name is
'Name as printed, last name first: SMITH, JOHN A. Without the dot of a last initial, lost in the leader dots';
comment on column lake.data.house.disbursements.employee_index.cited_printed_page is
'Page the index gives: the number printed on it';
comment on column lake.data.house.disbursements.employee_index.cited_page_no is
'The same page as counted in the PDF, from 1; joins pages and office_pages';
comment on column lake.data.house.disbursements.employee_index.document_id is
'PDF that prints it, as 2026Q3/single_volume; joins documents and pages';
comment on column lake.data.house.disbursements.employee_index.page_no is
'Page of the PDF the entry itself is on, from 1';
comment on column lake.data.house.disbursements.employee_index.dd_effective_date is
'Quarter end plus 60 days, by when the House says it publishes';
comment on column lake.data.house.disbursements.employee_index.dd_as_at_date is
'When the House last changed the file';
comment on column lake.data.house.disbursements.employee_index.dd_sourced_at is
'Start of the scrape that landed the file';

create table lake.data.house.disbursements.table_parses (
    document_id varchar not null,
    quarter varchar not null,
    table_name varchar not null,
    parse_status varchar not null,
    first_page integer,
    last_page integer,
    row_count integer,
    checks_made integer,
    checks_passed integer,
    failed_checks varchar[] not null,
    unread_lines varchar[] not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on table lake.data.house.disbursements.table_parses is
'How each table a book prints before and after its offices was read, and whether it agrees with the rest of the book

One row per PDF and table: (document_id, table_name). parses says the same of the lines of the offices';
comment on column lake.data.house.disbursements.table_parses.document_id is
'PDF, as 2026Q3/single_volume; joins documents and pages';
comment on column lake.data.house.disbursements.table_parses.quarter is
'Calendar quarter of the PDF, as 2026Q3';
comment on column lake.data.house.disbursements.table_parses.table_name is
'Table of this schema the rows are in, as allowances';
comment on column lake.data.house.disbursements.table_parses.parse_status is
'parsed (every line read, every check passed), checks_failed (see failed_checks), parsed_with_gaps (see unread_lines), '
'not_printed (the book has no such table) or part_of_book (not read: a volume repeats the whole book)';
comment on column lake.data.house.disbursements.table_parses.first_page is
'First page of the PDF with the table, from 1; null if not read or printed';
comment on column lake.data.house.disbursements.table_parses.last_page is
'Last page of the PDF with the table';
comment on column lake.data.house.disbursements.table_parses.row_count is
'Rows read, the totals left out of the table among them; 0 for a list that says it is empty. Null if not read';
comment on column lake.data.house.disbursements.table_parses.checks_made is
'Sums compared with printed ones; for allowances whether all 441 seats are there, for mail whether the averages agree, '
'for the index whether a page has the name. 0 where the book gives nothing to check';
comment on column lake.data.house.disbursements.table_parses.checks_passed is
'Of those, the ones that held';
comment on column lake.data.house.disbursements.table_parses.failed_checks is
'Each of the others, with both figures. Empty if none';
comment on column lake.data.house.disbursements.table_parses.unread_lines is
'Page and text of each line of the table that could not be read. Empty if none';
comment on column lake.data.house.disbursements.table_parses.dd_effective_date is
'Quarter end plus 60 days, by when the House says it publishes';
comment on column lake.data.house.disbursements.table_parses.dd_as_at_date is
'When the House last changed the file';
comment on column lake.data.house.disbursements.table_parses.dd_sourced_at is
'Start of the scrape that landed the file';

comment on column lake.data.house.disbursements.parses.last_page is
'Last page of the PDF with offices. The tables after them: table_parses';

-- Last: sqlfluff's duckdb dialect stops linting at the first set sorted by.
alter table lake.data.house.disbursements.accountability set sorted by (document_id, period_quarter);
alter table lake.data.house.disbursements.appropriations set sorted by (document_id, line_no);
alter table lake.data.house.disbursements.general_fund_receipts set sorted by (document_id, line_no);
alter table lake.data.house.disbursements.allowances set sorted by (document_id, line_no);
alter table lake.data.house.disbursements.mass_communications set sorted by (document_id, line_no);
alter table lake.data.house.disbursements.excluded_payees set sorted by (document_id, line_no);
alter table lake.data.house.disbursements.employee_index set sorted by (document_id, line_no);
alter table lake.data.house.disbursements.table_parses set sorted by (document_id, table_name);
