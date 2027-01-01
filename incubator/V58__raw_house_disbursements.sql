-- The Statement of Disbursements of the House, a report of each calendar quarter: the files its two pages link, the rows
-- of its CSVs (2016 Q1 on) and its books as PDFs (2009 Q3 on). See
-- docs/sourcing/house/SOD_statement_of_disbursements.md.
create schema lake.raw.house.disbursements;

-- A landing is the whole listing of one run. A PDF's row in `documents` has the id `quarter || '/' || kind`.
create table lake.raw.house.disbursements.files (
    row_no integer not null,
    page varchar not null,
    quarter varchar not null,
    kind varchar not null,
    title varchar not null,
    note varchar not null,
    url varchar not null,
    media_type varchar not null,
    bytes bigint not null,
    last_modified timestamptz not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- A landing of `detail` or `summary` is one quarter's file. Every cell is text as sent, untrimmed; an empty one is ''. A
-- column is null where the file has no such column.
create table lake.raw.house.disbursements.detail (
    quarter varchar not null,
    row_no integer not null,
    organization varchar not null,
    fiscal_year_or_legislative_year varchar,
    organization_code varchar,
    program varchar not null,
    program_code varchar,
    sort_subtotal_description varchar not null,
    budget_object_class varchar,
    sort_sequence varchar not null,
    transaction_date varchar not null,
    data_source varchar not null,
    document varchar not null,
    vendor_name varchar not null,
    vendor_id varchar,
    perform_start_dt varchar not null,
    perform_end_dt varchar not null,
    description varchar not null,
    budget_object_code varchar,
    amount varchar not null,
    unnamed varchar,
    url varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

create table lake.raw.house.disbursements.summary (
    quarter varchar not null,
    row_no integer not null,
    organization varchar not null,
    program varchar not null,
    description varchar not null,
    ytd_amount varchar not null,
    qtd_amount varchar not null,
    url varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

call lake.set_option('parquet_compression', 'zstd', schema => 'raw.house.disbursements');
create table lake.raw.house.disbursements.documents (
    document_id varchar not null,
    url varchar not null,
    media_type varchar not null,
    bytes bigint not null,
    sha256 varchar not null,
    part_no integer not null,
    parts integer not null,
    content blob not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
call lake.set_option(
    'parquet_row_group_size_bytes', '4MB', schema => 'raw.house.disbursements', table_name => 'documents'
);

comment on table lake.raw.house.disbursements.files is
'Every file the House''s Statement of Disbursements page and its archive page link, in page order, newest quarter first, '
'then the unlinked ones. One landing of the whole listing for each run that landed anything.';
comment on column lake.raw.house.disbursements.files.page is
'current (the statement-of-disbursements page), archive, or unlinked: a file the House serves but links from neither, '
'landed because it holds what no linked one does.';
comment on column lake.raw.house.disbursements.files.quarter is
'Calendar quarter reported, as 2026Q3: from the name of the book the file is listed under.';
comment on column lake.raw.house.disbursements.files.kind is
'detail or summary (the CSVs), single_volume (the whole book) or volume_1 to volume_3 (the same book in parts, linked for '
'the current quarter only; 2017Q4 volume_1 is unlinked).';
comment on column lake.raw.house.disbursements.files.title is 'Text of the link; blank if unlinked, as is note.';
comment on column lake.raw.house.disbursements.files.note is
'Text after the link, a line per list item: the size, any revision date, the contents of a volume.';
comment on column lake.raw.house.disbursements.files.bytes is 'Size of the file unpacked, as its server states it.';
comment on column lake.raw.house.disbursements.files.last_modified is
'When the file was last changed on its server; dd_as_at_date is that of the page, or of the file itself if unlinked.';
comment on table lake.raw.house.disbursements.detail is
'The detail CSVs: a payment, payroll entry or adjustment a row, among the subtotals and grand totals the file mixes in '
'(sort_sequence). One landing per quarter and version of its file; read it through duckdata.current.';
comment on column lake.raw.house.disbursements.detail.row_no is
'Place in the file from 1, its header apart: subtotals follow the rows they add up.';
comment on column lake.raw.house.disbursements.detail.fiscal_year_or_legislative_year is
'With organization_code, program_code, budget_object_class, vendor_id and budget_object_code: null before 2022Q4.';
comment on column lake.raw.house.disbursements.detail.unnamed is
'A last column without a header, in eight files. It is blank but in one row of each, whose vendor_name a comma split: '
'there every later cell is one column to the right and this is the amount.';
comment on table lake.raw.house.disbursements.summary is
'The summary CSVs: year and quarter to date by office, program and object class, with the totals of each program and office '
'among the rows (description ends in TOTALS:). One landing per quarter and version of its file.';
comment on column lake.raw.house.disbursements.summary.row_no is 'Place in the file from 1, its header apart.';
comment on table lake.raw.house.disbursements.documents is
'The PDFs as served, a row per part of 4 MiB; document_id is <quarter>/<kind> of files.';

-- Last: sqlfluff's duckdb dialect stops linting at the first set partitioned by.
alter table lake.raw.house.disbursements.detail set partitioned by (quarter);
alter table lake.raw.house.disbursements.summary set partitioned by (quarter);
