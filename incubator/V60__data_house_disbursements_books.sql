-- The lines of the books of 2009 Q3 to 2015 Q4, which have no CSVs, join those of the CSVs: transactions, totals and
-- summary get the appropriation and page only a book states, and parses says how each was read. The build refills all.
drop table lake.data.house.disbursements.transactions;
drop table lake.data.house.disbursements.totals;
drop table lake.data.house.disbursements.summary;

create table lake.data.house.disbursements.transactions (
    quarter varchar not null,
    quarter_start date not null,
    line_no integer not null,
    organization varchar not null,
    office_name varchar not null,
    budget_year integer not null,
    budget_year_type varchar,
    organization_code varchar,
    member_name varchar,
    coded_district varchar,
    appropriation varchar,
    program varchar not null,
    program_code varchar,
    object_class varchar not null,
    object_class_code varchar,
    object_code varchar,
    description varchar,
    transaction_date date,
    transaction_code varchar,
    transaction_code_name varchar,
    voucher_no varchar,
    payee_name varchar,
    payee_printed varchar,
    card_merchant varchar,
    vendor_id varchar,
    service_start_date date,
    service_end_date date,
    amount_usd decimal(18, 2) not null,
    repair varchar,
    file_name varchar not null,
    document_id varchar not null,
    page_no integer,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on table lake.data.house.disbursements.transactions is
'Every payment, payroll entry and adjustment charged to a House office since 2009Q3

One row per line: (quarter, line_no). From the detail CSVs, and until 2015Q4, which has none, from the text of the book
Sum amount_usd freely: totals are in totals. parses says whether a book was read whole and adds up
Rows can repeat in full, over 2,000 a quarter until 2010Q3; the source does not say which are mistakes
It sums to more than the book''s Statement of Accountability, which is net';
comment on column lake.data.house.disbursements.transactions.quarter is
'Calendar quarter of the report, as 2026Q3';
comment on column lake.data.house.disbursements.transactions.quarter_start is
'First day of quarter, for date arithmetic and charts';
comment on column lake.data.house.disbursements.transactions.line_no is
'Place of the row in the CSV from 1, its header apart; to 2015Q4 among the lines, summary lines and totals of the '
'book. It has gaps';
comment on column lake.data.house.disbursements.transactions.organization is
'Office under one budget year, as sent: 2026 HON. ADAM SMITH, FISCAL YEAR 2026 CLERK OF THE HOUSE. Has its commas '
'until 2015Q4';
comment on column lake.data.house.disbursements.transactions.office_name is
'organization without its year, single-spaced: groups an office over budget years. Spellings vary';
comment on column lake.data.house.disbursements.transactions.budget_year is
'Budget year charged, from organization. Late bills are charged to earlier years than that of the quarter';
comment on column lake.data.house.disbursements.transactions.budget_year_type is
'legislative (January 3 to January 2) or fiscal (from October 1). Null before 2022Q4 where organization does not '
'tell: neither HON. nor FISCAL YEAR';
comment on column lake.data.house.disbursements.transactions.organization_code is
'Code of the office: LA04JOM is Louisiana 4 and three characters. Null before 2022Q4 and on rows without one, '
'mostly government contributions';
comment on column lake.data.house.disbursements.transactions.member_name is
'Member whose office it is: office_name after HON. Null for every other office, caucuses and vacant seats (18TH '
'DISTRICT OF TEXAS) included';
comment on column lake.data.house.disbursements.transactions.coded_district is
'State and district in the code of a Member''s or vacant seat''s office: LA04, 00 at large, AQ American Samoa. '
'Often a former district until 2025Q2: do not join on it before 2025Q3. Null for other offices and before 2022Q4';
comment on column lake.data.house.disbursements.transactions.appropriation is
'Heading of the book the row is under, as MEMBERS REPRESENTATIONAL ALLOW: the fund it is paid from. Spellings change. '
'Six books leave headings out, put back here: repair marks those rows. Null on the few rows from 2016Q1 not found in '
'the book';
comment on column lake.data.house.disbursements.transactions.program is
'Program charged, single-spaced: OFFICIAL EXPENSES OF MEMBERS, INTERN ALLOWANCES';
comment on column lake.data.house.disbursements.transactions.program_code is
'Code of program, as OTHER. Null before 2022Q4';
comment on column lake.data.house.disbursements.transactions.object_class is
'Kind of spending, one of 14, single-spaced: TRAVEL, RENT COMMUNICATION UTILITIES (without the commas of the book)';
comment on column lake.data.house.disbursements.transactions.object_class_code is
'Two-digit federal object class: 11 pay, 21 travel. FRANKED MAIL shares 23 with rent. Null before 2022Q4';
comment on column lake.data.house.disbursements.transactions.object_code is
'Four-digit budget object code of the House, finer than object_class_code. Null before 2022Q4';
comment on column lake.data.house.disbursements.transactions.description is
'What was bought, from the object code; in pay the job title, with (OTHER COMPENSATION) or (OVERTIME). Null on 5 '
'rows';
comment on column lake.data.house.disbursements.transactions.transaction_date is
'Day the entry was made in the House''s system. Null on nearly all pay. The book prints no year: until 2015Q4 it is '
'that of the quarter, and null on 17 rows of another month';
comment on column lake.data.house.disbursements.transactions.transaction_code is
'AP, AR or GL; null on pay before 2022Q4, GL after. Until 2010Q3 one of 31 older codes, as P1 or HV';
comment on column lake.data.house.disbursements.transactions.transaction_code_name is
'Accounts Payable, Accounts Receivable or General Ledger; of an older code, what the House says replaced it. Null '
'for IV, JV, P3 and VS, of which it says nothing';
comment on column lake.data.house.disbursements.transactions.voucher_no is
'Voucher or document number. A GL charge''s first letters say what for: EMS telecommunications, FLG flags. The '
'book pads a number with zeros to 8 digits';
comment on column lake.data.house.disbursements.transactions.payee_name is
'Who was paid: a vendor, an employee (last name first), a Member. Single-spaced, a space for a comma: SMITH JOHN A. '
'Null on internal GL charges';
comment on column lake.data.house.disbursements.transactions.payee_printed is
'payee_name as the book prints it, a comma after the last name: SMITH, JOHN A. Until 2010Q3 DO is the payee of the '
'line above, filled in but on 10 rows. Null where payee_name or page_no is';
comment on column lake.data.house.disbursements.transactions.card_merchant is
'Merchant of a House card purchase, where payee_name adds one to CITI PCARD or CITIBANK. Cut short by the source';
comment on column lake.data.house.disbursements.transactions.vendor_id is
'House''s number of the payee, zeros in front dropped; MEM, state, district and letters for a Member. Null for '
'employees and before 2022Q4. 33707 is Citibank';
comment on column lake.data.house.disbursements.transactions.service_start_date is
'First day the goods or services are for. Until 2015Q4 two digits of the year are printed: 70 to 99 are read as '
'19xx, all others as 20xx';
comment on column lake.data.house.disbursements.transactions.service_end_date is
'Last day they are for; can be years ahead, or before the start, as sent';
comment on column lake.data.house.disbursements.transactions.amount_usd is
'Dollars charged to the office; below zero for a refund or correction';
comment on column lake.data.house.disbursements.transactions.repair is
'What the build mended in the row: cells_shifted (a comma in the payee had split it), century (a service date sent '
'with the year 0026, 1818 or 3019) or appropriation_inferred (the book leaves the heading out and prints the row under '
'the one before: appropriation is told by program or office). Several stand with a comma between. Null where nothing';
comment on column lake.data.house.disbursements.transactions.file_name is
'File the row is from, a CSV or to 2015Q4 the book; joins files, which has its address';
comment on column lake.data.house.disbursements.transactions.document_id is
'Book that prints the row; joins documents, pages and, with organization, office_pages';
comment on column lake.data.house.disbursements.transactions.page_no is
'Page of the book''s PDF, from 1, that prints the row; joins pages. Null where appropriation is';
comment on column lake.data.house.disbursements.transactions.dd_effective_date is
'Quarter end plus 60 days, by when the House says it publishes';
comment on column lake.data.house.disbursements.transactions.dd_as_at_date is
'When the House last changed the file';
comment on column lake.data.house.disbursements.transactions.dd_sourced_at is
'Start of the scrape that landed the file';

create table lake.data.house.disbursements.totals (
    quarter varchar not null,
    quarter_start date not null,
    file_kind varchar not null,
    line_no integer not null,
    organization varchar not null,
    office_name varchar not null,
    total_of varchar not null,
    appropriation varchar,
    program varchar,
    object_class varchar,
    amount_usd decimal(18, 2) not null,
    ytd_amount_usd decimal(18, 2),
    repair varchar,
    file_name varchar not null,
    document_id varchar not null,
    page_no integer,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on table lake.data.house.disbursements.totals is
'The totals the House prints among its rows, used to check the build

One row per printed total: (quarter, file_kind, line_no). Never add them up across total_of
An office or program can have several, one per appropriation: sum them';
comment on column lake.data.house.disbursements.totals.quarter is
'Calendar quarter of the report, as 2026Q3';
comment on column lake.data.house.disbursements.totals.quarter_start is
'First day of quarter, for date arithmetic and charts';
comment on column lake.data.house.disbursements.totals.file_kind is
'CSV the total is printed in: detail or summary. Until 2015Q4 the part of the office in the book: its lines or the '
'summary before them';
comment on column lake.data.house.disbursements.totals.line_no is
'Place of the row in the CSV from 1, its header apart; to 2015Q4 among the lines, summary lines and totals of the '
'book. It has gaps';
comment on column lake.data.house.disbursements.totals.organization is
'Office under one budget year, as sent: 2026 HON. ADAM SMITH, FISCAL YEAR 2026 CLERK OF THE HOUSE. Has its commas '
'until 2015Q4';
comment on column lake.data.house.disbursements.totals.office_name is
'organization without its year, single-spaced: groups an office over budget years. Spellings vary';
comment on column lake.data.house.disbursements.totals.total_of is
'What it adds up: object_class (within a program, detail only), program or office';
comment on column lake.data.house.disbursements.totals.appropriation is
'Heading of the book the row is under, as MEMBERS REPRESENTATIONAL ALLOW: the fund it is paid from. Spellings change. '
'Six books leave headings out, put back here: repair marks those rows. Null on a few rows of 2016Q1 not found in the book';
comment on column lake.data.house.disbursements.totals.program is
'Program added up, single-spaced; null for an office';
comment on column lake.data.house.disbursements.totals.object_class is
'Kind of spending added up, single-spaced; null for a program or an office';
comment on column lake.data.house.disbursements.totals.amount_usd is
'Total of the quarter, in dollars';
comment on column lake.data.house.disbursements.totals.ytd_amount_usd is
'Total of the budget year to the end of the quarter; null where file_kind is detail';
comment on column lake.data.house.disbursements.totals.repair is
'appropriation_inferred where the book leaves the heading out, so the build tells it. Null where nothing was mended';
comment on column lake.data.house.disbursements.totals.file_name is
'File the row is from, a CSV or to 2015Q4 the book; joins files, which has its address';
comment on column lake.data.house.disbursements.totals.document_id is
'Book that prints the row; joins documents and pages';
comment on column lake.data.house.disbursements.totals.page_no is
'Page of the book''s PDF, from 1, that prints the row; joins pages. Null where appropriation is';
comment on column lake.data.house.disbursements.totals.dd_effective_date is
'Quarter end plus 60 days, by when the House says it publishes';
comment on column lake.data.house.disbursements.totals.dd_as_at_date is
'When the House last changed the file';
comment on column lake.data.house.disbursements.totals.dd_sourced_at is
'Start of the scrape that landed the file';

create table lake.data.house.disbursements.summary (
    quarter varchar not null,
    quarter_start date not null,
    line_no integer not null,
    organization varchar not null,
    office_name varchar not null,
    budget_year integer not null,
    budget_year_type varchar,
    member_name varchar,
    appropriation varchar,
    program varchar,
    object_class varchar not null,
    amount_usd decimal(18, 2) not null,
    ytd_amount_usd decimal(18, 2) not null,
    repair varchar,
    file_name varchar not null,
    document_id varchar not null,
    page_no integer,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on table lake.data.house.disbursements.summary is
'Spending by office, program and kind, for the quarter and the budget year to date, since 2009Q3

One row per line: (quarter, line_no). From the summary CSVs, until 2015Q4 from the summaries the book prints
Incomplete: it leaves out most offices of earlier budget years, so use transactions for totals
An office, program and object_class can have several rows, one per appropriation: sum them';
comment on column lake.data.house.disbursements.summary.quarter is
'Calendar quarter of the report, as 2026Q3';
comment on column lake.data.house.disbursements.summary.quarter_start is
'First day of quarter, for date arithmetic and charts';
comment on column lake.data.house.disbursements.summary.line_no is
'Place of the row in the CSV from 1, its header apart; to 2015Q4 among the lines, summary lines and totals of the '
'book. It has gaps';
comment on column lake.data.house.disbursements.summary.organization is
'Office under one budget year, as sent: 2026 HON. ADAM SMITH, FISCAL YEAR 2026 CLERK OF THE HOUSE. Has its commas '
'until 2015Q4';
comment on column lake.data.house.disbursements.summary.office_name is
'organization without its year, single-spaced: groups an office over budget years. Spellings vary';
comment on column lake.data.house.disbursements.summary.budget_year is
'Budget year charged, from organization. Late bills are charged to earlier years than that of the quarter';
comment on column lake.data.house.disbursements.summary.budget_year_type is
'legislative (January 3 to January 2) or fiscal (from October 1). Null before 2022Q4 where organization does not '
'tell: neither HON. nor FISCAL YEAR';
comment on column lake.data.house.disbursements.summary.member_name is
'Member whose office it is: office_name after HON. Null for every other office, caucuses and vacant seats (18TH '
'DISTRICT OF TEXAS) included';
comment on column lake.data.house.disbursements.summary.appropriation is
'Heading of the book the row is under, as MEMBERS REPRESENTATIONAL ALLOW: the fund it is paid from. Spellings change. '
'Six books leave headings out, put back here: repair marks those rows. Null on a few rows of 2016Q1 not found in the book';
comment on column lake.data.house.disbursements.summary.program is
'Program charged, single-spaced: OFFICIAL EXPENSES OF MEMBERS, INTERN ALLOWANCES. Null on 10 rows until 2010Q3, '
'where the book prints none';
comment on column lake.data.house.disbursements.summary.object_class is
'Kind of spending, one of 14, single-spaced: TRAVEL, RENT COMMUNICATION UTILITIES (without the commas of the book)';
comment on column lake.data.house.disbursements.summary.amount_usd is
'Spent in the quarter, in dollars';
comment on column lake.data.house.disbursements.summary.ytd_amount_usd is
'Spent of the budget year to the end of the quarter, in dollars';
comment on column lake.data.house.disbursements.summary.repair is
'appropriation_inferred where the book leaves the heading out, so the build tells it. Null where nothing was mended';
comment on column lake.data.house.disbursements.summary.file_name is
'File the row is from, a CSV or to 2015Q4 the book; joins files, which has its address';
comment on column lake.data.house.disbursements.summary.document_id is
'Book that prints the row; joins documents and pages';
comment on column lake.data.house.disbursements.summary.page_no is
'Page of the book''s PDF, from 1, that prints the row; joins pages. Null where appropriation is';
comment on column lake.data.house.disbursements.summary.dd_effective_date is
'Quarter end plus 60 days, by when the House says it publishes';
comment on column lake.data.house.disbursements.summary.dd_as_at_date is
'When the House last changed the file';
comment on column lake.data.house.disbursements.summary.dd_sourced_at is
'Start of the scrape that landed the file';

create table lake.data.house.disbursements.parses (
    document_id varchar not null,
    quarter varchar not null,
    parse_status varchar not null,
    first_page integer,
    last_page integer,
    transaction_count integer,
    summary_count integer,
    total_count integer,
    office_count integer,
    offices_reconciled integer,
    sums_checked integer,
    sums_reconciled integer,
    unreconciled varchar[] not null,
    unread_lines varchar[] not null,
    csv_row_count integer,
    csv_rows_located integer,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on table lake.data.house.disbursements.parses is
'How each PDF of the Statement of Disbursements was read into rows, and whether they add up to its printed totals

One row per PDF: document_id. Until 2015Q4 the book is where the rows come from; after, it gives the rows of the CSVs
their appropriation and page';
comment on column lake.data.house.disbursements.parses.document_id is
'PDF, as 2012Q3/single_volume; joins documents and pages';
comment on column lake.data.house.disbursements.parses.quarter is
'Calendar quarter of the report, as 2026Q3';
comment on column lake.data.house.disbursements.parses.parse_status is
'parsed (every line read, every sum right), checks_failed (every line read, a sum off: see unreconciled), '
'parsed_with_gaps (see unread_lines), unparsed_layout (no line found) or part_of_book (a volume, not read)';
comment on column lake.data.house.disbursements.parses.first_page is
'First page of the PDF with offices, from 1; null, as all counts, for a PDF not read';
comment on column lake.data.house.disbursements.parses.last_page is
'Last page of the PDF with offices. Mail and allowance tables and the index follow: only pages has them';
comment on column lake.data.house.disbursements.parses.transaction_count is
'Lines of payments read';
comment on column lake.data.house.disbursements.parses.summary_count is
'Lines of summaries read';
comment on column lake.data.house.disbursements.parses.total_count is
'Totals read';
comment on column lake.data.house.disbursements.parses.office_count is
'Offices with transactions';
comment on column lake.data.house.disbursements.parses.offices_reconciled is
'Of those, the offices whose transactions add up to every total printed for them, their programs and object classes';
comment on column lake.data.house.disbursements.parses.sums_checked is
'Sums compared with the printed totals: of each office, program and object class of transactions and summary';
comment on column lake.data.house.disbursements.parses.sums_reconciled is
'Of those, the ones equal to the cent';
comment on column lake.data.house.disbursements.parses.unreconciled is
'Each of the others, with both figures. Empty if none';
comment on column lake.data.house.disbursements.parses.unread_lines is
'Page and text of each line among the offices that could not be read. Empty if none';
comment on column lake.data.house.disbursements.parses.csv_row_count is
'Rows of transactions, summary and totals the quarter''s CSVs gave. Null until 2015Q4 and for a volume';
comment on column lake.data.house.disbursements.parses.csv_rows_located is
'Of those, the rows found as one line of the book, which have a page_no';
comment on column lake.data.house.disbursements.parses.dd_effective_date is
'Quarter end plus 60 days, by when the House says it publishes';
comment on column lake.data.house.disbursements.parses.dd_as_at_date is
'When the House last changed the file';
comment on column lake.data.house.disbursements.parses.dd_sourced_at is
'Start of the scrape that landed the file';

comment on table lake.data.house.disbursements.offices is
'What each House office spent in a quarter, out of one budget year, since 2009Q3

One row per office with transactions or a summary: (quarter, organization)
An office has a row for each budget year it paid bills of: sum over budget_year for the quarter''s spending';
comment on column lake.data.house.disbursements.offices.organization is
'Office under one budget year, as sent: 2026 HON. ADAM SMITH, FISCAL YEAR 2026 CLERK OF THE HOUSE. Has its commas '
'until 2015Q4';
comment on column lake.data.house.disbursements.offices.transaction_count is
'Rows of transactions; 0 where only the summary has the office';
comment on column lake.data.house.disbursements.offices.amount_usd is
'Sum of its transactions, in dollars; equal to its printed total but where parses says otherwise. Null where it has '
'none';
comment on column lake.data.house.disbursements.offices.summary_amount_usd is
'Sum of its rows of summary. Null where the summary leaves the office out; differs from amount_usd in a few';
comment on table lake.data.house.disbursements.office_pages is
'The pages of the quarterly book that print an office: its transactions, or only its heading or totals

One row per book, page and office: (document_id, page_no, organization). Most pages have one or two offices
Found by the office''s heading in the text of pages, and carried to a next page that has none';
comment on table lake.data.house.disbursements.pages is
'The text of every page of the Statement of Disbursements PDFs, for search and for what no other table has

One row per page: (document_id, page_no). Join office_pages for the pages of an office
Volumes repeat the pages of their quarter''s whole book: filter document_id like ''%/single_volume''';

-- Last: sqlfluff's duckdb dialect stops linting at the first set sorted by.
alter table lake.data.house.disbursements.transactions set sorted by (quarter, line_no);
alter table lake.data.house.disbursements.totals set sorted by (quarter, file_kind, line_no);
alter table lake.data.house.disbursements.summary set sorted by (quarter, line_no);
alter table lake.data.house.disbursements.parses set sorted by (document_id);
