-- The Statement of Disbursements of the House, cleaned: what `dd-clean house build disbursements` writes from
-- raw.house.disbursements. The rows of its CSVs by kind, each office's spending, and the text of its books. See
-- docs/knowledge-base/house/disbursements/clean_tables.md.
create schema lake.data.house.disbursements;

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
    card_merchant varchar,
    vendor_id varchar,
    service_start_date date,
    service_end_date date,
    amount_usd decimal(18, 2) not null,
    repair varchar,
    file_name varchar not null,
    document_id varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on table lake.data.house.disbursements.transactions is
'Every payment, payroll entry and adjustment charged to a House office since 2016

One row per DETAIL line of the detail CSVs: (quarter, line_no). Sum amount_usd freely: totals are in totals
Rows can repeat in full, 6 to 79 a quarter; the source does not say which are mistakes
It sums to more than the book''s Statement of Accountability, which is net';
comment on column lake.data.house.disbursements.transactions.quarter is
'Calendar quarter of the report, as 2026Q3';
comment on column lake.data.house.disbursements.transactions.quarter_start is
'First day of quarter, for date arithmetic and charts';
comment on column lake.data.house.disbursements.transactions.line_no is
'Place of the row in the CSV from 1, its header apart. Totals are in totals, so it has gaps';
comment on column lake.data.house.disbursements.transactions.organization is
'Office under one budget year, as sent: 2026 HON. ADAM SMITH, FISCAL YEAR 2026 CLERK OF THE HOUSE';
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
comment on column lake.data.house.disbursements.transactions.program is
'Program charged, single-spaced: OFFICIAL EXPENSES OF MEMBERS, INTERN ALLOWANCES';
comment on column lake.data.house.disbursements.transactions.program_code is
'Code of program, as OTHER. Null before 2022Q4';
comment on column lake.data.house.disbursements.transactions.object_class is
'Kind of spending, one of 12, single-spaced: TRAVEL, RENT COMMUNICATION UTILITIES (the source drops commas)';
comment on column lake.data.house.disbursements.transactions.object_class_code is
'Two-digit federal object class: 11 pay, 21 travel. FRANKED MAIL shares 23 with rent. Null before 2022Q4';
comment on column lake.data.house.disbursements.transactions.object_code is
'Four-digit budget object code of the House, finer than object_class_code. Null before 2022Q4';
comment on column lake.data.house.disbursements.transactions.description is
'What was bought, from the object code; in pay the job title, with (OTHER COMPENSATION) or (OVERTIME). Null on 2 '
'rows';
comment on column lake.data.house.disbursements.transactions.transaction_date is
'Day the entry was made in the House''s system. Null on nearly all pay';
comment on column lake.data.house.disbursements.transactions.transaction_code is
'AP, AR or GL; null on pay before 2022Q4, GL after';
comment on column lake.data.house.disbursements.transactions.transaction_code_name is
'Accounts Payable, Accounts Receivable or General Ledger';
comment on column lake.data.house.disbursements.transactions.voucher_no is
'Voucher or document number. A GL charge''s first letters say what for: EMS telecommunications, FLG flags. The '
'book pads a number with zeros to 8 digits';
comment on column lake.data.house.disbursements.transactions.payee_name is
'Who was paid: a vendor, an employee, a Member. Null on internal GL charges. The source has spaces for commas';
comment on column lake.data.house.disbursements.transactions.card_merchant is
'Merchant of a House card purchase, where payee_name adds one to CITI PCARD or CITIBANK. Cut short by the source';
comment on column lake.data.house.disbursements.transactions.vendor_id is
'House''s number of the payee, zeros in front dropped; MEM, state, district and letters for a Member. Null for '
'employees and before 2022Q4. 33707 is Citibank';
comment on column lake.data.house.disbursements.transactions.service_start_date is
'First day the goods or services are for';
comment on column lake.data.house.disbursements.transactions.service_end_date is
'Last day they are for; can be years ahead, or before the start, as sent';
comment on column lake.data.house.disbursements.transactions.amount_usd is
'Dollars charged to the office; below zero for a refund or correction';
comment on column lake.data.house.disbursements.transactions.repair is
'What the build mended in the row: cells_shifted (a comma in the payee had split it) or century (a service date '
'sent with the year 0026, 1818 or 3019). Null where nothing';
comment on column lake.data.house.disbursements.transactions.file_name is
'CSV the row is from; joins files, which has its address';
comment on column lake.data.house.disbursements.transactions.document_id is
'Book that prints the row; joins documents, pages and, with organization, office_pages';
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
    program varchar,
    object_class varchar,
    amount_usd decimal(18, 2) not null,
    ytd_amount_usd decimal(18, 2),
    file_name varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on table lake.data.house.disbursements.totals is
'The totals the House prints among the rows of its CSVs, used to check the build

One row per printed total: (quarter, file_kind, line_no). Never add them up across total_of
An office or program can have several, one per appropriation, which the source does not name: sum them';
comment on column lake.data.house.disbursements.totals.quarter is
'Calendar quarter of the report, as 2026Q3';
comment on column lake.data.house.disbursements.totals.quarter_start is
'First day of quarter, for date arithmetic and charts';
comment on column lake.data.house.disbursements.totals.file_kind is
'CSV the total is printed in: detail or summary';
comment on column lake.data.house.disbursements.totals.line_no is
'Place of the row in that CSV from 1, its header apart';
comment on column lake.data.house.disbursements.totals.organization is
'Office under one budget year, as sent: 2026 HON. ADAM SMITH, FISCAL YEAR 2026 CLERK OF THE HOUSE';
comment on column lake.data.house.disbursements.totals.office_name is
'organization without its year, single-spaced: groups an office over budget years. Spellings vary';
comment on column lake.data.house.disbursements.totals.total_of is
'What it adds up: object_class (within a program, detail only), program or office';
comment on column lake.data.house.disbursements.totals.program is
'Program added up, single-spaced; null for an office';
comment on column lake.data.house.disbursements.totals.object_class is
'Kind of spending added up, single-spaced; null for a program or an office';
comment on column lake.data.house.disbursements.totals.amount_usd is
'Total of the quarter, in dollars';
comment on column lake.data.house.disbursements.totals.ytd_amount_usd is
'Total of the budget year to the end of the quarter; null in the detail CSVs, which have none';
comment on column lake.data.house.disbursements.totals.file_name is
'CSV the row is from; joins files, which has its address';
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
    program varchar not null,
    object_class varchar not null,
    amount_usd decimal(18, 2) not null,
    ytd_amount_usd decimal(18, 2) not null,
    file_name varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on table lake.data.house.disbursements.summary is
'Spending by office, program and kind, for the quarter and the budget year to date

One row per line of the summary CSVs: (quarter, line_no)
Incomplete: it leaves out most offices of earlier budget years, so use transactions for totals
An office, program and object_class can have several rows, one per appropriation: sum them';
comment on column lake.data.house.disbursements.summary.quarter is
'Calendar quarter of the report, as 2026Q3';
comment on column lake.data.house.disbursements.summary.quarter_start is
'First day of quarter, for date arithmetic and charts';
comment on column lake.data.house.disbursements.summary.line_no is
'Place of the row in the CSV from 1, its header apart. Totals are in totals, so it has gaps';
comment on column lake.data.house.disbursements.summary.organization is
'Office under one budget year, as sent: 2026 HON. ADAM SMITH, FISCAL YEAR 2026 CLERK OF THE HOUSE';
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
comment on column lake.data.house.disbursements.summary.program is
'Program charged, single-spaced: OFFICIAL EXPENSES OF MEMBERS, INTERN ALLOWANCES';
comment on column lake.data.house.disbursements.summary.object_class is
'Kind of spending, one of 12, single-spaced: TRAVEL, RENT COMMUNICATION UTILITIES (the source drops commas)';
comment on column lake.data.house.disbursements.summary.amount_usd is
'Spent in the quarter, in dollars';
comment on column lake.data.house.disbursements.summary.ytd_amount_usd is
'Spent of the budget year to the end of the quarter, in dollars';
comment on column lake.data.house.disbursements.summary.file_name is
'CSV the row is from; joins files, which has its address';
comment on column lake.data.house.disbursements.summary.dd_effective_date is
'Quarter end plus 60 days, by when the House says it publishes';
comment on column lake.data.house.disbursements.summary.dd_as_at_date is
'When the House last changed the file';
comment on column lake.data.house.disbursements.summary.dd_sourced_at is
'Start of the scrape that landed the file';

create table lake.data.house.disbursements.offices (
    quarter varchar not null,
    quarter_start date not null,
    organization varchar not null,
    office_name varchar not null,
    budget_year integer not null,
    budget_year_type varchar,
    organization_codes varchar[] not null,
    member_name varchar,
    bioguide_id varchar,
    coded_district varchar,
    transaction_count integer not null,
    amount_usd decimal(18, 2),
    summary_amount_usd decimal(18, 2),
    document_id varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on table lake.data.house.disbursements.offices is
'What each House office spent in a quarter, out of one budget year

One row per office in either CSV: (quarter, organization)
An office has a row for each budget year it paid bills of: sum over budget_year for the quarter''s spending';
comment on column lake.data.house.disbursements.offices.quarter is
'Calendar quarter of the report, as 2026Q3';
comment on column lake.data.house.disbursements.offices.quarter_start is
'First day of quarter, for date arithmetic and charts';
comment on column lake.data.house.disbursements.offices.organization is
'Office under one budget year, as sent: 2026 HON. ADAM SMITH, FISCAL YEAR 2026 CLERK OF THE HOUSE';
comment on column lake.data.house.disbursements.offices.office_name is
'organization without its year, single-spaced: groups an office over budget years. Spellings vary';
comment on column lake.data.house.disbursements.offices.budget_year is
'Budget year charged, from organization. Late bills are charged to earlier years than that of the quarter';
comment on column lake.data.house.disbursements.offices.budget_year_type is
'legislative (January 3 to January 2) or fiscal (from October 1). Null before 2022Q4 where organization does not '
'tell: neither HON. nor FISCAL YEAR';
comment on column lake.data.house.disbursements.offices.organization_codes is
'Codes its transactions carry: one, two for the 2023 Speaker. Empty before 2022Q4 and where none has one';
comment on column lake.data.house.disbursements.offices.member_name is
'Member whose office it is: office_name after HON. Null for every other office, caucuses and vacant seats (18TH '
'DISTRICT OF TEXAS) included';
comment on column lake.data.house.disbursements.offices.bioguide_id is
'Bioguide ID of that Member, found by name and budget year; null if not just one fits';
comment on column lake.data.house.disbursements.offices.coded_district is
'State and district in the code of a Member''s or vacant seat''s office: LA04, 00 at large, AQ American Samoa. '
'Often a former district until 2025Q2: do not join on it before 2025Q3. Null for other offices and before 2022Q4';
comment on column lake.data.house.disbursements.offices.transaction_count is
'Rows of transactions; 0 where only the summary CSV has the office';
comment on column lake.data.house.disbursements.offices.amount_usd is
'Sum of its transactions, in dollars; equal to its printed total. Null where it has none';
comment on column lake.data.house.disbursements.offices.summary_amount_usd is
'Sum of its rows of summary. Null where the summary CSV leaves the office out; differs from amount_usd in a few';
comment on column lake.data.house.disbursements.offices.document_id is
'Book that prints the office; joins documents and pages';
comment on column lake.data.house.disbursements.offices.dd_effective_date is
'Quarter end plus 60 days, by when the House says it publishes';
comment on column lake.data.house.disbursements.offices.dd_as_at_date is
'When the House last changed the later of its files';
comment on column lake.data.house.disbursements.offices.dd_sourced_at is
'Start of the scrape that landed the later of its files';

create table lake.data.house.disbursements.office_pages (
    document_id varchar not null,
    page_no integer not null,
    quarter varchar not null,
    organization varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on table lake.data.house.disbursements.office_pages is
'The pages of the quarterly book that print an office: its transactions, or only its heading or totals

One row per book, page and office: (document_id, page_no, organization). Most pages have one or two offices
Found by the office''s heading in the text of pages, and carried to a next page that has none
Books since 2016Q1 only: the offices are those of the CSVs';
comment on column lake.data.house.disbursements.office_pages.document_id is
'Book, as 2026Q3/single_volume; joins documents and pages';
comment on column lake.data.house.disbursements.office_pages.page_no is
'Page of the PDF from 1, not the number printed on it; joins pages';
comment on column lake.data.house.disbursements.office_pages.quarter is
'Calendar quarter of the report, as 2026Q3';
comment on column lake.data.house.disbursements.office_pages.organization is
'Office under one budget year, as sent: 2026 HON. ADAM SMITH, FISCAL YEAR 2026 CLERK OF THE HOUSE';
comment on column lake.data.house.disbursements.office_pages.dd_effective_date is
'As of its book';
comment on column lake.data.house.disbursements.office_pages.dd_as_at_date is
'When the House last changed the book';
comment on column lake.data.house.disbursements.office_pages.dd_sourced_at is
'Start of the scrape that landed the book';

create table lake.data.house.disbursements.files (
    quarter varchar not null,
    quarter_start date not null,
    kind varchar not null,
    document_id varchar,
    listed_on varchar not null,
    listing_no integer not null,
    link_text varchar,
    link_note varchar,
    file_name varchar not null,
    url varchar not null,
    media_type varchar not null,
    bytes bigint not null,
    last_modified_at timestamptz not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
comment on table lake.data.house.disbursements.files is
'The CSVs and PDFs of the Statement of Disbursements the House offers now

One row per file: (quarter, kind)
The volumes of a quarter leave the list when the next is published; documents keeps them';
comment on column lake.data.house.disbursements.files.quarter is
'Calendar quarter of the report, as 2026Q3';
comment on column lake.data.house.disbursements.files.quarter_start is
'First day of quarter, for date arithmetic and charts';
comment on column lake.data.house.disbursements.files.kind is
'detail or summary (the CSVs), single_volume (the whole book) or volume_1 to volume_3 (the same in parts)';
comment on column lake.data.house.disbursements.files.document_id is
'Of a PDF: joins documents and pages. Null for a CSV';
comment on column lake.data.house.disbursements.files.listed_on is
'House page that links it: current, archive, or unlinked for a book the House serves without a link';
comment on column lake.data.house.disbursements.files.listing_no is
'Place among the links of the two pages from 1, newest quarter first';
comment on column lake.data.house.disbursements.files.link_text is
'Text of the link; null if unlinked';
comment on column lake.data.house.disbursements.files.link_note is
'Text after the link: size, any revision date, contents of a volume. Null if unlinked or without';
comment on column lake.data.house.disbursements.files.file_name is
'Last part of url, decoded; joins transactions, totals and summary';
comment on column lake.data.house.disbursements.files.url is
'Address of the file on house.gov';
comment on column lake.data.house.disbursements.files.media_type is
'text/csv or application/pdf';
comment on column lake.data.house.disbursements.files.bytes is
'Size of the file in bytes, unpacked';
comment on column lake.data.house.disbursements.files.last_modified_at is
'When the House last changed the file';
comment on column lake.data.house.disbursements.files.dd_effective_date is
'Quarter end plus 60 days, by when the House says it publishes';
comment on column lake.data.house.disbursements.files.dd_as_at_date is
'When the House page that links it was last changed; that of the file if unlinked';
comment on column lake.data.house.disbursements.files.dd_sourced_at is
'Start of the scrape that landed the list';

call lake.set_option('parquet_compression', 'zstd', schema => 'data.house.disbursements');
create table lake.data.house.disbursements.documents (
    document_id varchar not null,
    url varchar not null,
    media_type varchar not null,
    bytes bigint not null,
    sha256 varchar not null,
    page_count integer,
    text_page_count integer,
    text_status varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
create table lake.data.house.disbursements.pages (
    document_id varchar not null,
    page_no integer not null,
    page_text varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
call lake.set_option(
    'parquet_row_group_size_bytes', '16MB', schema => 'data.house.disbursements', table_name => 'pages'
);

comment on table lake.data.house.disbursements.documents is
'The PDFs of the Statement of Disbursements: whole books since 2009Q3 and some volumes

One row per PDF: document_id. Its bytes are in the raw table of the same name
Made by computer, not scanned: every PDF has a text layer';
comment on column lake.data.house.disbursements.documents.document_id is
'<quarter>/<kind>: 2026Q3/single_volume, 2017Q4/volume_1';
comment on column lake.data.house.disbursements.documents.url is
'Address of the file on house.gov';
comment on column lake.data.house.disbursements.documents.media_type is
'application/pdf';
comment on column lake.data.house.disbursements.documents.bytes is
'Size of the file in bytes';
comment on column lake.data.house.disbursements.documents.sha256 is
'Hash of the file, in hexadecimal';
comment on column lake.data.house.disbursements.documents.page_count is
'Pages of the PDF; null if it could not be read';
comment on column lake.data.house.disbursements.documents.text_page_count is
'Pages that have text';
comment on column lake.data.house.disbursements.documents.text_status is
'text (every page has some), partial (the others are blank), none, unreadable or not_pdf';
comment on column lake.data.house.disbursements.documents.dd_effective_date is
'Quarter end plus 60 days, by when the House says it publishes';
comment on column lake.data.house.disbursements.documents.dd_as_at_date is
'When the House last changed the file';
comment on column lake.data.house.disbursements.documents.dd_sourced_at is
'Start of the scrape that landed the file';
comment on table lake.data.house.disbursements.pages is
'The text of every page of the Statement of Disbursements PDFs, for search and for what no CSV has

One row per page: (document_id, page_no). Join office_pages for the pages of an office
Volumes repeat the pages of their quarter''s whole book: filter document_id like ''%/single_volume''';
comment on column lake.data.house.disbursements.pages.document_id is
'PDF the page is of; joins documents, files and office_pages';
comment on column lake.data.house.disbursements.pages.page_no is
'Page of the PDF from 1, not the number printed on it';
comment on column lake.data.house.disbursements.pages.page_text is
'Text of the page, a printed line a line; empty if it has none';
comment on column lake.data.house.disbursements.pages.dd_effective_date is
'Quarter end plus 60 days, by when the House says it publishes';
comment on column lake.data.house.disbursements.pages.dd_as_at_date is
'When the House last changed the file';
comment on column lake.data.house.disbursements.pages.dd_sourced_at is
'Start of the scrape that landed the file';

-- Last: sqlfluff's duckdb dialect stops linting at the first set sorted by.
alter table lake.data.house.disbursements.transactions set sorted by (quarter, line_no);
alter table lake.data.house.disbursements.totals set sorted by (quarter, file_kind, line_no);
alter table lake.data.house.disbursements.summary set sorted by (quarter, line_no);
alter table lake.data.house.disbursements.offices set sorted by (quarter, organization);
alter table lake.data.house.disbursements.office_pages set sorted by (quarter, page_no, organization);
alter table lake.data.house.disbursements.files set sorted by (quarter, kind);
alter table lake.data.house.disbursements.documents set sorted by (document_id);
alter table lake.data.house.disbursements.pages set sorted by (document_id, page_no);
