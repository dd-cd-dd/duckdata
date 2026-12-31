-- The Financial Disclosure Reports the Clerk of the House publishes: three lists of filings that differ, and each
-- filing's PDF (docs/sourcing/house/FD_financial_disclosure_reports.md).
create schema lake.raw.house.financial_disclosures;

-- Text as sent, HTML entities decoded and nothing trimmed; an empty field is '', so no column is null. `row_no` is a
-- row's place in its file or answer, from 1: a list may repeat a row whole. A unit is a year's file here, and all of
-- the table in the next three.
create table lake.raw.house.financial_disclosures.yearly_index (
    filename varchar not null,
    row_no bigint not null,
    prefix varchar not null,
    last varchar not null,
    first varchar not null,
    suffix varchar not null,
    filing_type varchar not null,
    state_dst varchar not null,
    year varchar not null,
    filing_date varchar not null,
    doc_id varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

create table lake.raw.house.financial_disclosures.member_search (
    row_no bigint not null,
    href varchar not null,
    name varchar not null,
    office varchar not null,
    filing_year varchar not null,
    filing varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

create table lake.raw.house.financial_disclosures.candidate_search (
    row_no bigint not null,
    href varchar not null,
    name varchar not null,
    office varchar not null,
    election_year varchar not null,
    filing varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

create table lake.raw.house.financial_disclosures.asset_type_codes (
    row_no bigint not null,
    asset_code varchar not null,
    asset_name varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- A PDF that a list names and the Clerk does not serve: `status` is what the last request for it was answered.
create table lake.raw.house.financial_disclosures.documents_missing (
    document_id varchar not null,
    url varchar not null,
    status integer not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.raw.house.financial_disclosures.yearly_index is
'The yearly index files of financial disclosure filings, 2008 onward, as text

One row per filing listed; filename is a year''s file, landed when its rows change
The PDF is ptr-pdfs/<year>/<doc_id> where filing_type is P, else financial-pdfs/...
No PTRs of 2012 and few of 2013: member_search has them. Some rows repeat whole
filing_date is M/D/YYYY, empty on some rows, and one is of the year 3013';

comment on table lake.raw.house.financial_disclosures.member_search is
'Every filing the search for Members lists, as its result page shows it

One row per filing; href is the PDF''s address, whose folder is the filing''s year
filing_year is often the year reported on, or two years such as 2012 - 2013
No filing date and no filing type code: yearly_index has them for most rows';

comment on table lake.raw.house.financial_disclosures.candidate_search is
'Every filing the search for candidates lists, as its result page shows it

One row per filing; href is the PDF''s address, whose folder is the filing''s year
election_year is 0 where the filing names none, and is mistyped on a few
No filing date and no filing type code: yearly_index has them for most rows';

comment on table lake.raw.house.financial_disclosures.asset_type_codes is
'What the asset codes in the PDFs of filings made online stand for

One row per code, such as ST for stocks: a PDF prints it in brackets after an asset';

comment on table lake.raw.house.financial_disclosures.documents_missing is
'Filings whose PDF the Clerk does not serve, though an index or a search lists it

One row when a PDF is first found missing; dd_as_at_date is when it was asked for
Found missing again, it has another only if documents has landed a version since
A PDF in documents was served at some time and stays valid, whatever the dates here:
only a filing without a row in documents has no PDF';

-- The rest is dd_scrape._documents.DDL. A document_id is the PDF's address without public_disc/ and .pdf:
-- ptr-pdfs/2024/20024612.
call lake.set_option('parquet_compression', 'zstd', schema => 'raw.house.financial_disclosures');
create table lake.raw.house.financial_disclosures.documents (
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
    'parquet_row_group_size_bytes', '4MB', schema => 'raw.house.financial_disclosures', table_name => 'documents'
);

comment on table lake.raw.house.financial_disclosures.documents is
'The PDFs of the filings, byte for byte as served

One row per part of at most 4 MiB: join the content of a document_id by part_no
document_id is the folder, year and number of the address: ptr-pdfs/2024/20024612
A 7-digit number is a scan, with images of pages and no text';
