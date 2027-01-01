-- Travel paid for by others that Senators and Senate staff disclosed, as far back as the lake has seen the Senate list
-- it. dd-clean senate build gift_travel makes filings anew from every landing of raw.senate.gift_travel.filings, and
-- reads the PDFs that have landed since its last run.
create schema lake.data.senate.gift_travel;

create table lake.data.senate.gift_travel.filings (
    document_id varchar not null,
    filer_name varchar not null,
    filer_last_name varchar not null,
    filer_first_name varchar not null,
    filer_role varchar not null,
    member_name varchar not null,
    member_last_name varchar not null,
    member_first_name varchar not null,
    member_bioguide_id varchar,
    report_title varchar not null,
    begin_travel_date date not null,
    end_travel_date date not null,
    date_received date not null,
    transaction_date date not null,
    reporting_year bigint not null,
    opens_with_amendment_cover boolean,
    trip_id varchar not null,
    trip_filing_no bigint not null,
    trip_filing_count bigint not null,
    page_count bigint not null,
    pdf_url varchar not null,
    pdf_held boolean not null,
    in_index boolean not null,
    index_version_count bigint not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.data.senate.gift_travel.filings is
'Travel of Senators and their staff that others paid for

One row per filing, a PDF: who travelled, for whom and when
To count trips take trip_filing_no = 1
Sponsor, destination, purpose and cost are in the PDF alone, a scan
Filings the Senate has since dropped (four years on) stay: in_index';
comment on column lake.data.senate.gift_travel.filings.document_id is
'Key: year and token of the PDF''s address; joins documents and pages';
comment on column lake.data.senate.gift_travel.filings.filer_name is
'The traveller: filer_first_name and filer_last_name';
comment on column lake.data.senate.gift_travel.filings.filer_last_name is
'Of the traveller, in capitals; the Senate gives people no id';
comment on column lake.data.senate.gift_travel.filings.filer_first_name is
'With any middle name or initial, and a nickname in brackets';
comment on column lake.data.senate.gift_travel.filings.filer_role is
'member: a Senator, the one of member_name; employee: Senate staff';
comment on column lake.data.senate.gift_travel.filings.member_name is
'Senator the filer is or works for, LAST, FIRST; the index''s office_name';
comment on column lake.data.senate.gift_travel.filings.member_last_name is
'The last name in member_name';
comment on column lake.data.senate.gift_travel.filings.member_first_name is
'The first name in member_name';
comment on column lake.data.senate.gift_travel.filings.member_bioguide_id is
'Of that Senator, by name and day; null for the Secretary of the Senate''s office';
comment on column lake.data.senate.gift_travel.filings.report_title is
'As sent: Member Reimbursed Travel or Employee Reimbursed Travel';
comment on column lake.data.senate.gift_travel.filings.begin_travel_date is
'First day of the trip as the Senate typed it; a few are not the PDF''s';
comment on column lake.data.senate.gift_travel.filings.end_travel_date is
'Last day of the trip, likewise; the filing is due 30 days later';
comment on column lake.data.senate.gift_travel.filings.date_received is
'Day the Secretary of the Senate received the filing';
comment on column lake.data.senate.gift_travel.filings.transaction_date is
'Day the PDF was put up: that of receipt or later';
comment on column lake.data.senate.gift_travel.filings.reporting_year is
'Year of transaction_date, not of the trip';
comment on column lake.data.senate.gift_travel.filings.opens_with_amendment_cover is
'Seen on page 1; null: a PDF not looked at. Some amendments have no cover';
comment on column lake.data.senate.gift_travel.filings.trip_id is
'document_id of the trip''s first filing: same filer and Senator, dates overlap';
comment on column lake.data.senate.gift_travel.filings.trip_filing_no is
'1 is the first of the trip: by day received, then cover sheets last';
comment on column lake.data.senate.gift_travel.filings.trip_filing_count is
'Filings with that trip_id; above 1 it was mostly amended';
comment on column lake.data.senate.gift_travel.filings.page_count is
'Pages of the PDF as the Senate counts them';
comment on column lake.data.senate.gift_travel.filings.pdf_url is
'Address of the PDF, which the Senate may remove four years after receipt';
comment on column lake.data.senate.gift_travel.filings.pdf_held is
'Whether the lake has the PDF: a row in documents';
comment on column lake.data.senate.gift_travel.filings.in_index is
'Whether the Senate''s index still listed it when last read';
comment on column lake.data.senate.gift_travel.filings.index_version_count is
'Above 1: the index once said something else of it, which raw has';
comment on column lake.data.senate.gift_travel.filings.dd_effective_date is
'date_received';
comment on column lake.data.senate.gift_travel.filings.dd_as_at_date is
'When the Senate made the last index that lists the filing';
comment on column lake.data.senate.gift_travel.filings.dd_sourced_at is
'Start of the last scrape that found it listed';

-- The rest is dd_clean._documents.DDL, with comments.
call lake.set_option('parquet_compression', 'zstd', schema => 'data.senate.gift_travel');
create table lake.data.senate.gift_travel.documents (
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
create table lake.data.senate.gift_travel.pages (
    document_id varchar not null,
    page_no integer not null,
    page_text varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

comment on table lake.data.senate.gift_travel.documents is
'The PDF of each filing: size, hash, pages, any text

One row per PDF the lake has, its last version; joins filings on document_id
Nearly all are scans, text_status none: nobody has run OCR on them
The bytes are in raw.senate.gift_travel.documents, in parts';
comment on column lake.data.senate.gift_travel.documents.document_id is
'Key: year and token of the PDF''s address; joins filings and pages';
comment on column lake.data.senate.gift_travel.documents.url is
'Address it was read from';
comment on column lake.data.senate.gift_travel.documents.media_type is
'As the Senate served it: application/pdf';
comment on column lake.data.senate.gift_travel.documents.bytes is
'Size of the file';
comment on column lake.data.senate.gift_travel.documents.sha256 is
'Of the file as served';
comment on column lake.data.senate.gift_travel.documents.page_count is
'Counted in the file; null where it cannot be read';
comment on column lake.data.senate.gift_travel.documents.text_page_count is
'Pages with any text; null where page_count is';
comment on column lake.data.senate.gift_travel.documents.text_status is
'text, partial or none, by its pages (none: a scan); unreadable; not_pdf';
comment on column lake.data.senate.gift_travel.documents.dd_effective_date is
'date_received of the filing';
comment on column lake.data.senate.gift_travel.documents.dd_as_at_date is
'When the Senate last changed the file (Last-Modified)';
comment on column lake.data.senate.gift_travel.documents.dd_sourced_at is
'Start of the scrape that landed this version';

comment on table lake.data.senate.gift_travel.pages is
'The text of each filing''s PDF, page by page

One row per page of each PDF in documents; page_text is empty for a scan
So far it only counts pages: what is on them takes OCR, handwriting included';
comment on column lake.data.senate.gift_travel.pages.document_id is
'The PDF; joins filings and documents';
comment on column lake.data.senate.gift_travel.pages.page_no is
'From 1; key with document_id';
comment on column lake.data.senate.gift_travel.pages.page_text is
'Text the file itself holds; empty for a page without, as in a scan';
comment on column lake.data.senate.gift_travel.pages.dd_effective_date is
'date_received of the filing';
comment on column lake.data.senate.gift_travel.pages.dd_as_at_date is
'When the Senate last changed the file (Last-Modified)';
comment on column lake.data.senate.gift_travel.pages.dd_sourced_at is
'Start of the scrape that landed this version';

call lake.set_option(
    'parquet_row_group_size_bytes', '16MB', schema => 'data.senate.gift_travel', table_name => 'pages'
);
alter table lake.data.senate.gift_travel.filings set sorted by (document_id);
alter table lake.data.senate.gift_travel.documents set sorted by (document_id);
alter table lake.data.senate.gift_travel.pages set sorted by (document_id, page_no);
